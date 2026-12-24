"""Popularity counters (views, search hits, downloads), tallied in memory and written by one thread per process (0.43.2).

A counter is bumped inside a read, and SQLite lets one writer in at a time, whose commit waits for every reader. Written
in the read, each bump either held the page up or, given up after a quarter of a second, was lost: 204 of 641 in a burst on
the polygon. Here a read adds to a tally and goes on, and a thread writes the tally about once a second, in one transaction.
A database that stays busy costs a later write and no count; a process killed outright loses what it had not written, a
second's worth.
"""

import logging
import sqlite3
import threading
from collections import Counter
from contextlib import closing
from pathlib import Path

from just_dna_registry.db.schema import connect

_log = logging.getLogger("registry.catalog")

#: How long a tally gathers before it is written, and between two tries at a busy database.
GATHER_SECONDS = 1.0
#: How long one try waits for another connection's write, and a stopping server for the last one.
_WAIT_MS = 30_000

#: One counter: the statement that adds `?` to it, and the parameters that follow the amount.
Bump = tuple[str, tuple[object, ...]]


class Counts:
    """One process's tally for one catalog, and its only writer."""

    def __init__(self, db_path: Path, *, wait_ms: int = _WAIT_MS) -> None:
        self._db_path = Path(db_path)
        self._wait_ms = wait_ms
        self._tally: Counter[Bump] = Counter()
        self._changed = threading.Condition()  # guards the tally, the thread and `_closing`
        self._writing = threading.Lock()  # one drain at a time
        self._thread: threading.Thread | None = None
        self._closing = False

    def add(self, sql: str, params: tuple[object, ...]) -> None:
        with self._changed:
            self._tally[(sql, params)] += 1
            if self._thread is None and not self._closing:
                self._thread = threading.Thread(target=self._serve, name="counts", daemon=True)
                self._thread.start()

    def drain(self) -> bool:
        """Write what is tallied now. False when the database stayed busy: the tally is kept for the next try."""
        with self._writing:
            with self._changed:
                batch, self._tally = self._tally, Counter()
            if not batch or not self._db_path.exists():  # never make a catalog in order to count in it
                return True
            try:
                with closing(connect(self._db_path)) as conn:
                    conn.execute(f"PRAGMA busy_timeout = {self._wait_ms}")
                    for (sql, params), times in batch.items():
                        conn.execute(sql, (times, *params))
                    conn.commit()
            except sqlite3.Error as exc:
                if getattr(exc, "sqlite_errorcode", 0) & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    _log.info("counters wait, the database is in use: %d", batch.total())
                    with self._changed:
                        self._tally.update(batch)
                    return False
                _log.exception("%d counts were dropped", batch.total())
            return True

    def _serve(self) -> None:
        """Lives as long as there is something to write, so an idle process keeps no thread for this."""
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._closing, timeout=GATHER_SECONDS)
            self.drain()
            with self._changed:
                if not self._tally or self._closing:
                    self._thread = None
                    return

    def close(self) -> None:
        """Write the last tally. What is counted after this is not written by a thread, only by a `drain`."""
        with self._changed:
            self._closing = True
            thread = self._thread
            self._changed.notify_all()
        if thread is not None:
            thread.join(self._wait_ms / 1000 + 5)
        if not self.drain():
            _log.warning("the last counts were not written, the database is in use")
