"""`GET /api/v1/caches` and the projection behind it (0.25).

The dashboard exists because this service is the box in the ecosystem that *holds* the multi-gigabyte
snapshots, and a thin client deciding whether to lean on it has no other way to ask which ones. So the
things worth pinning are the ones a wrong answer would mislead somebody about: the three states, the
recorded reason for an absent lane, and the fact that no filesystem path leaves the process.
"""

import json
import os

import pytest
from fastapi.testclient import TestClient

from just_dna_registry.api.app import create_app
from just_dna_registry.api.routers import caches as caches_router
from just_dna_registry.config import Settings
from just_dna_registry.services import enrich
from just_dna_registry.services.cache_drop import plan_drops
from just_dna_registry.services.lane_readers import lane_readers

pytestmark = pytest.mark.skipif(
    not enrich.enricher_available(), reason="the network tier is not installed"
)


@pytest.fixture(autouse=True)
def _no_ttl_bleed():
    """The route memoizes per settings; a test changing settings must not read a neighbour's report."""
    caches_router._cached.clear()
    yield
    caches_router._cached.clear()


def body(client: TestClient) -> dict:
    resp = client.get("/api/v1/caches")
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_the_route_is_anonymous_and_reports_every_provisionable_lane(client: TestClient) -> None:
    """Set equality against the enricher's own registry — a count would pass while a lane went missing."""
    report = body(client)

    assert report["enricher_available"] is True
    assert {lane["name"] for lane in report["lanes"]} == set(enrich.provisionable_lanes())
    assert report["declared_use"] == "unstated"


def test_no_filesystem_path_reaches_the_wire(client: TestClient, settings: Settings) -> None:
    """The one rule this endpoint cannot break, asserted over the whole serialized body.

    Lane *presence* is an operational fact `/health` already publishes the analogue of. The server's
    directory layout is not, and it is the half an anonymous reader has no business with — so this
    greps the rendered JSON rather than trusting the model's field list, which is what would have to
    be re-audited every time a field is added.
    """
    raw = json.dumps(body(client))

    # Ground truth rather than a hardcoded prefix list: these are the paths this box would actually
    # leak, resolved through the same ladder the report walks. A list of likely-looking prefixes
    # passes on a machine whose caches live somewhere the list did not think of.
    resolved = [path for path in enrich.lane_presence(settings).values() if path is not None]
    assert resolved, "no lane is provisioned here, so this test would pass without proving anything"
    for path in resolved:
        assert str(path) not in raw, f"the report leaked {path}"
        assert str(path.parent) not in raw

    assert str(settings.db_path.parent) not in raw
    # And nothing that merely *reads* as an absolute path in any field, at any depth — which is what
    # catches a future field holding one this box happens not to have provisioned.
    assert '"/' not in raw.replace('"/api', "")

    for lane in enrich.lane_status(settings, lane_readers()).lanes:
        assert lane.name in raw


def test_read_here_and_readers_say_what_in_this_service_opens_each_lane(client: TestClient) -> None:
    """`readers` is `lane_readers()`, the answer `warm-caches` and `drop-caches` print, and
    `read_here` is exactly "it has one".

    Through 0.28.4 `read_here` was `REFERENCE_NAMES`, the `/check` groups only, so `pubmind`, `civic`
    and `clinvar_gkm` (every enrichment opens them) and `strchive` and `mitomap_miss` (`POST /drafts`)
    read as unused over the API while the commands on the same box said otherwise. `group` stays the
    narrower `/check` grouping, so it implies `read_here` and not the reverse.
    """
    lanes = {lane["name"]: lane for lane in body(client)["lanes"]}
    expected = lane_readers()
    assert len(expected) >= 10, "the lane registry came back nearly empty; this would prove nothing"
    assert set(lanes) == set(expected)

    for name, lane in lanes.items():
        assert lane["readers"] == list(expected[name])
        assert lane["read_here"] == bool(expected[name])
        if lane["group"] is not None:
            assert lane["read_here"]

    # 0.40: and the lanes of `/check`'s opt-in agreement legs, which a boot does not warn about.
    assert not set(enrich.AGREEMENT_LANES) & set(enrich.REFERENCE_NAMES)
    grouped = {name for name, lane in lanes.items() if lane["group"]}
    assert grouped == {*enrich.REFERENCE_NAMES, *enrich.AGREEMENT_LANES}
    # The widening is the point: lanes only enrichment opens are read here and carry no group.
    beyond_groups = {name for name, lane in lanes.items() if lane["read_here"] and not lane["group"]}
    assert set(enrich.ENRICH_LANES) - set(enrich.REFERENCE_NAMES) <= beyond_groups
    assert beyond_groups, "every lane read here has a /check group, so the widening is untested"


