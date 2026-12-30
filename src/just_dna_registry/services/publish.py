"""
Server-side publish (SPEC §7, §8.6–§8.7): the trust-bearing path.

The publisher uploads the **spec only** (as individual files or a zip/tar.gz archive); the server
enriches it, runs `compile_module` itself (so `compile_success`, input hashes, and the artifact
digest are produced by the trusted party), fills the registry-level manifest fields, stores the
compiled module under a version key, and indexes the manifest.

The 0.5 pipeline is **enrich → compile strict**, in that order and as two steps. The enricher
resolves rsIDs to coordinates and writes `resolution.csv`; the compiler then consumes that file and
never fetches anything itself. Running them as one call — `compile_module(ensembl_cache=…)` — is
deprecated upstream precisely because it reaches into the network tier from inside the compile path.

`strict` is what makes the registry's `compiled_by` token worth anything: it refuses to emit a
partial artifact when a variant was left without a position, rather than publishing something whose
`fully_resolved` is quietly false.

Legacy modules that ship only compiled parquets (the old zip format, no manifest) are imported by
reverse-engineering a spec (`reverse_module`) with the client supplying the missing display
metadata, then recompiling — same trust guarantee.
"""

import csv
import io
import logging
import shutil
import sqlite3
import tarfile
import tempfile
import threading
import zipfile
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import yaml
from just_dna_compiler.compiler import (
    LOG_IMAGE_MAGIC,
    compile_module,
    content_signature,
    reverse_loss_notice,
    reverse_module,
    validate_spec,
)
from just_dna_format.identity import canonical_id
from just_dna_format.integrity import sha256_bytes
from just_dna_format.manifest import (
    LOGO_EXTENSIONS,
    MARKETPLACE_COMPILED_BY,
    FileEntry,
    ModuleManifest,
    VerificationRecord,
    write_manifest,
)
from just_dna_format.normalize import (
    IDENTITY_AUTHORITY_KEYS,
    PRESENTATION_AUTHORITY_KEYS,
)
from just_dna_format.signing import sign_digest
from pydantic import BaseModel, Field

from just_dna_registry.config import Settings
from just_dna_registry.db.repository import NamespaceReserved, Repository
from just_dna_registry.maintenance import active_run
from just_dna_registry.manifest_views import OwnChecks
from just_dna_registry.models.api import ImportedManifest
from just_dna_registry.services import claims as claims_service
from just_dna_registry.services import drafted, held
from just_dna_registry.services.enrich import (
    enrich_spec,
    enricher_available,
    fill_changelog,
    rederive_changelog,
    unresolved_hint,
)
from just_dna_registry.services.ingest import ingest_manifest, now_iso
from just_dna_registry.specfiles import (
    DRAFT_ROWS_FILE,
    README_FILE,
    RECOGNIZED_SPEC_FILES,
    REQUIRED_SPEC_FILES,
    SPEC_YAML,
    LayoutPlan,
    carries_spec_content,
    plan_layout,
)
from just_dna_registry.steps import Step, start_step
from just_dna_registry.storage.base import StorageBackend, version_key
from just_dna_registry.stored_manifest import amend_manifest, manifest_file
from just_dna_registry.testdata import (
    accepted_anyway,
    duplicate_scope_account,
    override_hint,
    test_data_refusal,
)


def kept_spec_names(manifest: ModuleManifest) -> frozenset[str]:
    """The uploaded spec files a publish stores beside its artifact: a rebuild's roster and the manifest's names.

    `RECOGNIZED_SPEC_FILES` is what `revalidate`/`upgrade` rebuild a spec from, and the attested entries
    (`inputs`, `derived`, `logs`, `logo`, `readme`) are what `/files` serves. A file outside both is
    neither served nor ever read again, so storing it only keeps bytes the publisher may not have meant
    to send (S41). The compile itself still sees the whole upload, unknown files included: the
    compiler tolerates them as a contract (upstream S16), and this decides storage only.
    """
    attested = [*manifest.inputs, *manifest.derived, *manifest.logs]
    attested += [entry for entry in (manifest.logo, manifest.readme) if entry is not None]
    return frozenset(RECOGNIZED_SPEC_FILES) | {entry.name for entry in attested}


_REVERSE_MARKER: str = "weights.parquet"  # a legacy compiled module has this but no spec

# Manifest fields the registry fills itself on publish (SPEC §4) and is therefore the authority on:
# it stamps `identity.{namespace,canonical_id}` and `owner` from the request, overriding any authored
# value. The format calls these "authority keys" and ships the canonical set, which the registry
# injects rather than maintaining its own — `validate_spec`/`compile_module` take it as a parameter
# and report what they dropped on `ValidationResult.info`.
#
# `module.version` is deliberately NOT here any more. Through 0.10 the registry stripped it too,
# because format 0.4 made the `module:` block `extra="forbid"` and every pre-0.4 archive shipped one.
# Format 0.5 turned it back into a real, freeform, advisory field (coerced to SemVer at load, with
# the original kept as `version_coerced_from`), so stripping it now discards author intent for no
# gain: the registry stamps `Identity.version` from the request regardless, and that always wins.
#
# **`PRESENTATION_AUTHORITY_KEYS` joins it at 0.24, and it is the same rule at a field the registry
# holds rather than stamps.** `short_description` (format 0.7, RM133) is a registry-held *override*
# of the card subtitle: upstream's `module:` block is `extra="forbid"`, so an authored one is refused
# outright, and this project's standing answer to a registry-owned key in a legacy spec is to drop it
# with a note rather than to charge the author a `422` for it. It is **not adopted** as the initial
# override, deliberately — a value read out of `module_spec.yaml` is a value inside
# `content_signature`, which is exactly the coupling the field exists to avoid. The note names the
# route instead.
_REGISTRY_OWNED_MODULE_KEYS: tuple[str, ...] = tuple(
    sorted(IDENTITY_AUTHORITY_KEYS | PRESENTATION_AUTHORITY_KEYS)
)



#: The card subtitle's bound, in characters: about four card rows (0.28). Ours, not upstream's.
#: `just_dna_format.normalize.SHORT_DESCRIPTION_MAX_CHARS` is 120, and its own comment leaves
#: enforcement to "the storing authority", which is this service: the value lives only in our
#: `modules` table and never reaches a manifest, so no other reader can disagree with it. 0.24
#: imported upstream's number, and a 120-character card read as two rows with a clamp of three.
#: The console's `maxlength` and the card's `line-clamp` follow it, and `tests/test_ui.py` holds
#: the first equal to this.
SHORT_DESCRIPTION_MAX_CHARS: int = 240

def normalize_module_block(spec_dir: Path) -> list[str]:
    """Normalize `module_spec.yaml`'s `module:` block in place. Returns a description of each change.

    Two normalizations, both contract-independent housekeeping rather than a per-release migration:

    **Registry-owned keys are dropped.** The compiler's injected `authority_keys=` does the same job
    non-destructively, and we pass that too — but it is not a substitute, because
    `content_signature(spec_dir)` loads the YAML with **no** authority keys of its own. A stored spec
    still carrying `namespace:` fails that load, falls back to the default genome build, and quietly
    produces the wrong signature for a non-GRCh38 module. Normalizing on disk, first, is what stops
    that, and it keeps the *stored* spec self-consistent for everything that reads it back later:
    revalidate, upgrade, and signature re-derivation.

    **A non-string `module.version` is stringified.** `version: 3` in YAML is an integer, and format
    0.5's `ModuleInfo.version` is a freeform *string*, so the whole pre-0.4 corpus fails to load on a
    quoting accident. Through 0.10 the registry dropped the key outright to sidestep this; 0.5 made
    it a real advisory field, so discarding it now would throw away author intent for nothing —
    `"3"` is coerced to `3.0.0` with the original kept as `version_coerced_from`, and the registry's
    own stamped `Identity.version` wins regardless.

    A no-op leaves the file byte-identical, so a clean spec keeps its authored bytes.
    """
    spec_file = spec_dir / SPEC_YAML
    if not spec_file.is_file():
        return []
    doc = yaml.safe_load(spec_file.read_text(encoding="utf-8"))
    module = doc.get("module") if isinstance(doc, dict) else None
    if not isinstance(module, dict):
        return []

    changes = [
        f"dropped registry-owned `module.{key}` (the registry stamps it on publish)"
        for key in _REGISTRY_OWNED_MODULE_KEYS
        if module.pop(key, None) is not None
    ]
    version = module.get("version")
    if version is not None and not isinstance(version, str):
        module["version"] = str(version)
        changes.append(
            f"quoted `module.version: {version!r}` as {str(version)!r} "
            f"(YAML read it as {type(version).__name__}; the field is a freeform string)"
        )

    if changes:
        spec_file.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return changes


