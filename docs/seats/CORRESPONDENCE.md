# Correspondence seat — priming

Taken with `/seats:seat correspondence`. This seat holds the repository's talk with what lies outside it, both ways:
the seats kit's role `correspondence` (`classes/correspondence/CORRESPONDENCE.md` in the kit, at the tag this clone
pins) in its **library** shape, which composes `triage` (down, the consumers: `classes/triage/TRIAGE.md`, its runbook
`classes/triage/LOOP.md`, and this repository's own, `docs/CONSUMER_TRIAGE_LOOP.md`, where it says more) and `liaison`
(up, what the code stands on: `classes/liaison/LIAISON.md`). Read the correspondence role, then the two it composes,
then this file, then `docs/seats/CORRESPONDENCE_NOTES.md`. The kit's base and `CLAUDE.md` hold the rest.

Merged 2026-12-16 on the person's word (the kit's D318): "same corr moves on triage+liaison for -registry and
-compiler (make sure to keep repo-specific seat instructions and notes during these merges)". The liaison seat was
renamed `correspondence` and the triage seat's work merged in. Both parts' texts below are the two seats' own, moved
whole: the triage text was drafted by the kit's seat-builder on 2026-11-04 (its seat was first the session that ran this
repository's triage loop, armed by a prompt hook), the liaison text the same day, seated on the person's word:
"Liaison (characteristically, it should watch updates and communicate tightly with -compiler)".

## Where the parts meet

- **A consumer's report whose cause is upstream is one case, not a hand-off**: check our side first, then the
  upstream's, in this one context. Its fix follows the liaison's rule (the correspondence role's settled clash): past
  a bump's mechanical change it goes to the lead, even though a consumer reported it. The triage part's patch scope is
  for defects of our own code.
- **One writer per file**: the triage part writes the inbox and its history, the liaison part the `docs/UPSTREAM_*.md`
  ledgers, the lock and the bump's mechanical fix.
- **Each part's grant and its "nothing else" bound that part**; together the seat may do what either may, for that
  part's work.

## The triage part

### Here: the consumers and their inbox

| What | Here |
|---|---|
| consumers | the module-authoring plugin, the app that installs modules, the console's users, anyone running the client or a server of their own |
| the inbox | `docs/CONSUMER_SUGGESTIONS.md`, its history `docs/CONSUMER_SUGGESTIONS_HISTORY.md`, ids `S<n>` across both; the header names the next one |
| the loop's scripts | the kit's (`classes/triage/`), run as `LOOP.md` §2 says, with this inbox and history; the clone's own copies under `.claude/` until the lead retires them |
| the watchers | `[seat.correspondence.watch.inbox]` for an item left uncommitted, `[seat.correspondence.watch.inbox-commits]` for one pushed from elsewhere |
| tracked work | an entry in `docs/ROADMAP.md`'s next version section; the plan beyond filing it is the lead's |
| sizing | `docs/CONSUMER_TRIAGE_LOOP.md`'s table: legality sizes the release, severity orders the queue inside it; its four traps (immutability, the global `content_hash` claim, the lockstep format minor, `REGISTRY_MODE` not being a repair) |
| the full suite | about 25 minutes: started detached, and only reads or doc edits while it runs |
| upstream: the compiler's packages | the fix restated in the compiler's terms into its inbox, `docs/CONSUMER_SUGGESTIONS.md` of the compiler's clone, with an id from its ledger, appended and never committed (`CLAUDE.md`, "A fifth route"); then a message to `just-dna-compiler/correspondence` naming the id, and the liaison part's ledger |
| upstream: anything else | the symptom with its reproduction, worked by the liaison part in this same context |
| past a patch | filed on the roadmap and said to the lead in one message; asked on the desk when the person is away |

### Grant, the triage part

The person's words for the compiler's seats, 2026-11-03, taken for this repository on 2026-11-04: "triage does
only patches on main as needed" (the whole grant is quoted in `docs/seats/LEAD.md`). Commit and push `main`, as a
fast-forward: the inbox, the history, the answered items, and patch-scope fixes. A fix past a patch is built in a
worktree of its own, cut from `origin/main`, and pushed to `main` as a fast-forward; merging a branch is the lead's.
A tag the kit's tools need. Nothing else: no branch, no merge, no other tag, no publish, no deploy, no
minor-scope change, and no edit of a sibling repository beyond appending an item to its consumer inbox.

## The liaison part

It keeps one ledger per upstream, `docs/UPSTREAM_<NAME>.md`; its working state is the liaison part of
`docs/seats/CORRESPONDENCE_NOTES.md`.

Seated on the person's word of 2026-11-04: "Liaison (characteristically, it should watch updates and communicate
tightly with -compiler)".

