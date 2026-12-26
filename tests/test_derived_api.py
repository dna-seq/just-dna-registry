"""`POST .../derived` — the enriched tables handed back to a client that holds no snapshots.

The point of the route is that the compiler never fetches, so `resolution.csv` has to *travel* with a
spec for that spec to compile anywhere but on a provisioned box. What is worth pinning is therefore
not "did it return 200" but: are the bytes the caller gets the ones the report describes, does the
folder appear only when something is in it, and does a spec too broken to enrich fail like a publish
rather than succeed with an empty archive.

Egress is asserted rather than assumed: `no_network` is imported from the pre-flight suite, so a
claim that this route reached nothing would fail loudly if the enricher ever slipped in a lookup.
"""

import hashlib
import io
import json
import os
import tarfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _BAD_STUDIES,
    _VARIANTS,
    _YAML,
    _app,
    _parts,
    no_network,
    pinned_environment,
)

from just_dna_registry.specfiles import DERIVED_DIR, DERIVED_NOTE_FILE, DERIVED_REPORT_FILE

_URL = "/api/v1/modules/just-dna-seq/coronary/derived"


def _post(client: TestClient, **kw):
    return client.post(_URL, files=_parts(**kw), headers=_AUTH)


def _members(blob: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        out = {}
        for member in tar.getmembers():
            handle = tar.extractfile(member)
            if handle is not None:
                out[member.name] = handle.read()
        return out


def test_the_archive_carries_a_report_and_a_note_whatever_else_it_holds(tmp_path) -> None:
    """Two files are unconditional: a caller must never get bytes with nothing describing them."""
    client = _app(tmp_path)
    resp = _post(client)

    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/gzip"
    assert "coronary-derived.tar.gz" in resp.headers["content-disposition"]

    members = _members(resp.content)
    assert DERIVED_REPORT_FILE in members
    assert DERIVED_NOTE_FILE in members
    report = json.loads(members[DERIVED_REPORT_FILE])
    assert report["namespace"] == "just-dna-seq"
    assert report["name"] == "coronary"
    assert report["validation"]["valid"] is True


def test_every_digest_in_the_report_describes_the_bytes_beside_it(tmp_path) -> None:
    """The claim the report makes about the archive, recomputed rather than trusted.

    These digests are what let a caller check what arrived without compiling anything, so a report
    that described a different tree would be worse than one carrying no digests at all.
    """
    client = _app(tmp_path)
    members = _members(_post(client).content)
    listing = json.loads(members[DERIVED_REPORT_FILE])["files"]

    assert {entry["name"] for entry in listing} == {
        name for name in members if name.startswith(f"{DERIVED_DIR}/")
    }
    for entry in listing:
        data = members[entry["name"]]
        assert entry["sha256"] == f"sha256:{hashlib.sha256(data).hexdigest()}"
        assert entry["size"] == len(data)


def test_the_derived_folder_appears_only_when_something_lands_in_it(tmp_path) -> None:
    """The folder is a consequence of the contents, never a promise made ahead of them.

    Same rule `download(layout="split")` follows. An archive advertising an empty `derived/` would
    tell a caller a pass ran and found nothing, when in fact nothing ran.
    """
    client = _app(tmp_path)
    members = _members(_post(client).content)

    derived = {name for name in members if name.startswith(f"{DERIVED_DIR}/")}
    listing = json.loads(members[DERIVED_REPORT_FILE])["files"]
    assert derived == {entry["name"] for entry in listing}
    assert all(members[name] for name in derived), "an empty member is not a derived table"


def test_a_table_that_was_not_produced_is_named_rather_than_simply_missing(tmp_path) -> None:
    """Absence has two histories and the archive cannot show which, so it enumerates rather than hides.

    A derived table this run did not produce is indistinguishable from one the module has nothing to
    say about: there is simply no member. `files_absent` makes the first fact readable;
    `enrichment.notes` carries the reason wherever a pass recorded one. Some skips leave no note at
    all — a gated source whose credential this deployment lacks writes nothing and says nothing —
    which is exactly why the list says *not produced here* rather than *this module has none*.

    Reported by `just-module-creator`, whose displacement diff went silent on precisely this shape.
    """
    from just_dna_registry.specfiles import DERIVED_FILES

    client = _app(tmp_path)
    members = _members(_post(client).content)
    report = json.loads(members[DERIVED_REPORT_FILE])

    produced = {name.split("/", 1)[-1] for name in members if name.startswith(f"{DERIVED_DIR}/")}
    assert set(report["files_absent"]) == set(DERIVED_FILES) - produced
    assert report["files_absent"], "every derived table was produced, so this proved nothing"
    # The two halves partition the roster: nothing is both produced and absent, nothing is neither.
    assert produced | set(report["files_absent"]) == set(DERIVED_FILES)
    assert not (produced & set(report["files_absent"]))

    note = members[DERIVED_NOTE_FILE].decode()
    assert "files_absent" in note
    assert "not produced here" in note


def test_the_note_tells_a_merger_which_sidecar_spelling_to_drop(tmp_path) -> None:
    """`DERIVED_FILES` emits `licensing.csv` and never `sources.csv`, which is a trap for a merger.

    A consumer resolving the archive's member name against a spec that still carries the deprecated
    spelling finds nothing and reports no change, while the write lands under the other name — the
    bug `just-module-creator` hit and filed upstream as their S96. Our side cannot fix their
    resolution, but it can say plainly which name arrives and which to delete.
    """
    from just_dna_registry.specfiles import DERIVED_FILES

    assert "licensing.csv" in DERIVED_FILES and "sources.csv" not in DERIVED_FILES

    client = _app(tmp_path)
    note = _members(_post(client).content)[DERIVED_NOTE_FILE].decode()

    assert "sources.csv" in note and "licensing.csv" in note
    assert "delete it" in note

    # **A symbol the reader does not have yet is advice that cannot be followed.** The first version
    # of this note named `layout.sidecar_key` flatly; it arrives with format 0.7.0 and is absent from
    # the wheels this branch pins, so every consumer reading the note today would have gone looking
    # for a function that is not there. Whatever the note names must either exist on the format we
    # run, or be marked with the release it arrives in.
    from just_dna_format import layout

    for symbol in ("SIDECAR_SPELLINGS", "DEPRECATED_SPELLINGS", "sidecar_key"):
        if symbol not in note:
            continue
        if not hasattr(layout, symbol):
            assert "0.7.0" in note, f"the note names {symbol}, which this format lacks, and does not say so"

    assert "SIDECAR_SPELLINGS" in note, "the note should name a helper the pinned format actually has"


def test_a_spec_too_broken_to_enrich_fails_like_a_publish(tmp_path) -> None:
    """A 422 with the reasons, not a 200 with an empty archive.

    Deliberately the opposite of `/validate` and `/check`, and not a contradiction of them: their
    contract is to *report* a finding, so a finding is a 200. This route's contract is to *produce*,
    and a spec that cannot be enriched produces nothing.
    """
    client = _app(tmp_path)
    resp = _post(client, studies=_BAD_STUDIES)

    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "invalid_spec"
    assert detail["errors"], "a refusal with no reason is worse than no refusal"


def test_the_route_needs_publish_rights_on_the_namespace(tmp_path) -> None:
    """Same cost to this deployment as `/check`, so the same gate in front of it."""
    client = _app(tmp_path)

    anon = client.post(_URL, files=_parts())
    assert anon.status_code == 401

    other = client.post(
        "/api/v1/modules/someone-else/coronary/derived", files=_parts(), headers=_AUTH
    )
    assert other.status_code == 403


def test_both_wire_forms_reach_the_same_answer(tmp_path) -> None:
    """A route offering only loose parts silently excludes the largest specs — the 0.17 lesson.

    Compared by the *report*, not the archive bytes: `sources.csv` carries a `fetched_at` stamped at
    second resolution, so two runs that straddle a second differ legitimately. That is the digest
    doing its job and is exactly why the publish gate keys on `content_signature` instead.
    """
    import tarfile as _tarfile

    client = _app(tmp_path)
    loose = _post(client)
    assert loose.status_code == 200

    buf = io.BytesIO()
    with _tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for _field, (filename, data, _ctype) in _parts():
            info = _tarfile.TarInfo(filename)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    packed = client.post(
        _URL,
        files={"archive": ("spec.tar.gz", buf.getvalue(), "application/gzip")},
        headers=_AUTH,
    )

    assert packed.status_code == 200, packed.text
    a = json.loads(_members(loose.content)[DERIVED_REPORT_FILE])
    b = json.loads(_members(packed.content)[DERIVED_REPORT_FILE])
    assert a["validation"]["valid"] == b["validation"]["valid"]
    assert {e["name"] for e in a["files"]} == {e["name"] for e in b["files"]}


def test_sending_both_wire_forms_at_once_is_refused(tmp_path) -> None:
    """Only the author knows which copy is current, so a guess would publish the wrong tree."""
    client = _app(tmp_path)
    resp = client.post(
        _URL,
        files=[*_parts(), ("archive", ("spec.tar.gz", b"\x1f\x8b", "application/gzip"))],
        headers=_AUTH,
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "ambiguous_upload"


def test_a_full_gate_is_a_503_rather_than_a_queue(tmp_path) -> None:
    """Interactive, like `/check`: a caller is waiting, so a fast refusal beats a slow timeout."""
    client = _app(tmp_path)
    gate = client.app.state.enrichment_gate
    assert gate.try_acquire(), "the fixture gate should start free"
    try:
        resp = _post(client)
    finally:
        gate.release()

    assert resp.status_code == 503
    assert resp.json()["detail"] == "enrichment_busy"
    assert resp.headers["Retry-After"] == "60"


def test_the_note_names_the_collision_a_caller_is_about_to_hit(tmp_path) -> None:
    """The likeliest support ticket, answered inside the archive rather than in an issue tracker.

    A derived `licensing.csv` beside an authored `sources.csv` is two spellings of one fact table,
    and `layout.resolve_sidecar` raises rather than preferring one — so the next upload is a 422, not
    a publish.
    """
    client = _app(tmp_path)
    note = _members(_post(client).content)[DERIVED_NOTE_FILE].decode()

    assert "licensing.csv" in note and "sources.csv" in note
    assert DERIVED_REPORT_FILE in note
    assert "just-dna-seq" in note and "coronary" in note


@pytest.mark.parametrize("field", ["ran", "offline", "fully_resolved", "subjects", "unresolved", "notes"])
def test_the_report_says_what_the_enrichment_actually_did(tmp_path, field: str) -> None:
    """A tree with no account of the pass that made it is a tree a caller has to guess about."""
    client = _app(tmp_path)
    enrichment = json.loads(_members(_post(client).content)[DERIVED_REPORT_FILE])["enrichment"]

    assert field in enrichment


def test_the_report_counts_the_variants_it_considered(tmp_path) -> None:
    """Upstream RM686: `0` beside an empty `unresolved` is nothing to place, so the count itself has to be right."""
    client = _app(tmp_path)
    assert json.loads(_members(_post(client).content)[DERIVED_REPORT_FILE])["enrichment"]["subjects"] == 1


# ── 0.30: upstream's other passes, through `pass=` ────────────────────────────────────────────────────

#: The snapshots this run was given (whale's suite passes its own copy); through 0.39.1 a path only october had.
_CACHE = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache")
_SNAPSHOT_PASSES = ("opentargets enrich", "assertions", "gene-metrics")


def _post_passes(client: TestClient, passes: tuple[str, ...], **query):
    return client.post(
        _URL, files=_parts(), headers=_AUTH,
        params=[("passes", p) for p in passes] + list(query.items()),
    )


def test_an_unknown_pass_is_refused_naming_what_is_served(tmp_path) -> None:
    client = _app(tmp_path)
    resp = _post_passes(client, ("enrich-everything",))
    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "unknown_pass" and set(_SNAPSHOT_PASSES) <= set(detail["served"])


def test_a_pass_with_no_snapshot_says_so_and_never_reads_as_ran(tmp_path) -> None:
    """The empty-list trap one level up: a table missing from the archive is either nothing to say or a
    pass that could not ask, and `passes` names which."""
    client = _app(tmp_path, opentargets_cache=tmp_path / "no-cache")
    resp = _post_passes(client, _SNAPSHOT_PASSES)
    assert resp.status_code == 200, resp.text
    report = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])
    outcomes = {p["command"]: p for p in report["passes"]}
    assert set(outcomes) == set(_SNAPSHOT_PASSES)
    assert outcomes["assertions"]["status"] == "skipped", outcomes["assertions"]
    assert outcomes["opentargets enrich"]["status"] in {"skipped", "failed"}, outcomes["opentargets enrich"]
    assert "gene_metrics.csv" in outcomes["gene-metrics"]["tables"]
    # No path of this box in any detail (the scrubber's backstop).
    assert str(tmp_path) not in json.dumps(report["passes"])


