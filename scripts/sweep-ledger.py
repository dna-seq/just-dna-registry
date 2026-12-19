#!/usr/bin/env python3
"""Every catalog sweep on the boxes, one row each, in the lead's notes (desk #794).

    uv run --no-sync python scripts/sweep-ledger.py            # append the sweeps not yet in the table
    uv run --no-sync python scripts/sweep-ledger.py --dry-run  # print them only

On 2026-12-13 the person asked how long the 0.37 sweeps took and why dry runs are longer, and the answer took a
search of old transcripts, which expire. Every `registry upgrade` keeps `run.json` (its invocation, start, end and
outcome) and `sweep.json` (counts by status) on its box, and a site admin reads both over REST (`GET /admin/runs`,
paths scrubbed). This script reads them on every box in `scripts/boxes.toml`, with each box's admin token from the
main checkout's `.env` (python-dotenv, never printed), and appends a row for each ended run whose id the table
does not hold yet: so it is safe to run any time, and however a sweep was started, it is counted.
`scripts/detached-run.py wait` runs it when the run it waited on was a sweep.

The table is the `## Sweeps` section at the end of docs/seats/LEAD_NOTES.md, kept whole when the notes are
rewritten. It only appends; the seat commits the notes.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path

from dotenv import dotenv_values

from just_dna_registry.client import RegistryClient

HERE = Path(__file__).resolve().parent
HEADING = "## Sweeps"
INTRO = (
    "Every `registry upgrade` on a box, appended by `scripts/sweep-ledger.py` (desk #794) from the box's own run\n"
    "records; `detached-run.py wait` runs it when a sweep ends. Kept whole when these notes are rewritten.\n"
)
COLUMNS = (
    "| started (UTC) | box | minutes | command | outcome | counts | run |\n|---|---|---|---|---|---|---|\n"
)
# A row's key is its box and run id: one invocation can sweep both boxes under one id (2026-12-06).
ROW_KEY = re.compile(r"^\| [^|]+ \| (\S+) \| .* \| `(\d{8}T\d{6}\.\d+Z-upgrade)` \|$", re.MULTILINE)


def main_checkout() -> Path:
    common = subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return Path(common).parent


def minutes(started: str | None, ended: str | None) -> str:
    if not started or not ended:
        return "?"
    seconds = (datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds()
    return f"{seconds / 60:.1f}"


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def row(box: str, run: dict, counts: dict[str, int] | None) -> str:
    command = re.sub(r"^registry (--mode \S+ )?", "", run["invocation"])
    tally = ", ".join(f"{n} {status}" for status, n in sorted(counts.items())) if counts else "no sweep kept"
    return (
        f"| {(run.get('started') or '?').replace('T', ' ').removesuffix('Z')} | {box} | "
        f"{minutes(run.get('started'), run.get('ended'))} | `{cell(command)}` | {cell(run.get('outcome') or '?')} | "
        f"{cell(tally)} | `{run['id']}` |"
    )


def ended_runs(client: RegistryClient) -> list[dict]:
    """The box's sweeps that are over: those that recorded an end, and those that never will, a later sweep having
    started on the box since (a process killed outright writes no end; production's of 2026-11-13). A run with no
    end and nothing after it may still be going, and waits for the next call."""
    found, page = [], 1
    while True:
        listing = client.runs(command="upgrade", page=page, per_page=100)
        found += listing["items"]
        if page * listing["per_page"] >= listing["total"]:
            break
        page += 1
    newest = max((run.get("started") or "" for run in found), default="")
    return [
        run if run.get("ended") else {**run, "outcome": run.get("outcome") or "never ended, no record kept"}
        for run in found
        if run.get("ended") or (run.get("started") or "") < newest
    ]


def new_rows(
    known: set[tuple[str, str]], boxes: dict[str, dict], tokens: dict[str, str | None]
) -> list[tuple[str, str]]:
    """(started, row) for every ended sweep on every box whose (box, run id) is not in `known`."""
    rows = []
    for box, entry in boxes.items():
        token = tokens.get(entry["token_env"])
        if not token:
            print(f"{box}: {entry['token_env']} is not set in .env; skipped", file=sys.stderr)
            continue
        with RegistryClient(entry["url"], token=token) as client:
            for run in ended_runs(client):
                if (box, run["id"]) in known:
                    continue
                sweep = client.run(run["id"]).get("sweep")
                rows.append((run.get("started") or "", row(box, run, (sweep or {}).get("counts"))))
    return sorted(rows)


def with_rows(notes: str, rows: list[str]) -> str:
    """The notes with the rows appended to the Sweeps table, which is made at the end when missing."""
    if HEADING + "\n" not in notes:
        notes = notes.rstrip("\n") + f"\n\n{HEADING}\n\n{INTRO}\n{COLUMNS}"
    start = notes.index(HEADING + "\n")
    following = notes.find("\n## ", start + len(HEADING))
    end = len(notes) if following == -1 else following + 1
    section = notes[start:end].rstrip("\n") + "\n" + "".join(r + "\n" for r in rows)
    return notes[:start] + section + ("\n" + notes[end:] if end < len(notes) else "")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Append the boxes' ended sweeps to the lead's notes (desk #794)."
    )
    parser.add_argument("--dry-run", action="store_true", help="print the new rows, write nothing")
    args = parser.parse_args()
    home = main_checkout()
    notes_path = home / "docs" / "seats" / "LEAD_NOTES.md"
    notes = notes_path.read_text(encoding="utf-8")
    boxes = tomllib.loads((HERE / "boxes.toml").read_text(encoding="utf-8"))
    rows = [r for _, r in new_rows(set(ROW_KEY.findall(notes)), boxes, dotenv_values(home / ".env"))]
    for r in rows:
        print(r)
    if not rows:
        print("no sweep to add")
    elif not args.dry_run:
        notes_path.write_text(with_rows(notes, rows), encoding="utf-8")
        print(f"{len(rows)} row(s) appended to {notes_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
