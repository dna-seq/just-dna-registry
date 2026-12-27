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

## D3 — an upstream minor is adopted only once its integration note is accounted for whole; the pm keeps that ledger (2026-12-21)

The person, in the pm's session, quoting what they had told just-module-creator: "Integration docs are your go-to item
when updating this library, adoption is not counted as complete untill the whole doc is accounted for, references
match upstream schemes and routers cover the new features. Update your prompts, retro-check previous ones downto 0.8,
backlog and build all the missing parts". Then: "This was for the module-creator, but applies to registry equaly. In
our case we need to track proxy feature parity, online/offline flavors of enricher paired to caches warmup and
proxying these requests, on top of wrapping enricher client properly. You own this duty and task lead with backlogs if
any are discovered".

Upstream's `docs/INTEGRATION_0_<minor>.md` (archived under `docs/history/` once the next minor is cut) is the checklist
for adopting a format minor. A registry minor that adopts one is done only when every item in that note is accounted
for: adopted, with code and test named; not applicable, with the reason; or decided against, where the decision is
recorded. The reference docs and the client must match upstream's schemas, and the routes must cover what the minor
adds. Four axes are this repository's own: the caching proxy serves every lane and producer upstream lists; each
enricher pass has an offline flavour, whose snapshot `warm-caches` provisions, and an online flavour, both reachable
through the proxy; and the enricher's entry points are called with every argument their signature takes that we can
fill. The pm owns this ledger, re-checks every note back to 0.8, and files what is missing on the roadmap for the lead
to build.

Why: an adoption was counted done when its suite went green on a map built from the release's code, and a minor's own
note to consumers was never read as a whole. Rejected: counting adoption by the correspondence seat's code map alone,
which stays the map of how; the note is the list of what.

## D4 — the registry writes an integration note for its own consumers (2026-12-21)

The person, in the pm's session, right after D3: "Frankly wee need to do integration docs for our packages too, for
the ones changing client contract or harboring upstream's even versions (feature releses since 0.10)".