def test_no_pass_runs_unless_asked(tmp_path) -> None:
    report = json.loads(_members(_post(_app(tmp_path)).content)[DERIVED_REPORT_FILE])
    assert report["passes"] == []


@pytest.mark.skipif(
    not all((_CACHE / d).is_dir() for d in ("clinvar", "opentargets", "gnomad_constraint")),
    reason="needs this machine's ClinVar, Open Targets and constraint snapshots",
)
def test_the_snapshot_passes_run_from_this_boxs_snapshots_with_no_egress(tmp_path) -> None:
    """Served from snapshots, the passes spend nothing upstream: `no_network` (autouse) fails any socket."""
    client = _app(
        tmp_path, clinvar_cache=_CACHE / "clinvar", opentargets_cache=_CACHE / "opentargets",
        constraint_cache=_CACHE / "gnomad_constraint",
    )
    resp = _post_passes(client, _SNAPSHOT_PASSES)
    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    report = json.loads(members[DERIVED_REPORT_FILE])
    outcomes = {p["command"]: p for p in report["passes"]}
    for command in _SNAPSHOT_PASSES:
        assert outcomes[command]["status"] == "ran", outcomes[command]
    # Every table a pass that ran says it produced either arrived or is named absent, never neither.
    produced = {name.split("/", 1)[1] for name in members if name.startswith(f"{DERIVED_DIR}/")}
    for outcome in outcomes.values():
        for table in outcome["tables"]:
            assert table in produced or table in report["files_absent"], table


