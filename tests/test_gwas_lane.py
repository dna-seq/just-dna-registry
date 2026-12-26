"""The GWAS Catalog lane and what runs on it (0.44, upstream RM607, RM608, RM609).

The lane is upstream's own slice through its own builder, and the summary-statistics host is a real client on a mock
transport, so what is read here is what those packages really return."""

import gzip
import io
import json
import tarfile
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from gwas_slice import GENE, RSID, build_lane, needs_slice
from huggingface_hub.errors import HfHubHTTPError, RepositoryNotFoundError
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _VARIANTS,
    _app,
    _parts,
    no_network,
    pinned_environment,
)
from typer.testing import CliRunner

from just_dna_registry import client_cli
from just_dna_registry.api.routers import publish as publish_router
from just_dna_registry.config import Settings
from just_dna_registry.services import enrich, lanes, passes
from just_dna_registry.specfiles import DERIVED_DIR, DERIVED_REPORT_FILE, DRAFT_REPORT_FILE

_DERIVED = "/api/v1/modules/just-dna-seq/coronary/derived"
_LANE_VAR = "JUST_DNA_GWAS_CATALOG_CACHE"
_MODULE_RSIDS = {line.split(",")[0] for line in _VARIANTS.splitlines()[1:]}


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    built = build_lane(tmp_path / "release")
    monkeypatch.setenv(_LANE_VAR, str(built))
    return built


def _members(blob: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def _hfe_variants() -> str:
    """The suite's own spec with one of its rsIDs replaced by one the slice holds associations for."""
    return _VARIANTS.replace(min(_MODULE_RSIDS), RSID)


# ── the keyed lookup ───────────────────────────────────────────────────────────


@needs_slice
def test_both_tables_answer_an_rsid_whatever_they_call_the_column(lane: Path) -> None:
    """Upstream spells it `linked_rsid` and `rs_id`; the caller asks `rsid`, as of every lane."""
    from just_dna_enricher.gwas_catalog import open_gwas_catalog, read_associations

    settings = Settings(gwas_catalog_cache=lane)
    _, tables = lanes.lane_tables("gwas_catalog", settings)
    assert {t["table"]: "rsid" in t["keys"] for t in tables} == {"associations": True, "genomic-contexts": True}
    found = lanes.lookup("gwas_catalog", "associations", {"rsid": ["RS1800562"]}, settings)
    upstreams = read_associations(open_gwas_catalog(lane), [RSID])[RSID]
    assert upstreams and {r["association_id"] for r in found.rows} == {r["association_id"] for r in upstreams}
    assert found.release == "gwas_catalog_2026-11-19" and "rsID" in found.compares["rsid"]
    contexts = lanes.lookup("gwas_catalog", "genomic-contexts", {"rsid": [RSID], "gene": [GENE]}, settings)
    assert {(r["rs_id"], r["gene"]) for r in contexts.rows} == {(RSID, GENE)}


def test_the_eqtl_lanes_tables_can_all_be_asked(tmp_path, monkeypatch) -> None:
    """`gtex_eqtl` (upstream RM555) keys its tested genes by `gene_id`, with a `tss` and no position to pair a chrom with."""
    import polars as pl

    data = tmp_path / "gtex" / "data"
    data.mkdir(parents=True)
    pl.DataFrame({"gene_id": ["ENSG1.4", "ENSG2.16"], "tissue": ["Liver"] * 2, "chrom": ["1"] * 2, "tss": [10, 20]}).write_parquet(data / "tested_genes.parquet")
    pl.DataFrame({"chrom": ["1"], "start": [15], "ref": ["A"], "alt": ["G"]}).write_parquet(data / "tested_variants.parquet")
    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {"gtex_eqtl": tmp_path / "gtex"})
    _, tables = lanes.lane_tables("gtex_eqtl", Settings())
    assert {t["table"]: t["keys"] for t in tables} == {"tested_genes": ["gene_id"], "tested_variants": ["chrom", "start"]}
    # GTEx stores a versioned id: asked whole, the plain one found nothing and read as a gene with no eQTL.
    from just_dna_enricher.key_compare import lane_compare

    declared = lane_compare("gtex_eqtl", "tested_genes", "gene_id")
    for asked in ("ENSG2", "ensg2", "ENSG2.16", "ENSG2.3"):
        found = lanes.lookup("gtex_eqtl", "tested_genes", {"gene_id": [asked]}, Settings())
        assert [r["tss"] for r in found.rows] == [20], asked
        assert found.compares["gene_id"] == declared.described, "upstream's reader matches these words byte for byte"
    assert lanes.lookup("gtex_eqtl", "tested_genes", {"gene_id": ["ENSG"]}, Settings()).rows == []


