"""
Unit tests for `services/enrich.py` — the seam where the network tier is wired.

Three things worth pinning that no HTTP test reaches:

* **The tier boundary.** CONSTITUTION Principle 2 says the compile path never imports the enricher.
  That is enforceable only because the import is lazy, and enforceable *forever* only because a test
  checks it.
* **VRS coverage**, which since enricher 0.5.1 (RM40) the registry *projects* rather than derives —
  so what is worth pinning moved: not the arithmetic, but that a dry run's numbers still equal the
  ones the compiler independently stamps into the manifest.
* **Cache resolution**, where the difference between "as configured" and "as resolved" decides
  whether a deployment can be pinned at all.
"""

import dataclasses
import inspect
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

import httpx
import pytest
import typer
from format_checkout import FORMAT_CHECKOUT

from just_dna_registry import cli
from just_dna_registry.config import Settings
from just_dna_registry.models.api import SpecStats
from just_dna_registry.services.enrich import (
    FALLBACK_SUBJECT_TABLES,
    REFERENCE_NAMES,
    RESOLUTION_REFERENCES,
    EnrichmentGate,
    EnrichOutcome,
    _render_notes,
    available_references,
    cache_lanes,
    clin_sig_skip_note,
    configured_caches,
    enricher_available,
    enrichment_subject_count,
    pullable_lanes,
    unresolved_hint,
    vrs_coverage,
)

# ── The tier boundary ─────────────────────────────────────────────────────────


def test_the_compile_path_does_not_import_the_enricher() -> None:
    """CONSTITUTION Principle 2, made mechanical.

    `services/publish.py` runs the compile. If it ever gains a module-level `just_dna_enricher`
    import — directly or through something it imports — the compile path is importing the network
    tier, and the guarantee that the compiler cannot fetch stops being structural. Checked in a fresh
    interpreter, because in this one the enricher is already imported by other tests.
    """
    probe = (
        "import sys; import just_dna_registry.services.publish; "
        "print('just_dna_enricher' in sys.modules)"
    )
    out = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False", out.stdout


def test_importing_the_drafting_service_does_not_pull_the_network_tier() -> None:
    """The same laziness one module along, asserted rather than promised by a comment.

    `services/drafting.py` calls seven enricher drafters, and every one of those imports sits inside
    the adapter that uses it. Two things break if one drifts to module level: the module stops being
    importable on an install without the `server` extra, and the network tier lands one import away
    from `services/publish`, which drafting already imports from.
    """
    probe = (
        "import sys; import just_dna_registry.services.drafting; "
        "print('just_dna_enricher' in sys.modules)"
    )
    out = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False", out.stdout


# ── VRS coverage ──────────────────────────────────────────────────────────────


def test_vrs_coverage_projects_the_enrichers_own_counters() -> None:
    """Since enricher 0.5.1 (RM40) the counting is upstream's and this only renders it.

    That is the whole value of the RM: through 0.11 the registry counted slots itself over
    `EnrichmentResult.rows`, because `enrich()` computed a `MintResult` and dropped it — so a dry run
    could disagree with the manifest a publish would stamp from the same data. What is left to test
    is that nothing is re-derived here, including `complete`, which is the enricher's derivation
    rather than a comparison repeated on this side.
    """

    @dataclass
    class _Mint:  # the shape of `just_dna_enricher.vrs.MintResult`
        alleles: int
        identified: int
        complete: bool
        unmintable_reasons: dict[str, int]

    coverage = vrs_coverage(
        _Mint(alleles=4, identified=2, complete=False, unmintable_reasons={"indel: needs seq": 2})
    )
    assert (coverage.alleles, coverage.identified, coverage.complete) == (4, 2, False)
    # The actionable half, previously reachable only as a log line.
    assert coverage.unmintable_reasons == {"indel: needs seq": 2}


def test_vrs_coverage_distinguishes_not_minted_from_a_coverage_of_zero() -> None:
    """`None` in means the pass did not run, which is not the same as running and naming nothing.

    Both render `alleles == 0`, so the difference has to live in `complete`: never `True` (that would
    claim a vacuous success), and never `False` for a table that was never asked about.
    """
    assert vrs_coverage(None).complete is None
    assert vrs_coverage(None).unmintable_reasons == {}


def test_a_dry_run_reports_the_same_coverage_the_manifest_will_carry(tmp_path: Path) -> None:
    """The guarantee RM40 buys, end to end rather than by construction.

    `manifest.compilation.vrs_alleles` / `vrs_alleles_identified` are stamped by the *compiler* from
    the resolution table; `/check` reports the *enricher's* counters for the same table. Two
    independent producers of one number, which is exactly the shape that drifts — so this publishes
    and dry-runs the same spec and demands they agree.
    """
    from fastapi.testclient import TestClient

    from just_dna_registry.api.app import create_app

    empty = tmp_path / "no-cache"
    client = TestClient(
        create_app(
            Settings(
                db_path=tmp_path / "m.db", local_storage_dir=tmp_path / "a",
                ensembl_cache=empty, clinvar_cache=empty, constraint_cache=empty,
            )
        )
    )
    repo = client.app.state.repo
    account_id = repo.create_account("antonkulaga")
    repo.add_namespace("just-dna-seq", account_id)
    repo.add_api_key("mk_live_testkey", account_id)
    auth = {"Authorization": "Bearer mk_live_testkey"}

    yaml = (
        'schema_version: "1.0"\nmodule:\n  name: coronary\n  title: C\n  description: d\n'
        "  report_title: C\ngenome_build: GRCh38\n"
    )
    variants = (
        "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
        "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
    )
    studies = "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,1,T,0.05,E,U\n"
    parts = [
        ("files", ("module_spec.yaml", yaml.encode(), "text/yaml")),
        ("files", ("variants.csv", variants.encode(), "text/csv")),
        ("files", ("studies.csv", studies.encode(), "text/csv")),
    ]

    check = client.post(
        "/api/v1/modules/just-dna-seq/coronary/check",
        params={"offline": True}, files=parts, headers=auth,
    )
    assert check.status_code == 200, check.text
    reported = check.json()["enrichment"]["vrs"]

    published = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"}, files=parts, headers=auth,
    )
    assert published.status_code == 201, published.text
    compilation = published.json()["compilation"]

    assert reported["alleles"] == compilation["vrs_alleles"]
    assert reported["identified"] == compilation["vrs_alleles_identified"]


# ── Cache resolution ──────────────────────────────────────────────────────────


def test_configured_caches_passes_the_setting_through_unresolved(tmp_path: Path) -> None:
    """What the enricher is handed must be the configured path, even when nothing is there.

    Resolving first and passing the result would send `None` for an empty cache, and `None` tells the
    enricher to go looking — which is exactly the ambient discovery the setting exists to forbid.
    """
    empty = tmp_path / "not-provisioned"
    settings = Settings(ensembl_cache=empty, clinvar_cache=empty, constraint_cache=empty)
    assert configured_caches(settings)["ensembl"] == empty
    # ...while *resolution* correctly reports there is nothing usable there.
    assert available_references(settings)["ensembl"] is None


class _Captured(Exception):
    """Raised by the stand-in `enrich()` once it has seen its arguments, so nothing runs past it."""


def _enrich_cache_parameters() -> list[str]:
    """Every `*_cache` parameter of the installed `enrich()`, each of which must name a lane we
    configure. Not filtered by the lanes we know: a lane `enrich()` takes and we have no setting for
    is the C7 failure itself (format 0.8's `clinvar_gkm_cache` arrived that way), and a filter would
    let it pass by never asking."""
    from just_dna_enricher.enrich import enrich

    names = [name for name in inspect.signature(enrich).parameters if name.endswith("_cache")]
    # Floor: ensembl, clinvar, pubmind and civic as of enricher 0.7. An emptied signature read
    # (a renamed module, a wrapper) would otherwise pass every assertion below vacuously.
    assert len(names) >= 4, names
    unconfigured = sorted(n for n in names if n.removesuffix("_cache") not in configured_caches(Settings()))
    assert not unconfigured, f"enrich() takes lanes this service has no setting for: {unconfigured}"
    return names


