"""0.3 contract upgrade: back-populate the additive 0.3 axes (direction/stat_significance/clin_sig)
from the legacy `state`/booleans and re-publish as a new PATCH. The `revalidate` audit surfaces such
versions as `upgradable` (they still validate — the columns are additive); `upgrade_version`
performs the migrate + re-publish, never mutating the predecessor."""

import csv
import io
import subprocess
from pathlib import Path

import pytest
import yaml
from conftest import _make_manifest
from fastapi.testclient import TestClient
from format_checkout import FORMAT_CHECKOUT
from just_dna_compiler.compiler import _FACT_TABLES, _INPUT_FILES, TABLE_KINDS
from just_dna_format.concordance import ClinSigAuthorityCallRow, ClinSigConcordanceRow
from just_dna_format.expression import ExpressionEffectRow
from just_dna_format.identity import parse_version
from just_dna_format.manifest import ModuleManifest
from just_dna_format.overrides import OverrideRow
from just_dna_format.spec import StudyRow, VariantRow
from pydantic import BaseModel

from just_dna_registry.config import Settings
from just_dna_registry.services.publish import publish_version
from just_dna_registry.services.rebuild import (
    REBUILD_CANNOT_SAY,
    REBUILD_NO,
    REBUILD_YES,
    declared_movement,
    measure_output_drift,
    rebuild_verdict,
)
from just_dna_registry.services.revalidate import revalidate_version
from just_dna_registry.services.upgrade import (
    _ROW_MODELS,
    GAP_CONTRACT,
    GAP_NONE,
    GAP_PATCH,
    GAP_UNKNOWN,
    UpgradeHeld,
    _describe_variants_rewrite,
    contract_gap,
    is_latest_version,
    offending_columns,
    offending_yaml_keys,
    plan_variants_upgrade,
    prepare_version_upgrade,
    stating_human,
    trim_unknown_columns,
    trim_unknown_yaml_keys,
    upgrade_version,
)
from just_dna_registry.specfiles import SPEC_YAML
from just_dna_registry.storage.base import version_key
from just_dna_registry.version import installed_compiler

_YAML = """\
schema_version: "1.0"
module:
  name: coronary
  title: Coronary
  description: d
  report_title: R
genome_build: GRCh38
"""
# Legacy spec: only `state`, no 0.3 columns.
_VARIANTS = (
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
    "rs1801133,1,11796321,G,A,A/G,0.4,protective,het,MTHFR,folate\n"
)
_STUDIES = (
    "rsid,pmid,population,p_value,conclusion,study_design\n"
    "rs4244285,29165669,T,0.05,E,U\nrs1801133,29165669,T,0.05,E,U\n"
)


