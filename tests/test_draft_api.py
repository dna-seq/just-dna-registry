"""`POST /api/v1/drafts` — the enricher's drafters run against this deployment's snapshots.

Most of what is worth pinning here is the **guards**, because the drafting itself is upstream's and
already has a suite. What is ours is: which source names exist, which parameters each one reads, what
happens when the lane is not on this box, and whether the response tells a caller the things that are
true but invisible — that the tree will not validate yet, and that a zero count can mean a licence
refusal rather than an empty source.

One test drives a **real** draft against the ClinVar snapshot when this box has one, and skips
otherwise. Hand-building a fake snapshot would test another package's private duckdb layout rather
than our wiring, which is the same call `test_preflight_api` makes.
"""

import dataclasses
import importlib
import inspect
import io
import json
import tarfile

import pytest
from fastapi.testclient import TestClient
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _app,
    _parts,
    no_network,
    pinned_environment,
)

from just_dna_registry import client_cli
from just_dna_registry.services import drafting
from just_dna_registry.services.drafting import DRAFT_SOURCES
from just_dna_registry.specfiles import DRAFT_REPORT_FILE

_URL = "/api/v1/drafts"


def _real_snapshot(lane: str):
    """Where this box keeps a lane, resolved before the fixtures blank the environment."""
    from just_dna_enricher.caches import LANES_BY_NAME

    return LANES_BY_NAME[lane].resolve()


_CLINVAR = _real_snapshot("clinvar")
_CIVIC = _real_snapshot("civic")
_MITOMAP_MISS = _real_snapshot("mitomap_miss")
_CPIC = _real_snapshot("cpic")