#: Held across *is this version taken → store its bytes → index it* in `_finalize`, so the three are one
#: step. The route asks `version_exists` before any work, but a publish then spends minutes enriching
#: and compiling, and a second request for the same version arriving in that window passes the same
#: question. Before this lock both runs reached `storage.store_module` under one key: the second
#: overwrote the bytes of a version the first had already indexed, then failed its own insert on
#: `UNIQUE(module_id, version)` as a 500. A published version whose stored `manifest.json` and
#: parquets no longer match the indexed manifest is the immutability breach SPEC §6 forbids, and a
#: downloader's verification is what finds it. The trigger is the ordinary one (S26): a large import
#: loses its response at the proxy, and the caller retries while the first compile is still running.
#:
#: Process-wide rather than per key, because it guards milliseconds-to-seconds of storage and the
#: version's writes, and publishes run at single digits per hour. **Every write a publish makes is
#: under it, the claims included** (0.37.1). `registry upgrade` publishes on several threads, one
#: connection each, and SQLite gives a writer five seconds (`busy_timeout`) before `database is locked`.
#: With the claims stored after the lock, one worker's claims transaction held the database while
#: another's `ingest_manifest` waited: 3,186 claims take 0.03 s alone and 15.8 s beside three
#: CPU-bound threads, since `executemany` gives the GIL up on every row (measured 2026-12-12; the
#: polygon's 0.37.0 sweep lost vo2max that way; since 0.38.2 the rows go in multi-row statements,
#: `repository._insert_rows`, which shortens the hold but does not remove the need). Under the lock the other publish waits here, with no
#: deadline, instead of in SQLite. It is also only process-wide: the deployment is one process over one
#: SQLite file, so a write from the serving process beside a `registry` command still meets the busy
#: timeout, and a second replica would need the same exclusion from the database rather than from here.
_COMMIT_LOCK = threading.Lock()
_claims_log = logging.getLogger("registry.claims")
_publish_log = logging.getLogger("registry.publish")


