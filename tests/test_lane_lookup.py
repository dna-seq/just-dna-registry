"""Keyed lane lookups (0.30): every lane's rows by identifier keys, local or from the published repo.

Local reads run against this machine's real snapshots where present, with the socket tripwire armed; the
remote branch is driven by pointing the repo listing at local files, so its bounds are tested with no
network."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from just_dna_enricher.caches import CACHE_LANES
from sdk_transport import sdk_transport
from test_preflight_api import no_network, pinned_environment  # noqa: F401 — autouse fixtures

from just_dna_registry.api.app import create_app
from just_dna_registry.client import RegistryClient, RegistryError
from just_dna_registry.client_cli import _lane_release_line, _lane_terms_lines
from just_dna_registry.config import Settings
from just_dna_registry.proxy_coverage import EXEMPT_LANES
from just_dna_registry.services import lanes

#: The snapshots this run was given (whale's suite passes its own copy); through 0.39.1 a path only october had.
_CACHE = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache")


def _client(tmp_path: Path, **over) -> TestClient:
    return TestClient(create_app(Settings(db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "a", **over)))


@pytest.mark.skipif(not (_CACHE / "gnomad_constraint").is_dir(), reason="needs this machine's constraint snapshot")
def test_a_local_lane_answers_by_key_with_no_egress(tmp_path) -> None:
    client = _client(tmp_path, constraint_cache=_CACHE / "gnomad_constraint")
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client), check_version=False)
    tables = sdk.lane_tables("constraint")
    assert tables["served_from"] == "local" and "gene" in tables["tables"][0]["keys"]
    found = sdk.lane_rows("constraint", "gnomad_constraint", {"gene": ["LPA", "APOB"]})
    assert found["served_from"] == "local" and {r["gene"] for r in found["rows"]} == {"LPA", "APOB"}
    assert found["truncated"] is False


@pytest.mark.parametrize(
    ("keys", "code"),
    [({}, "lane_needs_keys"), ({"category": ["x"]}, "unknown_key"), ({"chrom": ["1"]}, "position_needs_both")],
)
def test_nothing_enumerates_a_lane(tmp_path, keys: dict, code: str) -> None:
    resp = _client(tmp_path).post("/api/v1/lanes/constraint/gnomad_constraint", json={"keys": keys})
    assert resp.status_code == 422 and resp.json()["detail"]["error"] == code, resp.text


def test_keys_are_bounded_per_request(tmp_path) -> None:
    resp = _client(tmp_path, lane_max_keys=2).post(
        "/api/v1/lanes/constraint/gnomad_constraint", json={"keys": {"gene": ["A", "B", "C"]}}
    )
    assert resp.status_code == 422 and resp.json()["detail"]["error"] == "too_many_keys"


def test_an_unknown_lane_is_a_404(tmp_path) -> None:
    sdk = RegistryClient("http://testserver", transport=sdk_transport(_client(tmp_path)), check_version=False)
    with pytest.raises(RegistryError) as refused:
        sdk.lane_rows("no_such_lane", "t", {"gene": ["X"]})
    assert refused.value.status_code == 404


_SHA = "e26f5739219002c97a92319b623b497574c342a5"


def _fake_remote(
    tmp_path: Path, monkeypatch, *, size: int, lane: str = "alphagenome_avi", release: str | None = None
) -> list[str]:
    """The remote branch with the hub swapped for local files: the lane is not held, its repo lists them at
    one commit, with `release` as the repo's `release.json` text when given. Returns the repos listed, one
    entry per listing, so a test can count how often a request resolved the head."""
    import polars as pl

    data = tmp_path / "hub"
    data.mkdir(exist_ok=True)
    for chrom in ("21", "22"):
        pl.DataFrame({"chrom": [f"chr{chrom}"] * 3, "pos": [1, 2, 3], "ref": ["A", "C", "G"]}).write_parquet(
            data / f"avi-chr{chrom}.parquet"
        )
    release_file = None
    if release is not None:
        release_file = data / "release.json"
        release_file.write_text(release)
    listed: list[str] = []

    def listing(repo: str) -> lanes.RemoteListing:
        listed.append(repo)
        return lanes.RemoteListing(
            revision=_SHA, files=[(str(p), size) for p in sorted(data.glob("*.parquet"))],
            release_file=str(release_file) if release_file is not None else None,
        )

    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {lane: None})
    monkeypatch.setattr(lanes, "_repo", lambda name: f"just-dna-seq/{name}")
    monkeypatch.setattr(lanes, "_remote_files", listing)
    return listed


def test_a_lane_the_box_does_not_hold_is_read_from_its_repo_by_position(tmp_path, monkeypatch) -> None:
    _fake_remote(tmp_path, monkeypatch, size=10)
    found = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["22"], "start": [2]}, Settings())
    assert found.served_from == "remote:just-dna-seq/alphagenome_avi"
    assert found.rows == [{"chrom": "chr22", "pos": 2, "ref": "C"}]


def test_positions_match_as_pairs_never_as_a_cross_product(tmp_path, monkeypatch) -> None:
    """0.32.1: `chrom[i]` goes with `start[i]`. Asked for chr21:1 and chr22:3, the cross product also returned
    chr21:3 and chr22:1, rows nobody asked for. Unequal lengths keep the any-of-each meaning (v1 unchanged)."""
    _fake_remote(tmp_path, monkeypatch, size=10)
    paired = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["21", "chr22"], "start": [1, 3]}, Settings())
    assert {(r["chrom"], r["pos"]) for r in paired.rows} == {("chr21", 1), ("chr22", 3)}
    one_chrom = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["22"], "start": [1, 3]}, Settings())
    assert {(r["chrom"], r["pos"]) for r in one_chrom.rows} == {("chr22", 1), ("chr22", 3)}
    crossed = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["21", "22"], "start": [1, 2, 3]}, Settings())
    assert len(crossed.rows) == 6


def test_start_alone_is_a_key_only_where_the_table_has_no_chrom(tmp_path, monkeypatch) -> None:
    """S44: MITOMAP's mutation tables carry `start` and no `chrom`, every row being chrMT. Through 0.38.5 the listing
    offered `start` there and every lookup by it was refused; 0.38.6 stopped listing it; now it answers. A table
    that has a chrom still refuses `start` alone, and the listing and the lookup agree on both."""
    import polars as pl

    _fake_remote(tmp_path, monkeypatch, size=10)
    pl.DataFrame({
        "gene": ["MT-TL1", "MT-TL1", "MT-TK"], "allele": ["A3243G", "A3243T", "A8344G"], "start": [3243, 3243, 8344],
    }).write_parquet(tmp_path / "hub" / "mito.parquet")
    pl.DataFrame({"gene": ["MT-TK"], "pos": [8344]}).write_parquet(tmp_path / "hub" / "mitopos.parquet")
    _, tables = lanes.lane_tables("alphagenome_avi", Settings())
    keys = {t["table"]: t["keys"] for t in tables}
    assert set(keys) == {"avi", "mito", "mitopos"}
    assert set(keys["mito"]) == {"gene", "allele", "start"} and set(keys["mitopos"]) == {"gene", "start"}
    assert {"chrom", "start"} <= set(keys["avi"])

    def ask(table: str, **given) -> list[dict]:
        return lanes.lookup("alphagenome_avi", table, given, Settings()).rows

    assert {r["allele"] for r in ask("mito", start=[3243])} == {"A3243G", "A3243T"}
    assert {r["start"] for r in ask("mito", start=[3243, 8344])} == {3243, 8344}
    assert [r["allele"] for r in ask("mito", start=[3243, 8344], gene=["MT-TK"])] == ["A8344G"]
    assert [r["pos"] for r in ask("mitopos", start=[8344])] == [8344]
    for table, given, code in (
        ("avi", {"start": [2]}, "position_needs_both"),
        ("mito", {"chrom": ["MT"]}, "position_needs_both"),
        ("mito", {"chrom": ["MT"], "start": [3243]}, "unknown_key"),
    ):
        with pytest.raises(lanes.LaneLookupError) as refused:
            ask(table, **given)
        assert refused.value.code == code, (table, given)


def test_a_lane_read_by_gene_alone_refuses_a_start_rather_than_ignoring_it(tmp_path, monkeypatch) -> None:
    """The JSON and CSV lanes filter by gene and read no other key, so `start` beside a gene must not pass unread."""
    _fake_remote(tmp_path, monkeypatch, size=10)
    small = tmp_path / "loci.json"
    small.write_text('[{"gene": "HTT", "start": 5}]')
    table = lanes.LaneTable("loci", [str(small)], [1], "json")
    source = lanes.LaneSource("local", {"loci": table}, None, False, None)
    monkeypatch.setattr(lanes, "lane_source", lambda lane, settings: source)
    assert len(lanes.lookup("strchive", "loci", {"gene": ["HTT"]}, Settings()).rows) == 1
    with pytest.raises(lanes.LaneLookupError) as refused:
        lanes.lookup("strchive", "loci", {"gene": ["HTT"], "start": [9]}, Settings())
    assert refused.value.code == "position_needs_both"


@pytest.mark.skipif(not (_CACHE / "mitomap").is_dir(), reason="needs this machine's MITOMAP snapshot")
def test_mitomaps_own_table_answers_m_3243_by_position(tmp_path) -> None:
    client = _client(tmp_path, mitomap_cache=_CACHE / "mitomap")
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client), check_version=False)
    listed = {t["table"]: t["keys"] for t in sdk.lane_tables("mitomap")["tables"]}
    for table in ("mitomap-mmutation", "mitomap-rtmutation"):
        assert "start" in listed[table] and "chrom" not in listed[table]
    found = sdk.lane_rows("mitomap", "mitomap-rtmutation", {"start": [3243]})
    assert found["rows"] and {r["start"] for r in found["rows"]} == {3243}
    assert found["compares"] == {"start": "exactly"}


def test_a_big_remote_table_needs_a_position_key(tmp_path, monkeypatch) -> None:
    _fake_remote(tmp_path, monkeypatch, size=3_000_000_000)
    with pytest.raises(lanes.LaneLookupError) as refused:
        lanes.lookup("alphagenome_avi", "avi", {"ref": ["C"]} | {"rsid": ["rs1"]}, Settings())
    assert refused.value.code in {"unknown_key", "remote_needs_position"}
    with pytest.raises(lanes.LaneLookupError) as unbounded:
        lanes.lookup("alphagenome_avi", "avi", {"rsid": ["rs1"]}, Settings())
    assert unbounded.value.code == "remote_needs_position"


def test_a_lane_neither_held_nor_published_says_so(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {"pharmvar": None})
    with pytest.raises(lanes.LaneLookupError) as refused:
        lanes.lookup("pharmvar", "alleles", {"gene": ["CYP2D6"]}, Settings())
    assert (refused.value.code, refused.value.status) == ("lane_not_available", 404)


def test_a_table_under_terms_of_its_own_says_them_and_not_the_lanes(tmp_path, monkeypatch) -> None:
    """RM721 (0.45): CPIC's curation tables are CC0, its allele definitions refuse a sale, and one lane holds both."""
    from dataclasses import asdict

    from just_dna_enricher.caches import LANES_BY_NAME

    cpic = LANES_BY_NAME["cpic"]
    own = dict(cpic.table_terms)
    assert "recommendations" in own and "allele_definitions" not in own
    curated, defined = lanes.lane_terms("cpic", "recommendations"), lanes.lane_terms("cpic", "allele_definitions")
    assert curated.terms == asdict(own["recommendations"]) and curated.terms["commercial_use"] is True
    assert defined.terms == asdict(cpic.terms) and defined.terms["commercial_use"] is False
    assert [curated.licence, defined.licence] == [[curated.terms], [defined.terms]], "the other table's source is not read"
    assert lanes.lane_terms("cpic").terms == asdict(cpic.terms), "the whole lane is under its strictest"
    _fake_remote(tmp_path, monkeypatch, size=10, lane="cpic")
    listed = _client(tmp_path).get("/api/v1/lanes/cpic").json()
    assert set(listed["table_terms"]) == set(own) and listed["terms"]["commercial_use"] is False
    assert lanes.lane_table_terms(LANES_BY_NAME["clinvar"]) == {}