A registry release that moves the client contract (a new or changed `RegistryClient` method, CLI command, response
field, status or refusal code) or that adopts one of upstream's even minors (their feature releases, from format 0.10)
ships `docs/INTEGRATION_<registry minor>.md`, written as upstream writes theirs: what a consumer
(`just-dna-lite`, `just-module-creator`, an author's script) must change, may now use, and can ignore. The
lead writes it at the cut, and it is part of the release. The pm reads it against the minor's scope under D3. Owed now,
for releases already out: 0.36 (format 0.10), 0.37 (the seqrepo methods), 0.39 (format 0.12, `lane_range`).

Why: our `**Client surface:**` line says whether a consumer's calls moved, never what the minor offers them or asks of
them, so a consumer adopting a registry minor reads our changelog whole. Upstream's notes are what made the D3 ledger
possible. Rejected: the changelog's client-surface line alone, which stays.

## D5 — adoption is built from upstream's draft note, before upstream publishes (2026-12-21)

The person, in the pm's session: "The integration doc is usually ready before the release is cut. So prelimintary
work in branches may and should take place before the upstream publishes. We've done this before with previews. Dig
transcripts as needed and materiallize patter into your prompts/duty. This is needed to save downtime on release, if
built is only started post-release, topmost projects (-lite, -creator) end up waiting for the sum of the times of all
downtream releases, which can be reduced this way".

Upstream opens `docs/INTEGRATION_0_<n>.md` with its `0.<n>` branch, as a draft that grows until the cut (0.12's opened
on 2026-12-10, ten days before PyPI; 0.13's on 2026-12-16). The pm reads the draft as soon as the branch opens and
again as it grows, keeps a preliminary D3 ledger for it, and sizes the registry minor that will adopt it from the
draft. The lead builds that minor on a registry branch against upstream's branch, tested through the correspondence
seat's probe (git pins or wheels outside any tracked file, as the 0.10 and 0.12 previews were run). Our own D4 note is
drafted on the same branch. When upstream publishes, what remains is the delta since the last read, the floors and the
lock, the suite and the cut.

Why: a registry release that starts building only once upstream is on PyPI adds its whole build time to the wait of
every project above it (`just-dna-lite`, `just-module-creator`), and their waits add up across the chain. Rejected:
starting at the publish, which 0.39 half did (sized six days into the draft, built after), and which this decision
replaces as the default.

## D6 — the correspondence seat watches upstream's draft note and hands the pm the preview; amends D5 (2026-12-21)

The person, in the pm's session, right after D5: "watching the integration doc emergence, communicationg on its
readiness and giving you the preview is liaisons/correspondence's".

D5 stands with one change of hands. The correspondence seat watches upstream's branches for a new or growing
`INTEGRATION_0_<n>.md`, says when it is ready to read, runs the preview probe, and hands the pm the preview: the note
at a named commit, and what the probe measured. The pm sizes the adopting minor and keeps the preliminary ledger from
that preview, and the lead builds from the pm's scope. Rejected: the pm watching upstream's branches itself, as D5
first put it.

## D7 — the registry's first integration note is a full baseline; amends D4 (2026-12-21)

The person, in the pm's session: "When lead builds first integration doc for registry, make it cover current featureset
of client and proxy we expose + what of enricher do we wrap".

The first note written under D4 (0.39's) is not only 0.39's delta. It states the whole surface a consumer meets today:
every `RegistryClient` method and `registry-client` command, every caching-proxy route (lanes, `/derived` passes,
`/drafts` sources, `/hint/*`, `/seqrepo`) with its offline and online flavour, and which enricher entry points the
registry wraps and which it does not. Later notes give the delta against it. Rejected: a delta-only first note, which
would leave a consumer to reconstruct the baseline from thirty releases of changelog.

## D8 — the integration pattern, producer and receiver; amends D4's timing (2026-12-21)

The person, to the kit's seat-builder, handed to this repository's seats the same day: "release produces integration
artifact, repo corr notifies downstream (who subscribed?) on preview / downstream takes preview and release
integration docs (liaison and pm/lead), builds the preview branch (on preview) which turns into adoption branch (on
release cut) and fullfils some repo parity/adoption goals that are tied to these upsteram repos. Ths has two parts:
producer and reciever. -compiler is producer, -registry is both, -creator /-lite are recievers of both -compiler and
-registry's".

As a receiver the registry already works so (D3, D5, D6). As a producer: our `docs/INTEGRATION_<minor>.md` is drafted
from the release branch's opening and complete when the last planned feature merges, before the review rounds, never
at the cut; correspondence sends it at a named commit to the subscribers its priming lists (`just-module-creator`,
`just-dna-lite`); their reports until the cut go through the pm's triage (blocks the cut, or the next minor); at the
publish the note gains a section "what changed since the preview" and the subscribers are told. This amends D4's "the
lead writes it at the cut". Rejected: a note written at the cut, which gives a consumer nothing to build its preview
branch on.

## D9 — production stores on HuggingFace, and the store is a read-only catalog a client can use without us (2026-12-22)

The person, in the pm's session: "We need hugging storage for prod. Afaik it was built from long ago but we need the
"registry offline" scenario. I.e. registry client pointed to a huggin url with some kind of manifest need to be able to
download latest versions of modules. Previous versions can be similar to sha comiits in git (history) if hugging
supports it. No upload ofc, read only catalog reac and download. This is to replace -lite legacy huggin system
entierly. I.e on first run, -lite downloads "starter" modules from registry (the ones from just-dna-seq space,
fetured), if catalog is down, it downloads same from hugging. Once built, I need prod to upload the modules there. Disk
copies can be then retired to save space, polygon remains on disk storage, but these levers (storage type and test/prod)
are not to be welded together".

Decided: production's artifact store moves from disk to a HuggingFace dataset repo (`HfStorage`, built in 0.4; neither
box runs on it today). The repo also carries an index the registry regenerates from its catalog, so a client given the
repo's URL lists modules, finds each one's latest version and downloads and verifies it with no registry running:
read-only, no publish. Every version stays its own folder, so history is a path; the commit that wrote it is recorded
too. `just-dna-lite` installs its starter modules from the registry and from the mirror when the registry is down,
which retires its legacy HuggingFace collection. The polygon stays on disk. Storage backend and mode stay two
independent settings: either mode runs on either backend, and nothing reads one to decide the other. Retiring
production's disk copies is a deletion, taken as its own step once the mirror has served. Rejected: history as git
revisions only (a client would need a checkout to reach an old version); a mirror written by a script beside the
server (it would drift from the catalog it copies); tying `hf` to `prod`.

Correction, 2026-12-23 (a fact, not a new call): just-dna-lite had already retired its legacy HuggingFace
collection (their RM21, 2026-12-20); its 19 defaults install from production at launch. So the mirror retires nothing
there: it is that install's fallback when the registry does not answer. Their correspondence, relayed 2026-12-22.

## D10 — a minor deploys at the first 03:00 CET after its desk item lands, never staggered; amends D1 (2026-12-23)

The person, in the pm's session, 2026-12-23 18:3x CET, of desk #956 (0.41.0), whose default the lead had set to
2026-12-25 03:00: "Sheduling is off. #956 should have been scheduled on 3:00 of 24th as automatic. 25th should have been
the date if desk item landed after 0:00".

D1's "the following night" means the first 03:00 CET after the desk item is filed. An item filed before midnight
deploys at 03:00 that coming night; one filed after midnight deploys at 03:00 the night after. Minors waiting at the
same time are not spread one per night: every desk item whose default falls on one night deploys that night, in version
order, each with its own operator steps from `UPGRADE.md`. The lead's queue of 12-24 (#949, 0.40.1), 12-25 (#956,
0.41.0) and 12-26 (#959, 0.42.0) was wrong for the second and third: all three were filed on 2026-12-23 before midnight
CET, so all three default to 2026-12-24 03:00. Rejected: one minor per night, which made the newest release wait two
extra nights for no stated reason.

## D11 — the upstream packages are pinned to one minor, spelled `~=` (2026-12-23)

The person, on the messenger, 2026-12-23, forwarded by october/bosun (654439850): "Also, pin exact compiler/enricher minor
version (~=) that matches that registry client contract".

`just-dna-format`, `just-dna-compiler` and `just-dna-enricher` are each declared as `~=X.Y.Z` in every extra: the minor the
registry and `registry-client` speak, from the patch we need on. The next minor comes only with a registry release that
adopts it. Published releases already carried the same range as a floor and a cap (`>=0.13.0,<0.14` in 0.42.0); from 0.43
the spelling says it in one term, and a new floor cannot be written with its cap left behind. Rejected: `==X.Y.Z`, which
would hold every install back from upstream's fixes until we release again.

## D12 — a date is an ETA, and a fact is checked again before it is posted (2026-12-24)

The person, on the desk, 2026-12-24. On #922: "Post ETA, not commitments, and yes recheck all facts before posting, as a
general rule." On #923: "any memories, facts and recordings related to live state can go stale any minute, with t1/2 about a
day in general; recheck before posting, when stating name 'as of check-datetime' instead of posting retractions and bare
'facts' without a validation timestamp. The check was correct, the check timing was late."

A release date given to another seat or a person is worded as an ETA, after a look at the deploy rules (D1, D10). A statement
about what a server does or holds is checked on that server just before it is posted, and says when it was checked. Rejected:
the narrower rules the lead proposed (dates against the deploy rule only, a probe before "live or not live" only), and promised
dates corrected afterwards, which cost three posts in 15 minutes on 2026-12-20.

## D13 — the starter set is the Generation-I ports, featured per module (2026-12-24)

The person, in the pm's session, 2026-12-24, after `just-dna-seq` was featured whole on production (20 modules): "feature
what matches the v1 port of just-dna-lite in spirit first, then we'll see".

The v1 port is the set just-dna-lite's `docs/V1_PARITY.md` lists as ported from Generation I: coronary, vo2max,
lipidmetabolism, longevitymap, thrombophilia, superhuman, cardio, cancer, pathogenic and pharmgkb (Gen-I's `just_drugs`),
all ten published in `just-dna-seq`. Those ten are the featured set; the other ten modules of that namespace are not.
Featuring has been per namespace since 0.4, so it cannot say this: a module gets its own featured flag, set and cleared by
the admin CLI, read by the listing, `?group=featured` and the store's `index.json` (D9 item 4). The namespace flag stays
featured until the module flags are set, so the starter set never reads empty meanwhile. "Then we'll see" leaves the set
open to change. Rejected: moving the other ten to another namespace, which a rename makes an alias for good and which
spends their names for a listing choice; leaving the namespace featured, which is not what was asked.

## D14 — production's HuggingFace store writes with the key it already holds; amends D9 (2026-12-25)

The person, in the pm's session, 2026-12-25, of desk #988 (a public `just-dna-seq/registry` dataset, and a new key that
writes to it alone, through a move script): "what is this manual labor? hf cli is already invented", then "question not
understood. Token is in .env since forever".

Production uses the HuggingFace key already in its settings for the store, and the folder is made by command, so the
store's move needs no step of the person's. Rejected: a new fine-grained key for that folder alone (desk #988's option 1),
which would narrow what a leaked production key reaches, at the cost of a browser step and a key more to keep; and making the
folder in the browser, which a command does.

## D15 — 0.44 moves both servers at once, not at 03:00 CET; amends D10 for this move (2026-12-26)

The person, 2026-12-26 at 00:00 CET, in the pm's session, after asking whether production ran format 0.14 (it ran 0.43.8 on
0.13.1): "move both now". That is desk #1315's option 1 (the polygon first, then production once it is right, each with its
sweep) taken three hours early, relayed to #1315 as the answer. D10's 03:00 slot exists so a move lands while nobody is
using the boxes; the person chose the shorter refusal window for 0.44 clients over that. Rejected: waiting for 03:00 as D10
would have it. D10 stands for later minors.

## D16 — a minor deploys right after it is published, not at 03:00 CET; amends D1 and D10 (2026-12-26)

The person, 2026-12-26 shortly after 00:00 CET, in the pm's session, after D15: "Remove rule to defer deployment til 3AM,
deploy right after build is published. Night upgrade makes sense load-wise, but it stalls downstream from publishin modules
with new version".

A registry minor is deployed to both boxes, polygon first and production once the polygon is right, each with the release's
catalog sweep (`docs/UPGRADE.md`), as soon as PyPI serves it, as a patch already is (D1). The 03:00 CET slot (D1, D10) is
gone, and with it the desk item due 02:59 that existed only to offer a hold before that slot (the pm's reading: with no wait
there is no window to hold in; the release post says the move). D10's other half stands: minors waiting together all go,
in version order, never one a night. A major stays the person's. Why: subscribers cannot publish modules on a new format
until the registry serves it, so a night's wait stalls them; the night's lighter load was the rejected alternative.

## D17 — production moves to 0.45 at once, just-dna-lite's wait declined (2026-12-27)

The person, 2026-12-27 at 20:46 CET, on desk #1379: "2", the option "move production as soon as the test server has proved right, probably
this night". just-dna-lite had asked production to stay on 0.44 until its 0.3.28, or 5 January, because its public 0.3.27 reads
format 0.14 only. The cost was in the question and is accepted: an installed 0.3.27 gets no modules from the server until its owner installs
0.3.28. Rejected: that hold, which would have kept authors on the new version from publishing for up to nine days. D16 stands as written, with no
exception for an app that is behind.
