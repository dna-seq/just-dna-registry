"""`/api/v1/hint/*` — the enricher's authoring lookups, proxied and metered.

What is ours to test is not the lookups (upstream's, and already covered there) but the three things
this layer adds: who may ask what, whether the answer leaks this server's filesystem, and whether the
meter charges the right upstream for the right shape of request.

The claim the whole release rests on gets its own test with the socket tripwire armed: a batch of
keys against a provisioned snapshot must charge **nothing** and reach **nothing**.
"""

import json
from pathlib import Path

import polars as pl
import pytest
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _app,
    no_network,
    pinned_environment,
)

from just_dna_registry import pacing
from just_dna_registry.config import Settings
from just_dna_registry.services import hints as hint_service


def _real(lane: str):
    from just_dna_enricher.caches import LANES_BY_NAME

    return LANES_BY_NAME[lane].resolve()


_ENSEMBL = _real("ensembl")


def test_anonymous_callers_get_the_free_tier_and_nothing_else(tmp_path) -> None:
    """The offline tier is the product; the online tier is the one that spends our IP's standing.

    An anonymous online hint would let one caller throttle every publisher on the box against a gnomAD
    limit nobody can buy out of, and the ledger needs a stable identity for its cooldown to mean
    anything — a shared NAT makes the IP branch worthless as a key.
    """
    client = _app(tmp_path)

    free = client.get("/api/v1/hint/variant", params={"rsid": "rs4244285", "offline": True})
    assert free.status_code == 200, free.text
    assert free.json()["cost"]["charged"] == {}

    paid = client.get("/api/v1/hint/variant", params={"rsid": "rs4244285", "offline": False})
    assert paid.status_code == 401
    assert paid.json()["detail"]["error"] == "online_hint_needs_a_token"


def test_gnomad_is_behind_its_own_switch_and_off_by_default(tmp_path) -> None:
    """It is the same allowance `/check?frequencies=true` needs to gate a publish."""
    client = _app(tmp_path)
    resp = client.get(
        "/api/v1/hint/variant",
        params={"rsid": "rs4244285", "offline": False, "frequencies": True},
        headers=_AUTH,
    )

    assert resp.status_code == 403
    assert resp.json()["detail"]["error"] == "gnomad_not_enabled"
    assert "no key purchasable at any price" in resp.json()["detail"]["errors"][0]


def test_a_hint_with_no_key_is_refused_rather_than_answered_emptily(tmp_path) -> None:
    client = _app(tmp_path)
    resp = client.get("/api/v1/hint/variant", params={"offline": True})

    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "hint_needs_a_key"


def test_no_snapshot_path_reaches_the_wire(tmp_path) -> None:
    """The end-to-end claim, which now rests on upstream's split rather than on our scrubbing.

    Enricher 0.7 answered our S93: `checked` is labels, `snapshots` is the one field holding paths,
    and the findings interpolate the label. So what this asserts is that **we drop `snapshots` and
    report the rest** — the same guarantee, reached by not carrying the path rather than by removing
    it afterwards.

    Kept at the rendered-body level on purpose. The field-level guard next door says which fields are
    dropped; this says no path reached the wire by *any* route, including a third-party error string
    nobody thought to look at. Asserted against the path this deployment is actually configured with,
    rather than a list of likely prefixes — a prefix list passes on a box whose caches live somewhere
    it did not think of.
    """
    cache = tmp_path / "pretend-ensembl"
    cache.mkdir()
    (cache / "stray.parquet").write_bytes(b"x")

    client = _app(tmp_path, ensembl_cache=cache)
    resp = client.get("/api/v1/hint/variant", params={"rsid": "rs4244285", "offline": True})

    assert resp.status_code == 200, resp.text
    body = resp.json()
    raw = json.dumps(body)

    # **An absence assertion needs its haystack floored, or it passes on an empty one.** This is the
    # inverse of the split-that-becomes-everything: there the block grows until every name is
    # "present", here the payload shrinks until no path is "absent". Both end with the check reporting
    # success about something it never examined. So the body is shown to be the answer we asked for
    # before anything is asserted to be missing from it.
    assert body["rsid"] == "rs4244285"
    assert "cost" in body and "served_from" in body["cost"]
    assert len(raw) > 200, f"the payload is {len(raw)} bytes — too small to have carried an answer"

    assert str(cache) not in raw
    assert str(tmp_path) not in raw


