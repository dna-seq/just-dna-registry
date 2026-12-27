"""A publish that passes says what it found (0.45): through 0.44 only a refused one did, so the enrichment's findings and
the server's rewrites were computed and dropped exactly when the version went live."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from just_dna_format.manifest import write_manifest
from sdk_transport import sdk_transport
from test_preflight_api import _AUTH, _STUDIES, _VARIANTS, _YAML, _app, no_network, pinned_environment  # noqa: F401

from just_dna_registry import client_cli
from just_dna_registry.client import RegistryClient
from just_dna_registry.services import publish as publish_service


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return _app(tmp_path, compile_strict=False)


@pytest.fixture
def spec(tmp_path: Path) -> Path:
    root = tmp_path / "spec"
    root.mkdir()
    for name, text in (("module_spec.yaml", _YAML), ("variants.csv", _VARIANTS), ("studies.csv", _STUDIES),
                       ("MODULE.md", "# hi\n"), ("notes.txt", "mine\n")):
        (root / name).write_text(text)
    return root


@pytest.fixture
def found(monkeypatch, tmp_path: Path) -> str:
    """One finding of the enrichment, added to the real run's, naming a path this server resolves."""
    real = publish_service.enrich_spec

    def enrich(*args, **kwargs):
        outcome = real(*args, **kwargs)
        outcome.notes.append(f"rs1 is retired, read from {tmp_path / 'a'}/x.parquet")
        return outcome

    monkeypatch.setattr(publish_service, "enrich_spec", enrich)
    return "rs1 is retired, read from <storage>/x.parquet"


def _sdk(client: TestClient) -> RegistryClient:
    return RegistryClient("http://testserver", token=_AUTH["Authorization"].split()[1], transport=sdk_transport(client),
                          check_version=False)


def _said(notes: list[str] | None, found: str, tmp_path: Path) -> None:
    assert notes is not None and found in notes
    assert any("`MODULE.md`" in line for line in notes) and any("notes.txt" in line for line in notes), notes
    assert str(tmp_path) not in json.dumps(notes)


def test_a_passing_publish_says_what_a_refused_one_would(client, spec, found, tmp_path) -> None:
    sdk = _sdk(client)
    published = sdk.publish("just-dna-seq", "coronary", "1.0.0", spec)
    _said(published.publish_notes, found, tmp_path)
    # About the run, never the module: neither the stored manifest nor one a caller writes from the answer has it.
    assert "publish_notes" not in client.get("/api/v1/modules/just-dna-seq/coronary/versions/1.0.0/manifest").json()
    assert "publish_notes" not in json.loads(write_manifest(published, tmp_path / "manifest.json").read_text())
    # A manifest read back later cannot say what the publish did, and does not claim there was nothing.
    assert not hasattr(sdk.manifest("just-dna-seq", "coronary", "1.0.0"), "publish_notes")


def test_an_import_says_it_too(client, spec, found, tmp_path) -> None:
    from just_dna_registry.client import pack_spec

    archive = tmp_path / "spec.tar.gz"
    archive.write_bytes(pack_spec(spec))
    _said(_sdk(client).import_module("just-dna-seq", "coronary", "1.0.0", archive).publish_notes, found, tmp_path)


def test_the_cli_prints_them_and_says_when_they_are_not_known(capsys) -> None:
    client_cli._echo_publish_notes(["rs1 is retired"])
    client_cli._echo_publish_notes([])
    assert capsys.readouterr().out == "  ! rs1 is retired\n"
    client_cli._echo_publish_notes(None)
    assert "not known" in capsys.readouterr().out
