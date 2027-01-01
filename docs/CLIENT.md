# just-dna-registry — Client Reference

The reference client is the **default install** of `just-dna-registry` — import it instead of
re-implementing REST calls + integrity verification. It ships as a Python library
(`RegistryClient`) and an equivalent CLI (`registry-client`). Wire protocol:
[API-REFERENCE.md](API-REFERENCE.md). Every route and the method that calls it: [ROUTES.md](ROUTES.md).

**Normative for:** client **0.14.x–0.45.x** against a server speaking API `v1` (0.45 adds `hint_eqtl`, gives `publish` and `import_module` answers `publish_notes`, and reads format 0.15, which an older client cannot; 0.44 adds no method: `list_modules(species=)`, `derived(study=)` and `draft`'s `trait=`, `include_flank=`, `max_p=`, `max_variants=`, and it reads format 0.14, which an older client cannot; 0.43 adds no method: `get_module` answers carry `drafted_from`; 0.42 adds `derived(plan_only=)`, and reads format 0.13, which an older client cannot; 0.41 adds `store=` and an `hf://datasets/ORG/REPO` URL; 0.37 adds `seqrepo_ping`, `seqrepo_metadata` and `seqrepo_sequence`; 0.34.1 adds `rotate_key`; 0.34 adds `deploy_status` and `deploy`; 0.33 adds no method: `lane_tables` and `lane_rows` answers carry `release`, `release_unreadable` and `revision`; 0.32 adds `upgrade_status`; 0.31 adds `variant_claims`, `gene_claims` and `list_modules(pgs_id=)`; 0.30 adds `lane_tables`, `lane_rows`, and `derived(passes=, offline=, gene=, chrom=, start=, end=)`; 0.29 adds `rename_namespace`; 0.25 added nine methods
and moved none; 0.26 adds none and gives `RegistryError` its `headers`, `retry_after` and `bucket`;
0.27 adds none and gives `publish` a `pack=` keyword and an archive path, needing a 0.27 server;
0.28 adds `merge_accounts`, `rename_account` and `admin_rename_account`, gives `publish` `recover_within=`
and `list_modules` `clin_sig=`, and points `catalog_stats` at `GET /stats` with its signature kept).
Every method signature and
payload shape here is exact for that range. The client surface is additive within `v1`: methods gain
optional keyword arguments and responses gain fields, so code written against an earlier 0.x client
keeps working — [CHANGELOG.md](CHANGELOG.md) carries a **client surface** line per release naming
any method whose signature moved, so a consumer can answer "did this release touch anything I call?"
without reading the release (S2).

## Install

```bash
pip install just-dna-registry            # client only (httpx + just-dna-format)
pip install just-dna-registry[server]    # + the server (FastAPI app, compiler, admin CLI)
```

## Configuration

Both the Python client and the CLI take the base URL and (for writes) an API key. The CLI reads
them from flags, then environment, then a `.env` found from the **working directory** upward. Before
0.27.1 it searched from where the package was installed instead, so in a checkout it read that
checkout's `.env` whatever directory you ran it from. **The Python client reads no `.env` at all**:
importing `RegistryClient` leaves `os.environ` alone, and it reads neither variable, so pass the URL
and token to the constructor.

| Setting | Env var | CLI flag | Default |
|---|---|---|---|
| Base URL | `REGISTRY_URL` | `--url` | `http://127.0.0.1:8000` |
| API key | `REGISTRY_TOKEN` | `--token` | — (required for publish/import/update) |
| Store to read while the registry does not answer (0.41) | `REGISTRY_STORE` | — | — |

The base URL may also be a registry's store, `hf://datasets/ORG/REPO`: read-only, with no registry running
(*Reading a store*, below).

```bash
export REGISTRY_URL=https://registry.just-dna.life
export REGISTRY_TOKEN=mk_live_…
```

## Python ↔ CLI at a glance