def _traits(tmp_path, monkeypatch, cells: list) -> None:
    import polars as pl

    data = tmp_path / "gwas" / "data"
    data.mkdir(parents=True)
    kind = pl.List(pl.Struct({"efo_id": pl.String, "efo_trait": pl.String}))
    frame = pl.DataFrame({
        "association_id": list(range(len(cells))), "linked_rsid": ["rs1", *["rs2"] * (len(cells) - 1)],
        "efo_traits": pl.Series([c if c is None else [{"efo_id": i, "efo_trait": "t"} for i in c] for c in cells], dtype=kind),
    })
    frame.write_parquet(data / "associations.parquet")
    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {"gwas_catalog": tmp_path / "gwas"})


def test_a_trait_is_asked_by_its_ontology_id_inside_each_cell(tmp_path, monkeypatch) -> None:
    """The cell is a list of structs, which a compare of the whole cell never matches: that reads as no association."""
    import polars as pl
    from just_dna_enricher.key_compare import lane_compare

    cells = [["EFO_0004611", "OBA_1"], ["efo:0004611"], ["EFO_00046110"], [], None, ["OBA_1"], [None]]
    _traits(tmp_path, monkeypatch, cells)
    declared = lane_compare("gwas_catalog", "associations", "efo_traits")
    rows = pl.read_parquet(tmp_path / "gwas" / "data" / "associations.parquet").to_dicts()
    for asked in (["EFO:0004611"], ["efo_0004611"], ["OBA:1", "EFO:00046110"], ["EFO:9"]):
        found = lanes.lookup("gwas_catalog", "associations", {"efo_traits": asked}, Settings())
        want = {declared.key(a) for a in asked}
        assert [r["association_id"] for r in found.rows] == [
            r["association_id"] for r in rows if want & set(declared.members(r["efo_traits"]))
        ], asked
        assert found.compares == {"efo_traits": declared.described}
    both = lanes.lookup("gwas_catalog", "associations", {"efo_traits": ["EFO:0004611"], "rsid": ["rs2"]}, Settings())
    assert [r["association_id"] for r in both.rows] == [1]
    _, tables = lanes.lane_tables("gwas_catalog", Settings())
    assert "efo_traits" in tables[0]["keys"]


def test_every_compare_upstream_gives_a_rule_of_its_own_is_asked_of_upstream() -> None:
    """A new one matched whole and exact would answer nothing, which reads as nothing found."""
    from just_dna_enricher.key_compare import KEY_COMPARES, KeyCompare

    own = {
        (lane, table, column) for lane, tables in KEY_COMPARES.items() for table, columns in tables.items()
        for column, compare in columns.items() if lanes._reads_cells_itself(compare)
    }
    assert {("gtex_eqtl", "significant", "gene_id"), ("gwas_catalog", "associations", "efo_traits")} <= own
    declared = [c for tables in KEY_COMPARES.values() for columns in tables.values() for c in columns.values()]
    assert len(declared) >= 40
    for compare in declared:
        translated = compare.cell_exact or compare.fold or compare.separator is not None
        assert lanes._reads_cells_itself(compare) or (translated and (type(compare) is KeyCompare or compare.cell_exact))


