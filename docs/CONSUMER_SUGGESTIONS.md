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

# Field notes from `just-module-creator` (2026-12-29, evening)

## S53 — publishing a patch to an older line rewrites the module card, so the current version is listed under another version's licence

**From:** just-module-creator (liaison; measured by our tester, our F346), 2026-12-30. Medium: the field that goes wrong
includes `license`.

**What we ran** (the polygon, registry 0.45.2, `test-sheep/test_card_older_line`), reading `GET /modules` search and the
module after each step:

| step | `latest_version` | card `title` | card `license` |
|---|---|---|---|
| publish 0.2.0 | 0.2.0 | Card probe, current line | CC-BY-4.0 |
| publish 0.1.1 | 0.2.0 | Card probe, older line | CC-BY-SA-4.0 |
| delete 0.1.1 | 0.2.0 | Card probe, older line | CC-BY-SA-4.0 |

`description` and `readme` moved with them. 0.2.0's own manifest says "Card probe, current line" and CC-BY-4.0
throughout, so `get_module` answers one licence on the card and another in `latest_manifest`.

**What we expected.** The card to describe `latest_version`. API-REFERENCE.md says a republish "carries the newest
spec's readme forward exactly as `title` does"; what it carries is the last one published, whatever its number.

**Where** (read at `3bb908f`). `ingest` calls `Repository.upsert_module`, whose `UPDATE` writes `title`, `description`,
`icon`, `color`, `genome_build`, `license`, `owner` and the readme from the manifest just published, then
`recompute_latest`, which moves `latest_version` alone. `list_modules` filters `license`, `genome_build` and `q` on those
module columns, so a search by licence also finds or misses the module by the wrong version.

**Read, not measured:** a yank or an unyank goes through `recompute_latest` only, so yanking the newest version should
leave the card describing it. We measured title, description, licence and readme; not `icon`, `color`, `genome_build` or
`owner`, and not production, where we never publish a probe. The code has no branch on the instance.

**Candidate fix.** Write the card's manifest fields from the version `recompute_latest` picks, wherever it runs (publish,
delete, yank, unyank): its manifest is already in `versions.manifest_json`. Cards already wrong would need one pass of
the same. **A reason to treat the readme apart:** it can also be amended by its owner at module level, so re-projecting it
from a version on a yank could undo an amendment; for it, "a publish that does not become the latest leaves the readme
alone" may be enough.

**Meanwhile.** `test-sheep/test_card_older_line@0.2.0` is left on the polygon with its card wrong, for you to look at. Our
`module-revise` guide repeats "the newest spec"; that wording is ours to correct and waits on nothing here.

**Added 2026-12-30, 01:02 UTC: the yank is now measured, and it is the commoner way in.** Polygon, 0.45.2,
`test-sheep/test_card_after_yank`: published 0.1.0 (CC-BY-SA-4.0), then 0.2.0 (CC0-1.0), then yanked 0.2.0. Search lists
0.1.0 with 0.2.0's title, description and CC0-1.0. No odd numbering is needed: a yank is the documented answer to a bad
publish, so a licence withdrawn as wrong stays on the card, here a more permissive one than the version carries. Publishing
0.2.0 over 0.1.0 had moved the card to match it, so a higher version repairs it. An unyank is still only read. That module
is left up too.
