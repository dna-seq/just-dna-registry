# Integrating registry 0.43 — what changes against 0.42

For **just-dna-lite**, **just-module-creator** and anyone else who calls the REST API or `RegistryClient`. 0.43 is not released
yet; this is the preview, complete for what is planned in it. Section 4 is filled at the cut.

## 1. What you must change

Nothing. The format contract stays 0.13, no call changes and no module is recompiled.

## 2. New in answers you already read

- `GET /modules/{ns}/{name}`: `drafted_from`, a list of `{source, dataset}` or `null`. Each source the latest version's own
  tables were drafted from, with its release as the module's licensing ledger records it.
  - It is the publisher's word. Show it as a statement ("drafted from clinvar, clinvar_2026-06-27").
  - Not every entry is a database: a row written by hand may name a paper (`pmid:11325323`) or a person, usually with no
    `dataset`. On production today 18 of 33 modules name something and 12 record a release.
  - It says nothing about whether a newer release exists. Do not compute one by comparing labels: the same source is
    recorded in several spellings.
  - `dataset: null`: the source is named and its release was not recorded. `[]`: the ledger names no source for the module's
    own tables. `null`: cannot say. Render the three differently.
  - A detail read from a store (`hf://...`) answers `null`.

## 3. For authors

- `drafted_from` is only as good as the `licensing.csv` you upload. The enricher's drafters write the `annotation` row for you;
  if you add one by hand, fill `dataset` with the release you used.
- `/check?variant_impact=` no longer suggests the Atlas for a variant too close to `impact_threshold`: that run reports neither
  the score nor the side. The warning now says what the snapshot holds, a rounded interval.

## 4. What changed since the preview

Filled at the cut.
