#!/usr/bin/env python3
"""The release tail around the PyPI publish step (desk #685), and the publish itself (the person's grant,
2026-12-13: "You now get a grant to auto-publish registry pakage to pypi. Use UV_PUBLISH_TOKEN from pypirc").

    python3 scripts/release-tail.py pre 0.38.0
    python3 scripts/release-tail.py publish 0.38.0 --dist ~/moves/dist-0.38.0 --commit 086f70a [--push]
    python3 scripts/release-tail.py post 0.38.0 --dist ~/moves/dist-0.38.0 --commit 086f70a [--push]

`pre` runs before a publish is asked of the person: it reads PyPI's status page and says whether uploads look
paused or degraded (2026-12-07: PyPI had paused uploads and the person found out only by running the publish), and
whether the version is already on PyPI. Exit 0: ask the publish; 3: PyPI reports trouble, wait; 4: the status page
could not be read, so nothing is known; 5: the version is already published.

`publish` runs `pre`, uploads the dists with `uv publish`, waits for PyPI to serve them, then runs `post`. The token
is the `UV_PUBLISH_TOKEN=` line of `~/.pypirc`, or its `[pypi]` `password` (or `UV_PUBLISH_TOKEN` when exported), handed to `uv`
in its environment and never printed. Exit codes are `pre`'s and `post`'s; 2: no token; 7: the upload failed.

`post` runs after the publish: it compares PyPI's files for the version with the built ones by name and
sha256, and only when they are equal sets the annotated tag `vX.Y.Z` on the merge commit (as v0.37.0 sits on its
merge) and, with --push, pushes it. Exit 0: tagged; 6: PyPI's files differ from the dists or are not all there yet,
nothing tagged. It prints the desk lines to post; it posts nothing itself.

Standard library only, so it runs where no project environment is synced (whale's scratch copies, a clone on a
disk where `uv` must not write).
"""

from __future__ import annotations

import argparse
import configparser
import hashlib
import json
import os
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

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


def publish(version: str, dist: Path, commit: str, push: bool, pypirc: Path) -> int:
    name = project_name()
    built = built_files(dist, name, version)
    if not built:
        print(f"no {name} {version} files in {dist}")
        return 6
    state = pre(version)
    if state == 5:
        return post(version, dist, commit, push)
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
    return post(version, dist, commit, push)


def main() -> int:
    parser = argparse.ArgumentParser(description="The release tail around the PyPI publish step (desk #685).")
    sub = parser.add_subparsers(dest="step", required=True)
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
    p_pub = sub.add_parser("publish", help="pre, upload with the pypirc's token, then post")
    p_pub.add_argument("version")
    p_pub.add_argument(
        "--dist", type=Path, required=True, help="the folder holding the built wheel and sdist"
    )
    p_pub.add_argument("--commit", required=True, help="the merge commit the tag goes on")
    p_pub.add_argument("--push", action="store_true", help="push the tag to origin")
    p_pub.add_argument("--pypirc", type=Path, default=Path("~/.pypirc"), help="where the token is read")
    args = parser.parse_args()
    if args.step == "pre":
        return pre(args.version)
    if args.step == "publish":
        return publish(args.version, args.dist.expanduser(), args.commit, args.push, args.pypirc.expanduser())
    return post(args.version, args.dist.expanduser(), args.commit, args.push)


if __name__ == "__main__":
    sys.exit(main())
