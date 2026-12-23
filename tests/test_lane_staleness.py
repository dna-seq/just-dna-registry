"""`warm-caches` rebuilds a present derived lane that an older enricher built.

`prepare_lane` leaves a present cache alone, so without this a derivation upstream corrects in a patch
(RM293) never reaches a box that had already built the lane. See `services.enrich.LaneAge`.
"""

import dataclasses
import json
import shutil
from pathlib import Path

import pytest
from just_dna_enricher import caches
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.config import Settings
from just_dna_registry.services import enrich
from just_dna_registry.services.enrich import (
    LaneAge,
    _builder_version,
    cache_lanes,
    derived_lane_ages,
    lane_inspection,
    lane_presence,
    lane_staleness,
    lane_status,
    rebuild_derived_lane,
)
from just_dna_registry.services.lane_readers import lane_readers
from just_dna_registry.version import installed_enricher


def test_there_is_a_derived_lane_to_watch() -> None:
    """Floor: an emptied or renamed `parents` field would make every check below vacuous."""
    derived = {name for name, lane in cache_lanes().items() if lane.parents}
    assert "mitomap_miss" in derived


@pytest.mark.parametrize(
    ("built_by", "installed", "stale"),
    [
        ("0.7.2", "0.7.3", True),  # a patch is enough: the rebuild is local and cheap
        ("0.6.6", "0.7.3", True),
        ("0.7.3", "0.7.3", False),  # converges: a rebuild stamps the installed version
        ("0.7.4", "0.7.3", False),  # a downgrade is not staleness
        (None, "0.7.3", None),  # unrecorded is *cannot say*, never current
        ("0.7.3", None, None),
        ("0.7.3.dev1", "0.7.3", None),  # unparseable likewise
    ],
)
def test_staleness_compares_versions(built_by: str | None, installed: str | None, stale: bool | None) -> None:
    assert LaneAge("mitomap_miss", Path("unused"), built_by, installed).stale is stale


def test_builder_version_is_read_from_release_json(tmp_path: Path) -> None:
    lane = tmp_path / "lane"
    lane.mkdir()
    assert _builder_version(lane) is None
    (lane / "release.json").write_text("{not json")
    assert _builder_version(lane) is None
    (lane / "release.json").write_text(json.dumps({"builder_version": 7}))
    assert _builder_version(lane) is None
    (lane / "release.json").write_text(json.dumps({"builder_version": "0.7.2", "built_at": "x"}))
    assert _builder_version(lane) == "0.7.2"
    payload = lane / "data.parquet"
    payload.write_bytes(b"")
    assert _builder_version(payload) == "0.7.2"  # a lane that resolves to a file reads its directory


def _old_lane(root: Path) -> LaneAge:
    target = root / "mitomap_miss"
    target.mkdir()
    (target / "release.json").write_text(json.dumps({"builder_version": "0.0.1"}))
    (target / "old.marker").write_text("previous build")
    target.chmod(0o2775)
    return LaneAge("mitomap_miss", target, "0.0.1", "0.7.3")


def test_rebuild_swaps_in_the_new_build_and_keeps_the_old(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def build(lane: caches.CacheLane, request: caches.RebuildRequest) -> caches.RebuildOutcome:
        (request.out_dir / "release.json").write_text(json.dumps({"builder_version": "0.7.3"}))
        return caches.RebuildOutcome(lane.name, True, "built", request.out_dir)

    monkeypatch.setattr(caches, "rebuild_lane", build)
    age = _old_lane(tmp_path)
    built, detail = rebuild_derived_lane(Settings(), age)

    assert built is True
    backup = tmp_path / "mitomap_miss.pre-0.7.3"
    assert backup.name in detail
    assert (backup / "old.marker").read_text() == "previous build"
    assert _builder_version(age.path) == "0.7.3"
    assert not (age.path / "old.marker").exists()
    assert age.path.stat().st_mode & 0o7777 == 0o2775  # not mkdtemp's 0700
    assert sorted(p.name for p in tmp_path.iterdir()) == ["mitomap_miss", "mitomap_miss.pre-0.7.3"]

    # A second swap on the same installed version does not overwrite the first backup.
    (age.path / "release.json").write_text(json.dumps({"builder_version": "0.0.1"}))
    assert rebuild_derived_lane(Settings(), age)[0] is True
    assert (backup / "old.marker").exists()
    assert (tmp_path / "mitomap_miss.pre-0.7.3.2").is_dir()


@pytest.mark.parametrize("built", [False, None])
def test_a_rebuild_that_does_not_finish_leaves_the_live_lane_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, built: bool | None
) -> None:
    monkeypatch.setattr(
        caches, "rebuild_lane", lambda lane, request: caches.RebuildOutcome(lane.name, built, "parents missing")
    )
    age = _old_lane(tmp_path)
    result, detail = rebuild_derived_lane(Settings(), age)

    assert result is built
    assert "parents missing" in detail and "untouched" in detail
    assert (age.path / "old.marker").read_text() == "previous build"
    assert not list(tmp_path.glob("mitomap_miss.pre-*"))


