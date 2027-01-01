# just-dna-registry — REST API Reference

Exhaustive reference for the registry HTTP API (v1). For the design rationale see
[SPEC.md](SPEC.md); for the reference client see [CLIENT.md](CLIENT.md). Every route with its client method, on one
page and held current by a test: [ROUTES.md](ROUTES.md).

- **Normative for:** registry **0.14.x–0.45.x**, API `v1` (**0.45 adds one route**, `GET /hint/eqtl`, and `publish_notes` on a publish and an import, `partial_reason` and `table_terms` on `GET /caches`, `efo_traits` as a lane key, `subjects` on the check's `enrichment`, `422 species_unstated`, `seconds` and `drift_to_read` on a sweep's modules; 0.44 adds no route: `species` on every card, detail and version entry and as a filter of `GET /modules`, `422 species_mismatch`, `409 client_format_too_old`, `errors_summary` beside `errors`, `study=` on `POST .../derived`, `source=gwas` on `POST /drafts`; 0.43 adds no route: `drafted_from` on the module detail, `closed_because` on `/caches`' live legs; 0.42 adds no route: `plan_only` on `POST .../derived`, `written_here` and `drafted_copies` on a detail's checks, `code` on a hint's findings; 0.41 adds no route: `index` on `/health` of a server that stores on HuggingFace, and `start` alone as a key on a lane table with no `chrom`; **0.40 adds one route**, `GET /hint/litvar`, and `repeat_bands`, `drug_labels`, `variant_impact` and `litvar` on the check; `import_notes` on an import; `stale` and `stale_reason` on `GET /caches`; **0.39 adds one route**, `POST /lanes/{lane}/{table}/range`, `unreadable` on `GET /caches`, `rsid_warnings` on the check, `source`, `rsid_live_asked`, `consider`, `starting_here` and `service_error` on the hints; **0.37 adds three routes**, `GET /seqrepo/1/ping`, `GET /seqrepo/1/metadata/{id}` and `GET /seqrepo/1/sequence/{id}`; 0.35 adds `compares` on `POST /lanes/{lane}/{table}` and `routes` on the variant hints; 0.34.2 adds `pinned_at` on `DeployPoint`; **0.34.1 adds one route**, `POST /auth/rotate`; **0.34 adds two site-admin routes**, `GET` and `POST /admin/deploy`; 0.33 adds `release`, `release_unreadable` and `revision` on both lane routes, and a changed review verdict unpins the owner's highlight; **0.32 adds one route**, `GET /upgrade/status`; `curated` counts only outside `verified` reviews; `spellings` and `matched` on `GET /variants`, `haplotype` on each claim; `terms` and `unpublished` on both lane routes, `proxy_live_legs`, `approx_mb`, `provision_lanes` and `provision_mb` on `GET /caches`, `member_of` and `orgs` on `whoami` and `register`; **0.31 adds two routes**, `GET /variants?key=` and `GET /genes/{symbol}/claims`, and `?pgs_id=` on `GET /modules`; **0.30 adds two routes**, `GET /lanes/{lane}` and `POST /lanes/{lane}/{table}`, and `passes=` on `POST .../derived`; **0.29 adds one route**, `POST /namespaces/{ns}/rename`, and the old-name alias every namespace path follows; **0.28.3 adds three site-admin routes**, `GET /admin/runs[/{id}[/log]]`; **0.28 adds three routes**: `POST /auth/rename`, `POST /admin/accounts/{account}/rename` and `GET /stats`, beside merge's; `GET /modules` gains `clin_sig=`). (**0.27 adds no route**: `POST
  /versions` takes a spec as one compressed `archive` part as well as loose `files`, carrying every
  member, logo included, and a second publish of a version that was indexed while it compiled now
  gets `409 version_exists` instead of a `500`. **0.26 adds no route either**: a `429
  rate_limited` gains a computed `Retry-After` and an `X-RateLimit-Bucket` header, the body unchanged,
  and a `503 enrichment_busy` no longer spends the `enrich` token; the `hint` bucket every `/hint/*`
  route names is registered, where through 0.25.2 it was not and those routes were unlimited.
  0.15 added no route; it wrapped an
  existing one in the CLI. 0.16 added no route either: one response field on the dry runs, and a
  verdict that stopped disagreeing with the publish gate. **0.17 adds no route** — it adopts format
  0.6, which adds five query parameters to `GET /modules`, three blocks to the module detail, and
  five counters to every `resolution` object; see *Format 0.6 fields* below. **0.18 adds no route
  either**: 0.18.0 changed what `registry upgrade` acts on, which is an admin CLI behaviour with no
  HTTP surface, 0.18.1 is an enricher floor bump, 0.18.2 is another one plus a lint sweep that
  moved no signature, and 0.18.3 corrects a client docstring and the test coverage behind it.
  **0.20 adds no route either** — it adopts `just-dna-format`/`-compiler`/`-enricher` **0.6.6** and
  adds one field, `enrichment.literature.titles_as_quotes` on `/check`. Two behaviours move underneath
  it without any route changing: `stats.genes` is now a union over every authored gene-bearing table
  rather than `variants.csv` alone (so `?gene=` can find a PGx or copy-number module, for versions
  compiled from 0.6.6 on), and a duplicate `(source, layer)` row in `licensing.csv`/`sources.csv` is
  now a compile **error**, so a spec that published before can come back `422`.
  **0.25 adds two routes**: `GET /api/v1/caches` — anonymous, read-only, and the first endpoint that
  answers *what can this deployment do for a client that holds no snapshots* (§ 1a) — and
  `POST /modules/{ns}/{name}/derived`, which answers it with bytes (§ 29a) — plus
  `POST /drafts` (§ 29b), the only route here that is not namespace-scoped, because a draft is not
  about a published module — and the six `/hint/*` routes (§ 29c–g), which are the first endpoints
  here an **anonymous** caller can spend server resources on, under a per-upstream pace ledger.
  **0.24 adds one route**, `PATCH /modules/{ns}/{name}/short-description` — the first module-level
  amend, where the readme and the logo are per version. It adopts `just-dna-format` 0.7 and adds five
  response fields: `short_description` on `ModuleCard`,
  `carried` and `warnings_summary` on `ValidationReport` (`/validate`, `/check`), and
  `clin_sig_concordance` and `authority_precedence` on the module detail. Two behaviours move
  underneath it. `/check?strict=true` now grades the spec **after** enrichment rather than before, so
  an rsID-authored module gets an enrichment report where it used to get `invalid_spec` with nothing
  in it; and `/validate?strict=true` on a spec shipping no `resolution.csv` can newly report an
  unresolved-position error, because that endpoint does not enrich and upstream's RM141 made the
  strict pre-flight predict the strict compile. `artifact.digest` no longer reproduces across two
  compiles of one spec wherever a concordance record is produced — `content_signature` is unmoved and
  is what dedup keys on.
  **0.19 adds no route either** — it adds two fields to `VersionSummary`/`ResolutionInfo`, which a
  `v1` client that ignores them keeps working against. **0.21 adds no route either**: 0.21.0 is an
  admin-CLI behaviour with no HTTP surface, and 0.21.1 changes *what the listing returns on a
  `mode=test` deployment* without moving any shape — the test/sandbox exclusion is now production's
  policy alone. A response that was `total: 0` there can now be non-empty; nothing that was returned
  stops being returned, and production is unchanged. **0.22 adds no route either** — it adds
  `format_version` and `format_advisory` to the dry-run reports and `format_advisory` to the
  `422 invalid_spec` body, and starts *reading* the `X-Format-Version` request header the client
  has always sent. **0.23 adds no route either** — it adds a browser console *outside* the API:
  `/ui/` and a redirect from `/`, neither in `/openapi.json`, both off with
  `REGISTRY_UI_ENABLED=false`; see [UI.md](UI.md)).
  Written against the server at that version; a
  deployment reports its own with `GET /api/v1/version` (and its `mode` with `GET /health`). Every
  schema below is exact for a server in that range rather than indicative, so a consumer does not
  have to write defensive code against shapes we already specified (S2).
- **Base URL:** `https://registry.just-dna.life` (production; the polygon is
  `polygon.just-dna.life`). Ask the host which it is — `GET /health` reports `mode`.
  The longer `module-registry.just-dna.life` and `module-polygon.just-dna.life` serve the same two boxes and stay.
  `module-marketplace.just-dna.life` is a **former** name from before the 0.9 rename, kept as a
  legacy domain and used in no current documentation. If you meet it somewhere, it is old, not a
  third deployment.
- **API prefix:** `/api/v1` (health lives at the root, `/health`)
- **Interactive docs:** `/docs` (Swagger UI), `/openapi.json`
- **Console:** `/ui/` (0.23) — a browser page over this API, not part of it; `/` redirects there.
- **Content types:** responses are JSON unless noted; publish/import use `multipart/form-data`;
  file downloads are `application/octet-stream` (or `302` redirect) and tarballs `application/gzip`.

## Authentication

Static API keys via a bearer header:

```
Authorization: Bearer mk_live_…
```

Keys are minted server-side with `registry issue-key <account> -n <namespace>` (or self-service
via `POST /auth/register`). A key's account owns one or more **namespaces**; publishing/yanking
under a namespace requires ownership. **Reads are anonymous;** only publish, import, yank, and
`whoami` require a token.

**Optional JWT sessions.** When the server sets `jwt_secret`, `POST /auth/tokens` exchanges an API
key for a short-lived JWT that is also accepted as a bearer. Static API keys always work — JWT is
purely additive; if `jwt_secret` is unset, `POST /auth/tokens` returns `501 jwt_disabled`.

## Pagination

List endpoints accept `?page` (≥1, default 1) and `?per_page` (≥1, default 20, clamped to **100**)
and return an envelope:

```json
{ "items": [ … ], "total": 47, "page": 1, "per_page": 20 }
```

## Errors

FastAPI shape: `{"detail": …}`. Simple guards use a string code; publish/import validation failures
use an object.

| Status | `detail` | When |
|---|---|---|
| `401` | `missing_bearer_token` / `invalid_token` | no/invalid `Authorization` on an authed route |
| `403` | `not_namespace_member` | token isn't a member of the path namespace |
| `403` | `not_namespace_owner` | member action requires the `owner` role (member management) |
| `404` | `module_not_found` / `version_not_found` / `file_not_found` / `account_not_found` / `not_a_member` | unknown module/version/file/account/member |
| `409` | `version_exists` | re-publishing an existing `(ns, name, version)` (immutable) |
| `409` | `last_owner` | removing a namespace's only owner |
| `409` | `duplicate_content` | the same authored data is already published under a different `(ns, name)` |
| `409` | `account_taken` / `email_taken` | self-registration collision |
| `413` | `{ "error": "upload_too_large", ... }` | the bytes on the wire exceed `max_upload_bytes` — summed multipart parts, or an archive's compressed size. Fix: send the spec as an `archive=` part instead |
| `413` | `{ "error": "archive_too_large", ... }` | the archive *expands* past `max_extracted_bytes`, measured from its member headers before anything is written. Compressing harder does not fix this one |
| `422` | `invalid_version` | version isn't SemVer `MAJOR.MINOR.PATCH` |
| `422` | `invalid_install_id` / `invalid_account` | bad proof-of-work / account name at registration |
| `422` | `lookup_needs_one_key` | `/modules/lookup` got neither or both of `digest`/`signature` |
| `422` | `{ "error": "<code>", "errors": [...], "warnings": [...], "info": [...] }` | spec/import failure (see below); `invalid_spec` and `compile_failed` add `errors_summary: {code: count}` (0.44), the compiler's errors by code |
| `429` | `rate_limited` | token bucket exhausted. `Retry-After` is the bucket's own refill — seconds until one token is back, so ~720 on the 5/h `enrich` bucket and ~60 on the 60/h `validate` one — and `X-RateLimit-Bucket` names the bucket (both 0.26; through 0.25.2 every `429` said `Retry-After: 60`). The body stays the bare string, so `detail == "rate_limited"` keeps working |
| `501` | `jwt_disabled` | `POST /auth/tokens` on a server with no `jwt_secret` |
| `403` | `self_register_disabled` | `POST /auth/register` when the server has it off |
| `404` | `signing_not_configured` | `GET /pubkey` on a server that does not sign |
| `503` | `{ "error": "enrichment_unavailable", "missing": [...] }` | `/check` on a server where the enrichment tier cannot run at all (e.g. `just-dna-enricher` not installed). **No `Retry-After`** — retrying does not help until an operator changes the deployment. A *missing snapshot* is **not** this: it degrades with a note in `enrichment.notes`, since an online run resolves via live Ensembl without one |
| `422` | `license_refused` | `/check?pgx=true&declared_use=commercial` against a source that forbids sale — a contradiction, refused at acquisition, nothing fetched |
| `422` | `{ "error": "species_mismatch", "passes": [...], "species": 9615, "errors": [...] }` | a pass you named answers for human only and the module states another organism (0.44): an optional `/check` pass, a `/derived` `passes=` command or a `/drafts` source. Nothing ran and no token is spent; ask again without the ones in `passes`. `literature` answers for any organism |
| `422` | `{ "error": "species_unstated", "genome_build": "ROS_Cfam_1.0", "species_to_state": 9615, "errors": [...] }` | `genome_build` is an animal's assembly and `module_spec.yaml` states no `species` (0.45, format 0.15): `/check`, `/derived`, `/drafts` and a publish. The sources here answer for humans only, so nothing ran, and a dry run's token is not spent. Add the `species:` line named in `errors`. `/validate` answers `200` with it as a warning and `would_publish_module_level: false` |
| `503` | `enrichment_busy` | `/check` while `enrich_max_concurrency` runs are already in flight |
| `503` | `{ "error": "spec_memory_busy", "errors": [...] }` | a dry run, `/derived` or `/drafts` (0.38.5) while other large specs are being read: their unpacked bytes together would pass `max_inflight_spec_bytes`. Nothing is wrong with the spec and no token is spent; send it again after `Retry-After`. A spec under 1 MiB is never refused this way, and a publish waits instead |
| `504` | `enrichment_timeout` | `/check` exceeded `enrich_timeout_seconds` |

**A validation finding is a `200`, not a `422`.** `POST .../validate` and `POST .../check` return
`valid: false` with the reasons in the body; only a request no spec directory can be assembled from
is a 4xx. Publish is the opposite — there, an invalid spec *is* the failure.

Publish/import `422.error` codes: `missing_spec_files`, `invalid_spec` (carries
`ValidationResult.errors`/`warnings`), `compile_failed`, `name_mismatch`, and for import
`unsafe_archive`, `bad_archive`, `no_module_content`.

---

## Endpoints

| # | Method | Path | Auth | Purpose |
|---|---|---|---|---|
| 1 | GET | `/health` | — | Liveness + `mode`, uptime, gate occupancy, catalog counts |
| 1a | GET | `/api/v1/caches` | — | Snapshot lanes this deployment holds, and why not for the rest |
| 29a | POST | `/api/v1/modules/{ns}/{name}/derived` | bearer | Enrich a spec, return its `derived/` tables |
| 29b | POST | `/api/v1/drafts?source=` | bearer | Draft spec rows from a snapshot this box holds |
| 29c | GET | `/api/v1/hint/variant` | — / bearer | One variant: coordinates, alleles, clinical calls |
| 29d | POST | `/api/v1/hint/variants` | — / bearer | Many variants: snapshot first, live for misses |
| 29e | GET | `/api/v1/hint/citation` | bearer | Does this citation exist, and is it the right paper |
| 29f | GET | `/api/v1/hint/gene` · `/trait` | bearer | HGNC symbol / OLS4 CURIE currency |
| 29h | GET | `/api/v1/hint/litvar` | bearer | LitVar's nodes under a gene, by tier (0.40) |
| 29i | GET | `/api/v1/hint/eqtl` | — | A GTEx v8 eQTL: significant, tested with none, or never tested (0.45) |
| 29g | GET | `/api/v1/hint/old-assembly` | bearer | An hg19 coordinate to an rs-number |
| 2 | GET | `/api/v1/modules` | — | List / search (card grid) |
| 3 | GET | `/api/v1/modules/lookup?digest=` | — | Find versions by artifact digest |
| 4 | GET | `/api/v1/modules/{ns}/{name}` | — | Module detail |
| 5 | GET | `/api/v1/modules/{ns}/{name}/versions` | — | Version list |
| 6 | GET | `/api/v1/modules/{ns}/{name}/versions/{v}/manifest` | — | Full manifest |
| 7 | GET | `/api/v1/modules/{ns}/{name}/versions/{v}/logs` | — | Provenance/run logs listing |
| 8 | GET | `/api/v1/modules/{ns}/{name}/versions/{v}/files/{path}` | — | Fetch one file (parquet/log/input) |
| 9 | GET | `/api/v1/modules/{ns}/{name}/versions/{v}/download` | — | Per-file descriptors or tar.gz |
| 10 | POST | `/api/v1/modules/{ns}/{name}/versions` | bearer | Publish (multipart spec, loose or archive) |
| 11 | POST | `/api/v1/modules/{ns}/{name}/versions/import` | bearer | Publish from zip/tar.gz archive |
| 12 | POST | `/api/v1/modules/{ns}/{name}/versions/{v}/yank` | bearer | Yank / un-yank a version |
| 13 | GET/PATCH | `/api/v1/auth/whoami` | bearer | Identity, owned namespaces, memberships and orgs; edit own profile |
| 14 | POST | `/api/v1/auth/register` | install-id | Self-register → account + API key |
| 15 | GET | `/api/v1/namespaces/{ns}` | — | Namespace availability |
| 16 | POST | `/api/v1/namespaces` | bearer | Claim an available namespace |
| 17 | POST | `/api/v1/modules/lookup` | — | Batch digest lookup |
| 18 | POST | `/api/v1/auth/tokens` | api key | Exchange an API key for a JWT (optional) |
| 19 | PATCH | `/api/v1/modules/{ns}/{name}/versions/{v}` | bearer | Amend the version changelog (metadata) |
| 20 | POST | `/api/v1/modules/{ns}/{name}/versions/{v}/logo` | bearer | Replace the version logo (metadata, out of digest) |
| 21 | GET | `/api/v1/pubkey` | — | Ed25519 public key for verifying signed manifests |
| 22 | PUT | `/api/v1/modules/{ns}/{name}/star` | bearer | Star a module (favourite) |
| 23 | DELETE | `/api/v1/modules/{ns}/{name}/star` | bearer | Remove the caller's star |
| 24 | GET | `/api/v1/namespaces/{ns}/members` | bearer | List namespace members + roles |
| 25 | POST | `/api/v1/namespaces/{ns}/members` | bearer (owner) | Add / promote a member |
| 26 | DELETE | `/api/v1/namespaces/{ns}/members/{account}` | bearer (owner) | Revoke a member's access |
| 27 | POST | `/api/v1/modules/{ns}/{name}/validate` | bearer | Validate a spec without publishing (0.11) |
| 28 | POST | `/api/v1/modules/{ns}/{name}/check` | bearer | Full publish dry run incl. network checks (0.11) |
| 29 | GET | `/api/v1/modules/lookup?digest=\|signature=` | — | Find published versions by compiled digest **or** content signature |
| 30 | POST | `/api/v1/modules/lookup` | — | Batch lookup; body `{digests: [], signatures: []}` |
| 31 | POST | `/api/v1/auth/tokens` | api key | Exchange a static key for a short-lived JWT |
| 32 | GET | `/api/v1/version` | — | The server's API + `just-dna-format` contract versions, and its `mode` |
| 33 | POST | `/api/v1/orgs` … | bearer | Org create / members / role / settings / namespaces |
| 34 | GET/PUT/DELETE | `/api/v1/modules/{ns}/{name}[/versions/{v}]/reviews` | bearer (writes) | Reviews and audits |
| 35 | DELETE | `/api/v1/modules/{ns}/{name}/versions/{v}` | bearer | Hard-delete a version — **test instance only**, `405` on prod (0.12) |
| 36 | DELETE | `/api/v1/modules/{ns}/{name}` | bearer | Hard-delete every version — **test instance only** (0.12) |
| 37 | POST | `/api/v1/modules/{ns}/{name}/versions/{v}/readme` | bearer | Replace the card's readme prose (metadata, out of digest) (0.14) |
| 38 | POST | `/api/v1/admin/accounts/{account}/merge` | site admin | Fold a lost-key account into its owner's new one (0.28) |
| 39 | POST | `/api/v1/auth/rename` | bearer | Rename the caller's own handle; the old one stays reserved to it (0.28) |
| 40 | POST | `/api/v1/admin/accounts/{account}/rename` | site admin | Rename any account's handle, an org's included (0.28) |
| 41 | GET | `/api/v1/stats?namespace=&group=` | — | Catalog totals over what the listing shows (0.28) |
| 42 | GET | `/api/v1/admin/runs?command=&page=&per_page=` | site admin | The enricher-facing maintenance runs, newest first (0.28.3) |
| 43 | GET | `/api/v1/admin/runs/{run_id}` | site admin | One run's record and its structured per-module sweep (0.28.3) |
| 44 | GET | `/api/v1/admin/runs/{run_id}/log?tail=` | site admin | One run's `run.log` as text, paths scrubbed (0.28.3) |
| 45 | POST | `/api/v1/namespaces/{ns}/rename` | owner / site admin | Rename a namespace; the old name stays an alias that reads and publishes follow (0.29) |
| 46 | GET | `/api/v1/lanes/{lane}` | — | A snapshot lane's tables and the key columns each answers by (0.30) |
| 47 | POST | `/api/v1/lanes/{lane}/{table}` | — | Keyed lookup of a lane's rows, local or from its published repo (0.30) |
| 48 | GET | `/api/v1/variants?key=` | — | What every visible module says about one variant, with the disagreement marker (0.31) |
| 49 | GET | `/api/v1/genes/{symbol}/claims` | — | What every visible module says about the variants it names under a gene (0.31) |
| 50 | GET | `/api/v1/upgrade/status?state=&page=&per_page=` | — | Which current versions the upgrade sweep has not brought up to date, and why (0.32) |
| 51 | GET | `/api/v1/admin/deploy` | site admin | What the box runs, what it ran before, and how the last moves went (0.34) |
| 52 | POST | `/api/v1/admin/deploy` | site admin | Ask the box's supervisor to move the server to another release (0.34) |
| 53 | POST | `/api/v1/auth/rotate` | API key | Trade the calling key for a new one; the old one dies at once (0.34.1) |
| 54 | GET | `/api/v1/seqrepo/1/ping` | — | Whether this box serves reference bases (seqrepo's health check) (0.37) |
| 55 | GET | `/api/v1/seqrepo/1/metadata/{id}` | — | A GRCh38 primary's length and aliases, seqrepo's shape (0.37) |
| 56 | GET | `/api/v1/seqrepo/1/sequence/{id}?start=&end=` | — | Reference bases from the bound FASTA, at most 20,000 per request (0.37) |
| 57 | POST | `/api/v1/lanes/{lane}/{table}/range` | — | The Ensembl lane's variants in one GRCh38 window, bounded by rows (0.39) |

---

### 27. `POST /api/v1/modules/{ns}/{name}/validate`

Validate a spec server-side without publishing. Writes nothing, touches no network, and **the module
need not exist** — `{name}` is the name you intend to publish under. Requires `PUBLISH` on `{ns}`:
nothing is stored, but the real compiler runs over your CSVs, which is the same server CPU a publish
spends.

Multipart `files=` exactly as for publish, minus `version` — **or** a single `archive=` part
(`.tar.gz` / `.zip`), the same form `/versions/import` takes. Send one or the other; both together
is `422 ambiguous_upload`. Query: `?strict=` (default **true** — a dry run whose default disagrees
with the publish it predicts is a trap).

The archive form is not a convenience. `max_upload_bytes` bounds what crosses the wire (100 MiB since 0.38.5, 25
before) — a spec whose authored CSVs exceed it is a `413` sent raw and fine sent packed (the ClinVar panels:
34–180 MiB raw, 2–10 MB packed).
Before 0.11.1 only the publish routes accepted an archive, so those modules could be published but
never rehearsed.

```json
{
  "valid": true, "strict": true,
  "errors": [], "errors_summary": {}, "warnings": [],
  "info": ["dropped registry-owned `module.namespace` (the registry stamps it on publish)"],
  "stats": {"variant_count": 42, "gene_count": 3, "genes": ["…"], "categories": ["…"]},
  "format_version": "0.6.6",
  "format_advisory": null,
  "content_signature": "sha256:…",
  "name_matches_path": true,
  "published_as": [],
  "published_elsewhere": [],
  "would_publish_module_level": true
}
```

**`format_version` and `format_advisory` (0.22)** say which `just-dna-format` these findings were
graded against, and whether your side is newer. `format_version` is unconditional, because a
refusal an author cannot date is one they cannot act on. `format_advisory` is a sentence, present
only when the caller advertised a *newer* format than the instance holds **within the same minor** —
send `X-Format-Version` to get it; every `RegistryClient` already does.

**Why a patch gap needs saying at all (S18).** Every spec row model is `extra="forbid"`, and a
format patch may add a column: `StudyRow.curator` arrived in 0.6.5. An instance that predates it
rejects the column as `Extra inputs are not permitted` — pydantic's sentence for a **typo**, and
byte-identical to the one a misspelling gets. The version handshake passes the pair, correctly:
`contract_compatible` certifies that compiled artifacts and their digests interoperate, which within
a minor they do. It has never certified the authored row schema, which tightens at patch grain. So
the advisory carries that residue, and it is derived from the two version strings alone — never from
the findings beside it, which cannot tell the two causes apart. It rides on the `422 invalid_spec`
body from publish and import as well, where the refusal actually costs something.

Do not respond by stripping the column: that changes your authored bytes and moves the module's
`content_signature`, so the same module aimed at two instances would fork its content identity and
its `409 duplicate_content` claim. Align the client, or ask the operator to upgrade the instance.

`info` is what the server rewrote and accepted. `published_as` lists **every** version already built
from identical data, including earlier versions of this same module; `published_elsewhere` (0.16) is
the subset under a *different* `(namespace, name)`, which is the one publish refuses with
`409 duplicate_content`. On a test instance publish counts only your own account's versions, and since
0.38.4 so does this list (S42): another account's copy is in `published_as` alone, and production would
refuse over it. Rate bucket `validate` (60/h).

**The two lists exist because a review pass is not a duplicate.** A version that changes no data —
one `authorship` entry appended, nothing else — has the same `content_signature` as its predecessor,
and the publish gate allows that under the same module while refusing a re-list under another name.
Until 0.16 the pre-flight ran the lookup without that carve-out and answered `would_publish
{_module_level}: false` for a publish that then returned `201`, so an automated publisher branching
on the field declined its own legal publish (S10). The same-module hit is still *reported*, because
"this data is already published as 1.0.0" is how an author confirms they changed nothing.

**`would_publish_module_level` (0.13)** composes the three publish gates that do not scale with the
variant count — `valid` under `strict`, `name_matches_path`, and an empty `published_elsewhere` —
into the one field a CI job can branch on here. It is derived server-side, from the same expression
`/check` builds `would_publish` on, so the two cannot drift.

It is deliberately **not** `would_publish`, and the distinction is the point rather than pedantry:
this endpoint never runs the network tier, so `true` means *nothing module-level blocks a publish*,
never *a publish would succeed*. A reference-allele mismatch or a withdrawn rsID still refuses one,
and only `/check` can see those. Reading the weaker field as the stronger one is how a caller ships
an upload that was already doomed — an empty finding list and an unrun check render identically,
which is why the name says what it quantifies over. What it buys you is that it has **no ceiling and
costs no egress**, so it answers for a panel far too large to check online (S1).

### 28. `POST /api/v1/modules/{ns}/{name}/check`

The full dry run: everything `/validate` does, plus what only the network tier can see — an authored
reference allele against the actual genome, `clin_sig` against ClinVar, rsIDs dbSNP has merged away,
GA4GH allele-identity coverage.

Body: `files=` or `archive=`, exactly as `/validate` — see there for why the compressed form exists.

Query: `?strict=` `?offline=` `?frequencies=` `?literature=` `?identifiers=` `?acmg=` `?pgx=`
`?declared_use=`.

The five optional passes are opt-in because each has a cost the base run does not, and each degrades
rather than failing — a pass that could not run reports **why**, in its own `warnings`, and never
reports a clean result it did not earn:

| Pass | Offline | What a missing prerequisite looks like |
|---|---|---|
| `?frequencies=` | no-op | gnomAD is online-only and there is no snapshot to ship (the v4.1 sites VCFs are 58 GB / 742 GB); `skipped_offline: true` |
| `?literature=` | no-op | PubMed / Europe PMC / Crossref are live; a PGx-only module carries no `studies.csv`, which is a note, not a defect |
| `?identifiers=` | no-op | OLS4 and HGNC are live and neither publishes a snapshot, so offline the pass reports that nothing was **asked** — `clean: null`, not `clean: true` |
| `?acmg=` | **works with a snapshot** | needs `REGISTRY_ACMG_SNAPSHOT_DIR` (build it with `just-dna-enricher acmg build`); without one, `checked: 0` and a warning — *unchecked*, never *clean* |
| `?pgx=` | **works with snapshots** | each leg is snapshot → live → skipped-with-a-reason; `REGISTRY_CPIC_CACHE` / `REGISTRY_PHARMVAR_CACHE` / `REGISTRY_CLINPGX_CACHE`. ClinGen dosage alone is live-only |

**`unreachable` (0.17) is the same rule for a source that answers nothing.** A missing prerequisite is
one story; a 5xx, a timeout or a refused connection is another, and both end with a pass that reported
no findings. Each check object carries `unreachable` — the sources it asked and got no answer from — so
`covered: 0` beside `missing: []` can be told from gnomAD genuinely holding none of those alleles. Read
it before believing any empty list on a pass, exactly as you read `clin_sig_not_checked` before
believing `clin_sig_conflicts: []`. Two notes:

* **This is a `200`.** Until 0.17 it was a `500`: each pass adapter caught the pass's own error type
  while the pass let its *client's* type through, so an outage upstream failed the endpoint whose whole
  job is to report. An outage never moves `would_publish` either — it is a degradation of the report,
  not a finding about the module.
* **An empty `unreachable` does not mean the pass ran cleanly** — it means no source was *asked and
  unanswered*. A pass can also decline for a reason that is nobody's outage: offline with no snapshot,
  a licence gate, a module with no table to check. Those are `skipped` and `warnings`, and on `?acmg=`
  the distinction is upstream's own: `no_reference` (nothing to compare against — build a snapshot with
  `just-dna-enricher acmg build`) is reported as a warning naming it, not as `unreachable`, because the
  remedy is a file rather than a network.
* **On `?pgx=` it is per leg.** The three passes behind it run independently, so one source's outage no
  longer costs the others their findings, and `routes` still lists only what answered. ClinPGx never appears in
  `unreachable`: the API was retired, so it has no live route to be unreachable on, and its failures are
  skips with a reason.

**`?literature=true` carries `titles_as_quotes` (0.20), and it is the field to read before believing
`quotes_found`.** A `provenance_quote` that is the cited article's own title appears in that article's
fulltext by construction, so the grounding check *cannot* fail on it: the pass returns
`quotes_authored == quotes_found` with `quotes_unchecked: 0` while nothing about the claim has been
evidenced. `titles_as_quotes` lists the PMIDs where that happened. Same contract as
`clin_sig_not_checked` and `unreachable` — a number produced by two opposite histories gets a sibling
saying which — and, like every other finding on this pass, it never moves `would_publish`: it is a
defect in the module's evidence for an author to fix, not grounds for this server to refuse a publish.
The discriminator upstream uses is the article's **metadata**, not the shape of the string, because
length cannot separate a 17-word title from a 17-word sentence. After replacing such a quote, delete the article's row
from the spec's `literature.csv` before the next run: a stored row is fetched again only when the number of its quotes changes,
so the new quote would keep the title's "found" (upstream RM809, to be fixed in format 0.17).

**`?repeat_bands=`, `?drug_labels=`, `?variant_impact=` (0.40)** compare the module's own claims with one
authority's snapshot: STRchive's repeat bands, the drug labels of five regulators, AlphaGenome's AVI scores. All three
answer `{release, compared, not_checked, findings, withheld, withheld_count, sides, side_counts, unreachable, retired, warnings}`. Read `compared` first:
`0` beside empty `findings` found nothing out, and `not_checked` or `warnings` says why. `withheld` is what could not
be compared, never an absence. `drug_labels` needs `declared_use`, and `commercial` is `422 license_refused`.
`withheld` lists the first 500 and `withheld_count` counts all. With `impact_threshold` (PHRED), `variant_impact` says in
`sides` which side each allele is on: `{variant, side, tier, phred_lo, phred_hi, phred}`, `side` being `above`, `below` or
`straddles` (the stored score is an interval that spans the threshold); `side_counts` counts all, `sides` lists the first
500 (0.44). A straddling allele is asked of AlphaGenome's Atlas only on `offline=false`, where the operator opened it, and
under **your own** `declared_use=non_commercial`: with none it stays `not_permitted`, `commercial` is `422 license_refused`,
and the server's own declaration is never used. At most 20 are asked per request; over that none is.
**`?litvar=` (0.40, online)** counts papers per locus, for at most 60 rsIDs (over that it asks nothing and says so): `tier`
is `allele`, `position`, `absent` or `unchecked`, and a position's papers are never the allele's. It is coverage, not
evidence. None of the four moves `would_publish`.

`?identifiers=true` checks authored `trait_efo_id` CURIEs against OLS4 and `gene` symbols against
HGNC — the generalization of "is the source stale?" from datasets to identifiers, since an EFO
retirement or an HGNC rename leaves a module well-formed and quietly out of date. rsIDs are **not**
here: they are checked inside `enrich()` and land on `enrichment.stale_rsids`, because their verdict
belongs on `resolution.csv`'s own columns. A CURIE in an ontology this tier has no route for comes
back under `unchecked` rather than as a finding. **Nothing it reports moves `would_publish`** — a
publish does not run this pass, so a finding predicts nothing about one.

Since 0.13 the same pass answers a second question: **does a row's `gene` name the chromosome the row's
own variant sits on?** `gene_loci` carries one line per row where it does not. This is a different axis
from `stale_genes`, which asks only whether HGNC still approves the symbol — a row can pair an approved
symbol with a variant on another chromosome and satisfy every other check, since both halves are true
and only the relationship between them is false. That is the shape a machine-written citation fails in:
a real gene name beside an invented rs number, which resolves anyway because dbSNP is dense enough that
almost any number hits something. Chromosome granularity only, deliberately — a row may legitimately
name a distal regulatory target (`rs1421085` sits in an *FTO* intron and acts on *IRX3*/*IRX5*), and a
pseudoautosomal gene's X/Y disagreement is a spelling rather than a contradiction. `gene_loci_not_checked`
says why the comparison did not run, on the same contract as `clin_sig_not_checked`; an rsID-only row is
compared using the `resolution.csv` the run just produced, and nothing is fetched for it.

