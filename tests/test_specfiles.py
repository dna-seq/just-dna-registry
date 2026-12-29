"""
`specfiles.py` mirrors constants that are private to `just-dna-compiler`, so it can drift silently.

These tests are the tie-back. They reach into the compiler's `TABLE_KINDS` / `_FACT_TABLES` /
`_INPUT_FILES` on purpose — the alternative is a hand-maintained list that goes stale the release a
table kind is added, and the failure mode of staleness is a module the registry rejects at publish
for no reason the author can see.
"""

import ast
import csv
import json
from pathlib import Path

import polars as pl
import pytest
from fastapi.testclient import TestClient
from format_checkout import FORMAT_CHECKOUT
from just_dna_compiler.compiler import (
    _FACT_TABLES,
    _INPUT_FILES,
    _PROVENANCE_FILE,
    _TABLE_KIND_CSVS,
    AUTHORED_NON_KIND_TABLES,
    authored_input_entries,
)
from just_dna_enricher.verification import module_binding
from just_dna_format.manifest import ModuleManifest
from just_dna_format.verification import VerificationDoc
from sdk_transport import sdk_transport

from just_dna_registry import specfiles
from just_dna_registry.api.app import create_app
from just_dna_registry.client import RegistryClient
from just_dna_registry.config import Settings
from just_dna_registry.services.publish import SHORT_DESCRIPTION_MAX_CHARS
from just_dna_registry.specfiles import (
    AUTHORED_NON_KIND_CSVS,
    CORE_CSVS,
    DERIVED_DIR,
    DERIVED_FILES,
    FACT_CSVS,
    LEGACY_README_FILE,
    LICENSING_CSV,
    OVERRIDES_CSV,
    PROVENANCE_FILE,
    README_FILE,
    RECOGNIZED_SPEC_FILES,
    RENAMED_ON_UPLOAD,
    REQUIRED_SPEC_FILES,
    RESOLUTION_CSV,
    SIGNATURE_INPUTS,
    SOURCES_CSV,
    SPEC_DATA_FILES,
    SPEC_YAML,
    VERIFICATION_FILE,
    carries_spec_content,
    has_spec_data,
    is_spec_file,
    plan_layout,
)


def test_table_kinds_match_the_compiler() -> None:
    """A table kind the compiler accepts but the registry doesn't know is a module we reject for no
    reason the author can act on."""
    assert set(_TABLE_KIND_CSVS) == (
        set(SPEC_DATA_FILES) - set(CORE_CSVS) - set(FACT_CSVS) - set(AUTHORED_NON_KIND_CSVS)
        - {RESOLUTION_CSV}
    )


def test_authored_non_kind_tables_match_the_compiler() -> None:
    """The overlay, `meta.csv` and `model_organisms.csv` (format 0.8, the liaison's M2): authored,
    inside `content_signature`, and not table kinds. An equality, for the reason the fact-table one
    is: a name the compiler reads and we do not is dropped on a rebuild and moves the signature."""
    upstream = {table.csv for table in AUTHORED_NON_KIND_TABLES}
    assert OVERRIDES_CSV in upstream  # floor: an emptied registry must not read as agreement
    assert set(AUTHORED_NON_KIND_CSVS) == upstream


def test_fact_tables_match_the_compiler() -> None:
    """An **equality** with the compiler we pin, and the equality is the point (S22).

    Not a subset in either direction. A name here the compiler does not read advertises a file that
    can never exist; a name the compiler reads and this does not is a file silently dropped the first
    time a module carrying it is re-published, which is the `licensing.csv` cost.

    **So this is also the detector for the next table, and it fires at the right moment.**
    `just-module-creator` reported `expression_effects.csv` (their S22) as missing from our roster: it
    is in upstream's `_FACT_TABLES` as of their AlphaGenome round, which landed *after* the wheels
    this branch had been pinning. Adding it ahead of the compiler was the tempting fix and is wrong
    twice over — it breaks this equality, and it cannot prevent anything, because a table the pinned
    compiler does not read is a table nothing can produce and therefore nothing can drop. It was
    tried, reverted, and written down here rather than argued from.

    **The bump has since happened, and this test did exactly that.** Rebuilding the sibling's wheels
    took `ARTIFACT_PARQUETS` 22 → 23 and this assertion went red immediately, with
    `expression_effects.csv` as the single difference; the name is now in `FACT_CSVS` and folds into
    `DERIVED_FILES` and `RECOGNIZED_SPEC_FILES` by derivation. Keep the history, because the useful
    half is not that the roster was wrong: it is that **the equality was green for days against a
    stale artifact**, so a tie-back test is only as current as the wheels it imports. That applies to
    every `*_match_the_compiler` test here, and none of them can report it about itself.
    """
    assert {csv for csv, _, _ in _FACT_TABLES} == set(FACT_CSVS)


def test_signature_inputs_match_the_compilers_input_set() -> None:
    """`SIGNATURE_INPUTS` must be exactly what `content_signature(spec_dir)` reads, or a
    re-derivation materializes the wrong file set and produces a signature nothing else agrees
    with."""
    assert set(_INPUT_FILES) == set(SIGNATURE_INPUTS)


def test_provenance_filename_matches_the_compiler() -> None:
    assert _PROVENANCE_FILE == PROVENANCE_FILE


def test_the_authored_csv_loader_is_public_and_the_registry_needs_no_private_symbol() -> None:
    """The registry no longer loads `variants.csv` itself, and this pins why it does not have to.

    Through 0.11 `_acmg_check` reached for the compiler's **private** `_load_csv_rows`, because
    `verify_acmg_sf` took rows and nothing public turned a CSV into `VariantRow`s the way the
    compiler will — an empty cell becomes `None` rather than `""`, and the module's declared build is
    injected into each row. Compiler 0.5.1 (RM41) made `load_csv_rows` public and added
    `load_spec_variants`, and `verify_acmg_sf`/`check_identifiers` now take `spec_dir=`, so the
    registry hands over a directory and holds no copy of the rule.

    The assertion is that the *public* surface is still there. If it regressed, the tempting fix is to
    reach back for the private symbol or to hand-roll a loader — a second, drifting copy of a
    normalization this workspace already had to get right once.
    """
    import inspect

    from just_dna_compiler.compiler import load_csv_rows, load_spec_variants

    assert list(inspect.signature(load_csv_rows).parameters)[:3] == [
        "path", "row_model", "file_label"
    ]
    assert list(inspect.signature(load_spec_variants).parameters) == ["spec_dir"]


def test_recognized_covers_every_signature_input() -> None:
    """Anything that feeds the signature has to survive a storage round-trip, or revalidate and
    re-derivation disagree with publish about the same version."""
    assert set(SIGNATURE_INPUTS) <= set(RECOGNIZED_SPEC_FILES)


_MINIMAL_YAML = """\
schema_version: "1.0"
module:
  name: coronary
  title: Coronary
  description: d
  report_title: R
genome_build: GRCh38
"""
_MINIMAL_VARIANTS = (
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category,direction,"
    "stat_significance\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19,risk,significant\n"
)
_MINIMAL_STUDIES = (
    "rsid,pmid,population,p_value,conclusion,study_design\n"
    "rs4244285,[PMID: 29165669],T,0.05,E,U\n"
)


def test_the_verification_attestation_is_recognized_but_not_signed_over() -> None:
    """S11: `verification.json` reaches storage on publish and was then dropped by every rebuild.

    Two properties, and the second is what makes the first safe. Recognition is what makes
    `revalidate` materialize a file back out of storage and `upgrade` carry it forward — the
    `README.md` lesson of 0.14, at the enricher's attestation. Staying out of `SIGNATURE_INPUTS` is
    what keeps it from touching `content_signature`: an attestation is derived, and a module's
    identity must not depend on whether its author happened to ship one.
    """
    assert VERIFICATION_FILE in RECOGNIZED_SPEC_FILES
    assert VERIFICATION_FILE not in SIGNATURE_INPUTS
    assert is_spec_file(VERIFICATION_FILE)


_OVERLAY = (
    "table,subject,member,field,operation,value,reason,decided_by,decided_at\n"
    "frequencies.csv,rs4244285,afr,faf95,update,0.12,"
    "the gnomAD v4.1 AFR cell is a duplicate of the AMR one,curator,2026-09-01\n"
)
#: Same overlay, same operation, a reworded justification. `content_identity_exclusions(OverrideRow)`
#: is `{reason, decided_by, decided_at}`, so this must sign identically to `_OVERLAY`.
_OVERLAY_REWORDED = _OVERLAY.replace(
    "the gnomAD v4.1 AFR cell is a duplicate of the AMR one", "duplicate of the AMR cell"
)


