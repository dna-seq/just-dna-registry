# just-dna-registry — Roadmap

Priority-ordered plan for building the annotation module registry, MVP-first. The full
contract lives in [SPEC.md](SPEC.md); this doc is the *build order*. Section references (§) point
into the spec.

## Guiding decisions

| Area | Decision |
|---|---|
| Manifest contract | The **`just-dna-format`** workspace (repo `dna-seq/just-dna-format`) holds two packages: **`just-dna-format`** (pure Pydantic schema/contract — DSL spec + manifest + integrity + identity) and **`just-dna-compiler`** (the transform, + polars/duckdb). Single source of truth for `just-dna-pipelines` and this service; prevents drift, and keeps Dagster/LLM deps out of both. |
| Artifact storage | **HuggingFace Hub** datasets via `HfFileSystem` (never `snapshot_download`). |
| Publish trust model | **Server-side recompile** — publisher uploads the spec only; the server runs `compile_module()` and produces the trusted manifest/digests (§7). |
| Auth | **Static API keys**; one account owns one namespace. JWTs, orgs, and membership are deferred. |

## Starting state (why M0/M1 come first)

The SPEC §10 prerequisite work does **not** exist yet in `just-dna-pipelines` (v0.1.6, a local
workspace member, not on PyPI):

- No `ModuleManifest` contract; `compile_module()` writes 3 parquets but **no `manifest.json`, no
  SHA-256 hashing, no artifact digest**.
- `validate_spec` stats expose `categories` as a list but `genes` only as a count.
- `_SPEC_SUFFIXES` is function-local and excludes `.json`.

So the integrity contract has to be built (M0) and wired into compilation (M1) before the service
can trust or emit manifests.

## MVP — the finish line

An authenticated author uploads a **spec** → the server **validates + recompiles** it against a
pinned Ensembl reference → writes the module dir + `manifest.json` to an **HF dataset repo** →
**indexes** it. Anyone can then **browse / search / filter / inspect versions**, **download** the
artifact, and **verify its integrity**. Authors can **yank**. Everything outside that loop is
deferred.

---

## Milestones

**State (roadmap-check, the pm, 2026-12-25): history, closed.** The MVP shipped; the table below is as it stood in July. M4's HF
commit and M5's HF redirect are done (production on HuggingFace since 2026-12-25, D9); M6's rate limiting shipped in 0.4. M1 is
**canceled**: `just-dna-pipelines` is a sibling consumer, not this service's dependency (CLAUDE.md), so repointing it is that
repository's own call.

| # | Milestone | Scope | Status |
|---|---|---|---|
| **M0** | `just-dna-format` shared contract | Schema (DSL spec + manifest + integrity + identity) + reference compiler, as a 2-package uv workspace (§4–§6). **Blocks all publish/verify.** | ✅ **done** — 44 tests |
| **M1** | `just-dna-pipelines` integration | Repoint pipelines' `module_compiler` to `just-dna-compiler` (re-export shim), delete the duplicate, add `.json` on install (§10 A4). Cross-repo. | ⏳ **deferred** (cross-repo) |
| **M2** | Service skeleton | Config, DB projection schema, storage backend interface, FastAPI app, `/health`, admin CLI. | ✅ **done** |
| **M3** | Read / catalog API | Endpoints 1–4: list/search/facets, detail, versions, manifest (§8.1–§8.4). No auth. | ✅ **done** |
| **M4** | Publish pipeline | API-key auth, multipart spec upload → server-side recompile (`just-dna-compiler`) → store → index (§8.6–§8.7). | ✅ **done** (local backend; HF commit pending) |
| **M5** | Download + integrity | Download/files redirects + reference client verify-then-install (§5, §8.5). | ✅ **done** (local backend; HF redirect pending) |
| **M6** | Yank + finish | Yank/un-yank, `whoami`, basic rate limiting (§6, §7, §8.8). | 🚧 **yank + whoami done; rate limiting pending** |

**Dependency order:** M0 → M1 → M2 → M3 / M4 (M4 needs M0+M1+M2) → M5 → M6.

## 0.3 — community-first onboarding (shipped)

Goal: publishing from the just-dna-lite UI **without leaving the app**, community-foster over
security. Bootstrapping a publisher is now self-service, gated by a lightweight anti-spambot
proof-of-work rather than admin issuance.

- ✅ **Install-id (proof-of-work).** The lite app mints an install-id once at first run:
  `jdi1_<random>_<nonce>` whose SHA-256 has ≥ `install_id_difficulty` (default 20) leading zero
  bits (`installid.generate_install_id` / `validate_install_id`, shared in the base package).
  Open-source ⇒ not malpractice-resistant, but deters random/bulk AI-spambot ids; verify is O(1).
- ✅ **Self-registration.** `POST /api/v1/auth/register {install_id, account}` validates the PoW and
  mints an account + API key (one account per install-id; re-register re-issues a key). Gated by
  `allow_self_register` (default on).
- ✅ **Namespace claim, tied to install-id.** `GET /api/v1/namespaces/{ns}` (availability) +
  `POST /api/v1/namespaces {namespace}` (claim). Each account may hold up to
  `namespaces_per_account` (default **5**); over that → `403 namespace_limit_reached`, taken →
  `409 namespace_taken`.
- ✅ **Provenance without a spec change.** Downloaded vs custom is read from `manifest.json`
  (`compilation.compiled_by == "marketplace-server"` + `identity`); the client **stamps** the
  published manifest back into the local spec dir so "published-by-me" is self-marked. Batch
  `POST /api/v1/modules/lookup {digests:[...]}` classifies many local modules in one request
  (digests are already in each manifest — no client hashing, one indexed query). **The DSL
  `module_spec.yaml` is deliberately not changed** — provenance lives in the manifest (its layer).
- ✅ **Client + CLI:** `RegistryClient.register/namespace_available/claim_namespace/lookup_by_digests`;
  `registry-client register|namespace-available|claim-namespace`; `generate_install_id` exported.

DB: `accounts.install_id` (unique, nullable — admin keys exempt) added via an idempotent migration
so the live catalog upgrades in place. Still deferred: expiring JWTs / OAuth, org membership, and
true abuse-resistance (the PoW is a deterrent, not a wall).

## 0.4 — moderation, ops, HF storage, webui deliverable

Scope: everything outstanding **except** S3/MinIO (overkill for now) and Postgres (→ 0.5). A5
backfill dropped (existing annotators are processed elsewhere).

**Shipped**
- ✅ **Featured namespaces** — `featured` flag; float to the top of every listing; `?featured=true`
  restricts. Card carries `featured`. Admin CLI `feature`/`unfeature`.
- ✅ **Blacklisted namespaces** — hidden from default `GET /modules` + search; reachable via
  `?namespace=`, `?include_blacklisted=true`, or direct detail. Admin CLI `blacklist`/`unblacklist`.
- ✅ **Key revocation** — `registry revoke-key` / `revoke-account` (closes the leaked-key gap).
- ✅ **Rate limiting** (SPEC §7) — in-memory token buckets per caller × category on
  search/download/publish; `429 rate_limited`; configurable, on by default.
- ✅ **`HfStorage` backend** — HF dataset repo under `data/{ns}/{name}/{version}/…`; writes via a
  single commit, reads via `HfFileSystem`, `file_url` → HF `resolve` CDN URL so downloads `302`.
  Selected by `storage_backend=hf`; the startup token guard (0.2.1) gates it. *Live commit/read is
  integration-tested with a real token + public repo (offline unit tests cover paths/URLs).*
- ✅ **webui registry-page deliverable** — [WEBUI-STORE.md](WEBUI-STORE.md): the
  client + response shapes + provenance/onboarding wiring the webui builds its catalog page on.

- ✅ **Optional JWT sessions** — `POST /auth/tokens` exchanges a static API key for a short-lived
  JWT that's also accepted as a bearer. Off unless `jwt_secret` is set; static keys always work
  (backwards-compatible, 0.4 behaviour unchanged).

**Dropped (planning legacy).** The **prebuilt-parquet upload / "trust-but-verify"** mode is gone:
it only existed so the registry could avoid bundling the compiler — but we recompile server-side
now, so there's no prebuilt artifact to ingest. (If we ever need to *check reproducibility* of two
compiles, compare parquet **frame-shape + canonically-sorted content** rather than byte digests —
parquet isn't byte-deterministic across arrow versions. Not needed today.)

**Deferred within 0.4 (rationale)** — not blockers; each needs more than a quick pass:
- **Ed25519 signing** — would put a crypto dep in the *light* client (for verify) and needs
  server keypair ops; SPEC marks it "Future". Revisit deliberately.
- **Presigned PUT upload** — mainly matters once large-parquet HF uploads are the norm; multipart is
  fine now. Pairs with hardening `HfStorage`.
- **OAuth + org membership** — needs a provider/product decision; install-id self-register + optional
  JWT cover the community MVP.
- **Download analytics** — beyond the counter; low priority.

**→ 0.5:** Postgres migration; FTS5 / advanced search (grouped as the search-at-scale effort).
**Excluded:** S3/MinIO.

### Current state (2026-07-07) — v0.4.0, live

**Live** at <https://registry.just-dna.life>. Depends on the published PyPI packages
`just-dna-format>=0.1.0` + `just-dna-compiler>=0.1.0`. **39 tests green**; full integration run
passed against the live server. Packaged **client-first**: default install is the reference client
(`from just_dna_registry import RegistryClient`); the server is the `[server]` extra.

Shipped (beyond the core M2–M5 loop):

- ✅ **Publish** — multipart spec upload **and** zip/tar.gz **archive import** (spec archive or
  legacy parquet-only via `reverse_module`), server-side recompiled.
- ✅ **Download** — per-file verify-then-install **and** streamable **tar.gz** (`?format=tarball`);
  generalized `…/files/{path}` serves parquets, logs, and inputs.
- ✅ **Logs over the API** (`…/versions/{v}/logs` + file serving).
- ✅ **Digest lookup** (`GET /modules/lookup?digest=`).
- ✅ **Auth** (static keys) + ownership, **whoami**, **yank/un-yank**.
- ✅ **Ops-only hard removal** (`registry remove-module` / `remove-namespace`).
- ✅ **Debug logging** behind `REGISTRY_DEBUG` (request tracing + Eliot pipeline steps).
- ✅ **HF token startup guard** — `storage_backend=hf` validates a write-capable token or exits 1.
- ✅ **Reference client + CLI** (`registry-client`); docs: `API-REFERENCE.md`, `CLIENT.md`,
  `CHANGELOG.md`, `.env.template`.

What remains for a full MVP:

- **M1** (in `just-dna-lite/just-dna-pipelines`): repoint its `module_compiler` to
  `just-dna-compiler` (re-export shim + delete the duplicate) and add `.json` to `_SPEC_SUFFIXES`
  (§10 A4). Cross-repo, deferred pending the go-ahead to edit it.
- **`HfStorage`** backend (currently only `LocalStorage`) for real `302` CDN redirects + HF commit.
  (The startup token guard is already in place for when it lands.)
- **Rate limiting** (M6); cross-version provenance aggregation.
- **Ensembl at publish** is opt-in: `resolve_with_ensembl` defaults **off** (specs must carry
  positions); enable with a reference cache via `JUST_DNA_PIPELINES_CACHE_DIR` /
  `REGISTRY_ENSEMBL_CACHE`.

Run it: `uv run registry serve` · issue a key: `uv run registry issue-key <acct> -n <ns>`.

### M0 — `just-dna-format` shared contract package

Minimal package, Python ≥3.13, deps: `pydantic` + stdlib only.

- **Manifest models (§4):** `ModuleManifest` with `Identity`, `Display`, `Stats`, `Compilation`,
  `InputFile`, `Artifact`/`ArtifactFile`. Registry-only fields (namespace, version, owner,
  license, published_at, canonical_id) are `Optional`, filled on publish.
- **Integrity helpers (§5):** `sha256_file() -> "sha256:…"`; `artifact_digest(files)` (canonical
  Merkle root — JSON array of `{name,sha256,size}` sorted by name, `sort_keys`, no whitespace, then
  hash); `build_manifest(...)`; client `verify_manifest(dir, manifest)` (per-file hash → recompute
  digest → `compile_success` + `compiled_by == "marketplace-server"`).
- **Identity/versioning (§6):** name regex `^[a-z][a-z0-9_]*$`, `canonical_id`, SemVer
  parse/compare, `vN → N.0.0` legacy mapping.
- **Tests:** digest order-independent and stable; tamper-one-byte → verify fails; fixture round-trip.

### M1 — `just-dna-pipelines` integration (upstream, additive)

- **A2:** `compile_module()` writes `manifest.json` using the shared models — input hashes over raw
  spec bytes, artifact file hashes/sizes over written parquets, artifact digest.
- **A3:** expose `genes: list[str]` in `validate_spec` stats (filter `None`); normalize
  `variant_count` / `study_count` / `gene_count`. (`categories` is already a list.)
- **A4:** promote `_SPEC_SUFFIXES` to a module-level constant and add `.json` so `manifest.json`
  survives `register_custom_module`.

### M2 — registry service skeleton (this repo)

- **Deps** (`uv add`): `just-dna-format`, `just-dna-pipelines` (path/workspace), a DB layer (SQLite),
  `huggingface-hub`, `eliot`, `python-dotenv`. Drop `polars-bio` from direct deps unless the API
  reads parquet directly (stats come from the manifest).
- **Config** (Pydantic settings): HF dataset repo id + write token, pinned Ensembl reference, SQLite
  path, API-key store. Load `.env` before reading env.
- **DB schema (§9)** — a *projection* of `manifest.json`: `accounts`/`api_keys`, `namespaces`,
  `modules(namespace, name, …)`, `versions(module_id, version, digest, manifest_json,
  compile_success, yanked, created_at, downloads)`, and `version_genes` / `version_categories` facet
  tables.
- FastAPI app factory + `/health`, Eliot logging, Typer admin CLI stub.

Proposed layout: `src/just_dna_registry/{config,cli}.py`, `db/`, `storage/` (abstract
`StorageBackend` + `HfStorage`), `api/{app,deps}.py`, `api/routers/`, `services/`.

### M3 — read / catalog API (no auth)

Endpoints 1–4 (§8.1–§8.4): `GET /api/v1/modules` (search `?q`/`?category`/`?gene`/`?genome_build`/
`?owner`/`?license`/`?sort`, pagination `{items,total,page,per_page}`, `per_page` max 100),
`GET /modules/{ns}/{name}` (detail + readme + versions + `latest_manifest`), `.../versions`,
`.../versions/{v}/manifest`. Search = title/description match + facet joins. Explicit Pydantic
response models.

### M4 — publish pipeline (server-side recompile + API-key auth)

- **Auth:** static API-key bearer → account + owned namespaces; `{ns}` must be owned else
  `403 not_namespace_member`.
- **Init** `POST /modules/{ns}/{name}/versions`: declare version + files with client hashes;
  `409 version_exists`, `422 invalid_version`. **MVP upload = `multipart/form-data`** of the spec
  (SPEC-sanctioned MVP alternative to presigned PUT).
- **Finalize** `POST .../versions/{v}/finalize`: verify hashes → `validate_spec()` (`422` with
  `errors`/`warnings`) → `compile_module()` with the **pinned Ensembl reference** → `build_manifest()`
  (`compile_success`, `compiled_by="marketplace-server"`) → commit module dir (`data/{name}/v{N}/`
  incl. `manifest.json`) to the **HF dataset repo** → upsert DB + facet tables. Response `201` with
  the full manifest.
- **Ensembl provisioning:** download/cache the reference on first compile (fsspec, not
  `snapshot_download`). Compilation is CPU-heavy — run it off the event loop (executor/thread);
  a dedicated worker/subprocess is an optimization, not required for MVP.

### M5 — download + integrity

`GET .../versions/{v}/download` → `302` to the HF `resolve` URL for the module tarball;
`?format=files` → per-file `{name,url,sha256,size}`. `GET .../versions/{v}/files/{file}` → redirect
to the HF file URL. Increment the `downloads` counter. Ship a reference client verify-then-install
built on `just_dna_format.verify_manifest` (also the seed for the future webui `registry://`
source).

### M6 — yank + finish

`POST .../versions/{v}/yank` (+ un-yank): set `yanked=true`, drop from default listings and `latest`,
keep manifest/artifact fetchable. `GET /auth/whoami` (identity + namespaces). Basic per-key rate
limiting (publish/download/search buckets, §7) — a simple in-memory token bucket for MVP.

---

## Deferred — nice-to-haves (post-MVP)

**State (roadmap-check, the pm, 2026-12-25).** Done since: JWTs and orgs (0.4, 0.9), signing (0.5.0), featured and blacklisted
namespaces (0.4). Dropped: the prebuilt trust-but-verify mode, the A5 backfill, S3/MinIO, and webui/Dagster integration (just-dna-lite's).
**Parked** (owner: lead): presigned PUT upload, Postgres and FTS5, download analytics, OAuth, cross-version provenance aggregation;
each reopens when a consumer asks for it in `docs/CONSUMER_SUGGESTIONS.md` or on the chat, checked at the pm's daily pass.

- **Presigned PUT upload flow** (init → targets → finalize) for large parquet. MVP uses multipart.
- **Full auth:** `POST /auth/tokens` issuing expiring JWTs; **org namespaces + member management**.
- **Prebuilt "trust-but-verify" publish mode** (sandbox recompile + digest compare,
  `422 digest_mismatch`).
- **A5 backfill** of existing `just-dna-seq/annotators` into manifests + index (ops/CLI task).
- ~~**Ed25519 signing** of `artifact.digest` + published pubkey (§5 "Future").~~ **Shipped in 0.5.0** (`REGISTRY_SIGNING_KEY`).
- **Postgres** migration; **FTS5** / advanced search; download analytics.
- **S3/MinIO** storage backend behind the same `StorageBackend` interface.
- **webui / Dagster consumer integration** (§11 — `registry://` source branch, catalog page) —
  lives in `just-dna-lite`, not this repo.

### Namespace curation & moderation

- **Featured namespaces** — an admin-set `featured` flag (on `namespaces`, or a `namespace_flags`
  table) so the catalog can surface a curated front page / `?featured=true` filter / a "featured
  first" sort. Purely additive to the projection.
- **Blacklisted namespaces (hidden by default)** — a moderation flag that removes a namespace's
  modules from default `GET /modules` listings and search; they are returned **only when directly
  requested** (e.g. explicit `GET /modules/{ns}/{name}` or an opt-in `?include_blacklisted=true` /
  `?namespace=<ns>`). Distinct from yank (which is per-version); this hides an entire namespace
  without deleting it. For spam/abuse.
- **Server-side hard removal (ops-only, not the API, not yank)** — ✅ **done**: admin CLI
  `registry remove-module <ns> <name>` and `remove-namespace <ns>` purge DB rows (versions +
  `version_genes`/`version_categories` cascade, modules, namespace ownership) **and** the stored
  artifacts (`storage.remove`), so the namespace is fully reclaimable — a new key re-submits with
  old versions gone. Off the public API (ops/console only), `--yes` to skip the confirm.

---

## 0.7 — format 0.3 adoption + upgrade automation (shipped)

- **Adopted `just-dna-format` / `just-dna-compiler` 0.3.** Pins bumped to `>=0.3.0`. The new columns
  (`direction`, `stat_significance`, `effect_size`/`effect_measure`, `flags`, `effect_allele`,
  `trait_efo_id`, `clin_sig`) flow through publish/recompile automatically — they are additive and
  the server recompiles every spec, so a published module simply gains them on its next publish.
- **`revalidate` now surfaces 0.3 drift as `upgradable`.** Because the 0.3 columns are additive, a
  legacy module still *validates*; the audit distinguishes `ok` / **`upgradable`** (validates, but
  the additive axes can be back-populated from the legacy `state`/booleans) / `needs_upgrade` (fails
  the current validator) / `skipped`. `--set-flag` marks both `upgradable` and `needs_upgrade`.
- **New `registry upgrade` command + `services/upgrade.py`.** Consumes the format's own
  `VariantRow.upgraded()` derivation to migrate a version's `variants.csv` (back-populate
  `direction`/`stat_significance`/`clin_sig` + trim `state`) and re-publish as the next PATCH through
  the normal server-side compile path. Dry-run by default; `--apply` publishes. The predecessor is
  never mutated (immutability) and the transform is idempotent. This is the automation of
  `docs/UPGRADE.md` step 3 for the 0.3 additive-column contract.
- The diplotype/copy-number *shapes* (format items 7/7b) stay representation-only until a consumer
  (just-dna-lite) can call them; nothing registry-side is needed for them yet. **Closed (roadmap-check, the pm,
  2026-12-26)**: just-dna-lite's pipelines read diplotype tables (`annotation/hf_modules.py`, `module_config.py`) from
  the compiled modules this registry serves as published; nothing registry-side was ever owed.

### 0.7.1 — server/client version-mismatch guard

Bumping the format contract to 0.3 surfaced a real collision: a client on one `just-dna-format`
contract talking to a server on another produces a cryptic digest / catalog-shape error. 0.7.1 adds
an explicit guard:

- The server advertises its versions — `GET /api/v1/version` (`{api, registry, format, compiler}`)
  plus `X-Registry-Version` / `X-Format-Version` / `X-API-Version` response headers on **every**
  response — and the client sends its own versions as request headers.
- Before publish/import/download, the client calls `assert_compatible()`: it fetches the server's
  versions and raises `VersionMismatchError` (HTTP 409) with an actionable message when the API
  version or the `just-dna-format` contract can't interoperate. Contract rule: same MAJOR, and while
  `0.x` also the same MINOR (a 0.x minor moves the parquet schema / `artifact.digest` — exactly the
  0.2→0.3 case). A differing registry *app* version is **not** fatal (the API is path-versioned).
- A pre-0.7.1 server (no `/version`) can't be checked, so the guard warns and proceeds.
  `REGISTRY_SKIP_VERSION_CHECK=1` (or `RegistryClient(check_version=False)`) is the escape
  hatch; `registry-client version` prints both sides and the verdict. Logic in `version.py`.

## 0.10 — format 0.4 adoption

- **Adopted `just-dna-format` / `just-dna-compiler` 0.4.** Pins bumped to `>=0.4.0`. 0.4 is a
  contract minor (the parquet schema and therefore `artifact.digest` move), so the version-mismatch
  guard now requires client and server to both be on `0.4`. The new authored columns (`weight`,
  `effect_size`/`effect_measure`, `effect_allele`, `flags`, `requires_callable`, `acmg_sf`,
  `actionability`, `priority`, `negatives`) and the frozen compiler-managed `variant_key` flow
  through publish/recompile automatically — additive, server-recompiled. The 0.3 upgrade automation
  (`services/upgrade.py`, `VariantRow.upgraded()`) is unchanged and still correct: the 0.4 columns
  are additive with no legacy source, so `upgraded()` still touches only the 0.3 axes.
- **Structured per-version `authorship` (format RM14) flows through end to end.** A `module_spec.yaml`
  may carry an `authorship:` block (one `{who, role, kind}` entry per contributor — a human ladder or
  `ai`+scale). The compiler records it verbatim into the manifest (out of `artifact.digest`), the
  registry stores it in the projected `manifest_json`, and it surfaces on the detail endpoint's inline
  `latest_manifest` — so a consumer (review queue, human auditor) can route scrutiny by author-kind.
  No DB/API-model change was needed; it rides the whole-manifest projection.
- **Server strips registry-owned keys before validate/compile (`strip_registry_owned_keys`).** 0.4
  made the `module:` block `extra="forbid"`, which rejects `module.version` (and `namespace`/`owner`/
  `canonical_id`) — keys the registry fills itself and every pre-0.4 spec archive carried. The server
  now drops that registry-owned set from the authored block on every compile path (publish, import,
  upgrade) and before the `revalidate` drift check, so the pre-0.4 corpus keeps importing/upgrading
  cleanly and a legacy `module.version` alone is not mistaken for un-fixable contract drift. The strip
  is byte-preserving on a clean 0.4 spec and kept permanently (a robust, version-independent
  normalization — the registry is the identity authority). Format-side follow-ups for this friction
  are filed as consumer suggestions in `just-dna-format` `docs/CONSUMER_SUGGESTIONS.md`.
- **`registry upgrade` gained schema-recompile and column-trim, for a clean 0.4 catalog migration.**
  Plain `upgrade` still only fires on 0.3 back-population, so it left on-contract modules on their old
  parquet shape. `--force` (`--recompile`) now re-emits the latest in the current schema even with no
  drift (non-lossy — only `artifact.digest` moves). Because 0.4 made the row models `extra="forbid"`
  (older lax schemas only *warned* on unknown columns/keys), a pre-0.4 `variants.csv`/`studies.csv`
  *or* `module_spec.yaml` can carry a column/key a 0.4 compile rejects; `--trim` drops those so the
  spec compiles (LOSSY, so `--force`-gated), and a version with such offenders and no `--trim` is
  reported **blocked** rather than crashing the planner. `services/upgrade.py` now exposes
  `prepare_version_upgrade` + `offending_columns`/`trim_unknown_columns` (CSV) and
  `offending_yaml_keys`/`trim_unknown_yaml_keys` (module_spec.yaml); the old `plan_version_upgrade`
  is folded into it.

## 0.11 — compiler/format/enricher 0.5 adoption ✅

- **Enrich → compile strict on publish.** The enricher (the only tier permitted to fetch) writes
  `resolution.csv`; the compiler consumes it. Two steps, never one call — `compile_module`'s
  `ensembl_cache=` shim reaches into the network tier from inside the compile path, which the
  constitution forbids and which is deprecated for removal at 1.0.
- **Pre-flight REST surface.** `POST .../validate` (offline, cheap) and `POST .../check` (the network
  tier, expensive). Findings are `200`s; `would_publish` is the field CI branches on.
- **Enrichment cost control.** A per-caller `enrich` bucket, a process-wide concurrency gate, a
  variant cap, a wall-clock timeout, and one shared `LookupClients` — because the outbound pacing
  that keeps us inside gnomAD's budget lives on the client object, not in the process.
- **Canonical `content_signature`** + a client-reachable lookup endpoint, as the format asked for in
  `PROPOSAL_0_4_1.md`. One-time re-derivation via `registry rederive-signatures`.
- **Trust and licensing facets** projected onto cards and versions.
- **Operator tooling**: `warm-caches`, `rederive-signatures`, `revalidate --recompile-check`,
  `upgrade --limit`.
- **Fixed**: multipart path traversal, missing upload bounds, the JWT rate-bucket collision, the
  PGx-only rejection, and the sidecar-dropping upgrade.

## 0.11.2 — compiler/enricher 0.5.2 adoption ✅

- **`clin_sig_not_checked` on the dry run and the publish path.** Enricher 0.5.2 (S4) ends the
  ambiguity in `clin_sig_conflicts: []` — "compared everything, nothing disagreed" and "never
  compared" no longer render identically. Surfaced as a structured token on `/check` and as prose on
  `notes` / a failed publish's `warnings`. Never a publish gate: every reason is operator-side.
- **Free from upstream**: the quadratic ClinVar probe is gone (a 297-gene panel went from ~2h to
  seconds), and the tautological `clin_sig` cross-check on a provider-drafted panel is skipped with a
  reason instead of spending 90% of the resolve time on a guaranteed zero.

## 0.11.3 — compiler/enricher 0.5.3 adoption ✅

- **The trust facet stopped believing an empty quantifier.** `fully_resolved` is `all()` over
  `variants.csv`, so a table-only module got a vacuous `True` and the catalog served PGx modules that
  join to no VCF under the fully-baked facet. `trusted` is now `false` on a positional-joinability
  warning, `null` when nothing was ever resolved. Ships `_migrate_0_11_3_trust` to re-project stored
  rows — the manifests were always right, only our reading moved.
- **The enrichment cost guard counts enrichment subjects**, not `variants.csv` rows. A PGx module
  reported 0 to a guard that then let every row through.
- **Free from upstream**: `heteroplasmy.csv` joined the enricher's subject list.
- **Answered upstream, and waiting on 0.6**: the trust verdict keys off warning *prose* because the
  manifest records no structured check state. Filed as **S13**, confirmed, and tracked as **RM44** for
  format **0.6** — one additive integer (how many rows resolution was applied to), which makes
  `fully_resolved=True` beside zero subjects self-evidently vacuous with no consumer reading prose.
  Kept separate from S8's `checks_run`/`checks_skipped` (RM43/RM45) on upstream's argument that
  resolution is not a verification pass, so a row count does not belong in a map of which checks ran.
  **Half done in 0.13**: the compiler 0.5.4 floor let `db/facets.py` import `compiler.UNJOINABLE_PHRASE`
  instead of holding the literal, so the two spellings can no longer drift apart. The prose coupling
  itself remains until RM44, and so does the test that drives a real publish through the real compiler —
  an import cannot tell us the warning still fires and still reaches `manifest.compilation.warnings`.
  When RM44 lands, delete the facet and the test.

## 0.13 — compiler/enricher 0.5.4 adoption ✅

- **`unreachable_rsids`: a failed lookup is no longer reported as an absence.** Enricher 0.5.4 (S20)
  splits `resolve_rsid`'s old `([], None)` into "asked, no GRCh38 locus" and "could not ask", so the
  registry can too. On `/check` as a field and in `notes`; on the publish path it retargets the strict
  refusal's hint from three remedies that assume a faulty spec or cache to the only correct one, which is
  to try again. `would_publish` is unchanged — a strict publish against an unreachable Ensembl really
  does refuse.
- **`gene_loci` / `gene_loci_not_checked` on `?identifiers=true`.** Enricher 0.5.4 (S24) compares a row's
  `gene` against the chromosome its own variant sits on — a relationship that can be false while both
  halves are true, which is how a real symbol beside an invented rsID passed every check we had. Moves
  `clean`, never `would_publish`, on the same rule as the rest of that pass.
- **The trust facet imports the phrase it used to spell** (`compiler.UNJOINABLE_PHRASE`, S13 — see 0.11.3
  above for the half that is still owed).
- **Corrected, not added**: `PacingGate` is thread-safe upstream now (S15), and the fix names this
  server's shared-bundle-on-a-threadpool as the arrangement that provoked it. Three comments claimed
  `enrich_max_concurrency = 1` is what makes sharing the bundle *correct*; that was true through 0.5.3 and
  is now wrong. The default stays 1 — the IP-scoped budget it protects has not changed, and concurrent
  runs now interleave on one shared pace rather than going faster — but it is a latency choice.
- **Free from upstream**: a `.csv` one edit from a real table name now warns instead of being silently
  ignored, a binning table with no grounding evidence anywhere warns, and a hand-declared `literature`
  source row stops being reported as unused — which had been advising authors to delete the exact row the
  compile licence gate reads.

## needs_rebuild — a third axis, specified and built ✅

Two questions are answered today and a third is not, which is why 0.20.0's gene-index fix needed an
operator to know to pass `--force`:

| axis | question | answered by | verdict on the 0.6.1 → 0.6.6 case |
|---|---|---|---|
| input legality | is the stored spec still legal? | `revalidate` (re-runs `validate_spec`) | `ok` — correctly, nothing is wrong with the spec |
| contract | was this compiled under a contract-incompatible compiler? | `upgrade`'s `ContractGap` | `patch` — correctly, the parquet shape did not move |
| **output drift** | **would recompiling produce different output?** | **nothing** | — |

The third is the one RM121 raises. **Built in 0.21.0** (`services/rebuild.py`): for a manifest field
that is a pure function of authored rows, the current answer is recomputed from stored inputs with
`compiler.spec_tables` + `compiler.module_stats` — no enrichment, no parquet, no network — so a measured
difference acts under plain `--apply`. One field pair is probed today (`stats.genes`/`gene_count`); the
surfaces that need a real compile (`artifact.digest`, `compilation.warnings`) are named as `cannot_say`.
0.20.1's contribution stands underneath it: the `patch` bucket is counted rather than skipped in
silence. Still open upstream as **S62** — a `rebuild_hints(compiled_under, current)` keyed on the
interval, with an explicit `unknown_interval`, `content_signature` on its own axis, and the declaration
guarded by a diff of the reference examples rather than hand-kept.

**When it can be built, the contract is:** `needs_rebuild` is **tri-state** — `yes` / `no` /
`cannot_say` — never a bool, because the two histories behind a `False` are "checked and current" and
"nothing could check". It composes the three axes above rather than replacing any of them, and it keeps
the decision here: upstream supplies facts about what moved, this service decides whether a version
number is worth spending, because that cost is ours and differs per consumer.

**Two things not to do**, both already tried or already rejected once:

- **Never date a stored artifact by a landmark.** A version exception for `0.6.6` is the 0.18.0 defect
  with more entries. Compare versions, or check the data.
- **Ask whether the artifact can carry the evidence before building a predicate.** The 0.6.3 re-draft
  case could not (coordinate rows carry no `rsid`; the obvious predicate finds 0 of 31), so a detector
  would have reported clean on every affected module. The `stats.genes` case *can* — `revalidate`
  already rebuilds a spec dir from stored inputs — which is what makes a local predicate viable here and
  not there.

## 0.20 — format/compiler/enricher 0.6.6 adoption ✅

- **The partial-cut era ends, and not by choice.** 0.17–0.19 pinned the three tiers apart on purpose
  (`0.6.1 / 0.6.1 / 0.6.2→0.6.4`), each floor argued in `pyproject.toml`. From upstream 0.6.5 the
  compiler and enricher read format symbols that exist only there, and upstream's inter-package floors
  are `>=0.6.6` — so the question "is a partial cut available?" now answers itself. Ask it anyway next
  time; the method was right even though the answer changed.
- **The format floor is hard for a shape not seen here before: a new authored *column*.**
  `StudyRow.curator` (RM120) under `AuthoredModel`'s `extra="forbid"` — a spec carrying it is refused
  by a 0.6.1 install, not merely stripped. `ProvenanceItem.outranks` (RM117) is the opposite case on a
  permissive model. The `extra` setting is what decides which.
