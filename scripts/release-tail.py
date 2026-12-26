#!/usr/bin/env python3
"""A registry patch from stamp to both boxes (desk #793), around the PyPI publish step (desk #685) and the publish
itself (the person's grant, 2026-12-13: "You now get a grant to auto-publish registry pakage to pypi. Use
UV_PUBLISH_TOKEN from pypirc").

    python3 scripts/release-tail.py cut 0.38.6 --push                 # stamp, relock on whale, date, commit
    python3 scripts/release-tail.py suite 0.38.6                      # the full suite on whale, detached
    python3 scripts/detached-run.py wait --log /home/seats/lead-run-0.38.6.log --host whale-seats --stall-minutes 30
    uv run --no-sync python scripts/release-tail.py publish 0.38.6 --commit HEAD --push --deploy

    python3 scripts/release-tail.py pre 0.38.0
    python3 scripts/release-tail.py build 0.38.0 --commit 086f70a [--dist D]
    python3 scripts/release-tail.py publish 0.38.0 --commit 086f70a [--dist D] [--push] [--deploy]
    python3 scripts/release-tail.py post 0.38.0 --dist ~/moves/dist-0.38.0 --commit 086f70a [--push]
    uv run --no-sync python scripts/release-tail.py deploy 0.38.0 [--box polygon] [--minor]

Each step finds what is already done and skips it, so a run that stopped (a dead ssh, PyPI's CDN) is run again as
it was. A patch cut on a release branch is suited there, merged with `--no-ff`, and published from the merge: the
suite gate compares trees, so the merge passes it when main brought only documents.

`cut X` takes the current checkout from X's predecessor to X. State read first: `pyproject.toml`'s version (X's
predecessor: stamp; X: stamped already; else refused, as is a minor or a major, which are stamped by hand), the
changelog's `## [X] — unreleased` heading (dated: done; missing: refused), and the checkout (those three files
clean, not behind its upstream). The lock is regenerated on whale, because this machine's /data must not run
`uv lock`: the commit goes to the suite clone, the stamped `pyproject.toml` over it, `uv lock` there, and the lock
back. Refused unless the only line that moved is this package's own version: a dependency that floats belongs to
the weekly bump, not to a patch. Then one commit of the three files by path; `--push` pushes the branch.

`suite X [--commit C]` checks C out in the whale suite clone (made with `git init` and filled by push when it is
missing) and starts `scripts/whale-suite.sh X` there, detached, log `/home/seats/lead-run-X.log`; it refuses while
another run of that log is alive. The run writes `~/lead-run-X/result`: green or red, with the trees of `src`,
`tests`, `pyproject.toml` and `uv.lock` it ran on.

`build X --commit C` exports C with `git archive` (never the working tree) and runs `uv build` there, then checks
the sdist carries `uv.lock` (a box that runs from PyPI installs on the release's own lock) and the wheel the
console's `static/app.js`. Default dist folder: `$TMPDIR/just-dna-registry-dist-X`.

`deploy X` moves polygon, then production, with `registry-client deploy X --wait`, each box's admin token read from
the main checkout's `.env` by python-dotenv and handed over in the environment, never printed; it needs the
project's environment (`uv run --no-sync python`). A box already running X is skipped. After each move `/health`
must name X, or production is not touched. A move to another major is refused (the person's); another minor needs
`--minor`, so that a minor is moved on purpose, with its catalog sweep after it (docs/DECISIONS.md D16).

`pre` runs before a publish is asked of the person: it reads PyPI's status page and says whether uploads look
paused or degraded (2026-12-07: PyPI had paused uploads and the person found out only by running the publish), and
whether the version is already on PyPI. Exit 0: ask the publish; 3: PyPI reports trouble, wait; 4: the status page
could not be read, so nothing is known; 5: the version is already published.

`publish` builds the dists when --dist holds none, refuses unless whale's suite result for X is green on the same
trees (`--no-suite` says it ran elsewhere), runs `pre`, uploads the dists with `uv publish`, waits for PyPI to serve
them, then runs `post`, and with `--deploy`, `deploy`. The token
is the `UV_PUBLISH_TOKEN=` line of `~/.pypirc`, or its `[pypi]` `password` (or `UV_PUBLISH_TOKEN` when exported), handed to `uv`
in its environment and never printed. Exit codes are `pre`'s and `post`'s; 2: no token; 7: the upload failed; 8:
the suite gate refused; 9: the build failed.

`post` runs after the publish: it compares PyPI's files for the version with the built ones by name and
sha256, and only when they are equal sets the annotated tag `vX.Y.Z` on the merge commit (as v0.37.0 sits on its
merge) and, with --push, pushes it. Exit 0: tagged; 6: PyPI's files differ from the dists or are not all there yet,
nothing tagged. It prints the desk lines to post; it posts nothing itself.

Every step is refused in a checkout whose `.venv` links into another checkout's: on 2026-12-20 a `uv sync` through
such a link put format 0.12 into the main checkout's environment under a running test (desk #921).

Standard library only but for `deploy`, so it runs where no project environment is synced (whale's scratch copies,
a clone on a disk where `uv` must not write). Exit codes of `cut`, `suite`, `build` and `deploy`: 0 done, 1 refused
or failed, with the reason printed.
"""