def _members(blob: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        return {
            m.name: tar.extractfile(m).read()  # type: ignore[union-attr]
            for m in tar.getmembers() if m.isfile()
        }


def test_an_unknown_source_names_the_ones_that_exist(tmp_path) -> None:
    client = _app(tmp_path)
    resp = client.post(
        _URL, params={"source": "clinvarr", "gene": ["CYP2C19"]}, files=_parts(), headers=_AUTH
    )

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "unknown_draft_source"
    for known in DRAFT_SOURCES:
        assert known in detail["errors"][0]


def test_a_parameter_the_source_does_not_read_is_refused_not_dropped(tmp_path) -> None:
    """A silently ignored filter produces a draft answering a different question from the one asked.

    `min_evidence_level` is ClinPGx's. Sent with `?source=clinvar` it must come back as a refusal
    naming both what was rejected and what that source *does* read — a 422 that does not say what to
    send instead just moves the guessing.
    """
    client = _app(tmp_path)
    resp = client.post(
        _URL,
        params={"source": "clinvar", "gene": ["CYP2C19"], "min_evidence_level": "1A"},
        files=_parts(),
        headers=_AUTH,
    )

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "param_not_for_source"
    assert detail["rejected"] == ["min_evidence_level"]
    assert set(detail["accepted"]) == set(DRAFT_SOURCES["clinvar"].params)


@pytest.mark.parametrize(
    ("source", "genes"),
    [("cpic", []), ("cpic", ["CYP2C19", "CYP2D6"]), ("clinvar", []), ("pubmind", [])],
)
def test_the_gene_arity_is_checked_before_a_drafter_runs(tmp_path, source: str, genes) -> None:
    """CPIC drafts one gene per call and the panel sources need at least one.

    Checked up front so the answer is a sentence rather than an IndexError from inside an adapter.
    """
    client = _app(tmp_path)
    resp = client.post(
        _URL, params={"source": source, "gene": genes}, files=_parts(), headers=_AUTH
    )

    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "gene_count"


def test_a_lane_this_box_lacks_is_a_503_that_names_it(tmp_path) -> None:
    """Not `enrichment_unavailable` — that means the tier is missing, and the remedies differ.

    The response has to carry the lane and the route, because the fix is an operator's and "something
    was not provisioned" does not say which thing or how it would arrive.
    """
    client = _app(tmp_path)
    resp = client.post(
        _URL, params={"source": "clinvar", "gene": ["CYP2C19"]}, files=_parts(), headers=_AUTH
    )

    assert resp.status_code == 503
    detail = resp.json()["detail"]
    assert detail["error"] == "snapshot_unavailable"
    assert detail["lane"] == "clinvar"
    assert detail["source"] == "clinvar"
    assert detail["route"] in {"pullable", "buildable", "none"}
    # No `Retry-After`: retrying does not help until an operator provisions the snapshot.
    assert "retry-after" not in {k.lower() for k in resp.headers}


def test_drafting_needs_an_account(tmp_path) -> None:
    """Anonymous drafting would make the box a free panel generator whose licence acceptance is ours."""
    client = _app(tmp_path)
    resp = client.post(_URL, params={"source": "civic"}, files=_parts())

    assert resp.status_code == 401


def test_an_unrecognized_declared_use_is_refused_rather_than_read_as_not_commercial(tmp_path) -> None:
    """`declared_use` decides whether a gated source is read at all, so a typo must not fall through."""
    client = _app(tmp_path)
    resp = client.post(
        _URL,
        params={"source": "civic", "declared_use": "non-commercial"},
        files=_parts(),
        headers=_AUTH,
    )

    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "invalid_declared_use"


def test_every_source_declares_lanes_parameters_and_what_it_produces() -> None:
    """The registry is what the route dispatches on, so an incomplete entry is a broken source.

    Asserted over the whole table rather than spot-checked: a source added without its lanes would
    fail at request time with a KeyError instead of a 503 naming what is missing.
    """
    from just_dna_enricher.caches import LANES_BY_NAME

    for name, source in DRAFT_SOURCES.items():
        assert source.name == name
        assert source.lanes, f"{name} declares no lane, so nothing can check it is provisioned"
        assert set(source.lanes) <= set(LANES_BY_NAME), f"{name} names a lane the enricher has not"
        assert source.genes in {"one", "many", "optional", "one_or_trait"}
        assert source.produces, f"{name} does not say what it writes, so `next_step` cannot either"
        assert callable(source.run)


def test_the_panel_sources_are_spelled_the_way_the_enricher_spells_them() -> None:
    """Our source names are a vocabulary, and upstream owns four of the seven.

    `cli.PANEL_SOURCES` is `draft-panel --source`'s own set. The other three (`cpic`, `clinpgx`,
    `strchive`) are standalone commands upstream and have no shared constant, so this is a superset
    check rather than an equality — but the four that *are* upstream's must be spelled its way, or a
    rename there leaves us offering a source nobody else calls by that name.
    """
    from just_dna_enricher.cli import PANEL_SOURCES

    # A subset check over an empty set passes and proves nothing, and an emptied `PANEL_SOURCES` is
    # what an upstream restructure looks like from here — so the denominator is asserted first.
    assert len(PANEL_SOURCES) >= 4, (
        f"the enricher reports only {len(PANEL_SOURCES)} panel sources — the enumeration found "
        f"almost nothing, which is a moved symbol rather than a passing check"
    )
    assert set(PANEL_SOURCES) <= set(DRAFT_SOURCES), (
        f"upstream renamed a panel source: {sorted(set(PANEL_SOURCES) - set(DRAFT_SOURCES))}"
    )
    for name in PANEL_SOURCES:
        assert DRAFT_SOURCES[name].genes in {"many", "optional"}


def test_every_upstream_draft_provider_is_served_or_named_with_a_reason() -> None:
    """V40: `PANEL_SOURCES` is four of upstream's drafters; `DRAFT_PROVIDERS` is all of them, and a new one
    (`prs_supplement`, 0.12) arrived with nothing here noticing."""
    from just_dna_enricher.drafting import DRAFT_PROVIDERS

    # One drafter each, upstream's provider name and our source name (`draft-gwas` is upstream's command).
    spelled = {"mitomap": "mitomap-miss", "gwas_catalog": "gwas"}
    exempt = {"prs_supplement": "reads the author's own file, so there is no snapshot to lend (ROADMAP 0.39, D12)"}
    assert len(DRAFT_PROVIDERS) >= 7, sorted(DRAFT_PROVIDERS)
    assert set(exempt) <= set(DRAFT_PROVIDERS), "an exempt drafter upstream no longer has"
    served = {spelled.get(name, name) for name in DRAFT_PROVIDERS if name not in exempt}
    assert served == set(DRAFT_SOURCES)


def test_every_draft_source_names_an_error_type_the_enricher_defines() -> None:
    """The catch list resolves, so it cannot name a class that moved and silently catch nothing.

    Upstream carries the full roster of this tier's error types and walks it against the package
    (RM216), which is what makes naming them on our side safe rather than a hand-kept list going
    stale in the dark. This is the half of that guard that lives here.
    """
    from just_dna_registry.services.drafting import draft_errors

    for name in DRAFT_SOURCES:
        caught = draft_errors(name)
        assert all(issubclass(cls, Exception) for cls in caught)
        # The shared preconditions plus exactly one type of the source's own.
        assert len(caught) == 4, f"{name} does not inherit the shared precondition errors"
        assert {c.__name__ for c in caught} >= {"DraftError", "EnrichmentError", "LicenseRefusal"}


@pytest.mark.skipif(_CLINVAR is None, reason="this box has no ClinVar snapshot")
def test_a_spec_mid_authoring_is_reported_rather_than_crashing_the_endpoint(tmp_path) -> None:
    """A `module_spec.yaml` carrying only `name:` is an ordinary state, not a broken request.

    `enrich.source_build_mismatch` runs before any provider writes a coordinate and raises
    `EnrichmentError` on a spec whose declaration it cannot read. Nothing caught it, so this endpoint
    answered with a traceback — the shape CLAUDE.md records for `/check` before enricher 0.6.2, an
    endpoint whose whole contract is to report, failing over something it was built to report on.
    """
    client = _app(tmp_path, clinvar_cache=_CLINVAR)
    resp = client.post(
        _URL,
        params={"source": "clinvar", "gene": ["F5"]},
        files=[("files", ("module_spec.yaml", b'schema_version: "1.0"\nmodule:\n  name: halfway\n',
                          "text/yaml"))],
        headers=_AUTH,
    )

    assert resp.status_code == 422, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "draft_failed"
    assert detail["source"] == "clinvar"
    assert detail["error_type"] == "EnrichmentError"
    # The enricher's own sentence, which names the remedy — kept rather than replaced by ours.
    assert "genome_build" in detail["errors"][0]


@pytest.mark.skipif(_CLINVAR is None, reason="this box has no ClinVar snapshot")
def test_a_species_that_contradicts_the_build_is_refused_without_naming_our_folder(tmp_path) -> None:
    """Format 0.16 (RM742) raises where a spec states a mouse on a human assembly, and its sentence names the file by its
    path in our temporary folder."""
    client = _app(tmp_path, clinvar_cache=_CLINVAR)
    spec = (b'schema_version: "1.0"\nmodule:\n  name: mixed\n  title: T\n  description: D\n  report_title: R\n'
            b"genome_build: GRCh38\nspecies: 10090\n")
    resp = client.post(
        _URL, params={"source": "clinvar", "gene": ["F5"]}, files=[("files", ("module_spec.yaml", spec, "text/yaml"))],
        headers=_AUTH,
    )
    assert resp.status_code == 422, resp.text
    said = resp.json()["detail"]["errors"][0]
    assert "10090" in said and "GRCh38" in said
    assert "/" not in said, said


@pytest.mark.skipif(_CLINVAR is None, reason="this box has no ClinVar snapshot")
def test_a_real_draft_comes_back_as_a_tree_that_deliberately_does_not_validate(tmp_path) -> None:
    """The whole point, driven end to end against a real snapshot.

    The assertions are about what a *caller* needs and could otherwise get wrong: that the placeholder
    is there (so the spec will not validate, by design), that the report says which snapshots
    answered, and that `validates` is stated rather than left to be inferred from a missing field.
    """
    from just_dna_format.vocab import TEMPLATE_PLACEHOLDER

    # F5 rather than a gene that happens to match nothing: the first draft of this test asked for
    # CYP2C19, drafted zero rows, and every assertion below it passed without touching a drafter.
    client = _app(tmp_path, clinvar_cache=_CLINVAR)
    resp = client.post(
        _URL,
        params={"source": "clinvar", "gene": ["F5"], "min_review_stars": 1},
        files=_parts(),
        headers=_AUTH,
    )

    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    report = json.loads(members[DRAFT_REPORT_FILE])

    assert report["source"] == "clinvar"
    assert report["lanes_read"] == ["clinvar"]
    assert report["validates"] is False
    assert report["placeholder"] == TEMPLATE_PLACEHOLDER
    assert TEMPLATE_PLACEHOLDER in report["next_step"]
    assert "module_spec.yaml" in members, "the uploaded tree comes back, not only what was appended"

    drafted = {table["csv"]: table["added"] for table in report["tables"] if table["added"]}
    assert drafted, "nothing was drafted, so the rest of this test would prove nothing"
    assert set(drafted) <= set(DRAFT_SOURCES["clinvar"].produces)

    # **Not every drafted table needs a curator, and the report must not pretend otherwise.**
    # `studies.csv` gains citation rows that need no judgement; `variants.csv` gains rows whose
    # genotype and conclusion only a curator can decide. `needs_curation` is read off the bytes, so
    # it names the second and not the first — telling an author to fill cells that are already
    # complete is the same class of wrongness as not telling them at all.
    assert report["needs_curation"], "a draft with added rows and nothing to curate is suspicious"
    for csv_name in report["needs_curation"]:
        assert TEMPLATE_PLACEHOLDER.encode() in members[csv_name]
    for csv_name in set(drafted) - set(report["needs_curation"]):
        assert TEMPLATE_PLACEHOLDER.encode() not in members[csv_name], (
            f"{csv_name} holds a placeholder but was not listed as needing curation"
        )
    assert all(name in report["next_step"] for name in report["needs_curation"])


@pytest.mark.skipif(_CLINVAR is None, reason="this box has no ClinVar snapshot")
def test_a_dry_run_returns_the_report_and_writes_no_spec_files(tmp_path) -> None:
    """The documented first move, and it has to be observably different from a real draft."""
    client = _app(tmp_path, clinvar_cache=_CLINVAR)
    resp = client.post(
        _URL,
        params={"source": "clinvar", "gene": ["F5"], "dry_run": True},
        files=_parts(),
        headers=_AUTH,
    )

    assert resp.status_code == 200, resp.text
    members = _members(resp.content)
    assert set(members) == {DRAFT_REPORT_FILE}

    report = json.loads(members[DRAFT_REPORT_FILE])
    assert report["dry_run"] is True
    assert report["tables"], "a dry run that reports no table is not a preview of anything"
    assert all(table["written"] is False for table in report["tables"])
    assert any(table["added"] for table in report["tables"])

    # A dry run writes nothing, so `needs_curation` is empty for a reason that has nothing to do with
    # whether curation is owed. That is the one shape where the empty list would read as "all clear",
    # so `next_step` has to say which history produced it.
    assert report["needs_curation"] == []
    assert "dry_run" in report["next_step"] or "Preview" in report["next_step"]
    assert "will not pass /validate" not in report["next_step"]


# ── What a drafter held back (S40) ────────────────────────────────────────────


def _draft(client: TestClient, source: str, **params) -> dict:
    resp = client.post(_URL, params={"source": source, **params}, files=_parts(), headers=_AUTH)
    assert resp.status_code == 200, resp.text
    return json.loads(_members(resp.content)[DRAFT_REPORT_FILE])


@pytest.mark.parametrize("dry_run", [False, True])
def test_rows_held_back_because_nobody_asked_are_counted_and_have_a_next_step(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], dry_run: bool
) -> None:
    """A remote CIViC draft held back 138 rows the caller could place by running it online themselves, and said so only
    inside a warning whose remedy ("re-run online") a remote caller cannot take."""
    from just_dna_enricher import civic_draft

    held = dict.fromkeys(civic_draft.CIVIC_WITHHELD_REASONS, 0) | {"caid_unresolved": 138, "contested_variant": 2}
    monkeypatch.setattr(drafting, "resolve_snapshots", lambda source, settings: {"civic": tmp_path})
    monkeypatch.setattr(
        civic_draft, "draft_panel_from_civic", lambda *a, **k: civic_draft.CivicDraftResult(
            withheld=held, folded_variants=5)
    )
    report = _draft(_app(tmp_path), "civic", gene=["VHL"], dry_run=dry_run)
    assert (report["folded_variants"], report["folded_studies"]) == (5, 0)

    assert report["offline"] is True
    assert report["withheld"] == held, "every reason upstream counts, its measured zeros included"
    assert "138 more row(s)" in report["next_step"] and "draft-panel --source civic" in report["next_step"]
    assert report["next_step"].startswith("Preview" if dry_run else "Nothing here"), "added to, never replaced"

    client_cli._echo_draft(report, dry_run=dry_run)
    out = capsys.readouterr().out
    assert "held back: 138 caid_unresolved" in out and "held back: 2 contested_variant" in out
    assert "gene_not_requested" not in out, "a reason that held nothing back is not printed"
    assert "draft-panel --source civic" in out
    assert "folded: 5 evidence item(s)" in out and "studies.csv" not in out


