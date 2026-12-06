# Lead — notes

The lead seat's working state, rewritten to the present before a reset (`docs/seats/LEAD.md`, "Before a reset").

## Now

**Standing, daily, first turn of the day: every open desk question of this seat is re-checked against the live state**
(the person, 2026-11-14, on #218: "blocked items are to be checked for staleness daily"). List them with
`gh issue list -R fogbank-isles/desk --state open --limit 200 --json number,title,body --jq '.[] | select(.body | contains("from:just-dna-registry/lead")) | "#\(.number) \(.title)"'`,
read each fact it states where it lives (the polygon or production catalog over REST, PyPI via `versions.py`, the
repo). Still true as written: an `**Update:**` line. A fact or an option moved: file it again on today's facts (ask-desk) and withdraw the old one as `moot: superseded by #N` (desk rule B22, kit v0.1.209); an Update that brings new options leaves the card showing the old ones, which is what #218 did. #218 sat a week saying "12 held" while 8 had been published on
11-07, three hours before my own update telling the person to publish nothing: that update was written from the
replay's result, never from the catalog. **Read the live state before posting any desk update.**
Open after the 2026-11-14 check: #318 (the 4 polygon modules still held; refiled from #218, withdrawn as superseded), #331 (publish 0.32.0; #321 answered 1, "minor of registry is a lead decision, only major needs my yes"); #330 (faster online upgrade for prod's 3 ClinVar panels; default: measure and report after 0.32.0); #318 withdrawn (instructions in chat); #201 withdrawn; #216, #263 withdrawn; #294 withdrawn (0.31.1 on PyPI 16:53Z, tagged v0.31.1).

Seated 2026-11-04 (first seating). The seat-builder's first work, as it stands:

1. **Retire the old triage waker**: done, 7ff1398, after triage reported its watcher fired.
2. **Id scripts stay** (`.claude/triage-state.py`, `.claude/triage-archive.py`); moving to the kit's
   `classes/triage/` is a later roadmap call, not filed yet.
3. **Seats pointer in CLAUDE.md**: done, ad1b570.
4. **Trust register** (`docs/TRUST.md`): **waits until 2027-02-04**, the person, 2026-11-04: "no trust registry
   here yet, ask me in 3 months". On that date ask once again whether to start one (the server holds
   publishers' API keys and an HF write token).
5. **Working tree**: `uv.lock` is no longer dirty (clean on 2026-11-04 at punch-in). `docs/DREAMS.md` was committed by
   the pm on the person's word (daeab95); closed.
6. **Kit pin**: this seat moves it; nothing waiting.

Avatar set (the admin's bowerbird).

## Plan, in order

The 0.27.x patches, all unattended, each in its own worktree, on a maintenance branch from `v0.27.0`
(main's [Unreleased] already holds minor material, `merge_accounts`), in this order:

1. C7: **done**, 1beb158 on `release-0.27.x` (from `v0.27.0`), merged into main 8a04cb1. How patches land:
   on `release-0.27.x` first, then that branch merged into main; changelog `## [0.27.1] — unreleased` under
   main's [Unreleased]. Tests in a worktree run with `--basetemp` under `/data/just-dna-cache/`, not `/tmp`
   (a 32 GB tmpfs that ran out of inodes on 2026-11-04, 780k of them in kept pytest runs).
   H2 (httpx2 and httpcore2 loggers quiet): done, 015d3d0 on `release-0.27.x`, merged 087ce89.
2. C4: **done**, a96e8ac on `release-0.27.x`, merged into main.
2b. C16: **done** on `release-0.27.x`, merged into main.
3. C9: **done** on `release-0.27.x`, merged into main.
4. C8's patch half: **done** on `release-0.27.x`, merged into main.
5. The four small corrections: **all done** (subtitle 240, C6, C11, C12). (`gather_pmids` over every citing table).
6. C1 and C2 **done** (C2 narrowed: the bundle stays filled).
7. C5 + C13 + C15, reading what upstream made public.

**0.27.1 is prepared** (2026-11-05): version + lock (release-0.27.x, merged into main 33bee26), changelog
dated, docs/UPGRADE.md 0.27.1 note, dists built in `/data/sources/just-dna-registry.wt/relprep/dist/`
(wheel carries the console). Full suite on the branch: 596 passed. **Published** by the person 2026-11-06 (desk #202 answered);
PyPI files match the local build; the lead tagged `v0.27.1` (0d001b8) and pushed it. Deploys stay theirs. C5 + C13 + C15 move to 0.27.2.

The 0.28 minor (pm's scope, waits on format 0.8): the rename, C8's fields half, C10, the column-release
item (C3 folded in), the rest of the pm's list. C14 canceled (both proxies gzip, checked 2026-11-04).
After 0.28: the variant-level catalog with a gene facet; design first.

Kit pin at v0.1.137 (2026-11-06). The kit's liaison role now takes an in-house release's mechanical half; here the
priming keeps a format **minor** the lead's (a coordinated cut), so that covers patches only (the liaison's concern,
2026-11-06; which way the priming says it is the person's). On main (shared clone) commit by path: `git commit --only -- <paths>` (kit #286).

**Pushes are the lead's** (LEAD.md grant, "all pushes"): push main and `release-0.27.x` after each landed block,
peers' commits included. Holding them for desk #193 was wrong (the person, 2026-11-05: "why noone pushes?");
pushed c83164d. There is no trunk watcher; the lead pushes at the end of each block instead.

**Waiting on the person**: `longevity-loci/liaison` (and `longevity-loci/triage`, per the kit's rule) into
`[seat.triage] wake_from` in `.blueprints.toml`; the auto-mode classifier refused the edit (Self-Modification). `blocked: desk #201` (filed 2026-11-05, default: no change).

**0.28 pre-build** (the person via pm, 2026-11-05: "0.8 is delayed ... pre-build on top of that"): building
on branch `0.28` (worktree `/data/sources/just-dna-registry.wt/0.28`, pushed), three tiers from upstream's 0.8
at rev 5b1b73b8 by git source in pyproject (removed and floored `>=0.8.0` before merge; move the rev when the
compiler's lead says §2 changed). Not merged, not shipped before the floors are on PyPI.
Baseline on 0.8: 5 failed / 587 passed. Done: M2 (be1d6db), `clinvar_gkm_cache` + the C7 guard over every lane
(634038c), M8 (59ddcd9, 2d06f57), M9 (c1706e3), M4 (158e239), M10 (84d4a6c); main merged in (71bf1a7).
Rev moved to a4a401e7 (46603de); RM384 tie-back (7a275a4); M13 test (bd7fe67); C10/M14 (9f4e114); C17
(276df93); C8 minor half (af18b2e). **PGS leg on** (ffe263d, the liaison's design; no UPSTREAMS row, since the ledger charges /hint only).
At upstream's release candidate c90e6d98 (049e036), main merged in (c949f91), polars 2.1.0 (0c23598): full
suite 621 passed. duckdb 2 waits for upstream's RM344 (roadmap 3d4d850).
**Upstream cut 0.8.0** (edf2661c, 2026-11-05; PyPI and tags are their maintainer's): 0.28 is on it with floors
`>=0.8.0` (4579fea), full suite 621 passed. **0.8.0 on PyPI** (all three, 2026-11-05): git source out, relocked from
PyPI (c809c09), full suite on the published wheels 621 passed, 10 skipped. 0.28 depends on nothing unpublished now.
**M12 done** (cfba29b, 68aed3d; full suite 639 passed). **0.28.0 is cut** (2026-11-06): the whole list built, the ClinVar-tier facet last (fef4ba1); version + lock c5a7840;
release-head suite 687 passed; main fast-forwarded to it and pushed. Dists in `/data/sources/just-dna-registry.wt/0.28/dist/`.
**Published** by the person 2026-11-06 (desk #215 answered); PyPI files match the local build; `v0.28.0` tagged (c5a7840) and pushed.
**Waits on the person: deploying both boxes**, per docs/UPGRADE.md 0.28 (Ensembl pull first); the boxes serve 0.27 until then.
The `?gene=`/`?category=` scoping fix is on main (c551799), 0.28.1 material.
**0.28.1 published and tagged** (efa6055). Replay on the polygon reproduced the sweep exactly (34 same, 12 refused); the 12 are on desk #218 (publish 8 = moved insertions dbSNP confirms + respellings; hold 4 lost_allele for upstream RM400). Upstream: S132 answered (819553ea), S133 filed (timeouts/batching). Real-HF revert: desk #216 (default skip).
**0.28.2 published and tagged** (2026-11-07, v0.28.2 on b5b0043; desk #219 answered "published"): gzipped run backups, terse sweep, `prune-runs` + auto-prune (REGISTRY_RUN_KEEP=2), `--jobs`. Open: the sweep runs with upstream retry defaults (Ensembl 3) while the server exports http_retry_attempts=5; left as is.

**0.28.3 published and tagged** (v0.28.3 on 43bd40b). **0.28.4 cutting** (2026-11-07, the person: "yes, add REGISTRY_LOG_FILE"): the server writes a rotating log file of its own; the polygon answered 502 with no log to read. Folded in on the person's word ("make this thing track proxy drafts ... --proxy ... exclude flag"): `lane_readers` tags, `warm-caches --proxy` / `--exclude`. **OpenTargets waits on upstream** (the person: "wait for upstream to tidy up opentargets part"): their RM408 gives the lane a pull route (published, uncut); nothing here reads it, and drop-caches asks --force only because it is build-only today. Revisit when RM408 is on PyPI. The polygon's 502 was a full disk. Then: deploy, set REGISTRY_LOG_FILE there, `replay-upgrade --online` (desk #218).

**0.28.4 built, not published** (2026-11-07 22:00; suite 847 passed, dists from bda2bbf; tag v0.28.4 on bda2bbf once it is on PyPI). **0.28.5 under way on main, unattended, desk #232's default** (publish 0.28.4 as built, fix in 0.28.5): 76aac02 makes `GET /caches` carry `readers` and `read_here = bool(readers)`; `[Unreleased]` in the changelog, version not stamped (stamp at the cut, with the full suite). If #232 comes back "hold", fold it into 0.28.4 by restamping that cut instead. **RM404 stays in upstream 0.9** (their pm, 2026-11-07: no new public parameter on their main, additive or not), so `_UNSHARED_EGRESS` keeps online modules serial under `--jobs` until we adopt 0.9.

**0.28.4 published and tagged** (v0.28.4 on bda2bbf, 2026-11-09; desk #232 withdrawn as moot). **0.28.5 stamped** (19ac3b9), full suite running; then build, push, report. Two upstream items wait on an enricher floor, neither on a date: **RM420** (re-pull a present pulled lane when the hub has a newer release) reaches us only if `warm-caches` hands present pullable lanes to `prepare_caches` (today: absent + `lanes_to_repull`), so that change goes in the release whose floor carries RM420 (ledger 0c33e83). **RM418** (one NCBI gate per process) retires the `verify_rsids` half of `_UNSHARED_EGRESS` once the floor carries it (ledger fbadc0e, with its probe).
**0.28.5 published and tagged** (v0.28.5 on 19ac3b9, 2026-11-10; PyPI files match; desk #244 withdrawn as moot).
**0.28.6 under way** (2026-11-10, the person: ".8.3 in pypi"; "dm me in zulip on 28.6"): floors `>=0.8.3`, RM418
(the `verify_rsids` half of `_UNSHARED_EGRESS` gone), RM420 (`warm-caches --apply` hands selected present pulled
lanes to `prepare_caches`), OpenTargets' drop sentence (RM408). Then full suite, stamp, build, and **DM the person
on Zulip** when the dists are in `dist/` and ready for `uv publish`. The OpenTargets wait is closed: RM408 is on PyPI.
**0.28.6 built** (2026-11-10 23:11, release head e73fe8a, pushed; full suite 851 passed + the one RM423 test
fixed in c996abf, its files rerun 119 passed). Also in it, on the person's word ("I ned partial/build artifacts
cleanup in ..6 now"): `drop-caches` lists partial lanes and `--leftovers` removes build staging (961671b).
**Published and tagged** (v0.28.6 on e73fe8a, 2026-11-11; PyPI files match the local build). Found while fixing the RM423 test: a forged closure with the
correct binding publishes (the docs overclaimed; corrected); an upstream ask for a signed closure is the
liaison's call. **0.29.0 built** (2026-11-11 00:59, release head 58d6a05 on main, pushed; full suite on the branch 862 passed + the overlay fix 4b0c083, its tests and the rename's rerun at the head, 81 passed). **Published and tagged** (v0.29.0 on 58d6a05, 2026-11-11; PyPI files match). Triage told (S28's follow-up); worktree `.wt/0.29` unlocked; branch `0.29` (merged) stays until the worktree is removed (the person's), then `git branch -d 0.29`. Was: **0.29 under way** on branch `0.29` (worktree `/data/sources/just-dna-registry.wt/0.29`, locked):
the namespace rename, the person's "1a 2a 3a"; plan e68d89a; built and reviewed (an Opus "what did I miss"
pass found 11 gaps, all addressed); uncommitted on the branch at 23:15. Left: commit, the full suite, the
plan's Facts corrected, and the console banner (needs Node). Worktree tests need
`JUST_DNA_PIPELINES_CACHE_DIR=/data/just-dna-cache`.
**0.29.1 built** (release head e70207a; full suite 872 passed, 1 skipped; dists in `dist/`); **published and tagged** (v0.29.1 on e70207a, 2026-11-11; PyPI wheel's per-file hashes match a rebuild at e70207a). 0.30 started on branch `0.30` (worktree `.wt/0.30`, locked). Was: **0.29.1 waits on upstream's GWAS fix** (the person, 2026-11-11: "rebuild once gwas fix drops in"). RM428
(their triage, from module-creator's S143): enricher 0.8.3 asks GWAS Catalog v2 `/associations` for `size=1000`,
which answers 400 above 500, so the GWAS pass returns nothing in every installable release. `after: the release
carrying RM428 is on PyPI`; then floor the enricher there, relock, full suite, build, DM the person. The liaison is
asked to say when it lands. Check (run 2026-11-11 on the installed enricher: `1000`; a value of 500 or less is the
prompt to read the release, not proof):
`uv run python -c "import just_dna_enricher.gwas as g; print(g._PAGE_SIZE)"` and
`curl -s https://pypi.org/pypi/just-dna-enricher/json | python3 -c "import json,sys; print(json.load(sys.stdin)['info']['version'])"`.
**0.30, the caching proxy made lane-level** (the person, 2026-11-11: "we have a goddamn CACHING PROXY feature, not
a transit. Make sure to have some proper requerements and tests on coverage", to the pm; "Add override" for
AlphaGenome's live API). `blocked: the pm's requirements` (forwarded in `#just-dna-registry > caching-proxy`,
639328432). Found: the proxy is per pass, so 13 of 14 fact tables and four held lanes (opentargets,
alphagenome_avi, drug_labels, mane) have no route; the person dropped alphagenome_avi for size and expected it
proxied, and it is readable remotely (per-chromosome parquet on the hub). Draft: keyed lookups per lane from
the local snapshot or the published repo; a guard over CACHE_LANES and _FACT_TABLES; the live expression pass
behind `REGISTRY_PROXY_ALPHAGENOME`; upstream asked for keyed remote readers where a lane lacks one.
Requirements filed by the pm (5a09830, 0a7cfc3). The person on licences (via the pm): "simply: don't serve
forbidden, serve what allows redistribution", then corrected: "Serving = proxying to full snapsot. Any subslice =
derivative work" (594e618 reverses 0a7cfc3). Every held lane answers keyed lookups whatever its terms; `/hint`,
`/drafts`, `.../derived` stay; no unkeyed or enumerating query over a lane whose terms refuse redistribution or
are unestablished, and a per-request bound on keys and rows; a lane neither held nor published is exempt. Publishing a module enriched against pubmind is not serving (the person: "We do not vet modules for
abuse/violating terms, authors liability"); alphagenome_avi is the default ("alphag - default"). First measurement: which lane readers open a local path only (the liaison's upstream ask).
**0.30 build plan** (branch `0.30`, worktree `.wt/0.30`, locked; guards c131a33, red on purpose):
1. Producers: `POST .../derived` gains `passes=` (upstream `DerivedProducer.command` values, `422 unknown_pass`) and
   `offline` (`/hint`'s tiers: offline free, online needs a token and charges `PaceLedger` before the run, estimated
   from the spec). Per pass: `download=False`, configured caches, `mode=settings.enrich_mode`, one `try` each with the
   `*Unavailable` arm first, a per-pass outcome in check.json (`ran | skipped | unavailable | not_requested`), paths
   scrubbed. Order: enrich, gwas, opentargets enrich, assertions, frequencies, gene-metrics, dosage, gene-validity,
   ld-pairs, literature. New `UPSTREAMS`: gwas_catalog, clingen, gencc. Commits: (a) snapshot passes opentargets
   enrich, assertions, gene-metrics; (b) keyless live passes + frequencies behind REGISTRY_HINT_ALLOW_GNOMAD;
   (c) expression on its own route behind REGISTRY_PROXY_ALPHAGENOME (until then EXEMPT_PRODUCERS names the setting).
2. Lanes: keyed lookup route per the subagent's measurement (which readers take a remote path); exempt with a
   checkable reason where upstream needs a new reader (the liaison files it).
3. AST guard (unavailability subclass first) must cover `services/passes.py`. Client surface line: `derived` moves.
Progress 2026-11-11: blocks (a) 6c118ff and (b) 66ae788 on `0.30` (10 of 11 passes; only alphagenome expression left).
Lane measurement: no lane reads remotely through upstream as shipped; upstream RM430 (asks 1-3, unblockers), RM431
(asks 5-8), S146's item (ask 4) filed by the liaison. Lanes exempt with those RM numbers as checkable reasons until shipped,
except where our own keyed duckdb/polars read over `hf://` works (measured: clinvar, constraint, cpic, alphagenome_avi by position).
Built on `0.30` (pushed): passes (a) 6c118ff, (b) 66ae788, (c) 7420586; lanes aa05740 (generic polars keyed read, local or
hf:// remote, bounded). Both guards green. Left: GET /caches per-lane `proxied` (req 5) + lane_readers/warm-caches tags,
registry-client commands, docs: all done (8fde925, a73f8a8, f2ed121). **0.30.0 built** (release head 5a8c0d3 on main, pushed; full suite 888 passed, its 2 failures fixed in 015b7c6 and
rerun; dists in `dist/`). DM'd; desk #262 (publish, default: waits). Tag `v0.30.0` on 5a8c0d3 once on PyPI, then
unlock `.wt/0.30`.
**0.30.0 published and tagged** (v0.30.0 on 5a8c0d3, 2026-11-12; PyPI files match; desks #262, #267 withdrawn: production
serves 0.30.0). On main since (0.30.1 material): dac4ccf (proxy passes follow the caller's offline, not enrich_offline;
uv-build bounded <0.13). **Prod upgrade sweep (read from the public catalog; runs need a site-admin token)**: 19 of 24
modules on compiler 0.8.4; 5 held `needs_online` (indels): blood_groups (7 subjects), pharmgkb (154), cardio (57,696),
cancer (70,658), pathogenic (308,990). **Hold all five re-derivations until the enricher carries RM438** (the liaison, 2026-11-12: RM438 corrects the rsID
back-fill at a position two rsIDs share; 0 such rows in published tables, but these five were never re-derived; RM438 is
open, maybe 0.8.5). Local online scratch runs: blood_groups and pharmgkb hold only for drift, both
safe to accept (checked against the 0.8 Ensembl snapshot). **cardio measured online (enricher 0.8.4, this machine):
6.9 h, refused rederive_drift_needs_reading**: 7,806 of 57,695 subjects changed (5,712 gained_allele, 2,082 gained_rsid:
both quiet), 8 lost_allele, 4 moved, and 283 undecided (respelled vs moved, indels with no VRS id); so cancer (70k) and
pathogenic (309k) are ~8 h and ~37 h online, and ~300+ undecided lines each to read. RM438/0.8.5 is being cut now.
**Pending on the person (2026-11-12)**: yes/no on the seat-builder's handoff (L136 pypi reader rule in LEAD.md, `pypi`
watcher and `on_publish.sweep` in .blueprints.toml; dry run clean: 6 branches matched, all in worktrees, none go);
builder told it waits; desk #272 (default: no change). Quota pause lifted (the window reset to 79%; the maintainer:
deferring on a stale 95% was wrong). cardio online measurement still running detached (scratchpad cardio-online.log).
**0.30.1 built** (2026-11-13, release head 118e4ef on main, pushed; floors 0.8.5; the re-derivation discriminator,
converging on verification.json's producer; proxy passes follow the caller). Full suite 904 passed; the one failure
(upgrade/apply/jobs, `database is locked` under load) passed alone. Dists in `dist/`; DM'd. Tag `v0.30.1` on 118e4ef
after PyPI (the pypi watcher says so). Then the person's prod run: `upgrade --dry-run` (the five flagged), `--apply`,
`--apply --online` for the indel ones. 0.31 complete on its branch (d0e3b12); stamp after 0.30.1 is out.
**0.30.1 published and tagged** (v0.30.1 on 118e4ef). **0.31.0 built** (2026-11-13, release head 0f2d3ab on main,
pushed; the variant-level catalog; floors upstream 0.8.6 for RM440's dropped-rsID log line before the five re-derive).
Full suite 906 passed, 0 failed. Dists in `dist/`; DM'd with `project-claims --all` as the one operator step.
Tag `v0.31.0` on 0f2d3ab after PyPI. Worktree `.wt/0.31` unlocked; branch `0.31` merged.
**0.31.0 published and tagged** (v0.31.0 on 0f2d3ab). Prod ran `project-claims`: 24 projected. Prod's first
`upgrade --apply --online` held blood_groups and pharmgkb on drift and discarded the re-derivation (0.31.0 kept it
in a temp dir), and Ctrl-C could not stop the pool; the person killed it. The line I gave was wrong (memory:
operator-commands-state-the-outcome). **0.31.1 built** (2026-11-13, release head 6e91333 on main, pushed): a
re-derivation publishes and reports `drift to read: N`; `--withhold-rederive` keeps the result under `held/` and
`--accept-drift` publishes it with no egress; stale on a toolchain change; a second Ctrl-C exits. Full suite 910
passed, 1 failed (`.env.template` lacked REGISTRY_HELD_DIR; fixed in 6e91333, startup tests green). Dists in `dist/`;
DM'd with per-module outcomes. Tag `v0.31.1` on 6e91333 after PyPI. Worktree `.wt/0.31.1` unlocked. Branches `0.31`
and `0.31.1` go with `git branch -d` once the person removes their worktrees. Then the person's prod run (quiet
window): deploy, `upgrade --dry-run`, `upgrade --apply --online` (the five re-derive and publish; cardio ~7 h).
0.31.1 publish is on desk #294 (default: stays unpublished). **0.32 built on branch `0.32`** (worktree `.wt/0.32`,
locked; 2026-11-13, unattended): 71fe04f (`<held>` scrub label), 5e55a19 S29 lane terms (`terms` + `unpublished` from
CACHE_LANES), c353fc9 S30 `proxy_live_legs` on /caches (one table `passes.OPERATOR_GATED_LEGS`), 724c103 S31
`member_of`/`orgs` on whoami+register. Not stamped. Full suite 2026-11-13: 917 passed, 1 failed (test_jwt's exact whoami shape), fixed in b558474; green. Then added (2026-11-14): a9d4134 `GET /upgrade/status` (the person: "build a proper endpoint to see the held numbers"; sweep verdicts from sweep.json + the compiler-stamp gap, all counts and coverage served), ce1f2fe S32 (key folding, `matched`, haplotype names, projector 2: after deploy run `registry project-claims`), e4ece6e lint, 945c0d2 S33 (curated counts only outside reviewers, OUTSIDE_REVIEWER held equal to effective_role). Full suite at e4ece6e: 931 passed, 10 skipped (2026-11-14). Final run at 945c0d2 (2026-11-15): 932 passed, 1 failed, 10 skipped: test_client_sdk's curated test had the owner highlight their own review, which S33 rightly excludes; fixed in 9ffff9a (an outsider reviews), test_client_sdk + test_reviews 51 passed. Both servers show 0 curated today, so S33 moves no live count. `0.32-upstream-public` merged 0.32 at 9ffff9a (66f584d, changelog conflict: both entries kept); its full suite 2026-11-15: 935 passed, 10 skipped, which also covers 0.32's tip. Its cut question (0.32.1 for C13, or 0.33 with C15) goes on the desk once #321 is answered. **Next branch `0.32-upstream-public`** (worktree `.wt/upstream-public`, locked, from 0.32 e4ece6e): 612b059 C13 (subject ceiling = upstream collect_subjects, study proxies counted: a fix, patch-sized), b2ed6db C15 (`approx_mb`/`provision_lanes`/`provision_mb` on /caches: minor-sized). Rides after 0.32 (0.32.1 for C13 alone, or 0.33 with C15); targeted tests green, no full suite yet. C5 waits on upstream (asked the liaison for a `lane_status(locations=)` filing). Desk #201 withdrawn (wake edit went through, 5dcf81d). Cut as minor
waits on desk #321 (default: unmerged, unstamped). Console bundle rebuilt with Node from PyPI:
`uv run --isolated --no-project --with nodejs-wheel-binaries python -c "import nodejs_wheel,os;print(os.path.dirname(nodejs_wheel.__file__))"`
gives the dir; PATH=<dir>/bin, and npm is `node <dir>/lib/node_modules/npm/bin/npm-cli.js` (bin/npm fails).
**Variant-level catalog (0.31 candidate)**: survey + draft design in the roadmap (5a6e340); five shaping questions on
desk #263 (defaults recommended, build proceeds under them); the critic's review is folded into the roadmap
(89b44ee: 10 corrections; defaults 2 and 3 changed to latest-only and same-DB, desk #263 updated). Next: build on a
`0.31` branch/worktree under those defaults; first block the projection table + publish hook + projector version: **done** on branch `0.31` (worktree `.wt/0.31`,
locked; 77eae3e). Next blocks: (2) `registry project-claims [--missing|--all]` backfill as a maintenance run reading
parquets via `_storage()`, latest first; reproject on yank/unyank; (3) routes `GET /variants?key=` (aliases, visibility
rules, conflict marker oriented by allele + counts by reason), `GET /genes/{symbol}/claims`, `?pgs_id=` on /modules,
rate bucket, client methods + parity; (4) docs, changelog, full suite, cut 0.31.0. Production answered 502 from
06:18 UTC 2026-11-11 (polygon fine); DM'd the person marked urgent.
**Next**: after 0.28, the variant-level catalog with a gene facet, design first (roadmap).
**Full 0.28, no lean cut** (the person, 2026-11-06: "Keep full 0.28"; roadmap): the release waits for the whole list.
**M12 is unblocked** (RM381 shipped in the cut): the upgrade sweep re-enriches with `rederive`, online for
indels, so it needs an online setting and an egress budget for the run; then UPGRADE.md's 0.28 procedure
(Ensembl pull, deploy, `upgrade --dry-run`, `--apply`; a chr-prefixed module's content_signature moves, RM363)
and CLAUDE.md's floor reasons.
**Next on 0.28: the handle rename** (roadmap, decided 2026-11-04). It amends `owner` on every stored manifest the
account published and reserves the old handle as an alias: one-way on production data, so it starts with a
written plan and a "what did I miss" review pass (memory: dogfood plans before immutable decisions), then the
build: route + client method + parity row, admin route beside merge-accounts, CLI, tests. Then publish
recovery, the `.env` item, M5, M7, C3, /stats. M3/M12 at the cut. Next: M11 check,
then the rest of the 0.28 list. M3/M12 wait for the cut (rederive online, after RM381, per upstream).
**Tests in a worktree need `JUST_DNA_PIPELINES_CACHE_DIR=/data/just-dna-cache`**: the `.env` lives only in the
main checkout, and without it `test_no_filesystem_path_reaches_the_wire` sees no provisioned lane.

**Plan watcher** (the kit builder's note, 2026-11-05): `[seat.lead.watch.plan]` needs `## <ID> — <title>` items
with a `**State:**` line; our ROADMAP is bullets under version headings, so `plan-watch.py --once` reads no item.
`waits until 2026-11-12`: decide then whether to convert the roadmap (a pm-scope restructure) or keep the
notes' plan list. Adding the watcher also edits `.blueprints.toml`, which auto mode refused once (desk #201).

Standing from memory: the registry tokens leaked 2026-10-08 still need rotating (the person's act).

**0.32.0 built** (2026-11-15, merged to main at e2e172b, pushed; dists in `dist/`). Contents: 0.32 (S29-S33, upgrade
status) plus C13/C15 folded in (one deploy), enricher 0.8.7 adopted on the person's word (5576bf0; text only), the pm's
verified-only `curated` (52ebf93), and `current` with no sweep verdict documented as nothing-found-yet (5f4211a). Final
full suite 936 passed. Pre-release run before those: one guard failed on 0.8.7's private `RsidRecovery._overlapping`,
fixed in 7198f1f. DM'd the publish command and deploy steps; desk #331. Tag `v0.32.0` on e2e172b after PyPI. Worktrees
`.wt/0.32` and `.wt/upstream-public` unlocked; branches `0.32` and `0.32-upstream-public` go with `git branch -d` once
their worktrees are removed. **Minor releases are the lead's call from 2026-11-15** (desk #321); only a major asks.
**Upgrade backlog, measured 2026-11-15 from the public catalog** (scratchpad census-*.jsonl): prod 5 (blood_groups,
pharmgkb, cardio, cancer, pathogenic; all compiler 0.7.0, tables written by 0.7.0, `no_source_release`), the other 19
written by 0.8.4 with no reason; polygon 4 (the held ones), 44 others none. Enricher 0.8.7 adds nothing (same counts
at 0.8.6). Latent: `rederive_converged` compares at full-version grain, so an enricher patch reopens any module with a
residual reason; zero today, a 0.32.1 candidate.

**0.32.1 on branch `0.32.1`** (worktree `.wt/0.32.1`, locked; from main ba291c2, 2026-11-16; unstamped): af64c37 lane
lookups match chrom/start as pairs (the compiler pm's probe: 13 positions, 22 rows), unequal lengths unchanged; the
reference says a held lane scans whole on a position-less key (Ensembl by id, 21.5 s), only remote refuses. I first
told the pm local scans would be bounded and corrected it (id is Ensembl's rsID column). `rederive_converged` grain:
asked the liaison to file upstream for a derivation stamp (no workaround here): filed as S156, taken into upstream RM441, now proposed for 0.10 (a per-table value beside CACHE_LANES in the enricher); compare-to-installed stays until then. Polygon ClinPGx copy is stale (pre-RM420
pull, RM445): after the 0.32.0 deploy, `registry --mode test drop-caches clinpgx` then `warm-caches`, not warm-caches
alone. 0.32.0 is on PyPI (2026-11-16 15:36Z), tagged v0.32.0 and pushed; desk #331 withdrawn. **0.32.1 waits for enricher 0.8.8 (RM445) on PyPI** so the lane fix and the stale-pull repair ship as one deploy (the person: "upgrade times are killing me"); then stamp, floor `>=0.8.8`, `uv lock`, full suite, merge, build, DM. Upgrade instructions re-sent 2026-11-16 as one batch per box (the person: "I would prefer batch"; RUN_KEEP=2 keeps only the newest two changing runs revertible): drop/warm, project-claims, a dry run, then one `upgrade --apply --online` last.

**Desk #330 done (2026-11-16, default applied, withdrawn with numbers)**: the online cost is verify_ref, one remote seqrepo read per row (0.34 s), not placement; indels are 45-58% of rows. Cardio online with verify_ref off: 3.4 h vs 6.9 h, identical drift (scratchpad indels/cardio-noref.log). Prod batch est. ~37 h with, ~18 h without. New desk question (switch verify_ref off for prod's run via REGISTRY_ENRICH_VERIFY_REF=false; default keep) filed 21:07Z but its post run queued 20 min (kit #522; `gh run cancel` refused by auto mode), then posted as **#350**. Upstream S157 answered: `enrich(sequences=SequenceProxy)` in their 0.9 (RM404), offline/GRCh38 lane RM385 in 0.10.

**Deploy night 2026-11-17 (the person at the boxes)**: both on 0.32.0. Both share one cache dir: RM445 check showed prod ensembl/civic/clinvar_gkm + 6 proxy lanes PRE-RM420; all re-pulled (drop+warm), check now all ok/built here. project-claims on both (prod 24, polygon 48; the polygon one ran without --mode test, harmless). Polygon upgrade done: 6 republished, upgrade-status held 0 / current 48. Prod batch running in tmux since ~01:30 CET (blood_groups, pharmgkb done by 02:40; cardio, cancer, pathogenic running); whether it runs with verify_ref off is unknown: read it off the successors' verification (reference_allele skipped not_requested vs ran) and relay to desk #350 as the person's answer. **Corrected 2026-11-18: the check was OFF** (the person ran with REGISTRY_ENRICH_VERIFY_REF=false, option 2; 12.5 h vs 18 estimated). My 03:45Z reading was wrong: pharmgkb 1.0.1's reference_allele line was carried from 2026-09-26 (enricher 0.7.2); blood_groups 0.1.1's fresh not_requested was the switch. **Lesson: read a verification check's `checked_at`/`producer`, never its presence.** #350: answer relayed and the withdrawal corrected on the desk.

**0.32.1 built** (2026-11-17 ~04:55Z): full suite 937 passed / 10 skipped on ad39e79 (first run died silently at 15%, the rerun under `sh -c ...; echo EXIT` was clean); merged 156953e, pushed; dists in dist/; publish command DM'd to the person; `.wt/0.32.1` unlocked. Next: tag v0.32.1 after PyPI shows it, then `git branch -d 0.32.1`.

**0.33 under way** (unattended, 2026-11-17 ~05:30Z) in `.wt/0.33` (locked), branch `0.33` off main: S35 a69c05b (a changed verdict clears `highlighted` in the upsert), S34 e89c0aa (both lane routes carry `release`/`release_unreadable` via `enrich.lane_release` and `revision`, remote reads pinned to one commit). Targeted files green (lane 19, neighbours 161+58, reviews 19); unstamped, CHANGELOG `[Unreleased] — 0.33`. pm closed the set at S34+S35 (2026-11-17). Added 0c063c8 (a release.json fetch failure answers `release_unreadable`, rows still served; live-checked clinvar by position and strchive by gene through the pinned path). **Stamped 0.33.0** c1f666d; full suite green (946 passed, 10 skipped, on c1f666d). Cut after v0.32.1 is tagged: merge, build, DM publish.

**0.32.1 published** (PyPI 2026-11-17T23:26Z; files match dist/), **tagged v0.32.1** on 156953e. Branch 0.32.1 not deleted: its worktree `.wt/0.32.1` (unlocked) still holds it, the person's to remove. **0.33.0 merged** da53225, pushed, built in dist/; publish DM'd. **0.33.1** (branch 0.33.1 in `.wt/0.33`, main merged in, stamped 8282c4c, adds `registry show-keys`) full suite green (952 passed, 10 skipped), merged c965700, pushed, built; `.wt/0.33` unlocked (branches 0.33 and 0.33.1 go with it). Both 0.33.0 and 0.33.1 wait on publish; tag each on its merge (v0.33.0 da53225, v0.33.1 c965700).

**Upstream answered S158 (2026-11-18)**: both are compiler/enricher defects, fixes as a 0.8.x patch: RM448 (Ensembl A>AC,AT vs ClinVar A>AC reads as a placement disagreement and the whole locus is withheld: the 12 unresolved rsIDs) and RM449 (two-locus indel rsID placed on both alleles; **silent case real**: an rsID row alone compiles under strict with its claim on both C>CT and CT>C). **RM449 silent case measured 2026-11-18** (scratchpad rm449_scan.py over the 69 latest versions compiled by 0.8.x, prod 21 + polygon 48): 2 modules carry an authored rsID-only claim on a two-locus rsID whose `unplaced` locus was compiled too. **prod just-dna-seq/superhuman@2.4.1**: 4 rsIDs; the one that can misfire is rs766212849 (SCN9A, A/A protective), placed on A>AAACTT (unplaced) where A/A is homozygous reference, so an all-sites VCF gets the claim; the other three (T/T, G/G, A/A on repeat indels) name letters neither locus carries and never match (an authoring defect of their own). **polygon test-jds-modules-2026/thrombophilia@2.0.1**: rs1572088853 (C/CC risk -2.639) on both loci. 6183 single-locus `unplaced` rows are a different thing (no second position), not RM449. Fix path: upstream RM449 patch, then upgrade re-derives/recompiles; meanwhile nothing yanked: **desk #354** (yank superhuman 2.4.1 or leave it; default leave). Waiting on the person: publish 0.33.0+0.33.1 (`uv publish dist/just_dna_registry-0.33.0* dist/just_dna_registry-0.33.1*`), then tag v0.33.0 da53225 and v0.33.1 c965700. Retry of cardio/cancer/pathogenic waits on upstream RM448/RM449 and 0.33.1 deployed. **Upstream 0.8.9 set pushed on their main 2026-11-18, uncut** (RM446-449, RM451; RM449 is a declared corrected derivation, no new warning code: its sentences reuse existing codes). Next when 0.8.9 is on PyPI: registry 0.33.2, floors to 0.8.9 (hard: RM448/RM449 change placements the upgrade publishes), full suite, cut; then deploy and one batch upgrade --online (re-derives the three, picks up superhuman and polygon thrombophilia through RM449's record). Rehearse cardio's whole chain locally first, compile included. **v0.8.9 cut upstream (13b3be36), not yet on PyPI** (liaison says when): take all three tiers at 0.8.9, format included, because format 0.8.9's release record is what declares RM449 a correction (scoped on compilation.expanded_keys). Known issue RM453 (fix in 0.8.10): an offline re-derive can leave a mirrored indel site unplaced and strict refuses it; run the batch --online. RM453 landed on upstream main for 0.8.10: online can still hit it (ClinVar filing a deletion under a merged rsID). Kept-spec reuse after a 0.8.9 refusal works only if RM453 is compiler-side: 0.33.1 treats an enricher move as stale and re-derives. **Decide at 0.8.9's PyPI landing**: if 0.8.10 is close, floor at 0.8.10 and skip a second ~12.5 h run; read which tier RM453 touches first.

**0.33.0 + 0.33.1 published (2026-11-18 20:04Z) and tagged** (v0.33.0 da53225, v0.33.1 c965700, files checked against dist/, tags pushed). Branches 0.33 and 0.33.1 still held by `.wt/0.33` (unlocked; `git branch -d` once the person removes it). **The floor release after upstream 0.8.9/0.8.10 is now 0.34.1, not 0.33.2.**

**0.34.0: deploy over the API** (the person, 2026-11-18: "build the upgrade procedure so that you'd be able to rewind git deployments or run server from pypi with an admin API call from here. Less ssh logins for me (maintenance only)"; "Currenly it is just uv run from a cloned git, but I can rearrange"). Worktree `.worktrees/0.34` (locked), branch 0.34: e3bb2ba `registry supervise` + `GET/POST /admin/deploy` + `registry-client deploy`, 17c5a9d `uv sync --frozen` on a clone (rehearsal found the sync rewriting uv.lock, so every later move refused the clone as dirty), 614cf3a one-line refusal, stamp 05df6fd. Rehearsed end to end on a throwaway clone with real tags (0.34.1 deployed, a broken 0.34.2 rolled back by itself, `previous` rewound, 0.33.1 refused below the floor). Full suite 2026-11-18: 970 passed, 1 failed (the env template lacked the five deploy settings; fixed in 6ca1019, test_startup green). Merged to main 8c53d21, pushed; dist/just_dna_registry-0.34.0* built; worktree unlocked. **0.34.0 published 2026-11-18 22:46Z, tagged v0.34.0 on 8c53d21 and pushed** (local dist/ had been cleared; checked instead that all 86 files of the PyPI wheel equal 8c53d21's tree). **Unattended 2026-11-18 ~22:40Z**: the key/switch question went to the desk as **#364** (polygon now, prod after #313; default on silence: nothing switched on, no key). **Answered (relayed to #364): "both now, differet clones"**: both boxes switched on, each from its own clone; the seat gets an admin key from the person. "Are prod and polygon separate clones?" is not asked: **0.34.1** (`.worktrees/0.34.1`, locked, branch 0.34.1) has 9e70ba6, a flock per folder so a second `supervise` on the same clone refuses to start (verified failing without it; test_deploy 20 passed). 0.34.1 is also where the upstream 0.8.9/0.8.10 floor goes; cut it then, with the full suite. **Open with the person**: are prod and the polygon separate clones (a shared one moves both); a site-admin key in this repo's `.env` for the seat (today 403); keep `REGISTRY_DEPLOY` off on prod until desk #313's leaked keys are rotated. First switch per box is one ssh step (docs/UPGRADE.md 0.34).

**Prod upgrade result (read 2026-11-17 ~10:30 CET)**: 21 current, **cardio/cancer/pathogenic held at 2.0.0, refused compile_failed** (apply 01:04Z). Reproduced on cardio from the local re-derived spec (scratchpad indels/cardio-spec): 22 strict errors, 21 `Duplicate (variant, genotype)` all on rsID loci marked placement_verdict=unplaced (compiler places the genotype on both loci of a two-locus indel rsID), 1 unresolved rs1452575772. Upstream cause handed to the liaison; registry defect (compile_failed drops the 37 h re-derive) sent to the pm. The three keep serving 2.0.0; re-run waits on the upstream fix. No site-admin key here, so prod's run log was not read. Upstream filed as their **S158** (liaison, not fixed on their main 05abe19a). Prod run log (person's paste 2026-11-18, cropped) confirms all three: cancer 25+ indel duplicates, pathogenic 14+ plus 12 unresolved rsIDs (24 rows); forwarded to the liaison. The whole batch ended 14:33 log time on 11-17, about 12.5 h, not the ~37 h estimated. Owed: read the 'drift to read: 1' lines of blood_groups/pharmgkb and the 4 actionable compile warnings in their successors; my 11-16 rehearsal never compiled (lesson: rehearse the whole chain).

**0.33.1 built** on branch `0.33.1` (in `.wt/0.33`, off the 0.33.0 stamp) eac81ad: a compile_failed after a re-derive keeps the spec (held.COMPILE_FAILED, records snapshot releases); a retry compiles it under a newer compiler while enricher + releases are unchanged, else re-derives and says why. 4 new tests (shown failing without the keep), 81 related green. Unstamped in pyproject (CHANGELOG headed 0.33.1). Order: publish 0.32.1 → tag → merge+cut 0.33.0 → stamp, full suite, cut 0.33.1. The three prod modules kept nothing (0.33.0 ran), so their first retry still re-derives. Note: the 2.0.0 versions never had the ref check (skipped offline, enricher 0.7.0). Correct client syntax: `registry-client upgrade-status --url URL`. Follow-up owed: prod modules published 11-07..11-17 may carry placements from the stale ensembl (RM445); upstream cannot say which.

**RM445 (2026-11-16, upstream main, uncut enricher patch)**: a pull before RM420 (pull-record.json with no
`release_sha256`) can serve old parquets under the hub's new release label. This machine: ensembl, clinvar, civic,
mitomap are pre-RM420. DM'd the person a one-line check (lane_presence + pull-record.json) to run on both boxes
before any drop/warm/upgrade, and to hold the upgrades where ensembl/clinvar read pre-RM420 (fix: drop-caches + warm,
or wait for RM445 in 0.32.1, after which warm-caches repairs). Adopt RM445's enricher patch in 0.32.1 when cut.

**2026-11-19 ~00:10Z, 0.34.1 in `.worktrees/0.34.1`** (locked): 9e70ba6 folder lock, 03f4f48 key rotation (`POST /auth/rotate`, `registry-client rotate-key --env-file`; the person: "Implement rotation"; manual on demand only, no rate bucket, the person: "rotating admin keys with a hourly period is total insanity"), 76efb54 floor 0.8.9 (all three; lock moved only them), stamp 4d59385; full suite running (`full-0341.log`). **To fix before the cut** (after the suite, doc/comment only): the 0.34.1 changelog section "the three refused ClinVar modules can publish" and the pyproject 0.8.9 comment both say RM453 is offline-only; **measured false**: cardio's refused spec (online-derived, enricher 0.8.8) compiled strict under compiler 0.8.9 has no duplicates (RM449 works) but 4 rsIDs `unplaced` on both spellings online (rs551348450, rs759332741, rs771806027, rs786205353 = RM453) and rs1452575772 with no resolution row (RM448, fixed by a 0.8.9 re-derive). **So the prod upgrade waits for 0.8.10** (0.34.2 floor): on 0.8.9 cardio would refuse again, and 0.8.10's enricher move (RM455) makes the kept spec stale, so a second ~12.5 h. Asked the liaison to get upstream to cut 0.8.10 (msg 641716768). After 0.34.1 is on both boxes: rotate the three leaked keys in just-dna-lite/.env and this repo's .env myself with `rotate-key --env-file` (desk #313 then withdrawn, `moot:`).

**Re-derivation cost (the person, 2026-11-19: "These multi-days patch-enricher reruns of upgraded are not viable in the long run ... multiply that by 10 and a patch upgrade becomes a month cpu-time. Madness").** Decided plan, `unattended` after the 0.34.1 cut: (1) **row-level re-derive** (UPSTREAM, the person: "The table is all or nothing: upstream"; all three handed to the liaison to file): drop only the rows `rederive_reasons` flags and let the enricher fill those gaps, carrying the rest; measure on cardio whether the verify passes also skip carried rows (if not, upstream filing); ~half a day. (2) **kept-spec staleness by a declared enricher change, not by version** (needs an enricher release record upstream: liaison filing). (3) **persistent online-answer cache keyed by source release** in the enricher's clients (upstream filing with our numbers: 12.5 h verify-ref off, ~37 h on). The one remaining full re-derive (cardio/cancer/pathogenic, pre-0.8 tables) runs once, on 0.8.10.

**0.34.1 merged to main b11f991 and pushed** (2026-11-19): full suite 978 passed, 10 skipped (on 4d59385; 7544a08 after it is notes only: RM453 measured online, the ClinVar upgrade waits for 0.8.10). dist/just_dna_registry-0.34.1* built; `.worktrees/0.34.1` unlocked. **0.34.1 on PyPI 2026-11-19 01:13Z, files match dist/, tagged v0.34.1 on b11f991 and pushed.** Both servers still serve 0.32.1 (01:15Z): waits on the person to deploy, with the one ssh step to `supervise` per box (docs/UPGRADE.md 0.34). Then rotate the leaked keys (memory rotate-leaked-registry-tokens). Test runs from this seat start with `nice -n 19` (october-mx/sysadmin, the person's rule).

**0.34.2: supervise runs from PyPI with uvx** (the person, 2026-11-19: "checkout detach.... maybe uvx from pypi with proper env would be a better solution?", "with uvx: the cwd'd .env is to be respected"). `.worktrees/0.34.2` (locked): 5c8bfd0 (UvxSource: `uvx --from 'just-dna-registry[server]==X' [-c deploy/constraints/X.txt] --exclude-newer <upload+1min> registry serve`, in the supervisor's cwd; uv.lock now in the sdist and exported to constraints, so the tested set installs; prepare installs before stopping; restart serves the recorded release; `--root` dropped; the 0.34.0 uv-project mode removed), stamp 9457a91. Measured: 0.34.1 via uvx with the date pin alone resolves fastapi 0.165.0 vs locked 0.162.5 (why the lock matters). Rehearsed for real (folder with .env only, PyPI 0.34.1 served, moved to 0.34.0 and rewound, data landed in the folder's data/). Full suite (niced): 980 passed, 1 failed: the nice test asserted an absolute 7, impossible at nice 19 (fixed fcac3e0, relative to the starting nice; test_enrichment_gate 9 passed). Merged aca25f4, pushed, built (sdist carries uv.lock), worktree unlocked. **Published 2026-11-22 01:48Z** (both files match dist/), **tagged v0.34.2 on aca25f4 and pushed**. Waits on the person: the one ssh step per box becomes `REGISTRY_DEPLOY=true uvx --from 'just-dna-registry[server]==0.34.2' registry supervise --host 127.0.0.1 --port 8000` from the folder holding .env and data/. **The 0.8.10 floor moves to 0.34.3.**

**Re-derivation cost, upstream's answer (2026-11-19, liaison ledger 6bc61f8):** S160 = RM467 (re-derive scoped by a reason or a row list; verify over only the rows a run wrote, as an option), S161 folds into RM441 for 0.10 (every release record states its re-derive answer, "nothing to re-derive" included), S162 = RM468 (online-answer store keyed by source release). All minors, release undecided. Measured by them: today verify does NOT skip carried rows, so a drop-and-refill would save the resolve but not the verify: nothing to build here until RM467/RM468 land; adopt them when cut (`registry upgrade` passes the row list / reason). Desk #354 updated (fix on PyPI; superhuman republishes in the 0.34.3 run).

**Upstream 0.9 pre-try (liaison, 2026-11-19, d9c578ae, all three tiers from git):** 975 passed, 6 failed, no upstream break. Work for our 0.9-floor release (`unattended`, when 0.9 is cut and the liaison hands the adoption map): (1) `CLIENT_FIELDS` gains `snapshots` (RemoteSnapshots), which `shared_lookup_clients` must fill (3 tests in test_enrich_service; the "fill every field" rule); (2) the variant hint report gains `routes`, our proxy must pass it (test_hint_proxy parity); (3) new lane `ensembl_rsid_index` needs a line in .env.template (test_startup); (4) test_deploy's constraints KeyError is the probe's git-source artefact, not a defect. With it: S36 (KEY_COMPARES at the 0.9 floor, the pm's decision). On (1), upstream (liaison ledger a617f0a): RemoteSnapshots is thread-safe and shareable, but a process-wide one keeps the revision it first read for its whole life (our lane routes resolve the head per remote read since 0.33, so keep that, or rebuild it per read), and with no proxy URL it reads $JUST_DNA_SNAPSHOT_PROXY_URL: in the registry's own process build it Hub-only, or the registry could ask itself. Log: `.worktrees/probe-upstream-0.9-d9c578ae/probe-0.9.log`.

**2026-11-22:** the seat table gives the lead `duties = "pin-mover automode-rules"` (183d3b1, handed by the kit's seat-builder, D193): only the lead wakes on a kit release; after a pin move run `bin/automode.py --check` (`--apply` on stale). Merged branches with no worktree deleted: 0.33, format-0.6-adoption, format-0.7-adoption, release-0.27.x. The rest wait on the person removing their worktrees.
**2026-12-02, pin moving corrected:** editing `"ref"` in `.claude/settings.local.json` moves nothing. The client's machine-wide marketplace record kept v0.1.258 while the file read v0.1.322, until the batch watcher said so. Move the pin only with the kit's `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z` (LEAD.md says so; exit 4 means held for the daily batch), then `automode.py --check`. Moved that way to v0.1.324.

**2026-11-24, polars 2.2.0** (on PyPI; lock still 2.1.0): the regression the just-vcf liaison reported (grouped `median` over a `concat_list([...]).list.any()` mask panics) needs concat_list + a grouped median; we have neither. Our one `list.any` (`services/lanes.py`, the lane keyed-lookup filter over a list column) probed identical under 2.1.0 and 2.2.0, all-null list column included (`uv run --isolated --no-project --with polars==2.2.0`). A deps bump may take 2.2.0.

**0.34.3, 2026-11-26** (upstream 0.8.10 on PyPI 11:11Z, liaison c36cfb2): `.worktrees/0.34.3` (locked), 1cc12a0 floors all three at >=0.8.10 + stamp + CHANGELOG + UPGRADE note (one `upgrade --dry-run` then `--apply --online` per box; production re-derives cardio, cancer, pathogenic, ~37 h, and republishes superhuman 2.4.2; polygon thrombophilia 2.0.1). Also carries the deps bump 3947420. Full suite niced: 981 passed, 10 skipped (serial, 68 min; no xdist in dev deps, so never `-n`). Merged 41b1b3d, pushed, built (sdist carries uv.lock), worktree unlocked. **Published 2026-11-26 19:31Z** (both files match dist/), **tagged v0.34.3 on 41b1b3d and pushed**. Next: supervise on each box (the person), then deploy 0.34.3 over the API, then the sweep per box. Next: merge, build, the person publishes; then the servers need supervise before the deploy over the API.

**Upstream 0.9 additions (liaison bd1f345, 2026-11-26):** RM467 (= S160) on the 0.9 branch: `enrich(rederive_subjects=[...])` re-asks only named keys and carries the rest byte for byte; `verify_written_only=True`. For the 0.9-floor release: `registry upgrade` passes the subjects of a held module. RM454 widens KEY_COMPARES to the local readers, so S36 gets more declared compares. Pending: the 0.9 cut.

**2026-11-26, the move to whale** (the person: "registries are down, packed and fetched... let him redeploy both"; then into the `seats` account; cache recreated, not copied: "cache is to be recreated. Cleaner setup."). `ssh whale-seats`. Trees `/home/seats/just-dna-marketplace` (prod) and `/home/seats/staging/just-dna-registry` (polygon), detached at 501087a (0.34.4, git mode of supervise). User units `registry-production` (3555, --mode prod) and `registry-polygon` (3655, --mode test), REGISTRY_DEPLOY=true in the unit, REGISTRY_DEPLOY_EXTRAS="server compat" in .env (whale lacks AVX2: polars SIGILL without compat). Both 200 on 0.34.4 at 20:10Z. Pending: /data/seats/dna-cache (the person's seats.yml), then `registry warm-caches --apply` per tree; then DNS/Caddy (sysadmin); 0.34.4 suite then publish; then the sweep per box and the key rotation.

**2026-11-26, the leaked keys are rotated** (desk #313's answer: "Implement rotation"). `registry-client rotate-key --env-file` on just-dna-lite's REGISTRY_TOKEN_SANDBOX (sandbox, prod), _PROD (just-dna-seq, prod), _POLYGON (just-dna-seq, polygon), **without** `--revoke-others` (only the leaked keys die; other keys of those accounts, if any, still work). The same old keys sat in five more variables (lite REGISTRY_TOKEN and MARKETPLACE_TOKEN, this repo's REGISTRY_TOKEN and _SANDBOX, all five in just-dna-lite.wt-baseline): rewritten to the new keys by value, nothing printed. Every variable answers whoami on its server; the three old keys answer 401. Memory rotate-leaked-registry-tokens deleted.

**2026-11-26 21:00Z, whale caches:** `warm-caches --all --use non_commercial --apply` from the production tree (run 20261126T201441Z): all 17 lanes present in /data/seats/dna-cache (47 GB; pharmvar, pubmind, mitomap_miss, mane built, acmg fetched, the rest pulled). Both servers restarted: no startup warning, GET /caches 17/17 present on each. Backups: the sysadmin set `registry-backup.timer` (seats, daily 03:30 UTC, 14 days) into /data/backups/registry/<instance>/<stamp>/; /data/backups waits on the person's backups.yml; I check one restore of each after the first set.

**0.35.0, 2026-11-27 (unattended; upstream 0.9.0 on PyPI 2026-11-26 21:11Z):** `.worktrees/0.35` (locked). 29665d7: floors all three >=0.9.0 (no recompile for 0.9: release record all axes unmoved), compat extra -> `just-dna-compiler[compat]`, shared bundle fills `snapshots` (RemoteSnapshots, proxy_url="" so Hub only), hint `routes` passed through. 6a32871: S36, `/lanes` keys follow `KEY_COMPARES`, reply `compares`, CLI prints it. Full suite running niced (log `.worktrees/suite-0.35.log`). Not in it: RM467 scoped re-derive (the subjects would be the rows naming no source_release; measured 2026-11-27 on whale: production's cardio 2.0.0 (57,756 rows), cancer 2.0.0 (70,808) and pathogenic 2.0.0 (309,394) carry no source_release column at all, so the sweep re-derives them whole and RM467 saves nothing on it (superhuman 2.4.1 names a release on all 93 rows); RM467 goes in a later release, for tables already re-derived under 0.8). Suite 981 passed, 1 failed (the env template lacked `ensembl_rsid_index`; 2d0394c adds it, test_startup green). Merged to main f8c6013, pushed; built `dist/` 0.35.0 (wheel fb799657…, sdist 275713df…; sdist carries uv.lock); worktree unlocked. Desk #471 updated: 0.34.4 skipped (its dist files gone), publish 0.35.0 asked. Order after: verify PyPI vs dist, tag v0.35.0, move whale to it (git tag move over the API; needs a site-admin key, none held yet), then the one sweep per box. **Published 2026-11-28 00:46Z** (both files match dist/), **tagged v0.35.0 on f8c6013 and pushed**; desk #471 withdrawn (`moot: done`). Both boxes still serve 0.34.4 (read 2026-11-28 ~02:50Z); the deploy over the API waits on a site-admin key in `.env` or on the person moving them. Probed 2026-11-28 (the person allowed it): `REGISTRY_TOKEN` and `REGISTRY_TOKEN_SANDBOX` get 403 on production (valid, not site admin) and 401 on the polygon (unknown to its separate catalog). **The person minted `registry-lead` site-admin keys on both boxes** (2026-11-28 ~01:05Z, `REGISTRY_ADMIN_TOKEN_PROD` / `_POLYGON` in `.env`). **Both moved to 0.35.0 over the API** (`registry-client deploy 0.35.0 --wait`, polygon first): both serve 0.35.0 / format 0.9.0, catalogs intact (prod 24/67, polygon 52/120). Sweep: on whale run from the tree with `uv run --no-sync registry ...` (a plain `uv run` would sync away the `server compat` extras); dry runs 2026-11-28: polygon 48/48 would upgrade (no re-derive), production 21 + cardio/cancer/pathogenic held `needs_online`. **Sweep withheld on both boxes until upstream 0.10's offline reference sequence is adopted** (the person: "the full ofline ships in 0.10 so withold upgrade"); why and the measurements in ROADMAP, "Next — upstream 0.10 adoption". Whale `.env`s do not turn the reference check off (a sweep there would be the 30 h kind).

**0.36, 2026-11-28 (unattended; upstream 0.10 adoption, part one):** `.worktrees/0.36` (locked), branch `0.36` pushed. 2f52967 + 7049c35: `REGISTRY_REFERENCE_FASTA` / `_URL` (NCBI RefSeq GRCh38.p14; default `$JUST_DNA_PIPELINES_CACHE_DIR/grch38_reference/`), `services/reference.py`, `warm-caches` `reference:` heading and `--no-reference`, `<reference>` in PathScrubber, conftest points the URL at `.invalid` (the local `.env` sets the cache base, so a test `--apply` would download 1 GB into the real cache). Real run: 971 s, md5 ok, byte-identical to the 25/25 copy. Ensembl primary assembly binds 10/25 (liaison; my "25" was a cache-entry count). Touched files 114 passed; full suite not run. Next, in order: the `.fai` (S167 answered 2026-11-28: `just_dna_enricher.fasta.write_fasta_index(path)` on 0.10, merged f3939b83; then `FastaReference(...).contig_identity()` writes `.refget.json`, 393 s; no pyfaidx; so every remaining step waits on 0.10's PyPI), the first read and ready = 25 bound, then on 0.10's PyPI: all three floors, `SequenceProxy(fasta+file://)` into `enrich()`, `EnsemblResolver(sequences=)`, `/drafts` (`draft_panel_from_civic(sequences=)`), an `upgrade` pre-check before the first PATCH, a tripwire test, the 2026-12-04 re-cut's items (ROADMAP 0.36: `strchive-validity` and `ipd_imgt_hla` through the coverage guards, `needs_rederive` per table, the answer store's place on whale; `repeat_grades.csv` dropped upstream), UPGRADE.md, time pathogenic on whale, then the sweep per box.
**0.36, 2026-12-06 (0.10.0 on PyPI that day):** branch `0.36` pushed at 7ba7ea4, main merged in (9c6a498). Done: floors 0.10.0 + `JUST_DNA_ANSWER_STORE=""` in conftest (1f0ba23); `strchive-validity` served by `/derived`, snapshot-only, `ipd_imgt_hla` kept served by the keyed `/lanes` route (the person's rule: a keyed lookup is a derivative, no route enumerates; rejected: `EXEMPT_LANES`) (9b81f93); `.fai` + `contig_identity()` in `warm-caches`, our `<fasta>.binding.json`, green only at 25/25 (dae169b; real run on this box: 25/25 bound, 207 s, the candidate file hard-linked into `grch38_reference/`); `shared_sequences()` into both `enrich()` calls, the resolver, `/drafts` CIViC, tripwire test on the real file (7ba7ea4). 85e93d4: a bound reference lifts the `needs_online` hold (offline 0.10 left-aligns indels against the FASTA, upstream INTEGRATION_0_10 §1.2), so cardio/cancer/pathogenic re-derive offline; sweep 39 + upgrade 34 tests passed. Left, in order: `needs_rederive` per table (True for sources/literature 0.9→0.10); answer-store placement; ClinVar-GKM v1/1.3 (read `prepare_lane` on a present v1/1.2); UPGRADE.md + CLAUDE.md; re-run both dry runs; full suite at nice 18; merge; then the person publishes.

reflect after 2026-12-09: classes/base/BASE.md as of v0.1.325 (read whole 2026-12-02 against v0.1.258: diary, reset flow, unlocked-line form, corrections file; no concern for this seat).

reflect after 2026-12-11: classes/base/BASE.md as of v0.1.330 (read 2026-12-04 against v0.1.326: mostly compression; new rules: a number named where a person reads it is a forge link; a `done:` body opens with its object; a post awaiting an answer opens with `wait:`; no concern for this seat). classes/lead/LEAD.md adds the codex-decisions duty, not held here.
reflect after 2026-12-13: classes/base/BASE.md as of v0.1.336 (read 2026-12-05 against v0.1.332: a trust register is started only on the person's request, no session offers one (D257); this repo has none and none is owed; no concern for this seat).
