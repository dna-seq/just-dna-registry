#!/usr/bin/env python3
"""Follow an upstream preview from one of its commits: packages, environment, full suite (desk #1375).

    export UV_CACHE_DIR=/just-dna-cache/uv
    python3 scripts/preview-follow.py origin/0.15 --worktree .worktrees/format-0.15 \\
        --probe just_dna_format.resolution:authored_coordinate_key
    python3 scripts/preview-follow.py origin/0.15 --worktree .worktrees/format-0.15 --no-suite

By hand this was five steps, done four times on 2026-12-26 and 27 alone. In order:

1. the commit, read from the just-dna-format clone (--upstream; run `git fetch` there first), and what upstream committed since the
   preview installed now;
2. its three wheels, from a `git archive` of the commit, never from the clone's working tree: `ROOT/wheels-<commit>`,
   with the source beside them in `ROOT/src-<commit>` (JUST_DNA_FORMAT_CHECKOUT for tests here). Built once a commit;
3. the wheels installed in the worktree's own environment, and each package's `direct_url.json` read back, since a
   preview carries a released version's number and nothing else tells the two apart. A `uv sync` or a plain `uv run` there
   puts PyPI's packages back: run this again after one (`uv run --no-sync` is safe);
4. the wheels copied to whale and the worktree's HEAD checked out in its clone there (--clone);
5. `scripts/whale-suite.sh` started detached, its log named by both commits, and the line that waits for it.

--probe MODULE:NAME is what the suite imports to know whale runs the preview, so it must be something the locked release
lacks: a name its source already holds is refused, since it would pass on PyPI's packages. --no-suite stops after step 3.

Refused: a worktree with uncommitted changes (the suite runs the commit), an environment another worktree uses too, a
commit no branch of upstream's remote holds (whale fetches it from there), a suite of the same pair still running.
Standard library only; `uv` builds and installs.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGES = ("just_dna_format", "just_dna_compiler", "just_dna_enricher")
WHALE = "whale-seats"


class Refused(Exception):
    pass


def run(*command: str | Path, cwd: Path | None = None) -> str:
    done = subprocess.run([str(c) for c in command], cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise Refused(f"{shlex.join(str(c) for c in command)}: {(done.stderr or done.stdout).strip()[-1500:]}")
    return done.stdout.strip()


def git(repo: Path, *args: str) -> str:
    return run("git", "-C", repo, *args)


def missing_wheels(folder: Path) -> list[str]:
    """The packages `folder` does not hold exactly one wheel of."""
    return [p for p in PACKAGES if len(list(folder.glob(f"{p}-*.whl"))) != 1]


def installed_from(site_packages: Path) -> dict[str, str | None]:
    """Per package, the wheel file its installation came from; None for one from an index, or not installed."""
    found: dict[str, str | None] = {}
    for package in PACKAGES:
        records = list(site_packages.glob(f"{package}-*.dist-info/direct_url.json"))
        url = json.loads(records[0].read_text(encoding="utf-8")).get("url") if len(records) == 1 else None
        found[package] = url.removeprefix("file://") if url else None
    return found


def commit_of(wheels: dict[str, str | None]) -> str | None:
    """The commit whose `wheels-<commit>` folder every package came from; None when they do not agree on one."""
    folders = {Path(w).parent.name if w else "" for w in wheels.values()}
    name = folders.pop() if len(folders) == 1 else ""
    return name.removeprefix("wheels-") if name.startswith("wheels-") else None


def sharing(venv: Path, worktrees: list[Path], own: Path) -> list[Path]:
    """The other worktrees whose `.venv` is this environment."""
    return [w for w in worktrees if w.resolve() != own.resolve() and (w / ".venv").resolve() == venv.resolve()]


def locked_release(lock: str) -> str:
    return "v" + next(p["version"] for p in tomllib.loads(lock)["package"] if p["name"] == "just-dna-format")


def probe_trouble(upstream: Path, sha: str, release: str, probe: str) -> str | None:
    """Why `probe` cannot tell the preview from the locked release; None when it can."""
    module, _, name = probe.partition(":")
    if not name or module.split(".")[0] not in PACKAGES:
        return f"--probe {probe!r} is not MODULE:NAME in one of {', '.join(PACKAGES)}"
    path = module.replace(".", "/")

    def holds(commit: str) -> bool:
        done = subprocess.run(
            ["git", "-C", str(upstream), "grep", "-qw", "-e", name, commit, "--",
             f"*/src/{path}.py", f"*/src/{path}/__init__.py"],
            capture_output=True, text=True,
        )
        if done.returncode > 1:
            raise Refused(f"git grep in {commit}: {done.stderr.strip()}")
        return done.returncode == 0

    if not holds(sha):
        return f"{module} at {sha[:8]} holds no {name}"
    if holds(release):
        return f"{name} is in {module} at {release} already, which the lock names: it would pass on PyPI's packages"
    return None


def build(upstream: Path, sha: str, root: Path) -> Path:
    """The commit's wheels, built in a folder of their own and moved into place whole."""
    wheels, source = root / f"wheels-{sha[:8]}", root / f"src-{sha[:8]}"
    if wheels.is_dir() and not missing_wheels(wheels) and source.is_dir():
        print(f"wheels: {wheels} (built already)")
        return wheels
    if wheels.exists() or source.exists():
        raise Refused(f"{wheels} or {source} is there and not whole: look at it, then move it away")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix="building-") as folder:
        made = Path(folder)
        run("git", "-C", upstream, "archive", "--output", made / "source.tar", sha)
        (made / "src").mkdir()
        run("tar", "-xf", made / "source.tar", "-C", made / "src")
        run("uv", "build", "--quiet", "--wheel", "--all-packages", "--out-dir", made / "wheels", cwd=made / "src")
        if missing := missing_wheels(made / "wheels"):
            raise Refused(f"the build made no wheel, or several, of {', '.join(missing)}")
        shutil.move(made / "src", source)
        shutil.move(made / "wheels", wheels)
    print(f"wheels: {wheels}")
    return wheels