def test_real_rebuild_of_a_stale_copy(tmp_path: Path) -> None:
    """The real join, on a copy of this box's lane with its stamp backdated. Skips where the parents
    or the lane are not provisioned — the unit tests above carry the logic everywhere else."""
    present = lane_presence(Settings())
    if any(present.get(name) is None for name in ("mitomap", "clinvar", "mitomap_miss")):
        pytest.skip("mitomap, clinvar and mitomap_miss snapshots are not provisioned on this box")
    copy = tmp_path / "mitomap_miss"
    shutil.copytree(Path(present["mitomap_miss"]), copy)
    stamp = copy / "release.json"
    stamp.write_text(json.dumps(json.loads(stamp.read_text()) | {"builder_version": "0.0.1"}))

    settings = Settings(mitomap_miss_cache=copy)
    ages = {age.lane: age for age in derived_lane_ages(settings)}
    assert ages["mitomap_miss"].stale is True

    built, detail = rebuild_derived_lane(settings, ages["mitomap_miss"])
    assert built is True, detail
    assert _builder_version(copy) == installed_enricher()
    assert {age.lane: age.stale for age in derived_lane_ages(settings)}["mitomap_miss"] is False


# --- 0.39.1 (integration ledger V5): `warm-caches` asks a derived lane whether its parents moved, after its pulls.


def _backdated_copy(tmp_path: Path) -> tuple[Path, str]:
    """A copy of this box's `mitomap_miss` whose recorded ClinVar parent is a release other than the one on disk.
    Skips where the lane or its parents are not provisioned."""
    present = lane_presence(Settings())
    if any(present.get(name) is None for name in ("mitomap", "clinvar", "mitomap_miss")):
        pytest.skip("mitomap, clinvar and mitomap_miss snapshots are not provisioned on this box")
    copy = tmp_path / "mitomap_miss"
    shutil.copytree(Path(present["mitomap_miss"]), copy)
    stamp = copy / "release.json"
    record = json.loads(stamp.read_text())
    pinned = "clinvar_2001-01-01"
    assert record["parents"]["clinvar"]["dataset"] != pinned
    record["parents"]["clinvar"] |= {"dataset": pinned, "clinvar_file_date": "2001-01-01", "source_sha256": "0" * 64}
    stamp.write_text(json.dumps(record))
    return copy, pinned


def _upstream_says_stale(settings: Settings) -> bool:
    """Upstream's own status projection for `mitomap_miss`, over the same three paths this box resolved."""
    present = lane_presence(settings)
    locations = {name: present[name] for name in ("mitomap", "clinvar", "mitomap_miss")}
    lanes = [cache_lanes()[name] for name in locations]
    states = {status.lane.name: status.state for status in caches.lane_status(lanes, locations)}
    return states["mitomap_miss"] == "stale"


