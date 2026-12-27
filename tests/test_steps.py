"""The publish's step log (`steps.py`): JSON lines on the standard logger, one `task_uuid` per request."""

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_v05 import _files

from just_dna_registry.steps import start_step

LOGGER = "just_dna_registry.steps"


class _Kept(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[dict] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(json.loads(record.getMessage()))


@pytest.fixture
def kept() -> Iterator[_Kept]:
    """On the logger itself: `create_app` replaces the root's handlers, `caplog`'s with them."""
    logger, handler = logging.getLogger(LOGGER), _Kept()
    before = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    yield handler
    logger.setLevel(before)
    logger.removeHandler(handler)


def test_a_nested_block_shares_the_task_and_the_next_request_has_its_own(kept: _Kept) -> None:
    with start_step("outer", size=3) as outer:
        outer.log("seen", where=Path("a/b"))
        with start_step("inner") as inner:
            inner.add_success_fields(rows=2)
    with start_step("outer"):
        pass
    lines = kept.lines
    first, second = lines[:5], lines[5:]
    assert [(line["action_type"], line.get("action_status") or line["message_type"]) for line in first] == [
        ("outer", "started"), ("outer", "seen"), ("inner", "started"), ("inner", "succeeded"), ("outer", "succeeded"),
    ]
    assert first[0]["size"] == 3 and first[1]["where"] == "a/b" and first[3]["rows"] == 2
    assert len({line["task_uuid"] for line in first}) == 1
    assert {line["task_uuid"] for line in first}.isdisjoint({line["task_uuid"] for line in second})


def test_a_failure_is_logged_and_still_raised(kept: _Kept) -> None:
    with pytest.raises(ValueError, match="no such row"), start_step("outer") as step:
        step.add_success_fields(rows=2)
        raise ValueError("no such row")
    last = kept.lines[-1]
    assert (last["action_status"], last["exception"], last["reason"]) == ("failed", "ValueError", "no such row")
    assert "rows" not in last


def test_nothing_is_serialised_below_debug(kept: _Kept) -> None:
    class Loud:
        def __str__(self) -> str:
            raise AssertionError("serialised with debug off")

    logging.getLogger(LOGGER).setLevel(logging.INFO)
    with start_step("outer", field=Loud()) as step:
        step.log("seen", field=Loud())
    assert not kept.lines


def test_a_real_publish_writes_its_steps(
    client: TestClient, api_key: str, kept: _Kept,
) -> None:
    answer = client.post(
        "/api/v1/modules/just-dna-seq/cardio/versions", data={"version": "1.0.0"}, files=_files(),
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert answer.status_code == 201, answer.text
    lines = kept.lines
    assert len({line["task_uuid"] for line in lines}) == 1
    assert {"validated", "compiled"} <= {line.get("message_type") for line in lines}
    assert lines[0]["action_status"] == "started" and lines[-1]["action_status"] == "succeeded"
    assert lines[-1]["digest"] == answer.json()["artifact"]["digest"]