`?pgx=true` cross-checks authored PGx assertions against PharmVar, CPIC, ClinPGx and ClinGen dosage.
**Provision its snapshots if you host this endpoint.** Without them the only alternatives are fetching
a source that forbids sale live, per request, on the operator's own acceptance and personal PharmVar
key, or skipping the check — and every published rate figure for these is per IP, so a server
multiplies its callers onto one allowance rather than each getting their own. They are small (CPIC
~256 KB) and `registry warm-caches --pgx --apply --use non_commercial` pulls them.

Two consequences worth reading:

* **`routes`** says `snapshot` or `live` per source. Recorded rather than implied, because a pinned
  file and a live API can differ by a release. It records what *answered*, so a leg that fell over gains
  no entry — that is `unreachable`.
* **PharmVar needs no key when a snapshot is present**, which is the configuration a public
  deployment wants: that key is personal and non-transferable under PharmVar's terms §2, so serving
  third parties on it is the thing to avoid. It is also the one cache the registry cannot pull for
  you — nothing is published, because the bulk data comes down under that same key. Build it once
  with `just-dna-enricher pharmvar build`.

Prefer the **ACMG snapshot** to the scrape even online: NCBI's page still serves SF v3.2 while ACMG
published v3.3 in June 2025, so a disagreement against the page is as likely to mean the list is old
as that the module is wrong. Those are reported apart, under `unverifiable` rather than `mismatches`,
and never count against `would_publish`. **`acmg.clean` is a plain bool, so it is `true` when
nothing was checked** — read `checked` and `unreachable` beside it. It stays a bool deliberately:
narrowing a published field to the tri-state `identifiers.clean` carries would break every client
branching on it.

**`declared_use` is a third axis, orthogonal to `strict` and `offline`** (format Principle 5):
`strict` says how hard to fail on a finding, this says who is using the data and why, and it is
checked at *acquisition*, because that is when a data-usage policy is accepted. PharmVar and ClinPGx are
CC BY-SA **plus a no-sale clause** (CPIC's own curation and ClinGen are CC0, so those legs run without a
declaration; CPIC since 0.45, upstream RM721; one refused source still refuses the whole request), so:

| `declared_use` | effect on a source that forbids sale |
|---|---|
| `unstated` (default) | **skipped**, with a reason — the registry will not declare a purpose on your behalf |
| `non_commercial` | fetched, and the declaration recorded |
| `commercial` | **`422 license_refused`**, nothing fetched |