def test_staleness_is_the_lanes_own_verdict_and_agrees_with_upstreams_status(tmp_path: Path) -> None:
    """Parity with upstream's `lane_status`, on the box's own lane (whichever way it stands: whale's shared cache
    was itself stale on 2026-12-21) and on a copy pinned to a ClinVar that is certainly not on disk."""
    copy, pinned = _backdated_copy(tmp_path)
    lanes = cache_lanes()

    for settings in (Settings(), Settings(mitomap_miss_cache=copy)):
        ours = lane_staleness(lanes, lane_inspection(settings))
        assert ("mitomap_miss" in ours.stale) is _upstream_says_stale(settings)
        assert "mitomap_miss" not in ours.unreadable

    reason = lane_staleness(lanes, lane_inspection(Settings(mitomap_miss_cache=copy))).stale["mitomap_miss"]
    assert pinned in reason and "clinvar" in reason
    assert str(copy) not in reason


def test_a_parent_not_held_is_none_and_an_unreadable_one_or_a_read_error_makes_the_lane_unreadable() -> None:
    """Upstream leaves out a parent it cannot compare, so an absent one goes as `None`, never dropped or guessed. An
    unreadable parent, or an `OSError` reading a parent's record, makes the lane unreadable, as upstream's own
    status projection does, and the reason carries no path."""
    seen: dict[str, Path | None] = {}

    def reason(where: Path, parents: dict[str, Path | None]) -> str | None:
        seen.update(parents)
        return None

    def refuses(where: Path, parents: dict[str, Path | None]) -> str | None:
        raise PermissionError(13, "Permission denied")

    lane = dataclasses.replace(cache_lanes()["mitomap_miss"], stale_reason=reason)
    where = Path("/lanes/where-the-lane-lives")
    held = enrich.LaneInspection({"mitomap_miss": where, "clinvar": Path("clinvar"), "mitomap": None}, {})
    assert lane_staleness({"mitomap_miss": lane}, held) == enrich.LaneStaleness({}, {})
    assert seen == {"clinvar": Path("clinvar"), "mitomap": None}

    refusing = dataclasses.replace(lane, stale_reason=refuses)
    judged = lane_staleness({"mitomap_miss": refusing}, held)
    assert judged.stale == {} and "Permission denied" in judged.unreadable["mitomap_miss"]
    assert "where-the-lane-lives" not in judged.unreadable["mitomap_miss"]

    blocked = enrich.LaneInspection({"mitomap_miss": where, "clinvar": None}, {"clinvar": "cannot read (EACCES)"})
    judged = lane_staleness({"mitomap_miss": lane}, blocked)
    assert judged.stale == {} and "clinvar" in judged.unreadable["mitomap_miss"]


@pytest.mark.parametrize("stale_before_the_pull", [True, False])
def test_warm_caches_rebuilds_a_derived_lane_after_its_pulls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stale_before_the_pull: bool
) -> None:
    """The order the 2026-12-21 runs got wrong: the rebuild ran before `prepare_caches`, so `mitomap_miss` was
    joined over the ClinVar the same run then replaced. A lane listed stale is rebuilt after the pull, and so
    is one a pull in this run made stale."""
    calls: list[str] = []
    miss = tmp_path / "cache" / "mitomap_miss"
    miss.mkdir(parents=True)
    real_inspection = enrich.lane_inspection
    installed = installed_enricher()

    def inspection(settings: Settings) -> enrich.LaneInspection:
        got = real_inspection(settings)
        return enrich.LaneInspection({**got.present, "mitomap_miss": miss}, got.unreadable)

    def staleness(lanes, inspected) -> enrich.LaneStaleness:
        moved = "rebuilt" not in calls and (stale_before_the_pull or "pulled" in calls)
        return enrich.LaneStaleness({"mitomap_miss": "the clinvar parent has moved"} if moved else {}, {})

    def prepare(lanes, **_: object) -> list:
        calls.append("pulled")
        return []

    def rebuild(settings: Settings, age: LaneAge) -> tuple[bool, str]:
        calls.append("rebuilt")
        return True, "built"

    monkeypatch.setattr(enrich, "lane_inspection", inspection)
    monkeypatch.setattr(enrich, "lane_staleness", staleness)
    monkeypatch.setattr(
        enrich, "derived_lane_ages", lambda settings: [LaneAge("mitomap_miss", miss, installed, installed)]
    )
    monkeypatch.setattr(enrich, "rebuild_derived_lane", rebuild)
    monkeypatch.setattr(caches, "prepare_caches", prepare)
    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(tmp_path / "cache"))
    for var in ("JUST_DNA_CIVIC_CACHE", "JUST_DNA_MITOMAP_MISS_CACHE"):
        monkeypatch.delenv(var, raising=False)
    cli.get_settings.cache_clear()
    try:
        result = CliRunner().invoke(
            cli.app,
            ["warm-caches", "--no-clinvar", "--no-ensembl", "--no-reference", "--lane", "civic", "--apply"],
        )
    finally:
        cli.get_settings.cache_clear()

    assert calls == ["pulled", "rebuilt"], result.output
    assert "✓ mitomap_miss: rebuilt" in result.output, result.output
    if stale_before_the_pull:
        assert "stale: the clinvar parent has moved; rebuilt after any pull" in result.output, result.output
    else:
        assert "mitomap_miss: stale after this run's pulls" in result.output, result.output


