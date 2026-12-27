#!/usr/bin/env python3
"""Whether a catalog sweep did what was forecast, and nothing else (desk #1375).

    uv run --no-sync python scripts/sweep-check.py production
    uv run --no-sync python scripts/sweep-check.py production --expect signature:just-dna-seq/pharmgkb
    uv run --no-sync python scripts/sweep-check.py polygon --run RUN_ID --run RUN_ID --downloads 0

Read only, over REST, from here: the box's run record (`GET /admin/runs/{id}`), then each swept module's manifest
before and after. With no `--run` it takes the newest `upgrade --apply` over the whole catalog; name the runs, oldest
first, where single modules were run again after it. For every module the sweep published it compares:

- closure: the author's statement that the module is finished, whole, and the `module_hash` it is bound to;
- signature: `content_signature`, the identity of the module's data;
- count: `stats.variant_count`.

`--expect KIND:NAMESPACE/NAME` (repeatable; `NAMESPACE/NAME` may be `*`) is the forecast: KIND is one of the three, or
`unpublished` for a module expected to be held, refused, blocked or failed. Both ways are a failure: a move nobody forecast, and a
forecast that did not happen. With none given, nothing may move.

Then it downloads and verifies a sample of the successors: through the server, and, for a box with a `store` in
scripts/boxes.toml, from that store with no registry. The sample is the smallest, the middle and the largest
(`--downloads N` spreads N over the sizes) and every module that moved. It is a sample because the server counts each
artifact file it serves in the module's public download number. A download that could not run is a failure, never a pass.

Exit 0: everything as forecast. 1: something was not. 2: there was nothing to check.
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
import tomllib
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from dotenv import dotenv_values

from just_dna_registry.client import RegistryClient
from just_dna_registry.sweep_report import PUBLISHED, UNCHANGED, WOULD_UPGRADE

HERE = Path(__file__).resolve().parent
KINDS = ("closure", "signature", "count", "unpublished")
#: Options that narrow a sweep to part of the catalog.
NARROWING = ("-n", "--namespace", "-m", "--module", "--limit")
READERS = 8


class NothingToCheck(Exception):
    """The runs named (or found) published nothing that can be compared."""


@dataclass
class Outcome:
    """One module over the runs: the version it had before the first, and what the last one did."""

    module: str
    before: str
    status: str
    code: str
    #: The version after the last run that published it; None when none did.
    after: str | None = None
    seconds: float | None = None


@dataclass
class Findings:
    #: (kind, module) -> what moved, in words.
    moves: dict[tuple[str, str], str] = field(default_factory=dict)
    closed: int = 0
    not_closed_warnings: int = 0
    compilers: Counter[str] = field(default_factory=Counter)


def whole_catalog_apply(invocation: str) -> bool:
    words = [w.split("=")[0] for w in shlex.split(invocation)]
    return "--apply" in words and not any(w in NARROWING or w.startswith(("-n", "-m")) for w in words)


def merge(sweeps: list[list[dict]]) -> dict[str, Outcome]:
    """What the runs, oldest first, did to each module together."""
    found: dict[str, Outcome] = {}
    for items in sweeps:
        for item in items:
            module, _, version = item["label"].partition("@")
            if item["status"] == WOULD_UPGRADE:
                raise NothingToCheck("a dry run publishes nothing: name an `upgrade --apply` run")
            # `code` is the successor's version for a published module and a reason for every other status.
            published = item["status"] == PUBLISHED
            known = found.get(module)
            if known is None:
                known = found[module] = Outcome(module, version, item["status"], item["code"])
            elif item["status"] == UNCHANGED:
                continue  # a later run with nothing left to do takes nothing back
            known.status, known.code = item["status"], item["code"]
            if published:
                known.after = item["code"]
                # A sweep before 0.45 recorded no time: not recorded, never 0.
                known.seconds = item.get("seconds")
    return found


def compare(pairs: dict[str, tuple[dict, dict]]) -> Findings:
    """Each published module's stored manifest before and after, as raw JSON: the two may be of different formats."""
    found = Findings()
    for module, (old, new) in pairs.items():
        was, now = (m.get("verification") or {} for m in (old, new))
        if was.get("closure") != now.get("closure"):
            word = "gained" if not was.get("closure") else "lost" if not now.get("closure") else "changed"
            found.moves["closure", module] = f"closure {word}"
        elif now.get("closure") and was.get("module_hash") != now.get("module_hash"):
            found.moves["closure", module] = "closure kept, but bound to another module_hash"
        if old.get("content_signature") != new.get("content_signature"):
            found.moves["signature", module] = f"{old.get('content_signature')} -> {new.get('content_signature')}"
        counts = [(m.get("stats") or {}).get("variant_count") for m in (old, new)]
        if counts[0] != counts[1]:
            found.moves["count", module] = f"{counts[0]} -> {counts[1]} variants"
        compilation = new.get("compilation") or {}
        found.closed += bool(now.get("closure"))
        found.not_closed_warnings += (compilation.get("warnings_summary") or {}).get("module_not_closed", 0)
        found.compilers[str(compilation.get("compiler_version"))] += 1
    return found


