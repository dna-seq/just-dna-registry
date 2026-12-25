"""Copy a registry's stored versions from this box's disk to its HuggingFace store, before the box moves to it (D9).

What the store should hold is read off the **catalog's manifest** of each version, which is the one the API serves, and
not off the disk: every file it attests, by the hash it gives, and a manifest that says the same. A file on the disk is
sent only where its bytes are the ones attested, so a stale or damaged one is reported and never copied; one the manifest
does not name (a version from before `manifest.derived` keeps its tables so) is sent where the store has none. What
the store holds is read off the hub's own listing: the sha256 of a file it keeps in LFS, and the git hash of any other,
which is computed here from the same bytes. So a version already there costs no upload and no download, a run that stopped
half way is finished by the next one, and the check after the copy is the same question asked again.

One commit per module, because the hub limits a repo's commits per hour and a catalog has more versions than that.
Nothing is deleted, on the disk or in the store.
"""

import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from just_dna_format.integrity import sha256_bytes
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.bundle import attested_files
from just_dna_registry.db.repository import Repository
from just_dna_registry.storage.base import version_key
from just_dna_registry.storage.hf import HfStorage, StoredFile
from just_dna_registry.storage.local import LocalStorage
from just_dna_registry.stored_manifest import manifest_file

logger = logging.getLogger(__name__)

MANIFEST = "manifest.json"


@dataclass
class VersionPlan:
    """One version: what the store lacks of it, and what is wrong with it."""

    label: str
    key: str
    row: Any
    #: What to send, by name: the bytes of the manifest, the path of anything else.
    send: dict[str, bytes | Path] = field(default_factory=dict)
    #: Attested, and neither in the store nor on the disk with the attested bytes. An artifact file here is a failure.
    missing: list[str] = field(default_factory=list)
    broken: bool = False
    #: The manifest on the disk is not the catalog's. The catalog's is the one sent.
    manifest_differs: bool = False


