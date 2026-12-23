"""The seqrepo surface over the bound reference FASTA (0.37): `/api/v1/seqrepo/1/{ping,metadata,sequence}`.

The fixture is a real sequence, not a stand-in: GRCh38's mitochondrion (the rCRS, NC_012920.1, which the
enricher vendors), written as a FASTA, indexed and bound by upstream's own reader. Upstream checks a
contig's refget digest on every read, so a made-up sequence could not be served at all; this one binds
for real. The other 24 primaries are absent from the file and marked bound in our record only, as
`test_enrich_service._bound_fasta` does, so the box reads as `bound` and a nuclear read is the reader's
refusal. The acceptance test serves the app over a real socket and points vrs-python's and upstream's own
seqrepo clients at it.
"""

import json
import os
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient
from ga4gh.core import ga4gh_identify
from ga4gh.vrs import models, normalize
from ga4gh.vrs.dataproxy import SeqRepoRESTDataProxy, create_dataproxy
from just_dna_enricher._rcrs import RCRS
from just_dna_enricher.answer_store import answer_run
from just_dna_enricher.sequences import SequenceProxy
from just_dna_enricher.vrs import VrsMinter
from just_dna_format.vrs import REFGET_GRCh38, refget_accession
from sdk_transport import sdk_transport

from just_dna_registry.api.app import create_app
from just_dna_registry.client import RegistryClient, RegistryError
from just_dna_registry.config import Settings
from just_dna_registry.services import enrich as enrich_service
from just_dna_registry.services import reference as ref
from just_dna_registry.services import seqrepo as seqrepo_service

MT = f"ga4gh:{REFGET_GRCh38['MT']}"
_REAL_FASTA = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache") / "grch38_reference" / "GCF_000001405.40_GRCh38.p14_genomic.fna"


def _mt_fasta(target: Path) -> None:
    """The rCRS as a FASTA, indexed and read by upstream's code: MT binds for real, the rest are marked."""
    target.parent.mkdir(parents=True)
    lines = "\n".join(RCRS[i : i + 70] for i in range(0, len(RCRS), 70))
    target.write_text(f">NC_012920.1 Homo sapiens mitochondrion, complete genome\n{lines}\n")
    ref.index_reference(target)
    contigs = ref.bind_reference(target)
    assert contigs["MT"] == "bound", contigs  # the real digest, read by upstream's reader
    record = json.loads(ref._binding(target).read_text())
    record["contigs"] = dict.fromkeys(contigs, "bound")
    ref._binding(target).write_text(json.dumps(record))


def _settings(tmp_path: Path, fasta: Path, **extra: object) -> Settings:
    return Settings(
        reference_fasta=fasta, db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "art", **extra
    )


@pytest.fixture
def fasta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(enrich_service, "_shared_sequences", None)  # one proxy per process, reset per test
    target = tmp_path / "ref" / "rcrs.fna"
    _mt_fasta(target)
    return target


@pytest.fixture
def bound(tmp_path: Path, fasta: Path) -> Iterator[TestClient]:
    with TestClient(create_app(_settings(tmp_path, fasta))) as client:
        yield client


def _leaks(body: str, *paths: Path) -> list[str]:
    assert body, "an empty body passes any absence check"
    return [str(p) for p in paths if str(p) in body or str(p.resolve()) in body]