def test_checked_is_reported_as_given_because_upstream_made_it_label_only() -> None:
    """No mapping, and the absence of one is the assertion.

    Enricher 0.7 answered our S93 by splitting the two: `checked` carries labels and `snapshots`
    carries paths. Translating `checked` would re-derive what upstream already states — and worse, a
    mapping that passes an unrecognized entry through unchanged would let a path escape silently if
    one ever came back, rather than failing.
    """
    assert hint_service.HintScrubber.served_from({"clinvar", "ensembl-live"}) == [
        "clinvar",
        "ensembl-live",
    ]

    # **And a path is withheld, not mapped and not passed on.** The floor cannot express this: the
    # split landed after `0.7.0` existed as a version, so an install can satisfy
    # `just-dna-enricher>=0.7.0` and still hand us `str(reference)`. Asserted on the *shape* — no
    # member may contain a separator — rather than against a list of paths this box happens to have,
    # which is the form that also covers a snapshot the deployment never configured.
    mixed = {"clinvar", "/data/just-dna-cache/ensembl", "ensembl-live", "C:\\caches\\clinvar"}
    served = hint_service.HintScrubber.served_from(mixed)
    assert served == ["clinvar", "ensembl-live"]
    assert all("/" not in entry and "\\" not in entry for entry in served)


def test_a_path_surviving_in_third_party_error_text_is_still_scrubbed(tmp_path) -> None:
    """The one scrub left, and upstream names why it has to stay.

    A duckdb failure's own first line contains the file it could not read, and the enricher keeps that
    sentence deliberately as evidence. The hint's own `snapshots` map is the exact label-to-path pair
    for that lookup, which beats the deployment-wide map this falls back on.
    """
    from just_dna_registry.config import Settings

    settings = Settings(
        db_path=tmp_path / "r.db", storage_backend="local", storage_root=tmp_path / "s",
        clinvar_cache=tmp_path / "cv",
    )
    (tmp_path / "cv").mkdir()
    scrub = hint_service.HintScrubber.build(settings)

    assert "<clinvar snapshot>" in scrub.text(f"IO Error: no such file {tmp_path / 'cv'}")
    # And via the hint's own map, which covers a lane this deployment never configured.
    elsewhere = "/somewhere/else/pubmind"
    assert "<pubmind snapshot>" in scrub.text(
        f"IO Error: {elsewhere}/x.parquet", {"pubmind": elsewhere}
    )


def test_every_field_the_enricher_reports_about_a_variant_survives_the_proxy() -> None:
    """A field dropped in the model is a fact a thin client cannot get any other way.

    `pubmind` was missing until a consumer asked what the shape was, which is exactly how a silent
    omission is found — nothing fails, the answer is just quietly smaller.

    **Three deliberate exceptions, and one of them changed meaning under an unchanged name.**
    `rsid_status` is flattened into `rsid_state` / `rsid_current`, so no consumer carries a nested
    dataclass. `checked` is reported as `cost.served_from`, which is a rename and no longer a scrub:
    enricher 0.7 made it label-only in answer to our own S93. `snapshots` is the field that now holds
    the paths, and it is **dropped rather than scrubbed** — upstream built it to be droppable, in
    their words *"the one place a path lives in the payload, so a host that does not want to publish
    its layout drops this field and audits nothing else"*.
    """
    import dataclasses

    from just_dna_enricher.lookup import VariantHint

    from just_dna_registry.models.api import VariantHintReport

    upstream = {f.name for f in dataclasses.fields(VariantHint)}
    ours = set(VariantHintReport.model_fields)

    assert upstream - ours == {"checked", "rsid_status", "snapshots"}, (
        "a field of the enricher's variant hint is not reported by the proxy"
    )
    assert {"rsid_state", "rsid_current"} <= ours, "rsid_status was flattened into nothing"
    # 0.39 (enricher 0.12, RM529): `live_asked` is the sibling that says which history produced the state, so
    # it is flattened too. Read off upstream's dataclass, so the day it renames the field this fails.
    from just_dna_enricher.identifiers import RsidStatus

    # 0.40 (V13): every field of it, each as `rsid_<name>`; `rsid` is the hint's own.
    fields = {f.name for f in dataclasses.fields(RsidStatus)}
    assert {"state", "live_asked", "warning", "source_release", "history_targets"} <= fields
    assert {f"rsid_{name}" for name in fields - {"rsid"}} <= ours
    assert "rsid_warning_code" in ours, "a CodedWarning is a sentence and a code"
    assert "cost" in ours