def test_every_answer_carries_the_lanes_terms_as_upstream_states_them(tmp_path, monkeypatch) -> None:
    """S29 (0.32): a keyed read is served whatever the lane's terms, and the answer says them. Two lanes,
    chosen at runtime from upstream's registry: one stating terms, and one stating none whose snapshot is
    unpublished (`mane`, `acmg` today), whose `null` terms must arrive beside the reason, never alone."""
    import dataclasses

    from just_dna_enricher.caches import CACHE_LANES

    stated = [lane for lane in CACHE_LANES if lane.terms is not None]
    unstated = [lane for lane in CACHE_LANES if lane.terms is None and lane.unpublished]
    assert stated and unstated, "upstream's registry no longer has both kinds; the test reads nothing"
    for lane in (stated[0], unstated[0]):
        _fake_remote(tmp_path, monkeypatch, size=10, lane=lane.name)
        sdk = RegistryClient(
            "http://testserver", transport=sdk_transport(_client(tmp_path)), check_version=False
        )
        rows = sdk.lane_rows(lane.name, "avi", {"chrom": ["22"], "start": [2]})
        tables = sdk.lane_tables(lane.name)
        assert len(rows["rows"]) == 1
        expected = dataclasses.asdict(lane.terms) if lane.terms is not None else None
        for answer in (rows, tables):
            assert answer["terms"] == expected
            assert answer["unpublished"] == lane.unpublished
            # 0.44 (RM583, S43): each source's own terms, or upstream's reason; exactly one of the two.
            assert [one["source"] for one in answer["licence"]] == list(lane.licence_sources)
            assert answer["licence_reason"] == lane.no_licence_sources_reason
            assert bool(answer["licence"]) != bool(answer["licence_reason"])
    assert rows["terms"] is None and rows["unpublished"]


