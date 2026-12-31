# Upstream ledger: huggingface-hub

`huggingface/huggingface_hub`, the storage backend modules are published to (CLAUDE.md, "HuggingFace / fsspec
access"; the `server` extra). Releases are tags `vX.Y.Z`; notes on the GitHub releases page. A busy upstream,
watched by its tags only: `[seat.correspondence.watch.huggingface-hub]`, from a clone outside the repository at
`/data/sources/huggingface_hub` (its line in the liaison state file). Kept by the correspondence seat
(`docs/seats/CORRESPONDENCE.md`).

## Read mark

**`v2.9.0`** read (2026-12-30; `v2.9.0.rc0` to the final is the version line alone: 19 commits from `v2.8.0` by subject and the diff of `_commit_api.py`. #5608 and #5609 upload and copy large files of Xet V2 repositories by their Xet hash, see H6. #5663 clears cached listings below a removed directory, so H4 narrows for a delete made by the same instance; an answer cached before another process wrote stays. #5685 is for processes without a stderr. The rest is the CLI, auth, sandboxes and docs.). **`v2.8.0`** read (2026-12-25: 21 commits from `v2.7.0` by subject, and the diffs of `_commit_api.py`, `hf_file_system.py`, `lfs.py` and `utils/sha.py`. #5615 streams a binary file object to Xet instead of falling back to LFS; our `CommitOperationAdd`s carry `bytes`, which went to Xet already. #5560 accepts SHA-256 commit and blob ids, see H5. #5614 adds `hashAlgorithm` and `storageVersion` to a repo's info. The rest is the download path (#5588, #5589, #5599, #5604), which we do not call, buckets, the CLI, Jobs and a pytest plugin; `create_commit`, `delete_folder`, `get_paths_info` and `dataset_info` do not change. Taken by the bump of 2026-12-17, `6b3048e`). **`v2.7.0`** read (2026-12-14: 36 commits from `v2.6.0` by subject; `v2.7.0.rc0` to the final is the version bump alone. An AST map of `hf_api.py`'s changed lines lands in Jobs, Buckets, Space variables and `SpaceInfo`, and in `create_repo` only as a docstring link; nothing in `create_commit`, `delete_folder`, `get_paths_info` or `dataset_info`, and `_commit_api.py` is untouched. `hf_file_system.py`: #5550 resolves a stream file's size lazily (the `block_size=0` path, which our `exists`/`cat_file` do not open) and #5460 adds a POSIX `mode` to a file's cached info; `constants.py` gains only `X-File-Mode`. #5553 fixes a concurrent init of the shared blob store, a cache we never use. Taken by the bump of 2026-12-14, branch `deps-2026-12-14`). **`v2.6.0`** read (2026-12-04: 45 commits from `v2.5.0` by subject; `v2.6.0.rc0` to the final is the version bump alone. `hf_api.py` grows by 750 lines, all outside what we call: an AST map of the changed lines finds none in `create_commit`, `delete_folder`, `create_repo`, `get_paths_info` or `dataset_info`, and `_commit_api.py` and `hf_file_system.py` are untouched. The new code is billing credits, resource groups, Inference Endpoints, job waits; `copy_files` changes only its docstring. #5496 raises the `hf-xet` floor to `>=1.8.0` and hands the telemetry opt-out to the Xet session our commits upload through; we lock 1.8.0. #5403 refuses an unsafe commit hash or etag on the download path, which we do not call. Take at the Thursday bump). **`v2.5.0`** read (2026-11-26, its 75 commits from `v2.4.0` by subject, and the diffs of `hf_api.py` and `hf_file_system.py`, against the list below; 2.4.0 and earlier read 2026-11-05). Installed: `v2.9.0`
(`uv.lock`, the bump of 2026-12-31, `dbabc4f`; 2.8.0 from the bump of 2026-12-17, `6b3048e`; 2.7.0 from the bump of 2026-12-10, `26d01ee`; 2.5.0 from the bump of 2026-12-03, `4d825d0`; 2.4.0 came in by the bump of 2026-11-05, `bb42dbd`). The floor in `pyproject.toml` is still `huggingface-hub>=0.34.0`, which admits 0.x, 1.x and 2.x
alike: the 2.0 major came in by a relock (registry 0.26.2), not a decision. Nothing the registry calls was
removed or retyped in 2.0 to 2.4, so no cap is wanted.

## Backlog

None: read through `v2.9.0`.

## What the registry uses

From the imports under `src/` (an AST walk, 2026-11-04). Small, on purpose: the backend is meant to stay
swappable.

- `HfApi`: `create_commit(repo_id, repo_type="dataset", operations, commit_message, revision)`,
  `delete_folder(path_in_repo, repo_id, repo_type, revision)` and `get_paths_info` (the namespace rename's copy,
  `copy_module`) in `storage/hf.py`; `dataset_info(repo).sha` for a lane's remote read at one commit
  (`services/lanes.py`, 0.33); `create_repo(...,
  repo_type="dataset", exist_ok=True)` as the write-access probe in `startup.py:174`.
- `CommitOperationAdd(path_in_repo, path_or_fileobj=bytes)` and `CommitOperationCopy` (server-side copy of LFS
  files, `copy_module`, 0.29), imported from the package root (1.32.0 stopped
  re-exporting it from `huggingface_hub.hf_api`; CLAUDE.md).
- `HfFileSystem` (fsspec): `exists`, `cat_file` over `datasets/{repo}/{path}`. Never `snapshot_download`.
- The `resolve` URL shape `https://huggingface.co/datasets/{repo}/resolve/{revision}/{path}`, built by hand in
  `storage/hf.py` (`file_url`) and pinned by `tests/test_hf_storage.py`: downloads are a `302` to it.
- The token, read the way the library reads it (`HF_TOKEN`; `tests/test_startup.py`).

## Verdicts

- **H1 — 2.0 installs `httpx2`, and Starlette's TestClient prefers it.** Recorded, already handled: the SDK
  tests drive the client through `tests/sdk_transport.py` since 0.26.2. Production was never affected (a real
  socket). Nothing owed.
- **H2 — 2.0 moved the HTTP stack to `httpx2`, so its logs come from the `httpx2` and `httpcore2` loggers.
  *Breaks us, quietly.*** `logging_setup.py:20` `_NOISY` pins `"httpx", "httpcore"` to WARNING and not the new
  two, so under `debug` every Hub request is logged again. Mechanical: add both names. Five minutes. Sent to the
  lead 2026-11-05; **built** the same night (015d3d0, with a test over every installed transport).
- **H3 — `httpx2` uses the operating system's certificate store by default** (`SSL_CERT_FILE`/`SSL_CERT_DIR` still
  honoured). Nothing for us unless a box relies on a CA bundle the system store lacks; none is configured in
  this repo.
- **H4 — `HfFileSystem` caches listings and "not found" answers for the life of the instance** (2.2.0 made
  `exists(path, refresh=True)` clear a cached miss). The server and the CLI each hold one `HfStorage` for their
  whole run (`api/app.py:59`, `cli.py:120`), and `exists` never passes `refresh`. No symptom seen: a version's
  key is written once and asked about only after, so a cached miss needs a delete and re-publish of one key in a
  running process (the polygon's delete verb) or a key asked about before another process wrote it. Watch, not a
  task; reproduce before filing.
- **H5: 2.8.0 accepts SHA-256 repositories (#5560), and `registry fill-store` hashes git blobs with SHA-1 only.**
  `services/store_fill._git_blob` names a non-LFS file the way a SHA-1 repo does; upstream's `utils.sha.git_hash` now
  takes the algorithm and `CommitOperationAdd` picks it by the remote id's length. On a SHA-256 store `_holds` would
  miss every non-LFS file and each fill would re-send them, so the fill would stop converging without being wrong (a
  manifest is still compared by content). Production's store `just-dna-seq/registry` reads `hashAlgorithm: sha1`
  (as of 2026-12-25, not run as a fill). Watch only: it matters if a store is ever made SHA-256. The query:
  `curl -s https://huggingface.co/api/datasets/just-dna-seq/registry | python3 -c "import json,sys;print(json.load(sys.stdin)['hashAlgorithm'])"`.
- **H6: a Xet V2 repository lists no sha256 for its large files (2.9.0, #5608, #5609), and we read that sha256 in two places.** Read, not
  run. `HfStorage`'s listing would give `StoredFile.sha256 = None`, so `registry fill-store` would compare a parquet with a git hash and very
  likely send it again on every run (not converging, as in H5, not wrong). `copy_module` picks the files it copies server-side by `lfs`, so a
  namespace rename would download and re-upload every parquet (slow, not wrong). The fix would be to read `xet_hash` too. Both our repositories
  are version 1 (as of 2026-12-30), so watch only; it matters once this prints 2:
  `curl -s "https://huggingface.co/api/datasets/just-dna-seq/registry?expand=storageVersion" | python3 -c "import json,sys;print(json.load(sys.stdin)['storageVersion'])"`.
- Read, nothing for us: 2.0's removed APIs (none of them called here); 2.1 `HfFileSystem.get_file` through
  `hf_xet` (we use `cat_file`), Jobs, Inference, Sandboxes; 2.2 jobs and download changes; 2.3 bucket
  `live_follow`, parallel listing, `create_commit` keeping a re-added file (we only add); 2.4 bucket copies, a
  clearer "repository not found". 2.5: `EgressLimitError` on a 402 `EgressLimitReached` (#5434), a subclass of `HfHubHTTPError`, so `services/lanes.py:192` still catches it; empty User-Agent parts dropped (#5368, we set none); `HfFileSystem` bucket transactions, exclusive create raising `FileExistsError`, `info()` fixes for bucket listings, the repo root and `refresh=True`'s parent cache (H4 unchanged: we never pass `refresh`); no signature of `create_commit`, `delete_folder` or `create_repo` moved. The bump of 2026-12-03 takes it.

## Our pieces the upstream may come to do

None recorded.

## Outbound

None.