@pytest.mark.parametrize("path", ["publish", "dry_run"])
def test_every_cache_enrich_takes_is_handed_the_configured_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Both `enrich()` call sites pass each lane the configured path, never `None` by omission.

    An omitted `*_cache` argument defaults to `None`, and `None` tells the enricher to resolve the
    lane itself: the ambient discovery the configured setting exists to forbid. Through 0.27.0 the
    PubMind and CIViC caches were omitted on both paths (the liaison's C7), so whatever the enricher
    found on its own fed `published_refutation` into `verification.json`.
    """
    parameters = _enrich_cache_parameters()  # read before the stand-in replaces `enrich`
    settings = Settings(
        **{lane: tmp_path / lane for lane in ("ensembl_cache", "clinvar_cache", "constraint_cache")},
        pubmind_cache=tmp_path / "pubmind",
        civic_cache=tmp_path / "civic",
        enrich_offline=True,
    )
    seen = _enrich_kwargs(tmp_path, monkeypatch, path, settings)
    lanes = configured_caches(settings)
    for name in parameters:
        assert name in seen, f"{name} is not passed, so the enricher discovers it ambiently"
        assert seen[name] == lanes[name.removesuffix("_cache")], name


def test_the_lanes_a_re_derivation_requires_are_lanes_enrich_is_handed() -> None:
    """0.39 (format 0.12, RM514): `enrich()` takes `dbsnp_history_cache`, so the lane is passed with the rest
    rather than exported at boot as 0.38 did. The re-derivation gate still names it (`REDERIVE_REQUIRED_LANES`):
    a gate read off `ENRICH_LANES` would refuse a sweep over any optional lane, and an emptied tuple would let a
    sweep re-derive without dbSNP history, which is final."""
    from just_dna_registry.services.enrich import ENRICH_LANES, REDERIVE_REQUIRED_LANES

    assert "dbsnp_history" in REDERIVE_REQUIRED_LANES  # the floor: an emptied tuple passes the subset below
    assert set(REDERIVE_REQUIRED_LANES) <= set(ENRICH_LANES) <= set(cache_lanes())
    takes = {n.removesuffix("_cache") for n in inspect.signature(_upstream_enrich()).parameters if n.endswith("_cache")}
    assert set(REDERIVE_REQUIRED_LANES) <= takes, sorted(set(REDERIVE_REQUIRED_LANES) - takes)


def _upstream_enrich() -> object:
    from just_dna_enricher.enrich import enrich

    return enrich


def _enrich_kwargs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, settings: Settings, *, offline: bool = True
) -> dict[str, object]:
    """The keyword arguments one of the two call sites hands `enrich()`, captured before it runs."""
    import just_dna_enricher.enrich as upstream

    from just_dna_registry.services import enrich as enrich_service

    seen: dict[str, object] = {}

    def capture(_spec_dir: Path, **kwargs: object) -> None:
        seen.update(kwargs)
        raise _Captured

    monkeypatch.setattr(upstream, "enrich", capture)
    spec = tmp_path / "spec"
    spec.mkdir()
    with pytest.raises(_Captured):
        if path == "publish":
            enrich_service.enrich_spec(spec, settings)
        else:
            enrich_service._run_enrichment_passes(
                settings=settings, spec_dir=spec, offline=offline,
                caches=configured_caches(settings), frequencies=False, literature=False,
                identifiers=False, acmg=False,
            )
    return seen


def _enrich_client_parameters() -> list[str]:
    """Every client `enrich()` accepts, read off its signature: `resolver` and each `*_client`."""
    from just_dna_enricher.enrich import enrich

    names = [n for n in inspect.signature(enrich).parameters if n == "resolver" or n.endswith("_client")]
    # Floor: resolver, gnomad_client and grch37_client as of enricher 0.8.
    assert len(names) >= 3, names
    return names


@pytest.mark.parametrize("path", ["publish", "dry_run"])
def test_every_client_enrich_accepts_is_the_shared_bundles_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Online, both call sites hand `enrich()` the shared bundle's member for every client it takes.

    An omitted client is `None`, and `enrich()` then builds its own with a fresh `PacingGate`, so the
    pace is per call and N concurrent runs egress at N times the interval. `grch37_client` was omitted
    on both paths through 0.28.1 while the bundle held one; a `--jobs` sweep is N concurrent runs.
    """
    from just_dna_registry.services.enrich import close_lookup_clients, shared_lookup_clients

    parameters = _enrich_client_parameters()  # read before the stand-in replaces `enrich`
    close_lookup_clients()
    try:
        seen = _enrich_kwargs(tmp_path, monkeypatch, path, Settings(enrich_offline=False), offline=False)
        bundle = shared_lookup_clients()
        members = [getattr(bundle, field) for field in vars(bundle)]
        for name in parameters:
            assert seen.get(name) is not None, f"{name} is not passed, so enrich() builds an unpaced one"
            if name == "pgs_client":
                # 0.39 (format 0.12): deliberately not a bundle member, since its score cache is per-run state;
                # one per run, paced on the process's one PGS gate, and the size limit goes beside it.
                from just_dna_registry.services import enrich as enrich_service

                assert seen[name]._gate is enrich_service._pgs_gate
                assert seen["max_score_terms"] == Settings().pgs_max_rows == 1_000_000
                continue
            assert any(seen[name] is member for member in members), f"{name} is not the bundle's client"
    finally:
        close_lookup_clients()


@pytest.mark.parametrize("path", ["publish", "dry_run"])
@pytest.mark.parametrize("configured", [None, True])
def test_the_dataset_currency_probe_is_off_unless_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str, configured: bool | None
) -> None:
    """C9: upstream's `verify_datasets` defaults on and probes each recorded source through clients
    outside the shared bundle and the pace ledger. Both call sites pass the setting, which is off
    unless an operator sets it: omitting the argument would inherit upstream's `True`."""
    settings = Settings(enrich_offline=True) if configured is None else Settings(
        enrich_offline=True, enrich_verify_datasets=configured
    )
    seen = _enrich_kwargs(tmp_path, monkeypatch, path, settings)
    assert seen["verify_datasets"] is (configured is True)