- **A defect of upstream's whose only victim was our gene index (RM121).** `manifest.stats.genes` was
  derived from `variants.csv` alone and `db/repository.py` fills the gene side table from it, so a
  `haplotypes.csv`/`diplotypes.csv`-led module published `genes: []` and `?gene=` could not return it.
  Nothing here changed to read it. **It reaches published versions only through `upgrade --force`** —
  a compiler patch is deliberately not a gap (0.18.0), so the sweep will not run itself, which is the
  detector working and is said out loud in the release for exactly that reason.
- **A tightening operators must know about (RM107).** A duplicate `(source, layer)` row in the
  licensing ledger is now a compile error in both `validate` and `compile`. A publish that worked can
  `422`, and a `--force` recompile of such a version fails on already-published bytes. Measured that
  the pre-flight and the gate agree (S6's rule), and swept the 27 sample specs: none carries one.
- **One new response field**, `enrichment.literature.titles_as_quotes` (RM118 / their S54): the PMIDs
  whose quote is the cited article's own title, which the grounding check cannot fail on. Reading it is
  what makes the enricher floor hard again after 0.6.4's deliberately soft one — the floor followed the
  adoption. It reaches `registry-client check`, because a field nothing prints reaches nobody.
- **Owed: nothing new.** `content_signature` does not move, so no `rederive-signatures` and no trust
  migration; the `db/facets.py` fallback recorded under 0.17 remains the only outstanding item.

## 0.17 — format/compiler 0.6.1 + enricher 0.6.2 adoption ✅

- **A contract cut, not an attribute chase.** Every `artifact.digest` moves and a 0.5 client is
  refused outright, exactly as 0.11 did for 0.4→0.5. `content_signature` moves nowhere (0/11 upstream),
  so no `rederive-signatures` and no dedup claim changes hands. Operator sequence in
  [UPGRADE.md](UPGRADE.md) § 0.17; the reassurances it makes are tested in `tests/test_format_06.py`
  rather than asserted.
- **RM44 landed and the prose fallback stayed** — see *Manifest & integrity* in `CLAUDE.md` for why
  the standing "delete the facet" instruction was superseded rather than followed. The counters
  (`resolution_subjects`, `positional_rows`/`_placed`, `expanded_keys`/`_rows`) are projected into
  columns and onto every `resolution` object, `null` throughout for a pre-0.6 compile.
- **`specfiles.py` is built on `just_dna_format.layout`** instead of mirroring it, which is what the
  0.16.2 incident argued for. The licensing rename inverted and is now derived rather than written.
- **Three new blocks on the detail** (`weighting`, `gwas_effects`, `verification`) and five new
  fact-table filters on `GET /modules`.
- **Free from upstream**: RM43's positional fill makes rsID-keyed PGx tables joinable, which flips
  the reference example's trust verdict and removes the last unjoinable module from the corpus.
- **The floor is 0.6.1, and the patch is load-bearing.** RM95 let a non-vocabulary spelling into
  `content_signature`, RM93 made `validate` stop predicting `compile` for two spec shapes, and RM97
  is upstream's half of the escaping-exception bug below. Reasons are written into the `pyproject.toml`
  pins, where the next floor bump will be read.
- **An upstream that does not answer stopped being a `500`.** Every `/check` pass caught its own error
  type while the pass let the *client's* through; each now reports `unreachable`, and the CLI prints
  it. Filed upstream as **S37** and answered the same day as RM101 in enricher 0.6.2: unavailability is
  a per-pass **subclass**, so the distinction is a type rather than a cause chain.
- **That fix reintroduced the bug once, which is the durable lesson.** A subclass lands in a parent
  `except` arm written above it, so our outage arms went dead and `/check` reported clean passes over a
  dead source — silently, with no status change for a test to notice. Arms reordered, client catches
  dropped, and an AST guard now fails on any shadowed `except`. Filed back as **S38**: upstream's
  upgrade table assumes one `except (PassError, ClientError)` tuple and has no row for two arms.
- **Owed, and newly the only thing owed here**: the fallback in `db/facets.py` and its differential
  baseline in `tests/test_format_06.py` retire together, when the last pre-0.6 version leaves a
  catalog. That is an event to watch for, not a release to schedule — a deployment that has run
  `registry upgrade` over its whole catalog is done, and one that has not, is not.

## 0.18.2 — enricher 0.6.4 adoption + ruff ✅

- **A floor that is deliberately not hard, and labelled as such.** Upstream 0.6.4 is one fix in the
  ClinVar drafter (S45): no public symbol moves, no pass this server runs behaves differently, and a
  deployment left on 0.6.3 is not broken. The pin moves because the lock had already resolved 0.6.4
  and the release's suite ran on `0.6.1 / 0.6.1 / 0.6.4`, so leaving it behind would permit an
  assembly nobody tested. Recorded as the first soft floor in `pyproject.toml`, because the long
  arguments attached to 0.6.2 and 0.6.3 stop working if every floor reads as mandatory.
- **A remediation this project relayed turned out to be incomplete, and correcting it is the release.**
  0.18.1 forwarded upstream's *those modules need a fresh upload from their publisher*. S45 measured
  it: drafting appends, so re-drafting an existing spec adds the corrected rows **beside** the ones
  they supersede (`MLH1`: 996 → 1,061 where a fresh draft is 1,030, with 31 rows a fresh draft does
  not contain). The publisher needs a fresh spec directory. Corrected in
  [UPGRADE.md](UPGRADE.md) and the changelog.
- **No detector to build, and the reason is recorded.** The superseded rows cannot be seen from inside
  a published module — coordinate rows carry no `rsid`, so the obvious predicate finds 0 of 31. A
  facet or `revalidate` rule would report clean on every affected module.
- **ruff adopted and applied**, config mirrored from `just-dna-format` rather than invented. 403
  findings → 0 across 54 files, suite unchanged at 417. The sweep found a shadowed
  `namespaces_for_account` live since 0.12.0 (removed; it never ran) and one rule that would have
  introduced a bug — `SIM118` against `sqlite3.Row`, whose `__contains__` scans values rather than
  keys.
- **Open, deliberately not in this release:** `whoami` reports owned namespaces only, not the union
  with membership. Not an authorization defect (`effective_role` reads membership directly); widening
  it changes what an existing response field contains, which is minor-sized here. Reasoning is beside
  `effective_role` in `api/deps.py`.

## 0.18.1 — enricher 0.6.3 adoption ✅

- **An argument we already passed stopped being inert, which is a dependency bump with no import to
  grep for.** Upstream S39 threads `load_dotenv_file` through the six cache resolvers, where it had
  reached none of them. `available_references` had passed `False` from the start on the reasoning that
  `config.py` loads the `.env` — true in a checkout, false in a container, because python-dotenv walks
  up from the *installed package* and the enricher walks up from the **CWD**. Flag dropped, so the
  report reads what the run reads; measured showing the pre-fix code reporting the host's stray
  platformdirs cache rather than the configured one, which is `configured_caches`'s forbidden ambient
  discovery arriving through the reporting door.
- **The rest of 0.6.3 is upstream's drafters (S41, S44) and does not reach this service**, which is
  itself the finding worth recording: "modules published before this need a re-draft" is authoring-side
  and has no `registry upgrade` answer. Said explicitly in the release and in
  [UPGRADE.md](UPGRADE.md) so nobody runs the sweep expecting it to fix a drafted module.
- **No sweep, no migration, no schema move.** Format and compiler stay at 0.6.1; a compiler patch is
  deliberately not a contract gap (0.18.0), and this is not even that.

## 0.25 — the caching proxy ✅

The registry becomes the box other people borrow snapshots from. Four surfaces, all shipped:
`GET /caches` (which lanes are here, and for an absent one why), `POST .../derived` (the enriched
tables a client with no Ensembl cache cannot make), `POST /drafts` (the drafters rented out) and
`/hint/*` (the authoring lookups, metered per upstream). The principle and the rules it turns on are
in [CLAUDE.md](../CLAUDE.md) under *The caching proxy*; the reasoning per surface is in the changelog.

**Still open, and deliberately:**

- **A console page for the hint proxy.** The cache dashboard got one; the hints did not, because the
  console is a publisher-and-operator surface and a variant lookup is an authoring one. If
  `just-module-creator` or the webui wants it, it is a page over routes that already exist and needs
  no API change.
- **A durable pace ledger.** `pacing.PaceLedger` is process-local, like `RateLimiter` and with the
  same consequences written down: two replicas is two budgets, a restart forgives a streak. That is
  honest for one instance and wrong for a horizontally scaled one, and the fix is a shared store —
  **not** a table in the catalog DB, which is a rebuildable projection of the manifests and would
  either wipe the ledger on reindex or have to preserve rows it cannot derive.
- **Production and the polygon share one IP** (`57.128.215.86`, confirmed by resolution and
  independently by `just-module-creator`). So they share gnomAD's single unbuyable allowance while
  each holds its own process-local gate *and* its own process-local ledger. This is already true of
  `/check` today; the hint proxy makes it easy to reach. Until that is untangled, the polygon should
  run with `REGISTRY_HINT_ALLOW_GNOMAD=false` — which is the default — and any argument in this repo
  that reasons about per-instance limits should be re-read knowing there is one budget, not two.
- **Upstream, filed as S91–S95** in the format tree: a read-only `lane_status()` in `caches.py`;
  `LookupClients`' three lazy-build semantics; the absolute snapshot paths in the lookup payload; a
  resolver-ladder rung pointing at a peer; and a spend counter on `PacingGate`. The first three are
  the ones that would remove work from here rather than add it.

---

## 0.28 — format 0.8 adoption, with the rename and the client fixes (sized by the pm; published 2026-11-06) ✅

Sized 2026-11-04 with the maintainer, from the liaison's adoption map (`docs/UPSTREAM_COMPILER.md`, "The
coming minor", rows M1–M7, and M8–M11 added the same day from the branch at `503730c`) and the open entries under *Next registry version*. The lead builds it; each
entry's detail stays where it is filed, and this section says only what the minor holds and why.

**One minor, and it waits for 0.8.** The maintainer chose to bundle: 0.28 ships when upstream cuts format
0.8 and carries everything below together. Rejected: shipping the non-0.8 items now as 0.28 and giving the
adoption its own minor later, as 0.17 and 0.24 had. What that costs, said once: the rename and the client
fixes wait for a date nobody has yet (on 2026-11-04 the `0.8` branch carried format 0.8.0 with compiler
and enricher still at 0.7.2/0.7.3, nothing installable). The compiler's lead, the same day: the cut follows
the round-1 audit fixes, audit round 2 and its fixes, a release-gate sweep and a docs pass, "roughly 5-8
hours from now"; it sets `>=0.8.0` floors, writes the 0.8.0 release record and finishes
`docs/INTEGRATION_0_8.md`, and is announced in `#just-dna-compiler`. The liaison re-maps then. The items that need no 0.8 may be **built** on the minor's branch ahead of the cut; only the release
waits. C1 and C2 are patches and are not held: they ship as 0.27.x as filed.

**0.8 is delayed, so the 0.8 items are pre-built too** (the maintainer, 2026-11-05: "wait on their 0.8
integration and pre-build on top of that to be ready for release"). Upstream's
`docs/INTEGRATION_0_8.md` on their `0.8` branch is being finished (a complete "What to change" through
RM379, an upgrade order, per-consumer checklists with the registry's block matched against M1–M11), and
the compiler's lead asked that nothing act on it before they announce the finished commit. From that
commit the lead builds the 0.8-dependent items (M1's code, M2, M4, M8–M11) on the 0.28 branch against
upstream's `0.8` branch, so 0.28 needs only its floors, lock and recompile once the cut is on PyPI. Three
limits: the branch is not merged and nothing ships until the floors are published (CLAUDE.md: "Pin what
is published"; no path or editable source in a tracked file); M3's recompile and the operator steps (the
Ensembl pull) wait for the cut; and the guide is re-read at the tag, since a branch can still move.
Rejected: waiting idle for the cut, which would put a whole minor's build after it.

**0.8.0 is cut** (2026-11-05, `edf2661c` on upstream's `0.8`; no behaviour change since the release candidate
`c90e6d98` the branch already builds on). Re-read against this scope by the liaison (ee22dc6): one row
corrected (M3, item 3), nothing added or dropped. **All three are on PyPI at 0.8.0 and `v0.8.0` is tagged**
(checked 2026-11-05), so nothing upstream holds 0.28 any longer: the branch swaps its git source for the
published floors, then M12's decision, M3's recompile and the operator steps, then the release. The git
source is out (c809c09; full suite on the published wheels 621 passed, 10 skipped).

**The bundle stands** (asked again 2026-11-06, the maintainer: "Keep full 0.28"). The lead proposed cutting
0.28 lean, as the 0.8 adoption alone (M12, the operator docs, release prep) with the rename and the rest
moved to 0.29, so both boxes reach 0.8 sooner and just-module-creator, which moves its floor only once both
serve it, is unblocked earlier. Rejected: the cut waits for the whole list below.

**Holds, hardest first.**

1. **The 0.8 lockstep cut** (M1): floors for all three tiers, `uv.lock`, the operator procedure in
   `docs/UPGRADE.md`, CLAUDE.md's floor reasons. Required. Written only once upstream's floors exist.
   **The Ensembl snapshot's move goes with it** (M8, upstream RM372): `config.py`'s `ensembl_reference`
   default names `just-dna-seq/ensembl_variations`, and 0.8 pulls `just-dna-seq/ensembl_variations_split`;
   a cache mixing the two releases resolves to nothing. The default moves, and the operator procedure gains
   a 14.5 GB pull on both boxes **before** the 0.8 deploy. Required. About an hour of work plus the pull,
   which is the step most likely to set the deploy's date.
   **And `warm-caches` must see a wrong-release Ensembl cache** (found 2026-11-05 building M8, **unattended,
   with 0.28**, owner: lead): under 0.8 a 0.7 cache still resolves as present, and warm-caches leaves a
   present lane alone, so its dry run shows `✓` over the old release and the re-pull has to be upstream's
   `cache pull --only ensembl` (docs/UPGRADE.md, 0.28). The cache's `pull-record.json` names the repo it came
   from (`datasets/just-dna-seq/ensembl_variations/data` on the dev box), so the detector is a comparison,
   the `LaneAge` shape: a recorded repo that is not the lane's current one reads as stale and is re-pulled,
   an unrecorded one is *cannot say*. Ask upstream first whether `prepare_lane` already answers it on 0.8
   (it did not read the record at 5b1b73b8). About an hour.
2. **Six new spec tables** (M2). Required: an unrecognized `meta.csv` is dropped by the rebuild and moves
   the signature. The liaison's C4 (derive the row-model roster from upstream) ships earlier, as a 0.27.x
   patch with C1 and C2, because the roster already misses four tables on 0.7 (the lead's call,
   2026-11-04); M2 then only adds the six names.
3. **The catalog-wide recompile** (M3): one PATCH per variants module under plain `--apply`, `--dry-run`
   first. Required. The 0.8.0 release record is written (the cut, `edf2661c`).
   **And it moves `content_signature` for some modules** (RM363, the liaison's ee22dc6, correcting the map's
   "moves for none"): a module whose `studies`, `haplotypes`, `pharm_variants` or `heteroplasmy` rows carry
   `chr`-prefixed contigs signs differently once recompiled. The successor is a PATCH of the same module, so
   no `409`, but the predecessor keeps its claim and `docs/UPGRADE.md` must say the identity can move. A
   catalog query sizes it before M3 (owner: lead). About half an hour with the operator text. Not a question
   for the person: no choice moves, only the procedure's wording and a count.
   **And it must survive the snapshot switch** (M12, upstream's guide § 1.30, the liaison's d351077): the
   sweep carries each stored 0.7 `resolution.csv` into a re-enrich against the new split snapshot (M8),
   and a module holding placements from both releases may refuse under strict
   (`rsid_placements_disagree`), so M3 can fail module by module. The lead decides before M3 between
   dropping the carried table (re-resolve from the snapshot, no egress, resolutions move as data) and
   re-deriving online (costly; offline leaves indel verdicts undecided); `upgrade --dry-run` shows the
   refusal either way. Required. About half a day, pre-buildable on the branch with the rest.
   ✅ **M12 done** (cfba29b, 68aed3d on `0.28`): a pre-0.8 table (no `source_release`) is re-derived; indel
   modules need `--online`; unread drift holds; the Ensembl pull record is checked first. Full suite 639 passed.
4. **The `/check` report shows 0.8's withheld placements and states** (M4), in the API model, the console
   types and both renderers. Required. **With it, a retired source says `retired`** (M10, RM361): never
   `unreachable`, in the ACMG list, both renderers and `unresolved_hint`, whose remedy is upgrading the
   enricher rather than re-running; this is "a pass that could not run reports why" with a new reason.
   Required. Two hours, built with M4. **M13** (a4a401e7: ClinGen's own retired error, a subclass of its
   outage error) is the same rule at one more arm; the lead expects M10's routing to cover it and pins it
   with a test at the rev move. **Pre-built on branch `0.28`** (2026-11-05, against upstream's 0.8 at
   a4a401e7): M4 (158e239), M10 (84d4a6c, M13's test bd7fe67), C10/M14 (9f4e114), C17 (276df93), C8's minor
   half (af18b2e, the PGS leg on a paced gate ffe263d), M9 (c1706e3), M2 (be1d6db), M8 (59ddcd9, RM384 tie-back
   7a275a4). **M11 checked: nothing to change** (no code or fixture here reads a header-only sidecar; the
   full suite passes at a4a401e7, 620).
   **And `validate` takes the compile's switches** (M9, RM367): the three `validate_spec` calls pass what the
   compile gets, so the dry run and the publish reach one verdict. Required by the parity rule. Under an
   hour. **Header-only sidecars are gone** (M11, RM370): checked when the recompile runs, likely nothing
   to change here.
   **Three more report fields from 0.7, not 0.8, built here because they touch the same model and
   renderers** (added by the pm 2026-11-04/05 from the lead's b7cc45b and 22b7f52; the person was away and
   may move them to a later minor): C8's minor half (`trait_tables_not_read`, `gene_tables_not_read`, `pgs`,
   `pgs_not_checked`, and the PGS leg on a paced client in `UPSTREAMS`; its patch half ships as 0.27.x
   first) and C10 (`allele_mismatches` beside `unresolved`, a fourth `unresolved_hint` case; on 0.8 it is
   **M14** and a defect, since RM382 moves such an rsID into `unresolved`, where the hint's three remedies
   are all wrong, so it is no longer movable out of 0.28) and C17
   (`PgxResult.recorded_use`, so a PGx leg stops reading `declared_use=unstated`). All additive. Rejected:
   a minor of their own after 0.28, which would add the same fields to the same four places a second
   time. About four to five hours together. C5's `GET /caches` cost joins them only if
   it turns out to be a new field.
5. **Publish recovery in the client** (*Decouple a large publish from its connection*, the client-side
   candidate): on a dropped connection, compare the server's stored `inputs[].sha256` with what was sent,
   with a stated deadline. Additive; the job route stays the later, real fix.
   **Built on `0.28` (43dac96, 2026-11-06).** `publish(recover_within=600)`: authored tables compared
   strictly, `module_spec.yaml` not required (the server rewrites its `module:` block on all 27 sample
   specs in `data/input/`); connect and write errors re-raise at once; `import_module` left out, since a
   parquet-only archive has no inputs to compare.
6. **The server reads the `.env` where it runs** (*`config.py` loads the `.env` above the installed
   package*): lands only with its `docs/UPGRADE.md` step checking each box's launch directory first.
   **Built on `0.28` (c84ec69, 2026-11-06), by a different route than that line asked.** The working
   directory's `.env` wins, and the package walk stays as a fallback when the working directory has none,
   logged at boot (`.env: fallback`). So no box can lose its configuration, and the check moves to after
   the deploy (UPGRADE.md step 2: read the boot line) instead of before it, which needed access to the boxes
   this seat does not have. Rejected: flipping to `usecwd=True` outright (silent defaults on a box that
   relied on the walk). The fallback retires when neither box logs it.
7. **Rename an account's handle**, as filed (self-service and site admin). **Built** (eb70aca, aae63cb);
   `merge-accounts` amends `owner` the same way (60a20bb), which also made a card's `owner` re-read from
   each module's latest manifest rather than set in bulk.
8. **Verification records name their witness** (M5): carry `independence`, and say beside each check
   whether its agreement counts as evidence. Fits the strategy's "not a judge of the science".
   **Built** (8467fde): the four RM292 fields carried, plus `agreement_is_evidence` read by member
   (`independent` true, `self_consistent` false, anything else null); an agreement column in the console.
9. **A ClinVar-tier facet** (M7, `stats.clin_sig_counts`): a new card filter. Needs its own short design
   before building: what an empty count means (upstream: *not counted*), and that a facet over a
   compile-time count must say over what it quantifies (CLAUDE.md, "A manifest flag scoped to one file").
   **Built** (fef4ba1), as designed: `?clin_sig=<tier>` matches modules whose latest
   version has `clin_sig_variant_counts[tier] > 0` (variant grain, over `variants.csv` only); every tier
   stored in a side table, zeros included, so a version with no rows there is *not counted* (compiled
   before 0.8) and never matches; an unknown tier is `422` naming upstream's `VALID_CLIN_SIG`, read live;
   the card carries the counts or `null`; clickable chips in the console or none. `/stats` does not take it.
10. **Name the format release a refused column arrived in**, client-side, as already shaped in its entry
    (one entry: the liaison's C3 duplicates it). Unblocked: both boxes serve format 0.7.1 since before
    2026-11-04. **Built** (2d1b6fd): `registry-client validate`/`check` list the columns under the
    advisory; it needs the compiler extra (upstream's `model_for`) and says so when absent.
11. **A real `GET /api/v1/stats`**, with `catalog_stats()` rewired and its signature kept. **Built**
    (e009ac1): equal to the old paging over five scopes (a test holds it); unlike paging it charges no
    module a search hit; the client pages only against a server with no route.
12. **The toolchain as the reason a digest moved** (M7): shown where a digest moved with the content
    unchanged. **Built** (6b74fab): `digest_moved_by_toolchain` on each version, against the previous
    version by semver, through upstream's three-valued `toolchains_differ`; a `toolchain` badge in the console.
13. **Strict findings live in `errors` only** (M6): checked by the liaison (20536fe), nothing here reads
    an escalated finding from `warnings`. Kept on the list so the release notes say it was looked at.

**0.28.0 cut, 2026-11-06** (the lead): every item above built on branch `0.28`; version + lock c5a7840; full suite
on the release head 687 passed, 10 skipped; main fast-forwarded to it and pushed. Dists in
`/data/sources/just-dna-registry.wt/0.28/dist/`. **Published** to PyPI by the person 2026-11-06 (desk #215); tagged
`v0.28.0` and pushed. Deploying follows `docs/UPGRADE.md`, 0.28 (Ensembl pull first) and is the person's.

**Filed while building the facet** (the lead, 2026-11-06; **done** c551799 on main, 0.28.1 material): `?gene=` and `?category=` match a
module with **any** non-yanked version carrying the value, while `search_modules`' docstring, the fact-table
paragraph in API-REFERENCE and the list route all say they match the current version. One of the two is wrong;
the current-version reading is what every newer facet does (`clin_sig`, the fact tables). Fix: scope both joins to
`m.latest_version`, as `clin_sig` does, with a test that a gene dropped from the latest version stops matching.

**polars 2 goes with 0.28; duckdb 2 waits** (the lead, 2026-11-05, on the liaison's measurement: the suite
passes on polars 2.1.0 and duckdb 2.0.0, branch `deps/majors-2026-11-05`, 612). Polars writes the parquet
bytes, so it moves `artifact.digest`; the 0.8 recompile (M3) moves every digest anyway and 0.8 records the
toolchain (RM342), so one cut moves them once and both boxes match. **unattended, with 0.28**: `uv lock
--upgrade-package polars` on branch `0.28`, full suite, before M3. duckdb 2 **waits until the compiler ships
RM344**: a 2.0-written `.duckdb` crashes a 1.x enricher sharing the cache, and the module-creator plugin on
the same box runs 1.5.5. Rejected: both now (breaks a cache neighbour), polars in a 0.27.x patch (a digest
move outside the recompile, then a second at 0.8).

**Not in 0.28**: dataset currency on the card (needs the operator refresh designed first), the `/check` job
queue and the online-tier paging (one subsystem, built once), Redis for the limiter and gate, the
`short_description` and `amend_display` items (wait on format), `httpx2`.

**Client surface**: moves (the rename, `catalog_stats` keeps its signature, publish recovery changes when
`publish()` raises). The release's `Client surface:` line names them.

---

## 0.28.2 — run folders are pruned, backups gzipped, a terse sweep, parallel re-publish (built 2026-11-07, the lead; published 2026-11-07) ✅

**done** on main (3ede128, 4c4579a, 4eb863f, c565556..eb2a384). The person, 2026-11-07, besides the prune: terse stdout with counts by type and detail in run.log; compressed backups; "shorten individual timeouts, pace retries, process modules in parallel". Measured: shorter timeouts make it slower (a cold Ensembl GET takes 1–18 s and an abandoned one does not warm the cache), so the timeout setting ships unset; `--jobs` overlaps online waits and does not speed the offline duckdb scan. The per-rsID GET loop, silent retries and the unbatched live link are upstream's: S133. The original plan follows.

**Built** (unreleased, 2026-11-07), with one addition to item 1: the newest N `replay-upgrade` scratch trees
are kept whole on the same count, because a replay changes nothing, is never revertible, and its `replay/`
would otherwise go at the very next command. Shipped beside it: gzipped backups and a terse `upgrade`
terminal (CHANGELOG `[Unreleased]`).

**unattended** (the person, 2026-11-07: "plan adding prune command to keep last two backups"; urgent if the
polygon's disk fills first). 0.28.1 keeps, per run that changed something, a full catalog copy (`db.sqlite`), the
prior bytes of every stored file it overwrote or removed (`storage/`, downloaded from HF when storage is HF), and
for `replay-upgrade` the rebuilt modules (`replay/`). Nothing removes them, and the polygon has little spare disk.

1. **`registry prune-runs [--keep 2] [--apply]`**: keeps the newest two *revertible* runs whole; for every older
   run it deletes `db.sqlite`, `journal.jsonl`, `storage/` and `replay/`, and keeps `run.log` and `run.json`
   (a few KB, and the log is what 0.28.1 exists to keep). `run.json` gets `pruned: <stamp>`, and `revert-run` on a
   pruned run refuses naming the prune rather than failing on a missing file. Dry run by default, prints the
   bytes it would free. Revert already goes newest first, so pruning only the oldest never strands a run that
   could still be reverted.
2. **The same prune runs at the end of every run**, `REGISTRY_RUN_KEEP` (default 2; `0` turns it off), so a box
   nobody watches stays bounded. The command is for the operator who wants room now.
3. **`prune-runs` is not itself a run** (`NOT_A_RUN`, beside `serve`): it touches neither catalog nor storage,
   and a run of it would copy the catalog in order to delete catalog copies.
4. **Report the transient cost**: every command copies the catalog before acting and drops the copy if nothing
   changed, so a command briefly needs the DB's size free. `list-runs` shows each run's size and the total.
5. **No upload of backups to HF** (the person, 2026-11-07: "overkill"). Snapshots stay local to the box.

Tests: a row in `test_maintenance_commands.py`; keep-2 over five runs leaves three with logs only and the newest
two revertible to the byte; a revert of a pruned run refuses; auto-prune at `REGISTRY_RUN_KEEP=0` keeps all.
About 45 minutes with tests; selected tests in the background, full suite at the cut.

## 0.28.3 — `drop-caches`, upgrade logs over REST, enricher 0.8.1 (cut 2026-11-07, the lead; published 2026-11-07) ✅

**done** on main, unreleased. The person, 2026-11-07: "build an option to remove cache selectively if we don't
have one yet. I'm going to remove alphagenome from server, due to lack of space". There was none: provisioning
never deletes, and upstream's `cache prune` cleans a published repo, not a local snapshot. `registry
drop-caches` lists the lanes by size, removes a named lane at the path the server resolves, `--leftovers` takes
the `.pre-<version>` builds, `--force` for a lane read here or one with no pull route, and a directory holding
anything else is refused outright. A run with its log kept; not revertible (the restore is `warm-caches`).

**Upgrade logs over REST, done on main, unreleased.** The person, 2026-11-07: "Build a feature for us here to
get upgrade logs via rest. I would want format to have these as valuable diagnostic for enricher." Access:
site admin on both instances (the person's choice over "open on the polygon"). `GET /admin/runs`,
`/admin/runs/{id}` (record + structured sweep, now kept as `sweep.json`), `/admin/runs/{id}/log`; paths
scrubbed; only `upgrade`, `replay-upgrade`, `revalidate`, `warm-caches`. Upstream told in their inbox once
committed; a site-admin key for their seat is the person's to issue. **Parked (roadmap-check, the pm, 2026-12-26)**
until upstream asks to read our runs over REST, read in correspondence's upstream threads by the pm's daily pass; that ask
becomes a desk question to the person.

**Enricher 0.8.1, hard floor, done** (5464fbd). The person, 2026-11-07, "in ppypi", after the plan said 0.8.1 folds into
0.28.3. RM400 (no `lost_allele` from patch/alt contigs), RM398 (dbSNP witness: `upgrade --online` turns the merge
check on for its online modules), RM401, RM403 (retry lines counted as `network`). Next on the polygon: deploy,
`replay-upgrade --online` to re-measure (upstream reads it by run id), then the 12 held modules.

## 0.29 — a namespace renames, and the old name stays an alias (planned 2026-11-10, the lead; published 2026-11-11) ✅

**Decided by the person 2026-11-10** in the lead's session, reversing S28's decline (triage, 185a8c7): "Redesign
the rename. It shound rename the namespace as follows: rename old to new, leave old one as alias pointer.
Build missing parts", then "1a 2a 3a" on three questions: (1a) a namespace's owner renames it, a site admin
renames any, and an account rename also renames the namespace spelled like the old handle when the account
owns it; (2a) reads **and** publishes addressed to the old name land on the new one, and nobody else may ever
claim the old name; (3a) each version's files are copied to the new storage path and every stored manifest's
`identity.namespace` and `canonical_id` amended, the old copies kept, so nothing is deleted. The person's 1a
said "site-admin `rename-namespace`"; the namespace owner may too, because S28's reporter is an owner and
not an admin (the more complete scope, the lead's call; self-service is capped as the handle rename is).
Sizing: **minor** (a route, a client method, a parity row, a behaviour reversed). Branch `0.29`.

**Facts that make it possible.** The namespace is registry-stamped (`_finalize` sets `identity.namespace`,
`identity.canonical_id`); it is in no compiled parquet, not in `artifact.digest`, not in `content_signature`
(format's `integrity.content_signature` excludes the identity half of the spec), and the signature covers the
digest only. So a stored manifest can be amended in place, as `amend_owner` already does. Three tables carry
the name (`namespaces.name`, `modules.namespace`, `namespace_members.namespace`); everything else keys on
`module_id`, so stars, reviews, downloads, gene/category facets and the `content_hash` claims follow the row.
Storage keys are `{ns}/{name}/{version}` (`storage.base.version_key`). Every API path that names a namespace
is under `/api/v1/modules/{ns}/…` or `/api/v1/namespaces/{ns}…` (both modes), and no client checks the
manifest's namespace against the path it asked for.

**Plan.**
1. **Schema**: `namespace_aliases(name PRIMARY KEY, target, retired_at)`; `target` is the current name, and a
   later rename re-points every alias of the old target, so a lookup is one hop. Created on boot (no
   migration step for an operator). Freeing a namespace leaves its old names reserved with an empty
   target (`_FREED`): they resolve to nothing, so an old link 404s rather than reaching whoever claims
   the freed name next (review item 3).
2. **One resolver, one place for the API**: a small ASGI middleware rewrites the first path segment after
   `/api/v1/modules/` and `/api/v1/namespaces/` when it is an alias, and the response carries
   `X-Namespace-Current: <new>`. The exact paths `/modules/lookup` and `/modules/groups` are skipped (a
   namespace *can* be named so, and `/modules/groups/x` resolves). A `DELETE` is never rewritten, and the
   ops removals refuse an old name: a deletion acts on the name typed. `?namespace=` and the ops commands'
   filters resolve through `repo.resolve_namespace`. (The batch lookup carries no namespace.)
3. **Every door that mints a namespace refuses an alias**: the claim route, org namespace create,
   `issue-key -n`, `import-keys` (both directions: an imported namespace that is an alias here, and an
   imported alias that is a live namespace here). Registration claims none. Checked inside the write
   statement, as `_NOT_AN_ALIAS` does for handles. The refusal names the current name.
4. **`services/namespaces.rename_namespace(old, new, apply, by_admin, allow_test_data)`**: refuses an unknown
   or alias `old` (an alias resolves, so renaming an alias renames its target), an invalid or taken `new`
   (a namespace, an alias held by another lineage, a name with modules or stored files and no grant,
   or `test_data_refusal`), and self-service past
   `max_handle_aliases` aliases in that lineage. Renaming back to one of its own aliases reclaims it. The dry
   run reports every version, its old and new key, and file count. Apply: backup; **storage first**, copying
   each version's files to the new key with the manifest amended (`identity.namespace`, `canonical_id`);
   then **one transaction**: the three tables, every `versions.manifest_json`, the alias row, re-pointed
   aliases. A storage failure changes no row, and a re-run converges (copies overwrite). Old copies stay.
   The copy is `StorageBackend.copy_module` (one commit per version on HF, LFS parquets copied
   server-side). **A publish racing the rename**: `_finalize` re-resolves the namespace under
   `_COMMIT_LOCK`, which the rename's transaction also takes; a publish from another process meets the
   alias guard on `upsert_module`'s insert (review item 1).
5. **The account rename calls it** for the namespace spelled like the old handle, when the account owns it;
   a refusal there (the name taken) is reported in the account rename's report, never a failure of it.
   `namespaces_kept` becomes `namespaces_renamed` / `namespaces_kept` with reasons.
6. **Surfaces**: `POST /namespaces/{ns}/rename` (owner role; site admin is owner everywhere), body
   `{name, dry_run, allow_test_data}`, response `NamespaceRename`; `RegistryClient.rename_namespace`; parity
   row; `registry rename-namespace OLD NEW [--apply]` (a maintenance run, storage through `_storage()`) and
   `registry-client rename-namespace`; `GET /namespaces/{ns}` gains `aliases`; console types; export and
   import carry `namespace_aliases`.
7. **Docs**: CLAUDE.md's "a namespace is never renamed" becomes the rule and its four keepers; API-REFERENCE,
   CLIENT.md (reversing 185a8c7's sentences), CHANGELOG 0.29.0 with `**Client surface:**` (a new method),
   UPGRADE (nothing to run). S28's follow-up is triage's once cut.

**Known limits, said so they are not assumed**: no command rebuilds the catalog from storage today; if one
is built, the old copies (still naming the old namespace) must be skipped through `namespace_aliases`.
The console's `ApiError` does not read `X-Namespace-Current` yet: the bundle needs Node to rebuild. An
HTTP rename runs inside the request; a namespace of many versions on HF is slow there, and the CLI is the
route for a large one. Leaving a `test-` name on production warns and needs no flag; entering one needs
`allow_test_data`, and an account renamed into `test-` takes its handle-spelled namespace along, where
a routine purge removes it. A DB-snapshot restore is a complete revert except after a rename back to an
old name, which rewrote that name's kept manifests.

**Review** (2026-11-10, an Opus "what did I miss" pass over the plan and the draft): eleven items, all
addressed in the build; the plan above is corrected to match.

## 0.30 — the caching proxy, by lane and by pass (requirements by the pm, 2026-11-11; published 2026-11-11) ✅

**Asked by the person 2026-11-11**, in the lead's session, forwarded to the pm: "we have a goddamn CACHING
PROXY feature, not a transit. Make sure to have some proper requerements and tests on coverage". Also from
them, through the lead: every lane the box holds, or can read from its published repo, should answer keyed
lookups through the registry, because a cached entry is published data with no key and no third-party
budget; `alphagenome_avi`, dropped from the server for size, was expected to be proxied anyway; and the live
AlphaGenome Atlas goes behind an operator override ("Add override"). Sizing it as **0.30, a minor**, is the
pm's call (new routes, client methods and parity rows). It goes ahead of the row catalog, which moves behind
it. The lead builds it; route shapes are the lead's. These are the requirements and the acceptance tests.
The lead's draft (handed to the pm 2026-11-11) was read, and these requirements agree with it except where
they say otherwise.

**What is there (measured 2026-11-11, registry 0.29.0, enricher 0.8.4 as locked).** 0.25 built the proxy
per surface, not per lane, and the gap is the result:

- **Lanes**: upstream's `caches.CACHE_LANES` has 17. Three answer a keyed lookup here (`ensembl`, `clinvar`,
  `pubmind`, through `/hint/*`). `lane_readers` tags more as read (by `/check`, `/drafts`, a build or a
  publish), but none of those answers a lookup by key. Four have no reader at all: `opentargets`,
  `alphagenome_avi`, `drug_labels`, `mane`.
- **Passes**: upstream's `producers.DERIVED_PRODUCERS` has 16 producers (a table and the command that fills
  it). `POST .../derived` runs `enrich()` and so reaches three of them (`resolution.csv`,
  `clin_sig_concordance.csv`, `clin_sig_authority_calls.csv`). The other 13 run only on an author's machine:
  `frequencies`, `gene-metrics`, `dosage`, `gene-validity`, `assertions`, `gwas`, `opentargets enrich`
  (×4 tables), `literature`, `alphagenome expression`, `ld-pairs`. `/check` runs `dosage` and a literature
  check as checks, which report findings and hand back no table.
- **No guard** compares either roster with what the routes serve, so the next lane or pass upstream adds is
  unproxied in silence. That is how 0.25 drifted.

**"Proxied" means one thing below**: a caller with no snapshot gets, through a registry route, the same
rows for the same key that the snapshot or pass would give them on their own machine. A lane opened only by a
check, a drafter or a build is *read* here but not *proxied*. The guards count only proxied.

**Requirements.**

1. **Every lane answers keyed lookups, or is exempt with a reason.** A lane is served from the local
   snapshot when the box holds it. Otherwise it is read remotely from the lane's `publish_repo` (fsspec,
   predicate pushdown, only the rows for the key), and never downloaded whole on a request path. The
   CLAUDE.md rule "a request path never downloads" stands. A bounded keyed read is not a download, and the
   bound must be stated in code (rows, bytes, time).
2. **Serving a lane means handing out its whole snapshot; a keyed lookup is a derivative, and every lane
   may answer one** (the person, 2026-11-11: "don't serve forbidden, serve what allows redistribution", then
   "Serving = proxying to full snapsot. Any subslice = derivative work"). So:
   - **Keyed lookups**: every lane the box holds answers them, whatever its terms, including `pharmvar`,
     `pubmind`, `mane` and `acmg`. What `/hint/*`, `/drafts` and `POST .../derived` do today stands.
   - **The whole snapshot** is never handed out by any route for a lane whose `unpublished` reason is a
     refusal under its terms or unestablished (read from `CACHE_LANES`, never a list of ours). No route
     relays such a lane whole. The proxy offers no other way to the same bytes either: no unkeyed or
     enumerating query over it, and a per-request bound on keys and rows, so paging through keys cannot
     rebuild the snapshot.
   - **Remote reads** need a `publish_repo`, so a lane with none is answered only when the box holds it. A
     lane neither held nor published is exempt, and the reason ("not held here, no published repo") is
     checkable through `GET /caches`.
   - **Publishing is not serving.** A module an author publishes here carries what its author put in it.
     The registry does not vet modules for terms, and the licence is the author's liability (the person,
     2026-11-11: "We do not vet modules for abuse/violating terms, authors liability").
3. **Every producer runs through the registry, or is exempt with a reason.** The roster is
   `DERIVED_PRODUCERS`, keyed on `(table, command)`, because `gene_metrics.csv` and `gwas_effects.csv` each
   have two producers and a guard keyed on tables passes with half a table served. A pass reads the
   snapshot first. A live leg is metered per upstream by `PaceLedger`, each with its own budget, as `/hint/*`
   already is. Every rule of *Enrichment on the server* and *The caching proxy* in CLAUDE.md applies: the
   shared `LookupClients`, a gate permit, `download=False`, a pass that could not run says why
   (`unchecked` is never `clean`), no filesystem path in a body, and both wire forms for a spec upload.
4. **Live sources, defaults open to the person's veto.**
   - AlphaGenome Atlas (`alphagenome expression`, and the knot cases of the variant-impact check) runs
     only under `REGISTRY_PROXY_ALPHAGENOME=true`. This one is the person's word. It defaults to off and is
     bounded per request (interval, rows, time) so one call cannot hold a worker for the ~50 minutes
     upstream measured per gene.
   - gnomAD (`frequencies`) stays behind the existing `REGISTRY_HINT_ALLOW_GNOMAD`, default off. The
     allowance cannot be bought, and production and the polygon share one IP (see 0.25).
   - The keyless live sources (GWAS Catalog, ClinGen, GenCC, Ensembl LD, E-utilities, Europe PMC, Crossref)
     are on and metered.
   These defaults are the pm's, not the person's.
5. **`GET /caches` says per lane how it is proxied** (local, remote, exempt with the reason), and
   `lane_readers` takes the same answer. `warm-caches` stops tagging a proxied lane "nothing here", including
   a lane it does not hold but can read remotely.
6. **Client and console parity, as for any route**: a `RegistryClient` method and a parity row for each
   route, `registry-client` commands, a rate-limit category registered in the same commit, and the
   `**Client surface:**` line.

**Coverage tests (the acceptance gate).**

- **Lane guard**: `proxied ∪ exempt == {lane.name for lane in CACHE_LANES}` and `proxied ∩ exempt == ∅`,
  with a floor on the upstream count (well under today's 17). It fails when upstream adds a lane, and it
  fails when an exemption names a lane upstream no longer has. `proxied` is read off the app's routes and
  never kept by hand, as the rate-limit guard reads `rate_category`.
- **Producer guard**: the same shape over the `(table, command)` pairs of `DERIVED_PRODUCERS`, with a
  floor. It is cross-checked against the compiler's `_FACT_TABLES` minus `WRITTEN_BY_EVERY_PASS`, so a fact
  table with no producer fails too. `_FACT_TABLES` is private, so it is the cross-check and never the
  roster.
- **Each exemption's reason is checkable**: it is upstream's own `unpublished` text, or a setting's name,
  or a condition with its query written beside it (CLAUDE.md's ladder). A reason that is prose with nothing
  to check fails review.
- **Each proxied lane and pass has one test that returns what upstream really builds** (stub the network,
  never the report), and a snapshot-served answer is asserted to make zero egress with the socket
  tripwire armed, as `/hint/variants` already is.
- **Remote read**: one test reads a keyed row from a published lane with no local snapshot, and asserts
  the bound and that nothing lands on disk beyond the rows.

**Upstream, through the liaison.** A keyed reader that accepts a remote path, for any lane whose reader
opens a local path only. The variant-impact check (`alphagenome_check`) reads `alphagenome_avi` locally,
so remote reads of it may need upstream first. If so, the lane is exempt until upstream ships the reader,
with that as its checkable reason. Which lanes need it is the lead's first measurement. **Measured
(2026-11-11): none.** Every lane resolver and `read_release` answers `None` for a URL, although upstream's
keyed SQL prunes fine over `hf://` (ClinVar, 3.1 s and 2.4 MB, measured by the lead). Filed as S145 and
S146 and answered as RM430 (asks 1 to 3, which unblock the rest), RM431 (asks 4 to 7) and RM432 (two
readers that answered an unreadable snapshot as empty now raise; landed). Until RM430 ships, a lane the
box does not hold is exempt with "RM430 not released" as its reason, and the check is the installed
enricher's version against the release that carries it.

**Questions for the person** (in chat 2026-11-11), all answered and recorded in requirement 2: a keyed
lookup is a derivative and every held lane answers one; no route hands out a whole snapshot of a lane whose
terms refuse it; publishing is the author's liability. `alphagenome_avi`: the snapshot read, plus the live
Atlas only under the override (the person: "alphag - default").

## 0.30.1 — on upstream 0.8.5, and the sweep says which modules need re-deriving (requirements by the pm, 2026-11-12; published 2026-11-13) ✅

**Asked by the person 2026-11-12**, in the pm's session: adopt 0.8.5 now ("yes"), "and build some
discriminator to detrermine which items need rederivation". The lead builds it. Sizing: **patch**: a floor
inside the 0.8 minor plus a detector in an ops command, with no route or client method moved, so the
client surface is unchanged.

**Why now and not at Thursday's bump.** The liaison's word on 0.8.5 (c036c70; RM432, RM434, RM436, RM438;
a measured-zero release record): five modules still hold pre-0.8 tables (cancer, cardio, pathogenic
2.0.0, blood_groups, pharmgkb), to be re-derived on 0.8.5 and not before. And 0.8.5's record does not
declare RM438's `resolution.csv` correction (an rsID back-filled at a position two rsIDs share now follows
the row's genotype), so `registry upgrade` would not act on it by itself.

**The discriminator.** A per-module verdict in `registry upgrade --dry-run`, over the latest non-yanked
version, each module with every reason that applies, read from its stored tables. CLAUDE.md's rule
holds: compare versions, never test for a landmark. Four arms:

1. **`no_source_release`**: rows naming no `source_release`, written before 0.8. This is today's
   `resolution_needs_rederive` and stays as it is.
2. **`older_snapshot_release`**: rows naming an Ensembl release other than the installed snapshot's,
   read through upstream's pull record. This is the half that function's docstring says it does not
   see. It is detected now, before the next snapshot move makes it matter.
3. **`declared_correction`**: the table was written by an enricher older than a release whose record
   declares a correction to `resolution.csv`, read through `rebuild.declared_movement` as for compiled
   output. RM438 is not declared, so two things follow. The liaison asked upstream to declare it (S153,
   2026-11-12: release records have no output axis for a derived table, so 0.8.5's reads as a measured
   zero; the ask is that axis, a `requires` for its reach, and RM438 declared on it in 0.8.6's record or
   an amended 0.8.5). Upstream answered it as **RM441, a minor, so 0.9 at the earliest**: such an
   axis would join `RECOMPILE_DRIVING_AXES` by default and needs its own re-derive route (ours too), and
   RM438's reach is not stated in today's `requires` grammar, so acting on a declaration would visit every
   module, bounded at one PATCH each. **So the probe is RM438's path until 0.9**, not a stopgap for a
   patch. (2026-11-16: upstream now proposes RM441, with RM399 and our S156's derivation stamp, for **0.10**, so
   the probe stays the path until then.) Meanwhile a **probe** measures it: re-run the back-fill offline on the
   installed enricher for the rows RM438 can reach, compare, and report drift. It is bounded the way
   `RebuildVerdict` is: it refuses on the identical enricher, so it converges, and a disagreeing input
   makes it `cannot_say`, never drift. The liaison measured those rows on production: 7, none refuted.
4. **`cannot_say`**: a table missing what an arm needs. It is counted and named, never folded into
   "current".

What a verdict carries: the codes, whether the module needs `--online` (the existing
`needs_online_rederive`), the row counts behind each code, and the same in `sweep.json` by code. `--apply`
re-derives exactly the modules with a reason and carries the rest, as M12 already does. The
drift-needs-reading hold (`--accept-drift`) is unchanged.

**Acceptance.** A test per arm through a real stored table, including one that a plain dry run, before
this patch, reports as current. The five modules the liaison named come back flagged on a production
dry run, which is read-only. A second dry run right after an `--apply` reports none of them (it
converges).

## 0.36 — upstream 0.10 adoption: re-derivation reads its reference sequence locally (decided 2026-11-28, the person; the lead; published 2026-12-06) ✅

**Why.** A re-derivation of the three ClinVar-scale modules (production's cardio, cancer and pathogenic, about 438k
rows between them) spends almost all its time reading reference sequence, one HTTP read at a time, from the public
seqrepo REST service upstream defaults to (`services.genomicmedlab.org`), about 6 reads a second. Measured from the
production runs' logs (`data/runs/*-upgrade/run.log`, logger `ga4gh.vrs.dataproxy`): on 2026-11-11 the 21 other
modules finished in 28 minutes and the three took about 30 h (pathogenic alone ~22 h); on 2026-11-17, with the
reference-allele check off, 13.5 h (pathogenic ~10 h). Neither whale `.env` turns that check off, so a whale sweep would
be the 30 h kind. The person: "37 hours, this is still unacceptably long ... It is a scaling blocker", then "we need
full ofline mode for that in registry. With our own fa copy etc. ... holding a few dozen gb more is an accepteable
tradeoff for avoiding 13 hr runs", then "the full ofline ships in 0.10 so withold upgrade".

**What.**
- `unattended` Adopt upstream 0.10's offline reference sequence: provision the local reference copy through
  `warm-caches` (as a lane if 0.10 registers one; read `CACHE_LANES` first), and hand every `enrich()` path (publish,
  `/check`, `registry upgrade`, the proxy passes) the one shared local sequence source, including our shared
  `EnsemblResolver`'s anchor reads (0.9 had no public parameter for that: check 0.10 has one, else file it).
- Done means: a re-derivation reads no sequence over the network (a run's log has no `ga4gh.vrs.dataproxy`
  `Fetching https://` line; a test with the socket tripwire armed), and pathogenic's re-derivation is timed on whale
  before the sweep is run, the number written here.
- Probed 2026-11-28: `biocommons.seqrepo` 0.6.11 (pysam 0.24.1) installs and imports on Python 3.14, isolated.
- Upstream 0.10 as read by the liaison (d23fd638, 2026-11-28): a sequence source can be `fasta+file://` (it writes a
  `.refget.json` beside the FASTA on first read; NCBI's GRCh38.p14 `GCF_000001405.40` binds all 25 sequences, first
  read 393 s) or `seqrepo+file://`. **No lane**: provisioning is ours (a setting plus a `warm-caches` step), unless
  0.10 registers one. **Two remote defaults remain**, filed upstream as their S166: a caller's `EnsemblResolver` (ours,
  shared) reads indel anchors remotely whatever `sequences=` says, and `civic_draft` (our `/drafts`) takes no
  `sequences=`. An offline re-derive never asks the resolver, so the gap bites only `--online`, which the three held
  modules need: adopt once S166 is answered, or hold the three and run the rest offline.
- **S166 taken into 0.10** (2026-11-28, upstream's lead): `EnsemblResolver(sequences=)` public and used by the anchor
  reader, `civic_draft(sequences=)`. The reference file stays ours to provision for 0.10 (NCBI `GCF_000001405.40`);
  a lane may come in a later minor. The liaison checks the commit for zero seqrepo HTTP reads. So the registry side
  is: `REGISTRY_REFERENCE_FASTA` (or the like), a `warm-caches` step that fetches it and does the first read, and one
  shared sequence source handed to `enrich()`, our shared resolver and `/drafts`.
- **Checked at upstream 135eed6d** (2026-11-28, the liaison, ledger a1d8f42): with one local FASTA `SequenceProxy`
  handed to our resolver and to `enrich(sequences=)`, an online `rederive=True` run with the socket tripwire armed on
  the seqrepo host finished with no seqrepo request (rest.ensembl.org the only host). A contig the FASTA does not bind
  is withheld (digest mismatch) and never read over HTTP, so the file must bind all 25. The CIViC drafter
  (`draft_panel_from_civic(sequences=)`) was not probed: our `/drafts` test covers it at adoption. Adopt once 0.10 is
  on PyPI.
- **Built on branch `0.36`, part one** (2f52967 + 7049c35, 2026-11-28, pushed; a real run from NCBI took 971 s
  and unpacked a file byte-identical to the one that binds 25 of 25): `REGISTRY_REFERENCE_FASTA` (default
  `$JUST_DNA_PIPELINES_CACHE_DIR/grch38_reference/`) and `REGISTRY_REFERENCE_FASTA_URL` (NCBI's RefSeq GRCh38.p14);
  `warm-caches` lists it under `reference:` and under `--apply` downloads it with resume (NCBI answers 206), checks
  NCBI's md5, unpacks it, and refuses a second concurrent provisioning; `<reference>` in the path scrubber.
  **Correction:** Ensembl's primary assembly binds 10 of 25, not 25 (the liaison, `contig_identity()` on 135eed6d;
  an earlier count here read the `.refget.json` cache's entries), so the NCBI file is the only one. **Left:** the
  `.fai` (upstream answered S167 on 0.10: `fasta.write_fasta_index(path)`, byte-identical to `samtools faidx` on
  this file, so no pyfaidx; it lands with 0.10 on PyPI), the
  first read that binds the contigs, `ready` meaning all 25 bound, and the 0.10 wiring (`enrich()`, the shared
  resolver, `/drafts`, an `upgrade` pre-check before the first PATCH).

- **Upstream re-cut 0.10.0 on 2026-12-04** (`7221b38f`, on PyPI since 2026-12-06; upgrade note `docs/INTEGRATION_0_10.md` on
  their `0.10` branch, read that day). What it adds to this release's work, beyond the wiring above:
  - `repeat_grades.csv` never ships (their RM498, desk #470): STRchive's grade comes as `gene_validity.csv` rows,
    submitter `STRchive`, graded `provisional` (a new closed member a 0.9 reader refuses; we keep no copy of it, and
    our facets read only whether the table exists). So nothing goes into `specfiles.FACT_CSVS`. Those rows come from
    a new producer, `strchive-validity`: `tests/test_proxy_coverage.py` fails until `/derived` serves it or
    `EXEMPT_PRODUCERS` names it with a reason.
  - A new per-host lane, `ipd_imgt_hla` (HLA allele names, RM350): its curators ask that their data not be mirrored,
    so it has no publisher and is built with a pin. The coverage guard fails until it is served or in `EXEMPT_LANES`;
    a keyed read is a derivative (0.30), so decide against their terms, not by default.
  - `needs_rederive(from, to, table)` (RM399, RM441, S161): replace our "an enricher move discards a held spec" rule
    with it per derived table, keeping the rule for a `None` answer.
  - A host-wide store of live answers, **on by default** at `live-answers.sqlite3` under the cache base (RM468):
    production and the polygon share whale's cache base, and `upgrade --jobs` runs concurrent `enrich()` calls (one
    `SQLITE_BUSY` turns the store off for the run, their RM476). Decide one store per host, per worker or off
    (`JUST_DNA_ANSWER_STORE`, `LookupClients(answer_store=)`) before the sweep.
  - `rsid_genotype_reads_as_two_events` replaces `rsid_no_hosting_locus` for the mirrored-indel case and is not
    carried; our sweep report reads `CARRIED_WARNING_CODES` from upstream, so nothing to change, checked at adoption.
  - The manifest gains an optional `panel_provenance`: the card may show it, nothing requires it.
- **0.10.0 is on PyPI** (all three packages, 2026-12-06; tag `v0.10.0` = the re-cut `7221b38f`, the liaison b5a3a7c).
  Its wheels carry S164 (`needs_rederive` answers per table) and S167 (`fasta.write_fasta_index`). Two facts that
  change the build:
  - `needs_rederive("0.9.0", "0.10.0", table)` is `True` for `sources.csv` and `literature.csv` and `False` for
    `resolution.csv` (upstream's lead and the liaison, 2026-12-06). **Corrected the same day, measured on both
    catalogs:** neither moves the sweep. RM350's HLA attribution is written for HLA names in an allele-function
    table (`ipd_imgt_hla.authored_names`), and none of the 7 HLA-gene modules (prod 2, polygon 5) has one; a plain
    0.10 run writes it where one appears. RM471 can reach only `cognitive_intelligence` on each catalog (4 rows with
    a quote check and a blank `quotes_found`), and the sweep runs no literature pass, so it is reported, never acted
    on: a republish would advance the version's enricher stamp over a carried table. **Built** (branch `0.36`):
    `held.stale_reason` asks `needs_rederive` per derived table the held spec carries (`None` keeps the old rule),
    and `rederive_converged` also converges where it answers `False` for `resolution.csv`; `older_snapshot_release`
    stays on the version witness, since a snapshot move on the box is not in upstream's record. The 2026-11-28 dry
    runs are still re-run before any outcome is stated.
  - The ClinVar-GKM lane reads line v1/1.3 (RM499; v1/1.2 froze 2026-12-03, same table shapes). **Corrected
    2026-12-06:** it is a *pulled* lane (`publish_repo` `just-dna-seq/clinvar_gkm`), not a built one, so `warm-caches
    --apply` already re-pulls a present copy when the hub carries a newer release (RM420, 0.28.6) and nothing here
    changes. The hub still holds `clinvar_gkm_2026-10-24` (built 2026-11-07 from the v1/1.1 line), which is exactly
    what both whale instances serve; the liaison is asked to get upstream to republish it from v1/1.3 before the sweep.
  - **Answer store, decided 2026-12-06: upstream's default, one per host.** Production and the polygon share whale's
    cache base and so one `live-answers.sqlite3`. Its rows are public answers keyed by `(source, release, request)`,
    so sharing them is safe and saves the second instance its egress; each `enrich()` opens its own handle (WAL, a
    15 s busy timeout), so a lock it cannot get turns the store off for that run only. Rejected: one per instance (no
    sharing, twice the egress, for a contention nobody has measured) and off (every online re-run asks again). Set
    `JUST_DNA_ANSWER_STORE` per instance `.env` to split it, empty to turn it off. With a bound reference the sweep
    re-derives offline, so the store matters to `--online` runs, `/check` and `/hint`, not to the 0.36 sweep.

**The sweep is withheld on both boxes until this ships** (the person, 2026-11-28). Both serve 0.35.0. Dry runs that
day: production 21 would upgrade, cardio, cancer and pathogenic held `needs_online`; the polygon 48 of 48 would
upgrade, no re-derivation (both carry RM449/RM453's declared corrections over every version compiled before 0.8.10,
plus the 0.9 contract gap). Superhuman 2.4.2 (desk #354) waits with it.

**Shipped as 0.36.0** (2026-12-06 23:22 UTC on PyPI, tag `v0.36.0` on 38f92f5). Both boxes serve it on format 0.10.0
(deployed 23:39 UTC; `/api/v1/version` read 2026-12-07). `warm-caches --apply` bound the reference 25 of 25 on whale.
Dry runs on 0.36.0: production 24 of 24 would upgrade, cardio, cancer and pathogenic re-deriving **offline**; the
polygon 48 of 48; none held. The sweep's `--apply` waits on the person (desk #621, refiled as desk #676 with the
measurement below, default: nothing runs).

**Timed on whale, 2026-12-07** (production's copy, re-derived and compiled without publishing, every outbound
connection counted: zero; the lead, on desk #621). Against the bar the person set, 24 h for the three:

| module | variants re-derived | plan + re-derive + compile | compile |
|---|---|---|---|
| cardio | 57,696 | 3.3 min | refused: 1 variant has no position offline |
| cancer | 70,658 | 5.2 min | passes |
| pathogenic | 308,990 | 13.4 min | refused: ambiguous rsID labels and 2 variants with no position |

22 min wall for the three, down from ~30 h (2026-11-11) and 13.5 h (2026-11-17). The "done means" of this section
is met: no sequence read over the network, pathogenic timed. The two compile refusals are module findings under
strict, held by the sweep and kept (`services/held.py`), and went upstream through the liaison; they are not a
regression of this release. **RM467's scoped re-derive is therefore not sized as a registry minor** (the pm,
2026-12-10): it was the remedy for a whole-table online re-derive costing hours, and offline the whole table costs
minutes. It reopens if a catalog module's offline re-derive passes an hour, or an `--online` re-derive becomes routine.
**Checked (roadmap-check, the pm, 2026-12-26)**: the 0.44 sweeps re-derived nothing. The next measurement is 0.45's
sweep, which re-derives catalog-wide (RM643): the lead reports its slowest module's time from `sweep.json`, and the pm
reads it against the hour.

## 0.37 and 0.38 — the sweep's release, then format 0.11 (sized by the pm, 2026-12-10) ✅

✅ **0.37.0 published 2026-12-10** (`v0.37.0` on 0780188): as sized, the `--online` fill of a kept re-derivation's
snapshot misses, the SeqRepo endpoint, the dry-run parity item and the `<0.11` cap, plus S38/S39 folded in from
0.36.3. The sweep on it (desk #676) and the deploy (desk #696) are the person's. 0.38 is not started; format 0.11
reached PyPI the same day (14:49Z), and the liaison's map read at the cut leaves the 0.38 sizing as it stands.

**0.37 ships without a format move**, and the one sweep per box runs on it: the person answered desk #676 "1, after
online gap fix lands", and that fix (dbc090b) is on branch `0.37`. Folding 0.11 in would save each box one sweep
(one PATCH per module, minutes offline), but would hold a sweep the person released behind a build they did not ask
for. 0.37 holds what branch `0.37` carries: the `--online` fill of a kept re-derivation's snapshot misses, the SeqRepo
endpoint, and the dry-run parity item under *Next registry version* (it must land before the sweep it predicts).
**0.37 caps the three format packages `<0.11`**: a fresh `registry-client` resolves format 0.11 today and both boxes
refuse it, and a 0.37 that leaves the floors uncapped ships a client its own servers refuse on a fresh install. The
cap is the `0.x` lockstep written into the pins, and 0.38 moves it to `<0.12` (below).

✅ **0.38.0 published 2026-12-13** (`v0.38.0` on 086f70a): as sized below, C1, C2, C3 and the operator note, with
0.37.1's claims-under-lock folded in. Both boxes deployed and swept the same day (desk #737): test 51 of 51
re-published, production 23 of 24, pathogenic held as forecast (C4), cardio's refusals cleared. 0.38.1 (a read-side
lock fix) and the pending 0.38.2 (multi-row claim inserts) are triage's patches, not scope.
The `<0.11` cap moves to `<0.12` rather than going (the lead's call, 2026-12-12: the lockstep reason renews at every
minor and format 0.12 was already previewed). **0.38 adopts format 0.11** (the liaison's map, `docs/UPSTREAM_COMPILER.md`, *The next minor: format 0.11*), lockstep
as at every minor. In scope: C1 the floors; C2 the `dbsnp_history` lane named in `.env.template` and in the readers'
tuple, its variable exported at boot until upstream RM514 gives `enrich()` the parameter (then passed, never ambient);
C5 and C6 checked at the cut; and **C3, a declared `True` from `needs_rederive` for a derived table becomes a re-derive
reason** (`None` stays *cannot say* and keeps the version witness), so RM501's placements and withdrawals and RM502's
pick reach the tables they correct in 0.38's own sweep rather than at some later one. It converges: the re-derived
table is written under 0.11, and the next sweep asks `needs_rederive("0.11.0", "0.11.0", …)`. Out of scope: C4,
`pathogenic@2.0.0`'s rs2152382691 under RM501's `withdrawn` refusal, which is a new authored version from its
publisher (position rows in `variants.csv`, the rsID out of `studies.csv`), never a sweep edit; the sweep holds it.

## 0.39 — upstream 0.12 adoption (sized by the pm, 2026-12-16)

**State (roadmap-check, the pm, 2026-12-25): done**: its D3 residuals landed in 95b58e2 (see *0.39's D3 residuals* under *Next registry version*) and `docs/INTEGRATION_0_39.md` exists. The state as it read before: **published and deployed (0.39.0, both boxes 2026-12-21, floored at 0.12.1); not yet done under D3**: the pm's ledger of `INTEGRATION_0_12.md` and the registry's own `docs/INTEGRATION_0_39.md` (D4) are open (0.12.0 reached PyPI 2026-12-20, after a re-cut). Sized at
upstream's first cut, `f98c7a87`, on correspondence's map (`docs/UPSTREAM_COMPILER.md`, *The next minor: format 0.12*,
rows D1 to D14, which hold the how); the re-cut's delta is rows E1 to E11 of the same table, read again by the pm
2026-12-20 and taken in below. Owner: lead. Two pieces need nothing from 0.12 and can be built now: S40, and the permit
for large specs (below). `Client surface:` unchanged but for the range read's new method.

**In scope.**

- **D1** the floors `>=0.12.0,<0.13` on all three tiers; server, client and console together, as at every minor.
- **D2** the three new tables in `specfiles.py`.
- **D4, narrowed**: `pgs_catalog_client()` passed at both `enrich()` call sites, and a row limit on what it may fetch,
  as one setting. Start at 1,000,000 rows, about 2 GB and 2.5 minutes by extrapolation from the map's 200,000-row run,
  and settle it on whale. Over it the score stays `unverifiable` with our reason and its stored rows are kept.
- **The gnomAD estimate counts what the pass will ask.** `passes.estimate_charges` calls itself an upper bound and
  reads `variants.csv` only; on 0.12 the `frequencies` pass also asks about the terms in `model_terms.csv` and
  `catalog_score_terms.csv`. Count them, and the existing allowance refuses a genome-wide score before any request.
  **Count three lookups for each term with no placement** (added 2026-12-16, from upstream's RM574): the pass asks by
  rsID, then with the two alleles in either order. They measured 3,000 lookups for 1,000 unplaced terms; one per term
  would make our upper bound a third of the real cost.
- **D5** `dbsnp_history_cache` passed instead of exported, with the sweep's gate on that lane kept, as the row says.
- **D6** the reworded `fatal` and `rsid_warnings` in the report, `registry-client check` and the console.
- **D9** the import. **D10** the Ensembl range read (S37, its own item below). **S40** (its own item below).
- **One large spec validated at a time** (the lead's item, on branch `0.38.5`) lands in or before this release. 0.12
  adds a table that takes 817 MB to validate from a 3.3 MB archive (200,000 rows), so the permit has to read the
  **unpacked** size, never the bytes on the wire.
- **The re-cut's rows that change our code** (added 2026-12-20): **E1**, a lane we cannot inspect raises where it
  returned nothing, which would stop a boot and 500 every proxy route, so the three `lane.resolve` sites report it as
  a state of its own, *unreadable*, never absent (the row's how); **E2**, the
  bound sequence reader passed to `enrich_clinical_assertions`; **E7**, the hint models carry `live_asked`, `consider`
  and the winning `source` (two tests fail on 0.12 without them). E3 is S40's, E4 retires `scripts/verify-lane.py`
  once both boxes run 0.12; E5, E6, E8 and E9 need nothing beyond D1.
- **E11 is not a 0.39 item; it is live today and goes in a patch** (the pm, 2026-12-20, revised the same evening on
  correspondence's measurement, bb1c848). An uploaded `ran` record that binds the authored bytes survives every skip
  our run writes (`offline`, `not_requested`, `nothing_to_check`, `no_reference`), on 0.11 and 0.12 alike: upstream's
  RM72 as designed. Production writes `genome_build_agreement` as `skipped=offline` on every publish, so a forged pass
  on it publishes now. Carried records are also real: production's `eyes_ears` 0.2.0 carries its author's
  `rsid_currency` run (288 subjects) under our skip. **The patch (owner: lead, `unattended`)**: the docs, the console
  and `registry-client` say that a check record is the publisher's word unless this server's run wrote it, and the
  test pins that instead of "cannot be forged". Then the item below says which records the run wrote.

**Decided, with what was rejected.**

- **D3: the author runs the enricher and uploads `catalog_score_terms.csv`; this release does not fill it.** A publish,
  `/check` or `/derived` of a bound score without the table answers `invalid_spec`, and upstream's own sentence in it
  already names the remedy, so we add no hint keyed on its wording; the publishing docs say it. The producer goes into
  `EXEMPT_PRODUCERS` with that reason. Rejected: filling it, which means enriching before the gate that exists to
  refuse a broken spec cheaply, around a fetch with no upstream size limit, for a kind of module nobody has published
  or asked for. **Reopened and kept, 2026-12-16**, when upstream answered S213 and S214. S213 removes the first
  reason: `needs catalog_score_terms.csv rows` is contract in 0.12.0, so validate, enrich, validate again is possible.
  The other two stand: the size limit (their RM574) comes in their even minor after 0.12, and nobody has asked. The
  fill is now its own item, *Fill a bound score's terms*, under *Next registry version*.
- **D11: the `scoring` block is not shown on a module's page yet.** The manifest route serves it whole. Reopens with
  the first published module that carries one. **Checked by the pm's daily pass** (2026-12-27: 0 of 38; 2026-12-26: 0 of production's 35
  latest manifests carry `scoring`; the query reads `GET /modules?group=all`, then each latest version's `.../manifest`
  for a non-empty `scoring`). **Reopened and kept, 2027-01-02**: `just-dna-seq/skin_looks` 0.5.4 is the first, 1 of 41, and its block
  says `bound_models: {}`, `analytic_models: 0`, no terms signature, because it only authors `model_terms.csv`. Nothing in it to show.
  Reopens with a manifest whose `bound_models` is non-empty or `analytic_models` above 0. What a reader lacks is that the module has a
  model at all: *The card says a module carries its own model*, under *Next registry version*.
- **D12: no `/drafts` source for `draft-model-terms`.** `/drafts` lends out snapshots an author lacks, and this drafter
  reads the author's own file.
- **No per-caller charge for the PGS Catalog.** Only `/hint/*` and `/derived` charge the ledger, and neither reaches
  it; `/check` charges no upstream, it is held by its permit and its bucket. Reopens with the fill.
- **A score with no redistribution grant publishes with its licence shown** (the person, 2026-11-11, 0.30's
  requirement 2).
- **E11: say what a record is now, mark it later; never strip** (the pm, 2026-12-20). Rejected: stripping uploaded
  records of the checks we run (correspondence's first default, which this file held for an hour), since it would
  discard authors' real runs; and waiting for upstream's marker, which leaves the docs and the test claiming a
  forgery cannot pass while it can.

**The operator's order.** Both boxes to 0.39; `warm-caches --apply` on each, which brings the ClinVar lane with citation
roles; `upgrade --dry-run --compile`; then one catalog-wide `upgrade --apply`. Deploy and sweep follow D1 of
`docs/DECISIONS.md`. **Forecast**: every module re-publishes one PATCH. `pharmgkb` alone gets a new
`content_signature`. `pathogenic`, held since 0.37, should clear its retired rsID without a new authored version, but
its other rows are unproven until the rehearsal. **Checked by the pm 2026-12-21 after both sweeps** (polygon 63 of 63,
production 33 of 33 current on `/upgrade/status`, compiler 0.12.1): `pathogenic` cleared as forecast (published,
`rsid_retracted_but_placed`). The signature half missed: comparing each production module's last two manifests,
`pharmgkb` moved as forecast and so did `cancer`, `cardio` and `pathogenic`, the three with drift to read (2,287
subjects); 29 unchanged. Why they moved is the lead's to read in the run log (a re-derived `sources.csv` is the
likely root-level input); a moved signature on the same module claims no other name's slot, so nothing is broken, but
the forecast method missed it. **Answered by the lead (653589722)**: the three moved through the 0.3
back-population our sweep applies (the format's `VariantRow.upgraded()`, correspondence 653633331), not format 0.12 (`variants.csv` rows with `direction` and `stat_significance` blank filled from
`state=risk` + `pathogenic=true`; cardio 2.1.0 to 2.1.1 differs in `variants.csv` alone), first republished by this
sweep. **The forecast method from now**: a module whose dry-run head line carries `data_gap` is forecast as a
signature move. **Open upstream** (correspondence, 653633226): `clinvar_draft` declines `direction` as a rule
while `upgraded()` derives `direction=risk` from the drafter's own `state=risk`, so the compiled parquet's `direction`
went from null to `risk`. The variant catalog already projected `risk` from `state` before the sweep; only its
`direction_source` moved from state to direction (correspondence, 653633514). Filed upstream as their S237, **answered
2026-12-21 (their 4e5a24c0)**: the derived values are intended; the drafter states a direction through `state`, so the
sweep stays as is and the three re-published modules are correct. Closed.

**Done means**: the suite passes on whale against the published 0.12.0; a spec with each new table round-trips through
publish, download and sweep with the table kept; a test shows the estimate charging gnomAD for model terms; a sweep
on a box without the dbSNP lane still refuses to re-derive; both boxes swept, with the forecast checked against it.
Upstream's first patch (RM569, hand placements dropped by a plain `enrich`) is taken if it is out by then. **Taken** in 0.39 (floor 0.12.1).
**And, since 2026-12-21 (`docs/DECISIONS.md` D3, D4)**: every item of upstream's `INTEGRATION_0_12.md` at v0.12.1 is
accounted for in `docs/INTEGRATION_LEDGER.md`, with what is missing filed; and `docs/INTEGRATION_0_39.md` tells our
consumers what 0.39 asks of them and offers.

## 0.42: adopting upstream 0.13 (sized by the pm, 2026-12-23, from the preview at d537508f, D5 and D6) ✅

**State (roadmap-check, the pm, 2026-12-25): done**: 0.42.0 published 2026-12-23 and served by both boxes since that evening; both run 0.43.8 as of 2026-12-25. The lead, 2026-12-25: `rederive-signatures` ran dry, then with `--apply`, on both boxes on 2026-12-23, so the re-keying was decided and done (the 0.44 rehearsal found 0 of 221 and 0 of 449 left to move); RM651 fixed in 0.13.1, ours since 0.43.4; RM569 taken in 0.39.

The lead owns it. It is **`unattended`**: the release after 0.41, built from the preview on an adoption branch before upstream cuts, and moved to the released floors at their cut. Correspondence's probe (2dfe4ea) ran our suite on 9ebfd412: 1 failure, the deploy test's git-pin artefact. So 0.13 adds no lane, producer or `enrich()` parameter that we must name. Under D4 and D8 the release writes `INTEGRATION_0_42.md`: the client contract moves with the format floor, and just-module-creator is waiting on this preview.

**The cut**
1. **A lockstep: format first.** The format, compiler and enricher all floor at `>=0.13.0`. The server, `registry-client` and the console move together, and `UPGRADE.md` gets an operator section.
   - Why: RM560's `drafted_copies` (`VerificationRecord`, `extra="forbid"`, serialised even when null) makes a 0.12 reader refuse every record a 0.13 enricher writes.
   - Four new warning codes do the same to manifests: `haplotype_site_without_ref`, `citation_not_open_access`, `symbolic_deletion_spellable` and `study_effect_units_disagree`.
   - Every place that tallies or renders a warning reads the code as a member and puts any code it does not know under `other`. Check that the sweep's type table and the console do so.
2. **`content_signature` moves for the first time since 0.6 (RM545 part 1).**
   - It moves on modules whose DOI or CURIE cells are not written in their canonical key form. That is 7 of upstream's 24 reference modules.
   - For us the signature is the global `409 duplicate_content` claim. A sweep re-publishes such a module as a PATCH of its own name, which the rule allows, so the module now holds two signatures, the old one on its older versions.
   - Between the deploy and the sweep, the same data published under another name passes the `409`: its new signature does not match the module's stored old one. The minor therefore ships the sweep in the same night as the deploy (the existing minor default).
   - The lead checks whether upstream exposes the signature under the previous spelling rules.
     - If it does, the `409` check compares both, and the gap disappears.
     - It does not (read at v0.13.0). **Settled 2026-12-23 with correspondence (654217734), nothing filed**: `registry
       rederive-signatures`, dry run then `--apply`, right after the deploy and before the sweep. It recomputes every
       version's catalog signature from the stored tables, the older versions a sweep never re-publishes included. CLAUDE.md's "the signature does not move" goes in the same change.
3. **Which modules the sweep reaches is read from upstream's records, never listed by name here.**
   - Ask `needs_recompile` and `needs_rederive` for 0.13. RM545 and RM605 (the `effect_unit` fill) are declared corrections.
   - RM604 (`studies.parquet.variant_loci`) moves `artifact.digest` on every module that has studies. If the record declares it an addition, it starts no sweep, and that is correct.
   - RM601 (re-deriving haplotype sites that have coordinates only) needs the reference sequence. Both boxes have it bound, so it runs offline.
   - The dry run and `--dry-run --compile` first, as usual. The person's desk item lists, per module, what each box would publish and hold.

**Built surfaces we wrap (axis 3: the routes cover the new features)**

4. **RM613 unblocks "Say which check records this server's run wrote"** (an item further down). Fold it into 0.42 and read `own_verification_records`: a record equal to one in that list is ours, and any other came with the upload.
5. **RM560 `draft_rows.csv` (`DraftRow`)**
   - It stays a local file upstream: outside the artifact, and it does not travel on publish or reverse.
   - What `POST /drafts` does with it: the default is to hand it back beside the drafted tables, so the caller's own later enrichment has row provenance.
   - An upload carrying it is not stored, and the response says so in a note. This follows upstream's "does not travel".
   - The lead may reverse either default by measuring what the compiler and the enricher do with it in a spec.
6. **Pass results gain fields, and each result we serve carries them.** The rule is that a field produced by two histories needs a sibling saying which happened.
   - `GwasResult.unanswered` (RM606) wherever `/derived` runs the GWAS pass.
   - `ExpressionResult.planned`, `estimated_snvs` and `estimated_seconds`, with `plan_only=True` accepted on the AlphaGenome pass (RM610). A plan costs no Atlas budget, so it is free, unlike a query.
   - `SupplementDraftResult.report` and `group_kinds` (RM611, RM615) where we run the supplement drafter.
   - `DraftReport` and `RowOutcome` (RM562): the new `repeated_in_batch` status, counted separately from `already_present` in the client, the CLI and the console.
   - `VariantImpactResult.unanswered`'s new reason `unplaced` (RM630). Read it as a member; a reason we do not know is shown as *cannot say*.
7. **RM612 `verify_lanes`.**
   - `warm-caches` (its dry run as well) reports each selected lane's file verdicts.
   - Nothing public: `LaneVerification.looked_in` is a path. Any route that ever serves it goes through `PathScrubber`.
8. **RM561 `LaneStatus.built_at` and `builder_version`.** `services/enrich.LaneAge` reads `release.json` itself. Read upstream's field instead, so the stamp has one reader. The derived-lane bandaid stays until `prepare_lane` answers staleness itself.
9. **The drafters' corrected output reaches `/drafts` unchanged.**
   - RM624 and RM640/641: `direction` and `stat_significance` on definite calls, and `pathogenic`/`benign` mirroring `clin_sig` from whichever source made the call.
   - Check that nothing we render labels the `pathogenic` flag as ClinVar's. The console's claims panel and `registry-client` are the places to look.
10. **Small changes.**
    - Import the public `TABLE_KINDS` rather than `_TABLE_KINDS` (`services/upgrade.py`, `specfiles.py`).
    - Check that nothing catches `TypeError` or `AttributeError` from a client (RM646; none today).
    - Construct upstream's `HintReport` by keyword, if we construct it at all.
11. **Upstream's known issues, noted and not built around.**
    - RM642: a live CPIC recommendation carries the whole per-gene activity-score map. Check that `_cpic` reads the snapshot route's text.
    - RM647: `dbsnp_history` declares no rsID compare. Check our lane-key handling for that lane after S44.

**Corrections from the D3 read** (2026-12-23, `docs/integration-ledger/0_13.md`; they replace the items above where
the two disagree). Upstream cut `v0.13.0`, so size the floors against the cut, not the preview.

- **Item 3: expect one PATCH per module on each box.** This was read, not run.
  - `contract_acts` (`services/upgrade.py:519`) acts on the 0.12→0.13 contract gap, and the 0.13 record cannot refute it.
  - RM545's correction carries no `requires`, so `declared_movement` keeps it for every manifest.
  - RM605 is not a declared correction at the cut (the compiler record declares only its warning). RM601's enricher
    record is empty although the note says to run `enrich --rederive`. Correspondence asks upstream which of note and
    record is right.
  - **Measured 2026-12-23: RM601 reaches no module on either box.** Six polygon modules carry 49 haplotype sites placed by
    coordinates only, production none, and none of the 49 authors a `ref`, which RM601's fill needs. The sweep still
    selects and re-derives all six on 0.13.0 (RM631, enricher 0.12.3, is in their span); on copies nothing drifted and no
    ALT was added. So no module is left out of the sweep, and the 0.13.1 record correction is not waited for.
- **Item 2: the 409, with a step before deploy night.**
  - Upstream exposes no signature under the old rules, so the "file upstream" branch applies; the lead has asked
    correspondence to file it.
  - **RM545 can merge two published modules.** Two modules whose DOI or CURIE spellings used to differ can now share one
    hash, and the 409 check matches every version of every other module (`db/repository.py:997`). The sweep's
    re-publish of the second would then be refused as `duplicate_content`.
  - So before deploy night, run `registry rederive-signatures --dry-run` on both boxes to list any such pair. That use
    of the command has not been run yet. A pair found is a desk item, never a silent hold.
  - Weigh re-keying stored `content_hash` against its cost: the served `content_signature` would then disagree with the
    immutable manifest (`services/catalog.py:384`).
- **Item 5 reversed: `draft_rows.csv` is stored and carried.**
  - Publish and `/check` run `enrich()` over the upload, and `enrich()` reads this file. It decides which checks are
    skipped and what `drafted_copies` says.
  - Dropping it would leave stored verification records resting on a file the catalog threw away, and a sweep
    re-enriching without it. Upstream's "does not travel" is about their own publish, not ours.
  - The archive form of `/validate`, `/check` and `/drafts` drops it today (`specfiles.py:380`) while the loose form
    keeps it. That breaks "every spec route takes both wire forms", so fix it.
  - Handing it back from `/drafts` already works (`services/drafting.py:564`).
- **Item 1: `drafted_copies` is served, not just tolerated.** `VerificationCheck` (`services/catalog.py:220`) projects
  named fields only. Add it there, in `console/src/types.ts` and in the check table.
- **Item 6, corrected.**
  - RM611 and RM615 do not apply: no supplement drafter runs here (D12).
  - The console has no `/drafts` view, so `repeated_in_batch` concerns the report, the client and the CLI. Today it is
    dropped from the report (`services/drafting.py:300`), so carry it.
  - Add `CivicDraftResult.folded_variants` and `folded_studies`.
  - `unplaced` needs nothing: no code branches on a reason.
- **RM634 added: `/hint/citation` keeps each finding's code.** `_findings` keeps only the text
  (`services/hints.py:182`), so just-module-creator cannot follow upstream's "match the code" through us. Add a `code`
  field beside the message.
- **`symbolic_deletion_spellable` reaches no publisher here.** Upstream only logs it and puts it on no `EnrichmentResult`
  field. Correspondence files it upstream as a result field, as `rsid_warnings` was. Do not capture logs here.
- **Items 7, 8, 10 and 11, details.**
  - `verify_lanes` takes no `locations=`, so call it after `export_lane_locations`.
  - Item 8 is optional: we never call `caches.lane_status`.
  - The `_TABLE_KINDS` imports are `services/upgrade.py:33` and `tests/test_upgrade.py:14`.
  - RM642 cannot reach us (`_cpic` drafts from the snapshot only), and RM647 is fixed at the cut and already guarded.
  - **RM633 is live here**: `client_cli.py:1337` and `:1857` print a replayed `live_asked` as a live answer. Label it
    *cannot say* until upstream ships `replayed` (0.14).
  - RM651, a known issue at the cut, touches our `unreachable` reporting; upstream's next patch fixes it. **Done**: fixed in 0.13.1, ours since 0.43.4.

**Done means:**
- every row of upstream's note is accounted for in `docs/integration-ledger/0_13.md` (D3; the pm's read, which follows this sizing);
- the floors are moved at upstream's cut;
- both boxes are swept;
- `INTEGRATION_0_42.md` is sent as a preview to just-module-creator and just-dna-lite before our cut.

## The HuggingFace store and its read-only mirror (requirements by the pm, 2026-12-22, D9) ✅

**State (roadmap-check, the pm, 2026-12-25): items 1 to 8 done** (production stores on `just-dna-seq/registry` since 2026-12-25 09:50 CET). Items 9 (retiring the disk copy) and 10 (signing) are the person's, parked on their word.

(just-dna-lite's legacy HuggingFace collection was already retired, their RM21, 2026-12-20: the mirror is the
fallback for its install from production, not a replacement; correction 2026-12-23.) Owner: lead. **`unattended`**, a registry minor (new client surface), with or after the ledger's minor at the lead's
choice. Production moves its artifact store to a HuggingFace dataset repo, and that repo becomes a catalog a client
reads with no registry running. Measured 2026-12-22: both boxes answer `storage: local`; the anonymous hub API answers
401 for `just-dna-seq/registry` (missing or private, it cannot say which); production features **no namespace**, and its
19 modules in `just-dna-seq` are exactly `just-dna-lite`'s 19 `default_modules`.

1. **The index is the missing piece.** Storage holds one folder per version and nothing lists them. The registry
   writes an index into the repo, **regenerated from the catalog, never patched**: in the same commit as a publish's
   files, so files and index never disagree, and on every other door that changes what an anonymous `GET /modules` or
   version detail shows (upgrade re-publish, yank and un-yank, feature and group changes, blacklist, namespace and
   account renames with their aliases, `merge-accounts`, `revert-run`, delete and `purge-test-data`). A guard test
   enumerates those doors, the way `test_proxy_coverage.py` reads the routes. Contents: public fields only (what an
   anonymous listing serves; no accounts, keys or download counts): per module its latest non-yanked version,
   `featured`, its versions each with `yanked`, `artifact.digest`, `content_signature`, `published_at`, compiler and
   format version and the commit that wrote it; namespace aliases; the index's own schema version, the server's
   version and format version, `generated_at`.
2. **History is a path.** Every version keeps its own immutable folder (`data/{ns}/{name}/{version}/`, the layout
   `HfStorage` already writes), so an old version needs no checkout; the commit sha in the index lets a client pin a
   revision too (`resolve/<sha>/`). Yanked versions stay listed and fetchable, flagged, as the API serves them.
3. **The offline reader is in the base `registry-client` install**: plain HTTPS to `resolve` URLs, no
   `huggingface_hub` (that is the `server` extra). The read methods a consumer calls (list, module, latest, download)
   keep `RegistryClient`'s names and return types and verify through the same integrity path; anything that writes
   refuses by name. `RegistryClient` given a mirror falls back to it for reads when the registry does not answer, and
   says it did, never silently. Offline there is no version handshake, so the reader checks the index's format version
   with `version.contract_compatible` and refuses as the server would. CLI and the `Client surface:` line beside it.
4. **The starter set.** "Featured in `just-dna-seq`" is empty today: featuring is per namespace (0.4), and no
   namespace on production is featured (`group=featured` answers 0). The lead features `just-dna-seq` on production
   (the admin `feature` command), which marks exactly the 19 `just-dna-lite` now keeps in its own yaml, and the index
   carries the flag. Which set `just-dna-lite` installs stays its call.
   **Narrowed by D13 (2026-12-24):** the featured set is the ten Generation-I ports (just-dna-lite's `V1_PARITY.md`),
   not the whole namespace, so featuring becomes per module: a flag on the module, `registry feature-module` /
   `unfeature-module` beside the namespace commands, honoured by the listing's featured-first order, `?group=featured`,
   the card and `catalog_index` (a field the store's reader answers, or names in `EXCLUDED_*`). The namespace flag is
   cleared only after the ten module flags are set and `?group=featured` reads back exactly those ten. **Done in 0.43.3**: as of 2026-12-24 09:14 CET production runs 0.43.3 and `?group=featured` reads exactly the ten (checked by the pm).
5. **The levers stay apart.** `storage_backend` and `REGISTRY_MODE` are read independently, and a test boots each mode
   on each backend. The index is written because the backend is `hf`, never because the mode is `prod`. One weld to
   remove: `hf_repo_id` defaults to `just-dna-seq/registry`, so a test box switched to `hf` would write into
   production's mirror; when the backend is `hf` the repo is named explicitly, or boot refuses.
6. **The repo is public**, or `resolve` URLs need a token. `validate_hf_access` creates the repo with the hub's default
   visibility (`create_repo(exist_ok=True)`); it states `private=False` and refuses to boot over a private repo.
7. **Rehearse live first.** Neither box has run on `HfStorage` (both `local` as of 2026-12-22), and
   `copy_module`, `list_files` and `remove_file` (`restore` since 0.43.8) came after the 0.4 test against a real repo. A test-mode instance on a
   scratch repo publishes, re-publishes, yanks, renames, reverts a run and reads every result back through the
   offline reader, before production moves.
8. **The move is a `registry` command**, so a maintenance run with a row in `test_maintenance_commands.py`: it copies
   every stored version (182 on production) to the repo, checks each file's sha256 on the hub against its manifest,
   writes the index, and converges on a re-run. Then the box's setting moves to `hf`. Say in the operator note that
   runs journaled on disk before the move (the 0.39 sweep's) can no longer be reverted after it.
9. **Disk retirement is a deletion**, its own step, on the person's word at that time, once the mirror has served; never
   part of the move. **Parked (roadmap-check, the pm, 2026-12-26)** until production has published and swept one minor
   on the HF store with no fallback to disk (0.45, ETA 2027-01-05); then the pm puts it to the person on the desk, keep
   the copy or retire it, each with its cost. **Unparked (roadmap-check, the pm, 2026-12-28):** production swept 0.45 on the HF store
   (38 of 38, downloads verified from the store alone). The pm asked the lead for the fallback, size and journal facts (655797800,
   ETA 2026-12-28) and then puts keep-or-retire to the person; nothing is deleted before their word. **Re-parked (the pm, 2026-12-28,
   on the lead's facts, 655799776, as of 15:35 CET):** nothing falls back to disk (an `hf` server never opens it); the disk copy is 2.0 GB,
   221 versions, all in the HF store (342), 3 manifests differing only where the store's is newer. But the box's nightly backup still
   checks the disk copy, so production's set has failed since 12-26 and the 121 versions published since the move are in no backup;
   the last complete set ages out about 2027-01-08. So: first the backup covers the HF store and one complete set passes (owner:
   october-mx/sysadmin, who builds it; ETA the night of 2026-12-28, before the 03:30 UTC run, one run by hand first, 655816572), then
   keep-or-retire goes to the person. The last complete set is kept until a newer complete one exists. The off-host copy of the backups
   was never switched on, so one machine holds them all; that is fixed in the same job.
   **`blocked: desk #1448`** (the pm, 2026-12-28): the corrected backup passed at 17:04 CET, 346 versions, every file compared with the
   hub's listing by hash (655820369), and nothing in it reads the disk copy. Asked: delete after seven complete nightly sets in a row,
   or keep. Default: it stays. The lead deletes on the person's word only.
   The first scheduled run passed (12-29 03:32 UTC, 346 versions, checked by the lead 18:41 CET): night 1 of the seven.
10. **Stated limit, not a gate:** production answers `signing_not_configured`, so an offline reader's trust rests on
    who can write the repo. Signing is the remedy, and its key is the person's. **Parked (roadmap-check, the pm,
    2026-12-26)** until a consumer asks for offline trust beyond who can write the repo, read in
    `docs/CONSUMER_SUGGESTIONS.md` and the subscribers' threads by the pm's daily pass; that ask becomes a desk question.
11. **Under D4 and D8** the client contract moves: our integration note names the reader, the fallback and the index
    schema, and correspondence sends the preview to `just-dna-lite` (which builds its fallback from it, D5) and
    `just-module-creator`.

**Design (the lead, 2026-12-23), on branch `0.41`.** One departure from item 1, and why. **The index goes in a commit of
its own, after the files, not in the publish's.** A publish stores its files and then inserts its catalog row
(`services/publish._finalize`), so an index regenerated from the catalog inside the files' commit would have to be
built from a row not written yet, or the database's write lock held across an upload to the hub. Written after, the
index can lag by one commit and never names a file that is not there, which is the half of the promise a reader needs.
- **Two doors, not fifteen.** Every change to the catalog passes the end of a write request or the end of a `registry`
  run, so those two refresh the index, and boot does once. The guard test then holds two hooks, not a list of commands.
- **Written only when it says something new**: `CatalogIndex.content_key` leaves out the time and the counters, so a
  star or a `/check` writes nothing. A sweep writes once, at its end.
- **Two writers cannot undo each other**: the commit names the head it was built after (`parent_commit`); refused, it
  is built again from the catalog. The run's journal does not hold the index, since a revert regenerates it.
- **A failed index write never fails a publish**: it is logged, shown on `/health`, and made good by the next one.
- **Built**: the contract (`catalog_index.py`, base install) and the builder (`services/index_build.py`), with a test
  that places every card field. So are the write in `HfStorage`, the two hooks (`services/index_keeper.py`), and the repo
  named explicitly and public (items 5, 6). So is the offline reader (item 3): `store.py`, a **transport** under `RegistryClient`
  and not a second client, so no method has a second version to drift; and the redirect that clients before 0.41 cannot
  follow, found on the way. So is the commit per version (item 1): `versions.store_commit`, **a commit that holds the folder as
  the index describes it** and not the one that first wrote it, since the index names an amended logo or owner that the first does not hold, and a namespace
  rename makes a folder the old commit never had. So is the move command (item 8), `registry
  fill-store`: one commit per module, since the hub limits a repo's commits per hour; the manifest sent is the catalog's,
  with a line for each version whose stored one differs. Its dry run over a copy of production's catalog
  (2026-12-23, 76 seconds): all 182 versions whole, no stored manifest unlike the catalog's, 1.45 GB in 33 commits.
  **The live rehearsal (item 7)
  passed on 2026-12-24** (desk #965, `scripts/store-rehearsal.py`, run by the person since auto mode refused it the lead): every step, the undo
  included, shown by the store within 1 to 5 s. Before a box moves: 0.43.2 (counts written by one thread; the index keeper no longer
  drops the process's database locks). **Done 2026-12-25**: production's files are at
  `just-dna-seq/registry`, 221 versions, written with the key it already held (D14), and it serves from there.

Step 7 needs no new token (read 2026-12-23 through each box's settings: both name one with the `write` role on the
`just-dna-seq` org; `just-dna-seq/registry` does not exist yet). **Superseded by D14 (2026-12-25)**: production writes with the key it already held, the folder made by command; the
fine-grained key below was not made. **The key, decided by the
lead 2026-12-23**: the rehearsal writes with the one the boxes have, to `just-dna-seq/registry-rehearsal`, made-up modules
only; production gets a fine-grained key that writes its one dataset and nothing else, since the present one reaches three
more orgs from a box open to the internet. Only the person can make that key: a `**Your move:**` with the exact steps, once
the rehearsal has passed and before production moves.

## S46 (a): the Atlas client where the AlphaGenome leg is opened (placed by the pm, 2026-12-24)

**Done in 0.43.4, residuals: none**: live on both servers with the client installed, each answering a live lookup (as of 2026-12-24 10:03 CET); RM659's inclusive cap with it: `[atlas]` resolves beside the lock (grpcio 1.86.1, protobuf 7.37.1), nothing conflicting.

Measured as of 2026-12-24 06:13 CET: both servers have `REGISTRY_PROXY_ALPHAGENOME` on, and both answer the leg
`closed_because` "this server has no Atlas client" (S46 (b), 222ca6d, in 0.43). The operator opened the leg on both boxes, so
the extra is what that switch already asked for; turning the switch off instead would drop a leg somebody chose to serve.
So: the registry gains an `atlas` extra passing `just-dna-enricher[atlas]` through, the boxes install it, and `/caches` reads
`open: true` with an `alphagenome expression` derive answering on the polygon before production. The "we install no `[atlas]`
extra" note beside the 0.7.2 pin is a fact about that release, not a rule, and is updated with the change. Lead's, in the
next patch. If `[atlas]` does not resolve beside the lock (protobuf, RM254), that is the fork, and it comes back to the pm
with what conflicts; the switch stays on and the leg stays honestly closed meanwhile.

**The interval cap counts inclusively (RM659, placed by the pm, 2026-12-24), in the same patch.** Upstream 0.13.1 made
the Atlas interval inclusive. `api/routers/publish.py:793` still refuses `end <= start` and caps `end - start`, so a
one-base interval upstream now scores is refused and 20,001 inclusive bases pass a 20,000 cap. The one fix: the length is
`end - start + 1`, `end == start` is legal, and the refusal's sentence and the route's docstring say "inclusive". It rides
on the 0.13.1 lock the lead takes from correspondence (RM601 asks the next sweep to re-derive `resolution.csv`; RM664 keeps
a registry-stamped module's `content_signature` across a recompile).

## 0.44: adopting upstream 0.14 (placed by the pm, 2026-12-24, from the preview at 99eb40de, D5 and D6)

The preview: `docs/PREVIEW_0_14.md` at just-dna-compiler `99eb40de`; a preview branch starts from `242dc246` (species and
build, our S45), whose commits still report 0.13.0, so preview branches only. The lead owns it; it is `unattended`, built
on a preview branch now and moved to the released floors at upstream's cut (D5). It answers S45 (other species), which our
inbox holds from just-dna-lite. Sized by the pm on 2026-12-24 from that page; where `INTEGRATION_0_14` differs, it wins
and this list is corrected.

**State (the pm, 2026-12-26): deployed** as 0.44.0 (tag `v0.44.0`, merge 322ca13): both servers moved at 00:02 CET on 2026-12-26 on the person's word (D15), the sweeps ended at 01:28 CET (68 of 68, 35 of 35, none refused), and both read registry 0.44.0 / format 0.14.0 as of 01:33 CET. Item 13 is what is left. **State (the lead, 2026-12-24)**: every item is built on branch `0.44`. Items 4 to 9 are built against upstream's branches before the
merge, combined by us as `dc78b953`: `rm667` 085cba59 (its conflicts with the rest resolved by us, as a union of both sides), `rm665` 3b0444aa, `rm642` 28d5fc30,
`rm625` d4f7eddc, `rm668` 6f46dbf5, `rm672` d865639d, `rm533` 237bf204, `rm609` 8b5737a2, `pgs` 7967e8c8, on `rm652`'s 5cce8eb7. When one lands, diff its tip
here against `origin/0.14` before trusting what was built on it.
Since 2026-12-24 13:16 CET the preview is `40cfb276`: the same with `origin/0.14` f681d06f merged in, which landed **RM594 and RM592's counter**.
`missing_ref_count` (item 1) is served on `verification.checks[]`. `compilation.diplotype_pairs` is left to the manifest, which the detail and the
console serve whole, as `scoring` was in 0.39 (the lead): rejected, a field of our own that would say the same thing twice.
**Since 21:30 CET the same day the preview is `origin/0.14` itself, 21335023**: every branch above is merged there, and our private merge is
retired. New in it and built: RM496 (supplements: `literature_supplement_max_bytes`, 20 MB where upstream's own default is 100, because a request holds
the files in memory and the one enrichment permit; `unread_supplements`), RM679 (`same_as` where claims compare builds; the refusals need no
code), RM266 (`diplotype_ambiguities`, the manifest's, as `diplotype_pairs`).
**At the cut**: the `server` extra names `just-dna-enricher[supplements]` (openpyxl, pypdf); 0.13.1 has no such extra, so without it every
supplement reads as unread, `install just-dna-enricher[supplements]`. RM683 part 1 has landed (item 12; animal rsIDs through Ensembl, not
holding the cut).

**The cut**
1. **A lockstep, readers first.** All three tiers floor at `>=0.14.0`; the server, `registry-client` and the console move
   together, and `UPGRADE.md` gets an operator section. New closed members a 0.13 reader refuses: warning codes
   `missing_species`, `missing_genome_build`, `unknown_genome_build`, `meta_count_unreachable`,
   `unplaced_mirrored_genotype`; phase `trans`; `literature.csv` `quote_source=supplement`; and
   `VerificationRecord.missing_ref_count`. The sweep's type table and the console read each code as a member, `other`
   for one they do not know (as in 0.42).
2. **Species, read through `module_species`, never the raw key** (RM652, RM666, RM667). The card, the version list and
   the listing carry `species`, its `source` (`stated`, `pre_0_14_default`, `genome_build`, `unknown`) and the build;
   `GET /modules` gains `?species=` (a taxon id), where `unknown` matches nothing; `catalog_index` carries the field or
   names it in `EXCLUDED_*` (D9); the console shows species beside the build. Since RM679 (upstream `525e218c`) the card
   reads species through upstream's `species_from_fields`, never a reading of ours, and T2T-CHM13v2.0 is a human build;
   the preflights and the publish meet RM679's new refusals (a known name on the wrong taxon, a non-human spec with no
   build) as `422` findings, like any other. A duplicate is still told by
   `content_signature` (stating `9606` leaves it alone; a stated dog taxon moves it), never by `artifact.digest`.
3. **A non-human module is withheld from a client older than 0.14** (upstream: a 0.13 reader drops the species without a
   word). The guarded calls already refuse a 0.13 client; what stays to decide is the unguarded routes and a request
   with no `X-Format-Version` (a browser, the console, `curl`). The lead decides and says it in the note.
4. **`SpeciesMismatch` is the caller's error.** On `/check`, `/derived` and `/drafts`, a human-only pass asked of a
   non-human module answers `422 species_mismatch` naming the pass, from its own arm above any `ValueError` arm (the
   subclass-order rule). At publish, the human-only passes are asked `require_species` first and reported skipped with
   the reason, never a refusal of the publish (a skip is not a gate).
   **Built** (`services/species_gate.py`): asked once per request through upstream's `require_species`, before a charge or a permit, so no
   pass arm has to catch it. At publish nothing human-only runs but `enrich`, which declines by itself: a refusal's
   warnings and the audit log say so, and a `201` answers the manifest alone (as V20), whose `species` is the statement.
5. **The new optional files are stored, attested, served and verified**: `meta_rules.parquet` (RM28, RM587; **done, no code
   needed**: `test_specfiles` drives upstream's `hart_2013` through publish, sweep and download) and
   `gwas_summary_stats.parquet` with its `.csv`, a derived table that travels in `derived/` (RM609). Check
   `RECOGNIZED_SPEC_FILES` and the `SIGNATURE_INPUTS` disjointness test before the `.csv` goes in `derived/`.
6. **The claims projection compares `ref` as well as the genotype** for pharm rows, and never matches a positionless
   row on rsID and genotype (RM533, RM673): a deletion row otherwise reads as two copies. `unplaced_mirrored_genotype`
   is read by code. **Built**, for every kind of claim: `ref` on each, and the conflict marker counts a pair apart where the references differ, or
   one is missing beside an allele longer than a base. The finding itself reaches `/check` in `warnings_summary`, by its code.
7. **`/check?variant_impact=` passes the caller's `declared_use`** to `check_variant_impact` (RM668, RM672), never one
   of ours; `VariantImpactResult.sides` (RM658) reaches the report, the CLI renderer and the console.
   **Built, and the Atlas half with it**: it was canceled on 2026-12-23 because upstream dropped the score, and RM658 returns it. At most 20 alleles a request.
8. **Proxy parity (D3).** The `pgs` lane (RM551, RM552, RM574) is served by `POST /lanes/...` or exempted with a reason,
   and `warm-caches` provisions it, so bound scores run offline (**built**: upstream fills it per score, so there is nothing to provision and `warm-caches` says so); **built:** `CacheLane.licence_sources` (RM583) reaches `GET /caches`;
   `download.published_release(lane)` and `CacheFileVerification.cause` (RM628) replace what we derive ourselves where
   they answer the same question (`cause` is printed by `warm-caches --verify`; `published_release` replaces nothing: the
   lane routes read the label at the one commit their rows come from, and a re-pull is upstream's own comparison); a new producer or lane fails `test_proxy_coverage.py` until placed.
9. **Smaller reads.** `RsidStatus.replayed` (RM633) turns the *cannot say* in the 0.39 replay note into an answer;
   `EnrichmentResult.spellable_deletions` (RM656) reaches `/check`; `ExpressionError.result` (RM665) is read in
   `services/passes.py`; `CpicRecommendation.activity_score` is text or `None` (RM642) and no skip text is matched
   (RM625); `draft-model-terms`' new flags (RM626, RM620) pass through `/drafts` where it offers that drafter;
   `compilation.diplotype_ambiguities` (RM266, merged on `0.14`) reaches the card or `EXCLUDED_*` beside
   `diplotype_pairs`.
10. **The sweep and an unstated species.** Recompiled by 0.14, every pre-0.14 module would carry `missing_species` in an
    immutable manifest. The pm's default: the sweep states `species: 9606` where `module_species` read
    `pre_0_14_default`, only if a test shows `content_signature` unchanged by it (upstream measured that); else the
    warning stays and is counted. The lead measures and reports which.
    **Built, with one exception (the lead, 2026-12-24).** Measured on copies of every current module, 34 on production and 65 on
    the polygon: stating 9606 moved no `content_signature` and cleared `missing_species` on all 65 compiled both ways, and it would
    have dropped the closure of every closed module, 6 and 22. So the sweep states it only on a module nobody closed, on a
    human build (`upgrade.stating_human`). Rejected: stating it everywhere, which discards 28 people's or tools' word that a
    module is finished for a fact every reader already assumes; stating it nowhere, which leaves the warning on the other 71.
    Accepted by the pm.
    Found on the way and fixed: the sweep re-serialized a `variants.csv` it had nothing to change in, and that alone dropped closures.
11. **D4: our note `INTEGRATION_0_44.md`**, the API reference's stamp, `console/src/types.ts`, and the `Client surface:`
    line (`list_modules` gains `species`).

12. **What upstream merged after 21335023, read at d5f3526a** (the lead, 2026-12-24; `unattended`, all **built**):
    - RM683 part 1: `species_link` on `/check` and `/derived`. `declined` stays set when positions were found. `/derived?offline=false` is what
      asks, because both boxes enrich offline and no snapshot covers an animal. The compiler applies no table off GRCh38, so the
      publish still refuses and the hint sends the author to `variants.csv`; a test fails when that changes. The sweep still leaves such a
      table alone: its rows are dated by live Ensembl, and our reasons compare with this box's human releases.
    - RM607 and RM555: the lanes `gwas_catalog` and `gtex_eqtl`, by keyed lookup. An unpublished lane was a `500` here. `gtex_eqtl` was published on
      2026-12-25 and tried live: a plain Ensembl gene id found nothing, because GTEx stores versioned ones; compared by the stable id since, as upstream's reader does.
    - RM608: `/drafts?source=gwas`. RM609: the pass `gwas-summary-stats`, bounded per request. RM671: 75 s per supplement.
    - Read by an auditor the same evening, 14 findings, all fixed but one, `/caches` saying `proxied: remote` for a lane not yet published, which went when upstream published
      `gwas_catalog` (2026-12-25).
    - RM685 (e4e45ba6): a run declined for its species skips the PGS Catalog too. Nothing to code.
    - Read at d5f3526a (2026-12-25): RM669, `haplotype_open_positions.csv` carried and drafted; no claim is projected from it, because an open
      position states no allele. RM378, `errors_summary` on the reports, the refusals and the sweep's record, and the build refusal read by its
      code. The offline `gwas` pass is handed the configured lane, which upstream's new argument allows: `serve` exports no lane variable, so
      a box that set only our setting read no lane.
    - Read at 4b604237 (2026-12-25, their review round before the cut): S1, an animal build with no stated species is asked of human sources and
      only logged there, so `human_answers_note` says it in the report. F1, F2, C1 and C2: nothing to code; their known issues are in our note.
    - **Waits on upstream**: `KEY_COMPARES` for `gwas_catalog`, so a gene key folds case; a typed cause on
      `SummaryStatsResult.unread` (a re-run helps, or never). Filed as our S274 (their RM692) and S273 (RM691) by correspondence on
      2026-12-25, both placed in upstream's 0.15. **Unparked** 2026-12-25: both are in upstream's 0.15 preview, built as items 4 and 6 of *0.45: adopting upstream 0.15*.

13. **Left for 0.45 from the pm's reading of the released note** (`docs/integration-ledger/0_14.md`, 2026-12-25; owner: lead, `unattended`; **ETA**: RM647's text, RM583's groups and the docstring as 0.44.1 on 2026-12-27, `lookup_eqtl` in 0.45 on 2027-01-05, ETA from the lead, roadmap-check 2026-12-25): the
    comparison text of a numeric rsID key from upstream's `lane_compare` (RM647); `gtex_eqtl` through `lookup_eqtl`, which tells *tested, none* from
    *untested*; `snapshot_group_terms` in a lane's `licence` (RM583); and `services/lanes.py`'s docstring naming `gwas_catalog` as unpublished.
    **`lookup_eqtl` built on 0.45** as `GET /hint/eqtl` (the lead, 2026-12-26), tried on a small snapshot only: neither server holds the lane, so
    the deploy pulls it once (`warm-caches --lane gtex_eqtl --apply`, 0.9 GB, one cache for both) and asks the polygon for all three states.
    **All but `lookup_eqtl` built in 0.44.1** (the lead, 2026-12-26). RM583's groups are stated on `/caches` for the ones a server holds, never on
    the lane routes, which serve the core's rows only. Found on the way: the hub's group files were read as the core's table, fixed there too.

- **Readers move first.** A 0.13 reader refuses a 0.14 manifest (it lacks `species` and carries new warning codes), so
  both boxes and `registry-client` are on 0.14 before anything is compiled with it: the minor, then its sweep, the same
  night (D10).
- **An old install loses its store until it moves; that is decided** (desk #972, "A: 2": one contract per minor, its cost
  stated there as a window where registry and clients refuse each other until both sides move). Neither registry keeps
  a 0.13 lane. Measured in the code at 026db77: a 0.13 `RegistryClient` against a 0.14 server still lists and reads cards
  and version lists, but `download`, `is_published`, `validate`, `check`, `draft`, `derived`, `publish` and
  `import_module` refuse, an exact version included, and the HF store refuses the same way. What shortens the window
  for just-dna-lite: the deploy time (the first 03:00 CET after the minor's desk item; since D16, right after PyPI serves the minor) is given to them as an ETA when
  the item lands. Asked by just-dna-lite through the embassy and answered so on 2026-12-24.

## 0.45: adopting upstream 0.15 (placed by the pm, 2026-12-25, from the preview at 11806eca, D5 and D6)

The preview: `docs/INTEGRATION_0_15.md` at just-dna-compiler `11806eca` (branch `origin/0.15`, not cut; format 0.15.0 there,
compiler and enricher still stamped 0.14.0). Upstream's last merge is due 2026-12-27 (RM721's table list waits on their
maintainer's desk answer); the cut follows once its three consumers have integrated 0.14, which we told them (655012083).
The lead owns it; it is `unattended`, built on a preview branch now and moved to the released floors at the cut (D5). The
lead's 0.45 items (0.44 item 13's `lookup_eqtl`, C5, a successful publish's dropped findings; ETA 2027-01-05) ride in it; if
upstream's cut is later than they are ready, they ship as 0.45 without it and this becomes 0.46 (the lead's call). Sized by the
pm on 2026-12-25 from that page, checked against our code at main (0.44.0); where `INTEGRATION_0_15` at the cut differs, it wins.
Nothing in upstream's 0.14.x line carries the RM706 refusal (main still warns, checked 2026-12-25), so our `~=0.14.0` pins are
safe until then. **ETA 2027-01-05** (the lead, 2026-12-25): the preview branch starts 2026-12-26 after the 0.44 sweeps,
item 3 first; if upstream has not cut by 2027-01-03, the lead's own items ship as 0.45 and this becomes 0.46. **Measured** (the
lead, both boxes, read only, as of 23:15 CET 2026-12-25): every version (230 and 472) is GRCh38 with no species stated, so
RM706 refuses none in a sweep; no latest `resolution.csv` (35 and 68 modules) has a row off the primary contigs, so RM707
moves none. Both are measured again before the sweep, since modules are published daily.

1. **The cut: a lockstep, readers first.** All six pins move to `~=0.15.0` (`pyproject.toml:132,184,190,193,467,470`) with
   `uv lock`; extras unchanged. Six new closed members a 0.14 reader refuses (warnings `breed_on_human_module`,
   `sv_extent_describes_nothing`, `resolution_off_primary`, `haplotype_multiple_bases`; skips `no_credential`, `no_client`):
   we keep no copy of any (`sweep_report.py:23` imports `CARRIED_WARNING_CODES`; skips pass through raw), so nothing to code.
   A 0.44 client and the store reader are refused by a 0.45 server: the desk #972 window again; minor and sweep the same
   night (D10).
2. **`sv_extents.csv` / `.parquet` (RM688), a new optional authored table.** Add it to `AUTHORED_NON_KIND_CSVS`
   (`specfiles.py:177`), from which it reaches `SIGNATURE_INPUTS` and `RECOGNIZED_SPEC_FILES`; its compiled parquet is stored
   like any output. Lands only with the pin (`test_specfiles.py:77,112` are equalities). Tested as `meta_rules` was: an
   upstream reference module carrying it, through publish, sweep, `download(include_inputs=True)` and the split layout. An
   extent states no claim: `claims.py` unchanged, said in the note. `breed` (RM687) needs nothing of ours.
3. **RM706: an animal build with no `species` is refused, not warned — today that would be a 500.** Upstream raises
   `SpeciesMismatch` *without* `declined` (`pass_species.py` at 11806eca), so `species_gate.py:100`
   (`exc.declined.species`) raises `AttributeError` on `/check`, `/derived` and `/drafts`; in `enrich()` it is a
   `ValueError`, not an `EnrichmentError`, so it passes `enrich.py:1736` and `:2373`; `enrich_declines` answers true for the
   wrong reason. One arm above any `ValueError` arm, a `422` (code the lead's), the taxon from `ASSEMBLIES[genome_build]`,
   never the sentence; retire `human_answers_note`; rewrite `tests/test_species_gate.py:138-152`. **Measure first, on both
   boxes**: versions whose species `source` is `genome_build` with a taxon other than 9606 — each refuses in the sweep.
4. **Keyed lane reads honour upstream's compares (RM692, our S274; unparks 0.44's first upstream wait).** `_key_clause`
   (`lanes.py:394-412`) reads only `key()`, `fold`, `separator`; 0.15's `_GtexScope` (`tissue` folded) and `_TraitIds`
   (`efo_traits`, a list of structs) carry their own predicate and `cell_exact=False`. Honour `cell_exact`; a compare we
   cannot translate is applied by upstream's predicate or refused by name, never matched exactly. Retire our `gene_id`
   special case (`lanes.py:72`, `:487-490`).
5. **CPIC's terms per table (RM721).** `lane_terms` (`lanes.py:153`) reports `cpic`'s lane-wide no-sale terms beside its
   CC0 curation tables: carry `terms_for_table` where the table is known, and `table_terms` on `/caches`. Publish needs
   nothing (the compiler's strictest-first verdict feeds `commercial_use`). `/drafts?source=cpic` under `unstated` now
   withholds the allele definitions, said only as a warning, and the note says so (`produces` stays as it is: nothing reads it at run time). Recheck
   after upstream's desk answer. **Built 2026-12-26**, and measured: `unstated` and `commercial` both draft the curation tables, where
   0.44 skipped or refused; `non_commercial` adds the definitions and the row `cpic_definitions`. `/check?pgx=true` follows the same terms.
6. **gwas-summary-stats inside a request (RM691, our S273; unparks 0.44's second upstream wait).** `passes.py:517-521`
   passes no `run_seconds` or `stop`, so the defaults (3,600 s, 600 s a study) outlive `enrich_timeout_seconds` in the worker
   thread. Pass a limit at or under it and a `threading.Event` set on timeout; read `unread_reasons` by member, *cannot say*
   for an unknown one.
   `no_study` and `refused` joined the reasons at upstream's b719156f (its review round 1) and have their remedies.
7. **The Atlas client's absence (RM689/RM711).** `_atlas_client` (`lane_checks.py:195-207`) returning `None` now records
   `no_client`: return `ClientAbsence(skip="no_credential")` for a missing key and `skip="unreachable"` for `AtlasError`.
8. **A bad compiler stamp reads the species off the assembly (RM696).** `tests/test_species.py:67,79` flips to
   `(9606, genome_build)` and the `manifest_views.py:55` docstring changes; stored NULLs correct themselves at boot.
9. **Smaller reads**: `EnrichmentResult.subjects` (RM686) beside `fully_resolved`, the sibling that tells "nothing to
   resolve" from "all resolved"; `ref_mismatch`/`ref_unreadable` (RM700) in `SpeciesLinkReport`; `warm-caches --source`
   checks `lane.source_is_folder` first (RM705). **Built 2026-12-26 but for RM700**: upstream keeps those two counts on
   `SpeciesPlacement` and `EnrichmentResult` carries neither, only a line in the run's log (af3efd31 and e8c30076), so there is
   nothing of theirs to report. Asked upstream to carry them; ours follows when they do, and holds nothing.
10. **The sweep.** RM707 drops off-primary placements (`artifact.digest` moves, `content_signature` does not), RM708/RM717
    correct `diplotype_ambiguities`; nothing needs `rederive-signatures`. RM707 can make strict refuse a row only an
    off-primary placement hosted: `upgrade --dry-run --compile` on each box before the night. **Measure now**: stored
    `resolution.csv` rows on non-primary contigs (no discriminator arm sees them, and `resolution_off_primary` is not in
    `CARRIED_WARNING_CODES`, so the summary would count it as actionable). Upstream v0.14.2's RM643 re-derives every
    module with a non-authored `resolution.csv` row; 0.44.1 takes it into the lock with no sweep, so this sweep carries
    that re-derivation too, one PATCH per module, not two (the lead, 2026-12-26). Upstream v0.14.4 (RM730, the `<DEL:n>` same-event arm) declares the same kind of `resolution.csv` correction; **0.45 takes 0.14.4**, no 0.44.x, and the weekly bump of 2026-12-31 leaves the trio at 0.14.2, so a `<DEL:n>` verdict is derived once (the lead, 655414703, ETA 2027-01-05); this sweep is where it re-derives. RM285: `warm-caches` once the refreshed
    `mitomap` is published. RM695's remedy is the author's.
11. **D4**: `docs/INTEGRATION_0_45.md` (preview to just-dna-lite and just-module-creator by correspondence, as 0.44's) and
    UPGRADE.md: readers first, the rehearsal, the mitomap pull, the cpic draft under `unstated`, RM710 (resolvers no longer
    export `.env`; we load it ourselves, `config.py:77`; the `enrich.py:625-652` docstring changes). `Client surface:` names
    items 3 and 9's fields if they reach the SDK. **Drafted 2026-12-26**, both files; at the cut the note's § 4 and the operator
    section's "not run yet" are filled.
12. **Older readers keep reading** (just-dna-lite's #68, asked through correspondence 655348358; placed by the pm,
    2026-12-27; owner: lead, `unattended`, ETA with 0.45, 2027-01-05). Each format minor leaves every installed
    just-dna-lite with no modules until its owner upgrades; they measured that an older client with `check_version=False`
    finds a version it can read for each of the 19 default modules in 2 to 6 lookups, which S49 (0.43.7, manifests served
    as stored) makes possible. **The promise**: reading a published version's card, version list, manifest and files stays
    open to a caller of any format, read only. The server refuses no such read by format (a pre-0.14 caller still sees
    human modules only) and serves each stored manifest and file as stored. It promises bytes, never that an older reader
    parses a newer version: the reader picks the newest version it validates. Publishing, and every route that validates,
    checks, drafts or derives, stays one contract per minor (desk #972, "A: 2"); the HuggingFace store read with no server
    refuses by default, and `check_version=False` turns that off there too (`client.py:282`; the lead's first word on it was wrong). The promise costs no code today (the lead, 655384252: production answers an
    older caller `200`); **built**: a test that holds those read routes open to an older `X-Format-Version`, so it is
    enforced, and a line in `docs/INTEGRATION_0_45.md`. Their second ask, a route for "the newest version format X reads",
    is not built; it reopens if just-dna-lite asks for it after building on the promise (checked by the pm's daily pass).
    **Built** (the lead, 2026-12-27, preview 01f971f): every read route held open by a test, the note's § 2 saying how
    (`RegistryClient(url, check_version=False)`, walking versions down to one that validates); the same switch reaches
    `store=`, so the HuggingFace store limit above was wrong and is withdrawn. It holds on 0.44.1 already.
13. **CPIC's two upstream defects reach `/drafts?source=cpic` and `/check?pgx=true`** (relayed by correspondence 655434774;
    placed by the pm, 2026-12-27). RM754 (high): a recommendation keyed on CYP2C9 *and* HLA-B is drafted as CYP2C9 alone,
    so phenytoin and fosphenytoin rows read "No adjustments needed" and drop "do not use" for HLA-B*15:02 carriers, live
    and in the published `cpic` snapshot. RM753: CPIC's live API now answers `implications` as a string, which enricher
    0.14.4 refuses (73 of 109 drugs). Upstream fixes both in 0.15.1, right after 0.15.0. **Ruled: no guard of our own**
    (CLAUDE.md, "file upstream gaps; don't build workarounds"): the window is the days to 0.15.1, production holds no such
    row (scanned 2026-12-27 06:40 UTC, every latest version on both boxes; the polygon's one is a test module), and the
    authors who draft CPIC are told by upstream and by correspondence. **What we do**: the note's known limits name RM754
    with "draft no phenytoin or fosphenytoin row until 0.15.1"; 0.45 floors at 0.15.1 if it is out before the cut, else
    0.45.1 takes it at once and deploys under D16 (owner: lead); the sweep's check rescans for multi-gene CPIC rows.
    **Built** at the cut, 2026-12-27: the note's § 5 says it, and so does the changelog. 0.15.1 was not on PyPI, so 0.45.0 floors at 0.15.0 and 0.45.1 takes it.
    **Fixed in 0.45.1**: the enricher floor is 0.15.1, and `tests/test_cpic_two_genes.py` drafts both drugs through the route.

No new lane, producer or drafter (proxy coverage unchanged). **Questions for upstream**, through correspondence: (1) does
0.15.0's `ReleaseRecord` declare RM707 and RM708/RM717 as `correction`, with which `requires` (no 0.15 record at 11806eca);
(2) does `resolution_off_primary` join `CARRIED_WARNING_CODES`; (3) can the RM706 refusal carry a code or typed field, so a
reader need not test `declined is None`; (4) is there a public way to apply a `KeyCompare` subclass's rule outside duckdb
(we read with polars over `hf://`); (5) at `alphagenome_check.py:828`, `unanswered` gets `no_client` whatever the skip:
intended; (6) is the refreshed `mitomap` published at the cut.
**Answered** (upstream's S279 and their lead, relayed by correspondence 2026-12-25, 655120564, 655120848, 655121044):
(1) `RELEASE_RECORDS["0.15.0"]` declares only an axis its cut's sweep measures as moved, kind `correction`; RM708/RM717
`requires` the `diplotype_ambiguities` path (a module with no `diplotypes.csv` is not reached); RM707 is expected with
`requires` None, reaching any module, bounded at one PATCH each by our convergence rule. (2) `resolution_off_primary` stays
out of `CARRIED_WARNING_CODES`: `enrich --rederive` clears it, so it is actionable. (3) RM728 gives `SpeciesMismatch` a
closed `cause` field and holds the cut: item 3 reads RM706's case by `cause`, never by `declined is None`. (4)
`key_compare.lane_compare(lane, table, column)` returns the `KeyCompare`, and `compare.key(value) in compare.members(cell)`
applies it in Python: item 4 uses that, no SQL. (5) RM727, a confirmed defect, holds the cut: each unanswered variant's
reason becomes the record's own skip. (6) `mitomap` is rebuilt with enricher 0.15.0 and published at the cut, before the
announcement: item 10's step is a `warm-caches` pull.

**Subscribers' probes of upstream's 0.15 preview** (triaged by the pm, 2026-12-26, D8): just-module-creator's (97d82ca1) 1773 passed, 8 red, none upstream's; just-dna-lite's (655148287), on registry 0.44.0 with the format overridden to 0.15.0, says nothing upstream breaks, its 3 pipeline failures being its own test of RM696's old raising, which it adopts. Neither names a registry route or reaches an item above: **blocks nothing**. Our own preview's reports, once it goes out (item 11), are triaged the same way.

**Our 0.45 preview's reports** (note at 55783fd, triaged by the pm, 2026-12-26, D8): just-dna-lite (655191172) ran its suite against registry 55783fd on compiler af3efd31, with no fault from the registry (its 3 pipeline failures are its own RM696 test, expected; 3 root failures are its local environment): **blocks nothing**. just-module-creator (655327278, their ledger 31fb9d47) read the note and handed its lead the parity items. Its probe (655332356), on the branch head a412900 with compiler 0.15 at 4f2995ab: 1801 passed, 8 failed, each a field or table guard on its own side (sv_extents, RM711 skip reasons, `EnrichmentReport.subjects`, `partial_reason` and `table_terms` on lanes) or its own pin guard, nothing filed: **blocks nothing**. Its one reading for our note: the preview now sits on branch `format-0.15-adoption`, not `0.45`, so a reader pins the commit, as the note asks.

**Done means**: both boxes on 0.45 / format 0.15.0 and swept, the note complete, `docs/integration-ledger/0_15.md` accounting
for the released note (D3).

**State: done** (the pm, D3, checked 2026-12-28 15:25 CET): both boxes on 0.45.1 / format 0.15.0, both swept (polygon 67 of 67,
production 38 of 38 after the person's "2", D17); the note complete; `docs/integration-ledger/0_15.md` accounts for the released note,
its gap 1 answered and gaps 2 to 9 built in 0.45.1.

## 0.46: adopting upstream 0.16 (placed by the pm, 2026-12-29, from the preview at 12d1bf01, D5)

**Preliminary.** The page is `docs/INTEGRATION_0_16.md` at just-dna-compiler `12d1bf01` (branch `origin/0.16`, opened 2026-12-29,
all three packages still stamped 0.15.3). It holds upstream's first wave only (RM670, RM741, RM742, RM743, RM764, RM767); some twenty
items of their `docs/ROADMAP_0_16.md` are not merged, and their lead has given no cut date. Read by the pm ahead of correspondence's
preview (D6), whose probe has not run. Each later preview is read as a delta, and where the note at the cut differs, it wins. Owner:
lead, `unattended`; **ETA: the day 0.16.0 is on PyPI** (the lead, 2027-01-01: about 3 hours to our PyPI and the polygon, its
sweep the same day, production after it, that night at the latest). Upstream cut it on
2027-01-01 (`701589e0` on its `main`), and the upload is the person's step; not on PyPI as of 2027-01-01 09:13 CET. Nothing is pinned before it is public. If it is
not public by 2027-01-10, S51's fallback below applies. **The accounting is `docs/integration-ledger/0_16.md`**: no code is missing, and its six document
gaps are closed on the preview branch (94cb78c).

**The deploy waits for no app (the pm, 2026-12-30, from D16 and D17).** just-dna-lite asked that production take 0.46 only after its
0.3.30, because 0.3.29 and older can still derive a `test-` handle, which 0.46 refuses there. D17 declined the same kind of hold: "D16 stands
as written, with no exception for an app that is behind". So production follows the polygon's sweep, 0.3.30 out or not. The cost: on an older
app, an account whose name starts with "test" is refused at registration until its owner updates. Correspondence tells just-dna-lite the
expected date, so that 0.3.30 can come first.

**What the first wave asks of us**, checked against our code at 0.45.2:

1. **The cut is a lockstep, readers first.** `VALID_WARNING_CODES` gains `logo_magic_mismatch` and `derived_rows_of_another_species`,
   so a 0.15 reader refuses a 0.16 manifest carrying either. All pins move to `~=0.16.0`, `docs/INTEGRATION_0_46.md` is owed (D4),
   and the deploy goes polygon first with its sweep (D16).
2. **The logo check reads upstream's public name.** `services/publish.py` imports `compiler.LOG_IMAGE_MAGIC`; `manifest.IMAGE_MAGIC`
   is the new home, and the old name stays. The two doors then differ on purpose: our amend route refuses a mismatched logo
   (S50, `422 invalid_logo`), a publish only warns until format 1.0. The note says so.
3. **The species gate.** `require_species` now raises `SpeciesDeclarationError` where the stated species and the build disagree (RM742).
   `services/species_gate.py` leaves that error to the validation or the drafter. Validation already refuses such a spec, and `/drafts`
   catches it as an `EnrichmentError`; upstream's sentence names the file by its path, so a test holds that a `/drafts` refusal of such a
   spec is a `422` that shows no path of ours. `PASS_SPECIES` gains `check_module_names` and `check_names` (RM743), read by the guards.
4. **The literature pass reads PMC's open store** (RM767), live, at `pmc-oa-opendata.s3.amazonaws.com`: a new host a box must reach.
   It tries every version of an article's supplements before Europe PMC, each under our 75 s (`literature_supplement_seconds`), and a
   PDF gets 60 s more, inside a 300 s `enrich_timeout_seconds`. Measure one many-version article on `/check?literature=true` before
   the cut, and check that the new coverage fields reach `LiteratureCheck`, the CLI and the console. Word files are read too (RM670), no dependency.

5. **Ours, riding along**: S51 (an organisation's claim and every new handle under the `test-` rule), sized in *Next registry version*, built.

**Second read (the pm, 2026-12-29, at upstream d7883652).** The lead's preview build is on branch `format-0.16-adoption` (0996725, on upstream
dc9bbfda): items 2 and 3, the eight authored tables, and `definitions` on CPIC drafts (RM755). Item 4 is measured by the lead: 14 to 26 s for
three articles of three versions each, under the 300 s limit; an article with several large PDFs is not measured. What the delta settles or adds:

6. **The card says which new tables a module carries** (the pm's answer to the lead's question; **built by the lead, 80ee479**, on the preview branch). `FactTablesInfo` gains presence flags for
   `heritability`, `condition_facts` and an ancestry panel (`ancestry_markers` or `ancestry_loadings`), with the console's card and the search
   filter the existing flags have. Without the last one a panel module shows `variant_count: 0` and nothing else, which reads as an empty module.
   **The values themselves are not shown on the module page in 0.46**: 41 of 41 production manifests read 2026-12-29, none carries one of the
   tables. **Showing them `waits until` a published module carries `heritability.parquet` or `condition_facts.parquet`** (read `artifact.files`
   of each latest manifest); then a number only where the status is `estimated`, and a `reported_range` as its two ends, never a midpoint.
7. **Four warning codes, not two**, close the lockstep of item 1: `trait_category_unused` and `condition_source_terms_unknown` join.
8. **Closed by reading**: RM748 (`services/rebuild.py` already catches `ValueError`, which `SpecError` is, and answers *unmeasured*), RM752 and
   RM751 (nothing here calls `sv_call_verdict`), RM768 (the refusal passes through `errors_summary`).
9. **For our note**: `score_references.csv` may say `multi` for a pooled cohort (RM732), and a module with a `covariate=constant` row needs
   `just-prs>=0.12.9` (RM757), which concerns just-dna-lite. RM747 changes what a refreshed `resolution.csv` verdict is bound to, so
   publishers upgrade the compiler before they re-derive with the 0.16 enricher.

**To read as they merge**, the ones that can cost us a build:

- **The sweep has its reasons** (both records, read at the cut): every module gets one PATCH, because the release record moves two parquet axes, and every
  `resolution.csv` is re-derived (RM745, RM747, RM783). Mirrored indels (RM674, RM785) left for 0.17. `literature.csv` (RM789) is not re-asked by a sweep: the ledger says why.
- **RM731 is built** (the lead, 63c7006): `/check`, the publish notes and a refusal say why an rsID was withheld, in upstream's own words.
- **RM774 is measured** (the lead, 2026-12-30): with archives read, 5 to 44 s an article, and 89 to 106 s when Europe PMC's full text times out. One
  article fits the 300 s limit; three such in one `/check` would end in a `504`, with nothing published or lost.
- **RM653 part 3: nothing to build** (correspondence's read). Our note says a score reader skips `statistic=auc` when it places a person.
- **RM776: 0.16 takes eight file names**, the two fact tables and six `ancestry_*.csv`. No stored version on either box has a file under one
  (correspondence and the lead, 2026-12-30), so the sweep meets no private file.

## Next registry version (post-0.11)

**Who checks a park (roadmap-check, the pm, 2026-12-25, kit D406).** Every item in this file parked on a condition (`waits until`,
`reopens when`, `reopens with`) is checked by the pm at its daily roadmap-check pass, its first idle turn of each day, running the
item's query where it gives one; a condition found true becomes an ETA asked of the item's owner. A park with no checkable
condition is ETA none and asked of its owner.

- **`get_tarball` and a failed `download` leave unverified bytes on disk** (the pm, 2027-01-01, from a survey of another module store; the survey ran the
  tarball cases and the pm read the code at b50dcde; **severity medium, `unattended`**, owner: lead; **sized by the pm: a patch, the first after 0.46, which it
  does not hold up**). `RegistryClient.get_tarball` (`client.py`) writes what the server sent to `dest` and checks nothing, and it is the call just-dna-lite installs
  with. An archive with one parquet changed, and one with a parquet missing, were both accepted. The store reader behind the same method does verify (0.41). Build:
  1. Verify the archive before `dest` is written: unpack it to a temporary folder and run `verify_manifest`, `IntegrityError` otherwise, nothing left at `dest`. An
     artifact file the manifest names and the archive lacks refuses; a log or an input may be missing, and the provenance document is never packed (`bundle.py`).
     A member whose path leaves the folder refuses, as in `download`. An archive's `dest` stays the same bytes as sent.
  2. Keep it working for a client made with `check_version=False`: just-dna-lite installs older formats that way. Hold an older published manifest in a test.
  3. `download` writes to a sibling temporary folder and moves it in only once verified; today a refused download leaves its files in `dest`.
  4. The server refuses to pack a version whose artifact file its storage has lost, where `pack_version` now skips it in silence, as `store.py` already refuses.
  5. Tests that change and drop a parquet on both calls, `docs/CLIENT.md`, and the **Client surface** line: both calls can now raise `IntegrityError` where the first raised none.
  6. **A file under a manifest field newer than the client is not damage** (the pm, 2027-01-01, on reading 908ea74). The installed model ignores a field it does not know,
     so `newest_readable` in just-dna-lite takes such a version, and `verify_archive` then refuses its archive for a file it cannot name. Format 0.6 added `derived` and
     `readme` in just that way. Take the names and hashes from the stored JSON (any entry with a `name` and a `sha256`), so such a file is checked, not refused. Before the release,
     since a published client keeps the rule.
  **All six parts built by the lead, 2027-01-01** (908ea74, and 8483788 for part 6, both read by the pm; branch `0.46.1`; not released). Also decided there: a file the manifest does not name is refused, and a lost
  parquet answers `500 artifact_file_missing`, not counted as a download. **ETA: right after 0.46.**
  This catches a damaged or incomplete transfer and a file changed in storage. It does not catch a party that rewrites the manifest too: production does not sign.
- **The card says a module carries its own model** (the pm, 2027-01-02, from the daily roadmap-check; severity low, **`unattended`**, owner: lead; **sized by the
  pm: a minor**, one response field, in the next minor after 0.46 and never a reason to cut one). Two published modules author `model_terms.csv`, a table of
  coefficients that gives the probability of a trait: `skin_looks` 0.5.4 on production, and `test-sheep/test_hirisplex_0_48_66` on the polygon, which has no
  `variants.csv`, so its card reads `variant_count: 0` with every `facts` flag false and looks empty. Build: a presence flag `trait_model` on `FactTablesInfo`, true
  when `artifact.files` names `model_terms.parquet`, with the console card and the search filter of 0.46's item 6, and the same fill for versions already published.
  Presence only: no coefficient, and no count. Done means: both modules above answer `true` and are found by the filter, and a module with only a `pgs.csv` answers `false`.
  Rejected: showing the `scoring` block, which holds zeros for both.
- **A yank says why** (the pm, 2027-01-01, from the same survey; severity low; owner: lead; a minor: one nullable column, an optional request field, and the field on the
  version list, `lookup_by_digests`, the store's index, the SDK and the console, shown as the publisher's words). `YankRequest` holds only `yanked`, so an app that
  warns about a withdrawn version has no reason to give. **`waits until`** an app shows such a warning: just-dna-lite's own list names it as a next step and
  has not built it (`grep -rn yanked ../just-dna-lite/just-dna-pipelines/src ../just-dna-lite/webui/src`, no hit for a warning today), or a publisher asks for it.
- **S51: production lets an organisation claim a `test-` namespace** (just-module-creator, 2026-12-29; reproduced in process at 7c53945; owner:
  lead; severity low; **`unattended`**, a minor by the triage table: a new request field and a client argument, so the next minor
  unless the lead sizes it otherwise). `create_org_namespace` (`api/routers/orgs.py`) never asks `test_data_refusal`, where `claim`, both
  renames, the publish and `issue-key` do. Build:
  1. The block of `claim` in `create_org_namespace`, `allow_test_data` on its body, `warnings` in its answer, and
     `RegistryClient.create_org_namespace(..., allow_test_data=False)`; `docs/API-REFERENCE.md`, `docs/CLIENT.md` and the parity row with them.
  2. Decide the same for a **handle**: `POST /orgs` accepts `test-org` (reproduced), and `POST /auth/register` asks nothing either (by reading),
     while an account rename to a `test-` handle is refused.
  3. `registry-client claim-namespace` has no `--allow-test-data`, though the refusal it prints says to resend with it.
  4. A test that walks every route able to create a namespace on a production app and finds each one refusing, so a new door cannot skip the rule.
  **Built by the lead, 2026-12-29, all four parts** (afb5e96, branch `0.46`; not released), and at `registry issue-key` for a new account and
  `registry create-org`, which asked nothing either.
  **Sized by the pm, 2026-12-29: 0.46, all four parts.** Part 2 is decided: a handle gets the same rule at `POST /orgs` and
  `POST /auth/register`, refused by default on production and accepted with `allow_test_data`, since a rename and `issue-key` already
  refuse one. The test in part 4 covers the doors that create a handle too. It does not wait on upstream: if their 0.16 has no cut date
  by 2027-01-10, this ships as 0.46 with whatever else of ours is ready, and *adopting upstream 0.16* becomes 0.47. **ETA 2027-01-10 at
  the latest for that choice**.
- ✅ **`/check?acmg=true` prints this server's folder where the ACMG lane is missing** (**done in 0.43.6, residuals: none**; found by the lead, 2026-12-24, on a test app;
  owner: lead; severity low; **`unattended`**, a patch). `_acmg_check` passes upstream's `no_reference` sentence through as it is, and it
  names the absolute snapshot path. Both boxes hold the lane, so neither says it today. Put every warning of the `/check` passes in
  `services/enrich.py` through `PathScrubber`, as `lane_checks` does, with a test that reads the rendered body.
- **0.39's D3 residuals** (the pm, 2026-12-23, from the re-check behind `INTEGRATION_LEDGER.md`'s "0.39 under D3";
  owner: lead; **done in 95b58e2 on branch `0.43`, residuals: none**: V23 stays fixed wording, `upgrade.py`'s inline
  import is the enricher exception; its suite is green). Four small things, none of them a consumer break:
  1. **V43:** `docs/API-REFERENCE.md`'s "Normative for" header (lines 7 to 9) still names none of `source`,
     `rsid_live_asked`, `consider`, `starting_here` or `service_error`. 0c9f32b changed only the table.
  2. **V17/V23:** add a test for `clin_sig_skip_note`'s `unusable_snapshot` branch. It shipped as fixed wording, not the
     proposed field, and the two causes it covers still read alike. Say in the item whether that is the decision.
  3. **V51:** `tests/test_specfiles.py:709` skips where the format sibling's examples are not checked out, which
     includes the release box. Either make it run there or say why not.
  4. **`INTEGRATION_0_39.md`:** it is the baseline (D7), and its gap sentences still read as open. Add one line at the
     top pointing at `INTEGRATION_0_40.md` to `0_42.md` for what has shipped since.
  Also seen in passing: `services/upgrade.py:596` imports `LINKS_WITHOUT_A_RELEASE` inside a function. If that is not
  the enricher lazy-import exception, move it to the top level.

- **duckdb 2, as its own step** (owner: lead; severity low; capped at `duckdb<2` in 0.40.1, 2026-12-23; **ETA 2027-01-08**, one night of its own, nothing upstream blocks it, ETA from the lead, roadmap-check 2026-12-25). The first
  reason for the cap is gone: enricher 0.12.3 runs on 2.x (upstream RM629), and it is our floor. What is left is that
  duckdb 1.x cannot open a database file 2.x wrote, and both servers read one cache folder. **State: `waits until`
  both servers run one release that locks 2.x**, moved in one night: lift the cap, relock, deploy both, and only then
  build a lane (`warm-caches --apply`). A rollback to 1.x after that needs the lanes rebuilt.
- **Integration ledger 2026-12-21, the patches** (`docs/INTEGRATION_LEDGER.md`, ids from
  `docs/integration-ledger/verified.md`, which holds each gap's evidence and fix; the pm, D3; owner: lead;
  **`unattended`, the two high ones first**). Every patch-sized confirmed gap, in as many patches as the lead likes:
  **Shipped:** V1, V3 and V5's `warm-caches` half in 0.39.1; V6, V7, V14, V16 to V18, V21 to V23, V25, V27, V29, V32,
  V36 to V39, V44, V52, V55 and V57 in 0.39.2. **V20 moved to the minor** (the lead, 2026-12-22): a successful import answers
  the manifest alone, whose warnings are the compiler's, so telling the uploader needs a new response field. V28, V30,
  V31, V33 to V35, V40 to V43, V45 to V47, V49, V51 and V56 in 0.39.3. Nothing left. The list as filed:
  **V3** (high, live: `_cpic` gets `sequences=`), **V1** (high: an offline `unreachable_rsids` is an unreadable lane to
  repair, never a re-run; the model doc, the hint, the `/check` note, the CLI, two reference docs and the test that
  pins the old premise); then V6, V7, V14, V16, V17, V18, V20, V21; then the low ones, V22, V23, V25, V27 to V47 (V26
  stays as decided in 0.35 unless the lead reopens it), V49, V51, V52; and V55 (medium), V56, V57, added after the
  read. V53's half of ours (the sequence source handed to an offline `/hint/variant`) is **built in 0.40.1** on enricher
  0.12.3 (their RM623). Done when each id is built or answered in the
  ledger's table.
- **The rsID index on both boxes: done 2026-12-23** (V26's other half). Built in 6 minutes on whale, read by both. Before
  and after: a snapshot-only rsID lookup 17 s and 0.9 s, the release suite 97 and 25 minutes. It pins the Ensembl core,
  so it is rebuilt after an Ensembl pull (`warm-caches --lane ensembl_rsid_index --apply`, from 0.40).
- **U1 and U2 settled 2026-12-23**, read off every latest version on both boxes (33 and 64 modules). U1: one stored
  `overrides.csv`, no subject ending `:None`. U2: HLA names stand only in gene and prose columns; no haplotype or
  diplotype table names an HLA allele, so no box needs `ipd_imgt_hla`.
- **Integration ledger 2026-12-21, the minor: built on branch 0.40** (2026-12-23; owner: lead): V2, V4, V5, V8 to V13,
  V15, V19, V20, V24 and V50, with `docs/INTEGRATION_0_40.md`. Published on PyPI as 0.40.0 and deployed (both boxes run 0.43.8 as of 2026-12-25, roadmap-check). V48
  `waits until` the first published module binds a score (the *Fill a bound score's terms* item's query).
- **The Atlas half of the variant-impact check: canceled** (from V19; the lead, 2026-12-23). `/check?variant_impact=` names the
  variants too close to `impact_threshold`, and upstream can ask the Atlas about each. **The answer never comes back**: on a
  score its `_refine` appends the variant to `refined` and drops the number (`alphagenome_check.py`, enricher 0.13.0), so
  neither the result nor its own CLI says which side of the threshold the variant is on. Ours would have held the one
  enrichment permit for paced calls to return a count, for a case that is rare (2,001 of 41,474 score values are an
  interval, the widest 0.0007 PHRED). The gap goes upstream; reopen when a refined variant carries its score.
  **Reopened and built on branch `0.44`, 2026-12-24** (upstream RM658).
- **Integration ledger 2026-12-21, box checks** (owner: lead; **`unattended`**, read-only on both boxes): U1, a
  catalog query for stored `overrides.csv` `suppress` keys ending `:None`; U2, the HLA allele names in the haplotype
  and diplotype tables of the HLA-gene modules (if any, `ipd_imgt_hla` is built on whale); V5's cause, read from the
  2026-12-21 `warm-caches` run log. Each answer goes into the ledger's table. **Done** (the lead, 2026-12-25): U1 and U2 ran; V5 settled, its `warm-caches` half in 0.39.1, its `/caches` half in 0.40.

- **Integration notes for our own consumers: written** (`docs/DECISIONS.md` D4, D7): `docs/INTEGRATION_0_36.md` and
  `docs/INTEGRATION_0_37.md` on 2026-12-23, 0.39's (the baseline) with its release, 0.40's on its branch. From here on
  the note is part of every release that moves the client contract or adopts an even upstream minor.

- ✅ **Say which check records this server's run wrote** (**built on branch 0.42, 2026-12-23**, as `written_here`; E11's second half, the pm, 2026-12-20; **severity medium**, owner:
  lead; a minor). After the 0.38.8 patch every record reads as the publisher's word, ours included, because `producer`
  and `checked_at` are the uploader's to set. Upstream took S227 as **RM613**, sized into their 0.13 as candidate 4:
  `EnrichmentResult` returns the records this run wrote, skip or not. We then state that per record in a
  registry-owned field, outside the compiled bytes, in the registry minor that adopts 0.13. **State: `waits until`
  RM613 ships**: `grep -c '^## RM613 ' ../just-dna-format/docs/ROADMAP_HISTORY.md` turns 1 when their item closes
  (run 2026-12-21: 0; anchor, the same grep for `RM575`, shipped in 0.12.0: 1); that it is on PyPI is read from their
  release. **Rejected (the pm, 2026-12-21): building now on upstream's probe** (set the uploaded `verification.json`
  aside, `enrich()`, keep what it wrote, restore, `record_verification` with our records). Correspondence ran it on
  five module shapes offline and it held (fbb695d), but it is a workaround for an item upstream has accepted, it adds
  a second proof of work to every publish, and it rests on `enrich()` writing a record for every check it puts, which
  nothing upstream pins; our publish path and an online run are unrun. The patch already stops the false claim
  meanwhile, so waiting costs one release of unmarked records and no wrong ones.

- **Importing `api/app.py` builds an app against the working copy's own `data/registry.db`** (found by correspondence
  2026-12-19 on whale; **severity low, unattended**, owner: lead; a patch). `app = create_app()` at module level
  (`api/app.py:237`) runs `connect` + `init_db` on the default `db_path` at import, and `tests/conftest.py` imports the
  module, so every test process creates or migrates the clone's `data/registry.db` before any fixture runs. Fired
  2026-12-19: four shards started together in one fresh clone, three died at collection with `sqlite3.OperationalError:
  database is locked` from `init_db`'s `executescript` (exit 4), the fourth green. `registry serve` is one process, so
  production meets it only as a fresh catalog opened by two processes at once. Shape is the lead's: `uvicorn.run(
  "...api.app:create_app", factory=True)` (`cli.py:243`) and no module-level app would end it, but ROADMAP's
  `uv run uvicorn just_dna_registry.api.app:app` line documents the name. Workaround meanwhile: start shards apart.
  **Done in 0.38.7**: no module-level app, `serve` hands uvicorn the factory, a test imports the module in a fresh
  process and finds no catalog created.

- ✅ **The lane answers serve the lane's licence as `licence`, beside `terms`** (**built on branch 0.44, 2026-12-24**; proposed by S43, just-module-creator,
  2026-12-19; **severity medium, unattended**, owner: lead; filed by correspondence; a minor, not sized by the pm yet).
  **State: `waits until` upstream ships a lane-to-licence field (their RM583, from our S219: sized by their pm 2026-12-20 (`0522ac3f`) as candidate 1, a `CacheLane` field holding licence keys beside `terms`, in the even minor after 0.12).** `terms` on
  `GET /lanes/{lane}` and `POST /lanes/{lane}/{table}` is upstream's `CacheLane.terms`, the declared-use gate, so it is
  `null` on twelve lanes, CC BY MITOMAP among them (0.38.6 says so in the schema; no value moved). Nothing upstream
  joins every lane to its `SourceTerms` today: `release_lanes` covers six of the twelve and `release.json`'s `license`
  four, so a map kept here would be a guess. When the field ships: `licence` on both routes from it, a list where a
  lane has several (`mitomap_miss`), upstream's reason where there is none, `null` meaning "none stated"; the
  renderer and `registry-client lane` print it. Done means: MITOMAP's answers carry CC-BY-3.0 with its attribution,
  `acmg`'s carry upstream's reason, and `terms` is unchanged. `Client surface:` unchanged (a new response field).

- ✅ **A lane table with no `chrom` column answers `start` alone** (**merged into 0.41, 2026-12-23**; proposed by S44, just-module-creator, 2026-12-19;
  **severity low, unattended**, owner: lead; filed by correspondence; **sized by the pm 2026-12-23: into 0.41 before its cut**, additive (one
  more accepted key, no call breaks), named in `INTEGRATION_0_41.md`'s "what changed since the preview" (D8)). 0.38.6 stopped
  listing `start` on such a table, since `lookup` refused it alone (`position_needs_both`) and refused `chrom` beside
  it (`unknown_key`). MITOMAP's `mmutation` and `rtmutation` are the two today: upstream keys them on `start` with no
  contig because every row is chrMT by construction (`mitomap.py` ~326, the comment on the join). The more complete
  behaviour: `position_needs_both` applies only where the table has a `chrom` column; on one without, `start` is a key
  of its own, listed again, and `chrom` stays an `unknown_key` there. Read the absence off the table's columns, never
  off a list of single-contig lanes kept here. Done means: a lookup with `start: [3243]` on `mitomap-mmutation`
  returns MITOMAP's m.3243 rows, the listing offers `start` there again, and a table with `chrom` still refuses
  `start` alone. `Client surface:` unchanged.

- **Fill a bound score's terms** (split from 0.39's D3 by the pm, 2026-12-16; severity low, a minor, owner: lead).
  **State: `waits until` an author asks for it, or a published module binds a score.** The asking half:
  `grep -c -E 'catalog_score_terms|bound score' docs/CONSUMER_SUGGESTIONS.md docs/CONSUMER_SUGGESTIONS_HISTORY.md`
  gave 0 and 0 (run 2026-12-16). The published half is a manifest whose `scoring.bound_models` is non-empty (a `scoring` block alone is
  not it: an authored `model_terms.csv` writes one too; 0 of 41 bind a score, 2027-01-02), which only 0.12 writes, so it can be read once 0.39 is deployed; that day 6 of production's 27 modules carried a `pgs.csv`, the ones that could
  bind one. **Shape: `/derived` fills, the author uploads.** The caller sends the spec with `offline=false`, our gate
  lets it through only when every error carries upstream's phrase `needs catalog_score_terms.csv rows`, the terms pass
  runs, the spec is validated again, and the table goes back to the author. Publish and `/check` keep refusing, so
  no publish waits on a download. It needs three things: the caller's `offline` reaching that pass (`enrich` follows
  `REGISTRY_ENRICH_OFFLINE` there today), a charge for the PGS Catalog in the ledger, and a size limit, which is
  0.39's own cap until upstream's RM574 ships. Match the phrase, never the rest of the sentence, and move to the code
  once their RM378 ships one.

- ✅ **A draft's report carries the drafter's `withheld`, and says the run consulted no live source** (**built on branch 0.39, 2026-12-16**; proposed by
  S40, just-module-creator, 2026-12-15; **severity low, unattended**, owner: lead; filed by triage; **sized by the pm
  2026-12-16: a minor, in 0.39, see the end of this item**). `services/drafting._pack` passes `warnings` through and never reads `withheld`, though the CIViC,
  PubMind, STRchive and MITOMAP results carry one (MITOMAP also `withheld_brackets`); a remote CIViC draft of VHL
  held back 138 CAID-only rows that the report names only inside upstream's sentence, whose remedy ("re-run online")
  the remote caller cannot take. Two pieces, one minor: (1) `withheld` in `draft-report.json` as the drafter returns
  it, keyed by upstream's reason vocabulary, `null` for a drafter that keeps no such account (ClinVar, ClinPGx, CPIC),
  and printed by `registry-client draft`; (2) `offline: true` in the report, and, when a withheld reason upstream
  documents as "not consulted" (`caid_unresolved`, `anchor_base_unreadable` today) is nonzero, a fixed `next_step`
  sentence sending the caller to a local online run. Read by member, never by the warning's wording. **Declined**:
  consulting the ClinGen Allele Registry from `/drafts`: the drafter builds its own `ClingenAlleleClient` and
  `LookupClients.CLIENT_FIELDS` has no field for it, so it would egress unpaced per request (the reason CPIC drafts
  offline here). Done means: a CIViC draft test returning a real `CivicDraftResult` with a nonzero `caid_unresolved`
  shows the count under `withheld` and the sentence in `next_step`, and a ClinVar draft shows `withheld: null`.
  Sizing: **minor** (new response fields). `Client surface:` unchanged.

  **The pm's sizing (2026-12-16), read against enricher 0.11.0 and upstream's 0.12 cut (`f98c7a87`), whose drafters
  leave every `withheld` account as it was.** It rides in the 0.12 adoption: the same renderer and report are open then
  for the drafters' new warnings, and nothing waits on it alone. Three corrections to the pieces above. **The sentence
  is keyed on `caid_unresolved` only**: `anchor_base_unreadable` is counted only after the registry has answered, and
  this route's client is built offline and answers `skipped_offline` before any request, so here it is always zero; a
  trigger on it would be dead code. **`withheld_brackets` stays its own key**, beside `withheld`, never merged into it:
  upstream keeps it apart because it answers how much of the increment is undocumented, not why a row was not written.
  **The sentence is added to `next_step`, never in place of it**, since a draft with withheld rows still has cells to
  curate, and it appears on a dry run too. The renderer prints nonzero reasons only; the JSON carries the zeros, which
  upstream sets on purpose as measured zeros.

- ✅ **A sweep's revert survives the re-runs that finish it** (**shipped in 0.38.3, published and deployed to both
  servers 2026-12-14**, a336c86; **severity medium, unattended**, owner: lead or triage,
  on main as a patch; reported by the lead 2026-12-13, 649757636, the second time; **sized by the pm 2026-12-14: a
  patch, no client surface**). The person's practice is one catalog-wide `upgrade --apply` per box, last in order, so
  it stays revertible under `REGISTRY_RUN_KEEP=2`. A module that fails on a transient error is then re-run alone, and
  each re-run is a revertible run of its own: two of them pushed 0.38.0's production sweep out of the kept pair and
  pruned it, so the one run the practice exists to keep revertible was the one lost. Raising the count is no fix: any
  N fails at N re-runs, and the operator cannot see the horizon move. The more complete behaviour: `plan_prune` keeps
  whole every revertible run from the newest catalog-wide `upgrade --apply` onward, beside the newest N, so revert
  still goes newest first through the re-runs into the sweep and nothing kept is stranded. Catalog-wide is a fact the
  run records about itself (a field `upgrade` writes when no module was selected, rather than re-parsing the
  `invocation` string), never a flag the operator has to remember. Done means: a test
  runs a catalog-wide apply, then three single-module re-runs, with keep 2, and `revert-run` walks all four back to
  the byte; the next catalog-wide apply releases the older sweep to the ordinary count.

- ✅ **`upgrade --dry-run` predicts the publish, or says which gates it did not run** (**shipped in 0.37.0, published
  2026-12-10**, 21621ca; **severity medium, unattended**, owner: lead; filed by the lead from its 2026-12-07 retro, 648878852; **sized by the pm 2026-12-10: the next
  registry minor, whichever is cut first, both halves; it does not wait on upstream 0.11**). The dry run plans only
  (`prepare_version_upgrade`): it never re-derives and never runs the strict compile, so on 2026-12-06 it read 24 of
  24 clean on production, and the offline re-derive the next day refused cardio and pathogenic at compile. That
  breaks *a read-only pre-flight must predict the operation it precedes* (CLAUDE.md, Deployment modes), and it cost
  a veto on desk #621. Two halves, the more complete behaviour taken:
  1. **Every dry run says per module which gates it did not run** (re-derive, strict compile), in the item's head and
     the summary, so "would upgrade" cannot be read as "publishes". A plan-only line says *planned*, never *clean*.
  2. **`--dry-run --compile` runs both gates and keeps the result**: the re-derived spec, refused or passing, goes
     through `services/held.py`, so the `--apply` after it reuses it under the same rules a held spec already
     follows (same snapshot release, an enricher `needs_rederive` does not move) and spends nothing twice. *A gate
     placed after an expensive step keeps that step's result.* Offline this costs minutes (the three ClinVar-scale
     modules took 22 min on whale, 2026-12-07), which is why it is now affordable as the rehearsal; under `--online`
     it spends the egress the apply would have, once.
  Not a default change: plain `--dry-run` stays the cheap plan. Done means: on a catalog with a module that refuses
  at strict compile, `--dry-run --compile` reports it held with the compiler's findings, and the `--apply` that
  follows re-derives nothing for it (a test counts the enrich calls).

- ✅ **A lane lookup's answer carries its lane's terms** (**shipped in 0.32.0, published 2026-11-16**; proposed by S29, just-module-creator, 2026-11-12;
  **decided by the pm 2026-11-12: in 0.31**, riding the catalog's minor, or 0.32 if 0.31 is cut first;
  **0.31.0 was cut 2026-11-13 without it, so 0.32**; **built 2026-11-13 on branch `0.32` (5e55a19)**. It
  completes 0.30's requirement 2: a keyed read is allowed, and saying the lane's terms beside it is what
  lets a caller honour them). `POST /lanes/{lane}/{table}` answers `pharmvar`, `pubmind`, `mane` and
  `acmg` rows with nothing saying that their terms forbid passing the snapshot on. An agent then leans a
  module on NC-ND rows without knowing it. The ruling that a keyed read is a derivative stands (0.30,
  requirement 2). This would only put the lane's terms in the answer: an optional `terms` field, or
  upstream's licence fields from `CACHE_LANES`, never a sentence of ours. Sizing: **minor** (a new response
  field, `LaneRows` and the console's types, a client docstring). Severity: low; the consumer can read
  `GET /caches` meanwhile.
- ✅ **An instance says up front which live legs it runs** (**shipped in 0.32.0, published 2026-11-16**; proposed by S30, just-module-creator, 2026-11-12;
  **decided by the pm 2026-11-12: in 0.31**, with the item above, **so 0.32 as well**; **built on branch `0.32` (c353fc9)**. It completes 0.30's requirement 5:
  `GET /caches` already says per lane how it is proxied, and a source the operator closed is part of that
  answer). Since the fix in `dac4ccf`, a caller's `offline=false` reaches every
  live pass, except where the operator kept a source closed (`REGISTRY_HINT_ALLOW_GNOMAD`,
  `REGISTRY_PROXY_ALPHAGENOME`). The skip detail names that switch, but a client learns about it only
  after spending a run. Exposing the two switches on `GET /caches` would let a client tell beforehand.
  Sizing: **minor** (a response field). Severity: low.

- ✅ **`whoami` says which namespaces the caller may publish to, and which orgs it is in** (**shipped in 0.32.0, published 2026-11-16**; proposed by S31,
  just-module-creator, 2026-11-13; **decided by the pm 2026-11-13: in 0.32**; **built on branch `0.32` (724c103)**, with the two items above: a third
  additive answer to the same consumer, at the same grain, and none of the three moves a field a caller
  already reads. The consumer's shape as proposed, on the caller's own account only, and no new route: the
  `orgs` field is what lets a caller list its orgs). `WhoAmI.namespaces` and the key-issuing
  response list the ownership grant only (`namespaces_for_account`), so a namespace an org owns and a
  membership of somebody else's namespace are invisible, though `effective_role()` lets the caller publish
  there. No route lists the caller's orgs (`GET /orgs/{org}/members` needs the name first). The open note
  from 0.18.2 beside `effective_role` in `api/deps.py` is this item. The consumer's shape, additive so
  `namespaces` keeps its meaning: `member_of: [{namespace, role, via: "member" | "org:<name>"}]` and
  `orgs: [{org, role}]`. Sizing: **minor** (new response fields on `WhoAmI` and the key response, the
  console's types, the client docstring). Severity: low; authorization is right, only the report is short.

- ✅ **`/variants?key=` folds the spellings a reader pastes, and says when a key matched nothing** (**shipped in 0.32.0, published 2026-11-16**; **built on branch `0.32`, ce1f2fe**, all four pieces; proposed by S32,
  just-module-creator, 2026-11-14; **decided by the pm 2026-11-14: all four pieces in 0.32**, which is built,
  unstamped, and waiting on its cut (desk #298) anyway. The patch pieces ride the minor rather than a 0.31.x of
  their own, since 0.32 carries the same route's first minor after it; if 0.32 is cut before they land, the
  folding and the quoting go out as 0.32.1 and the two fields in 0.33). The lookup is an exact
  `claim_aliases.alias = ?`, so `RS429358`, `chr19:44908684:T:C` and `19-44908684-T-C` answer `claims: []` beside
  the 14 claims `rs429358` finds, though the route says "by any spelling of it". Two sizes. **Patch**: fold the
  query onto the stored alias forms before the lookup (rsID case, a leading `chr`, `-` as the separator), never
  a strand or build guess. **Minor**: a sibling field saying whether the key matched any stored spelling, since
  "unknown key" and "no module speaks about it" both render as an empty list (CLAUDE.md: a value two opposite
  histories produce needs a sibling). Riding with it: **minor**, a haplotype claim carries the haplotype's
  name (the projector's `haplotypes.parquet` branch drops it, so two rows sharing an allele project as
  byte-identical claims); **patch**, `RegistryClient.gene_claims` quotes `symbol` into the path. Severity: low
  to medium; an empty answer is read as "no module says anything", which is false.

- ✅ **`curated` counts only reviews from outside the namespace** (**shipped in 0.32.0, published 2026-11-16**; proposed by S33, just-module-creator,
  2026-11-14; **decided by the pm 2026-11-14: the second candidate, in 0.32**. Count only reviewers outside the
  namespace toward `curated`, the group and `catalog_stats`; keep accepting the review and the highlight. It
  enforces the person's own 0.8.0 rule rather than making a new one, it corrects self-highlights already stored
  with no migration, and a self-review stays readable as information. "Outside" is read through
  `effective_role` at the time of reading (org cascade and site admin included), never a list kept here. The star
  stays as it is: lower stakes, and no rule says it must come from outside. 0.32 is unstamped and waits on desk
  #298; if it is cut first, this is 0.33). The 0.8.0 design chose owner highlighting over a namespace role
  because "self-curation isn't a trust signal; curation must come from outside" (the owner's call then), but
  nothing enforces the outside: an owner reviews their own version, highlights that review, and the card,
  `?group=curated` and `catalog_stats` read `curated: true`. Two candidates: refuse
  `PUT .../reviews/{reviewer}/highlight` (and perhaps the review) when the reviewer holds `curate` on the
  namespace; or keep accepting it and count only outside reviewers toward `curated` and the group, which also
  corrects any self-highlight already stored. API-REFERENCE §29 states the rule either way. An owner's star on
  their own module is the same question at lower stakes. Sizing: **minor** either way (a new refusal, or a
  field's meaning narrowed to what its docs already say). Severity: medium; it is the catalog's trust signal.

- ✅ **A highlighted critique still reads `curated`** (**shipped in 0.32.0, published 2026-11-16**; **built on branch `0.32`, 52ebf93**; proposed by just-module-creator, 2026-11-15, as a
  corroboration on S33, answered beside it in the history file; **decided by the pm 2026-11-15: the second
  candidate, in 0.32 beside S33**. `curated`, `?group=curated` and `catalog_stats` count a highlight only when
  its review is an outsider's **and** its verdict is `verified`; a review with no verdict (a rating alone) does
  not count, since a rating asserts nothing was checked. A highlighted `concerns` or `rejected` review is still
  accepted and stays in the review list, which is the honest owner pinning a critique. The group's description
  says `verified`. It narrows the flag to what the 0.8.0 design meant (the highlight as an accepted answer), and
  nothing stored moves: neither server held a curated module on 2026-11-15 (`?group=curated` answered `total: 0`
  on both). If 0.32 is cut first, this is 0.33). S33's fix counts a
  highlight only from a reviewer outside the namespace, and nothing reads the verdict: on branch `0.32`
  `review_summary` sums `highlighted = 1` over outside reviewers, and the group's description is "Has an
  owner-highlighted review/audit". So an outsider's `rejected` audit, highlighted by an honest owner pinning the
  critique, lists the module under `?group=curated`, reads `curated: true` and counts in `catalog_stats`. The
  0.8.0 design modelled the highlight on an accepted answer (the owner marking a good review), so this looks
  unforeseen rather than chosen. Two candidates: the card names the highlighted verdict(s) beside the flag
  (additive), or `curated` counts `verified` highlights only, a `concerns`/`rejected` highlight staying in the
  review list (a narrowing, which must also say what a review with no verdict, a rating alone, counts as).
  Sizing: **minor** either way. Severity: medium, the same trust signal as S33. Rides with S33 in 0.32 if decided
  before the cut, else 0.33.

- ✅ **A compile refusal after a re-derivation keeps the re-derived spec** (**shipped in 0.33.1, published 2026-11-18**; filed by the lead 2026-11-17, a defect
  against CLAUDE.md's "a gate placed after an expensive step keeps that step's result"; **placed by the pm
  2026-11-17: 0.33.1, a patch**; **built on branch `0.33.1`, eac81ad**, not reopening 0.33.0, which is stamped and green. Production's online upgrade
  re-derived cardio, cancer and pathogenic (about 37 h), then the strict compile refused all three
  (`compile_failed`, an upstream placement defect the liaison files), and the re-derived specs went with their
  temporary directory, so the retry after upstream's fix would spend the 37 h again. 0.31.1's `services/held.py`
  keeps a spec only for `rederive_drift_needs_reading`. The fix: keep it on `compile_failed` as well, and let a
  later run compile the kept spec with no re-derivation while the enricher version and the snapshot release it
  was derived under are unchanged; when either moved, re-derive as now and say why. The sweep's line names a kept
  spec and what retries it. No API change. Severity: medium, the cost is a day and a half of upstream requests per
  retry; it must be deployed before the retry, which waits on upstream's fix anyway. Meanwhile the three stay at
  2.0.0 and keep serving. The upstream cause is two defects, RM448 (a second Ensembl insertion read as a
  placement disagreement, so the locus is withheld) and RM449 (an rsID claim placed on an `unplaced` locus),
  both 0.8.x patches upstream (their S158 answer, 2026-11-18). The three were refused before 0.33.1, so their first
  retry after those patches still re-derives once; only refusals from 0.33.1 on are kept.

- ✅ **A lane lookup says which release it read** (**shipped in 0.33.0, published 2026-11-18**; proposed by S34, the just-dna-compiler liaison for its pm's 0.9
  client, 2026-11-16; **decided by the pm 2026-11-16: the candidate whole, in 0.33**; **built on branch `0.33`, e89c0aa**, all of it, the local `revision: null` included. Both lane replies carry
  `release` and `release_unreadable` read exactly as `/caches` reads them, and a remote read resolves the head
  commit once per request, reads every file at `@<sha>` and reports it as `revision`, so one answer never straddles
  a commit. A local reply carries the label and `revision: null` until upstream's pull record keeps the commit (the
  liaison's to ask for). The docs say the label names a release, never the bytes: RM445's stale copy is why. Nothing
  is lost by any of it, so it is no fork). `POST /lanes/{lane}/{table}` and `GET /lanes/{lane}` say
  `served_from` (`local` or `remote:<repo>`) and never which release; only `GET /caches` names a local lane's
  `release`. Candidate: `release` and `release_unreadable` on both replies, read exactly as `/caches` reads them
  (upstream's `lane.release_label`), and `revision` (the Hub commit) when `served_from` is `remote:<repo>`; both
  optional. Two facts the design needs. Remote reads pin nothing today (`services/lanes._remote_files` lists at the
  head, each `hf://` read opens the head again), so a reported revision is honest only if the request resolves the
  head commit once and reads every file at `@<sha>`, which also stops one answer straddling a commit. A local copy
  keeps no revision (the enricher's pull record holds `repo`, `files`, `release_sha256`), so local replies carry a
  label only unless upstream's pull record starts writing the commit. And a label is not a witness for bytes: the
  stale ClinPGx copy that prompted this carried the hub's newer `release.json` over older parquets (RM445), so a
  label would have agreed on both routes. Sizing: **minor** (new optional fields; the client and `lane-rows`
  print them). Severity: low; it is provenance, and nothing gates on it.

- ✅ **An edit to a highlighted review keeps the owner's pin, so a verdict change can raise `curated`** (**shipped in 0.33.0, published 2026-11-18**; proposed by
  S35, just-module-creator, 2026-11-17; **decided by the pm 2026-11-17: the first candidate, in 0.33**; **built on branch `0.33`, a69c05b**. A re-posted
  review whose verdict differs from the stored one clears `highlighted`, in the upsert, so stored rows are covered
  with no migration and the owner re-pins what they have read. A notes-only or rating-only edit keeps the pin: it
  moves nothing `curated` counts, and clearing on every typo fix would make the pin worthless. The second candidate
  loses: it needs two timestamps `reviews` does not keep and reads every stored highlight as undated. API-REFERENCE
  §29 says a verdict change unpins). `Repository.upsert_review`'s `ON CONFLICT` updates
  rating, verdict and notes and leaves `highlighted` alone, so an outside reviewer whose `concerns` review the owner
  pinned re-posts it as `verified` and the card, `?group=curated` and `GET /stats` count it with no act by the owner.
  0.32's verified-only rule (S33's corroboration) is what made the verdict decisive. Two candidates: a changed
  verdict clears `highlighted` (one `CASE` in the upsert, no schema change, covers stored rows; the owner re-pins);
  or `curated` counts a highlight only when newer than the last verdict change (two timestamps `reviews` does not
  keep, so every stored highlight reads as undated). Residue either way: rewritten notes on a highlighted
  `verified` review keep the pin beside text the owner never read; the reporter says notes need not touch it.
  API-REFERENCE states the rule whichever is chosen. Sizing: **minor** (a stored flag an existing route now resets).
  Severity: low; the same trust signal as S33.

- ✅ **A lane lookup compares a key the way upstream's own reader does** (**shipped in 0.35.0**, published 2026-11-28; built 2026-11-27, the lead: `services/lanes._key_clause` reads `lane_compare`, the reply carries `compares`; proposed by S36, the just-dna-compiler
  liaison for its lead's 0.9 work; **decided by the pm 2026-11-18: the first candidate, in the registry release that
  floors upstream at 0.9**, the enricher included, since `KEY_COMPARES` is the enricher's and not the format's (the
  0.x cuts here move all three tiers together); the same coordinated cut that brings remote lane reads through RM430). Why the first:
  every other upstream roster here is read, never copied (`CACHE_LANES`, `DERIVED_PRODUCERS`), and a per-request
  compare would be a second reader of a rule upstream owns; folding by default with neither changes v1 answers on a
  rule of ours. Its only cost is the wait, and nothing waits on it: the reporter's client reads Hugging Face for those
  columns meanwhile. The reply naming the compare it applied per key column ships in the same release, so a short
  answer can be told from an absent one from the first day the compare can differ from exact. `_parquet_rows` (`services/lanes.py`) matches every non-list,
  non-position key column by `cast(pl.String).is_in(...)` over the whole cell, on the local snapshot and the remote
  read alike. Upstream's local readers fold a gene by `gene_key` (CPIC, CIViC, ClinPGx, drug labels) and match members
  of a `;`-joined cell (ClinPGx `gene`, drug labels `genes`), so `cyp2c9` misses `CYP2C9` and `CYP2C9` misses
  `CYP2C9;CYP4F2`, and the reply is short with nothing said. Upstream's `0.9` branch declares the compares as one
  registry, `just_dna_enricher.key_compare.KEY_COMPARES` (lane → table → column → `fold`, `separator`; `0271891f`), not
  on main or PyPI as of 2026-11-18. Three candidates: read `KEY_COMPARES` on the server at the 0.9 floor (one reader,
  as `CACHE_LANES` is read; an old client is answered right unchanged; waits for the coordinated cut); a per-request
  compare per key column, exact by default (lands before 0.9, a second reader of upstream's rule); or fold by default
  with neither (changes what a v1 request returns). Whichever: the reply names the compare it applied per key column,
  so a short answer can be told from an absent one. Meanwhile the reporter's 0.9 client reads Hugging Face for those
  columns (`hub` route); nothing waits on it. Sizing: **minor**. Severity: low.
- ✅ **A range read on the `ensembl` lane: its records in a GRCh38 window** (**shipped in 0.39.0**, marked 2026-12-30; proposed by S37, just-module-creator's
  liaison for its lead's RM148, 2026-11-29; **placed by the pm 2026-11-30: in the registry release that floors
  upstream at 0.12**, since it reads only through upstream's reader, and upstream answered S168 as their RM489, the
  reader `variants_in_region(reference, chrom, start, end, *, limit)` beside `resolver.lookup_loci`, placed in their
  0.12 the same day. Upstream's three open questions (a span bound or `limit` alone, the remote root, rows per ALT)
  are settled at their 0.12 interview, and the route follows their answers rather than deciding them here; it is
  not in the 0.10 adoption. Nothing waits on it meanwhile: the reporter verifies by rsID and has the gene span.
  **Settled at upstream's 0.12 cut, read 2026-12-16 at `f98c7a87`, not yet on PyPI**: `limit` alone, default 10,000,
  with no span bound; a local reference only, so a box without the lane has no answer to give; and one row per
  nucleotide ALT in its trimmed spelling, ordered by start, id, ALT, then ref, with `truncated`. So the maximum span
  below, if the route keeps one, is ours to choose and state, and its row order is upstream's). An author's plugin
  searches the Ensembl snapshot by region or gene, and our only lane route is keyed: for `ensembl`/`homo_sapiens`,
  `KEY_COMPARES` declares `id`, `chrom` and `start`, each compared one value at a time, and keys cap at
  `lane_max_keys` (100), so a window cannot be asked for. The candidate is `POST /lanes/{lane}/{table}/range` taking
  `chrom`, `start` and `end` (1-based, inclusive, GRCh38) and a `limit` under `lane_max_rows`. It answers rows sorted by
  `start` then `id`, with `truncated`, and refuses a span over a stated maximum. Requirement 2 of 0.30 allows it for
  this lane: the ban on enumerating queries covers only a lane whose terms refuse redistribution or are not
  established, and `ensembl` carries no such reason. So the route refuses any lane whose `CACHE_LANES` terms restrict
  it, read from upstream and never from a list of ours, and it reads only through upstream's reader, never ahead of
  it. It also needs a compare spelling in the reply, a `RegistryClient` method and a parity row. Sizing: **minor**
  (a new route and method; the `Client surface:` line stays *unchanged*). Severity: low; the reporter's search waits,
  and nothing is wrong.

- ✅ **A variant-level catalog, with a gene-level facet** (**shipped in 0.31.0, published 2026-11-13**;
  **decided by the person 2026-11-04 in the dream's
  triage, `docs/DREAMS.md` §7: "Yes, and gene-level facet also (should be semi-feasible with enricher)";
  after 0.28**; owner: lead; filed by the pm). Sizing: **minor**, a few weeks. Its design is the lead's
  first step: surveyed, put to a critic, and only the questions that shape it taken to the person.

  **The shape it starts from** (the dream's Opus idea 1). A rebuildable projection of every published
  version's rows (`variant_key`, allele, direction, weight, `clin_sig`, evidence), filled at ingest from
  the stored parquets, so the manifest stays the source of truth and a reindex rebuilds the table.
  `GET /variants/{key}` answers which modules say anything about, say, rs429358, and what they say. Both
  cards carry a cross-module conflict marker where two modules give one allele opposite directions. The
  gene level is the same view per gene: symbols normalised, and position-keyed rows attached to their
  gene through the enricher (HGNC currency, gene loci), snapshot-only on the request path as every proxy
  route is. A `pgs_id` facet comes with it, since modules already carry `pgs.csv`.

  **Survey (2026-11-11, the lead, an Opus subagent; polygon measured, production was down, 502).** Keys:
  `variant_key` is the rsID, else a VRS id, else `chrom:start:ref[:alts]` (format `base.py:472`), so one
  variant can carry two keys across modules; 98.7% of polygon `weights` rows carry `vrs_id` and
  `resolution_loci`, so an alias table resolves them. `weights` has no gene and no pmid (evidence is in
  `studies`, joined by upstream's `study_coordinate_key`); `diplotypes` and `pgs` carry no variant key.
  `weight` is per-module scale (`manifest.weighting`), never comparable. Polygon: 12,128 weights rows, 3,743
  keys, 448 in more than one module; 18 key+genotype pairs with opposite `direction`, **0 once
  `trait_efo_id` must match** (every example crosses traits). Scale: the August mirror's 944k rows load into
  SQLite at ~92 B/row, 0.06 ms per key. No reindex command exists; a backfill must read parquets from storage.
  Upstream's `gene_spans` says a MANE span "is a QUERY HINT, never an attribution", and HGNC is live-only, so
  attaching position-keyed rows to genes "through the enricher" is not available as the dream assumed.

  **Draft design (the lead).** Tables rebuildable from storage: `version_claims` (version, table,
  variant_key, genotype normalised, effect_allele, direction, weight, trait_efo_id, clin_sig,
  stat_significance, authored gene or NULL, study_count), `claim_aliases` (rsid, vrs_id, coordinate → key),
  `version_pgs`; `versions.claims_projected` (NULL not projected, 0 projected-empty: the empty-list trap).
  Sources: `weights` (+`annotations` for gene), `pharm_variants`, `heteroplasmy`, `haplotypes` as membership.
  Filled at publish (parquets already in `out_dir`), so the upgrade sweep inherits it; `registry
  project-claims [--missing|--all]` backfills as a maintenance run through `_storage()`. Routes: `GET
  /variants?key=` (keys contain `:`), `GET /genes/{symbol}/claims`, `?pgs_id=` on `GET /modules`; client
  methods, parity rows, console panels. **Conflict marker**: two latest non-yanked versions of different
  modules, same canonical key, same genotype, same non-null `trait_efo_id`, one `risk` and one `protective`;
  `incomparable` counts the pairs with no or different traits beside it; weight sign and clin_sig never used
  (upstream's `opposed` covers clin_sig). Empty on the polygon today, and that is the honest answer. **Gene
  facet**: authored genes only, with `rows_without_gene`; MANE candidates at most as a labelled "near this
  position" hint. Questions for the person on the desk (each with a default; the build waits on a critic's
  review, not on them).

  **Critic's review (2026-11-11, an Opus pass) and the design as revised.**
  1. *Direction is per allele*: `direction` signs `effect_allele`, `state` signs the genotype (format
     `spec.py:808,839,735`); 8 of the polygon's 18 opposite pairs are one claim seen from opposite alleles.
     The marker orients each claim to one canonical allele first; no `effect_allele`, or one that cannot be
     oriented, is *incomparable*. Older modules carry `state` only (379 of 401 reference rows): derive from it,
     with `significant`/`alt`/`ref`/`unknown`/`contested` *not compared* (upstream's `effective_direction` uses
     the weight sign for `significant`, which this never does).
  2. *Silence is not agreement*: every answer carries pairs compared, incomparable pairs by reason (no trait,
     other trait, no effect allele, no canonical key, other build) and versions in scope not yet projected.
  3. *No verdict on a card*: the marker lives on the variant and gene views only (a card gets a neutral link),
     never sorts, filters or colours; blacklisted (and on production, test) namespaces are not partners; claim
     lists do not inherit the listing's featured-first order.
  4. *Builds and keys*: `genome_build` on every claim and alias; across builds only through the rsID, unjoined
     rows counted; rsID → key is many-to-many (62 polygon rows with `locus_count > 1`); columns read by presence
     (0.7-compiled parquets have no `vrs_id`).
  5. *Per-table shapes*: only `weights` carries direction and weight; `pharm_variants` (string genotype, no
     direction), `heteroplasmy` (ranges, no genotype) and `haplotypes` (`allele`) project as their own kinds and
     never enter the marker. `study_count` is not a column; it would reimplement upstream's private
     `_StudyIndex`, so it is an upstream ask (they already write per-locus study facts into `weights`).
  6. *Same DB, with cascades* (reverses the separate-DB idea): `revert-run` snapshots only the catalog DB,
     cascades cannot cross files, and `versions.id` is reused after a delete, so a separate file goes stale or
     attaches orphans. Keyed by version id, never a namespace string (0.29 renames rewrite `modules` only).
  7. *Projector version* stored per version, compared on `--missing` like `registry upgrade`'s versions.
  8. *Publish never fails over it*: rows computed from `out_dir` before `_COMMIT_LOCK`, inserted after ingest
     in their own `try`; a failure leaves NULL and a response warning.
  9. *Latest non-yanked version per module* is projected (sweeps mint near-identical PATCHes); history on
     demand. Backfill reads only the needed columns (polars over `hf://`), latest first, commit per version.
  10. *Routes*: the listing's visibility rules (blacklist, `group_filters` per instance, S17), a registered rate
     bucket, one key per request, no batch and no genotype parameter: an authoring surface, never a per-person
     annotation service (STRATEGY). `?gene=` and `/genes/{symbol}/claims` derive from one gene source, or the
     narrower one says why.

  **Limits it keeps.** It reports what modules say and never ranks one claim over another
  (`docs/STRATEGY.md`: not a judge of the science). A disagreement shown is a fact about two modules,
  not a verdict on either. Every new route gets a `RegistryClient` method and a parity row in the same
  patch. A gene facet built on `stats.genes` asks "over what?" first (CLAUDE.md, "A manifest flag scoped
  to one file").

- ✅ **Rename an account's handle** (**shipped in 0.28.0, published 2026-11-06**; marked 2026-12-16; **decided by the person 2026-11-04, "load up lead with user rename
  feature if we don't have yet one"; unattended**; owner: lead; filed by the pm). **Who may rename**, the
  person, 2026-11-04: "User themselves" "AND admin": an account renames its own handle, and a site admin
  may rename any account (the one site-admin act beside `merge-accounts`, so it belongs with it in
  `api/routers/admin.py` and `services/accounts.py`); rejected: site-admin only. Nothing changes `accounts.name` today: `PATCH
  /auth/whoami` edits the display name, email, avatar and funding links, and `merge-accounts` folds one
  account into another. Sizing: **minor** (a new route, a `RegistryClient` method, a parity row; no
  status moves), so it is built on the next minor's branch.

  **Facts that shape it.** A published manifest stamps `owner = account.name` (`api/routers/publish.py`).
  That field is registry-owned and outside both `artifact.digest` and `content_signature`, and the
  signature covers the digest only (`sign_digest`), so it can be amended in place as `amend_logo` and
  `amend_readme` already amend stored manifests. The person, 2026-11-04: "Its in meta, meta can be
  amended, its our item". So **a rename amends `owner` on every version the account published**, and the
  `modules.owner` projection agrees with the manifests again after a reindex. `identity.namespace` and
  `canonical_id` are a different matter, so a personal namespace claimed under the handle **does not**
  rename with it, and the response says so. Keys and `versions.published_by` are by account id, so auth
  and RBAC survive the rename.

  **Decided defaults, each reversible, listed for review.** The old handle stays reserved to the same
  account as an alias, for links and for installs holding an older copy of a manifest, so nobody else can
  claim it and inherit the look of those copies (the strategy's
  installers-first rule: an old `owner` must never point at a different person); rejected: releasing it.
  Production refuses a rename into a `test-` handle unless `allow_test_data=true`, as `issue-key` does
  (already the rule at every door, CLAUDE.md "Deployment modes").

  **Plan, reviewed 2026-11-06 (the lead; built on branch `0.28`, about a day).** An `account_aliases`
  table; a name is taken if it is a current name or an alias, checked in one transaction at all four doors
  that mint one (register, org create, `issue-key`, `import-keys`; `issue-key` of an alias names the
  current handle instead of minting a lookalike account), exported and imported with the keys. The rename
  amends every version whose **manifest** `owner` is any of the account's names, never keyed on
  `published_by`, which `registry upgrade` leaves empty on every successor it mints. `_finalize` maps the
  owner it stamps through the aliases, so neither a publish racing the rename nor a later upgrade sweep
  re-mints an old handle; re-running a rename finishes one a storage error interrupted. A JWT session
  stops carrying the handle (it named the publisher until it expired); the name is read per request.
  `?owner=` and the admin route resolve an alias. Routes: `POST /auth/rename` (self, its own rate bucket)
  and `POST /admin/accounts/{account}/rename` (site admin, dry run by default, backup first), each with a
  client method, a parity row and `AccountRename` in the console's types; `registry rename-account` and
  `registry-client account rename`.
  **More defaults, for the person's veto:** a self-service rename refuses once the account holds 3
  aliases (each rename reserves a name forever, so uncapped it hoards handles; a site admin is not capped);
  an org is renamed by a site admin only in this release; a namespace named like the old handle keeps its
  name; `purge-test-data` lists an account renamed into `test-` and deletes its aliases with it.
  Found while planning, filed apart: `merge-accounts` moves `published_by` but leaves the lost account's
  name in `owner` on its manifests; the same amendment fixes it.
  **Built on `0.28` (eb70aca, 2026-11-06).** As planned, with three differences: there were five doors,
  not four (`registry create-org` is one too); the client command is `registry-client rename-account NEW
  [--account OTHER]`, flat like `merge-accounts`, rather than `account rename`; and `AccountRename` is not
  in the console's `types.ts`, because the page reads it nowhere (as with `AccountMerge`). The self route
  costs a `rename` bucket token (5/h) and refunds a dry run and a refusal. Verified: digest, content
  signature and signature unchanged after an amend, and `verify_manifest` passes on the downloaded copy.

- ✅ **`merge-accounts` amends `owner` too** (**shipped in 0.28.0, published 2026-11-06**; marked 2026-12-16; filed by the lead 2026-11-06 while planning the rename;
  `unattended`, after the rename; owner: lead). A merge moves `published_by` to the account kept and leaves
  the lost account's handle in `owner` on every manifest it published, so the cards keep naming an account
  nobody uses. The rename's amendment (`services/accounts.rename_account`'s sweep) is the fix: after the
  merge, amend `owner` from the lost account's handles to the kept one's. Sizing: patch-sized inside the
  0.28 minor, since merge ships in it.

- ✅ **done** (a96e8ac on `release-0.27.x`, in 0.27.1). **Derive `registry upgrade`'s row-model roster from upstream's** (**severity medium, unattended, first of
  the liaison's items**, owner: lead; the liaison's **C4** in `docs/UPSTREAM_COMPILER.md`). `services/upgrade.py`
  `_ROW_MODELS` is hand-kept and already stale on 0.7: it lacks `overrides.csv`, `expression_effects.csv`,
  `clin_sig_concordance.csv` and `clin_sig_authority_calls.csv`, all read by `extra="forbid"` models, so an
  unknown column in one is neither trimmed nor reported blocked and fails the recompile instead, the 0.10
  failure the roster's own comment describes. Derive it from upstream's `_TABLE_KINDS` and `_FACT_TABLES`
  (0.8 adds the public `AUTHORED_NON_KIND_TABLES`), with a denominator floor in the test. Sizing: **patch**.
  About an hour. Format 0.8 adds six more tables (the liaison's M2), which this makes free.

- ✅ **done** (in 0.27.1). **A declared correction reaches only the modules it names** (**severity low, unattended**, owner: lead;
  motivated by the liaison's **C1** in `docs/UPSTREAM_COMPILER.md`, upstream S90 / RM201, shipped in format
  0.7.0). `DeclaredChange` gained `requires`: the manifest paths a module must carry for the change to reach
  it, `()` for every module, `None` for unknown. `services/rebuild.declared_movement` reads `target`, `item`
  and `axis` and never `requires`, so a sweep still over-reaches, bounded at one PATCH per module by the
  convergence rule. Filter by `requires` against the stored manifest, `None` keeping today's behaviour, and
  correct the two CLAUDE.md passages that still call S90 open. Sizing: **patch** (no route, field or status
  moves; a sweep acts on fewer modules). About an hour with tests.

- ✅ **done, narrowed** (in 0.27.1; the bundle stays filled, because the passes here take single clients and an empty bundle would hand each `None`; the docs and the test were the real change). **Let upstream fill the shared lookup bundle** (**severity low, unattended, after the item above**, owner:
  lead; the liaison's **C2**, upstream S92 / RM206, shipped in 0.7.0). `LookupClients.ensure(name, factory)`
  makes every leg's lazy build one locked path and `close()` walks `CLIENT_FIELDS`, so
  `services/enrich.shared_lookup_clients()` constructing all eight eagerly is now redundant, not wrong.
  Hand over an empty shared bundle, keep one test that a leg's client is reused across two calls, and
  rewrite the CLAUDE.md paragraph that describes an upstream which no longer exists. Sizing: **patch**.
  About an hour.

- ✅ **The enricher gets the configured PubMind and CIViC caches** (**done 2026-11-04, 1beb158, in 0.27.1**;
  **severity high**, owner: lead; the liaison's **C7**, upstream RM134 §B / RM170, checked against the code
  2026-11-04). Both `enrich()` calls in `services/enrich.py` pass `ensembl_cache` and `clinvar_cache` only,
  though `configured_caches()` holds `pubmind` and `civic` and the installed `enrich()` takes both. The server
  never runs `export_lane_locations` outside `warm-caches`, so `None` licenses the ambient discovery CLAUDE.md's
  first enrichment rule forbids, and what it finds feeds `published_refutation` and
  `evidence_status_currency` into `verification.json`. Pass both, one test that the configured path is what
  `enrich()` receives. Sizing: **patch**. Half an hour.

- ✅ **`check_identifiers` runs on every module, not only one with `variants.csv`** (**done**: the patch half in 0.27.1, the minor half in 0.28.0; marked 2026-12-16; the PGS leg is paced on one shared gate and not in `UPSTREAMS`, since `/check` charges no upstream; weighed and left so in 0.39) (**severity high,
  unattended**, owner: lead; the liaison's **C8**, upstream RM155 / RM156 / RM163, checked 2026-11-04).
  `services/enrich.py` returns "no variants.csv … nothing to check" before calling it, so `/check` tells a
  PGx-only module there is nothing to check while the installed pass reads every table that carries the
  columns. Two halves, by what they move. **The patch (0.27.x):** drop the early return; pass
  `write=False` (its default merges licence rows into the scratch spec); pass `check_pgs=False`, because its
  PGS Catalog client is outside the shared bundle and `pacing.UPSTREAMS`; and put the pass's `*_not_read`
  lists and "PGS accessions not checked" into the existing `warnings`, so nothing it skipped reads as clean.
  **The minor (0.28):** carry `trait_tables_not_read`, `gene_tables_not_read`, `pgs` and `pgs_not_checked`
  as fields in the API model, the console types and both renderers, and run the PGS leg on a paced client
  registered in `UPSTREAMS`. Rejected: shipping it whole in 0.28, since the wrong answer is live now; and
  dropping the early return without the warnings, which would turn an honest "nothing to check" into a
  silent clean. Two to three hours across both.

- ✅ **done** (on `release-0.27.x`, in 0.27.1). **A setting for the enricher's dataset probes** (**severity medium, unattended**, owner: lead; the liaison's
  **C9**, upstream RM85, checked 2026-11-04). `enrich(verify_datasets=True)` is the default we inherit: every
  run probes ClinVar's live VCF header and the PGS Catalog's `/rest/info` through clients outside the shared
  bundle and the pace ledger. Add `enrich_verify_datasets` beside `enrich_verify_clinsig`, passed through (with
  `release_probes=` where it applies). **Default off**, because an unpaced probe on every `/check` is egress the
  ledger cannot see; the record then says the check was not run, which is the honest state, and an operator
  turns it on. Rejected: default on (today's behaviour), which keeps the unmetered egress. Sizing: **patch**
  (a setting, no route or field). About an hour.

- **Four small corrections, one patch commit each** (**severity low, unattended, with the 0.27.x patches**,
  owner: lead).
  - ✅ done (4ecbffd, main). *The card subtitle is 240 characters, not 120* (noticed by the liaison 2026-11-04):
    `client.py:1066`, `client_cli.py:483`, `api/routers/publish.py:779` and `models/api.py:319` still say
    120 where `services/publish.SHORT_DESCRIPTION_MAX_CHARS` is 240. Minutes; a test that the four read the
    constant's number would keep them true.
  - ✅ done (db072b8, in 0.27.1). *`pacing.py:291-296`* says nothing downstream reports what it spent and names S92; `PacingGate.spent`
    exists since 0.7.0 and the filing was S95 (the liaison's **C6**). Correct the text. **Decided: the meter
    is not reconciled from `spent`**; charging before the call is what lets the ledger refuse, and a second
    count after it would be two ledgers. Rejected: reconciling. Minutes.
  - ✅ done (in 0.27.1). *Strictness can add a finding* (the liaison's **C11**, upstream RM218 with RM141 / RM143): the comments at
    `services/enrich.py` around `would_publish_module_level` and CLAUDE.md's "the dry run grades where the
    publish grades" say strictness changes severity only, and upstream's strict validate now adds an
    aggregate finding of its own. The verdict holds (`_would_publish` also requires `validation.valid`).
    **Decided:** where that strict-only finding is module-level (a recorded wrong build is about the module,
    not a row), `would_publish_module_level` goes `false`, read from the finding's **code**, never its
    sentence; if upstream gives it no code to read, the field stays as it is, the text is corrected, and the
    gap is filed upstream. Rejected: leaving it `true`, which tells an author the module is fine and only rows
    need work. **Upstream's answer (their S129, relayed by the liaison 2026-11-05):** coded errors are their
    RM378, parked after their 0.8.0 cut (their 6934fd3e, 2026-11-05; unparked if the registry needs a refusal the two phrases do not cover), so the match may be permanent; meanwhile the two strict-only refusals carry published, test-pinned fragments
    (their RM377, `docs/COMPILER.md` "The refusals only strict adds"), already in the installed 0.7.2. So the
    flip **matches the frozen fragment now**, as `UNJOINABLE_PHRASE` does: only the build disagreement
    (`whose coordinates the enricher diagnosed as another assembly's`) is module-level; the per-row aggregate
    (`have unresolved genomic positions after resolution`) is not and leaves the field alone. Never widen the
    match past the fragment, and move to the code if RM378 ever ships. About an hour.
  - ✅ done (in 0.27.1). *`gather_pmids` reads `studies.csv` only* (the liaison's **C12**, upstream RM132):
    `revalidate --check-pmids` misses PMIDs in `pharm_variants.csv` and the binning kinds; use upstream's
    `compiler.load_citing_rows` / `table_citations`. About an hour.

- ✅ **done** (C5 on 0.45, 2026-12-26: `/caches` reads upstream's `lane_status`, the wire keeps `partial`, `partial_reason` is new). **Read what upstream made public instead of mirroring it** (**C13 and C15 built, 612b059 and b2ed6db, and folded into 0.32.0 (merged to main at e2e172b, 2026-11-15); C5 no longer waits: S154 shipped in upstream 0.9 (`lane_status(lanes, locations)`), ours since 0.35; **C5 ETA 0.45, 2027-01-05**, ETA from the lead, roadmap-check 2026-12-25**: `caches.lane_status()` takes no per-lane location, so composing it would read the env/default directory, not the configured one; filed by the liaison 2026-11-14) (**severity low, unattended, after the 0.27.x
  patches**, owner: lead; the liaison's **C5**, **C13** and **C15**). `caches.lane_status()` (RM204) does what
  our `lane_status(settings)` loop does, with `occupied` for our `partial`: compose it and keep the
  `declared_use` licence skip and the path scrub, one word for the third state. `GET /caches` can then say what a
  pull costs from `CacheLane.approx_mb` and `provisioning_closure` (RM229). `enrich.collect_subjects` is public
  since RM158, so the mirrored table list at `services/enrich.py:720` goes. Sizing: **patch** unless the
  `GET /caches` cost is a new field, which goes with 0.28. About three hours together.

- ✅ **done** (9f4e114, in 0.28.0; marked 2026-11-14). **Say when the source answered and the allele did not match** (**severity low, unattended, with 0.28**, owner:
  lead; the liaison's **C10**, upstream RM154). `EnrichmentResult.allele_mismatches` (typically a strand flip) is
  read nowhere, and `unresolved_hint` offers three remedies that are all wrong for it. Carry it beside
  `unresolved` and give the hint its fourth case. Sizing: **minor** (a response field). One to two hours.

- ✅ **done** (on `release-0.27.x`, in 0.27.1). **An online run's withheld indel gets the re-run remedy, not the authoring one** (**severity medium,
  unattended, second of the 0.27.x patches after C4**, owner: lead; the liaison's **C16**, upstream RM268 in
  v0.7.3). On an online run, a REST indel whose reference base could not be read is withheld: it lands in
  `unresolved`, and the enricher says why only in a log line this server does not keep (`unanchored_rsids` reaches
  `EnrichmentResult` in 0.8's RM272, M4). `unresolved_hint` checks only `unreachable_rsids`, so this case falls
  through to "provision a fuller snapshot … or author chrom/start", sending a publisher after an outage. The
  patch: on an online run, the third branch also says an indel may have been withheld because the sequence service
  did not answer, and to re-publish once before changing anything; correct `pyproject.toml`'s 0.7.3 comment, which
  says every 0.7.3 change reaches us through existing routes. The structural fix rides M4 in 0.28. Sizing:
  **patch**. Twenty minutes.

- ✅ **`/check` says where a PGx leg's declared use came from** (**shipped in 0.28.0**; marked 2026-12-16; **severity low, unattended, with 0.28**, owner:
  lead; the liaison's **C17**, upstream RM252 / S105 in 0.7.1). With no `declared_use`, the PGx legs read the
  module's own recorded declaration, and `PgxResult.recorded_use` says so; nothing here reads it, and
  `registry-client check` prints `declared_use=unstated` beside a CPIC leg that ran under the recorded one (upstream's
  own S105 symptom, in our renderer). Carry the field in `models/api.py`, `console/src/types.ts` and both
  renderers. Sizing: **minor** (a response field). An hour.

- ~~**Rederive an uploaded `resolution.csv` on `/check`?**~~ (**canceled 2026-12-16, decided by 0.28's rule**: only
  `registry upgrade` re-derives, because an author's uploaded table is theirs, and a `/check` that re-derived would
  predict a publish that does not; **severity low, waits until the 0.27.x patches are
  merged; weigh first**, owner: lead; the liaison's **C18**, upstream RM268 / RM271). An uploaded pre-0.7.3
  `resolution.csv` keeps rows 0.7.3 would now derive differently; `enrich(rederive=True)` re-asks every subject,
  and `EnrichmentResult.rederived` reports what moved. Neither call passes it. Rederiving spends egress on an
  unprovisioned box, so the question is whether it runs snapshot-only (free) or not at all. Two hours once
  weighed.

- ✅ **The ClinVar counts on `stats` say what they count** (**in 0.38.5**; the liaison's **C19**): `clinvar_count`,
  `pathogenic_count` and `benign_count` carry upstream's descriptions in the OpenAPI schema, read off its model.

- ~~**Serve manifests compressed**~~ (the liaison's **C14**, upstream RM138: `carried` makes a manifest 1.84×
  raw, 1.06× gzipped). **Canceled: already true, 2026-11-04.** `api/app.py` adds no GZip middleware, but both
  boxes answer `content-encoding: gzip` with `vary: Accept-Encoding` (their proxy does it). The check, run
  2026-11-04 on both hosts:
  `curl -s -D - -o /dev/null -H 'Accept-Encoding: gzip' 'https://module-registry.just-dna.life/api/v1/modules?per_page=100' | grep -i content-encoding`.
  A deployment without such a proxy would need the middleware; none is known.

- ✅ **`config.py` loads the `.env` above the installed package, not the one where the server runs**
  (**shipped in 0.28.0**, the working directory's `.env` first and the old walk kept as a fallback that the boot log
  names; marked 2026-12-16; motivated by **S27**). The module
  calls a bare `load_dotenv()` at import, and python-dotenv walks up from the calling *file*, so it
  finds whatever `.env` sits above `site-packages/just_dna_registry/`. The 0.18.1 entry above already
  measured the consequence: in a checkout the walk and the working directory agree, and in a container
  they do not, so the enricher (which uses the working directory) and our own settings can read two
  different files. 0.27.1 fixed the same shape in `registry-client`, where it was sending a project's
  commands to whatever server the checkout's `.env` named. The server was left alone on purpose.

  **Why not the same one-line fix here.** `usecwd=True` changes which file a *running deployment*
  loads, and nothing from this repo can see how either box is launched (its working directory, a
  unit file's `EnvironmentFile`, a compose `env_file`). If a box relies on the walk finding the
  checkout's `.env` while it runs from elsewhere, the change silently drops its configuration at the
  next restart, and a server that boots with defaults does not look broken until a rule fires. The
  right fix is `usecwd=True`, or moving the load out of import into `registry serve` and the admin
  CLI's root callback. It lands together with an UPGRADE.md step that checks each box's launch
  directory first. Moving it out of import also stops every `Settings()` in the test suite reading a
  developer's `.env`, which is its own small win.

- **Decouple a large publish from its connection** (**severity medium, open — not scheduled**;
  motivated by **S26**, and **restored**: the 0.4.4 changelog said "Decoupling publish (`202` +
  background compile + poll) is tracked in ROADMAP 0.5", and no roadmap since has carried it). A
  publish holds one HTTP connection across the whole enrich and compile, and a genome-wide ClinVar
  panel takes long enough that a proxy closes it first. The server finishes and indexes the version;
  the client sees `RemoteProtocolError` for a publish that landed. 0.27 makes the retry *safe* (the
  late `409 version_exists`, which also closed an overwrite of the stored bytes) and documents
  *verify before retrying*. Neither stops the false failure, and the panels grow with every ClinVar
  release.

  **State (the pm, 2026-12-16): `waits until` a publish that landed is reported failed after
  `publish(recover_within=)` gave up, or a `/check` hits its 300 s cap on a module somebody needs.** Owner: lead.
  0.28's client recovery answers the false failure for whoever upgrades, and nothing reported since says it falls
  short: `grep -c recover_within docs/CONSUMER_SUGGESTIONS.md docs/CONSUMER_SUGGESTIONS_HISTORY.md` gave 0 and 0
  (run 2026-12-16; the same files' `RemoteProtocolError` hits are S26 itself, so the search does reach archived
  items). That settles the reported half only; a drop nobody reports is counted nowhere. One fact moved the same
  day: the upload limit is 100 MiB on both boxes (the person; tested through the public address, lead notes), so
  specs four times the old 25 MiB are admitted and hold the connection longer (shipped as the default in 0.38.5).
  *Raise `max_upload_bytes`* below rested on a premise that was wrong: our servers have no proxy body cap (corrected
  2026-12-19 from 0.38.5's changelog; the pm wrote otherwise on 2026-12-16). What stays is that the setting never
  exceeds a cap in front where there is one. This item is unchanged by it: the failure S26 describes is the proxy
  closing a long *connection*, not refusing a large *body*.
  The `/check` queue and the online variant tier are `after` this item: one subsystem, built once.

  **Candidates, and what is wrong with the ones that are wrong.**

  - *A job route* (`202` + a job id + polling), which is what the reporter asked for first. It is the
    real fix and a whole subsystem: a jobs table, a runner that outlives a restart, a TTL, an SDK
    method that polls, and a decision on what an abandoned job holds. The `/check` queue bullet below
    is the same subsystem, and the two should be built once.
  - *Make an identical re-publish a `200`*, the reporter's second option. It changes the status a
    client already sees on this route from `409` to `200`, which the legality table sizes as
    **major**, and "identical" needs a definition: `artifact.digest` is not one (it moves between two
    compiles of one spec), so it would have to be `content_signature` plus every non-signature file.
    Out.
  - *Recover in the client* (✅ **shipped in 0.28.0** as `publish(recover_within=)`; what stays open here is the job
    route). On a dropped connection, `publish()` asks the server for the version and
    compares `manifest.inputs[].sha256` with the bytes it sent, which needs no compiler tier because
    those hashes are over raw input bytes. A match returns the manifest as though the response had
    arrived. It is additive (a call that raised now succeeds) and works against any server. It cannot
    tell *still compiling* from *never arrived*, so it needs a bounded wait with a stated deadline
    and has to say which one it gave up on. **The cheapest real improvement**; the job route
    supersedes it rather than competing with it.
  - *Raise `max_upload_bytes`*, from the reporter's closing note. Out, for the standing reason: it
    mirrors the HAProxy body cap, and raising it past the proxy only turns a structured `413` into a
    severed connection. `pathogenic` at 20 of 25 MiB packed is a real warning, and it goes to the
    operator who owns the proxy, not into this setting. **Raised in 0.38.5 after all**: 100 MiB on
    the person's word, 2026-12-16; the proxy was found to have no cap. The next wall for a panel is the 512 MiB an archive may expand to.

- ✅ **Large specs do not add up in memory** (**in 0.38.5**; the correspondence seat's measurement, 2026-12-16: 6.8 GB
  for 199 MB unpacked). Built as a bound on the sum of unpacked bytes in flight (`services/spec_budget.py`), not as
  "one large spec at a time": with a threshold, forty specs just under it are as bad as the case it was for. Measured
  on whale 2026-12-19 (`validate_spec` alone, `/usr/bin/time -v`, the stored 2.0.0 spec): 6.7 GiB peak, 183 s, about
  35 times the unpacked size. So 512 MiB in flight is about 18 GB per box, 36 GB with both of whale's boxes full,
  against 57 GB available: both defaults stay at 512 MiB.

- **Tell a catalog reader that a module's source has published since it was drafted** (**severity
  medium, open — not scheduled**; motivated by **S24**, relayed from just-dna-format's RM85). Enricher
  0.7's `currency.check_dataset_currency` compares each `sources.csv` `dataset` label against the
  release its source publishes now, but it runs at enrich time and tells the **author**. The reader
  who needs it is browsing the catalog months later, and RM85 left the catalog side to us on purpose.
  Sizing when built: **minor** (a new response field, no status or verdict moves).

  **What already reaches a reader, and why it is not the answer.** When a publish enriches, a
  `dataset_currency` record lands in `manifest.verification` and the detail view carries it verbatim
  through `VerificationInfo.checks` (`source`, `release`, `skipped`, `checked_at`). That is the
  enrich-time answer: frozen at publish, so it goes stale by construction, and it is in the
  unverifiable-claim block that is deliberately never a facet. The ask is for a comparison made at
  *read* time, which nothing here does.

  **Candidates, and what is wrong with the ones that are wrong.**

  - *Probe the source on the request path.* Out. The listing and detail routes are anonymous reads on
    the 60/min search budget. A ClinVar probe streams up to 256 KB of the VCF, and the caching-proxy
    rule is that a request path never reaches a remote source to answer a read. Caching the answer
    per source does not fix this, because the first reader after expiry still pays the egress.
  - *An operator-side refresh.* A `registry` command, run on a schedule, asks each member of
    `currency.PROBE_SOURCES` once and stores `(source, current label, checked_at)` in the index. The
    detail view then compares each version's recorded labels against the stored ones. There is no
    egress on a request path and the table is a rebuildable projection. **This is the likely shape.**
    It needs `checked_at` shown beside the verdict, because "current as of the last refresh" is the
    only claim it can make.
  - *The box's own snapshot as a one-way witness.* `lane_status()` already reads each lane's
    `release_label`, so a held ClinVar snapshot names a release at zero cost. A snapshot *newer* than
    a module's recorded label proves `behind`. An *equal* one proves nothing, since the box may be
    stale itself. Usable as a supplement to the refresh, never as its replacement.

  **Rules the build has to keep.**

  - **Reuse the check, never re-derive it.** Call `check_dataset_currency(rows, probes=…)` with
    injected probes that return the stored label. Comparability lives there: `_label_kind` refuses to
    compare a `clinvar_<date>` label against a `clinvar_sha256:…` one, and that answer is
    `no_reference`, not a mismatch. The enricher is the optional tier, so import it lazily in
    `services/`, as the other passes do.
  - **Read `PROBE_SOURCES`, never a list.** The enricher installed here probes ClinVar **and** the PGS
    Catalog (RM163), so S24's "only ClinVar" was already out of date when it arrived. A hand-kept list
    would go stale the same way.
  - **Tri-state, with the reason beside it.** `DatasetCurrency.behind` is `True` / `False` / `None`,
    and every `None` carries `unchecked` ∈ `offline` / `unreachable` / `no_reference` /
    `unsupported`. `None` renders as unknown and never as current, on the page as well as in the
    JSON. The console's check renderer rule applies unchanged.
  - **"Recorded" comes from the stored sidecar, not the manifest.** `manifest.sources` summarizes the
    licensing table without its `dataset` column, so the labels have to be read from the stored
    `licensing.csv` / `sources.csv`. `services/rebuild.py` does the same kind of read for its probes.
    A version stored without the sidecar has no claim to compare, which makes it
    `nothing_to_check`, not current.
  - **A different trust class from `VerificationInfo`.** This verdict is computed here, from our own
    probe, so whether it may filter or sort is a decision in its own right. It must not inherit the
    publisher-claim block's "never a facet" rule by accident, and it must not be merged into that
    block either.
  - **A fourth witness, not a rebuild trigger.** `needs_upgrade` and `rebuild.RebuildVerdict` are
    about the *compiler* moving; this is about the *world* moving. A module behind its source is
    fixed by the author re-drafting from a fresh spec directory (a re-draft appends beside the
    superseded rows, so an in-place one makes things worse), never by `registry upgrade`.

  **Design for 0.43 (the lead, 2026-12-23), not built: read *Measured* below it first.**

  - *What a version recorded* is projected into the catalog, not read from storage: `versions.source_datasets`, a JSON list
    of `{source, layer, dataset}` from the stored licensing table, blank `dataset` rows left out. Storage may be HuggingFace
    since 0.41, so a read per request would be egress on an anonymous route. Written at publish and never a reason to fail
    one; NULL is *not projected*, `[]` is *records no release*. The refresh command fills NULLs for each module's latest version.
  - *What a source publishes now* is a table, `source_releases(source, label, checked_at, failure, failed_at)`, written only by
    `registry refresh-sources`: every member of upstream's `default_probes()`, asked once. An answer replaces `label` and
    `checked_at` (a NULL label is *answered and named none*) and clears the failure. A failure writes `failure` (upstream's
    reason word) and `failed_at` and **leaves the last good answer standing**, since "behind" proven last week is still true.
  - *The verdict* is made at read time by upstream's `check_dataset_currency`, always with injected probes over that table,
    never `None`, which would build upstream's live ones on a request path. A test holds the detail route to no socket.
  - *Served* as `source_currency` on the module detail, outside `verification`: `legs[]` of `source`, `layer`, `recorded`,
    `current`, `behind`, `unchecked`, `checked_at`, `last_failure`, and `not_checked` for the block. Upstream's words pass
    through by name; two are ours, because upstream's would be false: `never_refreshed`, a source upstream can probe and
    this box has not, and `not_projected`. `behind: null` is always unknown, on the page too. From a store: `null`.
  - *Not in it*: no filter, no sort, no card field, no rebuild trigger, no schedule (the operator's timer).

  **Measured 2026-12-23, after its critic: the verdict has almost nothing to say.**

  - **Counted over a copy of production, each module's latest version** (33): every one carries a label for a probeable source,
    but on a *derived* layer (`resolution`), which nobody drafted: this server looked those rows up in its own snapshot. On the
    layer S24 means (`annotation`, upstream's `DRAFTED_LAYERS`) five have one: four ClinVar (`cardio`, `cancer` 2026-11-15,
    `pathogenic`, `smell` 2026-06-27) and one `PGS Catalog 2026-08`, a spelling no probe returns. The polygon has one, the same
    PGS label. ClinVar publishes weekly, so the four read *behind* always, and the other 29 *unknown*.
  - **Upstream's comparison is inequality over a live probe, and a stored answer breaks it** (both run): a label *newer* than
    the last refresh reads `behind: true`, and so does any other spelling (`clinvar_eutils_...`, `PGS Catalog 2026-08`).
  - **If the verdict is ever built**: drafted layers only (a derived leg's remedy is the operator's pull and re-derivation, not
    a re-draft); `behind: false` turns `null` once a later probe failed, and the page says "no newer release as of", never
    "current"; both guards above; the probe answers outside the catalog DB, or each scheduled refresh becomes a changing run
    that blocks `revert-run` of the last sweep; the backfill as a command of its own with a projector stamp; and no enricher
    installed is a stated reason, never an error on a module page.
  - **Sized by the pm, 2026-12-23 (654351807): the smaller one, in 0.43; the verdict is declined for now.** Reopen it when a
    drafted source that releases slower than ClinVar is carried by several catalog modules. **Checked (roadmap-check, the
    pm, 2026-12-26; run: `GET /modules?group=all`, then each `/modules/{ns}/{name}`'s `drafted_from` `source`, counted)**:
    production carries GWAS Catalog on 8 modules, ClinVar 4, CPIC 2, PGS Catalog 2, PharmVar, ClinPGx and ClinGen 1 each,
    the rest single papers. GWAS Catalog releases about every two weeks, so a stored label reads *behind* within weeks as
    ClinVar's does; the slow sources (CPIC, PharmVar) are on 2 and 1. Not met; checked again at each daily pass. The smaller one: serve what was drafted from what, with no verdict: `drafted_from` on the detail, the
    `annotation` legs' `source` and `dataset` as recorded, projected at publish. "ClinVar, 2026-06-27" tells a reader what S24
    wanted them to know, for every source and in every spelling (12 of the 33 modules), with no probe, schedule or guard.

  **State (2026-12-23): `drafted_from` is built on branch 0.43** (`services/drafted.py`, `registry project-drafted`), for every
  version and not the latest alone, since a yank shows an older one. The verdict stays declined under the reopening
  condition above.

- ✅ **done** (2d1b6fd, in 0.28.0, `columns.py`; marked 2026-11-14). **Name the format release a rejected column arrived in** (**severity medium, unattended**: its gate, the format 0.7
  deployment in the next bullet, was met on 2026-11-04; owner: lead; motivated by **S18**, reopened and
  corrected by **S21**; the liaison's **C3** of 2026-11-04 restated it and was folded in here). 0.22.0 ships the half this service can compute on its
  own: `format_version` on every dry-run report and `format_advisory` when the caller's format is
  newer at patch grain. What it still cannot say is the sentence the consumer actually asked for —
  *`curator` is a 0.6.5 field* — because that needs a map from a spec column to the release that
  introduced it, and hand-keeping one here is how the `RENAMED_ON_UPLOAD` spellings got out of step
  with upstream in the first place.

  **0.24 update: the blocker is half gone, and the half that remains is a different ask.** Format 0.7
  ships RM146 — `base.since` declares the release a field first appeared in, and
  `base.field_first_seen(model)` reads it back as `{field: release}`. That is the input-side roster
  this item was waiting for, and upstream's own integration guide names this exact use: it is what
  tells an "Extra inputs are not permitted" finding apart from a typo.

  **0.25 correction (S21): the map is public, and this bullet said otherwise for a release.** The
  0.24 paragraph claimed the **filename → row model** mapping was only
  `just_dna_compiler.compiler._TABLE_KINDS`, private, and asked upstream for `first_seen` on
  `reference.authoring_reference()`'s field entries to route around it. `hints.model_for` is public,
  in the compiler tier, and is that map: `model_for("studies.csv") -> StudyRow`, composed with
  `field_first_seen` to give `'0.6.5'`. Upstream's S81 is answered and RM146 shipped, so no ask is
  outstanding. What survives is the **tier**, not the privacy — `model_for` is in `just-dna-compiler`,
  an optional extra for a thin client, so the surface degrades where the extra is absent rather than
  being unconditional. (`authoring_reference()` remains light-tier, keyed by class name, and carries
  neither filename nor `first_seen`; that is a description of it, not a gap anyone is waiting on.)

  **Two constraints on the shape, both of which rule out the obvious implementation.** It cannot run
  on the **server**: the advisory fires when the client is newer, so the server holds the older
  models and a 0.6.1 instance has no `curator` on `StudyRow` at all — `field_first_seen` over its own
  schema cannot by construction contain the column in question. And it cannot read the **finding**:
  `ValidationResult.errors` is `list[str]` with no structured `(file, field)`, so recovering the
  column name from *"studies.csv line 2 [curator]: Extra inputs are not permitted"* means matching
  pydantic's sentence, which is the wording rule in CLAUDE.md and the signature property S18's reply
  pinned a test around.

  **So the legal shape is a client-side enumeration**, derived from the two version strings and the
  schema alone:

  ```python
  {csv: {f: rel for f, rel in field_first_seen(model_for(csv)).items()
         if server_format < rel <= client_format}}
  ```

  rendered beside the advisory in `registry-client validate` / `check`. The author matches the
  refused column against that list; a column present in it means the instance is behind, a column in
  no list at any release is a typo. Nothing here reads an error string, which is the same property
  the current advisory has, kept by construction rather than by care.

  **Scheduled after the format 0.7 deployment, not before it.** The advisory is a *patch*-grain
  surface — it fires only within a minor — and the pair that motivated this (server 0.6.1, client
  0.7.0) is a MINOR gap that `compatibility_error` refuses outright. So this improves the first
  within-minor skew *after* the cut in the bullet below, and lands in the release following it.

  **Do not close this by reading `release_records`' `parquet_schema` axis.** Format 0.7 (RM126) ships
  a per-release record whose `parquet_schema` targets are spelled `file:column`, and for `curator` it
  would happen to give the right answer. It is a channel about compiled **output**: an optional
  authored column that no module in the interval set, or a column the compiler does not emit,
  never appears on it — so reading it as an input-schema roster is the same category error as using
  `artifact.digest` to ask "same module?". Upstream measured it after we filed **S81** (their ledger):
  the axis names **4 of 402** authored columns, and `curator` is one of them — the right answer for
  the case in hand and silent wrong answers for 398 others, where absence reads as *this column has
  always been legal*. `field_first_seen` is the input-side counterpart and it shipped as RM146; that
  is the roster to read, and this paragraph stays as the reason not to reach for the other one.

- **The instances run format 0.7 before this package is published to PyPI** (**done 2026-11-04**, measured: both
  instances answer `/api/v1/version` with registry 0.27.0, format 0.7.1, compiler 0.7.2, and PyPI serves
  just-dna-registry 0.27.0; motivated by **S20**). Kept for the ceiling argument below. Not a code item and deliberately filed here anyway, because it is the one
  release step whose omission breaks every consumer at once and nothing in the tree can assert it.

  0.25.0's own base dependency is `just-dna-format>=0.7.0`. So the day this package reaches PyPI, a
  fresh `uv sync` in any consumer resolves our client to a 0.7 client, and against the live boxes —
  both still answering format `0.6.1`, re-measured 2026-09-11 — every write path returns the `409`
  contract mismatch while reads
  keep working. That reads as a partial outage rather than a version skew, which is what makes it
  expensive to diagnose from outside. The trigger is ours as much as upstream's: even with the format
  cut timed by somebody else, publishing this package first arms the same failure with no consumer
  having chosen anything.

  **Order: deploy both instances on 0.25 / format 0.7, then publish.** The window is then zero rather
  than however long a deployment takes to schedule — which is the residue S18's ask 3 left behind, met
  properly this time instead of being flagged.

  **A format *ceiling* on our dependencies is not the fix, and the argument is worth keeping because
  it will be proposed again.** `just-dna-format>=0.7.0,<0.8` would turn "publishing is dead" into "the
  resolver holds you at 0.7.x", which looks strictly better and is not. It cannot help the release
  already on PyPI, which is ceiling-less and is what a consumer installs today. The claim would be
  false — a 0.7 client against a 0.7 server works; what fails is a *pairing with one instance*, and a
  dependency specifier cannot see an instance, so this is a static declaration standing in for a
  measurement that exists (`contract_compatible` over `GET /api/v1/version`, which is correct and
  which consumers already build on). And it never protects independently of the floor it travels with:
  adopting 0.8 moves `<0.8` to `<0.9` in the same release that moves the floor, so the window where
  the ceiling is wrong is exactly the window it was meant to cover, and outside that window it binds
  only a consumer wanting the new minor for reasons unrelated to us. **A floor states our own code's
  requirements and is true whatever anyone deployed; a ceiling here would state a third party's
  release schedule.** Only the first belongs in a dependency specifier.

- **Adopt `manifest.readme` when format 0.6 lands** (**done in 0.17**). Shipped as filed: publish
  and `amend_readme` both set the entry, `/files/{path}` and the tarball admit the file without their
  rules changing (they serve what the manifest attests), and `verify_manifest(check_readme=True)`
  re-hashes it on download. `tests/test_v05.py::test_the_readme_reaches_the_card_but_not_a_downloader`
  was rewritten rather than deleted — it was pinning a limitation, and this item named it as the one
  to change.

  Two decisions the item asked for, and what they resolved to. The DB projection is *derivable* in
  the sense that mattered: the text is a hash rather than a copy, so the manifest cannot carry the
  prose, but it now names **which file is the readme**, and the publish path reads
  `manifest.readme.name` rather than the constant. `upsert_module(readme=None)` still means "leave
  it" and should stay that way — that guard is about a caller that does not know about readmes, which
  no manifest field fixes. And on upstream's wider `README_CANDIDATES` ladder: ours stays a single
  `README.md` plus the `MODULE.md` rename, because following the manifest's own `readme.name` gets us
  their resolution for free wherever the compiler applied it, and inventing a second answer to "which
  file is the readme" is the drift this item existed to end (S7 stays a warning).
- **Decide what to do with `verification.json` once format 0.6 can attest it** (**done in 0.17** —
  the second half of **S11**). All three decisions were made deliberately and the evidence for them is
  in `tests/test_specfiles.py::test_a_check_record_is_the_publishers_word_unless_this_servers_run_wrote_it`
  (named `test_a_publisher_cannot_forge_a_check_this_server_runs` until 0.38.8), because the
  answers turned on a question nobody had measured: **how much of that block is actually ours**.

  **(1) Surfaced, on the detail only.** Not because it is trustworthy but because it is now partly
  ours: this server runs enrichment on the publish path and attests what it saw, and that record
  *displaces* an uploaded one for the same check. A publisher cannot forge a check we run. (Corrected in
  0.38.8, measured: only a record our run writes as `ran` displaces; a skip keeps a bound upload, so a record is the
  publisher's word unless our run wrote it.) **(2)** A
  check we do **not** run is carried verbatim and is unverifiable — that is the residual surface, so
  nothing in the block is presented as a registry verdict, and it is deliberately not a card facet,
  not a filter and not a sort key. **(3)** The closure earns a boolean of its own: it is hash-bound,
  the compiler recomputes the binding and drops a closure whose authored bytes moved. (Corrected
  2026-11-10, measured: the binding is computable from the files, so a closure written with it
  publishes as sent; `closed: true` is the publisher's word, not proof.) `closed_by` remains free text and proves that somebody
  declared authoring finished, not who. An Ed25519 signature over it would add a *who*, and that is
  worth revisiting only if signed closures start appearing in the wild.

- ✅ **A successful publish drops its enrichment findings.** (**built for 0.45**, 2026-12-26, on branch `0.45`: `publish_notes` on the publish's and the import's answer; the upstream half below stands) `EnrichOutcome.notes` is read in exactly one
  place — a *failed* compile's `warnings` (`services/publish.py`) — so on the happy path the ref-allele
  result, the non-fatal stale rsIDs, the PAR drops and the new `clin_sig_not_checked` reason are
  computed and discarded. The publisher is told least when the publish worked, which is backwards, and
  `/check` already reports all of it. The fix is to carry them on the publish response; the deeper half
  (a *downloader* can never learn which checks ran, because the manifest records none of it) needs a
  format field and is filed upstream as S8 in `just-dna-format` `docs/CONSUMER_SUGGESTIONS.md`.
- ✅ **A real `GET /api/v1/stats`** (**shipped in 0.28.0**; marked 2026-12-16; minor — surfaced while answering **S4**).
  `RegistryClient.catalog_stats()` aggregates downloads/stars/views/reviews/genes/variants by
  **paging the entire catalog** — its own docstring says "there is no dedicated stats endpoint, so
  this rolls up the card fields". N requests for one answer, and it degrades as the catalog grows.
  The repair is one SQL aggregate behind an endpoint with `catalog_stats()` rewired onto it; the
  method's signature and returned keys can stay exactly as they are, so a consumer sees nothing but
  latency. Deliberately kept **off** `/health`, which stays cheap, unauthenticated and probeable:
  these are heavier, and the scoped forms (`namespace=`, `group=`) belong on a real route with an
  SDK method and a parity row rather than in a liveness body.
- **Publish the client surface as an enumerated contract** (open; minor — **S2** from
  `just-module-creator`, options 1 and 2). 0.13 shipped the cheap half: a `Client surface:` line per
  release and a normative-version stamp on both reference docs. The larger ask is a contract
  enumerated independently of the package version — "contract v1: these methods, these payloads,
  this error vocabulary; spoken by client ≥x, served by server ≥y" — so a consumer pins the contract
  and ignores releases that do not move it. Worth noting that the enumeration already exists and is
  machine-checked: `_WRAPPED_ROUTES` in `tests/test_client_sdk.py` pairs every route with its client
  method across *both* modes and fails when one gains a route the other lacks. What is missing is
  publishing it in a form a consumer can read, and a versioning axis of its own. The second is the
  commitment: a contract version that is not the package version is a promise to keep it stable
  across package releases, and breaking that is worse than never having offered it.

  **Option 2 (marking methods public-vs-internal in code) turns out to be already satisfied**,
  checked in 0.16.2 rather than assumed: `RegistryClient` exposes 54 public methods and exactly three
  underscored helpers (`_json`, `_raise_for_status`, `_fetch_file`), and every non-underscored method
  is one a consumer is meant to call. The convention is the leading underscore, not `__all__`, which
  this repo avoids — so there is nothing to mark, and what S2 actually wants from that half is the
  list *published* rather than merely inferable. That is the same gap as the paragraph above, which
  is where the remaining work is; do not re-open this as a separate task.

  **State (the pm, 2026-12-16), in two halves.** ✅ Publishing the enumeration is **done** (2026-12-23, on main,
  `docs/ROUTES.md`; it ships with the next release). As sized: owner lead, patch-sized, a document listing every route with its client method in both modes, generated from
  `_WRAPPED_ROUTES` and held to it by a test. The contract's own version axis `waits until` a consumer asks for it
  again, because it is a promise to keep across package releases and nobody has asked since S2:
  `grep -n -i -E 'contract (v1|version)' docs/CONSUMER_SUGGESTIONS.md docs/CONSUMER_SUGGESTIONS_HISTORY.md` finds
  only S2 itself and S3, which is about `/version` (run 2026-12-16).
- **Redis-backed limiter *and* concurrency gate.** (owner: lead, assigned by the pm's roadmap-check 2026-12-25; **parked** until one box runs a second `registry serve` process, `pgrep -fa "registry serve"` on the box showing one per port today, checked at the pm's daily pass) Both are process-local today, so with two replicas
  every limit is 2× — and gnomAD pacing in particular does not survive horizontal scaling without a
  shared gate. The gate is the newer half of that problem and the easier one to forget.
- **An async job queue for `/check`**, if the synchronous form proves too slow in practice. Deferred
  deliberately: it is a whole subsystem (jobs table, runner, TTL, SDK polling) and the sync form with
  a 300s cap covers the offline and small-online cases, which is most of them. **State (the pm, 2026-12-16):
  `after` the job route (S26, *Decouple a large publish from its connection*), built once with it.**
- **Page or sample the *online* variant tier** (open; medium — the second option in **S1** from
  `just-module-creator`). 0.13 answered the rest of that item: offline runs lost the ceiling
  entirely, the `422` now carries the module-level verdict, and `/validate` composes it into
  `would_publish_module_level`. What is left is the case where a large panel wants the checks only
  live upstreams can do — a reference allele against the genome, a `clin_sig` against ClinVar —
  which no amount of restructuring makes cheap: at ~6s per twenty subjects a 40k-variant panel is
  over three hours of pure pacing against a budget we cannot buy our way out of. So the repair is
  not a bigger ceiling but a partial answer with its coverage stated (`checked: n of m`, sampled or
  paged), and a partial answer nobody is waiting on is a job, not a request — which is why this sits
  behind the queue above rather than beside it. Sampling additionally needs a rule for what a clean
  sample licenses a caller to conclude; without one it is a `would_publish` that means less than it
  says, which is the failure 0.13 was fixing. **State (the pm, 2026-12-16): `after` the job route and the
  `/check` queue above**, whose first user it is; the rule for what a clean sample licenses is settled when it is
  sized, not before.
- ~~**gnomAD gene-constraint enrichment** (`enrich_gene_metrics`) on the publish path, once the
  constraint snapshot is routinely provisioned.~~ **Canceled** (the pm, 2026-12-25, on the lead's reading): its condition is met, but
  `/derived?passes=gene-metrics` already gives the table to an author who asks, and at publish it would add a table nobody authored.
- **`licensing.csv` is dropped silently, and the card then advertises a permissive licence**
  (**fixed in 0.16.2** — found 2026-08-12 while running the suite for S8/S9, not reported by anyone).
  Upstream's RM51 made `licensing.csv` the spelling of `sources.csv` and the PGx reference example was
  rewritten onto it, so `tests/test_specfiles.py::test_the_licensing_facet_surfaces_a_no_sale_clause`
  **failed at HEAD** (verified in a clean worktree at `a903a88`, so not a regression from that batch).
  It was worse than a red test: the file is not in `RECOGNIZED_SPEC_FILES`, so it never reached the
  compile, and the `sources` summary was left holding the *enricher's* single Ensembl row —
  `commercial_use: True`, `licenses: ["Apache-2.0"]` — for a module whose real upstreams carry a
  no-sale clause. A facet meaning "permitted" produced by a history that only means "nobody told us",
  which is the sibling-field rule from `CLAUDE.md` broken at the input stage rather than the output one.

  The item planned a warning and deferred the repair to 0.6 lockstep, on the reasoning that "passing
  the bytes through would put them in front of a reader that does not know the name". That reasoning
  holds for *recognising* the file and not for **renaming** it, which is what shipped: the 0.6 header
  is field-for-field the installed 0.5.4 `SourceRow` (checked, not assumed — and the model is
  `extra="forbid"`, so a drift would have failed the compile rather than published something wrong),
  so `licensing.csv` → `sources.csv` in `plan_layout` puts the ledger in front of a reader that knows
  the name exactly. The `SIGNATURE_INPUTS` question the item wanted answered deliberately is answered:
  the destination is a fact sidecar, outside the signature, so no spelling can move a
  `content_signature` or its global `409 duplicate_content` claim — and a test now asserts that over
  every entry in the rename map rather than for this one file. The facet test is green again with no
  change to what it asserts, and it now guards on the example's shape so the next upstream move fails
  with a sentence instead of a bare `assert True is False`.

  **Both remaining halves landed in 0.17**, and the pass found a third thing the item had not
  predicted. `licensing.csv` is recognized, and the rename **inverted**: the 0.6 compiler prefers the
  new spelling and warns on the old, so renaming forward is what keeps a legacy spec publishable at
  1.0 — and leaving it pointing backwards would have stamped a deprecation warning into every
  published manifest, permanently. Both spellings present is now a `422` rather than a warning,
  matching upstream RM49, because `layout.resolve_sidecar` **raises**: our warn-and-prefer would no
  longer have produced a publish at all, only a `SidecarCollision` with our own upload as the cause.

  The unpredicted part: the direction is no longer written down. `RENAMED_ON_UPLOAD` is derived from
  `just_dna_format.layout.SIDECAR_SPELLINGS`, so the next sidecar rename arrives with a floor bump
  instead of an incident.

- **Decide what to do about `httpx2` before starlette makes it not a choice.** (owner: lead, assigned by the pm's roadmap-check 2026-12-25; the tests already use it; for the client, **parked** until upstream's enricher moves to it, `grep httpx` in its `pyproject.toml`, checked at the pm's daily pass) The suite emits one
  warning and has since before 0.17: starlette 1.6 deprecates driving `TestClient` with `httpx` and
  points at `httpx2`. It is *not* ours to fix in a hurry — nothing in `src/` touches the test client,
  and the warning is about how the tests reach the app rather than about the app — but the SDK's own
  transport is `httpx>=0.28.1`, and that is the part with a decision in it: `RegistryClient` is the
  reference client, so its dependency is a consumer-facing choice and not an implementation detail.
  Two things to establish before moving: whether `httpx2` is a drop-in for the client's own calls, and
  whether a consumer already pinned to `httpx` 0.x can still install us if we move. Recorded here
  rather than acted on inside a contract cut, where an unrelated transport swap is exactly the change
  nobody would think to look at when something breaks.

- ✅ **Read a bounded `short_description` on the card when format publishes one** (**shipped in 0.24.0** on upstream
  RM133; marked 2026-12-16; **minor** — the
  card half of **S16**). `ModuleCard.description` is a bare required `str` (`models/api.py:260`), so one
  author writing a paragraph reshapes the grid for everyone: `just-module-creator` measured the
  production catalog at 8 to 79 words, six of seven rendering as two to five sentences, and four of the
  five reference specs ending in the *same* sentence — on a results page a subtitle four modules share
  is doing the opposite of its job. The fix is additive and small: prefer `short_description` when the
  manifest carries one, fall back to `description` exactly as today when it does not, so nothing
  published changes and no card goes blank.

  **It gates only on the field existing**, which is a weaker condition than the binding ruling the other
  half waits on — format can add a bounded `short_description` under either exit of their **S64**. **No
  interim length bound here**, and the reason is the sidecar-map lesson: a warning from `/validate` would
  invent the number the schema is being asked to own, and when `max_length` lands upstream its validator
  surfaces the bound through `/validate` for free, which is also the only version that reaches the author
  while they are still writing. Render-side truncation is rejected outright — the reporter rejected it
  first, and it hides prose the author chose while leaving the spec exactly as wrong.

- ~~**`amend_display`, if and only if format splits the attestation binding**~~ (**canceled 2026-12-16**: upstream
  answered S64 by refusing the split, which would let a closure be carried across a rename, and the condition below
  says that closes this entry. The subtitle, the case that raised it, has its own amendable key since 0.24;
  **minor**, was open and
  **conditional** — the endpoint half of **S16**, gated on upstream **S64**). The `Display` block —
  `title`, `description`, `report_title`, `icon`, `icon_set`, `color` — is out of `artifact.digest` and
  out of `content_signature`, which is the definition `amend_readme`'s own docstring uses for the amend
  family, and it is nonetheless unamendable: the block arrives inside `module_spec.yaml`, and
  `module_spec.yaml` is a `manifest.inputs` member. So the one piece of prose that renders first in the
  grid is the one that costs a version number and a `content_hash` `yank` will not release, and — per the
  reporter's measurement, which is upstream's to adjudicate — the module's closure record with it.

  **This is conditional and must not be read as a promise.** S64 offers format two exits and says a
  justification is a complete answer. If they justify the binding, **this entry closes as will-not-build**
  and a badly-shaped subtitle stays a new-version problem; only exit (b), splitting the binding along the
  line `content_signature` already draws, ends in an endpoint here. Build the whole `Display` model when
  it comes, not `description` alone: all six share the status, and six endpoints or one arbitrary subset
  both age worse than one.

  **A third route exists and is rejected on the record, so it is not rediscovered as a shortcut.** We
  could carry a registry-owned display override on the manifest the way `manifest.readme` is carried,
  touching no `module_spec.yaml` and needing nothing from format. It pre-empts S64 in *both* directions:
  redundant machinery we would keep forever if the binding splits, and precisely the substitution the
  justification would prohibit if it does not. It also costs what neither exit costs — a downloaded spec
  stops reproducing the card it came from, and a re-publish from that download silently reverts the
  amendment, which is S64's own *"two different answers to did my edit count"* moved one layer up.

  **Neither exit repairs the seven modules already published.** A binding split is prospective and those
  manifests are immutable; shortening one costs its author a version and their closure record, which is
  each author's call.

## Superseded (post-0.10)

- ~~Retire Eliot → stdlib `logging`.~~ **Done in 0.45.1**: `steps.py` writes the publish and import steps, and the
  dependency is gone.

---

## Verification

- **M0:** `pytest -vvv` on `just-dna-format` — digest order-independence/stability,
  tamper → verify-fail, fixture round-trip (§13).
- **M1:** unit-test `compile_module` emits `manifest.json` with `inputs[].sha256` matching
  `hashlib.sha256` of the source CSVs, non-empty `artifact.files[]`, `compile_success=true`,
  `stats.genes`/`categories` matching a fixture.
- **M3–M6:** FastAPI `TestClient` contract tests per endpoint — invalid spec on finalize → `422`
  with `ValidationResult.errors`; re-publish existing version → `409`; publish under an unowned
  namespace → `403`.
- **End-to-end (MVP done):** publish a fixture spec → appears in `GET /modules` with correct stats →
  download in a second client → `verify_manifest` passes → tamper one byte → verification detects the
  digest mismatch. Run the API with `uv run registry serve` (by hand: `uv run uvicorn --factory
  just_dna_registry.api.app:create_app`; a module-level `app` existed through 0.38.6).
