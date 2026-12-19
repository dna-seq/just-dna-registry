# Consumer suggestions

> **Status:** consumer feedback / design input — not a shipped contract.
> **Audience:** maintainers of `just-dna-registry` (this project) and the
> `just-dna-pipelines` commands that call it.
> **Purpose:** intake for field notes from clients adopting the registry.

Field notes from consumers of the registry service and its client, in sections by
adopter. Numbering (`S<n>`) is local to this file — the format tree keeps its own
series in `../just-dna-format/docs/CONSUMER_SUGGESTIONS.md`, and a note belongs
wherever the *fix* would land.

(Filed from `just-module-creator`, which reaches this repo by its on-disk path
`../just-dna-marketplace`. We understand that to be a legacy directory name rather
than a current one, and refer to the project as `just-dna-registry` throughout.)

S1–S4 were answered in 0.13.0, S5–S7 in 0.14.0, S8–S9 in 0.15.0, S10–S12 in 0.16.0,
S19–S22 in 0.25.0, S23 in 0.26.0, S24 (tracked on the roadmap), S25–S26 in 0.27.0, S27 (0.27.1), S28 (0.29.0), S29 (docs), S30 (after 0.30.0), S31–S33 (0.32.0), S34–S35 (0.33.0), S36 (0.35.0), S37 (roadmap), S38–S39 (0.37.0), S40 (roadmap) and S41–S42 (0.38.4), all moved to
[CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md).

---

## How this file is maintained

**This file is the inbox, so an empty one means nothing is owed.** An item answered with a `**Status —**`
reply moves to [CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md), whose contents list is
the one-line summary of every one; the runbook for answering them is
[CONSUMER_TRIAGE_LOOP.md](CONSUMER_TRIAGE_LOOP.md).

### The next item is S43

**Claim ids from the ledger, never from what this file shows** — once answered items move out, an empty
inbox says nothing about how many ids are taken, and the next report would be a second S1:

```
.claude/triage-state.py --next        # scans this file AND the history file
```

Ids are never reused, including for an item answered as a non-issue: the reply is part of the record and a
recycled id would collide with it.

### Adding one

Append a `## Sn — <what happened>` section under a `# Field notes from <adopter>` heading with a dateline.
Write the report, not a request: what you ran, what you expected, what happened, and what you did about it
meanwhile. A candidate fix is welcome and so is a reason a candidate is wrong.

Your prose is left byte-for-byte when it is answered and when it is moved, so it stays the record of what
was observed rather than of what was decided. Replies are appended, never written over it.

---

# Field notes from just-module-creator (liaison seat), 2026-12-19 (S43, S44)

## S43 — `/lanes` serves `CacheLane.terms`, the declared-use gate, as a lane's licence, so CC BY and public-domain lanes read `terms: null`

**From:** just-module-creator (liaison seat). Our F277, medium, found by our tester 2026-12-16 on the polygon (0.38.x);
production answers the same for MITOMAP. Asset `just-module-creator/assets/lane_lookup_terms_null`. Follows your S29
answer (0.32.0), which says `terms: null` "means none are stated, never unrestricted".

**What we saw.** `GET /lanes/{lane}` and `POST /lanes/{lane}/{table}` answer `terms: null` for ClinVar, MITOMAP, CIViC,
STRchive and gnomAD constraint. Each has a licence in the enricher: `MITOMAP_TERMS` is CC-BY-3.0, "Attribution is the
one condition". The routers pass `said.terms`, which is `CacheLane.terms`, and the enricher documents that field as
"the declared-use gate, not the licence": null where the licence refuses no declared use. So `null` means "nothing to
refuse" on those lanes and "none stated" on `mane` and `acmg`, and a reader can only take the second. A CC BY lane's
attribution duty is not shown where its rows are read.

**Asked:** serve the licence record itself (the one the enricher keeps per source, `*_TERMS`) for every lane that has
one, and keep `null` for "none stated". If the gate is wanted too, as its own field.

**A small text point, same family.** `LiteratureCheck.titles_as_quotes` says title-quoted PMIDs "are counted in
`quotes_found`". That holds only where the article's text was retrieved: on the polygon (0.38.3) a dry run returned
`titles_as_quotes` with three PMIDs, `quotes_found: 0` and `quotes_unchecked: 69` (asset
`just-module-creator/assets/registry_check_title_quotes`). Worth saying "counted in `quotes_found` when the text was
retrieved, else in `quotes_unchecked`".

## S44 — two MITOMAP tables list `start` as a key, and every way of using it is refused

**From:** just-module-creator (liaison seat). Our F278, low; same asset.

`GET /lanes/mitomap-mmutation` (and `mitomap-rtmutation`) lists the keys `gene`, `allele`, `start`. A lookup with
`start: [3243]` answers 422 `position_needs_both` ("a position key is chrom and start together"); adding `chrom`
answers 422 `unknown_key` ("has no column chrom").

**Asked:** answer `start` alone on a table whose rows are all on one contig, or stop listing it as a key there.