def test_available_references_ignores_ambient_state_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An explicit setting must win over the environment, or CI and production disagree."""
    monkeypatch.setenv("JUST_DNA_ENSEMBL_CACHE", "/somewhere/else/entirely")
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", "/another/place")
    settings = Settings(ensembl_cache=tmp_path / "empty")
    assert available_references(settings)["ensembl"] is None


def test_the_report_reads_the_same_dotenv_the_run_would(tmp_path: Path) -> None:
    """`available_references` must not suppress the `.env` that `enrich()` goes on to load.

    We passed `load_dotenv_file=False` until 0.18.1, which was inert while enricher `_cache_dir`
    loaded the file unconditionally. Enricher 0.6.3 (S39) threads the flag through, so from that
    version on the argument really does suppress the load — for the *reporting* caller only, since
    `enrich()` calls the same resolvers with the default. The result is a boot check and a
    `warm-caches` describing a different cache from the one a publish enriches against.

    Driven in a subprocess with a controlled CWD, because the two loaders disagree only about *where*
    to look: `config.py` uses python-dotenv's frame-walking `find_dotenv()` (from the installed
    package), the enricher uses `usecwd=True` (from the process CWD). In this checkout those coincide,
    which is exactly why the divergence was invisible here and would have shown up in a container.
    `JUST_DNA_ENSEMBL_CACHE` is the key under test precisely because this repo's own `.env` does not
    set it, so the checkout's file cannot mask the result either way.

    Run against the flag restored, this fails — with whatever the ladder falls through to once the
    `.env` is suppressed, which is host-dependent and is the sharpest part of the bug: `None` on a
    clean machine, and on a developer's box the stray `~/.cache/just-dna-pipelines/ensembl_variations`
    that `configured_caches` exists to keep out. That is what it printed when this was watched failing.
    """
    reference = tmp_path / "ref" / "ensembl_variations"
    (reference / "data").mkdir(parents=True)
    (reference / "data" / "variations.parquet").write_bytes(b"")  # presence is all the ladder checks

    # Three directories, and the separation is the whole experiment. The `.env` sits in the CWD, which
    # is where the enricher looks; the probe script sits somewhere that walks up to neither, which is
    # where python-dotenv looks when `config.py` calls it. It must be a **file** rather than
    # `python -c`: with `-c` there is no `__main__.__file__`, python-dotenv takes itself to be
    # interactive and falls back to the CWD, and both loaders find the file for the wrong reason.
    work = tmp_path / "work"
    work.mkdir()
    (work / ".env").write_text(f"JUST_DNA_ENSEMBL_CACHE={reference}\n")
    runner = tmp_path / "runner"
    runner.mkdir()
    probe = runner / "probe.py"
    probe.write_text(
        "from just_dna_registry.config import Settings\n"
        "from just_dna_registry.services.enrich import available_references\n"
        "print(available_references(Settings())['ensembl'])\n"
    )

    env = {k: v for k, v in os.environ.items() if not k.startswith("JUST_DNA_")}
    out = subprocess.run(
        [sys.executable, str(probe)],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == str(reference), out.stdout


# ── What the cost guard is actually counting ──────────────────────────────────


def test_a_pgx_module_is_not_zero_subjects(tmp_path: Path) -> None:
    """The bound has to count what `enrich()` asks about, not what `variants.csv` holds.

    A PGx module has no `variants.csv` at all, so `variant_count` is `0` while the enricher collects a
    subject per PGx row — the one module family whose row count the old guard could not see. Measured
    against the format's own reference example rather than asserted: the numbers below come from the
    compiler's `validate_spec`, so a change in what it reports fails here.
    """
    from just_dna_compiler.compiler import validate_spec

    example = FORMAT_CHECKOUT / "reference_examples" / "pgx_slco1b1_simvastatin"
    if not example.is_dir():
        pytest.skip("just-dna-format reference examples not checked out beside this repo")

    raw = validate_spec(example).stats or {}
    stats = SpecStats.model_validate(
        {k: v for k, v in raw.items() if k in SpecStats.model_fields}
    )
    assert stats.variant_count == 0             # the old guard's entire input
    assert stats.table_rows["pharm_variants.csv"] == 9
    # Nine rows, one variant at nine genotypes: the run asks once (upstream dedupes by `variant_key`).
    # The old row-sum said nine; neither is zero, which is what this test was written against.
    from just_dna_enricher.enrich import collect_subjects

    asked = len(collect_subjects(example, []))
    assert 1 <= asked <= 9
    assert enrichment_subject_count(example, stats) == asked


_SPEC_YAML = "module:\n  name: proxies\n  version: 1.0.0\n  title: P\n  description: d\n  report_title: R\ngenome_build: GRCh38\n"


def test_the_count_is_upstreams_own_collection_study_proxies_included(tmp_path: Path) -> None:
    """A study's LD proxy is a subject since enricher 0.8 (RM331); the old hand-kept list counted none.

    The expected number is upstream's `collect_subjects` over the same directory, never a constant: the
    count is whatever the run will ask, deduplicated by `variant_key`."""
    from just_dna_compiler.compiler import load_spec_variants
    from just_dna_enricher.enrich import collect_subjects

    (tmp_path / "module_spec.yaml").write_text(_SPEC_YAML)
    (tmp_path / "variants.csv").write_text(
        "rsid,genotype,state,conclusion\nrs4244285,A/G,risk,het\nrs1801133,A/G,protective,het\n"
    )
    (tmp_path / "studies.csv").write_text(
        "rsid,pmid,proxy_rsid\nrs4244285,29165669,rs12248560\nrs1801133,29165669,rs4244285\n"
    )
    (tmp_path / "diplotypes.csv").write_text("gene,diplotype\n" + "CYP2C19,*1/*2\n" * 50)
    stats = SpecStats.model_validate({"variant_count": 2, "table_rows": {"studies.csv": 2, "diplotypes.csv": 50}})
    variants, _, _ = load_spec_variants(tmp_path)
    expected = len(collect_subjects(tmp_path, variants))
    assert expected == 3  # two variants and one proxy that is not one of them; the other proxy is a variant
    assert enrichment_subject_count(tmp_path, stats) == expected


def test_a_refused_table_falls_back_to_the_generous_bound(tmp_path: Path) -> None:
    """Upstream refuses an invalid PGx table; the guard then over-counts from the stats, never under."""
    (tmp_path / "module_spec.yaml").write_text(_SPEC_YAML)
    (tmp_path / "pharm_variants.csv").write_text("not,a,pharm,table\n1,2,3,4\n")
    stats = SpecStats.model_validate(
        {"variant_count": 5, "table_rows": dict.fromkeys(FALLBACK_SUBJECT_TABLES, 2) | {"diplotypes.csv": 9_000}}
    )
    assert enrichment_subject_count(tmp_path, stats) == 5 + 2 * len(FALLBACK_SUBJECT_TABLES)
    assert "studies.csv" in FALLBACK_SUBJECT_TABLES


# ── A check that did not run ──────────────────────────────────────────────────


@dataclass
class _Findings:
    """The fields of `just_dna_enricher.enrich.EnrichmentResult` that `_render_notes` reads.

    Mirrored rather than constructed because the real class is built by a network run: what is under test
    is the *rendering* of a set of findings, and every finding shape here is one the enricher can
    genuinely return. A field the enricher adds and this class lacks fails loudly at the attribute
    access, which is the direction that matters — `_render_notes` reads unguarded on purpose, so that a
    new finding cannot be silently dropped from a publisher's warnings.
    """

    ref_mismatches: list = field(default_factory=list)
    clin_sig_conflicts: list = field(default_factory=list)
    clin_sig_not_checked: str | None = None
    clin_sig_comparison: object | None = None
    stale_rsids: list = field(default_factory=list)
    par_twins_dropped: list = field(default_factory=list)
    unreachable_rsids: list = field(default_factory=list)
    withheld_rsids: dict = field(default_factory=dict)
    partially_withheld_rsids: dict = field(default_factory=dict)
    declined: object | None = None


def _findings(**over) -> _Findings:
    return _Findings(**over)


def test_a_check_that_ran_adds_no_note() -> None:
    """`None` means it genuinely ran, and a clean pass must stay silent or the note means nothing."""
    assert clin_sig_skip_note(None) is None


def test_each_skip_reason_reaches_whoever_can_act_on_it() -> None:
    """The two machine tokens name a *deployment* state, so they are translated, not passed through.

    A publisher reading `no_snapshot` cannot act on the word; `warm-caches` is the operator's move and
    the env var is the operator's switch. Both lines also have to deny the reading they exist to
    prevent — that an empty conflict list was a pass.
    """
    disabled = clin_sig_skip_note("not_requested")
    assert "REGISTRY_ENRICH_VERIFY_CLINSIG=false" in disabled
    assert "not a clean bill of health" in disabled

    absent = clin_sig_skip_note("no_snapshot")
    assert "warm-caches" in absent
    assert "unchecked, not clean" in absent

    # V23: here and unreadable is a repair, not a pull, and upstream's bare token never reaches the publisher.
    unreadable = clin_sig_skip_note("unusable_snapshot")
    assert "could not be read" in unreadable
    assert "unchecked, not clean" in unreadable
    assert "warm-caches --apply" not in unreadable
    assert "unusable_snapshot" not in unreadable


def test_the_tautology_reason_is_passed_through_as_written() -> None:
    """The third reason is prose from the enricher, and it names the pins that matched.

    Translating it would drop exactly the part a publisher needs in order to agree with the skip, so
    this side only prefixes it.
    """
    reason = (
        "this module declares it was drafted from the very snapshot the check reads "
        "(release 2026-07-01), so every authored clin_sig is a copy of the value it would be "
        "compared against"
    )
    note = clin_sig_skip_note(reason)
    assert note == f"clin_sig cross-check did not run: {reason}"


def test_the_publish_path_never_renders_conflicts_without_the_skip() -> None:
    """The prose the publish path emits carries the skip beside the conflicts it qualifies.

    `_render_notes` feeds a failed publish's `warnings`, where an unqualified empty conflict list is
    the same misinformation the report field fixes.
    """

    notes = _render_notes(_findings(clin_sig_not_checked="no_snapshot"))
    assert any("clin_sig cross-check did not run" in n for n in notes)
    # ...and a check that ran contributes nothing, so the absence of a line is itself the signal.
    assert _render_notes(_findings()) == []


def test_the_publish_path_says_when_an_rsid_was_never_asked_about() -> None:
    """S20, in the prose a failed publish carries.

    `unresolved` counts keys with no position and is silent about why, so on its own it reads as "no
    such locus" — the one reading a failed request cannot support. This line exists so a publisher
    facing a strict refusal can tell whether to author coordinates or simply try again.
    """
    notes = _render_notes(_findings(unreachable_rsids=["rs6567160", "rs13010010"]))
    assert len(notes) == 1
    assert "rs6567160" in notes[0]
    assert "unchecked rather than empty" in notes[0]
    assert "Re-run" in notes[0]


# ── Actionability of the failure ──────────────────────────────────────────────


def test_the_unresolved_hint_names_both_remedies() -> None:
    """A strict refusal has two possible fixers — the author and the operator — and the message has
    to reach whichever one is reading it."""
    outcome = EnrichOutcome(ran=True, offline=True, unresolved=["rs1", "rs2"])
    hint = unresolved_hint(outcome, Settings())
    assert "2 variant(s) unresolved" in hint
    assert "warm-caches" in hint  # the operator's move
    assert "variants.csv" in hint  # the author's move


def test_the_hint_does_not_send_the_author_after_an_upstream_failure() -> None:
    """The third case, and the reason S20's distinction had to reach this function.

    All three of the usual remedies — provision a snapshot, allow egress, author coordinates — assume
    somebody's configuration or spec is at fault. When Ensembl was asked and never answered, none of
    them applies and every one of them costs the publisher work on a variant that is perfectly
    findable. So the advice for this case is only: try again.
    """
    outcome = EnrichOutcome(
        ran=True, offline=False, unresolved=["rs6567160"], unreachable_rsids=["rs6567160"]
    )
    hint = unresolved_hint(outcome, Settings())
    assert "rs6567160" in hint
    assert "Re-publish" in hint
    # The remedies that would be wrong here are absent, not merely de-emphasised.
    assert "warm-caches" not in hint and "variants.csv" not in hint


def test_the_hint_names_why_an_answered_key_was_withheld() -> None:
    """M4 (format 0.8, RM272/RM267): the sources say why a key they answered was withheld, and only the
    unanchored case is transient. Each case gets its own remedy; none but that one says re-run, and a
    run with none of them keeps the standard advice (which replaced 0.27.1's guessed online sentence)."""
    def hint(**withheld: list[str]) -> str:
        outcome = EnrichOutcome(ran=True, offline=False, unresolved=["rs1", "rs2", "rs3", "rs4"], **withheld)
        return unresolved_hint(outcome, Settings())

    plain = hint()
    assert "variants.csv" in plain and "withheld" not in plain

    unanchored = hint(unanchored_rsids=["rs1"])
    assert "rs1" in unanchored and "Re-publish once" in unanchored

    # C10/M14: the source has the rsID; the genotype does not fit. Never "re-run", and a strand flip
    # upstream established gets its own remedy.
    flipped = hint(allele_mismatches=["rs1"], strand_flipped=["rs1"])
    assert "other strand" in flipped and "re-publish" not in flipped.lower()
    mismatch = hint(allele_mismatches=["rs2"])
    assert "rs2" in mismatch and "other strand" not in mismatch and "re-publish" not in mismatch.lower()

    for state, key in (
        ("placement_withheld", "rs2"),
        ("non_nucleotide_rsids", "rs3"),
        ("reference_rejected_loci", "rs4 10:100"),
    ):
        permanent = hint(**{state: [key]})
        assert key in permanent, state
        assert "re-publish" not in permanent.lower(), f"{state} is an answer, not an outage"


def test_the_hint_explains_a_skipped_enrichment_differently() -> None:
    outcome = EnrichOutcome(ran=False, skipped_reason="enrichment disabled")
    assert "enrichment disabled" in unresolved_hint(outcome, Settings())


# ── The concurrency gate ──────────────────────────────────────────────────────


def test_the_gate_rejects_rather_than_queues() -> None:
    """Queueing behind a multi-minute paced run converts a fast 503 into a slow timeout."""
    gate = EnrichmentGate(1)
    assert gate.try_acquire() is True
    assert gate.try_acquire() is False
    assert gate.active == 1
    gate.release()
    assert gate.active == 0
    assert gate.try_acquire() is True


def test_the_gate_floors_at_one() -> None:
    """A misconfigured 0 must not disable enrichment silently."""
    assert EnrichmentGate(0).try_acquire() is True


# ── declared_use: the third axis ──────────────────────────────────────────────


def test_declared_use_is_validated_at_config_time() -> None:
    """A typo'd deployment value must fail at boot, not silently read as `unstated` and quietly skip
    every PGx source for the life of the deployment."""
    import pytest as _pytest

    assert Settings(declared_use="non_commercial").declared_use == "non_commercial"
    with _pytest.raises(ValueError, match="declared_use must be one of"):
        Settings(declared_use="noncommercial")  # the hyphenless CLI spelling, which is not the vocab


def test_which_pgx_sources_forbid_a_sale() -> None:
    """The premise the gating rests on. If an upstream ever relicensed, `unstated` would start
    fetching it and this test is where we would find out. It did for CPIC's own curation (upstream
    RM721): docs/CLIENT.md and docs/API-REFERENCE.md name which legs need a declaration."""
    from just_dna_enricher.licensing import (
        CLINPGX_TERMS,
        CPIC_DEFINITION_TERMS,
        CPIC_TERMS,
        PHARMVAR_TERMS,
        check_declared_use,
    )

    for terms in (CPIC_DEFINITION_TERMS, PHARMVAR_TERMS, CLINPGX_TERMS):
        assert terms.commercial_use is False
        assert check_declared_use(terms, "unstated") is not None  # skipped, with a reason
        assert check_declared_use(terms, "non_commercial") is None  # proceed
    assert CPIC_TERMS.commercial_use is True
    assert check_declared_use(CPIC_TERMS, "unstated") is None and check_declared_use(CPIC_TERMS, "commercial") is None


def test_a_missing_snapshot_is_not_an_unavailability(tmp_path: Path) -> None:
    """The corrected contract. A snapshot is what makes *offline* resolution possible; an online run
    reaches live Ensembl without one. Raising here would refuse the configuration that works."""
    # Every cache the resolver ladder can find, not only the three a strict publish needs: the PGx
    # snapshots were left unset here, so `available_references` resolved them through platformdirs
    # and the assertion quietly described whether the developer had run `warm-caches --pgx`.
    empty = tmp_path / "empty"
    settings = Settings(
        ensembl_cache=empty,
        clinvar_cache=empty,
        constraint_cache=empty,
        cpic_cache=empty,
        pharmvar_cache=empty,
        clinpgx_cache=empty,
        acmg_snapshot_dir=empty,
    )
    assert all(v is None for v in available_references(settings).values())
    assert enricher_available()  # ...and the tier itself is present, which is what a 503 would mean


# ── The shared client bundle ──────────────────────────────────────────────────


def test_the_shared_bundle_actually_holds_clients() -> None:
    """The whole point of sharing is the pacing state, and an empty bundle shares none of it.

    `LookupClients()` builds nothing: its "lazily built" is `lookup.py` doing `clients.x or X()` and
    closing what it made, not the dataclass filling itself. So the bundle this service handed to
    every pass was six `None`s — each pass built its own client with a fresh `PacingGate`, N
    concurrent runs egressed at N× the intended rate against limits enforced by IP that gnomAD sells
    no key to raise, and `close_lookup_clients` closed nothing. The gate defaulting to 1 is what
    makes one shared bundle *safe*; it is not what makes it exist.
    """
    from just_dna_enricher.lookup import CLIENT_FIELDS

    from just_dna_registry.services.enrich import close_lookup_clients, shared_lookup_clients

    close_lookup_clients()  # this is process-global; start from a known state
    try:
        bundle = shared_lookup_clients()
        assert bundle is shared_lookup_clients(), "one bundle per process, or the pacing is per call"
        # Every field upstream lists, read off `CLIENT_FIELDS` rather than named here: the hand-kept
        # list this test had named six of eight. Floor: an emptied import must not pass as "all filled".
        assert len(CLIENT_FIELDS) >= 8, CLIENT_FIELDS
        members = {name: getattr(bundle, name) for name in CLIENT_FIELDS}
        assert all(client is not None for client in members.values()), members
        # Every paced client carries the state worth sharing. Ensembl deliberately has no gate: it
        # is the last link after cache and snapshot, so its volume stays low.
        assert all(
            getattr(client, "gate", None) is not None
            for name, client in members.items()
            if name not in UNPACED_MEMBERS
        ), members
    finally:
        close_lookup_clients()


@pytest.mark.parametrize(
    ("over", "held"),
    [
        ({}, False),
        # RM418 (enricher 0.8.3): `check_rsids`' client paces on the process's NCBI gate, so no lock.
        ({"enrich_verify_rsids": True}, False),
        ({"enrich_verify_datasets": True}, True),
        ({"enrich_verify_rsids": True, "enrich_verify_datasets": True}, True),
        ({"enrich_verify_rsids": True, "enrich_offline": True}, False),
    ],
)
def test_a_publish_with_an_unshared_paced_pass_enriches_one_at_a_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, over: dict[str, bool], held: bool
) -> None:
    """`enrich()` builds the dataset probes' clients per run, so concurrent publishes (`upgrade --jobs`)
    would each pace on their own. Online with that pass on, the publish's `enrich()` runs under one
    process lock; otherwise it does not wait, and the lock is released however the call ends. The dbSNP
    check no longer takes it: see the test below for why that is safe."""
    import just_dna_enricher.enrich as upstream

    from just_dna_registry.services import enrich as enrich_service

    seen: list[bool] = []

    def capture(_spec_dir: Path, **_kwargs: object) -> None:
        seen.append(enrich_service._UNSHARED_EGRESS.locked())
        raise _Captured

    monkeypatch.setattr(upstream, "enrich", capture)
    monkeypatch.setattr(enrich_service, "shared_lookup_clients", lambda: _NoClients())
    spec = tmp_path / "spec"
    spec.mkdir()
    with pytest.raises(_Captured):
        enrich_service.enrich_spec(spec, Settings(**{"enrich_offline": False, **over}))
    assert seen == [held]
    assert not enrich_service._UNSHARED_EGRESS.locked()


