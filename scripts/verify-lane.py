#!/usr/bin/env python3
"""Check a pulled snapshot lane's files against the hub's own checksums (desk #687).

    uv run --no-sync python scripts/verify-lane.py ensembl clinvar_gkm
    uv run --no-sync python scripts/verify-lane.py dbsnp_history --path /data/just-dna-cache/dbsnp_history

For each lane named, the folder is the one this box resolves (`enrich.lane_presence`, the server's own
settings), or --path for one lane. Every file the lane's pull record lists (else every hub file found locally) is
hashed and compared with the hub's head: an LFS file by its sha256, any other by its git blob id. It exists
because a disk that returns flipped bits reads as a present, well-labelled lane (2026-12-08: five
ensembl_variations parquets on october), and nothing upstream verifies a pull yet. When upstream's enricher
ships a verify of its own (asked through the correspondence seat), this script goes.

A mismatch against a hub whose `release.json` differs from the local one may be a newer release rather than
damage, and is said so. Exit 0: every file equal; 1: a file differs or is missing; 2: nothing to check.
Reads only: nothing is downloaded or rewritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from huggingface_hub import HfApi, RepoFile, get_token
from just_dna_enricher.locations import RELEASE_FILENAME, SNAPSHOT_REPO_IDS

from just_dna_registry.config import get_settings
from just_dna_registry.services.enrich import lane_presence

CHUNK = 1 << 22
PULL_RECORD = "pull-record.json"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def git_blob_id(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 - git's object id, not security


def hub_files(repo: str) -> dict[str, RepoFile]:
    tree = HfApi(token=get_token()).list_repo_tree(repo, repo_type="dataset", recursive=True, expand=True)
    return {entry.path: entry for entry in tree if isinstance(entry, RepoFile)}


def recorded_files(where: Path) -> list[str] | None:
    record = where / PULL_RECORD
    if not record.exists():
        return None
    files = json.loads(record.read_text()).get("files")
    return [str(f) for f in files] if isinstance(files, list) else None


def verify(lane: str, where: Path) -> int:
    repo = SNAPSHOT_REPO_IDS.get(lane)
    if repo is None:
        print(f"{lane}: no published repository upstream (a built lane): nothing to compare")
        return 2
    hub = hub_files(repo)
    names = recorded_files(where) or sorted(p for p in hub if (where / p).is_file() and p != ".gitattributes")
    if not names:
        print(f"{lane}: no file of {repo} found under {where}")
        return 2
    bad = 0
    for name in names:
        local, remote = where / name, hub.get(name)
        if remote is None:
            print(f"  {name}: not on the hub's head")
            bad += 1
            continue
        if not local.is_file():
            print(f"  {name}: missing here")
            bad += 1
            continue
        if remote.lfs is not None:
            ours, theirs = sha256_of(local), remote.lfs.sha256
        else:
            ours, theirs = git_blob_id(local), remote.blob_id
        if ours != theirs:
            print(f"  {name}: differs (here {ours[:12]}, hub {theirs[:12]})")
            bad += 1
    hub_release = hub.get(RELEASE_FILENAME)
    local_release = where / RELEASE_FILENAME
    moved = (
        hub_release is not None
        and local_release.is_file()
        and git_blob_id(local_release) != hub_release.blob_id
    )
    verdict = "all equal" if not bad else f"{bad} of {len(names)} differ or are missing"
    print(f"{lane}: {len(names)} files under {where} against {repo}: {verdict}")
    if bad and moved:
        print(
            f"  the hub's {RELEASE_FILENAME} differs from this one: the hub may hold a newer release, not damage here"
        )
    return 1 if bad else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check pulled lanes against the hub's checksums (desk #687)."
    )
    parser.add_argument("lanes", nargs="+", help="lane names, as `registry warm-caches` lists them")
    parser.add_argument(
        "--path", type=Path, help="the lane's folder, for a single lane, instead of this box's"
    )
    args = parser.parse_args()
    if args.path and len(args.lanes) != 1:
        parser.error("--path names one lane's folder")
    present = {} if args.path else lane_presence(get_settings())
    codes = set()
    for lane in args.lanes:
        where = args.path or present.get(lane)
        if where is None:
            print(f"{lane}: not present on this box")
            codes.add(2)
            continue
        codes.add(verify(lane, Path(where)))
    return 1 if 1 in codes else 2 if 2 in codes else 0


if __name__ == "__main__":
    sys.exit(main())