# ── 503 / 404 / 422 ──────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "path", ["/api/v1/seqrepo/1/ping", f"/api/v1/seqrepo/1/metadata/{MT}", f"/api/v1/seqrepo/1/sequence/{MT}"]
)
def test_every_route_is_a_503_until_the_reference_binds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Indexed and unchecked is not bound, so nothing is served, and never from anywhere else."""
    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    target = tmp_path / "ref" / "rcrs.fna"
    target.parent.mkdir(parents=True)
    target.write_text(f">NC_012920.1\n{RCRS}\n")
    ref.index_reference(target)
    settings = _settings(tmp_path, target)
    assert ref.reference_state(settings).state == "unchecked"
    with TestClient(create_app(settings)) as client:
        response = client.get(path, params={"start": 0, "end": 10} if "/sequence/" in path else None)
    assert response.status_code == 503, response.text
    assert response.json()["detail"]["error"] == "reference_unavailable"
    assert _leaks(response.text, target, target.parent, tmp_path) == []


def test_an_unknown_identifier_is_a_404_decided_before_the_file_is_read(bound: TestClient) -> None:
    for name in ("ga4gh:SQ.notasequenceatallnotasequenceat", "refseq:NC_000001.10", "NM_000551.3", "1", "GRCh37:1"):
        for route in ("metadata", "sequence"):
            response = bound.get(f"/api/v1/seqrepo/1/{route}/{name}", params={"start": 0, "end": 1})
            assert response.status_code == 404, (name, route, response.text)
            assert response.json()["detail"]["error"] == "unknown_sequence"


def test_a_contig_the_file_does_not_hold_is_a_503_that_names_no_path(bound: TestClient, fasta: Path) -> None:
    """Chromosome 1 is a name we serve and a contig this fixture lacks: upstream's reader refuses it, and
    its sentence (which can name the file) stays in our log."""
    response = bound.get("/api/v1/seqrepo/1/sequence/GRCh38:1", params={"start": 0, "end": 10})
    assert response.status_code == 503, response.text
    assert response.json()["detail"]["error"] == "reference_unavailable"
    assert _leaks(response.text, fasta, fasta.parent) == []
    assert bound.get("/api/v1/seqrepo/1/metadata/GRCh38:1").status_code == 503


def test_a_window_past_the_cap_is_refused_and_a_whole_mitochondrion_is_not(
    bound: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = bound.get(f"/api/v1/seqrepo/1/sequence/{MT}")
    assert whole.status_code == 200 and whole.text == RCRS.upper()
    assert len(RCRS) <= seqrepo_service.MAX_WINDOW < min(
        length for chrom, length in ref_lengths().items() if chrom != "MT"
    ), "the cap must keep MT whole and refuse every nuclear contig whole"
    monkeypatch.setattr(seqrepo_service, "MAX_WINDOW", 1000)
    capped = bound.get(f"/api/v1/seqrepo/1/sequence/{MT}", params={"start": 100, "end": 1101})
    assert capped.status_code == 422 and capped.json()["detail"]["error"] == "window_too_large"
    assert bound.get(f"/api/v1/seqrepo/1/sequence/{MT}", params={"start": 100, "end": 1100}).status_code == 200
    unbounded = bound.get(f"/api/v1/seqrepo/1/sequence/{MT}")
    assert unbounded.status_code == 422 and unbounded.json()["detail"]["error"] == "window_too_large"


def ref_lengths() -> dict[str, int]:
    from just_dna_format.vrs import REFGET_GRCh38_LENGTHS

    assert len(REFGET_GRCh38_LENGTHS) >= 25
    return REFGET_GRCh38_LENGTHS


@pytest.mark.parametrize(("start", "end"), [(10, 5), (16_000, 16_570), (0, 99_999)])
def test_an_interval_outside_the_sequence_is_a_422(bound: TestClient, start: int, end: int) -> None:
    response = bound.get(f"/api/v1/seqrepo/1/sequence/{MT}", params={"start": start, "end": end})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["error"] == "invalid_interval"


# ── what is served ───────────────────────────────────────────────────────────────────────────────────


def test_every_alias_of_a_sequence_names_it_and_the_metadata_lists_them_all(bound: TestClient) -> None:
    accession = REFGET_GRCh38["MT"]
    body = bound.get(f"/api/v1/seqrepo/1/metadata/{MT}").json()
    assert body["length"] == len(RCRS)
    assert body["aliases"][0] == MT, "vrs-python takes the first ga4gh: alias"
    assert set(body["aliases"]) == {MT, "refseq:NC_012920.1", "GRCh38:MT", "GRCh38:chrM"}
    for name in [*body["aliases"], accession, "NC_012920.1", "GRCh38:chrMT", "RefSeq:NC_012920.1"]:
        assert bound.get(f"/api/v1/seqrepo/1/metadata/{name}").json() == body, name
        got = bound.get(f"/api/v1/seqrepo/1/sequence/{name}", params={"start": 300, "end": 320})
        assert got.text == RCRS[300:320], name
    assert bound.get("/api/v1/seqrepo/1/ping").json() == {"status": "ok", "assembly": "GRCh38", "sequences": 25}


def test_every_primary_contigs_aliases_lead_back_to_it() -> None:
    """Over upstream's table, not ours: every alias of every primary resolves to its accession, and a
    RefSeq name is among them (the names come from the enricher's reader)."""
    assert len(REFGET_GRCh38) >= 25
    for chrom, accession in REFGET_GRCh38.items():
        names = seqrepo_service.aliases(accession)
        assert any(n.startswith("refseq:NC_") for n in names), chrom
        assert {seqrepo_service.accession_for(n) for n in names} == {accession}, chrom
        assert seqrepo_service.accession_for(f"GRCh38:chr{chrom}") == accession


def test_vrs_pythons_own_client_reads_the_metadata_it_expects(bound: TestClient) -> None:
    """`translate_sequence_identifier` filters `aliases` by namespace; `derive_refget_accession` takes the
    first `ga4gh:` one. Driven over the in-process app, since only the shape is in question here."""
    md = bound.get("/api/v1/seqrepo/1/metadata/NC_012920.1").json()
    assert [a.split("ga4gh:")[-1] for a in md["aliases"] if a.startswith("ga4gh:")] == [REFGET_GRCh38["MT"]]


def test_the_sdk_reads_all_three(bound: TestClient) -> None:
    sdk = RegistryClient("http://testserver", transport=sdk_transport(bound), check_version=False)
    assert sdk.seqrepo_ping()["sequences"] == 25
    assert sdk.seqrepo_metadata("refseq:NC_012920.1")["length"] == len(RCRS)
    assert sdk.seqrepo_sequence(MT, start=0, end=30) == RCRS[:30]
    with pytest.raises(RegistryError) as refused:
        sdk.seqrepo_sequence("GRCh38:Z", start=0, end=1)
    assert refused.value.status_code == 404 and refused.value.detail["error"] == "unknown_sequence"


# ── the acceptance test: seqrepo's own clients, over a real socket ──────────────────────────────────


class _Counting:
    """The app behind a counter of what the clients asked for."""

    def __init__(self, inner: object) -> None:
        self.inner = inner
        self.seen: list[tuple[str, dict[str, int]]] = []

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        if scope["type"] == "http":
            query = dict(p.split("=") for p in scope["query_string"].decode().split("&") if p)
            self.seen.append((scope["path"], {k: int(v) for k, v in query.items()}))
        await self.inner(scope, receive, send)


@pytest.fixture
def served(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, _Counting, Path]]:
    """`(base url, counter, fasta)`: the app over a loopback socket, on the fixture FASTA or the real one."""
    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    fasta = request.param if isinstance(getattr(request, "param", None), Path) else None
    if fasta is None:
        fasta = tmp_path / "ref" / "rcrs.fna"
        _mt_fasta(fasta)
    app = _Counting(create_app(_settings(tmp_path, fasta, rate_limit_enabled=False)))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    # `log_config=None`: uvicorn's default config would reconfigure the process-wide `uvicorn*` loggers,
    # which `test_logging` and `test_log_file` read after this file in one process.
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, lifespan="on"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        assert time.monotonic() < deadline, "the test server did not start"
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}/api/v1/seqrepo", app, fasta
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def _repeat_indels(read: object, chrom: str, lo: int, hi: int, per_kind: int = 2) -> list[tuple[str, int, str, str]]:
    """One-unit deletions and insertions at homopolymer and dinucleotide runs read off the reference, so
    every allele is ambiguous and normalization has to read around it to place it."""
    seq = read(chrom, lo, hi)
    found = []
    for pattern in (r"A{5,}|C{5,}|G{5,}|T{5,}", r"(?:CA){4,}|(?:TG){4,}|(?:AT){4,}"):
        for m in list(re.finditer(pattern, seq))[:per_kind]:
            if m.start() == 0:
                continue
            unit = m.group(0)[:2] if m.group(0)[0] != m.group(0)[1] else m.group(0)[0]
            anchor, pos = seq[m.start() - 1], lo + m.start()  # 1-based position of the anchor base
            found += [(chrom, pos, anchor + unit, anchor), (chrom, pos, anchor, anchor + unit)]
    assert len(found) >= 4, (chrom, lo, hi, found)
    return found