def test_the_rsid_checks_own_eutils_client_paces_on_the_shared_bundles_gate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Why `verify_rsids` runs outside `_UNSHARED_EGRESS` (enricher 0.8.3, RM418).

    `check_rsids` builds an `EutilsClient` of its own with no gate, as it did before; what changed is that
    such a client takes the process's one gate for (eutils, interval). The bundle every publish shares
    builds its `EutilsClient` without a gate too, so both must be handed the *same* gate object: if this
    fails (a floor below 0.8.3, or the bundle starting to hand its client a gate of its own), concurrent
    sweeps ask NCBI at N times its rate and the lock has to come back."""
    from just_dna_enricher.eutils import EutilsClient

    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services.enrich import close_lookup_clients

    monkeypatch.delenv("NCBI_API_KEY", raising=False)
    close_lookup_clients()
    try:
        bundle = enrich_service.shared_lookup_clients(Settings(enrich_offline=False))
        own = EutilsClient()
        try:
            assert bundle.eutils is not None
            assert own.gate is bundle.eutils.gate
            # And it is the eutils gate, not some other service's at the same spacing.
            assert own.gate.interval == own.settings.min_request_interval
        finally:
            own.close()
    finally:
        close_lookup_clients()


class _NoClients:
    """A bundle whose every member is `None`, so the stand-in `enrich()` is reached with no egress."""

    def __getattr__(self, _name: str) -> None:
        return None


#: Bundle members with no `PacingGate`, each for a reason. `ensembl` is the last link after cache and
#: snapshot, so its volume stays low. `snapshots` (enricher 0.9, RM430) reads lane files from Hugging Face
#: when this box lacks a lane: not a rate-limited API, and it takes no gate.
UNPACED_MEMBERS = frozenset({"ensembl", "snapshots"})
#: Members `enrich_http_timeout_seconds` cannot reach. `RemoteSnapshots` takes no timeout argument: its
#: Hub and proxy clients use upstream's `HF_API_TIMEOUT` / `PROXY_TIMEOUT` constants.
FIXED_TIMEOUT_MEMBERS = frozenset({"snapshots"})


def _client_timeout(client: object) -> float | None:
    """The per-request timeout a client hands httpx: its own `timeout`, or its settings' one."""
    own = getattr(client, "timeout", None)
    return own if own is not None else getattr(getattr(client, "settings", None), "timeout", None)


@pytest.mark.parametrize("timeout", [None, 7.5])
def test_the_timeout_setting_reaches_every_client_in_the_bundle(timeout: float | None) -> None:
    """`enrich_http_timeout_seconds` sets every member's timeout; unset leaves upstream's own values.

    Read per field off upstream's `CLIENT_FIELDS`, so a client added upstream that the setting does not
    reach fails here rather than keeping a 30 s timeout nobody chose.
    """
    from just_dna_enricher.lookup import CLIENT_FIELDS

    from just_dna_registry.services.enrich import close_lookup_clients, shared_lookup_clients

    close_lookup_clients()
    try:
        bundle = shared_lookup_clients(Settings(enrich_http_timeout_seconds=timeout))
        assert len(CLIENT_FIELDS) >= 8, CLIENT_FIELDS
        assert set(CLIENT_FIELDS) >= FIXED_TIMEOUT_MEMBERS, "an exemption for a member upstream dropped"
        reached = [name for name in CLIENT_FIELDS if name not in FIXED_TIMEOUT_MEMBERS]
        seen = {name: _client_timeout(getattr(bundle, name)) for name in reached}
        assert all(value is not None for value in seen.values()), seen
        if timeout is not None:
            assert seen == dict.fromkeys(reached, timeout)
        else:
            # Each member's class constructed with no arguments is upstream's own default.
            upstream = {name: _client_timeout(type(getattr(bundle, name))()) for name in reached}
            assert seen == upstream
    finally:
        close_lookup_clients()


# ── Which snapshots gate what ─────────────────────────────────────────────────


