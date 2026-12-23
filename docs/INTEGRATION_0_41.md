# Integrating registry 0.41 — what changes against 0.40 (draft)

**A draft, on branch `0.41`, opened 2026-12-23.** For **just-dna-lite**, **just-module-creator** and anyone else who calls
the REST API or `RegistryClient`. It is complete when the last planned feature is on the branch, and gains a section on
what changed since then at the cut. What is marked *planned* is not in the branch yet; do not build on its names.

**What 0.41 is.** Production's artifact store moves to a public HuggingFace dataset repo, and that repo can be read as
a catalog when no registry answers: list the modules, find each one's latest version, download it and verify it. It is
read-only; nothing is published through it. The format contract stays 0.12 and no module is recompiled.

## 1. What you must change

Nothing. A client that never names the store works as it did.

## 2. The store's index, `index.json`

One file at the root of the repo, regenerated from the registry's database after every change to the catalog. Its shape
is `just_dna_registry.catalog_index.CatalogIndex`, in the base install.

- **`index_schema`** is `1`. It moves when a reader of the old shape would misread the new one, never for an added
  field. Refuse a number you do not know.
- **`server.format`** is the `just-dna-format` version behind the artifacts. Hold it to the rule a live server is held
  to, `version.contract_compatible`.
- **`modules[]`** is the module card an anonymous reader sees, without its counters (downloads, stars, views, reviews),
  and with every version: `version`, `yanked`, `artifact_digest`, `content_signature`, `published_at`,
  `compiler_version`. `latest_version` is the newest one not yanked, or `null`.
- **`listed: false`** is a module the registry answers by name and shows in no listing. Leave it out of yours.
- **`namespace_aliases`** maps each retired namespace name to the one it stands for. Follow it before looking a module up.
- **It can be behind, never ahead.** The index is written after a version's files. Every version it names is there to
  download; one published a moment ago may not be named yet.

A version's files are at `data/{namespace}/{name}/{version}/`, its `manifest.json` among them, and every version keeps
its folder, so an old one is a path and not a git checkout.

## 3. Reading it with `RegistryClient` (*planned*)

`list_modules`, `get_module`, `download` and `get_tarball` answer from the store, with their names, return types and
integrity checks unchanged; a format mismatch raises the same `VersionMismatchError`; a method that writes refuses by
name. A client given both falls back to the store when the registry does not answer, and says that it did.

## 4. Operators

`REGISTRY_HF_REPO_ID` has no default any more. With `REGISTRY_STORAGE_BACKEND=hf` and no repo named, or a private repo,
the server refuses to boot. `/health` gains `index` (`current`, `pending`, `behind`) on such a server, and only there.