def _publish(client: TestClient, key: str, version: str = "1.0.0") -> ModuleManifest:
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": version},
        files=[
            ("files", ("module_spec.yaml", _YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _STUDIES.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {key}"},
    )
    assert resp.status_code == 201, resp.text
    return ModuleManifest.model_validate(resp.json())


# ── Pure planner ─────────────────────────────────────────────────────────────────


def test_plan_backfills_from_state_and_is_idempotent() -> None:
    plan = plan_variants_upgrade(_VARIANTS)
    assert (plan.total_rows, plan.upgradable_rows) == (2, 2)

    rows = list(csv.DictReader(io.StringIO(plan.migrated_variants_csv)))
    by_rsid = {r["rsid"]: r for r in rows}
    # risk → direction risk, unknown significance; protective → protective.
    assert by_rsid["rs4244285"]["direction"] == "risk"
    assert by_rsid["rs4244285"]["stat_significance"] == "unknown"
    assert by_rsid["rs1801133"]["direction"] == "protective"
    # Original columns are untouched.
    assert by_rsid["rs4244285"]["gene"] == "CYP2C19"

    # Idempotent: re-planning the migrated CSV finds nothing left to do.
    assert plan_variants_upgrade(plan.migrated_variants_csv).upgradable_rows == 0


def test_plan_leaves_already_0_3_rows_alone() -> None:
    already = (
        "rsid,genotype,weight,state,conclusion,direction,stat_significance\n"
        "rs1,A/G,0.4,protective,ok,protective,significant\n"
    )
    plan = plan_variants_upgrade(already)
    assert plan.upgradable_rows == 0
    assert plan.migrated_variants_csv == already, "one moved byte drops the author's closure"


# ── End-to-end through storage + republish ───────────────────────────────────────


def test_revalidate_reports_upgradable(client: TestClient, api_key: str, app) -> None:
    manifest = _publish(client, api_key)
    status, messages = revalidate_version(app.state.storage, "just-dna-seq", "coronary", "1.0.0", manifest)
    assert status == "upgradable", messages
    assert messages and "0.3 columns" in messages[0]


def test_upgrade_publishes_next_patch_and_leaves_predecessor(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    manifest = _publish(client, api_key)
    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert result is not None
    new_version, new_manifest = result
    assert new_version == "1.0.1"

    # The successor's stored spec carries the back-populated 0.3 columns.
    migrated = app.state.storage.read_file(
        version_key("just-dna-seq", "coronary", "1.0.1"), "variants.csv"
    ).decode()
    by_rsid = {r["rsid"]: r for r in csv.DictReader(io.StringIO(migrated))}
    assert by_rsid["rs4244285"]["direction"] == "risk"

    # Predecessor is untouched (immutable) and now itself validates clean of drift.
    old = app.state.storage.read_file(
        version_key("just-dna-seq", "coronary", "1.0.0"), "variants.csv"
    ).decode()
    assert old == _VARIANTS

    # And re-publishing the successor would be a no-op: it no longer drifts.
    status, _ = revalidate_version(
        app.state.storage, "just-dna-seq", "coronary", "1.0.1", new_manifest
    )
    assert status == "ok"


def test_upgrade_is_noop_when_no_drift(client: TestClient, api_key: str, app, settings: Settings) -> None:
    manifest = _publish(client, api_key)
    # First upgrade produces 1.0.1; a second upgrade of 1.0.1 has nothing to do.
    first = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert first is not None
    _, upgraded_manifest = first
    second = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=upgraded_manifest,
    )
    assert second is None


def test_superseded_predecessor_is_not_re_upgraded(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    # The immutability bug: once 1.0.0 has been upgraded to 1.0.1, re-running upgrade on the still
    # drifted 1.0.0 must NOT mint 1.0.2 (and 1.0.3, …) forever — the successor masks it.
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    new_version, _ = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert new_version == "1.0.1"
    assert is_latest_version(repo, "just-dna-seq", "coronary", "1.0.1")
    assert not is_latest_version(repo, "just-dna-seq", "coronary", "1.0.0")

    # 1.0.0 still *drifts* on its own bytes (immutable) …
    assert plan_variants_upgrade(_VARIANTS).needed
    # … but upgrading it is now a no-op — no 1.0.2 is created.
    again = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert again is None
    assert not repo.version_exists("just-dna-seq", "coronary", "1.0.2")


# ── Schema recompile (--force / recompile) ────────────────────────────────────────

def test_recompile_republishes_on_contract_version(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """`recompile=True` re-emits a module with no 0.3 drift as the next PATCH (a schema migration);
    the default is a no-op, because a same-contract version is not a gap.

    Sameness is asserted on `content_signature`, **not** on `artifact.digest`, and the distinction is
    the one `CLAUDE.md` draws: the digest names bytes and the signature names data. This spec authors no
    `sources.csv`, so the enricher writes one per compile with `fetched_at` stamped at second
    resolution, and `sources.parquet` is in `ARTIFACT_PARQUETS` — so two compiles of identical inputs
    produce different digests whenever they straddle a second. A digest assertion here was a coin flip
    on how long the compile took, which is the same defect 0.16.1 removed one file over."""
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    _, upgraded = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )  # 1.0.1 is now on-contract (no drift)

    # Default: nothing to do.
    assert upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=upgraded,
    ) is None
    # recompile=True re-publishes anyway.
    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=upgraded,
        recompile=True,
    )
    assert result is not None
    new_version, new_manifest = result
    assert new_version == "1.0.2"
    assert new_manifest.compilation.compile_success
    # Non-lossy: identical spec recompiled under the same contract is the same *data*.
    assert new_manifest.content_signature == upgraded.content_signature
    assert new_manifest.content_signature is not None  # or the line above passes on two Nones
    # Whose the check records are survives both upgrades (0.42): this registry published every version, so none of
    # them is *cannot say* and at least one is its own.
    checks = client.get("/api/v1/modules/just-dna-seq/coronary").json()["verification"]["checks"]
    assert None not in {c["written_here"] for c in checks} and True in {c["written_here"] for c in checks}, checks


# ── Column trim (--trim, lossy) ───────────────────────────────────────────────────

# A legacy spec whose lax schema let an unknown column through (`legacy_note`) — 0.4 forbids it.
_VARIANTS_EXTRA_COL = (
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category,legacy_note\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19,keep-for-now\n"
)


def test_offending_and_trim_helpers() -> None:
    assert offending_columns(_VARIANTS_EXTRA_COL, VariantRow) == ["legacy_note"]
    trimmed, dropped = trim_unknown_columns(_VARIANTS_EXTRA_COL, VariantRow)
    assert dropped == ["legacy_note"]
    assert "legacy_note" not in trimmed and "CYP2C19" in trimmed
    assert offending_columns(trimmed, VariantRow) == []
    # A clean CSV is a byte-preserving no-op.
    assert trim_unknown_columns(_VARIANTS, VariantRow) == (_VARIANTS, [])
    assert offending_columns(_STUDIES, StudyRow) == []


def _make_stored_spec_legacy(app, api_key, client) -> ModuleManifest:
    """Publish a clean module, then overwrite its stored `variants.csv` with one carrying a column
    the current contract rejects — simulating a version published under an older, lax schema."""
    manifest = _publish(client, api_key)
    app.state.storage.store_module(
        version_key("just-dna-seq", "coronary", "1.0.0"),
        {"variants.csv": _VARIANTS_EXTRA_COL.encode()},
    )
    return manifest


def test_row_model_roster_covers_every_table_upstream_reads() -> None:
    """C4: the trim/block roster is upstream's, not a list kept here. Every CSV the compiler hashes as
    an input, and every derived sidecar it reads, has a row model in `_ROW_MODELS`, and where upstream
    binds a model to the table it is that model."""
    upstream = {*(n for n in _INPUT_FILES if n != SPEC_YAML), *(c for c, _, _ in _FACT_TABLES)}
    # Denominator floor: an emptied or moved upstream registry must not read as "all covered".
    assert len(upstream) >= 15
    assert upstream <= set(_ROW_MODELS)
    bound = (*TABLE_KINDS, *_FACT_TABLES)
    assert len(bound) >= 15
    assert {c: m for c, _, m in bound} == {c: _ROW_MODELS[c] for c, _, _ in bound}


# The four tables the hand-kept roster missed on 0.7, each read by an `extra="forbid"` model.
@pytest.mark.parametrize(
    ("fname", "model"),
    [
        ("overrides.csv", OverrideRow),
        ("expression_effects.csv", ExpressionEffectRow),
        ("clin_sig_concordance.csv", ClinSigConcordanceRow),
        ("clin_sig_authority_calls.csv", ClinSigAuthorityCallRow),
    ],
)
def test_offending_column_in_a_table_the_old_roster_missed_is_blocked(
    client: TestClient, api_key: str, app, fname: str, model: type[BaseModel]
) -> None:
    manifest = _publish(client, api_key)
    header = ",".join([*model.model_fields, "legacy_note"]) + "\n"
    app.state.storage.store_module(
        version_key("just-dna-seq", "coronary", "1.0.0"), {fname: header.encode()}
    )
    prep = prepare_version_upgrade(
        app.state.storage, "just-dna-seq", "coronary", "1.0.0", manifest, trim=False
    )
    assert prep is not None
    assert prep.blocked == {fname: ["legacy_note"]}


def test_offending_column_blocks_upgrade_without_trim(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    manifest = _make_stored_spec_legacy(app, api_key, client)
    storage = app.state.storage
    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.0", manifest, trim=False)
    assert prep.blocked == {"variants.csv": ["legacy_note"]}
    assert not prep.would_act(recompile=True)  # blocked wins even over recompile
    # And the upgrade itself is a no-op (blocked), never crashing on the unknown column.
    assert upgrade_version(
        repo=app.state.repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    ) is None


def test_trim_drops_column_and_republishes(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    manifest = _make_stored_spec_legacy(app, api_key, client)
    repo, storage = app.state.repo, app.state.storage
    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.0", manifest, trim=True)
    assert prep.dropped == {"variants.csv": ["legacy_note"]}
    assert prep.would_act(recompile=False)

    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
        trim=True, prepared=prep,
    )
    assert result is not None
    new_version, _ = result
    assert new_version == "1.0.1"
    # The offending column is gone from the successor's stored spec (lossy trim applied) …
    migrated = storage.read_file(
        version_key("just-dna-seq", "coronary", "1.0.1"), "variants.csv"
    ).decode()
    header = migrated.splitlines()[0]
    assert "legacy_note" not in header
    # … and the 0.3 back-population still ran on the trimmed spec.
    assert "direction" in header
    # Predecessor's stored (legacy) bytes are untouched.
    assert "legacy_note" in storage.read_file(
        version_key("just-dna-seq", "coronary", "1.0.0"), "variants.csv"
    ).decode()


# ── YAML-key trim (module_spec.yaml) ──────────────────────────────────────────────

# A legacy module_spec.yaml with a top-level unknown key and a typo'd `defaults` key. `module.version`
# is registry-owned (stripped non-lossily at publish), so it must NOT count as an offender here.
_YAML_LEGACY = """\
schema_version: "1.0"
legacy_top: whatever
module:
  name: coronary
  version: 2
  title: Coronary
  description: d
  report_title: R
defaults:
  curator: ai-module-creator
  currator: typo
genome_build: GRCh38
"""


def test_offending_yaml_keys_excludes_registry_owned() -> None:
    offenders = set(offending_yaml_keys(_YAML_LEGACY))
    assert offenders == {"legacy_top", "defaults.currator"}
    assert "module.version" not in offenders  # registry-owned, handled by the always-on strip
    trimmed, dropped = trim_unknown_yaml_keys(_YAML_LEGACY)
    assert set(dropped) == {"legacy_top", "defaults.currator"}
    assert offending_yaml_keys(trimmed) == []
    # The registry-owned key and the real keys are preserved by the trim.
    reparsed = yaml.safe_load(trimmed)
    assert reparsed["module"]["version"] == 2 and reparsed["defaults"]["curator"] == "ai-module-creator"


def test_trim_drops_yaml_keys_and_republishes(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    # Overwrite the stored module_spec.yaml with a legacy one carrying offending keys.
    storage.store_module(
        version_key("just-dna-seq", "coronary", "1.0.0"), {"module_spec.yaml": _YAML_LEGACY.encode()}
    )
    blocked = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.0", manifest, trim=False)
    assert blocked.blocked == {"module_spec.yaml": ["legacy_top", "defaults.currator"]}

    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
        trim=True,
    )
    assert result is not None
    new_ver, _ = result
    stored_yaml = storage.read_file(
        version_key("just-dna-seq", "coronary", new_ver), "module_spec.yaml"
    ).decode()
    assert "legacy_top" not in stored_yaml and "currator" not in stored_yaml
    # The authored `module.version` SURVIVES, quoted. Format 0.5 made it a real advisory field, so
    # the publish path normalizes it (`2` → `"2"`) instead of dropping it the way 0.10 did — the
    # registry stamps `Identity.version` regardless, so keeping the author's marker costs nothing.
    # It is not a trim offender either: the trim only removes keys no model accepts.
    assert yaml.safe_load(stored_yaml)["module"]["version"] == "2"


# ── The documented 0.5.4 → 0.6 catalog procedure ──────────────────────────────


_V054_CORPUS = FORMAT_CHECKOUT


def _v054_specs(tmp_path: Path) -> list[Path]:
    """The real `v0.5.4` reference example specs, from the tag rather than the working tree.

    The tag matters: `main` and the checkout both carry 0.6-era specs (rewritten onto `licensing.csv`,
    new fact tables), so a corpus taken from the tree cannot answer "what does a 0.5-era catalog do".
    Skips rather than fails where the sibling repo is not present — this is the one test here that
    reaches outside its own tree.
    """
    if not (_V054_CORPUS / ".git").is_dir():
        pytest.skip("sibling just-dna-format checkout not available")
    out = tmp_path / "v054"
    out.mkdir()
    extract = subprocess.run(
        ["git", "archive", "v0.5.4", "reference_examples"],
        cwd=_V054_CORPUS, capture_output=True,
    )
    if extract.returncode != 0:
        pytest.skip("v0.5.4 tag not present in the sibling checkout")
    subprocess.run(["tar", "-x", "-C", str(out)], input=extract.stdout, check=True)
    specs = sorted(d for d in (out / "reference_examples").iterdir() if d.is_dir())
    assert len(specs) == 11, f"expected the 11-spec 0.5.4 corpus, got {len(specs)}"
    return specs


def _declared_name(spec_dir: Path) -> str:
    """The module's own name. Three of the eleven live in a directory named for their subject
    instead (`grch37_build` declares `hfe_grch37`), and publish enforces the match."""
    return yaml.safe_load((spec_dir / "module_spec.yaml").read_text())["module"]["name"]


def test_the_0_5_4_corpus_needs_force_for_the_digest_rebaseline(
    tmp_path: Path, settings: Settings, app
) -> None:
    """UPGRADE.md § 0.17 step 2 promises a catalog-wide digest re-baseline. Plain `upgrade` cannot
    deliver one, and this is the test that found it.

    `upgrade` acts only where there is *back-population* to do, so a module already on-contract is a
    deliberate no-op — which is exactly the population a schema-only re-baseline exists for. The step
    read `--apply` alone until this was driven over the real corpus: five of the eleven were skipped
    and kept their 0.5 parquet shape. Asserted as a partition rather than as counts, so the numbers
    can move with the corpus while the property cannot.
    """
    repo, storage = app.state.repo, app.state.storage
    repo.add_namespace("just-dna-seq", repo.create_account("ops"))

    skipped_without_force, acted_without_force, held = [], [], []
    for spec_dir in _v054_specs(tmp_path):
        name = _declared_name(spec_dir)
        files = {f.name: f.read_bytes() for f in spec_dir.iterdir() if f.is_file()}
        manifest = publish_version(
            repo=repo, storage=storage, settings=settings, namespace="just-dna-seq", name=name,
            version="1.0.0", changelog="0.5.4-era", owner="just-dna-seq", files=files,
        )
        # Since 0.28 (M12) a 0.5.4 `resolution.csv` is a pre-0.8 table and is re-derived; one carrying
        # an indel needs the network, which a test does not have. Held, counted apart, and the claim
        # below is made over the rest.
        try:
            plain = upgrade_version(
                repo=repo, storage=storage, settings=settings, namespace="just-dna-seq", name=name,
                version="1.0.0", manifest=manifest,
            )
        except UpgradeHeld:
            held.append(name)
            continue
        (acted_without_force if plain is not None else skipped_without_force).append(name)

        if plain is None:
            # The step-2 claim: with `--force` it re-emits anyway, and the digest moves.
            forced = upgrade_version(
                repo=repo, storage=storage, settings=settings, namespace="just-dna-seq", name=name,
                version="1.0.0", manifest=manifest, recompile=True,
            )
            assert forced is not None, f"{name}: --force must re-emit an on-contract module"
            _, remade = forced
            # Same authored data, so the content identity holds; only the compiled bytes move.
            assert remade.content_signature == manifest.content_signature
            assert remade.compilation.compile_success

    # The finding: plain `upgrade` is not a catalog-wide re-baseline, because some modules are skipped.
    assert skipped_without_force, (
        "no module was a no-op — either the corpus changed or `upgrade` now re-emits unconditionally; "
        "if the latter, UPGRADE.md § 0.17 step 2 can drop --force"
    )
    assert acted_without_force, "no module had back-population — the 0.3 half of step 2 is untested"
    assert len(held) < len(skipped_without_force) + len(acted_without_force), "the corpus was mostly held"


def test_back_population_moves_the_content_signature(
    tmp_path: Path, settings: Settings, app
) -> None:
    """§ 0's "content_signature does not move" is about the *contract*, not about `upgrade`.

    0.6 moves no signature. The 0.3 back-population `upgrade` applies on the way past does, because it
    rewrites authored cells — and a rewritten cell is new content by definition. Worth pinning
    separately from the step above: the two claims sit four lines apart in the document and read as one.
    """
    repo, storage = app.state.repo, app.state.storage
    repo.add_namespace("just-dna-seq", repo.create_account("ops"))

    moved = []
    for spec_dir in _v054_specs(tmp_path):
        name = _declared_name(spec_dir)
        files = {f.name: f.read_bytes() for f in spec_dir.iterdir() if f.is_file()}
        manifest = publish_version(
            repo=repo, storage=storage, settings=settings, namespace="just-dna-seq", name=name,
            version="1.0.0", changelog="0.5.4-era", owner="just-dna-seq", files=files,
        )
        status, _ = revalidate_version(
            storage, "just-dna-seq", name, "1.0.0", manifest, settings=settings,
        )
        try:
            out = upgrade_version(
                repo=repo, storage=storage, settings=settings, namespace="just-dna-seq", name=name,
                version="1.0.0", manifest=manifest,
            )
        except UpgradeHeld:
            continue  # an indel module's re-derivation needs the network since 0.28 (M12)
        if out is None:
            assert status != "upgradable", f"{name}: revalidate said upgradable and upgrade did nothing"
            continue
        _, upgraded = out
        # Exactly the modules `revalidate` flags are the ones whose authored data is rewritten, and a
        # rewrite of authored data must move the content identity.
        assert status == "upgradable", f"{name}: upgrade acted on a version revalidate called {status}"
        assert upgraded.content_signature != manifest.content_signature, (
            f"{name}: back-population rewrote authored cells without moving content_signature"
        )
        moved.append(name)

    assert moved, "no module was back-populated — this assertion would be vacuous"


# ── The prospective test-data guard, and a re-publish it cannot be about ─────────

_TEST_YAML = _YAML.replace("name: coronary", "name: test_coronary")


def _publish_test_named(
    repo, storage, settings: Settings, version: str = "1.0.0"
) -> ModuleManifest:
    """A `test_`prefixed module on a **production** instance, deliberately accepted (0.14).

    This is a state production is allowed to be in: `allow_test_data=true` is a documented override,
    it warns rather than refuses, and `purge-test-data` is the thing that removes it later.
    """
    return publish_version(
        repo=repo,
        storage=storage,
        settings=settings,
        namespace="just-dna-seq",
        name="test_coronary",
        version=version,
        changelog="seed",
        owner="just-dna-seq",
        files={
            "module_spec.yaml": _TEST_YAML.encode(),
            "variants.csv": _VARIANTS.encode(),
            "studies.csv": _STUDIES.encode(),
        },
        allow_test_data=True,
    )


def test_upgrade_re_publishes_test_prefixed_data_it_did_not_admit(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """`upgrade` must not re-ask a question that was already answered when the data was admitted.

    The test-data guard is **prospective** (`CLAUDE.md`): it exists so a mistyped namespace cannot
    spend a version number and a global `content_hash` that only a purge frees. An `upgrade` re-publish
    spends neither on a new identifier — the module is already in the catalog under that exact name,
    admitted either by an `allow_test_data=true` override or by a deployment whose mode says this is
    the data it is for. Refusing there prevents nothing and makes the 0.17 catalog-wide re-baseline
    impossible to finish on any instance holding such a module.

    Driven on a **prod**-mode instance on purpose, because that is the case a mode flag cannot fix:
    the data is legitimately there and the operator has no way to pass the override through `upgrade`.
    """
    repo, storage = app.state.repo, app.state.storage
    assert settings.is_test_instance is False
    manifest = _publish_test_named(repo, storage, settings)

    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="test_coronary", version="1.0.0",
        manifest=manifest, recompile=True,
    )

    assert result is not None, "the upgrade was a no-op, so this test proves nothing"
    new_version, new_manifest = result
    assert new_version == "1.0.1"
    assert new_manifest.identity.name == "test_coronary"
    # The predecessor is untouched, exactly as for any other upgrade.
    assert repo.get_manifest_json("just-dna-seq", "test_coronary", "1.0.0") is not None


# ── The contract gap, detected rather than asserted by a flag ─────────────────────


def _manifest_compiled_under(manifest: ModuleManifest, compiler: str | None) -> ModuleManifest:
    """The same manifest as if an older (or unidentifiable) compiler had produced it.

    A copy rather than a mutation, and the stamp is written in the compiler's own spelling — a name
    and a version — because parsing that spelling is exactly what is under test.
    """
    clone = manifest.model_copy(deep=True)
    clone.compilation.compiler_version = compiler
    return clone


def test_the_gap_is_measured_against_the_installed_compiler(
    client: TestClient, api_key: str
) -> None:
    """A version compiled under an older *contract* is found without anybody passing `--force`.

    This is the defect that made `--force` the documented normal path at the 0.6 cut: the predecessor
    of this function asked "is `content_signature` absent", true only of a pre-0.5 manifest, so every
    0.5-era version answered *no gap* and a catalog-wide re-baseline skipped 5 of 11 reference modules
    while reporting success. The rule is now a comparison, so it cannot go stale at the next cut.

    All four scales are driven, and the two that must **not** act are the point as much as the one that
    must: a compiler patch moves no schema, and an unidentifiable stamp is not evidence of anything.
    """
    manifest = _publish(client, api_key)
    current = installed_compiler()
    assert current is not None, "the server tier is installed in this suite"

    fresh = contract_gap(manifest)
    assert (fresh.scale, fresh.witness) == (GAP_NONE, "compiler_version")
    assert fresh.acts_by_default is False

    older_contract = contract_gap(
        _manifest_compiled_under(manifest, "just-dna-compiler 0.5.4")
    )
    assert older_contract.scale == GAP_CONTRACT
    assert older_contract.acts_by_default is True
    assert older_contract.compiled_under == "0.5.4" and older_contract.current == current
    assert "0.5.4" in older_contract.describe()

    # **Derived from the installed compiler, never written down**, which is the same rule the code
    # under test follows. This line read `0.6.0` until the 0.7 adoption, where it became a *contract*
    # gap and failed — a test dating a stamp by a landmark, one file away from the class whose whole
    # docstring is about not doing that. Any patch of the current minor other than the current one is
    # a patch gap, so the fixture is computed from `current` and stays true across every future cut.
    installed = parse_version(current)
    patch_stamp = f"{installed.major}.{installed.minor}.{installed.patch + 1}"
    patch_only = contract_gap(
        _manifest_compiled_under(manifest, f"just-dna-compiler {patch_stamp}")
    )
    assert patch_only.scale == GAP_PATCH
    assert patch_only.acts_by_default is False, "a patch moves no schema; --force is for that"

    for stamp in ("just-dna-compiler unknown", "some-other-compiler 3", None):
        unknown = contract_gap(_manifest_compiled_under(manifest, stamp))
        assert unknown.scale == GAP_UNKNOWN, stamp
        assert unknown.acts_by_default is False, stamp
        assert "cannot be identified" in unknown.describe()


def test_a_pre_0_5_manifest_is_still_dated_without_a_parseable_stamp(
    client: TestClient, api_key: str
) -> None:
    """The old witness is kept as a fallback, because it reaches where the stamp does not.

    The compiler began writing `content_signature` in 0.5, so its absence dates a manifest with no
    parsing at all. `witness` says which comparison decided — the field exists so "I compared 0.5.4
    against 0.6.1" is distinguishable from "I found no signature, which only means older than 0.5".
    """
    manifest = _manifest_compiled_under(_publish(client, api_key), None)
    manifest.content_signature = None

    gap = contract_gap(manifest)
    assert (gap.scale, gap.witness) == (GAP_CONTRACT, "content_signature")
    assert gap.acts_by_default is True
    assert gap.compiled_under is None
    assert "pre-0.5" in gap.describe()


def test_upgrade_acts_on_a_contract_gap_with_no_force(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """End to end: `upgrade_version` with `recompile=False` re-publishes an older-contract version.

    **Driven on a version with no 0.3 drift left, and that is the whole design of this test.** The
    fixture spec carries legacy `state` cells, so a data gap would make the upgrade act for a reason
    that has nothing to do with the contract — which is precisely the population the 0.6 sweep did
    *not* skip. The five it skipped were the ones already on-contract in their data, where the stale
    parquet was the only thing left to fix. So this upgrades once to exhaust the drift, then stamps the
    successor as 0.5.4-compiled: after that the gap is the only possible reason to act.

    The same call is a no-op for a version this server just compiled, which is what keeps the sweep
    idempotent — run it twice and the second run does nothing.
    """
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage

    # Exhaust the 0.3 data gap first: 1.0.1 is on-contract in its rows.
    _, on_contract = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert prepare_version_upgrade(
        storage, "just-dna-seq", "coronary", "1.0.1", on_contract
    ).variants_plan.needed is False, "the drift must be gone, or the gap is not what is under test"

    # Now the only difference is the stamp: as if 0.5.4 had produced these very bytes.
    stale = _manifest_compiled_under(on_contract, "just-dna-compiler 0.5.4")
    repo.set_version_manifest("just-dna-seq", "coronary", "1.0.1", stale.model_dump_json())

    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=stale,
    )
    assert result is not None, "a contract gap must not need --force"
    new_version, new_manifest = result
    assert new_version == "1.0.2"
    # The immutable changelog names the versions it compared instead of a hardcoded era. The old text
    # said "under just-dna-format 0.5" and would have stamped that, permanently, onto every version
    # re-baselined at the 0.6 cut.
    changelog = repo.get_version_changelog("just-dna-seq", "coronary", "1.0.2")
    assert changelog is not None
    assert "0.5.4" in changelog and str(installed_compiler()) in changelog

    # And the successor, compiled here and now, is not a gap.
    assert upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version=new_version, manifest=new_manifest,
    ) is None


def test_the_sweep_names_the_patch_bucket_instead_of_reporting_a_silence(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path
) -> None:
    """A patch is not a gap, and a patch bucket is not nothing (0.20.1).

    The rule is unchanged and is still right: acting on a compiler patch would mint an immutable
    PATCH per module every time a dependency moved. What was wrong was the *report* — a
    patch-different version was `continue`d silently, so a whole-catalog sweep printed
    `0 version(s) would upgrade` and said nothing about the versions it had just decided not to act
    on. "Nothing to do" and "something this comparison cannot see" rendered identically, which is the
    empty-list trap this codebase names everywhere else, at the one command an operator runs to find
    out whether a re-baseline is owed.

    It matters because a patch really can move published output: compiler 0.6.6 shipped RM121, which
    changed `manifest.stats.genes` — the field this catalog's gene index is built from. Filed upstream
    as **S62** and accepted as RM126/RM127.

    **This test's original docstring also named RM106 (a de-duplicated warning) as a second instance,
    and upstream corrected us: it is not one.** Their release table sizes a warning or a count as
    patch-level legibility work, so `compilation.warnings` was never promised stable across a patch and
    a consumer pinning warning counts was relying on something nobody offered. The correction is kept
    rather than edited away because it is the case *for* separating the axes: warning text is
    patch-legal and a derived field is not, so a single "did the output change" bit would have been
    useless here even if it existed.

    The stale stamp is *derived* from the installed compiler rather than written down, so this test
    keeps meaning the same thing after the next floor bump — a hardcoded `0.6.1` would quietly become
    a contract gap the day the installed minor moved, and would then be testing the other branch.
    """
    current = installed_compiler()
    assert current is not None
    major, minor, patch = (int(part) for part in current.split("."))
    sibling_patch = f"{major}.{minor}.{patch + 1}"

    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    # Exhaust the 0.3 data drift so the stamp is the only thing left that could make it act.
    _, on_contract = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    stale = _manifest_compiled_under(on_contract, f"just-dna-compiler {sibling_patch}")
    assert contract_gap(stale).scale == GAP_PATCH, "the fixture must exercise the patch branch"
    repo.set_version_manifest("just-dna-seq", "coronary", "1.0.1", stale.model_dump_json())

    from typer.testing import CliRunner

    from just_dna_registry import cli
    from just_dna_registry.config import get_settings

    monkeypatch.setenv("REGISTRY_DB_PATH", str(settings.db_path))
    monkeypatch.setenv("REGISTRY_LOCAL_STORAGE_DIR", str(settings.local_storage_dir))
    get_settings.cache_clear()
    try:
        result = CliRunner().invoke(cli.app, ["upgrade", "--dry-run"])
    finally:
        get_settings.cache_clear()

    assert result.exit_code == 0, result.output
    # The rule still holds: a patch does not act.
    assert "0 version(s) would upgrade" in result.output
    # ...and it is now visible that a decision was taken, on which version, and why we cannot say more.
    assert "just-dna-seq/coronary@1.0.1" in result.output
    assert "sit on a different compiler patch" in result.output
    # **The sentence narrowed in 0.21 and this assertion moved with it, deliberately.** The bucket no
    # longer means "we cannot see anything here": the probed fields are recomputed per version, so what
    # remains unanswerable is only what needs the compile we are avoiding. This fixture's module has no
    # drift, so it lands in the bucket on the strength of a real measurement rather than an absence.
    assert "Every probed field was recomputed and is current" in result.output
    assert "compilation.warnings" in result.output


# ── Output drift: would a recompile differ? (0.21) ────────────────────────────────


def _manifest_with_stale_genes(manifest: ModuleManifest) -> ModuleManifest:
    """The same manifest as a compiler that derived `stats.genes` from `variants.csv` alone left it.

    Which is what every version compiled before 0.6.6 carries for a module whose genes live in a kind
    table, and — for a module with variants — what RM121's predecessor produced whenever a gene reached
    only a kind table. Emptying the list reproduces the published shape without needing a 0.6.1 install
    in the test environment.
    """
    clone = manifest.model_copy(deep=True)
    clone.stats.genes = []
    clone.stats.gene_count = 0
    return clone


def _patch_sibling(current: str) -> str:
    """A compiler version one patch away from the installed one — derived, never written down.

    A literal `0.6.1` would silently become a *contract* gap the day the installed minor moves, and the
    test would then be exercising the other branch while still passing.
    """
    major, minor, patch = (int(part) for part in current.split("."))
    return f"{major}.{minor}.{patch + 1}"


def test_measured_drift_acts_without_force_and_then_converges(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """The whole design in one test: a measured gap acts under plain `--apply`, and stops.

    `upgrade` scores compiler versions, and a **patch** difference deliberately does not act — acting
    on a version difference alone would mint a PATCH per module every time a dependency moved. But
    upstream RM121 changed `manifest.stats.genes` in a patch, and this catalog's gene index is fed from
    that field, so the rule was right and the module stayed stale with nothing saying so.

    0.21 recomputes the probed fields from the version's own stored rows (`spec_tables` +
    `module_stats`, both public since 0.6, and neither needs a compile). A difference is *evidence*
    rather than a version comparison, so it acts without `--force` — `--dry-run` against `--apply` is
    already this command's look-vs-act discriminator, and `--force` is for acting despite the detector.

    **The second half is the part that makes it safe.** After the re-publish the successor was compiled
    here, so its gap is `none` and its probes agree: it does not act again. A sweep that fixed
    something and then stopped is the property that separates this from a trigger that can never
    finish, and it is asserted rather than assumed.
    """
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage

    # Exhaust the 0.3 data drift: with a migration pending, `prepare` skips the probe on purpose (the
    # migrated rows would legitimately disagree with a manifest compiled before them).
    _, on_contract = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    assert on_contract.stats.genes, "the fixture must publish genes, or there is no drift to stage"

    current = installed_compiler()
    assert current is not None
    stale = _manifest_with_stale_genes(
        _manifest_compiled_under(on_contract, f"just-dna-compiler {_patch_sibling(current)}")
    )
    repo.set_version_manifest("just-dna-seq", "coronary", "1.0.1", stale.model_dump_json())

    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.1", stale)
    assert prep is not None
    assert prep.gap.scale == GAP_PATCH, "a patch gap is the case that used to be skipped in silence"
    assert prep.verdict.state == REBUILD_YES
    assert prep.verdict.anomaly is False
    assert [f.field for f in prep.verdict.drift] == ["stats.genes"]
    # The finding names the genes it found, not just a count: an operator has to be able to tell a
    # real re-derivation from a spurious one *before* spending a version number, and "1 gene differs"
    # does not support that judgement.
    described = prep.verdict.describe()
    assert on_contract.stats.genes[0] in described
    assert "stats.genes is stale" in described
    assert prep.would_act(recompile=False), "a measured gap must not need --force"

    result = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=stale,
    )
    assert result is not None
    new_version, new_manifest = result
    assert new_version == "1.0.2"
    # The republished manifest carries the genes the stale one had dropped — the defect is actually
    # repaired, not merely reported.
    assert set(new_manifest.stats.genes) == set(on_contract.stats.genes)

    # ...and the sweep stops. This is the convergence assertion.
    after = prepare_version_upgrade(storage, "just-dna-seq", "coronary", new_version, new_manifest)
    assert after is not None
    assert after.gap.scale == GAP_NONE
    assert after.verdict.state == REBUILD_NO
    assert after.would_act(recompile=False) is False
    assert upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version=new_version, manifest=new_manifest,
    ) is None


