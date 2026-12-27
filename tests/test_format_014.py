"""Format 0.14's additions to what this service reports, each driven through upstream's real types."""

from __future__ import annotations

import csv
import dataclasses
import io
import tarfile
from pathlib import Path

import pytest
from ga4gh.vrs.dataproxy import _DataProxy
from just_dna_enricher.sequences import SequenceProxy, contig_length
from just_dna_format.vrs import refget_accession
from test_draft_api import _real_snapshot
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _PGX_ONLY,
    _STUDIES,
    _app,
    no_network,
    pinned_environment,
)

from just_dna_registry.config import Settings
from just_dna_registry.models.api import EnrichmentReport

_CPIC = _real_snapshot("cpic")
_HAPLOTYPES = (
    "haplotype_name,rsid,chrom,start,ref,allele,gene\n"
    "del_a,,MT,1,G,<DEL:3>,MT-TF\n"
)
_SPEC_YAML = (
    'schema_version: "1.0"\nmodule:\n  name: symbolic\n  title: T\n  description: D\n  report_title: R\n'
    '  icon: dna\n  color: "#21ba45"\ngenome_build: GRCh38\nspecies: 9606\n'
)


_MT = "GATCACAGGTCTATCACCC"  # the first bases of NC_012920.1


class _MtBases(_DataProxy):
    def get_sequence(self, identifier: str, start: int | None = None, end: int | None = None) -> str:
        if identifier != f"ga4gh:{refget_accession('MT')}" or int(end or 0) > len(_MT):
            raise ValueError(f"{identifier}:[{start},{end}) is outside the recorded bases")
        return _MT[int(start or 0) : end]

    def get_metadata(self, identifier: str) -> dict[str, object]:
        return {"length": contig_length("MT"), "aliases": [identifier], "alphabet": "ACGT"}


class _RecordedMt(SequenceProxy):
    """Upstream's own proxy class over a few recorded bases, as its tests read a recorded window."""

    @property
    def local_fasta(self) -> bool:
        return True

    def proxy(self) -> _DataProxy:
        return _MtBases()

    def subsequence(self, accession: str, start: int, end: int) -> str | None:
        return _MT[start:end] if accession == refget_accession("MT") and 0 <= start <= end <= len(_MT) else None


def _checked(tmp_path: Path, settings: Settings) -> EnrichmentReport:
    from just_dna_registry.services import enrich as enrich_service

    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "module_spec.yaml").write_text(_SPEC_YAML)
    (spec / "haplotypes.csv").write_text(_HAPLOTYPES)
    return enrich_service._run_enrichment_passes(
        settings=settings, spec_dir=spec, offline=True, caches=enrich_service.configured_caches(settings),
        frequencies=False, literature=False, identifiers=False, acmg=False,
    )


def test_a_symbolic_deletion_is_reported_with_its_plain_alleles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """RM656: read off the reference, the anchor base and the three deleted ones after it."""
    from just_dna_registry.services import enrich as enrich_service

    monkeypatch.setattr(enrich_service, "shared_sequences", lambda _settings: _RecordedMt(offline=True))
    report = _checked(tmp_path, Settings(enrich_offline=True))
    assert [d.model_dump() for d in report.spellable_deletions] == [
        {"chrom": "MT", "start": 1, "token": "<DEL:3>", "ref": "GATC", "alt": "G"}
    ]
    assert report.spellable_deletions_not_checked is None


def test_a_symbolic_deletion_nobody_could_read_is_not_an_empty_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from just_dna_registry.services import enrich as enrich_service

    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    report = _checked(tmp_path, Settings(reference_fasta=tmp_path / "absent.fna", enrich_offline=True))
    assert report.spellable_deletions == []
    assert report.spellable_deletions_not_checked == "no_reference"


