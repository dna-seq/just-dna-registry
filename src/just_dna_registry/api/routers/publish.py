"""
Publish + yank endpoints (SPEC §8.6–§8.7, §8.9).

Publishing is the trust-bearing path: the client uploads the **spec only** as multipart form-data
(the SPEC-sanctioned MVP alternative to presigned PUT); the server validates + recompiles it,
stores the compiled version, and indexes it. Guards run in order — auth (401), namespace ownership
(403), version format (422), immutability (409) — before any compile work.
"""

import asyncio
import functools
import re
import tempfile
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Annotated, Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from just_dna_format.identity import is_valid_version
from just_dna_format.vocab import VALID_DECLARED_USE
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from just_dna_registry.api.deps import (
    Account,
    get_repo,
    get_storage,
    on_own_repo,
    rate_limit,
    refund_rate_charge,
    require_account,
    require_capability,
    settings_dep,
)
from just_dna_registry.api.routers import hints as hint_router
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect
from just_dna_registry.lowpriority import run_at_low_priority
from just_dna_registry.models.api import CheckReport, ValidationReport
from just_dna_registry.permissions import Capability
from just_dna_registry.proxy_coverage import ENRICH_PRODUCERS, proxies
from just_dna_registry.services import derived as derived_service
from just_dna_registry.services import enrich as enrich_service
from just_dna_registry.services import passes as passes_service
from just_dna_registry.services import publish as publish_service
from just_dna_registry.services import species_gate
from just_dna_registry.services.lane_checks import LaneLegs
from just_dna_registry.services.runs import PathScrubber
from just_dna_registry.services.spec_budget import Permits, Releasable, run_holding
from just_dna_registry.specfiles import REQUIRED_SPEC_FILES, SPEC_YAML
from just_dna_registry.storage.base import StorageBackend, version_key
from just_dna_registry.testdata import duplicate_scope_account
from just_dna_registry.version import VersionInfo, schema_gap_advisory

router = APIRouter(prefix="/modules", tags=["publish"])

RepoDep = Annotated[Repository, Depends(get_repo)]
StorageDep = Annotated[StorageBackend, Depends(get_storage)]
SettingsDep = Annotated[Settings, Depends(settings_dep)]
AccountDep = Annotated[Account, Depends(require_account)]


#: PublishError details that are not "your spec is unprocessable" and get their own status.
#: `duplicate_content` is a content-identity conflict (this data is already published under another
#: name) — a 409, like `version_exists`. `upload_too_large` is about the request body rather than the
#: spec inside it, which is what 413 means. Everything else, including a too-large *module* that
#: arrived in a perfectly legal body, is 422.
_PUBLISH_ERROR_STATUS: dict[str, int] = {
    "duplicate_content": status.HTTP_409_CONFLICT,
    "upload_too_large": status.HTTP_413_CONTENT_TOO_LARGE,
    # Same family as `upload_too_large` — too much payload — so the same status. Distinct name
    # because the fix is different: this one is not solved by compressing harder.
    "archive_too_large": status.HTTP_413_CONTENT_TOO_LARGE,
    # A lane this deployment has not provisioned. **Not** `enrichment_unavailable`, which means the
    # tier is not installed at all: retrying neither helps, but the remedies are different and only
    # one of them is "install the server extra". No `Retry-After` for the same reason as that one —
    # nothing changes until an operator provisions the snapshot.
    "snapshot_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
    "enrichment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


def _client_format(request: Request) -> str | None:
    """The `just-dna-format` version the caller advertised, or None if it sent none.

    Every `RegistryClient` sends this header on every request (`client.py`), and the server has
    always answered with its own on every response — but nothing read the request side until S18,
    so the pair was only ever knowable from the client's end. An empty header is the same as an
    absent one: the client sends `""` when it has no format tier installed.
    """
    return request.headers.get("X-Format-Version") or None


def _publish_http_error(
    exc: "publish_service.PublishError", client_format: str | None = None
) -> HTTPException:
    """Map a PublishError to its HTTP status and the registry's structured error body.

    `invalid_spec` — and only that code — carries `format_advisory` when the caller's format is
    newer than ours at patch grain. Keyed on the **code**, never on the text of a finding: an
    unknown column and a misspelled one produce the same sentence, so reading the errors to decide
    whether to advise would be exactly the kind of prose-matching that breaks the next time
    pydantic rewords itself. The dry-run reports carry the same note unconditionally; publish is
    where the author actually loses, so the refusal has to say it too.
    """
    if exc.detail == "version_exists":
        # The late half of the route's own check (`_COMMIT_LOCK`), so it answers in the route's exact
        # shape: a bare-string `detail`, which clients have compared with `==` since 0.1. The
        # structured body below would be the same refusal spelled differently depending on timing.
        return HTTPException(status.HTTP_409_CONFLICT, detail="version_exists")
    code = _PUBLISH_ERROR_STATUS.get(exc.detail, status.HTTP_422_UNPROCESSABLE_CONTENT)
    advisory = (
        schema_gap_advisory(VersionInfo.local().format, client_format)
        if exc.detail == "invalid_spec"
        else None
    )
    return HTTPException(
        code,
        detail={
            **({"format_advisory": advisory} if advisory else {}),
            # Spread first, so the four fixed keys win any collision and no refusal can redefine
            # the shape every client branches on.
            **exc.extra,
            "error": exc.detail,
            "errors": exc.errors,
            "warnings": exc.warnings,
            # What the server changed about the spec but accepted — dropped authority keys, a
            # coerced `module.version`. Visible on a failure too, because "we rewrote this" is
            # often the context that explains the error beside it.
            "info": exc.info,
        },
    )


async def _queue_for_enrichment(
    request: Request, settings: Settings, label: str
) -> Optional["enrich_service.EnrichmentGate"]:
    """Wait — with no deadline — for an enrichment permit no `/check` wants. `None` if none is needed.

    A publish is not a dry run, but when `enrich_offline` is false it egresses through exactly the
    same clients on exactly the same IP-scoped budget, so it has to count against the same
    process-wide occupancy. Ungated, two concurrent online publishes would double the outbound rate
    `PacingGate` exists to hold — and, because the bundle is shared, race a dataclass with no lock.

    **It queues rather than failing, and that is the deliberate difference from `/check`.** A dry run
    has someone waiting on the answer, so a full gate is a fast `503`. A publish has nobody waiting
    and an upload already spent, so `503` would mean re-uploading a module for a reason that will
    have evaporated in thirty seconds. There is therefore no cap on how long this waits, and the
    request is not subject to `enrich_timeout_seconds` either.

    Taken *conditionally*: on the default offline deployment a publish reaches nothing, so it neither
    queues nor holds a permit — serializing it behind a limit of 1 would be a throughput cost paid
    against a risk that is not present.
    """
    if not (settings.enrich_enabled and not settings.enrich_offline):
        return None
    gate = request.app.state.enrichment_gate
    await gate.acquire_idle(label=label)
    return gate


async def _run_queued(
    fn, gate: Optional["enrich_service.EnrichmentGate"], settings: Settings, /, **kwargs
):
    """Run a publish on the low-priority thread, holding `gate` until the *worker* releases it.

    The permit is released inside `fn`'s own `finally`, not here, because a client that hangs up
    mid-publish cancels the await and not the thread — releasing on this side would free the gate
    while a run is still spending against it. The one case that leaves nothing to release is the
    worker never starting at all, which is what the `RuntimeError` arm covers: `submit` raises it
    when a thread cannot be created. That would otherwise strand the permit forever, and since
    publishes now queue without a deadline, a stranded permit with a limit of 1 does not degrade
    throughput — it hangs every subsequent publish for the life of the process. A database that will not
    open is the second such case: `fn` never runs, so its `finally` does not either.
    """
    @functools.wraps(fn)
    def work(**call):
        try:
            conn = connect(settings.db_path)
        except Exception:
            if gate is not None:
                gate.release()
            raise
        with closing(conn):  # the run's own: a client that hangs up closes the request's, and this goes on
            return fn(repo=Repository(conn), gate=gate, **call)

    try:
        return await run_at_low_priority(work, settings.publish_nice, **kwargs)
    except RuntimeError:
        if gate is not None:
            gate.release()
        raise


async def _queue_publish(
    request: Request, settings: Settings, label: str, unpacked_bytes: int
) -> Permits:
    """Wait for both things a publish may need: an enrichment permit and room in the spec budget.

    Never waits for one while holding the other. Kept while waiting for room, the enrichment permit would turn every
    `/check` away for the length of somebody's large validation; kept while queued for enrichment, the room would
    turn every large dry run away for the length of the queue. So room is asked for without blocking once the
    permit is in hand, and when there is none the permit goes back first.
    """
    budget = request.app.state.spec_budget
    while True:
        gate = await _queue_for_enrichment(request, settings, label)
        lease = budget.try_acquire(unpacked_bytes)
        if lease is not None:
            return Permits(gate, lease)
        if gate is not None:
            gate.release()
        await budget.wait_for_room(unpacked_bytes, label=label)


def admit_dry_run(request: Request, uploads: dict[str, bytes]) -> Releasable:
    """Room in the spec budget for a caller who is waiting, or `503 spec_memory_busy` with the token handed back."""
    budget = request.app.state.spec_budget
    size = sum(len(data) for data in uploads.values())
    lease = budget.try_acquire(size)
    if lease is None:
        refund_rate_charge(request)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "spec_memory_busy",
                "errors": [
                    f"this spec is {size:,} bytes unpacked and other large specs are being read right now; "
                    f"nothing is wrong with it, send it again in a minute"
                ],
            },
            headers={"Retry-After": "60"},
        )
    return lease