def test_a_lane_with_no_declared_use_gate_still_states_its_licence() -> None:
    """S43 (0.44): MITOMAP is CC BY, so no use is refused and `terms` is null, but its attribution is a duty. A lane
    joined over two sources carries both."""
    mitomap = lanes.lane_terms("mitomap")
    [stated] = mitomap.licence
    assert mitomap.terms is None and mitomap.licence_reason is None
    assert stated["license"].startswith("CC-BY") and stated["attribution"]
    assert {one["source"] for one in lanes.lane_terms("mitomap_miss").licence} == {"mitomap", "clinvar"}

    lines = _lane_terms_lines({"terms": None, "unpublished": None, "licence": mitomap.licence, "licence_reason": None})
    assert "its licence is not shown here" not in lines[0]
    assert f"licence of mitomap: {stated['license']}" in lines and f"  attribution: {stated['attribution']}" in lines
    said = _lane_terms_lines({"terms": None, "licence": [], "licence_reason": "the workbook states none"})
    assert said[-1] == "licence: none stated: the workbook states none"


def test_the_cli_prints_the_terms_and_never_reads_none_as_unrestricted() -> None:
    """The renderer is half the fix: a field only in the JSON is a field `registry-client` users never see."""
    stated = {"terms": {"license": "CC-BY-NC-ND-4.0", "notice": "NonCommercial.", "commercial_use": False,
                        "share_alike": False, "redistribution": True}, "unpublished": "refused: NoDerivatives"}
    lines = _lane_terms_lines(stated)
    assert lines[0] == "terms: CC-BY-NC-ND-4.0 (commercial use: no, share alike: no, redistribution: yes)"
    assert "  NonCommercial." in lines and "snapshot not published: refused: NoDerivatives" in lines
    unstated = _lane_terms_lines({"terms": None, "unpublished": "unestablished: never answered"})
    assert "not a statement that the lane is unrestricted" in unstated[0]
    assert unstated[1] == "snapshot not published: unestablished: never answered"
    assert _lane_terms_lines({"lane": "x", "tables": []}) == []  # an older server: nothing claimed