def install(wheels: Path, venv: Path) -> None:
    files = sorted(wheels.glob("*.whl"))
    run("uv", "pip", "install", "--quiet", "--no-deps", "--reinstall", "--python", venv / "bin" / "python", *files)
    came_from = installed_from(site_packages(venv))
    if commit_of(came_from) != commit_of({p: str(wheels / "x") for p in PACKAGES}):
        raise Refused(f"installed, and the environment says otherwise: {came_from}")
    print(f"environment: {venv} runs {wheels.name.removeprefix('wheels-')}")


def site_packages(venv: Path) -> Path:
    found = list(venv.glob("lib/python3*/site-packages"))
    if len(found) != 1:
        raise Refused(f"{venv} is no environment: {len(found)} site-packages folders")
    return found[0]


def start_suite(worktree: Path, wheels: Path, sha: str, probe: str, host: str, clone: str) -> None:
    """The worktree's HEAD in its clone on the host, against the wheels copied there."""
    spec = importlib.util.spec_from_file_location("release_tail", HERE / "release-tail.py")
    assert spec and spec.loader
    tail = importlib.util.module_from_spec(spec)
    sys.modules["release_tail"] = tail
    spec.loader.exec_module(tail)

    head = git(worktree, "rev-parse", "HEAD")
    home = tail.ssh('echo "$HOME"', host).stdout.strip()
    if not home:
        raise Refused(f"{host} did not answer")
    folder = f"{home}/{clone}"
    log = f"{folder}-{head[:7]}-on-{sha[:8]}.log"
    q = shlex.quote
    if tail.ssh(f"[ -f {q(log)}.pid ] && kill -0 $(cut -d' ' -f1 {q(log)}.pid) 2>/dev/null", host).returncode == 0:
        raise Refused(f"{log} is of a run still going: wait for it, or stop it with detached-run.py")
    remote_wheels = f"{home}/lead-preview-{wheels.name}"
    run("rsync", "-a", "--delete", f"{wheels}/", f"{host}:{remote_wheels}/")
    if refused := tail.to_suite_clone(head, "preview", host, folder):
        raise Refused(refused)
    settings = {
        "RUN": f"{home}/lead-run-{clone.removeprefix('lead-')}", "CACHE": f"{home}/lead-preview-cache", "KEEP_CACHE": "1",
        "FORMAT": f"{home}/lead-preview-format", "WHEELS": remote_wheels, "FORMAT_REF": sha, "PROBE": probe,
        "TIMES": f"{home}/lead-suite-times.txt.{clone}",
    }
    started = subprocess.run([
        sys.executable, HERE / "detached-run.py", "start", "--log", log, "--host", host, "--cwd", folder, "--",
        "env", *(f"{k}={v}" for k, v in settings.items()), "sh", "scripts/whale-suite.sh", f"preview-{sha[:8]}",
    ])
    if started.returncode != 0:
        raise Refused("the suite did not start")
    print(f"suite of {head[:7]} on {sha[:8]} started; wait with:")
    print(f"  python3 scripts/detached-run.py wait --log {log} --host {host} --stall-minutes 30")


