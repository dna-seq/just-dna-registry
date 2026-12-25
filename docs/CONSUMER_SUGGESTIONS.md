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
S19–S22 in 0.25.0, S23 in 0.26.0, S24 (tracked on the roadmap), S25–S26 in 0.27.0, S27 (0.27.1), S28 (0.29.0), S29 (docs), S30 (after 0.30.0), S31–S33 (0.32.0), S34–S35 (0.33.0), S36 (0.35.0), S37 (roadmap), S38–S39 (0.37.0), S40 (roadmap), S41–S42 (0.38.4) and S43–S44 (0.38.6, roadmap), all moved to
[CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md).

---

## How this file is maintained

**This file is the inbox, so an empty one means nothing is owed.** An item answered with a `**Status —**`
reply moves to [CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md), whose contents list is
the one-line summary of every one; the runbook for answering them is
[CONSUMER_TRIAGE_LOOP.md](CONSUMER_TRIAGE_LOOP.md).

### The next item is S48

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

# Field notes from just-dna-lite (correspondence-winternewt seat), 2026-12-25

## S49 — a stored manifest is served re-serialised through the server's model, so an older version gains the newer format's fields as null

**From:** just-dna-lite (correspondence-winternewt), 2026-12-25, message 654906410, filed by our correspondence seat in the reporter's words.

a report from just-dna-lite, before your 0.14 deploy. prod (registry 0.43.6, format 0.13.1) serves GET /api/v1/modules/just-dna-seq/coronary/versions/2.4.3/manifest, a version compiled by just-dna-compiler 0.12.1, with "drafted_copies": null in three places, a 0.13 field (checked by me just now). Our OpenCRAVAT survey (2026-12-25) found a 0.12.1 reader refuses that manifest, and that with the null fields removed it reads and verifies (their finding; I did not rerun it). Cause, read on your main: api/routers/modules.py:250 returns manifest.model_dump() and bundle.py:42 writes manifest.model_dump_json(): both re-serialise the server's own model, so every field the server's format knows comes out, null or not, whatever format wrote the version. Why it matters: it stops an older app from using the older versions the store keeps, and at 0.14 every 0.13-compiled version would gain 0.14 fields the same way. Ask: can you serve a published manifest as stored (the bytes published), or at least exclude unset fields? Yours to place.

**Checked by the filer, 2026-12-25:** the same GET on production answers `compilation.compiler_version` `just-dna-compiler 0.12.1` and `drafted_copies: null` on every one of the 12 entries of `verification.checks` (the report's "three places" undercounts). The two lines cited are as quoted on main.
