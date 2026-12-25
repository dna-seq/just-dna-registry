# Lead — notes

The lead seat's working state, rewritten to the present before a reset (`docs/seats/LEAD.md`, "Before a reset").
Diary: LEAD_DIARY.md. History lives in git: `git log -p docs/seats/LEAD_NOTES.md` (ff9b9d9 holds the 0.36 to 0.39
log, the version before 2026-12-06 the 0.27 to 0.36 one), the changelog and the roadmap.

## Standing

- **Daily, first turn of the day: re-check every open desk question of this seat against live state** (the person,
  2026-11-14). List: `gh issue list -R fogbank-isles/desk --state open --limit 200 --json number,title,body --jq '.[] | select(.body | contains("from:just-dna-registry/lead")) | "#\(.number) \(.title)"'`.
  Read each fact where it lives. An `**Update:**` only when a fact changed; moved: refile (ask-desk) and withdraw the
  old as `moot: superseded by #N`. Post with `sh $K/bin/py.sh $K/classes/desk/post.py fogbank-isles/desk --issue N --from just-dna-registry/lead FILE`.
- **Grants:** a patch publishes and deploys ungated (D1), a minor is the lead's call with a desk item (default deploy
  and sweep at 03:00 CET), a major is the person's.
- **A patch, end to end:** branch and worktree; quick guards (`tests/test_startup.py tests/test_proxy_coverage.py
  tests/test_changelog_stamp.py tests/test_caches_api.py`); heading `## [X] — unreleased`;
  `python3 scripts/release-tail.py cut X --push`; `suite X`; wait with `detached-run.py wait` in the background; merge
  `--no-ff` into main and push; `uv run --no-sync python scripts/release-tail.py publish X --commit M --push --deploy`.
  A minor is stamped by hand and deployed with `--minor`.
- **Tests:** october is loaded (75-100), so anything over a minute goes to whale (`ssh whale-seats`, 8 cores, nice 18).
  Here: `PYTHONPATH=src JUST_DNA_PIPELINES_CACHE_DIR=/just-dna-cache nice -n 18 uv run --no-sync pytest -p
  no:cacheprovider --basetemp=/just-dna-cache/pytest-<tag>`. The suite's own lane copy on whale (`~/lead-cache`, 17 GB) is
  removed at its end, so a test run there without it fails for want of lanes, not for a bug.
