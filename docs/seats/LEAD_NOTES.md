# Lead — notes

The lead seat's working state, rewritten to the present before a reset (`docs/seats/LEAD.md`, "Before a reset").
Diary: LEAD_DIARY.md. History lives in git: `git log -p docs/seats/LEAD_NOTES.md` (ff9b9d9 holds the 0.36 to 0.39
log, the version before 2026-12-06 the 0.27 to 0.36 one), the changelog and the roadmap.

## Standing

- **Daily, first turn of the day: re-check every open desk question of this seat against live state** (the person,
  2026-11-14). List: `gh issue list -R fogbank-isles/desk --state open --label repo:just-dna-registry --label seat:lead`.
  Read each fact where it lives. An `**Update:**` only when a fact changed; moved: refile (ask-desk) and withdraw the
  old as `moot: superseded by #N`. Post with `sh $K/bin/py.sh $K/classes/desk/post.py fogbank-isles/desk --issue N --from just-dna-registry/lead FILE`.
- **Grants:** a patch or a minor publishes and deploys as soon as PyPI serves it, a minor with its sweep, no desk item (D1, D16);
  a major is the person's.
- **A patch, end to end:** branch and worktree; quick guards (`tests/test_startup.py tests/test_proxy_coverage.py
  tests/test_changelog_stamp.py tests/test_caches_api.py`); heading `## [X] — unreleased`;
  `python3 scripts/release-tail.py cut X --push`; `suite X`; wait with `detached-run.py wait` in the background; merge
  `--no-ff` into main and push; `uv run --no-sync python scripts/release-tail.py publish X --commit M --push --deploy`.
  A minor is stamped by hand and deployed with `--minor`.
- **Tests:** never judge by machine load (kit D255, a hook refuses `uptime`). Anything over a minute goes to whale: `sh scripts/whale-tests.sh tests/test_x.py ...` (uncommitted edits included), `VENV=` for another
  environment there. Selecting with `-k` matches the file name too (`-k cli` took all of `test_client_sdk.py`).
  Here: `PYTHONPATH=src JUST_DNA_PIPELINES_CACHE_DIR=/just-dna-cache nice -n 18 uv run --no-sync pytest -p
  no:cacheprovider --basetemp=/just-dna-cache/pytest-<tag>`. The suite's own lane copy on whale (`~/lead-cache`, 17 GB) is
  removed at its end, so a test run there without it fails for want of lanes, not for a bug.