from __future__ import annotations

import argparse
import configparser
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

try:  # only `deploy` reads the admin tokens, and only it needs the project's environment
    from dotenv import dotenv_values
except ImportError:
    dotenv_values = None

ROOT = Path(__file__).resolve().parent.parent
STATUS_URL = "https://status.python.org/api/v2/summary.json"
# The simple index, never the per-version JSON (`/pypi/NAME/VERSION/json`): PyPI's CDN keeps the 404 that `pre` reads
# there before the upload, and served it for minutes after one (0.38.1, 2026-12-13: the wait ran out, `post` refused,
# while the simple index already listed both files). An upload purges the project's simple page.
PYPI_SIMPLE = "https://pypi.org/simple/{name}/"
SIMPLE_JSON = "application/vnd.pypi.simple.v1+json"
# What an upload goes through on PyPI's status page: the PyPI group and its file hosts. A component is matched by
# name, never by statuspage's group id, which is an internal key the page may renumber.
UPLOAD_PATH = ("PyPI", "pypi.org", "files.pythonhosted.org")
# Whale: where the lock is regenerated and the full suite runs (no AVX2, so the compat extras; see whale-suite.sh).
WHALE = "whale-seats"
SUITE_CLONE = "/home/seats/lead-suite"
SUITE_LOG = "/home/seats/lead-run-{version}.log"
SUITE_RESULT = "/home/seats/lead-run-{version}/result"
# What the suite's verdict is about: a commit that moves none of these runs the same tests on the same code.
SUITE_TREES = ("src", "tests", "pyproject.toml", "uv.lock")
STAMPED = ("pyproject.toml", "uv.lock", "docs/CHANGELOG.md")
# The boxes, in deploy order, and the `.env` key of each one's site-admin token (scripts/boxes.toml).
BOXES = {
    box: (entry["url"], entry["token_env"])
    for box, entry in tomllib.loads((ROOT / "scripts" / "boxes.toml").read_text(encoding="utf-8")).items()
}


def project_name() -> str:
    with (ROOT / "pyproject.toml").open("rb") as fh:
        return str(tomllib.load(fh)["project"]["name"])


def fetch_json(url: str, accept: str = "application/json") -> dict | None:
    """The parsed body, or None on a 404; any other failure raises."""
    request = urllib.request.Request(url, headers={"User-Agent": "release-tail", "Accept": accept})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def on_upload_path(name: str) -> bool:
    return any(name == prefix or name.startswith(prefix + " ") for prefix in UPLOAD_PATH)


