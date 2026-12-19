"""`scripts/sweep-ledger.py` (desk #794): the row it writes is the row it later recognizes, per box, and the table is
appended in place without touching the notes around it. Reading the boxes is a release-time leg, not tested here.
"""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("sweep_ledger", ROOT / "scripts" / "sweep-ledger.py")
ledger = importlib.util.module_from_spec(_spec)
sys.modules["sweep_ledger"] = ledger
_spec.loader.exec_module(ledger)

RUN = {
    "id": "20261213T163103.582421Z-upgrade",
    "invocation": "registry --mode test upgrade --apply --online -n a|b",
    "started": "2026-12-13T16:31:04Z",
    "ended": "2026-12-13T16:41:31Z",
    "outcome": "ok",
}


def test_a_row_is_recognized_by_its_box_and_run() -> None:
    row = ledger.row("polygon", RUN, {"published": 51, "unchanged": 1})
    assert ledger.ROW_KEY.findall(row) == [("polygon", RUN["id"])]
    assert "| 10.4 |" in row and "51 published, 1 unchanged" in row
    assert "`upgrade --apply --online -n a\\|b`" in row  # the mode prefix dropped, a pipe escaped


def test_a_run_without_an_end_or_a_sweep_still_makes_a_row() -> None:
    row = ledger.row("production", {**RUN, "ended": None, "outcome": "never ended"}, None)
    assert "| ? |" in row and "no sweep kept" in row
    assert ledger.ROW_KEY.findall(row) == [("production", RUN["id"])]


def test_rows_go_into_the_sweeps_table_and_nowhere_else() -> None:
    notes = "# Notes\n\n## Standing\n\n- a line\n"
    first = ledger.with_rows(notes, ["| r1 |"])
    assert first.startswith(notes.rstrip("\n"))
    assert first.endswith("|---|---|---|---|---|---|---|\n| r1 |\n")
    second = ledger.with_rows(first, ["| r2 |"])
    assert second == first + "| r2 |\n"
    # A section after the table stays after it, whole.
    followed = first + "\n## Later\n\n- kept\n"
    third = ledger.with_rows(followed, ["| r2 |"])
    assert third == first + "| r2 |\n\n## Later\n\n- kept\n"


def test_the_lead_notes_table_reads_back() -> None:
    # Floor: the committed table parses, so a rerun appends nothing it already holds.
    notes = (ROOT / "docs" / "seats" / "LEAD_NOTES.md").read_text(encoding="utf-8")
    keys = ledger.ROW_KEY.findall(notes)
    assert len(keys) >= 20
    assert {box for box, _ in keys} == {"polygon", "production"}
