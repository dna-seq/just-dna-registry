"""Cap each test process's thread pools at half its share of the physical cores: cores / test processes beside it / 2.

The person, 2026-12-25: "Scale threads to real cores number. 48 threads is not speedup, it is slowdown." Every pool
(polars, rayon, tokio, BLAS) defaults to one thread per logical core, so six test files at once on a machine of four cores
opened six pools of eight. Halved the same day, because several agents' test runs stack on one machine and none sees the
others ("stacked pytests still waste thread switching context without real benefit"). `scripts/whale-suite.sh` says how many run at once in `REGISTRY_TEST_WORKERS`; a run that says
nothing is one process. A size already exported wins. `conftest.py` imports this first, because polars reads its size once,
at import. duckdb reads no variable, so its connections are not capped here."""

import os
from pathlib import Path

POOLS = (
    "POLARS_MAX_THREADS", "RAYON_NUM_THREADS", "TOKIO_WORKER_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
)


def physical_cores() -> int:
    """Distinct physical cores this process may run on, from Linux's topology; elsewhere the logical count."""
    topology = Path("/sys/devices/system/cpu")
    if not topology.is_dir() or not hasattr(os, "sched_getaffinity"):
        return os.cpu_count() or 1
    lists = [topology / f"cpu{cpu}" / "topology" / "thread_siblings_list" for cpu in os.sched_getaffinity(0)]
    return len({p.read_text(encoding="utf-8").strip() for p in lists if p.is_file()}) or os.cpu_count() or 1


def threads_per_process(cores: int, workers: int) -> int:
    return max(1, cores // max(1, workers) // 2)


CAP = threads_per_process(physical_cores(), int(os.environ.get("REGISTRY_TEST_WORKERS") or 1))
for pool in POOLS:
    os.environ.setdefault(pool, str(CAP))
