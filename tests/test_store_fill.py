"""`registry fill-store`: a box's stored versions copied to its HuggingFace store before the box moves to it (D9)."""

import json
import re

import pytest
from click.testing import Result
from conftest import seed_into
from just_dna_format.integrity import sha256_bytes
from just_dna_format.manifest import ModuleManifest
from test_hf_storage import _FakeHub, _hf
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.api.app import create_app
from just_dna_registry.bundle import attested_files
from just_dna_registry.catalog_index import INDEX_FILE, CatalogIndex
from just_dna_registry.config import Settings, get_settings
from just_dna_registry.maintenance import list_runs

_NS = "just-dna-seq"
_VERSIONS = {("apoe", "1.0.0"), ("apoe", "1.1.0"), ("lipid", "1.0.0")}


@pytest.fixture
def hub(monkeypatch) -> _FakeHub:
    fake = _FakeHub("org/repo")
    monkeypatch.setattr(cli, "_store_to_fill", lambda _settings, _store, create: _hf(fake))
    return fake


@pytest.fixture
def box(tmp_path, monkeypatch, hub) -> Settings:
    monkeypatch.chdir(tmp_path)  # away from this checkout's `.env`
    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "r.db"))
    monkeypatch.setenv("REGISTRY_LOCAL_STORAGE_DIR", str(tmp_path / "art"))
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
def app(box):
    app = create_app(box)
    app.state.repo.add_namespace(_NS, app.state.repo.create_account("owner"))
    for name, version in sorted(_VERSIONS):
        manifest = seed_into(app, _NS, name, version, genes=["APOE"], categories=["longevity"])
        app.state.storage.store_module(f"{_NS}/{name}/{version}",
                                       {"manifest.json": manifest.model_dump_json(indent=2).encode()})
    return app


def _run(*args: str) -> Result:
    return CliRunner().invoke(cli.app, ["fill-store", "--store", "org/repo", *args])


def _index(hub: _FakeHub) -> CatalogIndex:
    return CatalogIndex.model_validate_json(hub.files[INDEX_FILE])


def test_every_version_arrives_whole_with_the_catalogs_manifest_and_a_second_run_sends_nothing(app, box, hub) -> None:
    repo, disk = app.state.repo, app.state.storage
    # The catalog's manifest was amended and the disk's was not; and a table no manifest names, as before format 0.6.
    amended = ModuleManifest.model_validate_json(repo.get_manifest_json(_NS, "lipid", "1.0.0"))
    amended.owner = "renamed"
    repo.set_version_manifest(_NS, "lipid", "1.0.0", amended.model_dump_json())
    disk.store_module(f"{_NS}/apoe/1.0.0", {"resolution.csv": b"rsid\nrs1\n"})

    dry = _run()
    assert dry.exit_code == 0 and "3 to send" in dry.output, dry.output
    assert not hub.files and not hub.commits

    done = _run("--apply")
    assert done.exit_code == 0, done.output
    assert re.search(r"lipid@1\.0\.0: manifest\.json on the disk is not the catalog's", done.output)
    assert hub.commits == 3  # one per module, and the index
    index = _index(hub)
    listed = {(m.name, v.version): v for m in index.modules for v in m.versions}
    assert set(listed) == _VERSIONS
    for (name, version), entry in listed.items():
        folder = f"data/{_NS}/{name}/{version}/"
        manifest = ModuleManifest.model_validate_json(repo.get_manifest_json(_NS, name, version))
        tree = hub.trees[entry.commit or ""]
        assert ModuleManifest.model_validate_json(tree[f"{folder}manifest.json"]) == manifest
        # An input the box never kept is said and does not stop the version: the API answers 404 for it too.
        kept = set(disk.list_files(f"{_NS}/{name}/{version}"))
        named = {n: sha for n, sha in attested_files(manifest).items() if n in kept}
        for gone in attested_files(manifest).keys() - kept:
            assert f"{name}@{version}: {gone} is named by the manifest" in done.output
        assert {f.name for f in manifest.artifact.files} <= set(named)
        assert named and {n: sha256_bytes(tree[folder + n]) for n in named} == named
    assert hub.files[f"data/{_NS}/apoe/1.0.0/resolution.csv"] == b"rsid\nrs1\n"
    # As published, where the disk says what the catalog says.
    assert hub.files[f"data/{_NS}/apoe/1.1.0/manifest.json"] == disk.read_file(f"{_NS}/apoe/1.1.0", "manifest.json")

    again = _run("--apply")
    assert again.exit_code == 0 and "0 to send" in again.output and hub.commits == 3, again.output

    # What the run changed on this box is the catalog's record of the commits, and a revert takes that back.
    first = next(r for r in list_runs(box) if "fill-store" in r.name)
    assert repo.list_all_versions()[0]["store_commit"]
    app.state.conn.close()
    done = CliRunner().invoke(cli.app, ["revert-run", first.name, "--yes", "--force"])
    assert done.exit_code == 0, done.output
    assert {r["store_commit"] for r in create_app(box).state.repo.list_all_versions()} == {None}