def test_a_reason_the_caller_cannot_act_on_adds_no_next_step(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from just_dna_enricher import civic_draft

    held = dict.fromkeys(civic_draft.CIVIC_WITHHELD_REASONS, 0) | {"contested_variant": 2}
    monkeypatch.setattr(drafting, "resolve_snapshots", lambda source, settings: {"civic": tmp_path})
    monkeypatch.setattr(
        civic_draft, "draft_panel_from_civic", lambda *a, **k: civic_draft.CivicDraftResult(withheld=held)
    )
    assert "ClinGen" not in _draft(_app(tmp_path), "civic", gene=["VHL"])["next_step"]


def test_the_reason_the_sentence_is_keyed_on_is_upstreams() -> None:
    from just_dna_enricher.civic_draft import CIVIC_WITHHELD_REASONS

    assert drafting.NOT_CONSULTED in CIVIC_WITHHELD_REASONS


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
def test_cpics_definitions_can_be_left_out_or_insisted_on(tmp_path) -> None:
    """RM755: under `non_commercial` they come unless `definitions=false`; `definitions=true` refuses the draft rather
    than answer without them. No other source reads the option."""
    client = _app(tmp_path, cpic_cache=_CPIC)

    def ask(**params):
        return client.post(
            _URL, params={"source": "cpic", "gene": ["CYP2C19"], **params}, files=_parts(), headers=_AUTH)

    defines = {"haplotypes.csv", "haplotype_open_positions.csv"}
    came = {
        sent: defines & set(_members(ask(declared_use="non_commercial", **params).content))
        for sent, params in (("unsent", {}), ("false", {"definitions": False}))
    }
    assert came["unsent"] and not came["false"]
    refused = ask(declared_use="unstated", definitions=True)
    assert refused.status_code == 422 and refused.json()["detail"]["error"] == "draft_failed", refused.text
    stray = client.post(_URL, params={"source": "civic", "definitions": False}, files=_parts(), headers=_AUTH)
    assert stray.json()["detail"]["rejected"] == ["definitions"], stray.text


def test_a_drafter_with_no_such_account_says_null_not_zero(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """CPIC's result type has no `withheld` at all, so the report says `null`, never zeros it did not measure.

    The drafter is stubbed with upstream's own result type, so a `withheld` field it grows fails here."""
    from just_dna_enricher import pgx_draft

    assert "withheld" not in {f.name for f in dataclasses.fields(pgx_draft.PgxDraftResult)}
    monkeypatch.setattr(drafting, "resolve_snapshots", lambda source, settings: {"cpic": tmp_path})
    monkeypatch.setattr(pgx_draft, "draft_gene", lambda *a, **k: pgx_draft.PgxDraftResult())
    report = _draft(_app(tmp_path), "cpic", gene=["CYP2C19"], dry_run=True)
    assert report["withheld"] is None and "withheld_brackets" not in report
    # 0.40: the two ClinVar keeps are null here for the same reason, and nothing tells the author to copy a block.
    assert report["panel_provenance"] is None and report["unjudged_links"] is None
    assert "panel_provenance" not in report["next_step"]


@pytest.mark.skipif(_CLINVAR is None, reason="this box has no ClinVar snapshot")
def test_the_real_clinvar_drafter_accounts_for_the_citations_it_excluded(tmp_path, capsys) -> None:
    """Since format 0.12 (RM575) ClinVar keeps an account: every reason upstream names, or none when it did not read
    the citation table. A reason it could not measure arrives as `None` and is printed as such, never as a zero."""
    from just_dna_enricher.clinvar_draft import CLINVAR_WITHHELD_REASONS

    report = _draft(_app(tmp_path, clinvar_cache=_CLINVAR), "clinvar", gene=["F5"], dry_run=True)
    assert CLINVAR_WITHHELD_REASONS, "upstream's reasons are the denominator"
    assert set(report["withheld"]) in (set(), set(CLINVAR_WITHHELD_REASONS))
    # V11 and V24 (0.40): the block a remote author has to write, valid as `module_spec.yaml` takes it.
    from just_dna_format.manifest import PanelProvenance

    assert PanelProvenance.model_validate(report["panel_provenance"]).genes == ["F5"]
    assert "`panel_provenance`" in report["next_step"] and "unjudged_links" in report
    client_cli._echo_draft(report, dry_run=True)
    out = capsys.readouterr().out
    for reason, count in report["withheld"].items():
        if count is None:
            assert f"held back: {reason} could not be measured" in out


@pytest.mark.skipif(_CIVIC is None, reason="this box has no CIViC snapshot")
def test_the_real_civic_drafter_accounts_for_what_it_held_back(tmp_path) -> None:
    """The report's numbers come from the real drafter, VHL being the gene S40 met."""
    report = _draft(_app(tmp_path, civic_cache=_CIVIC), "civic", gene=["VHL"], dry_run=True)
    assert report["withheld"]["caid_unresolved"] > 0
    assert str(report["withheld"]["caid_unresolved"]) in report["next_step"]


@pytest.mark.skipif(_MITOMAP_MISS is None, reason="this box has no mitomap_miss snapshot")
def test_mitomaps_brackets_stay_beside_the_account_not_in_it(tmp_path) -> None:
    report = _draft(_app(tmp_path, mitomap_miss_cache=_MITOMAP_MISS), "mitomap-miss", dry_run=True)
    assert report["withheld"] and isinstance(report["withheld_brackets"], dict)
    assert not set(report["withheld"]) & set(report["withheld_brackets"])


# Each source's upstream drafter, as `drafting` calls it. The guard below reads their signatures, so a drafter that
# starts taking the reference fails here until we hand it ours.
_UPSTREAM_DRAFTERS = {
    "clinvar": ("clinvar_draft", "draft_gene_panel"),
    "pubmind": ("pubmind_draft", "draft_gene_panel_from_pubmind"),
    "civic": ("civic_draft", "draft_panel_from_civic"),
    "mitomap-miss": ("mitomap_draft", "draft_panel_from_mitomap_miss"),
    "clinpgx": ("clinpgx_draft", "draft_pharm_variants"),
    "cpic": ("pgx_draft", "draft_gene"),
    "strchive": ("strchive_draft", "draft_repeat_loci"),
    "gwas": ("gwas_draft", "draft_from_gwas"),
}


def test_every_drafter_that_reads_bases_is_handed_this_boxs_reference(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Integration ledger V3: CPIC's drafter takes `sequences` and was handed none, so on a box with a bound FASTA its
    deletion, insertion and repeat rows were withheld as reference-unreadable. Every upstream drafter whose signature
    takes `sequences` must receive the process's shared reader; the others must not be sent one."""
    assert set(_UPSTREAM_DRAFTERS) == set(DRAFT_SOURCES), "every source we draft from is in the table"
    sentinel = object()
    monkeypatch.setattr(drafting, "shared_sequences", lambda: sentinel)
    takes = 0
    for source, (module_name, function_name) in _UPSTREAM_DRAFTERS.items():
        module = importlib.import_module(f"just_dna_enricher.{module_name}")
        wants = "sequences" in inspect.signature(getattr(module, function_name)).parameters
        takes += wants
        seen: dict = {}

        def capture(*args, _seen=seen, **kwargs):
            _seen.update(kwargs)
            raise RuntimeError("stop after the call")

        monkeypatch.setattr(module, function_name, capture)
        lanes = ("clinvar", "pubmind", "civic", "mitomap_miss", "clinpgx", "cpic", "strchive", "gwas_catalog")
        request = drafting.DraftRequest(
            spec_dir=tmp_path, genes=("CYP2C19",), snapshots=dict.fromkeys(lanes, tmp_path),
        )
        with pytest.raises(RuntimeError, match="stop after the call"):
            drafting.DRAFT_SOURCES[source].run(request)
        assert (seen.get("sequences") is sentinel) == wants, (source, wants, seen.get("sequences"))
    assert takes >= 2, "civic and cpic take the reference at enricher 0.12.1; fewer means the signatures were not read"


def test_a_drafts_own_repeat_is_counted_apart_from_a_row_the_spec_held(tmp_path, capsys) -> None:
    """Format 0.13 (RM562): a key drafted twice in one batch is `repeated_in_batch`, no longer `already_present`. Every
    status upstream's own summary knows has a count here, and one it adds later is shown under its own name."""
    from types import SimpleNamespace

    from just_dna_compiler.draft import _ROW_STATUSES, DraftReport, RowOutcome

    from just_dna_registry.services.drafting import ROW_STATUSES, _tables

    assert set(ROW_STATUSES) == set(_ROW_STATUSES)
    outcomes = [RowOutcome(("rs1",), s) for s in ("added", "added", "already_present", "repeated_in_batch")]
    outcomes.append(SimpleNamespace(key=("rs1",), status="a_later_status", differences={}))
    report = DraftReport("variants.csv", tmp_path / "variants.csv", outcomes, written=True)
    (table,) = _tables(SimpleNamespace(reports=[report]))
    assert (table["added"], table["already_present"], table["repeated_in_batch"]) == (2, 1, 1)
    assert table["other"] == {"a_later_status": 1}
    client_cli._echo_draft({"source": "clinvar", "tables": [table]}, dry_run=False)
    line = next(line for line in capsys.readouterr().out.splitlines() if "variants.csv" in line)
    assert "1 already present" in line and "1 repeated within this draft" in line and "1 a_later_status" in line