def test_every_field_of_the_other_three_hint_shapes_survives_the_proxy() -> None:
    """The same guard the variant shape has, over the three that did not have one.

    **Written because the one guard that existed is the only reason the `checked`/`snapshots`
    inversion was caught**, and it covered one of four shapes. A meaning moving under an unchanged
    name is the failure class with no symptom — nothing raises, nothing goes red, the answer is just
    about a different thing — and no roster or route test can see it. The venv moved four upstream
    rounds in a day; "no test broke" is a weaker statement than this one.

    `recovery` is the single deliberate exception: `OldAssemblyHint` nests an `RsidRecovery` and we
    inline its fields, so that a consumer carries no upstream dataclass. Asserted by inlining rather
    than waved through — every field of the nested type has to appear on ours.
    """
    import dataclasses

    from just_dna_enricher.grch37 import RsidRecovery
    from just_dna_enricher.identifiers import GeneStatus, TraitStatus
    from just_dna_enricher.lookup import CitationHint, OldAssemblyHint

    from just_dna_registry.models.api import (
        CitationHintReport,
        GeneHintReport,
        OldAssemblyHintReport,
        TraitHintReport,
    )

    cases = [
        (CitationHint, CitationHintReport, set()),
        (OldAssemblyHint, OldAssemblyHintReport, {"recovery"}),
        (GeneStatus, GeneHintReport, set()),
        (TraitStatus, TraitHintReport, set()),
    ]
    for upstream_type, ours, expected_exceptions in cases:
        # A leading underscore is upstream's own word that a field is private (enricher 0.8.7's
        # `RsidRecovery._overlapping`, RM444: "private on a patch line"); what it decides reaches us as text.
        upstream = {f.name for f in dataclasses.fields(upstream_type) if not f.name.startswith("_")}
        mine = set(ours.model_fields)
        assert upstream - mine == expected_exceptions, (
            f"{upstream_type.__name__} has a field {ours.__name__} does not report: "
            f"{sorted(upstream - mine - expected_exceptions)}"
        )
        assert "cost" in mine, f"{ours.__name__} does not say what the answer cost"

    # The nested type is inlined, so its fields are the assertion rather than its name.
    #
    # **Floored, and it is the one check in this module the loop above does not cover.** `RsidRecovery`
    # is not in `cases`, so an emptied version of it leaves every assertion up there passing while
    # `set() <= anything` passes here too — the inlining would read as complete because there was
    # nothing to inline. The loop protects the four it walks by *direction*: a foreign set on the left
    # of a `<=` fails when it empties, which is why only this one needed a count.
    recovery = {f.name for f in dataclasses.fields(RsidRecovery) if not f.name.startswith("_")}
    assert len(recovery) >= 6, (
        f"RsidRecovery reports only {len(recovery)} fields — read that as the dataclass moving, not "
        f"as the inlining being complete"
    )
    assert recovery <= set(OldAssemblyHintReport.model_fields), (
        f"RsidRecovery fields lost in the inlining: "
        f"{sorted(recovery - set(OldAssemblyHintReport.model_fields))}"
    )