def test_the_boot_gate_covers_only_what_a_publish_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`enrich_require_cache` may only refuse to start over a snapshot this service actually reads.

    `constraint` sat in `RESOLUTION_REFERENCES` while no registry pass consulted it — the
    gene-metrics pass writes an authored sidecar and nothing here runs it — so an operator who asked
    for the strict boot gate got `sys.exit(1)` over a file that would never have been opened, and
    `/check` blamed it for coordinates it had nothing to do with. Keep it out of the set that gates,
    and keep it in the set `warm-caches` reports.
    """
    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.startup import validate_enrichment_caches

    provisioned = tmp_path / "snapshot"
    resolution_only = dict.fromkeys(REFERENCE_NAMES)
    resolution_only["ensembl"] = resolution_only["clinvar"] = provisioned
    monkeypatch.setattr(enrich_service, "available_references", lambda _s: resolution_only)

    # Ensembl and ClinVar are there; constraint and the three PGx caches are not. On the old
    # grouping this raised `SystemExit(1)` and the server never came up.
    validate_enrichment_caches(
        Settings(enrich_enabled=True, enrich_offline=True, enrich_require_cache=True)
    )

    assert "constraint" not in RESOLUTION_REFERENCES
    assert "constraint" in REFERENCE_NAMES  # still reportable, still pullable
    assert "constraint" in pullable_lanes()


def test_every_lane_the_enricher_knows_is_reported_by_warm_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The provisioning report names every lane, not the ones somebody remembered to list.

    **The failure this pins is silence, which is why it is asserted against upstream's registry
    rather than against a list here.** `warm-caches` hand-kept six lanes. Format 0.7 ships more than that and keeps adding
    (RM176), and the eight it had never heard of included `acmg` — whose setting this service
    already had and whose pass already read it, so an operator saw a green provisioning run and
    still had the ACMG check falling back to a live page serving last year's list. A test naming the
    a number here would go stale the same way; this one fails the day upstream adds another.

    The tag beside each lane is asserted too. `[nothing here]` is a real answer (AlphaGenome belongs
    to authoring commands this server does not run), and it is what keeps a complete list from
    reading as a list of things this deployment owes. Through 0.28.3 it was `[not read here]`, and
    said it of lanes every enrichment and the draft route open (`lane_readers`).
    """
    from typer.testing import CliRunner

    from just_dna_registry import cli
    from just_dna_registry.services.enrich import cache_lanes, provisionable_lanes

    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(tmp_path / "empty"))
    cli.get_settings.cache_clear()
    result = CliRunner().invoke(cli.app, ["warm-caches", "--no-reference"])
    cli.get_settings.cache_clear()

    for name in provisionable_lanes():
        assert name in result.output, f"{name} is a lane and warm-caches never mentions it"
    assert set(provisionable_lanes()) == set(cache_lanes())
    # Since 0.30 the keyed lookup answers every lane, so AlphaGenome's tag is that, never "nothing here".
    assert "alphagenome_avi [check: agreement; proxy: lookup]" in result.output
    assert "pubmind [publish; proxy: derived, hints, drafts, lookup]" in result.output, result.output


def test_every_lane_a_pass_here_reads_is_configurable_and_resolvable() -> None:
    """`REFERENCE_NAMES` is a claim that something on this box opens the lane. Both halves are checked.

    A name here that upstream does not carry is a lane we would resolve with a `KeyError` at boot;
    a name here with no entry in `configured_caches` is a lane an operator cannot point anywhere —
    which is what `acmg` was, resolved by nothing and reported by nothing while `_acmg_check` read
    its setting directly.
    """
    from just_dna_registry.services.enrich import (
        REFERENCE_NAMES,
        available_references,
        cache_lanes,
        configured_caches,
    )

    settings = Settings(enrich_enabled=True)
    assert set(REFERENCE_NAMES) <= set(cache_lanes())
    assert set(REFERENCE_NAMES) <= set(configured_caches(settings))
    assert set(available_references(settings)) == set(REFERENCE_NAMES)


def test_a_lane_no_pass_here_reads_can_still_be_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A report has a different job from a gate, and reading presence out of the gate's map broke it.

    `available_references` is keyed by `REFERENCE_NAMES` — the lanes something on this box opens —
    and is right to be: that map feeds the boot gate and the `/check` notes, and a lane named there
    that nothing reads is how `constraint` came to trigger boot warnings about a file no pass would
    open. But `warm-caches` lists every lane, and reading presence out of that map answered `None`
    for the seven it does not cover: a provisioned `civic` could never render as present, and under
    `--all` it rendered as **missing** and was queued for a download of bytes already on disk. Same
    class of defect as the hand-kept list that command was rewritten to end, arriving through the map
    instead of the list.

    Asserted with a real snapshot shape on disk (`data/*.parquet` is what the resolvers glob for) and
    on both maps at once, because the point is the asymmetry: the narrow one must stay narrow.
    """
    from just_dna_registry.services.enrich import (
        REFERENCE_NAMES,
        available_references,
        lane_presence,
        provisionable_lanes,
    )

    base = tmp_path / "cache"
    (base / "civic" / "data").mkdir(parents=True)
    (base / "civic" / "data" / "civic.parquet").write_bytes(b"")
    monkeypatch.setenv("JUST_DNA_PIPELINES_CACHE_DIR", str(base))

    settings = Settings(enrich_enabled=True)
    wide = lane_presence(settings)
    assert set(wide) == set(provisionable_lanes())
    assert "civic" not in REFERENCE_NAMES, "the premise: no pass here opens this lane"
    assert wide["civic"] == base / "civic"
    assert "civic" not in available_references(settings)


def test_the_configured_path_reaches_the_lane_variable_the_enricher_provisions_by() -> None:
    """`export_lane_locations` is what makes a pull land where the running server looks.

    `prepare_lane` resolves with no argument on purpose — the route is a property of the lane — so it
    follows `$JUST_DNA_<LANE>_CACHE` and then the shared base, and a deployment that configured only
    `REGISTRY_CLINVAR_CACHE` would have its snapshot downloaded somewhere the server never opens:
    a green pull followed by a boot warning about the same lane. The variable comes off `lane.env_var`
    (S89/RM184) rather than being spelled here, which is the whole reason it cannot drift.

    Never overwriting is asserted beside it: an operator who exported a lane variable by hand
    outranks one who wrote a path into the registry's settings, exactly as for the credentials.
    """
    import os

    from just_dna_registry.services.enrich import cache_lanes, export_lane_locations

    clinvar = cache_lanes()["clinvar"]
    before = os.environ.get(clinvar.env_var)
    try:
        os.environ.pop(clinvar.env_var, None)
        exported = export_lane_locations(Settings(clinvar_cache=Path("/srv/snapshots/clinvar")))
        assert exported[clinvar.env_var] == "/srv/snapshots/clinvar"
        assert os.environ[clinvar.env_var] == "/srv/snapshots/clinvar"

        os.environ[clinvar.env_var] = "/operator/wins"
        again = export_lane_locations(Settings(clinvar_cache=Path("/srv/snapshots/clinvar")))
        assert clinvar.env_var not in again
        assert os.environ[clinvar.env_var] == "/operator/wins"
    finally:
        os.environ.pop(clinvar.env_var, None)
        if before is not None:
            os.environ[clinvar.env_var] = before


# ── An upstream that could not be reached ──────────────────────────────────────


def test_a_clingen_fetch_failure_is_unreachable_and_a_bad_local_table_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`ClinGenError` covers two opposite histories, and the cause chain is what separates them.

    `fetch_curation_list` raises `from` the transport error; an unparseable local `gene_metrics.csv`
    is raised on its own. Only the first means ClinGen was asked and did not answer, so only the first
    may claim `unreachable` — the alternative was matching the sentence, and a warning text is a
    surface upstream is free to reword.
    """
    import httpx
    import just_dna_enricher.clingen as clingen

    from just_dna_registry.models.api import PgxCheck
    from just_dna_registry.services.enrich import _pgx_leg_clingen

    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "module_spec.yaml").write_text(
        'schema_version: "1.0"\nmodule:\n  name: m\n  version: 1\ngenome_build: GRCh38\n',
        encoding="utf-8",
    )

    monkeypatch.setattr(
        clingen.httpx, "get", lambda *_a, **_k: (_ for _ in ()).throw(httpx.ConnectError("refused"))
    )
    fetched = PgxCheck()
    _pgx_leg_clingen(spec, fetched, set(), offline=False, declared_use="non_commercial")
    assert fetched.unreachable == ["clingen"]
    assert any("Unchecked, not no-curation-found" in w for w in fetched.warnings)

    def local_table_is_bad(*_a, **_k):
        raise clingen.ClinGenError("existing gene_metrics.csv is invalid: row 2 has no gene")

    monkeypatch.setattr(clingen, "enrich_dosage_sensitivity", local_table_is_bad)
    authored = PgxCheck()
    _pgx_leg_clingen(spec, authored, set(), offline=False, declared_use="non_commercial")
    assert authored.unreachable == []  # nothing was asked, and nothing upstream is at fault
    assert any("gene_metrics.csv is invalid" in w for w in authored.warnings)