def pypi_trouble(summary: dict) -> list[str]:
    """Every component on the upload path that is not operational, and every open incident or maintenance that
    names one or says PyPI or upload in its title."""
    found = [
        f"component {c['name']}: {c['status']}"
        for c in summary.get("components", [])
        if on_upload_path(c["name"]) and c["status"] != "operational"
    ]
    for kind in ("incidents", "scheduled_maintenances"):
        for item in summary.get(kind, []):
            if item.get("status") in ("resolved", "completed", "postmortem"):
                continue
            names = [c["name"] for c in item.get("components", [])]
            title = item.get("name", "")
            if any(on_upload_path(n) for n in names) or "pypi" in title.lower() or "upload" in title.lower():
                found.append(
                    f"{kind[:-1]} '{title}': {item.get('status')} ({', '.join(names) or 'no component'})"
                )
    return found


def published_files(name: str, version: str) -> dict[str, str] | None:
    """filename -> sha256 of what PyPI serves for the version, None when the version is not there."""
    body = fetch_json(PYPI_SIMPLE.format(name=name), accept=SIMPLE_JSON)
    if body is None:
        return None
    files = {
        f["filename"]: f["hashes"]["sha256"]
        for f in body.get("files", [])
        if is_release_file(f["filename"], name, version)
    }
    return files or None


def is_release_file(filename: str, name: str, version: str) -> bool:
    """A wheel or the sdist of exactly this version (0.38.1 is not 0.38.10)."""
    stem = f"{name.replace('-', '_')}-{version}"
    return filename.startswith(stem + "-") or filename == stem + ".tar.gz"