def test_a_findings_code_survives_the_json_step(tmp_path) -> None:
    """RM634: a caller is told to match the code, and a `CodedWarning` is a `str`, so serializing it alone loses it."""
    from types import SimpleNamespace

    from just_dna_compiler.hints import Finding
    from just_dna_format.findings import CodedWarning

    from just_dna_registry.services.hints import HintScrubber, _findings

    found = [
        Finding(None, "pmid", "warning", CodedWarning("citation_not_open_access", "not open access")),
        Finding(None, "pmid", "info", "a plain sentence"),
    ]
    rows = _findings(SimpleNamespace(findings=found), HintScrubber())
    assert [(r["message"], r["code"]) for r in rows] == [
        ("not open access", "citation_not_open_access"), ("a plain sentence", None),
    ]


def test_the_lane_attributes_the_dashboard_reads_all_exist() -> None:
    """`lane_status` reads ten attributes off `CacheLane`, and a rename is silent until it is not.

    `getattr`-free by design — the service reads them directly, so a removed attribute is an
    `AttributeError` at request time rather than a quiet `None`. This is what turns that into a test
    failure instead, on a tier whose registry grew a lane and three fields in one release.
    """
    from just_dna_enricher.caches import CACHE_LANES

    read_by_the_dashboard = (
        "name", "subdir", "serves", "build_command", "resolve", "default_dir",
        "env_var", "rebuild", "ensure", "terms", "unpublished", "unbuilt",
        "release_label", "parents",
    )
    assert CACHE_LANES, "the enricher reports no lanes at all"
    for lane in CACHE_LANES:
        missing = [name for name in read_by_the_dashboard if not hasattr(lane, name)]
        assert not missing, f"{lane.name} lost {missing}"


def test_the_charge_is_shaped_by_which_legs_will_run() -> None:
    """NCBI only with an rsID, gnomAD only with frequencies, nothing at all offline.

    `_check_rsid_currency` returns immediately without an rsID, so charging a coordinate-only lookup
    would bill for a request that is never made — and it runs on *every* online rsID lookup even when
    the snapshot answers, because dbSNP merge status has no snapshot in this tree.
    """
    assert hint_service.variant_charges(rsid="rs1", frequencies=False, offline=True) == {}
    assert hint_service.variant_charges(rsid="rs1", frequencies=True, offline=True) == {}
    assert hint_service.variant_charges(rsid=None, frequencies=False, offline=False) == {}
    assert hint_service.variant_charges(rsid="rs1", frequencies=False, offline=False) == {"ncbi": 1}
    assert hint_service.variant_charges(rsid="rs1", frequencies=True, offline=False) == {
        "ncbi": 1, "gnomad": 1,
    }


def test_ensembl_is_reconciled_from_the_structured_member_not_from_prose() -> None:
    """A warning's wording is upstream's to change; only the pinned member is an API."""

    class _Hint:
        checked = {"/some/snapshot", "ensembl-live"}

    class _Cached:
        checked = {"/some/snapshot"}

    assert hint_service.reconcile_ensembl(_Hint(), {"ncbi": 1}) == {"ncbi": 1, "ensembl": 1}
    assert hint_service.reconcile_ensembl(_Cached(), {"ncbi": 1}) == {"ncbi": 1}


def test_the_ledger_is_grounded_in_the_clients_that_actually_pace(tmp_path) -> None:
    """`EutilsClient` picks 10/s with a key and 3/s without, so a constant describes the wrong box."""
    client = _app(tmp_path)
    ledger = client.app.state.pace_ledger

    assert ledger.intervals, "no interval was read off a client, so the decay is guessing"
    assert set(ledger.intervals) <= set(pacing.UPSTREAMS)
    assert ledger.interval_for("gnomad") == 6.0


