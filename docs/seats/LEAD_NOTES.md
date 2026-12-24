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
- **Worktrees:** `.worktrees/<name>`, locked while in use, each with its own venv (`readlink .venv` before any sync: a
  shared one put a branch into main's venv on 2026-12-20).
- **Boxes:** both on whale, units `registry-production` (3555, `/home/seats/just-dna-marketplace`, `--mode prod`) and
  `registry-polygon` (3655, `/home/seats/staging/just-dna-registry`, `--mode test`), git clones run as `uv run --no-sync
  registry ...`, one shared cache `/data/seats/dna-cache`. A `warm-caches --apply` on one serves both.
- **Kit pin:** `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z`, then `bin/automode.py --check`
  (`--apply` on stale). At v0.1.409 since 2026-12-23.
- **Commit by path on main** (`git commit --only -- <paths>`); a new script needs `git update-index --chmod=+x`.
- **A wake with no new fact gets one line; a report opens with the next action**, about 8 lines, never the last one
  restated (desk #612, #727).
- **Lessons that keep costing:** read a verification check's `checked_at`/`producer`, never its presence; rehearse the
  whole chain (compile included) before promising an outcome; say per module what a prod command publishes and holds;
  read the installed symbol before writing a roadmap fact; read `reasons_act` before saying a
  floor needs no sweep; grep the tests for the old answer before changing one
  (V36's route test, 2026-12-22).
- Trust register: ask the person once more on 2027-02-04 (2026-11-04: "ask me in 3 months").

## Now (2026-12-24, 03:30 CET)

- **0.43.0 is live on both boxes** since 03:04 and 03:05 CET (desk #971, its default). `project-drafted` ran on both: 423 and 216
  versions, none failed. No sweep. The first publish on it, `just-dna-seq/bones_joints_pain@0.1.0`, answered 201 at 03:07.
- **Urgent, under way: 0.43.1** (branch and worktree `0.43.1`, venv of `0.43`, cut at a4ed68f). Every release since the first ran
  all requests on one SQLite connection, so requests running together read each other's rows: 500s, false 404s, another module's page,
  **and a key read as another account's, with nothing raised** (890 of 140,000 lookups in a test). Now one connection per request.
  Reproduced live on the polygon on 0.43.0: 16 readers for 10 s gave 50 errors, 6 false 404s, 3 wrong pages. No trace of harm: every
  version with a recorded publisher (71 production, 131 polygon) was published by an account with the rights; a wrong *read* leaves none.
  - Suite on whale: `/home/seats/lead-run-0.43.1.log`. Green: merge `--no-ff` into main, `release-tail.py publish 0.43.1 --commit M
    --push --deploy` (a patch, ungated), repeat the burst of concurrent reads on the polygon, then production, count `unhandled error` in the journal.
  - Then: tell correspondence (consumers should move), the pm and the person. `IndexKeeper._commits` (ROADMAP, the store) comes before
    any box moves to the store.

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
- **D9, the HuggingFace store: branch `0.41`**, worktree `.worktrees/0.41` (locked), venv `/just-dna-cache/venvs/0.41`. The
  design is in that branch's ROADMAP, under the item. **Everything is built**: index, keeper, offline reader, and since
  6a835a5 the commit per version (item 1) and the move, `registry fill-store` (item 8). Its dry run over a copy of
  production's catalog: 182 versions whole, no stored manifest unlike the catalog's, 1.45 GB, 33 commits.
  - **0.41.0 is published** and tagged (merge 9a51091); correspondence told (654343954). **Deploy: desk #963**, tonight, no sweep
    of its own.
  - **The live rehearsal (item 7), desk #951: run once on 2026-12-23, 8 of 9 steps passed.** `revert-run` restored all 16 files, then
    read them as missing from `HfFileSystem`'s remembered listing. Fixed on `0.43` (reads name the head commit). **A second run
    waits on the person: desk #965**, `bash ~/moves/run-965.sh`, from `origin/0.43` (run-951.sh is the same trial); auto mode refuses it to this seat, so never run it
    here another way. Output in `~/moves/965.txt` (or `951.txt`), the first run's in `951.first.txt`. Changes showed in 1 to 5 s. Three of the undo's
    16 one-file commits stalled 30 s each, cause unknown. No box moves to the store before 0.43.
  - **After it passes**: the person's fine-grained key for production, as its own `**Your move:**`, then
    production's move by `docs/UPGRADE.md`, and the repo's name goes into `INTEGRATION_0_41.md`.
- The pm accepted the one departure, the index in a commit of its own (654383965).
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`), read by both boxes. **Rebuild it after any
  Ensembl pull** (`warm-caches --lane ensembl_rsid_index --apply` from 0.40): it pins the core, and a stale one is a silent
  return to the 17 s scan.
- **`docs/ROUTES.md` is on main** (3b059a4): generated, a test holds it. A route added on any branch regenerates it.
- **Main's `.venv` is empty** (since 2026-12-23 00:16, cause not found): run main's tests with the 0.40 venv and `PYTHONPATH=src`.
- The weekly dependency bump (39102a2) and the pm's four 0.39 residuals (95b58e2) are on `0.43`; next bump about 2026-12-31. duckdb 2 waits until both servers run one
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
- Scratch on whale, mine: `~/lead-0392`, `~/lead-0392-old`, `~/lead-0392-run`.

## Open with the person

- Desk #971: 0.43.0's deploy. Default: 2026-12-24 03:00 CET.
- Desk #965: run the store trial once more (above). Default: nothing runs.
- **`just-dna-seq` is an org on production since 2026-12-23**, owners winternewt and antonkulaga (the person's ask of 2026-12-15; until
  now they owned only the namespace, and the account was a plain user). Run `20261223T163912.899809Z-make-org`, undone by `revert-run`;
  the script is `/data/seats/lead-org/make_org.py` on whale. Its older shared keys still work. No command turns a user account
  into an org: `issue-key --type org` does, and mints a key with it. The polygon's `just-dna-seq` is a plain user still.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Desk #919 (retro of 2026-12-20), its habit #920 and process items #921-#923, which go ahead 2026-12-24 unless
  refused: own venv per worktree with a guard in release-tail; promised dates checked against the deploy rule before
  posting; probe the box before saying live. Desk #683 (second retro's epic) is open with no comment.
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