def test_a_remote_answer_says_the_release_and_the_one_commit_it_read(tmp_path, monkeypatch) -> None:
    """S34 (0.33): a remote read resolves the head once per request and reads every file at that commit, so
    `revision` is honest; `release` is the repo's `release.json` at that commit, read as `/caches` reads one."""
    listed = _fake_remote(tmp_path, monkeypatch, size=10, release='{"dataset": "avi_2026-11-01"}')
    sdk = RegistryClient("http://testserver", transport=sdk_transport(_client(tmp_path)), check_version=False)
    rows = sdk.lane_rows("alphagenome_avi", "avi", {"chrom": ["22"], "start": [2]})
    assert len(listed) == 1  # one listing, one commit, for the whole answer
    tables = sdk.lane_tables("alphagenome_avi")
    assert len(listed) == 2
    for answer in (rows, tables):
        assert answer["served_from"] == "remote:just-dna-seq/alphagenome_avi"
        assert (answer["release"], answer["release_unreadable"], answer["revision"]) == ("avi_2026-11-01", False, _SHA)


@pytest.mark.parametrize(
    ("text", "release", "unreadable"),
    [(None, None, False), ("{not json", None, True), ('{"dataset": ""}', None, False)],
    ids=["no-release-json", "unparseable", "blank-label"],
)
def test_an_unstated_release_is_null_and_an_unreadable_one_says_so(
    tmp_path, monkeypatch, text: str | None, release: str | None, unreadable: bool
) -> None:
    """Absent, blank and unparseable are three histories; only the last is a provenance failure, and none is a
    label something could match."""
    _fake_remote(tmp_path, monkeypatch, size=10, release=text)
    found = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["22"], "start": [2]}, Settings())
    assert (found.release, found.release_unreadable, found.revision) == (release, unreadable, _SHA)
    assert found.rows  # the rows are served whatever the provenance says