_ALL_PASSES = (
    "gwas", "opentargets enrich", "assertions", "frequencies", "gene-metrics", "dosage", "gene-validity",
    "strchive-validity", "ld-pairs", "literature", "gwas-summary-stats",
)


def test_every_served_pass_answers_offline_with_no_egress_and_says_what_it_did(tmp_path) -> None:
    """Offline (the default, the free tier) every pass either answers from a snapshot or says it could not
    ask; none reads as ran-with-nothing when it never asked. `no_network` fails any socket."""
    client = _app(tmp_path, opentargets_cache=tmp_path / "no-cache")
    resp = _post_passes(client, _ALL_PASSES, study="GCST90448601")
    assert resp.status_code == 200, resp.text
    outcomes = {p["command"]: p for p in json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]}
    assert set(outcomes) == set(_ALL_PASSES)
    for command in ("gwas", "dosage", "gene-validity", "ld-pairs"):
        assert outcomes[command]["status"] == "skipped" and "offline" in outcomes[command]["detail"], (
            outcomes[command]
        )
    assert all(o["status"] in {"ran", "skipped", "unavailable", "retired", "failed"} for o in outcomes.values())


def test_gwas_rsids_nobody_answered_for_are_not_called_covered_or_absent(tmp_path, monkeypatch) -> None:
    """Format 0.13 (RM606): rsIDs whose pages timed out after retries are in `unanswered`, never in `missing`."""
    import just_dna_enricher.gwas as gwas

    from just_dna_registry.config import Settings
    from just_dna_registry.services import passes

    def detail(**fields) -> str:
        result = gwas.GwasResult(rows=[], covered=[], missing=["rs1"], **fields)
        monkeypatch.setattr(gwas, "enrich_gwas", lambda *_a, **_kw: result)
        return passes._gwas(tmp_path, Settings(), True).detail

    assert "did not answer for 2" in detail(unanswered=["rs2", "rs3"])
    assert "did not answer" not in detail()