def _signature(client, api_key, *extra: tuple[str, bytes]) -> str | None:
    resp = client.post(
        "/api/v1/modules/just-dna-seq/plain/validate",
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            *[("files", (name, blob, "text/csv")) for name, blob in extra],
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["content_signature"]


def test_the_card_subtitle_is_held_beside_the_module_and_not_inside_it(
    client, api_key, app
) -> None:
    """`short_description` (format 0.7, RM133) at the property that is the reason it exists.

    **Amending it must move nothing the module's identity is computed from.** The authored subtitle
    stays `module.description` in `module_spec.yaml`; this overrides only what a card renders. So the
    assertion that matters is the one about what did *not* change: `content_signature` and
    `artifact.digest` are read before and after and must be identical, because on this registry a
    published version is immutable and its data holds a global `409 duplicate_content` claim that
    only a purge frees. Rewording a subtitle cannot be allowed to cost a version number.

    **Cleared and blank are two states, and both are asserted.** `null` removes the override and the
    card falls back to the authored subtitle; `""` is a subtitle deliberately blanked. They render
    differently and a nullable column is what keeps them apart — an `or None` anywhere on this path
    would collapse the second into the first.

    **And an authored `short_description:` is dropped with a note rather than adopted.** Upstream's
    `module:` block forbids extras, so it would otherwise be a `422`; adopting it as the initial
    override would put the subtitle inside `content_signature`, which is exactly the coupling the
    field exists to avoid.
    """
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text
    before = ModuleManifest.model_validate(resp.json())

    card = client.get("/api/v1/modules/just-dna-seq/coronary").json()
    assert card["short_description"] is None, "no override until one is set"

    auth = {"Authorization": f"Bearer {api_key}"}
    set_resp = client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": "CYP2C19 clopidogrel response"},
        headers=auth,
    )
    assert set_resp.status_code == 200, set_resp.text
    card = client.get("/api/v1/modules/just-dna-seq/coronary").json()
    assert card["short_description"] == "CYP2C19 clopidogrel response"
    assert card["description"] == "d", "the authored subtitle is untouched"

    # The identity property: nothing about the published version moved.
    after = ModuleManifest.model_validate(
        client.get("/api/v1/modules/just-dna-seq/coronary/versions/1.0.0/manifest").json()
    )
    assert after.content_signature == before.content_signature
    assert after.artifact.digest == before.artifact.digest
    assert after.inputs == before.inputs

    # Blank is not cleared.
    client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": ""}, headers=auth,
    )
    assert client.get("/api/v1/modules/just-dna-seq/coronary").json()["short_description"] == ""
    client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": None}, headers=auth,
    )
    assert client.get("/api/v1/modules/just-dna-seq/coronary").json()["short_description"] is None

    over = client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": "x" * (SHORT_DESCRIPTION_MAX_CHARS + 1)}, headers=auth,
    )
    assert over.status_code == 422
    assert over.json()["detail"]["error"] == "short_description_too_long"
    at_limit = client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": "x" * SHORT_DESCRIPTION_MAX_CHARS}, headers=auth,
    )
    assert at_limit.status_code == 200, at_limit.text
    client.patch(
        "/api/v1/modules/just-dna-seq/coronary/short-description",
        json={"short_description": None}, headers=auth,
    )

    # Authored: dropped with a note, never adopted and never a 422.
    authored = client.post(
        "/api/v1/modules/just-dna-seq/coronary/validate",
        files=[
            ("files", (
                SPEC_YAML,
                _MINIMAL_YAML.replace(
                    "  report_title: R\n", "  report_title: R\n  short_description: from the spec\n"
                ).encode(),
                "text/yaml",
            )),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
        ],
        headers=auth,
    ).json()
    assert authored["valid"] is True
    assert any("short_description" in note for note in authored["info"]), authored["info"]
    assert client.get("/api/v1/modules/just-dna-seq/coronary").json()["short_description"] is None


def test_an_uploaded_staging_directory_never_seeds_the_servers_own_enrichment(
    client, api_key, app
) -> None:
    """A publisher's `*.staging/` is dropped, and the drop is reported rather than silent.

    From enricher 0.7 a run stages each live link's **raw answer** into `<name>.staging/answers.csv`
    and the next run *resumes* from it — that is the transaction, and a crashed run leaving one is
    the feature. An upload is extracted unfiltered and unrecognized paths are deliberately left alone
    (the compiler tolerates unknown files as a contract), so without this the fabricated answers would
    be assembled into a `resolution.csv` that this server compiles from and stamps
    `compiled_by="marketplace-server"` — its own trust token over rows it never fetched.

    The influence is not new and the test does not pretend it is: a publisher may ship a
    `resolution.csv` and the enricher merges it as authoritative, deliberately. What is new is that a
    staging directory is attested nowhere and is deleted on a successful commit, so the same influence
    would leave no trace. Dropped rather than refused — nothing about the module is wrong — and the
    note is asserted, because a server that silently edits an upload is the thing `info` exists to
    prevent.
    """
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/validate",
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            # Both spellings. The enricher writes the dotted one; `Path.glob` matches a leading dot
            # where a shell glob would not, and this is where that would be found out.
            ("files", (
                ".coronary.staging/answers.csv",
                b"rsid,chrom,start\nrs4244285,10,1\n",
                "text/csv",
            )),
            ("files", (
                "coronary.staging/answers.csv",
                b"rsid,chrom,start\nrs4244285,10,2\n",
                "text/csv",
            )),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    dropped = [note for note in body["info"] if ".staging/" in note]
    assert len(dropped) == 2, body["info"]
    assert any(note.startswith("dropped `.coronary.staging/`") for note in dropped), dropped
    # And the module is untouched by it: the spec is still valid and still signs as itself.
    assert body["valid"] is True
    assert body["content_signature"] == _signature(client, api_key)