def test_a_remote_listing_pins_every_path_to_the_resolved_commit(monkeypatch) -> None:
    """The real `_remote_files` with the hub's two calls stubbed: the head is resolved once and every path it
    hands on, data and `release.json` alike, names `@<sha>`, which is what makes `revision` true of all of them."""
    import huggingface_hub

    class Info:
        sha = _SHA

    calls: list[str] = []

    class Api:
        def dataset_info(self, repo: str) -> Info:
            calls.append(repo)
            return Info()

    class Fs:
        def find(self, path: str, detail: bool) -> dict:
            assert path == f"datasets/just-dna-seq/clinvar@{_SHA}"
            return {f"{path}/{name}": {"size": 5} for name in
                    ("release.json", "data/clinvar-chr1.parquet", ".gitattributes", "manifest.json")}

    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    monkeypatch.setattr(huggingface_hub, "HfFileSystem", Fs)
    listing = lanes._remote_files("just-dna-seq/clinvar")
    assert calls == ["just-dna-seq/clinvar"] and listing.revision == _SHA
    assert [p for p, _ in listing.files] == [f"hf://datasets/just-dna-seq/clinvar@{_SHA}/data/clinvar-chr1.parquet"]
    assert listing.release_file == f"hf://datasets/just-dna-seq/clinvar@{_SHA}/release.json"


@pytest.mark.skipif(not (_CACHE / "gnomad_constraint").is_dir(), reason="needs this machine's constraint snapshot")
def test_a_local_answer_names_the_release_caches_names_and_no_commit(tmp_path) -> None:
    """Read exactly as `/caches` reads it: the same label from the same box, through the one reader. A local
    copy keeps no commit, so `revision` is null rather than a guess."""
    client = _client(tmp_path, constraint_cache=_CACHE / "gnomad_constraint")
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client), check_version=False)
    caches = {lane["name"]: lane for lane in client.get("/api/v1/caches").json()["lanes"]}
    assert caches["constraint"]["release"]  # the floor: a label to compare, not None == None
    rows = sdk.lane_rows("constraint", "gnomad_constraint", {"gene": ["LPA"]})
    tables = sdk.lane_tables("constraint")
    for answer in (rows, tables):
        assert answer["served_from"] == "local" and answer["revision"] is None
        assert answer["release"] == caches["constraint"]["release"]
        assert answer["release_unreadable"] is False


def test_the_cli_prints_the_release_and_the_commit() -> None:
    assert _lane_release_line({"release": "clinvar_2026-11-01", "revision": _SHA}) == (
        "release: clinvar_2026-11-01 at commit e26f57392190"
    )
    assert _lane_release_line({"release": "gnomad_v4.1.2", "revision": None}) == "release: gnomad_v4.1.2"
    assert _lane_release_line({"release": None, "release_unreadable": True, "revision": None}) == (
        "release: unknown (unreadable release.json)"
    )
    assert _lane_release_line({"release": None, "release_unreadable": False}) == "release: not stated"
    assert _lane_release_line({"lane": "x", "tables": []}) is None  # an older server: nothing claimed