async def refuse_other_species(
    request: Request, uploads: dict[str, bytes], asked: Mapping[str, tuple[str, ...]]
) -> None:
    """`422 species_mismatch` for a pass in `asked` that cannot answer for the module's organism, or `422 species_unstated`
    whatever was asked, before a live leg is charged or the enrichment permit taken; the route's token goes back. Parsed
    off the event loop, inside the spec budget."""
    if not enrich_service.enricher_available():
        return
    try:
        await run_holding(admit_dry_run(request, uploads), species_gate.refuse_other_species, uploads, asked)
    except publish_service.PublishError:
        refund_rate_charge(request)
        raise


class YankRequest(BaseModel):
    yanked: bool = True


class ChangelogPatch(BaseModel):
    changelog: str
    append: bool = False  # append to the existing changelog instead of replacing it


@router.post(
    "/{namespace}/{name}/versions",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("publish"))],
)
async def publish(
    request: Request,
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: Annotated[str, Form()],
    files: Annotated[list[UploadFile], File()] = [],  # noqa: B006 — FastAPI default, never mutated
    archive: Annotated[UploadFile | None, File()] = None,
    changelog: Annotated[str, Form()] = "",
    allow_test_data: Annotated[bool, Form()] = False,
) -> dict:
    """Publish a new version: validate + server-side recompile the uploaded spec, then index it.

    **Both wire forms since 0.27**: loose `files` parts, or one `archive` (`.tar.gz` / `.zip`). Every
    member of the archive is carried, logo and logs included, exactly as the loose parts are. Until
    0.27 this was the one spec route with only the raw form, so a spec over the transfer bound had to
    go through `/versions/import`, which is how a caller came to publish three panels without the
    logo their spec directory held (S25).

    **Publishing runs as the low-priority lane, and has no deadline.** On a deployment that enriches
    online it queues for the same process-wide permit `/check` uses, waits as long as it takes, and
    defers to interactive demand rather than racing it. While queued it costs an event-loop task and
    no threadpool worker; while running it holds a thread of its own, niced, so the compile yields
    CPU to everything else. So this request can legitimately stay open for minutes — put the publish
    client's timeout, and any reverse proxy's, well above `enrich_max_variants / 20 * 6s`.

    On the default offline deployment none of that applies: the publish reaches nothing, takes no
    permit, and runs straight through.

    The answer is the published manifest with `publish_notes` beside it (0.45, `PublishedManifest`): what this run
    rewrote, found and could not check. The stored `manifest.json` never holds it.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    if not is_valid_version(version):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="invalid_version")
    if repo.version_exists(namespace, name, version):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="version_exists")

    try:
        uploads = await _preflight_uploads(files, archive, settings, spec_only=False)
        # Awaited in the coroutine so a queue of publishes cannot exhaust the threadpool that
        # `/check` needs; released by the worker's own `finally` inside `publish_version`.
        gate = await _queue_publish(
            request, settings, f"publish {namespace}/{name}@{version}", sum(map(len, uploads.values()))
        )
        # enrich + compile are heavy (seconds→minutes for large modules, and the enricher blocks on
        # I/O), so they go off the event loop — onto a dedicated niced thread rather than the shared
        # pool, because a nice value cannot be lowered again and a reused worker could never recover
        # from one. See `lowpriority.run_at_low_priority`.
        notes: list[str] = []
        manifest = await _run_queued(
            publish_service.publish_version,
            gate,
            settings,
            storage=storage,
            namespace=namespace,
            name=name,
            version=version,
            changelog=changelog,
            owner=account.name,
            published_by=account.id,
            files=uploads,
            settings=settings,
            allow_test_data=allow_test_data,
            notes_out=notes,
        )
    except publish_service.PublishError as exc:
        raise _publish_http_error(exc, _client_format(request)) from exc
    return manifest.model_dump() | {"publish_notes": [*map(PathScrubber(settings), notes)]}


@router.post(
    "/{namespace}/{name}/versions/import",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("publish"))],
)
async def import_archive(
    request: Request,
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: Annotated[str, Form()],
    archive: Annotated[UploadFile, File()],
    changelog: Annotated[str, Form()] = "",
    allow_test_data: Annotated[bool, Form()] = False,
    title: Annotated[str | None, Form()] = None,
    description: Annotated[str | None, Form()] = None,
    report_title: Annotated[str | None, Form()] = None,
    icon: Annotated[str | None, Form()] = None,
    color: Annotated[str | None, Form()] = None,
    genome_build: Annotated[str | None, Form()] = None,
) -> dict:
    """Publish from a zip/tar.gz archive (in-house packaging / legacy import).

    A spec archive is recompiled directly; a legacy parquet-only archive is reverse-engineered
    with the client-supplied display metadata, then recompiled. Same guards as `publish`.

    **`genome_build` is display metadata's opposite and the form field exists for that reason.**
    Everything else here is out of `artifact.digest`; the build is *in* it, because it decides the
    identity key — `variant_key` is a `ga4gh:VA.…` minted against the assembly's refget accession,
    so reversing a GRCh37 module as GRCh38 mints ids naming a base the module never carried. The
    build lives in no parquet column, so `reverse_module` recovers it from the archive's own
    `manifest.json` and falls back to the format's `GRCh38` default when there is none. Pass this
    only for a bare parquet archive that carries no manifest and is not GRCh38; an explicit value
    always wins.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    if not is_valid_version(version):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="invalid_version")
    if repo.version_exists(namespace, name, version):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="version_exists")

    # Bounded before the read, from the spooled part's size, so an oversized archive is rejected
    # without ever being held in memory. (Its *contents* are separately guarded against traversal by
    # `_extract_archive`, which the multipart path lacked until 0.11.)
    if (archive.size or 0) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error": "upload_too_large",
                "errors": [
                    f"{archive.size} bytes uploaded; the limit is {settings.max_upload_bytes}"
                ],
                "warnings": [],
                "info": [],
            },
        )
    data = await archive.read()
    try:
        unpacked = await run_in_threadpool(publish_service.archive_spec_bytes, data, settings)
        gate = await _queue_publish(request, settings, f"import {namespace}/{name}@{version}", unpacked)
        manifest = await _run_queued(
            publish_service.import_archive,
            gate,
            settings,
            storage=storage,
            namespace=namespace,
            name=name,
            version=version,
            changelog=changelog,
            owner=account.name,
            published_by=account.id,
            archive=data,
            display={
                "title": title,
                "description": description,
                "report_title": report_title,
                "icon": icon,
                "color": color,
                "genome_build": genome_build,
            },
            settings=settings,
            allow_test_data=allow_test_data,
        )
    except publish_service.PublishError as exc:
        raise _publish_http_error(exc, _client_format(request)) from exc
    return manifest.model_dump() | {"publish_notes": [*map(PathScrubber(settings), manifest.publish_notes or [])]}