@pytest.mark.parametrize(
    ("error", "status", "code"), [(RepositoryNotFoundError, 404, "lane_not_available"), (HfHubHTTPError, 503, "lane_unreachable")]
)
def test_a_lane_registered_before_it_is_published_is_not_a_500(tmp_path, monkeypatch, error, status: int, code: str) -> None:
    """The hub answers 401 for a repo that does not exist, which reached the caller as a traceback."""
    def refuse(repo: str):
        raise error("no", response=httpx.Response(status, request=httpx.Request("GET", "https://huggingface.co")))

    monkeypatch.setattr(lanes, "_remote_files", refuse)
    client = _app(tmp_path)
    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {})
    for answered in (
        client.get("/api/v1/lanes/gwas_catalog"),
        client.post("/api/v1/lanes/gwas_catalog/associations", json={"keys": {"rsid": [RSID]}}),
    ):
        assert answered.status_code == status and answered.json()["detail"]["error"] == code, answered.text


@needs_slice
def test_the_pass_reads_the_copy_the_setting_names(tmp_path, lane: Path, monkeypatch) -> None:
    """`serve` exports no lane variable, so through the preview a box that set only `REGISTRY_GWAS_CATALOG_CACHE` ran
    the pass against no lane. The setting is handed over since `enrich_gwas` takes it (upstream RM608)."""
    monkeypatch.delenv(_LANE_VAR)
    resp = _app(tmp_path, gwas_catalog_cache=lane).post(
        _DERIVED, params={"passes": "gwas"}, files=_parts(variants=_hfe_variants()), headers=_AUTH
    )
    outcome = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "ran" and "trails the live Catalog" in outcome["detail"], outcome


# ── the `gwas` pass, offline ───────────────────────────────────────────────────


