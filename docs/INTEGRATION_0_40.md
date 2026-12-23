# Integrating registry 0.40 — what changed against 0.39

For the registry's consumers: **just-dna-lite**, **just-dna-pipelines** and **just-module-creator**, and anyone else
who calls the REST API or `RegistryClient`. The full list is in [CHANGELOG.md](CHANGELOG.md) under 0.40.0. The whole
surface a consumer meets is [INTEGRATION_0_39.md](INTEGRATION_0_39.md)'s, which is the baseline; this is the delta.

**What 0.40 is.** The registry minor that hands on what the enricher already found out and our adapters dropped, and
serves the upstream checks that had no route. **The format contract does not move**: it stays 0.12, so a 0.39 client
works against a 0.40 server and the other way round, and no module has to be recompiled.

## 1. What you must change

Nothing, unless your code switches on one of these three closed-looking values:

- **`GET /caches`: a lane's `state` can be `stale`.** The lane is on disk and answers, over a parent that moved since it
  was built; `stale_reason` names both releases. Treat it as held. A reader that knows only the older states renders it
  as absent, and would send an operator to pull a lane that is there.
- **`POST .../derived?passes=`: a pass's `status` can be `retired`.** The source closed its endpoint (HTTP 410). It was
  reported as `unavailable`, which means re-run; for this one a re-run never helps.
- **`frequencies.missing` never held an allele gnomAD answered with an error, and now says where those are:**
  `frequencies.unanswered`. If you compute coverage as "asked minus missing", subtract these too.

## 2. Client surface

No method lost or changed a parameter. `RegistryClient.import_module` returns `ImportedManifest`, a subclass of
`ModuleManifest` with `import_notes`, so existing uses keep working. `check` takes five more optional keyword
arguments, and `hint_litvar(gene=, limit=)` is new.

## 3. Read these before believing an empty list on `/check`

| Field | Read it before |
| --- | --- |
| `clin_sig_comparison` (`compared`, `no_record`, `not_asked`, `not_asked_reasons`) | `clin_sig_conflicts: []`. The check can run and ask nothing; `clin_sig_not_checked` stays `null` then |
| `literature.quotes_checked`, `quotes_unexamined`, `fulltext_misses` | `quotes_found`. It is out of `quotes_checked`, not `quotes_authored` |
| `literature.doi_citations`, `citations_without_pmid`, `quotes_without_pmid` | `missing_pmids: []`, on a module citing works by DOI alone |
| `hla_assignment.findings` | Nothing: `0` is every HLA name assigned, `null` is nothing compared, with `skipped` saying why |
| `stale_rsids[].live_asked`, `rsid_warnings[].live_asked` | The state itself. `false`: dbSNP was out and its history answered |
| `answer_usage[]` | How fresh a live source's answers are: how many came from this registry's stored answers |

None of them moves `would_publish`.

## 4. What you may now use

- **Four more `/check` legs**, off by default: `repeat_bands` (STRchive), `drug_labels` (five regulators; needs
  `declared_use`), `variant_impact` (AlphaGenome's AVI scores, with an optional `impact_threshold`) and `litvar` (papers
  per locus, online, at most 60 rsIDs a request). The first three answer one shape; read `compared` before `findings`. They report a difference
  between two authorities, never a defect.
- **`GET /hint/litvar?gene=`**, online, on the NCBI allowance. A `mention` node is mined text and names no allele, so
  never join on one.
- **`/hint/variant`**: `rsid_warning`, `rsid_warning_code`, `rsid_source_release`, `rsid_history_targets`. More than one
  target is a split, and the registry never picks.
- **`POST /drafts` from ClinVar**: `panel_provenance` is the block to copy into `module_spec.yaml`; upstream's drafter
  leaves writing it to the caller. `unjudged_links` counts citations kept without ClinVar saying what they support.
- **`POST .../versions/import`**: `import_notes` says what a parquet-only archive lost, today its verification records.

## 5. For an operator

No migration and no sweep. `registry warm-caches --lane ensembl_rsid_index --apply` now builds the rsID index (6 GB; 6
minutes on our server). With it a snapshot-only rsID lookup took 0.9 seconds there, and 17 without. It is pinned to the
Ensembl core beside it: after an Ensembl pull `/caches` says `stale`, and lookups fall back to the scan until it is
rebuilt. `drop-caches` asks for `--force` on the AlphaGenome and drug-label lanes, which a check now reads.