@pytest.mark.parametrize("replayed", [True, False, None])
def test_a_stored_answer_is_told_apart_from_one_asked_now(replayed: bool | None) -> None:
    """RM633: `live_asked` is true for both, so `replayed` travels beside it, `None` kept as *cannot say*."""
    from just_dna_enricher.identifiers import RsidStatus
    from just_dna_format.findings import CodedWarning

    from just_dna_registry.client_cli import _answered_by
    from just_dna_registry.services.enrich import rsid_warning_entries

    status = RsidStatus(
        "rs1", "withdrawn", warning=CodedWarning("rsid_retracted_but_placed", "rs1 is placed"), live_asked=True,
        replayed=replayed,
    )
    [entry] = rsid_warning_entries([status])
    assert entry.live_asked is True and entry.replayed is replayed
    assert ("stored earlier" in _answered_by(entry)) is (replayed is True)
    [outage] = rsid_warning_entries([dataclasses.replace(status, live_asked=False, replayed=None)])
    assert "history" in _answered_by(outage)


# ── a star allele's open positions (upstream RM669) and codes on errors (RM378) ─────────────────

_PGX = "/api/v1/modules/just-dna-seq/open_star"
_PGX_YAML = _SPEC_YAML.replace("name: symbolic", "name: open_star")
_STAR = "haplotype_name,rsid,chrom,start,ref,allele,gene\n*2,rs4244285,10,94781859,G,A,CYP2C19\n"
_OPEN = "haplotype_name,gene,rsid,chrom,start,ref,allowed\n*2,CYP2C19,{rsid},10,{start},A,\"G,A\"\n"
_OPEN_CSV = "haplotype_open_positions.csv"
_ELSEWHERE = _OPEN.format(rsid="rs3758581", start=94842866)
_SAME_PLACE = _OPEN.format(rsid="rs4244285", start=94781859)


def _files(open_csv: str = _ELSEWHERE, haplotypes: str = _STAR) -> list:
    tables = {"module_spec.yaml": _PGX_YAML, "haplotypes.csv": haplotypes, _OPEN_CSV: open_csv}
    return [("files", (name, text.encode(), "text/plain")) for name, text in tables.items()]


def _publish(client, files: list):
    return client.post(f"{_PGX}/versions", data={"version": "1.0.0"}, files=files, headers=_AUTH)


def test_open_positions_are_published_attested_and_handed_back(tmp_path: Path) -> None:
    client = _app(tmp_path)
    published = _publish(client, _files())
    assert published.status_code == 201, published.text
    manifest = published.json()
    assert _OPEN_CSV in {i["name"] for i in manifest["inputs"]}
    assert "haplotype_open_positions.parquet" in {f["name"] for f in manifest["artifact"]["files"]}
    back = client.get(f"{_PGX}/versions/1.0.0/files/{_OPEN_CSV}")
    assert back.status_code == 200 and back.text == _ELSEWHERE


def test_an_open_position_is_a_subject_a_run_is_charged_for(tmp_path: Path) -> None:
    from just_dna_registry.models.api import SpecStats
    from just_dna_registry.services.enrich import FALLBACK_SUBJECT_TABLES, enrichment_subject_count

    for name, (_, text, _) in ((f[1][0], f[1]) for f in _files()):
        (tmp_path / name).write_bytes(text)
    assert enrichment_subject_count(tmp_path, SpecStats()) == 2
    assert _OPEN_CSV in FALLBACK_SUBJECT_TABLES


@pytest.mark.parametrize("route", ["validate", "check", "versions", "derived"])
def test_a_refused_spec_says_why_by_code(tmp_path: Path, route: str) -> None:
    """One place both defining and open: the same code on the two reports and on the two refusals."""
    answered = _app(tmp_path).post(
        f"{_PGX}/{route}", data={"version": "1.0.0"} if route == "versions" else None,
        files=_files(_SAME_PLACE), headers=_AUTH,
    )
    body = answered.json()
    if route in ("validate", "check"):
        assert answered.status_code == 200, answered.text
        body = body if route == "validate" else body["validation"]
    else:
        assert answered.status_code == 422, answered.text
        body = body["detail"]
        assert body["error"] == "invalid_spec"
    assert body["errors_summary"] == {"haplotype_position_defining_and_open": 1}
    assert len(body["errors"]) == 1


def test_a_refused_compile_counts_upstreams_errors_and_not_our_hint(tmp_path: Path) -> None:
    unplaced = _STAR.replace("rs4244285,10,94781859,G", "rs4244285,,,")
    variants = "rsid,genotype,state,conclusion\nrs4244285,A/G,risk,het\n"
    files = [
        *_files(haplotypes=unplaced),
        ("files", ("variants.csv", variants.encode(), "text/csv")),
        ("files", ("studies.csv", _STUDIES.encode(), "text/csv")),
    ]
    refused = _publish(_app(tmp_path), files)
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert detail["error"] == "compile_failed" and "unresolved_positions" in detail["errors_summary"]
    assert sum(detail["errors_summary"].values()) == len(detail["errors"]) - 1, "the last line is this server's hint"