| Capability | `RegistryClient` method | `registry-client` command | Auth |
|---|---|---|---|
| List / search | `list_modules(q=, gene=, category=, …)` | `list` | — |
| Module detail | `get_module(ns, name)` | *(use the API / `download`)* | — |
| Version list | `versions(ns, name)` | *(via detail)* | — |
| Full manifest | `manifest(ns, name, v)` | *(written by `download`)* | — |
| List logs | `logs(ns, name, v)` | *(via `download`, which fetches them)* | — |
| Find by digest | `lookup_by_digest(digest)` | `find-by-hash` | — |
| Batch find by digest | `lookup_by_digests(digests)` | *(programmatic)* | — |
| Content signature (local) | `content_signature(spec_dir)` | `signature` | — |
| Find by content signature | `lookup_by_signature(sig)` | `signature --lookup` | — |
| Already published? | `is_published(spec_dir, namespace=, name=)` | `signature --lookup` | — |
| Validate a spec | `validate(ns, name, spec_dir)` | `validate` | bearer |
| Full publish dry run | `check(ns, name, spec_dir)` | `check` | bearer |
| Server liveness | `health()` | *(programmatic)* | — |
| Which snapshots it holds | `cache_status()` | `caches` | — |
| Get derived tables for a spec | `derived(ns, name, spec_dir)` | `derived` | bearer |
| Draft rows from a server snapshot | `draft(spec_dir, source=…)` | `draft` | bearer |
| What is this variant? | `hint_variant(rsid=…)` | `hint variant` | — (offline) |
| Many variants at once | `hint_variants(keys)` | *(programmatic)* | — (offline) |
| Does this citation exist? | `hint_citation(pmid=…)` | `hint citation` | bearer |
| Gene / trait currency | `hint_gene(symbol=…)` · `hint_trait(curie=…)` | `hint gene` · `hint trait` | bearer |
| Is it a GTEx v8 eQTL? | `hint_eqtl(chrom=…, start=…, ref=…, alt=…)` | `hint eqtl` | — (snapshot) |
| hg19 coordinate → rsID | `hint_old_assembly(chrom=…, start=…)` | `hint old-assembly` | bearer |
| Exchange key for a JWT | `issue_jwt_token(api_key)` | *(programmatic)* | api key |
| Self-register | `register(install_id, account)` | `register` | install-id |
| Namespace availability | `namespace_available(ns)` | `namespace-available` | — |
| Claim namespace | `claim_namespace(ns)` | `claim-namespace` | bearer |
| Download + verify | `download(ns, name, v, dest)` | `download` | — |
| Download tarball | `get_tarball(ns, name, v, dest)` | `download … --tarball` | — |
| Publish (spec dir or archive) | `publish(ns, name, v, spec_dir, pack=)` | `publish [--pack]` | bearer |
| Publish (archive) | `import_module(ns, name, v, archive)` | `import-module` | bearer |
| Bump a version | *(`get_module` + `publish`)* | `update-module-version` | bearer |
| Amend changelog | `amend_changelog(ns, name, v, text, append=)` | `amend-changelog` | bearer |
| Amend logo | `amend_logo(ns, name, v, logo_path)` | `amend-logo` | bearer |
| Amend readme (card prose) | `amend_readme(ns, name, v, path_or_text)` | `amend-readme` | bearer |
| Set card subtitle (module-wide) | `set_short_description(ns, name, text_or_None)` | `set-short-description` | bearer |
| Merge a lost-key account into its owner's new one | `merge_accounts(source, into, apply=False)` | `merge-accounts` | site admin |
| Rename your own handle | `rename_account(name, dry_run=False)` | `rename-account NEW` | bearer |
| Rename any account's handle (an org's too) | `admin_rename_account(account, name, apply=False)` | `rename-account NEW --account OLD` | site admin |
| Browser console over any registry | *(a page, not a method — see [UI.md](UI.md))* | `ui` | optional bearer |

---

## Python: `RegistryClient`

```python
from just_dna_registry import RegistryClient, RegistryError

with RegistryClient("https://registry.just-dna.life", token="mk_live_…") as mkt:
    ...
```

**`RegistryClient(base_url, token=None, timeout=120.0, transport=None)`** — a context manager
(closes the underlying `httpx.Client`). `transport` is for tests (e.g. an ASGI transport).
Non-2xx responses raise **`RegistryError(status_code, detail)`**, carrying the response `headers`
(lower-cased) and, for a `429 rate_limited`, `retry_after` (seconds, from `Retry-After`) and
`bucket` (from `X-RateLimit-Bucket`) — both `None` where the server sent neither, which is every
other status and any registry before 0.26. `str(err)` names both when present.

### Reads (no token)

- **`cache_status() -> CacheStatusReport`** — which snapshot lanes that deployment can read, and for
  an absent one the route it would arrive by and the reason it has not. The question to ask *before*
  deciding whether to provision the multi-gigabyte snapshots locally or lean on a registry that
  already has them, and the one to ask *after* a `check` reports a source skipped — the reason is
  usually here rather than in the spec.

  Three states, not two: `present`, `absent`, and **`partial`** for a directory holding something
  that is not a readable snapshot. The last is the case provisioning declines to act on rather than
  overwriting, so it needs a different move (shift the directory aside) than `absent` does. Read
  `licence_skip` beside a gated lane: a lane the deployment's declared use declines will never arrive
  from a pull however many times one is run. No filesystem paths come back, by design.

- **`seqrepo_ping() -> dict`, `seqrepo_metadata(identifier) -> dict`, `seqrepo_sequence(identifier,
  start=None, end=None) -> str`** (0.37) — reference bases from the deployment's bound GRCh38 FASTA, on
  seqrepo's REST paths. These methods are for a look; the clients that mint VRS ids take the URI instead:
  `seqrepo+https://registry.just-dna.life/api/v1/seqrepo` for vrs-python's `create_dataproxy` and
  the enricher's `SequenceProxy(uri=...)`. `identifier` is `ga4gh:SQ.…`, `refseq:NC_…`, `GRCh38:1` or
  `GRCh38:chr1`; at most 20,000 bases per read (`422 window_too_large`); a box with no bound reference
  answers `503 reference_unavailable`. For a whole spec, `derived` mints its indels' ids on the server.