def test_concurrent_gwas_and_ld_runs_wait_on_one_gate_each(tmp_path, monkeypatch) -> None:
    """V33: upstream's two clients pace themselves per instance, so two runs handed no client egress at twice the
    pace. Each run gets its own client on the process's one gate, closed after it; an offline run gets none."""
    import just_dna_enricher.gwas as gwas
    import just_dna_enricher.ld_pairs as ld_pairs

    from just_dna_registry.config import Settings
    from just_dna_registry.services import passes

    handed: dict[str, list] = {"gwas": [], "ld": []}

    def stop(kind: str, error: type[Exception]):
        def run(_spec_dir, *, client=None, **_kw):
            handed[kind].append(client)
            raise error("stopped by the test")
        return run

    monkeypatch.setattr(gwas, "enrich_gwas", stop("gwas", gwas.GwasError))
    monkeypatch.setattr(ld_pairs, "enrich_ld_pairs", stop("ld", ld_pairs.LdError))
    for offline in (False, False, True):
        assert passes._gwas(tmp_path, Settings(), offline).status == "failed"
        assert passes._ld_pairs(tmp_path, Settings(), offline).status == "failed"
    for kind, clients in handed.items():
        first, second, offline_client = clients
        assert first is not second and first.gate is second.gate, kind
        assert offline_client is None, kind
    assert handed["gwas"][0].gate.interval == gwas.DEFAULT_REQUEST_INTERVAL
    assert handed["ld"][0].gate.interval == ld_pairs.LD_MIN_INTERVAL