def test_a_quote_that_is_its_own_articles_title_survives_the_adapter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adapter must carry `titles_as_quotes` across, or the pass reports a clean grounding.

    Enricher 0.6.6 / RM118, and the reason it is a floor rather than a nicety: a title is in its own
    fulltext, so `quotes_found` counts it — correctly — and the module's three quote counters agree
    with each other while nothing has been evidenced. Upstream's own measurement was 3,668 such
    quotes across four published modules.

    Driven through the real `LiteratureResult` dataclass rather than a stub shaped like one, so a
    field renamed upstream fails here instead of passing against our own idea of the contract.
    """
    import just_dna_enricher.literature as literature

    from just_dna_registry.services.enrich import _literature_check

    spec = tmp_path / "spec"
    spec.mkdir()

    def all_quotes_are_titles(*_a, **_k):
        return literature.LiteratureResult(
            rows=[], cited=["31427789"], quotes_authored=1, quotes_found=1, quotes_checked=1,
            quotes_unchecked=0, titles_as_quotes=["31427789"],
        )

    monkeypatch.setattr(literature, "enrich_literature", all_quotes_are_titles)
    check = _literature_check(spec, Settings(), offline=False, clients=None)

    assert check.titles_as_quotes == ["31427789"]
    # The point of the field: every counter beside it reads as a clean, complete grounding.
    assert (check.quotes_authored, check.quotes_found, check.quotes_unchecked) == (1, 1, 0)
    # And it is a finding about the evidence, never a degradation of the check itself.
    assert check.unreachable == [] and check.warnings == []


#: `LiteratureResult` fields `/check` does not carry, each with why. Anything else upstream adds fails the test below.
_LITERATURE_NOT_CARRIED = {
    "rows", "mode",  # the sidecar itself, and a mode `/check` never varies
    "missing", "doi_missing",  # carried as `missing_pmids` and `missing_dois`
    "cited", "sources", "fulltext_requested", "fulltext_checked", "abstract_checked",  # what was asked, not what was found
    "existence_checked", "unresolved_citations", "doi_verdicts_stale", "doi_never_checked",  # verification.json's own
    "pmcid_conflicts", "noncommercial_quoted", "crossref_unanswered",  # upstream says each in a warning
    "identifiers_authored", "identifiers_compared", "identifiers_conflicting", "identifiers_unmatched",
    "identifiers_foreign",
}


def test_the_literature_counts_keep_their_denominators(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """V8 (0.40): `found 1 of 4 authored` could not tell a miss from a quote nobody read."""
    import just_dna_enricher.literature as literature
    from just_dna_format.literature import LiteratureRow

    from just_dna_registry.models.api import LiteratureCheck
    from just_dna_registry.services.enrich import _literature_check

    upstream = {f.name for f in dataclasses.fields(literature.LiteratureResult) if not f.name.startswith("_")}
    assert upstream - set(LiteratureCheck.model_fields) == _LITERATURE_NOT_CARRIED

    result = literature.LiteratureResult(
        rows=[], quotes_authored=4, quotes_found=1, quotes_checked=2, quotes_unchecked=2, quotes_unexamined=1,
        quotes_without_pmid=1, citations_without_pmid=2,
        doi_citations=[literature.DoiCitation("10.1/x", exists=False, crossref_asked=True)],
        fulltext_misses=[LiteratureRow(pmid="31427789")],
    )
    # Built by upstream's own report, so the shape served is the one it really hands back (0.44, RM496).
    result._supplement_reports["31427789"] = literature._SupplementReport(remaining=1)
    result._supplement_reports["31427789"]._skip("table_s1.xlsx", "size cap")
    result._supplement_reports["1"] = literature._SupplementReport(remaining=1)  # read whole: not in the list
    asked: dict = {}
    monkeypatch.setattr(literature, "enrich_literature", lambda *_a, **k: asked.update(k) or result)
    check = _literature_check(
        tmp_path, Settings(literature_supplement_max_bytes=7), offline=False, clients=None
    )
    assert asked["supplement_max_bytes"] == 7 < literature.DEFAULT_SUPPLEMENT_MAX_BYTES
    assert check.unread_supplements == {"31427789": {"size cap": ["table_s1.xlsx"]}}
    assert (check.quotes_found, check.quotes_checked, check.quotes_unexamined) == (1, 2, 1)
    assert (check.quotes_without_pmid, check.citations_without_pmid) == (1, 2)
    assert check.fulltext_misses == ["31427789"]
    assert [(c.doi, c.exists, c.asked) for c in check.doi_citations] == [("10.1/x", False, True)]


@pytest.mark.parametrize("stale", [False, True], ids=["current", "a row pinned to older quotes"])
def test_a_quote_looked_for_everywhere_and_absent_names_its_article(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stale: bool
) -> None:
    """0.46: `/check` answered `0 of 1 checked quotes found` and named nothing. Counted by upstream's own tally."""
    import just_dna_enricher.literature as literature
    from just_dna_format.literature import LiteratureRow
    from just_dna_format.spec import StudyRow

    from just_dna_registry.services.enrich import _literature_check

    def row(pmid: str, **cells: object) -> LiteratureRow:
        return LiteratureRow(pmid=pmid, **{"quotes_authored": 1, "quotes_found": 0, "supplementary_files": True, **cells})

    rows = [
        row("27928499", quote_source="supplement"),  # body and every file searched: absent
        row("30356428", quote_source="supplement", quotes_found=1),
        row("29416850", quote_source="fulltext"),  # a file went unsearched: still open
    ]
    if stale:
        rows.append(row("31427789", quote_source="supplement", quotes_authored=2))
    cited = {r.pmid: [StudyRow(rsid="rs1800562", pmid=r.pmid, provenance_quote="a sentence")] for r in rows}
    result = literature.LiteratureResult(rows=rows, cited=list(cited), quotes_authored=len(rows))
    literature._tally_quotes(result, cited)
    result.doi_citations = [
        literature.DoiCitation("10.1/absent", quotes_authored=1, quotes_found=0, quote_source="supplement"),
        literature.DoiCitation("10.1/open", quotes_authored=1, quotes_found=0, quote_source="fulltext"),
    ]
    monkeypatch.setattr(literature, "enrich_literature", lambda *_a, **_k: result)
    check = _literature_check(tmp_path, Settings(), offline=False, clients=None)

    assert (check.quotes_found, check.quotes_checked) == (1, 2)
    assert check.fulltext_misses == ["29416850"]
    # Naming 31427789 would blame a quote nobody has looked for, so nothing is named and the check says why.
    assert check.quotes_not_found == ([] if stale else ["27928499"]) + ["10.1/absent"]
    assert [("cannot be named" in w) for w in check.warnings] == ([True] if stale else [])


def test_every_pass_that_can_degrade_can_say_it_reached_nothing() -> None:
    """Enumerated from `EnrichmentReport`, not from a list in this file.

    The pass adapters keep growing (five today, from two in 0.11), and each new one arrives with the
    same trap: an empty finding list from a run that reached nothing renders identically to a clean
    one. So the guard walks the report's own fields — a sixth pass added without the field fails here
    rather than shipping a clean-looking verdict nobody established.
    """
    checks = _degradable_checks()

    assert set(checks) == {
        "frequencies", "literature", "identifiers", "acmg", "pgx",
        "repeat_bands", "drug_labels", "variant_impact", "litvar",
    }
    for name, model in checks.items():
        assert "unreachable" in model.model_fields, f"{name} cannot say it reached nothing"
        assert "warnings" in model.model_fields, f"{name} cannot say why"


def test_the_cli_renders_every_pass_that_can_say_it_reached_nothing() -> None:
    """The field existing is half a fix; the renderer is where it becomes visible.

    `registry-client check` walks a named tuple of passes, and three of the five (`frequencies`,
    `literature`, `acmg`) print no summary line of their own — so for them that loop is the *only*
    place an outage reaches the screen, and a pass missing from it renders an outage as `✓ would
    publish`. The model-side guard above cannot catch that: a sixth pass can carry a perfectly good
    `unreachable` list that nothing prints.

    Enumerated from `EnrichmentReport` by the same walk, so the two halves cannot drift apart.
    """
    from just_dna_registry.client_cli import _UNREACHABLE_PASSES

    assert set(_UNREACHABLE_PASSES) == set(_degradable_checks())


def _degradable_checks() -> dict[str, type]:
    """The `Optional[XCheck]` pass fields of `EnrichmentReport`, by field name.

    Discovered rather than listed, which is what makes both guards above cover a pass nobody
    remembered to add them for.
    """
    import typing

    from pydantic import BaseModel

    from just_dna_registry.models.api import EnrichmentReport

    checks: dict[str, type] = {}
    for name, info in EnrichmentReport.model_fields.items():
        args = typing.get_args(info.annotation)
        if type(None) not in args:  # `Optional[XCheck]` — an *optional pass*, not a finding list
            continue
        for arg in args:
            if isinstance(arg, type) and issubclass(arg, BaseModel) and arg.__name__.endswith("Check"):
                checks[name] = arg
    return checks


def test_no_adapter_catches_an_unavailability_subclass_with_its_parent_first() -> None:
    """Order matters here in a way that fails *silently*, so it is checked structurally.

    Enricher 0.6.2 (RM101, our S37) made "the source could not be reached" a **subclass** of each
    pass's own error type — `FrequencyUnavailable(FrequencyEnrichmentError)` and five siblings. That
    is what keeps `except <Pass>Error` catching everything it used to, and it is also the trap: a
    parent arm written above the subclass arm swallows the outage and reports it as a structural note
    with no `unreachable`. Nothing raises, nothing 500s, and the check comes back looking clean.

    So this walks the AST of every handler in `services/enrich.py` rather than driving a request per
    pass: an adapter added later, for a pass that grows an unavailability subclass later, is covered
    without anybody remembering to add a case. The behavioural half is in `test_preflight_api.py`,
    which drives the real passes through real client failures.

    **A parent and its subclass in one `except (A, B)` tuple is not a finding.** That form is redundant
    rather than dead — every instance is still caught, and the arm still runs — so flagging it would
    make this guard cry wolf on working code, which is how a guard gets deleted. Upstream adopted this
    walk for their own tree (S38) and made the same carve-out; `_shadowed_handlers` is shared by the
    self-test below so the two cannot drift.
    """
    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services import passes as passes_service

    # And the caching proxy's pass adapters (0.30), which catch the same upstream families.
    for module in (enrich_service, passes_service):
        source = Path(module.__file__).read_text(encoding="utf-8")
        assert _shadowed_handlers(source) == [], module.__name__


def test_the_shadowed_handler_walk_can_actually_fail() -> None:
    """A zero from the guard above is worth nothing unless the walk is able to report a one.

    Three shapes, and the middle one is the only defect. The third is the trap in the *guard* rather
    than in the code it checks: `except (Parent, Child)` catches everything it means to, so calling it
    a finding would make the guard wrong about working code.
    """
    parent_first = """
try:
    enrich_frequencies(spec)
except FrequencyEnrichmentError:
    pass
except FrequencyUnavailable:
    pass
"""
    subclass_first = """
try:
    enrich_frequencies(spec)
except FrequencyUnavailable:
    pass
except FrequencyEnrichmentError:
    pass
"""
    one_tuple = """
try:
    enrich_frequencies(spec)
except (FrequencyEnrichmentError, FrequencyUnavailable):
    pass
"""
    imports = "from just_dna_enricher.frequencies import FrequencyEnrichmentError, FrequencyUnavailable\n"

    assert len(_shadowed_handlers(imports + parent_first)) == 1
    assert _shadowed_handlers(imports + subclass_first) == []
    assert _shadowed_handlers(imports + one_tuple) == []