def parse_expected(text: str) -> tuple[str, str]:
    kind, _, module = text.partition(":")
    if kind not in KINDS or not (module == "*" or module.count("/") == 1):
        raise argparse.ArgumentTypeError(f"{text!r} is not KIND:NAMESPACE/NAME, KIND being one of {', '.join(KINDS)}")
    return kind, module


def against_forecast(moves: dict[tuple[str, str], str], expected: list[tuple[str, str]]) -> list[str]:
    """Every disagreement, in either direction."""
    wrong = [
        f"not forecast: {kind} of {module}: {what}"
        for (kind, module), what in sorted(moves.items())
        if (kind, module) not in expected and (kind, "*") not in expected
    ]
    for kind, module in expected:
        met = any(k == kind for k, _ in moves) if module == "*" else (kind, module) in moves
        if not met:
            wrong.append(f"forecast, and did not happen: {kind} of {module}")
    return wrong


def sample(sizes: dict[str, int], number: int, always: set[str]) -> list[str]:
    """`number` modules spread evenly from the smallest to the largest, and every one in `always`."""
    ordered = sorted(sizes, key=lambda m: (sizes[m], m))
    number = min(number, len(ordered))
    if number == 1:
        picked = {ordered[-1]}
    else:
        picked = {ordered[round(i * (len(ordered) - 1) / (number - 1))] for i in range(number)}
    return sorted(picked | (always & set(ordered)))


def download_trouble(client: RegistryClient, outcomes: list[Outcome]) -> list[str]:
    """Each version downloaded and verified against its manifest; a refusal of any kind is a line, never a pass."""

    def one(outcome: Outcome) -> str | None:
        namespace, name = outcome.module.split("/")
        with tempfile.TemporaryDirectory(prefix="sweep-check-") as folder:
            try:
                client.download(namespace, name, str(outcome.after), Path(folder), include_inputs=True)
            except Exception as error:  # whatever stopped it, this version was not verified
                return f"{outcome.module}@{outcome.after}: {type(error).__name__}: {str(error)[:300]}"
        return None

    try:
        client.assert_compatible()
    except Exception as error:  # one line for the cause, not one per module
        return [f"no download ran: {type(error).__name__}: {str(error)[:300]}"]
    with ThreadPoolExecutor(3) as pool:
        return [line for line in pool.map(one, outcomes) if line]


def main_checkout() -> Path:
    common = subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return Path(common).parent


def pages(fetch: Callable[[int], dict]) -> list[dict]:
    found: list[dict] = []
    page = 1
    while True:
        listing = fetch(page)
        found += listing["items"]
        if not listing["items"] or len(found) >= listing["total"]:
            return found
        page += 1


