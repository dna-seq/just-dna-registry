"""The store's `index.json` follows the catalog (D9): through the hub's commits, the server's requests, a CLI run."""

import contextlib
import shutil
import subprocess
import sys
from collections.abc import Iterator

import pytest
from conftest import seed_into
from fastapi.testclient import TestClient
from test_hf_storage import _FakeHub, _hf
from test_v05 import _files
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.api import app as app_module
from just_dna_registry.catalog_index import INDEX_FILE, CatalogIndex, IndexedVersion
from just_dna_registry.config import Settings, get_settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect
from just_dna_registry.maintenance import list_runs
from just_dna_registry.services.index_build import build_index
from just_dna_registry.services.index_keeper import IndexKeeper

_KEY = {"Authorization": "Bearer mk_live_index"}


@pytest.fixture
def hub(monkeypatch: pytest.MonkeyPatch) -> _FakeHub:
    """An in-memory hub behind both doors, the server's storage and the CLI's."""
    fake = _FakeHub("org/repo")
    monkeypatch.setattr(app_module, "_build_storage", lambda _s: _hf(fake))
    monkeypatch.setattr(app_module, "validate_hf_access", lambda _s: None)
    monkeypatch.setattr(cli, "_raw_storage", lambda _s: _hf(fake))
    return fake


@pytest.fixture
def box(tmp_path, monkeypatch, hub) -> Iterator[Settings]:
    monkeypatch.chdir(tmp_path)  # away from this checkout's `.env`
    for name, value in (("DB_PATH", tmp_path / "r.db"), ("STORAGE_BACKEND", "hf"), ("HF_REPO_ID", "org/repo")):
        monkeypatch.setenv(f"REGISTRY_{name}", str(value))
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
def app(box):
    app = app_module.create_app(box)
    repo = app.state.repo
    account = repo.create_account("owner")
    repo.add_namespace("just-dna-seq", account)
    repo.add_api_key("mk_live_index", account)
    for version in ("1.0.0", "1.1.0"):
        seed_into(app, "just-dna-seq", "apoe", version, genes=["APOE"], categories=["longevity"])
    return app


def _index(hub: _FakeHub) -> CatalogIndex:
    return CatalogIndex.model_validate_json(hub.files[INDEX_FILE])


def _latest(hub: _FakeHub) -> str | None:
    return _index(hub).modules[0].latest_version


def test_an_index_is_written_once_per_change_and_rebuilt_when_the_head_moves(app, box, hub) -> None:
    storage, repo = _hf(hub), app.state.repo
    assert storage.write_index(lambda: build_index(repo, box)) == hub.head
    commits = hub.commits
    assert storage.write_index(lambda: build_index(repo, box)) is None and hub.commits == commits

    built = []

    def raced() -> CatalogIndex:
        """The first build is overtaken: a yank and another commit land before it is written."""
        index = build_index(repo, box)
        if not built:
            repo.set_yanked("just-dna-seq", "apoe", "1.1.0", True)
            storage.store_module("just-dna-seq/apoe/1.0.0", {"note.txt": b"x"})
        built.append(index.modules[0].latest_version)
        return index

    repo.set_namespace_flags("just-dna-seq", featured=True)
    assert storage.write_index(raced)
    assert built == ["1.1.0", "1.0.0"] and _latest(hub) == "1.0.0"


def test_a_write_request_brings_the_index_up_and_a_read_does_not(app, hub) -> None:
    with TestClient(app) as client:
        assert client.post("/api/v1/modules/just-dna-seq/apoe/versions/1.1.0/yank", headers=_KEY).status_code == 200
        assert client.get("/api/v1/modules").status_code == 200
    # Left: the lifespan's end waits for what was asked.
    assert _latest(hub) == "1.0.0"
    assert [v.version for v in _index(hub).modules[0].versions if v.yanked] == ["1.1.0"]


def test_a_hub_that_refuses_fails_no_request_and_shows_on_health(app, hub) -> None:
    keeper: IndexKeeper = app.state.index_keeper
    client = TestClient(app)
    assert client.get("/health").json()["index"] == {"state": "pending", "error": None}
    hub.refuse = OSError("no route to /home/somebody/hub")
    assert client.post("/api/v1/modules/just-dna-seq/apoe/versions/1.1.0/yank", headers=_KEY).status_code == 200
    keeper.close()
    assert client.get("/health").json()["index"] == {"state": "behind", "error": "OSError"}
    assert INDEX_FILE not in hub.files
    hub.refuse = None
    assert keeper.refresh() and _latest(hub) == "1.0.0"
    assert client.get("/health").json()["index"] == {"state": "current", "error": None}


def test_a_change_undone_by_another_process_is_seen(app, box, hub) -> None:
    """This process wrote the index, another changed the catalog and its index, and this one changed the catalog back:
    the content is what it last wrote, and the store's is not."""
    repo, mine = app.state.repo, app.state.index_keeper
    assert mine.refresh()
    repo.set_yanked("just-dna-seq", "apoe", "1.1.0", True)
    assert IndexKeeper(box, _hf(hub)).refresh() and _latest(hub) == "1.0.0"
    repo.set_yanked("just-dna-seq", "apoe", "1.1.0", False)
    assert mine.refresh() and _latest(hub) == "1.1.0"