def test_drift_under_the_identical_compiler_is_an_anomaly_and_never_acts(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """The loop this design would otherwise have, closed by refusing to act.

    A version compiled by the *exact* compiler now installed, whose probed field still disagrees,
    cannot be repaired by recompiling: the recompile derives the same value again. Acting would mint a
    fresh PATCH on every sweep forever — the precise failure the patch rule exists to prevent, walking
    back in through a different door.

    It is reachable rather than theoretical. `validate_spec` computes `stats` over the full row set and
    `compile_module` re-derives them over the survivors only when the symbolic-allele drop removed
    something, so a module that lost the sole row naming a gene publishes a `genes` list this
    recomputation cannot reproduce. The guard below catches the common shape of that; this branch is
    what makes the residue harmless.
    """
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    _, on_contract = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    anomalous = _manifest_with_stale_genes(on_contract)  # same compiler, stale field
    repo.set_version_manifest("just-dna-seq", "coronary", "1.0.1", anomalous.model_dump_json())

    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.1", anomalous)
    assert prep is not None
    assert prep.gap.scale == GAP_NONE
    assert prep.verdict.anomaly is True
    assert prep.verdict.state == REBUILD_YES, "the finding is real; what changes is that nothing acts"
    assert prep.verdict.acts_by_default is False
    assert prep.would_act(recompile=False) is False
    assert upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.1", manifest=anomalous,
    ) is None
    # And it says so, rather than reporting a clean version.
    assert "recompiling cannot fix it" in prep.verdict.describe()


