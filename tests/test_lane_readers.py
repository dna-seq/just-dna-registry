"""`lane_readers` (0.28.4): what opens each snapshot lane, read from the tuples the call sites pass.

Against upstream's real lane registry and the real `enrich()`, `DRAFT_SOURCES` and `HINT_LANES`, so a
lane upstream adds, or a route that starts opening one, moves the answer without a list here moving.
"""

import inspect
from pathlib import Path

import pytest
from just_dna_enricher.enrich import enrich
from just_dna_enricher.lookup import lookup_variant
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.lane_tags import reader_tag
from just_dna_registry.proxy_coverage import EXEMPT_LANES
from just_dna_registry.services.drafting import DRAFT_SOURCES
from just_dna_registry.services.enrich import ENRICH_LANES, LANE_GROUPS, cache_lanes
from just_dna_registry.services.hints import HINT_LANES
from just_dna_registry.services.lane_readers import lane_readers, proxy_lanes


def test_enrich_lanes_are_every_cache_enrich_takes() -> None:
    """`enrich_spec` passes `ENRICH_LANES`; a `*_cache` upstream adds and we omit resolves ambiently."""
    taken = {p.removesuffix("_cache") for p in inspect.signature(enrich).parameters if p.endswith("_cache")}
    assert len(taken) >= 5, taken
    assert set(ENRICH_LANES) == taken


def test_hint_lanes_are_every_lane_path_lookup_variant_takes() -> None:
    """V41: the same guard for the hint routes, over every path parameter and not only the `*_cache` ones: a lane
    upstream adds and we omit resolves ambiently."""
    takes = {name: p for name, p in inspect.signature(lookup_variant).parameters.items() if "Path" in str(p.annotation)}
    assert len(takes) >= 5, takes
    # Not passed, by decision: the rsID index is a lane no box builds unasked (`named_only`).
    unpassed = {"rsid_index"}
    assert cache_lanes()["ensembl_rsid_index"].named_only is not None
    assert {name.removesuffix("_cache") for name in takes if name not in unpassed} == set(HINT_LANES)


def test_every_call_site_lane_has_its_reader() -> None:
    readers = lane_readers()
    assert set(readers) == set(cache_lanes()) and len(readers) >= 15
    drafted = {lane for source in DRAFT_SOURCES.values() for lane in source.lanes}
    assert drafted and all("proxy: drafts" in readers[lane] for lane in drafted)
    assert all("publish" in readers[lane] and "proxy: derived" in readers[lane] for lane in ENRICH_LANES)
    assert all("proxy: hints" in readers[lane] for lane in HINT_LANES)
    assert all(f"check: {group}" in readers[lane] for lane, group in LANE_GROUPS.items())


def test_the_lanes_0_28_3_called_unread() -> None:
    readers = lane_readers()
    for lane in ("pubmind", "civic", "clinvar_gkm", "strchive", "mitomap_miss", "mitomap"):
        assert readers[lane], f"{lane} is opened by something here"
    assert reader_tag(()) == "[nothing here]"
    # 0.30: the caching proxy's keyed lookup answers every lane, so none is unread any more; a lane only
    # it reads is one the box can drop and still serve remotely (see test_drop_caches).
    assert readers["ensembl_rsid_index"] == ("proxy: lookup",)
    # 0.40: `/check?variant_impact=` opens it, so dropping it from a box now costs something.
    assert readers["alphagenome_avi"] == ("check: agreement", "proxy: lookup")
    assert {name for name, found in readers.items() if "proxy: lookup" not in found} == set(EXEMPT_LANES)
    assert set(readers["opentargets"]) >= {"proxy: passes", "proxy: lookup"}


def test_proxy_lanes_carry_their_build_parents() -> None:
    lanes, proxied = cache_lanes(), proxy_lanes()
    assert "mitomap_miss" in proxied and set(lanes["mitomap_miss"].parents) <= proxied
    assert "alphagenome_avi" not in proxied


def _warm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str) -> str:
    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(tmp_path / "empty"))
    cli.get_settings.cache_clear()
    try:
        return CliRunner().invoke(cli.app, ["warm-caches", "--no-reference", *args]).output
    finally:
        cli.get_settings.cache_clear()


def _queued(out: str) -> set[str]:
    """The lanes the dry run would provision: the `✗ <lane> [` rows."""
    return {line.split()[1] for line in out.splitlines() if line.lstrip().startswith("✗ ")}


def test_warm_caches_proxy_selects_the_proxy_surface(tmp_path: Path, monkeypatch) -> None:
    out = _warm(tmp_path, monkeypatch, "--proxy")
    queued = _queued(out)
    assert set(proxy_lanes()) <= queued, out
    assert "alphagenome_avi" not in queued


def test_exclude_overrides_all_proxy_and_the_default_pair(tmp_path: Path, monkeypatch) -> None:
    out = _warm(tmp_path, monkeypatch, "--all", "--proxy", "--exclude", "alphagenome_avi",
                "--exclude", "ensembl")
    queued = _queued(out)
    assert queued and "alphagenome_avi" not in queued and "ensembl" not in queued, out
    assert "alphagenome_avi [check: agreement; proxy: lookup]: excluded" in out
    assert "clinvar" in queued


def test_an_unknown_exclude_is_a_usage_error(tmp_path: Path, monkeypatch) -> None:
    out = _warm(tmp_path, monkeypatch, "--exclude", "alphagenom")
    assert "unknown lane(s): alphagenom" in out


def test_warm_caches_with_no_flag_provisions_every_published_lane_a_publish_opens(tmp_path: Path, monkeypatch) -> None:
    """0.39.2 (integration ledger V7): the default was Ensembl and ClinVar, so a box set up by it could publish and
    then be refused its first re-derivation for want of dbSNP's history."""
    from just_dna_registry.services.enrich import REDERIVE_REQUIRED_LANES, publish_lanes

    lanes = cache_lanes()
    assert set(REDERIVE_REQUIRED_LANES) | {"ensembl", "clinvar"} <= set(publish_lanes()) <= set(ENRICH_LANES)
    # Never one that would have to be built because its terms forbid publishing it.
    assert all(lanes[name].ensure is not None and lanes[name].unpublished is None for name in publish_lanes())
    assert _queued(_warm(tmp_path, monkeypatch)) - {str(tmp_path)} >= set(publish_lanes())
    assert "pubmind" not in _queued(_warm(tmp_path, monkeypatch))
    assert "civic" not in _queued(_warm(tmp_path, monkeypatch, "--exclude", "civic"))


def test_a_boot_without_the_thinner_lanes_names_them_and_still_boots(tmp_path: Path, monkeypatch, caplog) -> None:
    """Said, never a gate: `enrich_require_cache` stays about the two lanes that decide a publish."""
    from just_dna_registry import startup
    from just_dna_registry.config import Settings
    from just_dna_registry.services import enrich as service

    here = dict.fromkeys(cache_lanes(), tmp_path) | {"dbsnp_history": None}
    monkeypatch.setattr(service, "available_references", lambda s: {"ensembl": tmp_path, "clinvar": tmp_path})
    monkeypatch.setattr(service, "lane_inspection", lambda s: service.LaneInspection(here, {}))
    startup.validate_enrichment_caches(
        Settings(db_path=tmp_path / "r.db", enrich_offline=True, enrich_require_cache=True)
    )
    assert "does not hold: dbsnp_history." in caplog.text


def test_the_lane_every_enrichment_opens_unasked_is_tagged_publish() -> None:
    """V37: `enrich()` checks HLA names through the lane's own ladder, so nothing in its signature says so."""
    assert lane_readers()["ipd_imgt_hla"] == ("publish",)