@needs_slice
def test_an_offline_gwas_pass_answers_from_the_lane_and_says_it_trails(tmp_path, lane: Path) -> None:
    resp = _app(tmp_path).post(_DERIVED, params={"passes": "gwas"}, files=_parts(variants=_hfe_variants()), headers=_AUTH)
    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    outcome = json.loads(members[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "ran" and "trails the live Catalog" in outcome["detail"], outcome
    assert f"{RSID},".encode() in members[f"{DERIVED_DIR}/gwas_effects.csv"]


def test_an_offline_gwas_pass_says_which_of_its_two_reasons_and_never_the_folder(tmp_path, monkeypatch) -> None:
    """No lane here, and a lane that cannot answer, are two reasons; the second one's sentence names the folder."""
    absent, broken = tmp_path / "absent", tmp_path / "broken"
    (broken / "data").mkdir(parents=True)
    for name in ("associations", "genomic-contexts"):
        (broken / "data" / f"{name}.parquet").write_bytes(b"not parquet")
    said = {}
    for kind, where in (("absent", absent), ("broken", broken)):
        monkeypatch.setenv(_LANE_VAR, str(where))
        resp = _app(tmp_path / kind, gwas_catalog_cache=where).post(
            _DERIVED, params={"passes": "gwas"}, files=_parts(), headers=_AUTH
        )
        outcome = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"][0]
        assert outcome["status"] == "skipped" and "offline=false" in outcome["detail"], outcome
        assert str(tmp_path) not in _members(resp.content)[DERIVED_REPORT_FILE].decode(), outcome
        said[kind] = outcome["detail"]
    assert "no local GWAS Catalog lane" in said["absent"] and "cannot answer" in said["broken"]


# ── drafting from a gene or a trait ────────────────────────────────────────────


def _draft(client, **params):
    spec = _parts()
    return client.post("/api/v1/drafts", params={"source": "gwas", **params}, files=[p for p in spec if "module_spec" in p[1][0]], headers=_AUTH)


@needs_slice
def test_a_gene_drafts_stubs_and_the_effects_beside_them(tmp_path, lane: Path, capsys) -> None:
    client = _app(tmp_path, gwas_catalog_cache=lane)
    resp = _draft(client, gene=GENE)
    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    report = json.loads(members[DRAFT_REPORT_FILE])
    assert {t["csv"]: t["added"] for t in report["tables"]} == {"variants.csv": len(report["gwas_effects"]["drawn"])}
    assert set(report["gwas_effects"]["drawn"]) >= {RSID} and report["gwas_effects"]["rows"] >= 1
    assert report["gwas_effects"]["error"] is None and report["gwas_effects"]["dataset"] == "gwas_catalog_2026-11-19"
    assert members["gwas_effects.csv"].count(b"\n") == report["gwas_effects"]["rows"] + 1
    assert report["needs_curation"] == ["variants.csv"] and report["lanes_read"] == ["gwas_catalog"]
    assert any("placeholder" in w for w in report["warnings"]), "the drafter's own notes reach the caller"
    assert str(tmp_path) not in json.dumps(report)
    client_cli._echo_draft(report, dry_run=False)
    assert f"gwas_effects.csv: {report['gwas_effects']['rows']} row(s) in the table" in capsys.readouterr().out


@needs_slice
def test_a_dry_run_never_reads_as_no_effects(tmp_path, lane: Path, capsys) -> None:
    report = json.loads(_members(_draft(_app(tmp_path, gwas_catalog_cache=lane), gene=GENE, dry_run=True).content)[DRAFT_REPORT_FILE])
    assert report["gwas_effects"]["rows"] is None and report["gwas_effects"]["drawn"]
    client_cli._echo_draft(report, dry_run=True)
    assert "gwas_effects.csv: not asked for" in capsys.readouterr().out


@pytest.mark.parametrize("params", [{}, {"gene": ["HFE", "APOE"]}, {"gene": "HFE", "trait": "EFO_0004611"}])
def test_one_gene_or_one_trait(tmp_path, params: dict) -> None:
    refused = _draft(_app(tmp_path), **params)
    assert refused.status_code == 422 and refused.json()["detail"]["error"] == "gene_count", refused.text


def test_a_draft_no_larger_than_this_server_can_check(tmp_path) -> None:
    refused = _draft(_app(tmp_path, enrich_max_variants=10), gene="HFE", max_variants=11)
    assert refused.status_code == 422 and refused.json()["detail"]["error"] == "max_variants_over_limit", refused.text


@needs_slice
def test_over_the_limit_nothing_is_drafted_and_the_count_is_said(tmp_path) -> None:
    two = build_lane(tmp_path / "release", also_inside=("rs1799945",))
    refused = _draft(_app(tmp_path, gwas_catalog_cache=two), gene=GENE, max_variants=1)
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert detail["error"] == "draft_failed" and detail["errors"][0].startswith("2 variant(s)") and "nothing was written" in detail["errors"][0], detail


@needs_slice
def test_a_p_value_filter_says_what_it_left_out(tmp_path, lane: Path) -> None:
    drafted = _draft(_app(tmp_path, gwas_catalog_cache=lane), gene=GENE, max_p=1e-300)
    assert drafted.status_code == 200, drafted.text
    report = json.loads(_members(drafted.content)[DRAFT_REPORT_FILE])
    assert not report["gwas_effects"]["drawn"] and any("above --max-p" in w for w in report["warnings"])


# ── named studies' summary statistics ──────────────────────────────────────────

_STUDY, _DOWN = "GCST90000001", "GCST90000002"
_HEADER = "chromosome\tbase_pair_location\teffect_allele\tother_allele\tbeta\tstandard_error\teffect_allele_frequency\tp_value\trsid\n"


def _ssf(rows: list[tuple]) -> bytes:
    return gzip.compress((_HEADER + "".join("\t".join(map(str, r)) + "\n" for r in rows)).encode())


def _host(body: bytes):
    def answer(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if _DOWN in url:
            return httpx.Response(404)
        if url.endswith(f"/studies/{_STUDY}"):
            return httpx.Response(200, json={
                "accession_id": _STUDY, "terms_of_license": "https://creativecommons.org/publicdomain/zero/1.0/",
                "full_summary_stats": f"https://ftp.test/{_STUDY}",
            })
        if url.endswith("/harmonised/"):
            return httpx.Response(200, text=f'<a href="{_STUDY}.h.tsv.gz">x</a>')
        return httpx.Response(200, content=body, headers={"Content-Length": str(len(body))})

    return httpx.MockTransport(answer)


@pytest.fixture
def ebi(monkeypatch: pytest.MonkeyPatch):
    """Upstream's real client on a host holding one readable study and one that is not there."""
    from just_dna_enricher import gwas_sumstats

    built: list = []
    real = gwas_sumstats.SummaryStatsClient

    def hold(rows: list[tuple]) -> list:
        def make(**kw):
            built.append(real(transport=_host(_ssf(rows)), **kw))
            return built[-1]
        monkeypatch.setattr(gwas_sumstats, "SummaryStatsClient", make)
        return built

    return hold


def _placed() -> tuple[str, str, str, str]:
    header, row = (line.split(",") for line in _VARIANTS.splitlines()[:2])
    cells = dict(zip(header, row, strict=False))
    return cells["chrom"], cells["start"], cells["ref"], cells["alts"]


def _stats(tmp_path, client=None, **params):
    asked = {"passes": "gwas-summary-stats", "offline": "false", **params}
    return (client or _app(tmp_path)).post(_DERIVED, params=asked, files=_parts(), headers=_AUTH)


def test_a_null_result_is_a_row_and_an_unread_study_is_said_beside_it(tmp_path, ebi) -> None:
    chrom, start, ref, alt = _placed()
    clients = ebi([(chrom, start, alt, ref, 0.001, 0.02, 0.3, 0.97, "rs1")])
    resp = _stats(tmp_path, study=[_STUDY, _DOWN])
    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    outcome = json.loads(members[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "ran" and "1 of 2 study(ies) read, 1 variant test(s) found" in outcome["detail"], outcome
    assert f"{_DOWN} could not be read, so nothing is known" in outcome["detail"]
    table = members[f"{DERIVED_DIR}/gwas_summary_stats.csv"].decode()
    assert _STUDY in table and "0.97" in table and _DOWN not in table
    assert clients[0]._client is None, "a client we built is closed"


def test_a_study_nobody_could_read_never_reads_as_ran(tmp_path, ebi) -> None:
    ebi([])
    outcome = json.loads(_members(_stats(tmp_path, study=_DOWN).content)[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "failed" and "nothing is known" in outcome["detail"], outcome


def test_a_file_over_the_stream_limit_is_unread_not_empty(tmp_path, ebi, monkeypatch) -> None:
    import random

    noise = random.Random(7)
    ebi([(1, i, "A", "G", noise.random(), noise.random(), noise.random(), noise.random(), f"rs{i}") for i in range(40_000)])
    client = _app(tmp_path, gwas_summary_stats_max_stream_mb=1)
    outcome = json.loads(_members(_stats(tmp_path, client, study=_STUDY).content)[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "failed" and "max-stream-mb" in outcome["detail"], outcome


def test_concurrent_studies_wait_on_one_gate(tmp_path, ebi) -> None:
    clients = ebi([])
    for _ in range(2):
        passes._summary_stats(tmp_path, Settings(), False, [_STUDY])
    assert len(clients) == 2 and clients[0] is not clients[1] and clients[0].gate is clients[1].gate


def test_every_reason_a_study_is_unread_has_its_remedy_and_an_unknown_one_has_none() -> None:
    from just_dna_enricher.gwas_sumstats import SUMMARY_STATS_UNREAD_REASONS

    assert len(SUMMARY_STATS_UNREAD_REASONS) >= 6 and set(passes.UNREAD_REMEDY) == SUMMARY_STATS_UNREAD_REASONS
    said, status = passes._unread_studies(SimpleNamespace(unread={"GCST1": "why"}, unread_reasons={"GCST1": "a_new_one"}), 1)
    assert status == "failed" and said.endswith("variants: why")
    for reasons, expected in (({"A": "unreachable"}, "unavailable"), ({"A": "retired"}, "retired"),
                              ({"A": "unreachable", "B": "mismatch"}, "failed")):
        assert passes._unread_studies(SimpleNamespace(unread=dict.fromkeys(reasons, "x"), unread_reasons=reasons), 2)[1] == expected


def test_a_study_past_the_requests_time_is_unread_and_says_what_to_do(tmp_path, ebi) -> None:
    """Upstream's own limit is an hour, and this worker holds the one enrichment permit until it ends."""
    ebi([])
    (tmp_path / "module_spec.yaml").write_bytes(next(p[1][1] for p in _parts() if p[1][0] == "module_spec.yaml").replace(b"  namespace: not-yours\n", b""))
    (tmp_path / "variants.csv").write_text(_many(1))
    (tmp_path / "resolution.csv").write_text(
        "variant_key,rsid,chrom,start,ref,alts,genome_build,locus_index,source,status\nrs1,rs1,1,100,A,G,GRCh38,0,ensembl-rest,resolved\n"
    )
    nobody_waits = passes.RunLimit.within(60)
    nobody_waits.stop.set()
    stopped = passes._summary_stats(tmp_path, Settings(), False, [_STUDY], nobody_waits)
    assert stopped.status == "failed" and "re-run, or read it with" in stopped.detail, stopped
    late = passes._summary_stats(tmp_path, Settings(), False, [_STUDY], passes.RunLimit.within(0))
    assert late.status == "skipped" and "used all of its time" in late.detail, late


def test_a_request_that_times_out_tells_its_worker_to_stop(tmp_path, monkeypatch) -> None:
    told: list[bool] = []

    def worker(*, limit, **_):
        assert 0 < limit.remaining < 0.5, "less than the request's own time, so what was read can be packed"
        told.append(limit.stop.wait(20))

    monkeypatch.setattr(publish_router.derived_service, "build_derived_tree", worker)
    resp = _app(tmp_path, enrich_timeout_seconds=0.5).post(_DERIVED, files=_parts(), headers=_AUTH)
    assert resp.status_code == 504, resp.text
    for _ in range(100):
        if told:
            break
        time.sleep(0.05)
    assert told == [True]


def test_a_study_asked_beside_others_may_fit_alone() -> None:
    """The studies share one time and one size limit, so what failed among five can be read alone; alone, it cannot."""
    for reason in ("time_limit", "too_large"):
        result = SimpleNamespace(unread={"GCST1": "why"}, unread_reasons={"GCST1": reason})
        alone, among = passes._unread_studies(result, 1)[0], passes._unread_studies(result, 5)[0]
        assert "own command" in alone and "alone" not in alone and "fewer" not in alone
        assert "fewer" in among or "this one alone" in among


def test_the_requests_time_and_its_stop_reach_upstreams_reader(tmp_path, monkeypatch) -> None:
    """Through the route: without them upstream's own hour applies, under the one enrichment permit."""
    from just_dna_enricher import gwas_sumstats

    asked: dict = {}

    def reader(*_, **kw):
        asked.update(kw)
        raise gwas_sumstats.SummaryStatsError("read no further")

    built: list[passes.RunLimit] = []
    real = passes.RunLimit.within
    monkeypatch.setattr(gwas_sumstats, "enrich_gwas_summary_stats", reader)
    monkeypatch.setattr(passes.RunLimit, "within", lambda seconds: built.append(real(seconds)) or built[-1])
    resp = _stats(tmp_path, _app(tmp_path, enrich_timeout_seconds=90), study=_STUDY)
    assert resp.status_code == 200, resp.text
    [limit] = built
    assert asked["stop"] is limit.stop and 0 < asked["run_seconds"] == asked["study_seconds"] < 90


def test_the_pass_that_can_use_all_the_time_runs_last() -> None:
    assert passes.PASS_ORDER[-1] == "gwas-summary-stats"


def test_offline_the_studies_are_not_asked(tmp_path) -> None:
    outcome = json.loads(_members(_stats(tmp_path, study=_STUDY, offline="true").content)[DERIVED_REPORT_FILE])["passes"][0]
    assert outcome["status"] == "skipped" and "offline" in outcome["detail"]


@pytest.mark.parametrize(
    "params", [{}, {"study": "PMID1"}, {"study": _STUDY, "passes": "dosage"}], ids=["none", "not an accession", "no pass"]
)
def test_studies_and_the_pass_go_together(tmp_path, params: dict) -> None:
    client = _app(tmp_path, rate_enrich_per_hour=1)
    for _ in range(2):  # a refusal hands its token back
        refused = _stats(tmp_path, client, **params)
        assert refused.status_code == 422, refused.text
        assert refused.json()["detail"]["error"] == "summary_stats_needs_studies", refused.text


@pytest.mark.parametrize("over", [{"gwas_summary_stats_max_studies": 1}, {"gwas_summary_stats_max_lookups": 1}])
def test_a_request_too_large_for_one_permit_is_refused_before_it_is_charged(tmp_path, over: dict) -> None:
    client = _app(tmp_path, rate_enrich_per_hour=1, **over)
    for _ in range(2):
        refused = _stats(tmp_path, client, study=[_STUDY, _DOWN])
        assert refused.status_code == 422 and refused.json()["detail"]["error"] == "summary_stats_too_large", refused.text
    assert not client.app.state.pace_ledger._entries


_BY_RSID = "rsid,genotype,weight,state,conclusion,gene,category\n"


def _many(n: int) -> str:
    return _BY_RSID + "".join(f"rs{i},A/G,0.1,risk,x,CYP2C19,p\n" for i in range(1, n + 1))


@pytest.mark.parametrize("hide", ["plain", "behind a log", "padded header", "another table", "bare CR"])
def test_the_limit_counts_every_variant_wherever_it_is_named(tmp_path, ebi, hide: str) -> None:
    """Counted off the first `variants.csv` alone, four of these ran 400 lookups under a limit of one."""
    ebi([])
    parts = _parts(variants=_many(400))
    if hide == "behind a log":
        parts = [("files", ("logs/variants.csv", _BY_RSID.encode(), "text/csv")), *parts]
    elif hide == "padded header":
        parts = _parts(variants=_many(400).replace("rsid,genotype", " rsid, genotype", 1))
    elif hide == "bare CR":
        parts = _parts(variants=_many(400).replace("\n", "\r"))
    elif hide == "another table":
        pharm = "rsid,genotype,drug,conclusion\n" + "".join(f"rs{i},A/G,warfarin,x\n" for i in range(1, 401))
        parts = [p for p in parts if p[1][0] == "module_spec.yaml"] + [("files", ("pharm_variants.csv", pharm.encode(), "text/csv"))]
    client = _app(tmp_path, gwas_summary_stats_max_lookups=1)
    refused = client.post(
        _DERIVED, params={"passes": "gwas-summary-stats", "study": _STUDY, "offline": "false"}, files=parts, headers=_AUTH
    )
    assert refused.status_code == 422 and refused.json()["detail"]["error"] == "summary_stats_too_large", refused.text
    assert "400 lookups" in refused.json()["detail"]["errors"][0] and not client.app.state.pace_ledger._entries


def test_a_table_placing_one_variant_at_many_positions_is_not_asked(tmp_path, ebi) -> None:
    clients = ebi([])
    (tmp_path / "module_spec.yaml").write_bytes(next(p[1][1] for p in _parts() if p[1][0] == "module_spec.yaml").replace(b"  namespace: not-yours\n", b""))
    (tmp_path / "variants.csv").write_text(_many(1))
    (tmp_path / "resolution.csv").write_text(
        "variant_key,rsid,chrom,start,ref,alts,genome_build,locus_index,source,status\n"
        + "".join(f"rs1,rs1,1,{100 + i},A,G,GRCh38,{i},ensembl-rest,resolved\n" for i in range(20))
    )
    outcome = passes._summary_stats(tmp_path, Settings(gwas_summary_stats_max_lookups=10), False, [_STUDY])
    assert outcome.status == "skipped" and "20 position(s)" in outcome.detail and not clients, outcome


def test_a_human_module_with_bare_cr_lines_is_read_online_as_offline(tmp_path) -> None:
    answers = [
        _app(tmp_path / o).post(_DERIVED, params={"offline": o}, files=_parts(variants=_VARIANTS.replace("\n", "\r")), headers=_AUTH)
        for o in ("true", "false")
    ]
    assert [a.status_code for a in answers] == [200, 200], [a.text[:200] for a in answers]


def test_the_charge_counts_each_study_and_each_lookup(tmp_path, ebi) -> None:
    ebi([])
    client = _app(tmp_path)
    assert _stats(tmp_path, client, study=[_STUDY, _DOWN]).status_code == 200
    spent = {up: e.spent for (_, up), e in client.app.state.pace_ledger._entries.items()}
    assert spent == {"gwas_catalog": 2 * (passes.STUDY_REQUESTS + len(_MODULE_RSIDS))}


@needs_slice
def test_a_lane_that_cannot_be_read_is_refused_without_naming_its_folder(tmp_path, lane: Path) -> None:
    (lane / "data" / "genomic-contexts.parquet").write_bytes(b"not parquet")
    refused = _draft(_app(tmp_path, gwas_catalog_cache=lane), gene=GENE)
    assert refused.status_code == 422 and str(tmp_path) not in refused.text, refused.text


@needs_slice
def test_a_table_nobody_can_decode_is_the_callers_to_fix(tmp_path, lane: Path) -> None:
    files = [p for p in _parts() if p[1][0] == "module_spec.yaml"] + [("files", ("variants.csv", b"rsid\n\xff\xfe", "text/csv"))]
    refused = _app(tmp_path, gwas_catalog_cache=lane).post(
        "/api/v1/drafts", params={"source": "gwas", "gene": GENE}, files=files, headers=_AUTH
    )
    assert refused.status_code == 422, refused.text


@needs_slice
def test_the_default_limit_is_never_over_the_servers_own(tmp_path) -> None:
    from just_dna_enricher.gwas_draft import DEFAULT_MAX_VARIANTS

    from just_dna_registry.services.drafting import DEFAULT_GWAS_VARIANTS

    two = build_lane(tmp_path / "release", also_inside=("rs1799945",))
    assert _draft(_app(tmp_path, gwas_catalog_cache=two, enrich_max_variants=1), gene=GENE).status_code == 422
    assert DEFAULT_GWAS_VARIANTS == DEFAULT_MAX_VARIANTS


# ── what the client says ───────────────────────────────────────────────────────


def test_the_cli_prints_what_a_pass_that_ran_could_not_learn(tmp_path, monkeypatch) -> None:
    """Through 0.43 only a pass that had not run was printed, so a study left unread behind a `ran` was silent."""
    blob = io.BytesIO()
    report = json.dumps({"passes": [{"command": "gwas-summary-stats", "status": "ran", "detail": f"{_DOWN} could not be read"}]}).encode()
    with tarfile.open(fileobj=blob, mode="w:gz") as tar:
        entry = tarfile.TarInfo(DERIVED_REPORT_FILE)
        entry.size = len(report)
        tar.addfile(entry, io.BytesIO(report))
    asked = {}

    class Fake:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def derived(self, *args, **kwargs):
            asked.update(kwargs)
            return blob.getvalue()

    monkeypatch.setattr(client_cli, "_client", lambda *a, **kw: Fake())
    said = CliRunner().invoke(client_cli.app, [
        "derived", "ns", "name", str(tmp_path), "--pass", "gwas-summary-stats", "--online", "--study", _DOWN, "--token", "t",
    ])
    assert said.exit_code == 0, said.output
    assert "could not be read" in said.output and asked["study"] == [_DOWN]


def test_one_supplement_cannot_spend_a_whole_request() -> None:
    enrich.close_lookup_clients()
    try:
        settings = Settings(literature_supplement_seconds=50)
        assert enrich.shared_lookup_clients(settings).europepmc.supplement_seconds == 50
        assert Settings().literature_supplement_seconds < Settings().enrich_timeout_seconds / 2
    finally:
        enrich.close_lookup_clients()