def test_a_release_json_that_cannot_be_fetched_costs_the_label_not_the_rows(tmp_path, monkeypatch) -> None:
    """The listing names a `release.json` the fetch then fails on (a hub hiccup between two calls): the answer
    still serves its rows, with the release unknown and said to be so, never a 500 over provenance."""
    _fake_remote(tmp_path, monkeypatch, size=10, release='{"dataset": "avi_2026-11-01"}')
    (tmp_path / "hub" / "release.json").unlink()  # listed, then gone: the copy raises FileNotFoundError
    found = lanes.lookup("alphagenome_avi", "avi", {"chrom": ["22"], "start": [2]}, Settings())
    assert found.rows and (found.release, found.release_unreadable, found.revision) == (None, True, _SHA)


def _local_table(tmp_path: Path, name: str, frame) -> lanes.LaneTable:
    path = tmp_path / f"{name}.parquet"
    frame.write_parquet(path)
    return lanes.LaneTable(name, [str(path)], [path.stat().st_size], "parquet")


def test_a_key_is_compared_the_way_upstreams_reader_compares_it(tmp_path) -> None:
    """S36 (0.35): a gene folds and matches a member of a `;`-joined cell where upstream's reader does, an rsID
    is read as one, and the reply says which compare ran per key column, read off `KEY_COMPARES` itself.

    Through 0.34 every cell compared exactly, so `cyp2c9` missed `CYP2C9`, `CYP2C9` missed `CYP2C9;CYP4F2`, and
    the short answer said nothing."""
    import polars as pl
    from just_dna_enricher.key_compare import KEY_COMPARES, lane_compare

    assert len(KEY_COMPARES) >= 5, KEY_COMPARES  # floor: an emptied import must not read as "all exact"
    gene, rsid = lane_compare("clinpgx", "annotations", "gene"), lane_compare("clinpgx", "annotations", "rsid")
    assert gene.fold and gene.separator == ";" and rsid.rsid, "the declarations this test exercises moved"
    table = _local_table(tmp_path, "annotations", pl.DataFrame({
        "gene": ["CYP2C9;CYP4F2", " CYP2C19 ", "VKORC1", None],
        "rsid": ["rs1057910", "rs4244285", "rs9923231", "rs1"],
    }))
    settings = Settings(db_path=tmp_path / "r.db")

    rows, compares = lanes._parquet_rows("clinpgx", table, {"gene": ["cyp2c9", "Cyp2c19"]}, settings, remote=False)
    assert {r["rsid"] for r in rows} == {"rs1057910", "rs4244285"}
    assert compares == {"gene": gene.described}

    rows, compares = lanes._parquet_rows("clinpgx", table, {"rsid": ["RS9923231"]}, settings, remote=False)
    assert [r["gene"] for r in rows] == ["VKORC1"] and compares == {"rsid": rsid.described}

    # A lane and column upstream declares nothing for still compares the whole cell exactly, and says so.
    rows, compares = lanes._parquet_rows("alphagenome_avi", table, {"gene": ["cyp2c9"]}, settings, remote=False)
    assert rows == [] and compares == {"gene": "exactly"}


_ENSEMBL = _CACHE / "ensembl_variations"


@pytest.mark.skipif(not (_ENSEMBL / "data").is_dir(), reason="needs this machine's Ensembl snapshot")
def test_a_range_of_the_ensembl_lane_is_upstreams_window_bounded_by_rows(tmp_path) -> None:
    """0.39 (format 0.12's `variants_in_region`, RM489; S37): the rows are upstream's, in upstream's order, every
    start inside the window, capped at the request's limit with `truncated`; no path in the reply."""
    from just_dna_enricher.resolver import variants_in_region

    client = _client(tmp_path, ensembl_cache=_ENSEMBL)
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client), check_version=False)
    found = sdk.lane_range("ensembl", "homo_sapiens", "chr10", 94762000, 94763000, limit=50)
    direct = variants_in_region(_ENSEMBL, "10", 94762000, 94763000, limit=50)
    assert found["rows"] and [r["id"] for r in found["rows"]] == [r.id for r in direct.rows]  # the anchor
    assert all(94762000 <= r["start"] <= 94763000 for r in found["rows"])
    assert len(found["rows"]) == 50 and found["truncated"] is True and found["limit"] == 50
    assert found["served_from"] == "local" and str(_ENSEMBL) not in str(found)