def test_a_lane_built_only_when_named_is_never_aged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """0.39.2 (integration ledger V27): the rsID index has a parent, so each enricher patch would have rebuilt it."""
    named = {name for name, lane in cache_lanes().items() if lane.parents and lane.named_only is not None}
    others = {name for name, lane in cache_lanes().items() if lane.parents and lane.named_only is None}
    assert named and others, "upstream's registry no longer has both kinds; the test reads nothing"
    monkeypatch.setattr(enrich, "lane_presence", lambda settings: dict.fromkeys(cache_lanes(), tmp_path))
    assert {age.lane for age in enrich.derived_lane_ages(Settings(db_path=tmp_path / "r.db"))} == others


def test_caches_reads_a_derived_lane_over_a_moved_parent_as_stale(tmp_path: Path) -> None:
    """`GET /caches`' projection: `stale` with the lane's own reason, still read locally, release still named; and
    the box's own lane reads what upstream's status says of it."""
    copy, pinned = _backdated_copy(tmp_path)
    readers = lane_readers()

    own = {lane.name: lane for lane in lane_status(Settings(), readers).lanes}["mitomap_miss"]
    assert (own.state == "stale") is _upstream_says_stale(Settings())

    moved = Settings(mitomap_miss_cache=copy)
    lane = {lane.name: lane for lane in lane_status(moved, readers).lanes}["mitomap_miss"]
    assert lane.state == "stale" and lane.stale_reason is not None and pinned in lane.stale_reason
    assert lane.stale_reason == lane_staleness(cache_lanes(), lane_inspection(moved)).stale["mitomap_miss"]
    assert lane.proxied == "local" and pinned in (lane.release or "")


# --- 0.40: a lane upstream builds only when named (`named_only`), named to `warm-caches`.


def _warm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str):
    cache = tmp_path / "cache"
    cache.mkdir(exist_ok=True)
    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(cache))
    monkeypatch.delenv(cache_lanes()["ensembl_rsid_index"].env_var, raising=False)
    cli.get_settings.cache_clear()
    try:
        return CliRunner().invoke(
            cli.app, ["warm-caches", "--no-clinvar", "--no-ensembl", "--no-reference", *_NO_PUBLISH, *args]
        )
    finally:
        cli.get_settings.cache_clear()


_NO_PUBLISH = [flag for name in sorted(enrich.publish_lanes()) for flag in ("--exclude", name)]


def _index_builder(built: bool | None, seen: list[Path]):
    def build(lane: caches.CacheLane, request: caches.RebuildRequest) -> caches.RebuildOutcome:
        assert lane.name == "ensembl_rsid_index" and request.named
        seen.append(request.out_dir)
        (request.out_dir / "data").mkdir()
        (request.out_dir / "release.json").write_text(json.dumps({"builder_version": installed_enricher()}))
        return caches.RebuildOutcome(lane.name, built, "3 rsID loci" if built else "the ensembl parent is missing")

    return build


