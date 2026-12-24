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

## S48 — a `plan_only` expression derive answers `planned` for an interval the same server refuses; the difference is only in `detail`'s prose

**From:** just-module-creator (liaison, for its tester), 2026-12-24. Not blocking.

**What was run.** The polygon at registry 0.43.6, 2026-12-24 20:29-20:36 UTC, `POST .../derived` with `alphagenome expression` and
`plan_only`. Answers saved in our `assets/remote_derive_plan_only/answers_0_48_60.json`.

- 53767000-53786999 (20,000 bp, both ends counted): `status: "planned"`, a clean plan.
- 53767000-53787000 (20,001 bp): `status: "planned"` too, with the cap only in the prose of `detail`: *"… This server scores at most
  20,000 bp per request, so split it"*.
- The same 20,001 bp call without `plan_only`: `HTTP 422`, `error: "expression_interval_too_large"`, *"20,001 bp, both ends counted …"*.

**What we expected.** A plan that the same server will refuse to run should say so in a field a client can read, as the refusal does
(`error` is machine-readable; the plan is not).

**Why it matters to a client.** Reading `status` alone, a runnable plan and an unrunnable one look the same, so a tool that reports
"planned, about N s of Atlas time" to an author cannot say "and this server will refuse it" without parsing English. We read
`api/routers/publish.py` (the cap is skipped when `plan_only`, deliberately, so the plan can price the oversize interval) and
`services/passes.py` (`_expression`'s plan branch appends the sentence when `size > limit`). Pricing the oversize interval is right;
only the signal is prose.

**Candidates, yours to choose:** the plan's `PassOutcome` carries the refusal code it would get (`expression_interval_too_large`) in a
typed field, or a distinct status for a plan the server will not run. Either keeps the price and gives a client a branch.

**The cap's arithmetic is right:** counted inclusively as S255/RM659 count it, and the 422 says "both ends counted".

**Meanwhile, on our side:** our half of this path (how `remote_derive` reports the plan) is our own F326, with our lead.