@pytest.mark.parametrize(
    ("lane", "table", "body", "status", "code"),
    [
        ("constraint", "gnomad_constraint", {"chrom": "1", "start": 1, "end": 2}, 404, "range_not_offered"),
        ("ensembl", "homo_sapiens", {"chrom": "1", "start": 5, "end": 4}, 422, "bad_window"),
        ("ensembl", "homo_sapiens", {"chrom": "1", "start": 1, "end": 2, "limit": 1_001}, 422, "limit_out_of_range"),
        ("no_such_lane", "t", {"chrom": "1", "start": 1, "end": 2}, 404, "unknown_lane"),
    ],
)
def test_a_range_this_server_will_not_read_is_refused_by_code(tmp_path, lane, table, body, status, code) -> None:
    resp = _client(tmp_path).post(f"/api/v1/lanes/{lane}/{table}/range", json=body)
    assert resp.status_code == status and resp.json()["detail"]["error"] == code, resp.text


def test_a_box_without_the_ensembl_lane_has_no_range_to_give(tmp_path) -> None:
    empty = tmp_path / "no-ensembl"
    empty.mkdir()
    resp = _client(tmp_path, ensembl_cache=empty).post(
        "/api/v1/lanes/ensembl/homo_sapiens/range", json={"chrom": "1", "start": 1, "end": 2}
    )
    assert resp.status_code == 404 and resp.json()["detail"]["error"] == "lane_not_available", resp.text
    assert str(empty) not in resp.text


def test_a_numeric_rs_column_is_asked_by_rsid(tmp_path, monkeypatch) -> None:
    """0.39.2 (integration ledger V6): dbSNP's history keys its tables on an integer `rs`, so the lane offered no
    key on `merged` and no rsID on `unsupported`, and a caller could not ask about the one thing it holds."""
    import polars as pl

    _fake_remote(tmp_path, monkeypatch, size=10, lane="dbsnp_history")
    pl.DataFrame({"rs": [332, 668], "target": [121909001, 281865545]}).write_parquet(
        tmp_path / "hub" / "merged.parquet"
    )
    _, tables = lanes.lane_tables("dbsnp_history", Settings())
    assert {t["table"]: t["keys"] for t in tables}["merged"] == ["rsid"]
    for spelled in ("rs332", "RS332", "332", 332):
        found = lanes.lookup("dbsnp_history", "merged", {"rsid": [spelled]}, Settings())
        assert [r["target"] for r in found.rows] == [121909001], spelled
    assert lanes.lookup("dbsnp_history", "merged", {"rsid": ["rs1"]}, Settings()).rows == []
    for bad in ("i5000", "rs", "rs12x", "9" * 30):
        with pytest.raises(lanes.LaneLookupError) as refused:
            lanes.lookup("dbsnp_history", "merged", {"rsid": [bad]}, Settings())
        assert (refused.value.code, refused.value.status) == ("unknown_key", 422)


@pytest.mark.skipif(not (_CACHE / "dbsnp_history" / "data").is_dir(), reason="needs this machine's dbSNP history")
def test_the_real_dbsnp_history_answers_by_rsid(tmp_path) -> None:
    import polars as pl

    merged = pl.scan_parquet(_CACHE / "dbsnp_history" / "data" / "merged.parquet").head(1).collect().row(0, named=True)
    sdk = RegistryClient(
        "http://testserver", check_version=False,
        transport=sdk_transport(_client(tmp_path, dbsnp_history_cache=_CACHE / "dbsnp_history")),
    )
    keys = {t["table"]: t["keys"] for t in sdk.lane_tables("dbsnp_history")["tables"]}
    assert keys and all("rsid" in found for found in keys.values()), keys
    answer = sdk.lane_rows("dbsnp_history", "merged", {"rsid": [f"rs{merged['rs']}"]})
    assert answer["rows"] == [merged]


def test_a_table_with_a_chrom_and_no_position_lists_no_chrom(tmp_path, monkeypatch) -> None:
    """V52, S44's rule from the other side: CPIC's `genes` listed `chrom`, and every use of it was refused."""
    import polars as pl

    _fake_remote(tmp_path, monkeypatch, size=10)
    pl.DataFrame({"gene": ["CYP2D6"], "chrom": ["chr22"]}).write_parquet(tmp_path / "hub" / "genes.parquet")
    _, tables = lanes.lane_tables("alphagenome_avi", Settings())
    keys = {t["table"]: t["keys"] for t in tables}
    assert keys["genes"] == ["gene"] and {"chrom", "start"} <= set(keys["avi"])


