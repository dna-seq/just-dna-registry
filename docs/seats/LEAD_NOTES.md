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
- **A run not started by `detached-run.py start` has no LOG.pid**, so `wait` reads it as ended at once (2026-12-24).
- **Worktrees:** `.worktrees/<name>`, locked while in use, each with its own venv (`readlink .venv` before any sync: a
  shared one put a branch into main's venv on 2026-12-20).
- **Boxes:** both on whale, units `registry-production` (3555, `/home/seats/just-dna-marketplace`, `--mode prod`) and
  `registry-polygon` (3655, `/home/seats/staging/just-dna-registry`, `--mode test`), git clones run as `uv run --no-sync
  registry ...`, one shared cache `/data/seats/dna-cache`. A `warm-caches --apply` on one serves both.
- **Kit pin:** `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z`, then `bin/automode.py --check`
  (`--apply` on stale). The version in force is the `ref` in `.claude/settings.local.json`.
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

## Now (2026-12-29, 21:00 CET)

- **0.45.1 is on PyPI, tagged (21dba5e), and live on both boxes** since 22:30 CET; suite 1579 passed. It carries enricher 0.15.1 (RM753, RM754), Eliot's removal, the test-data warning and the 0.15
  ledger's gaps 2 to 9. No sweep. The rebuilt `cpic` lane (`cpic_snapshot_1e49c41a9993`) serves both boxes: a live CYP2C9 phenytoin draft writes no drug advice and names HLA-B on each.
- **Production moved to 0.45 on the person's word** (desk #1379, "2", D17) at 21:08 CET and is swept: 38 of 38 in 79 minutes, `sweep-check.py production` clean. Slowest `just-dna-seq/pathogenic`, 52.6 minutes, under the hour
  at which upstream's RM467 reopens. just-dna-lite 0.3.28 is out since 21:48 CET and reads production.
- Nothing of 0.45 is open. `whale-seats:~/lead-rehearse-045` and `/just-dna-cache/lead-cpic-new` are scratch, mine to remove. After 0.45.1's move the boxes' environments still hold the unused `eliot` package: harmless.
- **Production stores on HuggingFace since 2026-12-25 09:50 CET** (`just-dna-seq/registry`, desk #988, D9, D14, the grant in LEAD.md). 35 modules, 221
  versions, 2.0 GB, a second fill `0 to send`. Checked from outside: a `302` to the hub, a client before 0.41 gets the bytes, and download, archive and the store
  alone verify. The key is `HF_TOKEN` in production's `.env` (Anton's, `write` role). The disk's copy stays (`data/artifacts`): deleting it is the person's.
  **Back to disk** is `REGISTRY_STORAGE_BACKEND=local` and one restart, clean only while nothing was published since. A `registry` run from before the switch
  can no longer be reverted. The polygon stays on disk.
- **Production's backup covers the HuggingFace store since 2026-12-28 17:04 CET** (october-mx/sysadmin's job, `agent-chat>registry backup`): it failed 12-26 to 12-28 because it
  still read the disk copy. Set 20261228T160231Z checked by us: 346 of 346 versions, 2,297 files match their manifest. The first scheduled set passed (12-29 03:32 UTC, 346 versions).
  Keep or delete the disk copy is desk #1448 (the pm's). **A storage change on a box is told to the backup's owner first.**
- **0.46 is open on branch `0.46`** (worktree `.worktrees/0.46`, locked): S51 is built (the `test-` rule at every door that creates a name), `docs/INTEGRATION_0_46.md` is a draft. It waits for
  upstream's 0.16 cut date until 2027-01-10; with none by then it ships alone and 0.16 becomes 0.47 (the pm's sizing). When adopting: ROADMAP's 0.46 items 1 to 4, the pm's two checks (`/drafts` path, literature time).