Defaults to the deployment's `REGISTRY_DECLARED_USE`. A value outside the three is
`422 invalid_declared_use` — checked here rather than passed through, because the hyphenated
`non-commercial` (the enricher CLI's user-facing spelling) is the likely typo and an unrecognized
declaration must never resolve to anything other than a refusal. **PharmVar has no on/off switch** — the
presence of `PHARMVAR_API_KEY` on the server *is* the switch, so a flag can never disagree with
reality; unset simply means CPIC carries the check alone. That key is personal to a PharmVar account
under their terms §2, so on a public deployment it means third parties query PharmVar on the
operator's account.

**The enricher always runs `best_effort`, whatever `?strict=` says.** Strict enrichment *raises*, and
an endpoint whose purpose is to report cannot run in a mode that refuses to finish. `strict` grades
the validation findings and decides whether unresolved positions count against `would_publish`.

```json
{
  "validation": { "…as above…" },
  "enrichment": {
    "mode": "best_effort", "offline": true,
    "unresolved": [], "unreachable_rsids": [],
    "allele_mismatches": [],
    "unanchored_rsids": [], "non_nucleotide_rsids": [], "reference_rejected_loci": [],
    "placement": {"witnesses": [], "compared": 0, "placed": 0, "contested": [], "withheld": [],
                  "undecided": [], "single_witness": [], "not_asked": [],
                  "not_checked": "nothing_to_check", "notes": []},
    "spelling": {"checked": 1, "unknown": 0, "respelled": [], "findings": []},
    "spellable_deletions": [], "spellable_deletions_not_checked": null,
    "ref_mismatches": [], "clin_sig_conflicts": [],
    "clin_sig_not_checked": null, "stale_rsids": [],
    "vrs": {"alleles": 57, "identified": 55, "complete": false,
            "unmintable_reasons": {"indel/MNV: needs the reference sequence": 2}},
    "sources": ["cache"]
  },
  "would_publish": true,
  "elapsed_seconds": 0.21
}
```

`vrs` is the enricher's own coverage, not a recount — the same numbers the compiler stamps into
`manifest.compilation.vrs_alleles` / `vrs_alleles_identified`, so a dry run cannot disagree with the
publish it predicts. `unmintable_reasons` is the half that tells a publisher whether to act: an indel
with no sequence proxy, or a build with no refget table, is the tier's own limit and no authored edit
clears it, so a shortfall never counts against `would_publish`.

**`unreachable_rsids` (0.13) is the field to read before believing `unresolved`.** `unresolved` names
keys with no position and says nothing about why, so it reads as "no such locus" even when the truth is
that nothing came back: through enricher 0.5.3 a failed Ensembl request and an Ensembl that answered
"no GRCh38 locus" were the same result. They now differ, and only one of them may resolve on a re-run.
On `?offline=true` nothing is asked of live Ensembl, and since format 0.11 the field lists the rsIDs the box's own
snapshots could not place (an unreadable Ensembl lane, or ClinVar as the only reference): there it means *the
operator repairs the lane*, and a re-run answers the same (0.39.1). It does **not** soften `would_publish` — under
`?strict=true` an unresolved key still refuses, because the publish really would refuse — but online a `false`
verdict beside a non-empty `unreachable_rsids` means *re-run*, not *go author coordinates*. The same
reason appears in prose on `notes`, and on the publish path in the `422`'s hint.

**`allele_mismatches` (0.28): the source has the rsID, and the genotype does not fit.** Each entry names the
rsID, the authored genotype, the loci and alleles the source offered, and `strand_flip` (true when the
genotype fits on the other strand; false means *not established*). Every such rsID is also in `unresolved`.
It is an answer, so a re-run repeats it.

**Four more reasons a key is in `unresolved`, from format 0.8 (registry 0.28): the source answered and the
answer was withheld.** Each list is a subset of `unresolved`, and they are disjoint. `unanchored_rsids`:
live Ensembl gave an indel whose anchor base could not be read, so no locus was written; this one is
transient and worth a re-run. `non_nucleotide_rsids`: no allele the sources give is a base, so dbSNP
records no variation there. `reference_rejected_loci` (per locus, `<rsid> <chrom>:<start>`): the reference
shows the indel there is a different event of the same size from the authored genotype's.
`placement.withheld`: two authorities place the indel as different events, so neither placement was
written. Those last three are answers, and a re-run repeats them; the `422`'s hint says so. Read
`placement.not_checked` and `placement.compared` before believing an empty `placement.contested`: with
nothing compared, the empty list is not a finding.

**`clin_sig_not_checked` is the field to read before believing `clin_sig_conflicts: []`.** An empty
conflict list means two opposite things — "compared everything, nothing disagreed" and "never
compared" — and only one of them is reassuring. `null` means the check genuinely ran. Otherwise it is
`not_requested` (the operator set `REGISTRY_ENRICH_VERIFY_CLINSIG=false`), `no_snapshot` (no ClinVar
snapshot on this deployment — `registry warm-caches --apply`), or prose saying the module declares it
was drafted from the very snapshot the check reads, which makes the comparison a value against itself
and its zero structurally guaranteed. The same reason appears in prose on `notes`. None of them
counts against `would_publish`: a check the *operator* disabled is not a defect in the module.

**Then read `clin_sig_comparison` (0.40)**: `compared`, `no_record`, `not_asked` and `not_asked_reasons` (a count per
reason; a new reason may appear). A check that ran can have asked nothing, so an empty conflict list with
`compared: 0` found nothing out. `null` when the check did not run. `frequencies.unanswered` is the same rule for
gnomAD: alleles it answered with an error, never in `missing`.

**More siblings since 0.40.** `hla_assignment` (null when the module names no HLA allele): `findings` is the count of
names deleted or never assigned in `release`, and null, with `skipped` saying why, where nothing was compared.
`answer_usage` lists, per source and release, the subjects served from this registry's stored answers and those asked
live. `live_asked` on `stale_rsids` and `rsid_warnings` is `false` when dbSNP did not answer and its history did; `replayed`
(0.44) beside it is `true` when this registry's stored answer served, for the dbSNP build in force.
`literature.quotes_checked` is what `quotes_found` is out of; `quotes_unexamined` is the part of `quotes_unchecked` no
run has read. `quotes_not_found` (0.46) names the citations whose text and supplementary files were all read and lack a quote: the
claim to look at first. `fulltext_misses` names the PMIDs whose text lacks it while a supplementary file went unsearched, so it is unchecked.
`literature.unread_supplements` (0.44), `{citation: {reason: [file, ...]}}`: the check now also looks in an open-access article's
supplementary files, and these are the ones it did not read. A quote not found on such an article is unchecked, not missing. The
server reads at most `REGISTRY_LITERATURE_SUPPLEMENT_MAX_BYTES` per article (20 MB unless the operator changed it).

**`spellable_deletions` (0.44)** lists each symbolic deletion (`<DEL:10>`) the reference spells as plain alleles
(`{chrom, start, token, ref, alt}`), which is what a VCF states and a symbolic allele does not match. Nothing is
rewritten. When `spellable_deletions_not_checked` is set the list is **partial**: `no_reference` means part of the
reference could not be read, `unsupported` that none is readable for the module's build.

`would_publish` is the field a CI job should branch on — it is derived server-side so the
strict-publish contract lives in one place.

**Expensive, and the cost lands on the whole deployment.** gnomAD is unauthenticated and throttles
by IP against a published 10-per-60s budget — there is no API key to raise it — so an overspend limits
*the server*, not the caller who caused it. Pacing is ~6s per 20 variants, so
`?frequencies=true` can take minutes. Rate bucket `enrich` (5/h) *plus* a process-wide concurrency
gate (`enrich_max_concurrency`, default 1) — the bucket bounds one caller, the gate bounds the
server. An invalid spec short-circuits before any of it is spent (`skipped_reason: "invalid_spec"`),
and a module over `enrich_max_variants` is refused with `422 too_many_variants`. A
`503 enrichment_busy` hands the `enrich` token back (0.26): the bucket prices a run, and none
happened. **For a batch, `validate` is the pre-flight** — its bucket is an order of magnitude larger
and it runs no network tier — and `check` is for one module at a time.

**That ceiling bounds pacing, so since 0.13 it applies to online runs only.** `?offline=true` issues
no outbound request for it to bound, and measured with the suite's socket tripwire armed an offline
run costs ~5s at 40,000 subjects, linear — under 2% of `enrich_timeout_seconds`, which together with
the concurrency gate is what actually bounds offline CPU. So a panel too large to check online is
still checkable against whatever snapshots the deployment holds. And an online refusal is no longer
empty-handed: the `422` body carries `subject_count`, `limit`, the full `validation` report and
`would_publish_module_level`, all of which the server had computed before refusing. The `error` code
is unchanged, so a client branching on it is unaffected.

The cap counts
**enrichment subjects**, not `variants.csv` rows: the enricher also asks about `pharm_variants.csv`,
`haplotypes.csv`, `haplotype_open_positions.csv` (0.44) and `heteroplasmy.csv`, so a PGx module with no `variants.csv` is not a module with
nothing to enrich. It is an upper bound — subjects are de-duplicated by `variant_key` downstream, so a
locus named in three tables counts three times here and is asked once.

### 29a. `POST /api/v1/modules/{ns}/{name}/derived`  *(bearer)*
Run the network tier over an uploaded spec and return its derived tables as a `.tar.gz`.

Multipart, both wire forms: loose `files=` parts or one `archive=`. `PUBLISH` on `{ns}`, the `enrich`
bucket, and the same gate lane as `/check` — `503 enrichment_busy` on a full gate,
`504 enrichment_timeout` past `enrich_timeout_seconds` — because the cost to the deployment is the
same.

**Why the route exists.** The compiler never fetches, so `resolution.csv` is what places
rsID-authored rows onto coordinates, and producing it needs the Ensembl and ClinVar snapshots. Those
run to tens of gigabytes across fifteen lanes; this box has them and an author's laptop does not. So
the tables have to *travel with* a spec for that spec to compile anywhere else, and until now the
only way to get them was to become a provisioned box. `GET /caches` says which lanes this deployment
actually holds before you ask.

```
derived/resolution.csv              # what places rsID-authored rows onto coordinates
derived/clin_sig_concordance.csv    # and the other fact sidecars the run produced
derived/verification.json
check.json                          # the validation report + {name, sha256, size} per member
WHERE-THIS-CAME-FROM.md             # the one caveat that bites; see below
```

- **It runs what a publish runs, not what `/check` runs.** `normalize_spec` then `enrich_spec`, and
  deliberately none of the opt-in check passes (frequencies, literature, identifiers, ACMG, PGx):
  those are egress spent producing a *verdict*, and a caller asking for the tree did not ask for one.
  Use `/check` for the verdict. Sharing the normalize-then-enrich order is what keeps the two from
  describing different specs.
- **The folder is a consequence of the contents, never a promise ahead of them** — the same rule
  `download(layout="split")` follows. A module that authors its own coordinates and needs no sidecars
  gets a report and a note and no `derived/` at all, which is the honest answer.
- **`check.json`'s `files_absent` names every derived table this run did not produce**, because
  absence in the archive has two histories and the bytes cannot show which: the module has nothing to
  say on that axis, or the pass behind it could not run. `enrichment.notes` carries the reason
  wherever a pass recorded one — and some skips leave no note at all, since a gated source whose
  credential this deployment lacks writes nothing and says nothing. So read an entry there as *"not
  produced here"*, never as *"this module has none"*; `GET /caches` answers the snapshot half of why.
- **The licence ledger always arrives as `licensing.csv`, never `sources.csv`.** The deprecated
  spelling is never emitted, so a consumer resolving the member name against a spec that still
  carries the old one finds nothing, reports no change, and writes under the other name. Resolve the
  name rather than string-matching it: `layout.SIDECAR_SPELLINGS` and `layout.DEPRECATED_SPELLINGS`
  have been there since 0.6 and do it portably, and `layout.sidecar_key()` does it in one call **from
  format 0.7.0** — it does not exist before that, so a consumer on 0.6.x wants the two constants. The
  archive's note says the same.
- **`check.json`'s `enrichment.subjects`** (0.45, and on `/check`'s `enrichment`) is how many distinct variants the
  run considered. `0` beside `fully_resolved: true` means nothing needed a position; `null` is not counted.
- **`check.json`'s digests let a caller verify what arrived; they are not an attestation.** There is
  no manifest before a compile. Attestation is the publish's — to hold this service to *"these are
  the bytes it would have compiled"*, publish and compare `artifact.digest`.
- **A spec too broken to enrich is a `422` carrying the `ValidationResult` errors**, not a `200` with
  an empty archive. That is deliberately the opposite of `/validate` and `/check` and not a
  contradiction of them: their contract is to *report* a finding, so a finding is a `200`. This
  route's contract is to *produce*, and a spec that cannot be enriched produces nothing.
- **The caveat in the note file, because it is the likeliest support ticket.**
  `derived/licensing.csv` is genuinely both provenances — your authored rows with the enricher's
  merged in. If your spec directory still carries its own `sources.csv` you now hold two spellings of
  one fact table, and `layout.resolve_sidecar` **raises** rather than preferring one, so the next
  upload is a `422` rather than a publish. Keep the file from here and drop the old spelling.

`registry-client derived <ns> <name> <spec_dir>` unpacks it over the spec directory, which is the
point: the module then compiles where it sits. `--out` writes the archive instead.

### 29b. `POST /api/v1/drafts?source=…`  *(bearer)*
Append drafted rows to an uploaded spec, from a source this deployment holds a snapshot for.

`source` is one of `clinvar`, `pubmind`, `civic`, `mitomap-miss`, `clinpgx`, `cpic`, `strchive`, `gwas` (0.44, below) —
the enricher's own `draft-panel --source` vocabulary with its three standalone drafting commands
folded in. Multipart, both wire forms. Returns `application/gzip` of the drafted tree with
`draft-report.json` at its root.

**Not namespace-scoped**, and the only route here that is not: a draft is not about a published
module, so there is no namespace for a capability to be about. `require_account` — any authenticated
caller — in the `draft` bucket (10/h). Anonymous is refused for a stated reason: drafting reads
licence-gated snapshots this deployment acquired under **its own** declared use, and an anonymous
drafter would make the box a free panel generator whose licence acceptance belongs to somebody else.

- **What comes back will not validate yet, and that is the design.** Drafted rows carry
  `<<REPLACE>>` wherever only a curator can decide the value. `validates: false` is stated in the
  report rather than left to be inferred, and `needs_curation` names the tables that actually hold a
  placeholder — read off the bytes, because not every drafted table has one. A ClinVar draft writes
  `variants.csv` (genotype and conclusion: a curator's) *and* `studies.csv` (rsid and pmid: nobody's
  judgement), so naming both would send an author to fill cells that are already complete.
- **Stateless, which is the safety argument.** A re-draft over an existing spec appends corrected
  rows *beside* the ones they supersede. Nothing is held between calls: you upload a tree, the
  drafter appends into that tree, the tree comes back. Draft into a fresh spec directory; if you
  draft into one that already carries drafted rows, the `already_present` and `differs` counts (`repeated_in_batch`,
  since 0.42, is a key this very draft repeated) are
  how you see it. `?dry_run=true` reports and writes nothing — and says so in `next_step`, because a
  dry run's empty `needs_curation` means "nothing was written", not "nothing is owed".
- **The report counts what the drafter held back** (0.39). `withheld` is upstream's own account, reason to count, its
  zeros measured; `null` is a drafter that keeps none (ClinPGx, CPIC), and MITOMAP adds `withheld_brackets`. ClinVar
  counts the citation links it excluded (format 0.12): a reason counted `null` could not be measured on that build, and
  `{}` means the citation table was not consulted. Since 0.40 `unjudged_links` counts the links it kept without knowing
  their role, since 0.42 CIViC's `folded_variants` and `folded_studies` count evidence items that share another's row, and `panel_provenance` is the block to copy into `module_spec.yaml` (both null for other sources).
  `offline` is always `true`: no live registry is asked. Where CIViC rows were held back for that reason alone
  (`caid_unresolved`), `next_step` also says how to try them from your own machine.
- **Snapshot-only by construction.** `download=False` and `offline=True` are forced, so the route
  makes no outbound request, takes no enrichment permit, and cannot be slowed by a running `/check`.
  A lane this deployment lacks is **`503 snapshot_unavailable`** naming the lane, its route and the
  route's recorded reason — deliberately not `enrichment_unavailable`, which means the tier is not
  installed at all. `GET /caches` answers which lanes are here before you ask.
- **A parameter the chosen source does not read is `422 param_not_for_source`**, carrying both what
  was rejected and what that source does accept. A silently dropped `min_evidence_level` produces a
  draft answering a different question from the one asked.
- **A CPIC draft depends on `declared_use`** (0.45, upstream RM721). Its curation tables are CC0 and come under any declaration;
  `haplotypes.csv` and `haplotype_open_positions.csv` come only with `non_commercial`, with a second licence row, `cpic_definitions`,
  that refuses a sale. Otherwise the report's `warnings` says they were withheld. `definitions=false` (format 0.16, upstream RM755) leaves
  them out under `non_commercial` too; `definitions=true` with any other declaration is `422 draft_failed`, nothing written.
- Gene arity is checked up front: `cpic` drafts exactly one gene per call, `clinvar` and `pubmind`
  need at least one, the rest are optional. `422 gene_count` rather than an error from inside a
  drafter.

`registry-client draft <spec_dir> --source clinvar -g F5` unpacks the result over the spec directory
and prints what was appended, what was already there, and what differs and was left alone.

**`source=gwas` (0.44)** takes exactly one `gene` or one `trait` (an ontology id, matched exactly), and `include_flank`, `max_p` and
`max_variants` (default 200; `422 max_variants_over_limit` past `REGISTRY_ENRICH_MAX_VARIANTS`). It reads the `gwas_catalog` lane and writes two
tables: `variants.csv` rows holding an rsID and its gene, and `gwas_effects.csv`. The report gains
`gwas_effects: {dataset, rows, without_association, error, drawn}`: `rows` is the whole table, any the upload held included; `rows: null` is not run (a dry run, or nothing drawn), and `error` is a
failure after `variants.csv` was written. `warnings` says which associations drafted nothing. More than one gene, both, or neither is
`422 gene_count`; more variants than `max_variants` is `422 draft_failed` with the count, nothing written.

### 29c–i. `/api/v1/hint/*`
The enricher's authoring lookups, answered from this deployment's snapshots. Named `hint`, not
`lookup`: `/modules/lookup` already means *"is this content published?"*, and `hint` is the
enricher's own word for this surface.

| route | answers |
|---|---|
| `GET /hint/variant` | validity, coordinates, alleles, clinical calls, frequencies |
| `POST /hint/variants` | the same for many keys — snapshot first, live for misses with `offline=false` |
| `GET /hint/citation` | does this citation exist, and *which paper is it* |
| `GET /hint/gene` · `GET /hint/trait` | HGNC symbol / OLS4 CURIE currency |
| `GET /hint/litvar?gene=` | LitVar's nodes under a gene by tier (0.40): `tiers` and `total` count all, `nodes` lists the first `limit`. `503 upstream_unavailable` when LitVar does not answer |
| `GET /hint/eqtl?chrom=&start=&ref=&alt=` | what GTEx v8 says of one placed GRCh38 allele (0.45): `state` is `significant`, `tested_null` or `untested`. `gene_id` (an Ensembl id, never a symbol) and `tissue` narrow the scope. Every `slope` is on `effect_allele`, GTEx's ALT, which is your `ref` where GTEx spells the substitution the other way round. Anonymous, from the snapshot. `503 snapshot_unavailable` where the server does not hold the lane, `503 lane_unreadable`, `422 bad_query` |
| `GET /hint/old-assembly` | an hg19 coordinate to an rs-number |

**Nothing is written and nothing is decided.** Every suggestion comes back as an entry in
`alterations` with `applied: false` and a `refusal` saying why the value is the author's to type. That
is not fastidiousness: almost every fact here is cross-examined later by a check that only works
because the author wrote it *independently*, so filling a cell from the same oracle the checker
consults turns that check into a tautology. A one-to-many rsID returns every locus rather than
picking one, and a position matching several rsIDs returns every candidate.

**Three tiers, and the free one is the product:**

| tier | may set | metered by |
|---|---|---|
| anonymous | `offline=true` only | the `hint` request bucket |
| authenticated | `offline=false` | bucket + the per-upstream pace ledger |
| authenticated, and `REGISTRY_HINT_ALLOW_GNOMAD=true` | `frequencies=true` | as above, with gnomAD's own tiny allowance |

A thin client with no Ensembl snapshot getting an rsID placed onto a coordinate, for free, at zero
egress to anyone, is this surface working exactly as designed. Anonymous *online* is refused on both
instances and does not vary by mode: gnomAD rate-limits by IP and sells no key at any price, so one
anonymous caller could throttle every publisher on the box, and the cooldown needs a stable identity
(a shared NAT makes the IP branch worthless as a key).

**`cost` is on every answer, including when it is empty.**

```json
"cost": {"charged": {}, "served_from": ["ensembl"], "limit": null, "waited_seconds": 0.0, "remedy": null}
```

An empty `charged` is the field that teaches a client which of its traffic is free — without it,
*"you are being throttled"* has two opposite histories (spent egress, or the plain request bucket)
with opposite remedies, and `limit` is the sibling that tells them apart. Units are **per upstream and
not exchangeable**: one fungible counter would let a caller spend gnomAD's unbuyable ten-per-minute
allowance at the price of a three-per-second NCBI call.

**Past the daily allowance the pace decays rather than stopping.** The minimum interval between
charged calls is the upstream's *own* spacing doubled once per tier, so *"4× gnomAD's own interval"*
is actionable where a bare number is arbitrary. A wait under `hint_inline_wait_seconds` is absorbed by
the server; a longer one is `429 hint_pace_decayed` with `Retry-After` and a remedy that is honest for
that upstream — gnomAD sells no key, NCBI's key paces whoever holds it, OLS4 and HGNC issue none. The
one remedy true everywhere is to provision the snapshot or run the enricher yourself. A day finished
over the allowance halves the next day's; a clean day restores it in full.

