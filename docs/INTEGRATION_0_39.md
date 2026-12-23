# Integrating registry 0.39 — what changed against 0.38, and what 0.39 exposes

> This is the baseline note (D7), as of 0.39. Where it calls something missing, read [0.40](INTEGRATION_0_40.md),
> [0.41](INTEGRATION_0_41.md) and [0.42](INTEGRATION_0_42.md) for what has shipped since.

For the registry's consumers: **just-dna-lite** (the webui and its Store), **just-dna-pipelines** (inside
just-dna-lite) and **just-module-creator**, and anyone else who calls the REST API or `RegistryClient`. The full
list of changes is in [CHANGELOG.md](CHANGELOG.md) under 0.39.0. This note covers only what a consumer has to act on
or may now use. The operator's procedure is in [UPGRADE.md](UPGRADE.md), section 0.39.

**What 0.39 is.** The registry minor that adopts format 0.12 (`just-dna-format`, `just-dna-compiler` and
`just-dna-enricher`, `>=0.12.1,<0.13`). It was published on PyPI on 2026-12-21. Both deployments serve it since
2026-12-21: `module-polygon.just-dna.life` from 13:44 UTC and `module-registry.just-dna.life` from about 14:05 UTC.
Check either with `curl -s https://module-registry.just-dna.life/api/v1/version`.

## 1. The one break: the contract handshake

A registry serves one format minor and refuses a client on another. Against a 0.39 server, a client that speaks
format 0.11 (a `just-dna-registry` client before 0.39, or a tool that pins `just-dna-format<0.12`) gets
`HTTP 409: just-dna-format contract mismatch` on every guarded call: check, validate, publish, import, download.
`/health` and `/api/v1/version` still answer, so a tool can tell what the server speaks.

This is not specific to 0.12: it happens at every format minor. There is no grace period and no flag that lifts it.
Nothing else in the API broke: no route was removed, no field was renamed or retyped, and no status code changed
meaning.

**What to do:** move to `just-dna-registry>=0.39,<0.40` and `just-dna-format>=0.12.1,<0.13` together, in one
release. just-module-creator did so in v0.48.46 (2026-12-21).

Why 0.12.1 and not 0.12.0: 0.12.0 can drop a licence row that a hand placement still cites (upstream RM597), and it
mishandles keys spelled with `RS` (RM577, RM578). A module compiled under 0.12.0 keeps either defect for good.

## 2. Reading 0.12 output

A manifest or report this registry writes can now carry format 0.12's new closed members. The main ones are thirteen
new warning codes, among them `rsid_retracted_but_placed`, `variant_without_study` and `population_without_ancestry`.
Upstream's [INTEGRATION_0_12.md](https://github.com/dna-seq/just-dna-compiler/blob/main/docs/INTEGRATION_0_12.md), § 1 "Old-reader breaks", lists
every one. A 0.11 reader refuses them, which is the reason for the handshake above. Read them through the format
package you pin, never through a copy of the list.

The catalog sweep of 2026-12-21 republished every module as one new PATCH compiled under 0.12.1 (production 33 of
33, the polygon 63 of 63, none held), so the latest version of a module may carry these codes even though its
author changed nothing. `just-dna-seq/pathogenic`, held since 0.37 on a retired rsID, published in it.

## 3. Client surface

**Unchanged, plus one new method.** No existing `RegistryClient` method changed its signature.

- `RegistryClient.lane_range(lane, table, chrom, start, end, *, limit=None)` maps to
  `POST /lanes/ensembl/homo_sapiens/range`. It returns the Ensembl lane's variants in one GRCh38 window, 1-based and
  inclusive: one row per nucleotide ALT, in upstream's order, at most `limit` rows, with `truncated` when more
  follow. Only the Ensembl lane offers a range. Every other lane answers `range_not_offered` and stays keyed. This
  was asked for as S37 by just-module-creator.

## 4. New response fields (additive; a reader that ignores them keeps working)

| Where | Field | What it says |
| --- | --- | --- |
| `/check`, `registry-client check`, the console | `rsid_warnings[]` | rsIDs dbSNP answered with a warning that does not refuse: served without a placement, retracted but still placed, or a live answer the history lane disagrees with. A withdrawn rsID that Ensembl still places now warns here instead of refusing (`stale_rsids[].fatal` says which). |
| `/hint/variant`, `/hint/variants` | `source`, `rsid_live_asked` | `source` is the resolution link that placed the variant (`dbsnp`, `cache`, `clinvar`). `rsid_live_asked: false` means the live dbSNP batch failed and the history lane answered, so treat it as an outage-time answer, not a live one. |
| `/hint/trait` | `consider` | An obsolete term's OBO `consider` CURIEs. They are candidates to review, never a successor. |
| `/hint/old-assembly` | `service_error`, `starting_here` | The GRCh37 service's own error, and the records at that position with other alleles. Those are shown for comparison and are never candidates. |
| `/caches`, `registry-client caches` | lane state `unreadable`, `unreadable_reason` | A lane the server cannot read. It no longer stops the server booting. The reason is the operating system's words, never a path. A reader that switches on lane state needs this fourth value beside `present`, `partial` and `absent`. |
| `POST /drafts` report | `withheld`, `withheld_brackets`, `offline` | What the drafter held back, as reason → count. `null` means the drafter keeps no such account (ClinPGx, CPIC). In ClinVar's account, a reason counted `null` could not be measured and is never a zero, and `{}` means the citation table was not consulted. `offline` is always `true` here. |

## 5. Behaviour a consumer may notice

- **A bound polygenic score needs its `catalog_score_terms.csv` uploaded by the author.** A `pgs.csv` row naming a
  `model` without that table is `invalid_spec` at publish, `/check` and `/derived`. No route here fetches the PGS
  Catalog's terms for you. [CLIENT.md](CLIENT.md) says how to produce the table.
- **Format 0.12's three new tables are carried** through publish, `revalidate` and the sweep: `model_terms.csv`,
  `score_references.csv` and `catalog_score_terms.csv`.
