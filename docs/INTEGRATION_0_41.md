# Integrating registry 0.41 — what changes against 0.40

For **just-dna-lite**, **just-module-creator** and anyone else who calls the REST API or `RegistryClient`. Section 5 is what
changed since the preview.

**The public store is `just-dna-seq/registry`** (https://huggingface.co/datasets/just-dna-seq/registry), since 2026-12-25:
production's files live there and its index is written after every change. `RegistryClient("hf://datasets/just-dna-seq/registry")`
reads it with no registry, and `store="just-dna-seq/registry"` beside the registry's address is the fallback. Where an example below
says `ORG/REPO`, that is the name.

**What 0.41 is.** Production's artifact store is a public HuggingFace dataset repo, and that repo is read as
a catalog when no registry answers: list the modules, find each one's latest version, download it and verify it. It is
read-only; nothing is published through it. The format contract stays 0.12 and no module is recompiled.

## 1. What you must change

Nothing. A client that never names the store works as it did, and an installed older one keeps working once production's
files are on HuggingFace: the server answers a file with a `302` to the hub, `RegistryClient` before 0.41 does not follow
one, so the server hands those clients the bytes itself (it reads `X-Registry-Client-Version`). **If you fetch
`.../files/{file}` with an HTTP client of your own, make it follow redirects**; `httpx` does not by default.

## 2. The store's index, `index.json`

One file at the root of the repo, regenerated from the registry's database after every change to the catalog. Its shape
is `just_dna_registry.catalog_index.CatalogIndex`, in the base install.

- **`index_schema`** is `1`. It moves when a reader of the old shape would misread the new one, never for an added
  field. Refuse a number you do not know.
- **`server.format`** is the `just-dna-format` version behind the artifacts. Hold it to the rule a live server is held
  to, `version.contract_compatible`.
- **`modules[]`** is the module card an anonymous reader sees, without its counters (downloads, stars, views, reviews),
  and with every version as `GET .../versions` lists it, without its download count, plus `published_at`,
  `compiler_version` and `commit`. `latest_version` is the newest one not yanked, or `null`.
- **`commit`** is a commit of the repo that holds that version's files as they are listed. To pin a version, read its files at
  `resolve/{commit}/` in place of `resolve/main/`: a later logo, readme or owner change does not reach you, and the
  artifact never changes at either. `null` where none was recorded; read those at `main`.
- **`listed: false`** is a module the registry answers by name and shows in no listing. Leave it out of yours.
- **`namespace_aliases`** maps each retired namespace name to the one it stands for. Follow it before looking a module up.
- **It can be behind the registry.** It is written after a publish's files, so a version published a moment ago may not be
  named yet, and what it names is there to download. The one exception is a deletion, which an operator does by hand and
  production has no route for: the files go first, and until the index follows, that version answers `404`.

A version's files are at `data/{namespace}/{name}/{version}/`, its `manifest.json` among them, and every version keeps
its folder, so an old one is a path and not a git checkout.

## 3. Reading it with `RegistryClient`

```python
RegistryClient("hf://datasets/ORG/REPO")                    # the store alone, no registry
RegistryClient("https://registry.just-dna.life", store="ORG/REPO")   # the store when the registry is away
```

The CLI takes the first as `--url` (or `$REGISTRY_URL`) and the second's store as `$REGISTRY_STORE`. It is in the base
install, over plain HTTPS, with no HuggingFace account. No repo name is built in; production's is named here once it has moved.

- **These answer**, with the names, return types and checks they have: `list_modules`, `get_module`, `resolve_version`,
  `versions`, `manifest`, `logs`, `download`, `get_tarball`, `server_version`, `assert_compatible`.
- **Everything else raises `StoreCannotAnswer`**, a `RegistryError` naming what was asked: every write, and the reads the
  store has no answer to (hints, claims, lookups, stats, groups).
- **So does a filter the index cannot apply**: `gene`, `pgs_id`, `include_blacklisted`, `sort` other than `name` and
  `recent`, `group="popular"` and `"test"`. It is never ignored, which would return a wider list.
- **A counter is `None`** (`downloads`, `stars`, `views`, `review_count`, `avg_rating`), on a card, a detail and a version:
  unknown, not zero. Code that adds or prints them has to allow for it. `logo_url` and `manifest_url` are full URLs.
- **A format mismatch is the same `VersionMismatchError`**, from `assert_compatible`, `get_module`, `manifest`, `logs`,
  `download` and `get_tarball`. `list_modules` and `versions` answer all the same, as a server's do.
- **Integrity**: each file is checked against the hash in its manifest, and the manifest's digest against the index, by
  `get_tarball` too. A mismatch is `IntegrityError`. Production does not sign, so the trust is in who can write the repo.
- **One reader sees one commit** for up to five minutes: files and index never disagree within it.
- **Use one client for a batch.** The index it read, the commit it keeps to and the minute it leaves a silent registry
  alone all belong to one `RegistryClient`. A new client per module reads the index again each time, and with `store=` and
  the registry down waits for the connection again each time.
- Three small differences from the API: `owner=` does not follow a renamed account's old handle; after a yank `readme` is
  the latest version's own; and a module in a namespace the operators hid is a `404`, where the API still answers it by
  name.

**With `store=`**, a read goes to the registry first. The store answers it when the connection fails or times out, or a
proxy says 502, 503 or 504; the client then logs one warning, counts it in `answered_by_store`, and leaves the registry
alone for a minute. An answer the registry did give stands, a 404 included. While reads come from the store nothing is
written: a publish raises instead of resting on a version check the store answered. The wait for a connection is 10
seconds. When the store cannot answer either, the registry's own failure is raised.

## 4. Operators

`registry fill-store --store ORG/REPO` copies a box's stored versions to a store and writes its index; `docs/UPGRADE.md`
has the order of the move.

`REGISTRY_HF_REPO_ID` has no default any more. With `REGISTRY_STORAGE_BACKEND=hf` and no repo named, or a private repo,
the server refuses to boot. `/health` gains `index` (`current`, `pending`, `behind`) on such a server, and only there.

## 5. What changed since the preview

The preview was sent at `6181d64` (2026-12-23). Since then:

- **`start` alone is a key on a lane table with no `chrom` column** (S44): MITOMAP's `mitomap-mmutation` and
  `mitomap-rtmutation`, whose rows are all chrMT. `lane_rows("mitomap", "mitomap-rtmutation", {"start": [3243]})` answers
  where it was `422 position_needs_both`, and `lane_tables("mitomap")` lists `start` for both. No call breaks; a table
  that has a `chrom` still needs both. A client that hides `start` on those two tables can stop.