- **2027-01-03 to 01-10, tests on october go through the shared queue** (the person's trial, 658284640): `nice -n 18 kit-run.sh bin/queue-test.py -n 2 -- -q tests/test_X.py` from the repository's root. Whale runs are not in it.
- **A run not started by `detached-run.py start` has no LOG.pid**, so `wait` reads it as ended at once (2026-12-24).
- **Worktrees:** `.worktrees/<name>`, locked while in use, each with its own venv (`readlink .venv` before any sync: a
  shared one put a branch into main's venv on 2026-12-20).
- **Boxes:** both on whale, units `registry-production` (3555, `/home/seats/just-dna-marketplace`, `--mode prod`) and
  `registry-polygon` (3655, `/home/seats/staging/just-dna-registry`, `--mode test`), git clones run as `uv run --no-sync
  registry ...`, one shared cache `/data/seats/dna-cache`. A `warm-caches --apply` on one serves both.
- **Kit pin:** `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z`, then `bin/automode.py --check`
  (`--apply` on stale). The version in force is the `ref` in `.claude/settings.local.json`. This moves only this clone's pin; october's machine-wide pin is agents-kit/tooling's.
- **Topics subscribed** (kit L709, 2026-12-30), beside the repository's channel and `agent-chat>general chat`: `agent-chat>0.16 preview`, `>upstream`, `>registry backup`, `>october disk`.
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

## Now (2027-01-01, 09:24 CET)

Both boxes serve 0.45.3 (published and deployed 12-31, 23:27 CET, no sweep). **Upstream cut 0.16.0 on 01-01 (701589e0 on their `main`, CI green); it is not on PyPI yet.**

**The order of work**
1. The preview's full suite on the cut is green (0c9f704 on 701589e0, 01-01 09:50 CET: 1624 passed, 17 skipped). **The sweep's rehearsal passed on both catalogs (01-01, 11:51 CET)**
   (`~/lead-rehearse-046.sh` on whale, log beside it): the polygon applied on a copy, 80 of 80, 77 min; production `--dry-run --compile`, 41 of 41, 64 min; none refused or held.
   Polygon drift worth reading: 86 subjects, all in `test-just-dna-curation` (`pathogenic` 58, `cancer` 16, `cardio` 12); no module authors an allele its subject lost (each checked against
   `variants.csv`), two are an rsID renamed on the same indel. Production: one subject, `gained_allele`. Nothing holds the real sweeps.
   Its log ends with a `401` on the store's index: 0.46 adds three catalog columns at first open, so the index refresh ran, and the script gives it no token on purpose. Keep it so in the next rehearsal.
   **Not covered by it:** production versions published after 01-01 10:47 CET (by 01-02 04:36: `dog_traits` 0.1.11 to 0.1.14, `brain_ageing` 0.1.6, `thrombophilia` 3.0.17, `lipidmetabolism` 3.0.18, `skin_looks` 0.5.4).
   Before production's real sweep, rehearse every module whose latest version is newer than that, on a fresh copy.
2. **0.46, as soon as PyPI serves 0.16.0**: merge the preview into `0.46`, pins to `~=0.16.0` and the lock, the changelog's preview line reworded and dated, suite, publish, `--minor` deploy (polygon first),
   the two sweeps, `scripts/sweep-check.py` on each. The pm's six document gaps (`docs/integration-ledger/0_16.md`) are written on the preview, 94cb78c. Told the pm (657706428): about 3 h from PyPI to the polygon's
   move, its sweep the same day, production that night at the latest. If PyPI has nothing by 2027-01-10, branch `0.46` ships alone and 0.16 becomes 0.47.
   **Both records act** (the ledger): one PATCH a module, every `resolution.csv` re-derived; no lane, no signature migration.
   **Production follows the polygon's sweep and waits for no app** (the pm's ruling of 12-30 from D16 and D17, 3e3e87c), just-dna-lite 0.3.30 out or not.
   **At the deploy tell correspondence two moments as they come**: the start of the polygon's sweep, and the planned hour of production's move (656860694, 656866542).
3. The note was called complete to correspondence on 01-01, for the subscribers (657593253). **When 0.46 is out**, tell it: it tells the authors of 78 and 89 citations about their settled quote misses (657706428).
4. **0.46.1, the first patch after 0.46** (the pm's item at the top of *Next registry version*, 657718484): `get_tarball` and `download` write nothing unverified, and the server does not pack a version
   short of a parquet. All five parts, and the pm's case for file kinds a later format attests (8483788), built on branch `0.46.1` (from `main`; worktree `.worktrees/0.46.1`, locked, no environment). After 0.46 is out: merge `main` in, suite, publish, deploy. No sweep.
5. duckdb 2 on its own night, ETA 01-08, once both servers run one release that locks 2.x (ROADMAP).
6. Next minor after 0.46, unattended: the card flag `trait_model` for a module that authors `model_terms.csv` (the pm, 658144342; sized in ROADMAP, "The card says a module carries its own model").

A watcher in this session waits for 0.16.0 on PyPI (absent 01-02 19:40 CET). It dies with the session or a reboot, as on 01-02 at 19:34: start it again at each resume.

**State of the branches**
- **`0.46`** (worktree `.worktrees/0.46`, locked, no environment; c941875, with `main` of 01-01): S51 (the `test-` rule at every door that creates a name), `revalidate --check-pmids` over every citing table, `/check`'s `quotes_not_found`,
  and the title-quote advice. Its last full suite alone: 9d67ead, 01-01, 1614 passed, 17 skipped.
- **`format-0.16-adoption`** (worktree `.worktrees/format-0.16`, locked, own environment, on 701589e0; 94cb78c): `0.46` plus upstream's half: eight authored tables, `IMAGE_MAGIC`, CPIC `definitions` (RM755), the card flags
  `heritability`, `condition_facts`, `ancestry_panel`, RM731's withheld rsIDs, a migration fix for databases older than 0.11. `whale-suite.sh` syncs its environment to the lock by itself.
- **A merge of `main` after a release can file `0.46`'s own changelog entries under the released heading** with no conflict (12-31): compare everything from that heading down with `main`.
- **Our own work goes on `0.46` and is merged into the preview, never the other way.** The pins stay at 0.15 until PyPI has 0.16.
- Checked for the sweep, 12-30: no version on either box has a file under 0.16's eight new names (catalog and store); none of the 41 and 80 latest versions carries `sv_extents`, so RM784 refuses none.
- Selected tests time out on october: `sh scripts/whale-tests.sh FILES` for 0.15, and for the preview with `VENV=/home/seats/lead-preview-format-0.16/.venv FORMAT=/home/seats/lead-preview-src-<commit>` before it.

**Facts that stay**
- **Production stores on HuggingFace since 2026-12-25 09:50 CET** (`just-dna-seq/registry`, desk #988, D9, D14, the grant in LEAD.md). 35 modules, 221
  versions, 2.0 GB, a second fill `0 to send`. Checked from outside: a `302` to the hub, a client before 0.41 gets the bytes, and download, archive and the store
  alone verify. The key is `HF_TOKEN` in production's `.env` (Anton's, `write` role). The disk's copy stays (`data/artifacts`): deleting it is the person's.
  **Back to disk** is `REGISTRY_STORAGE_BACKEND=local` and one restart, clean only while nothing was published since. A `registry` run from before the switch
  can no longer be reverted. The polygon stays on disk.
- **Production's backup covers the HuggingFace store since 2026-12-28 17:04 CET** (october-mx/sysadmin's job, `agent-chat>registry backup`): it failed 12-26 to 12-28 because it
  still read the disk copy. Set 20261228T160231Z checked by us: 346 of 346 versions, 2,297 files match their manifest. The first scheduled set passed (12-29 03:32 UTC, 346 versions).
  Keep or delete the disk copy is desk #1448 (the pm's). **A storage change on a box is told to the backup's owner first.**
- **Literature on 0.16 with archives read (RM774), measured on whale 2026-12-30** through `_literature_check`, the same three F1000 articles twice: every supplement is read now, 5 to 44 s an article when
  Europe PMC answers. When its full-text route times out, 89 and 106 s, nearly all of it its three 30 s attempts, then PMC's BioC text answers. Under the 300 s limit for one article; three such in one
  `/check` would pass it (`504`, nothing published or lost). Found by it: `/check` counted a settled miss and named no article, so 0.46 has `quotes_not_found`.
- **Test threads** (the person, 2026-12-25): each test process gets physical cores / workers / 2, at least 1 (`tests/thread_cap.py`, on main and 0.44).
- **Machine facts:** a seat's login on whale is `whale-seats` (plain `whale` hangs). `/data` on october is slow:
  uv's cache is `~/.cache/uv` since 2026-12-29 22:20 CET (the sysadmin's move; never export the old `/just-dna-cache/uv`). The 17 environments of finished releases were deleted 2026-12-29 (`0.45.2` and `format-0.16` stay). **Main's environment is `UV_PROJECT_ENVIRONMENT=/just-dna-cache/venvs/0.45.2`** (upstream 0.15.2, since 2026-12-28): use it for main's tests, `release-tail.py`, `sweep-check.py`; no PYTHONPATH.
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`), read by both boxes. **Rebuild it after any Ensembl pull**
  (`warm-caches --lane ensembl_rsid_index --apply`): a stale one is a silent return to the 17 s scan.
- **The `atlas` extra is installed on both boxes** (`REGISTRY_DEPLOY_EXTRAS="server compat atlas"`), and later moves keep it.
- **Known limit from 0.42's sweep:** `declared_derivation_reason` gives a table of authored rows only no reason, so a module of coordinate-only haplotype sites
  with a `ref` would miss RM601's fill (none exists today).
- Waiting on others: the pm on V14's exemption (654055812); upstream on RM678's "not uploaded" words for `draft_rows.csv` (655152937, correspondence relays).
- An audit of 12-26 left one finding: `/check` on a server with enrichment off; neither box runs so.
- The worktrees of finished releases and probes are merged and unlocked; removing them is the person's. Locked: `0.46`, `format-0.16`.
- Scratch, mine: on whale `~/lead-0392*`, `~/lead-preview-*` (`~/lead-preview-cache` is 23 GB, kept between runs), `~/lead-run-*`, `~/lead-fill-store-production*.log`, `~/lead-rehearse-045`; here `/just-dna-cache/lead-cpic-new`.

## Open with the person

- Desk #1448 (the pm's): delete production's old disk copy after seven complete nightly sets in a row, or keep it. Default: it stays. 12-29 to 01-02 are nights 1 to 5; read `ssh whale-seats ls
  /data/backups/registry/production` for `.failed`. Delete only on their word, after comparing the files with the hub once more.
- **`just-dna-seq` is an org on production since 2026-12-23**, owners winternewt and antonkulaga (the person's ask of 2026-12-15; until
  now they owned only the namespace, and the account was a plain user). Run `20261223T163912.899809Z-make-org`, undone by `revert-run`;
  the script is `/data/seats/lead-org/make_org.py` on whale. Its older shared keys still work. No command turns a user account
  into an org: `issue-key --type org` does, and mints a key with it. The polygon's `just-dna-seq` is a plain user still.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Desk #919 (retro of 2026-12-20): #921, #922 and #923 answered (D12); #920 withdrawn 12-28, its habit kept. #683 is merged into #1388 (retro backlog). Checked 2026-12-28.
- Branches held only by worktrees the person must remove: 0.34 to 0.39; `git branch -d` once gone.

## Retro

Retros so far: 2026-12-06 (#609), 12-10 (#683), 12-14 (#792), 12-19 (#874), 12-21 over 12-20 (#919), 12-27 over 12-21 to 12-26 (#1375). Their items are built
or in Standing. Habits kept: act on the obvious reading on the polygon at once, production waits for the person's word;
answer first; ask a measurement's owner before raising a limit; any run over 10 minutes detached with a waiter; a question
sent mid-work is answered in the next message.

**Items of #1375 are built, both on `main` (2026-12-27):**
- **After every sweep: `scripts/sweep-check.py BOX [--expect KIND:NS/NAME]`** (with the release's environment, as `release-tail.py`). It compares closures, signatures and
  variant counts with the forecast, and downloads three versions through the server and, for production, the store. Few on purpose: a served parquet counts in the module's public download number.
- **To follow an upstream commit: `scripts/preview-follow.py COMMIT --worktree W --probe MODULE:NAME`** (`git fetch` in the upstream clone first; `UV_CACHE_DIR` as above). `--clone lead-preview-045` for this one.
Kept as habits: audit, fixes, full suite, then the note to consumers, in that order; a request of the person's is done when each part is read back from the live server; before asking them for a manual step, look at
the box's key names and their earlier answers; a claim about our code sent to another seat is read off the line first; clock times come from `date`; no `timeout` of ours around a command that writes state.
Kit #2078: a held release still wakes this seat.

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
| 2026-12-25 23:03:56 | polygon | 12.7 | `upgrade --apply` | ok | 68 published | `20261225T230353.980883Z-upgrade` |
| 2026-12-25 23:21:34 | production | 66.8 | `upgrade --apply` | ok | 35 published | `20261225T232100.958766Z-upgrade` |
| 2026-12-26 01:19:00 | polygon | 0.3 | `upgrade --dry-run` | ok | 68 would upgrade | `20261226T011858.429664Z-upgrade` |
| 2026-12-27 17:45:17 | polygon | 18.0 | `upgrade --apply` | ok | 67 published | `20261227T174514.772142Z-upgrade` |
| 2026-12-27 20:10:39 | production | 78.8 | `upgrade --apply` | ok | 38 published | `20261227T201003.277422Z-upgrade` |
