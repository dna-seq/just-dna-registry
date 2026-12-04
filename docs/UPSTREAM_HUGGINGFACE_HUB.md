# Upstream ledger: huggingface-hub

`huggingface/huggingface_hub`, the storage backend modules are published to (CLAUDE.md, "HuggingFace / fsspec
access"; the `server` extra). Releases are tags `vX.Y.Z`; notes on the GitHub releases page. A busy upstream,
watched by its tags only: `[seat.liaison.watch.huggingface-hub]`, from a clone outside the repository at
`/data/sources/huggingface_hub` (its line in the liaison state file). Kept by the liaison seat
(`docs/seats/LIAISON.md`).

## Read mark

**`v2.5.0`** read (2026-11-26, its 75 commits from `v2.4.0` by subject, and the diffs of `hf_api.py` and `hf_file_system.py`, against the list below; 2.4.0 and earlier read 2026-11-05). Installed: `v2.5.0`
(`uv.lock`, the bump of 2026-12-03, branch `deps-2026-12-03`; 2.4.0 came in by the bump of 2026-11-05, `bb42dbd`). The floor in `pyproject.toml` is still `huggingface-hub>=0.34.0`, which admits 0.x, 1.x and 2.x
alike: the 2.0 major came in by a relock (registry 0.26.2), not a decision. Nothing the registry calls was
removed or retyped in 2.0 to 2.4, so no cap is wanted.

## Backlog

- `v2.6.0.rc0` (seen 2026-12-04, 45 commits from `v2.5.0`): a release candidate, read whole at the final. A first look
  by subject finds nothing on `create_commit`, `delete_folder`, `create_repo` or `HfFileSystem`. #5496 raises the
  `hf-xet` floor to 1.8.0 (we lock 1.8.0) and passes the telemetry opt-out to the Xet session our uploads use;
  #5403 refuses an unsafe commit hash or etag from the server, on the download path we do not call.

## What the registry uses

From the imports under `src/` (an AST walk, 2026-11-04). Small, on purpose: the backend is meant to stay
swappable.

- `HfApi`: `create_commit(repo_id, repo_type="dataset", operations, commit_message, revision)` and
  `delete_folder(path_in_repo, repo_id, repo_type, revision)` in `storage/hf.py`; `create_repo(...,
  repo_type="dataset", exist_ok=True)` as the write-access probe in `startup.py:174`.
- `CommitOperationAdd(path_in_repo, path_or_fileobj=bytes)`, imported from the package root (1.32.0 stopped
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
- Read, nothing for us: 2.0's removed APIs (none of them called here); 2.1 `HfFileSystem.get_file` through
  `hf_xet` (we use `cat_file`), Jobs, Inference, Sandboxes; 2.2 jobs and download changes; 2.3 bucket
  `live_follow`, parallel listing, `create_commit` keeping a re-added file (we only add); 2.4 bucket copies, a
  clearer "repository not found". 2.5: `EgressLimitError` on a 402 `EgressLimitReached` (#5434), a subclass of `HfHubHTTPError`, so `services/lanes.py:192` still catches it; empty User-Agent parts dropped (#5368, we set none); `HfFileSystem` bucket transactions, exclusive create raising `FileExistsError`, `info()` fixes for bucket listings, the repo root and `refresh=True`'s parent cache (H4 unchanged: we never pass `refresh`); no signature of `create_commit`, `delete_folder` or `create_repo` moved. The bump of 2026-12-03 takes it.

## Our pieces the upstream may come to do

None recorded.

## Outbound

None.
