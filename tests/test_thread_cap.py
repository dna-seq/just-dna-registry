"""The test processes' thread pools share the physical cores (`thread_cap`)."""

import os

import polars as pl
import pytest
from thread_cap import POOLS, physical_cores, threads_per_process


def test_polars_took_the_cap() -> None:
    """Fails where something imports polars before the cap is set, or polars stops reading the variable."""
    assert all(int(os.environ[pool]) >= 1 for pool in POOLS)
    assert pl.thread_pool_size() == int(os.environ["POLARS_MAX_THREADS"])


@pytest.mark.parametrize(("cores", "workers", "threads"), [(4, 1, 2), (4, 6, 1), (8, 4, 1), (16, 4, 2), (1, 0, 1)])
def test_a_share_is_never_less_than_one_thread(cores: int, workers: int, threads: int) -> None:
    assert threads_per_process(cores, workers) == threads
    assert 1 <= physical_cores() <= (os.cpu_count() or 1)
