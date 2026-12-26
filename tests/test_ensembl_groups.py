"""The Ensembl snapshot's optional column groups (0.44.1): never read as the core, and their terms named where held.

The hub publishes a split snapshot: the core in `data/` and each group in `groups/<name>/` under the core's own file
names, joined to it on `row_idx`. The fixture has that shape; `_fake_remote`'s flat one is why nothing caught it."""

import json
from pathlib import Path

import huggingface_hub
import polars as pl
import pytest
from fastapi.testclient import TestClient
from just_dna_enricher.key_compare import EXACT, lane_compare
from test_lane_lookup import _SHA, _client, _fake_remote
from test_preflight_api import no_network, pinned_environment  # noqa: F401 — autouse fixtures

from just_dna_registry.config import Settings
from just_dna_registry.services import lanes

_CADD = "CADD: free for non-commercial use only (https://cadd.gs.washington.edu/)"


def _split_ensembl(root: Path, groups: dict[str, str]) -> Path:
    """`groups` maps each group's name to the licence its manifest states."""
    frames = {"data": pl.DataFrame({
        "chrom": ["22", "22"], "start": [10, 20], "ref": ["A", "C"], "alt": ["G", "T"], "id": ["rs1", "rs2"],
        "row_idx": [0, 1],
    })}
    frames |= {f"groups/{name}": pl.DataFrame({"chrom": ["22"], "row_idx": [0], "score": [0.5]}) for name in groups}
    attested = []
    for where, frame in frames.items():
        (root / where).mkdir(parents=True)
        path = root / where / "homo_sapiens-chr22.parquet"
        frame.write_parquet(path)
        attested.append({
            "path": path.relative_to(root).as_posix(), "chrom": "22", "rows": frame.height,
            "group": "core" if where == "data" else where.removeprefix("groups/"), "bytes": path.stat().st_size,
        })
    (root / "manifest.json").write_text(json.dumps({
        "release_id": "ensembl-test", "layout_version": 1, "files": attested,
        "groups": {name: {"name": name, "licence": licence} for name, licence in groups.items()},
    }))
    (root / "pull-record.json").write_text(json.dumps({
        "repo": "datasets/just-dna-seq/ensembl_variations_split/data", "files": 1, "release_sha256": None,
        "groups": {name: {"release_id": "ensembl-test", "files": 1, "declared_use": "unstated"} for name in groups},
    }))
    return root


def test_a_pulled_group_is_not_read_as_the_core(tmp_path, monkeypatch) -> None:
    root = _split_ensembl(tmp_path / "ens", {"cadd": _CADD})
    monkeypatch.setattr(lanes, "lane_presence", lambda settings: {"ensembl": root})
    _, tables = lanes.lane_tables("ensembl", Settings())
    assert [(t["table"], t["files"]) for t in tables] == [("homo_sapiens", 1)]
    found = lanes.lookup("ensembl", "homo_sapiens", {"chrom": ["22"], "start": [20]}, Settings())
    assert [r["id"] for r in found.rows] == ["rs2"]


def test_a_published_group_is_not_listed_as_the_core(tmp_path, monkeypatch) -> None:
    """A server without the lane read 200 files as one table, and the lookup died on `start`, which a group lacks."""
    root = _split_ensembl(tmp_path / "ens", {"cadd": _CADD, "clinical": "Ensembl data: no restrictions"})

    class Api:
        def dataset_info(self, repo: str):
            return type("Info", (), {"sha": _SHA})()

    class Fs:
        def find(self, path: str, detail: bool) -> dict:
            return {f"{path}/{p.relative_to(root).as_posix()}": {"size": 5} for p in root.rglob("*.*")
                    if p.is_file() and p.name != "pull-record.json"}  # a pull's own, never on the hub

    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    monkeypatch.setattr(huggingface_hub, "HfFileSystem", Fs)
    listed = [p for p, _ in lanes._remote_files("just-dna-seq/ensembl_variations_split").files]
    assert [p.split(f"@{_SHA}/")[1] for p in listed] == ["data/homo_sapiens-chr22.parquet"]


def _ensembl(client: TestClient) -> dict:
    [lane] = [one for one in client.get("/api/v1/caches").json()["lanes"] if one["name"] == "ensembl"]
    assert lane["state"] == "present", lane
    return lane


def test_caches_states_the_terms_of_each_group_held(tmp_path) -> None:
    """RM583: the core refuses no use and a group can. One whose licensor upstream does not know reads as unknown."""
    root = _split_ensembl(tmp_path / "ens", {"cadd": _CADD, "odd": "Somebody: ask them"})
    client = _client(tmp_path, ensembl_cache=root)
    core, *groups = _ensembl(client)["licence"]
    assert "group" not in core and core["commercial_use"] is True
    said = {one["group"]: one for one in groups}
    assert set(said) == {"cadd", "odd"}
    assert said["cadd"]["commercial_use"] is False
    assert said["odd"]["commercial_use"] is None and "Somebody" in said["odd"]["notice"]
    # The rows served are the core's, so their answer states the core's terms alone.
    rows = client.post("/api/v1/lanes/ensembl/homo_sapiens", json={"keys": {"chrom": ["22"], "start": [10]}}).json()
    assert len(rows["rows"]) == 1 and rows["licence"] == [core]


def test_a_lane_with_no_group_states_the_core_alone(tmp_path) -> None:
    root = _split_ensembl(tmp_path / "ens", {})
    assert len(_ensembl(_client(tmp_path, ensembl_cache=root))["licence"]) == 1


def test_an_unreadable_pull_record_is_not_no_groups(tmp_path) -> None:
    root = _split_ensembl(tmp_path / "ens", {"cadd": _CADD})
    (root / "pull-record.json").write_text("{not json")
    _, unknown = _ensembl(_client(tmp_path, ensembl_cache=root))["licence"]
    assert unknown["group"] is None and unknown["commercial_use"] is None and unknown["notice"]
    assert str(root) not in json.dumps(unknown)


@pytest.mark.parametrize(("lane", "table"), [("dbsnp_history", "merged"), ("ensembl_rsid_index", "ensembl_rsid_index")])
def test_a_numeric_rs_columns_compare_is_upstreams_where_it_declares_one(tmp_path, monkeypatch, lane, table) -> None:
    """RM647: upstream's text for dbSNP's history. The index has no declaration, and upstream's fallback for that says
    `exactly`, which is not how the key is read, so ours stays."""
    declared = lane_compare(lane, table, "rs")
    assert (declared is EXACT) == (lane == "ensembl_rsid_index"), "upstream's declarations moved: read them again"
    _fake_remote(tmp_path, monkeypatch, size=10, lane=lane)
    pl.DataFrame({"rs": [332], "target": [1]}).write_parquet(tmp_path / "hub" / f"{table}.parquet")
    found = lanes.lookup(lane, table, {"rsid": ["RS332"]}, Settings())
    assert len(found.rows) == 1
    assert found.compares == {"rsid": lanes.RS_COMPARE if declared is EXACT else declared.described}