def test_warm_caches_builds_a_named_only_lane_when_it_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Whale, 2026-12-23: the plain run offered the build, and `--apply` handed the lane to `prepare_caches`, which
    never builds one. Named, it is built beside its place and moved in whole."""
    seen: list[Path] = []
    monkeypatch.setattr(caches, "rebuild_lane", _index_builder(True, seen))
    target = tmp_path / "cache" / "ensembl_rsid_index"

    planned = _warm(tmp_path, monkeypatch, "--lane", "ensembl_rsid_index")
    assert planned.exit_code == 1 and "ensembl_rsid_index to build" in planned.output, planned.output
    assert not seen and not target.exists()

    done = _warm(tmp_path, monkeypatch, "--lane", "ensembl_rsid_index", "--apply")
    assert done.exit_code == 0 and "3 rsID loci" in done.output, done.output
    assert len(seen) == 1 and seen[0] != target and seen[0].parent == target.parent
    assert (target / "release.json").is_file() and not seen[0].exists()
    assert target.stat().st_mode & 0o7777 == target.parent.stat().st_mode & 0o7777  # not mkdtemp's 0700


@pytest.mark.parametrize("named", [True, False])
def test_a_pull_that_moves_the_indexs_core_never_leaves_it_stale_in_silence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, named: bool
) -> None:
    """The index was current when the run listed it and its Ensembl core moved in the same run: rebuilt when the run
    named it, else said, since a stale one sends every rsID lookup back to the scan (17 s against 0.9 s on whale)."""
    calls: list[str] = []
    real = enrich.lane_inspection
    held = tmp_path / "held"
    held.mkdir()
    monkeypatch.setattr(enrich, "lane_inspection", lambda settings: enrich.LaneInspection(
        {**real(settings).present, "ensembl_rsid_index": held}, {}))
    monkeypatch.setattr(enrich, "lane_staleness", lambda lanes, inspected: enrich.LaneStaleness(
        {"ensembl_rsid_index": "the core has moved"} if "pulled" in calls else {}, {}))
    monkeypatch.setattr(enrich, "derived_lane_ages", lambda settings: [])
    monkeypatch.setattr(caches, "prepare_caches", lambda lanes, **_: calls.append("pulled") or [])
    monkeypatch.setattr(enrich, "build_named_lane", lambda settings, name: calls.append(name) or (True, "built"))
    args = ["--lane", "ensembl_rsid_index"] if named else []
    result = _warm(tmp_path, monkeypatch, *args, "--lane", "strchive", "--apply")
    if named:
        assert calls == ["pulled", "ensembl_rsid_index"] and "✓ ensembl_rsid_index" in result.output, result.output
    else:
        assert calls == ["pulled"] and "--lane ensembl_rsid_index --apply" in result.output, result.output


def test_a_named_only_lane_nobody_named_is_never_built(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Path] = []
    monkeypatch.setattr(caches, "rebuild_lane", _index_builder(True, seen))
    result = _warm(tmp_path, monkeypatch, "--all")  # `--all` selects it, and selecting is not naming
    assert "built only when named: `--lane ensembl_rsid_index`" in result.output, result.output
    assert "ensembl_rsid_index to build" not in result.output and not seen


def test_a_named_build_that_cannot_run_or_would_overwrite_leaves_the_place_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing parent is *could not run*, not a failure; a directory holding something else is refused unbuilt."""
    seen: list[Path] = []
    monkeypatch.setattr(caches, "rebuild_lane", _index_builder(None, seen))
    target = tmp_path / "cache" / "ensembl_rsid_index"
    blocked = _warm(tmp_path, monkeypatch, "--lane", "ensembl_rsid_index", "--apply")
    assert blocked.exit_code == 0 and "parent is missing" in blocked.output, blocked.output
    assert len(seen) == 1 and not target.exists()

    target.mkdir()
    (target / "notes.txt").write_text("somebody's")
    refused = _warm(tmp_path, monkeypatch, "--lane", "ensembl_rsid_index", "--apply")
    assert refused.exit_code == 1 and "move it aside" in refused.output, refused.output
    assert len(seen) == 1 and [p.name for p in target.iterdir()] == ["notes.txt"]