def test_a_decayed_pace_comes_back_as_a_429_that_names_the_upstream_and_the_remedy(tmp_path) -> None:
    """Past the inline-absorb threshold the honest answer is a header, not a held connection.

    The remedy has to be the one true for *that* upstream: gnomAD sells no key at any price, so a
    message telling a caller to buy one is a lie they can check.
    """
    # gnomAD switched on deliberately: with the default off this test would answer 403 and skip
    # itself, which is a test that never runs. The switch is the deployment's, the decay is not.
    client = _app(tmp_path, hint_allow_gnomad=True)
    ledger = client.app.state.pace_ledger

    # Walk this identity far past the gnomAD allowance, then ask for something that charges it.
    # `_rate_identity` keys an anonymous caller by IP and a bearer by its prefix, so the key here is
    # the one the request will present.
    ledger.charge("key:mk_live_testkey", {"gnomad": ledger.budget_for("gnomad") * 8})

    resp = client.get(
        "/api/v1/hint/variant",
        params={"rsid": "rs4244285", "offline": False, "frequencies": True},
        headers=_AUTH,
    )

    assert resp.status_code == 429, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "hint_pace_decayed"
    assert detail["upstream"] == "gnomad"
    assert "no API key at any price" in detail["remedy"]
    assert int(resp.headers["Retry-After"]) >= 1


def test_an_online_batch_of_frequencies_is_refused_rather_than_started(tmp_path) -> None:
    """128 keys at six seconds apiece is 12.8 minutes against a request that will not live that long."""
    client = _app(tmp_path)
    resp = client.post(
        "/api/v1/hint/variants",
        params={"offline": False, "frequencies": True},
        json={"keys": [{"rsid": "rs4244285"}]},
        headers=_AUTH,
    )

    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "frequencies_not_batchable"


def test_the_online_batch_cap_is_far_below_the_offline_one(tmp_path) -> None:
    """The bound is what can finish inside one request, not a round number.

    An online batch runs its misses sequentially at the upstream's own pace; an offline one is duckdb.
    """
    client = _app(tmp_path)
    settings = client.app.state.settings
    assert settings.hint_max_batch_online < settings.hint_max_batch

    keys = [{"rsid": f"rs{n}"} for n in range(settings.hint_max_batch_online + 1)]
    resp = client.post(
        "/api/v1/hint/variants", params={"offline": False}, json={"keys": keys}, headers=_AUTH
    )

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "too_many_variants"
    assert detail["limit"] == settings.hint_max_batch_online


@pytest.mark.skipif(_ENSEMBL is None, reason="this box has no Ensembl snapshot")
def test_a_batch_against_a_provisioned_snapshot_charges_nothing_and_reaches_nothing(tmp_path) -> None:
    """**The claim the release rests on**, with the socket tripwire armed.

    `no_network` makes any non-loopback connection raise, so a batch that quietly egressed would fail
    here rather than merely costing something. Zero charge and zero egress on a provisioned box is the
    number that makes this worth deploying — if it ever stops being true, the caching proxy is a proxy
    and not a cache.
    """
    client = _app(tmp_path, ensembl_cache=_ENSEMBL)
    keys = [{"rsid": rs} for rs in ("rs4244285", "rs1799853", "rs1057910", "rs12248560")]

    resp = client.post("/api/v1/hint/variants", params={"offline": True}, json={"keys": keys})

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total_charged"] == {}
    assert len(body["results"]) == len(keys)
    assert all(result["cost"]["charged"] == {} for result in body["results"])

    placed = [r for r in body["results"] if r["loci"]]
    assert placed, "no key resolved, so this proved nothing about answering from a snapshot"
    assert all("ensembl" in " ".join(r["cost"]["served_from"]) for r in placed)


def _spent(client) -> dict[str, int]:
    return {upstream: entry.spent for (_who, upstream), entry in client.app.state.pace_ledger._entries.items()}