@dataclass
class ModuleFill:
    """One module's line in the report."""

    module: str
    versions: int
    commit: str | None = None  # what the copy made, or None where nothing was sent
    sent: int = 0  # versions with something to send
    files: int = 0
    bytes: int = 0
    manifests_differ: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def _git_blob(data: bytes) -> str:
    """The name git gives these bytes, which the hub lists for a file it does not keep in LFS."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def _holds(stored: StoredFile | None, data: bytes) -> bool:
    if stored is None:
        return False
    return sha256_bytes(data) == f"sha256:{stored.sha256}" if stored.sha256 else stored.blob == _git_blob(data)


def _manifest_to_send(
    raw: str, key: str, disk: LocalStorage, store: HfStorage, stored: StoredFile | None
) -> tuple[bytes | None, bool]:
    """The `manifest.json` the store needs, or `None` when its own says what the catalog says; and whether the disk's
    differs. The disk's bytes go where they say the same, so a version's files arrive as they were published."""
    manifest = ModuleManifest.model_validate_json(raw)

    def says_the_same(held: bytes) -> bool:
        return ModuleManifest.model_validate_json(held).model_dump() == manifest.model_dump()

    body, differs = manifest_file(raw), False
    if disk.exists(key, MANIFEST):
        on_disk = disk.read_file(key, MANIFEST)
        differs = not says_the_same(on_disk)
        body = body if differs else on_disk
    if _holds(stored, body) or (stored is not None and says_the_same(store.read_file(key, MANIFEST))):
        return None, differs
    return body, differs


def _plan(row: Any, disk: LocalStorage, store: HfStorage, held: dict[str, StoredFile]) -> VersionPlan:
    key = version_key(row["namespace"], row["name"], row["version"])
    plan = VersionPlan(label=f"{row['namespace']}/{row['name']}@{row['version']}", key=key, row=row)
    manifest = ModuleManifest.model_validate_json(row["manifest_json"])
    body, plan.manifest_differs = _manifest_to_send(row["manifest_json"], key, disk, store, held.get(f"{key}/{MANIFEST}"))
    if body is not None:
        plan.send[MANIFEST] = body

    artifact = {f.name for f in manifest.artifact.files}
    unnamed = dict.fromkeys(n for n in disk.list_files(key) if n != MANIFEST)
    for name, declared in (unnamed | attested_files(manifest)).items():
        stored = held.get(f"{key}/{name}")
        if stored is not None and declared is None:
            continue
        if stored is not None and stored.sha256 and declared == f"sha256:{stored.sha256}":
            continue
        data = disk.read_file(key, name) if disk.exists(key, name) else None
        if data is not None and declared in (None, sha256_bytes(data)):  # the disk's is the one attested
            if not _holds(stored, data):
                plan.send[name] = disk.path(key, name)
        elif stored is None or (declared is not None and sha256_bytes(store.read_file(key, name)) != declared):
            # Not on the disk as attested, and not in the store either. (Published after the move, a version is in the
            # store alone, and its small files are read back to be sure.)
            plan.missing.append(name)
            plan.broken = plan.broken or name in artifact
    return plan


def _send(
    repo: Repository, disk: LocalStorage, store: HfStorage, head: str | None, module: str,
    whole: list[VersionPlan], sending: list[VersionPlan], line: ModuleFill,
) -> None:
    """One module's commit, its check against the hub's listing at that commit, and the commit recorded."""
    unstored: set[str] = set()
    try:
        if sending:
            line.commit = store.store_versions({p.key: p.send for p in sending}, message=f"store {module}")
            _, now = store.stored(module, revision=line.commit)
            again = [_plan(p.row, disk, store, now) for p in sending]
            unstored = {p.key for p in again if p.send or p.broken}
            line.failed += [f"{p.label}: not in the store as sent: {', '.join(p.send)}" for p in again if p.key in unstored]
    except Exception as exc:  # noqa: BLE001 - any hub failure is one module's, reported; the rest go on
        logger.warning("%s: not stored: %s", module, exc)
        line.failed.append(f"{module}: {type(exc).__name__}")
        return
    for p in whole:
        # A version already there keeps the commit it has: that one holds it too.
        commit = line.commit if p.send else p.row["store_commit"] or head
        if p.key not in unstored and commit != p.row["store_commit"]:
            repo.set_store_commit(p.row["namespace"], p.row["name"], p.row["version"], commit)


def fill_store(
    repo: Repository,
    disk: LocalStorage,
    store: HfStorage,
    *,
    apply: bool,
    report: Callable[[ModuleFill], None] = lambda _: None,
) -> list[ModuleFill]:
    """Bring `store` up to every version the catalog lists. Reports each module as it is done; `apply=False` sends nothing.

    A version whose artifact cannot be found whole anywhere is failed and not sent, and the rest go on. A version the
    store holds, checked against the hub's listing at one commit, has that commit recorded in the catalog.
    """
    head, held = store.stored()
    modules: dict[str, list[Any]] = {}
    for row in repo.list_all_versions():
        modules.setdefault(f"{row['namespace']}/{row['name']}", []).append(row)
    lines: list[ModuleFill] = []
    for module, rows in sorted(modules.items()):
        plans = [_plan(row, disk, store, held) for row in rows]
        line = ModuleFill(module=module, versions=len(rows))
        whole = [p for p in plans if not p.broken]
        sending = [p for p in whole if p.send]
        line.sent = len(sending)
        line.files = sum(len(p.send) for p in sending)
        line.bytes = sum(len(d) if isinstance(d, bytes) else d.stat().st_size for p in sending for d in p.send.values())
        line.manifests_differ = [p.label for p in plans if p.manifest_differs]
        line.missing = [f"{p.label}: {name}" for p in plans for name in p.missing]
        line.failed = [f"{p.label}: its artifact is not whole on this disk" for p in plans if p.broken]
        if apply:
            _send(repo, disk, store, head, module, whole, sending, line)
        lines.append(line)
        report(line)
    return lines
