"""`scripts/sweep-check.py` (desk #1375): what counts as a move, and that a forecast is held to in both directions.
Reading the boxes is a deploy-time leg, tried on the sweeps of 2026-12-21 and 2026-12-25, not tested here.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import pytest

from just_dna_registry.sweep_report import PUBLISHED, UNCHANGED, WOULD_UPGRADE

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sweep_check", ROOT / "scripts" / "sweep-check.py")
check = importlib.util.module_from_spec(_spec)
sys.modules["sweep_check"] = check
_spec.loader.exec_module(check)

CLOSURE = {"closed_at": "2026-08-21T13:27:57Z", "closed_by": "someone", "signature": None}


def manifest(*, closure: dict | None = CLOSURE, module_hash: str = "h1", signature: str = "s1", count: int = 3) -> dict:
    return {
        "content_signature": signature,
        "stats": {"variant_count": count},
        "verification": {"closure": closure, "module_hash": module_hash},
        "compilation": {
            "compiler_version": "just-dna-compiler 9",
            "warnings_summary": {} if closure else {"module_not_closed": 1},
        },
    }


def item(label: str, status: str, code: str, **extra: float) -> dict:
    return {"label": label, "status": status, "code": code, **extra}


def test_nothing_moved_is_nothing_found() -> None:
    found = check.compare({"a/b": (manifest(), manifest()), "a/c": (manifest(closure=None), manifest(closure=None))})
    assert found.moves == {}
    assert (found.closed, found.not_closed_warnings) == (1, 1)


@pytest.mark.parametrize(
    ("after", "kind", "says"),
    [
        (manifest(closure=None), "closure", "lost"),
        (manifest(closure={**CLOSURE, "closed_by": "another"}), "closure", "changed"),
        (manifest(module_hash="h2"), "closure", "another module_hash"),
        (manifest(signature="s2"), "signature", "s1 -> s2"),
        (manifest(count=4), "count", "3 -> 4"),
    ],
)
def test_each_kind_of_move_is_found_alone(after: dict, kind: str, says: str) -> None:
    moves = check.compare({"a/b": (manifest(), after)}).moves
    assert list(moves) == [(kind, "a/b")]
    assert says in moves[kind, "a/b"]


def test_a_module_hash_binds_nothing_where_there_is_no_closure() -> None:
    pair = (manifest(closure=None), manifest(closure=None, module_hash="h2"))
    assert check.compare({"a/b": pair}).moves == {}


def test_a_manifest_with_no_verification_block_reads_as_not_closed() -> None:
    bare = {**manifest(), "verification": None}
    assert check.compare({"a/b": (bare, manifest())}).moves == {("closure", "a/b"): "closure gained"}


def test_the_forecast_is_held_to_in_both_directions() -> None:
    moves = {("signature", "a/b"): "s1 -> s2"}
    assert check.against_forecast(moves, [("signature", "a/b")]) == []
    assert check.against_forecast(moves, [("signature", "*")]) == []
    unforecast = check.against_forecast(moves, [])
    assert len(unforecast) == 1 and unforecast[0].startswith("not forecast: signature of a/b")
    # Another kind on the same module is no excuse, and its own forecast then did not happen either.
    assert len(check.against_forecast(moves, [("count", "a/b")])) == 2
    assert check.against_forecast({}, [("count", "*")]) == ["forecast, and did not happen: count of *"]


def test_runs_are_read_together_oldest_first() -> None:
    first = [item("a/b@1.0.0", PUBLISHED, "1.0.1", seconds=9.0), item("a/c@2.0.0", "failed", "TimeoutException")]
    again = [item("a/b@1.0.1", UNCHANGED, "current"), item("a/c@2.0.0", PUBLISHED, "2.0.1")]
    alone = check.merge([first])
    assert (alone["a/c"].status, alone["a/c"].after) == ("failed", None)  # a reason is never read as a version
    both = check.merge([first, again])
    assert [(o.before, o.after, o.status) for o in both.values()] == [
        ("1.0.0", "1.0.1", PUBLISHED), ("2.0.0", "2.0.1", PUBLISHED),
    ]
    assert (both["a/b"].seconds, both["a/c"].seconds) == (9.0, None)


def test_a_dry_run_is_refused() -> None:
    with pytest.raises(check.NothingToCheck):
        check.merge([[item("a/b@1.0.0", WOULD_UPGRADE, "contract_gap")]])


@pytest.mark.parametrize(
    ("invocation", "whole"),
    [
        ("registry --mode prod upgrade --apply", True),
        ("registry --mode test upgrade --apply --online --jobs 3", True),
        ("registry --mode test upgrade --dry-run --compile", False),
        ("registry upgrade --apply -n just-dna-seq -m cancer -j 1", False),
        ("registry upgrade --apply --namespace=just-dna-seq", False),
        ("registry upgrade --apply --limit 5", False),
    ],
)
def test_the_run_taken_unasked_is_one_over_the_whole_catalog(invocation: str, whole: bool) -> None:
    assert check.whole_catalog_apply(invocation) is whole


def test_the_sample_spans_the_sizes_and_keeps_what_moved() -> None:
    sizes = {f"a/{n}": n for n in range(9)}
    assert check.sample(sizes, 3, set()) == ["a/0", "a/4", "a/8"]
    assert check.sample(sizes, 1, {"a/2", "gone/away"}) == ["a/2", "a/8"]
    assert check.sample({"a/1": 1}, 3, set()) == ["a/1"]


def test_a_download_that_cannot_run_is_trouble_and_never_a_pass() -> None:
    outcomes = [check.Outcome(f"a/{n}", "1", PUBLISHED, "2", after="2") for n in range(3)]

    class Refusing:
        def assert_compatible(self) -> None:
            raise RuntimeError("another format")

    class Broken:
        def assert_compatible(self) -> None: ...

        def download(self, *_args: object, **_kwargs: object) -> None:
            raise RuntimeError("429 rate_limited")

    assert len(check.download_trouble(Refusing(), outcomes)) == 1
    assert len(check.download_trouble(Broken(), outcomes)) == 3


def test_a_misspelled_forecast_is_refused() -> None:
    assert check.parse_expected("count:a/b") == ("count", "a/b")
    for wrong in ("counts:a/b", "count", "count:b", "count:a/b/c"):
        with pytest.raises(argparse.ArgumentTypeError):
            check.parse_expected(wrong)