def test_the_route_a_lane_would_take_is_read_from_its_two_stages_independently(
    client: TestClient,
) -> None:
    """`pullable` / `buildable` / `none` come off `ensure` and `rebuild` separately.

    Never from one alone: a lane can carry an `ensure` and no `rebuild` for an acquisition reason
    rather than a division of labour, and upstream already has one that does.
    """
    lanes = {lane["name"]: lane for lane in body(client)["lanes"]}
    registry = enrich.cache_lanes()

    for name, lane in lanes.items():
        upstream = registry[name]
        expected = (
            # A per-host lane has an `ensure` that fetches from the source itself: nothing published to pull (V36).
            "buildable" if upstream.per_host
            else "pullable" if upstream.ensure is not None
            else "buildable" if upstream.rebuild is not None
            else "none"
        )
        assert lane["route"] == expected, name
        if expected != "pullable":
            assert lane["route_reason"], f"{name} has no route and no recorded reason for it"


def test_an_unreadable_directory_is_partial_and_not_absent(tmp_path) -> None:
    """The state that sends an operator somewhere else, driven through the real resolver.

    A directory holding something that is not a readable snapshot is exactly what `prepare_lane`
    refuses to act on — provisioning never deletes — so reporting it as `absent` would tell an
    operator to run a pull that is going to decline.
    """
    junk = tmp_path / "half-a-clinvar"
    junk.mkdir()
    (junk / "clinvar.parquet.part").write_bytes(b"not a snapshot")

    settings = Settings(
        db_path=tmp_path / "registry.db",
        storage_backend="local",
        storage_root=tmp_path / "artifacts",
        clinvar_cache=junk,
    )
    lanes = {lane.name: lane for lane in enrich.lane_status(settings, lane_readers()).lanes}

    assert lanes["clinvar"].state == "partial"
    assert lanes["clinvar"].configured is True
    assert lanes["clinvar"].release is None


def test_a_partial_lane_says_what_is_wrong_with_its_files_and_names_no_path(tmp_path, monkeypatch) -> None:
    """0.45: the one lane that can judge its own files (the HLA lists) says which one, through upstream's real check."""
    lane = enrich.cache_lanes()["ipd_imgt_hla"]
    junk = tmp_path / "half-the-hla-lists"
    junk.mkdir()
    (junk / "stray.txt").write_text("not a list")
    monkeypatch.setenv(lane.env_var, str(junk))
    said = {found.name: found for found in enrich.lane_status(Settings(db_path=tmp_path / "r.db"), {}).lanes}
    hla = said["ipd_imgt_hla"]
    assert hla.state == "partial" and hla.partial_reason and str(tmp_path) not in hla.partial_reason
    assert lane.occupied_reason(junk), "upstream no longer says why; the field above is empty for good"
    assert all(found.partial_reason is None for found in said.values() if found.state != "partial")


def test_a_configured_but_empty_directory_is_absent(tmp_path) -> None:
    """The other side of the same discrimination: empty is absent, occupied is partial."""
    empty = tmp_path / "nothing-here"
    empty.mkdir()

    settings = Settings(
        db_path=tmp_path / "registry.db",
        storage_backend="local",
        storage_root=tmp_path / "artifacts",
        clinvar_cache=empty,
    )
    lanes = {lane.name: lane for lane in enrich.lane_status(settings, lane_readers()).lanes}

    assert lanes["clinvar"].state == "absent"
    assert lanes["clinvar"].configured is True


def test_a_licence_gated_lane_says_why_a_pull_would_decline(client: TestClient) -> None:
    """"Not provisioned" and "will never arrive under this declared use" are different instructions.

    Computed with the enricher's own `check_declared_use`, so the report agrees with the gate that
    would later refuse rather than describing a parallel policy.
    """
    lanes = {lane["name"]: lane for lane in body(client)["lanes"]}
    registry = enrich.cache_lanes()

    gated = {name for name, lane in registry.items() if lane.terms is not None}
    assert gated, "the fixture registry carries no licence-gated lane to check"
    assert {name for name, lane in lanes.items() if lane["licence_gated"]} == gated

    # Under the default `unstated`, a no-sale source is skipped with a reason rather than taken.
    skipping = {name for name in gated if lanes[name]["licence_skip"]}
    assert skipping, "every gated lane claimed unstated use was fine, which contradicts the gate"