# ── Pre-flight: the publish dry run (0.11) ────────────────────────────────────
#
# Both live under `{namespace}/{name}` even though nothing is published yet, and the module need not
# exist. The alternative — a bare `POST /api/v1/validate` — reads cleaner and answers a strictly
# weaker question: three of the four common publish rejections are namespace-scoped (`403`,
# `409 duplicate_content`, `422 name_mismatch`), so a path with no namespace would be systematically
# optimistic about exactly the thing these endpoints exist to predict. `{name}` is the name you
# intend to publish under; a mismatch against the spec's own `module.name` comes back as a finding.
#
# Both grade findings under `strict=true` by DEFAULT, contradicting the compiler's own default on
# purpose: a dry run whose default disagrees with the publish it is predicting is a trap.


async def _preflight_uploads(
    files: list[UploadFile], archive: UploadFile | None, settings: Settings, *, spec_only: bool = True
) -> dict[str, bytes]:
    """Accept a spec as loose multipart parts **or** as one compressed archive, and return the same
    `{name: bytes}` either way.

    The archive form is why this exists. `/versions/import` has always taken one, so a 180 MiB spec
    could be published as a 10 MiB `.tar.gz` — but the dry runs took only raw parts, which the
    transfer bound refuses at that size. The rehearsal has to accept whatever the publish accepts or
    it is not a rehearsal.

    Publish itself takes it since 0.27, with `spec_only=False`, because a publish stores what it is
    sent and the dry runs only read the spec (see `collect_archive`).
    """
    named = [f for f in files if f.filename]
    if archive is not None and archive.filename and named:
        raise publish_service.PublishError(
            "ambiguous_upload",
            errors=["send either `files` or `archive`, not both"],
        )
    if archive is not None and archive.filename:
        uploads = await publish_service.collect_archive(archive, settings, spec_only=spec_only)
    else:
        uploads = await publish_service.collect_uploads(files, settings)
    if not any(f in uploads for f in REQUIRED_SPEC_FILES):
        raise publish_service.PublishError(
            "missing_spec_files", errors=[f"missing: {f}" for f in REQUIRED_SPEC_FILES]
        )
    return uploads


def _preflight_spec_dir(uploads: dict[str, bytes], tmp: str) -> Path:
    """Materialize an upload into a spec directory. Names are already containment-checked."""
    spec_dir = Path(tmp) / "spec"
    for rel, data in uploads.items():
        dest = spec_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return spec_dir