- **The 0.16 preview is on branch `format-0.16-adoption`** (off `0.46`, worktree `.worktrees/format-0.16`, locked, own environment, upstream 6513ab5a, 12-30 07:55 CET,
  2026-12-30). Built: the eight new authored tables (publish, sweep, download), `IMAGE_MAGIC`, `definitions` on CPIC drafts (RM755), a path-free `/drafts` refusal for a
  contradicting species (RM742), the note's **[0.16]** half. On `0.46` itself since S51: `revalidate --check-pmids` reads `meta.csv` and the other citing non-kinds (0dcc126).
  0.46 ships without 0.16 if need be, so **our own work goes on `0.46` and is merged into the preview branch, never the other way**. The pins stay at 0.15 until PyPI has 0.16.
  Suites on whale: green on dc9bbfda, d7883652 and 1ff03651 (80ee479, 1611 passed). 63c7006 on c83e79d0: 1609 passed, 3 red for one cause, a stand-in in
  `tests/test_enrich_service.py` without RM731's fields, fixed in 26393aa (that file alone rerun: 71 passed). fc522c1 on 51fff045: 1610 passed, 3 red for one cause, S51's door test
  not knowing S52's warning on the polygon, fixed in bd4a5e0. 3ccbbff, with `quotes_not_found` (8a543f6 on `0.46`): green, 1615 passed.
  df0c564 (S53 in) on b8c9944e: green, 1622 passed. **Upstream expects its cut about 2027-01-03, not before 12-31** (656570768), so 0.46 ships with 0.16. Its review round 1 is
  fixed in 6513ab5a (RM775 to RM790); publish no module enriched with an earlier 0.16 commit. 5b62031 on it: green, 1622 passed. RM784's new refusal
  (two extents of one haplotype allele) reaches no module: none of the 41 and 80 latest versions carries `sv_extents` (12-30).
  The ancestry tables stay (just-vcf's yes, 656603535). No version on either box has a file under 0.16's eight
  new names, in the catalog or in the store (12-30; the production store by correspondence, the polygon's 12,981 files by us). Built since: 80ee479 is the pm's item 6 (`heritability`, `condition_facts`, `ancestry_panel` in a card's `facts`, as `has_*`
  filters and in the console, and a migration fix for a database older than 0.11, which neither box is); d89fe1c is RM731 (why Ensembl gave an animal's rsID no position).
  **RM674 and RM785 (mirrored indels) leave 0.16 for 0.17** (upstream, 656741617, 12-30): no sweep reason from them. At the cut read the release records for any other.
  The removal was not on their branch at ceb058ec (16:10 CET), so no preview run on that commit: the next one follows the removal. Test files here time out on october: `VENV=/home/seats/lead-preview-format-0.16/.venv
  FORMAT=/home/seats/lead-preview-src-<commit> sh scripts/whale-tests.sh FILES`. RM774 (supplements inside an archive) and RM653 part 3 (`auc` rows) are in 51fff045: no code of ours moved, the note names both. To follow again:
  `python3 scripts/preview-follow.py origin/0.16 --worktree .worktrees/format-0.16 --probe just_dna_enricher.enrich.outcome:VALID_SPECIES_WITHHELD_REASONS` .
- **Production moves to 0.46 only after just-dna-lite 0.3.30 is out** (their correspondence, 656505450): 0.3.29 and older can still derive a `test-` handle, which 0.46 refuses there.
  The polygon does not wait. Correspondence says when 0.3.30 is out.
- **Literature on 0.16 with archives read (RM774), measured on whale 2026-12-30** through `_literature_check`, the same three F1000 articles twice: every supplement is read now, 5 to 44 s an article when
  Europe PMC answers. When its full-text route times out, 89 and 106 s, nearly all of it its three 30 s attempts, then PMC's BioC text answers. Under the 300 s limit for one article; three such in one
  `/check` would pass it (`504`, nothing published or lost). Found by it: `/check` counted a settled miss and named no article, so 0.46 has `quotes_not_found`.
- S52 (f593073) is on `main` and merged into `0.46` (04db7c1) and the preview (a7e793b), 12-30. S53 (8151001) too, the same night (a5c77c2; card, migration and door tests green there, 24). The full suite over S53 on 0.15 runs with the 12-31 bump: no 0.45.3 before it.
- **0.45.2 is on PyPI, tagged (e07dae0), and live on both boxes** since 12-28 evening: S50's logo check and upstream 0.15.2, no sweep. Merged from its worktree,
  since the main checkout held correspondence's `HEAD` guard uncommitted; since merged. The guard is on main (b672325); it, FastAPI 0.170 and upstream 0.15.3 go in the 12-31 bump (no `~/` cache setting on either box, so RM749 moves nothing).
- The 0.45 and 0.15-preview worktrees (`0.45`, `0.45.1`, `eliot`, `format-0.15`, `0.44.1`) are merged and unlocked; removing them is the person's. An audit of 12-26 left one finding: `/check` on a server with enrichment off; neither box runs so.
- **ETAs given the pm** (the roadmap holds them): duckdb 2 on its own night, 01-08. Eliot is done, in 0.45.1.
- **Test threads** (the person, 2026-12-25): each test process gets physical cores / workers / 2, at least 1 (`tests/thread_cap.py`, on main and 0.44).
- **Machine facts:** a seat's login on whale is `whale-seats` (plain `whale` hangs). `/data` on october is slow:
  uv's cache is `~/.cache/uv` since 2026-12-29 22:20 CET (the sysadmin's move; never export the old `/just-dna-cache/uv`). The 17 environments of finished releases were deleted 2026-12-29 (`0.45.2` and `format-0.16` stay). **Main's environment is `UV_PROJECT_ENVIRONMENT=/just-dna-cache/venvs/0.45.2`** (upstream 0.15.2, since 2026-12-28): use it for main's tests, `release-tail.py`, `sweep-check.py`; no PYTHONPATH.
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`), read by both boxes. **Rebuild it after any Ensembl pull**
  (`warm-caches --lane ensembl_rsid_index --apply`): a stale one is a silent return to the 17 s scan.
- **The `atlas` extra is installed on both boxes** (`REGISTRY_DEPLOY_EXTRAS="server compat atlas"`), and later moves keep it.
- **Known limit from 0.42's sweep:** `declared_derivation_reason` gives a table of authored rows only no reason, so a module of coordinate-only haplotype sites
  with a `ref` would miss RM601's fill (none exists today).
- Weekly dependency bump next about 2026-12-31; duckdb 2 waits until both servers run one release that locks 2.x (ROADMAP).
- Waiting on others: the pm on V14's exemption (654055812); upstream on RM678's "not uploaded" words for `draft_rows.csv` (655152937, correspondence relays).
- Scratch on whale, mine: `~/lead-0392*`, `~/lead-preview-*` (`~/lead-preview-cache` is 23 GB, kept between runs), `~/lead-run-*`, `~/lead-fill-store-production*.log`.

## Open with the person

- Desk #1448 (the pm's): delete production's old disk copy after seven complete nightly sets in a row, or keep it. Default: it stays. 12-29 and 12-30 are nights 1 and 2; read `ssh whale-seats ls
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