- **`POST .../derived?passes=frequencies` charges model terms** against the caller's gnomAD allowance before it asks
  anything: one lookup for a placed term, up to three for an unplaced one. A large score can be refused for budget,
  with nothing spent.
- **ClinVar drafts come from the 2026-12-08 release**, with citation roles (upstream RM495), on both boxes.

## 6. Nothing else moved

No route was removed, no request parameter changed, and rate-limit buckets and `429` details are unchanged. The
seqrepo routes behave as before (they now name contigs through the format's public `REFSEQ_GRCh38`, which is
identical to the old table).

---

# Baseline: what registry 0.39.0 exposes

Sections 1 to 6 are the delta against 0.38. Sections 7 to 10 describe 0.39.0 as it stands, so a consumer can see the
whole surface in one place: every client method, every command, the caching proxy's routes in both flavours, and
which parts of `just-dna-enricher` the registry wraps. The person asked for this baseline for the registry's first
integration note (pm's D7, amending D4). Confirmed gaps carry their id from the pm's
[verified gap list](integration-ledger/verified.md) (V1 to V54); this note names them and does not repeat them.

## 7. Client methods (`RegistryClient`)

Generated from the code on 2026-12-21 (registry 0.39.0, `main` at `825c6a7`); counts: 83 public methods = 83 rows below.

The methods were enumerated with `inspect.getmembers(RegistryClient)`, public functions only (the one other public
member, `recover_poll_seconds`, is a constant). 79 wrap a route and 4 have no route of their own (`assert_compatible`,
`close`, `content_signature`, `is_published`). The route column is the SDK parity table
(`tests/test_client_sdk.py`, `_WRAPPED_ROUTES`, 77 routes) inverted per method: public methods reach 76 of its 77
routes, and the 77th (`GET .../versions/{version}/files/{file_path}`) is reached only inside `download`. Paths are
under `/api/v1` except `/health`.

| Method | Route | Purpose |
| --- | --- | --- |
| `add_member` | `POST /namespaces/{namespace}/members` | Add a member to a namespace, or change their role (`owner`, `admin`, `member`). |
| `add_org_member` | `POST /orgs/{org}/members` | Add an org member, or change their role. |
| `admin_rename_account` | `POST /admin/accounts/{account}/rename` | Site admins: rename any account's handle (an org's too). Reports only unless `apply=True`. |
| `amend_changelog` | `PATCH /modules/{namespace}/{name}/versions/{version}` | Amend a published version's changelog; the artifact stays immutable. |
| `amend_logo` | `POST /modules/{namespace}/{name}/versions/{version}/logo` | Replace a version's logo (outside the digest, so no new version). |
| `amend_readme` | `POST /modules/{namespace}/{name}/versions/{version}/readme` | Replace a version's readme, the prose on its card. |
| `assert_compatible` | none of its own (`GET /version` through `server_version`) | Fail fast when the server speaks another format minor. Runs once per client. |
| `cache_status` | `GET /caches` | Which snapshot lanes the server holds, and for an absent one the route and the reason. |
| `catalog_stats` | `GET /stats` | Catalog totals over what the listing shows for a namespace or group. Pages `GET /modules` instead against a server older than 0.28. |
| `check` | `POST /modules/{namespace}/{name}/check` | Publish dry run: validation plus the network-tier checks its flags ask for. |
| `claim_namespace` | `POST /namespaces` | Claim a free namespace for the caller's account. |
| `close` | none | Close the client's HTTP connection pool. |
| `content_signature` | none (local) | A local spec's canonical content signature, with no HTTP and no compile. |
| `create_org` | `POST /orgs` | Create an org account; the caller becomes its owner. |
| `create_org_namespace` | `POST /orgs/{org}/namespaces` | Claim a namespace owned by an org. |
| `delete_module` | `DELETE /modules/{namespace}/{name}` | Test instances only: hard-delete every version of a module, its artifacts and its claims. |
| `delete_review` | `DELETE /modules/{namespace}/{name}/versions/{version}/reviews` | Remove the caller's own review of a version. |
| `delete_version` | `DELETE /modules/{namespace}/{name}/versions/{version}` | Test instances only: hard-delete one version, its artifacts and its content claim. |
| `deploy` | `POST /admin/deploy` | Site admins: ask the box's supervisor to move the server to another release. |
| `deploy_status` | `GET /admin/deploy` | Site admins: what the box runs and what it ran before. |
| `derived` | `POST /modules/{namespace}/{name}/derived` | Enrich a spec on the server and get its `derived/` tables back as a `.tar.gz`; `passes=` adds upstream's other passes (section 9). |
| `download` | `GET /modules/{namespace}/{name}/versions/{version}/download`, then `.../files/{file_path}` per file | Download a version's files into a directory and verify them against the manifest. |
| `draft` | `POST /drafts` | Draft spec rows from a source whose snapshot the server holds; returns a `.tar.gz`. |
| `gene_claims` | `GET /genes/{symbol}/claims` | What every visible module's latest version says about the variants it names under one gene symbol. |
| `get_module` | `GET /modules/{namespace}/{name}` | One module's catalog record. |
| `get_tarball` | `GET /modules/{namespace}/{name}/versions/{version}/download` | A version as one streamable `tar.gz`; `version` may be `latest`. |
| `groups` | `GET /modules/groups` | The listing groups (tabs) the catalog defines. |
| `health` | `GET /health` | Liveness: status, version, storage. |
| `highlight_review` | `PUT` and `DELETE /modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight` | Owner: highlight or un-highlight a reviewer's review. |
| `hint_citation` | `GET /hint/citation` | Whether a PMID, DOI or PMCID exists, the paper it names, and its other identifier. |
| `hint_gene` | `GET /hint/gene` | Whether a gene symbol is approved or retired (HGNC). |
| `hint_old_assembly` | `GET /hint/old-assembly` | rs-number candidates at an hg19 coordinate. Recovery, not liftover. |
| `hint_trait` | `GET /hint/trait` | Whether a trait CURIE is current, obsolete or unknown (OLS4). |
| `hint_variant` | `GET /hint/variant` | What the server knows about one variant: coordinates, alleles, clinical calls. |
| `hint_variants` | `POST /hint/variants` | Many variants in one call: snapshot first, live only for what missed. |
| `import_module` | `POST /modules/{namespace}/{name}/versions/import` | Publish from a zip or tar.gz archive. |
| `is_published` | none of its own (local `content_signature`, then `GET /modules/lookup?signature=`) | Where a local spec's data is already published, under any name. |
| `issue_jwt_token` | `POST /auth/tokens` | Exchange a static API key for a short-lived JWT. |
| `lane_range` | `POST /lanes/{lane}/{table}/range` | The Ensembl lane's variants in one GRCh38 window (0.39). |
| `lane_rows` | `POST /lanes/{lane}/{table}` | The rows of one lane table matching identifier keys. |
| `lane_tables` | `GET /lanes/{lane}` | A lane's tables, the key columns each answers by, and where it is read from. |
| `list_modules` | `GET /modules` | A page of catalog cards, with search and facet filters. |
| `logs` | `GET /modules/{namespace}/{name}/versions/{version}/logs` | A version's provenance and run logs (`manifest.logs`), with fetch URLs. |
| `lookup_by_digest` | `GET /modules/lookup?digest=` | Published versions whose `artifact.digest` is this digest. |
| `lookup_by_digests` | `POST /modules/lookup` | Batch digest lookup. |
| `lookup_by_signature` | `GET /modules/lookup?signature=` | Published versions built from identical authored data, under any name. |
| `lookup_by_signatures` | `POST /modules/lookup` | Batch signature lookup. |
| `manifest` | `GET /modules/{namespace}/{name}/versions/{version}/manifest` | A version's manifest, as a `ModuleManifest`. |
| `members` | `GET /namespaces/{namespace}/members` | A namespace's members and roles. |
| `merge_accounts` | `POST /admin/accounts/{account}/merge` | Site admins: fold one account into another. Reports only unless `apply=True`. |
| `namespace_available` | `GET /namespaces/{namespace}` | Whether a namespace is free to claim. |
| `org_members` | `GET /orgs/{org}/members` | An org's members and roles. |
| `pubkey` | `GET /pubkey` | The server's Ed25519 public key for pinning, or `None` if it does not sign. |
| `publish` | `POST /modules/{namespace}/{name}/versions` | Upload a spec and publish it as a new version (the server compiles it). |
| `register` | `POST /auth/register` | Register an install id as an account and get a token. |
| `remove_member` | `DELETE /namespaces/{namespace}/members/{member}` | Revoke a member's namespace access. |
| `remove_org_member` | `DELETE /orgs/{org}/members/{member}` | Remove an org member. |
| `rename_account` | `POST /auth/rename` | Rename the caller's own handle; the old one stays reserved to the account. |
| `rename_namespace` | `POST /namespaces/{namespace}/rename` | Rename a namespace (its owner or a site admin). Dry run by default. |
| `resolve_version` | `GET /modules/{namespace}/{name}` (through `get_module`) | Map `latest` to the module's current non-yanked version. |
| `review` | `PUT /modules/{namespace}/{name}/versions/{version}/reviews` | Post or update the caller's review of a version. |
| `reviews` | `GET /modules/{namespace}/{name}/reviews` or `.../versions/{version}/reviews` | Reviews of a module or one version, highlighted first. |
| `rotate_key` | `POST /auth/rotate` | Trade this client's API key for a new one. |
| `run` | `GET /admin/runs/{run_id}` | Site admins: one maintenance run's record and its structured sweep. |
| `run_log` | `GET /admin/runs/{run_id}/log` | Site admins: a run's log as text, paths replaced by labels. |
| `runs` | `GET /admin/runs` | Site admins: the enricher-facing maintenance runs on the server. |
| `seqrepo_metadata` | `GET /seqrepo/1/metadata/{identifier}` | One GRCh38 primary sequence's length and aliases. |
| `seqrepo_ping` | `GET /seqrepo/1/ping` | Whether the server answers reference-sequence reads. |
| `seqrepo_sequence` | `GET /seqrepo/1/sequence/{identifier}` | Uppercase reference bases over an interbase interval. |
| `server_version` | `GET /version` | The server's advertised versions, or `None` before 0.7.1. |
| `set_org_role` | `PUT /orgs/{org}/members/{member}/role` | Change an org member's role (owner only). |
| `set_short_description` | `PATCH /modules/{namespace}/{name}/short-description` | Set or clear the subtitle a listing shows for a module. |
| `star` | `PUT /modules/{namespace}/{name}/star` | Star a module (idempotent). |
| `unstar` | `DELETE /modules/{namespace}/{name}/star` | Remove the caller's star (idempotent). |
| `unyank` | `POST /modules/{namespace}/{name}/versions/{version}/yank` (`yanked: false`) | Reverse a yank. |
| `update_org_settings` | `PATCH /orgs/{org}/settings` | Edit an org's profile (owner only). |
| `update_profile` | `PATCH /auth/whoami` | Edit the caller's own profile. |
| `upgrade_status` | `GET /upgrade/status` | Which current versions `registry upgrade` has not brought up to date, and why. |
| `validate` | `POST /modules/{namespace}/{name}/validate` | Validate a spec server-side without publishing it. |
| `variant_claims` | `GET /variants` | What every visible module's latest version says about one variant, by rsID, VRS id or `chrom:start:ref:alt`. |
| `versions` | `GET /modules/{namespace}/{name}/versions` | A page of a module's versions. |
| `whoami` | `GET /auth/whoami` | The caller's identity and profile. |
| `yank` | `POST /modules/{namespace}/{name}/versions/{version}/yank` | Yank a version: out of default listings and `latest`, still fetchable. |

