# Upstream ledger: fastapi

`fastapi/fastapi`, the service itself (the `server` extra). Releases are tags `X.Y.Z` with no prefix; notes in
`docs/en/docs/release-notes.md`. A busy upstream, watched by its tags only: `[seat.correspondence.watch.fastapi]`, from a
clone outside the repository at `/data/sources/fastapi` (its line in the liaison state file). Kept by the correspondence
seat (`docs/seats/CORRESPONDENCE.md`).

## Read mark

**`0.170.4`** read (2026-12-30; #17068 alone, a PEP 695 `type X = ...` alias wrapped in `Annotated`; `src/` declares no such alias). **`0.170.3`** read (2026-12-29; with 0.170.2, two fixes to the return annotations of endpoints that stream by `yield`, #17058 and #17065; no route of ours does). **`0.170.1`** read (2026-12-28; 0.170.1 is #17054 alone, `Content-Length` on a `205`, which we never answer). **`0.170.0`**, #17052: an `APIRoute` whose methods hold `GET` and not `HEAD` now answers a `HEAD` by running the `GET` handler (the server drops the body; a `StreamingResponse` body is not read), where it answered `405`; `route.methods` and the OpenAPI schema are unchanged, so the SDK parity and route tests see nothing. **It is a behaviour change here, decided at the bump**: a `HEAD` now runs every dependency and side effect of our `GET` handlers, so on `get_file` and `download` (`api/routers/modules.py`, `increment_downloads` + `increment_version_downloads`) a link checker's `HEAD` counts as a download, and on the `GET /hint/*` and `GET /lanes/{lane}` routes it is charged to the `hint` bucket and spends the upstream budget a `GET` would. No route breaks; told the lead before the 2026-12-31 bump, which would take it (lock at 0.168.4). **`0.169.1`** read (2026-12-27, one fix, #17043: a `str` value reaching a `Param` (query, path, header, cookie) or `Form` field is validated with pydantic's `validate_strings`, where it went through `validate_python`; a list value, a body and a dependency are untouched. Strings mode parses what lax Python mode coerced from a string (`bool`, `int`, `float`, enums, dates), and also reads a string into an `int` `Literal`. Our 16 `Form(`/`Header(` sites and the `Query` parameters take `str`, `bool`, `int` and enums, so no answer of ours is expected to move; the lock is at 0.168.4, and the bump of 2026-12-31 and its suite are the check.) **`0.169.0`** read (2026-12-27, one feature commit, #17036: `FastAPI.mcp(path="/mcp")` builds a FastMCP server only when called, behind a new optional `fastapi[mcp]` extra; `fastapi/_mcp.py` is imported lazily inside that method. Nothing in our `src/` or `tests/` names `.mcp` or `fastmcp`, and no route, middleware or dependency path changes, so no effect here; the next bump's suite is the check.) **`0.168.5`** read (2026-12-25, `fastapi/routing.py` only, five speed-ups in how an included router matches: #17008 skips a route whose regex misses the path, #17009 reuses the route already selected, #17011 builds an included route's handler on first use, #17015 invalidates route caches faster, and prefix checks skip unrelated routers. No public name moves. We include every router under `api/routers/` and rewrite aliased namespaces before routing (`api/namespace_alias.py`), so a matching change would show as a wrong route, not a crash: the next bump's suite is the check, since `test_client_sdk.py` and the route tests reach every route in both modes. Left for the next bump). **`0.168.4`** read (2026-12-25, the diff of `fastapi/` from 0.168.1: 0.168.2 bundles more agent skills; 0.168.3 #16974 fixes `Depends(max_concurrency=...)` under postponed annotations, and we pass no `max_concurrency`; 0.168.4 #16990 leaves an included router's route caches out of `repr()` and equality, and nothing here compares or prints routes. Taken by the bump of 2026-12-23, `39102a2`). **`0.168.1`** read (2026-12-15, by the seat's upstream-read watcher and the diff: the bundled agent skill's documents and the version number, no code. Left for the next bump). **`0.168.0`** read (2026-12-12: one feature, #16904, `@contextmanager`/`@asynccontextmanager` functions accepted as dependencies; `solve_generator` now enters whatever context manager a dependency returns, and builds one from a generator as before. That path runs only for a generator or context-manager dependency, and `src/` has none: our one `yield` is the app's `lifespan` (`api/app.py:82`), which is not a dependency. The upstream-read watcher said *affects* from `Depends` alone; nothing changes here. Take at the Thursday bump). **`0.167.0`** read (2026-12-10, by the seat's upstream-read watcher: one feature, #16900, `Annotated` dependencies accepted in `dependencies=` lists, and a lifespan-dependency documentation page; we put no `Annotated` entry in a `dependencies=` list and replace nothing with lifespan dependencies. Take at the Thursday bump). **`0.166.0`** read (2026-12-09: one feature, #16891, lifespan dependencies; `FastAPI()` now wraps the router's `lifespan_context` in `_merge_lifespan_context` with the dependency list, empty here, so our `lifespan=` handler in `api/app.py` runs as before; `on_event` docstrings now point at lifespan dependencies, and we use none. Take at the Thursday bump; the suite's app startup covers the wrapper). **`0.165.2`** read (2026-12-05, by the seat's upstream-read watcher: an OpenTelemetry logging fix, coverage tooling and Pydantic `Json` documentation; none touches a use listed below or a local piece of ours. Take at the Thursday bump). **`0.165.1`** read (2026-12-03: one code fix, #16861, `format: binary` added back to the JSON schema of `File` fields and their array items, so Swagger UI renders a picker per file again; it touches only `app.openapi()` output, which our parity guards enumerate by route, not by schema, and `/docs` shows the `files=` parts of our upload routes correctly. #16851 (python-multipart 0.0.34) and #16850 (anyio 4.16.0) move upstream's own dev lock, not a runtime floor; we already lock both. The rest is a `ty` bump (an `get_openapi_path` return no longer optional, `noqa` for re-export asserts), dependency and translation churn. Take at the Thursday bump). **`0.165.0`** read (2026-11-18: one feature, #16784, `form_limits` (`max_fields`, `max_files`, `max_part_size`) on the app, routers and routes, passed to starlette's `request.form()`; unset is `{}`, so `request.form()` keeps starlette's own defaults (1000 fields, 1000 files, 1 MiB per non-file field) as before, and nothing here changes. Our `files=` and `archive=` parts are files, outside `max_part_size`. Take at the Thursday bump). **`0.164.0`** read (2026-11-18: one feature, #16781, an opt-in request body size limit, `max_body_size` on `FastAPI`, `APIRouter`, `include_router` and the route decorators, built on starlette's `RequestBodyLimitMiddleware`; the default is `None`, unlimited, so nothing here changes. Its starlette floor rises to `>=1.6.0`; we run 1.10.0. Not a replacement for our `max_upload_bytes`: its refusal is a plain `HTTPException` 413, where ours is the structured `413 upload_too_large` clients read (CLAUDE.md, REST conventions), so adopting it as an early streaming guard would need our own handler; an idea for the pm, not a finding. Take at the Thursday bump). **`0.163.2`** read (2026-11-18: one code change, #16779, a refactor of how a query/header/form *model* collects its extra keys (`_get_multidict_extras`, duplicates still a list, a lone value still a scalar) and a skip of form extraction when no plain form field is declared; behaviour unchanged by its own tests, and nothing here declares a parameter model; the rest translations. Take at the Thursday bump). **`0.163.1`** read (2026-11-15; 0.163.0 on 2026-11-14; 0.162.7 and 0.162.6 on 2026-11-13; 0.162.5 on 2026-11-11, 0.162.4 and 0.162.3 on 2026-11-10, the same day, 0.162.2 on 2026-11-07, 0.162.0 on 2026-11-05, the release notes from 0.142.0, against the list below). Installed: `0.168.4`
(`uv.lock`, the bump of 2026-12-23, `39102a2`; 0.168.0 from the bump of 2026-12-10, `26d01ee`; 0.165.0 from the bump of 2026-11-19, `2c8ef91`; 0.162.5 from the bump of 2026-11-12, `94ce3e0`; 0.162.0 from the bump of 2026-11-05, `bb42dbd`; floor `fastapi>=0.139.0` in `pyproject.toml`), with `starlette` 1.10.0 under it.

## Backlog

None: read through `0.168.1`.

## What the registry uses

From the imports under `src/` (an AST walk, 2026-11-04).

- `fastapi`: `FastAPI`, `APIRouter`, `Depends`, `Query`, `File`, `Form`, `Header`, `UploadFile`, `Request`,
  `Response`, `HTTPException`, `status`. The app (`api/app.py`, with a `lifespan`), `api/deps.py`, the routers
  under `api/routers/`, `ui/mount.py`.
- `fastapi.responses`: `FileResponse`, `JSONResponse`, `RedirectResponse`, `Response` (`api/routers/modules.py`,
  `ui/mount.py`).
- `starlette.concurrency.run_in_threadpool` (the caches, drafts, hints and publish routers): the offload of
  compile and enrichment work, which the concurrency gates around it depend on (CLAUDE.md, "Async").
- Behaviour, not symbols: `include_in_schema=False` on every console route and `app.openapi()` enumerated by
  `tests/test_client_sdk.py` and `tests/test_ui.py` (the SDK parity guard); FastAPI's `Depends`/`Query`/`File`
  defaults (ruff B008, exempted); `rate_limit(...)` dependencies resolving before the handler (CLAUDE.md, S23);
  multipart parsing through `python-multipart`; `fastapi.testclient.TestClient` in the tests, whose transport is
  `httpx2` since `huggingface-hub` 2.0 installs it (`tests/sdk_transport.py`).

## Verdicts

- **F1 — 0.147 to 0.162 rework how omitted and empty form values default, and the registry takes form fields on
  every upload route. *To measure at the first dependency bump, not a finding.*** The changes: an omitted boolean
  form field was made `False` (0.147) and its default handling restored (0.162); request-parameter defaults
  fixed (0.148); empty scalars in form *models* treated as missing (0.149); an unselected browser file input
  treated as missing (0.150); JSON `null` told apart from an omitted body value (0.151). Ours: individual
  `Form()` parameters, not form models, at `api/routers/publish.py:204-208` and `:277-286` (`allow_test_data:
  bool = False`, so an omitted one is `False` either way; `changelog: str = ""`; six `str | None = None`), and a
  body model whose `null` clears an override (`ShortDescriptionRequest`, `:772`), which pydantic parses the same
  either way. Reading finds no break. What reading cannot settle is whether an *empty* `title=` now arrives as
  `None` rather than `""`; the upload and publish tests answer that on the first `uv lock --upgrade`, which is
  the weekly bump's job.
  **Measured 2026-11-05** (`bb42dbd`): the full suite passes on 0.162.0 (612 passed), upload and publish tests
  included, and no warning from fastapi or starlette. Closed.
- Read, nothing for us: 0.163.1 (OpenAPI for a response model with a *nested* `computed_field`, its one fix; no model under `src/` declares a `computed_field`); 0.163.0 (`Depends(max_concurrency=N)`, a per-process limit on one dependency's concurrent calls, the N+1th call *waiting*; not a replacement for `EnrichmentGate`, whose `/check` lane fails fast with a `503`, whose publish lane defers to interactive demand at entry, and whose permit is released in the worker's own `finally` after `asyncio.wait_for` cancels the await, none of which a waiting semaphore says); 0.162.7 (an async yield dependency's cleanup is shielded from cancellation, the async twin of 0.162.5; our only `yield` under `api/` is the app's `lifespan`, no dependency yields); 0.162.6 (drops Python 3.10, its one change; we require `>=3.13` and run 3.14); 0.162.5 (`contextmanager_in_threadpool` enters a sync yield dependency before its `try` and
  shields `__exit__` from cancellation, so a cancelled request still runs the cleanup; we have no sync yield
  dependency, only the async `lifespan`; their `translations` dependency group moves to `pydantic-ai-slim`, not a runtime dependency);
  0.162.4 (a runtime floor `anyio>=4.1.0`; we lock anyio 4.16.0); 0.162.3 (Python 3.15 in the classifiers, type annotations in `_compat` widened to
  `object` with no runtime change, their own dev lock on Pydantic 2.14.3, docs and translations); 0.162.2 (docs, a release-notes note); 0.162.1 (docs, translations, upstream's own CI pins; its "pytest below 9.2 for
  pytest-xdist" is their test rig, and we run no xdist); 0.143 OpenTelemetry exporter opt-in (we set none up), 0.145 `openapi_prefix` and 0.146
  `root_path` on `FastAPI(...)` (neither used), 0.155 `**extra` on request parameters (none passed), 0.160 a
  parameter model's `extra` (no parameter models here); the features and fixes of 0.152 to 0.161.

## Our pieces the upstream may come to do

None recorded.

## Outbound

None.