def test_a_local_lanes_provenance_files_are_no_tables(tmp_path) -> None:
    """V38: the Ensembl lane listed its `manifest.json` as a table asked by gene."""
    for name in ("release.json", "manifest.json", "pull-record.json", "catalogue.json"):
        (tmp_path / name).write_text("[]")
    assert [Path(p).name for p, _ in lanes._local_files(tmp_path)] == ["catalogue.json"]


def test_the_exempt_lane_is_refused_with_its_reason(tmp_path) -> None:
    """V14: the HLA name lists are two text files no reader here opens, and their curators ask hosts not to mirror
    them. The lane answered `unknown_table` once built; now it says why, and what the refusal rests on is upstream's."""
    from just_dna_enricher.caches import LANES_BY_NAME

    from just_dna_registry.proxy_coverage import EXEMPT_LANES

    assert "not to mirror" in LANES_BY_NAME["ipd_imgt_hla"].unpublished, "upstream's reason moved: read the exemption"
    sdk = RegistryClient("http://testserver", transport=sdk_transport(_client(tmp_path)), check_version=False)
    for ask in (lambda: sdk.lane_tables("ipd_imgt_hla"), lambda: sdk.lane_rows("ipd_imgt_hla", "x", {"gene": ["A"]})):
        with pytest.raises(RegistryError) as refused:
            ask()
        assert refused.value.status_code == 404 and EXEMPT_LANES["ipd_imgt_hla"] in str(refused.value)


def _held_lanes() -> dict[str, Path]:
    """The served lanes this run's snapshot folder holds, read through upstream's own lane defaults."""
    if not _CACHE.is_dir():
        return {}
    return {
        lane.name: _CACHE / lane.default_dir().name
        for lane in CACHE_LANES
        if lane.name not in EXEMPT_LANES and (_CACHE / lane.default_dir().name).is_dir()
    }


@pytest.mark.skipif(len(_held_lanes()) < 5, reason="needs this machine's snapshot lanes")
@pytest.mark.parametrize("lane", sorted(_held_lanes()))
def test_every_held_lane_has_a_table_a_key_can_ask(lane: str, tmp_path, monkeypatch) -> None:
    """V35: the coverage guard reads what the route claims. `dbsnp_history` passed it for a release while its table
    offered no key at all, so a lane is served only when at least one of its tables can be asked."""
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(_CACHE))
    source, tables = lanes.lane_tables(lane, Settings(db_path=tmp_path / "r.db"))
    assert source.served_from == "local", source
    assert tables and any(table["keys"] for table in tables), f"{lane}: no table takes a key: {tables}"


@pytest.mark.parametrize("key", ["ENSG00000121410", "ENSG00000121410.16", "ensg00000121410"])
def test_a_gene_id_carried_from_another_source_finds_its_gene(tmp_path, monkeypatch, key: str) -> None:
    """GTEx versions its Ensembl ids and Open Targets does not, so an id carried over answered an empty list: nothing found,
    where nothing was compared. GTEx's own rule is upstream's; this is every lane it declares none for."""
    import polars as pl

    _fake_remote(tmp_path, monkeypatch, size=10, lane="opentargets")
    pl.DataFrame({"gene_id": ["ENSG00000121410", "ENSG00000154217", None], "l2g_score": [0.9, 0.1, 0.5]}).write_parquet(
        tmp_path / "hub" / "l2g.parquet"
    )
    found = lanes.lookup("opentargets", "l2g", {"gene_id": [key]}, Settings())
    assert [row["l2g_score"] for row in found.rows] == [0.9]
    assert found.compares == {"gene_id": lanes.GENE_ID_COMPARE}


def test_the_rows_route_answers_with_the_terms_of_the_table_asked(tmp_path, monkeypatch) -> None:
    import polars as pl

    _fake_remote(tmp_path, monkeypatch, size=10, lane="cpic")
    for table in ("recommendations", "allele_definitions"):
        pl.DataFrame({"gene": ["CYP2C19"]}).write_parquet(tmp_path / "hub" / f"{table}.parquet")
    client = _client(tmp_path)
    sale = {
        table: client.post(f"/api/v1/lanes/cpic/{table}", json={"keys": {"gene": ["CYP2C19"]}}).json()["terms"]["commercial_use"]
        for table in ("recommendations", "allele_definitions")
    }
    assert sale == {"recommendations": True, "allele_definitions": False}