- **`list_modules(*, q=None, category=None, gene=None, genome_build=None, owner=None, license=None,
  namespace=None, featured=None, include_blacklisted=False, has_gene_validity=None,
  has_clinical_assertions=None, has_gwas_effects=None, has_frequencies=None,
  weighting_declared=None, clin_sig=None, species=None, group=None, sort="name", page=1, per_page=20) -> dict`** — a `Page` of
  cards; `None` filters are dropped. Keyword-only and fully named on purpose: the server ignores a
  query param it does not know, so a misspelled facet would otherwise come back as a *wider* result
  set that looks like a working search.
  - The five fact-table filters (0.17) select on what a module's **current** version carries and are
    tri-state — omitted means "do not filter", which is not `False`. `weighting_declared=False` is
    the useful negative: it finds the modules that have not stated what their `weight` column means,
    i.e. the ones you must not aggregate across.
  - `clin_sig` (0.28) keeps modules whose current version has variants in that ClinVar tier, counted
    over `variants.csv` by a format-0.8 compile. A module compiled earlier was not counted and never
    matches (its card's `stats.clin_sig_variant_counts` is `None`). An unknown tier is
    `422 invalid_clin_sig`.
  - `species` (0.44) keeps modules about one organism, by NCBI taxon id. A module whose organism cannot be said matches none,
    human included. A client on a format older than 0.14 is listed human modules only.
- **`get_module(namespace, name) -> dict`** — module detail (readme, versions, `latest_manifest`,
  full `stats.genes`), plus the format-0.6 blocks `weighting`, `gwas_effects` and `verification`,
  each `null` when the latest version carries none. Two reading rules that the API reference spells
  out and are worth repeating where they will be met: a `null` `weighting` means *the module has not
  said what its weights mean* (not that they are comparable), and an absent `verification` means
  *nothing was said* (not that anything passed). If you render `gwas_effects`, render `units` and
  `without_effect_allele` — a bare `row_count` reads as confidence the data may not support.
- **`versions(namespace, name, *, page=1, per_page=20) -> dict`** — a `Page` of `VersionSummary`.
  The listing is paged server-side (`per_page` max 100), so a long history needs the second page.
  - **This is the call for "what moved between two versions" (0.19).** Each row carries both
    identities — `artifact_digest` for the compiled bytes, `content_signature` for the authored data
    — plus `resolution.signature`, the fact signature. Read them in that order: a differing digest
    over an equal `content_signature` is a recompile, and a differing `resolution.signature` over an
    equal `content_signature` is an upstream source having revised an answer, which is the case no
    digest comparison can see. Before 0.19 only the digest was here and the rest cost one
    `manifest()` per version (S14).
- **`manifest(namespace, name, version) -> ModuleManifest`** — the parsed `just_dna_format`
  manifest.
- **`logs(namespace, name, version) -> list[dict]`** — `[{name, sha256, size, url}]`.
- **`lookup_by_digest(digest) -> list[dict]`** — matches `[{namespace, name, version, yanked}]`
  (empty if none).
- **`lookup_by_digests(digests) -> dict[str, list[dict]]`** — batch: `{digest: matches}` in one
  request (classify many local modules; digests come from their `manifest.json`).

### Reading a store (0.41)

A registry that keeps its artifacts in a HuggingFace dataset repo can be read there with no registry running.

- **`RegistryClient("hf://datasets/ORG/REPO")`** answers `list_modules`, `get_module`, `resolve_version`, `versions`,
  `manifest`, `logs`, `download`, `get_tarball`, `server_version` and `assert_compatible` as a registry does. Anything
  else, every write included, raises **`StoreCannotAnswer`** (a `RegistryError`, in `just_dna_registry.errors`), and so
  does a listing filter the store's index cannot apply (`gene`, `pgs_id`, `sort="downloads"`, ...). Counters are `None`.
- **`RegistryClient(url, store="ORG/REPO")`** asks the registry, and reads the store when the registry does not answer (no
  connection, a timeout, a proxy's 502, 503 or 504). It logs a warning and counts the reads in **`answered_by_store`**.
  Nothing is written while it does.

The whole contract, the index's shape included: [INTEGRATION_0_41.md](INTEGRATION_0_41.md).

### Onboarding (community self-service)

- **`register(install_id, account) -> dict`** — `{token, account, namespaces}` from a proof-of-work
  install-id (no auth; mints the key). Grind an id with `generate_install_id()` (also exported at
  top level: `from just_dna_registry import generate_install_id`).
- **`namespace_available(namespace) -> dict`** — `{namespace, valid, available}`.
- **`claim_namespace(namespace) -> dict`** *(token)* — claims it for your account
  (`{namespace, owner, already_owned}`); raises `RegistryError` `409`/`403` if taken/over-limit.
- **`download(namespace, name, version, dest, *, include_logs=True, include_inputs=False,
  layout="flat") -> ModuleManifest`** — fetches the artifact files (and logs), writes
  `manifest.json`, and **verifies integrity** with `verify_manifest` (raises `IntegrityError` on
  mismatch). Returns the manifest.
  - `include_inputs=True` also fetches the **authored** spec — `module_spec.yaml`, `variants.csv`
    and the table CSVs — and hash-checks each against `manifest.inputs`. Off by default because the
    download listing is the compiled parquets and an installer wants nothing else; on, it is the
    difference between downloading an artifact and downloading a module.
  - `layout="split"` (0.14) moves the machine-written tables — `resolution.csv` and the fact
    sidecars — into `derived/`, so a reader can tell the enricher's files from the author's, and
    drops a `WHERE-THIS-CAME-FROM.md` beside them. Applied **after** verification, never before: the
    manifest attests flat names, so a tree split first is a tree that fails to verify. Re-uploading
    either layout publishes the same module — the server flattens it back and none of these files is
    in the content signature. `split_derived(module_dir)` is the same move as a standalone function.
  - **It separates properly since 0.17, and that is upstream's doing.** Through 0.16 the manifest
    had fields for `logs` and `logo` and none for the derived CSVs, so a downloader could not
    receive them at all and `derived/` was created only if something happened to land in it — filed
    as S26 and answered by format 0.6's `manifest.derived`. `include_inputs=True` now fetches the
    machine-written sidecars alongside the authored spec and hash-checks them
    (`verify_manifest(check_derived=True)`), which is what makes a downloaded module recompile where
    it lands: the compiler never fetches, so `resolution.csv` has to arrive with it.
  - The readme travels too, verified like everything else (`manifest.readme`, S5). Before 0.6 it was
    prose the server rendered on a card and no client could check.
  - **Nothing unverified reaches `dest` (0.46.1).** The files are fetched into a temporary folder and moved in once they all match. A refused
    download leaves `dest` as it was; before, it left the files it had refused there.
- **`get_tarball(namespace, name, version, dest) -> Path`** — saves the version as one `.tar.gz`, the bytes as sent. **Since 0.46.1 it is verified
  first** and can raise `IntegrityError`, where it checked nothing: a changed file, a missing file of the artifact, a file the manifest does not name, or an archive
  cut short. Then `dest` is not written, and an archive already there stays. A missing log or input is no error. The check is against the manifest in
  the archive, so it finds damage and a file changed in storage, not a sender who rewrote the manifest too. It works with `check_version=False` for a manifest
  your installed format can read. To replace an installed module, unpack beside it and swap, so a failed unpack leaves the old one.

### Writes (token required)

- **`publish(namespace, name, version, spec_dir, changelog="", *, allow_test_data=False, pack=False, recover_within=600.0) -> PublishedManifest`**
  The answer is a `ModuleManifest` with `publish_notes` (0.45): what the publish rewrote, found or could not check; `None` where that is
  not known (an older server, or an answer recovered after a lost connection). Dumping it leaves the notes out.
  — uploads the spec directory (`gather_spec_files` collects yaml/csv/md/logo/logs, skipping parquets +
  `manifest.json`) and returns the compiled manifest. **`spec_dir` may be a `.tar.gz`/`.zip`, and
  `pack=True` compresses a directory client-side** (0.27, needs a 0.27 server): the same files travel
  in one archive part, logo included, so it publishes the same module. Use it for a spec over the
  transfer bound, which is refused `413 upload_too_large` raw. Before 0.27 such a spec had to go
  through `import_module`. A `derived/` subfolder, a legacy `MODULE.md`
  and a format-0.6 `licensing.csv` are all normalised server-side — see *Spec layout* in
  [API-REFERENCE.md](API-REFERENCE.md). **A lost response is recovered** (0.28): when the connection
  fails after the upload left, `publish()` polls the version's manifest for up to `recover_within`
  seconds and returns it when it appears with every authored table you sent byte-identical
  (`module_spec.yaml` is compared but not required, since the server rewrites registry-owned keys in
  its `module:` block). At the deadline, or when the version landed with other tables, it re-raises
  the original `httpx` error with a note saying which; `recover_within=0` turns it off. Works against
  any server version. Nothing to do on your side: send the spec as your tooling
  wrote it.
- **`import_module(namespace, name, version, archive_path, *, changelog="", display=None) -> ModuleManifest`**
  — uploads a zip/tar.gz. `display` (`title/description/report_title/icon/color`) is used only for
  legacy parquet-only archives. `display["genome_build"]` rides along the same channel but is *not*
  display metadata: the build decides the identity key, so a GRCh37 archive with no `manifest.json`
  must declare it or it is reversed as the format's GRCh38 default, minting `variant_key`s for a
  base the module never carried. See API-REFERENCE §import.

**The three amends** are the only way to repair a *published* version, and all three are
out-of-digest: the artifact, its `artifact.digest` and any signature over it stay untouched, so
neither the version number nor the `content_hash` claim moves. Each needs amend rights (own version
for a member, any for admin+).

- **`amend_changelog(namespace, name, version, changelog, *, append=False) -> dict`** — replace (or
  append to) a version's changelog.
- **`amend_logo(namespace, name, version, logo_path) -> dict`** — replace the version's logo image.
- **`amend_readme(namespace, name, version, readme) -> dict`** — replace the module card's prose.
  Takes a `Path` **or** the markdown text: a tool usually has the file, a human fixing one sentence
  has the string. `""` blanks the card. This is the amend that matters most — the readme is where a
  module says what it is *not*, and `description` is one sentence that cannot carry a caveat.
- **`set_short_description(namespace, name, short_description) -> dict`** — set or clear the
  registry-held subtitle a listing shows (format 0.7, RM133). **Module-level**, unlike the two above:
  those describe an artifact, this describes the module a search finds. It overrides only what a card
  renders — the authored subtitle stays `module.description` in `module_spec.yaml`, so amending this
  moves no `content_signature`, no `artifact.digest` and no `manifest.inputs`, and spends no version
  number. `None` clears the override and falls back to the authored subtitle; `""` sets a deliberately
  blank one. At most 240 characters (0.28; was 120) and one line, refused rather than truncated.

### Identity & profile (token)

- **`whoami() -> dict`** — `{account, namespaces, type, display_name, avatar_url, email, site_admin}` (`email`
  only ever returned to the account itself).
- **`update_profile(*, email=None, display_name=None, avatar_url=None, funding_url=None) -> dict`** — edit your own
  profile; only the fields passed are sent, `""` clears one. `type` is not self-editable.

### Social & moderation (token)

- **`star(ns, name)` / `unstar(ns, name) -> dict`** — toggle a favourite (idempotent).
- **`reviews(ns, name, version=None) -> list[dict]`** — a module's (or one version's) reviews,
  highlighted first (anonymous).
- **`review(ns, name, version, *, rating, verdict=None, notes=None) -> list[dict]`** — post/update
  your review of a version (one per account per version); returns the version's review list.
- **`delete_review(ns, name, version) -> list[dict]`** — remove your own review.
- **`highlight_review(ns, name, version, reviewer, *, highlighted=True) -> list[dict]`** — owner
  highlights (or un-highlights) a review — the `curated` signal.
- **`yank(ns, name, version)` / `unyank(...) -> dict`** — owner: drop from listings/`latest` (kept
  fetchable) or reverse it.
- **`members(ns) -> list[dict]`**, **`add_member(ns, account, role="member")`**,
  **`remove_member(ns, account) -> dict`** — namespace membership (`owner|admin|member`; adding a
  member needs admin+, granting admin/owner needs owner).
- **`merge_accounts(source, into, *, apply=False) -> dict`** — **site admins only.** Fold a
  lost-key account into its owner's new one: namespaces, roles, authored versions, stars and
  reviews move, and `source`'s keys are revoked. Since 0.28 it also amends `owner` on the lost
  account's manifests to `into` (`owner_versions`, `owner_amended`). Reports only unless `apply=True`.
- **`rename_account(name, *, dry_run=False, allow_test_data=False) -> dict`** (0.28) — rename your own
  handle. The old one stays reserved to your account, old links follow it, and `owner` is amended on
  every manifest naming you (outside the digest: nothing changes identity). Returns the
  `AccountRename` report; anything under `failed` is finished by calling it again. An org asks a site
  admin; self-service stops at three retired handles. Since 0.29 the namespace spelled like the old
  handle renames with it when the account owns it (`namespaces_renamed`).
- **`rename_namespace(namespace, name, *, dry_run=True, allow_test_data=False)`** (0.29): a namespace's
  owner, or a site admin, renames it. Every version moves (files copied, `identity.namespace` and
  `canonical_id` amended, no identity moved), the old copies are kept, and the old name stays an alias:
  `old/module` keeps resolving for reads and publishes, the response header `X-Namespace-Current` names
  the new one, and nobody else can claim the old name. `registry-client rename-namespace NS NEW [--apply]`.
- **`admin_rename_account(account, name, *, apply=False, allow_test_data=False) -> dict`** (0.28) —
  **site admins only.** The same for any account; `account` may be a retired handle. Reports only
  unless `apply=True`.

### Orgs & funding (token)

- **`create_org(name) -> dict`** — create an org account (caller becomes owner).
- **`org_members(org)`**, **`add_org_member(org, account, role="member")`**,
  **`set_org_role(org, member, role)`**, **`remove_org_member(org, member) -> dict`** — org
  membership (roles cascade to org-owned namespaces).
- **`update_org_settings(org, funding_url=…, display_name=…, avatar_url=…, email=…) -> dict`** — edit
  the org profile (owner-only).
- **`create_org_namespace(org, namespace) -> dict`** — claim a namespace owned by the org (admin+).
- Funding: set your own via `update_profile(funding_url=…)`; a module card carries both
  `author_funding_url` and `org_funding_url`.

### Discovery & stats

- **`groups() -> list[dict]`** — the listing tabs `[{key, label, description}]`. Same keys on every
  server; `all`'s **description** differs on a `mode=test` deployment, where nothing is excluded
  (0.21.1). Render what you are served rather than a label baked into the client.
- **`catalog_stats(namespace=None, *, group=None) -> dict`** — aggregate totals (modules,
  namespaces, downloads, stars, views, reviews, curated, variants, studies, genes) over what the
  listing shows. Since 0.28 one request to `GET /stats`; against an older server it pages the listing
  and rolls up the card fields, as before.
  - **It inherits the default listing's server-side scope.** Against a *pre-0.21.1* test instance
    that meant every total came back `0`, since the listing excluded all its sandbox namespaces —
    pass `group="test"` when talking to one. Against 0.21.1+ the default is already the whole
    catalog on both modes and no argument is needed.

### Helper

- **`gather_spec_files(spec_dir) -> list[tuple[str, bytes]]`** — the uploadable (relative-name,
  bytes) pairs for a spec dir; excludes compiled `*.parquet` and `manifest.json`.

### Example

```python
from just_dna_registry import RegistryClient, RegistryError

with RegistryClient(url, token) as mkt:
    m = mkt.import_module("just-dna-seq", "coronary", "1.0.0", "coronary_v1.zip")
    print(m.artifact.digest)

    if mkt.lookup_by_digest(m.artifact.digest):
        print("already published")

    mkt.download("just-dna-seq", "coronary", "1.0.0", "./coronary")  # verifies or raises

    try:
        mkt.publish("just-dna-seq", "coronary", "1.0.0", "./spec")   # same version again
    except RegistryError as e:
        assert e.status_code == 409  # version_exists
```

---

## CLI: `registry-client`

All commands accept `--url` (or `$REGISTRY_URL`); write commands accept `--token`
(or `$REGISTRY_TOKEN`).

### `list`
```bash
registry-client list [--q TEXT] [--gene GENE] [--category CAT] [--sort name|downloads|recent]
```
Prints one line per module (`ns/name@latest [N variants, M genes] ↓downloads — title`).

### `download`
```bash
registry-client download NS NAME VERSION DEST          # extract + integrity-verify into DEST/
registry-client download NS NAME VERSION DEST --with-inputs --layout split   # a readable module
registry-client download NS NAME VERSION FILE.tar.gz --tarball   # save a single tar.gz
```
`--with-inputs` adds the authored spec, which a bare download leaves behind; `--layout split` then
sorts the enricher's tables into `derived/`. Both are off by default.

### `register`
```bash
registry-client register ACCOUNT [--install-id jdi1_…] [--difficulty 20]
```
Grinds an install-id (unless `--install-id` given), self-registers, and prints the account,
install-id, and API key. Save both; put the key in `REGISTRY_TOKEN`.

### `namespace-available` / `claim-namespace`
```bash
registry-client namespace-available alice-mods
registry-client claim-namespace alice-mods        # (token)
registry-client merge-accounts nam1 name2 [--apply]  # (site-admin token) fold a lost-key account
```

### `find-by-hash`
```bash
registry-client find-by-hash sha256:…                  # by digest
registry-client find-by-hash --manifest ./mod/manifest.json    # read digest from a local manifest
```
Exit code `1` (and "not published") if there are no matches.

### `publish`  *(token)*
```bash
registry-client publish NS NAME VERSION SPEC_DIR [--changelog "…"] [--pack] [--recover-within 600]
```
Uploads a spec directory (must contain `module_spec.yaml` + `variants.csv` + `studies.csv`). On
success it **stamps** the returned manifest into `SPEC_DIR/manifest.json`, so the local module is
afterwards discernible as published-by-you (identity + `published_at`). `--pack` sends the directory
as one compressed archive, and `SPEC_DIR` may also be a `.tar.gz`/`.zip` (not stamped, since there is
no directory to stamp). Every file travels either way, `logo.png` included (0.27).

**A bound polygenic score brings its own terms** (0.39, format 0.12). A `pgs.csv` row naming a `model` needs
`catalog_score_terms.csv` beside it, and this server does not fetch it for you: without the table, publish,
`check` and `/derived` all answer `invalid_spec`. Run the enricher on your own machine (`just-dna-enricher enrich`)
and upload the table it writes. The Catalog's weights stay outside the module's `content_signature`; the pin
inside it is `pgs.csv`'s `scoring_digest`.

**A dropped connection is not a failed publish.** On a large spec the server may still be compiling
when a proxy closes the connection (`httpx.RemoteProtocolError: Server disconnected`), and it indexes
the version when it finishes. Since 0.28 the client waits for it (`--recover-within`, default 600
seconds) and reports success when the version lands with the tables you sent. When it gives up it
says whether the version never appeared or appeared with other tables. Even then, do not retry blind:
check with `registry-client list --namespace NS`, or `is_published(spec_dir, namespace=NS, name=NAME)`
from Python. A retry is safe in the sense that it cannot damage the published version (it gets
`409 version_exists`), but it costs a second compile and a script under `set -e` stops on the 409
instead.

### `import-module`  *(token)*
```bash
registry-client import-module NS NAME VERSION ARCHIVE.zip \
    [--changelog "…"] [--title …] [--description …] [--report-title …] [--icon …] [--color …] \
    [--genome-build GRCh37]
```
Publishes from a zip/tar.gz. Every member of a spec archive is carried, so put `logo.png` (and
`README.md`) in the archive to get them on the card. `--icon`/`--color` set no logo. Display flags
apply only to legacy parquet-only archives. For a spec, `publish --pack` (0.27) is the same publish.
`--genome-build` is not one of them: it decides the identity key, and a bare parquet archive that
carries no `manifest.json` and is not GRCh38 needs it declared.

### `amend-changelog` / `amend-logo` / `amend-readme`  *(token)*
```bash
registry-client amend-changelog NS NAME VERSION "text" [--append]
registry-client amend-logo      NS NAME VERSION ./logo.png
registry-client amend-readme    NS NAME VERSION ./README.md
registry-client amend-readme    NS NAME VERSION -            # read the markdown from stdin
registry-client amend-readme    NS NAME VERSION --clear       # blank the card, said out loud
```
Post-publish repair, all out-of-digest: no version bump, no new `content_hash`. `amend-readme`
landed in 0.15.0 (S9) — the client method had shipped a release earlier, which left a CLI-only
author with a blank card and nothing to run. It takes a file, or `-` for stdin, which is how a shell
spells the method's path-*or*-text argument; an empty file is refused, because that is
indistinguishable from a typo'd path and a blank card is the thing being repaired.

### `update-module-version`  *(token)*
```bash
registry-client update-module-version NS NAME VERSION SPEC_DIR [--changelog "…"]
```
Fetches the module's current latest, checks `VERSION` supersedes it (SemVer), and publishes. Errors
if the module doesn't exist yet (use `publish`) or `VERSION` isn't greater than latest.

---

### `ui`  *(0.23)*

```bash
registry-client ui --url https://polygon.just-dna.life                 # opens a browser
registry-client ui --url https://registry.just-dna.life --token mk_live_… --no-open
registry-client ui --port 0 --host 127.0.0.1                                  # any free port
```

Serves the registry **console** ([UI.md](UI.md)) locally and proxies `/api`, `/health` and `/docs`
to the registry at `--url` — the same page every server mounts at `/ui/`, pointed wherever you
like. Reads need no token. With `--token` (or `$REGISTRY_TOKEN`) the proxy adds the bearer to any
request that carries none, so the key never enters the browser; that makes the listening socket as
powerful as the key, so it binds to loopback and refuses `--token` with another `--host` unless you
pass `--expose-token`. Runs on the client-only install: the server is stdlib, the proxy is `httpx`.

## Server admin CLI (`registry`, needs `[server]`)

Not part of the client surface, but for completeness — run **on the server**, against its DB/storage:

```bash
registry serve --host 0.0.0.0 --port 8000
registry supervise --host 0.0.0.0 --port 8000      # serve as a child; moves on POST /admin/deploy (0.34)
registry init-db
registry issue-key <account> -n <namespace>          # mint an API key
registry show-keys <account>                         # print a lost key again (0.33.1; terminal only)
registry-client rotate-key --env-file .env --env-var REGISTRY_TOKEN   # holder trades a key in place (0.34.1)
registry revoke-key <key>                            # invalidate a leaked key
registry revoke-account <account> [--yes]            # invalidate all of an account's keys
registry feature <ns> / unfeature <ns>               # curate: float a namespace to the top
registry feature-module <ns> <name>... / unfeature-module <ns> <name>...   # the same, module by module (0.43.3)
registry blacklist <ns> / unblacklist <ns>           # moderate: hide from default listings
registry remove-version <ns> <name> <v> [--yes]      # hard-delete ONE version (not yank)
registry remove-module <ns> <name> [--yes]           # hard-delete a whole module (all versions)
registry remove-namespace <ns> [--yes]               # purge + free the namespace
registry add-member <ns> <acct> --role owner|admin|member    # namespace membership
registry issue-key <acct> --site-admin               # registry-wide admin (owner on every namespace)
registry site-admin <acct> [--grant|--revoke]        # show / set / clear that flag
registry merge-accounts <lost> <into> [--apply] [--yes]  # fold a lost-key account into the new one
registry create-org <name>                           # create an org account
registry add-org-member <org> <acct> --role owner|admin|member
registry remove-org-member <org> <acct> / list-org-members <org>
registry set-funding <acct-or-org> <url>             # set/clear a donation link ('' clears)
registry issue-key <acct> --email … --display-name … --avatar-url … --type user|org
registry export-keys [-o auth.json]                  # dump accounts + API keys + namespaces (SECRET)
registry import-keys auth.json                       # restore the auth graph (idempotent)
registry reset-db [--keep-keys|--wipe-keys]          # wipe catalog; keeps keys by default; types RESET
```

`export-keys`/`import-keys` move the **auth graph** (accounts, API keys, namespaces, memberships)
between DBs/environments; the export contains live tokens, so protect it. `reset-db` clears the
catalog projection for a fresh start while keeping your keys (so you don't lock yourself out); it
requires typing `RESET` and does not touch artifact storage. The **signing key** is a PEM file
(`REGISTRY_SIGNING_KEY`), never in the DB — copy it directly to reuse across environments.


---

## Pre-flight: predict a publish before spending one

Three commands, cheapest first.

```bash
registry-client signature spec/ --lookup       # local hash; is this data already published?
registry-client validate  my-ns my-module spec/   # server-side validation, no network
registry-client check     my-ns my-module spec/ --offline   # + the enricher's cross-checks
```

**`signature`** computes the spec's content identity *locally* — no upload, no recompile — using the
same algorithm the registry gates `409 duplicate_content` on. Needs the compiler tier
(`pip install just-dna-registry[compiler]`).

> **The exit code with `--lookup` is the inverse of `find-by-hash`'s.** That command asks "is this
> artifact published?" and fails when it is not. This one is a *pre-publish dedup gate*, so a match
> is the failure: exit 1 means the registry already has this data under some name.

> **A hit under your own module is not a refusal.** `signature --lookup` and
> `is_published(spec_dir)` are name-independent by design — they answer "does this data exist here",
> which is the right question for classifying a corpus. Publishing a *new version of the same module*
> with unchanged data is legal (a review pass: one `authorship` entry, no data touched), so pass
> `is_published(spec_dir, namespace=…, name=…)` when what you want is a verdict; then an empty list
> means free to publish. `validate`/`check` report both lists — see `published_elsewhere` below.

**`validate`** runs the real compiler server-side and returns findings, stats, the content signature,
and any versions already built from identical data. It writes nothing and the module need not exist —
`name` is the name you intend to publish under. It defaults to `--strict`, matching what publish
compiles with; a dry run whose default disagrees with the publish it predicts is a trap.

Its `would_publish_module_level` (0.13) is the branchable field for callers that cannot pay for the
network tier: the publish gates that do not scale with the variant count — validity, the name↔path
match, the dedup claim — composed server-side from the same expression `check` builds `would_publish`
on, so the two cannot drift. **It is not `would_publish`.** `true` means nothing module-level blocks
a publish; a reference mismatch or a withdrawn rsID can still refuse one, and only `check` looks. Its
value is that it has no ceiling and costs no egress, so it answers for panels far too large to check
online, which is the case that motivated it.

**Both dry runs say which format they graded against** (0.22). `format_version` is on every report,
valid or not; `format_advisory` appears when your `just-dna-format` is *newer* than the instance's
within the same minor, and the CLI prints it as a yellow `!` line above the verdict. It exists
because a format patch may add a spec column — `StudyRow.curator` arrived in 0.6.5 — and an instance
that predates it rejects that column with pydantic's message for a **typo**, so an author goes
hunting for a misspelling that is not there (S18). The version handshake does not catch this and is
not wrong to: it certifies that compiled artifacts interoperate, which within a minor they do, while
the authored row schema tightens at patch grain. The same note rides on a `422 invalid_spec` from
`publish` and `import_module`. **Do not strip the column to get past it** — that changes your
authored bytes and moves the module's `content_signature`, forking its identity per instance.

Its dedup half reads **`published_elsewhere`** (0.16) — the versions built from identical data under
a *different* `(namespace, name)`, which is what publish refuses. `published_as` still lists every
match including your own earlier versions, and the CLI prints the two differently: `✗` for a
refusal, `·` for "identical data already in this module". Before 0.16 a republish of your own
unchanged data was predicted as a refusal it then was not (S10). On a test instance, where publish counts
only your own account's versions, so does `published_elsewhere` since 0.38.4 (S42); another account's copy
prints as `·`, "allowed on this instance and refused on production".

**`check`** adds what only the network tier can see: an authored reference allele against the actual
genome, `clin_sig` against ClinVar, rsIDs dbSNP has merged away, GA4GH allele-identity coverage, and
optionally gnomAD frequencies (`--frequencies`), citations (`--literature`), ACMG SF membership
(`--acmg`), the PGx nomenclature cross-check (`--pgx`), and since 0.40 STRchive's repeat bands (`--repeat-bands`),
regulators' drug labels (`--drug-labels`), AlphaGenome's scores (`--variant-impact`) and LitVar's coverage (`--litvar`). It exits 0 only when the server says it
`would_publish`.

Three of its answers are about what could *not* be established. Each optional pass carries
**`unreachable`** (0.17) — the sources it asked and got no answer from — because an empty finding list
means two opposite things and only one of them is reassuring: gnomAD holding none of your alleles, and
gnomAD returning a 503. Read it before trusting any pass that reported nothing — the CLI prints
a `· <pass>: no answer from …` line above the findings for exactly that reason, since `--frequencies`,
`--literature` and `--acmg` otherwise print nothing at all when they succeed *or* fail. An outage does
not change `would_publish`: it is a degradation of the report, not a finding about your module. Until
0.17 these came back as `HTTP 500`, so a retry was the only available reading of them.

**`--literature` gained one finding of its own in 0.20**, and it is the only line that pass prints:
`titles_as_quotes` names the PMIDs whose authored `provenance_quote` is the cited article's own title.
A title is in its own fulltext, so the grounding check cannot fail on it — the pass comes back
`quotes_authored == quotes_found`, `quotes_unchecked: 0`, and nothing has been evidenced. Yellow, and
`would_publish` does not move: it is a defect in the module's evidence, which is the author's to fix. When you replace the
quote, delete that article's row from the spec's `literature.csv` too, or the new quote keeps the old one's result.

The other two print as their own line since
0.13. `unreachable_rsids` names rsIDs live Ensembl never answered about — they appear in `unresolved`
too, but an unanswered request is a re-run rather than an authoring fix, so do not go writing
coordinates for a variant on the strength of an unresolved list alone. On an offline check it names rsIDs the
server's snapshots could not place instead: a re-run answers the same until its operator repairs the lane. And `--identifiers` now also
compares each row's `gene` against the chromosome its own variant sits on: such a row satisfies every
other check, because both halves are true and only the relationship is false. Either half may be the
wrong one (a made-up rsID that resolves anyway, or a real rsID beside the wrong gene); looking the rsID
up tells them apart. When that comparison could not run, the report says so instead of coming back empty.

The server's variant ceiling bounds outbound pacing, so it applies to **online** runs only: `--offline`
has no ceiling and answers everything the deployment's snapshots can. Above it an online run is
refused, and the refusal prints the module-level verdict the server computed before stopping rather
than a bare `HTTP 422`.

`--pgx` needs `--use` to run whole. PharmVar and ClinPGx are CC BY-SA *plus* a no-sale clause, so without
a declaration each is skipped rather than queried: the registry will not assert a purpose on your
behalf. CPIC's curation and ClinGen are CC0 and run without one (CPIC since 0.45):

```bash
registry-client check my-ns my-module spec/ --pgx --use non-commercial
```

`--use commercial` against PharmVar or ClinPGx is a contradiction: the whole check comes back refused,
having fetched nothing. Leave `--use` out to have CPIC alone. PharmVar is consulted only when the *server* holds a key (it is personal to an account under
their terms §2); otherwise CPIC carries the check and the report says so.

This is the expensive one, and the cost lands on the whole deployment rather than on you: gnomAD is
unauthenticated and rate-limits by IP, with no key available to raise the ceiling, so an overspend
throttles the server for everyone. Pacing is roughly six seconds per twenty variants, so
`--frequencies` on a large module takes minutes. It is the tightest rate
bucket in the service and is additionally capped process-wide. Start with `--offline`, which clamps
to the server's local snapshots and guarantees zero egress, and add passes as you need them.

If the server has no reference snapshot provisioned you get a clear message naming
`registry warm-caches --apply` rather than an opaque 503.

### Admin: 0.11 operator commands

```bash
registry warm-caches --dry-run          # what the running server can read (health check)
registry warm-caches --apply            # provision the snapshots from HuggingFace (slow, large)
registry drop-caches                    # every lane on this box, largest first, with its size
registry drop-caches --lane NAME --apply  # give one lane's disk back (dry run without --apply)
registry rederive-signatures --dry-run  # the one-time 0.11 content-hash migration; read the report
registry revalidate --recompile-check   # which modules would a strict publish refuse?
registry upgrade --apply --limit 20     # batch the catalog migration
```

A site admin reads the enricher-facing runs over HTTP (paths scrubbed):

```python
client.runs(command="upgrade")              # newest first: id, outcome, has_sweep, ...
client.run(run_id)["sweep"]["items"]        # per module: status, code, detail, warnings_summary
client.run_log(run_id, tail=200)            # the run.log as text
```

And moves a box started with `registry supervise` (and `REGISTRY_DEPLOY` set) to another release (0.34):

```python
client.deploy_status()                      # running, current, previous, pending, last, history, busy
client.deploy("0.34.1")                     # 202: the supervisor moves, checks /health, rolls back if not ok
client.deploy("previous")                   # rewind to what ran before the last move
```

```bash
registry-client deploy --url https://registry.just-dna.life           # what the box runs
registry-client deploy 0.34.1 --wait --url https://registry.just-dna.life
```

See [UPGRADE.md](UPGRADE.md) for the order these must run in and why.
