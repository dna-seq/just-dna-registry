# Decisions

The person's decisions about this repository's work and its rules, one entry each, newest last (the seats kit's
base, D267). A later call that changes one names it as amended; an entry is never edited.

## D1 — registry deploys: patches ungated, minors at 03:00 by default (2026-12-14)

The person, in the lead's chat: "New rules: on deploying. Patches - deploy without any gating at all. Minors: desk
item with tomorrow 2:59 AM deadline, default - deploy + upgrade at 3:00 AM; This shape to keep upgrade maintenance
at nighttime. Non-blocking."

The lead deploys a registry patch to both boxes (polygon first) as soon as it is on PyPI, with no ask. A minor gets
a non-blocking desk item due 02:59 CET the following night; unless the person answers otherwise, the lead deploys
both boxes and runs the release's catalog sweep at 03:00 CET. A major stays the person's.

Why: upgrade maintenance belongs at night, and a patch carries no format move and no sweep. Rejected: the per-release
yes that stood since 2026-11-04 ("deploying is the person's"), which left fixed releases waiting (0.38.1 and 0.38.2
waited on desk #762).

## D2 — triage and the liaison are one correspondence seat (2026-12-16)

The person, in the session of the kit's seat-builder, which handed it here (the kit's D193, D318): "same corr moves on
triage+liaison for -registry and -compiler (make sure to keep repo-specific seat instructions and notes during these
merges)".

The liaison seat is renamed `correspondence` and takes triage's work; triage retires. One seat now holds the
repository's outside talk both ways: the consumers' inbox, and what the registry stands on. Both primings went into
`docs/seats/CORRESPONDENCE.md` whole, the liaison's notes into `docs/seats/CORRESPONDENCE_NOTES.md`, and triage's notes
stay as `docs/seats/TRIAGE_NOTES.md`.

Why: a consumer's symptom whose cause is upstream was a message from one seat to the other, and is now one case in one
context. Where the two roles disagreed, the liaison's rule stands: a fix for an upstream's change goes to the lead
past a bump's mechanical part, even when a consumer reported it. Rejected: keeping two seats.