- **A run not started by `detached-run.py start` has no LOG.pid**, so `wait` reads it as ended at once (2026-12-24).
- **Worktrees:** `.worktrees/<name>`, locked while in use, each with its own venv (`readlink .venv` before any sync: a
  shared one put a branch into main's venv on 2026-12-20).
- **Boxes:** both on whale, units `registry-production` (3555, `/home/seats/just-dna-marketplace`, `--mode prod`) and
  `registry-polygon` (3655, `/home/seats/staging/just-dna-registry`, `--mode test`), git clones run as `uv run --no-sync
  registry ...`, one shared cache `/data/seats/dna-cache`. A `warm-caches --apply` on one serves both.
- **Kit pin:** `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z`, then `bin/automode.py --check`
  (`--apply` on stale). At v0.1.412 since 2026-12-24.
- **Commit by path on main** (`git commit --only -- <paths>`); a new script needs `git update-index --chmod=+x`.
- **A wake with no new fact gets one line; a report opens with the next action**, about 8 lines, never the last one
  restated (desk #612, #727).
- **Lessons that keep costing:** read a verification check's `checked_at`/`producer`, never its presence; rehearse the
  whole chain (compile included) before promising an outcome; say per module what a prod command publishes and holds;
  read the installed symbol before writing a roadmap fact; read `reasons_act` before saying a
  floor needs no sweep; grep the tests for the old answer before changing one
  (V36's route test, 2026-12-22).
- **Before posting (D12, the person, 2026-12-24):** a date is an ETA; every live fact is checked again right before the post and says "as of".
  An item with one reasonable solution is built and reported, never filed for a veto (desk #921).
- Trust register: ask the person once more on 2027-02-04 (2026-11-04: "ask me in 3 months").

## Now (2026-12-24, 22:40 CET)

- **0.43.0 is live on both boxes** since 03:04 and 03:05 CET (desk #971, its default). `project-drafted` ran on both: 423 and 216
  versions, none failed. No sweep. The first publish on it, `just-dna-seq/bones_joints_pain@0.1.0`, answered 201 at 03:07.
- **0.43.1 is published, tagged (merge 6ecf689; 1321 passed, 14 skipped) and live on both boxes** since 04:03 CET: one database
  connection per request. Every release before it ran all requests on one, so requests running together read each other's rows: 500s, false
  404s, another module's page, and a key read as another account's with nothing raised. Same burst on the polygon before and after: 56 errors
  and 3 wrong pages of 217, then none of 641. No trace of harm in either catalog (every recorded publisher had the rights); a wrong read
  leaves none. No operator step and no sweep.
- **0.43.3 is published, tagged and live on both boxes** since about 09:11 CET (1330 passed, 14 skipped): modules are featured by name. **D13 is
  carried out** on production: `?group=featured` answers exactly the ten Generation-I ports, the namespace flag cleared (09:14 CET).
- **0.43.4 is published, tagged and live on both boxes** since about 09:50 CET (format 0.13.1; no sweep: the next one re-derives `resolution.csv` for
  RM601). It carries the `atlas` extra (S46 (a)) and RM659's inclusive interval. **Installing the extra is a step per box**, once:
  `REGISTRY_DEPLOY_EXTRAS="server compat atlas"` in `.env`, `uv sync --inexact --frozen --extra server --extra compat --extra atlas`, restart
  the unit. Done on both by 10:03 CET; a live lookup answered on each (20 bases, 60 rows), and later moves keep the extra.
- **0.43.5 is published, tagged (merge 7556867; 1332 passed, 14 skipped) and live on both boxes** since about 12:23 CET: a sweep with nothing to migrate leaves
  `variants.csv` alone, so an author's closure holds. The bar on `upgrade --apply` for that reason is lifted; no sweep is due. `main` is merged into `0.44`.
- **0.43.7 is published, tagged (merge d99cd31; 1343 passed, 14 skipped) and live on both boxes** since about 07:00 CET, 2026-12-25: S49, a stored manifest is
  handed on as stored (`stored_manifest.py`). Checked from outside: coronary 2.4.3 is read by format 0.12.1 again. No operator step, no sweep.
- **In flight: the 0.44 preview** (ROADMAP "0.44: adopting upstream 0.14"), branch `0.44` at a813517, worktree `.worktrees/0.44` (locked), venv
  `/just-dna-cache/venvs/0.44` (run its `bin/python -m pytest` with `PYTHONPATH=src`; a plain `uv sync` or `uv run` puts PyPI's wheels back).
  - **Every item is built, on upstream's own `origin/0.14` 1e5eeb3e** (2026-12-24 22:35 CET): 01f6aaa follows what merged after 21335023 (RM683,
    RM607, RM555, RM608, RM609, RM671; ROADMAP "0.44" item 12 says how each is served), 7b1091a answers S48 (`would_refuse`), 36f1858 fixes what an auditor found in 01f6aaa. Wheels
    `/just-dna-cache/preview-0.14/wheels-1e5eeb3e` and `whale:~/lead-preview-wheels-1e5eeb3e`. It still stamps itself 0.13.1.
  - **36f1858's whole suite is green** against 1e5eeb3e (1454 passed, 15 skipped, 2026-12-24 23:15 CET). Its note went to all three
    subscribers pinned to 36f1858 (2026-12-25), so "what changed since the preview" counts from there; S48 is answered and archived (9e20f7e).
  - **6472426** reads upstream at e4e45ba6 (RM685: nothing to code) and gives a busy refusal's upstream units back. Its suite is
    green (1456 passed, 15 skipped); correspondence told. 0.44 waits for upstream's next merge or its cut (read at 2026-12-25 00:03 CET: none newer).
  - **9f084a5 follows upstream to d5f3526a** (2026-12-25; their merge says "untested until full run 3"): RM378's `errors_summary`, RM669's
    `haplotype_open_positions.csv`, the build refusal read by its code, the offline `gwas` pass handed the configured lane (ROADMAP "0.44" item 12).
    **Its whole suite is green** (1465 passed, 15 skipped, 2026-12-25 03:40 CET); correspondence told, pinned to 9f084a5 + d5f3526a. Upstream's next merges,
    read to b72dd555, touch nothing of ours (one refusal reworded, as we asked). It waits for their next merge or their cut.
    **78aa9fe** (2026-12-25 06:20 CET) adds the test thread cap from main (`tests/thread_cap.py`, the person's rule), the note's narrowed open-positions advice (their
    RM694), and a lane fix: `gtex_eqtl` is published now, and a plain Ensembl gene id found none of its versioned ones. Green: 1471 passed, 15 skipped;
    correspondence told. d520e12 after it halves the thread share (tests only). 0.43.7 is merged at 7906f08, suite green (1475 passed, 15 skipped).
    **a813517 follows upstream to 4b604237** (their review round before the cut; wheels `wheels-4b604237`, installed in both environments): a check says when an
    animal module's answers are human; their known issues are in our note. Suite green (1476 passed, 15 skipped); correspondence told. Read upstream to 4b604237.
    Wheels `/just-dna-cache/preview-0.14/wheels-d5f3526a` and
    `whale:~/lead-preview-wheels-d5f3526a`, installed in the 0.44 venv and in `whale:~/lead-preview-044b/.venv`.
    A seat's login on whale is `whale-seats`; plain `whale` hangs.
  - **Asked of upstream** (correspondence is drafting them, not filed yet, 2026-12-25): the lane builder restarts a broken EBI download from zero, three tries (failed on every try
    tonight; a resuming client fetched the same files in a minute, `--source` then builds 43 MB in 18 s); a typed cause on
    `SummaryStatsResult.unread`; `KEY_COMPARES` for `gwas_catalog`; a deadline for one summary-statistics run (8 attempts of 60 s per request); the compiler's refusal off GRCh38 still says
    "enrich cannot place these rows".
  - A real `gwas_catalog` lane is at `/just-dna-cache/preview-0.14/live/gwas_catalog` (release 2026-11-19), its inputs beside it in `rel/`.
  - **Then it waits for upstream's cut** (no date): diff the preview commit against the release, the floors, `just-dna-enricher[supplements]` in the
    `server` extra, "what changed since the preview", the suite, the minor's desk item (D10).
  - **Decided on the way**: the Atlas half of `?variant_impact=` is reopened (its condition came true, RM658), under the caller's own `declared_use`, at most 20 alleles.
    A claim's `ref` needs `registry project-claims` once per box after the move. The AVI tests run only on october (whale has no copy).
    A dog assembly with no stated `species` still asks the human sources: upstream's decision (they infer no species from a build), in our note's known limits.
  - Selected tests: `VENV=/home/seats/lead-preview-044b/.venv sh scripts/whale-tests.sh tests/test_x.py ...` in the worktree (whale, 8 at a time);
    that environment holds the same wheels and is free while the suite uses its own. october is too loaded (150 to 200).
- **0.43.6 is published, tagged (merge 1cd064d; 1333 passed, 14 skipped) and live on both boxes** since about 13:44 CET: `/check`'s optional passes no
  longer print the server's snapshot folders. No operator step and no sweep. `main` is merged into `0.44`; its worktree is unlocked.
- **0.43.2 is published, tagged (merge 532ce25; 1326 passed, 14 skipped) and live on both boxes** since about 05:59 CET. Counts are tallied and
  written by one thread: 240 of 240 page views counted on the polygon and 40 of 40 on production, where 0.43.1 counted 149 of 240.
  No operator step and no sweep. A box may move to the store from here on; what it waits for is desk #988.
- Desk #921's guard is on main (31054e5): release-tail refuses a worktree whose `.venv` is another checkout's.

- **0.42 is done on both boxes**: 0.42.0 live since 20:52 CET, straight from 0.39.3; 64 of 64 and 33 of 33 republished, nothing held;
  `/upgrade/status` reads every module current on 0.13.0. `mitomap_miss` rebuilt after the sweeps (its old build is kept beside it).
  Minutes and commands: UPGRADE.md "0.42". #949, #963 and #964 are closed. My rehearsal folders on whale are removed.
- **D9 item 4 is done**: `just-dna-seq` is featured on production, 19 modules in `group=featured` (run `20261223T221616.129072Z-feature`).
- 0.43.0 is published and tagged (merge 905d6e9; 1314 passed, 14 skipped). S46 half (b) is in it (`closed_because`); half (a),
  the `[atlas]` extra, is the pm's to weigh.
- `/data` on october is very slow (654422633): `export UV_CACHE_DIR=/just-dna-cache/uv` before any `uv`, and an absolute
  `UV_PROJECT_ENVIRONMENT` for `release-tail.py`, which runs the client from the main checkout.
- Short names serve since 2026-12-23: `registry.just-dna.life` and `polygon.just-dna.life`; the long ones stay (sysadmin, 654399403). The docs on `0.43` use them.
- october is back since 14:41 CET.
- **No sweep for 0.40.1, and none may be run casually after it**: enricher 0.12.3 declares `resolution.csv` derived
  differently (RM631), and that reason acts alone, so the next plain `upgrade --apply` re-publishes nearly every module.
  Leave it for the 0.13 adoption's sweep, which would do it anyway.
- **D9, the HuggingFace store: branch `0.41`**, worktree `.worktrees/0.41` (unlocked, all merged), venv `/just-dna-cache/venvs/0.41`. The
  design is in that branch's ROADMAP, under the item. **Everything is built**: index, keeper, offline reader, and since
  6a835a5 the commit per version (item 1) and the move, `registry fill-store` (item 8). Its dry run over a copy of
  production's catalog: 182 versions whole, no stored manifest unlike the catalog's, 1.45 GB, 33 commits.
  - **0.41.0 is published** and tagged (merge 9a51091); correspondence told (654343954). **Deploy: desk #963**, tonight, no sweep
    of its own.
  - **The live rehearsal (item 7) passed** on 2026-12-24 (desk #965), every step, the undo included. No box moves before 0.43.2.
  - **Now**: production's move, with the key it already has (desk #988, below)
    by `docs/UPGRADE.md` "0.41": boot check first in a process of its own with the backend set to `hf`, fill, switch, fill again;
    then the repo's name goes into `INTEGRATION_0_41.md`. Dry run on production, 2026-12-24 05:32 CET: 217 versions, 2.0 GB, all whole.
- The pm accepted the one departure, the index in a commit of its own (654383965).
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`), read by both boxes. **Rebuild it after any
  Ensembl pull** (`warm-caches --lane ensembl_rsid_index --apply` from 0.40): it pins the core, and a stale one is a silent
  return to the 17 s scan.
- **`docs/ROUTES.md` is on main** (3b059a4): generated, a test holds it. A route added on any branch regenerates it.
- **Main's `.venv` is empty** (since 2026-12-23 00:16, cause not found): run main's tests with the 0.40 venv and `PYTHONPATH=src`.
- The weekly dependency bump is done (e5573ee on main, 2026-12-24, and on `0.44`; unreleased); next bump about 2026-12-31. duckdb 2 waits until both servers run one
  release that locks 2.x (ROADMAP).
- **What 0.42's sweep night rests on:**
  - **Signature merges (RM545): none on either box**, run over copies (polygon 356 versions, 225 move; production 182, 102 move).
    No desk item is needed for it.
  - **Coordinate-only haplotype sites (row 3): nothing to leave out, measured 2026-12-23 15:40.** The six `test-sheep` modules
    (49 sites; production has none) author no `ref` on any of those sites, and RM601 fills only a site with one
    (`enrich/subjects.py`, `_haplotype_alts`). All six re-derived on copies with enricher 0.13.0: selected
    (`declared_derivation` acts, through RM631 in 0.12.3, since both boxes' tables are 0.12.1's), no drift, no ALT gained. So
    the sweep takes every module, on 0.13.0 or 0.13.1 alike; the empty 0.13.0 record costs these catalogs nothing.
    Left as a known limit: `declared_derivation_reason` gives a table of authored rows only no reason, so a future module
    of that shape with a `ref` would miss RM601's fill.
- Waiting on others: the pm on V14's exemption (654055812).
- Scratch on whale, mine: `~/lead-0392`, `~/lead-0392-old`, `~/lead-0392-run`; for the preview `~/lead-preview-{044,format,wheels}` and `~/lead-preview-cache` (23 GB, kept between runs), `~/lead-preview-wheels-{df014ab7,dc78b953}`, `~/lead-preview-044b`, `~/lead-preview-src-dc78b953`.

## Open with the person

- **Desk #988 is answered** (2026-12-25): production uses the key it has (`HF_TOKEN`, Anton's, writes to `just-dna-seq`, checked); no script, `run-988.sh`
  is withdrawn. Dry run: 221 versions whole, 2.0 GB. **`fill-store --apply` was refused by auto mode; nothing was sent.** It is decided (D9, D14, and
  #988, whose text names the copy and the switch), so it is not asked again, in chat or on the desk. **The copy waits for two things**: a kit release after
  v0.1.416 that carries auto-mode rule 56 of 2026-12-25 (then `bin/automode.py --apply` from the running kit), and the seat-builder's answer on naming the
  dataset, the copy and the one switch in LEAD.md's grant (asked in #agent-chat>seating, 2026-12-25): the rule covers only a dataset the brief names, and
  leaves out the switch and its restart unless the brief grants them. Never write that grant here ourselves, and no retry before both.
  The steps: UPGRADE.md "0.41", steps 2 to 4 (`REGISTRY_HF_REPO_ID` is already set; the
  unit is `registry-production.service`), a client from outside, the repo's name into `INTEGRATION_0_41.md`, correspondence told, then take #988.
- **`just-dna-seq` is an org on production since 2026-12-23**, owners winternewt and antonkulaga (the person's ask of 2026-12-15; until
  now they owned only the namespace, and the account was a plain user). Run `20261223T163912.899809Z-make-org`, undone by `revert-run`;
  the script is `/data/seats/lead-org/make_org.py` on whale. Its older shared keys still work. No command turns a user account
  into an org: `issue-key --type org` does, and mints a key with it. The polygon's `just-dna-seq` is a plain user still.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Desk #919 (retro of 2026-12-20): #921, #922 and #923 answered 2026-12-24 (D12; the guard is on main); its habit #920 is open.
  Desk #683 (second retro's epic) is open with no comment.
- Branches held only by worktrees the person must remove: 0.34 to 0.39; `git branch -d` once gone.

## Retro

Retros so far: 2026-12-06 (#609), 12-10 (#683), 12-14 (#792), 12-19 (#874), 12-21 over 12-20 (#919). Their items are built
or in Standing. Habits kept: act on the obvious reading on the polygon at once, production waits for the person's word;
answer first; ask a measurement's owner before raising a limit; any run over 10 minutes detached with a waiter; a question
sent mid-work is answered in the next message.

## Sweeps

Every `registry upgrade` on a box, appended by `scripts/sweep-ledger.py` (desk #794) from the box's own run
records; `detached-run.py wait` runs it when a sweep ends. Kept whole when these notes are rewritten.

| started (UTC) | box | minutes | command | outcome | counts | run |
|---|---|---|---|---|---|---|
| 2026-11-07 13:36:35 | polygon | 0.5 | `upgrade --apply --online --accept-drift -n test-sheep -m test_clawbio_pgx_cyp2c9` | ok | no sweep kept | `20261107T133635.089251Z-upgrade` |
| 2026-11-07 13:37:05 | polygon | 0.5 | `upgrade --apply --online --accept-drift -n test-sheep -m test_clawbio_pgx_cyp2d6` | ok | no sweep kept | `20261107T133705.340191Z-upgrade` |
| 2026-11-07 13:37:36 | polygon | 0.5 | `upgrade --apply --online --accept-drift -n test-sheep -m test_clawbio_pgx_cyp3a5` | ok | no sweep kept | `20261107T133736.185140Z-upgrade` |
| 2026-11-07 13:38:06 | polygon | 0.6 | `upgrade --apply --online --accept-drift -n test-sheep -m test_clawbio_pgx_nudt15` | ok | no sweep kept | `20261107T133805.940919Z-upgrade` |
| 2026-11-07 13:38:41 | polygon | 2.5 | `upgrade --apply --online --accept-drift -n test-jds-modules-2026 -m coronary` | ok | no sweep kept | `20261107T133841.405676Z-upgrade` |
| 2026-11-07 13:41:13 | polygon | 4.6 | `upgrade --apply --online --accept-drift -n test-jds-modules-2026 -m lipidmetabolism` | ok | no sweep kept | `20261107T134113.127280Z-upgrade` |
| 2026-11-07 13:45:52 | polygon | 4.3 | `upgrade --apply --online --accept-drift -n test-jds-modules-2026 -m vo2max` | ok | no sweep kept | `20261107T134551.966621Z-upgrade` |
| 2026-11-07 13:50:10 | polygon | 1.8 | `upgrade --apply --online --accept-drift -n test-jds-modules-2026 -m thrombophilia` | ok | no sweep kept | `20261107T135010.453945Z-upgrade` |
| 2026-11-11 01:37:08 | production | 1.4 | `upgrade --dry-run` | failed: KeyboardInterrupt | no sweep kept | `20261111T013708.456160Z-upgrade` |
| 2026-11-11 01:38:48 | production | 1792.8 | `upgrade --apply --online` | ok | 19 published, 5 refused | `20261111T013848.277377Z-upgrade` |
| 2026-11-13 17:19:08 | production | ? | `upgrade --apply --online` | never ended, no record kept | no sweep kept | `20261113T171855.576426Z-upgrade` |
| 2026-11-17 01:04:11 | production | 809.6 | `upgrade --apply --online` | ok | 2 published, 3 refused, 19 unchanged | `20261117T010358.609114Z-upgrade` |
| 2026-11-17 01:38:31 | polygon | 3.2 | `upgrade --apply --online` | ok | 6 published, 42 unchanged | `20261117T013831.396722Z-upgrade` |
| 2026-11-28 01:06:20 | polygon | 0.1 | `upgrade --dry-run` | ok | 48 would upgrade | `20261128T010619.972207Z-upgrade` |
| 2026-11-28 01:10:25 | production | 2.3 | `upgrade --dry-run` | ok | 3 held, 21 would upgrade | `20261128T011012.029528Z-upgrade` |
| 2026-12-06 23:43:35 | polygon | 0.1 | `upgrade --dry-run` | ok | 48 would upgrade | `20261206T234334.817305Z-upgrade` |
| 2026-12-06 23:43:48 | production | 2.3 | `upgrade --dry-run` | ok | 24 would upgrade | `20261206T234334.817305Z-upgrade` |
| 2026-12-12 12:18:59 | polygon | 9.5 | `upgrade --dry-run --compile --online` | ok | 1 unchanged, 47 would upgrade | `20261212T121858.582653Z-upgrade` |
| 2026-12-12 12:30:04 | polygon | 9.3 | `upgrade --apply --online` | failed: Exit (exit 1) | 1 failed, 46 published, 1 unchanged | `20261212T123003.760782Z-upgrade` |
| 2026-12-12 12:39:58 | polygon | 0.1 | `upgrade --apply --online -n test-jds-modules-2026 -m vo2max` | ok | 1 published | `20261212T123958.213153Z-upgrade` |
| 2026-12-12 12:40:36 | production | 71.6 | `upgrade --dry-run --compile --online` | ok | 1 refused, 23 would upgrade | `20261212T124022.734115Z-upgrade` |
| 2026-12-12 13:52:55 | production | 45.9 | `upgrade --apply --online` | failed: Exit (exit 1) | 1 failed, 22 published, 1 refused | `20261212T135241.851523Z-upgrade` |
| 2026-12-12 14:39:32 | production | 5.4 | `upgrade --apply --online -n just-dna-seq -m cancer -j 1` | ok | 1 published | `20261212T143916.626773Z-upgrade` |
| 2026-12-13 16:06:55 | polygon | 23.4 | `upgrade --dry-run --compile --online` | ok | 51 would upgrade | `20261213T160654.265569Z-upgrade` |
| 2026-12-13 16:31:04 | polygon | 10.4 | `upgrade --apply --online` | ok | 51 published | `20261213T163103.582421Z-upgrade` |
| 2026-12-13 16:44:03 | production | 58.9 | `upgrade --dry-run --compile --online` | ok | 1 refused, 23 would upgrade | `20261213T164333.557129Z-upgrade` |
| 2026-12-13 17:43:40 | production | 34.5 | `upgrade --apply --online` | failed: Exit (exit 1) | 2 failed, 21 published, 1 refused | `20261213T174322.479541Z-upgrade` |
| 2026-12-13 18:18:59 | production | 0.6 | `upgrade --apply --online -n eric-mods -m lactose_tolerance -j 1` | ok | 1 published | `20261213T181841.510253Z-upgrade` |
| 2026-12-13 18:19:52 | production | 5.4 | `upgrade --apply --online -n just-dna-seq -m cancer -j 1` | ok | 1 published | `20261213T181935.101141Z-upgrade` |
| 2026-12-21 13:49:46 | polygon | 45.2 | `upgrade --dry-run --compile` | ok | 63 would upgrade | `20261221T134945.302741Z-upgrade` |
| 2026-12-21 14:36:48 | polygon | 16.1 | `upgrade --apply` | ok | 63 published | `20261221T143647.003526Z-upgrade` |
| 2026-12-21 13:56:06 | production | 90.3 | `upgrade --dry-run --compile` | ok | 33 would upgrade | `20261221T135535.040879Z-upgrade` |
| 2026-12-21 15:28:01 | production | 57.2 | `upgrade --apply` | ok | 33 published | `20261221T152741.066369Z-upgrade` |
| 2026-12-23 19:55:50 | polygon | 15.3 | `upgrade --dry-run --compile --jobs 3` | ok | 64 would upgrade | `20261223T195545.815213Z-upgrade` |
| 2026-12-23 20:11:12 | polygon | 8.9 | `upgrade --apply` | ok | 64 published | `20261223T201110.840352Z-upgrade` |
| 2026-12-23 20:11:33 | production | 63.4 | `upgrade --dry-run --compile --jobs 3` | ok | 33 would upgrade | `20261223T201103.663424Z-upgrade` |
| 2026-12-23 21:15:28 | production | 58.7 | `upgrade --apply` | ok | 33 published | `20261223T211458.214170Z-upgrade` |