def built_files(dist: Path, name: str, version: str) -> dict[str, str]:
    found = {}
    for path in sorted(dist.iterdir()):
        if is_release_file(path.name, name, version):
            found[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def pre(version: str) -> int:
    name = project_name()
    try:
        summary = fetch_json(STATUS_URL) or {}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        print(f"PyPI's status page could not be read ({error}): nothing is known about uploads")
        return 4
    trouble = pypi_trouble(summary)
    if trouble:
        print("PyPI reports trouble on the upload path; hold the publish ask:")
        for line in trouble:
            print(f"  {line}")
        return 3
    print(f"PyPI's status page: {summary.get('status', {}).get('description', 'no description')}")
    if published_files(name, version) is not None:
        print(f"{name} {version} is already on PyPI: run `post` instead")
        return 5
    print(f"{name} {version} is not on PyPI yet: the publish can be asked")
    return 0


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def post(version: str, dist: Path, commit: str, push: bool) -> int:
    name = project_name()
    built = built_files(dist, name, version)
    if not built:
        print(f"no {name} {version} files in {dist}")
        return 6
    served = published_files(name, version)
    if served is None:
        print(f"{name} {version} is not on PyPI: nothing tagged")
        return 6
    if served != built:
        print(f"PyPI's files for {version} differ from {dist}: nothing tagged")
        for fname in sorted(set(built) | set(served)):
            print(f"  {fname}: built {built.get(fname, '-')[:12]}  PyPI {served.get(fname, '-')[:12]}")
        return 6
    for fname, digest in built.items():
        print(f"  {fname}: {digest[:12]} on PyPI and in {dist}")
    tag = f"v{version}"
    target = git("rev-parse", "--verify", f"{commit}^{{commit}}")
    existing = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if existing and existing != target:
        print(f"{tag} already names {existing[:10]}, not {target[:10]}: nothing tagged")
        return 6
    if not existing:
        git("tag", "-a", tag, target, "-m", f"{name} {version}")
        print(f"tagged {tag} on {target[:10]}")
    else:
        print(f"{tag} already on {target[:10]}")
    if push:
        git("push", "origin", f"refs/tags/{tag}")
        print(f"pushed {tag}")
    print("desk lines:")
    print(
        f"  **Withdrawn:** moot: done, published to PyPI; its files match the built dists byte for byte, and {tag} is tagged."
    )
    return 0


def publish_token(pypirc: Path) -> str | None:
    """The token uv publishes with: an exported UV_PUBLISH_TOKEN, else the pypirc's. The person's pypirc holds a
    `UV_PUBLISH_TOKEN=...` line (2026-12-13); a classic one holds `[pypi]` with `password`. Nothing read from the file
    is ever put in a message: configparser's own errors quote the offending line, which is the token itself (it
    leaked once that way, 2026-12-13), so they are caught and answered with None."""
    if os.environ.get("UV_PUBLISH_TOKEN"):
        return os.environ["UV_PUBLISH_TOKEN"]
    try:
        text = pypirc.read_text()
    except OSError:
        return None
    for line in text.splitlines():
        key, sep, value = line.strip().removeprefix("export ").partition("=")
        if sep and key.strip() == "UV_PUBLISH_TOKEN":
            return value.strip().strip("'\"") or None
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read_string(text)
    except configparser.Error:
        return None
    return config.get("pypi", "password", fallback=None) or None


def publish(
    version: str, dist: Path, commit: str, push: bool, pypirc: Path, suite_ran: bool, then_deploy: bool
) -> int:
    name = project_name()
    if then_deploy and dotenv_values is None:
        print(
            "--deploy needs python-dotenv: run as `uv run --no-sync python scripts/release-tail.py publish ...`"
        )
        return 1
    if suite_ran:
        print("suite gate skipped (--no-suite)")
    else:
        green, why = suite_gate(version, commit, WHALE)
        if not green:
            print(f"suite gate: {why}; nothing published (`suite {version}` first, or --no-suite)")
            return 8
        print(f"suite gate: {why}")
    if build(version, commit, dist) != 0:
        return 9
    built = built_files(dist, name, version)
    state = pre(version)
    if state == 5:
        state = post(version, dist, commit, push)
        return deploy(version, list(BOXES), minor=False) if state == 0 and then_deploy else state
    if state != 0:
        return state
    token = publish_token(pypirc)
    if token is None:
        print(
            f"no token: UV_PUBLISH_TOKEN is not exported and {pypirc} has no UV_PUBLISH_TOKEN line or [pypi] password; nothing uploaded"
        )
        return 2
    files = [str(dist / fname) for fname in built]
    upload = subprocess.run(
        ["uv", "publish", "--check-url", "https://pypi.org/simple/", *files],
        cwd=dist,
        env={**os.environ, "UV_PUBLISH_TOKEN": token},
    )
    if upload.returncode != 0:
        print(f"uv publish exited {upload.returncode}")
        return 7
    for _ in range(18):
        served = published_files(name, version)
        if served is not None and set(built) <= set(served):
            break
        time.sleep(10)
    state = post(version, dist, commit, push)
    return deploy(version, list(BOXES), minor=False) if state == 0 and then_deploy else state


def version_tuple(version: str) -> tuple[int, int, int]:
    major, minor, patch = (int(part) for part in version.split("."))
    return major, minor, patch


def next_patch(version: str) -> str:
    major, minor, patch = version_tuple(version)
    return f"{major}.{minor}.{patch + 1}"


def stamp_pyproject(text: str, old: str, new: str) -> str:
    """The `[project]` version moved from old to new; the first `version = ` line is the project's."""
    line = re.compile(rf'^version = "{re.escape(old)}"$', re.MULTILINE)
    first = re.search(r'^version = "[^"]*"$', text, re.MULTILINE)
    if first is None or line.match(text, first.start()) is None:
        raise ValueError(f'the first version line of pyproject.toml is not version = "{old}"')
    return text[: first.start()] + f'version = "{new}"' + text[first.end() :]


def date_heading(text: str, version: str, day: str) -> str:
    """`## [X] — unreleased` dated; unchanged when X's heading is dated already."""
    heading = re.compile(rf"^## \[{re.escape(version)}\] — (?P<when>.+)$", re.MULTILINE)
    found = heading.search(text)
    if found is None:
        raise ValueError(
            f"docs/CHANGELOG.md has no `## [{version}] — unreleased` heading (or one dated YYYY-MM-DD)"
        )
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", found["when"]):
        return text
    if found["when"] != "unreleased":
        raise ValueError(f"## [{version}] is dated neither with a date nor `unreleased`: {found['when']!r}")
    return text[: found.start("when")] + day + text[found.end("when") :]


def lock_version(lock: str, name: str) -> str | None:
    found = re.search(
        rf'^\[\[package\]\]\nname = "{re.escape(name)}"\nversion = "([^"]+)"$', lock, re.MULTILINE
    )
    return found[1] if found else None


def lock_moves_only_self(old: str, new: str, name: str, version: str) -> bool:
    """Whether the regenerated lock differs from the old one by this package's version line and nothing else."""
    if lock_version(old, name) is None:
        return False
    expected = re.sub(
        rf'^(\[\[package\]\]\nname = "{re.escape(name)}"\nversion = ")[^"]+(")$',
        rf"\g<1>{version}\g<2>",
        old,
        count=1,
        flags=re.MULTILINE,
    )
    return expected == new


def suite_verdict(result: str, trees: str) -> tuple[bool, str]:
    """Whether whale-suite.sh's result file says green on these trees, and why not."""
    lines = result.strip().splitlines()
    if not lines:
        return False, "the result file is empty"
    verdict, _, ran_on = lines[0].partition(" ")
    if verdict != "green":
        return False, f"the suite was {verdict}"
    if ran_on.split() != trees.split():
        return False, "the suite ran on other trees (src, tests, pyproject.toml or uv.lock moved since)"
    flaky = [line for line in lines[1:] if line.startswith("flaky")]
    return True, "green" + (f", {flaky[0]}" if flaky else "")


def trees_of(commit: str) -> str:
    return " ".join(git("rev-parse", *(f"{commit}:{path}" for path in SUITE_TREES)).split())


def ssh(
    script: str, host: str = WHALE, stdin: str | None = None, timeout: int = 900
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", host, script],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def to_suite_clone(commit: str, ref: str, host: str, clone: str) -> str | None:
    """The commit checked out (detached) in the whale clone; the reason when that was refused."""
    q = shlex.quote
    made = ssh(f"[ -d {q(clone)}/.git ] || git init -q {q(clone)}", host)
    if made.returncode != 0:
        return f"no suite clone: {made.stderr.strip()}"
    sha = git("rev-parse", "--verify", f"{commit}^{{commit}}")
    pushed = subprocess.run(
        ["git", "-C", str(ROOT), "push", "-q", "-f", f"{host}:{clone}", f"{sha}:refs/heads/{ref}"],
        capture_output=True,
        text=True,
    )
    if pushed.returncode != 0:
        return f"push to {host}:{clone} failed: {pushed.stderr.strip()}"
    checked = ssh(
        f'cd {q(clone)} && if [ -n "$(git status --porcelain --untracked-files=no)" ]; then'
        f" echo dirty; git status --short --untracked-files=no | head -5; exit 1; fi;"
        f" git checkout -q --detach {sha}",
        host,
    )
    if checked.returncode != 0:
        return f"the suite clone has local changes, nothing checked out:\n{checked.stdout}{checked.stderr}"
    return None


def cut(version: str, host: str, clone: str, push: bool) -> int:
    name = project_name()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    current = tomllib.loads(pyproject)["project"]["version"]
    changelog = (ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    if git("status", "--porcelain", "--", *STAMPED):
        print(f"{', '.join(STAMPED)} must be clean: commit or set aside what is there; nothing cut")
        return 1
    upstream = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "@{u}"], capture_output=True, text=True
    ).stdout.strip()
    if upstream:
        subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", upstream.split("/", 1)[0]], check=True)
        behind = git("rev-list", "--count", f"HEAD..{upstream}")
        if behind != "0":
            print(f"the checkout is {behind} commit(s) behind {upstream}: pull first; nothing cut")
            return 1
    if current == version and lock_version(lock, name) == version:
        heading = re.search(rf"^## \[{re.escape(version)}\] — (.+)$", changelog, re.MULTILINE)
        if heading is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", heading[1]):
            print(f"pyproject and lock say {version} but its changelog heading is not dated: date it by hand")
            return 1
        print(f"{version} is cut at {git('rev-parse', '--short', 'HEAD')} already")
    else:
        if current != version and next_patch(current) != version:
            print(
                f"{version} is not the next patch of {current}: a minor or a major is stamped by hand; nothing cut"
            )
            return 1
        day = datetime.now(UTC).date().isoformat()
        try:
            stamped = stamp_pyproject(pyproject, current, version) if current != version else pyproject
            dated = date_heading(changelog, version, day)
        except ValueError as error:
            print(f"{error}; nothing cut")
            return 1
        refused = to_suite_clone("HEAD", f"cut-{version}", host, clone)
        if refused:
            print(refused)
            return 1
        q = shlex.quote
        locked = ssh(
            f"cd {q(clone)} && cat > pyproject.toml && nice -n 18 uv lock -q >&2 && cat uv.lock;"
            " rc=$?; git checkout -q -- pyproject.toml uv.lock; exit $rc",
            host,
            stdin=stamped,
        )
        if locked.returncode != 0:
            print(f"uv lock on {host} failed:\n{locked.stderr.strip()[-2000:]}")
            return 1
        if not lock_moves_only_self(lock, locked.stdout, name, version):
            print(f"uv lock on {host} moved more than {name}'s own version: a dependency floats; nothing cut")
            return 1
        (ROOT / "pyproject.toml").write_text(stamped, encoding="utf-8")
        (ROOT / "uv.lock").write_text(locked.stdout, encoding="utf-8")
        (ROOT / "docs" / "CHANGELOG.md").write_text(dated, encoding="utf-8")
        message = (
            f"{version}: stamp, lock, changelog dated {day}\n\n"
            f"`release-tail.py cut`: uv lock run on {host}, only {name} moves ({current} -> {version}).\n\n"
            "Seat: just-dna-registry/lead\n"
            "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
        )
        git("commit", "-q", "--only", "-m", message, "--", *STAMPED)
        print(f"cut {version} at {git('rev-parse', '--short', 'HEAD')} ({current} -> {version}, dated {day})")
    if push:
        git("push", "-q", "origin", "HEAD")
        print(f"pushed {git('rev-parse', '--abbrev-ref', 'HEAD')}")
    return 0


def suite(version: str, commit: str, host: str, clone: str) -> int:
    q = shlex.quote
    log = SUITE_LOG.format(version=version)
    alive = ssh(f"[ -f {q(log)}.pid ] && kill -0 $(cut -d' ' -f1 {q(log)}.pid) 2>/dev/null", host)
    if alive.returncode == 0:
        print(
            f"a run of {log} is alive on {host}: wait for it, or `detached-run.py stop` it; nothing started"
        )
        return 1
    refused = to_suite_clone(commit, f"suite-{version}", host, clone)
    if refused:
        print(refused)
        return 1
    started = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "detached-run.py"),
            "start",
            "--log",
            log,
            "--host",
            host,
            "--cwd",
            clone,
            "--",
            "sh",
            "scripts/whale-suite.sh",
            version,
        ],
    )
    if started.returncode != 0:
        return 1
    print(f"suite of {version} on {git('rev-parse', '--short', commit)} started; wait with:")
    print(f"  python3 scripts/detached-run.py wait --log {log} --host {host} --stall-minutes 30")
    return 0


