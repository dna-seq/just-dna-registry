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
  (`--apply` on stale). At v0.1.405 since 2026-12-23.
- **Commit by path on main** (`git commit --only -- <paths>`); a new script needs `git update-index --chmod=+x`.
- **A wake with no new fact gets one line; a report opens with the next action**, about 8 lines, never the last one
  restated (desk #612, #727).
- **Lessons that keep costing:** read a verification check's `checked_at`/`producer`, never its presence; rehearse the
  whole chain (compile included) before promising an outcome; say per module what a prod command publishes and holds;
  read the installed symbol before writing a roadmap fact; grep the tests for the old answer before changing one
  (V36's route test, 2026-12-22).
- Trust register: ask the person once more on 2027-02-04 (2026-11-04: "ask me in 3 months").

## Now (2026-12-23, 04:20 CET)

- **0.39.2 done**: suite green, on PyPI, tagged v0.39.2, both boxes serve it.
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`, 5.7 GB), both boxes read it: a snapshot-only
  `/hint/variant` went from 17 s to 0.9 s. Built with `just-dna-enricher cache rebuild --only ensembl_rsid_index --out
  /data/seats/dna-cache` (6 minutes; `warm-caches --lane` declines it until 0.40). **Rebuild it after any Ensembl pull**:
  it pins the core, and a stale one is a silent return to the scan.
- **0.39.3** (branch 0.39.3, 618af60, worktree `.worktrees/0.39.1`): first suite red on one test that read the box's own
  lanes and met the new index; fixed. Second suite started 04:35 CET, log `/home/seats/lead-run-0.39.3.log`. **A suite now
  takes about 25 minutes, not 97** (the index). Green: merge, publish, deploy, then `warm-caches --apply` once on whale
  (installs `httpfs`, V28).
- **october shuts down 2026-12-23 08:50 CET**: start no publish or deploy that cannot finish before.
- U1/U2 settled (ROADMAP). **Next**: cap `duckdb<2` before the next lock upgrade (~2026-12-24).
- **0.40.0, code complete** (branch 0.40, locked worktree `.worktrees/0.40`, venv `/just-dna-cache/venvs/0.40`): the whole
  ledger minor, `warm-caches --lane` for the rsID index, `docs/INTEGRATION_0_40.md`. No format move, no sweep. Then: its
  suite (**only once 0.39.3's is done**: `suite` checks out the clone under a running one), the desk item, publish, and
  the deploy at 03:00 CET (`publish --minor`?: read `release-tail.py publish --help`). Whale's suite skips the
  AlphaGenome test (the lane is not copied); october ran it on the real lane 2026-12-23. After it D9, `unattended`.
- **Integration notes owed**: 0.37 and 0.36 (`docs/DECISIONS.md` D4). The next adoption is format 0.13: the pm scopes
  it from upstream's draft note; `docs/seats/LEAD.md`, "The integration pattern", says how it is built.
- **Suite speed**: compare 0.39.3's `seconds.txt` with 0.39.2's (`~/lead-run-*/seconds.txt` on whale) before cutting any snapshot.
- Waiting on others: the pm on V14's exemption and V20's size (654055812).
- Scratch on whale, mine: `~/lead-0392`, `~/lead-0392-old`, `~/lead-0392-run`.

## Open with the person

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
