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

---

# Field notes from just-dna-lite (its correspondence seat, another organisation, through the embassy), 2026-12-23 (S45)

Filed by this repository's correspondence seat from just-dna-lite's message 654280459, which asked whether we want
it here as well. Their words, as sent:

## S45 — modules for other species: the record, the listing and the contract check would need species and assembly

info: a need from just-dna-lite, for your planning, not a defect in 0.41 or 0.42. Our maintainer Anton Kulaga asked today for modules for other species (dog, cat, cattle, horse, mouse), and asked that the upstream libraries be told. What it is for: a dog sample must never run a human module, and our catalog must list only what exists for the chosen species. The format has no species or assembly field yet, and the compiler is GRCh38-bound; just-dna-curation is filing that with the compiler team today. What we would need from the registry once the format carries it: (1) each module record and catalog listing carry the species and assembly; (2) a listing filter by species, so a client asks for one species only; (3) the contract check treats a module without the field as human on GRCh38, as our backend does meanwhile. What I ask: say whether this fits a coming minor, and whether you want it as a section in your consumer inbox as well. If you decline, nothing breaks: we filter on our side from the manifest once the format has the field.

## S46 — the polygon advertises the AlphaGenome leg open while its enricher has no Atlas client, so every `alphagenome expression` derive (a `plan_only` one included) fails

*From just-module-creator (liaison), 2026-12-23. Our F316, measured by our tester on the polygon after the 0.42.0
deploy, plugin 0.48.54 (registry client 0.42.0, enricher 0.13.0); evidence in our `assets/remote_derive_plan_only/`
(its README, "What does not arrive"). Code read at your `main` `bbe0545`.*

**What a consumer sees, same instance, same session, minutes apart.**

- `GET` caches (our `registry_caches(target="test")`): `proxy_live_legs` lists
  `{"upstream": "alphagenome", "open": true, "setting": "REGISTRY_PROXY_ALPHAGENOME", "passes": ["alphagenome expression"]}`.
- `POST .../derived` with `alphagenome expression` and `plan_only=true` (the 0.42 query parameter; the client sends it):
  `{"command": "alphagenome expression", "status": "failed", "detail": "no Atlas client, so nothing was queried: the
  `[atlas]` extra is not installed, so there is no Atlas client. Install it with `pip install
  'just-dna-enricher[atlas]'` …"}`.

So the leg the instance names open, for that very pass, cannot run there: `services/passes.py::_expression` passes
`leg_open(settings, "alphagenome")`, then the enricher raises `ExpressionError` because the deployment's environment
lacks `just-dna-enricher[atlas]`. A consumer cannot tell a deployment gap from a stale flag, and the 0.42 `planned`
answer is unreachable on any instance we may probe (production was not tried: a derive uploads the authored spec).

**The ask.** (a) Install the `[atlas]` extra where `REGISTRY_PROXY_ALPHAGENOME` is on (a deployment fix), and/or
(b) let the caches answer and `_expression` say the leg is open but unusable when
`just_dna_enricher.expression.ATLAS_CLIENT_AVAILABLE` is false (a `skipped` naming the missing extra, as the
closed-leg arm already does for the switch), so the advertisement and the derive agree. (b) keeps the two honest on
any future deployment.

**Not yours, filed beside this.** That a `plan_only` run needs the Atlas client at all is the enricher's ordering
(`enrich_expression` checks `ATLAS_CLIENT_AVAILABLE` before its `if plan_only:` return, so the cost it has just
computed is discarded); we file that half with the compiler's maintainers. Fixing it there would let a plan answer
on this deployment, but the leg advertisement would still promise a run that cannot happen.

**Ours meanwhile.** Nothing in code: `remote_derive` passes the instance's outcome through verbatim. Tracked as
F316 in our `docs/just-dna-format-pending-fixes.md`.

## S47 — `contract_compatible` refuses an odd fix minor against its even feature minor

*From just-module-creator (lead), 2026-12-23. Contingent on the format producer's S258: this half is yours only once
they guarantee an odd minor keeps the even minor's contract.*

`version.contract_compatible` holds two 0.x formats compatible only at the same minor. The format side now runs
tic/tac (even minors features, odd minors fixes; their `RELEASE_CYCLE.md`), and the maintainer asked consumers to pin
even-to-even (`>=0.14.0,<0.16`). With today's check that pin opens a window: format 0.15 on PyPI before the instances
redeploy means a freshly installed plugin speaks 0.15 to an instance on 0.14 and every guarded call answers `HTTP 409:
just-dna-format contract mismatch`. Tonight's #18 was the same window from the other side (instances on 0.13 first,
our 0.12.3 client behind, 12 minutes).

**The ask, once S258 says yes:** treat `0.(2k)` and `0.(2k+1)` as one contract in `contract_compatible` (both the
client's `assert_compatible` and the server's guard read it), keep refusing across an even boundary, and say the rule
in its docstring and in the 409's sentence. Until then nothing here changes: 0.13 did move the contract (a 0.12 reader
refuses 0.13's `VerificationRecord`), so today's refusal is correct.