def follow(args: argparse.Namespace) -> None:
    upstream, worktree = args.upstream.resolve(), args.worktree.resolve()
    sha = git(upstream, "rev-parse", "--verify", f"{args.commit}^{{commit}}")
    print(f"upstream: {git(upstream, 'log', '-1', '--format=%h %cs %s', sha)}")
    if not git(upstream, "branch", "-r", "--contains", sha):
        raise Refused(f"no branch of upstream's remote holds {sha[:8]}: {args.host} could not fetch it")
    venv = worktree / ".venv"
    listing = git(worktree, "worktree", "list", "--porcelain").splitlines()
    worktrees = [Path(line.removeprefix("worktree ")) for line in listing if line.startswith("worktree ")]
    if others := sharing(venv, worktrees, worktree):
        raise Refused(f"{venv.resolve()} is the environment of {', '.join(map(str, others))} too: give this worktree its own")
    if not args.no_suite:
        if not args.probe:
            raise Refused("the suite needs --probe MODULE:NAME (or --no-suite)")
        if changed := git(worktree, "status", "--porcelain", "--untracked-files=no"):
            raise Refused(f"{worktree} has uncommitted changes, and the suite runs its commit:\n{changed}")
        release = locked_release((worktree / "uv.lock").read_text(encoding="utf-8"))
        if trouble := probe_trouble(upstream, sha, release, args.probe):
            raise Refused(trouble)
    before = commit_of(installed_from(site_packages(venv)))
    if before is None:
        print("installed now: no preview")
    else:
        behind = git(upstream, "rev-list", "--count", "--no-merges", f"{before}..{sha}")
        since = git(upstream, "log", "--oneline", "--no-merges", f"{before}..{sha}", "--", "*/src", "docs/INTEGRATION*").splitlines()
        print(f"installed now: {before}, {behind} commit(s) behind, {len(since)} of them in the packages or an integration note")
        print("\n".join(f"  {line}" for line in since))
    wheels = build(upstream, sha, args.root)
    install(wheels, venv)
    print(f"for tests here: JUST_DNA_FORMAT_CHECKOUT={wheels.parent / wheels.name.replace('wheels-', 'src-')}")
    if not args.no_suite:
        start_suite(worktree, wheels, sha, args.probe, args.host, args.clone or f"lead-preview-{worktree.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Follow an upstream preview from one of its commits (desk #1375).")
    parser.add_argument("commit", help="a commit or a branch of just-dna-format, as its clone knows it")
    parser.add_argument("--worktree", type=Path, required=True, help="the adoption branch's worktree")
    parser.add_argument("--probe", metavar="MODULE:NAME", help="something the preview has and the locked release lacks")
    parser.add_argument("--no-suite", action="store_true", help="packages and environment only")
    parser.add_argument("--upstream", type=Path, default=Path("/sources/just-dna-format"), help="the just-dna-format clone")
    parser.add_argument("--root", type=Path, default=Path("/just-dna-cache/previews"), help="where the wheels are kept")
    parser.add_argument("--host", default=WHALE)
    parser.add_argument("--clone", help="the suite's clone in the host's home (default lead-preview-<worktree folder>)")
    args = parser.parse_args()
    try:
        follow(args)
    except Refused as refusal:
        print(f"refused: {refusal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
