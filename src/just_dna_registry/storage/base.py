"""
Storage backend interface. A module version's files live under a version-scoped key
(`{namespace}/{name}/{version}`), matching SPEC §9's `data/{name}/v{N}/` layout. Version-scoping
(rather than content-addressing by `artifact.digest`) keeps per-version logs and the
version-filled `manifest.json` from colliding across versions that share an identical artifact;
the digest still lives in the manifest as the integrity/byte identity.

The MVP ships `LocalStorage`; a production `HfStorage` (HuggingFace Hub) backend implements the
same interface and is wired in a later milestone.
"""

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


def version_key(namespace: str, name: str, version: str) -> str:
    """The storage key for a published version: `{namespace}/{name}/{version}`."""
    return f"{namespace}/{name}/{version}"


@runtime_checkable
class StorageBackend(Protocol):
    """Store for a compiled module version's files, addressed by a version key."""

    def store_module(self, key: str, files: Mapping[str, bytes]) -> str | None:
        """Persist every file of a module version under `key` (relative names, may be nested). Returns the commit
        that holds them, or `None` from a backend that keeps no history."""
        ...

    def exists(self, key: str, name: str) -> bool:
        """Whether `name` exists under `key`."""
        ...

    def read_file(self, key: str, name: str) -> bytes:
        """Return the raw bytes of `name` under `key`."""
        ...

    def file_url(self, key: str, name: str) -> str | None:
        """
        An external (CDN/presigned) URL for `name`, or `None` when the backend has no external
        URL and the API should serve the bytes itself (the local backend's behavior).
        """
        ...

    def list_files(self, key: str) -> list[str]:
        """Every file stored under `key` (a version key or a prefix), as names relative to `key`,
        sorted. Empty when nothing is there. A maintenance run reads it to capture what a removal
        is about to delete, so the removal can be reverted (`maintenance.JournaledStorage`)."""
        ...

    def restore(self, key: str, files: Mapping[str, bytes | None]) -> None:
        """Make each named file under `key` what it was: these bytes, or absent for `None`. Idempotent. What a revert
        calls, a version at a time: on HuggingFace that is one commit, and the hub limits commits."""
        ...

    def copy_module(self, src: str, dst: str, overrides: Mapping[str, bytes]) -> str | None:
        """Copy every file under `src` to `dst`, writing `overrides` instead for the names it holds
        (and adding any it holds that `src` lacks). Returns the commit, as `store_module` does. A namespace
        rename's copy (0.29): on HuggingFace the large files are copied server-side, not re-uploaded."""
        ...

    def remove(self, key: str) -> None:
        """Hard-delete everything stored under `key` (a version key or a `{ns}/{name}` / `{ns}`
        prefix). Used only by the ops removal CLI, never the public API. Idempotent."""
        ...