def test_the_terminal_names_the_codes_and_an_older_server_has_none(capsys: pytest.CaptureFixture[str]) -> None:
    from just_dna_registry.client_cli import _echo_findings
    from just_dna_registry.models.api import ValidationReport

    base = {"valid": False, "strict": True, "errors": ["a", "b"]}
    _echo_findings(ValidationReport(**base, errors_summary={"row_rejected": 2}))
    assert "error codes: row_rejected 2" in capsys.readouterr().out
    _echo_findings(ValidationReport.model_validate(base))
    assert "error codes" not in capsys.readouterr().out


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
def test_a_cpic_draft_writes_the_open_positions(tmp_path: Path) -> None:
    """CYP2C19 `*2` is one defining base and three positions CPIC writes `R`; the draft dropped the three through 0.43."""
    yaml = [f for f in _files() if f[1][0] == "module_spec.yaml"]
    # CPIC forbids sale, so its drafter writes nothing for a deployment that declares no use.
    drafted = _app(tmp_path, cpic_cache=_CPIC, declared_use="non_commercial").post(
        "/api/v1/drafts", params={"source": "cpic", "gene": "CYP2C19", "allele": "*2"}, files=yaml, headers=_AUTH
    )
    assert drafted.status_code == 200, drafted.text
    with tarfile.open(fileobj=io.BytesIO(drafted.content), mode="r:gz") as tar:
        [member] = [m for m in tar.getmembers() if m.name.endswith(_OPEN_CSV)]
        rows = list(csv.DictReader(io.TextIOWrapper(tar.extractfile(member))))  # type: ignore[arg-type]
    star2 = {r["rsid"]: r["allowed"] for r in rows if r["haplotype_name"] == "*2"}
    assert star2 == {"rs12769205": "A,G", "rs58973490": "A,G", "rs3758581": "A,G"}


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
def test_cpic_runs_without_a_declaration_and_pharmvar_does_not(tmp_path: Path) -> None:
    """CPIC's own curation is CC0 (upstream RM721), so `unstated` no longer skips it."""
    pharmvar = tmp_path / "pharmvar"
    (pharmvar / "data").mkdir(parents=True)
    (pharmvar / "data" / "alleles.parquet").write_bytes(b"PAR1")  # located, and never opened: refused before
    pgx = _app(tmp_path, cpic_cache=_CPIC, pharmvar_cache=pharmvar).post(
        "/api/v1/modules/just-dna-seq/coronary/check",
        params={"offline": True, "pgx": True}, files=_PGX_ONLY, headers=_AUTH,
    ).json()["enrichment"]["pgx"]
    assert (pgx["declared_use"], pgx["sources"], pgx["routes"]["cpic"]) == ("unstated", ["cpic"], "snapshot")
    assert any("pharmvar" in line.lower() for line in pgx["skipped"])


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
def test_a_commercial_check_is_refused_whole_where_pharmvar_would_be_asked(tmp_path: Path) -> None:
    """CPIC alone would answer `commercial`; one source that forbids a sale still ends the request, CPIC's leg included."""
    pharmvar = tmp_path / "pharmvar"
    (pharmvar / "data").mkdir(parents=True)
    (pharmvar / "data" / "alleles.parquet").write_bytes(b"PAR1")
    ask = {"params": {"offline": True, "pgx": True, "declared_use": "commercial"}, "files": _PGX_ONLY, "headers": _AUTH}
    url = "/api/v1/modules/just-dna-seq/coronary/check"
    refused = _app(tmp_path / "a", cpic_cache=_CPIC, pharmvar_cache=pharmvar).post(url, **ask)
    assert (refused.status_code, refused.json()["detail"]["error"]) == (422, "license_refused")
    alone = _app(tmp_path / "b", cpic_cache=_CPIC).post(url, **ask)
    assert alone.status_code == 200 and alone.json()["enrichment"]["pgx"]["sources"] == ["cpic"]
