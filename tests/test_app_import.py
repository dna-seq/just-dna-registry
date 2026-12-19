"""Importing the API module builds nothing; `registry serve` hands uvicorn the factory.

Through 0.38.6 `api/app.py` ended in `app = create_app()`, so an import opened and initialised the default
catalog. `tests/conftest.py` imports the module, so every test process migrated the working copy's
`data/registry.db` before any fixture ran, and four shards started together in one fresh clone died at
collection with `database is locked` (roadmap, 2026-12-19).
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner
from uvicorn.importer import import_from_string

from just_dna_registry import cli
from just_dna_registry.api.app import create_app


def _run(code: str, db: Path, cwd: Path) -> None:
    env = {**os.environ, "REGISTRY_DB_PATH": str(db), "REGISTRY_LOCAL_STORAGE_DIR": str(cwd / "storage")}
    subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env, check=True, capture_output=True, text=True)


def test_importing_the_app_module_creates_no_catalog(tmp_path: Path) -> None:
    db = tmp_path / "registry.db"
    _run("import just_dna_registry.api.app", db, tmp_path)
    assert not db.exists(), "importing just_dna_registry.api.app created the catalog"
    # Anchor: the probe can see a catalog being made, so the absence above is a finding and not a blind instrument.
    _run("from just_dna_registry.api.app import create_app; create_app()", db, tmp_path)
    assert db.exists(), "create_app() made no catalog at REGISTRY_DB_PATH: the probe is aimed wrong"


def test_serve_hands_uvicorn_the_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[tuple, dict]] = []
    monkeypatch.setattr(cli.uvicorn, "run", lambda *a, **kw: calls.append((a, kw)))
    result = CliRunner().invoke(cli.app, ["serve", "--port", "8799"])
    assert result.exit_code == 0, result.output
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert kwargs.get("factory") is True
    assert import_from_string(args[0]) is create_app