def suite_gate(version: str, commit: str, host: str) -> tuple[bool, str]:
    read = ssh(f"cat {shlex.quote(SUITE_RESULT.format(version=version))}", host, timeout=60)
    if read.returncode != 0:
        return False, f"no suite result for {version} on {host}"
    return suite_verdict(read.stdout, trees_of(commit))


def default_dist(version: str) -> Path:
    return Path(tempfile.gettempdir()) / f"{project_name()}-dist-{version}"


def build(version: str, commit: str, dist: Path) -> int:
    name = project_name()
    present = built_files(dist, name, version) if dist.is_dir() else {}
    if len(present) >= 2:
        print(f"{name} {version} is built in {dist} already: {', '.join(sorted(present))}")
        return 0
    source = dist / "source"
    if source.exists():
        subprocess.run(["rm", "-rf", str(source)], check=True)
    source.mkdir(parents=True)
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=tar", commit], capture_output=True, check=True
    )
    subprocess.run(["tar", "-x", "-C", str(source)], input=archive.stdout, check=True)
    stamped = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if stamped != version:
        print(f"{commit} is stamped {stamped}, not {version}: nothing built")
        return 1
    built = subprocess.run(["uv", "build", "-q", "--out-dir", str(dist)], cwd=source)
    subprocess.run(["rm", "-rf", str(source)], check=True)
    if built.returncode != 0:
        print(f"uv build exited {built.returncode}")
        return 1
    files = built_files(dist, name, version)
    sdists = [dist / f for f in files if f.endswith(".tar.gz")]
    wheels = [dist / f for f in files if f.endswith(".whl")]
    if len(sdists) != 1 or len(wheels) != 1:
        print(f"expected one sdist and one wheel in {dist}, found {sorted(files)}")
        return 1
    with tarfile.open(sdists[0]) as sdist:
        if not any(member.endswith("/uv.lock") for member in sdist.getnames()):
            print(f"{sdists[0].name} carries no uv.lock: a box that runs from PyPI would resolve the newest")
            return 1
    with zipfile.ZipFile(wheels[0]) as wheel:
        if not any(member.endswith("ui/static/app.js") for member in wheel.namelist()):
            print(f"{wheels[0].name} carries no ui/static/app.js: the console would be blank")
            return 1
    for fname, digest in files.items():
        print(f"  built {fname}: {digest[:12]}")
    return 0


