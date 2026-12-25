"""
HuggingFace Hub dataset storage backend (SPEC §9 hybrid).

A module version's files live under `data/{namespace}/{name}/{version}/…` in the configured HF
dataset repo. Writes are a single commit; reads go through `HfFileSystem` (fsspec — never
`snapshot_download`, per project rules); `file_url` returns the HF `resolve` CDN URL so the API
`302`-redirects downloads to the CDN instead of proxying bytes.

Requires a write-capable token (validated at startup by `startup.validate_hf_access`) and a
**public** dataset repo so `resolve` URLs are fetchable without auth. Server-tier only.
"""

import contextlib
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

# `CommitOperationAdd` from the package root, never `huggingface_hub.hf_api`: 1.32.0 stopped
# re-exporting it there (it lives in `_commit_api`), and the root export has been stable since
# long before the `>=0.34.0` floor. The private module path was an implementation detail we
# happened to import, and a relock that swept 1.31 → 1.32 turned every server import into an
# `ImportError` at collection time.
from huggingface_hub import (
    CommitOperationAdd,
    CommitOperationCopy,
    CommitOperationDelete,
    HfApi,
    HfFileSystem,
    RepoFile,
)
from huggingface_hub.errors import EntryNotFoundError, HfHubHTTPError, RepositoryNotFoundError
from pydantic import ValidationError

from just_dna_registry.catalog_index import DATA_PREFIX, INDEX_FILE, CatalogIndex

#: How many times an index write starts over because another commit landed under it.
INDEX_ATTEMPTS = 5

#: How long a head read from the hub answers for, in seconds: a sweep asks about dozens of files a module, and the hub
#: counts requests. This process's own writes never wait for it; another process's (a CLI run beside the server) can.
HEAD_SECONDS = 5.0

#: What the hub answers a commit whose `parent_commit` is no longer the head (412), or that raced another (409).
_HEAD_MOVED = frozenset({409, 412})


@dataclass(frozen=True)
class StoredFile:
    """One file as the hub lists it: `sha256` (bare hex) for one it keeps in LFS, and git's name for its bytes otherwise."""

    blob: str
    sha256: str | None