def test_a_deployment_without_the_network_tier_says_so_once(monkeypatch, settings: Settings) -> None:
    """Fourteen absent lanes and one missing package are different reports.

    A client that cannot tell them apart tells an operator to provision snapshots on a box that has
    nothing to read them with.
    """
    monkeypatch.setattr(enrich, "cache_lanes", dict)
    report = enrich.lane_status(settings, lane_readers())

    assert report.enricher_available is False
    assert report.lanes == []


def test_two_deployments_in_one_process_do_not_share_a_memoized_report(tmp_path) -> None:
    """The TTL is keyed on what the report depends on, not held in a single slot.

    A single slot is right until something builds two apps — this suite does, production and polygon
    — and then the second reads the first's answer for the length of the TTL.
    """
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "stray.part").write_bytes(b"x")

    plain = Settings(
        db_path=tmp_path / "a.db", storage_backend="local", storage_root=tmp_path / "sa",
    )
    pinned = Settings(
        db_path=tmp_path / "b.db", storage_backend="local", storage_root=tmp_path / "sb",
        clinvar_cache=occupied,
    )

    with TestClient(create_app(plain)) as first, TestClient(create_app(pinned)) as second:
        a = {lane["name"]: lane for lane in body(first)["lanes"]}
        b = {lane["name"]: lane for lane in body(second)["lanes"]}

    assert b["clinvar"]["state"] == "partial"
    assert b["clinvar"]["configured"] is True
    assert a["clinvar"]["configured"] is False
    assert a["clinvar"]["state"] != "partial" or a["clinvar"]["release"] is not None


def test_a_present_lane_reports_its_release_or_says_it_could_not_be_read(
    client: TestClient,
) -> None:
    """`release: null` must never be a placeholder — a caller has to tell a release from silence."""
    for lane in body(client)["lanes"]:
        # A `stale` lane (0.40) is on disk and read locally, so it names its release too, and says why it is stale.
        assert (lane["stale_reason"] is not None) == (lane["state"] == "stale")
        if lane["state"] not in ("present", "stale"):
            assert lane["release"] is None
            continue
        assert lane["release"] is None or lane["release"].strip()
        if lane["release"] is not None:
            assert lane["release_unreadable"] is False


def test_a_closed_live_leg_is_said_up_front_and_a_flipped_switch_is_never_served_stale(
    tmp_path, monkeypatch
) -> None:
    """S30 (0.32): `/caches` names each operator-gated live leg of the proxy and whether it is open.

    Two deployments identical but for the switch, in one process and inside the TTL: the lane walk is
    memoized on what it depends on, which the switches are not, so the legs are read per request. And the
    report and the pass read one predicate: the setting `/caches` names for a closed leg is the one the
    skip names, and setting that variable is what opens it.
    """
    from just_dna_registry.services import passes

    common = {"storage_backend": "local"}
    closed = Settings(db_path=tmp_path / "a.db", storage_root=tmp_path / "sa", **common)
    opened = closed.model_copy(update={"hint_allow_gnomad": True, "db_path": tmp_path / "b.db"})
    with TestClient(create_app(closed)) as first, TestClient(create_app(opened)) as second:
        a = {leg["upstream"]: leg for leg in body(first)["proxy_live_legs"]}
        b = {leg["upstream"]: leg for leg in body(second)["proxy_live_legs"]}

    assert set(a) == set(passes.OPERATOR_GATED_LEGS) and len(a) >= 2
    assert a["gnomad"]["open"] is False and b["gnomad"]["open"] is True
    assert {"frequencies", "gene-metrics"} <= set(a["gnomad"]["passes"])
    assert a["gnomad"]["hint_flags"] == ["frequencies"]
    assert "alphagenome expression" in a["alphagenome"]["passes"]

    skip = passes._frequencies(tmp_path, closed, offline=False, clients=None)
    assert skip.status == "skipped" and a["gnomad"]["setting"] in skip.detail

    monkeypatch.setattr(passes, "_atlas_client_available", lambda: True)  # the switches are what is asked here
    for upstream, leg in a.items():
        assert (leg["closed_because"] is None) is leg["open"], leg
        assert leg["passes"] or leg["hint_flags"], f"{upstream} reaches nothing"
        monkeypatch.setenv(leg["setting"], "true")
        assert passes.leg_open(Settings(), upstream) is True, leg["setting"]


