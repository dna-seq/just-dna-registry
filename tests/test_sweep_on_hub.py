"""`registry upgrade` and its revert on a box whose files are on HuggingFace, as production's are since 2026-12-25 (D9).

Every sweep before that date wrote to a disk. The hub is `test_hf_storage`'s in-memory one, so what it counts is commits;
it says nothing of the real hub's limits, its LFS or its speed."""

from collections.abc import Callable, Iterator

import pytest
from click.testing import Result
from just_dna_format.integrity import sha256_bytes
from just_dna_format.manifest import ModuleManifest
from test_hf_storage import _FakeHub, _hf
from test_rederive_sweep import _NS, _as_0_7_table, _publish, enrich_calls  # noqa: F401 - a fixture used by name
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.bundle import attested_files
from just_dna_registry.catalog_index import INDEX_FILE, CatalogIndex
from just_dna_registry.config import Settings, get_settings
from just_dna_registry.maintenance import db_digest, list_runs
from just_dna_registry.services import held

_MODULES = ("coronary", "coronary_two")


@pytest.fixture
def hub(monkeypatch) -> _FakeHub:
    fake = _FakeHub("org/repo")
    # Under `_storage`, so the journal still wraps it: a revert that proves anything needs the run's own journal.
    monkeypatch.setattr(cli, "_raw_storage", lambda _settings: _hf(fake))
    return fake


@pytest.fixture
def registry(client, api_key: str, app, settings: Settings, hub: _FakeHub, monkeypatch, tmp_path) -> Iterator[Callable[..., Result]]:
    """The `registry` command on a box holding two modules a sweep re-derives, their files on the hub."""
    for name in _MODULES:
        _publish(client, api_key, name=name)
        _as_0_7_table(app, name=name)
    app.state.repo.conn.commit()
    store = _hf(hub)
    for name in _MODULES:
        key = f"{_NS}/{name}/1.0.0"
        store.store_module(key, {f: app.state.storage.read_file(key, f) for f in app.state.storage.list_files(key)})
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    for name, value in (("DB_PATH", settings.db_path), ("STORAGE_BACKEND", "hf"), ("HF_REPO_ID", "org/repo"),
                        ("RUN_DIR", tmp_path / "runs")):
        monkeypatch.setenv(f"REGISTRY_{name}", str(value))
    get_settings.cache_clear()
    yield lambda *args: CliRunner().invoke(cli.app, list(args))
    get_settings.cache_clear()


def _modules(hub: _FakeHub) -> dict[str, bytes]:
    return {path: data for path, data in hub.files.items() if path != INDEX_FILE}


def _listed(hub: _FakeHub) -> dict[str, str | None]:
    return {m.name: m.latest_version for m in CatalogIndex.model_validate_json(hub.files[INDEX_FILE]).modules}


def test_a_sweep_publishes_to_the_hub_and_its_revert_takes_one_commit_a_version(registry, app, settings, hub) -> None:
    before_files, before_db, start = _modules(hub), db_digest(settings.db_path), hub.commits

    done = registry("upgrade", "--apply", "--jobs", "2")
    assert done.exit_code == 0 and "2 version(s) upgraded" in done.output, done.output
    assert hub.commits - start == len(_MODULES) + 1  # one a module, and the index
    assert _listed(hub) == dict.fromkeys(_MODULES, "1.0.1")
    for name in _MODULES:
        folder = f"data/{_NS}/{name}/1.0.1/"
        manifest = ModuleManifest.model_validate_json(hub.files[f"{folder}manifest.json"])
        named = attested_files(manifest)
        assert {f.name for f in manifest.artifact.files} <= set(named)
        assert {n: sha256_bytes(hub.files[folder + n]) for n in named} == named
    assert before_files.items() <= _modules(hub).items()

    swept = hub.commits
    (run,) = [r for r in list_runs(get_settings()) if r.name.endswith("-upgrade")]
    done = registry("revert-run", run.name, "--yes")
    assert done.exit_code == 0, done.output
    assert _modules(hub) == before_files and db_digest(settings.db_path) == before_db
    assert _listed(hub) == dict.fromkeys(_MODULES, "1.0.0")
    assert hub.commits - swept == len(_MODULES) + 1


def test_a_hub_that_refuses_one_module_costs_that_module_a_retry_and_no_second_re_derivation(
    registry, app, hub, monkeypatch, enrich_calls  # noqa: F811 - the fixture
) -> None:
    done = registry("upgrade", "--dry-run", "--compile")
    assert done.exit_code == 0, done.output
    before, rederived = _modules(hub), [c for c in enrich_calls if c["rederive"]]
    assert len(rederived) == len(_MODULES)
    real = hub.create_commit

    def refusing(**kwargs):
        if "coronary_two" in kwargs["commit_message"]:
            raise OSError("no route")
        return real(**kwargs)

    monkeypatch.setattr(hub, "create_commit", refusing)
    done = registry("upgrade", "--apply")
    assert "1 version(s) upgraded" in done.output and "coronary_two@1.0.0" in done.output, done.output
    assert _listed(hub) == {"coronary": "1.0.1", "coronary_two": "1.0.0"}
    assert {p.split("/")[2] for p in _modules(hub).keys() - before.keys()} == {"coronary"}
    assert not app.state.repo.version_exists(_NS, "coronary_two", "1.0.1")
    assert held.find(get_settings(), _NS, "coronary_two", "1.0.0") is not None

    monkeypatch.setattr(hub, "create_commit", real)
    done = registry("upgrade", "--apply")
    assert done.exit_code == 0 and _listed(hub) == dict.fromkeys(_MODULES, "1.0.1"), done.output
    assert [c for c in enrich_calls if c["rederive"]] == rederived
