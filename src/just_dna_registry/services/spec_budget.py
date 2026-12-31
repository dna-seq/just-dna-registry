"""
How much spec this process reads at once, in unpacked bytes.

Validating a spec holds its tables in memory at many times their size: `pathogenic`, 199 MB unpacked, peaked at
6.8 GB (2026-12-16), and a 200,000-row score table took 817 MB from a 3.3 MB archive. Nothing bounded how many such
requests ran together, and the threadpool runs forty, so a handful of large uploads could spend a box's memory.

The bound is on the **sum** of unpacked bytes in flight, not on a count of "large" specs: with a threshold, forty
specs just under it are as bad as the case it was written for. One spec is always admitted when nothing else is, so
the budget never refuses what `max_extracted_bytes` allows. A spec of a few hundred kilobytes, which is most of
them, is not counted: it must never wait behind a panel.

Two lanes, as `EnrichmentGate` has, for the same reason: a dry run has a caller waiting and is refused at once; a
publish has spent an upload and waits, in the coroutine. Process-local: `registry upgrade` and `revalidate` are other
processes and are not counted here.
"""

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

import anyio.to_thread

logger = logging.getLogger("registry.spec_budget")

#: A spec this small a fraction of the budget is never counted: 1 MiB of the default 512. Forty of them, one per
#: threadpool worker, are under a tenth of the budget.
EXEMPT_FRACTION = 512


class Releasable(Protocol):
    def release(self) -> None: ...


class Permits:
    """Several permits released together, once. What a worker's `finally` is handed as its one `gate`."""

    def __init__(self, *held: Releasable | None) -> None:
        self._held = [permit for permit in held if permit is not None]
        self._lock = threading.Lock()

    def release(self) -> None:
        with self._lock:
            held, self._held = self._held, []
        for permit in held:
            permit.release()


class _Lease:
    def __init__(self, budget: "SpecBudget", charge: int) -> None:
        self._budget, self._charge = budget, charge

    def release(self) -> None:
        charge, self._charge = self._charge, 0
        self._budget._give_back(charge)


class SpecBudget:
    def __init__(self, capacity: int, *, poll_seconds: float = 0.5) -> None:
        self.capacity = max(1, capacity)
        self.exempt = self.capacity // EXEMPT_FRACTION
        self.poll_seconds = max(0.01, poll_seconds)
        self._in_use = 0
        self._lock = threading.Lock()

    @property
    def in_use(self) -> int:
        with self._lock:
            return self._in_use

    def try_acquire(self, size: int) -> _Lease | None:
        """A lease on `size` unpacked bytes, or `None` when what is running leaves no room. Never blocks."""
        if size <= self.exempt:
            return _Lease(self, 0)
        charge = min(size, self.capacity)  # so a spec over the whole budget still runs, alone
        with self._lock:
            if self._in_use + charge > self.capacity:
                return None
            self._in_use += charge
        return _Lease(self, charge)

    async def wait_for_room(self, size: int, *, label: str) -> None:
        """Wait, without a deadline, until `size` would fit. Takes nothing: the caller asks again.

        Asking again rather than holding is what lets a publish give its enrichment permit back while it waits; a
        publish that kept it would turn every `/check` away for as long as one large validation runs.
        """
        charge = min(size, self.capacity)
        started = time.monotonic()
        logger.info("%s waits for room to read %d unpacked bytes (%d in use of %d)",
                    label, size, self.in_use, self.capacity)
        while self.in_use + charge > self.capacity:
            await asyncio.sleep(self.poll_seconds)
        logger.info("%s waited %.1fs for room", label, time.monotonic() - started)

    def _give_back(self, charge: int) -> None:
        with self._lock:
            self._in_use -= charge


async def run_holding[T](permit: Releasable, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    """`fn(...)` on a threadpool worker, `permit` released by the worker when it ends.

    By the worker, because a request that times out or hangs up cancels the await and not the thread: released on
    this side, the room would be free while the spec is still in memory. The one exception is a request cancelled
    before its worker started, which would otherwise hold its room for the life of the process.

    The thread is abandoned on a cancel, said out loud: since anyio 4.17 a worker not marked so is waited for, and
    starlette's `run_in_threadpool` cannot mark it, so a request past its deadline got its `504` only once the work ended.
    """
    started = threading.Event()

    def work() -> T:
        started.set()
        try:
            return fn(*args, **kwargs)
        finally:
            permit.release()

    try:
        return await anyio.to_thread.run_sync(work, abandon_on_cancel=True)
    except BaseException:
        if not started.is_set():
            permit.release()
        raise