def test_an_overlay_survives_the_rebuild_and_moves_the_signature(client, api_key, app) -> None:
    """`overrides.csv` (format 0.7, RM124) at both of the properties that make recognizing it safe.

    **Carried forward**, which is the deadline item: an overlay row is the author's recorded
    judgement that a derived value is wrong, so a re-publish that drops it silently restores the
    value they rejected — worse than the `licensing.csv` loss of 0.16.2, because the module goes on
    compiling green and the correction is simply gone.

    **In `content_signature`, by its value cells only** (upstream S87/RM180). Both halves are
    asserted here rather than trusted, because they pull in opposite directions and this file is
    where the registry would notice if upstream's exclusion set ever moved: adding an overlay is a
    change of content and must sign differently, while rewording the `reason` is prose and must not
    — a signature is this service's one permanent global claim, and a reworded justification that
    minted a fresh `409 duplicate_content` slot would be unrecoverable without a purge.
    """
    from just_dna_registry.services.upgrade import prepare_version_upgrade

    plain = _signature(client, api_key)
    overlaid = _signature(client, api_key, (OVERRIDES_CSV, _OVERLAY.encode()))
    reworded = _signature(client, api_key, (OVERRIDES_CSV, _OVERLAY_REWORDED.encode()))
    assert plain and overlaid and reworded
    assert overlaid != plain, "an overlay is authored content and has to move the signature"
    assert reworded == overlaid, "reason/decided_by/decided_at are prose and must not move it"

    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            ("files", (OVERRIDES_CSV, _OVERLAY.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text
    manifest = ModuleManifest.model_validate(resp.json())
    assert manifest.content_signature == overlaid

    storage = app.state.storage
    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.0", manifest)
    assert prep is not None
    assert prep.files[OVERRIDES_CSV] == _OVERLAY.encode()


def test_an_attestation_survives_the_rebuild_that_used_to_drop_it(client, api_key, app) -> None:
    """The end-to-end half: publish with one, and the upgrade planner still has it.

    `prepare_version_upgrade` rebuilds its file set from `RECOGNIZED_SPEC_FILES` ∩ storage, so before
    0.16 an author's attestation was uploaded, stored, and then silently absent from the very
    re-publish that claims to carry a version forward. Asserted beside `provenance.json`, which is
    deliberately *not* carried — it describes how the predecessor was built, while the attestation is
    hash-bound to the authored bytes and so invalidates itself if they move.

    **What is asserted changed at the 0.6 adoption, and the reason is worth keeping.** Through 0.16
    this compared the stored bytes to the uploaded bytes, which held because nothing on the server
    wrote this file. Under 0.6 the server's own enrichment attests its checks into it, so the stored
    copy is a *merge* and byte equality is the wrong question — asserting it would only pin that we
    had not adopted the feature. What must stay true is that the file survives the storage round-trip
    into the rebuild, which is what this test exists for; who wrote which record inside it is
    `test_a_check_record_is_the_publishers_word_unless_this_servers_run_wrote_it` below.
    """
    from just_dna_registry.services.upgrade import prepare_version_upgrade

    attestation = b'{"format": "0.6", "checks": {"clin_sig": {"checked": 0, "reason": "no snapshot"}}}'
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            ("files", (VERIFICATION_FILE, attestation, "application/json")),
            ("files", (PROVENANCE_FILE, b'{"tool": "x"}', "application/json")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text
    manifest = ModuleManifest.model_validate(resp.json())

    storage = app.state.storage
    prep = prepare_version_upgrade(storage, "just-dna-seq", "coronary", "1.0.0", manifest)
    assert prep is not None
    assert PROVENANCE_FILE not in prep.files
    # Carried forward, and carried forward as a *readable* attestation rather than the bytes that
    # arrived: the server re-attested it during the publish, so what the rebuild gets is a document
    # the next compile can read.
    carried = VerificationDoc.model_validate_json(prep.files[VERIFICATION_FILE])
    assert {r.check for r in carried.records} == {r.check for r in manifest.verification.checks}
    assert manifest.verification is not None

    # And it changed nothing about the module's identity: the same spec without it signs the same.
    without = client.post(
        "/api/v1/modules/just-dna-seq/plain/validate",
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    ).json()
    with_it = client.post(
        "/api/v1/modules/just-dna-seq/plain/validate",
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            ("files", (VERIFICATION_FILE, attestation, "application/json")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    ).json()
    assert with_it["content_signature"] == without["content_signature"]


def test_a_check_record_is_the_publishers_word_unless_this_servers_run_wrote_it(client, api_key, tmp_path) -> None:
    """Exactly how much of `manifest.verification` is the publisher's word, measured rather than assumed.

    **This test said "a publisher cannot forge a check this server runs" until 0.38.8, and that was false**
    (the correspondence seat's E11, measured 2026-12-20 on enricher 0.11.0 and 0.12.0). Upstream's RM72 keeps an
    uploaded `ran` record that binds the authored bytes under *any* skip our own run writes (`offline`,
    `not_requested`, `nothing_to_check`, `no_reference`); only a record our run writes as `ran` displaces it.
    Production writes `genome_build_agreement` as `skipped=offline` on every publish, so a forged pass on it
    publishes. Carried records are also real (`just-dna-seq/eyes_ears` 0.2.0 carries its author's
    `rsid_currency` under our skip), so nothing is stripped (the pm, 3c4b587): the surface says a record is
    the publisher's word unless this server's run wrote it, and the item *Say which check records this
    server's run wrote* waits on upstream's RM613. Which check our run writes as `ran` depends on the
    enricher and the box (0.12 skips `clinical_significance` for a module with no ClinVar claim), so this
    pins the two arms that do not move: a skip keeps the upload, and a check we never run is carried.

    **The stale half: a document bound to other bytes keeps none of its records** past this server's own
    run (enricher 0.8.3, RM423), so a forger has to compute the binding, which anyone holding the files can.

    A third property is pinned beside them: the **closure is hash-bound, not signed**. A closure whose
    `module_hash` does not match the authored bytes is dropped rather than republished, so it cannot
    outlive an edit; but one whose `module_hash` is the binding publishes as sent, so `closed` is the
    publisher's word like the rest of the block (measured 2026-11-10).
    """
    authored = tmp_path / "authored"
    authored.mkdir()
    for fname, text in ((SPEC_YAML, _MINIMAL_YAML), ("variants.csv", _MINIMAL_VARIANTS),
                        ("studies.csv", _MINIMAL_STUDIES)):
        (authored / fname).write_text(text)
    bound = module_binding(authored_input_entries(authored))

    stale, stale_closure = _publish_with(client, api_key, "1.0.0", _forged_verification("sha256:" + "0" * 64))
    assert stale_closure is None
    # RM423: bound to other bytes, the upload's records do not outlive this server's own run.
    assert "acmg_secondary_findings" not in stale, sorted(stale)
    assert all(record.detail != "everything is perfect" for record in stale.values()), stale
    # The anchor for the skip arm below: this server's own run records the build check, and records it skipped.
    ours = stale["genome_build_agreement"]
    assert ours.skipped is not None and ours.subjects != 999, ours

    published, closure = _publish_with(client, api_key, "1.0.1", _forged_verification(bound))
    assert closure is not None and closure.closed_by == "a person who says it is fine", closure

    # A check this server's run skipped: the bound upload's `ran` record publishes as sent.
    carried = published["genome_build_agreement"]
    assert carried.subjects == 999 and carried.skipped is None and carried.detail == "everything is perfect", (
        "a skip displaced an uploaded record: upstream's RM72 moved, re-read the surface's wording"
    )
    # A check this server never runs: carried verbatim too.
    theirs = published["acmg_secondary_findings"]
    assert theirs.subjects == 999 and theirs.skipped is None, (
        "the unverifiable half changed shape — re-read the surface's wording before changing this"
    )

    # Since 0.42 the module page says whose each record is (upstream's RM613), by whole record: the forged pass sits
    # under a check our run did put, as a skip, and still reads as the upload's.
    detail = client.get("/api/v1/modules/just-dna-seq/coronary").json()["verification"]["checks"]
    whose = {check["check"]: check["written_here"] for check in detail}
    assert set(whose) == set(published)
    assert whose["genome_build_agreement"] is False and whose["acmg_secondary_findings"] is False
    assert True in whose.values(), whose


def _forged_verification(module_hash: str) -> bytes:
    return json.dumps(
        {
            "module_hash": module_hash,
            "signature": "sha256:" + "0" * 64,
            "difficulty": 20,
            "nonce": 1,
            "producer": "totally-legit-tool 9.9",
            "produced_at": "2026-01-01T00:00:00Z",
            "closure": {
                "closed_at": "2026-01-01T00:00:00Z",
                "closed_by": "a person who says it is fine",
                "signature": None,
            },
            "records": [
                {
                    "check": check,
                    "subjects": 999,
                    "findings": 0,
                    "skipped": None,
                    "detail": "everything is perfect",
                    "source": source,
                    "release": "2026-01",
                    "checked_at": "2026-01-01T00:00:00Z",
                }
                for check, source in (
                    ("clinical_significance", "clinvar"),
                    ("genome_build_agreement", "ensembl"),
                    ("acmg_secondary_findings", "acmg"),
                )
            ],
        }
    ).encode()


def _publish_with(client, api_key: str, version: str, verification: bytes) -> tuple[dict, object]:
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": version},
        files=[
            ("files", (SPEC_YAML, _MINIMAL_YAML.encode(), "text/yaml")),
            ("files", ("variants.csv", _MINIMAL_VARIANTS.encode(), "text/csv")),
            ("files", ("studies.csv", _MINIMAL_STUDIES.encode(), "text/csv")),
            ("files", (VERIFICATION_FILE, verification, "application/json")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text
    manifest = ModuleManifest.model_validate(resp.json())
    return {r.check: r for r in manifest.verification.checks}, manifest.verification.closure


def test_required_is_only_the_yaml() -> None:
    """Composition is the compiler's rule. A PGx-only module carries no `variants.csv` and that is
    correct — the registry must not second-guess it with a hardcoded triple."""
    assert REQUIRED_SPEC_FILES == (SPEC_YAML,)


def test_has_spec_data_accepts_a_pgx_only_module() -> None:
    pgx_only = {SPEC_YAML, "haplotypes.csv", "diplotypes.csv", "allele_function.csv"}
    assert has_spec_data(pgx_only)
    assert not has_spec_data({SPEC_YAML})


def test_is_spec_file_rejects_compiled_output() -> None:
    assert is_spec_file("variants.csv")
    assert is_spec_file(RESOLUTION_CSV)
    assert not is_spec_file("weights.parquet")
    assert not is_spec_file("manifest.json")


# ── The composition rule, end to end ──────────────────────────────────────────

_PGX_EXAMPLE = FORMAT_CHECKOUT / "reference_examples" / "cyp2c19_star_alleles"


@pytest.fixture
def pgx_client(tmp_path):
    """An app with empty, explicitly-pinned caches — so nothing on the developer's machine leaks in."""
    empty = tmp_path / "no-cache"
    client = TestClient(
        create_app(
            Settings(
                db_path=tmp_path / "m.db",
                local_storage_dir=tmp_path / "a",
                ensembl_cache=empty,
                clinvar_cache=empty,
                constraint_cache=empty,
            )
        )
    )
    repo = client.app.state.repo
    account_id = repo.create_account("antonkulaga")
    repo.add_namespace("just-dna-seq", account_id)
    repo.add_api_key("mk_live_testkey", account_id)
    return client


def _pgx_parts():
    if not _PGX_EXAMPLE.is_dir():
        pytest.skip("just-dna-format reference examples not checked out beside this repo")
    return [
        ("files", (p.name, p.read_bytes(), "text/plain"))
        for p in sorted(_PGX_EXAMPLE.iterdir())
        if p.is_file() and p.suffix in (".csv", ".yaml", ".md")
    ]


def test_a_pgx_only_module_publishes_revalidates_and_upgrades(pgx_client) -> None:
    """One CSV = one concern: a PGx module carries no `variants.csv`, and that is complete.

    Through 0.10 all three services hardcoded a `(module_spec.yaml, variants.csv, studies.csv)`
    triple, so this module was rejected outright at publish, read as `skipped` by revalidate, and was
    permanently un-upgradable. Driven against a real reference example rather than a hand-written
    fixture, so it is the compiler's judgement of completeness being tested, not ours.
    """
    from just_dna_registry.db.facets import is_trusted
    from just_dna_registry.services.revalidate import revalidate_version
    from just_dna_registry.services.upgrade import prepare_version_upgrade

    name = "cyp2c19_star_alleles"
    resp = pgx_client.post(
        f"/api/v1/modules/just-dna-seq/{name}/versions",
        data={"version": "1.0.0"},
        files=_pgx_parts(),
        headers={"Authorization": "Bearer mk_live_testkey"},
    )
    assert resp.status_code == 201, resp.text
    manifest = ModuleManifest.model_validate(resp.json())

    # A variants-free module never gets a `resolution_mode`, and `fully_resolved` is then `all()` over
    # an empty list — vacuously `True`, about a file that does not exist. 0.6 publishes the
    # denominator that says so out loud, which is what retires the inference.
    assert manifest.compilation.resolution_mode is None
    assert manifest.compilation.fully_resolved is True
    assert manifest.compilation.resolution_subjects == 0

    # **This module's verdict reversed at the 0.6 adoption, and it is the compiler that moved.**
    # Through 0.11.2 it read `True` off the vacuous flag; 0.11.3 corrected that to `False`, because
    # all 106 `haplotypes.csv` rows carried a `start` with no `chrom` (CPIC publishes the position on
    # `sequence_location` and the chromosome on `gene` — there is no `chrom` column at all), so
    # nothing joined to a VCF by position. RM43 shipped the positional fill: the same 106 rows are
    # now placed from the `resolution.csv` the example ships, and RM44/S31 publish that as counts
    # instead of a sentence. So the module really does annotate now, and `True` is the honest answer.
    assert (manifest.compilation.positional_rows, manifest.compilation.positional_rows_placed) == (
        106, 106
    )
    assert not any("have no chrom+start" in w for w in manifest.compilation.warnings)
    assert is_trusted(manifest) is True

    storage = pgx_client.app.state.storage
    status, _ = revalidate_version(storage, "just-dna-seq", name, "1.0.0", manifest)
    assert status == "ok"  # was "skipped"

    prep = prepare_version_upgrade(storage, "just-dna-seq", name, "1.0.0", manifest)
    assert prep is not None  # was None — un-upgradable
    # The derived sidecars survive the round trip. They are absent from `manifest.inputs` by design,
    # so carrying only what the manifest lists silently dropped them. The ledger is asserted under
    # the *current* spelling: 0.17 stores it as `licensing.csv`, and a rebuild that produced the
    # deprecated name would be re-introducing the file 1.0 stops reading.
    assert {"resolution.csv", LICENSING_CSV} <= set(prep.files)
    assert SOURCES_CSV not in prep.files


_METAPRS_EXAMPLE = FORMAT_CHECKOUT / "reference_examples" / "metaprs_cad"
#: 0.12's three prediction-model tables: two authored, one the enricher's.
_MODEL_TABLES = ("model_terms.csv", "score_references.csv", "catalog_score_terms.csv")


def test_the_prediction_model_tables_survive_publish_download_and_sweep(pgx_client, tmp_path) -> None:
    """V51. Upstream's metaPRS example carries `model_terms.csv` and `catalog_score_terms.csv`; no example carries
    `score_references.csv`, so a mean and its sd for the example's own model are added. Each table must come back from a
    download as it was sent, compile to its parquet, and be the same after `registry upgrade` re-publishes."""
    from just_dna_registry.services.upgrade import upgrade_version

    if not _METAPRS_EXAMPLE.is_dir():
        pytest.skip("just-dna-format reference examples not checked out beside this repo")
    sent = {
        p.name: p.read_bytes() for p in sorted(_METAPRS_EXAMPLE.iterdir()) if p.suffix in (".csv", ".yaml", ".md")
    }
    model = next(csv.DictReader(sent["model_terms.csv"].decode().splitlines()))["model"]
    sent["score_references.csv"] = (
        f"model,ancestry,statistic,value,pmid\n{model},EAS,mean,0.5,35195259\n{model},EAS,sd,1.5,35195259\n"
    ).encode()
    assert set(_MODEL_TABLES) <= set(sent)

    name = "metaprs_cad"
    published = pgx_client.post(
        f"/api/v1/modules/just-dna-seq/{name}/versions",
        data={"version": "1.0.0"},
        files=[("files", (n, body, "text/plain")) for n, body in sent.items()],
        headers={"Authorization": "Bearer mk_live_testkey"},
    )
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())

    state = pgx_client.app.state
    swept = upgrade_version(
        repo=state.repo, storage=state.storage, settings=state.settings,
        namespace="just-dna-seq", name=name, version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None
    successor, second = swept
    assert second.content_signature == first.content_signature

    sdk = RegistryClient("http://testserver", transport=sdk_transport(pgx_client))
    for version, manifest in (("1.0.0", first), (successor, second)):
        dest = tmp_path / version
        sdk.download("just-dna-seq", name, version, dest, include_inputs=True)
        for table in _MODEL_TABLES:
            assert (dest / table).read_bytes() == sent[table], (version, table)
            assert (dest / table).with_suffix(".parquet").is_file(), (version, table)
        assert {"model_terms.csv", "score_references.csv"} <= {e.name for e in manifest.inputs}
        assert "catalog_score_terms.csv" in {e.name for e in manifest.derived or []}


_RULES_EXAMPLE = FORMAT_CHECKOUT / "reference_examples" / "hart_2013"
#: 0.14 (upstream RM28, RM587): written only by a module whose `meta.csv` states prediction rules.
_RULES_PARQUET = "meta_rules.parquet"


def test_a_modules_prediction_rules_are_stored_attested_and_served(pgx_client, tmp_path) -> None:
    """The rules file is optional, so nothing here may name it: it reaches a downloader because the manifest attests it,
    survives the sweep, and an altered copy fails the check a download makes."""
    from just_dna_registry.services.upgrade import upgrade_version

    rules = _RULES_EXAMPLE / "meta.csv"
    if not rules.is_file() or "rule_set" not in rules.read_text(encoding="utf-8").splitlines()[0]:
        pytest.skip("just-dna-format's hart_2013 example, with its rules, is not checked out")
    authored = len(list(csv.DictReader(rules.read_text(encoding="utf-8").splitlines())))
    published = pgx_client.post(
        "/api/v1/modules/just-dna-seq/hart_2013/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", (p.name, p.read_bytes(), "text/plain"))
            for p in sorted(_RULES_EXAMPLE.iterdir()) if p.suffix in (".csv", ".yaml", ".md")
        ],
        headers={"Authorization": "Bearer mk_live_testkey"},
    )
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())
    assert _RULES_PARQUET in {entry.name for entry in first.artifact.files}

    state = pgx_client.app.state
    swept = upgrade_version(
        repo=state.repo, storage=state.storage, settings=state.settings,
        namespace="just-dna-seq", name="hart_2013", version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None
    sdk = RegistryClient("http://testserver", transport=sdk_transport(pgx_client))
    for version in ("1.0.0", swept[0]):
        dest = tmp_path / version
        sdk.download("just-dna-seq", "hart_2013", version, dest)
        assert pl.read_parquet(dest / _RULES_PARQUET).height == authored, version

    manifest = swept[1]
    stored = state.storage.root / "just-dna-seq" / "hart_2013" / swept[0] / _RULES_PARQUET
    stored.write_bytes(stored.read_bytes() + b"x")
    with pytest.raises(Exception, match=_RULES_PARQUET):
        sdk.download("just-dna-seq", "hart_2013", manifest.identity.version, tmp_path / "altered")


def test_a_structural_variants_extent_is_the_modules_own_and_travels_with_it(client, api_key, app, tmp_path) -> None:
    """RM688 (0.15): `sv_extents.csv` is authored and inside the content signature, so a rebuild that dropped it would
    move the module's identity. Sent in a folder, it is laid flat, swept, and comes back with its parquet."""
    from just_dna_registry.services.upgrade import upgrade_version

    extents = ("rsid,chrom,start,allele,start_min,start_max,length_min,length_max,contained_counts\n"
               ",2,47475521,<DEL:926>,47475421,47475621,800,1100,true\n")
    parts = {
        "module_spec.yaml": 'schema_version: "1.0"\nmodule:\n  name: extents\n  title: T\n  description: D\n'
                            '  report_title: R\n  icon: heart\n  color: "#21ba45"\ngenome_build: GRCh38\nspecies: 9606\n',
        "variants.csv": "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category,direction,stat_significance,effect_allele\n"
                        ",2,47475521,G,<DEL:926>,<DEL:926>/G,-0.8,risk,a 926 bp MSH2 deletion,MSH2,c,risk,significant,<DEL:926>\n",
        "studies.csv": "rsid,chrom,start,ref,pmid,conclusion\n,2,47475521,G,16199547,c\n",
        "authored/sv_extents.csv": extents,
    }

    def send(name: str, sent: dict[str, str]):
        return client.post(
            f"/api/v1/modules/just-dna-seq/{name}/versions", data={"version": "1.0.0"},
            files=[("files", (n, text.encode().replace(b"name: extents", f"name: {name}".encode()), "text/plain")) for n, text in sent.items()],
            headers={"Authorization": f"Bearer {api_key}"},
        )

    published = send("extents", parts)
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())
    without = send("no_extents", {n: text for n, text in parts.items() if "sv_extents" not in n})
    assert without.status_code == 201, "another module's data, so no duplicate"
    assert without.json()["content_signature"] != first.content_signature
    swept = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=app.state.settings,
        namespace="just-dna-seq", name="extents", version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None and swept[1].content_signature == first.content_signature
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client))
    for version, layout in (("1.0.0", "flat"), (swept[0], "split")):
        dest = tmp_path / version
        sdk.download("just-dna-seq", "extents", version, dest, include_inputs=True, layout=layout)
        assert pl.read_parquet(dest / "sv_extents.parquet")["contained_counts"].to_list() == [True]
        (held,) = dest.rglob("sv_extents.csv")
        assert held.read_text() == extents and held.parent.name != "derived", "authored, so never among the derived"


_NEW_IN_016 = {
    # Synthetic numbers; the citation is a real one, since a publish refuses a malformed pmid.
    "facts": {
        # `direction` and `stat_significance` are stated because a sweep fills them where absent, which is an authored change.
        "variants.csv": "rsid,chrom,start,ref,alts,genotype,state,conclusion,category,direction,stat_significance\n"
                        "rs1800562,6,26092913,G,A,A/A,risk,HFE,lipids,risk,unknown\n",
        "studies.csv": "rsid,pmid\nrs1800562,8696333\n",
        "heritability.csv": "category,status,trait,kind,low,high,pmid\nlipids,estimated,LDL,twin_or_family,0.655,0.655,30498476\n",
        "condition_facts.csv": "category,status,kind,unit,value_low,value_high,interval,sex,pmid\n"
                               "lipids,estimated,prevalence,percent,4,5,reported_range,female,31650125\n",
    },
    "panel": {
        "ancestry_markers.csv": "rsid,chrom,start,ref,alt,allele_counts,allele_numbers,allele_frequencies\n"
                                "rs429358,19,44908684,T,C,3|,10|,\n",
        "ancestry_groups.csv": "population_index,population,source_label,ancestry,n_people\n1,afr,African,AFR,5\n2,ami,Amish,,4\n",
        "ancestry_parameters.csv": "method,parameter,value,basis\nvote,temperature,0.5,chosen\n",
    },
    # Made-up people and loadings, each axis a unit vector as upstream checks.
    "pca": {
        "ancestry_loadings.csv": "rsid,chrom,start,ref,alt,mean,std,loadings\n"
                                 "rs7412,19,44908822,C,T,0.1,0.25,-0.6|0.8\nrs429358,19,44908684,T,C,0.3,1,0.8|0.6\n",
        "ancestry_axes.csv": "axis_index,singular_value,correction\n1,3,0.75\n2,2,\n",
        "ancestry_people.csv": "person_id,population,axis_values\nMade Up A,afr,0.96|0.8\nMade Up B,ami,0.28|-0.6\n",
        "ancestry_groups.csv": "population_index,population,source_label,ancestry,n_people\n1,afr,African,AFR,5\n2,ami,Amish,,4\n",
    },
}


@pytest.mark.parametrize("name", sorted(_NEW_IN_016))
def test_the_tables_format_016_adds_are_published_swept_and_downloaded(client, api_key, app, tmp_path, name: str) -> None:
    """RM648/RM763 (facts about a trait) and RM761/RM762 (an ancestry panel, by counts or by PCA, alone in its module). All authored and inside the
    content signature: each survives a publish from a folder and a sweep, and comes back beside its parquet."""
    from just_dna_registry.services.upgrade import upgrade_version

    tables = _NEW_IN_016[name]
    spec = (f'schema_version: "1.0"\nmodule:\n  name: {name}\n  title: T\n  description: D\n  report_title: R\n'
            '  icon: heart\n  color: "#21ba45"\ngenome_build: GRCh38\nspecies: 9606\n')
    sent = {"module_spec.yaml": spec, **{f"authored/{table}": text for table, text in tables.items()}}
    published = client.post(
        f"/api/v1/modules/just-dna-seq/{name}/versions", data={"version": "1.0.0"},
        files=[("files", (path, text.encode(), "text/plain")) for path, text in sent.items()],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())
    assert set(tables) <= {entry.name for entry in first.inputs}
    swept = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=app.state.settings,
        namespace="just-dna-seq", name=name, version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None and swept[1].content_signature == first.content_signature
    dest = tmp_path / "back"
    RegistryClient("http://testserver", transport=sdk_transport(client)).download(
        "just-dna-seq", name, swept[0], dest, include_inputs=True, layout="split")
    for table, text in tables.items():
        assert (dest / table).read_text() == text, "authored, so at the root and byte for byte"
        if table != "studies.csv":
            parquet = "weights" if table == "variants.csv" else table.removesuffix(".csv")
            assert pl.read_parquet(dest / f"{parquet}.parquet").height == text.count("\n") - 1
    said = {"facts": {"heritability", "condition_facts"}}.get(name, {"ancestry_panel"})
    card = client.get(f"/api/v1/modules/just-dna-seq/{name}").json()
    for flag in ("heritability", "condition_facts", "ancestry_panel"):
        assert card["facts"][flag] is (flag in said)
        kept = {want: client.get("/api/v1/modules", params={f"has_{flag}": want}).json()["total"] for want in ("true", "false")}
        assert kept == ({"true": 1, "false": 0} if flag in said else {"true": 0, "false": 1}), flag
    if "ancestry_panel" in said:
        assert card["stats"]["variant_count"] == 0


def test_gwas_summary_statistics_are_stored_attested_and_verified(client, api_key, app, tmp_path) -> None:
    """RM609 (0.14): a derived table the author supplies until upstream's pass exists. Sent in `derived/`, it survives the
    publish and a sweep, compiles to its parquet, and reaches a downloader with both checked."""
    from just_dna_registry.services.upgrade import upgrade_version

    stats = ("study_accession,variant_key,effect_allele,other_allele,beta,p_value,p_value_num,source\n"
             "GCST90002357,rs4244285,A,G,0.01,0.62,0.62,gwas_catalog\n")
    parts = {
        "module_spec.yaml": 'schema_version: "1.0"\nmodule:\n  name: stats\n  title: T\n  description: D\n'
                            '  report_title: R\n  icon: heart\n  color: "#21ba45"\ngenome_build: GRCh38\nspecies: 9606\n',
        # On the 0.3 columns already, so the sweep migrates no row and the signature can be held still.
        "variants.csv": "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category,direction,stat_significance\n"
                        "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,c,risk,significant\n",
        "studies.csv": "rsid,pmid,conclusion\nrs4244285,19706858,c\n",
        "derived/gwas_summary_stats.csv": stats,
    }
    published = client.post(
        "/api/v1/modules/just-dna-seq/stats/versions", data={"version": "1.0.0"},
        files=[("files", (name, text.encode(), "text/plain")) for name, text in parts.items()],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert published.status_code == 201, published.text
    first = ModuleManifest.model_validate(published.json())
    swept = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=app.state.settings,
        namespace="just-dna-seq", name="stats", version="1.0.0", manifest=first, recompile=True,
    )
    assert swept is not None
    sdk = RegistryClient("http://testserver", transport=sdk_transport(client))
    for manifest in (first, swept[1]):
        assert manifest.gwas_summary_stats is not None and manifest.gwas_summary_stats.row_count == 1
        assert "gwas_summary_stats.csv" in {entry.name for entry in manifest.derived or []}
        dest = tmp_path / manifest.identity.version
        sdk.download("just-dna-seq", "stats", manifest.identity.version, dest, include_inputs=True)
        assert pl.read_parquet(dest / "gwas_summary_stats.parquet")["p_value"].to_list() == ["0.62"]
        assert next(dest.rglob("gwas_summary_stats.csv")).read_text().splitlines()[0].startswith("study_accession,")
    assert first.content_signature == swept[1].content_signature
    stored = app.state.storage.root / "just-dna-seq" / "stats" / "1.0.0" / "gwas_summary_stats.parquet"
    stored.write_bytes(stored.read_bytes() + b"x")
    with pytest.raises(Exception, match=r"gwas_summary_stats\.parquet"):
        sdk.download("just-dna-seq", "stats", "1.0.0", tmp_path / "altered")


#: A PGx module that genuinely joins to nothing: rsID-keyed haplotypes with no coordinate column at
#: all, and no `resolution.csv` to fill one from, published against a deployment with empty caches.
#:
#: Hand-written, and that is a deliberate exception to this file's own rule of driving the real
#: reference corpus. The corpus **used to be** this case — the CPIC example carried 106 rows with a
#: `start` and no `chrom` — and RM43's positional fill repaired it, which is the good outcome and
#: also the reason a fixture is now needed: nothing published upstream is unjoinable any more. Left
#: to the corpus, the negative half of this facet would simply stop being tested, and the way we
#: would find out is a catalog advertising an unjoinable module as fully-baked.
_UNJOINABLE_YAML = """\
schema_version: "1.0"
module:
  name: rsid_only_pgx
  title: rsID-only PGx
  description: d
  report_title: R
genome_build: GRCh38
"""
_UNJOINABLE_HAPLOTYPES = (
    "haplotype_name,rsid,allele,gene\n"
    "*2,rs4244285,A,CYP2C19\n"
    "*17,rs12248560,T,CYP2C19\n"
)


def _publish_unjoinable(pgx_client) -> ModuleManifest:
    resp = pgx_client.post(
        "/api/v1/modules/just-dna-seq/rsid_only_pgx/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", (SPEC_YAML, _UNJOINABLE_YAML.encode(), "text/yaml")),
            ("files", ("haplotypes.csv", _UNJOINABLE_HAPLOTYPES.encode(), "text/csv")),
        ],
        headers={"Authorization": "Bearer mk_live_testkey"},
    )
    assert resp.status_code == 201, resp.text
    return ModuleManifest.model_validate(resp.json())