def test_an_old_assembly_hint_is_charged_to_the_service_it_asks(tmp_path, monkeypatch) -> None:
    """0.39.2 (integration ledger V21): the leg is Ensembl's GRCh37 service, twice at most, and was charged to NCBI."""
    import inspect

    from just_dna_enricher import lookup

    assert "grch37" in inspect.getsource(lookup.lookup_old_assembly), "upstream's leg moved: read the charge again"
    client = _app(tmp_path, enrich_offline=False)

    def stop(**_kw):
        return hint_service.HintAnswer(
            payload={"chrom": "1", "start": 1000, "outcome": "not_found"},
            charges=hint_service.old_assembly_charges(offline=False), served_from=[],
        )

    monkeypatch.setattr(hint_service, "run_old_assembly", stop)
    asked = client.get("/api/v1/hint/old-assembly", params={"chrom": "1", "start": 1000}, headers=_AUTH)
    assert asked.status_code == 200, asked.text
    assert asked.json()["cost"]["charged"] == {"ensembl": 2} and _spent(client) == {"ensembl": 2}
    assert hint_service.old_assembly_charges(offline=True) == {}


def test_a_single_hint_records_the_ensembl_unit_its_answer_spent(tmp_path, monkeypatch) -> None:
    """V55: the batch route metered the live-Ensembl unit and the single route dropped it, so asking one key at a
    time was the cheaper way to spend the same upstream."""
    client = _app(tmp_path, enrich_offline=False)
    spends = {"ncbi": 1, "ensembl": 1}
    monkeypatch.setattr(
        hint_service, "run_variant",
        lambda **_kw: hint_service.HintAnswer(payload={"rsid": "rs1"}, charges=dict(spends), served_from=[]),
    )
    paid = client.get("/api/v1/hint/variant", params={"rsid": "rs1", "offline": False}, headers=_AUTH)
    assert paid.status_code == 200, paid.text
    assert paid.json()["cost"]["charged"] == spends and _spent(client) == spends


def test_a_batch_shares_one_answer_run(tmp_path, monkeypatch) -> None:
    """0.39.2 (integration ledger V29): upstream observes each source's release once per run, and a lookup outside
    one opens its own, so every key of a batch asked again."""
    from just_dna_enricher.answer_store import answer_run

    runs = []

    def lookup(**_kw):
        with answer_run() as run:
            runs.append(run)
        return hint_service.HintAnswer(payload={"loci": []}, charges={}, served_from=[])

    monkeypatch.setattr(hint_service, "run_variant", lookup)
    keys = [{"rsid": "rs1"}, {"rsid": "rs2"}]
    asked = hint_service.run_variant_batch(settings=None, scrub=None, keys=keys, frequencies=False, offline=False)
    assert len(asked) == 2 and len(runs) == 4 and len({id(run) for run in runs}) == 1


@pytest.mark.parametrize(
    ("asked", "handed"),
    [("332", "rs332"), ("RS332", "rs332"), (" rs332 ", "rs332"), ("rs332", "rs332"),
     ("rs33x", "rs33x"), ("NM_1", "NM_1"), ("", ""), (None, None)],
)
def test_an_rsid_is_handed_upstream_under_one_spelling(asked, handed) -> None:
    assert hint_service.rsid_key(asked) == handed


def _dbsnp_history(where: Path, unsupported: tuple[dict, ...] = ()) -> Path:
    """A dbSNP-history lane of one merge, rs332's, under the release label the installed reader requires, and the
    withdrawn records `unsupported` names."""
    from just_dna_enricher import dbsnp_history as upstream

    lane = where / "dbsnp_history"
    (lane / "data").mkdir(parents=True)
    pl.DataFrame({"rs": [332], "target": [121909001]}).write_parquet(lane / "data" / upstream.HISTORY_MERGED)
    pl.DataFrame(
        list(unsupported),
        schema={"rs": pl.Int64, "chrom": pl.String, "start": pl.Int64, "ref": pl.String, "alts": pl.String}
    ).write_parquet(lane / "data" / upstream.HISTORY_UNSUPPORTED)
    build = str(upstream.DBSNP_HISTORY_BUILD)
    (lane / "release.json").write_text(json.dumps({"dataset": f"dbsnp_{build}", "source_release": build}))
    return lane