def _shadowed_handlers(source: str) -> list[str]:
    """`except` clauses in `source` that an earlier clause in the same `try` already catches.

    Resolves bare names only, against the `just_dna_enricher` modules `source` itself imports — so a
    new pass's module is covered without editing a list, and a dotted `except httpx.HTTPError` is
    skipped rather than half-resolved. Same limitation upstream's copy documents.
    """
    import ast
    import importlib

    tree = ast.parse(source)
    modules = [
        importlib.import_module(node.module)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module
        and node.module.startswith("just_dna_enricher.")
    ]
    assert modules, "no enricher imports found — the walk would vacuously pass"

    def resolve(node: ast.expr) -> list[type]:
        names = node.elts if isinstance(node, ast.Tuple) else [node]
        found = []
        for n in names:
            if not isinstance(n, ast.Name):
                continue
            for module in modules:
                cls = getattr(module, n.id, None)
                if isinstance(cls, type) and issubclass(cls, BaseException):
                    found.append(cls)
                    break
        return found

    offenders = []
    for block in ast.walk(tree):
        if not isinstance(block, ast.Try):
            continue
        seen: list[type] = []
        for handler in block.handlers:
            if handler.type is None:
                continue
            # Per clause, not per name: a parent and its child inside one tuple are redundant rather
            # than dead, so only what an *earlier arm* shadows counts.
            caught = resolve(handler.type)
            for cls in caught:
                shadowing = [e for e in seen if issubclass(cls, e)]
                if shadowing:
                    offenders.append(
                        f"line {handler.lineno}: `except {cls.__name__}` is unreachable — "
                        f"{shadowing[0].__name__} in an earlier arm already catches its subclasses"
                    )
            seen.extend(caught)
    return offenders


def test_acmg_snapshot_fetch_writes_only_a_real_snapshot(tmp_path: Path) -> None:
    """`_fetch_acmg_snapshot` parses before it writes, so a bad URL leaves no partial lane.

    This lane is the one a server has no other route to: upstream's only build path reads ACMG's
    supplementary workbook through `openpyxl`, a `[dev]` extra there and a dependency of no extra
    here, so `prepare_caches` can only ever report it unbuildable. Fetching the *built* list is the
    route — two files the pass reads with the standard library.

    A 404 or an HTML error page arriving with a 200 must not land on disk, because a directory
    holding something that is not a readable snapshot is the `partial` state `prepare_lane` refuses
    to act on — so a bad fetch would turn a missing lane into one an operator has to clear by hand.
    """
    settings = Settings(acmg_snapshot_url="https://example.invalid/acmg")

    # A payload that is served successfully but is not a snapshot.
    def _html(url: str, **_: object) -> httpx.Response:
        return httpx.Response(200, text="<html>not a snapshot</html>", request=httpx.Request("GET", url))

    dest = tmp_path / "acmg"
    with mock.patch.object(httpx, "get", _html), pytest.raises((ValueError, json.JSONDecodeError)):
        cli._fetch_acmg_snapshot(settings, dest)
    assert not dest.exists() or not list(dest.iterdir()), "a non-snapshot was written to disk"

    # The real shape round-trips, and the detail line names the version the pass will read.
    release = {"sf_version": "3.3", "gene_count": 84, "doi": "10.1016/j.gim.2025.101454"}
    csv_body = "gene,gene_id,disease\nABCD1,,X-linked adrenoleukodystrophy\n"

    def _good(url: str, **_: object) -> httpx.Response:
        body = json.dumps(release) if url.endswith("release.json") else csv_body
        return httpx.Response(200, text=body, request=httpx.Request("GET", url))

    with mock.patch.object(httpx, "get", _good):
        detail = cli._fetch_acmg_snapshot(settings, dest)

    assert "3.3" in detail and "84" in detail, detail
    assert (dest / "acmg_sf.csv").read_text() == csv_body
    assert json.loads((dest / "release.json").read_text())["sf_version"] == "3.3"


@pytest.mark.skipif(not enricher_available(), reason="the network tier is not installed")
def test_gate_forecast_does_not_invent_a_refusal_for_a_lane_that_permits_sale() -> None:
    """`gated` means "has recorded terms", not "forbids sale", and the two must not be conflated.

    `alphagenome_avi` records terms *and* has `commercial_use=True`, so `check_declared_use` returns
    None for it on every declaration — no declaration is needed. A first cut of the forecast assumed
    gated implied no-sale and told an operator the lane "forbids sale and no use is declared", which
    predicts a skip that will not happen and sends someone to argue with a licence they already
    satisfy.

    The four CC-BY-SA lanes are the opposite case and must still forecast a skip under `unstated` and
    a refusal under `commercial`, because that is what the fetch will actually do.
    """
    from just_dna_registry.cli import _gate_forecast

    lanes = cache_lanes()
    permits_sale = [n for n, o in lanes.items() if o.terms is not None and o.terms.commercial_use is True]
    forbids_sale = [n for n, o in lanes.items() if o.terms is not None and o.terms.commercial_use is False]

    # Floors: an emptied lane registry or a terms refactor would make both loops vacuous.
    assert permits_sale, "no lane with commercial_use=True — the case this test exists for is gone"
    assert len(forbids_sale) >= 3, f"only {len(forbids_sale)} no-sale lanes, expected the PGx family"

    for name in permits_sale:
        for declared in ("unstated", "non_commercial", "commercial"):
            line = _gate_forecast(lanes[name], declared)
            assert "WILL BE SKIPPED" not in line, f"{name}/{declared}: invented a skip — {line}"
            assert "WILL BE REFUSED" not in line, f"{name}/{declared}: invented a refusal — {line}"
            assert "forbids sale" not in line, f"{name}/{declared}: claimed a no-sale term — {line}"

    for name in forbids_sale:
        assert "WILL BE SKIPPED" in _gate_forecast(lanes[name], "unstated")
        assert "WILL BE REFUSED" in _gate_forecast(lanes[name], "commercial")
        settled = _gate_forecast(lanes[name], "non_commercial")
        assert "WILL BE" not in settled, f"{name}: a declared use should proceed — {settled}"


@pytest.mark.parametrize(
    ("module", "retired", "outage"),
    [
        ("just_dna_enricher.clingen", "ClinGenRetired", "ClinGenUnavailable"),
        ("just_dna_enricher.gnomad", "GnomadRetired", "GnomadError"),
    ],
)
def test_a_retired_source_is_never_counted_as_an_outage(module: str, retired: str, outage: str) -> None:
    """M10/M13 (format 0.8, RM361): a `*Retired` error is a subclass of the could-not-ask type each
    adapter catches, so the arm sees it; `_could_not_ask` must still put it in `retired`, with the
    upgrade remedy, and a plain outage of the same family in `unreachable`."""
    import importlib

    from just_dna_registry.services.enrich import _could_not_ask

    types = importlib.import_module(module)
    gone = getattr(types, retired)("410 Gone")
    assert isinstance(gone, getattr(types, outage)), "the adapter's arm would not catch it"
    assert _could_not_ask("src", gone)[:2] == ([], ["src"])
    assert "upgrading the enricher" in _could_not_ask("src", gone)[2]
    assert _could_not_ask("src", getattr(types, outage)("503"))[:2] == (["src"], [])


def test_each_check_gets_its_own_pgs_client_on_one_shared_gate() -> None:
    """The PGS leg (0.28): the pace is the process's, the client is the check's. One gate, so concurrent
    checks wait on one spacing; one client per check, because upstream calls its score cache per-run
    state and a shared one would answer one request from another's lookups."""
    from just_dna_registry.services import enrich as enrich_service

    first, second = enrich_service.pgs_catalog_client(), enrich_service.pgs_catalog_client()
    try:
        assert first is not second
        assert enrich_service._pgs_gate is not None
        assert first._gate is second._gate is enrich_service._pgs_gate
    finally:
        first.close()
        second.close()


_REAL_FASTA = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache") / "grch38_reference" / "GCF_000001405.40_GRCh38.p14_genomic.fna"


def _bound_fasta(target: Path) -> None:
    """A tiny FASTA, indexed and read by upstream's code, its record then marked all-bound: the state a real
    NCBI file reaches (that one takes minutes; the real-file test below covers it where it is provisioned)."""
    from just_dna_registry.services import reference as ref

    target.parent.mkdir(parents=True)
    target.write_bytes(b">NC_012920.1 test\nGATCACAGGTCTATCACCCTATTAACCACTCACG\n")
    ref.index_reference(target)
    contigs = ref.bind_reference(target)
    record = json.loads(ref._binding(target).read_text())
    record["contigs"] = dict.fromkeys(contigs, "bound")
    ref._binding(target).write_text(json.dumps(record))


@pytest.mark.parametrize("path", ["publish", "dry_run"])
def test_both_call_sites_read_the_one_local_reference_once_every_contig_binds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Short of `bound`, `sequences` is `None` (upstream's remote default, never a file upstream would
    withhold contigs of); bound, it is the process's one proxy over the file, on both paths."""
    from just_dna_registry.services import enrich as enrich_service

    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    target = tmp_path / "ref" / "x.fna"
    settings = Settings(reference_fasta=target, enrich_offline=True)
    (tmp_path / "before").mkdir()
    seen = _enrich_kwargs(tmp_path / "before", monkeypatch, path, settings)
    assert "sequences" in seen and seen["sequences"] is None

    _bound_fasta(target)
    (tmp_path / "after").mkdir()
    seen = _enrich_kwargs(tmp_path / "after", monkeypatch, path, settings)
    proxy = seen["sequences"]
    assert proxy is not None and proxy.uri == f"fasta+file://{target}"
    assert proxy is enrich_service.shared_sequences(settings), "one proxy per process: it memoizes reads"
    assert proxy.offline, "an online one falls back to the public service for a contig the file lacks (RM504)"