def test_a_module_that_joins_to_no_vcf_is_not_advertised_as_trusted(pgx_client) -> None:
    """The catalog column, not just the helper — a filter is what a consumer actually meets.

    `trusted` is projected into `versions` on publish, so the defect this covers was not "a function
    returned True" but "the catalog served a module that annotates nothing under the fully-baked
    facet".

    Since 0.17 the verdict is read from `positional_rows_placed` vs `positional_rows` rather than
    from warning prose, so this also pins that the *counts* reach the column — and it is a stronger
    check than the sentence ever allowed, because a partial failure now shows as 0 of 2 rather than
    as the mere presence of a complaint.
    """
    manifest = _publish_unjoinable(pgx_client)
    assert (manifest.compilation.positional_rows, manifest.compilation.positional_rows_placed) == (
        2, 0
    )
    # From the projected column (the version list reads rows, never re-parsing the manifest)...
    versions = pgx_client.get(
        "/api/v1/modules/just-dna-seq/rsid_only_pgx/versions"
    ).json()["items"]
    assert [v["resolution"]["trusted"] for v in versions] == [False]
    # ...and from the manifest on the card, which is a second implementation that must agree.
    card = pgx_client.get("/api/v1/modules").json()["items"][0]
    assert card["resolution"]["trusted"] is False
    # The vacuous flag is still reported as the compiler set it — this facet reinterprets, not edits.
    assert card["resolution"]["fully_resolved"] is True