def test_a_leg_switched_on_without_its_client_is_closed_and_says_so(tmp_path, monkeypatch) -> None:
    """S46 (0.43): the polygon had the Atlas switched on and no `[atlas]` extra, was reported open, and failed every
    request. Upstream's own flag decides, the report and the pass give one reason, and nothing is charged."""
    import just_dna_enricher.expression as expression

    from just_dna_registry.services import passes

    settings = Settings(
        db_path=tmp_path / "a.db", storage_backend="local", storage_root=tmp_path / "sa", proxy_alphagenome=True
    )
    interval = passes.ExpressionInterval("CYP2C19", "10", 94762000, 94772000, plan_only=True)

    def leg() -> dict:
        with TestClient(create_app(settings)) as client:
            return next(x for x in body(client)["proxy_live_legs"] if x["upstream"] == "alphagenome")

    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", False)
    closed = leg()
    assert closed["open"] is False and "`atlas` extra" in closed["closed_because"]
    skip = passes._expression(tmp_path, settings, False, interval)
    assert skip.status == "skipped" and closed["closed_because"] in skip.detail
    assert passes.estimate_charges({}, ["alphagenome expression"], settings) == {}

    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", True)
    opened = leg()
    assert opened["open"] is True and opened["closed_because"] is None
    assert passes.estimate_charges({}, ["alphagenome expression"], settings) == {"alphagenome": 1}


