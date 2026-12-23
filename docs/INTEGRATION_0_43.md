# Integrating registry 0.43 — what changes against 0.42

For **just-dna-lite**, **just-module-creator** and anyone else who calls the REST API or `RegistryClient`.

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
- `GET /caches`: `proxy_live_legs[].closed_because`, a sentence or `null`. `open` is now `false` also where the operator
  switched a leg on and the server lacks the client it needs; through 0.42 that read `open: true`, and the pass then failed
  (S46). Such a pass is `skipped` with the same sentence. Keep reading `open` to decide, and show `closed_because`.

## 3. For authors

- `drafted_from` is only as good as the `licensing.csv` you upload. The enricher's drafters write the `annotation` row for you;
  if you add one by hand, fill `dataset` with the release you used.
- `/check?variant_impact=` no longer suggests the Atlas for a variant too close to `impact_threshold`: that run reports neither
  the score nor the side. The warning now says what the snapshot holds, a rounded interval.

## 4. What changed since the preview

The preview was sent at `b2142cf` (2026-12-23). Since then:

- `closed_because`, above (S46).
- The docs name the servers `registry.just-dna.life` and `polygon.just-dna.life`. The longer names serve the same two boxes and stay.
- The upstream packages are pinned `~=0.13.0`. It is the range they already had, so nothing resolves differently.
- Operators: a server on the HuggingFace store no longer reads an old folder listing. Move one there from 0.43, not before.