def check(client: RegistryClient, http: httpx.Client, store: str | None, args: argparse.Namespace) -> list[str]:
    """Print what the sweep did, and return what is wrong with it."""
    run_ids = args.run
    if not run_ids:
        runs = pages(lambda p: client.runs(command="upgrade", page=p, per_page=100))
        run_ids = [r["id"] for r in runs if r["has_sweep"] and whole_catalog_apply(r["invocation"])][:1]
        if not run_ids:
            raise NothingToCheck("no `upgrade --apply` over the whole catalog is on record")
    wrong: list[str] = []
    sweeps = []
    for detail in map(client.run, run_ids):
        run = detail["run"]
        print(f"run {run['id']}: `{run['invocation']}`, {run['started']} to {run.get('ended') or 'no end'}, {run.get('outcome')}")
        if detail.get("sweep") is None:
            raise NothingToCheck(f"run {run['id']} kept no per-module record")
        if run.get("reverted_by"):
            wrong.append(f"run {run['id']} was reverted by {run['reverted_by']}")
        if not run.get("ended"):
            wrong.append(f"run {run['id']} recorded no end")
        sweeps.append(detail["sweep"]["items"])
    outcomes = merge(sweeps)
    published = {m: o for m, o in outcomes.items() if o.after}
    if not published:
        raise NothingToCheck("the runs published nothing")

    def listing(page: int) -> dict:
        return http.get("/modules", params={"page": page, "per_page": 100}).raise_for_status().json()

    outside = sorted({f"{i['namespace']}/{i['name']}" for i in pages(listing)} - set(outcomes))
    statuses = Counter(o.status for o in outcomes.values())
    print(f"{len(outcomes)} modules in the sweep: {', '.join(f'{n} {s}' for s, n in statuses.most_common())}")
    print(f"listed and not in the sweep: {', '.join(outside) or 'none'}")

    def manifest(module: str, version: str) -> dict:
        return http.get(f"/modules/{module}/versions/{version}/manifest").raise_for_status().json()

    with ThreadPoolExecutor(READERS) as pool:
        old = pool.map(lambda o: manifest(o.module, o.before), published.values())
        new = pool.map(lambda o: manifest(o.module, str(o.after)), published.values())
        pairs = dict(zip(published, zip(old, new, strict=True), strict=True))
    found = compare(pairs)
    for outcome in outcomes.values():
        if outcome.status not in (PUBLISHED, UNCHANGED):
            found.moves["unpublished", outcome.module] = f"{outcome.status} {outcome.code}"
    by_kind = Counter(kind for kind, _ in found.moves)
    print(f"{len(pairs)} compared, before and after: {', '.join(f'{k} {by_kind[k]}' for k in KINDS)}")
    print(f"closed {found.closed}, compiled by {', '.join(f'{c} ({n})' for c, n in found.compilers.most_common())}")
    if found.closed + found.not_closed_warnings != len(pairs):
        wrong.append(
            f"{found.closed} closed and {found.not_closed_warnings} warned `module_not_closed` are not the "
            f"{len(pairs)} published: this script and the compiler read closures differently"
        )
    timed = [o for o in published.values() if o.seconds is not None]
    if timed:
        slowest = max(timed, key=lambda o: o.seconds or 0.0)
        print(f"slowest: {slowest.module}, {(slowest.seconds or 0.0) / 60:.1f} min ({len(timed)} of {len(published)} timed)")
    else:
        print("slowest: not recorded (a sweep before 0.45 kept no time per module)")
    for (kind, module), what in sorted(found.moves.items()):
        print(f"  {kind}: {module}: {what}")
    wrong += against_forecast(found.moves, args.expect)

    if args.downloads <= 0:
        print("downloads: not run (--downloads 0)")
        return wrong
    sizes = {m: sum(f["size"] for f in new["artifact"]["files"]) for m, (_, new) in pairs.items()}
    chosen = [published[m] for m in sample(sizes, args.downloads, {m for _, m in found.moves})]
    named = ", ".join(f"{o.module}@{o.after}" for o in chosen)
    trouble = download_trouble(client, chosen)
    print(f"downloaded through the server and verified: {'no' if trouble else 'yes'}, {named}")
    wrong += [f"through the server: {line}" for line in trouble]
    if store:
        with RegistryClient(store) as reader:
            trouble = download_trouble(reader, chosen)
        print(f"downloaded from {store} with no registry and verified: {'no' if trouble else 'yes'}, the same")
        wrong += [f"from the store: {line}" for line in trouble]
    return wrong


def main() -> int:
    boxes = tomllib.loads((HERE / "boxes.toml").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description="Check what a catalog sweep did against its forecast (desk #1375).")
    parser.add_argument("box", choices=sorted(boxes))
    parser.add_argument("--run", action="append", default=[], metavar="ID", help="a run to read (repeatable, oldest first)")
    parser.add_argument(
        "--expect", action="append", default=[], type=parse_expected, metavar="KIND:NAMESPACE/NAME",
        help=f"a forecast move (repeatable); KIND is one of {', '.join(KINDS)}",
    )
    parser.add_argument("--downloads", type=int, default=3, metavar="N", help="versions to download and verify (3)")
    args = parser.parse_args()
    box = boxes[args.box]
    token = dotenv_values(main_checkout() / ".env").get(box["token_env"])
    if not token:
        print(f"{box['token_env']} is not set in the main checkout's .env")
        return 2
    try:
        with (
            RegistryClient(box["url"], token=token) as client,
            httpx.Client(base_url=box["url"].rstrip("/") + "/api/v1", timeout=60) as http,
        ):
            wrong = check(client, http, box.get("store"), args)
    except NothingToCheck as nothing:
        print(f"nothing to check: {nothing}")
        return 2
    for line in wrong:
        print(f"WRONG {line}")
    print("the sweep did what was forecast" if not wrong else f"{len(wrong)} thing(s) to read")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
