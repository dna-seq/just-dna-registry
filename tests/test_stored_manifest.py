"""A stored manifest leaves this server with the fields it was stored with and no newer one (S49).

A version compiled by an older format was served through this server's own model, which wrote each newer field as `null`,
and a reader of the older format refused it. Here the stored document lacks `drafted_copies` (format 0.13) and `derived`
(0.6), as an older one does, and is taken through every way out and every amendment."""

import io
import json
import tarfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from just_dna_format.manifest import ModuleManifest, Verification, VerificationRecord

from just_dna_registry.config import Settings
from just_dna_registry.db.counts import Counts
from just_dna_registry.services.accounts import amend_owner
from just_dna_registry.services.namespaces import rename_namespace
from just_dna_registry.stored_manifest import amend_manifest, manifest_file
from just_dna_registry.version import VersionInfo

_NS, _NAME, _VERSION = "just-dna-seq", "old_module", "1.0.0"
_URL = f"/api/v1/modules/{_NS}/{_NAME}"
_NEWER = "drafted_copies"


def _keys(document: Any, at: str = "") -> set[str]:
    if isinstance(document, dict):
        return {f"{at}.{k}" for k in document} | {x for k, v in document.items() for x in _keys(v, f"{at}.{k}")}
    return {x for v in document for x in _keys(v, f"{at}[]")} if isinstance(document, list) else set()


@pytest.fixture
def stored(app, seed) -> dict[str, Any]:
    """The document as an older release stored it: no `drafted_copies` on its check record, no `derived` on its top level."""
    manifest = seed(_NS, _NAME, _VERSION, genes=["APOE"], categories=["longevity"], created_at="2026-01-01T00:00:00Z")
    manifest.verification = Verification.model_validate(
        {"closed": False, "checks": [VerificationRecord(check="reference_allele", subjects=3, findings=0).model_dump(mode="json")]}
    )
    document = manifest.model_dump(mode="json")
    [check] = document["verification"]["checks"]
    del check[_NEWER], document["derived"]
    raw = json.dumps(document)
    assert _NEWER in ModuleManifest.model_validate_json(raw).model_dump_json(), "the model no longer adds it: nothing is tested"
    app.state.repo.set_version_manifest(_NS, _NAME, _VERSION, raw)
    app.state.storage.store_module(f"{_NS}/{_NAME}/{_VERSION}", {"manifest.json": manifest_file(raw)})
    return document


def _on_disk(settings: Settings, namespace: str = _NS) -> dict[str, Any]:
    return json.loads((Path(settings.local_storage_dir) / namespace / _NAME / _VERSION / "manifest.json").read_text())


def test_every_way_out_hands_on_the_stored_document(client: TestClient, stored: dict[str, Any]) -> None:
    assert client.get(f"{_URL}/versions/{_VERSION}/manifest").json() == stored
    packed = client.get(f"{_URL}/versions/{_VERSION}/download", params={"format": "tarball"})
    with tarfile.open(fileobj=io.BytesIO(packed.content), mode="r:gz") as tar:
        assert json.loads(tar.extractfile("manifest.json").read()) == stored  # type: ignore[union-attr]
    inline = client.get(_URL).json()["latest_manifest"]
    assert inline["identity"] == stored["identity"] and _keys(inline) == _keys(stored)


def _bytes(content: bytes) -> object:
    """A tarball by what it holds: its gzip header says when it was packed."""
    if not content.startswith(b"\x1f\x8b"):
        return content
    with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers()}  # type: ignore[union-attr]


def test_a_reader_of_any_format_is_answered_the_same_bytes(
    app, client: TestClient, stored: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The promise of 0.45 (just-dna-lite's #68): reading what is published is never refused over the caller's format. Read
    off the app, so a read added later is held to it. Which organism a reader may be shown is `tests/test_species.py`'s."""
    monkeypatch.setattr(Counts, "add", lambda *_: None)  # written once a second, so a card's count would move between two asks
    held = {f["name"]: f"bytes of {f['name']}".encode() for f in stored["artifact"]["files"]}
    assert held
    app.state.storage.store_module(f"{_NS}/{_NAME}/{_VERSION}", held)
    routes = [
        path for path, methods in app.openapi()["paths"].items()
        if path.startswith("/api/v1/modules/{namespace}/{name}") and "get" in methods and not path.endswith("/star")
    ]
    assert len(routes) >= 6
    asked = [
        (route.format(namespace=_NS, name=_NAME, version=_VERSION, file_path=file), params)
        for route in routes
        for file in (held if "{file_path}" in route else [""])
        for params in ([{}, {"format": "tarball"}] if route.endswith("/download") else [{}])
    ]
    here = VersionInfo.local().format
    assert here is not None
    newer = f"0.{int(here.split('.')[1]) + 1}.0"
    for path, params in [("/api/v1/modules", {}), *asked]:
        unstated = client.get(path, params=params)
        assert unstated.status_code == 200, (path, unstated.text)
        assert params == {} or set(held) < set(_bytes(unstated.content)), "the tarball holds the files"  # type: ignore[call-overload]
        for version in ("0.5.0", "0.12.1", "0.13.1", here, newer):
            told = client.get(path, params=params, headers={"X-Format-Version": version})
            assert told.status_code == 200, (path, params, version)
            assert _bytes(told.content) == _bytes(unstated.content), (path, params, version)


def test_an_amendment_changes_its_own_field_and_adds_no_other(
    client: TestClient, app, settings: Settings, api_key: str, stored: dict[str, Any]
) -> None:
    repo, storage = app.state.repo, app.state.storage
    headers = {"Authorization": f"Bearer {api_key}"}
    prose = client.post(f"{_URL}/versions/{_VERSION}/readme", files={"readme": ("README.md", "# é".encode(), "text/markdown")}, headers=headers)
    logo = client.post(f"{_URL}/versions/{_VERSION}/logo", files={"logo": ("logo.png", b"\x89PNG\r\n\x1a\n", "image/png")}, headers=headers)
    assert prose.status_code == logo.status_code == 200, (prose.text, logo.text)
    amend_owner(repo, storage, [{"namespace": _NS, "name": _NAME, "version": _VERSION}], "somebody-else")
    now = json.loads(repo.get_manifest_json(_NS, _NAME, _VERSION))
    assert now["owner"] == "somebody-else" and now["logo"]["name"] == "logo.png" and now["readme"]["name"] == "README.md"
    changed = {"owner", "logo", "readme"}
    assert {k: v for k, v in now.items() if k not in changed} == {k: v for k, v in stored.items() if k not in changed}
    assert _on_disk(settings) == now


def test_a_renamed_namespace_moves_the_identity_and_nothing_else(app, settings: Settings, stored: dict[str, Any]) -> None:
    raw = json.dumps(stored)
    moved = json.loads(amend_manifest(raw, {"identity": {"namespace": "new-name"}}))
    assert moved["identity"] == {**stored["identity"], "namespace": "new-name"}
    assert {k: v for k, v in moved.items() if k != "identity"} == {k: v for k, v in stored.items() if k != "identity"}
    if app.state.repo.namespace_owner(_NS) is None:
        app.state.repo.add_namespace(_NS, app.state.repo.create_account("owner"))
    report = rename_namespace(app.state.repo, app.state.storage, settings, _NS, "new-name", apply=True)
    assert not report.failed
    assert _keys(_on_disk(settings, "new-name")) == _keys(stored)
