# Integrating registry 0.42 — what changes against 0.41

For **just-dna-lite**, **just-module-creator** and anyone else who calls the REST API or `RegistryClient`. Section 5 is what
changed since the preview.

## 1. What you must change

- **Move to format 0.13 first, then to this release, in one step for a server and its clients.** Everything here floors at
  `just-dna-format>=0.13.0`. A 0.12 reader refuses every verification record a 0.13 enricher writes (`drafted_copies`, their
  RM560) and any manifest that carries one of the four new warning codes (`haplotype_site_without_ref`,
  `citation_not_open_access`, `symbolic_deletion_spellable`, `study_effect_units_disagree`). Upstream's own list: their
  `docs/INTEGRATION_0_13.md`.
- **`content_signature` moves for some modules with no authored edit** (their RM545): one whose DOI or ontology term is not
  written in its key form. If you store our signatures, ask again after the catalog's sweep.

## 2. New in answers you already read

- `GET /modules/{ns}/{name}`: `verification.checks[].written_here`. `true`: this registry's own run wrote the record. `false`:
  it came with the uploaded spec. `null`: not recorded (published before 0.42, or upgraded from such a version, or read from
  a store). Treat `null` as *cannot say*, never as `false`.
- The same entries carry `drafted_copies`: rows left out of the comparison as copies of the release compared with.
- `/hint/*`: each finding has a `code` (upstream's warning code, or `null`). Match it, never the message.
- `draft-report.json`: each table gains `repeated_in_batch`, the keys this very draft repeated, which `already_present`
  counted until now; and `other`, a map of any row status this release does not know. The report gains CIViC's
  `folded_variants` and `folded_studies`, evidence items that share another's row (`null` for a source that folds none).
- `POST .../derived`: the `gwas` pass's `detail` says how many rsIDs the GWAS Catalog never answered for.
- `POST .../derived` takes `plan_only=true` with the `alphagenome expression` pass, whose `passes[].status` is then the
  new member `planned`. Read a status you do not know as *did not run*.

## 3. Uploading

- Send `draft_rows.csv` when your drafter wrote one, loose or in the archive. The checks read it, and it is kept with the
  version for later upgrades. A download does not include it (`info` says so), so keep your own copy.

## 4. Operators

- Right after the move, `registry rederive-signatures` (dry run first, then `--apply`): it recomputes the catalog's
  signatures from the stored tables with no compile, so the duplicate check works again within minutes, on every version. Its
  dry run names any two published modules that now share a signature, and `--apply` refuses those without `--allow-merges`.
- Then the catalog sweep, the same night. It reaches every module compiled before 0.13. The procedure is in [UPGRADE.md](UPGRADE.md), under 0.42.
- `registry warm-caches --verify` checks each selected lane's files against their recorded digests (reads them whole; exits 1
  on a damaged one). Worth one run before the sweep.

## 5. What changed since the preview

The preview was sent at `6066aa7` (2026-12-23). Nothing a consumer calls has changed since. Two things around it:

- 0.41.0 is on PyPI and merged in, so `start` alone on MITOMAP's tables with no `chrom` (S44) is here too.
- Operators: `registry rederive-signatures` names a *split* only where two modules shared a signature and no longer do. It
  used to count a module's own versions, whose data differ anyway.