def test_asking_whether_the_catalog_moved_keeps_this_process_s_write_lock(app, box) -> None:
    """Asked from another process, the only one that can see it. Through 0.43.1 the keeper opened the database file and
    closed it, which on Linux drops every lock this process holds on it: the other process got the write lock too."""
    other = "import sqlite3, sys; sqlite3.connect(sys.argv[1], timeout=0.1).execute('BEGIN IMMEDIATE')"

    def refused() -> bool:
        ran = subprocess.run([sys.executable, "-c", other, str(box.db_path)], capture_output=True, text=True, check=False)
        assert ran.returncode == 0 or "database is locked" in ran.stderr, ran.stderr
        return ran.returncode != 0

    keeper: IndexKeeper = app.state.index_keeper
    assert keeper.refresh()
    with contextlib.closing(connect(box.db_path)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("UPDATE modules SET stars = stars")
        assert refused()
        assert keeper.refresh()
        assert refused()
        writer.rollback()
    keeper.close()
    assert not refused()


def test_a_catalog_file_put_in_the_old_one_s_place_is_seen(app, box, hub, tmp_path) -> None:
    keeper: IndexKeeper = app.state.index_keeper
    assert keeper.refresh() and _latest(hub) == "1.1.0"
    moved = tmp_path / "other.db"
    shutil.copy2(box.db_path, moved)
    with contextlib.closing(connect(moved)) as conn:
        Repository(conn).set_yanked("just-dna-seq", "apoe", "1.1.0", True)
    moved.replace(box.db_path)
    assert keeper.refresh() and _latest(hub) == "1.0.0"


def test_a_registry_command_and_its_revert_each_bring_the_index_up(app, box, hub) -> None:
    app.state.index_keeper.refresh()
    app.state.conn.close()
    run = CliRunner()
    done = run.invoke(cli.app, ["feature", "just-dna-seq"])
    assert done.exit_code == 0, done.output
    assert _index(hub).modules[0].featured
    done = run.invoke(cli.app, ["revert-run", list_runs(box)[-1].name, "--yes"])
    assert done.exit_code == 0, done.output
    assert not _index(hub).modules[0].featured
    commits = hub.commits
    assert run.invoke(cli.app, ["show-keys", "owner"]).exit_code == 0 and hub.commits == commits


def _pinned(hub: _FakeHub, namespace: str, name: str) -> tuple[IndexedVersion, dict[str, bytes]]:
    """The module's one version in the index, and its folder at the commit the index names for it."""
    module = next(m for m in _index(hub).modules if (m.namespace, m.name) == (namespace, name))
    (version,) = module.versions
    folder = f"data/{namespace}/{name}/{version.version}/"
    tree = hub.trees[version.commit or ""]
    return version, {p.removeprefix(folder): data for p, data in tree.items() if p.startswith(folder)}


def test_each_version_names_the_commit_that_holds_its_files_as_listed(app, box, hub) -> None:
    """Published, amended, moved to another namespace by a `registry` run and moved back by its revert: at every step the
    folder at the commit named is the folder the store has now, and the commit is the files' own, not the index's."""
    box.enrich_enabled = False  # what is asked is where the files went, not what is in them
    keeper: IndexKeeper = app.state.index_keeper

    def held(namespace: str) -> str:
        assert keeper.refresh()
        version, folder = _pinned(hub, namespace, "cardio")
        now = {p.removeprefix(f"data/{namespace}/cardio/1.0.0/"): data for p, data in hub.files.items()
               if p.startswith(f"data/{namespace}/cardio/1.0.0/")}
        assert folder == now and {"manifest.json", "weights.parquet"} <= set(folder)
        assert version.commit is not None and version.commit != hub.head  # the index's own came after
        return version.commit

    client = TestClient(app)
    base = "/api/v1/modules/just-dna-seq/cardio/versions"
    done = client.post(base, data={"version": "1.0.0"}, files=_files(logo=False), headers=_KEY)
    assert done.status_code == 201, done.text
    published = held("just-dna-seq")
    done = client.post(f"{base}/1.0.0/logo", files={"logo": ("logo.png", b"\x89PNG\r\n\x1a\n", "image/png")}, headers=_KEY)
    assert done.status_code == 200, done.text
    amended = held("just-dna-seq")

    run = CliRunner()
    done = run.invoke(cli.app, ["rename-namespace", "just-dna-seq", "seq-new", "--apply", "--yes"])
    assert done.exit_code == 0, done.output
    renamed = held("seq-new")
    done = run.invoke(cli.app, ["revert-run", list_runs(box)[-1].name, "--yes"])
    assert done.exit_code == 0, done.output
    assert held("just-dna-seq") == amended and len({published, amended, renamed}) == 3


@pytest.mark.parametrize("mode", ["prod", "test"])
@pytest.mark.parametrize("backend", ["local", "hf"])
def test_either_mode_runs_on_either_backend_and_only_the_backend_keeps_an_index(
    tmp_path, monkeypatch, hub, mode, backend
) -> None:
    """The two levers are not welded (D9: "not to be welded together")."""
    if backend == "local":
        monkeypatch.undo()  # the real storage builder
        monkeypatch.chdir(tmp_path)
    settings = Settings(mode=mode, storage_backend=backend, hf_repo_id="org/repo", db_path=tmp_path / "r.db",
                        local_storage_dir=tmp_path / "art")
    with TestClient(app_module.create_app(settings)) as client:
        health = client.get("/health").json()
    assert (health["mode"], health["storage"], "index" in health) == (mode, backend, backend == "hf")
    assert (INDEX_FILE in hub.files) is (backend == "hf")
