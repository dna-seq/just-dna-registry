"""Build the store's `index.json` from the catalog (`catalog_index`, D9). Whole every time, never patched."""

from datetime import UTC, datetime

from just_dna_registry import groups
from just_dna_registry.catalog_index import EXCLUDED_CARD_FIELDS, CatalogIndex, IndexedModule, IndexedVersion
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.services.catalog import _card, _latest_manifest, _row_manifest
from just_dna_registry.version import VersionInfo


def _versions(repo: Repository, module_id: int) -> list[IndexedVersion]:
    out: list[IndexedVersion] = []
    for row in repo.get_versions(module_id):
        manifest = _row_manifest(row)
        out.append(IndexedVersion(
            version=row["version"], yanked=bool(row["yanked"]), artifact_digest=row["digest"],
            content_signature=row["content_hash"] or None,
            published_at=(manifest.published_at if manifest else None) or row["created_at"] or None,
            compiler_version=manifest.compilation.compiler_version if manifest else None,
        ))
    return out


def build_index(repo: Repository, settings: Settings) -> CatalogIndex:
    """The catalog as an anonymous reader of this deployment sees it.

    A blacklisted namespace is absent, as it is from every listing. A module whose versions are all yanked, or (on
    production) in a test namespace, is present and not `listed`: the API answers it by name. Reads the database only
    and counts nothing, so building one moves no counter.
    """
    preset = groups.group_filters(
        None, repo, settings.test_namespace_pattern, is_test_instance=settings.is_test_instance
    )
    rows, _ = repo.search_modules(limit=-1, **preset)
    listed = {int(row["id"]) for row in rows}
    modules: list[IndexedModule] = []
    for row in repo.public_modules():
        manifest = _latest_manifest(repo, row)
        card = _card(repo, row).model_dump(exclude=set(EXCLUDED_CARD_FIELDS))
        modules.append(IndexedModule(
            **card,
            logo=manifest.logo.name if manifest is not None and manifest.logo is not None else None,
            listed=int(row["id"]) in listed,
            versions=_versions(repo, int(row["id"])),
        ))
    return CatalogIndex(
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        server=VersionInfo.local().model_copy(update={"mode": settings.mode}),
        namespace_aliases=repo.live_namespace_aliases(),
        modules=modules,
    )
