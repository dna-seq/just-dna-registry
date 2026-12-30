"""
Ingest: project a `ModuleManifest` into the catalog DB (module row + version row + facet rows).

Used by the publish finalize path (M4) and by seeding/tests. Kept separate from HTTP so a
manifest produced by the server-side compile can be indexed with one call.
"""

from datetime import UTC, datetime

from just_dna_format.manifest import ModuleManifest

from just_dna_registry.db.repository import Repository
from just_dna_registry.manifest_views import DraftedFrom, OwnChecks


def now_iso() -> str:
    """Current UTC time as an ISO-8601 string with a trailing Z."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ingest_manifest(
    repo: Repository,
    manifest: ModuleManifest,
    *,
    changelog: str = "",
    created_at: str | None = None,
    published_by: int | None = None,
    readme: str | None = None,
    store_commit: str | None = None,
    own_checks: OwnChecks | None = None,
    drafted_from: DraftedFrom | None = None,
) -> int:
    """
    Insert a published version into the projection and refresh the module's latest pointer.
    Returns the new version id. Assumes immutability was already checked upstream. `published_by`
    is the authoring account (RBAC own-scoping + author funding); None for seeds/legacy imports.

    `readme` is the spec's `README.md` text, threaded through because the manifest carries its hash and
    not the text (S5). `None` leaves any existing readme alone rather than clearing it, and so does a
    version that does not become the latest: the card describes that one (S53). `store_commit` is what storing the version's files returned.
    `own_checks` says which check records this server's run wrote; `None` is *not recorded*.
    `drafted_from` is what its licensing ledger said (`services/drafted.py`); `None` is *not projected*.
    """
    stamp = created_at or now_iso()
    module_id = repo.upsert_module(manifest, updated_at=stamp, readme=readme)
    version_id = repo.insert_version(
        module_id, manifest, changelog=changelog, created_at=stamp, published_by=published_by, store_commit=store_commit,
        own_checks=own_checks.model_dump_json() if own_checks is not None else None,
        drafted_from=drafted_from.model_dump_json() if drafted_from is not None else None,
    )
    repo.recompute_latest(module_id)
    identity = manifest.identity
    if readme is not None and repo.is_latest(identity.namespace, identity.name, identity.version):
        repo.set_module_readme(identity.namespace, identity.name, readme)
    return version_id