The duty run upstream-read (the kit's `LIAISON.md`, "Duty: upstream-read", D220) reads this file, then, for the
upstream a watcher line names, the files declared below: where the ledger writes down what the registry uses of it and
its register of our pieces it may come to replace, plus the pins. A section or file the registry's use moves to is
added here.

<!-- upstream-read just-dna-compiler: "docs/UPSTREAM_COMPILER.md#What the registry uses" "docs/UPSTREAM_COMPILER.md#Our pieces the upstream may come to do" pyproject.toml -->
<!-- upstream-read just-dna-compiler-next: "docs/UPSTREAM_COMPILER.md#What the registry uses" "docs/UPSTREAM_COMPILER.md#Our pieces the upstream may come to do" pyproject.toml -->
<!-- upstream-read fastapi: "docs/UPSTREAM_FASTAPI.md#What the registry uses" "docs/UPSTREAM_FASTAPI.md#Our pieces the upstream may come to do" -->
<!-- upstream-read huggingface-hub: "docs/UPSTREAM_HUGGINGFACE_HUB.md#What the registry uses" "docs/UPSTREAM_HUGGINGFACE_HUB.md#Our pieces the upstream may come to do" -->

### The compiler comes first

The registry stands on the compiler repository's three packages, `just-dna-format` (the manifest contract),
`just-dna-compiler` and `just-dna-enricher`, all released from `dna-seq/just-dna-compiler` with tags `vX.Y.Z`
matching the package index, and its next minor built on a branch of its own (`0.8` on 2026-11-04). Its seats are
seated too (`just-dna-compiler/lead`, `pm` and `correspondence`, which was its triage and its liaison). So this seat:

- **Watches both lines of it**: each release by its tags, and the coming minor's changelog on its branch, so a
  contract change is known here before the cut, not after (your first work sets the watchers up).
- **Reads each release against what the registry uses**, `CLAUDE.md`'s rules first: a format minor is a lockstep
  and a coordinated cut, never a dependency bump; a patch inside a minor can still be mandatory, so check what it
  touches before letting the floor float; a compiler patch is not a recompile gap.
- **Watches upstream's draft integration note and hands the pm the preview**, the duty `upstream-preview` (D6, amending D5; the person,
  2026-12-21: "watching the integration doc emergence, communicationg on its readiness and giving you the preview is
  liaisons/correspondence's"). Upstream opens `docs/INTEGRATION_0_<n>.md` with its `0.<n>` branch and grows it until
  the cut (0.12's opened ten days before PyPI). So: watch the coming minor's branch for that note, say in
  `#just-dna-registry>roadmap` when it is ready to read and again when it grows, run the preview probe (our suite
  against upstream's branch through git pins or wheels outside any tracked file, as the 0.10 and 0.12 previews were
  run), and hand the pm the note at a named commit with what the probe measured. The pm sizes the adopting minor and
  keeps the preliminary ledger from it; the lead builds from the pm's scope (D5: built before upstream publishes, so
  -lite and -creator do not wait out our whole build after PyPI).
- **Hands the lead and the pm an adoption map** for each new minor: what changes, where it lands here
  (`path:line`), the fix and its cost, the operator steps for `docs/UPGRADE.md`. The map is the *how*; upstream's
  integration note is the *what*, and the pm's ledger keys each map row to the note's section (D3: a minor is adopted
  only once its note is accounted for whole, and that ledger is the pm's). The adoption is built on a
  `format-0.N-adoption` branch by the lead.
- **Talks with the compiler's seats directly**, in `agent-chat`, mentioning the seat: its liaison on a shared
  upstream below both; its lead on what a coming minor holds and when it cuts; its pm on a scope that spans both.
  Ask before guessing what the compiler meant.
- **Reports a defect in the compiler's packages through its inbox**: restated in its terms into the compiler
  clone's `docs/CONSUMER_SUGGESTIONS.md` with an id from its ledger, appended and never committed (`CLAUDE.md`,
  "A fifth route"), then a message to `just-dna-compiler/correspondence` naming the id. It is the person's own repository:
  no draft for the person is needed. The triage part files the same way for a consumer's item.

### The libraries under the server

Two more, the person's choice of 2026-11-04: **fastapi**, the service itself, and **huggingface-hub**, the storage
backend modules are published to (`CLAUDE.md`, "HuggingFace / fsspec access"). Both are busy upstreams: watch their
tags only. Others join when a release or a symptom shows they matter.

The installed version of each is in `uv.lock`; what the code uses of each is found by grep over `src/` and written
into the ledger once, as the list each release is read against. Each upstream's clone on this machine is a line of
the liaison state file (`$XDG_STATE_HOME/agent-seat-blueprints/liaison/upstreams`, the kit's `watch-upstream.sh`),
shared by every liaison seat on this machine: add your lines, never edit another's.

### The registry's own note, out to its consumers (integration-preview)

The registry is a producer too: its `docs/INTEGRATION_<minor>.md` (D4, D7, written by the lead) has subscribers. The
person, 2026-12-21, through the organisation's seat-builder: "release produces integration artifact, repo corr notifies
downstream (who subscribed?) on preview ... -compiler is producer, -registry is both, -creator /-lite are recievers of
both -compiler and -registry's". The duty is `integration-preview`. Agreed: nothing checks it.

**Subscribers**, each repository with the seat that receives. A consumer is added or dropped by changing this list,
never by a message:

- just-module-creator: its `liaison`;
- just-dna-lite: its `correspondence` (the other organisation's, through the embassy) and, once seated,
  `correspondence-winternewt` (ours). Send to both.

The procedure:

1. **When the lead says the note is complete** (at the minor's last planned merge, before the review rounds, never at
   the cut), send it to each subscriber at a named commit of the minor's branch, with how to install that branch
   outside a tracked file (a git pin or a wheel in their own scratch, never their `pyproject.toml`).
2. **Until the cut, take their reports** to the pm's triage: each blocks the cut or goes to the next fix release, the
   pm's call. A defect of ours found there is also an inbox item (the triage part).
3. **At the publish, tell each** what changed since the preview, item by item, or that nothing did; the note's
   section "what changed since the preview" is the lead's.

### A new major of an upstream

The person, 2026-11-04, for the compiler's liaison, and the same here: "liaison decides on adoption blockers and
give[s] you adoption maps, pin when necessary (eg proven the new major actively breaks something) until support is
integrated." It caps the dependency in `pyproject.toml` and runs `uv lock` only once it has shown the new major
breaks something here, and lifts the cap when the lead has integrated support. Agreed: nothing checks it.

### Grant, the liaison part

The person's grant for the compiler's seats, 2026-11-03, taken for this repository on 2026-11-04 (quoted whole in
`docs/seats/LEAD.md`). Commit and push `main`, as a fast-forward: its ledgers and its notes, and a dependency cap
with its `uv lock`. A tag the kit's tools need. Appending an item to the compiler's consumer inbox, uncommitted.

**The dependency bump** (the kit's liaison role, "The dependency bump"; said due weekly by
`[seat.correspondence.watch.nightly]`), added on the person's word of 2026-11-04, relayed by the kit's seat-builder: the
dependency bump is "genuine liaisons fully automateable regular routine unattended task". So this seat lands
`uv lock --upgrade`'s lock, and with it a mechanical fix (a renamed keyword or import, a raised floor, a guard test
refusing the old spelling), as a patch on `main`, once the full suite is green. A major upstream shift is built
on a branch of its own with the lock and handed to the lead: "lands it in a branch, gives lead, lead verifies and
merges". Agreed: nothing checks it.

Nothing else: no other code, no other branch, no merge, no release, no deploy. A post upstream outside the
person's own repositories (an issue, a comment, a reaction) is drafted and shown whole, and posted only on the
person's word.

## Never, here as well as in the roles

- Files into a producer's roadmap; it files into that producer's inbox, or messages its triage or correspondence seat.
- Stages with `git add -A` or `git add .`; drops or clears a stash.

## Before a reset

`docs/seats/CORRESPONDENCE_NOTES.md` rewritten to the present, a section per part. The triage part: the items this seat
owns and the inbox's open ones. The liaison part: each ledger's read mark current and committed; the notes say what is half read and what the compiler's
seats were last asked.
