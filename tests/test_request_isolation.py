"""Requests that run together never see each other's rows (0.43.1).

Through 0.43.0 one SQLite connection served every request thread. Measured on that code: of 140,000 key lookups by 32
threads, 890 answered with another account's row and raised nothing, beside the 500s that did raise.
"""

import asyncio
import collections
import logging
import re
import sqlite3
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.api import deps
from just_dna_registry.api.app import create_app
from just_dna_registry.api.routers import publish as publish_router
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect

_CALLERS = 16
_API = Path(deps.__file__).parent


def _callers(repo: Repository) -> dict[str, str]:
    keys = {}
    for i in range(_CALLERS):
        name = f"caller-{i}"
        account = repo.create_account(name)
        repo.add_api_key(f"mk_live_{i}", account)
        repo.add_namespace(f"space-{i}", account)
        keys[f"mk_live_{i}"] = name
    return keys


def test_callers_asking_at_once_are_each_answered_as_themselves(app, repo: Repository) -> None:
    """Every caller's answer names that caller. On 0.43.0 this fails with a 401 or another caller's name."""
    keys = _callers(repo)
    seen: collections.Counter = collections.Counter()
    start = threading.Barrier(_CALLERS)

    def ask(key: str) -> None:
        # One portal per thread: each `with` runs the app on an event loop of its own, over one app and one catalog.
        client = TestClient(app, raise_server_exceptions=False)
        start.wait(30)
        for _ in range(40):
            answer = client.get("/api/v1/auth/whoami", headers={"Authorization": f"Bearer {key}"})
            body = answer.json() if answer.status_code == 200 else {}
            right = body.get("account") == keys[key] and body.get("namespaces") == [keys[key].replace("caller", "space")]
            seen["right" if right else f"{answer.status_code} as {body.get('account')}"] += 1

    with ThreadPoolExecutor(_CALLERS) as pool:
        for done in [pool.submit(ask, key) for key in keys]:
            done.result(300)
    assert seen == {"right": _CALLERS * 40}


def test_no_request_reads_the_boot_connection() -> None:
    """`app.state.repo` is one connection: a route or middleware that reads it brings the fault back."""
    sources = {path: path.read_text(encoding="utf-8") for path in _API.rglob("*.py")}
    assert len(sources) >= 15, "the API package moved, and this looked at nothing"
    found = {
        str(path.relative_to(_API)): hits for path, text in sources.items()
        if (hits := [line for line in text.splitlines() if re.search(r"state\.(repo|conn)\b", line)])
    }
    assert found == {"app.py": ["    app.state.conn = conn", "    app.state.repo = Repository(conn)"]}


def test_a_requests_repository_is_its_own_and_closed_after_it(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[Repository] = []
    count = Repository.catalog_counts
    monkeypatch.setattr(Repository, "catalog_counts", lambda self: opened.append(self) or count(self))
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/health").json()["status"] == "ok"
    assert len({id(r.conn) for r in opened} | {id(app.state.conn)}) == 3
    for repo in opened:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            repo.conn.execute("SELECT 1")


def test_a_write_left_uncommitted_is_rolled_back_and_said(app, caplog: pytest.LogCaptureFixture) -> None:
    @app.get("/forgets")
    def forgets(repo: publish_router.RepoDep) -> dict:
        repo.conn.execute("INSERT INTO accounts(name) VALUES ('half-written')")
        return {}

    with caplog.at_level(logging.ERROR, logger="registry.auth"):
        assert TestClient(app).get("/forgets").status_code == 200
    assert "GET /forgets left a write uncommitted" in caplog.text
    assert app.state.repo.account_by_name("half-written") is None


def test_a_publish_goes_on_after_its_request_is_gone(settings: Settings) -> None:
    """A client that hangs up cancels the await, closing the request's repository, and not the thread. The run writes
    on its own: on the request's it would store the files and then fail to catalogue them."""
    create_app(settings)
    running, gone, ended = threading.Event(), threading.Event(), threading.Event()
    wrote: list[int] = []

    def slow_publish(*, repo: Repository, gate: object) -> None:
        running.set()
        assert gone.wait(30)
        wrote.append(repo.create_account("late"))
        ended.set()

    async def hang_up() -> None:
        task = asyncio.create_task(publish_router._run_queued(slow_publish, None, settings))
        assert await asyncio.to_thread(running.wait, 30)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        gone.set()
        assert await asyncio.to_thread(ended.wait, 30)

    asyncio.run(hang_up())
    assert wrote


def test_a_database_that_will_not_open_gives_the_publish_permit_back(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run releases the permit in its own `finally`, which a failure before it starts never reaches."""
    class Gate:
        released = 0

        def release(self) -> None:
            self.released += 1

    def refuse(_: Path) -> sqlite3.Connection:
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(publish_router, "connect", refuse)
    gate = Gate()
    with pytest.raises(sqlite3.OperationalError):
        asyncio.run(publish_router._run_queued(lambda **_: None, gate, settings))
    assert gate.released == 1


def test_a_read_beside_a_long_write_neither_fails_nor_waits_for_it(
    client: TestClient, seed: Callable[..., ModuleManifest], settings: Settings
) -> None:
    """A publish holds the database while it writes its claims. A page read meanwhile answers, and is counted after."""
    seed("just-dna-seq", "coronary", "1.0.0", genes=["LPA"], categories=["cardio"], created_at="2025-03-01T00:00:00Z")
    path = "/api/v1/modules/just-dna-seq/coronary"
    views = client.get(path).json()["views"]
    with closing(connect(settings.db_path)) as writer:
        writer.execute("UPDATE modules SET stars = stars")
        assert writer.in_transaction
        began = time.monotonic()
        assert client.get(path).status_code == 200
        assert time.monotonic() - began < 4, "the read waited for the write (connect's own wait is 5 s)"
        writer.rollback()
    client.app.state.counts.drain()
    assert client.get(path).json()["views"] == views + 2


def test_every_read_of_a_burst_is_counted(app, seed: Callable[..., ModuleManifest], repo: Repository) -> None:
    """On 0.43.1 a third of a burst like this went uncounted on the polygon: 204 of 641."""
    seed("just-dna-seq", "coronary", "1.0.0", genes=["LPA"], categories=["cardio"], created_at="2025-03-01T00:00:00Z")
    start = threading.Barrier(_CALLERS)

    def read(_: int) -> int:
        client = TestClient(app)
        start.wait(30)
        return sum(client.get("/api/v1/modules/just-dna-seq/coronary").status_code == 200 for _ in range(10))

    with ThreadPoolExecutor(_CALLERS) as pool:
        answered = sum(pool.map(read, range(_CALLERS)))
    app.state.counts.close()
    assert answered == _CALLERS * 10
    assert repo.get_module_row("just-dna-seq", "coronary")["views"] == answered