def _raw_normalize(dp: object, chrom: str, pos: int, ref: str, alt: str) -> str:
    allele = models.Allele(
        location=models.SequenceLocation(
            sequenceReference=models.SequenceReference(refgetAccession=refget_accession(chrom)),
            start=pos - 1, end=pos - 1 + len(ref),
        ),
        state=models.LiteralSequenceExpression(sequence=alt),
    )
    return ga4gh_identify(normalize(allele, data_proxy=dp))


def _mints_the_same_over_http(base: str, app: _Counting, fasta: Path, indels: list) -> dict[str, int]:
    """The acceptance: upstream's minter over `seqrepo+http://` and vrs-python's raw `normalize` over its
    REST proxy mint, for every indel, the id upstream's minter mints from the FASTA directly. Returns the
    most requests one indel cost each client, for the rate's sizing."""
    local = VrsMinter(sequences=SequenceProxy(uri=f"fasta+file://{fasta}"))
    with answer_run(False):  # upstream's answer store would answer a seqrepo read without asking us
        expected = [local.mint(*indel) for indel in indels]
        assert all(how == "normalized" and vrs_id for vrs_id, how in expected), expected
        worst = {"minter": 0, "raw": 0}
        for indel, (vrs_id, _) in zip(indels, expected, strict=True):
            before = len(app.seen)
            minter = VrsMinter(sequences=SequenceProxy(uri=f"seqrepo+{base}"), offline=False)
            assert minter.mint(*indel) == (vrs_id, "normalized"), indel
            worst["minter"] = max(worst["minter"], len(app.seen) - before)
            before = len(app.seen)
            assert _raw_normalize(SeqRepoRESTDataProxy(base), *indel) == vrs_id, indel
            worst["raw"] = max(worst["raw"], len(app.seen) - before)
    reads = [q for path, q in app.seen if "/sequence/" in path]
    assert reads, "the clients read through the server"
    assert all("start" in q and "end" in q for q in reads), "no client asked for an unbounded sequence"
    assert max(q["end"] - q["start"] for q in reads) <= seqrepo_service.MAX_WINDOW
    return worst