def health_version(url: str) -> str | None:
    try:
        body = fetch_json(f"{url}/health")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None
    return (body or {}).get("version")


def main_checkout() -> Path:
    """The clone's main working tree, where `.env` and the project environment live (a worktree has neither)."""
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def borrowed_venv(root: Path, checkouts: list[Path]) -> Path | None:
    """The checkout whose environment `root/.venv` really is, when that is not `root`'s own; None when it is."""
    venv = root / ".venv"
    if not venv.is_symlink():
        return None
    real, here = venv.resolve(), root.resolve()
    # The innermost one holding it: the main checkout holds every worktree under `.worktrees/`.
    holding = [c for c in (c.resolve() for c in checkouts) if real.is_relative_to(c)]
    owner = max(holding, key=lambda c: len(c.parts), default=None)
    return None if owner in (None, here) else owner


def deploy(version: str, boxes: list[str], minor: bool) -> int:
    if dotenv_values is None:
        print(
            "deploy needs python-dotenv: run it as `uv run --no-sync python scripts/release-tail.py deploy ...`"
        )
        return 1
    home = main_checkout()
    env_file = home / ".env"
    tokens = dotenv_values(env_file)
    wanted = version_tuple(version)
    for box in boxes:
        url, key = BOXES[box]
        running = health_version(url)
        if running == version:
            print(f"{box}: runs {version} already")
            continue
        if running is None:
            print(f"{box}: /health did not answer with a version; nothing moved")
            return 1
        if version_tuple(running)[0] != wanted[0]:
            print(f"{box}: {running} -> {version} is another major, the person's; nothing moved")
            return 1
        if version_tuple(running)[1] != wanted[1] and not minor:
            print(
                f"{box}: {running} -> {version} is another minor: pass --minor, and run its sweep after; nothing moved"
            )
            return 1
        token = tokens.get(key)
        if not token:
            print(f"{box}: {key} is not set in {env_file}; nothing moved")
            return 1
        env = {**os.environ, "REGISTRY_URL": url, "REGISTRY_TOKEN": token}
        print(f"{box}: {running} -> {version}")
        moved = subprocess.run(
            ["uv", "run", "--no-sync", "registry-client", "deploy", version, "--wait"], cwd=home, env=env
        )
        after = health_version(url)
        if moved.returncode != 0 or after != version:
            print(
                f"{box}: the move did not end on {version} (exit {moved.returncode}, /health {after}); stopped here"
            )
            return 1
        print(f"{box}: /health {after}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="A registry patch from stamp to both boxes (desk #685, #793)."
    )
    sub = parser.add_subparsers(dest="step", required=True)
    p_cut = sub.add_parser("cut", help="stamp the next patch, relock on whale, date the changelog, commit")
    p_cut.add_argument("version")
    p_cut.add_argument("--push", action="store_true", help="push the branch after the commit")
    p_suite = sub.add_parser("suite", help="the full suite on whale, detached")
    p_suite.add_argument("version")
    p_suite.add_argument("--commit", default="HEAD", help="the commit to run (default HEAD)")
    p_build = sub.add_parser("build", help="wheel and sdist from git archive of a commit")
    p_build.add_argument("version")
    p_build.add_argument("--commit", required=True)
    p_build.add_argument("--dist", type=Path, help="default $TMPDIR/just-dna-registry-dist-VERSION")
    p_pre = sub.add_parser(
        "pre", help="before the publish ask: PyPI's upload status, the version not yet there"
    )
    p_pre.add_argument("version")
    p_post = sub.add_parser("post", help="after the publish: files checked by sha256, then the tag")
    p_post.add_argument("version")
    p_post.add_argument(
        "--dist", type=Path, required=True, help="the folder holding the built wheel and sdist"
    )
    p_post.add_argument("--commit", required=True, help="the merge commit the tag goes on")
    p_post.add_argument("--push", action="store_true", help="push the tag to origin")
    p_pub = sub.add_parser("publish", help="suite gate, build, pre, upload with the pypirc's token, post")
    p_pub.add_argument("version")
    p_pub.add_argument(
        "--dist", type=Path, help="default $TMPDIR/just-dna-registry-dist-VERSION, built when empty"
    )
    p_pub.add_argument("--commit", required=True, help="the merge commit the tag goes on")
    p_pub.add_argument("--push", action="store_true", help="push the tag to origin")
    p_pub.add_argument("--pypirc", type=Path, default=Path("~/.pypirc"), help="where the token is read")
    p_pub.add_argument("--no-suite", action="store_true", help="the suite ran elsewhere: skip whale's result")
    p_pub.add_argument("--deploy", action="store_true", help="then deploy both boxes")
    p_dep = sub.add_parser("deploy", help="polygon then production, each to /health naming the version")
    p_dep.add_argument("version")
    p_dep.add_argument(
        "--box", choices=list(BOXES), action="append", help="one box (repeatable); default both"
    )
    p_dep.add_argument("--minor", action="store_true", help="allow a move to another minor (as soon as PyPI serves it, D16; its sweep follows)")
    args = parser.parse_args()
    listed = git("worktree", "list", "--porcelain").splitlines()
    owner = borrowed_venv(ROOT, [Path(line.split(" ", 1)[1]) for line in listed if line.startswith("worktree ")])
    if owner is not None:
        print(f"{ROOT}/.venv is the environment of {owner}: a sync here would change that one (desk #921). "
              "Give this worktree its own, under /just-dna-cache/venvs/. Nothing done.")
        return 1
    if args.step == "cut":
        return cut(args.version, WHALE, SUITE_CLONE, args.push)
    if args.step == "suite":
        return suite(args.version, args.commit, WHALE, SUITE_CLONE)
    if args.step == "build":
        return build(args.version, args.commit, (args.dist or default_dist(args.version)).expanduser())
    if args.step == "deploy":
        return deploy(args.version, [b for b in BOXES if b in (args.box or BOXES)], args.minor)
    if args.step == "pre":
        return pre(args.version)
    if args.step == "publish":
        return publish(
            args.version,
            (args.dist or default_dist(args.version)).expanduser(),
            args.commit,
            args.push,
            args.pypirc.expanduser(),
            args.no_suite,
            args.deploy,
        )
    return post(args.version, args.dist.expanduser(), args.commit, args.push)


if __name__ == "__main__":
    sys.exit(main())
