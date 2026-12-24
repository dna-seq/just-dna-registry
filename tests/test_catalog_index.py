"""The store's `index.json` (D9): the catalog as an anonymous reader sees it, in one file."""

from conftest import seed_into
from fastapi.testclient import TestClient

from just_dna_registry import catalog_index
from just_dna_registry.api.app import create_app
from just_dna_registry.catalog_index import CatalogIndex, IndexedModule, IndexedVersion
from just_dna_registry.config import Settings
from just_dna_registry.models.api import ModuleCard, VersionSummary
from just_dna_registry.services.index_build import build_index


def _seed(app, namespace: str, name: str, version: str) -> None:
    repo = app.state.repo
    if repo.account_by_name("owner") is None:
        repo.create_account("owner")
    if repo.namespace_owner(namespace) is None:
        repo.add_namespace(namespace, repo.account_by_name("owner")["id"])
    seed_into(app, namespace, name, version, genes=["APOE"], categories=["longevity"])


def _by_name(index: CatalogIndex) -> dict[tuple[str, str], IndexedModule]:
    return {(m.namespace, m.name): m for m in index.modules}


def test_every_card_field_is_carried_or_named_as_left_out() -> None:
    """A field the card gains fails here until somebody says whether a reader with no registry gets it."""
    carried = set(IndexedModule.model_fields) - {"logo", "listed", "versions"}
    left_out = set(catalog_index.EXCLUDED_CARD_FIELDS)
    assert len(left_out) >= 5 and not carried & left_out
    assert carried | left_out == set(ModuleCard.model_fields)


def test_every_field_of_a_version_is_carried_or_named_as_left_out() -> None:
    carried, left_out = set(IndexedVersion.model_fields), set(catalog_index.EXCLUDED_VERSION_FIELDS)
    assert left_out and not carried & left_out
    assert (carried - {"published_at", "compiler_version", "commit"}) | left_out == set(VersionSummary.model_fields)


def test_the_index_says_what_the_api_says(app, client, settings) -> None:
    """Card for card and version for version against the routes an anonymous reader calls."""
    for version in ("1.0.0", "1.1.0", "2.0.0"):
        _seed(app, "just-dna-seq", "apoe", version)
    _seed(app, "just-dna-seq", "lipid", "1.0.0")
    app.state.repo.set_yanked("just-dna-seq", "apoe", "2.0.0", True)
    app.state.repo.set_modules_featured("just-dna-seq", ["apoe"], True)
    index = build_index(app.state.repo, settings)

    cards = {(c["namespace"], c["name"]): c for c in client.get("/api/v1/modules").json()["items"]}
    modules = _by_name(index)
    assert set(modules) == set(cards) == {("just-dna-seq", "apoe"), ("just-dna-seq", "lipid")}
    for key, card in cards.items():
        mine = modules[key].model_dump(mode="json")
        shared = set(card) & set(mine)
        assert len(shared) >= 15
        assert {f: mine[f] for f in shared} == {f: card[f] for f in shared}
        detail = client.get(f"/api/v1/modules/{key[0]}/{key[1]}").json()
        assert [(v["version"], v["yanked"], v["artifact_digest"]) for v in mine["versions"]] == [
            (v["version"], v["yanked"], v["artifact_digest"]) for v in detail["versions"]
        ]
    apoe = modules["just-dna-seq", "apoe"]
    assert not modules["just-dna-seq", "lipid"].featured
    assert apoe.featured and apoe.listed and apoe.latest_version == "1.1.0"
    assert [v.version for v in apoe.versions if v.yanked] == ["2.0.0"]


def test_building_the_index_moves_no_counter_and_repeats_itself(app, settings) -> None:
    _seed(app, "just-dna-seq", "apoe", "1.0.0")
    before = dict(app.state.repo.get_module_row("just-dna-seq", "apoe"))
    first, second = (build_index(app.state.repo, settings) for _ in range(2))
    assert dict(app.state.repo.get_module_row("just-dna-seq", "apoe")) == before
    assert first.content_key() == second.model_copy(update={"generated_at": "later"}).content_key()
    app.state.repo.set_yanked("just-dna-seq", "apoe", "1.0.0", True)
    assert build_index(app.state.repo, settings).content_key() != first.content_key()
    assert CatalogIndex.model_validate_json(first.to_bytes()) == first


def test_what_the_listing_hides_the_index_hides_or_marks(tmp_path) -> None:
    """A blacklisted namespace is absent, its retired name too; a module with nothing live, or in a test namespace on
    production, is there and not listed, because the API answers it by name. The polygon lists its test namespaces."""
    listed: dict[str, set[str]] = {}
    for mode in ("prod", "test"):
        box = Settings(mode=mode, db_path=tmp_path / mode / "r.db", local_storage_dir=tmp_path / mode / "art")
        app = create_app(box)
        for namespace in ("just-dna-seq", "test-sheep", "spam", "gone"):
            _seed(app, namespace, f"m_{namespace[:4].replace('-', '_')}", "1.0.0")
        repo = app.state.repo
        repo.set_yanked("gone", "m_gone", "1.0.0", True)
        repo.set_namespace_flags("spam", blacklisted=True)
        with repo.conn:
            repo.conn.executemany(
                "INSERT INTO namespace_aliases(name, target, retired_at) VALUES (?, ?, '2026-12-23')",
                [("old-seq", "just-dna-seq"), ("old-spam", "spam"), ("freed", "")],
            )
        index = build_index(repo, box)
        assert {m.namespace for m in index.modules} == {"just-dna-seq", "test-sheep", "gone"}
        assert index.namespace_aliases == {"old-seq": "just-dna-seq"}
        assert index.server.mode == mode
        listed[mode] = {m.namespace for m in index.modules if m.listed}
        api = TestClient(app).get("/api/v1/modules").json()["items"]
        assert listed[mode] == {c["namespace"] for c in api}
    assert listed == {"prod": {"just-dna-seq"}, "test": {"just-dna-seq", "test-sheep"}}