def test_seqrepos_own_clients_mint_through_the_registry_what_the_fasta_mints(
    served: tuple[str, _Counting, Path],
) -> None:
    base, app, fasta = served
    assert create_dataproxy(f"seqrepo+{base}") is not None  # the ping a client sends on construction
    reader = SequenceProxy(uri=f"fasta+file://{fasta}").proxy()
    indels = _repeat_indels(
        lambda c, lo, hi: reader.get_sequence(f"ga4gh:{refget_accession(c)}", lo, hi), "MT", 0, len(RCRS)
    )
    _sized_for(_mints_the_same_over_http(base, app, fasta, indels))


def _sized_for(worst: dict[str, int]) -> None:
    """What the `sequence` bucket was sized from: upstream's minter reads one window per indel (with the
    ping and the metadata a fresh run adds), and an hour's bucket carries at least 500 indels through the
    chattiest client, vrs-python's raw `normalize`, at the worst cost seen here."""
    assert worst["minter"] <= 3, worst
    assert worst["raw"] * 500 <= Settings.model_fields["rate_sequence_per_hour"].default, worst


def _real_bound() -> bool:
    return _REAL_FASTA.is_file() and ref.reference_state(Settings(reference_fasta=_REAL_FASTA)).state == "bound"


@pytest.mark.skipif(not _real_bound(), reason="needs this machine's bound NCBI GRCh38 FASTA")
@pytest.mark.parametrize("served", [_REAL_FASTA], indirect=True)
def test_nuclear_repeat_indels_mint_the_same_through_the_registry_on_the_real_fasta(
    served: tuple[str, _Counting, Path],
) -> None:
    """The NCBI file soft-masks repeats in lowercase. Upstream's reader uppercases and so does this route,
    which is what keeps vrs-python's raw `normalize` (which does not) on the same id."""
    base, app, fasta = served
    reader = SequenceProxy(uri=f"fasta+file://{fasta}").proxy()

    def read(chrom: str, lo: int, hi: int) -> str:
        return reader.get_sequence(f"ga4gh:{refget_accession(chrom)}", lo, hi)

    indels = [
        *_repeat_indels(read, "1", 1_000_000, 1_020_000),
        *_repeat_indels(read, "7", 117_550_000, 117_570_000),
        *_repeat_indels(read, "X", 1_000_000, 1_020_000),
    ]
    _sized_for(_mints_the_same_over_http(base, app, fasta, indels))


def test_the_public_refseq_table_is_the_one_the_fasta_reader_names_contigs_by() -> None:
    """0.39 (D9): the routes name contigs by the format's public `REFSEQ_GRCh38`; the enricher's FASTA reader still
    reads its private copy, so the two are held equal, all 25 primaries."""
    from just_dna_enricher._refseq import GRCH38_ACCESSIONS
    from just_dna_format.vrs import REFSEQ_GRCh38

    assert len(REFSEQ_GRCh38) >= 25 and dict(REFSEQ_GRCh38) == dict(GRCH38_ACCESSIONS)