@router.post(
    "/{namespace}/{name}/validate",
    response_model=ValidationReport,
    dependencies=[Depends(rate_limit("validate"))],
)
async def validate_spec_endpoint(
    request: Request,
    repo: RepoDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    # Not a shared-mutable-default bug: FastAPI rebinds this per request and nothing here mutates
    # it — the list is only iterated. Same exemption as B008 above, one rule along.
    files: Annotated[list[UploadFile], File()] = [],  # noqa: B006 — FastAPI default, never mutated
    archive: Annotated[UploadFile | None, File()] = None,
    strict: bool = Query(True, description="Grade findings under the mode publish compiles in"),
) -> ValidationReport:
    """Validate a spec server-side without publishing it. Writes nothing; the module need not exist.

    Send the spec as loose `files` parts or as a single `archive` (`.tar.gz` / `.zip`), exactly as
    `/versions/import` takes one. A spec too large to send raw is still rehearsable compressed.

    Offline and fast: no network, no compile, no artifact. Alongside the findings it returns the
    spec's content signature and any versions already built from identical data, so a publisher sees
    a `409 duplicate_content` coming before uploading again.

    A spec that would be rejected still comes back **200** — `valid: false` with the reasons. Only a
    request we cannot assemble a spec directory from is a 4xx.

    `would_publish_module_level` composes the publish gates that do not scale with the variant
    count into the one field a CI job can branch on here. It has no ceiling and costs no egress,
    which is what makes it the answer for a panel too large to check online. It is deliberately not
    called `would_publish`: this endpoint never runs the network tier, so a `true` means nothing
    module-level blocks a publish, not that one would succeed.

    Requires `PUBLISH` on `{namespace}`: it writes nothing, but it runs the real compiler over
    arbitrary uploaded CSVs, which is the same server CPU a publish spends.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    client_format = _client_format(request)
    try:
        uploads = await _preflight_uploads(files, archive, settings)
        return await run_holding(
            admit_dry_run(request, uploads), on_own_repo(settings, _validate_worker),
            settings, uploads, namespace, name, account.id, strict, client_format,
        )
    except publish_service.PublishError as exc:
        raise _publish_http_error(exc, client_format) from exc


def _validate_worker(
    settings: Settings, uploads: dict[str, bytes],
    namespace: str, name: str, publisher: int, strict: bool, client_format: str | None = None,
    *, repo: Repository,
) -> ValidationReport:
    """`namespace` and `publisher` reach the dedup pre-check here so it carves out the same module (S10) and
    counts the same accounts (S42) as the publish gate. The two disagreed each time one was not threaded down."""
    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = _preflight_spec_dir(uploads, tmp)
        normalization = publish_service.normalize_spec(spec_dir)
        report = enrich_service.validation_report(
            spec_dir, repo, namespace, name, strict,
            scope_account=duplicate_scope_account(settings, publisher),
            ba1_threshold=settings.ba1_threshold,
            normalized=normalization.info, extra_warnings=normalization.warnings,
            client_format=client_format,
        )
        if settings.enrich_enabled and enrich_service.enricher_available():
            # A publish enriches, and `enrich` refuses an animal's assembly with no species stated: about the module, not
            # its rows, so this field has to say it (0.45). `valid` stays the format's own verdict.
            try:
                species_gate.refuse_other_species(uploads, {})
            except publish_service.PublishError as refused:
                report.would_publish_module_level = False
                report.warnings.extend(f"a publish refuses this module ({refused.detail}): {why}" for why in refused.errors)
        return report


@router.post(
    "/{namespace}/{name}/check",
    response_model=CheckReport,
    dependencies=[Depends(rate_limit("enrich"))],
)
async def check_spec(
    request: Request,
    repo: RepoDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    # Not a shared-mutable-default bug: FastAPI rebinds this per request and nothing here mutates
    # it — the list is only iterated. Same exemption as B008 above, one rule along.
    files: Annotated[list[UploadFile], File()] = [],  # noqa: B006 — FastAPI default, never mutated
    archive: Annotated[UploadFile | None, File()] = None,
    strict: bool = Query(True, description="Grade findings under the mode publish compiles in"),
    offline: bool = Query(False, description="Clamp to the server's local caches; zero egress"),
    frequencies: bool = Query(False, description="gnomAD frequencies — online only, ~6s/20 variants"),
    literature: bool = Query(False, description="PubMed/EuropePMC/Crossref citation check — online"),
    identifiers: bool = Query(
        False, description="trait_efo_id vs OLS4 and gene vs HGNC — online, no snapshot exists"
    ),
    acmg: bool = Query(False, description="Authored acmg_sf flags vs the ACMG SF list"),
    pgx: bool = Query(False, description="function_status vs PharmVar/CPIC/ClinPGx/ClinGen"),
    repeat_bands: bool = Query(False, description="repeat_alleles.csv bands vs STRchive (snapshot)"),
    drug_labels: bool = Query(
        False, description="PGx claims vs regulators' drug labels (snapshot; ClinPGx's terms, so needs declared_use)"
    ),
    variant_impact: bool = Query(False, description="variants vs AlphaGenome's AVI scores (snapshot)"),
    impact_threshold: float | None = Query(
        None, ge=0, description="PHRED cut for variant_impact: names the variants whose score sits too close to it to decide"
    ),
    litvar: bool = Query(False, description="Papers per locus in NCBI's LitVar, by tier (online)"),
    declared_use: str | None = Query(
        None,
        description=(
            "unstated | non_commercial | commercial. PharmVar and ClinPGx forbid a sale: on `unstated` (the "
            "server default) each is skipped rather than queried, and `commercial` is refused where either would "
            "be asked. CPIC's curation and ClinGen are CC0. Defaults to the deployment's `REGISTRY_DECLARED_USE`."
        ),
    ),
) -> CheckReport:
    """The full publish dry run: validation plus what the network tier finds.

    Takes the spec as loose `files` parts or as a single compressed `archive`, the same two forms
    the publish routes take — a spec that only fits the wire compressed is still rehearsable.

    Checks nothing can catch offline — an authored reference allele against the actual genome, a
    `clin_sig` against ClinVar, an rsID dbSNP has merged away, GA4GH allele identity coverage — and
    returns `would_publish`, which is the single field a CI job should branch on.

    **Expensive, and the cost is the operator's.** gnomAD is paced at roughly six seconds per twenty
    variants, so this can legitimately take minutes; it is the tightest rate bucket in the service
    and is additionally capped to `enrich_max_concurrency` runs process-wide.

    `enrich_max_variants` bounds that pacing, so it bounds **online** runs only: `?offline=true` has
    no ceiling, because it issues no request for a ceiling to bound. Above it an online run is
    `422 too_many_variants`, and that body carries the `validation` report plus
    `would_publish_module_level` — the half the server had already computed before refusing, so the
    refusal still answers what it can rather than binning it.

    The enricher always runs in `best_effort`, whatever `?strict=` says: strict enrichment *raises*,
    and an endpoint whose purpose is to report cannot run in a mode that refuses to finish. `strict`
    grades the validation findings and decides whether unresolved positions count against
    `would_publish`.

    `?identifiers=true` adds trait-CURIE (OLS4) and gene-symbol (HGNC) currency — the generalization
    of "is the source stale?" from datasets to identifiers, since an EFO retirement or an HGNC rename
    leaves a module well-formed and quietly out of date. Neither registry publishes a snapshot, so
    offline the pass reports that nothing was asked rather than that nothing was found. It never
    moves `would_publish`: a publish does not run it, so a finding predicts nothing about one.

    `?pgx=true` adds the PGx-family cross-checks. They are gated by `declared_use`, a third axis
    orthogonal to strict/offline: PharmVar and ClinPGx are CC BY-SA *plus* a no-sale clause, so on
    `unstated` each is **skipped with a reason** rather than queried: the registry will not declare a
    purpose on your behalf. CPIC's curation and ClinGen are CC0 and run without one. Pass
    `non_commercial` to run all four; `commercial` is a direct contradiction wherever one of the first
    two would be asked and comes back `422 license_refused` having fetched nothing.

    `503 enrichment_unavailable` when the network tier cannot run **at all** — today that means
    `just-dna-enricher` is not installed on this server. Deliberately without `Retry-After`:
    retrying does not help until an operator changes the deployment. A *missing snapshot* is not
    this. It degrades per pass, with the reason in `enrichment.notes`, because an online run
    resolves through live Ensembl without one and a 503 there would refuse the one configuration
    that works.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    gate = request.app.state.enrichment_gate
    client_format = _client_format(request)
    try:
        # Checked here rather than left to the enricher. `declared_use` decides whether a source
        # that forbids sale is queried at all, so an unrecognized spelling must never fall through
        # to something that reads as "not commercial, then" — `non-commercial` (the enricher CLI's
        # hyphenated user-facing spelling) is the likely typo, and the vocabulary member is
        # `non_commercial`.
        if declared_use is not None and declared_use not in VALID_DECLARED_USE:
            raise publish_service.PublishError(
                "invalid_declared_use",
                errors=[
                    f"declared_use must be one of {sorted(VALID_DECLARED_USE)}, got "
                    f"{declared_use!r}"
                ],
            )
        uploads = await _preflight_uploads(files, archive, settings)
        chosen = {
            "frequencies": frequencies, "literature": literature, "identifiers": identifiers, "acmg": acmg, "pgx": pgx,
            "repeat_bands": repeat_bands, "drug_labels": drug_labels, "variant_impact": variant_impact, "litvar": litvar,
        }
        await refuse_other_species(
            request, uploads, {name: fns for name, fns in species_gate.CHECK_PASSES.items() if chosen[name]}
        )

        # Acquired here, in the coroutine, so queued callers do not each occupy an anyio worker and
        # exhaust the threadpool; released by the worker's own `finally`, because a run that blows
        # the timeout below keeps its thread (Python cannot kill one) and must keep counting.
        if not gate.try_acquire():
            # The gate refused before anything ran, so the `enrich` token the route dependency
            # spent priced nothing — hand it back. `Retry-After` stays a flat 60: the gate has no
            # refill to compute from, only a run in flight of unknown length.
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="enrichment_busy",
                headers={"Retry-After": "60"},
            )
        try:
            permits = Permits(gate, admit_dry_run(request, uploads))
        except HTTPException:
            gate.release()
            raise
        try:
            return await asyncio.wait_for(
                run_holding(
                    permits, on_own_repo(settings, enrich_service.dry_run),
                    settings=settings, uploads=uploads,
                    namespace=namespace, name=name, publisher=account.id, strict=strict,
                    offline=offline, frequencies=frequencies, literature=literature,
                    identifiers=identifiers, acmg=acmg, pgx=pgx,
                    declared_use=declared_use or settings.declared_use,
                    client_format=client_format,
                    legs=LaneLegs(
                        repeat_bands=repeat_bands, drug_labels=drug_labels, variant_impact=variant_impact,
                        impact_threshold=impact_threshold, litvar=litvar, caller_use=declared_use or "unstated",
                    ),
                ),
                timeout=settings.enrich_timeout_seconds,
            )
        except TimeoutError as exc:
            # Frees the client and the connection. It does NOT stop the work: the worker runs to
            # completion and only then releases its gate permit, which is why occupancy stays honest.
            raise HTTPException(
                status.HTTP_504_GATEWAY_TIMEOUT, detail="enrichment_timeout"
            ) from exc
    except enrich_service.EnrichmentUnavailable as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "enrichment_unavailable",
                "missing": exc.missing,
                "errors": [str(exc)],
            },
        ) from exc
    except publish_service.PublishError as exc:
        raise _publish_http_error(exc, client_format) from exc


