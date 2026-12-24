"""The serving process and an ops command share one SQLite file without wedging each other (0.38.4).

On 2026-12-15 production answered a search with a 500: an ops command's digest was one long read of the catalog,
the search's counter could not commit past it, and the transaction left open then refused every other
connection, ops commands included, until the server's next write.
"""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from just_dna_registry import maintenance
from just_dna_registry.db.counts import Counts
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect, init_db


@pytest.fixture
def db(tmp_path: Path) -> Path:
    path = tmp_path / "registry.db"
    conn = connect(path)
    init_db(conn)
    conn.execute("INSERT INTO accounts(name) VALUES ('ns')")
    conn.execute("INSERT INTO namespaces(name, account_id) VALUES ('ns', 1)")
    conn.execute("INSERT INTO modules(namespace, name, title, description) VALUES ('ns', 'm', 'M', 'as published')")
    conn.commit()
    conn.close()
    return path


@pytest.fixture
def server(db: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(db)
    conn.execute("PRAGMA busy_timeout = 50")
    yield conn
    conn.close()


@pytest.fixture
def reader(db: Path) -> Iterator[sqlite3.Connection]:
    """Another process in the middle of a long read: it holds SHARED until closed."""
    conn = sqlite3.connect(db, isolation_level=None)
    conn.execute("BEGIN")
    conn.execute("SELECT count(*) FROM modules").fetchone()
    yield conn
    conn.close()


def _other_connection_writes(db: Path) -> None:
    other = sqlite3.connect(db, timeout=0.05)
    try:
        other.execute("UPDATE modules SET stars = stars + 1")
        other.commit()
    finally:
        other.close()


def _counts(conn: sqlite3.Connection) -> tuple[int, int, int]:
    return tuple(conn.execute("SELECT views, search_hits, downloads FROM modules").fetchone())


def test_a_failed_commit_is_undone_and_lets_other_connections_in(
    db: Path, server: sqlite3.Connection, reader: sqlite3.Connection
) -> None:
    server.execute("UPDATE modules SET description = 'told it failed'")
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        server.commit()
    reader.close()

    assert not server.in_transaction
    _other_connection_writes(db)
    server.execute("UPDATE modules SET views = 1")
    server.commit()  # must not carry the failed write with it
    assert server.execute("SELECT description FROM modules").fetchone()[0] == "as published"


def _count_one_of_each(repo: Repository) -> None:
    repo.increment_search_hits([1])
    repo.increment_views("ns", "m")
    repo.increment_downloads("ns", "m")


def test_counters_wait_for_a_busy_database_and_none_is_lost(
    db: Path, server: sqlite3.Connection, reader: sqlite3.Connection
) -> None:
    counts = Counts(db, wait_ms=50)
    repo = Repository(server, counts)
    _count_one_of_each(repo)
    _count_one_of_each(repo)
    assert counts.drain() is False
    assert _counts(server) == (0, 0, 0)

    _count_one_of_each(repo)  # joins what waits
    reader.close()
    _other_connection_writes(db)
    assert counts.drain() is True
    assert _counts(server) == (3, 3, 3)
    counts.close()
    assert _counts(server) == (3, 3, 3)


def test_the_tally_is_written_unasked_and_its_thread_ends(db: Path, server: sqlite3.Connection) -> None:
    counts = Counts(db)
    _count_one_of_each(Repository(server, counts))
    thread = counts._thread
    assert thread is not None
    thread.join(20)
    assert not thread.is_alive()
    assert _counts(server) == (1, 1, 1)
    _count_one_of_each(Repository(server, counts))
    counts.close()
    assert _counts(server) == (2, 2, 2)


def test_a_count_that_cannot_be_written_is_logged_and_stops_nothing(
    db: Path, server: sqlite3.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    server.execute("ALTER TABLE modules RENAME COLUMN views TO gone")
    server.commit()
    counts = Counts(db)
    Repository(server, counts).increment_views("ns", "m")
    assert counts.drain() is True
    assert "1 counts were dropped" in caplog.text and "no such column" in caplog.text
    counts.close()


def test_a_tally_makes_no_catalog(tmp_path: Path) -> None:
    counts = Counts(tmp_path / "gone" / "registry.db")
    counts.add("UPDATE modules SET views = views + ?", ())
    counts.close()
    assert not (tmp_path / "gone").exists()


def test_the_run_digest_does_not_hold_the_catalog_while_it_reads(
    db: Path, server: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server commits in the middle of the dump, which is where it was shut out."""
    committed = []

    class MidDump:
        def __init__(self, hasher: object) -> None:
            self.hasher = hasher

        def update(self, data: bytes) -> None:
            if not committed:
                server.execute("UPDATE modules SET views = views + 1")
                server.commit()
                committed.append(True)
            self.hasher.update(data)

        def hexdigest(self) -> str:
            return self.hasher.hexdigest()

    before = maintenance.db_digest(db)
    real = maintenance.hashlib.sha256
    with monkeypatch.context() as patch:
        patch.setattr(maintenance.hashlib, "sha256", lambda *a: MidDump(real(*a)))
        during = maintenance.db_digest(db)
    assert committed and during == before  # the copy is the state at the start
    assert maintenance.db_digest(db) != before
    assert [p.name for p in db.parent.iterdir() if p.name.endswith(".tmp")] == []


def test_a_copy_of_a_locked_catalog_gives_up(db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """sqlite's backup alone would retry for ever, so a command beside a wedged server would hang."""
    monkeypatch.setattr(maintenance, "BACKUP_WAIT_SECONDS", 0.2)
    holder = sqlite3.connect(db, isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(sqlite3.OperationalError, match="stayed locked"):
            maintenance.db_digest(db)
    finally:
        holder.close()
    assert maintenance.db_digest(db)
    assert [p.name for p in db.parent.iterdir() if p.name.endswith(".tmp")] == []