**Use the batch, not a loop.** An online single lookup egresses unconditionally — dbSNP merge status
has no snapshot in this tree, so that leg runs whatever the cache said — while `POST /hint/variants`
runs the offline pass over every key at no cost and goes online only for what missed. On a
provisioned deployment a whole module's worth of keys comes back charging nothing. **The online pass
runs only when asked:** `offline` defaults to `true` on the batch route as on every hint, so a batch
sent without `offline=false` (and a token, the authenticated tier above) is the offline pass alone,
and a key no snapshot holds comes back unplaced with the enricher's note that it ran offline. Even
online, a key a snapshot answered gets no rsID-currency answer. `frequencies` is
refused in a batch outright: at six seconds per key it cannot finish inside a request.

**No filesystem path appears in any hint**, and since enricher 0.7 that is upstream's design rather
than our audit. `checked` is a set of **labels** — a lane name, or a live source like `ensembl-live` —
and `snapshots` is the label → path map, which this service **never serializes**. One scrub survives
because upstream keeps a third-party error's own first line as evidence, and it may name a file.

**These are registry models, not the enricher's types — a consumer needs a thin translation.** Every
field the enricher reports survives but those the table names:

| enricher | here | why |
|---|---|---|
| `VariantHint.rsid_status` (a `RsidStatus`) | `rsid_state` + `rsid_current` + `rsid_live_asked` | flattened, so a consumer does not need the dataclass; since 0.40 also `rsid_warning`, `rsid_warning_code`, `rsid_source_release` and `rsid_history_targets` (more than one: a split) |
| `VariantHint.checked` (labels, since 0.7) | `cost.served_from` | a rename, not a scrub — it belongs with what the answer cost |
| `VariantHint.snapshots` (label → path) | *(dropped)* | the one field carrying paths; upstream built it to be droppable |
| `OldAssemblyHint.recovery` (an `RsidRecovery`) | its fields, inlined | same reason as `rsid_status` |
| `VariantHint.source` | `source` | the link that placed the variant |
| `RsidStatus.live_asked` | `rsid_live_asked` | since 0.39: whether dbSNP was asked live, or a snapshot spoke. `true` includes an answer this server stored earlier; `rsid_replayed` tells the two apart |
| `RsidStatus.replayed` | `rsid_replayed` | since 0.44: `true`, this server's stored answer for the dbSNP build in force; `false`, asked now; `null`, no completed live batch, or it cannot be said |
| `TraitStatus.consider` | `consider` | since 0.39: an obsolete term's candidates to review, never a successor |
| `RsidRecovery.starting_here` | `starting_here` | since 0.39: records at this position with other alleles, never candidates |
| `RsidRecovery.service_error` | `service_error` | since 0.39: the GRCh37 service's own error, scrubbed of paths |
| — | `cost` | new here: what the answer spent and where it came from |
| — | `ambiguous` | the enricher exposes it as a property, so it does not survive serialization |

`findings` and `alterations` keep their names but are lists of plain objects rather than `Finding` /
`Alteration` dataclasses: `{level, column, message, code}` (`code` since 0.42: upstream's warning code, `null` where it names none; match it,
never the message) and `{column, value, source, applied, refusal,
note}` — the latter is the enricher's own `as_report_rows` shape, scrubbed. `CitationHintReport` is
field-for-field `CitationHint` plus `cost`.

### 29–30. `GET`/`POST /api/v1/modules/lookup`

Two identities, one endpoint, because they answer different questions:

* **`digest`** names the *compiled bytes*. It moves when the same spec is recompiled against a
  different reference, and it embeds the module name — so it moves on a rename too. It can also move
  on a plain recompile of an unchanged spec: a module that authors no `sources.csv` gets a fresh one
  from the enricher each time, carrying a `fetched_at` stamped to the second. Use it to ask *which
  published version has exactly these bytes*, never *is this data already here*.
* **`signature`** names the *authored rows*. Name-, reference- and metadata-independent, and what
  publish gates `409 duplicate_content` on — so it is the only one that can predict a rejection. A
  client computes it locally with `just_dna_compiler.compiler.content_signature(spec_dir)`, no upload
  and no recompile.

`GET` takes exactly one of the two (`422 lookup_needs_one_key` otherwise) and returns
`{digest, signature, matches: [{namespace, name, version, yanked}]}`. `POST` takes
`{digests: [], signatures: []}` — mixed is fine and usually what you want — and returns `{results: [...]}`,
each list capped at `lookup_batch_max`. Anonymous: a content signature is not a secret, and someone
about to publish a duplicate should not need an account to find that out.

---

### 1. `GET /health`
No prefix, no auth. Liveness, and since 0.13 enough to run a deployment from without opening a shell.

```json
{
  "status": "ok",
  "version": "0.13.0",
  "mode": "prod",
  "storage": "local",
  "uptime_seconds": 84213.5,
  "enrichment": {"active": 0, "queued": 0, "limit": 1},
  "catalog": {"modules": 12, "versions": 31, "yanked": 2, "namespaces": 4}
}
```

- **`mode`** is `prod` or `test`. It is the field that says *which deployment answered*, and it
  exists because with both instances live the two were otherwise byte-identical here. `GET
  /api/v1/version` reports it too; `RegistryClient(expect_mode=…)` asserts it.
- **`enrichment`** is the process-wide gate: permits in use, publishes queued behind them, and the
  ceiling (`enrich_max_concurrency`). `active == limit` is what a caller meets as
  `503 enrichment_busy`.
- **`catalog`** counts only what a reader could already enumerate through the listing routes —
  account and key counts are deliberately **not** here, since this endpoint is unauthenticated.
  `versions` includes yanked ones, with `yanked` beside it rather than subtracted out.
- **`status` is `degraded`, not a 5xx, when the catalog cannot be counted.** `catalog` is then
  `null` and `degraded_reason` names the failure. A liveness probe that fails on a sick database
  tells a balancer to pull a process that is still serving, and withholds the diagnosis exactly
  when it is wanted. Probe on the **HTTP status**; read `status` to decide whether to page someone.

### 1a. `GET /api/v1/caches`
No auth. Which snapshot lanes this deployment can read, and for an absent one the route it would
arrive by and the reason it has not.

```json
{
  "enricher_available": true,
  "declared_use": "unstated",
  "lanes": [
    {"name": "clinvar", "serves": "clinical significance and review status", "state": "present",
     "release": "clinvar_2026-06-27", "release_unreadable": false,
     "route": "pullable", "route_reason": null, "build_command": "clinvar build",
     "licence_gated": false, "licence_skip": null,
     "licence": [{"source": "clinvar", "license": "…", "attribution": "…", "…": "…"}], "licence_reason": null,
     "read_here": true,
     "readers": ["publish", "check: resolution", "proxy: derived", "proxy: hints", "proxy: drafts",
                 "builds: mitomap_miss"],
     "group": "resolution", "configured": true, "parents": []},
    {"name": "pharmvar", "serves": "star-allele nomenclature", "state": "absent",
     "release": null, "route": "buildable",
     "route_reason": "bulk data comes down under a personal, non-transferable key",
     "build_command": "pharmvar build", "licence_gated": true,
     "licence_skip": "pharmvar forbids sale and no use was declared",
     "read_here": true, "readers": ["check: pgx"], "group": "pgx", "configured": false,
     "parents": []}
  ],
  "proxy_live_legs": [
    {"upstream": "gnomad", "open": false,
     "closed_because": "the operator has not opened it to the proxy (REGISTRY_HINT_ALLOW_GNOMAD)",
     "setting": "REGISTRY_HINT_ALLOW_GNOMAD",
     "passes": ["frequencies", "gene-metrics"], "hint_flags": ["frequencies"]},
    {"upstream": "alphagenome", "open": false,
     "closed_because": "the operator has not opened it to the proxy (REGISTRY_PROXY_ALPHAGENOME)",
     "setting": "REGISTRY_PROXY_ALPHAGENOME",
     "passes": ["alphagenome expression"], "hint_flags": []}
  ]
}
```

This is the registry answering *"what can I lean on you for?"* — the question a client without the
multi-gigabyte snapshots has to ask before deciding whether to provision fifteen of its own, and the
question a publisher has after a `/check` reported a source skipped.

- **Five states, not two.** `present` · `absent` · **`partial`**, where the directory holds
  something that is not a readable snapshot. That one is the case provisioning **refuses** to
  act on rather than overwriting (it never deletes), so reporting it as `absent` would send an
  operator to run a pull that is going to decline. Move the directory aside first. **`unreadable`**
  (0.39): the server may not inspect the lane at all, with `unreadable_reason` (no path). **`stale`**
  (0.40): a derived lane on disk over parents that moved since it was built (a `mitomap_miss` joined
  over an older ClinVar), with `stale_reason` in the lane's own words naming each parent's pinned and
  current release; `registry warm-caches --lane <name> --apply` rebuilds it. `release` is still filled, and the keyed
  lane route still reads it locally (`proxied: local`).
- **`release` is `null` when the snapshot does not say** — never a placeholder, because a caller has
  to be able to tell a named release from one that cannot name itself. `release_unreadable` sits
  beside `state: present` rather than downgrading it: an unparseable `release.json` is a provenance
  failure, not a data failure, and the snapshot is still usable.
- **`route_reason` is upstream's own sentence**, carried on the lane (`unpublished` / `unbuilt`) — a
  personal key, terms nobody publishes, a permission never established, a snapshot another tier
  cuts. Never a sentence written here, because a red cross an operator cannot act on is worse than
  no field.
- **`licence` and `licence_reason` (0.44)** state the terms of each source the lane is read under, or why none is
  stated; the same two fields as on the lane routes. `licence_gated` says only whether a declared use is asked for.
- **`licence_skip` is the other half of "not provisioned".** A licence-gated lane under a
  `declared_use` that declines it will never arrive from a pull however many times one is run. That
  is a different instruction from *nobody has pulled it yet*, and it is computed with the enricher's
  own gate so the report agrees with the refusal it predicts.
- **`readers`, `read_here` and `group`** say what *in this service* opens the lane. `readers` (0.28.5)
  names each: `publish` (every enrichment: publish, `/check`, `POST .../derived`), `check: <group>`,
  `proxy: hints|drafts|derived`, and `builds: <lane>` for a parent of a derived lane something reads.
  It is the same answer `registry warm-caches` and `drop-caches` print. `[]` means nothing here reads
  the lane; `null` means a server before 0.28.5, where `group` is all there is. `read_here` is true
  exactly when `readers` is non-empty; through 0.28.4 it followed the `/check` groups alone and was
  false for five lanes every enrichment or the proxy opens (`pubmind`, `civic`, `clinvar_gkm`,
  `strchive`, `mitomap_miss`). `group` is still the `/check` grouping only, so a lane can be read here
  with no group. All three are narrower than the set an operator can provision: the same box often
  runs authoring commands, and a lane nothing here reads is still worth reporting rather than hiding.
- **`approx_mb`, `provision_lanes`, `provision_mb`** price a pull. `approx_mb` is what the lane stores, as
  the enricher's registry states it (a derived lane's own increment). `provision_lanes` is what provisioning
  it would fetch or build on this box now: its closure (parents first, then itself) less what is present, so
  `[]` for a present lane. `provision_mb` sums `approx_mb` over those lanes: `0` for a present lane, `null`
  when any of them states no size. `mitomap_miss` stores under a megabyte, and on a box without ClinVar its
  `provision_lanes` is `["clinvar", "mitomap", "mitomap_miss"]`. `registry-client caches` prints the figure.
- **`configured`** is whether this deployment pins the location or lets the lane's own ladder find
  it. **No filesystem path appears in this response and none may be added.** Lane presence is an
  operational fact of the same class `/health` already publishes unauthenticated; the server's
  directory layout is not. Note the argument that does *not* license this endpoint: a caller cannot
  enumerate lane state through `/check`, which needs the `PUBLISH` capability.
- **Reports only.** Nothing here downloads or builds anything — that is `registry warm-caches`, an
  operator command on the box that holds the caches, deliberately not a request-path concern.