class PublishError(Exception):
    """A publish failure the router maps to an HTTP status."""

    def __init__(
        self,
        detail: str,
        *,
        errors: list[str] | None = None,
        warnings: list[str] | None = None,
        info: list[str] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.errors = errors or []
        self.warnings = warnings or []
        # `ValidationResult.info` — accepted-but-noteworthy findings, e.g. which authority keys were
        # dropped from the authored block, or that `module.version: v2` was coerced to `2.0.0`.
        # Carried so a publisher sees what the server changed about their spec, not just why it lost.
        self.info = info or []
        # Structured, already-JSON-safe fields for a refusal that has more to say than prose — the
        # variant ceiling carries the module-level verdict it computed before refusing. Additive by
        # construction: the router lets the four fixed keys above win a collision, so a client
        # branching on `error`/`errors` cannot be broken by anything put here.
        self.extra = extra or {}


async def collect_uploads(files: list[Any], settings: Settings) -> dict[str, bytes]:
    """Read a multipart spec upload into memory: counted, bounded, and containment-checked.

    Shared by every upload route (publish, import, validate, check) so the guards cannot be present
    on one and absent on another — which is how the traversal below survived: the archive path has
    always checked containment (`_extract_archive`), the multipart path never did.

    Order matters. Count and size are checked from `UploadFile.size` *before* anything is read —
    Starlette spools parts over 1 MiB to disk, so the sizes are known without materializing the
    payload, and a 2 GiB upload is rejected without ever being held in memory.

    Raises `PublishError` with `too_many_files` / `upload_too_large` / `unsafe_filename`.
    """
    named = [f for f in files if f.filename]
    if len(named) > settings.max_spec_files:
        raise PublishError(
            "too_many_files",
            errors=[f"{len(named)} files uploaded; the limit is {settings.max_spec_files}"],
        )

    total = sum(f.size or 0 for f in named)
    if total > settings.max_upload_bytes:
        raise PublishError(
            "upload_too_large",
            errors=[
                f"{total} bytes uploaded; the limit is {settings.max_upload_bytes} "
                f"({settings.max_upload_bytes // (1024 * 1024)} MiB)"
            ],
        )

    for upload in named:
        reject_unsafe_relpath(upload.filename)
    return {f.filename: await f.read() for f in named}


async def collect_archive(archive: Any, settings: Settings, *, spec_only: bool = True) -> dict[str, bytes]:
    """Read a spec archive upload into the same `{relative-name: bytes}` shape `collect_uploads`
    returns, so a pre-flight route can accept either form and know nothing about which it got.

    This exists because `/versions/import` accepted a compressed spec while `/validate` and `/check`
    did not, which made the large ClinVar panels publishable but impossible to rehearse: the raw
    multipart body is 180 MiB against a 100 MiB transfer bound, and the compressed form the publish
    route takes had no counterpart on the dry-run routes. A dry run that cannot accept what the
    publish accepts predicts nothing.

    `spec_only=True` (the dry runs) returns recognized spec files only. `spec_only=False` (publish,
    0.27) returns every member, because that is what the loose form carries: `gather_spec_files`
    sends the logo, the logs and anything else in the directory, and a compressed publish that
    dropped the logo would be S25 moved from `/versions/import` onto `/versions`. A dry run can afford
    the filter because nothing it reads is branding.

    A legacy parquet-only archive is *not* reversed here — that is `import_archive`'s job, and
    reverse-engineering an artifact to validate it would report on a spec the caller never wrote.
    """
    size = archive.size or 0
    if size > settings.max_upload_bytes:
        raise PublishError(
            "upload_too_large",
            errors=[
                f"{size} bytes uploaded; the limit is {settings.max_upload_bytes} "
                f"({settings.max_upload_bytes // (1024 * 1024)} MiB)"
            ],
        )
    data = await archive.read()
    with tempfile.TemporaryDirectory() as tmp:
        extracted = Path(tmp) / "extracted"
        extracted.mkdir()
        _extract_archive(data, extracted, settings)
        root = _module_root(extracted)
        if not (root / SPEC_YAML).is_file():
            raise PublishError(
                "no_module_content",
                errors=[f"archive contains no {SPEC_YAML}; this route needs an authored spec"],
            )
        uploads: dict[str, bytes] = {}
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            # Basename-aware, not name-exact: `derived/resolution.csv` and a legacy `MODULE.md` both
            # have to survive this filter to reach `normalize_spec_layout` in `_preflight_spec_dir`.
            if not spec_only or carries_spec_content(rel):
                uploads[rel] = path.read_bytes()
        if len(uploads) > settings.max_spec_files:
            raise PublishError(
                "too_many_files",
                errors=[f"{len(uploads)} spec files in archive; the limit is "
                        f"{settings.max_spec_files}"],
            )
        return uploads


def reject_unsafe_relpath(name: str) -> None:
    """Refuse a spec-file name that would write outside the spec directory.

    Checked structurally rather than by resolving against a real directory, so the verdict does not
    depend on which temp dir the caller later picks and cannot be raced by a symlink appearing
    between the check and the write. Backslashes are rejected outright: they are not path separators
    on POSIX, so `..\\..\\x` would pass a POSIX-only check and still escape on a Windows host.
    """
    candidate = PurePosixPath(name)
    if candidate.is_absolute() or PureWindowsPath(name).is_absolute() or "\\" in name:
        raise PublishError("unsafe_filename", errors=[f"absolute path not allowed: {name!r}"])
    if any(part == ".." for part in candidate.parts):
        raise PublishError("unsafe_filename", errors=[f"path escapes the spec directory: {name!r}"])
    if not candidate.name or candidate.name in {".", ".."}:
        raise PublishError("unsafe_filename", errors=[f"not a file path: {name!r}"])


class SpecNormalization(BaseModel):
    """Everything the server rewrote about an uploaded spec before reading it.

    One return value for the two normalizations because they have one audience: a publisher asking
    "what did the server change about what I sent?". `info` is `ValidationResult.info` grade —
    accepted and noteworthy; `warnings` is for what the author probably did not mean.
    """

    info: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    layout: LayoutPlan = Field(default_factory=LayoutPlan)


def normalize_spec(spec_dir: Path) -> SpecNormalization:
    """Bring an uploaded spec dir onto the canonical layout and the current `module:` block.

    The one entry point for both, called from exactly three places — `_finalize`, and the two dry-run
    workers — because those three are the only places a spec directory is built from an upload, and
    because a dry run that normalizes differently from the publish it predicts is worse than one that
    does not normalize at all.

    Layout first: `normalize_module_block` reads `module_spec.yaml` by name, and until the flatten
    has run there is no guarantee the file is at the root.
    """
    layout = normalize_spec_layout(spec_dir)
    return SpecNormalization(
        info=layout.notes + _drop_staged_answers(spec_dir) + _draft_rows_note(spec_dir) + normalize_module_block(spec_dir),
        warnings=layout.warnings,
        layout=layout,
    )


def set_short_description(*, repo: Any, namespace: str, name: str, text: str | None) -> str | None:
    """Set or clear a module's registry-held card subtitle. Returns what is now stored.

    **The one field this service holds *instead of* the spec, and that is the whole design** (format
    0.7, RM133). `module.description` stays the authored subtitle and a module with no override shows
    it, unchanged. The override lives beside the module, so amending it leaves `module_spec.yaml`'s
    bytes — and therefore `manifest.inputs`, `content_signature`, and the `409 duplicate_content`
    claim that only a purge frees — untouched. Rewording a subtitle must never cost a version number.

    Bounded by `SHORT_DESCRIPTION_MAX_CHARS` (see its note for why the number is ours). Refused
    rather than truncated — silently cutting a publisher's sentence mid-word is a
    worse answer than telling them the limit.

    `None` clears the override; `""` sets a deliberately blank one. Two different requests, and the
    column is nullable so that they stay two.
    """
    if text is not None:
        text = text.strip()
        if len(text) > SHORT_DESCRIPTION_MAX_CHARS:
            raise PublishError(
                "short_description_too_long",
                errors=[
                    f"short_description is {len(text)} characters; the limit is "
                    f"{SHORT_DESCRIPTION_MAX_CHARS}. It is a card subtitle, not a summary — the "
                    f"module's full prose is its readme, and the authored subtitle is "
                    f"`module.description`, which this only overrides."
                ],
            )
        if "\n" in text:
            raise PublishError(
                "short_description_not_one_line",
                errors=["short_description is a single line; it is rendered in a card, not a page"],
            )
    if not repo.set_module_short_description(namespace, name, text):
        raise PublishError("module_not_found", errors=[f"{namespace}/{name} is not published here"])
    return text


def _drop_staged_answers(spec_dir: Path) -> list[str]:
    """Remove any `*.staging/` an upload carried, and say so. Returns notes.

    **The server's enrichment is the server's, and this is what keeps it that way.** From enricher
    0.7 an `enrich()` run stages each live link's *raw answer* into `<name>.staging/answers.csv`
    beside `resolution.csv`, and **the next run resumes from it** — a crashed run leaving one is the
    feature. An upload is extracted unfiltered and unrecognized paths are deliberately left where
    they are (the compiler tolerates unknown files as a contract, S16), so a publisher who shipped a
    hand-written staging directory would be handing this server a transaction journal to resume: the
    fabricated answers would be assembled into a `resolution.csv` that the trusted party then compiles
    from and stamps `compiled_by="marketplace-server"`.

    **The influence is not new; the silence would be.** A publisher may already ship a
    `resolution.csv`, which the enricher treats as authoritative and merges — deliberately, and it is
    why `upgrade` carries one forward. The difference is that `resolution.csv` is a recognized file,
    attested in `manifest.derived`, and a downloader receives it and can hash it. A staging directory
    is attested nowhere and is **deleted on a successful commit**, so the same influence would leave
    no trace at all. So it is dropped rather than refused: nothing about the module is wrong, and a
    `422` would charge an author for a directory their tooling left behind.

    Named as a `notes` entry (`ValidationResult.info` grade) because the server changed the upload,
    which is exactly what that channel is for. The suffix comes from `transaction.STAGING_SUFFIX`
    rather than being spelled here — it is upstream's name for their own journal.
    """
    if not enricher_available():
        return []
    from just_dna_enricher.transaction import STAGING_SUFFIX

    notes: list[str] = []
    for candidate in sorted(spec_dir.glob(f"*{STAGING_SUFFIX}")):
        if not candidate.is_dir():
            continue
        shutil.rmtree(candidate, ignore_errors=True)
        notes.append(
            f"dropped `{candidate.name}/` from the upload: that is the enricher's own staging "
            f"directory and a run here would resume from it, so this server's enrichment would be "
            f"answering with rows it did not fetch"
        )
    return notes


def _own_checks(written: Sequence[VerificationRecord], carried: OwnChecks | None) -> OwnChecks:
    """This publish's record of which checks are ours. `carried` is an upgrade's: what the predecessor's row said."""
    if carried is None:
        return OwnChecks(records=list(written))
    return OwnChecks(records=[*written, *(r for r in carried.records if r not in written)], complete=carried.complete)


def _draft_rows_note(spec_dir: Path) -> list[str]:
    """Say what happens to an uploaded `draft_rows.csv` (format 0.13, RM560). Returns notes.

    Read by this run's checks and stored beside the spec for the next sweep's (`specfiles.DRAFT_ROWS_FILE`). Said because
    the manifest has no entry for it, so a download comes without it and only the author's own copy travels.
    """
    if not (spec_dir / DRAFT_ROWS_FILE).is_file():
        return []
    return [
        f"`{DRAFT_ROWS_FILE}` is read by the checks and kept with a published version for later upgrades, but a download "
        f"does not include it: keep your own copy (a line calling it not uploaded speaks of the compiled artifact)"
    ]


def normalize_spec_layout(spec_dir: Path) -> LayoutPlan:
    """Flatten an uploaded spec tree onto the layout the compiler reads. Returns what it did.

    The applier for `specfiles.plan_layout`; the planning is name-level and lives there so the
    pre-flight and the publish cannot disagree about the answer. Raises `ambiguous_spec_layout`
    (422) on a conflict.

    Deliberately first — ahead of `normalize_module_block`, `validate_spec` and the signature — so
    everything downstream sees one canonical layout and no other code in this package has to know
    that a subfoldered upload is a thing that happens.
    """
    names = [p.relative_to(spec_dir).as_posix() for p in spec_dir.rglob("*") if p.is_file()]
    plan = plan_layout(names)
    if plan.conflicts:
        raise PublishError("ambiguous_spec_layout", errors=plan.conflicts)
    for source, dest in plan.renames.items():
        (spec_dir / source).replace(spec_dir / dest)
    # Deepest first, so `a/b/` empties before `a/` is considered. Cosmetic for the compile (which
    # ignores stray directories) but not for storage: the carry-forward loop walks this tree, and an
    # emptied `derived/` would otherwise be the one trace of a layout that no longer exists.
    for directory in sorted(
        (p for p in spec_dir.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True
    ):
        if not any(directory.iterdir()):
            directory.rmdir()
    return plan


# ── Public entry points ───────────────────────────────────────────────────────


class Rehearsed(Exception):  # noqa: N818 - an outcome, not an error: the rehearsal passed every gate
    """`rehearse=True` reached the point where a publish stores: every gate passed, nothing stored (0.37).

    `kept` names the held spec the `--apply` after it will publish, or `None` when nothing was derived to keep."""

    def __init__(self, *, kept: str | None, warnings: int) -> None:
        super().__init__("rehearsed: every gate passed, nothing stored")
        self.kept = kept
        self.warnings = warnings


def _fill_answers(spec_dir: Path, fill: Collection[str]) -> tuple[set[str], int]:
    """Which of the `fill` subjects the resolution table now records a row for, and how many of them are placed.

    A subject with no row was asked and not answered (unreachable, or every answer rejected): `fill_retry`."""
    wanted = set(fill)
    answered: set[str] = set()
    placed: set[str] = set()
    for table in sorted(spec_dir.rglob(held.RESOLUTION_TABLE)):
        for row in csv.DictReader(io.StringIO(table.read_text(encoding="utf-8"))):
            key = row.get("variant_key") or ""
            if key in wanted:
                answered.add(key)
                if row.get("start"):
                    placed.add(key)
    return answered, len(placed)


def publish_version(
    *,
    repo: Repository,
    storage: StorageBackend,
    settings: Settings,
    namespace: str,
    name: str,
    version: str,
    changelog: str,
    owner: str,
    files: Mapping[str, bytes],
    published_by: int | None = None,
    gate: Any | None = None,
    allow_test_data: bool = False,
    rederive: bool = False,
    drift_out: list[str] | None = None,
    hold_as: str | None = None,
    keep_as: str | None = None,
    keep_snapshots: Mapping[str, str | None] | None = None,
    fill: Collection[str] | None = None,
    keep_from: held.HeldRederivation | None = None,
    rehearse: bool = False,
    carried_checks: OwnChecks | None = None,
    notes_out: list[str] | None = None,
) -> ModuleManifest:
    """Publish from individually-uploaded spec files.

    `gate` is an already-acquired `EnrichmentGate` permit, released here in the worker's own
    `finally` — see `import_archive` for why the release cannot live on the caller's side.

    `rederive`, `drift_out`, `hold_as`, `keep_as`, `keep_snapshots`, `fill`, `keep_from`, `rehearse` and
    `carried_checks` are     `registry upgrade`'s (M12) and no router passes them; see `_finalize`.
    """
    try:
        missing = [f for f in REQUIRED_SPEC_FILES if f not in files]
        if missing:
            raise PublishError("missing_spec_files", errors=[f"missing: {m}" for m in missing])
        with tempfile.TemporaryDirectory() as tmp:
            spec_dir = Path(tmp) / "spec"
            for rel, data in files.items():
                # Re-checked at the point of the write, not only at the door: this function is a
                # public entry point and its callers (routers, the CLI, a future one) each supply
                # the mapping themselves. A containment check that lives only in the HTTP layer is
                # one refactor away from being absent.
                reject_unsafe_relpath(rel)
                dest = spec_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            return _finalize(
                repo=repo, storage=storage, settings=settings, namespace=namespace, name=name,
                version=version, changelog=changelog, owner=owner, published_by=published_by,
                spec_dir=spec_dir, allow_test_data=allow_test_data,
                rederive=rederive, drift_out=drift_out, hold_as=hold_as,
                keep_as=keep_as, keep_snapshots=keep_snapshots, fill=fill, keep_from=keep_from,
                rehearse=rehearse, carried_checks=carried_checks, notes_out=notes_out,
            )
    finally:
        if gate is not None:
            gate.release()


def import_archive(
    *,
    repo: Repository,
    storage: StorageBackend,
    settings: Settings,
    namespace: str,
    name: str,
    version: str,
    changelog: str,
    owner: str,
    archive: bytes,
    display: dict | None = None,
    allow_test_data: bool = False,
    published_by: int | None = None,
    gate: Any | None = None,
) -> ImportedManifest:
    """Publish from a zip/tar.gz archive: a spec archive is compiled directly; a legacy
    parquet-only archive is reverse-engineered (with client-supplied `display` metadata) first.

    `gate` is an already-acquired `EnrichmentGate` permit. It is released **here**, in the worker's
    own `finally`, rather than by the coroutine that took it: a run that outlives its request keeps
    its thread (Python cannot kill one), so releasing on the caller's side would let a run that is
    still spending stop counting against occupancy. Same rule as `dry_run`.
    """
    try:
        with start_step(
            "import_archive", namespace=namespace, name=name, version=version,
            archive_bytes=len(archive),
        ) as action, tempfile.TemporaryDirectory() as tmp:
            extracted = Path(tmp) / "extracted"
            extracted.mkdir()
            _extract_archive(archive, extracted, settings)
            root = _module_root(extracted)
            is_spec = (root / "module_spec.yaml").is_file()
            action.log(message_type="archive_extracted", mode="spec" if is_spec else "reverse",
                       root=str(root.relative_to(extracted)) or ".")
            notes: list[str] = []
            if is_spec:
                spec_dir = root
            else:
                spec_dir = Path(tmp) / "reversed"
                # Upstream logs this itself, where only the operator reads it (0.40, V20).
                if (lost := reverse_loss_notice(root)) is not None:
                    notes.append(lost)
                    action.log(message_type="reverse_dropped_verification", notice=lost)
                reverse_module(root, spec_dir, module_name=name, **(_reverse_kwargs(display)))
            said: list[str] = []
            manifest = _finalize(
                repo=repo, storage=storage, settings=settings, namespace=namespace, name=name,
                version=version, changelog=changelog, owner=owner, published_by=published_by,
                spec_dir=spec_dir, allow_test_data=allow_test_data, notes_out=said,
            )
            return ImportedManifest(**manifest.model_dump(), import_notes=notes, publish_notes=said)
    finally:
        if gate is not None:
            gate.release()


# ── Core ──────────────────────────────────────────────────────────────────────


def _finalize(
    *,
    repo: Repository,
    storage: StorageBackend,
    settings: Settings,
    namespace: str,
    name: str,
    version: str,
    changelog: str,
    owner: str,
    spec_dir: Path,
    published_by: int | None = None,
    allow_test_data: bool = False,
    rederive: bool = False,
    drift_out: list[str] | None = None,
    hold_as: str | None = None,
    keep_as: str | None = None,
    keep_snapshots: Mapping[str, str | None] | None = None,
    fill: Collection[str] | None = None,
    keep_from: held.HeldRederivation | None = None,
    rehearse: bool = False,
    carried_checks: OwnChecks | None = None,
    notes_out: list[str] | None = None,
) -> ModuleManifest:
    """Validate, enrich, recompile a prepared spec dir, store the version, and index it.

    `allow_test_data` waves a `test-`/`test_`prefixed identifier onto production deliberately (0.14).
    Off by default, so the guard still catches the typo it was built for.

    `rederive` re-asks every recorded resolution (M12; only `registry upgrade` sets it). It publishes
    whatever the re-derivation answered, and reports the drift rather than holding on it (0.31.1): the
    drift a person may want to read (`enrich.QUIET_DRIFT`'s complement) is logged here, one subject a
    line, and handed to `drift_out` for the sweep's report; the changelog counts every arm. Through
    0.31.0 that drift refused the publish until `--accept-drift`, which threw away a finished, paced
    re-derivation and made the accepting run ask every source again (the person, 2026-11-13: "a
    pathway that does dry run under disguise of upgrade"). The predecessor stays, a successor can be
    yanked, and the record of what moved is permanent in its changelog.

    `hold_as` (`--withhold-rederive`, the predecessor's version) gates it as 0.31.0 did, refusing as
    `rederive_drift_needs_reading`, but keeps the re-derived spec first (`services/held.py`), so
    `--accept-drift` publishes it without asking any source again.

    `keep_as` (the predecessor's version, 0.33.1) keeps a re-derived spec the strict compile then refuses,
    with the `keep_snapshots` it was derived under, so the retry under a fixed compiler compiles it without
    re-deriving (`services/held.py`, `COMPILE_FAILED`). The refusal is still `compile_failed`.

    `fill` (0.37, `upgrade --online` over `keep_from`, a kept offline re-derivation) names the subjects asked
    live again (`held.HeldRederivation.fill_subjects`); the rest of the kept table is carried. A fill the strict
    compile still refuses is kept again under `keep_as`, with what it asked, so no run asks twice for an answer.

    `rehearse` (0.37, `upgrade --dry-run --compile`) runs every gate up to and including the strict compile and
    stores nothing: it raises `Rehearsed` where the publish would store. What it derived (a re-derivation or a
    fill) is kept under `keep_as` as `held.REHEARSED`, so the `--apply` after it publishes that spec rather than
    deriving it again; a refusal is kept as a publish's is.
    """
    with start_step(
        "publish_finalize", namespace=namespace, name=name, version=version
    ) as action:
        # Layout and `module:` block, in that order, before anything reads the spec — so validation,
        # the signature and the carry-forward into storage all see one canonical flat directory, and
        # none of them has to know that a subfoldered or legacy-named upload is a thing that happens.
        normalization = normalize_spec(spec_dir)
        if normalization.info or normalization.warnings:
            action.log(
                message_type="normalized_spec",
                renames=normalization.layout.renames,
                info=normalization.info,
                warnings=normalization.warnings,
            )

        # Modeless on purpose, even though the compile below is strict. This pass exists to reject a
        # broken spec before spending enrichment on it; the strict-only findings are all judgements
        # about *resolved* data, and raising them here — before any coordinate exists — would point
        # the author at the wrong column. `compile_module` re-runs validation itself and then re-runs
        # the mode-ladder checks at their real severity, which is where strict belongs.
        validation = validate_spec(
            spec_dir, IDENTITY_AUTHORITY_KEYS, ba1_threshold=settings.ba1_threshold
        )
        action.log(
            message_type="validated", valid=validation.valid,
            errors=validation.errors[:20], warnings=validation.warnings[:20],
            info=validation.info[:20],
        )
        if not validation.valid:
            raise PublishError(
                "invalid_spec",
                errors=validation.errors,
                warnings=validation.warnings + normalization.warnings,
                # What the server rewrote rides on the refusal too. A publisher whose `MODULE.md` was
                # renamed and whose spec then failed for an unrelated reason should not have to guess
                # which of the two happened.
                info=normalization.info + validation.info,
                extra={"errors_summary": dict(validation.errors_summary)},
            )

        # Production refuses test data by default (0.12), and since 0.14 the refusal is overridable
        # rather than absolute. Checked here rather than at the route so every publish path shares it,
        # and before the dedup/enrich/compile spend because a refusal this certain should cost
        # nothing. The polygon accepts it regardless — that is what the instance is for.
        #
        # The default stays "refuse" because the failure it prevents is silent and permanent: a
        # mistyped namespace puts test data in the production catalog, where the version number and
        # the `content_hash` are spent and only a purge frees them. Asking for it explicitly is
        # cheap; discovering it afterwards is not.
        overridden: list[str] = []
        refusal = test_data_refusal(namespace, name, settings)
        if refusal is not None:
            if not allow_test_data:
                action.log(message_type="test_data_on_prod", namespace=namespace, name=name)
                raise PublishError("test_data_on_prod", errors=[f"{refusal} {override_hint()}"])
            overridden.append(accepted_anyway(refusal))
            action.log(message_type="test_data_on_prod_allowed", warning=overridden[0])
            # At WARNING as well (0.45.1): the step above is DEBUG, so a production log never held it. Only for a
            # request: a sweep re-publishes a name already admitted, and nobody asked for it there.
            if active_run() is None:
                _publish_log.warning("%s/%s@%s: %s", namespace, name, version, overridden[0])

        # Dedup before the compile, not after. The signature is a hash of the authored rows — no
        # reference, no parquet build — so it is cheap and available now, and rejecting here saves a
        # duplicate the entire cost of enrich + compile. Same value the compiler will stamp onto
        # `manifest.content_signature`.
        _reject_duplicate_content(
            repo, spec_dir, namespace, name, action,
            scope_account=duplicate_scope_account(settings, published_by),
        )

        # The network tier, as a separate step ahead of the compile (CONSTITUTION Principle 2).
        # Writes `resolution.csv` into the spec dir; the compiler reads it from there.
        enriched = enrich_spec(spec_dir, settings, action=action, rederive=rederive, fill=fill)
        answered: set[str] = set()
        if enriched.filled:
            answered, placed = _fill_answers(spec_dir, enriched.filled)
            action.log(message_type="online_fill", asked=enriched.filled, answered=sorted(answered), placed=placed)
            if enriched.drift_to_read:
                action.log(message_type="fill_drift_to_read", subjects=enriched.drift_to_read)
                if drift_out is not None:
                    drift_out.extend(enriched.drift_to_read)
            changelog = changelog + fill_changelog(enriched, placed)
        if enriched.rederived:
            if enriched.drift_to_read:
                action.log(message_type="rederive_drift_to_read", subjects=enriched.drift_to_read)
                if drift_out is not None:
                    drift_out.extend(enriched.drift_to_read)
                if hold_as is not None:
                    run = active_run()
                    kept = held.hold(
                        settings, namespace, name, hold_as, spec_dir,
                        drift=enriched.drift, drift_to_read=enriched.drift_to_read,
                        changelog=rederive_changelog(enriched), offline=enriched.offline,
                        run=run.path.name if run is not None else None,
                    )
                    raise PublishError(
                        "rederive_drift_needs_reading",
                        errors=enriched.drift_to_read,
                        extra={"drift": enriched.drift, "held": kept.path.name},
                    )
            changelog = changelog + rederive_changelog(enriched)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            result = compile_module(
                spec_dir,
                out_dir,
                # Always on: in 0.5 this is the master switch for consuming `resolution.csv` at all,
                # not just for network lookups (the compiler never fetches). Off would mean the
                # enrichment we just ran is ignored and every rsID-authored variant stays unresolved.
                # Deliberately not a setting — there is no coherent deployment that wants it off.
                resolve_with_ensembl=True,
                # NB: no `ensembl_cache=`. That parameter is deprecated (removal at 1.0) and its
                # implementation lazily imports the enricher from inside the compile path, which is
                # exactly the tier violation this two-step pipeline exists to avoid.
                authority_keys=IDENTITY_AUTHORITY_KEYS,
                strict=settings.compile_strict,
                ba1_threshold=settings.ba1_threshold,
                # Trust token stamped into the manifest + enforced by just-dna-format's
                # verify_manifest. Deliberately kept as the legacy value "marketplace-server" across
                # the registry rebrand: it's an internal token (not user-facing), and changing it
                # would invalidate every already-published manifest until re-baked.
                #
                # **The condition for retiring it, not a date.** This said "retire at the next
                # just-dna-format major cleanup", which names a *time* — and a note that names a time
                # gets obeyed by whoever is standing there on the day, while one that names the fact
                # it rests on gets checked. The fact here is not on a release schedule at all: every
                # published manifest carries this literal and clients verify against it, and those
                # manifests are immutable, so a major version changes nothing about them. It can be
                # retired when no manifest a client may still verify carries the old value — which is
                # a catalog-wide re-bake rather than a cleanup.
                #
                # **Half of that is a query and half is a judgement, and saying so is the point.**
                # "Does this catalog still hold one" is answerable here. "Does any client still hold
                # a downloaded manifest it will verify offline" is not answerable from here at all,
                # and a condition that reads crisp while resting on an unanswerable half is the same
                # trap as a date, one layer in. So: query the catalog, then decide about the clients
                # deliberately — do not read this note as a green light because the first half came
                # back empty.
                #
                # **The answerable half, as a command that runs rather than a recipe.** `compiled_by`
                # is not a column — it lives in each stored `manifest.json` under `compilation` — so
                # the check is a scan. Run from the repo root against a local catalog; point the two
                # paths at the deployment's `db_path` and `local_storage_dir` for a real one. The key
                # layout is `storage.version_key`: `{namespace}/{name}/{version}`.
                #
                #     .venv/bin/python -c "
                #     import json, sqlite3, pathlib
                #     from just_dna_registry.services.publish import MARKETPLACE_COMPILED_BY
                #     db = sqlite3.connect('data/registry.db')
                #     rows = db.execute('SELECT m.namespace, m.name, v.version FROM versions v '
                #                       'JOIN modules m ON m.id = v.module_id').fetchall()
                #     root = pathlib.Path('data/artifacts')
                #     stale = [r for r in rows
                #              if (p := root / r[0] / r[1] / r[2] / 'manifest.json').is_file()
                #              and json.loads(p.read_text()).get('compilation', {})
                #                      .get('compiled_by') == MARKETPLACE_COMPILED_BY]
                #     print(f'{len(stale)} of {len(rows)} still carry it')"
                #
                # Verified to run; it answered `0 of 0` here, which is an empty local catalog rather
                # than a cleared one. Zero on a populated catalog settles the catalog half and
                # nothing else — the clients-still-holding-a-download half stays a judgement.
                compiled_by=MARKETPLACE_COMPILED_BY,
                ensembl_reference=settings.ensembl_reference,
                # `log_files` / `provenance_file` / `logo_file` are left to the compiler's own
                # discovery over `spec_dir`, which finds exactly what the registry used to gather by
                # hand (`*.log`, `logs/**.log`, `provenance.json`, `logo.{png,jpg,jpeg}`) and copies
                # them into `out_dir` — so the carry-forward loop below already skips them.
            )
            action.log(
                message_type="compiled", success=result.success,
                errors=result.errors[:20], warnings=result.warnings[:20],
                strict=settings.compile_strict,
            )
            if not result.success or result.manifest is None:
                # The compiler names *which* variants have no position; it cannot know that the
                # reason was an offline enrichment against an unprovisioned snapshot. Supply that
                # half, so whichever of the two people can act — publisher or operator — can.
                errors = list(result.errors)
                # An animal's placed rows are refused too (the compiler applies no table off GRCh38), so where Ensembl was
                # to place some, the hint does not wait for an unresolved key.
                if enriched.unresolved or not enriched.ran or enriched.species_link is not None:
                    errors.append(unresolved_hint(enriched, settings))
                # Upstream's own refusals, counted by code; the hint appended above is ours and is not in it.
                extra: dict[str, Any] = {"errors_summary": dict(result.errors_summary)}
                if keep_as is not None and enriched.filled:
                    # The fill asked live Ensembl; keep what it answered, so the next `--online` run asks only
                    # what is still worth asking (`held.HeldRederivation.fill_subjects`).
                    run = active_run()
                    before = keep_from
                    drift = dict(before.record.get("drift") or {}) if before is not None else {}
                    for case, count in enriched.drift.items():
                        drift[case] = drift.get(case, 0) + count
                    kept = held.hold(
                        settings, namespace, name, keep_as, spec_dir,
                        drift=drift,
                        drift_to_read=[*(before.drift_to_read if before else []), *enriched.drift_to_read],
                        changelog=(before.changelog if before else "") + fill_changelog(
                            enriched, _fill_answers(spec_dir, enriched.filled)[1]
                        ),
                        offline=enriched.offline,
                        run=run.path.name if run is not None else None,
                        reason=held.COMPILE_FAILED, snapshots=keep_snapshots,
                        filled=sorted(set(before.filled if before else []) | answered),
                        fill_retry=sorted(set(enriched.filled) - answered),
                    )
                    action.log(message_type="kept_on_compile_failed", held=kept.path.name)
                    extra |= {"held": kept.path.name, "held_reason": held.COMPILE_FAILED}
                elif keep_as is not None and enriched.rederived:
                    # A gate after an expensive step keeps that step's result: an online re-derivation
                    # can be a day and a half of paced requests, and the compiler is what the retry waits
                    # for. The spec dir is as the re-derivation left it; the compile wrote to `out_dir`.
                    run = active_run()
                    kept = held.hold(
                        settings, namespace, name, keep_as, spec_dir,
                        drift=enriched.drift, drift_to_read=enriched.drift_to_read,
                        changelog=rederive_changelog(enriched), offline=enriched.offline,
                        run=run.path.name if run is not None else None,
                        reason=held.COMPILE_FAILED, snapshots=keep_snapshots,
                    )
                    action.log(message_type="kept_on_compile_failed", held=kept.path.name)
                    extra |= {"held": kept.path.name, "held_reason": held.COMPILE_FAILED}
                raise PublishError(
                    "compile_failed",
                    errors=errors,
                    warnings=result.warnings + enriched.notes + normalization.warnings,
                    info=normalization.info + validation.info,
                    extra=extra,
                )

            manifest = result.manifest
            if manifest.identity.name != name:
                raise PublishError(
                    "name_mismatch",
                    errors=[f"module_spec name {manifest.identity.name!r} != path {name!r}"],
                )
            if rehearse:
                kept_name = None
                if keep_as is not None and (enriched.rederived or enriched.filled):
                    run = active_run()
                    before = keep_from
                    derived = (
                        fill_changelog(enriched, _fill_answers(spec_dir, enriched.filled)[1])
                        if enriched.filled else rederive_changelog(enriched)
                    )
                    kept = held.hold(
                        settings, namespace, name, keep_as, spec_dir,
                        drift=enriched.drift,
                        drift_to_read=[*(before.drift_to_read if before else []), *enriched.drift_to_read],
                        changelog=(before.changelog if before else "") + derived,
                        offline=enriched.offline,
                        run=run.path.name if run is not None else None,
                        reason=held.REHEARSED, snapshots=keep_snapshots,
                        filled=sorted(set(before.filled if before else []) | answered),
                    )
                    kept_name = kept.path.name
                    action.log(message_type="kept_rehearsal", held=kept_name)
                raise Rehearsed(kept=kept_name, warnings=len(result.warnings))

            manifest.identity.namespace = namespace
            manifest.identity.version = version
            manifest.identity.canonical_id = canonical_id(namespace, name, version)
            # Through the aliases (0.28): a route that read the handle before a rename landed, and
            # `registry upgrade` carrying a predecessor's stored `owner`, both hand over a name that
            # may be retired by now, and a version published today must carry the current one.
            manifest.owner = repo.current_handle(owner)
            manifest.published_at = now_iso()
            if settings.signing_key is not None:
                # Sign the byte identity (SPEC §5); clients pin the pubkey served at /pubkey.
                manifest.signature = sign_digest(
                    manifest.artifact.digest,
                    settings.signing_key.read_bytes(),
                    signed_at=manifest.published_at,
                )
            write_manifest(manifest, out_dir / "manifest.json")

            # Carry spec inputs into the module dir: what a rebuild reads (`RECOGNIZED_SPEC_FILES`)
            # and what the manifest attests by name, nothing else. Parquets are skipped because the
            # recompiled ones in out_dir are authoritative, and a file compile already wrote (a log)
            # is not overwritten. Through 0.38.3 every other upload was stored too (S41: a publisher's
            # `published.json` receipt), bytes no route serves and no rebuild reads.
            kept = kept_spec_names(manifest)
            for src in spec_dir.rglob("*"):
                if not src.is_file() or src.suffix == ".parquet":
                    continue
                if src.relative_to(spec_dir).as_posix() not in kept:
                    continue
                dest = out_dir / src.relative_to(spec_dir).as_posix()
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)

            stored = {
                p.relative_to(out_dir).as_posix(): p.read_bytes()
                for p in out_dir.rglob("*")
                if p.is_file()
            }
            key = version_key(namespace, name, version)
            # The card's prose (S5). Read from what was actually stored rather than from the upload,
            # so the projection and the bytes a downloader gets cannot disagree. Absent → `None`,
            # which leaves an earlier version's readme in place instead of blanking the card.
            #
            # **Named by the manifest since 0.17**, falling back to the constant only for a compile
            # that attested none. That is the whole of what `manifest.readme` buys the projection: the
            # text itself is not in the manifest and cannot be (it is a hash, not a copy), but *which
            # file is the readme* now is — so a reindex no longer has to know the convention, and if
            # upstream's `README_CANDIDATES` ladder ever resolves a spelling ours does not, this
            # follows it rather than silently projecting nothing.
            # The variant-level catalog (0.31), computed before the lock from the bytes about to be stored
            # and stored under it, and never a reason to fail the publish: a version whose projection
            # failed is catalogued with `claims_projector` NULL, which the claim routes report as not
            # projected.
            try:
                projection = claims_service.project(stored.get, manifest.genome_build)
            except Exception as exc:  # noqa: BLE001 - any parquet the projector cannot read is one warning
                _claims_log.warning("%s/%s@%s: claims not projected: %s", namespace, name, version, exc)
                projection = None
            # What the authored tables were drafted from (0.43), under the same rule: a ledger that cannot be read
            # leaves the column NULL, which the module page shows as not known.
            try:
                drafted_from = drafted.project(stored.get)
            except Exception as exc:  # noqa: BLE001 - any ledger the projector cannot read is one warning
                _claims_log.warning("%s/%s@%s: drafted_from not projected: %s", namespace, name, version, exc)
                drafted_from = None
            readme_name = manifest.readme.name if manifest.readme is not None else README_FILE
            readme_bytes = stored.get(readme_name)
            with _COMMIT_LOCK:
                # The namespace may have been renamed while this run compiled (0.29): the route
                # resolved the old name at request start, and `registry upgrade` carries the stored
                # one. A version published now lands under the current name, stamped with it, and the
                # rename takes this lock around its own transaction, so the two cannot interleave.
                current = repo.resolve_namespace(namespace)
                if current != namespace:
                    namespace = current
                    manifest.identity.namespace = current
                    manifest.identity.canonical_id = canonical_id(current, name, version)
                    write_manifest(manifest, out_dir / "manifest.json")
                    stored["manifest.json"] = (out_dir / "manifest.json").read_bytes()
                    key = version_key(current, name, version)
                # Re-asked here, not only at the route: see `_COMMIT_LOCK`.
                if repo.version_exists(namespace, name, version):
                    raise PublishError(
                        "version_exists",
                        errors=[f"{namespace}/{name}@{version} was published while this run compiled"],
                    )
                commit = storage.store_module(key, stored)
                try:
                    version_id = ingest_manifest(
                        repo,
                        manifest,
                        changelog=changelog,
                        published_by=published_by,
                        readme=readme_bytes.decode("utf-8", errors="replace") if readme_bytes else None,
                        store_commit=commit,
                        own_checks=_own_checks(enriched.own_checks, carried_checks),
                        drafted_from=drafted_from,
                    )
                except NamespaceReserved as exc:
                    # Renamed by another process between the check above and the insert, which the
                    # lock cannot see; the module row's guard refused it. Nothing was catalogued.
                    raise PublishError(
                        "namespace_renamed",
                        errors=[f"{exc.name} was renamed to {exc.current} while this run compiled; "
                                f"publish again"],
                    ) from exc
                # Under the lock, because it is a write (0.37.1): outside it, its transaction held the
                # database while another publish's `ingest_manifest` waited past SQLite's busy timeout.
                if projection is not None:
                    try:
                        repo.store_claims(version_id, projection, claims_service.PROJECTOR_VERSION)
                    except sqlite3.Error as exc:
                        _claims_log.warning("%s/%s@%s: claims not stored: %s", namespace, name, version, exc)
            action.add_success_fields(
                digest=manifest.artifact.digest,
                content_signature=manifest.content_signature,
                storage_key=key,
                n_files=len(stored),
                variant_count=manifest.stats.variant_count,
                logs=[e.name for e in manifest.logs],
                resolution_mode=manifest.compilation.resolution_mode,
                fully_resolved=manifest.compilation.fully_resolved,
            )
            if notes_out is not None:
                # What a refusal says beside its errors, on the publish that passed (0.45). The compile's own warnings
                # are left out because the manifest carries them. The route takes this box's paths out of them.
                notes_out.extend(
                    [*overridden, *normalization.warnings, *enriched.notes, *normalization.info, *validation.info]
                )
            return manifest


def _reject_duplicate_content(
    repo: Repository, spec_dir: Path, namespace: str, name: str, action: Step,
    *, scope_account: int | None = None,
) -> str:
    """Refuse a republish of data already listed under a *different* `(namespace, name)`.

    `artifact.digest` cannot gate this: the module name is baked into the compiled parquets, so a
    rename produces different bytes and a different digest. The content signature is the identity
    built for the job — a hash of the authored rows, normalized, with `defaults:` folded in and the
    declared build included, so it survives a reformat, a row reorder, and a recompile against a
    different reference, and moves when the data genuinely differs.

    A collision under the *same* module (a later version with unchanged data) is fine and allowed.
    Returns the signature.

    `scope_account` narrows the search to versions that account published, which is what the polygon
    passes (`testdata.duplicate_scope_account`). On a shared test box a cross-account block is noise
    about somebody else's rehearsal; within-account still exercises the gate, so a publisher meets their
    own rename being refused here rather than for the first time on production. Production passes `None`
    and considers every version, because a name-independent signature exists precisely to catch a
    re-list under a new owner.

    Rows whose `content_hash` is empty are pre-0.5 and have not been re-derived yet
    (`registry rederive-signatures`); the repository filters them out rather than letting an empty
    string collide with itself and 409 every publish during the migration window.
    """
    signature = content_signature(spec_dir)
    elsewhere = repo.refusing_duplicates(signature, namespace, name, scope_account=scope_account)
    if elsewhere:
        where = ", ".join(f"{r['namespace']}/{r['name']}@{r['version']}" for r in elsewhere)
        action.log(message_type="duplicate_content", signature=signature, published_as=where)
        raise PublishError(
            "duplicate_content",
            errors=[f"identical module data already published as: {where}"],
        )
    return signature


def amend_logo(
    *,
    repo: Repository,
    storage: StorageBackend,
    namespace: str,
    name: str,
    version: str,
    filename: str,
    data: bytes,
) -> ModuleManifest:
    """Replace a published version's logo without a version bump.

    The logo is out of `artifact.digest` (SPEC §5 / manifest contract), so swapping it leaves the
    digest — and any signature over it — intact. Mirrors `amend_changelog`: metadata only,
    owner-gated at the router. Updates the stored `manifest.logo` entry, re-stores the logo bytes
    and the refreshed `manifest.json`, and refreshes the DB projection.
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in LOGO_EXTENSIONS:
        raise PublishError(
            "invalid_logo", errors=[f"logo must be one of {sorted(LOGO_EXTENSIONS)}, got {filename!r}"]
        )
    if not data.startswith(LOG_IMAGE_MAGIC[ext]):
        # S50: the extension was the whole check, so any bytes named `*.png` became the card's
        # picture and the owner was told `200`. Upstream's own signature table, so a JPEG named
        # `.png` is refused too: the stored name is what the card serves it as.
        raise PublishError(
            "invalid_logo", errors=[f"{filename!r} is named as a .{ext} image, but its bytes do not start as one"]
        )
    raw = repo.get_manifest_json(namespace, name, version)
    if raw is None:
        raise PublishError("version_not_found")
    logo_name = f"logo.{ext}"
    changed = amend_manifest(raw, {"logo": FileEntry(name=logo_name, sha256=sha256_bytes(data), size=len(data))})

    key = version_key(namespace, name, version)
    commit = storage.store_module(
        key,
        {logo_name: data, "manifest.json": manifest_file(changed)},
    )
    repo.set_version_manifest(namespace, name, version, changed, store_commit=commit)
    return ModuleManifest.model_validate_json(changed)


def amend_readme(
    *,
    repo: Repository,
    storage: StorageBackend,
    namespace: str,
    name: str,
    version: str,
    text: str,
) -> str:
    """Replace a published version's readme prose without a version bump.

    Mirrors `amend_logo`: prose about a module is not its content, so it is out of
    `artifact.digest` and swapping it leaves the digest — and any signature over it —
    intact. On an immutable registry that is the whole point: a caveat phrased badly must be
    fixable without burning a version number and claiming a second `content_hash`.

    **The asymmetry with the logo closed in 0.17.** Through 0.16 `amend_logo` recorded its swap on
    `manifest.logo` while this wrote bytes to storage and text to the DB, with the manifest saying
    nothing about either — so the readme was the one column no manifest could produce, and a
    re-ingest that did not know about readmes would have blanked every card (which is why
    `upsert_module(readme=None)` has to mean *leave it*). Format 0.6 added `manifest.readme` as the
    answer to S5, and this now sets it exactly as `amend_logo` does: the manifest is the source of
    truth again and the DB is a projection of it.

    The entry is a hash, not just a name, so an amended readme stays verifiable — a downloader
    re-hashes it via `verify_manifest(check_readme=True)`. That is the difference the attestation
    makes: before it, prose was bytes we served and no client could check; now it travels with the
    module. Still out of `artifact.digest` **and** `content_signature`, so amending it moves no
    identity and cannot collide with the `409 duplicate_content` claim of the module it describes.
    """
    raw = repo.get_manifest_json(namespace, name, version)
    if raw is None:
        raise PublishError("version_not_found")
    data = text.encode("utf-8")
    changed = amend_manifest(raw, {"readme": FileEntry(name=README_FILE, sha256=sha256_bytes(data), size=len(data))})

    key = version_key(namespace, name, version)
    commit = storage.store_module(
        key,
        {
            README_FILE: data,
            "manifest.json": manifest_file(changed),
        },
    )
    repo.set_version_manifest(namespace, name, version, changed, store_commit=commit)
    # An older version's prose is its own: the card keeps the latest one's (S53).
    if repo.is_latest(namespace, name, version):
        repo.set_module_readme(namespace, name, text)
    return text


# ── Archive helpers ─────────────────────────────────────────────────────────────


def _reject_expansion(total: int, settings: Settings) -> None:
    """Refuse an archive that expands past `max_extracted_bytes`.

    Checked from the member headers, before a byte is written: a compression ratio is unbounded, so
    the transfer bound says nothing about what lands on disk. Without this the archive route was the
    one place a body within the transfer bound could become an arbitrarily large extraction.
    """
    if total > settings.max_extracted_bytes:
        raise PublishError(
            "archive_too_large",
            errors=[
                f"archive expands to {total} bytes; the limit is {settings.max_extracted_bytes} "
                f"({settings.max_extracted_bytes // (1024 * 1024)} MiB)"
            ],
        )


def archive_spec_bytes(data: bytes, settings: Settings) -> int:
    """What `/versions/import`'s archive unpacks to, from its member headers, for the spec budget.

    Read before the publish is queued, because that route unpacks in the worker. A parquet-only archive answers the
    whole budget, so it runs alone: it is reversed into CSVs whose size its compressed columns do not state. One
    that does not open answers 0, and the worker's own refusal says why.
    """
    buf = io.BytesIO(data)
    if zipfile.is_zipfile(buf):
        with zipfile.ZipFile(buf) as zf:
            members = [(i.filename, i.file_size) for i in zf.infolist()]
    else:
        buf.seek(0)
        try:
            with tarfile.open(fileobj=buf, mode="r:*") as tf:
                members = [(m.name, m.size) for m in tf if m.isfile()]
        except tarfile.TarError:
            return 0
    if not any(Path(name).name == SPEC_YAML for name, _ in members):
        return settings.max_inflight_spec_bytes
    return sum(size for _, size in members)


def _extract_archive(data: bytes, dest: Path, settings: Settings) -> None:
    """Safely extract a zip or tar.gz archive into `dest`.

    Guards path traversal (always did) and expansion (0.11.1). Both are checked across every member
    before anything is written, so a refusal leaves nothing behind.
    """
    buf = io.BytesIO(data)
    if zipfile.is_zipfile(buf):
        buf.seek(0)
        with zipfile.ZipFile(buf) as zf:
            root = dest.resolve()
            for member in zf.namelist():
                if not (dest / member).resolve().is_relative_to(root):
                    raise PublishError("unsafe_archive", errors=[f"path escapes archive: {member}"])
            # `file_size` is the declared uncompressed size from the central directory. A lying
            # header is not a bypass: it can only *understate* what `extractall` then writes, and
            # the transfer bound already caps how much compressed input exists to inflate.
            _reject_expansion(sum(i.file_size for i in zf.infolist()), settings)
            zf.extractall(dest)
        return
    buf.seek(0)
    try:
        with tarfile.open(fileobj=buf, mode="r:*") as tf:
            # tar has no central directory, so this walks the headers — decompressing the stream
            # without writing files. Bounded by `max_upload_bytes` on the compressed input.
            _reject_expansion(sum(m.size for m in tf.getmembers() if m.isfile()), settings)
            tf.extractall(dest, filter="data")  # 'data' filter blocks traversal/special files
    except tarfile.TarError as exc:
        raise PublishError("bad_archive", errors=[f"not a valid zip or tar.gz: {exc}"]) from exc


def _module_root(extracted: Path) -> Path:
    """Locate the directory holding the module (spec or legacy parquets) within an extraction."""
    for marker in ("module_spec.yaml", _REVERSE_MARKER):
        hits = sorted(extracted.rglob(marker))
        if hits:
            return hits[0].parent
    raise PublishError(
        "no_module_content",
        errors=["archive contains neither module_spec.yaml nor weights.parquet"],
    )


def _reverse_kwargs(display: dict | None) -> dict:
    """Filter client-supplied metadata to `reverse_module`'s accepted, non-null keys.

    `genome_build` is on this list and is not display metadata — it is the one value here that is
    inside `artifact.digest`. It reaches a compiled module through `manifest.json` and no parquet
    column, so `reverse_module` reads it from the artifact's own manifest and falls back to `GRCh38`
    for a bare parquet directory that has none. That fallback is right for the common case and
    silently wrong for a GRCh37 legacy archive: the build decides the identity key, so the recompile
    would mint `ga4gh:VA.…` ids for GRCh37 coordinates against GRCh38 accessions — an allele id
    naming a base 228 bp from the one the module meant, with a moved digest and nothing downstream
    able to notice. Passing it through gives the importer the override the compiler documents
    (`reference_examples/grch37_build/`); omitted, the manifest still wins.
    """
    allowed = ("title", "description", "report_title", "icon", "color", "genome_build")
    display = display or {}
    return {k: display[k] for k in allowed if display.get(k) is not None}
