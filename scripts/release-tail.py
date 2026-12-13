#!/usr/bin/env python3
"""The release tail around the person's PyPI publish step (desk #685).

    python3 scripts/release-tail.py pre 0.38.0
    python3 scripts/release-tail.py post 0.38.0 --dist ~/moves/dist-0.38.0 --commit 086f70a [--push]

`pre` runs before a publish is asked of the person: it reads PyPI's status page and says whether uploads look
paused or degraded (2026-12-07: PyPI had paused uploads and the person found out only by running the publish), and
whether the version is already on PyPI. Exit 0: ask the publish; 3: PyPI reports trouble, wait; 4: the status page
could not be read, so nothing is known; 5: the version is already published.

`post` runs after the person published: it compares PyPI's files for the version with the built ones by name and
sha256, and only when they are equal sets the annotated tag `vX.Y.Z` on the merge commit (as v0.37.0 sits on its
merge) and, with --push, pushes it. Exit 0: tagged; 6: PyPI's files differ from the dists or are not all there yet,
nothing tagged. It prints the desk lines to post; it posts nothing itself.

Standard library only, so it runs where no project environment is synced (whale's scratch copies, a clone on a
disk where `uv` must not write).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS_URL = "https://status.python.org/api/v2/summary.json"
PYPI_JSON = "https://pypi.org/pypi/{name}/{version}/json"
# What an upload goes through on PyPI's status page: the PyPI group and its file hosts. A component is matched by
# name, never by statuspage's group id, which is an internal key the page may renumber.
UPLOAD_PATH = ("PyPI", "pypi.org", "files.pythonhosted.org")


def project_name() -> str:
    with (ROOT / "pyproject.toml").open("rb") as fh:
        return str(tomllib.load(fh)["project"]["name"])


def fetch_json(url: str) -> dict | None:
    """The parsed body, or None on a 404; any other failure raises."""
    request = urllib.request.Request(url, headers={"User-Agent": "release-tail"})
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
    body = fetch_json(PYPI_JSON.format(name=name, version=version))
    if body is None:
        return None
    return {f["filename"]: f["digests"]["sha256"] for f in body.get("urls", [])}


def built_files(dist: Path, name: str, version: str) -> dict[str, str]:
    stem = f"{name.replace('-', '_')}-{version}"
    found = {}
    for path in sorted(dist.iterdir()):
        if path.name.startswith(stem + "-") or path.name == stem + ".tar.gz":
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
    args = parser.parse_args()
    if args.step == "pre":
        return pre(args.version)
    return post(args.version, args.dist.expanduser(), args.commit, args.push)


if __name__ == "__main__":
    sys.exit(main())