class HfStorage:
    """Version-scoped store over an HF dataset repo."""

    def __init__(
        self, repo_id: str, token: str | None = None, *, prefix: str = DATA_PREFIX, revision: str = "main"
    ) -> None:
        self.repo_id = repo_id
        self.prefix = prefix
        self.revision = revision
        self._api = HfApi(token=token)
        self._fs = HfFileSystem(token=token)
        self._head: tuple[str, float] | None = None
        self._writes = 0
        self._head_lock = threading.Lock()

    def _repo_path(self, key: str, name: str) -> str:
        return f"{self.prefix}/{key}/{name}"

    def _head_commit(self) -> str:
        """The commit reads go to: the head, asked again after any write of ours or `HEAD_SECONDS`.

        `HfFileSystem` keeps every folder listing it has seen under the path it was asked by, for as long as it lives,
        and our writes go through `HfApi`, which it never hears of. Asked at `main`, a folder looked at before a write
        kept its old answer: the first live trial's revert restored every file and then read them as missing (desk
        #951). A commit's listing never changes, so a path naming one cannot go stale."""
        with self._head_lock:
            if self._head is not None and time.monotonic() - self._head[1] < HEAD_SECONDS:
                return self._head[0]
            writes = self._writes
        asked = time.monotonic()
        head = self._api.repo_info(self.repo_id, repo_type="dataset", revision=self.revision).sha
        with self._head_lock:
            if writes == self._writes:  # a write that landed meanwhile may be newer than this answer
                self._head = (head, asked)
        return head

    @contextlib.contextmanager
    def _writing(self) -> Iterator[None]:
        """Around each write: whatever head was known before it is not trusted after it, failed or not."""
        try:
            yield
        finally:
            with self._head_lock:
                self._writes += 1
                self._head = None

    def _fs_path(self, key: str, name: str) -> str:
        return f"datasets/{self.repo_id}@{self._head_commit()}/{self._repo_path(key, name)}"

    def store_module(self, key: str, files: Mapping[str, bytes]) -> str | None:
        return self.store_versions({key: files}, message=f"publish {key}")

    def store_versions(self, versions: Mapping[str, Mapping[str, bytes | Path]], *, message: str) -> str:
        """Several versions' files in one commit, by key, each as bytes or as a path to read; returns the commit."""
        operations = [
            CommitOperationAdd(path_in_repo=self._repo_path(key, name), path_or_fileobj=data)
            for key, files in versions.items() for name, data in files.items()
        ]
        with self._writing():
            return self._api.create_commit(
                repo_id=self.repo_id,
                repo_type="dataset",
                operations=operations,
                commit_message=message,
                revision=self.revision,
            ).oid

    def stored(self, prefix: str = "", *, revision: str | None = None) -> tuple[str | None, dict[str, StoredFile]]:
        """What the repo lists under `prefix` (a key, or part of one) at one commit, the head unless named: that commit,
        and each file by `{key}/{name}`. Nothing is downloaded. `(None, {})` for a repo that does not exist."""
        try:
            commit = revision or self._api.repo_info(self.repo_id, repo_type="dataset", revision=self.revision).sha
            listed = list(self._api.list_repo_tree(
                self.repo_id, f"{self.prefix}/{prefix}".rstrip("/"), recursive=True, repo_type="dataset", revision=commit,
            ))
        except RepositoryNotFoundError:
            return None, {}
        except EntryNotFoundError:  # a repo with nothing under it yet
            return commit, {}
        return commit, {
            item.path.removeprefix(f"{self.prefix}/"): StoredFile(item.blob_id, item.lfs.sha256 if item.lfs else None)
            for item in listed if isinstance(item, RepoFile)
        }

    def write_index(self, build: Callable[[], CatalogIndex]) -> str | None:
        """Write the repo's `index.json` as `build` makes it, and return the commit, or `None` when the one there
        already says the same.

        The commit names the head read **before** `build` ran, so the hub refuses it if anything landed in between,
        another process's index included; then the head is read and the index built again. So the index at the head
        is never older than the catalog was when that head was written, whoever writes it.
        """
        for _ in range(INDEX_ATTEMPTS):
            head = self._api.repo_info(self.repo_id, repo_type="dataset", revision=self.revision).sha
            index = build()
            if self._index_key_at(head) == index.content_key():
                return None
            try:
                with self._writing():
                    return self._api.create_commit(
                        repo_id=self.repo_id, repo_type="dataset", revision=self.revision, parent_commit=head,
                        operations=[CommitOperationAdd(path_in_repo=INDEX_FILE, path_or_fileobj=index.to_bytes())],
                        commit_message=f"index: {len(index.modules)} modules",
                    ).oid
            except HfHubHTTPError as exc:
                if exc.response is None or exc.response.status_code not in _HEAD_MOVED:
                    raise
        raise RuntimeError(f"{self.repo_id}: other commits kept landing under the index")

    def _index_key_at(self, commit: str) -> str | None:
        """What the index at `commit` says, or `None` for none there or one this version cannot read. Read at the commit
        and not at `main`: the filesystem caches what it has seen under a path, and a commit's file never changes."""
        try:
            raw = self._fs.cat_file(f"datasets/{self.repo_id}@{commit}/{INDEX_FILE}")
            return CatalogIndex.model_validate_json(raw).content_key()
        except (FileNotFoundError, ValidationError):
            return None

    def exists(self, key: str, name: str) -> bool:
        return self._fs.exists(self._fs_path(key, name))

    def read_file(self, key: str, name: str) -> bytes:
        return self._fs.cat_file(self._fs_path(key, name))

    def file_url(self, key: str, name: str) -> str | None:
        return (
            f"https://huggingface.co/datasets/{self.repo_id}/resolve/"
            f"{self.revision}/{self._repo_path(key, name)}"
        )

    def copy_module(self, src: str, dst: str, overrides: Mapping[str, bytes]) -> str | None:
        """One commit. The hub copies only LFS files server-side (`CommitOperationCopy`), which are the
        parquets that make a version large; every other file is read and re-added, as is each override."""
        names = self.list_files(src)
        lfs = {
            info.path for info in self._api.get_paths_info(
                self.repo_id, [self._repo_path(src, n) for n in names if n not in overrides],
                repo_type="dataset", revision=self.revision,
            )
            if getattr(info, "lfs", None) is not None
        } if names else set()
        operations: list[CommitOperationAdd | CommitOperationCopy] = []
        for name in sorted({*names, *overrides}):
            target = self._repo_path(dst, name)
            if name in overrides:
                operations.append(CommitOperationAdd(path_in_repo=target, path_or_fileobj=overrides[name]))
            elif self._repo_path(src, name) in lfs:
                operations.append(CommitOperationCopy(
                    src_path_in_repo=self._repo_path(src, name), path_in_repo=target,
                    src_revision=self.revision,
                ))
            else:
                operations.append(CommitOperationAdd(
                    path_in_repo=target, path_or_fileobj=self.read_file(src, name)
                ))
        with self._writing():
            return self._api.create_commit(
                repo_id=self.repo_id, repo_type="dataset", operations=operations,
                commit_message=f"copy {src} to {dst}", revision=self.revision,
            ).oid

    def remove(self, key: str) -> None:
        # Broad on purpose and unchanged in substance: removal is idempotent, so an already-absent
        # folder (or any other failure to delete one) is not worth propagating to the caller.
        with contextlib.suppress(Exception), self._writing():
            self._api.delete_folder(
                path_in_repo=f"{self.prefix}/{key}",
                repo_id=self.repo_id,
                repo_type="dataset",
                revision=self.revision,
            )

    def list_files(self, key: str) -> list[str]:
        base = f"datasets/{self.repo_id}@{self._head_commit()}/{self.prefix}/{key}"
        try:
            found = self._fs.find(base, detail=False)
        except FileNotFoundError:
            return []
        return sorted(path[len(base) + 1 :] for path in found if path.startswith(base + "/"))

    def restore(self, key: str, files: Mapping[str, bytes | None]) -> None:
        # Unlike `remove`, nothing is suppressed: a revert reads its result back, and an error it cannot see would
        # read as a file restored. The hub refuses to delete a file that is not there, so those are left out.
        held = set(self.list_files(key)) if None in files.values() else set()
        operations: list[CommitOperationAdd | CommitOperationDelete] = [
            CommitOperationDelete(path_in_repo=self._repo_path(key, name)) if data is None
            else CommitOperationAdd(path_in_repo=self._repo_path(key, name), path_or_fileobj=data)
            for name, data in sorted(files.items()) if data is not None or name in held
        ]
        if not operations:
            return
        with self._writing():
            self._api.create_commit(
                repo_id=self.repo_id, repo_type="dataset", operations=operations,
                commit_message=f"revert {key}", revision=self.revision,
            )