def test_the_live_legs_are_said_on_a_deployment_without_the_network_tier(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(enrich, "cache_lanes", dict)
    settings = Settings(db_path=tmp_path / "a.db", storage_backend="local", storage_root=tmp_path / "sa")
    report = caches_router._fresh(settings)
    assert report.enricher_available is False and report.proxy_live_legs


def test_an_absent_lane_says_what_provisioning_it_costs_here(settings: Settings, monkeypatch, tmp_path) -> None:
    """The closure less what is present (the liaison's C15). `mitomap_miss` stores under a megabyte and its
    closure is a ClinVar download; with ClinVar on the box, that part costs nothing. Expected figures are
    upstream's own (`provisioning_closure`, `approx_mb`), never constants."""
    import dataclasses

    from just_dna_enricher import caches
    from just_dna_enricher.caches import provisioning_closure

    lanes = enrich.cache_lanes()
    derived = next(lane for lane in lanes.values() if lane.parents)
    closure = [member.name for member in provisioning_closure(derived)]
    held = closure[0]
    assert len(closure) >= 2 and held != derived.name, "no derived lane with a parent; the test reads nothing"
    # What `lane_status` reads: upstream's own projection, here of a box that holds one lane and nothing else.
    monkeypatch.setattr(caches, "lane_status", lambda asked, locations: [
        caches.LaneStatus(lane, "present", tmp_path, path=tmp_path) if lane.name == held
        else caches.LaneStatus(lane, "absent", tmp_path) for lane in asked
    ])
    report = {lane.name: lane for lane in enrich.lane_status(settings, lane_readers()).lanes}
    assert [name for name, lane in report.items() if lane.state == "present"] == [held]

    fetch = [n for n in closure if n != held]
    assert report[derived.name].provision_lanes == fetch
    assert report[derived.name].provision_mb == sum(lanes[n].approx_mb for n in fetch)
    assert report[derived.name].approx_mb == derived.approx_mb
    assert (report[held].provision_lanes, report[held].provision_mb) == ([], 0)

    # A lane in the closure that states no size makes the figure unknown, never a smaller number.
    unsized = {**lanes, fetch[0]: dataclasses.replace(lanes[fetch[0]], approx_mb=None)}
    monkeypatch.setattr(enrich, "cache_lanes", lambda: unsized)
    again = {lane.name: lane for lane in enrich.lane_status(settings, lane_readers()).lanes}
    assert again[derived.name].provision_mb is None and again[derived.name].provision_lanes == fetch


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a directory whatever its mode")
def test_an_unreadable_lane_is_its_own_state_and_stops_nothing(tmp_path, capsys) -> None:
    """0.39 (format 0.12, RM509, the correspondence seat's E1): a resolver raises `LaneInspectionError` on a lane
    it cannot inspect, where 0.11 answered `None`. Measured on whale before this: one such lane stopped the
    server booting and made `/caches` a 500. Now the server boots, the lane is `unreadable` (never `absent`,
    whose remedy is a pull that meets the same directory), its reason names no path, and the sweep's gates
    refuse with that reason rather than raising. Driven through the real resolver: the directory is mode 000."""
    locked = tmp_path / "locked-lane"
    locked.mkdir()
    settings = Settings(
        db_path=tmp_path / "registry.db", storage_backend="local", storage_root=tmp_path / "artifacts",
        ensembl_cache=locked, dbsnp_history_cache=locked,
    )
    locked.chmod(0)
    try:
        lane = enrich.cache_lanes()["ensembl"]
        with pytest.raises(OSError):  # the anchor: upstream really raises here, so the rest is not vacuous
            lane.resolve(locked)

        capsys.readouterr()
        app = create_app(settings)  # boots: the offline boot check reads this lane
        # `configure_logging` writes the registry's records to stdout and does not propagate them.
        boot = " ".join(line for line in capsys.readouterr().out.splitlines() if "enrichment is offline" in line)
        assert "ensembl snapshot is here but" in boot and "Permission denied" in boot, boot
        assert "not provisioned: ensembl" not in boot  # the remedy for absent is the wrong one
        with TestClient(app) as client:
            raw = client.get("/api/v1/caches")
            assert raw.status_code == 200, raw.text
            lanes = {item["name"]: item for item in raw.json()["lanes"]}
        assert lanes["ensembl"]["state"] == "unreadable"
        assert lanes["dbsnp_history"]["state"] == "unreadable"
        assert "Permission denied" in lanes["ensembl"]["unreadable_reason"]
        assert str(locked) not in raw.text and str(tmp_path) not in raw.text
        assert "ensembl" not in lanes["ensembl"]["provision_lanes"]  # nothing to fetch: a pull is the wrong move
        assert lanes["clinvar"]["state"] != "unreadable"  # only the locked lanes

        assert enrich.lane_presence(settings)["ensembl"] is None
        assert set(enrich.lane_inspection(settings).unreadable) >= {"ensembl", "dbsnp_history"}
        why = enrich.snapshot_not_current(settings)
        assert why is not None and "cannot read" in why and str(locked) not in why
        why = enrich.missing_rederive_lane(settings)
        assert why is not None and "dbsnp_history" in why and "cannot read" in why

        plan = plan_drops(settings, ["ensembl", "clinvar"], leftovers=True)  # lists, never raises
        assert set(plan.unreadable) == {"ensembl"} and "clinvar" not in plan.unreadable
        assert all(drop.lane not in {"ensembl", "dbsnp_history"} for drop in plan.drops)
    finally:
        locked.chmod(0o755)


def test_a_lane_each_host_fetches_for_itself_is_not_called_published(tmp_path) -> None:
    """0.39.2 (integration ledger V36): `ipd_imgt_hla` has an `ensure` stage, so it read as published, with no reason."""
    from just_dna_enricher.caches import CACHE_LANES

    per_host = {lane.name: lane.unpublished for lane in CACHE_LANES if lane.per_host}
    assert per_host, "upstream has no per-host lane any more; drop the arm"
    report = enrich.lane_status(Settings(db_path=tmp_path / "r.db"), {})
    said = {lane.name: (lane.route, lane.route_reason) for lane in report.lanes if lane.name in per_host}
    assert said == {name: ("buildable", why) for name, why in per_host.items()} and all(per_host.values())


def test_a_lane_whose_tables_differ_in_terms_names_them(client: TestClient) -> None:
    """`null` is an older server's answer, so a lane with nothing to name says `{}`."""
    stated = {lane["name"]: lane["table_terms"] for lane in body(client)["lanes"]}
    own = {name: {table for table, _ in lane.table_terms} for name, lane in enrich.cache_lanes().items()}
    assert own["cpic"], "upstream states no table of its own any more; the test reads nothing"
    assert {name: set(tables) for name, tables in stated.items()} == {name: own[name] for name in stated}
    assert all(terms["commercial_use"] is True for terms in stated["cpic"].values())