def test_a_moved_row_set_is_unmeasured_rather_than_drift(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """The false-drift guard: `variant_count` disagreeing means the comparison is not trustworthy.

    The recomputation reads the authored rows; `manifest.stats` may have been re-derived after the
    symbolic-allele drop. When the two row sets differ, a field derived from them cannot be compared —
    and the honest answer is *not measurable*, never *stale* and never *clean*. Reporting drift here
    would spend a version number on a module that is perfectly current.
    """
    manifest = _publish(client, api_key)
    repo, storage = app.state.repo, app.state.storage
    _, on_contract = upgrade_version(
        repo=repo, storage=storage, settings=settings,
        namespace="just-dna-seq", name="coronary", version="1.0.0", manifest=manifest,
    )
    dropped = _manifest_with_stale_genes(on_contract)
    dropped.stats.variant_count = on_contract.stats.variant_count + 1  # as if a row had been dropped
    repo.set_version_manifest("just-dna-seq", "coronary", "1.0.1", dropped.model_dump_json())

    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.1", dropped)
    assert prep is not None
    assert prep.verdict.drift == [], "a moved row set must not be reported as a stale field"
    assert prep.verdict.state == REBUILD_CANNOT_SAY
    assert any("row set moved" in u for u in prep.verdict.unmeasured)
    assert prep.would_act(recompile=False) is False


def test_unparseable_stored_rows_are_cannot_say_rather_than_clean(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """A spec the current models reject is `revalidate`'s finding, and here it is simply unmeasurable.

    The trap being avoided is the empty result: a probe that could not run returning no findings is
    indistinguishable from one that ran and found nothing. It must never come back clean.
    """
    manifest = _publish(client, api_key)
    files = {
        "module_spec.yaml": b'schema_version: "1.0"\nmodule:\n  name: coronary\n  title: t\n'
                            b"  description: d\n  report_title: R\ngenome_build: GRCh38\n",
        "variants.csv": b"rsid,gene\nnot-an-rsid,\n",
    }
    drift, unmeasured = measure_output_drift(manifest, files)
    assert drift == []
    assert unmeasured and "could not be parsed" in unmeasured[0]

    verdict = rebuild_verdict(
        gap_scale=GAP_PATCH, gap_acts=False, drift=drift, unmeasured=unmeasured,
        identical_compiler=False,
    )
    assert verdict.state == REBUILD_CANNOT_SAY
    assert verdict.acts_by_default is False


def test_the_plan_reports_which_columns_it_actually_rewrote() -> None:
    """S15: the changelog named three columns it did not touch and omitted the one it did.

    The reporter measured `antonkulaga/big_five_personality_snps` 1.0.0 → 1.0.1: `direction` and
    `stat_significance` were already authored and did not move, `clin_sig` arrived empty on all 990
    rows, and `state` was rewritten on 990 of 990 — while the changelog read *"back-populated the 0.3
    axes (direction/stat_significance/clin_sig)"*, a hardcoded list naming exactly the three that
    stood still.

    This fixture is that shape: both 0.3 axes authored, `state` carrying the legacy vocabulary that
    `upgraded()` trims to a derived mirror of `direction`. The assertion is on the *measured* diff,
    so it fails if the counts are inferred from `_UPGRADED_COLUMNS` rather than observed.
    """
    authored = (
        "rsid,genotype,weight,state,conclusion,direction,stat_significance\n"
        "rs1,A/G,0.4,ref,ok,neutral,not_significant\n"
        "rs2,C/T,0.9,significant,ok,neutral,not_significant\n"
    )
    plan = plan_variants_upgrade(authored)
    assert plan.upgradable_rows == 2, "the rows do need an upgrade — via `state`, not the axes"

    # The heart of it: only the column that moved is reported, and with a real count.
    assert plan.changed_cells == {"state": 2}
    assert set(plan.changed_cells) & {"direction", "stat_significance"} == set()

    rows = list(csv.DictReader(io.StringIO(plan.migrated_variants_csv)))
    assert {r["state"] for r in rows} == {"neutral"}, "state really was rewritten"
    assert {r["direction"] for r in rows} == {"neutral"}, "and direction really was not"

    # A column that arrives and stays empty changes the shape, not a value — so it is reported as
    # added and not as changed. Counting it among the changes is the error S15 is the mirror of.
    assert "clin_sig" in plan.added_columns
    assert "clin_sig" not in plan.changed_cells


def test_the_upgrade_changelog_names_the_columns_it_moved() -> None:
    """The sentence a published version keeps forever, and the reason S15 was worth a release.

    A changelog is the only human-readable record of what a version changed, and this one is written
    by us rather than by the publisher — so an inaccuracy here is ours and is immutable once the
    version is published.
    """
    authored = (
        "rsid,genotype,weight,state,conclusion,direction,stat_significance\n"
        "rs1,A/G,0.4,ref,ok,neutral,not_significant\n"
    )
    plan = plan_variants_upgrade(authored)
    sentence = _describe_variants_rewrite(plan)

    assert "rewrote state on 1 row(s)" in sentence
    for untouched in ("direction", "stat_significance"):
        assert untouched not in sentence, f"{untouched} did not move and must not be claimed"
    assert "clin_sig" in sentence, "it did arrive, and the header change is worth recording"
    assert "added column(s)" in sentence


# ── The release record (format 0.7) ───────────────────────────────────────────


def test_the_record_converges_on_its_own_successor() -> None:
    """The property S65 made a hard requirement, asserted at the seam that consumes it.

    A version compiled under the release this server holds has an **empty** interval, so nothing is
    declared and nothing acts. Without it the corrections arm would fire on the module it had just
    re-published, mint the next PATCH, and start again — the same runaway the patch rule exists to
    prevent, arriving through the door the record opened. It holds structurally upstream rather than
    by a special case here, which is exactly why it is worth pinning from this side: a change to
    their self-interval would show up as an infinite sweep in ours.
    """
    current = installed_compiler()
    assert current is not None
    same = declared_movement(current, current)
    assert same.corrections == []
    assert same.acts_by_default is False
    assert same.output_differs is False
    assert same.complete is True
    assert same.refutes_a_contract_gap is True

    verdict = rebuild_verdict(
        gap_scale=GAP_NONE, gap_acts=False, drift=[], unmeasured=[],
        identical_compiler=True, declared=same,
    )
    assert verdict.state == REBUILD_NO


def test_an_unknown_provenance_neither_acts_nor_refutes() -> None:
    """`None` is *cannot say*, and it has to stay cannot-say in both directions.

    An unstamped manifest is the purest unknown the record can be asked about (upstream S88/RM183),
    and a registry walking manifests it did not produce will meet one. It must not act — nothing was
    measured — and it must not *withhold* the version rule either, which is the direction that would
    quietly leave a pre-0.6 artifact in a 0.7 catalog with nothing anywhere saying so. Asserted on
    both properties because a single boolean would have collapsed them.
    """
    current = installed_compiler()
    assert current is not None
    unknown = declared_movement(None, current)
    assert unknown.acts_by_default is False
    assert unknown.refutes_a_contract_gap is False
    assert unknown.complete is False
    assert unknown.output_differs is None
    # Every surface stays unmeasured, plus the sentence naming the uncovered interval.
    assert len(unknown.residual_surfaces()) > len(declared_movement(current, current).residual_surfaces())


def test_a_patch_interval_acts_only_on_a_declared_correction() -> None:
    """The 0.20 `--force` case, measured instead of ordered.

    RM121 changed `manifest.stats.genes` in a compiler **patch** — the field this catalog's gene index
    is built from — so `ContractGap` scored it `patch`, correctly declined to act, and every published
    table-only module stayed unfindable by `?gene=` with nothing saying so. The record declares that
    change a `correction`, which is what separates it from the dozen `addition`s in the same interval:
    acting on those would mint an immutable PATCH per module to gain a column nobody published wrongly,
    and upstream measured 10 of 16 reference modules moving `artifact.digest` across exactly this
    interval, so an axis-only rule would re-baseline the catalog on every dependency bump.
    """
    interval = declared_movement("0.6.1", "0.6.6")
    if not interval.complete:  # pragma: no cover — the record covers this pair by construction
        pytest.skip("this format release carries no record for 0.6.1 -> 0.6.6")
    assert interval.acts_by_default is True
    assert {c.target for c in interval.corrections} >= {"stats.genes"}
    assert all(c.kind == "correction" for c in interval.corrections)
    assert interval.additions, "the same interval added fields, and none of them may act"
    assert interval.refutes_a_contract_gap is False

    verdict = rebuild_verdict(
        gap_scale=GAP_PATCH, gap_acts=False, drift=[], unmeasured=[],
        identical_compiler=False, declared=interval,
    )
    assert verdict.state == REBUILD_YES
    assert {c.target for c in verdict.declared} == {c.target for c in interval.corrections}
    assert verdict.drift == [], "nothing was measured on an artifact here; the record is the witness"

def test_a_declared_correction_reaches_only_a_module_that_carries_what_it_requires() -> None:
    """C1 (S90 / upstream RM201): over 0.6.6 -> 0.7.0 every declared correction requires `gene_validity`
    or `gene_metrics`, so a module carrying neither block gets no correction and the record alone no
    longer re-baselines it. A module carrying both keeps all of them, and no manifest keeps today's
    behaviour (every change kept)."""
    everything = declared_movement("0.6.6", "0.7.0")
    if not everything.complete:  # pragma: no cover — the record covers this pair by construction
        pytest.skip("this format release carries no record for 0.6.6 -> 0.7.0")
    # The haystack: the interval declares corrections, and each states a reach.
    assert everything.corrections
    assert all(c.requires for c in everything.corrections)

    bare = ModuleManifest.model_construct(gene_validity=None, gene_metrics=None)
    assert declared_movement("0.6.6", "0.7.0", bare).corrections == []
    assert declared_movement("0.6.6", "0.7.0", bare).acts_by_default is False

    both = ModuleManifest.model_construct(gene_validity=object(), gene_metrics=object())
    assert declared_movement("0.6.6", "0.7.0", both).corrections == everything.corrections



# ── 0.44: the sweep states `species: 9606` on a module older than the field, unless somebody closed it ───────

_CURRENT_VARIANTS = (  # on the 0.3 columns already, so the sweep edits no authored row and only the yaml can move
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category,direction,stat_significance\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19,risk,significant\n"
)


def _spec_dir(root: Path) -> Path:
    root.mkdir()
    (root / "module_spec.yaml").write_text("# the author's comment\n" + _YAML)
    (root / "variants.csv").write_text(_CURRENT_VARIANTS)
    (root / "studies.csv").write_text(_STUDIES.splitlines()[0] + "\n" + _STUDIES.splitlines()[1] + "\n")
    return root


def _publish_and_sweep(client: TestClient, key: str, app, spec: Path) -> tuple[ModuleManifest, ModuleManifest, str]:
    published = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions", data={"version": "1.0.0"},
        files=[("files", (p.name, p.read_bytes(), "text/plain")) for p in sorted(spec.iterdir())],
        headers={"Authorization": f"Bearer {key}"},
    )
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())
    # As a module published before 0.14 is stamped, whichever compiler this suite runs on.
    first.compilation.compiler_version = "just-dna-compiler 0.13.1"
    state = app.state
    swept = upgrade_version(
        repo=state.repo, storage=state.storage, settings=state.settings, namespace="just-dna-seq", name="coronary",
        version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None
    stored = state.storage.read_file(version_key("just-dna-seq", "coronary", swept[0]), SPEC_YAML)
    return first, swept[1], stored.decode()


def test_the_sweep_states_human_on_a_module_older_than_the_field(client, api_key, app, tmp_path) -> None:
    """Compiled by 0.14 with nothing stated, every old module would carry `missing_species` for good."""
    first, second, stored = _publish_and_sweep(client, api_key, app, _spec_dir(tmp_path / "spec"))
    assert first.species is None and "missing_species" in first.compilation.warnings_summary
    assert second.species == 9606 and "missing_species" not in second.compilation.warnings_summary
    assert second.content_signature == first.content_signature, "stating human must not claim a new identity"
    assert stored.startswith("# the author's comment\n") and stored.endswith("\nspecies: 9606\n")
    # It converges: the successor states it, so the next plan writes nothing.
    second.compilation.compiler_version = "just-dna-compiler 0.13.1"
    assert stating_human(stored, second) is None


def test_the_sweep_keeps_a_closed_module_closed(client, api_key, app, tmp_path) -> None:
    """The closure is a person's word over the exact bytes. One added line would drop it, so the warning stays."""
    from just_dna_compiler.compiler import close_module

    spec = _spec_dir(tmp_path / "spec")
    assert close_module(spec, closed_by="an author").closed
    first, second, stored = _publish_and_sweep(client, api_key, app, spec)
    assert first.verification is not None and first.verification.closure is not None, "the publish dropped it"
    assert second.verification is not None and second.verification.closure is not None, "the sweep dropped it"
    assert "species" not in stored and "missing_species" in second.compilation.warnings_summary


@pytest.mark.parametrize(
    ("yaml_text", "build", "stamp", "states"),
    [
        (_YAML, "GRCh38", "just-dna-compiler 0.13.1", True),
        (_YAML, "GRCh38", "just-dna-compiler 0.14.0", False),  # its author was warned, and says nothing
        (_YAML, "ROS_Cfam_1.0", "just-dna-compiler 0.13.1", False),  # a dog's assembly: human would be a guess
        (_YAML, "MadeUp_1", "just-dna-compiler 0.13.1", False),
        (_YAML + "species: 9615\n", "GRCh38", "just-dna-compiler 0.13.1", False),
        ("{schema_version: '1.0', module: {name: x}}\n", "GRCh38", "just-dna-compiler 0.13.1", False),  # not appendable
    ],
)
def test_only_an_old_module_on_a_human_build_is_stated_human(
    yaml_text: str, build: str, stamp: str, states: bool
) -> None:
    manifest, _ = _make_manifest("ns1", "m", "1.0.0", genes=["G"], categories=["x"])
    manifest = manifest.model_copy(update={"species": None, "genome_build": build})
    manifest.compilation.compiler_version = stamp
    assert (stating_human(yaml_text, manifest) is not None) is states
