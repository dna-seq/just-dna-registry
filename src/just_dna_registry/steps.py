"""What a publish did, step by step, as JSON lines on the standard logger at DEBUG.

One `start_step` block is one unit of work: a `started` line, a line per `Step.log`, and a `succeeded` or `failed` line at
its end. Every line of a request carries the same `task_uuid`, nested blocks included, so two publishes running at once can
be told apart. Shown under `REGISTRY_DEBUG`; below DEBUG nothing is serialised.
"""

import json
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

_log = logging.getLogger(__name__)

_task: ContextVar[str | None] = ContextVar("registry_step_task", default=None)


class _JsonLine:
    """Serialised only when a handler writes the record: a field that will not serialise is then `logging`'s own error to
    report, never a reason for the publish to fail."""

    def __init__(self, fields: dict[str, Any]) -> None:
        self._fields = fields

    def __str__(self) -> str:
        return json.dumps(self._fields, default=str)


class Step:
    def __init__(self, action_type: str, task_uuid: str) -> None:
        self._head = {"task_uuid": task_uuid, "action_type": action_type}
        self._success: dict[str, Any] = {}

    def _write(self, **fields: Any) -> None:
        _log.debug("%s", _JsonLine({**self._head, **fields}))

    def log(self, message_type: str, **fields: Any) -> None:
        self._write(message_type=message_type, **fields)

    def add_success_fields(self, **fields: Any) -> None:
        """Fields for the `succeeded` line; a failed step never shows them."""
        self._success.update(fields)


@contextmanager
def start_step(action_type: str, **fields: Any) -> Iterator[Step]:
    """Log one unit of work around the block. An exception is logged as `failed` and goes on to the caller."""
    task_uuid = _task.get() or str(uuid.uuid4())
    token = _task.set(task_uuid)
    step = Step(action_type, task_uuid)
    step._write(action_status="started", **fields)
    try:
        yield step
    except BaseException as exc:
        step._write(action_status="failed", exception=type(exc).__qualname__, reason=str(exc))
        raise
    else:
        step._write(action_status="succeeded", **step._success)
    finally:
        _task.reset(token)