@pytest.mark.parametrize("bound", [False, True])
def test_assertions_never_read_bases_from_the_public_service(tmp_path, monkeypatch, bound: bool) -> None:
    """V56: online with no bound FASTA, the pass read GRCh38 from the public sequence service, which no budget here
    covers. The snapshot answers either way; the live leg runs only over this box's own reference."""
    import just_dna_enricher.assertions as assertions

    from just_dna_registry.config import Settings
    from just_dna_registry.services import passes

    reference = object() if bound else None
    monkeypatch.setattr(passes, "shared_sequences", lambda _settings: reference)
    seen: dict = {}

    def stop(_spec_dir, **kwargs):
        seen.update(kwargs)
        raise assertions.ClinicalAssertionError("stopped by the test")

    monkeypatch.setattr(assertions, "enrich_clinical_assertions", stop)
    assert passes._assertions(tmp_path, Settings(), offline=False).status == "failed"
    assert seen["offline"] is (not bound) and seen["sequences"] is reference


def test_an_online_pass_is_charged_before_it_runs(tmp_path, monkeypatch) -> None:
    """Charged on the same ledger `/hint/*` spends, per upstream, from the spec, before the gate."""
    from just_dna_registry.services import derived as derived_service
    from just_dna_registry.services.publish import PublishError

    client = _app(tmp_path, enrich_offline=False)

    def stop(**_kw):  # after the charge, before any enrichment: nothing egresses
        raise PublishError("stopped_by_test", errors=["the run itself is not under test"])

    monkeypatch.setattr(derived_service, "build_derived_tree", stop)
    resp = _post_passes(client, ("gwas", "gene-validity", "literature"), offline="false")
    assert resp.status_code == 422 and "stopped_by_test" in resp.text, resp.text
    ledger = client.app.state.pace_ledger
    spent = {up: e.spent for (who, up), e in ledger._entries.items()}
    assert spent.get("gwas_catalog") == 1 and spent.get("clingen") == 1 and spent.get("gencc") == 1, spent


@pytest.mark.parametrize("busy", ["gate", "memory"])
def test_a_request_turned_away_busy_costs_no_allowance(tmp_path, monkeypatch, busy: str) -> None:
    """The charge is taken before the gate is asked, so three busy refusals used to cost three runs' units."""
    client = _app(tmp_path)
    if busy == "gate":
        assert client.app.state.enrichment_gate.try_acquire()
    else:
        # Room for the species question, which is asked before the charge, and none for the run, asked after it.
        budget, real, asked = client.app.state.spec_budget, client.app.state.spec_budget.try_acquire, []

        def every_other(size: int):
            asked.append(size)
            return real(size) if len(asked) % 2 else None

        monkeypatch.setattr(budget, "try_acquire", every_other)
    for _ in range(3):
        refused = _post_passes(client, ("gwas", "gene-validity"), offline="false")
        assert refused.status_code == 503, refused.text
    entries = client.app.state.pace_ledger._entries
    assert entries, "the charge was never taken, so nothing was given back"
    assert not sum(e.spent for e in entries.values()), entries


def test_gnomad_stays_shut_to_the_proxy_unless_the_operator_opened_it(tmp_path) -> None:
    from just_dna_registry.config import Settings
    from just_dna_registry.services.passes import estimate_charges

    uploads = {"variants.csv": b"rsid,gene\nrs1,A\nrs2,B\n"}
    assert "gnomad" not in estimate_charges(uploads, ["frequencies", "gene-metrics"], Settings())
    opened = estimate_charges(uploads, ["frequencies", "gene-metrics"], Settings(hint_allow_gnomad=True))
    assert opened == {"gnomad": 4}


def test_the_gnomad_estimate_counts_the_model_terms_the_pass_asks_about() -> None:
    """0.39 (format 0.12): the frequencies pass asks gnomAD about every model term too, authored and Catalog, and an
    unplaced term costs up to three lookups (upstream RM574). Without this a genome-wide score was estimated at its
    `variants.csv` alone and refused only after it had spent the allowance."""
    from just_dna_enricher.model_frequencies import model_frequencies

    from just_dna_registry.config import Settings
    from just_dna_registry.services.passes import MODEL_TERM_TABLES, estimate_charges

    assert model_frequencies  # the anchor: the pass that asks about model terms is upstream's, and exists
    uploads = {
        "variants.csv": b"rsid,gene\nrs1,A\n",
        "model_terms.csv": b"model,rsid,chrom,start,effect_allele\nm,rs2,1,100,A\nm,rs3,,,G\nm,,,,\n",
        "derived/catalog_score_terms.csv": b"pgs_id,rsid,chrom,start,effect_allele\nPGS1,rs4,,,T\n",
    }
    assert set(MODEL_TERM_TABLES) == {"model_terms.csv", "catalog_score_terms.csv"}
    # rs1: 1; rs2 placed: 1; rs3 unplaced: 3; the row with no effect allele: 0; rs4 unplaced: 3.
    assert estimate_charges(uploads, ["frequencies"], Settings(hint_allow_gnomad=True)) == {"gnomad": 8}
    assert "gnomad" not in estimate_charges(uploads, ["frequencies"], Settings())