def test_the_assertions_pass_reads_the_same_local_reference(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """0.39 (enricher 0.12, RM523, the correspondence seat's E2): `enrich_clinical_assertions` takes `sequences=`,
    and without it `/derived?passes=assertions` offline asked ClinVar about no right-shifted indel where this box's
    `enrich()` did. It gets the process's one proxy once every contig binds, and `None` before, as `enrich()` does."""
    import just_dna_enricher.assertions as upstream

    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services import passes

    assert "sequences" in inspect.signature(upstream.enrich_clinical_assertions).parameters  # the anchor
    seen: list[dict[str, object]] = []

    def capture(spec_dir: Path, **kwargs: object) -> object:
        seen.append(kwargs)
        raise upstream.ClinicalAssertionError("stop here")

    monkeypatch.setattr(upstream, "enrich_clinical_assertions", capture)
    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    target = tmp_path / "ref" / "x.fna"
    settings = Settings(reference_fasta=target)
    passes._assertions(tmp_path, settings, offline=True)
    _bound_fasta(target)
    passes._assertions(tmp_path, settings, offline=True)
    assert seen[0]["sequences"] is None
    assert seen[1]["sequences"] is not None and seen[1]["sequences"] is enrich_service.shared_sequences(settings)


def test_the_shared_resolver_anchors_indels_on_the_same_local_reference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Our S166: the shared `EnsemblResolver` read one-sided indel anchors remotely whatever `enrich()` was
    handed. Built with the shared proxy, it reads them from the same file."""
    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services.enrich import close_lookup_clients, shared_lookup_clients

    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    target = tmp_path / "ref" / "x.fna"
    _bound_fasta(target)
    settings = Settings(reference_fasta=target)
    close_lookup_clients()
    try:
        bundle = shared_lookup_clients(settings)
        assert bundle.ensembl.sequences is enrich_service.shared_sequences(settings)
    finally:
        close_lookup_clients()


def test_a_reference_that_binds_later_reaches_the_shared_resolver_on_the_same_pace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V49: built before the FASTA was provisioned, the bundle's resolver read anchors remotely for the life of the
    process. It is replaced, not amended (a resolver memoizes its reader), and keeps the gate that paces it."""
    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services.enrich import close_lookup_clients, shared_lookup_clients

    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    target = tmp_path / "ref" / "x.fna"
    settings = Settings(reference_fasta=target)
    close_lookup_clients()
    try:
        before = shared_lookup_clients(settings).ensembl
        assert before.sequences is None
        _bound_fasta(target)
        after = shared_lookup_clients(settings).ensembl
        assert after.sequences is enrich_service.shared_sequences(settings) is not None
        assert after.gate is before.gate and after.settings is before.settings
        assert shared_lookup_clients(settings).ensembl is after, "replaced once, not per call"
    finally:
        close_lookup_clients()


def test_the_whole_bundle_reaches_an_online_enrichment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """V31: `enrich()`'s dbSNP witness asks NCBI through `clients.eutils`, the one client it has no parameter for."""
    import just_dna_enricher.enrich as upstream

    from just_dna_registry.services import enrich as enrich_service
    from just_dna_registry.services.publish import PublishError

    seen: list[dict] = []

    def record(spec_dir, **kwargs):
        seen.append(kwargs)
        raise upstream.EnrichmentError("stop here")

    monkeypatch.setattr(upstream, "enrich", record)
    try:
        for offline in (False, True):
            with pytest.raises(PublishError, match="enrich_failed"):
                enrich_service.enrich_spec(tmp_path, Settings(enrich_offline=offline))
        bundle = enrich_service.shared_lookup_clients()
        assert seen[0]["clients"] is bundle and bundle.eutils is not None
        assert seen[1]["clients"] is None, "an offline run is handed nothing to egress with"
    finally:
        enrich_service.close_lookup_clients()


def _reference_bound(path: Path) -> bool:
    from just_dna_registry.services import reference as ref

    return path.is_file() and ref.reference_state(Settings(reference_fasta=path)).state == "bound"


@pytest.mark.skipif(not _reference_bound(_REAL_FASTA), reason="needs this machine's bound NCBI GRCh38 FASTA")
def test_an_offline_reference_check_reads_the_local_fasta_with_the_network_shut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The point of the release, end to end on the real file: with every non-loopback socket refused, an
    offline enrichment still compares the authored reference allele, and says the bases came from the FASTA.
    Through enricher 0.9 offline meant no sequence at all (`no sequence access this run`)."""
    import socket

    from test_preflight_api import _VARIANTS, _YAML

    from just_dna_registry.services import enrich as enrich_service

    def refuse(self: socket.socket, address: object) -> None:
        raise AssertionError(f"network connection to {address!r}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(enrich_service, "_shared_sequences", None)
    spec = tmp_path / "spec"
    spec.mkdir()
    # The namespace is registry-stamped, and the publish path strips it before enrichment; this calls the
    # enrichment directly, so the authored spec is written without it.
    (spec / "module_spec.yaml").write_text(_YAML.replace("  namespace: not-yours\n", ""))
    (spec / "variants.csv").write_text(_VARIANTS)
    settings = Settings(reference_fasta=_REAL_FASTA, enrich_offline=True, enrich_verify_ref=True)

    enrich_service.enrich_spec(spec, settings)

    records = json.loads((spec / "verification.json").read_text())
    records = records.get("records", records) if isinstance(records, dict) else records
    [check] = [r for r in records if r.get("check") == "reference_allele"]
    assert check.get("skipped") in (None, ""), check
    assert check.get("source") == "fasta" and check.get("subjects", 0) >= 1, check


def test_an_rsid_warning_reaches_the_report_with_its_code() -> None:
    """0.39 (D6, format 0.12 RM546/RM547): each of upstream's `rsid_warnings` becomes one entry carrying the
    sentence and its code; a status with no warning adds nothing. Built from upstream's real types."""
    from just_dna_enricher.identifiers import RsidStatus
    from just_dna_format.findings import CodedWarning

    from just_dna_registry.services.enrich import rsid_warning_entries

    warned = RsidStatus("rs1", "withdrawn", warning=CodedWarning("rsid_retracted_but_placed", "rs1 is placed"))
    entries = rsid_warning_entries([warned, RsidStatus("rs2", "live")])
    assert entries[0].live_asked is None
    # V12 (0.40): the history lane answering while dbSNP is out reads apart from a live answer.
    outage = dataclasses.replace(warned, live_asked=False)
    assert rsid_warning_entries([outage])[0].live_asked is False
    assert [(e.rsid, e.state, e.code, e.warning) for e in entries] == [
        ("rs1", "withdrawn", "rsid_retracted_but_placed", "rs1 is placed")
    ]



def test_offline_unreachable_rsids_send_the_operator_to_the_lane_never_the_publisher_to_rerun() -> None:
    """Integration ledger V1. Offline nothing is asked of live Ensembl, so upstream's `unreachable_rsids` there
    are rsIDs this box's snapshots could not place (an unreadable Ensembl lane, or ClinVar alone, RM508). The
    hint and the note name the lane repair and say a re-run answers the same; the online case keeps re-run."""
    offline = EnrichOutcome(ran=True, offline=True, unresolved=["rs6567160"], unreachable_rsids=["rs6567160"])
    hint = unresolved_hint(offline, Settings())
    assert "rs6567160" in hint and "warm-caches" in hint and "drop-caches" in hint
    assert "Re-publish before changing anything" not in hint and "transient" not in hint
    note = _render_notes(_findings(unreachable_rsids=["rs6567160"]), offline=True)
    assert len(note) == 1 and "warm-caches" in note[0] and "live Ensembl" in note[0]
    assert "could not be asked of live Ensembl" not in note[0], "the online sentence must not reach an offline run"
    online = EnrichOutcome(ran=True, offline=False, unresolved=["rs6567160"], unreachable_rsids=["rs6567160"])
    assert "Re-publish" in unresolved_hint(online, Settings())


def test_both_enrich_calls_say_the_declared_use(tmp_path, monkeypatch) -> None:
    """0.39.2 (integration ledger V18): `enrich()` writes it on a bound score's licence row, and its default,
    `unstated`, refuses an academic score at the compile. The publish passes the deployment's, `/check` the request's."""
    from just_dna_enricher import enrich as upstream

    from just_dna_registry.services import enrich as service
    from just_dna_registry.services.publish import PublishError

    seen: list[str] = []

    def stop(*_a, **kw):
        seen.append(kw["declared_use"])
        raise upstream.EnrichmentError("stopped by the test")

    monkeypatch.setattr(upstream, "enrich", stop)
    settings = Settings(db_path=tmp_path / "r.db", declared_use="non_commercial")
    with pytest.raises(PublishError):
        service.enrich_spec(tmp_path, settings)
    with pytest.raises(PublishError):
        service._run_enrichment_passes(
            settings=settings, spec_dir=tmp_path, offline=True, caches=service.configured_caches(settings),
            frequencies=False, literature=False, identifiers=False, acmg=False, declared_use="commercial",
        )
    assert seen == ["non_commercial", "commercial"]


def test_a_source_a_builder_cannot_read_is_refused_before_any_lane_runs(tmp_path: Path, capsys) -> None:
    """Upstream says which builders read a release folder (`source_is_folder`, RM705). Every other one reads a file, and
    a folder or a mistyped path handed to it failed only once the lanes before it had downloaded."""
    lanes = cache_lanes()
    folder_lanes = {name for name, lane in lanes.items() if lane.source_is_folder}
    assert {"gwas_catalog", "gtex_eqtl"} <= folder_lanes and "acmg" not in folder_lanes
    held = tmp_path / "workbook.xlsx"
    held.write_bytes(b"x")

    pairs = [f"acmg={held}", f"gwas_catalog={tmp_path}", f"gtex_eqtl={held}"]
    assert cli._lane_pairs(pairs, "--source", lanes) == {"acmg": held, "gwas_catalog": tmp_path, "gtex_eqtl": held}
    for wrong, word in ((f"acmg={tmp_path}", "a readable file"), (f"gwas_catalog={tmp_path / 'no'}", "folder or file")):
        with pytest.raises(typer.Exit) as refused:
            cli._lane_pairs([wrong], "--source", lanes)
        assert refused.value.exit_code == 2 and word in capsys.readouterr().out
    assert cli._lane_pairs(["mane=1.4"], "--pin", lanes) == {"mane": "1.4"}, "a pin is a release, never a path"