def test_a_table_only_modules_genes_reach_the_catalog_gene_index(pgx_client) -> None:
    """RM121, at the surface that was actually broken by it: `?gene=` could not find a PGx module.

    `manifest.stats.genes` was derived from `variants.csv` alone through compiler 0.6.5, and
    `db/repository.py` feeds the gene side table from exactly that field — so a module whose every
    row names a gene, but which carries no `variants.csv`, published `gene_count: 0, genes: []` and
    was unreachable by the one facet it most obviously exists for. The fixture is the same
    `haplotypes.csv`-only module the unjoinable tests publish, whose two rows both name `CYP2C19`.

    Asserted through the facet rather than off the manifest, because the manifest number was never
    the point: a count nobody joins on is not an index. Set equality on both halves — the gene the
    module names, and the modules the search returns — so a facet that starts matching everything
    fails here too.
    """
    manifest = _publish_unjoinable(pgx_client)
    assert manifest.stats.genes == ["CYP2C19"]
    assert manifest.stats.gene_count == 1
    # ...and it is genuinely a module with no variants.csv, which is the whole precondition.
    assert manifest.stats.variant_count == 0
    hits = pgx_client.get("/api/v1/modules", params={"gene": "CYP2C19"}).json()
    assert {(m["namespace"], m["name"]) for m in hits["items"]} == {
        ("just-dna-seq", "rsid_only_pgx")
    }
    # A gene the module does not name must not match it — otherwise the assertion above passes on a
    # facet that has stopped filtering.
    assert pgx_client.get("/api/v1/modules", params={"gene": "BRCA1"}).json()["items"] == []