@router.post(
    "/{namespace}/{name}/derived",
    dependencies=[
        Depends(rate_limit("enrich")),
        Depends(proxies(producers=ENRICH_PRODUCERS + passes_service.served_producers())),
    ],
    responses={200: {"content": {"application/gzip": {}}, "description": "The derived tables"}},
    summary="Enrich a spec and return its derived tables",
)
async def derived_tables(
    request: Request,
    repo: RepoDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    files: Annotated[list[UploadFile], File()] = [],  # noqa: B006 — FastAPI default, never mutated
    archive: Annotated[UploadFile | None, File()] = None,
    passes: Annotated[list[str], Query()] = [],  # noqa: B006 — FastAPI default, never mutated
    offline: bool = True,
    gene: str | None = None,
    chrom: str | None = None,
    start: int | None = None,
    end: int | None = None,
    plan_only: bool = False,
    study: Annotated[list[str], Query()] = [],  # noqa: B006 — FastAPI default, never mutated
) -> Response:
    """Run the network tier over an uploaded spec and hand back `derived/` as a `.tar.gz`.

    **`passes=` (repeatable, 0.30) runs upstream's other derived-table passes too**, by their upstream
    command names (`opentargets enrich`, `assertions`, `gene-metrics`, ...), after `enrich`, each on its
    own; `check.json`'s `passes` says what each did. `offline=true` (the default) answers from this
    box's snapshots only; a pass's live leg needs `offline=false`, and so do the positions of an animal module's
    rsIDs, which only live Ensembl knows (0.44: `enrichment.species_link` in `check.json` says what was asked). `alphagenome expression` scores one
    gene interval (`gene`, `chrom`, `start`, `end`, inclusive, at most `proxy_alphagenome_max_bp` bases) on the
    operator's AlphaGenome key, only where `REGISTRY_PROXY_ALPHAGENOME` is on. `plan_only=true` (0.42) says
    what that pass would cost and asks the Atlas nothing: free, any interval size, offline or not. It is
    refused without that pass, because the others have no plan to give.

    `gwas-summary-stats` (0.44) records what the GWAS Catalog studies named with `study` (repeatable, `GCST...`)
    measured for this module's variants, null results included. Live only, and bounded: so many studies, and studies
    times variants, per request (`422 summary_stats_too_large` says both limits).

    **The one thing a client without the snapshot caches cannot make for itself.** The compiler never
    fetches, so `resolution.csv` is what places rsID-authored rows onto coordinates and it has to
    travel with a spec for that spec to compile anywhere else. Producing it needs the Ensembl and
    ClinVar snapshots — tens of gigabytes across the lane set — which this box has and
    an author's laptop does not. `GET /caches` says which of them this deployment actually holds.

    Both wire forms, like every spec route: loose `files=` parts or one `archive=`. The response is a
    producer and has one form; the both-forms rule is about uploads.

    Runs what a **publish** runs — `normalize_spec` then `enrich_spec` — and deliberately not what
    `/check` runs: the opt-in check passes are egress spent producing a verdict, and a caller asking
    for the tree did not ask for one. Use `/check` when you want the verdict; the two share the
    normalize-then-enrich order so they cannot disagree about the spec they are describing.

    `check.json` travels at the archive root with the validation report and a SHA-256 per member.
    Those digests let a caller verify what arrived; they are not an attestation, because there is no
    manifest before a compile. Attestation is the publish's.

    Same gate lane as `/check` — `503 enrichment_busy` on a full gate, `504 enrichment_timeout` past
    `enrich_timeout_seconds` — because the cost to this deployment is the same. A spec too broken to
    enrich is a `422` carrying the `ValidationResult` errors rather than a `200` with an empty
    archive: this route's contract is to produce, not to report.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    unknown = sorted(set(passes) - set(passes_service.SERVED_PASSES))
    if unknown:
        refund_rate_charge(request)
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "unknown_pass",
                "errors": [f"not a pass this server runs: {', '.join(unknown)}"],
                "served": list(passes_service.SERVED_PASSES),
            },
        )
    if plan_only and "alphagenome expression" not in passes:
        refund_rate_charge(request)
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": "plan_needs_expression", "errors": [
                "`plan_only` plans the `alphagenome expression` pass; ask for it with `passes=`"
            ]},
        )
    if study or "gwas-summary-stats" in passes:
        studies = list(dict.fromkeys(s.strip() for s in study))
        bad = [s for s in studies if not re.fullmatch(r"GCST[0-9]+", s)]
        refusal = (
            "`study` is read by the `gwas-summary-stats` pass; ask for it with `passes=`"
            if "gwas-summary-stats" not in passes
            else "`gwas-summary-stats` reads named studies: give `study` (repeatable), a GWAS Catalog accession such as GCST90448601"
            if not studies
            else f"not a GWAS Catalog study accession: {', '.join(bad)}" if bad else None
        )
        if refusal:
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"error": "summary_stats_needs_studies", "errors": [refusal]}
            )
        study = studies
    interval = None
    if "alphagenome expression" in passes:
        if None in (gene, chrom, start, end):
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": "expression_needs_interval", "errors": [
                    "`alphagenome expression` scores one gene interval: give gene, chrom, start and end"
                ]},
            )
        interval = passes_service.ExpressionInterval(gene, chrom, start, end, plan_only)
        if interval.bases < 1:
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": "expression_needs_interval", "errors": [
                    f"`end` ({end}) is before `start` ({start}); both ends are in the interval, so one base has them equal"
                ]},
            )
        if interval.bases > settings.proxy_alphagenome_max_bp and not plan_only:
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": passes_service.INTERVAL_TOO_LARGE, "errors": [
                    f"{interval.bases:,} bp, both ends counted; this server scores at most {settings.proxy_alphagenome_max_bp:,} "
                    f"bp per request (a gene with its flanks is ~50 minutes of Atlas time). Split the "
                    f"interval, or run just-dna-enricher's `alphagenome expression` on your own key."
                ]},
            )
    gate = request.app.state.enrichment_gate
    client_format = _client_format(request)
    try:
        uploads = await _preflight_uploads(files, archive, settings)
        await refuse_other_species(request, uploads, species_gate.derived_passes(passes) if passes else {})
        # What the live legs are sized from (0.44): read once, only for a request that has one of these two.
        online = not offline and enrich_service.enricher_available()
        animal = online and await run_in_threadpool(species_gate.enrich_declines, uploads[SPEC_YAML])
        subjects = await run_in_threadpool(passes_service.spec_subjects, uploads) if animal or (online and study) else []
        lookups = len(subjects) * len(study)
        most, limit = settings.gwas_summary_stats_max_studies, settings.gwas_summary_stats_max_lookups
        if online and study and (len(study) > most or lookups > limit):
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": "summary_stats_too_large", "errors": [
                    f"{len(study)} study(ies) and {lookups} lookups (studies times this module's variants); this server "
                    f"reads at most {most} studies and {limit} lookups per request. Ask for fewer studies at a time, or run "
                    f"just-dna-enricher's `gwas-summary-stats` yourself."
                ]},
            )
        # An animal's rsIDs are placed by live Ensembl alone, inside `enrich` rather than a pass (RM683).
        asked = len({s.rsid for s in subjects if s.rsid and s.chrom is None}) if animal else 0
        if asked > settings.enrich_max_variants:
            refund_rate_charge(request)
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"error": "too_many_variants", "errors": [
                    f"{asked} rsID(s) to place through live Ensembl exceeds the limit of {settings.enrich_max_variants} per "
                    f"request. Author positions for some, or run just-dna-enricher's `enrich` yourself."
                ]},
            )
        # A live leg is charged per upstream before it runs (0.30), as `/hint/*` is: a caller past their
        # allowance learns it before the work, from the same ledger and the same 429.
        charges: dict[str, int] = {}
        if passes and not offline:
            spending = [p for p in passes if not (plan_only and p == "alphagenome expression")]
            charges = passes_service.estimate_charges(uploads, spending, settings, study, lookups)
        if asked:
            charges["ensembl"] = charges.get("ensembl", 0) + asked
        if charges:
            await hint_router.meter(request, settings, charges)
        if not gate.try_acquire():
            # The gate refused before anything ran, so the `enrich` token the route dependency
            # spent priced nothing — hand it back, and the upstream units with it. `Retry-After` stays a flat 60: the gate has no
            # refill to compute from, only a run in flight of unknown length.
            refund_rate_charge(request)
            hint_router.refund_meter(request, charges)
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="enrichment_busy",
                headers={"Retry-After": "60"},
            )
        try:
            permits = Permits(gate, admit_dry_run(request, uploads))
        except HTTPException:
            gate.release()
            hint_router.refund_meter(request, charges)
            raise
        run_limit = passes_service.RunLimit.within(settings.enrich_timeout_seconds)
        try:
            built = await asyncio.wait_for(
                run_holding(
                    permits, on_own_repo(settings, derived_service.build_derived_tree),
                    settings=settings, uploads=uploads,
                    namespace=namespace, name=name, publisher=account.id,
                    client_format=client_format, passes=passes, offline=offline,
                    interval=interval, studies=study, limit=run_limit,
                ),
                timeout=settings.enrich_timeout_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(
                status.HTTP_504_GATEWAY_TIMEOUT, detail="enrichment_timeout"
            ) from exc
        finally:
            run_limit.stop.set()  # timed out or hung up, the worker's thread goes on until told
    except enrich_service.EnrichmentUnavailable as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "enrichment_unavailable",
                "missing": exc.missing,
                "errors": [str(exc)],
            },
        ) from exc
    except publish_service.PublishError as exc:
        raise _publish_http_error(exc, client_format) from exc

    return Response(
        content=built.archive,
        media_type="application/gzip",
        headers={"Content-Disposition": f'attachment; filename="{built.filename}"'},
    )


@router.patch("/{namespace}/{name}/versions/{version}")
def amend_changelog(
    repo: RepoDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: str,
    body: ChangelogPatch,
) -> dict:
    """Amend a published version's changelog. Metadata only — the artifact/digest are immutable
    and untouched. Requires amend rights (own version for a member; any for admin+). `append=true`
    adds to the existing changelog."""
    require_capability(
        repo, account, namespace, Capability.AMEND_ANY,
        resource_author=repo.version_author(namespace, name, version),
    )
    current = repo.get_version_changelog(namespace, name, version)
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="version_not_found")
    changelog = f"{current}\n{body.changelog}" if (body.append and current) else body.changelog
    repo.set_version_changelog(namespace, name, version, changelog)
    return {"namespace": namespace, "name": name, "version": version, "changelog": changelog}


@router.post("/{namespace}/{name}/versions/{version}/logo")
async def amend_logo(
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: str,
    logo: Annotated[UploadFile, File()],
) -> dict:
    """Replace a published version's logo (png/jpg/jpeg). Requires amend rights (own version for a
    member; any for admin+). Out-of-digest metadata: the artifact/digest — and any signature over
    it — stay immutable, so no version bump is needed."""
    require_capability(
        repo, account, namespace, Capability.AMEND_ANY,
        resource_author=repo.version_author(namespace, name, version),
    )
    # Bounded before the read, as the archive is (S50): this part was read whole whatever its size.
    if (logo.size or 0) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error": "upload_too_large",
                "errors": [f"{logo.size} bytes uploaded; the limit is {settings.max_upload_bytes}"],
                "warnings": [],
                "info": [],
            },
        )
    data = await logo.read()
    try:
        manifest = await run_in_threadpool(
            on_own_repo(settings, publish_service.amend_logo),
            storage=storage,
            namespace=namespace,
            name=name,
            version=version,
            filename=logo.filename or "",
            data=data,
        )
    except publish_service.PublishError as exc:
        code = (
            status.HTTP_404_NOT_FOUND
            if exc.detail == "version_not_found"
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        raise HTTPException(code, detail={"error": exc.detail, "errors": exc.errors}) from exc
    return {
        "namespace": namespace, "name": name, "version": version,
        "logo": manifest.logo.model_dump() if manifest.logo else None,
    }


class ShortDescriptionRequest(BaseModel):
    """Body for `PATCH /modules/{ns}/{name}/short-description`."""

    short_description: str | None = Field(
        default=None,
        description=(
            "The card subtitle to show instead of the authored `module.description`, at most "
            "240 characters and one line. `null` **clears** the override and the card falls back to "
            "the authored subtitle; `\"\"` sets a deliberately blank one. Two different requests, "
            "and they stay two"
        ),
    )


@router.patch("/{namespace}/{name}/short-description")
async def set_short_description(
    repo: RepoDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    body: ShortDescriptionRequest,
) -> dict:
    """Set or clear the registry-held subtitle a listing shows for this module (format 0.7, RM133).

    **Module-level, and out of the module's identity entirely.** `module.description` remains the
    authored subtitle and a module with no override shows it unchanged; this is held beside the
    module, so amending it leaves `module_spec.yaml`'s bytes and therefore `manifest.inputs`,
    `content_signature` and the global `409 duplicate_content` claim untouched. That is the whole
    reason it is a registry field rather than a spec key: rewording a subtitle must never spend a
    version number, and under this catalog's rules a spent one is spent permanently.

    Not per version, and not `POST .../versions/{v}/...` like the readme and the logo: those describe
    an artifact, and this describes the module a search finds. A subtitle that differed by version
    would be a card whose text changed when a patch was published.

    Requires **publish** rights on the namespace — the same people who put the module here own how it
    is described. A `PATCH` rather than a `POST` because it edits one field of an existing resource
    and is idempotent, and a JSON body rather than a file part because it is one short line.
    """
    require_capability(repo, account, namespace, Capability.PUBLISH)
    try:
        text = await run_in_threadpool(
            on_own_repo(settings, publish_service.set_short_description),
            namespace=namespace,
            name=name,
            text=body.short_description,
        )
    except publish_service.PublishError as exc:
        code = (
            status.HTTP_404_NOT_FOUND
            if exc.detail == "module_not_found"
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        raise HTTPException(code, detail={"error": exc.detail, "errors": exc.errors}) from exc
    return {"namespace": namespace, "name": name, "short_description": text}


@router.post("/{namespace}/{name}/versions/{version}/readme")
async def amend_readme(
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: str,
    readme: Annotated[UploadFile, File()],
) -> dict:
    """Replace a published version's readme — the prose on the module's card (S5).

    Requires amend rights (own version for a member; any for admin+). Out-of-digest metadata, like
    the logo and the changelog: the artifact, its digest and any signature over it stay immutable,
    so no version bump is needed. That matters more here than for a logo — a readme is where a
    module says what it is *not*, and a badly phrased caveat must be fixable without burning a
    version number and a `content_hash` that `yank` would not release.

    Sent as a file part rather than a JSON string: a readme is a document with newlines and non-ASCII
    prose, and this is the same shape publish accepts it in.
    """
    require_capability(
        repo, account, namespace, Capability.AMEND_ANY,
        resource_author=repo.version_author(namespace, name, version),
    )
    raw = await readme.read()
    try:
        text = await run_in_threadpool(
            on_own_repo(settings, publish_service.amend_readme),
            storage=storage,
            namespace=namespace,
            name=name,
            version=version,
            text=raw.decode("utf-8", errors="replace"),
        )
    except publish_service.PublishError as exc:
        code = (
            status.HTTP_404_NOT_FOUND
            if exc.detail == "version_not_found"
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        raise HTTPException(code, detail={"error": exc.detail, "errors": exc.errors}) from exc
    return {"namespace": namespace, "name": name, "version": version, "readme": text}


@router.post("/{namespace}/{name}/versions/{version}/yank")
def yank(
    repo: RepoDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: str,
    body: YankRequest | None = None,
) -> dict:
    """Set (or clear) the yanked flag on a version. Reversible, so it's own-scoped for a member
    (yank your own versions) and any for admin+."""
    require_capability(
        repo, account, namespace, Capability.YANK_ANY,
        resource_author=repo.version_author(namespace, name, version),
    )
    yanked = body.yanked if body is not None else True
    if not repo.set_yanked(namespace, name, version, yanked):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="version_not_found")
    return {"namespace": namespace, "name": name, "version": version, "yanked": yanked}


# ── The polygon's delete verb (0.12) ──────────────────────────────────────────
#
# Mounted only when `mode == "test"` — see `api/app.py`. On production the verb is refused by the router
# rather than by a handler (`405 Method Not Allowed`: the paths exist and serve GET/POST, so "method not
# allowed" is the accurate answer, not "no such module"). That is the property worth having — a
# misconfigured client cannot delete production data by presenting a valid token, because there is no
# handler to authorize it.
#
# Why the polygon needs it. A published `(namespace, name, version)` is immutable and its authored data
# is claimed by a name-independent `content_hash` that `yank` does not release — so on a test box every
# rehearsal permanently burns both a version number and the right to publish that data anywhere else.
# Without a delete verb the only cure is shell access and `registry remove-version`, which a CI job
# driving the polygon over HTTPS does not have. That is the "strange situation of burner-tests".
#
# Authenticated and namespace-scoped, deliberately, even here. The polygon answers on a public DNS name,
# so "open" means the verb is available, never that it is unauthenticated: the same bearer token and the
# same `Capability.PUBLISH` that put the version there can take it away.


#: A separate router so the mounting can be conditional — `app.py` includes it only on the polygon.
#: Same prefix and tags, so the paths and the OpenAPI grouping are identical to the publish routes they
#: sit beside; the only difference is that on production this router is never handed to the app.
testops_router = APIRouter(prefix="/modules", tags=["publish"])


def _require_test_instance(settings: Settings) -> None:
    """Belt to the router's braces. The route is not mounted on production; if a future refactor mounts
    it unconditionally, this turns that mistake into a 404 rather than a deleted catalog. Not reachable
    today, and deliberately kept: the cost is four lines and the failure it guards is unrecoverable."""
    if not settings.is_test_instance:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")


@testops_router.delete("/{namespace}/{name}/versions/{version}", status_code=status.HTTP_204_NO_CONTENT)
def delete_version(
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
    version: str,
) -> Response:
    """**Test instance only.** Hard-delete one version: rows, artifacts, and its content claim.

    Not `yank`. Yank is the production answer — it withdraws a version while keeping it verifiable for
    anyone who already installed it. This removes it, which is only defensible where nothing downstream
    is entitled to keep working, and frees the `content_hash` so the same data can be published again.
    """
    _require_test_instance(settings)
    require_capability(repo, account, namespace, Capability.PUBLISH)
    if not repo.delete_version(namespace, name, version):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="version_not_found")
    for prefix in repo.storage_namespaces(namespace):  # with the copies a rename kept (0.29)
        storage.remove(version_key(prefix, name, version))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@testops_router.delete("/{namespace}/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_module(
    repo: RepoDep,
    storage: StorageDep,
    settings: SettingsDep,
    account: AccountDep,
    namespace: str,
    name: str,
) -> Response:
    """**Test instance only.** Hard-delete every version of a module, its artifacts, and its content
    claims. The whole-module form exists because a rehearsal usually leaves several versions behind and
    deleting them one at a time is how a cleanup job half-finishes."""
    _require_test_instance(settings)
    require_capability(repo, account, namespace, Capability.PUBLISH)
    versions = repo.delete_module(namespace, name)
    if not versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="module_not_found")
    for prefix in repo.storage_namespaces(namespace):  # with the copies a rename kept (0.29)
        storage.remove(f"{prefix}/{name}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