_EXPR = ("alphagenome expression",)
_INTERVAL = {"gene": "CYP2C19", "chrom": "10", "start": "94762000", "end": "94772000"}


def test_alphagenome_is_shut_unless_the_operator_opened_it(tmp_path) -> None:
    resp = _post_passes(_app(tmp_path), _EXPR, offline="false", **_INTERVAL)
    assert resp.status_code == 200, resp.text
    [outcome] = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]
    assert outcome["status"] == "skipped" and "REGISTRY_PROXY_ALPHAGENOME" in outcome["detail"]


def test_an_expression_request_names_one_bounded_interval(tmp_path) -> None:
    client = _app(tmp_path, proxy_alphagenome=True, proxy_alphagenome_max_bp=5_000)
    missing = _post_passes(client, _EXPR, offline="false", gene="CYP2C19")
    assert missing.status_code == 422 and missing.json()["detail"]["error"] == "expression_needs_interval"
    wide = _post_passes(client, _EXPR, offline="false", **_INTERVAL)  # 10 kb against a 5 kb bound
    assert wide.status_code == 422 and wide.json()["detail"]["error"] == "expression_interval_too_large"


def test_an_expression_interval_has_both_ends_in_it(tmp_path, monkeypatch) -> None:
    """Upstream RM659 (0.13.1). Through 0.43.3 the route refused one base, and let one more than its cap through."""
    import just_dna_enricher.expression as expression

    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", True)
    client = _app(tmp_path, proxy_alphagenome=True, proxy_alphagenome_max_bp=5_000, declared_use="non_commercial")
    start = int(_INTERVAL["start"])

    def ask(end: int, plan_only: str):
        return _post_passes(client, _EXPR, plan_only=plan_only, **{**_INTERVAL, "end": str(end)})

    [one] = json.loads(_members(ask(start, "true").content)[DERIVED_REPORT_FILE])["passes"]
    assert one["status"] == "planned" and one["detail"].startswith("1 bp is 3 variants"), one
    assert ask(start + 4_999, "false").status_code == 200  # 5,000 bases, the cap; offline, so nothing is asked
    over = ask(start + 5_000, "false")
    assert over.status_code == 422 and over.json()["detail"]["error"] == "expression_interval_too_large"
    assert over.json()["detail"]["errors"][0].startswith("5,001 bp")
    backwards = ask(start - 1, "true")
    assert backwards.status_code == 422 and backwards.json()["detail"]["error"] == "expression_needs_interval"


def test_an_opened_atlas_runs_the_pass_and_reports_upstreams_result(tmp_path, monkeypatch) -> None:
    """Stub the Atlas, never the report: the adapter reads upstream's own `ExpressionResult`."""
    import just_dna_enricher.expression as expression

    seen: list[tuple] = []

    def atlas(spec_dir, gene, *, chrom, start, end, **_kw):
        seen.append((gene, chrom, start, end))
        return expression.ExpressionResult(gene=gene, interval=(chrom, start, end), candidates=3, written=0)

    from just_dna_registry.services import derived as derived_service

    monkeypatch.setattr(expression, "enrich_expression", atlas)
    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", True)
    # The box's own enrichment stays offline (the default): the caller's offline=false still reaches the
    # Atlas (0.30.1; through 0.30.0 the box's setting won and the pass answered "skipped: offline").
    client = _app(tmp_path, proxy_alphagenome=True)
    assert client.app.state.settings.enrich_offline is True
    monkeypatch.setattr(derived_service, "shared_lookup_clients", lambda *a, **k: None)
    resp = _post_passes(client, _EXPR, offline="false", **_INTERVAL)
    assert resp.status_code == 200, resp.text
    [outcome] = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]
    assert outcome["status"] == "ran" and seen == [("CYP2C19", "10", 94762000, 94772000)], outcome
    spent = {up: e.spent for (_who, up), e in client.app.state.pace_ledger._entries.items()}
    assert spent.get("alphagenome") == 1, spent


def test_a_failed_expression_keeps_what_the_pass_had_said(tmp_path, monkeypatch) -> None:
    """Upstream RM665 (0.14): the error carries the result, whose warnings explain how far the pass got."""
    import just_dna_enricher.expression as expression

    from just_dna_registry.services import derived as derived_service

    result = expression.ExpressionResult(gene="CYP2C19", warnings=["the interval misses the MANE transcript's start"])

    def atlas(*_a, **_kw):
        raise expression.ExpressionError("no Atlas client, so nothing was queried", result=result)

    monkeypatch.setattr(expression, "enrich_expression", atlas)
    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", True)
    monkeypatch.setattr(derived_service, "shared_lookup_clients", lambda *a, **k: None)
    resp = _post_passes(_app(tmp_path, proxy_alphagenome=True), _EXPR, offline="false", **_INTERVAL)
    [outcome] = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]
    assert outcome["status"] == "failed"
    assert outcome["detail"] == "no Atlas client, so nothing was queried; the interval misses the MANE transcript's start"