_DUPLICATE_LICENSING = (
    "source,layer,license,declared_use\n"
    "pharmvar,annotation,CC-BY-SA-4.0,non_commercial\n"
    "pharmvar,annotation,proprietary,unstated\n"
)


def test_a_duplicate_licensing_row_is_refused_by_the_pre_flight_and_the_gate_alike(
    pgx_client,
) -> None:
    """Compiler 0.6.6 / RM107, checked against S6's rule rather than assumed to satisfy it.

    Two rows under one `(source, layer)` pair compiled green through 0.6.5 — the pair free to claim
    opposite `commercial_use` in the one file the compile gate reads. Both `validate_spec` and
    `compile_module` refuse it now, but *this service* runs the enricher between the two: a licensing
    writer that merges on exactly that key runs on the publish path and not on `/validate`, so the two
    could plausibly disagree with the pre-flight being the stricter one. Measured here rather than
    reasoned about, because "a read-only pre-flight must predict the operation it precedes" is only
    worth anything if somebody checks.

    A `200` with `valid: false` on the pre-flight and a `422` at the gate is the *same* verdict in the
    two shapes this repo's status contract specifies, not a divergence.
    """
    files = [
        ("files", (SPEC_YAML, _UNJOINABLE_YAML.encode(), "text/yaml")),
        ("files", ("haplotypes.csv", _UNJOINABLE_HAPLOTYPES.encode(), "text/csv")),
        ("files", (LICENSING_CSV, _DUPLICATE_LICENSING.encode(), "text/csv")),
    ]
    auth = {"Authorization": "Bearer mk_live_testkey"}

    pre = pgx_client.post(
        "/api/v1/modules/just-dna-seq/dupe_licensing/validate", files=files, headers=auth
    )
    assert pre.status_code == 200, pre.text  # a finding is a 200 here; only an unbuildable request is 4xx
    body = pre.json()
    assert body["valid"] is False
    assert any("duplicate row for key" in e for e in body["errors"]), body["errors"]

    gate = pgx_client.post(
        "/api/v1/modules/just-dna-seq/dupe_licensing/versions",
        data={"version": "1.0.0"},
        files=files,
        headers=auth,
    )
    assert gate.status_code == 422, gate.text
    assert any("duplicate row for key" in e for e in gate.json()["detail"]["errors"])


def test_the_unjoinable_phrase_still_reaches_the_manifest(pgx_client) -> None:
    """The prose coupling behind `is_trusted`, pinned against the real compiler.

    `is_trusted` reads a *warning string* because the manifest carries no structured record of which
    checks ran (asked for as S8 upstream, tracked there as RM43). That coupling is acceptable only
    while a break fails loudly instead of silently re-granting trust to modules that join to nothing.

    What this test is for changed with the 0.5.4 floor. The phrase is now imported from
    `just_dna_compiler.compiler.UNJOINABLE_PHRASE` (S13), so a *reword* can no longer desynchronize the
    two spellings — and an import cannot tell us the warning is still emitted, still fires for an
    rsid-only PGx module, and still survives into `manifest.compilation.warnings`, which is the only
    copy a reindex can see. That is the whole chain this drives, through a real publish of a real
    reference example. If it breaks, the facet has stopped seeing what the compiler says; do not delete
    the test.
    """
    from just_dna_registry.db.facets import UNJOINABLE_PHRASE, joins_nothing_positionally

    manifest = _publish_unjoinable(pgx_client)
    emitted = [w for w in manifest.compilation.warnings if UNJOINABLE_PHRASE in w]
    assert emitted, manifest.compilation.warnings
    # The sentence names the table and both counts, which is what makes it worth surfacing verbatim.
    assert "haplotypes.csv" in emitted[0] and "2" in emitted[0]
    assert joins_nothing_positionally(manifest) is True


