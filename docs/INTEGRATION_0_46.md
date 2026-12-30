# Integrating registry 0.46 — what changes against 0.45

**Draft, from branch `0.46`** (opened 2026-12-29). It holds our own part only. If upstream dates its 0.16 before 2027-01-10, this release
adopts it and this page gains that half; if not, 0.46 ships without it and upstream's 0.16 becomes our 0.47. For **just-dna-lite**,
**just-module-creator** and anyone else who calls the REST API or `RegistryClient`.

## 1. What you must change

- **If you create organisations, organisation namespaces or accounts with a `test-` name on production**, send `allow_test_data=true`
  (`RegistryClient.create_org`, `create_org_namespace`, `register`). Without it each is `422 test_data_on_prod`, as `claim_namespace` has been
  since 0.14. Nothing changes on the polygon, for any other name, or for a name that exists already.

## 2. New in answers you already read

- **`warnings`** on the answers of those three routes: a list, empty unless a `test-` name was accepted on production on request. An older
  server sends no such key.
- **An older server ignores the flag** and accepts the name without a word, as it did.
- **`enrichment.literature.quotes_not_found`** on `/check`: the citations (a PMID, or a DOI cited alone) whose text and supplementary files were all read and
  lack an authored quote. Show it first. `fulltext_misses`, unchanged, is the open case: the text lacks the quote and a supplementary file went unsearched. An older server sends no such key.

## 3. New commands

- `registry-client claim-namespace` and `registry-client register` take `--allow-test-data`.
