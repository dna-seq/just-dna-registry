#!/usr/bin/env python3
"""Long detached runs, here or on a host over ssh, and a waiter for them (desk #686).

    python3 scripts/detached-run.py start --log /home/seats/run/full.log --host whale-seats --cwd /home/seats/run -- ./run-full.sh
    python3 scripts/detached-run.py wait  --log /home/seats/run/full.log --host whale-seats [--stall-minutes 15]
    python3 scripts/detached-run.py stop  --log /home/seats/run/full.log --host whale-seats

`start` runs the command under `setsid nohup`, so it survives the session and the ssh connection, with its output
appended to LOG and `EXIT <code>` as the log's last line once it ends. Beside the log it writes LOG.pid: the
process id and its start time (from /proc), so a later check can never mistake a reused pid for the run.

`wait` is meant for a background task of the seat's: each poll is one short command (`kill -0`, the start time,
the log's size), so nothing is left looping on the host when the waiter is stopped, and nothing matches its own
command line, as a `pgrep -f` does (2026-12-07: a replaced waiter kept looping on whale for an hour). It ends,
which wakes the seat, on whichever comes first:

- the run ended: the log's tail, exit 0 when the run's own `EXIT` is 0, else 1; when the run was a catalog sweep
  (the log names an `upgrade` run folder), `scripts/sweep-ledger.py` adds its row to the lead's notes (desk #794);
- the log has not grown for --stall-minutes (default 15): one line saying so, exit 7, and the run is left alone
  (a slow test can be quiet that long; 2026-12-08: a run stalled four hours on a failing disk and nothing noticed).

A run that ended before `start` read its start time leaves LOG.pid with a pid alone, which `wait` and `stop`
read as ended: never as alive, since the pid may have been reused (2026-12-19: such a run was waited on forever).

`stop` ends the run's whole process group (through `env kill`: dash's builtin refuses a group), and only when LOG.pid still names the process `start` made.

Standard library only; the host needs a POSIX shell and /proc.
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import time
from pathlib import Path

POLL_SECONDS = 30


def sh(host: str | None, script: str) -> subprocess.CompletedProcess[str]:
    argv = ["ssh", "-o", "BatchMode=yes", host, script] if host else ["sh", "-c", script]
    return subprocess.run(argv, capture_output=True, text=True, timeout=120)


def start_time(pid: str) -> str:
    """A shell expression printing field 22 of /proc/PID/stat (the start time in ticks), empty when it is gone."""
    return f"awk '{{print $22}}' /proc/{pid}/stat 2>/dev/null"


def start(host: str | None, log: str, cwd: str | None, command: list[str]) -> int:
    q = shlex.quote
    body = f'{shlex.join(command)}; echo "EXIT $?"'
    script = (
        # The whole group is redirected and `exec`s, so the backgrounded pid is the run itself (its start time
        # checked by `wait` and `stop`) and nothing left holds ssh's output open: with the redirection on
        # `setsid` alone, the subshell that forked it kept ssh's stdout and `start` hung until its timeout
        # (2026-12-13, the polygon's 0.38 dry run, which started regardless).
        "( "
        + (f"cd {q(cwd)} && " if cwd else "")
        + f"exec setsid nohup sh -c {q(body)} ) >> {q(log)} 2>&1 < /dev/null & pid=$!; "
        + f'sleep 1; echo "$pid $({start_time("$pid")})" > {q(log + ".pid")}; cat {q(log + ".pid")}'
    )
    done = sh(host, script)
    if done.returncode != 0:
        print(f"start failed: {done.stderr.strip()}", file=sys.stderr)
        return 2
    print(f"started: pid and start time {done.stdout.strip()}, log {log}")
    return 0


def probe(host: str | None, log: str) -> tuple[bool, int, str]:
    """Whether the run is alive (pid file's pid with its recorded start time), the log's size, its last line."""
    q = shlex.quote
    script = (
        f"set -- $(cat {q(log + '.pid')} 2>/dev/null); alive=0; "
        f'[ -n "$1" ] && [ -n "$2" ] && [ "$({start_time("$1")})" = "$2" ] && alive=1; '
        f'echo "$alive $(stat -c %s {q(log)} 2>/dev/null || echo 0)"; tail -n 1 {q(log)} 2>/dev/null'
    )
    done = sh(host, script)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or "probe failed")
    head, _, last = done.stdout.partition("\n")
    alive, size = head.split()
    return alive == "1", int(size), last.strip()


def wait(host: str | None, log: str, stall_minutes: float) -> int:
    grown_at = time.monotonic()
    size_seen = -1
    failures = 0
    while True:
        try:
            alive, size, last = probe(host, log)
            failures = 0
        except (RuntimeError, subprocess.TimeoutExpired) as error:
            failures += 1
            if failures >= 10:
                print(f"the host stopped answering ({error}): the run's state is unknown")
                return 8
            time.sleep(POLL_SECONDS)
            continue
        if size != size_seen:
            size_seen, grown_at = size, time.monotonic()
        if not alive:
            print(sh(host, f"tail -n 15 {shlex.quote(log)}").stdout.rstrip())
            if sh(host, f"grep -q -E '^run: .*-upgrade$' {shlex.quote(log)}").returncode == 0:
                ledger()
            return 0 if last == "EXIT 0" else 1
        quiet = (time.monotonic() - grown_at) / 60
        if quiet >= stall_minutes:
            print(
                f"stalled: {log} has not grown for {quiet:.1f} minutes; the run is alive and left alone. Last line: {last}"
            )
            return 7
        time.sleep(POLL_SECONDS)


def ledger() -> None:
    """The run was a catalog sweep (`registry upgrade` printed its run folder): its row goes into the lead's notes
    (desk #794), from the main checkout, where the project environment and `.env` are."""
    here = Path(__file__).resolve().parent
    common = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    command = ["uv", "run", "--no-sync", "python", str(here / "sweep-ledger.py")]
    if not common or subprocess.run(command, cwd=Path(common).parent).returncode != 0:
        print(f"the sweep's row was not written: run `{shlex.join(command)}` from the main checkout")


def stop(host: str | None, log: str) -> int:
    q = shlex.quote
    script = (
        f"set -- $(cat {q(log + '.pid')} 2>/dev/null); "
        f'if [ -n "$1" ] && [ -n "$2" ] && [ "$({start_time("$1")})" = "$2" ]; then env kill -s TERM -- -$1 && echo "stopped group $1"; '
        f"else echo 'not running (or the pid now names another process): nothing stopped'; fi"
    )
    done = sh(host, script)
    print(done.stdout.strip() or done.stderr.strip())
    return done.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Long detached runs and a waiter for them (desk #686).")
    sub = parser.add_subparsers(dest="step", required=True)
    for name in ("start", "wait", "stop"):
        p = sub.add_parser(name)
        p.add_argument("--log", required=True, help="the run's log; LOG.pid is kept beside it")
        p.add_argument("--host", help="an ssh host; the run is local without one")
        if name == "start":
            p.add_argument("--cwd", help="the folder the command runs in")
            p.add_argument("command", nargs=argparse.REMAINDER, help="-- then the command")
        if name == "wait":
            p.add_argument("--stall-minutes", type=float, default=15.0)
    args = parser.parse_args()
    if args.step == "start":
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not command:
            parser.error("start needs a command after --")
        return start(args.host, args.log, args.cwd, command)
    if args.step == "wait":
        return wait(args.host, args.log, args.stall_minutes)
    return stop(args.host, args.log)


if __name__ == "__main__":
    sys.exit(main())