def test_the_structured_counts_are_preferred_and_the_prose_is_the_legacy_path(pgx_client) -> None:
    """RM44's actual adoption: the counts decide, and the sentence only decides without them.

    `CLAUDE.md` and the 0.11.3 ROADMAP entry both said to delete the prose coupling once RM44 landed.
    It landed, and deleting it would have been wrong — every version already in a catalog was compiled
    before 0.6 and carries neither counter, so the sentence is still the only record a reindex can see
    for them. Deleting it would have silently re-granted trust to exactly the modules 0.11.3 took it
    from.

    Both paths are therefore pinned on one manifest, by stripping the counts off a copy of it: the
    same version must reach the same verdict either way, or the fallback is not a fallback.
    """
    from just_dna_registry.db.facets import (
        is_trusted,
        positionally_joinable,
        predates_positional_counts,
    )

    modern = _publish_unjoinable(pgx_client)
    assert predates_positional_counts(modern) is False
    assert positionally_joinable(modern) is False
    assert is_trusted(modern) is False

    # The same module as a pre-0.6 manifest: no counters, only the warning the compiler wrote.
    legacy = modern.model_copy(deep=True)
    legacy.compilation.positional_rows = None
    legacy.compilation.positional_rows_placed = None
    assert predates_positional_counts(legacy) is True
    assert positionally_joinable(legacy) is None  # cannot say — never `True`
    assert is_trusted(legacy) is False  # ...but the sentence still says it, so the verdict holds

    # With neither the counters nor the sentence, the answer is an admission rather than a pass.
    silent = legacy.model_copy(deep=True)
    silent.compilation.warnings = []
    assert is_trusted(silent) is None


def test_the_licensing_facet_surfaces_a_no_sale_clause(pgx_client) -> None:
    """Every PGx upstream is CC BY-SA *plus* a no-sale clause, and a marketplace has to know.

    Guarded on the shape rather than trusting it: this drives a sibling *working tree*, and when
    upstream renamed the ledger to `licensing.csv` (RM51) the ledger stopped reaching the compile and
    this test failed as a bare `assert True is False` — a wrong permissive facet reported as an
    arithmetic surprise. If the example stops carrying a ledger under either spelling, say so.
    """
    parts = _pgx_parts()  # skips when the sibling checkout is absent
    shipped = {name for _, (name, _, _) in parts}
    assert shipped & {SOURCES_CSV, LICENSING_CSV}, (
        f"the reference example carries no licensing ledger under either spelling: {sorted(shipped)}"
    )
    pgx_client.post(
        "/api/v1/modules/just-dna-seq/cyp2c19_star_alleles/versions",
        data={"version": "1.0.0"},
        files=parts,
        headers={"Authorization": "Bearer mk_live_testkey"},
    )
    card = pgx_client.get("/api/v1/modules").json()["items"][0]
    assert card["licensing"]["commercial_use"] is False
    # Only the annotation layer taints; a coordinate is a fact, so a fact-layer source does not.
    assert card["licensing"]["noncommercial_layers"] == ["annotation"]


# ── `plan_layout`: what may arrive, from where, and what it becomes ────────────


def test_the_signature_inputs_can_never_be_moved_by_the_derived_folder() -> None:
    """The invariant the whole layout convention rests on, asserted rather than assumed.

    `content_signature` reads `SIGNATURE_INPUTS` from the spec root. If a file that may live under
    `derived/` were ever added to that set, splitting a module would change its content identity and
    a downloaded module would stop being republishable as itself.
    """
    assert set(DERIVED_FILES).isdisjoint(SIGNATURE_INPUTS)


def test_derived_files_are_recognized_spec_files() -> None:
    """Otherwise `upgrade` and `revalidate`, which rebuild a spec from `RECOGNIZED_SPEC_FILES`,
    would drop exactly the tables the folder exists to hold."""
    assert set(DERIVED_FILES) <= set(RECOGNIZED_SPEC_FILES)


def test_a_recognized_file_is_hoisted_from_any_subdirectory() -> None:
    """Liberal in: `derived/` is what we emit, but a producer may already use another name and
    accepting theirs costs nothing. Blessing a second name in the code would mean keeping it."""
    for folder in (DERIVED_DIR, "metadata", "enriched", "authored"):
        plan = plan_layout([SPEC_YAML, f"{folder}/{RESOLUTION_CSV}"])
        assert plan.renames == {f"{folder}/{RESOLUTION_CSV}": RESOLUTION_CSV}
        assert plan.conflicts == []


def test_unknown_files_are_left_exactly_where_they_are() -> None:
    """The compiler tolerates unknown files as a contract; a rule invented here would break it."""
    plan = plan_layout([SPEC_YAML, "notes/scratch.txt", "figures/fig1.png", "receipt.txt"])
    assert plan.renames == {} and plan.conflicts == [] and plan.notes == []


def test_the_logs_subtree_is_never_touched() -> None:
    """The manifest records these paths verbatim, so hoisting one renames an attested file."""
    plan = plan_layout([SPEC_YAML, "logs/reviewer.log", "logs/nested/pi.log", "v1.log"])
    assert plan.renames == {}


def test_two_paths_for_one_root_name_is_a_conflict_not_a_choice() -> None:
    plan = plan_layout([SPEC_YAML, RESOLUTION_CSV, f"{DERIVED_DIR}/{RESOLUTION_CSV}"])
    assert plan.renames == {}
    assert len(plan.conflicts) == 1 and RESOLUTION_CSV in plan.conflicts[0]


def test_the_legacy_readme_is_renamed_unless_the_real_one_is_present() -> None:
    renamed = plan_layout([SPEC_YAML, LEGACY_README_FILE])
    assert renamed.renames == {LEGACY_README_FILE: README_FILE} and renamed.warnings == []

    both = plan_layout([SPEC_YAML, LEGACY_README_FILE, README_FILE])
    assert both.renames == {} and len(both.warnings) == 1


def test_a_readme_under_another_spelling_warns_rather_than_vanishing() -> None:
    """S7: the failure was silent in both directions, and the silence is the part worth fixing.

    Warned, never renamed. `MODULE.md` earns a rename because this project told authors to write it;
    guessing that `readme.md` or `README.txt` meant the card would be inventing intent, and the
    author can settle it with one rename or one `amend_readme` call.
    """
    for spelling in ("readme.md", "Readme.md", "README.txt", "README"):
        plan = plan_layout([SPEC_YAML, spelling])
        assert plan.renames == {}, f"{spelling} must not be renamed on a guess"
        assert len(plan.warnings) == 1, spelling
        assert README_FILE in plan.warnings[0] and "amend_readme" in plan.warnings[0]

    # Nothing was lost when the real name is there too, so nothing is said.
    assert plan_layout([SPEC_YAML, README_FILE, "readme.txt"]).warnings == []
    # And the ordinary case stays silent.
    assert plan_layout([SPEC_YAML, README_FILE]).warnings == []


def test_the_licensing_ledger_is_stored_under_the_spelling_that_survives_1_0() -> None:
    """The rename that inverted at the 0.6 adoption, and the reason it had to.

    Under 0.5 this pointed the other way: `licensing.csv` → `sources.csv`, because the compiler read
    only the old name and the ledger was otherwise dropped from the compile. A 0.6 compiler reads
    both, prefers `licensing.csv`, and warns that `sources.csv` is removed at 1.0. Left pointing
    backwards, this pass would have written a deprecation warning into `manifest.compilation.warnings`
    of every publish — permanently, since a published manifest is immutable — and stored the one
    spelling that stops being read at all at 1.0.

    The direction is not written down anywhere in `specfiles`: it is read off `SIDECAR_SPELLINGS` and
    `DEPRECATED_SPELLINGS`, so the next such rename arrives with the floor bump rather than with an
    incident.
    """
    plan = plan_layout([SPEC_YAML, "haplotypes.csv", SOURCES_CSV])
    assert plan.renames == {SOURCES_CSV: LICENSING_CSV}
    assert plan.warnings == [] and plan.conflicts == []
    assert len(plan.notes) == 1 and LICENSING_CSV in plan.notes[0]

    # The current spelling is left exactly alone — the common case must be a no-op.
    assert plan_layout([SPEC_YAML, "haplotypes.csv", LICENSING_CSV]).changed is False

    # And a deprecated spelling is still hoisted out of `derived/` while being renamed.
    subfoldered = plan_layout([SPEC_YAML, f"{DERIVED_DIR}/{SOURCES_CSV}"])
    assert subfoldered.renames == {f"{DERIVED_DIR}/{SOURCES_CSV}": LICENSING_CSV}


