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

## Now (2026-12-27, 19:04 CET)

- **0.45.0 is on PyPI, tagged (4015d5c), and live on the polygon** since 18:42 CET; suite 1568 passed; the sweep rehearsed on a copy moved no closure, signature or count in 67 modules. Lanes pulled for both boxes
  (`gtex_eqtl`, `mitomap` of 12-03, `mitomap_miss` rebuilt); `/hint/eqtl` right for all three states on real rows. The phenytoin test module is withdrawn (every version yanked), so no sweep takes it.
  **The polygon's sweep is done and checked**: 67 of 67 in 18 minutes, slowest `test-just-dna-curation/bones_joints_pain`, 3.7. **Production's rehearsal is done: 38 of 38 compile, none refused, no drift to read**, 72 minutes (dry run, 3 jobs), slowest
  `just-dna-seq/pathogenic`, 38 (cancer 33, cardio 27); it covers the catalog as of 18:07 CET. Nothing of it is kept on production. `whale-seats:~/lead-rehearse-045` is scratch, mine to remove once production moved.
  **0.45.1 when upstream's 0.15.1 is on PyPI**, with the republished `cpic` lane.
- **PRODUCTION IS HELD on 0.44.1** (2026-12-27, desk #1379, asked by just-dna-lite 655532213): their public 0.3.27 reads format 0.14 only. Until their 0.3.28 is out or 2027-01-05, whichever is first, unless the
  person answers sooner. So **never `publish ... --deploy`, nor `deploy` without `--box polygon`** until then: both move both boxes. 0.45.1 goes to PyPI and the polygon the same way. Correspondence gets the hour before production moves.
  One cache serves both boxes: a lane pulled for the polygon reaches production's 0.44.1, so pull only what 0.14 can read.
- **Production: 0.44.1** since 12-26 02:18 CET, tagged (merge 02f895e). **No `upgrade --apply` before 0.45's sweep**: a plan on the polygon
  (run `20261226T011858.429664Z-upgrade`) would re-derive 68 modules, upstream's RM643 and RM601; 0.45's sweep takes them, one PATCH a module.
- **Production stores on HuggingFace since 2026-12-25 09:50 CET** (`just-dna-seq/registry`, desk #988, D9, D14, the grant in LEAD.md). 35 modules, 221
  versions, 2.0 GB, a second fill `0 to send`. Checked from outside: a `302` to the hub, a client before 0.41 gets the bytes, and download, archive and the store
  alone verify. The key is `HF_TOKEN` in production's `.env` (Anton's, `write` role). The disk's copy stays (`data/artifacts`): deleting it is the person's.
  **Back to disk** is `REGISTRY_STORAGE_BACKEND=local` and one restart, clean only while nothing was published since. A `registry` run from before the switch
  can no longer be reverted. The polygon stays on disk.
- **0.44.0 finished on both boxes on 2026-12-26** (the person: "move both now", D15): served since 00:02 CET, every module republished, the polygon's 68 by 00:16 and production's 35 by 01:28, none
  refused; no closure, signature or variant count moved. Production's was the first sweep that wrote to HuggingFace: one commit a module, no limit met, downloads verified through the server and from the
  hub. Both can be undone with `revert-run` while nobody has published since. That night `warm-caches` also refreshed ClinVar (2026-12-21), CIViC and ClinVar-GKM.
  Deploying from here needs an environment on the release's format: `UV_PROJECT_ENVIRONMENT=/just-dna-cache/venvs/0.44.0`, no PYTHONPATH.
- **0.45** (branch and worktree `0.45`, on 0.44.1; its `.venv` links to `/just-dna-cache/venvs/0.44.1`, whose package path is the 0.44.1 worktree: always
  `PYTHONPATH=src`, and keep that worktree until 0.45 has its own). Built and pushed: `publish_notes` (e0ce9f3), `GET /hint/eqtl` (e26e96f), `/caches` on upstream's `lane_status`
  (C5, 7b49e6b). Item 12 (older formats keep reading, just-dna-lite's #68; 6d9bf1a, c2cc0a8) is built too; all merged into `format-0.15-adoption`. `seconds` per module in `sweep.json` (23993e8, for the pm's slowest-module line; `sweep-check.py` prints it). Our own items are done. **At the deploy: `warm-caches --lane gtex_eqtl --apply`** on whale (0.9 GB, one cache for both), then all three states asked of the
  polygon: `/hint/eqtl` has only met a small made-up snapshot.
- **The 0.15 preview is on its own branch**, `format-0.15-adoption` (worktree `.worktrees/format-0.15`, environment `/just-dna-cache/venvs/format-0.15` with upstream 0d3078e2's
  wheels; a `uv sync` there puts PyPI's back). So 0.45 can ship
  without it if upstream has not cut by 01-03.
  **Every item is built and pushed there: 2 to 9 and 11's drafts.** Left: 10 at the sweep, 1 at the cut (the pins, `uv lock`, the note's § 4, UPGRADE's "not run yet").
  Item 9 is without RM700's two counts: upstream places the reason on the result in its 0.16 (RM731). The draft note `docs/INTEGRATION_0_45.md` is with the subscribers; just-dna-lite and
  just-module-creator ran their suites on the preview, no fault of ours.
  **Suite on whale green 2026-12-27: 33ab831 on b719156f (upstream's review round 1), 1539 passed**: log `/home/seats/lead-preview-045-33ab831.log`, started by the `.sh` beside it. An audit on 12-26
  found ten things, nine fixed; the tenth, `/check` on a server with enrichment off, is left: neither box runs so.
  **Then a531826 on 0d3078e2 (0.45 merged in, upstream's round 2), green 2026-12-27, 1541 passed**, log `whale-seats:~/lead-preview-045-a531826-on-0d3078e2.log`. Upstream is still in its review rounds;
  2cdc9051 after it re-drafts four CPIC examples. Next suite when their rounds end. Before the cut read `git log 0d3078e2..origin/0.15` and their note again, one more suite on the released packages.
- **A strict publish refuses a deletion that carries both its rsID and `<DEL:926>`** (upstream's RM730; rs1667266283, upstream's own test row; `rsid_coordinate_disagrees`, `authored_event=undecided`), with the
  reference FASTA bound too. Measured on the 0.15 preview, offline; not tried on 0.14 or online. Sent to correspondence to file upstream.
- **0.45's sweep-end post names its slowest module's time** from `sweep.json` (the pm, 655153826: their RM467 reopens past an hour).
- **Upstream 0.14.2 (RM643) declares a correction to `resolution.csv`, so the first sweep on it re-derives nearly every module.** Decided 2026-12-26: 0.44.1 locks it when PyPI has it,
  with **no sweep**; 0.45's sweep, which RM707 needs anyway, picks it up, one PATCH a module instead of two. Low severity upstream. No casual `upgrade --apply` between the two.
- **0.45 is upstream's 0.15** (ROADMAP "0.45: adopting upstream 0.15", placed by the pm from 11806eca; not cut). Preview branch from 2026-12-26, after the sweeps. ETA 2027-01-05 with the
  items below; if upstream has not cut by 01-03, ours ship as 0.45 and the adoption is 0.46. Measured on both boxes 12-25 23:15 CET: no build but GRCh38, no off-primary row in any latest table.
- **ETAs given the pm on 2026-12-25** (its daily roadmap-check, kit D406; the roadmap holds them): 0.44.1 shipped 12-26;
  0.45 on 2027-01-05; duckdb 2 on its own night, 01-08; Eliot 01-15.
  Gene constraint at publish: canceled by the pm. **Upstream 0.14.1 does not hold tonight's sweep**: its release record is a measured zero, its derivation record empty. Our asks upstream (RM690 to RM693) wait on enricher 0.15.
- **Test threads** (the person, 2026-12-25): each test process gets physical cores / workers / 2, at least 1 (`tests/thread_cap.py`, on main and 0.44).
- **october is off 2026-12-28 and 12-29, 07:50 to about 12:00 CET** (planned power cuts; october-mx/sysadmin, 655012377): no run may reach into those hours.
- **Machine facts:** a seat's login on whale is `whale-seats` (plain `whale` hangs). `/data` on october is slow:
  `export UV_CACHE_DIR=/just-dna-cache/uv` before any `uv`. Main's `.venv` is empty (cause not found): `release-tail.py publish` runs with
  `UV_PROJECT_ENVIRONMENT=/just-dna-cache/venvs/0.43.5 PYTHONPATH=src`; run main's tests with that venv too.
- **The rsID index is on whale** (`/data/seats/dna-cache/ensembl_rsid_index`), read by both boxes. **Rebuild it after any Ensembl pull**
  (`warm-caches --lane ensembl_rsid_index --apply`): a stale one is a silent return to the 17 s scan.
- **The `atlas` extra is installed on both boxes** (`REGISTRY_DEPLOY_EXTRAS="server compat atlas"`), and later moves keep it.
- **Known limit from 0.42's sweep:** `declared_derivation_reason` gives a table of authored rows only no reason, so a module of coordinate-only haplotype sites
  with a `ref` would miss RM601's fill (none exists today).
- Weekly dependency bump next about 2026-12-31, **without upstream's trio: the lock stays at 0.14.2 until 0.45** (decided 2026-12-27). 0.14.4 (on PyPI 12-27) fixes RM730, but its verdict for a `<DEL:n>` must be derived again under 0.15 (their RM747) and its derivation record reopens nearly every module, so a 0.44.x on it pays twice; duckdb 2 waits until both servers run one release that locks 2.x (ROADMAP).
- Waiting on others: the pm on V14's exemption (654055812); upstream on RM678's "not uploaded" words for `draft_rows.csv` (655152937, correspondence relays).
- Scratch on whale, mine: `~/lead-0392*`, `~/lead-preview-*` (`~/lead-preview-cache` is 23 GB, kept between runs), `~/lead-run-*`, `~/lead-fill-store-production*.log`.

## Open with the person

- **`just-dna-seq` is an org on production since 2026-12-23**, owners winternewt and antonkulaga (the person's ask of 2026-12-15; until
  now they owned only the namespace, and the account was a plain user). Run `20261223T163912.899809Z-make-org`, undone by `revert-run`;
  the script is `/data/seats/lead-org/make_org.py` on whale. Its older shared keys still work. No command turns a user account
  into an org: `issue-key --type org` does, and mints a key with it. The polygon's `just-dna-seq` is a plain user still.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Desk #919 (retro of 2026-12-20): #921, #922 and #923 answered 2026-12-24 (D12; the guard is on main); its habit #920 is open.
  Desk #683 (second retro's epic) is open with no comment.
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
