"""Format 0.14's additions to what this service reports, each driven through upstream's real types."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from ga4gh.vrs.dataproxy import _DataProxy
from just_dna_enricher.sequences import SequenceProxy, contig_length
from just_dna_format.vrs import refget_accession

from just_dna_registry.config import Settings
from just_dna_registry.models.api import EnrichmentReport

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