def test_a_damaged_artifact_is_not_sent_and_no_index_is_written_until_it_is_whole(app, hub) -> None:
    disk = app.state.storage
    good = disk.read_file(f"{_NS}/apoe/1.1.0", "weights.parquet")
    disk.store_module(f"{_NS}/apoe/1.1.0", {"weights.parquet": good + b"x"})
    done = _run("--apply")
    assert done.exit_code == 1 and "apoe@1.1.0: its artifact is not whole" in done.output, done.output
    stored = {tuple(p.split("/")[2:4]) for p in hub.files}
    assert stored == _VERSIONS - {("apoe", "1.1.0")} and INDEX_FILE not in hub.files

    disk.store_module(f"{_NS}/apoe/1.1.0", {"weights.parquet": good})
    done = _run("--apply")
    assert done.exit_code == 0 and "1 to send" in done.output, done.output
    assert len(_index(hub).modules) == 2


def test_a_hub_that_refuses_one_module_fails_it_and_stores_the_rest(app, hub, monkeypatch) -> None:
    real = hub.create_commit

    def refusing(**kwargs):
        if "apoe" in kwargs["commit_message"]:
            raise OSError("no route")
        return real(**kwargs)

    monkeypatch.setattr(hub, "create_commit", refusing)
    done = _run("--apply")
    assert done.exit_code == 1 and f"{_NS}/apoe: OSError" in done.output, done.output
    assert {p.split("/")[2] for p in hub.files} == {"lipid"}
    monkeypatch.setattr(hub, "create_commit", real)
    assert _run("--apply").exit_code == 0 and len(_index(hub).modules) == 2


def test_after_the_move_a_version_only_the_store_has_is_left_as_it_is(app, hub) -> None:
    """The second run of the move: the disk holds nothing of a version published since, and an old copy of an amended one."""
    assert _run("--apply").exit_code == 0
    app.state.storage.remove(f"{_NS}/apoe/1.1.0")
    before = dict(hub.files)
    app.state.storage.store_module(f"{_NS}/lipid/1.0.0", {"weights.parquet": b"stale"})
    done = _run("--apply")
    assert done.exit_code == 0 and "0 to send" in done.output and hub.files == before, done.output


def test_a_manifest_the_catalog_amended_goes_as_the_catalog_stored_it(app, box, hub) -> None:
    """S49: the row differs from the disk's file, so the row is what is sent, without the fields a newer model adds."""
    repo = app.state.repo
    document = json.loads(repo.get_manifest_json(_NS, "lipid", "1.0.0"))
    document["owner"] = "somebody-else"
    del document["derived"]
    repo.set_version_manifest(_NS, "lipid", "1.0.0", json.dumps(document))
    assert _run("--apply").exit_code == 0
    assert json.loads(hub.files[f"data/{_NS}/lipid/1.0.0/manifest.json"]) == document