def test_an_expression_plan_is_free_unbounded_and_asks_nothing(tmp_path, monkeypatch) -> None:
    """Upstream RM610, through upstream's own planning code: the `atlas` extra is not in the test install, so the
    client's presence is all that is faked, and any call it received would raise."""
    import just_dna_enricher.expression as expression

    monkeypatch.setattr(expression, "ATLAS_CLIENT_AVAILABLE", True)
    monkeypatch.setattr(expression, "_scored_pages", lambda *a, **k: pytest.fail("the Atlas was asked"))
    client = _app(tmp_path, proxy_alphagenome=True, proxy_alphagenome_max_bp=5_000, declared_use="non_commercial")
    for offline in ("true", "false"):
        resp = _post_passes(client, _EXPR, offline=offline, plan_only="true", **_INTERVAL)
        assert resp.status_code == 200, resp.text
        [outcome] = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]
        assert outcome["status"] == "planned", outcome
        assert "30,003 variants" in outcome["detail"] and "at most 5,000 bp" in outcome["detail"]
        # S48: the refusal this plan would meet, as a field, and it is the very code the real request gets.
        real = _post_passes(client, _EXPR, offline=offline, **_INTERVAL)
        assert real.status_code == 422 and outcome["would_refuse"] == real.json()["detail"]["error"], real.text
        fits = _post_passes(client, _EXPR, offline=offline, plan_only="true", **{**_INTERVAL, "end": str(int(_INTERVAL["start"]) + 4_999)})
        [runnable] = json.loads(_members(fits.content)[DERIVED_REPORT_FILE])["passes"]
        assert runnable["status"] == "planned" and runnable["would_refuse"] is None, runnable
    assert "alphagenome" not in {up for (_who, up) in client.app.state.pace_ledger._entries}

    other = _post_passes(client, ("gwas",), plan_only="true")
    assert other.status_code == 422 and other.json()["detail"]["error"] == "plan_needs_expression"
    backwards = _post_passes(client, _EXPR, plan_only="true", **{**_INTERVAL, "end": "94761999"})
    assert backwards.status_code == 422


def test_a_retired_source_never_reads_as_an_outage(tmp_path, monkeypatch) -> None:
    """V15 (0.40): `unavailable` sends the caller round again, and a closed endpoint answers 410 for ever. The type
    says which, or the cause does where a client folds the 410 into its could-not-ask type."""
    import httpx
    import just_dna_enricher.clingen as clingen
    import just_dna_enricher.gene_validity as gene_validity
    import just_dna_enricher.ld_pairs as ld_pairs

    def raising(exc: Exception):
        def run(*_a, **_k):
            raise exc

        return run

    gone = ld_pairs.LdUnavailable("asked")
    request = httpx.Request("GET", "https://rest.example")
    gone.__cause__ = httpx.HTTPStatusError("gone", request=request, response=httpx.Response(410, request=request))
    monkeypatch.setattr(clingen, "enrich_dosage_sensitivity", raising(clingen.ClinGenRetired("closed")))
    monkeypatch.setattr(gene_validity, "enrich_gene_validity", raising(gene_validity.GeneValidityUnavailable("down")))
    monkeypatch.setattr(ld_pairs, "enrich_ld_pairs", raising(gone))
    resp = _post_passes(_app(tmp_path), ("dosage", "gene-validity", "ld-pairs"))
    assert resp.status_code == 200, resp.text
    said = {p["command"]: p for p in json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]}
    assert {command: p["status"] for command, p in said.items()} == {
        "dosage": "retired", "gene-validity": "unavailable", "ld-pairs": "retired",
    }
    assert "upgrade" in said["dosage"]["detail"] and "upgrade" not in said["gene-validity"]["detail"]
    assert said["gene-validity"]["detail"].startswith("clingen: ")


def test_every_served_pass_has_a_place_in_the_run_order() -> None:
    """A pass the route accepts and `run_passes` never reaches would answer 200 with nothing said."""
    from just_dna_registry.services.passes import PASS_ORDER, SERVED_PASSES

    assert len(SERVED_PASSES) >= 5 and set(SERVED_PASSES) <= set(PASS_ORDER)


