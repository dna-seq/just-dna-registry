"""Keep the store's `index.json` saying what the catalog says (D9). A backend with no index (`local`) is left alone.

Every change to the catalog passes one of two doors: the end of a write request on the server, and the end of a
`registry` run. Each asks here for a refresh, and the server asks once at boot; no command or route does by itself. A
refresh rebuilds the index whole and writes it only when it says something new, so asking too often costs a read of
the database and nothing else. **It never fails what asked for it**: the publish is done, its files are stored, and an
index that could not be written is logged, shown on `/health`, and made good by the next refresh.
"""

import contextlib
import logging
import sqlite3
import threading
from collections.abc import Iterator
from typing import Any

from just_dna_registry.catalog_index import CatalogIndex
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import REQUEST_WAIT_MS, open_repository
from just_dna_registry.db.schema import connect
from just_dna_registry.maintenance import db_digest
from just_dna_registry.services.index_build import build_index
from just_dna_registry.storage.base import StorageBackend

logger = logging.getLogger(__name__)

#: How long a stopping server waits for the refresh it still owes.
CLOSE_SECONDS = 30.0


class IndexKeeper:
    """One process's writer of the index, for the backend handed to it."""

    def __init__(self, settings: Settings, storage: StorageBackend) -> None:
        self._settings = settings
        self._write = getattr(storage, "write_index", None)
        self._watch: sqlite3.Connection | None = None  # see `_commits`
        self._watched: tuple[int, int] | None = None
        self._seen: tuple[int, int, int] | None = None  # `_commits` when the index was last brought up to it
        self._error: str | None = None
        self._refreshing = threading.Lock()
        self._asked = threading.Condition()
        self._pending = False
        self._busy = False
        self._closing = False
        self._thread: threading.Thread | None = None

    @property
    def keeps_one(self) -> bool:
        return self._write is not None

    def _commits(self) -> tuple[int, int, int]:
        """What moves with every commit another connection makes: SQLite's `data_version`, and the file it speaks for.
        A count and not a comparison of contents: a catalog changed by another process and changed back by this one
        reads the same, while the store holds what that process wrote in between.

        `data_version` compares only with itself on one connection, so this one is kept, and never writes. Asked of
        SQLite and never read off the file (0.43.2): closing any descriptor of the file drops every lock this process
        holds on it, so an operator's command could write in the middle of the server's own write."""
        path = self._settings.db_path
        at = path.stat()
        file = (at.st_dev, at.st_ino)
        if self._watch is None or self._watched != file:
            self._unwatch()
            self._watch, self._watched = connect(path), file
            self._watch.execute(f"PRAGMA busy_timeout = {REQUEST_WAIT_MS}")
        return (*file, int(self._watch.execute("PRAGMA data_version").fetchone()[0]))

    def _unwatch(self) -> None:
        if self._watch is not None:
            self._watch.close()
        self._watch = self._watched = self._seen = None

    def _build(self) -> CatalogIndex:
        with open_repository(self._settings.db_path) as repo:
            return build_index(repo, self._settings)

    def refresh(self) -> bool:
        """Bring the index up to the catalog now. True when it is; False, logged, when it could not be written."""
        if self._write is None:
            return True
        with self._refreshing:
            try:
                commits = self._commits()  # read first: a commit during the build is then one not seen yet
                if commits == self._seen:
                    return True
                commit = self._write(self._build)
            except Exception as exc:  # noqa: BLE001 - whatever failed, the write that asked for this is already done
                self._error = type(exc).__name__
                logger.warning("the store's index is behind the catalog, until the next change: %s", exc)
                return False
            self._seen, self._error = commits, None
            if commit is not None:
                logger.info("the store's index was written: %s", commit)
            return True

    def status(self) -> dict[str, Any]:
        """For `/health`: whether the index says what the catalog says, and the kind of failure when it does not."""
        owed = self._pending or self._busy or self._seen is None
        state = "behind" if self._error else "pending" if owed else "current"
        return {"state": state, "error": self._error}

    # ── The server's side: asked from a request, done on a thread, several asks as one ─────────────────────────

    def ask(self) -> None:
        if self._write is None:
            return
        with self._asked:
            self._pending = True
            if self._thread is None:
                self._thread = threading.Thread(target=self._serve, name="index-keeper", daemon=True)
                self._thread.start()
            self._asked.notify()

    def _serve(self) -> None:
        while True:
            with self._asked:
                self._asked.wait_for(lambda: self._pending or self._closing)
                if not self._pending:
                    return
                # An ask that lands while the refresh runs sets the flag again, and gets a refresh of its own.
                self._pending, self._busy = False, True
            self.refresh()
            with self._asked:
                self._busy = False

    def close(self) -> None:
        """Finish the refresh still owed, for at most `CLOSE_SECONDS`; the next boot does what is left."""
        with self._asked:
            self._closing = True
            self._asked.notify()
        if self._thread is not None:
            self._thread.join(CLOSE_SECONDS)
        if self._refreshing.acquire(blocking=False):  # else a refresh outlived the wait, and still reads
            self._unwatch()
            self._refreshing.release()


@contextlib.contextmanager
def refreshed_after(settings: Settings, storage: StorageBackend) -> Iterator[None]:
    """Around a `registry` command: refresh the index once at its end if the command changed the catalog, however it
    ended. A sweep that failed on one module published the others."""
    before = db_digest(settings.db_path.resolve())
    try:
        yield
    finally:
        after = db_digest(settings.db_path.resolve())
        if after is not None and after != before:
            keeper = IndexKeeper(settings, storage)
            keeper.refresh()
            keeper.close()
