# Integrating registry 0.42 — what changes against 0.41 (draft)

**A draft on branch `0.42`, open since 2026-12-23.** It is complete when the last planned feature merges; until then it
grows. The scope is the *0.42* section of [ROADMAP.md](ROADMAP.md).

## 1. What you must change

- **Move to format 0.13 first, then to this release, in one step for a server and its clients.** Everything here floors at
  `just-dna-format>=0.13.0`. A 0.12 reader refuses every verification record a 0.13 enricher writes (`drafted_copies`, their
  RM560) and any manifest that carries one of the four new warning codes. Upstream's own list: their
  `docs/INTEGRATION_0_13.md`.
- **`content_signature` moves for some modules with no authored edit** (their RM545): one whose DOI or ontology term is not
  written in its key form. If you store our signatures, ask again after the catalog's sweep.

## 2. New in answers you already read

- `GET /modules/{ns}/{name}`: `verification.checks[].written_here`. `true`: this registry's own run wrote the record. `false`:
  it came with the uploaded spec. `null`: not recorded (published before 0.42, or upgraded from such a version, or read from
  a store). Treat `null` as *cannot say*, never as `false`.
- `draft-report.json`: each table gains `repeated_in_batch`, the keys this very draft repeated, which `already_present`
  counted until now; and `other`, a map of any row status this release does not know.
- `POST .../derived`: the `gwas` pass's `detail` says how many rsIDs the GWAS Catalog never answered for.

## 3. Uploading

- A `draft_rows.csv` in a spec is read for that run's checks and not stored; `info` says so. Keep your own copy.

## 4. Operators

- The catalog sweep runs the same night as the move, and reaches every module compiled before 0.13. The procedure is not
  written yet.