def test_a_bare_number_is_never_answered_with_another_rsids_merge(tmp_path) -> None:
    """Through 0.39.2 `12332` answered `merged` into rs121909001, which is rs332's record: upstream's history
    reader drops two characters (RM647). Over a history holding rs332's merge and nothing for rs12332."""
    history = _dbsnp_history(tmp_path)
    settings = Settings(dbsnp_history_cache=history, ensembl_cache=tmp_path / "none", clinvar_cache=tmp_path / "none",
                        pubmind_cache=tmp_path / "none")

    def ask(rsid: str) -> dict:
        return hint_service.run_variant(
            settings=settings, scrub=hint_service.HintScrubber.build(settings), rsid=rsid, chrom=None, start=None,
            ref=None, alts=None, frequencies=False, offline=True,
        ).payload

    # The anchor: the snapshot is read at all, or the absence below would prove nothing.
    merged = ask("rs332")
    assert merged["rsid_current"] == "rs121909001"
    # V13 (0.40): which history said so, and where it went.
    assert merged["rsid_history_targets"] == ["rs121909001"] and merged["rsid_source_release"]
    bare = ask("12332")
    assert bare["rsid_current"] is None and bare == ask("rs12332"), bare
    assert ask("332") == ask("rs332")


#: rs16636 as the published lane records it: an insertion, so placing it takes the GRCh38 base before it.
_RS16636 = {"rs": 16636, "chrom": "6", "start": 26270457, "ref": "", "alts": "CTATC"}
_ANCHOR = ("SQ.0iKlIQk2oZLoeOG9P1riRU6hvL5Ux8TV", 26270455, 26270456)


@pytest.mark.parametrize("bound", [True, False], ids=["bound", "no-reference"])
def test_a_snapshot_only_hint_anchors_an_indel_on_this_boxs_reference(tmp_path, monkeypatch, bound) -> None:
    """V53 (integration ledger): the offline hint passed no sequence source, so an archived indel answered "needs a
    reference anchor" on a box holding the whole FASTA. Red through 0.40.0. Without a bound reference it still says
    so, and in neither case is anything asked (the module's socket tripwire) or the process-wide online bundle built."""
    from just_dna_enricher.sequences import SequenceProxy

    class _Fasta(SequenceProxy):
        """A local FASTA that answers the one anchor base."""

        @property
        def local_fasta(self) -> bool:
            return True

        def subsequence(self, accession: str, start: int, end: int) -> str | None:
            return "A" if (accession, start, end) == _ANCHOR else None

    monkeypatch.setattr(hint_service, "shared_sequences", lambda _s=None: _Fasta(offline=True) if bound else None)
    monkeypatch.setattr(hint_service, "shared_lookup_clients", lambda *_a: pytest.fail("offline built the bundle"))
    settings = Settings(dbsnp_history_cache=_dbsnp_history(tmp_path, (_RS16636,)), ensembl_cache=tmp_path / "none",
                        clinvar_cache=tmp_path / "none", pubmind_cache=tmp_path / "none")
    answer = hint_service.run_variant(
        settings=settings, scrub=hint_service.HintScrubber.build(settings), rsid="rs16636", chrom=None, start=None,
        ref=None, alts=None, frequencies=False, offline=True,
    )
    assert answer.payload["rsid"] == "rs16636" and answer.charges == {}
    unanchored = "needs a reference anchor" in json.dumps(answer.payload, default=str)
    assert unanchored is not bound
    assert [(x["start"], x["ref"], x["alts"]) for x in answer.payload["loci"]] == (
        [(26270456, "A", "ACTATC")] if bound else []
    )
