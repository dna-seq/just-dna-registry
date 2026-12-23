"""Build the store's `index.json` from the catalog (`catalog_index`, D9). Whole every time, never patched."""

from datetime import UTC, datetime

from just_dna_registry import groups
from just_dna_registry.catalog_index import (
    EXCLUDED_CARD_FIELDS,
    EXCLUDED_VERSION_FIELDS,
    CatalogIndex,
    IndexedModule,
    IndexedVersion,
)
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.services.catalog import (
    _card,
    _latest_manifest,
    _row_manifest,
    _toolchain_moves,
    _version_summary,
)
from just_dna_registry.version import VersionInfo


def _versions(repo: Repository, module_id: int, namespace: str, name: str) -> list[IndexedVersion]:
    """Each version as the API's version list gives it, plus when it was published, by which compiler, and in which commit."""
    rows = repo.get_versions(module_id)
    moves = _toolchain_moves(rows)
    out: list[IndexedVersion] = []
    for row in rows:
        manifest = _row_manifest(row)
        summary = _version_summary(row, namespace, name, moves)
        out.append(IndexedVersion(
            **summary.model_dump(exclude=set(EXCLUDED_VERSION_FIELDS)),
            published_at=(manifest.published_at if manifest else None) or row["created_at"] or None,
            compiler_version=manifest.compilation.compiler_version if manifest else None,
            commit=row["store_commit"],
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
            versions=_versions(repo, int(row["id"]), row["namespace"], row["name"]),
        ))
    return CatalogIndex(
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        server=VersionInfo.local().model_copy(update={"mode": settings.mode}),
        namespace_aliases=repo.live_namespace_aliases(),
        modules=modules,
    )