## 8. CLI commands

Enumerated on 2026-12-21 through `typer.main.get_command(app)`, recursing into every command that has `.commands`
(the root is a `TyperGroup`, which in the installed click is not a subclass of `click.Group`, so an `isinstance`
walk would stop at the root). Counts: **`registry-client` 36 commands** (31 top-level, 5 under `hint`) and
**`registry` 43 commands** (no subgroups). `registry-client` works on the base install; `registry` needs the
`server` extra. `registry --mode test ...` sets the mode for any ops command.

### `registry-client` (`src/just_dna_registry/client_cli.py`)

| Command | What it does |
| --- | --- |
| `amend-changelog` | Amend a published version's changelog (metadata only; the artifact stays immutable). |
| `amend-logo` | Replace a published version's logo (outside the digest, so no new version). |
| `amend-readme` | Replace a published version's readme, the prose on its card. |
| `caches` | Which snapshot lanes the registry holds, and for an absent one the route and the reason. |
| `check` | Full publish dry run: validation plus the network-tier checks. Exits 1 unless it would publish. |
| `claim-namespace` | Claim an available namespace for your account. |
| `deploy` | Site admins: move a supervised box to another release, or show what it runs. |
| `derived` | Get a spec's derived tables from a registry that holds the snapshot caches. |
| `download` | Download a version's artifact and logs (verify, then install), or a single tar.gz; `latest` is accepted. |
| `draft` | Draft spec rows from a source the registry holds a snapshot for. |
| `find-by-hash` | Whether an artifact digest is already published. |
| `gene` | What every visible module's latest version says about the variants it names under a gene symbol (authored genes only). |
| `hint citation` | Does this citation exist, and what is its other identifier? |
| `hint gene` | Is this gene symbol approved or retired? (HGNC, online, needs a token.) |
| `hint old-assembly` | An hg19 coordinate to an rs-number. Recovery, not liftover. |
| `hint trait` | Is this trait CURIE current, obsolete or unknown? (OLS4, online, needs a token.) |
| `hint variant` | What a registry knows about one variant, from its snapshots. |
| `import-module` | Publish a module from a zip or tar.gz archive. |
| `lane-rows` | The rows of one lane table matching identifier keys, as JSON lines. Keyed and bounded. |
| `lanes` | What one lane holds on the registry: its tables, the keys each answers by, and whether it is read locally or from the lane's published repo. |
| `list` | List and search catalog modules. |
| `merge-accounts` | Site admins: fold one account into another. Reports only unless `--apply`. |
| `namespace-available` | Whether a namespace is free to claim. |
| `publish` | Publish a spec as a new module version (the server compiles it). |
| `register` | Self-register an account from an install id (proof of work) and print an API key. |
| `rename-account` | Rename your handle (or, as a site admin, any account's). Reports only unless `--apply`. |
| `rename-namespace` | Rename a namespace (its owner or a site admin); the old name stays an alias. Reports only unless `--apply`. |
| `rotate-key` | Trade an API key for a new one; the old key stops working at once. |
| `set-short-description` | Set the registry-held subtitle a listing shows for a module. |
| `signature` | Print a spec's content signature, computed locally. |
| `ui` | Open the registry console in a browser, against the registry at `--url`. |
| `update-module-version` | Publish a higher version of an existing module (checks it supersedes the current latest). |
| `upgrade-status` | Which current versions `registry upgrade` has not brought up to date, and why. |
| `validate` | Validate a spec server-side without publishing. Exits 1 when it would be rejected. |
| `variant` | What every visible module's latest version says about one variant, with the modules that disagree about one allele. |
| `version` | This client's and the server's versions, and whether they are contract-compatible. |

### `registry` ops (`src/just_dna_registry/cli.py`)

Every command but `serve`, `supervise` and `prune-runs` (`maintenance.NOT_A_RUN`) is a maintenance run: logged,
with the catalog snapshotted first and every stored file it adds, overwrites or removes journaled, so `revert-run` can
put the catalog and those files back. A snapshot lane is not among them: `revert-run` does not bring back a lane
`drop-caches` removed; `warm-caches` provisions it again.

| Command | What it does |
| --- | --- |
| `add-member` | Add an account to a namespace, or change its role. |
| `add-org-member` | Add an org member, or change their role. |
| `backup` | Snapshot the catalog DB now. |
| `blacklist` | Hide a namespace from default listings and search (still reachable by direct request). |
| `create-org` | Create an org account. |
| `drop-caches` | Give a snapshot lane's disk back, one lane at a time: the inverse of `warm-caches`. |
| `export-keys` | Export accounts, API keys, namespaces and memberships. The output holds live tokens. |
| `feature` | Mark a namespace featured (first in listings). |
| `import-keys` | Restore what `export-keys` wrote (idempotent; keeps account ids). |
| `init-db` | Create the catalog tables if they do not exist. |
| `issue-key` | Create an account if needed, grant it namespaces, and print a fresh API key. |
| `list-backups` | Catalog snapshots, newest first. |
| `list-members` | A namespace's members and roles. |
| `list-org-members` | An org's members and roles. |
| `list-runs` | Maintenance runs: what each changed, whether it was reverted or pruned, and what it holds on disk. |
| `merge-accounts` | Fold one account into another. Reports only unless `--apply`. |
| `project-claims` | Fill the variant-level catalog for modules published before it, or after a projector change. |
| `prune-runs` | Free the disk old runs hold, keeping their logs. |
| `purge-test-data` | Remove test accounts, namespaces and modules. Dry run by default. |
| `rederive-signatures` | Recompute every version's content signature under the compiler's canonical algorithm. |
| `remove-member` | Revoke an account's membership in a namespace; refuses to remove the last owner. |
| `remove-module` | Hard-delete a module, every version and its artifacts. Not a yank. |
| `remove-namespace` | Hard-delete every module under a namespace and free the namespace. |
| `remove-org-member` | Remove an org member; refuses to remove the last owner. |
| `remove-version` | Hard-delete one version and its artifacts, freeing the number. |
| `rename-account` | Rename an account; the old handle stays reserved and `owner` is amended in stored manifests. |
| `rename-namespace` | Rename a namespace: files copied, manifests amended, the old name kept as an alias. |
| `replay-upgrade` | Recover a lost `upgrade --apply` report by replaying the sweep on a scratch copy. |
| `reset-db` | Wipe the catalog projection; accounts and keys are kept unless `--wipe-keys`. Asks you to type RESET. |
| `restore-backup` | Replace the live catalog DB with a snapshot (snapshots the current one first). |
| `revalidate` | Re-run the current contract's `validate_spec` over every published version's stored spec. |
| `revert-run` | Undo a maintenance run: its stored files, then its catalog snapshot. |
| `revoke-account` | Invalidate every API key of an account. |
| `revoke-key` | Invalidate one API key. |
| `serve` | Run the API server (port 8000 in `prod`, 8100 in `test`). |
| `set-funding` | Set or clear an account's or org's funding link. |
| `show-keys` | Print one account's live API keys in full. |
| `site-admin` | Show, grant or revoke registry-wide admin on an account. |
| `supervise` | Run the server as a child and move it to another release when `POST /admin/deploy` asks. |
| `unblacklist` | Un-hide a blacklisted namespace. |
| `unfeature` | Clear a namespace's featured flag. |
| `upgrade` | Migrate published versions to the current `just-dna-format` contract and re-publish each as a PATCH. |
| `warm-caches` | Provision the reference snapshots enrichment needs (and the reference FASTA). |

## 9. The caching proxy: routes, offline and online

The proxy lends the snapshots this box holds to callers who have none (an author's laptop, an agent, a
just-module-creator session, a just-dna-lite install). It is an authoring and publish-time surface: a compiled
module's parquets carry what a VCF join needs, so nothing at install time depends on it. The rules that hold on every
route below:

- **Keyed, never enumerating.** A request names identifiers (rsID, gene, chromosome and position, and so on) and gets
  the matching rows, bounded per request. No route lists a lane whole, whatever its licence terms. The one window read
  is the Ensembl range route, bounded by rows.
- **Offline means snapshot only.** An offline answer reads this box's snapshots and costs no upstream anything. A
  request path never downloads a snapshot: a missing one is a reported skip or a `503`, never a pull.
- **Online is metered per upstream.** A live leg is charged to the caller in the pace ledger, per upstream budget
  (`ncbi`, `ensembl`, `literature`, `ontology`, `gwas_catalog`, `clingen`, `gencc`, `alphagenome`, `gnomad`),
  before it runs (the variant batch is charged after the run, for what egressed); past the day's allowance the caller is slowed, then refused with `429 hint_pace_decayed`. Two legs
  stay closed unless the operator opens them: gnomAD (`REGISTRY_HINT_ALLOW_GNOMAD`) and AlphaGenome's Atlas
  (`REGISTRY_PROXY_ALPHAGENOME`). Both default to off. `GET /caches` reports whether each is open on a box
  (`proxy_live_legs`).
- **No filesystem path leaves the process.** A lane read here says `served_from: local`, or `remote:<repo>` when read
  from the lane's published Hugging Face repo.

### 9.1 Routes

The default is per route, so it is listed per route. "Token" means an account's bearer token; online hints refuse
an anonymous caller with `401 online_hint_needs_a_token`.

| Route | Caller, rate bucket | `offline` default | Offline flavour | Online flavour | Lanes |
| --- | --- | --- | --- | --- | --- |
| `GET /caches` | anonymous, `search` | no flag | Reads this box's lane directories and `release.json` files; downloads and builds nothing. Each lane's state (`present`, `partial`, `absent`, `unreadable`), release, route for an absent one, and readers; `proxy_live_legs`. A derived lane whose parent moved still reads `present` (V5); `ipd_imgt_hla` shows `route: pullable` with no reason (V36) and is tagged as read by the lookup only, though every `enrich()` opens it (V37). | none | all 20 of upstream's `CACHE_LANES` |
| `GET /lanes/{lane}`, `POST /lanes/{lane}/{table}` | anonymous, `hint` | no flag | A held lane is read from this box's copy. | A lane this box does not hold is read from its published repo at one pinned commit (`revision`), with no flag to prevent it. No token, no operator switch, and no pace-ledger charge: only the `hint` bucket. A lane neither held nor published is `404 lane_not_available`. | any of the 20; keys are `rsid`, `id`, `gene`, `genes`, `symbol`, `variant_id`, `variation_id`, `pmid`, `allele`, `study_locus_id`, and `chrom` with `start` (`services/lanes.py`, `KEY_COLUMNS`). By default at most 100 key values (`lane_max_keys`) and 1,000 rows (`lane_max_rows`) per request; a remote table over 2 GB (`lane_remote_max_scan_bytes`) needs a `chrom` key. Gaps: see below the table. |
| `POST /lanes/ensembl/homo_sapiens/range` | anonymous, `hint` | no flag | One GRCh38 window, 1-based and inclusive, read by upstream's `resolver.variants_in_region` from this box's copy. | none: never a remote read. Every other lane or table is `404 range_not_offered`. | ensembl |
| `POST /modules/{namespace}/{name}/derived` | the publish capability on the namespace, `enrich`; one enrichment-gate permit (`503 enrichment_busy` when full) | `true` | The enrich step and every pass below from snapshots. | The **enrich step follows the box's `REGISTRY_ENRICH_OFFLINE`** (default on), never the caller's flag, so `resolution.csv` is a snapshot answer on a box left at the default. **The passes follow the caller's `offline`.** A pass's live charge is estimated from the uploaded spec (an upper bound) and taken before anything runs; a closed gated leg is not charged. | enrich step: `ensembl`, `clinvar`, `pubmind`, `civic`, `clinvar_gkm`, `dbsnp_history` (`ENRICH_LANES`), plus the bound FASTA. Passes: see 9.2 |
| `POST /drafts` | any account, `draft` | no flag | Always: every drafter runs against this box's snapshot with no download and no live source, so no egress and no permit. A lane not held is `503 snapshot_unavailable`. | none, by design | `clinvar` (clinvar), `pubmind` (pubmind, clinvar), `civic` (civic, with the bound FASTA), `mitomap-miss` (mitomap_miss), `clinpgx` (clinpgx), `cpic` (cpic; not handed the FASTA, V3), `strchive` (strchive) |
| `GET /hint/variant` | anonymous offline, token online; `hint` | `true` | Coordinates, alleles, clinical calls and PubMind hits from this box's snapshots only. A lane it does not hold answers nothing here. | Live Ensembl for a miss, dbSNP (NCBI E-utilities) on every rsID, an unheld lane read from its published repo, and gnomAD frequencies with `frequencies=true`. Charged `ncbi` 1 per rsID and `gnomad` 1 with frequencies; the `ensembl` unit `reconcile_ensembl` computes is metered on the batch route only. The rsID status is flattened (V13). | ensembl, clinvar, pubmind, dbsnp_history (`HINT_LANES`) |
| `POST /hint/variants` | as above | `true` | Every key against the snapshots, by default at most 256 keys (`hint_max_batch`). | Only the keys the snapshots missed go live, by default at most 20 keys (`hint_max_batch_online`); charged after the run for what egressed, including the `ensembl` unit when an answer came from live Ensembl. Each online miss runs in its own answer run (V29). `frequencies=true` online is refused (`422 frequencies_not_batchable`). | as above |
| `GET /hint/citation` | token unless `offline=true`; `hint` | **`false`** | Reports that nothing was asked (no snapshot exists for this family). | NCBI E-utilities for a PMID or PMCID (`ncbi` 1), Crossref and Europe PMC for a DOI (`literature` 1). | none |
| `GET /hint/gene` | token; `hint` | online only | none | HGNC's exact endpoints (`ontology` 1). | none |
| `GET /hint/trait` | token; `hint` | online only | none | OLS4 (`ontology` 1). | none |
| `GET /hint/old-assembly` | token unless `offline=true`; `hint` | **`false`** | Asks nothing. | Ensembl's GRCh37 service; charged to `ncbi`, though the leg is Ensembl's (V21). | none |
| `GET /seqrepo/1/ping`, `.../metadata/{identifier}`, `.../sequence/{identifier}` | anonymous, `sequence` | no flag | Bases and metadata from the bound local GRCh38 FASTA, on seqrepo-rest-service's own paths. | none: short of a bound FASTA the route is `503 reference_unavailable`, never a read from the public seqrepo service. | not a lane (`warm-caches --reference`) |

Gaps on the lane routes: no key on `rs` (V6); `ipd_imgt_hla` cannot answer even once built (V14); a phantom `manifest`
table on ensembl (V38); `chrom` offered on cpic `genes`, which has no position column (V52); the coverage guard passes
a held lane with no keyable table (V35). On `/drafts`, ClinVar's `panel_provenance` (V11) and `unjudged_links` (V24)
are dropped.

`frequencies=true` on a variant hint is refused with `403 gnomad_not_enabled`, offline or not, unless
`REGISTRY_HINT_ALLOW_GNOMAD` is on. `/hint/*` is switched off as a whole with `REGISTRY_HINT_ENABLED=false` (`404 hint_disabled`). The online hint routes
take the shared client bundle without an enrichment-gate permit (V34). `/check` is not a proxy route, but it runs the
same enricher with the caller's `offline` (default `false`) and is listed in section 10.

### 9.2 `/derived?passes=`: the 11 passes

`passes=` is repeatable and takes upstream's command names; an unknown one is `422 unknown_pass`. Passes run in this
order, each on its own, after the enrich step, and `check.json` says what each did (`ran`, `skipped` with why,
`unavailable`, `failed`; a retired source is folded into `unavailable`, V15). A pass that takes a mode runs in the box's `REGISTRY_ENRICH_MODE` (default `best_effort`), and no pass downloads a snapshot inside the request.

| Pass | Table(s) | Offline | Online: upstream, charge, switch |
| --- | --- | --- | --- |
| `gwas` | `gwas_effects.csv` | skipped (live only) | GWAS Catalog REST; `gwas_catalog` × distinct rsIDs in `variants.csv`. Its client is paced per run, not per process (V33). |
| `opentargets enrich` | `locus_to_gene.csv`, `colocalisations.csv`, `consequences.csv`, and columns on `gwas_effects.csv` | the `opentargets` snapshot | same as offline: upstream has no live leg; no charge. The run's partial and unread counts are not reported (V16). |
| `assertions` | `clinical_assertions.csv` | the `clinvar` snapshot, with the bound FASTA | the same snapshot (no download); no charge. On a box with no bound FASTA, upstream reads reference bases from the public seqrepo service instead, uncharged. Says "no ClinVar snapshot" when one is present but unusable (V17); `not_asked` not reported (V22). |
| `frequencies` | `frequencies.csv` | skipped (gnomAD is live only) | gnomAD, only with `REGISTRY_HINT_ALLOW_GNOMAD` on (skipped with that reason otherwise); `gnomad` × (rsIDs + each model term: 1 if placed, up to 3 if not). Alleles gnomAD answered with an error are not named (V4). |
| `gene-metrics` | `gene_metrics.csv` | the `constraint` snapshot | plus gnomAD's API with the gnomAD switch on; `gnomad` × distinct genes in `variants.csv`, charged only then. |
| `dosage` | `gene_metrics.csv` | skipped (ClinGen's file is live only) | ClinGen dosage file; `clingen` 1. |
| `gene-validity` | `gene_validity.csv` | skipped | ClinGen and GenCC files, one run each, carrying their curated gene-disease assertions into the table; `clingen` 1, `gencc` 1. |
| `strchive-validity` | `gene_validity.csv` | the `strchive` catalogue | runs offline whatever the caller asks (STRchive has no live API); no charge. |
| `ld-pairs` | `ld_pairs.csv` | skipped | Ensembl LD REST; `ensembl` × distinct `proxy_rsid` in `studies.csv`. Paced per run (V33). |
| `literature` | `literature.csv` | runs, looks nothing up | NCBI E-utilities, Europe PMC and Crossref through the shared clients; `ncbi` and `literature` × distinct PMIDs in `studies.csv`. |
| `alphagenome expression` | `expression_effects.csv` | skipped (the Atlas is live only) | AlphaGenome's Atlas, only with `REGISTRY_PROXY_ALPHAGENOME` on, for one gene interval (`gene`, `chrom`, `start`, `end`) of at most 20,000 bp by default (`proxy_alphagenome_max_bp`); `alphagenome` 1. The MANE lane is not passed (V32). |

Upstream lists 18 `(table, command)` producers (`DERIVED_PRODUCERS` at enricher 0.12.1). The route serves 17: the three
the enrich step writes (`resolution.csv`, `clin_sig_concordance.csv`, `clin_sig_authority_calls.csv`) and the 14 the
passes write. The 18th, `catalog_score_terms.csv`, is exempt with its reason in `proxy_coverage.py`: a bound score
without the table is refused at the modeless gate before enrichment runs, so the author runs the enricher and uploads
the table.

## 10. The enricher wrap

`just-dna-enricher` is the only tier allowed to fetch. The registry imports it inside functions (the one module-level
import, in `services/pgs_limit.py`, is itself imported only inside a function), so a client install needs none of it
and the compile path never imports it. Read on 2026-12-21: the wrapped side from every
`just_dna_enricher` import in `src/` (109 distinct imports: the entry points below plus their exception types, settings
classes and constants), the unwrapped side by subtracting that from upstream's own rosters and its CLI (79 commands) at
enricher 0.12.1.

### 10.1 What the registry calls, and for which surface

| Upstream entry point | Registry caller | Surface |
| --- | --- | --- |
| `enrich.enrich` | `services/enrich.py`: `enrich_spec`, `_run_enrichment_passes` | publish and spec-archive import; `registry upgrade` (with `rederive` across a snapshot switch); `registry revalidate`'s strict-recompile probe; the enrich step of `/derived`; `/check`. Passed every `*_cache` in `ENRICH_LANES` as configured, `sequences=` (the bound FASTA), the shared resolver, gnomAD and GRCh37 clients online, and a bounded PGS Catalog client online. Not passed: `declared_use` (V18), `clients` (V31), `rsid_index` (V26), `answer_store` (V30). The HLA allele-name check runs inside it on its own lane; its result is not carried to `/check` (V9). |
| `enrich.collect_subjects` | `enrichment_subject_count` | `/check` online: refuses more than `enrich_max_variants` subjects (`422 too_many_variants`). |
| `lookup.lookup_variant`, `lookup_citation`, `lookup_gene`, `lookup_trait`, `lookup_old_assembly` | `services/hints.py` | `/hint/variant[s]`, `/hint/citation`, `/hint/gene`, `/hint/trait`, `/hint/old-assembly`. `lookup_variant` gets `HINT_LANES` as configured; not `rsid_index` (V26). |
| `lookup.LookupClients` and the clients behind its 9 `CLIENT_FIELDS` (`GnomadClient`, `EutilsClient`, `EuropePmcClient`, `CrossrefClient`, `PmcIdConverterClient`, `OntologyClient`, `EnsemblResolver`, `Grch37Client`, `remote.RemoteSnapshots`) | `shared_lookup_clients` | One bundle per process, every field filled, so online requests pace together. Used by online hints, `/check`, publish, and the `/derived` passes. Its resolver keeps no FASTA if built before the reference binds (V49). |
| `sequences.SequenceProxy`; `fasta.write_fasta_index`, `fasta.FastaReference` | `shared_sequences`; `services/reference.py` | The one local GRCh38 reader for every enrichment, the CIViC drafter and `/seqrepo/1/*`; `warm-caches --reference` indexes the FASTA and checks every contig binds. |
| `pgs.PgsCatalogClient` (subclassed in `services/pgs_limit.py`) | `pgs_catalog_client` | Online enrichment fetches a bound score's terms, paced on one process gate and refused over `pgs_max_rows`. |
| `gwas.enrich_gwas`, `opentargets.enrich_opentargets`, `assertions.enrich_clinical_assertions`, `gene_metrics.enrich_gene_metrics`, `gene_validity.enrich_gene_validity`, `strchive_validity.enrich_strchive_validity`, `ld_pairs.enrich_ld_pairs`, `expression.enrich_expression` | `services/passes.py` | `/derived?passes=` (section 9.2). |
| `frequencies.enrich_frequencies`, `literature.enrich_literature`, `clingen.enrich_dosage_sensitivity` | `services/passes.py` and `services/enrich.py` | `/derived?passes=`, and the `/check` legs `frequencies=`, `literature=` and (dosage) `pgx=`. |
| `identifiers.check_identifiers`, `identifiers.authored_identifiers` | `_identifiers_check` | `/check?identifiers=` (OLS4, HGNC, PGS accessions; online only). |
| `acmg.verify_acmg_sf` | `_acmg_check` | `/check?acmg=` against the `acmg` lane. |
| `pgx.enrich_pgx`, `clinpgx.enrich_clinpgx` | `_pgx_check` | `/check?pgx=`: PharmVar and CPIC, ClinPGx, plus ClinGen dosage above, each leg in its own `try`. |
| `clinvar_draft.draft_gene_panel`, `pubmind_draft.draft_gene_panel_from_pubmind`, `civic_draft.draft_panel_from_civic`, `mitomap_draft.draft_panel_from_mitomap_miss`, `clinpgx_draft.draft_pharm_variants`, `pgx_draft.draft_gene`, `strchive_draft.draft_repeat_loci` | `services/drafting.py` | `/drafts`, seven sources, offline only (CPIC without the FASTA, V3). |
| `resolver.variants_in_region` | `services/lanes.py` | `/lanes/ensembl/homo_sapiens/range`. |
| `key_compare.lane_compare` | `services/lanes.py` | How `/lanes` compares a key with a cell (`compares` in the answer). |
| `caches.CACHE_LANES`, `caches.provisioning_closure`, `licensing.check_declared_use` | `services/enrich.py`, `cli.py` | The lane registry behind `/caches`, `/lanes`, `warm-caches`, `drop-caches` and the coverage guard; what a pull would fetch; which lanes the declared use refuses. |
| `caches.prepare_caches` | `cli.py` | `registry warm-caches --apply`. |
| `caches.rebuild_lane`, `caches.RebuildRequest` | `rebuild_derived_lane` | `warm-caches` rebuilds a derived lane built by an older enricher (it does so before it pulls the parents, V5). |
| `producers.DERIVED_PRODUCERS` | `services/passes.py` | Which tables each pass produces, and the coverage guard. |
| `derivation_records.needs_rederive` | `declared_rederive` | `registry upgrade`: whether a held re-derivation is still reusable under the installed enricher. |
| `download.pulled_from_elsewhere`, `locations.pull_record_repo`, `locations.read_release`, `locations.SNAPSHOT_REPO_IDS` | `services/enrich.py`, `services/lanes.py` | A lane's provenance and release for `/caches`, `warm-caches` and the upgrade's snapshot check; the published repo a remote `/lanes` read opens. |
| `lane_io.LaneInspectionError`, `net.PacingGate`, `net.could_not_ask_reason`, `net.RETIRED`, `transaction.STAGING_SUFFIX` | various | An unreadable lane reported rather than fatal at boot; the PGS gate; skip reasons; upstream's staging directories left out of a publish. |

### 10.2 What it does not wrap, and why

Of upstream's 79 CLI commands at 0.12.1, every one placed in exactly one bucket: **28** run here through the same
upstream function (section 10.1: the eleven passes, `enrich`, `check-acmg`, `check-identifiers`, `pgx`,
`clinpgx check`, the five `hint` commands, `draft`, `draft-clinpgx`, `draft-panel`, `draft-repeats`,
`cache prepare`, `mitomap miss` through `rebuild_lane`, `fasta index`); **5** have a registry equivalent that does
not call them; **37** build, publish or maintain snapshots; **8** have no route and no recorded decision; **1** has a
recorded decision. 28 + 5 + 37 + 8 + 1 = 79.

| Upstream command(s) | Count | Status here | Reason |
| --- | --- | --- | --- |
| `alphagenome check`, `clinpgx check-labels`, `check-repeat-bands` | 3 | no route | No recorded decision; filed as V19 and placed in the next registry minor in `docs/ROADMAP.md`. Their lanes (`alphagenome_avi`, `drug_labels`, `strchive`) are served only as keyed lookups. |
| `litvar coverage`, `litvar gene` (NCBI LitVar2) | 2 | no route | No recorded decision, and no upstream roster names LitVar, so no guard asks; V50, same roadmap item. |
| `civic citations`, `clinvar-gkm currency`, `template` | 3 | no route | No recorded decision. |
| `draft-model-terms` (the `prs_supplement` member of `DRAFT_PROVIDERS`) | 1 | not a `/drafts` source | Recorded (D12 in `docs/ROADMAP.md`): `/drafts` lends out snapshots an author lacks, and this drafter reads the author's own file. No guard reads `DRAFT_PROVIDERS` (V40). |
| `enrich-and-compile`, `vrs mint`, `upload`, `cache status`, `clinvar-gkm lookup` | 5 | a registry equivalent | Publish runs `enrich()` (VRS minting through its `mint_vrs` flag), then just-dna-compiler's `compile_module()`, then stores the result itself; `/caches` reports lanes from `CACHE_LANES` with its own resolvers; `/lanes/clinvar_gkm/...` answers the keyed lookup. |
| the `build`, `build-labels`, `publish`, `publish-labels`, `reproduce` and `citations` commands of the acmg, alphagenome, civic, clinpgx, clinvar, clinvar-gkm, cpic, dbsnp-history, gnomad constraint, ipd-imgt-hla, mane, mitomap, opentargets, pharmvar, pubmind and strchive groups; `atlas generate`; `cache pull`, `cache rebuild`, `cache prune`, `cache verify` | 37 (32 + 1 + 4) | not called directly | Provisioning goes through `prepare_caches` (`warm-caches`, which pulls what is published and builds what is not) and `rebuild_lane` for derived lanes. Building and publishing a snapshot is the enricher maintainers' work, never a route. `cache verify` and `cache prune` stay the operator's to run with the enricher's own CLI. |

Upstream functions and parameters the registry does not reach, outside the CLI:

| Upstream | Status here | Reason |
| --- | --- | --- |
| `catalog_score_terms.csv` (filled by `enrich` for a bound score, `catalog_terms.prepare_catalog_terms`) | not produced by `/derived` | Recorded in `proxy_coverage.py`: the spec gate refuses the bound score before enrichment runs, so the author runs the enricher and uploads the table (section 5). |
| Upstream's keyed lane readers (`opentargets.lookup_variants`, `civic_draft.lookup_rsids`, `drug_labels.lookup_genes`, and others) | not called | `/lanes` reads the snapshot files itself (polars, with `hf://` and predicate pushdown for a remote read). Why it does not use upstream's readers is not recorded as a decision (V45). |
| `enrich(rsid_index=)`, `enrich(answer_store=)`, `enrich(clients=)`, `enrich(declared_use=)` | parameters not passed | Gaps, not decisions: V26, V30, V31, V18. The `ensembl_rsid_index` lane is not built here. |
| The HLA allele-name result `enrich()` computes | not carried | V9. |

Enricher rosters at 0.12.1, for checking this note against a later release: `CACHE_LANES` 20, `DERIVED_PRODUCERS` 18
pairs, `CLIENT_FIELDS` 9, `DRAFT_PROVIDERS` 8 (the registry serves 7), CLI 79 commands.