- **`proxy_live_legs`** (0.32, S30) names the caching proxy's live legs that run only where this
  deployment's operator opened them, and whether each is open: gnomAD (its allowance is the
  deployment's and cannot be bought) and AlphaGenome's Atlas (the operator's key and terms). Closed,
  the `passes=` commands listed skip their live leg (`POST .../derived`), and the `hint_flags` are a
  `403` on `/hint/variants`. So a client can tell before it spends a run, rather than from the skip
  afterwards. It covers the proxy only, never `/check`, and it is read per request, outside the
  report's 30-second memo. `null` is a server before 0.32, never "every leg open". `closed_because` (0.43, S46)
  says why a leg is closed: the switch is off, or it is on and the server lacks the client the leg needs. Through
  0.42 the second case was reported `open`, and the pass then failed.
- `enricher_available: false` is one deployment fact rather than fifteen separate failures: the
  `server` extra is what carries `just-dna-enricher`, and a client that cannot tell the two apart
  tells an operator to provision snapshots on a box with nothing to read them with.

### 2. `GET /api/v1/modules`
List/search the catalog (one **card** per module, its latest non-yanked version).

Query params: `q` (title/description substring), `category`, `gene`, `genome_build`, `species`, `owner`,
`license` (exact facet matches), `namespace` (restrict to one namespace), `featured` (`true` →
only featured), `include_blacklisted` (`true` → include hidden namespaces), `group` (a tab preset —
see below), `sort` = `name` (default) | `downloads` | `recent` | `stars` | `popular`, plus `page`,
`per_page`. Facet filters match modules whose **current** version carries that gene/category (0.28.1;
through 0.28.0 any non-yanked version matched).

**Fact-table filters (0.17, format 0.6)** — `has_gene_validity`, `has_clinical_assertions`,
`has_gwas_effects`, `has_frequencies`, `weighting_declared`. Each is **tri-state**: omitting it does
not filter, which is not the same as `false`. They match against the module's **current** version,
the same scoping `gene` and `category` use — a sidecar dropped two releases ago stops answering.

`weighting_declared=false` is the deliberately useful negative: it finds modules that have **not**
said what their authored `weight` column means, which is the population a consumer must not
aggregate across. An absent declaration means *the module has not said*, never *the weights are
comparable*.

**`has_heritability`, `has_condition_facts`, `has_ancestry_panel`** (0.46, format 0.16) work the same way, and `facts` on a card and a module
page carries each without the `has_`. They say a table is there, never what it holds: its parquet does. A module may be an ancestry panel alone, with
`stats.variant_count: 0`: its sites are the panel's, not findings about a person.

**The ClinVar-tier filter (0.28, format 0.8)** — `clin_sig=<tier>`, one of upstream's
`VALID_CLIN_SIG` (`pathogenic`, `likely_pathogenic`, `uncertain_significance`, `benign`, …). It keeps
modules whose **current** version has at least one variant in that tier, from
`stats.clin_sig_variant_counts`: distinct variants, counted over authored `variants.csv` only. A module
compiled before 0.8 was **not counted** and never matches, so absent from the result is not the same as
having none; its card's `stats.clin_sig_variant_counts` is `null`. An unknown tier is
`422 {"error": "invalid_clin_sig"}`, naming the tiers.

**The organism filter (0.44, format 0.14)**: `species=<NCBI taxon id>` (9606 human, 9615 dog) keeps modules whose **current**
version is about that organism, as its card's `species.species` says. A module whose organism cannot be said (`null`)
matches no taxon, human included. A taxon that is not a number is a `422`.

**A client older than format 0.14** (by its `X-Format-Version`) is listed human modules only, because its format drops a
manifest's species without a word. Every read under `/modules/{ns}/{name}` answers it `409 {"error": "client_format_too_old"}`
for a module not known to be human. A request with no `X-Format-Version` is served, with the species beside the module.

**Reading what is published is open to every format (0.45).** A module's card, version list, manifest, logs, files and download are never refused over the caller's
`X-Format-Version`, the organism rule above apart, and each manifest and file is served as it was stored. That promises the bytes, never that an older reader parses a
newer version: pick the newest version your own format validates. `RegistryClient` refuses a server on another format minor before it downloads;
`check_version=False` turns that off for reading. Publishing, checking, drafting and deriving stay one format minor on both sides.

**`enrichment.withheld_rsids` and `enrichment.partially_withheld_rsids`** (0.46, format 0.16), on `/check` and in `check.json`: for another organism,
why Ensembl gave an rsID no usable position, or left one out beside the one it wrote. Each maps a reason (`no_mapping`, `ref_mismatch`, `other_assembly`, ...) to its
rsIDs; the list of reasons is upstream's and may grow. The second can be filled while `unresolved` is empty.

**`enrichment.species_link` on `/check` (0.44)**: `{species, genome_build, served, outcome}` beside `declined`, when Ensembl serves the
module's own species: `asked`, `other_build`, `not_asked` or `unreachable`. `null` for a human module, a species Ensembl does not serve, or no
rsID without a position.

**`enrichment.declined` on `/check` (0.44)**: `{pass_name, source, species}` when the module states an organism `enrich` has no source
for. None was asked, so every empty list in that report means *not checked*, positions excepted where `species_link` says `asked`.
`null`: they were asked.

There is no `verification` filter and there will not be one — see *ModuleDetail*.

**`group`** is a server-defined tab preset over the raw filters (a group wins over the equivalent
`sort`/`featured`): `all` (everything), `featured` (`featured=true`), `curated` (has an
owner-highlighted `verified` review from outside the namespace — see reviews), `popular` (`sort=popular`), `new` (`sort=recent`), `test`. **Test/sandbox namespaces** — those matching the server-config
`REGISTRY_TEST_NAMESPACE_PATTERN` (default `^(sandbox|test)([-_]|$)`) — are surfaced **only** under
`group=test` and hidden from every other tab and the default listing; they stay reachable by an
explicit `namespace=`. Membership is server-owned so all clients agree. Discover the tabs at
`GET /api/v1/modules/groups`.

**That hiding is production's policy only, since 0.21.1.** On a `mode=test` deployment (the polygon)
the exclusion does not apply: the default listing, `group=all` and `?q=` answer for the whole catalog,
because sandbox spaces are all that instance holds and excluding them made every read path report
`total: 0` on a box `/health` counted as non-empty. `group=test` is unchanged and means the same thing
on both — the sandbox spaces, which on the polygon is usually everything. Ask `/health` for `mode` if
you need to know which rule an instance is applying; `GET /api/v1/modules/groups` also describes `all`
differently there.

`200 → Page<ModuleCard>`. **Featured** modules float to the top of every sort (card has
`featured: bool`: the module is featured by name, or its whole namespace is). **Blacklisted** namespaces are omitted by default — returned only with
`include_blacklisted=true` or an explicit `namespace=` (moderation, not deletion). Card
`stats.genes` is **truncated** (top 3); the full list is in the detail and manifest. Rate-limited
(`search` bucket). Each listed module also takes one `search_hit` (feeds `sort=popular`). When
called **with** a bearer token, `starred_by_me` reflects the caller; anonymous reads leave it
`false`.

```json
{
  "items": [{
    "namespace": "just-dna-seq", "name": "coronary", "title": "Coronary",
    "description": "…", "icon": "heart", "color": "#db2828",
    "latest_version": "2.0.0", "genome_build": "GRCh38", "license": null, "owner": "just-dna-seq",
    "stats": {"variant_count": 16, "study_count": 5, "gene_count": 8,
              "genes": ["APOE","LPA","PCSK9"], "categories": ["cardio"]},
    "downloads": 214, "stars": 12, "views": 340, "starred_by_me": false,
    "created_at": "2026-05-01T09:00:00Z", "updated_at": "2026-07-06T20:38:01Z"
  }],
  "total": 1, "page": 1, "per_page": 20
}
```

Sort keys: `downloads` (module download total), `recent` (`updated_at`), `stars` (stargazer count),
`popular` (blended `views + search_hits`).

### 2a. `GET /api/v1/modules/groups`
The listing tabs (groups) the catalog defines, for a UI to render. Anonymous. `200 →`

```json
[
  {"key": "all", "label": "All", "description": "Everything published (test/sandbox spaces excluded)."},
  {"key": "featured", "label": "Featured", "description": "Chosen by the operators."},
  {"key": "curated", "label": "Curated", "description": "Has an owner-highlighted review with verdict verified from outside its namespace."},
  {"key": "popular", "label": "Popular", "description": "Most viewed, downloaded, and starred."},
  {"key": "new", "label": "New", "description": "Most recently updated."},
  {"key": "test", "label": "Test", "description": "Sandbox / test namespaces (hidden from other tabs)."}
]
```

Pass a `key` as `?group=` on the listing (endpoint 2). Membership is server-owned policy, not the
UI's — see the `group` param above.

The **keys and their order are the same on both deployment modes**; `all`'s *description* is not. On
a `mode=test` instance it reads `"Everything published on this test instance (nothing is excluded
here)."`, because the exclusion that sentence describes does not apply there (0.21.1). Render the
description you are served rather than one baked into the client — the alternative is a tab labelled
"test/sandbox spaces excluded" above a list that excludes nothing.

### 3. `GET /api/v1/modules/lookup?digest=sha256:…`
Find published versions whose `artifact.digest` matches — the *compiled bytes*, not the data. For
"is this module already published?" use `?signature=` (endpoints 29–30): a recompile of the same spec
need not produce the same digest. `digest` is required. `200 →`

```json
{ "digest": "sha256:…", "matches": [ {"namespace":"just-dna-seq","name":"coronary","version":"1.0.0","yanked":false} ] }
```

`matches` is `[]` if none (not a 404).

### 4. `GET /api/v1/modules/{ns}/{name}`
`200 → ModuleDetail` = the card **plus** `readme` (the spec's `README.md`, see 37), the **full** `stats.genes`, the
embedded `versions` array (`VersionSummary[]`, includes yanked), and `latest_manifest` (the full
`ModuleManifest` inline). `404 module_not_found`. Each successful detail view increments the
module's `views` counter (feeds `sort=popular`); with a bearer token the card's `starred_by_me`
reflects the caller.

### 5. `GET /api/v1/modules/{ns}/{name}/versions`
`200 → Page<VersionSummary>` (paginated). `404 module_not_found`.

```json
{"version":"2.0.0","artifact_digest":"sha256:…","content_signature":"sha256:…",
 "compile_success":true,"yanked":false,"resolution":{"signature":"sha256:…","sources":["Ensembl"],"…":"…"},
 "downloads":214,"created_at":"…","changelog":"…","manifest_url":"/api/v1/modules/…/versions/2.0.0/manifest"}
```

### 6. `GET /api/v1/modules/{ns}/{name}/versions/{v}/manifest`
**As stored** (0.43.7): a field the version's own format did not have is absent, never `null`, here, in the archive and in
`latest_manifest`. Read it with defaults, as `ModuleManifest` does.

`200 →` the full [`ModuleManifest`](#modulemanifest). `404 version_not_found`.

### 7. `GET /api/v1/modules/{ns}/{name}/versions/{v}/logs`
`200 → {"items": [{"name":"v2.log","sha256":"sha256:…","size":1059987,"url":"…/files/v2.log"}]}`.
Empty `items` if the version has no logs. `404 version_not_found`.

### 8. `GET /api/v1/modules/{ns}/{name}/versions/{v}/files/{path}`
Fetch a single file recorded in the manifest — an artifact parquet, a provenance log (nested paths
allowed, e.g. `logs/reviewer.log`), or a spec input (`variants.csv`). `{path}` is a catch-all.
- `200` `application/octet-stream` (local storage streams the bytes), **or** `302` redirect to a
  CDN/presigned URL (external storage backends). A `RegistryClient` older than 0.41, known by its
  `X-Registry-Client-Version`, gets the bytes instead: it does not follow a redirect.
- `404 version_not_found` / `404 file_not_found` (path not in the manifest listing).
- Fetching an **artifact file** (a `manifest.artifact.files` entry, e.g. `weights.parquet`)
  increments the module + version `downloads` counters — so presigned/CDN redirects of the real
  bytes are counted. Fetching a log/provenance/logo file does **not** count.

### 9. `GET /api/v1/modules/{ns}/{name}/versions/{v}/download`
Increments the module's `downloads` counter **and** the version's `downloads` counter. `?format=`:
- `files` (default) → `200 {"digest":"sha256:…","files":[{"name","url","sha256","size"}]}` — the
  artifact files for verify-then-install; `url` points at endpoint 8 (or an external URL).
- `tarball` → `200` `application/gzip` (`Content-Disposition: attachment; filename="{name}-{v}.tar.gz"`),
  a streamable tar.gz of the whole version (`manifest.json` + artifact + logs + inputs).

`404 version_not_found`.

### 10. `POST /api/v1/modules/{ns}/{name}/versions`  *(bearer)*

The answer is the published manifest plus **`publish_notes`** (0.45), one line each: what the server rewrote in the spec, what the
enrichment found (a reference allele that does not match, a retired rsID), and which check did not run and why. They are the lines a
refused publish has always carried in `warnings` and `info`; through 0.44 a publish that passed dropped them. The compiler's own warnings
stay in the manifest's `compilation`. The notes are about the run, so the stored `manifest.json` never holds them.
Publish a new version. `multipart/form-data`:
- `version` (form, required) — SemVer.
- `changelog` (form, optional).
- `files` (one or more file parts) — the **spec**: `module_spec.yaml` + `variants.csv` +
  `studies.csv` required; `README.md`, `logo.*`, and logs (`*.log`, `logs/*.log`) optional. Nested
  names are honored (`logs/reviewer.log`).
- **or** `archive` (one file part, 0.27) — the same spec as a `.tar.gz` / `.zip`. Every member is
  carried, exactly as the loose parts are, so `logo.png` and the logs travel either way. Sending both
  forms is `422 ambiguous_upload`. This is the form for a spec over the transfer bound
  (`413 upload_too_large`): the ClinVar panels are 34–180 MiB raw and 2–10 MB packed. Until 0.27 this
  route took only loose parts, so a large spec had to go through endpoint 11 (S25).

Flow: ownership → version format → immutability → `validate_spec` → `enrich` → `compile_module`
(`compiled_by="marketplace-server"`) → fill registry fields → store (version-scoped) → index.
The spec's `module.name` must equal the path `{name}` (`422 name_mismatch`).

`201 →` the full `ModuleManifest`. Errors: `401`, `403 not_namespace_member`,
`422 invalid_version`, `409 version_exists`,
`422 {error: missing_spec_files|invalid_spec|compile_failed|name_mismatch|ambiguous_spec_layout|ambiguous_upload}`.

**`409 version_exists` can arrive at the end as well as the start.** The version is checked before any
work and again just before storing, under a lock. A second request for a version that another request
indexed while this one compiled gets the same bare `409 version_exists`. Through 0.26 it overwrote the
stored bytes of the version already indexed and then failed with a `500`.

**If the connection drops on a large publish, the publish may still have landed.** The server keeps
compiling after a proxy closes the connection, and indexes the version when it finishes. Before
retrying, ask: `GET /modules/{ns}/{name}/versions/{v}/manifest` returns `200` once it is in, and
`GET /modules/lookup?signature=…` finds it by data (`RegistryClient.is_published`). A retry after it lands is a harmless
`409 version_exists`. A retry while the first run is still compiling is refused the same way, though
only after spending a compile of its own (S26). Endpoint 11 behaves identically.

#### Spec layout (0.17) — what may arrive, and from where

The compiler reads one flat directory, so that is the canonical layout and the server normalises an
upload onto it before reading anything. Applied identically by `/versions`, `/versions/import`,
`/validate` and `/check`, and reported on the dry runs' `info[]`:

- **A recognised spec file in a subdirectory is lifted to the root.** `derived/resolution.csv`
  publishes exactly as `resolution.csv` does. `derived/` is the folder this registry emits (see
  `--layout split` in [CLIENT.md](CLIENT.md)), but any folder name is accepted on the way in, because
  producers already ship `metadata/` and `enriched/` trees and refusing them buys nothing.
- **`MODULE.md` is renamed to `README.md`**, unless a `README.md` is also present — then the real
  name wins, the legacy file is carried unchanged, and a warning says so.
- **`sources.csv` is renamed to `licensing.csv`** (0.17; the rename ran the *other* way in 0.16.2,
  when this deployment's compiler could read only the old spelling). They are one table under two
  spellings, and format 0.6 makes `licensing.csv` the name while deprecating `sources.csv` for
  removal at format 1.0 — so an upload under either keeps working, and storing the current one is
  what keeps a spec authored years ago publishable at 1.0 without its author editing anything. It is
  also what stops a deprecation warning being written into every published manifest, which is
  immutable. The rename moves no identity: the ledger is a fact sidecar, outside `content_signature`
  and therefore outside the global `409 duplicate_content` claim.

  **Both spellings present is a `422`**, not a preference — this is the one place where the rule
  differs from `MODULE.md`. The compiler *raises* on two copies of one fact table (they are
  fact-hashed and hand-editable, so two copies are two claims and preferring either discards
  somebody's curation), so carrying the loser through as an extra file would produce a failed compile
  rather than a publish with a warning. An extra stray markdown file, by contrast, makes the compiler
  do nothing at all.

Two exceptions and one refusal:

- **`logs/` is never flattened**, and neither is a top-level `*.log`. The manifest records those
  paths verbatim, so hoisting one would rename a file the manifest attests.
- **Unrecognised files stay exactly where they are**, at whatever depth. The compiler tolerates
  unknown files by contract; a rule invented here would break it.
- **One root name claimed by two paths is `422 ambiguous_spec_layout`**, listing both. Only the
  author knows which copy is current, and picking one silently would publish the wrong table under a
  signature that looks perfectly valid.

**`verification.json` is recognised as of 0.16** (S11), so a `revalidate` or an `upgrade` rebuilds a
spec directory with the enricher's attestation still in it instead of dropping it — the same failure
`README.md` had before 0.14. **Since 0.17 it is also surfaced**, because format 0.6 lets the manifest
attest it: the compiler reads the file and this API projects the result as `ModuleDetail.verification`
(see *ModuleDetail* under *Schemas*, which is also where the boundary between the publisher's claim
and the registry's word is set out). Nothing in this service parses the file itself, and the
distinction is not pedantry — it is the *author's* record of what their enricher checked against live
sources, which a server that compiles offline cannot reproduce and must never present as its own. It
is served and downloadable as a `derived` entry, never rendered as a registry verdict, and never a
filter.

**The folder cannot move a module's identity.** `content_signature` is computed over
`module_spec.yaml`, `variants.csv`, `studies.csv` and the table-kind CSVs — all authored, all at the
root — so nothing that may live in `derived/` is in it, and a spec published flat and the same spec
published split are one module, with one `409 duplicate_content` claim between them.

**Publish is the low-priority lane, and it has no deadline.** On a deployment that enriches online
(`REGISTRY_ENRICH_OFFLINE=false`) it egresses through the same paced clients as `/check`, on the same
IP-scoped budget, so it takes a permit from the same process-wide gate — but it **queues** for one
rather than failing. There is no `503 enrichment_busy` here and no `enrich_timeout_seconds`: a dry run
has someone waiting on the answer, so a full gate is a fast rejection, while a publish has nobody
waiting and an upload already spent, and rejecting it would mean re-uploading a module over a
condition that clears in seconds.

Three things it concedes to interactive callers while it waits and runs:

* it **defers at entry** — a queued publish will not start within `enrich_idle_quiet_seconds` of any
  `/check` asking for the gate, granted or refused;
* it **holds no threadpool worker** while queued, so a backlog of publishes cannot starve the pool
  `/check` needs in order to run at all;
* it **runs niced**, on a thread of its own, so the compile yields CPU.

What it cannot do is give the permit back mid-run: once a publish is enriching, a `/check` arriving
in that window still gets `503 enrichment_busy`. Nothing can preempt it — `enrich()` is one opaque
call and Python cannot interrupt a thread.

**A large publish may also wait for memory** (0.38.5), online or not: a spec is held in memory at many times its
size while it is validated and compiled, so `max_inflight_spec_bytes` bounds the unpacked bytes read at once. It
never holds the enrichment permit while it waits. A dry run in the same position is `503 spec_memory_busy`.

**Set your client and proxy timeouts accordingly.** An online publish can legitimately stay open for
minutes, plus however long it queues. On the default offline deployment none of this applies: the
publish reaches nothing, takes no permit, and runs straight through unless other large specs are being read.

### 11. `POST /api/v1/modules/{ns}/{name}/versions/import`  *(bearer)*
Publish from a **zip or tar.gz** archive (in-house packaging / legacy import). `multipart/form-data`:
- `version` (form, required), `changelog` (form, optional).
- `archive` (file, required) — a `.zip` / `.tar.gz`.
- Display metadata (form, optional): `title`, `description`, `report_title`, `icon`, `color` —
  used only for **legacy parquet-only** archives (reverse-engineered before recompiling).
- `genome_build` (form, optional) — **not display metadata**, and the one importable value that is
  inside `artifact.digest`. See below.

A spec archive (contains `module_spec.yaml`) is recompiled directly, with every member carried, so
a `logo.png` or `README.md` in the archive reaches the card exactly as it does through endpoint 10.
The `title`/`icon`/`color` fields do not set a logo; they fill display metadata for a legacy archive
only. The answer is the manifest plus `import_notes` (0.40): what reversing a legacy archive dropped, today the
verification records its manifest carried. The stored manifest never holds it. `publish_notes` (0.45) is beside it, as on
endpoint 10. For a spec, endpoint 10's `archive` form (0.27) is the same publish and the one to prefer. A legacy archive (only
`weights.parquet`, no spec) is reverse-engineered via `reverse_module` then recompiled. Extraction
is path-traversal-safe. Same guards/response as endpoint 10, plus `422 {error: unsafe_archive|bad_archive|no_module_content}`.
The *Spec layout* rules under endpoint 10 apply here too, and this is where they matter most: a zip is
how a subfoldered spec and a legacy `MODULE.md` usually arrive. A single wrapping directory is
unwrapped as before; `derived/` (or any other subfolder) is flattened onto the root.

**Declare `genome_build` for a non-GRCh38 legacy archive.** The build reaches a compiled module
through `manifest.json` and no parquet column, so `reverse_module` recovers it from the archive's own
manifest — and a bare parquet archive has none, in which case the format's `GRCh38` default applies.
That is right for the common case and silently wrong otherwise, because the build decides the
*identity key*: on GRCh38 a resolved substitution is keyed by a `ga4gh:VA.…` minted against that
assembly's refget accession, so importing GRCh37 coordinates as GRCh38 mints an allele id naming a
different base, and the digest moves. Nothing downstream catches it — the recompile is internally
consistent and `verify_manifest` re-derives the same wrong digest. An explicit value always wins; a
spec archive, or a bare one that really is GRCh38, needs nothing.

### 12. `POST /api/v1/modules/{ns}/{name}/versions/{v}/yank`  *(bearer)*
Body (optional JSON): `{"yanked": true}` (default `true`; send `false` to un-yank). Owner-only.
Yank drops the version from default listings and `latest` but keeps its manifest/artifact
fetchable; `latest_version` recomputes over the remaining non-yanked versions.

`200 → {"namespace","name","version","yanked"}`. Errors: `401`, `403`, `404 version_not_found`.

### 19. `PATCH /api/v1/modules/{ns}/{name}/versions/{v}`  *(bearer)*
Amend a published version's **changelog** — descriptive metadata only; the artifact and its
`digest` are immutable and untouched (this is *not* a re-publish). Owner-only. Body
`{"changelog": "…", "append": false}` (`append=true` adds to the existing changelog).
`200 → {"namespace","name","version","changelog"}`. Errors: `401`, `403 not_namespace_member`,
`404 version_not_found`.

### 20. `POST /api/v1/modules/{ns}/{name}/versions/{v}/logo`  *(bearer)*
Replace a version's **logo** — multipart `logo` file (`png`/`jpg`/`jpeg`). Descriptive metadata only:
the logo is out of `artifact.digest`, so the digest (and any signature over it) stays immutable and
there is **no version bump**. Owner-only. `200 → {"namespace","name","version","logo":
{"name","sha256","size"}}`. Errors: `401`, `403 not_namespace_member`, `404 version_not_found`,
`422 invalid_logo` (bad extension). Cards expose the served logo as `logo_url`; consumers fall back
to `icon`/`icon_set` when a module ships none.

### 37. `POST /api/v1/modules/{ns}/{name}/versions/{v}/readme`  *(bearer)*
Replace a module's **readme** — the prose on its card — as a multipart `readme` file (markdown).
Out-of-digest metadata like the logo and the changelog, so the artifact, its digest and any signature
over it stay immutable and there is **no version bump**. Amend rights (own version for a member, any
for admin+). `200 → {"namespace","name","version","readme"}`. Errors: `401`,
`403 not_namespace_member`, `404 version_not_found`.

**Where a readme comes from in the first place:** publish reads `README.md` out of the uploaded spec
and projects it onto the module. That is the *only* recognised filename — earlier revisions of this
document and a comment in `services/upgrade.py` both named `MODULE.md`, but nothing ever read either,
so 0.14 settled on the ecosystem default. **An uploaded `MODULE.md` is renamed to `README.md`** (see
*Spec layout* under endpoint 10), so the corpus written against the old advice publishes with its
prose intact; a module published *before* 0.14 still ships its `MODULE.md` as opaque bytes, and this
endpoint is the fix that costs no version number.

The readme is **module-level**, matching the card it feeds: a republish carries its spec's
readme forward when that version becomes the latest, and a spec with no `README.md` leaves existing prose
alone rather than blanking it. Since 0.45.3 publishing or amending an older version leaves the card's readme
as it is, and the card's other fields (`title`, `description`, `icon`, `color`, `genome_build`, `license`,
`owner`) always describe `latest_version`, a yank or a delete included. A yank or a delete of the latest
version does not move the readme: amend that of the version the card now shows. It is out of `artifact.digest` **and** out of the content signature, so
editing a caveat never mints a new content identity or trips `409 duplicate_content`.

### 21. `GET /api/v1/pubkey`
The server's Ed25519 **public key** for verifying signed manifests (SPEC §5). `200 → {"algorithm":
"ed25519", "public_key": "<base64>"}` when the server is configured to sign (`REGISTRY_SIGNING_KEY`
set); `404 signing_not_configured` otherwise. Pin this key and pass it to the client's verify step to
defend against a compromised storage backend. Signed versions are flagged `signed: true` in the
versions list; the `revalidate` audit flags contract-drifted versions `needs_upgrade: true`.

### 22–23. `PUT` / `DELETE /api/v1/modules/{ns}/{name}/star`  *(bearer)*
Star (favourite) a module GitHub-style, or remove the caller's star. Both are **idempotent** (a
double `PUT` keeps exactly one star; a `DELETE` on an unstarred module is a no-op). `200 →
{"namespace","name","stars","starred_by_me"}` where `stars` is the total stargazer count.
Errors: `401`, `404 module_not_found`. Rate-limited (`social` bucket). Sort the catalog by count
with `GET /api/v1/modules?sort=stars`.

### 27. `GET /api/v1/modules/{ns}/{name}/reviews` · `.../versions/{v}/reviews`
List reviews/audits — for the whole module, or one version. Anonymous. Highlighted reviews first.
`200 → [{"reviewer","version","rating","verdict","notes","highlighted","created_at","updated_at"}]`.

### 28. `PUT` / `DELETE /api/v1/modules/{ns}/{name}/versions/{v}/reviews`  *(bearer)*
Post/update (`PUT`) or remove (`DELETE`) **the caller's** review of a version. **Anyone
authenticated** — reviews are open, like a store. Body `{"rating": 1-5, "verdict":
"verified|concerns|rejected"?, "notes"?}`; one per account per version (re-posting replaces it). A re-post that **changes the verdict** clears the
owner's highlight (0.33, S35), so the owner re-pins what they have read; one that changes only the rating
or the notes keeps it. Rewritten notes on a highlighted review therefore keep the pin. Returns the version's current review list. Errors: `401`,
`404 version_not_found`, `422` (rating out of range / bad verdict). Rate-limited (`social`).

### 29. `PUT` / `DELETE .../versions/{v}/reviews/{reviewer}/highlight`  *(bearer — owner)*
The namespace **owner** highlights (or un-highlights) a reviewer's review — SO accepted-answer style;
any number may be highlighted. A highlighted review **from outside the namespace with verdict `verified`** is what
`?group=curated`, the card's `curated` flag and `GET /stats`' `curated` key on (0.32, S33): "curation must
come from outside" was the 0.8.0 rule, and through 0.31 nothing enforced it. Outside means the reviewer
holds no role on the namespace as `effective_role` reads it at that moment (a per-namespace grant, the
owning account, an owning org's membership, or site admin). An inside review is still accepted, listed and
highlightable, and reads as information; it never makes a module curated. So is an outside review whose
verdict is `concerns` or `rejected` (the owner pinning a critique) or that has none (a rating asserts nothing
was checked): listed and highlightable, never curating. The highlight is on the review as the owner read
it: a later change of its verdict by the reviewer unpins it (§28). Returns the updated review list. Errors: `401`, `403 not_namespace_owner`,
`404 review_not_found` (highlight) / `version_not_found`.

#### A review: a `reviews` row, or an `authorship` entry? (S12)

Both record that someone read a module and formed a view, and they are **not substitutes** — the
question is where the record has to survive.

- **`reviews` row (28) — the default, and what a catalog is for.** It costs no version number, it is
  projected onto the card (`review_count`, `avg_rating`, `curated`), it drives `?group=curated`, and
  it is moderatable. A reviewer who is not the author can post one. Reach for this unless one of the
  properties below is required.
- **An `authorship` entry in `module_spec.yaml` — when the record must travel with the module.** It
  is inside the spec, so it survives a download, a hand-off on disk and a re-publish, it is visible
  to someone who never calls this API, and it is covered by the module's signature. That last one is
  the asymmetry that decides it: a `reviews` row cannot be signed by the reviewer's key. It costs a
  version, since the manifest is written at publish.

Publishing a version that changes no data in order to record a review is legal — the duplicate gate
carves out the same `(namespace, name)` deliberately — and since 0.16 the pre-flight agrees with it
rather than predicting a refusal (S10).

The registry does **not** project `authorship` onto a card, and this is a policy rather than an
omission: this server compiles what it publishes, which is what makes a card's claims ours to stand
behind, while `authorship` is the author's own statement about who reviewed their work. Rendering it
beside a moderated review count would present the two as the same kind of fact. Read it from
`…/manifest` or `ModuleDetail.latest_manifest`, where it is plainly the manifest's word.

### 24. `GET /api/v1/namespaces/{ns}/members`  *(bearer)*
List a namespace's members. Any member may read. `200 → {"namespace": "…", "members": [{"account":
"alice", "role": "owner"}, {"account": "bob", "role": "member"}]}`. Errors: `401`,
`403 insufficient_capability`.

### 25. `POST /api/v1/namespaces/{ns}/members`  *(bearer — admin+)*
Add or re-role an account. Body `{"account": "bob", "role": "member"}` (`role` = `owner` | `admin` |
`member`, default `member`; re-posting updates the role). Adding a `member` needs **admin+**
(manage-members); granting `admin`/`owner` needs **owner** (manage-roles). `201 →
{"namespace","members":[…]}`. Errors: `401`, `403 insufficient_capability`, `404 account_not_found`,
`422 invalid_role`.

### 26. `DELETE /api/v1/namespaces/{ns}/members/{account}`  *(bearer — admin+)*
Revoke an account's namespace membership. **Admin+**; removing an **owner** needs **owner**. This is
**namespace-scoped**, not a global API-key revocation: the account keeps its key and any other
namespaces. `200 → {"namespace","members":[…]}`. Errors: `401`, `403 insufficient_capability`,
`404 account_not_found` / `404 not_a_member`, `409 last_owner` (cannot remove a namespace's only
owner). Global key/account revocation stays an ops-CLI action (`registry revoke-key` /
`revoke-account`).

### 30–35. Orgs  *(bearer)*
An **org** is a `type='org'` account that owns namespaces and has members whose role cascades to
every namespace the org owns. Roles are `owner|admin|member` (same capabilities as namespace roles).
- `POST /api/v1/orgs` — `{"name": "acme", "allow_test_data": false}` creates the org and seeds the caller as `owner`; the answer carries
  `warnings`. A `test-` handle on production is `422 test_data_on_prod` without the flag (0.46).
  `201 → {"org","owner"}`. Errors `422 invalid_org_name`, `409 name_taken`.
- `GET /api/v1/orgs/{org}/members` — any org member. `200 → {"org","members":[{account,role}]}`.
- `POST /api/v1/orgs/{org}/members` — add/re-role (admin+; granting admin/owner needs owner).
  `{"account","role"}`. `201 → OrgMemberList`.
- `PUT /api/v1/orgs/{org}/members/{member}/role` — `{"role"}` (owner-only; won't demote the last
  owner → `409 last_owner`).
- `DELETE /api/v1/orgs/{org}/members/{member}` — admin+ (removing an owner needs owner; last-owner
  guarded).
- `PATCH /api/v1/orgs/{org}/settings` — owner-only; body `{"funding_url"?, "display_name"?,
  "avatar_url"?, "email"?}` (edits the org account's profile).
- `POST /api/v1/orgs/{org}/namespaces` — `{"namespace", "allow_test_data"?}` (the flag, its `422 test_data_on_prod` and `warnings` are §16's, here since 0.46) claims a namespace **owned by the org**
  (admin+; access flows via the cascade, no personal member row). `201 → {"namespace","org","warnings"}`.
All org gate failures return `403 insufficient_capability`; unknown org → `404 org_not_found`.

### 13. `GET` / `PATCH /api/v1/auth/whoami`  *(bearer)*
`GET 200 → {"account": "antonkulaga", "namespaces": [...], "type": "user", "display_name": null,
"avatar_url": null, "funding_url": null, "email": null, "site_admin": false, "member_of": [...],
"orgs": [...]}` — `namespaces` is the namespaces the caller **owns**; `type` is the `user`|`org`
discriminator; `avatar_url`/`funding_url` are public (userpic + donation link); `email` is **private**
(only ever returned here). `401` on invalid token.

**`member_of` and `orgs` (0.32, S31)** say what else the caller may act in, which `namespaces` never
did (it was documented here as every namespace the caller is a member of, and it was the ownership
grant only). `member_of` is `[{"namespace", "role", "via"}]`, one row per route: `via: "member"` for
an explicit membership of somebody else's namespace, `via: "org:<org>"` for a namespace an org the
caller belongs to owns. A namespace reached both ways is two rows, and the higher role is the one
that applies. `orgs` is `[{"org", "role"}]` by each org's current handle. A site admin's reach (owner
on every namespace) is `site_admin: true`, not listed. Authorization reads none of these.

`PATCH` edits the caller's own profile — body `{"email"?, "display_name"?, "avatar_url"?,
"funding_url"?}` (omitted fields unchanged, `""` clears a field). Returns the updated identity.
`type` is **not** self-editable. Errors: `401`, `422` (bad email / non-http(s) url), `409
email_taken`.

### 18. `POST /api/v1/auth/tokens`
Optional JWT session. Body `{"api_key": "mk_live_…"}`. `200 → {"token": "<jwt>", "token_type":
"Bearer", "expires_in": 86400}`. Errors: `501 jwt_disabled` (no `jwt_secret` configured),
`401 invalid_token` (unknown API key). The returned JWT is accepted anywhere a bearer is.

### 14. `POST /api/v1/auth/register`
Self-service onboarding (community-first). Body `{"install_id": "jdi1_…", "account": "alice"}`.
The `install_id` is a proof-of-work token minted by the just-dna-lite app at first run (SHA-256 has
≥ `install_id_difficulty` leading zero bits). One account per install-id — re-registering an
install-id just issues a fresh key for its existing account.

`201 → {"token": "mk_live_…", "account": "alice", "namespaces": [], "member_of": [], "orgs": []}`
(`member_of` and `orgs` since 0.32, as on `whoami`; a re-issued key for an existing account carries
its memberships). Errors:
`403 self_register_disabled` (when `allow_self_register=false`), `422 invalid_install_id` (bad PoW),
`422 invalid_account` (handle isn't a valid slug), `409 account_taken`, and since 0.46 `422 {"error": "test_data_on_prod"}` for a new `test-`
handle on production without `"allow_test_data": true` in the body; with it, `warnings` says so. A fresh key for an existing account is never refused.

### 15. `GET /api/v1/namespaces/{ns}`
`200 → {"namespace", "valid", "available", "requires_allow_test_data", "warnings"}`. Public. `valid`
reflects the slug rule (`^[a-z0-9][a-z0-9-]*$`); `available` is false once claimed.

**`requires_allow_test_data` + `warnings` (0.14)** carry the rule the *claim* will apply, because
this pre-flight used to contradict it: a `test-`prefixed name on production reported
`valid: true, available: true` and then met `422 test_data_on_prod` — a read-only check for an
irreversible act reporting the opposite of what the act would do (S6). It is a warning rather than
`valid: false` because since 0.14 the name genuinely *is* claimable there, with `allow_test_data`.

### 16. `POST /api/v1/namespaces`  *(bearer)*
Claim an available namespace for the caller's account. Body
`{"namespace": "alice-mods", "allow_test_data": false}`.
`201 → {"namespace": "alice-mods", "owner": "alice", "already_owned": false, "warnings": []}`
(idempotent if you already own it → `already_owned: true`). Errors: `401`, `422 invalid_namespace`,
`422 {"error": "test_data_on_prod"}` (a `test-` name on production without the flag),
`409 namespace_taken` (owned by someone else), `403 namespace_limit_reached` (account at
`namespaces_per_account`, default 5).

### 17. `POST /api/v1/modules/lookup`
Batch of endpoint 3. Body `{"digests": ["sha256:…", …]}` (capped at `lookup_batch_max`, default
256). `200 → {"results": [{"digest": "sha256:…", "matches": [{namespace,name,version,yanked}]}]}`.
Lets a consumer classify many local modules (provenance / "already published?") in one request —
digests are already in each module's `manifest.json`, so no client-side hashing.

### 38. `POST /api/v1/admin/accounts/{account}/merge`  *(site admin)*
Fold `{account}`, whose key was lost, into the account its owner carried on with. Body
`{"into": "name2", "apply": false}`. **`apply` defaults to false**, so a request that omits it
reports and changes nothing. The dry run executes the same statements and rolls them back, so it
predicts the apply exactly.

What moves to `into`: namespace ownership, namespace and org roles (the higher one wins where both
accounts hold a role), `published_by` on authored versions, stars, and reviews. A star both accounts
gave collapses into one. A review both wrote on the same version stays under `{account}`, so neither
is lost. `{account}`'s API keys are **revoked**, and its row is kept. `site_admin` never moves, so a
merge cannot escalate. An applied merge takes a DB snapshot first, and `snapshot` carries its file
name.

`200 → {"source", "into", "applied", "namespaces": [...], "namespace_memberships",
"org_memberships", "versions", "stars_moved", "stars_collapsed", "reviews_moved",
"reviews_kept_on_source", "keys_revoked", "snapshot", "owner_versions": [...], "owner_amended",
"owner_failed": [...]}`. The last three (0.28): an applied merge amends `owner` from `{account}`'s
handles to `into` on the manifests it published, as a rename does; a failed amendment leaves the merge
standing and is listed. Errors: `401`, `403 site_admin_required`,
`404 account_not_found`, `422 same_account`, `422 not_a_user_account` (org accounts do not merge).

### 41. `GET /api/v1/stats`
Totals over exactly the modules `GET /modules` lists with the same `namespace` and `group` (the same group
presets and the same per-instance test-space policy). `200 → CatalogStats {"modules", "namespaces",
"downloads", "stars", "views", "reviews", "curated", "variants", "studies", "genes"}`, each summed from the
card's figures, so `genes` counts a gene two modules carry twice. Anonymous, on the `search` bucket.
Asking charges no module a search hit, which paging the listing does. `RegistryClient.catalog_stats()`
calls it and falls back to paging against a server without it. Errors: `422` on an unknown `group`,
`429`. Kept off `/health`, which stays cheap.

### 39. `POST /api/v1/auth/rename`  *(bearer)*
Rename the caller's own handle. Body `{"name": "new-handle", "dry_run": false, "allow_test_data":
false}`. The old handle stays reserved to the account for good: registration, org creation,
`registry issue-key` and `registry import-keys` all refuse it, and wherever a handle is looked up
(`GET /modules?owner=`, `/orgs/{org}/…`, the admin route below) it resolves to the account under its
current name. `owner` is then amended on every stored manifest that names any handle of the account,
in storage and in the catalog. `owner` is outside `artifact.digest`, `content_signature` and the
signature, so nothing published changes identity and every download still verifies.

A version whose `owner` names the account but which another account published is listed under
`conflicts` and left alone. A storage failure on one version lists it under `failed`; sending the
same request again (or `{"name": <the current handle>}`) finishes it, because the amend set is every
manifest that still names an old handle. A JWT session issued before the rename acts under the new
handle: the handle is read from the account row on every request. On the HuggingFace storage backend
each amended version is one dataset commit, so an account with many versions may meet the Hub's commit
pacing; the versions it refuses land in `failed` and a second run finishes them.

Rate bucket `rename` (5/h); a dry run and a refusal are refunded. An org is renamed by a site admin
(endpoint 40). A self-service rename refuses once the account would hold more than
`max_handle_aliases` (default 3) retired handles; renaming back to one of them is always allowed.
On production a `test-` handle is refused unless `allow_test_data` is true, and then the response
carries a warning: `registry purge-test-data` deletes accounts whose **current** handle starts
`test-`, so an account renamed into one is an account a routine purge removes. A test instance refuses
nothing here and carries the warning too (since 0.45.3).

`200 → AccountRename {"account", "name", "applied", "aliases": [...], "versions": [...],
"versions_unattributed": [...], "conflicts": [...], "modules": [...], "namespaces_kept": [...],
"amended", "failed": [...], "warnings": [...], "snapshot", "namespaces_renamed": [...]}`.
`versions_unattributed` are the versions with no recorded publisher (successors `registry upgrade`
minted, versions from before 0.9). Since 0.29 the namespace spelled like the old handle, when this
account owns it, renames with the handle as endpoint 45 renames it (`namespaces_renamed`,
`"old -> new"`); `namespaces_kept` lists one spelled like a handle that did not, with why (another
account owns it, the new name is taken). Any other namespace is renamed through endpoint 45.
Errors: `401`, `403 org_rename_is_admin_only`, `409 {"error": "account_taken"}` (somebody's current
or retired handle), `409 {"error": "alias_limit_reached"}`, `422 {"error": "invalid_account"}`,
`422 {"error": "test_data_on_prod"}`, `429`.

### 40. `POST /api/v1/admin/accounts/{account}/rename`  *(site admin)*
Endpoint 39 for any account, an org's included; `{account}` may be a retired handle. Body
`{"name": "new-handle", "apply": false, "allow_test_data": false}`: **`apply` defaults to false**, as
merge's does. Not held to `max_handle_aliases`. An applied rename takes a DB snapshot first. Same
`AccountRename` response; additionally `403 site_admin_required`, `404 account_not_found`. The ops
CLI is `registry rename-account OLD NEW [--apply] [--allow-test-data]`.

---

### 45. `POST /api/v1/namespaces/{ns}/rename`  *(namespace owner, or a site admin)*
Rename a namespace (0.29). Body `{"name": "new-name", "dry_run": true, "allow_test_data": false}`:
**`dry_run` defaults to true.** Every version moves: its files are copied to `{new}/{name}/{version}` in
storage with the manifest's `identity.namespace` and `identity.canonical_id` amended, then the catalog
moves in one transaction. Both fields are registry-stamped and outside `artifact.digest`,
`content_signature` and the signature, so nothing published changes identity and every download still
verifies. Stars, reviews, downloads, facets and the `content_hash` claims follow the module. **The old
copies are kept**, so a rename back is clean.

**The old name stays an alias for good.** Every request whose path names it, under `/api/v1/modules/{ns}/…`
and `/api/v1/namespaces/{ns}…`, reads, publishes, yanks and member changes alike, is served under the
new name, and the response carries `X-Namespace-Current: <new>`. `GET /modules?namespace=` follows it
too. **A `DELETE` never follows an old name**: a hard delete or a member removal acts on the name the
caller typed, so one addressed to an old name finds nothing. Claiming an old name (endpoint 13, an
org's namespace, `registry issue-key -n`, `registry import-keys`) is refused, `409 namespace_taken`
with `X-Namespace-Current` naming the namespace it points to (the `detail` string is unchanged;
`RegistryError.namespace_current` reads the header). Renaming twice re-points every older alias, and
renaming back to one of its own aliases reclaims it. `GET /namespaces/{ns}` gains `aliases`. A publish
that started before the rename and finishes after it lands under the new name.

A name that holds modules or stored files without an owner (an account deleted with its versions
kept) is not free: `409 namespace_taken`. Leaving a `test-` name for an unprefixed one on production
needs no flag and answers with a warning, since `purge-test-data` stops reaching those modules;
entering one needs `allow_test_data`, and an account rename into a `test-` handle with that flag takes
its handle-spelled namespace along, which a routine purge then removes. On a test instance entering
one needs no flag, and answers with the same warning about the purge (since 0.45.3).

A copy that fails lists the version under `failed` and moves nothing in the catalog (`502
storage_failed`); sending the same request again finishes it. A version published under the old name
while the files were being copied stops the move (`409 namespace_changed`); run it again. An applied
rename takes a DB snapshot first. Rate bucket `rename`; a dry run and a refusal are refunded. A
self-service rename refuses once the namespace would answer to more than `max_handle_aliases` old names;
a site admin is not held to it. On production a `test-` name needs `allow_test_data`, as a claim does.

`200 → NamespaceRename {"namespace", "name", "applied", "aliases": [...], "modules": [...], "versions":
[{"version", "to", "files"}], "copied", "failed": [...], "warnings": [...], "snapshot"}`. Errors: `401`,
`403` (not the namespace's owner), `409 {"error": "namespace_taken"}`, `409 {"error":
"alias_limit_reached"}`, `409 {"error": "namespace_changed"}`, `422 {"error": "invalid_namespace"}`,
`422 {"error": "test_data_on_prod"}`, `429`, `502 {"error": "storage_failed"}`. The ops CLI is `registry
rename-namespace OLD NEW [--apply] [--allow-test-data]`, the client's `registry-client rename-namespace`.
A hard delete (endpoints 35 and 36, `registry remove-*`, `purge-test-data`) removes the copies kept under
old names too, and the ops removals refuse an old name. Freeing a namespace (`remove-namespace`, a
purge, a deleted account) frees its current name only: its old names stay reserved and resolve to
nothing, so an old link answers `404` rather than reaching whoever claims the freed name next.

**Reverting one.** Copies are add-only and the old copies are untouched, so restoring the DB snapshot
the rename took is a complete revert; the new copies are then orphaned files. The one exception is a
rename back to an old name (`a → b → a`), which rewrites the `manifest.json` kept under `a/` (same
bytes but for the amended fields). A CLI rename is also a maintenance run that `revert-run` undoes.

---

### 46–47. `GET /api/v1/lanes/{lane}`, `POST /api/v1/lanes/{lane}/{table}`  *(anonymous, `hint` bucket)*

The caching proxy by lane (0.30). Every snapshot lane upstream registers answers keyed lookups here: from
this box's snapshot when it holds the lane, otherwise **read remotely from the lane's published repo**
(HuggingFace parquet, filtered by the key, so a lookup reads only the row groups it needs). `GET` lists
the lane's tables, each with its key columns and file count, and `served_from` (`local`, or
`remote:<repo>`). `POST` body `{"keys": {"<column>": [values], ...}}`: the rows matching every column
given (values ORed within a column, columns ANDed; since 0.32.1 `chrom` and `start` lists of equal length match
as pairs, `chrom[i]` with `start[i]`, and lists of unequal length keep the any-of-each meaning). Key columns are identifiers only (`rsid`, `id`,
`gene`, `genes`, `symbol`, `variant_id`, `variation_id`, `pmid`, `allele`, `study_locus_id`, and
`chrom` + `start` together; `start` reads a table's `pos` where it has no `start`; since 0.41 `start` alone on a table
with no `chrom` column, MITOMAP's `mmutation` and `rtmutation`, whose rows are all chrMT).

**Nothing enumerates a lane**: a request needs keys, at most `lane_max_keys` values (100), and returns at
most `lane_max_rows` rows (1,000) with `truncated: true` past that. A remote table larger than
`lane_remote_max_scan_bytes` (2 GB) needs a position key, which narrows the read to that chromosome's
files (Ensembl by rsID alone cannot be bounded remotely; upstream RM431 asks for an index). On a box that
**holds** the lane the bound does not apply: a key with no position works and scans the whole table, so an
Ensembl lookup by `id` (its rsID column) answers, in tens of seconds (21.5 s measured on the polygon,
2026-11-16). Prefer `chrom` + `start` where you have them, and `POST /hint/variants` for rsIDs. A lane
neither held nor published is `404 lane_not_available`.

**Terms: a keyed lookup is not a snapshot, and every held lane answers one, saying the lane's terms.**
This is deliberate, and it includes the lanes whose `route_reason` in `GET /caches` (endpoint 1a) is a
refusal or unestablished (`pharmvar`, `pubmind`, `mane`, `acmg`). The maintainer ruled on 2026-11-11 that
serving a lane means handing out its whole snapshot, and that any keyed subslice is a derivative. So the
refusal covers the snapshot: no route hands one of those lanes out whole, and the bounds above are what
keep paging through keys from rebuilding it. Since 0.32 (S29) both routes say the terms beside the rows,
verbatim from the enricher's lane registry: `terms` is the source's terms record (`source`, `license`,
`license_url`, `attribution`, `notice`, `share_alike`, `commercial_use`, `redistribution`, and whatever
upstream adds), and `unpublished` is the lane's reason no snapshot of it is published (the same sentence
as `route_reason`; `null` when one is). **Upstream's field is the lane's declared-use gate, not its
licence** (S43, corrected in 0.38.6; this paragraph said "licence record" until then). So `terms: null`
has two histories: a licence that refuses no declared use (ClinVar, MITOMAP, CIViC, STRchive, gnomAD
constraint under CC0, CC BY or public domain), or no terms stated (`mane` and `acmg`, whose `unpublished`
says redistribution was never established). It is never "unrestricted" and never "no licence": a CC BY
lane's attribution duty holds although `terms` is `null`. **The licence itself is `licence` since 0.44**: a list with
each source's terms record (a lane joined over two sources has two), or `[]` with upstream's reason in
`licence_reason`. For Ensembl it is the core's, whose rows are the ones served; on `GET /caches` each optional
column group this server holds follows with its own terms and its name in `group` (0.44.1), since CADD's are non-commercial. The
terms bind what a caller does with the rows; honouring them is the caller's. An older server omits both
keys. (The ruling is requirement 2 of the 0.30 section of ROADMAP.md.)

**Which release an answer read (0.33, S34).** Both routes carry `release`, `release_unreadable` and
`revision`. `release` is the lane's label read exactly as `GET /caches` reads a held lane's (one reader for
both): from this box's copy, or from the published repo's `release.json`; `null` where none is stated, and
`release_unreadable: true` where a `release.json` is there and could not be read: it does not parse, or the
published repo's copy could not be fetched (the rows are still served). A
remote read resolves the repo's head commit **once per request**, lists and reads every file at that commit,
and reports it as `revision`, so one answer never mixes two commits. A held lane's answer says
`revision: null`: the local copy keeps no commit (the enricher's pull record does not write one). **A label
names a release, never the bytes**: a copy pulled before 2026-11-08 could carry the hub's newer `release.json`
over older parquets (enricher RM445), and would read the newer label. An older server omits all three.

**A table under terms of its own (0.45).** CPIC's curation tables are CC0, its `allele_definitions` refuse a sale. A rows answer's
`terms` and `licence` are those of the table asked; `GET /lanes/{lane}` and `GET /caches` state the lane's strictest and name the
exceptions in `table_terms`, by table (`{}` where there is none, absent from an older server).

**How a key is compared (0.35, S36).** Each key column is compared the way upstream's own reader for that lane
compares it, read from the enricher's `key_compare.KEY_COMPARES` (one registry, never a copy here): a gene folds
case and surrounding space where the reader does (`cyp2c9` finds `CYP2C9` in CPIC, CIViC, ClinPGx, drug labels,
PharmVar, MANE, constraint), matches any member of a `;`-joined cell where the reader splits one (ClinPGx `gene`,
drug labels `genes`: `CYP2C9` finds `CYP2C9;CYP4F2`), an rsID key is read as one (`RS334` and `334` are `rs334`
where the lane declares it), and a column declared for nothing compares the whole cell exactly. Where upstream reads a cell by a rule of its own (0.45),
that rule is applied: `gene_id` on GTEx without its version, `efo_traits` on the GWAS Catalog's `associations` by each
ontology id in the cell. `chrom` matches
with or without the `chr` prefix on every lane, positions exactly. `POST` answers `compares`: per key column asked,
the compare applied, in words, so a short answer can be told from an absent one. Through 0.34 every cell compared
exactly. An older server omits it.

`200 → {"lane", "table", "served_from", "rows": [...], "truncated", "terms", "licence", "licence_reason",
"unpublished", "release", "release_unreadable", "revision", "compares"}`. Errors: `404 unknown_lane`,
`404 unknown_table`, `404 lane_not_available` (also a lane upstream has registered and not published), `503 lane_unreachable`
(0.44: the hub did not answer), `422 lane_needs_keys`, `422 unknown_key`,
`422 position_needs_both`, `422 too_many_keys`, `422 remote_needs_position`, `429`. Client:
`RegistryClient.lane_tables(lane)`, `lane_rows(lane, table, keys)`; `registry-client lanes LANE`,
`registry-client lane-rows LANE TABLE --key column=value`.

**`POST .../derived` gains `passes=`** (repeatable; 0.30): upstream's derived-table passes by their
command names (`gwas`, `opentargets enrich`, `assertions`, `frequencies`, `gene-metrics`, `dosage`,
`gene-validity`, `strchive-validity` (0.36), `ld-pairs`, `literature`, `alphagenome expression`, `gwas-summary-stats` (0.44)), run after
`enrich`, each on its own;
`check.json` gains `passes: [{command, status: ran|skipped|unavailable|retired|failed|planned, detail, tables}]`
(`retired` since 0.40: the source closed the endpoint, so upgrade the enricher rather than re-run).
`offline=true` (the default) answers from snapshots only and costs nothing; `offline=false` lets a pass's
live leg run, charged per upstream on the `/hint` ledger before it runs (`429 hint_pace_decayed` past the
allowance). gnomAD's legs need `REGISTRY_HINT_ALLOW_GNOMAD`; `alphagenome expression` needs
`REGISTRY_PROXY_ALPHAGENOME` and one interval (`gene`, `chrom`, `start`, `end`, 1-based with both ends in it, at most
`REGISTRY_PROXY_ALPHAGENOME_MAX_BP` bases). Errors added: `422 unknown_pass`, `422 expression_needs_interval`,
`422 expression_interval_too_large`. `plan_only=true` (0.42) answers that pass with status `planned` and what the
interval would cost: nothing is asked or charged, and any interval size is accepted (`422 plan_needs_expression` without
that pass). Its entry's `would_refuse` (0.44) is the `error` the same request gets without `plan_only`, or `null` when it would run. `gwas-summary-stats` (0.44) reads the GWAS Catalog studies named by `study` (repeatable, `GCST[0-9]+`), `offline=false` only, and
writes `gwas_summary_stats.csv`: `422 summary_stats_needs_studies` without a study, with something else in its place, or with a study and no
such pass; `422 summary_stats_too_large` past `REGISTRY_GWAS_SUMMARY_STATS_MAX_STUDIES` or `..._MAX_LOOKUPS` (studies times the module's
variants). `gwas` offline answers from the `gwas_catalog` lane (0.44). For a module about an animal, `offline=false` also lets `enrich` ask
Ensembl's own species for positions, charged to `ensembl` per rsID, `422 too_many_variants` past `REGISTRY_ENRICH_MAX_VARIANTS` (0.44; `check.json`'s `enrichment.species_link`).
`GET /caches` gains each lane's `proxied` (`local`, `remote`,
`unavailable`).

---

### 57. `POST /api/v1/lanes/{lane}/{table}/range`  *(anonymous, `hint` bucket, 0.39)*

Body `{chrom, start, end, limit?}`, 1-based and inclusive on GRCh38. Answers the Ensembl lane only
(`ensembl`/`homo_sapiens`), through format 0.12's `variants_in_region`: one row per nucleotide ALT (`id`, `chrom`,
`start`, `ref`, `alt`) in its trimmed spelling, in upstream's order (`order`), at most `limit` rows (default and
maximum `lane_max_rows`), with `truncated`. No span limit: the row limit bounds the work (a whole chromosome at
10,000 rows reads in under a second). This box's copy only (`served_from: local`); without it `404
lane_not_available`. Every other lane or table is `404 range_not_offered` and stays keyed; a window with
`end < start` is `422 bad_window`, a limit over the cap `422 limit_out_of_range`, an unreadable snapshot
`503 lane_unreadable` (no path). Carries `terms`, `unpublished`, `release`, `release_unreadable` as the keyed
route does. SDK: `lane_range(lane, table, chrom, start, end, *, limit=None)`.

### 54–56. `GET /api/v1/seqrepo/1/{ping, metadata/{id}, sequence/{id}}`  *(anonymous, `sequence` bucket, 0.37)*

Reference bases from this box's bound GRCh38 FASTA, on seqrepo-rest-service's paths, so seqrepo's own
clients use the registry with nothing changed but the URI:
`seqrepo+https://registry.just-dna.life/api/v1/seqrepo` for vrs-python's `create_dataproxy` /
`SeqRepoRESTDataProxy`, and for the enricher's `SequenceProxy(uri=...)` (`--sequence-uri`). That is how a
client with no FASTA mints an indel's VRS id or left-aligns it. Upstream's minter reads one window per indel,
so a run of N indels costs about N requests plus a ping and one metadata read per contig; vrs-python's raw
`normalize` reads per slice, 19 requests per indel on average and 45 at worst (measured 2026-12-10, 30
repeat indels). Both mint the same ids through this route as from the FASTA directly.

What is read is the FASTA every enrichment on the box reads (`registry warm-caches --apply` provisions and
binds it; `GET /caches` does not list it, since it is not a lane). It is served only when every GRCh38
primary contig binds; otherwise all three routes are `503 reference_unavailable`, never an answer read from
anywhere else.

- `GET /seqrepo/1/ping` → `200 {"status": "ok", "assembly": "GRCh38", "sequences": 25}`. A seqrepo client
  pings on construction, so an unbound box fails there.
- `GET /seqrepo/1/metadata/{id}` → `200 {"length", "aliases"}`. `aliases` lists every name the sequence
  answers to, `ga4gh:SQ.…` first, then `refseq:NC_…`, `GRCh38:1`, `GRCh38:chr1` (`GRCh38:MT` and
  `GRCh38:chrM` for the mitochondrion). Any alias, a bare `SQ.…` or a bare `NC_…` is accepted as `{id}`.
  seqrepo's `alphabet` and `added` are not served: no client reads them, and neither is a fact this box holds
  without reading a whole contig.
- `GET /seqrepo/1/sequence/{id}?start=&end=` → `200 text/plain`, uppercase bases over the interbase interval
  `[start, end)`. An omitted bound is the contig's start or end. **At most 20,000 bases per request**: a whole
  mitochondrion is servable, a whole nuclear contig is not (`422 window_too_large`). Upstream's mint window is
  `2 × 1024 + len(ref)` bases, 2,051 at most in the measurement above, and no measured client asked for an
  unbounded sequence.

Errors: `404 unknown_sequence` (a name that is not a GRCh38 primary; a seqrepo client reads it as
`KeyError`), `422 invalid_interval`, `422 window_too_large`, `503 reference_unavailable` (no bound
reference, or the file cannot serve a contig; the sentence never names a path), `429`. The `sequence` bucket
is per IP (`REGISTRY_RATE_SEQUENCE_PER_HOUR`, 36,000). Client: `RegistryClient.seqrepo_ping()`,
`seqrepo_metadata(identifier)`, `seqrepo_sequence(identifier, start, end)`.

**Which door for what.** This route hands out bases, for a client that mints or aligns itself.
`POST .../derived` (29a) runs the enrichment on the server against the same FASTA and hands back
`resolution.csv`, its indels' `vrs_id` already minted; use it for a whole spec, and this route for alleles a
client handles on its own.

---

### 48–49. `GET /api/v1/variants?key=`, `GET /api/v1/genes/{symbol}/claims`  *(anonymous, `search` bucket)*

The variant-level catalog (0.31). Every publish records what its version says about each variant, read
from its own parquets (`weights`, `pharm_variants`, `heteroplasmy`, `haplotypes`, and `pgs` ids); only each
module's latest non-yanked version is kept. `registry project-claims` fills it for versions published
before 0.31. `GET /variants?key=` takes one spelling of a variant (rsID, VRS id, or `chrom:start:ref:alt`)
and resolves the others through the recorded aliases. Since 0.32 the key is first folded onto the stored
forms (`spellings`, the key as given first): an rsID in lower case, and coordinates as `chrom:start:ref:alt`
with no `chr`, `:` between the fields and upper-case alleles, so `RS429358`, `chr19:44908684:T:C` and
`19-44908684-T-C` find what `rs429358` finds. Never a strand, a build or a chromosome renaming (`M` is not
`MT`); a VRS id passes as given. **`matched`** (0.32) says whether any spelling is stored for a visible
module: `claims: []` with `matched: false` is a key no visible module spells, with `matched: true` a
variant they name without a claim. `GET /genes/{symbol}/claims` takes an authored gene
symbol (a row's gene is never assigned from its position). Visibility follows the listing: no blacklisted
namespace, and on production no test/sandbox one.

Each claim carries `module`, `version`, `kind` (`weight`, `pharm`, `heteroplasmy`, `haplotype`),
`variant_key`, `genotype` (alleles sorted, `A/G`), `effect_allele`, `direction` (`risk`, `protective`,
`neutral`, or null: not comparable; from `direction`, else an older module's `state`, never a weight's sign),
`weight` (per-module scale, never comparable across modules), `trait_efo_id`, `clin_sig`, `gene`, and
`haplotype` (0.32: a haplotype row's name, `*4`, `e4`; null for other kinds, and for a version projected
before 0.32 until `registry project-claims` re-projects it). `ref` (0.44) is the row's reference allele, null where the row has no
position or was projected before 0.44: at a site with an insertion and a deletion, never match on rsID and genotype without it.

**`conflicts`** is a fact about two modules' statements, never a verdict: a pair is listed only when two
different modules give the **same effect allele**, genotype and non-null trait opposite directions. Every
other pair is counted in `incomparable` by reason (`no_trait`, `other_trait`, `other_effect_allele`,
`allele_not_orientable` for a possible strand flip, `no_effect_allele_or_direction`, `other_build`; 0.44: `other_reference_allele`, `no_reference_allele`), beside
`compared`. **`not_projected`** counts visible modules with no recorded claims yet: their silence is not
agreement. `?pgs_id=` on `GET /modules` keeps modules whose current version names that PGS Catalog score.
Client: `RegistryClient.variant_claims(key)`, `gene_claims(symbol)`, `list_modules(pgs_id=)`;
`registry-client variant KEY`, `registry-client gene SYMBOL`.

---

### 42–44. `GET /api/v1/admin/runs[/{run_id}[/log]]`  *(site admin)*

What `registry upgrade` and its kin left on the server, for diagnosing the enricher against a real
catalog without a copy of the box. Served only for the commands that call the enricher or provision its
snapshots: `upgrade`, `replay-upgrade`, `revalidate`, `warm-caches`. A run of any other command answers
`404 run_not_found`, the same as an id that does not exist, and `?command=` naming one is a `422`.

- **`GET /admin/runs`** → `Page[RunSummary]`, newest first. `RunSummary`: `id`, `command`, `invocation`,
  `started`, `ended`, `outcome` (`ok`, `failed: <class> (exit N)`, or `null` while running), `changed`,
  `pruned`, `reverted_by`, `has_log`, `has_sweep`.
- **`GET /admin/runs/{run_id}`** → `RunDetail`: `{run: RunSummary, sweep: RunSweep | null}`. `RunSweep`
  is the sweep keyed rather than worded: `counts` (modules per status), `problems` and `warnings` (the
  summary lines the terminal printed), `logged_warnings` (records upstream logged, by logger), and
  `items`, one per module: `label`, `status`, `code`, `problem_type`, `head`, `detail[]`,
  `warnings_summary`, `errors_summary` (0.44: a refused module's errors by code), `online_subjects`,
  `drift_to_read` and `seconds` (0.45: how long its re-publish took, `null` where none ran or an earlier sweep). Kept for sweeps from 0.28.3 on; an earlier run has `sweep: null`
  and the same blocks in its log.
- **`GET /admin/runs/{run_id}/log`** → `text/plain`, the whole `run.log`, or its last `tail` lines.

**No filesystem path leaves the server.** Each root the box resolves is replaced by a label (`<runs>`,
`<data>`, `<storage>`, `<cache:ensembl>`, `<cache>`, `<venv>`, `<python>`, `<cwd>`, `~`), and any
absolute path left after that by `<path>`. API keys never reach the log. The copy on the box keeps its
paths. Not rate-limited, like the other site-admin routes.

### 53. `POST /api/v1/auth/rotate`  *(the API key being rotated, 0.34.1)*

`{"revoke_others": false}` → `RotatedKey`: `token` (the new key, shown this once), `account`, `revoked`
(1, or every key the account had with `revoke_others: true`). The key that made the request stops working
in the same transaction that creates the new one. On demand only; not rate-limited, since each call spends
its own key. `422 rotate_needs_api_key` for a JWT session bearer, `401` for no or a dead key.

### 51–52. `GET`, `POST /api/v1/admin/deploy`  *(site admin, 0.34)*

Moving a box to another release without a shell. The server only records the request; `registry supervise`,
which runs the server as its child, makes the move: it prepares with the server still serving, stops it
(open requests finish first), checks out the tag `vX.Y.Z` on a git clone or pins the published version on a
uv project that depends on the package, syncs, starts it, and reads `/health` for `status: ok` and the new
version. A move that does not come up is rolled back to the commit or version that ran before. From 0.34.2 a
box that is not a git clone runs from PyPI through `uvx` on the release's own lock (docs/UPGRADE.md, 0.34).

- **`POST /admin/deploy`** `{"version": "X.Y.Z" | "previous"}` → `202` `DeployRecord`: `id`, `version`,
  `requested_by`, `requested_at`, `phase` (`pending`, `preparing`, `stopping`, `applying`, `checking`,
  `rolling_back`, `done`), `outcome` (`null` while it runs; `deployed`; `refused`, nothing stopped;
  `rolled_back`, the box serves what it did before; `failed`, neither came up; `interrupted`, the supervisor
  stopped mid-move), `detail`, `started`, `ended`, `from_version`, `from_revision`.
  Refusals carry `{"error": code, "errors": [sentence]}`:
  - `409 deploy_not_enabled`: `REGISTRY_DEPLOY` is off on this box (the default).
  - `409 not_supervised`: no `registry supervise` heartbeat in the last 30 s.
  - `409 deploy_in_progress`: a move is waiting or running.
  - `409 maintenance_run_in_progress`: a `registry` command is still running (its record names a live
    process), and it shares the environment the move replaces.
  - `409 server_busy`: a publish holds or waits for the enrichment gate.
  - `409 already_running`: the box serves that release.
  - `409 no_previous`: `previous` with nothing recorded before.
  - `422 invalid_version`: not a plain `X.Y.Z` release (no branch, commit, `v` prefix or pre-release).
  - `422 below_deploy_floor`: older than 0.34.0, the first release with this route; moving there would
    leave no way back but the shell.
- **`GET /admin/deploy`** → `DeployStatus`: `enabled`, `supervised`, `source` (`git` | `uvx`, since 0.34.2),
  `supervisor_version` (it moves at its own next start, not with the server), `running`, `floor`,
  `current` and `previous` (`DeployPoint`: `version`, `revision`, the commit on a clone, and from 0.34.2
  `pinned_at`, the upload time a PyPI release's dependencies are pinned to), `pending`,
  `last`, `history` (finished moves, newest first, at most 20), `busy` (maintenance runs still going).

No path is served: a failing step is named by its command and exit code (`uv sync exited 1`), and its
output goes to the supervisor's own log on the box. Not rate-limited, like the other site-admin routes.
**A key that can call this can swap the running code**, which is why the box must opt in.

### 50. `GET /api/v1/upgrade/status`  *(0.32)*

Which modules' current versions `registry upgrade` has not brought up to date: held back, planned by a
dry run, or built under an older compiler contract with no sweep verdict at all. Anonymous, the `search`
bucket. The module set is the listing's (a current version, no blacklisted namespace).

`?state=` keeps only `held`, `would_upgrade`, `behind`, `unknown` or `current`; `page`/`per_page` as
everywhere (max 100). → `UpgradeStatusReport`: `items`, `total`, `page`, `per_page` over the filtered set,
and over the whole catalog `counts` (per state, every state present, zeros included), `compiler` (this
server's), `swept` (current versions some recorded sweep has a verdict on), `sweeps_on_record` and
`sweeps_since` (the `upgrade` runs read, and when the oldest started).

Each `UpgradeStatusItem`: `namespace`, `name`, `version` (the current one), `state`, `compiled_under`,
`gap` (`none`/`patch`/`contract`/`unknown`, this server's compiler against the manifest's stamp),
`last_sweep` (`null`, or `{started, applied, status, code, problem_type, drift_to_read}`), `kept` and
`kept_stale` (a re-derivation kept for `--accept-drift`, 0.31.1).

How a state is decided, in this order:

1. **`held`**: the newest recorded sweep's verdict on this exact version is `refused`, `held`, `failed`,
   `blocked` or `anomaly`, or a re-derivation of it is kept. The drift hold is a refusal
   (`rederive_drift_needs_reading`), not status `held`. A successor published since is a different
   version and supersedes the verdict.
2. **`would_upgrade`**: the newest verdict is a dry run's `would upgrade` (`applied: false`).
3. Any other verdict (`unchanged`) is **`current`**.
4. With no verdict on record: **`behind`** if the stamp is an older contract than this server's compiler,
   **`unknown`** if the compiler cannot be identified, else **`current`**.

**`current` with `last_sweep: null` means nothing found yet, not nothing to do.** It is read off the manifest's
compiler stamp alone. A sweep also re-publishes for reasons only the stored files show: a `resolution.csv` an
older enricher wrote whose rows name no snapshot release or an older one, or output drift measured under a
compiler patch. Opening every module's files is the sweep's work, never an anonymous route's. `registry upgrade
--dry-run` is the full answer, and once it ran, its verdicts are what this route serves. (Measured on
2026-11-15 from the public catalog: every version either server's sweep would re-derive already read
`behind`.)

"Recorded" means the `sweep.json` of an `upgrade` run on this box: kept since 0.28.3 and never pruned.
A `replay-upgrade` run (a scratch copy) and a reverted run are not read. A sweep before 0.28.3 kept no
record, so what it held shows as `behind`, never as `current`. Nothing here reads storage: the planner's
other reasons to act (a resolution table to re-derive, a measured drift) show only through a sweep's
verdict, and `registry upgrade --dry-run` is the complete answer. No run id, no sentence and no path is
served; the detail is `GET /admin/runs/{id}` (site admins).

`VersionInfo.needs_upgrade` is a different flag: `registry revalidate --set-flag` sets it when a stored
spec fails the current contract. `false` there never means current.

`registry-client upgrade-status [--all]` prints the counts, the coverage, and every version not current.

## Schemas

### ModuleCard
`namespace, name, title, description, icon, icon_set, color, logo_url, latest_version, genome_build,
species: SpeciesInfo, license, owner, stats: CardStats, downloads, stars, views, created_at, updated_at, starred_by_me,
featured, review_count, avg_rating, curated, author_funding_url, org_funding_url`. `stars`/`views`
are counters; `starred_by_me` is true only when the request carried a bearer for an account that
starred the module; `created_at` is the first-publish time, `updated_at` advances on every republish.
`review_count`/`avg_rating` (null when unreviewed) aggregate reviews across versions; `curated` is
true when someone with curate rights highlighted a review. `author_funding_url` is the latest
version's author's donation link; `org_funding_url` is the owning org's (both null when unset).

### Review
`reviewer, version, rating (1-5), verdict (verified|concerns|rejected | null), notes, highlighted,
created_at, updated_at`. Version-scoped; `highlighted` is set by the namespace owner.

### CardStats
`variant_count, study_count, gene_count, genes: string[], categories: string[], clinvar_count,
pathogenic_count, benign_count, clin_sig_variant_counts`. In cards `genes` is truncated to 3; in
detail/manifest it's the full list. `clinvar_count`, `pathogenic_count` and `benign_count` count authored
`variants.csv` **rows**, not variants, and the last two include `likely_pathogenic` and `likely_benign`.
`clin_sig_variant_counts` (0.28) is every ClinVar tier with its
distinct-variant count, zeros included, or `null` for a version compiled before 0.8 (the manifest spells
that `{}`: not counted, never zero of each).

### SpeciesInfo (0.44)
`species` (NCBI taxon id or `null`), `name` (the author's label or `null`), `source`: `stated` (the module names it),
`pre_0_14_default` (compiled before format 0.14 and silent, so human), `genome_build` (read off a build the format knows) or
`unknown`. `null` means it cannot be said: match such a module against no genome. Read a `source` you do not know as a
later format's.

### VersionSummary
`version, artifact_digest, content_signature, genome_build, species: SpeciesInfo, compile_success, yanked, signed, needs_upgrade,
downloads, created_at, changelog, manifest_url, resolution: ResolutionInfo, toolchain,
digest_moved_by_toolchain`. `downloads` is the per-version download count. `toolchain` is
`compilation.toolchain` (format 0.8: `{"python": …, "polars": …}`), `null` before 0.8.
`digest_moved_by_toolchain` (0.28) reads the version against the previous one by semver: when the
two carry the same `content_signature` and different digests, `true` if different toolchains wrote them
and `false` if the same one did; otherwise, or when either side recorded no toolchain, `null`.

`artifact_digest` and `content_signature` are the identity pair and answer different questions.
The digest names the compiled **bytes** and moves whenever a recompile restamps a timestamp, so two
publishes of one spec routinely differ; `content_signature` names the authored **data** and is what
`409 duplicate_content` is keyed on. Comparing two versions of a module, the second is the one to
read. Both are stored values off the manifest, never recomputed on read. `content_signature` is
`null` on a pre-0.5 manifest that carries none. **Added in 0.19** (S14).

### ResolutionInfo
`mode, fully_resolved, trusted, vrs_alleles, vrs_alleles_identified, vrs_complete,
resolution_subjects, positional_rows, positional_rows_placed, expanded_keys, expanded_rows` (the
last five are 0.17), plus `sources[]` and `signature`.

`signature` is `compilation.resolution_signature`, the fact signature over what resolution decided.
It moves when an upstream source revises an answer while `content_signature` stands still, which is
the one situation the identity pair above cannot distinguish from a no-op recompile. **Through 0.18
it and `sources[]` were populated only on the card**, so the version list — the only endpoint that
sees a whole chain — was the one that could not compare it; both are on every copy since 0.19 (S14).
Unlike the five counters, `signature` is not era-gated: it has been nullable since 0.5, so `null`
means the version carries none rather than that it was not read.

`trusted` is tri-state — `false` when the compiler reported a table no VCF can join by position,
`null` when we have no verdict to offer.

**The five counters are `int | null`, and `null` is *not measured* — never `0`.** Each has a
meaningful zero: `resolution_subjects: 0` is a module that resolved nothing, `positional_rows: 0` is
one carrying no PGx/positional table, `expanded_keys: 0` is one where resolution found no one-to-many
expansion. Every version compiled before format 0.6 reports `null` for all five, which is how you
tell the eras apart without probing parquet. Do not coalesce them.

Read `resolution_subjects` **beside** `fully_resolved`: that flag is `all()` over the module's variant
rows, so `fully_resolved: true` with `resolution_subjects: 0` is an empty quantifier rather than a
verdict. "Positionally complete" is `positional_rows_placed == positional_rows` — parts rather than a
ratio, so the size of a shortfall is visible. And `expanded_rows - expanded_keys` is **not** the count
of rows that cannot match; that needs per-row information the manifest does not carry.

### ModuleDetail
`ModuleCard` fields + `readme: string`, `versions: VersionSummary[]`, `latest_manifest: ModuleManifest`,
plus the three format-0.6 blocks below, each projected from the **latest** version's manifest and
each `null` when that version carries none.

`weighting: {scale, method, note} | null` — what the module says its authored `weight` column means
(RM92). All three are **free text and rendered verbatim**; upstream declined to impose a vocabulary,
so neither does this. **`null` is the load-bearing value**: it means the module has not said, which a
consumer must read as *do not combine these weights with another module's*, not as *safe*.

`drafted_from: [{source, dataset}] | null` (0.43) — each source the latest version's authored tables were drafted from, with
the release as the licensing ledger records it, in whatever spelling. The ledger's rows on the `annotation` layer only: a
source this server merely looked a variant up in is not here. The ledger travels with the spec, so this is the publisher's
word, and a row written by hand may name a paper (`pmid:11325323`) or a person. **No verdict**: it does not say whether a newer release exists. `dataset: null` is a
source whose release was not recorded. `[]` is a ledger that names no such source; `null` is *cannot say* (no ledger, not yet
read by `registry project-drafted`, or a detail read from a store).

`gwas_effects: {row_count, variant_count, with_effect_allele, without_effect_allele, measures[],
units[], traits[], sources[], datasets[]} | null` — the GWAS Catalog effect-size sidecar (RM90).
**Read `units` and `without_effect_allele` before using any of it.** More than one entry in `units`
means those betas are on different scales and must not be pooled — one real variant in the reference
corpus carries twelve distinct unit spellings across 62 traits. `without_effect_allele` counts
associations the Catalog published without establishing which allele carries the effect; they are
real evidence and **cannot be used as a weight in any direction**, and they are counted rather than
filtered so that neither dropping nor keeping them can happen by accident. A `row_count` on its own
reads as confidence, which is why it is never rendered alone.

`verification: {closed, closed_at, closed_by, producer, produced_at, checks[]} | null` — whether
anything the module asserts was ever *checked* (RM45). Each entry of `checks` is
`{check, subjects, findings, skipped, detail, source, release, checked_at, checked_source,
witness_source, independence, undecided, drafted_copies, missing_ref_count, agreement_is_evidence, written_here}`, where `skipped: null` means the
check ran; `subjects: 0` beside a reason is *not* the same statement as `subjects: 0` without one.

`drafted_copies` (0.42, format 0.13) counts the rows left out of the comparison because they were copied from the release
they would be compared with, outside `subjects`: `0` is none, `null` is not reported.

`missing_ref_count` (0.44, format 0.14) stands on `reference_allele` alone: the located rows that state no reference base,
outside `subjects`. With `skipped: nothing_to_check` it says that no row stated one. `null` is not reported, never `0`.

`latest_manifest.compilation.diplotype_pairs` (format 0.14) is upstream's, unprojected: per gene, `total` distinct diplotype pairs and
how many are `placeable` from the module's files alone. A reader that takes the reference base from the VCF can place more. The key is
absent on a module with no `diplotypes.csv` and on one compiled before 0.14.

`written_here` is ours (0.42): `true` when this registry's own enrichment run wrote that whole record, `false` when
it arrived with the uploaded spec and is the publisher's word, `null` when it was not recorded, which is a version
published before 0.42 or upgraded from one. A detail read from a store (`hf://...`) answers `null` throughout.

The four witness fields are format 0.8's (RM292), carried verbatim and `null` on a record written before
it: `checked_source` is where the values came from (`authored`, or the source they were copied from),
`witness_source` what they were compared against, `independence` upstream's reading of the two, and
`undecided` the rows a tolerance left without a verdict, outside `subjects`. `agreement_is_evidence` is
ours, read off `independence` (0.28): `true` for `independent`; `false` for `self_consistent`, a
value compared with the source it was copied from, where agreement proves nothing about the value and
only a disagreement says something (the source moved); `null` when it cannot be said, which includes a
member upstream adds later.

**How much of this block is the registry's word, measured rather than asserted: none of it can be told
apart.** A check record is the publisher's word unless this server's run wrote it, and nothing in the
block says which (0.38.8; through 0.38.7 this said a check this server runs "cannot be forged", which was
false). Publish runs enrichment itself, and a record it writes as `ran` displaces whatever arrived under
the same name; a record it writes as *skipped* (`offline`, `not_requested`, `nothing_to_check`,
`no_reference`) does not, so an uploaded `ran` that binds the uploaded bytes publishes as sent. Every
publish here skips `genome_build_agreement` offline. `producer` and `checked_at` are the uploader's to set
as well. A check *this server does not run* is carried **verbatim from the
upload** and is unverifiable, provided the uploaded document binds to the uploaded bytes (since enricher
0.8.3, RM423, records bound to other bytes do not outlive the server's own run). `closed` is
**hash-bound, not signed**: the compiler recomputes the binding against the authored bytes and drops the
closure when it does not match, so a closure cannot outlive an edit, but anyone holding the files can
compute the binding, so `closed: true` is the publisher's word too, and `closed_by` is free text
(measured 2026-11-10; this paragraph said "cannot be claimed by editing a JSON file" until then).

Consequently: **absent reads as *nothing was said*, never as *passed***, and this block is
deliberately **not** on the card and **not** filterable or sortable. A registry that let you rank by
someone else's unverifiable pass would be lending it our credibility.

### WhoAmI
`account: string` (handle), `namespaces: string[]` (every namespace the account is a member of),
`type: "user"|"org"`, `display_name: string|null`, `avatar_url: string|null` (public userpic),
`funding_url: string|null` (public donation link), `email: string|null` (private — only returned to
the account itself). `site_admin: bool` (0.28): whether the account holds the registry-wide
admin flag.

### MemberList / OrgMemberList
`{namespace|org: string, members: [{account: string, role: "owner"|"admin"|"member"}]}`. Roles are
hierarchical (owner ⊃ admin ⊃ member).

### Roles & capabilities
Effective role on a namespace = the highest of the caller's explicit `namespace_members` grant and —
when the namespace is org-owned — their `org_members` role (cascade). Capabilities: **member** =
publish + amend/yank *own* versions; **admin** = + amend/yank *any* + manage namespaces/members +
curate reviews; **owner** = + assign roles + edit settings (incl. funding). `*_own` vs `*_any` is
resolved by `versions.published_by`; a 403 carries `detail: "insufficient_capability"`.

A **site admin** (0.28; an account flag set by the operator CLI) is `owner` on every namespace
and org that **exists**. An unclaimed namespace still answers `403`. The flag adds no route, so on
production it reaches no hard delete, because those routes are mounted on the polygon only.

### StarStatus
`namespace: string, name: string, stars: int, starred_by_me: bool`.

### ModuleManifest  {#modulemanifest}
The source-of-truth contract (from `just-dna-format`; the DB is a projection of it):

```json
{
  "manifest_version": "1.0", "schema_version": "1.0",
  "identity": {"namespace": "just-dna-seq", "name": "coronary", "version": "1.0.0",
               "canonical_id": "just-dna-seq/coronary@1.0.0"},
  "display": {"title": "Coronary", "description": "…", "report_title": "…",
              "icon": "heart", "color": "#db2828"},
  "genome_build": "GRCh38", "curator": "…", "method": "…", "license": null,
  "owner": "just-dna-seq", "authors": [], "created_at": "…", "published_at": "…",
  "stats": {"variant_count": 16, "weights_rows": 48, "study_count": 5, "gene_count": 8,
            "genes": ["…"], "categories": ["…"]},
  "compilation": {"compile_success": true, "compiled_by": "marketplace-server",
                  "compiler_version": "just-dna-compiler 0.1.0",
                  "ensembl_reference": "just-dna-seq/ensembl_variations_split",
                  "compiled_at": "…", "warnings": []},
  "inputs":  [{"name": "variants.csv", "sha256": "sha256:…", "size": 4350}],
  "artifact": {"digest": "sha256:…",
               "files": [{"name": "weights.parquet", "sha256": "sha256:…", "size": 40190}]},
  "logs":    [{"name": "v2.log", "sha256": "sha256:…", "size": 1059987}]
}
```

`artifact.digest` is a Merkle root over `artifact.files` (the version's immutable **byte** identity —
the *content* identity is `content_signature`, see endpoints 29–30);
`inputs` and `logs` are hashed the same way but **not** part of that digest. All hashes are SHA-256,
lowercase hex, `sha256:`-prefixed. A downloader verifies with `just_dna_format.verify_manifest`
(see [CLIENT.md](CLIENT.md) / SPEC §5).

---

## Deployment modes, and the two routes only a test instance serves (0.12)

`REGISTRY_MODE` selects `prod` (default) or `test`. Production is
`registry.just-dna.life`; the **polygon** is `polygon.just-dna.life` (default port
8100 against production's 8000). An unrecognised mode refuses to boot.

Three behaviours differ, and nothing else does:

| | production | polygon (`test`) |
|---|---|---|
| `test-`prefixed namespace / `test_`prefixed module | `422 test_data_on_prod` on publish, on `POST /namespaces`, on every rename to such a name **and**, since 0.46, on `POST /orgs/{org}/namespaces`, and for a handle on `POST /orgs` and `POST /auth/register` — **unless `allow_test_data=true`**, which accepts it with a warning (0.14) | accepted, no flag needed |
| `409 duplicate_content` | considers every version, any account | scoped to the **publishing account** |
| `DELETE` on a module / version | `405` (not mounted) | served |

**Why the delete verb exists.** A published `(namespace, name, version)` is immutable, and its authored
data is claimed by a name-independent `content_hash` that **`yank` does not release**. So on a single
instance every rehearsal permanently burns a version number *and* the right to publish that data under
any other name. On production that is correct — an installed module must keep verifying. On a test box
it makes rehearsal single-use, which is what these routes fix.

**On the dedup difference.** Within-account scoping keeps the gate exercised (your own rename is still
refused) while stopping one tester's rehearsal from blocking another's. The cost is explicit: a polygon
run cannot prove a *cross-account* duplicate would be refused in production.

### 35. `DELETE /api/v1/modules/{ns}/{name}/versions/{version}`  *(bearer — test instance only)*

Hard-delete one version: catalog rows, artifacts, and its content claim. `204` on success,
`404 version_not_found` if it was not there, `405` on a production instance, `403` without namespace
membership — authenticated and namespace-scoped exactly like publish, because the polygon answers on a
public DNS name and "open" means the verb is available, not that it is unauthenticated.

Not a substitute for `yank`, and production has no equivalent by design.

### 36. `DELETE /api/v1/modules/{ns}/{name}`  *(bearer — test instance only)*

The same, for every version of a module at once — a rehearsal usually leaves several behind, and
deleting them one at a time is how a cleanup job half-finishes. `204`, or `404 module_not_found`.

**SDK**: `RegistryClient.delete_version()` / `.delete_module()`. Always present, with no mode logic — a
client cannot know a host's mode before asking, so the limitation is in the docstring rather than in the
method's existence.