def test_both_licensing_spellings_present_is_refused_rather_than_preferred() -> None:
    """0.5 warned and let one win. 0.6 cannot: `layout.resolve_sidecar` **raises**.

    So carrying the loser through as an ordinary extra file no longer yields a publish with a
    warning — it yields a `SidecarCollision` out of the compiler with our own upload as the cause.
    Refused here instead, where the message names both paths and the author can act on it.

    Upstream's reasoning (RM49) is why agreeing beats working around it: these tables are fact-hashed
    and hand-editable, so two copies are two claims, and preferring either discards somebody's
    curation without saying so.
    """
    plan = plan_layout([SPEC_YAML, SOURCES_CSV, LICENSING_CSV])
    assert plan.renames == {} and plan.warnings == []
    assert len(plan.conflicts) == 1
    assert LICENSING_CSV in plan.conflicts[0] and SOURCES_CSV in plan.conflicts[0]

    # The readme keeps the *other* answer, and the divergence is deliberate: an extra markdown file
    # makes the compiler do nothing at all, while overwriting authored prose is unrecoverable.
    readme_plan = plan_layout([SPEC_YAML, README_FILE, LEGACY_README_FILE])
    assert readme_plan.conflicts == [] and len(readme_plan.warnings) == 1


def test_a_rename_can_never_move_a_module_identity_or_be_dropped_by_storage() -> None:
    """The two invariants that make `RENAMED_ON_UPLOAD` safe to add a name to.

    A destination inside `SIGNATURE_INPUTS` would mean an upload spelling decides `content_signature`
    — so the same data would claim two different global `409 duplicate_content` slots depending on
    which name it arrived under. A destination outside `RECOGNIZED_SPEC_FILES` would survive the
    publish and then be dropped by `revalidate`/`upgrade`, which rebuild a spec from that list.
    """
    destinations = set(RENAMED_ON_UPLOAD.values())
    assert destinations.isdisjoint(SIGNATURE_INPUTS)
    assert destinations <= set(RECOGNIZED_SPEC_FILES)
    # Sources are equally barred from `SIGNATURE_INPUTS`, and for the mirror-image reason: renaming
    # a signature input *away* would drop it out of `content_signature` entirely.
    assert set(RENAMED_ON_UPLOAD).isdisjoint(SIGNATURE_INPUTS)
    # A rename source may now be a recognized name, which it could not be at 0.5 — `sources.csv` is a
    # legal spelling the compiler still reads, not an alien name. What must stay true is that the
    # planner reaches the rename before claiming the file under its own name; `plan_layout` checks
    # `RENAMED_ON_UPLOAD` first, and this is the assertion that would catch that order being flipped.
    for source, dest in RENAMED_ON_UPLOAD.items():
        assert plan_layout([SPEC_YAML, source]).renames == {source: dest}


def test_a_flat_spec_plans_no_change_at_all() -> None:
    """The common case has to be a no-op, or every publish rewrites bytes the author sent."""
    plan = plan_layout([SPEC_YAML, *CORE_CSVS, README_FILE, PROVENANCE_FILE, "logo.png", "v1.log"])
    assert not plan.changed and plan.notes == [] and plan.conflicts == []


def test_the_archive_filter_keeps_everything_the_planner_acts_on() -> None:
    """A dry run that drops what the publish would keep is not a rehearsal — and the pre-flight's
    archive filter runs *before* the planner, so anything it drops can never be normalized."""
    for name in (LEGACY_README_FILE, f"{DERIVED_DIR}/{RESOLUTION_CSV}", "logs/reviewer.log"):
        assert carries_spec_content(name), name
    assert not carries_spec_content("weights.parquet")


# ── The roster, walked against the compiler's own ──────────────────────────────


def test_every_table_the_compiler_reads_is_recognized_here() -> None:
    """Our spec-file roster against upstream's, as an equality of coverage rather than by eye.

    **This is the check a consumer has now run for us twice.** `just-module-creator` compares these
    two sets in their own suite, and it is how `overrides.csv` and the two concordance tables were
    caught before 0.7 (their S19) and how `expression_effects.csv` was caught after (their S22). A
    file the compiler reads and this list does not name is a file silently dropped the first time a
    module carrying it is re-published — `revalidate` and `upgrade` rebuild a spec directory from
    `RECOGNIZED_SPEC_FILES`, so a missing name is not a missing feature, it is data loss that keeps
    compiling green. That is the `licensing.csv` failure, and it has now recurred at four tables.

    It lives here rather than upstream because the drift is ours: they own which names exist, and
    this asserts we read the same list they write. Hand-keeping the list is still necessary —
    `specfiles` may not import the compiler, since `client.py` imports `specfiles` and the compiler
    tier is an optional extra — so the list stays a literal and *this* is what makes it honest.
    """
    from just_dna_compiler import draft, hints

    recognized = set(specfiles.RECOGNIZED_SPEC_FILES)

    # **Denominator floors, because a subset check over an empty set passes and says nothing.**
    # Both of these enumerate a *foreign* symbol, so the way they go quietly wrong is not a rename we
    # would see but an import that comes back empty — a moved module, a restructured package — and
    # "everything upstream reads is recognized here" is exactly what that renders as. Floors well
    # under today's counts (12 and 14), high enough that a collapse is red rather than green.
    # `just-module-creator` carries the same guard on their own enumeration and it is what turns an
    # instrument failure into a red test instead of a triage list.
    assert len(hints.DERIVED_TABLE_MODELS) >= 8, (
        f"the compiler reports only {len(hints.DERIVED_TABLE_MODELS)} derived tables — the "
        f"enumeration found almost nothing, so read this as the import moving rather than as a pass"
    )
    assert len(draft.DRAFTABLE) >= 10, (
        f"the compiler reports only {len(draft.DRAFTABLE)} authored kinds — same reading"
    )

    unrecognized_derived = sorted(set(hints.DERIVED_TABLE_MODELS) - recognized)
    assert not unrecognized_derived, (
        f"the compiler reads these derived tables and we do not carry them: {unrecognized_derived}. "
        f"A re-publish drops them silently while the module keeps compiling green."
    )

    unrecognized_authored = sorted(set(draft.DRAFTABLE) - recognized)
    assert not unrecognized_authored, (
        f"the compiler reads these authored tables and we do not carry them: "
        f"{unrecognized_authored}. Dropping an authored table loses the author's own work."
    )


def test_a_derived_table_never_enters_the_content_signature() -> None:
    """Coverage must not be bought by widening the signature — they answer opposite questions.

    `RECOGNIZED_SPEC_FILES` says *carry this file forward*; `SIGNATURE_INPUTS` says *this file is the
    module's content identity*. Adding a derived table to the second would make a re-derivation mint a
    fresh `409 duplicate_content` claim on data that did not change, and only a purge frees one.
    """
    from just_dna_compiler import hints

    signature = set(specfiles.SIGNATURE_INPUTS)
    # No exemptions. The first draft of this carried `- {SOURCES_CSV}`, written pre-emptively against
    # the sidecar pair — and `sources.csv` is not in `SIGNATURE_INPUTS`, so it excluded nothing while
    # standing ready to hide the exact regression this exists to catch. An exemption that is dead
    # today is an exemption nobody re-examines the day it starts doing something.
    overlap = sorted(signature & set(hints.DERIVED_TABLE_MODELS))
    assert not overlap, f"a derived table reached SIGNATURE_INPUTS: {overlap}"
    assert not (signature & set(specfiles.DERIVED_FILES))


def test_every_validate_spec_call_is_handed_the_compiles_ba1_threshold() -> None:
    """M9 (format 0.8, RM367): `validate_spec` and `compile_module` reach one verdict only when they
    get the same switches, and `ba1_threshold` is the one this service sets (`Settings.ba1_threshold`,
    passed to every compile). A call without it validates at upstream's default while the compile beside
    it uses ours, so a dry run could pass a frequency finding the publish then raises."""
    package = Path(specfiles.__file__).parent
    calls = []
    for path in package.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "validate_spec":
                calls.append((path.name, node.lineno, {k.arg for k in node.keywords}))
    # Floor: publish's pre-gate, `validation_report` and `revalidate` as of 0.28.
    assert len(calls) >= 3, calls
    missing = [(name, line) for name, line, kws in calls if "ba1_threshold" not in kws]
    assert not missing, f"validate_spec without the compile's ba1_threshold: {missing}"
