"""A module's card describes its latest version, whichever was published last (S53)."""

from collections.abc import Callable

import pytest
from conftest import _make_manifest
from fastapi.testclient import TestClient
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import init_db
from just_dna_registry.services.ingest import ingest_manifest
from just_dna_registry.storage.base import version_key

_NS, _NAME = "just-dna-seq", "cardio"
_URL = f"/api/v1/modules/{_NS}/{_NAME}"
_CARD = ("title", "description", "icon", "color", "genome_build", "license", "owner")

Publish = Callable[[str, str], ModuleManifest]


@pytest.fixture
def publish(app, repo: Repository) -> Publish:
    """Catalogue one version whose every card field, and readme, names its `line`."""

    def _publish(version: str, line: str) -> ModuleManifest:
        manifest, files = _make_manifest(
            _NS, _NAME, version, genes=["LPA"], categories=["cardio"], license=f"LicenseRef-{line}",
            owner=f"owner-{line}", genome_build={"current": "GRCh38", "older": "GRCh37"}[line],
        )
        display = manifest.display
        display.title, display.description = f"Card, {line}", f"The {line} line"
        display.icon, display.color = f"icon-{line}", {"current": "#111111", "older": "#222222"}[line]
        app.state.storage.store_module(version_key(_NS, _NAME, version), files)
        ingest_manifest(repo, manifest, readme=f"# {line}\n")
        return manifest

    return _publish


def _described(repo: Repository) -> dict[str, str]:
    row = repo.get_module_row(_NS, _NAME)
    return {field: row[field] for field in _CARD}


def _said(manifest: ModuleManifest) -> dict[str, str]:
    shown = {**manifest.model_dump(), **manifest.display.model_dump()}
    return {field: shown[field] for field in _CARD}


def test_a_patch_to_an_older_line_leaves_the_card_on_the_latest(client: TestClient, repo: Repository, publish: Publish) -> None:
    current = publish("0.2.0", "current")
    older = publish("0.1.1", "older")
    assert all(_said(current)[field] != _said(older)[field] for field in _CARD)

    assert _described(repo) == _said(current)
    detail = client.get(_URL).json()
    assert (detail["latest_version"], detail["readme"]) == ("0.2.0", "# current\n")
    assert detail["license"] == detail["latest_manifest"]["license"]
    found = {line: client.get("/api/v1/modules", params={"license": f"LicenseRef-{line}"}).json()["total"]
             for line in ("current", "older")}
    assert found == {"current": 1, "older": 0}


def test_a_newer_version_still_takes_the_card(client: TestClient, repo: Repository, publish: Publish) -> None:
    publish("0.1.1", "older")
    current = publish("0.2.0", "current")
    assert _described(repo) == _said(current)
    assert client.get(_URL).json()["readme"] == "# current\n"


def test_a_yank_and_an_unyank_move_the_card_with_the_latest(repo: Repository, publish: Publish) -> None:
    older, current = publish("0.1.0", "older"), publish("0.2.0", "current")
    repo.set_yanked(_NS, _NAME, "0.2.0", True)
    assert _described(repo) == _said(older)
    repo.set_yanked(_NS, _NAME, "0.2.0", False)
    assert _described(repo) == _said(current)


def test_deleting_the_latest_gives_the_card_to_the_one_before(repo: Repository, publish: Publish) -> None:
    older = publish("0.1.0", "older")
    publish("0.2.0", "current")
    repo.delete_version(_NS, _NAME, "0.2.0")
    assert _described(repo) == _said(older)


def test_with_every_version_yanked_the_card_keeps_what_it_said(repo: Repository, publish: Publish) -> None:
    only = publish("0.1.0", "older")
    repo.set_yanked(_NS, _NAME, "0.1.0", True)
    assert repo.get_module_row(_NS, _NAME)["latest_version"] is None
    assert _described(repo) == _said(only)


def test_amending_an_older_versions_readme_leaves_the_card(client: TestClient, api_key: str, publish: Publish) -> None:
    publish("0.1.0", "older")
    publish("0.2.0", "current")

    def amend(version: str, text: str) -> str:
        resp = client.post(f"{_URL}/versions/{version}/readme", files={"readme": ("README.md", text.encode(), "text/markdown")},
                           headers={"Authorization": f"Bearer {api_key}"})
        assert resp.status_code == 200, resp.text
        return client.get(_URL).json()["readme"]

    assert amend("0.1.0", "# amended older\n") == "# current\n"
    assert amend("0.2.0", "# amended current\n") == "# amended current\n"


def test_a_start_corrects_a_card_an_earlier_release_left_wrong(repo: Repository, publish: Publish, caplog) -> None:
    current = publish("0.2.0", "current")
    publish("0.1.1", "older")
    repo.conn.execute("UPDATE modules SET title = 'Card, older', license = 'LicenseRef-older'")
    repo.conn.commit()
    stamped = repo.get_module_row(_NS, _NAME)["updated_at"]

    init_db(repo.conn)
    assert _described(repo) == _said(current)
    assert repo.get_module_row(_NS, _NAME)["updated_at"] == stamped
    assert "1 module card(s)" in caplog.text
    caplog.clear()
    init_db(repo.conn)
    assert "module card(s)" not in caplog.text