def test_strchive_validity_never_downloads_and_says_when_it_holds_no_catalogue(tmp_path) -> None:
    """Online or not, the STRchive pass reads only this box's snapshot (upstream's online arm pulls the whole
    lane, which a request path never does): a catalogue that is not there is `unavailable`, never `ran`, and
    `no_network` (autouse) fails the socket a pull would open."""
    client = _app(tmp_path, strchive_catalogue=tmp_path / "no-strchive" / "STRchive-loci.json")
    resp = _post_passes(client, ("strchive-validity",), offline="false")
    assert resp.status_code == 200, resp.text
    [outcome] = json.loads(_members(resp.content)[DERIVED_REPORT_FILE])["passes"]
    assert outcome["status"] == "unavailable", outcome
    assert outcome["tables"] == ["gene_validity.csv"]
    assert str(tmp_path) not in json.dumps(outcome)


_STRCHIVE = _CACHE / "strchive" / "STRchive-loci.json"


@pytest.mark.skipif(not _STRCHIVE.is_file(), reason="needs this machine's STRchive snapshot")
def test_strchive_validity_writes_strchives_own_rows_from_the_snapshot(tmp_path) -> None:
    """The adapter meets upstream's real result (never a stub of the report): a module naming HTT gets
    STRchive's locus rows in `gene_validity.csv`, submitter `STRchive`, and the gene counted as covered."""
    import polars as pl

    from just_dna_registry.config import Settings
    from just_dna_registry.services.passes import _strchive_validity

    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "module_spec.yaml").write_text(_YAML)
    (spec / "variants.csv").write_text(
        _VARIANTS + "rs1,4,3074877,C,T,C/T,0.1,neutral,het,HTT,repeats\n"
    )
    outcome = _strchive_validity(spec, Settings(strchive_catalogue=_STRCHIVE))
    assert outcome.status == "ran", outcome
    rows = pl.read_csv(spec / "gene_validity.csv")
    assert set(rows["submitter"]) == {"STRchive"}
    assert "HTT" in set(rows["gene"])


def test_an_unusable_clinvar_snapshot_is_not_reported_absent(tmp_path, monkeypatch) -> None:
    """0.39.2 (integration ledger V17): upstream sets `skipped_no_snapshot` for a snapshot that is absent and for one
    that is here and cannot be used, and tells them apart in `snapshot_error`, whose sentence names the path."""
    from just_dna_enricher import assertions

    from just_dna_registry.config import Settings
    from just_dna_registry.services import passes

    where = tmp_path / "clinvar"
    settings = Settings(db_path=tmp_path / "r.db", clinvar_cache=where)

    def answers(**state):
        result = assertions.ClinicalAssertionResult(rows=[], **state)
        monkeypatch.setattr(assertions, "enrich_clinical_assertions", lambda *a, **k: result)
        return passes._assertions(tmp_path, settings, True)

    broken = answers(skipped_no_snapshot=True, snapshot_error=f"ClinVar reference at {where} is present but not usable")
    assert broken.status == "skipped" and "could not be read" in broken.detail
    assert "holds no" not in broken.detail and str(tmp_path) not in broken.detail
    assert "holds no ClinVar" in answers(skipped_no_snapshot=True).detail
    asked = answers(not_asked=["1:1:A:C"])
    assert asked.status == "ran" and "1 not asked" in asked.detail


def test_open_targets_says_which_variants_it_could_not_answer() -> None:
    """V16: the detail gave row counts alone, so a variant whose part of the release was unreadable read as absent."""
    import dataclasses

    from just_dna_enricher.opentargets import OpenTargetsResult

    from just_dna_registry.services.passes import _opentargets_caveats

    result = OpenTargetsResult(
        asked=["a", "b", "c"], not_in_release=["a"], not_read=["b"], allele_supplied=["c"], partial={"variant": (3, 5)},
    )
    said = "; ".join(_opentargets_caveats(result))
    assert "3 variant(s) asked, 1 not in this release" in said
    assert "1 unknown: the part of the release" in said and "variant: 3 of 5 parts read" in said
    assert "1 answered at an allele the release supplied" in said and "withheld" not in said
    # Every list of keys the result carries is said when it holds one, so a list upstream adds fails here.
    lists = {
        f.name for f in dataclasses.fields(OpenTargetsResult)
        if isinstance(getattr(result, f.name), list) and "str" in str(f.type)
    } - {"asked", "not_in_release"}
    assert len(lists) >= 7, lists
    for name in lists:
        assert len(_opentargets_caveats(OpenTargetsResult(**{name: ["k"]}))) == 2, f"{name} is never said"
