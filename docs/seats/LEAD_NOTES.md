# Lead — notes

The lead seat's working state, rewritten to the present before a reset (`docs/seats/LEAD.md`, "Before a reset").
Diary: LEAD_DIARY.md. History lives in git (`git log -p docs/seats/LEAD_NOTES.md`, the version before 2026-12-06 holds the 0.27-0.36 log),
the changelog and the roadmap.

## Standing

- **Daily, first turn of the day: re-check every open desk question of this seat against live state** (the person,
  2026-11-14). List: `gh issue list -R fogbank-isles/desk --state open --limit 200 --json number,title,body --jq '.[] | select(.body | contains("from:just-dna-registry/lead")) | "#\(.number) \(.title)"'`.
  Read each fact where it lives (catalog over REST, PyPI via `kit-run.sh drivers/pypi/versions.py`, the repo). Still
  true: an `**Update:**` only when a fact changed. Moved: refile (ask-desk) and withdraw the old as
  `moot: superseded by #N`. Post with `sh $K/bin/py.sh $K/classes/desk/post.py fogbank-isles/desk --issue N --from just-dna-registry/lead FILE`.
- **Minor releases are the lead's call** (desk #321, 2026-11-15); only a major asks. Publishing and deploying stay
  the person's; the lead tags `vX.Y.Z` after PyPI shows it and checks PyPI's files against `dist/`.
- **Worktrees** under `.worktrees/<name>` (locked while in use, unlocked when merged). Tests in a worktree:
  `JUST_DNA_PIPELINES_CACHE_DIR=/just-dna-cache nice -n 18 uv run --no-sync pytest -p no:cacheprovider --basetemp=/just-dna-cache/pytest-<tag>`
  (the `.env` lives only in the main checkout; `/tmp` is a small tmpfs). Full suite ~70 min serial, run detached; no
  xdist in dev deps.
- **Release prep, quick guards first** (desk #610, default 2026-12-09): at every cut run
  `nice -n 18 uv run --no-sync pytest tests/test_startup.py tests/test_proxy_coverage.py tests/test_changelog_stamp.py -q`
  before the full suite (`.env.template` alone failed four full runs: 0.30, 0.31.1, 0.34.0, 0.35), then the full suite
  detached from the start (`setsid nohup` under a unique comm plus a waiter; an attached run died at 79 % on 11-27).
- **A wake with no new fact gets one line, and a standing wait is never restated** (desk #612, default 2026-12-09):
  no "X still waits on Y" after a kit release or broadcast that moved nothing; a desk Update only when a fact moved.
- **Commit by path on main** (`git commit --only -- <paths>`, kit #286). Pushes are the lead's (main, minor branches).
- **Kit pin:** move only with `sh $K/bin/py.sh $K/bin/move-to-tag.py --root <clone> --take vX.Y.Z` (exit 4 = held
  for the daily batch), then `bin/automode.py --check` (`--apply` on stale). Editing `.claude/settings.local.json`
  moves nothing.
- **Boxes:** both on whale (`ssh whale-seats`), user units `registry-production` (3555) and `registry-polygon`
  (3655), supervised, `REGISTRY_DEPLOY=true`, one shared cache base `/data/seats/dna-cache`. Move them over the API:
  `registry-client deploy X --wait` with `REGISTRY_ADMIN_TOKEN_PROD` / `_POLYGON` from `.env` (polygon first).
  Ops on whale from the tree: `uv run --no-sync registry ...` (plain `uv run` syncs away the `server compat` extras;
  whale lacks AVX2). A command against a box beyond a read is the person's unless they allow it.
- **Reports open with the next action, and a new session never restates the last report** (retro of 2026-12-10, desk #727): the handoff carries it; the first turn says only what changed.
- **Lessons that keep costing:** read a verification check's `checked_at`/`producer`, never its presence; rehearse
  the whole chain (compile included) before promising an outcome; state per module what a prod command publishes vs
  holds; read the installed symbol before writing a roadmap fact about upstream.
- **Decisions ledger (base D267, kit v0.1.351):** this repo has no `docs/DECISIONS.md` yet. The first call the person
  gives this seat creates it from the kit's `templates/DECISIONS.md.in`, the entry `## Dn — the call (date)` with their
  words, why and the rejected alternative, in the commit that acts on it. Requests and status questions are no entry.
- Kit pin: v0.1.355 here, batch at v0.1.357; **waits until the /data SSD swap (2026-12-11)**: a rename-over on the
  failing /data loses its target. Then `move-to-tag.py --root <clone> --take <newest>` and `automode.py --check`.
- Kit #1187 (pin-behind line while held on purpose) and #1188 (a desk answer re-delivered to each new session) carry #727's two kit items.
- Kit #1056 filed 2026-12-09: the batch watcher asks for a pin move in a finished worktree (`.worktrees/0.36`); ignore
  those lines until it is fixed.
- Trust register: ask the person once more on 2027-02-04 (2026-11-04: "ask me in 3 months").

## Now: 0.39, format 0.12 adoption (started 2026-12-20 20:00 UTC)

- 0.12.0 on PyPI 2026-12-20 19:41 UTC (a re-cut, 62f9664e). Scope: ROADMAP "0.39" D1-D14 plus correspondence's
  E1-E10 (`docs/UPSTREAM_COMPILER.md`, "Format 0.12.0 as published", 01ef7f2). **E1 first**: a lane resolver raises
  `LaneInspectionError` (an OSError) on an unreadable lane where 0.11 returned None; our `lane.resolve` calls
  (`services/enrich.py` ~575, ~599, ~1178) catch nothing, so one unreadable lane stops boot. Report it as its own state,
  path scrubbed.
- Branch `0.39` (`.worktrees/0.39`, S40 built), 51 commits behind main: merge main first.
- **Promised to just-module-creator (via correspondence, 653332258)**: PyPI by 2026-12-22 12:00 UTC, upload time
  posted; polygon >= 6 h after PyPI; production the first 03:00 CET >= 24 h after PyPI, held until they say their 0.12
  release is out, at most 48 h after PyPI; each box's time posted before it moves. A slip moves the dates, posted.
- Whale is correspondence's until ~21:50 UTC 2026-12-20 (their re-probe of the 0.12.0 wheels). **Their failure list
  is the authoritative delta for the re-cut**: read it (UPSTREAM_COMPILER.md, under "Format 0.12.0 as published")
  before picking the order.
- Times corrected once (653332647), trigger changed on their ask (653334539): boxes only at 03:00 CET (D1). Polygon
  2026-12-23 03:00 CET. Production: the first 03:00 CET after just-module-creator posts "ready, rehearsed: move
  production" (they rehearse on the polygon, release within the hour after production moves), no earlier than
  2026-12-24 03:00 CET; backstop 2026-12-26 03:00 CET without it. The 48 h cap is dropped. File the minor's
  desk item (non-blocking, default: deploy + sweep as above) when PyPI lands, saying why production may wait a night.
- **Done so far** (branch 0.39, pushed, as of 2026-12-21 ~00:05 UTC): D1 21f4319+66703e1, D2 4516333, D5 9a98dc0,
  D3 9d96d66, E1 bb405f1+88b5dc5, E7 cee9750, E2 9af33c9, main (0.38.8) merged ef67ade, D4 390dcb7 (bounded PGS client,
  `REGISTRY_PGS_MAX_ROWS`) + 564a63f (gnomAD estimate counts model terms), D6 634c8da, D9 29344e4, D10 1ffddae (range
  route; no span limit, measured: chr1 whole at 10,000 rows 0.9 s). E11 is NOT a 0.39 item (pm 3c4b587): it shipped as
  0.38.8. **Every scoped item is built.** Residual: D6 has no test of the `rsid_warnings` mapping itself (renderer and
  mirror guards pass). **Next**: the whole local list again, then merge 0.39 into main, stamp 0.39.0 by hand + `uv lock`
  (on whale), whale suite, publish WITHOUT `--deploy`, post the upload time, file the minor's desk item.
- **Cut (2026-12-21)**: 0.39 merged d1201d7, stamped c7313c2; then floored at **0.12.1** on correspondence's read
  (653376584: RM597, RM577/RM578), 3f14356 on main. The 0.12.0 whale run was stopped and kept as
  `~/lead-run-0.39.0-stopped-c7313c2`. Suite on 3f14356 red, one test (ClinVar's drafter keeps a withheld account since 0.12, RM575; kept as `~/lead-run-0.39.0-red-3f14356`); fixed in 8a7a691, merged 8de71f4. Suite on 8de71f4 green (shards 284/262/368/193 passed).
  **Published 2026-12-21 04:37:27Z** (wheel; sdist 04:37:28Z), tag v0.39.0 on 8de71f4, no deploy; time posted to
  correspondence (653408892). Minor's desk item: desk #913 (default: polygon 2026-12-23 03:00 CET, production at the
  first 03:00 CET after just-module-creator's "ready, rehearsed: move production", not before 12-24, backstop 12-26).
  `.worktrees/0.39` unlocked.
- **Polygon moved early, 2026-12-21 13:44 UTC**, on the person's DM 653518725 ("Is the build integrating 0.12 ready?
  Deploy + upgrade if so"); relayed to #913. Their Q why not before: I kept the fixed 12-23 date after publishing a
  day early instead of the next 03:00 CET (my slip). Production asked back (653524993): (a) now, or (b) default,
  after just-module-creator's "ready, rehearsed" (their released plugin pins format <0.12). Box runs from
  `/home/seats/staging/just-dna-registry` (git clone at v0.39.0, `uv run --no-sync registry --mode test ...`), not uvx.
  Shared cache: `warm-caches --apply --no-ensembl` pulled clinvar_2026-12-08 (old kept `clinvar.pre-0.12.1`, by
  hand) and rebuilt mitomap_miss (kept `.pre-0.12.1`); production's ClinVar + mitomap-miss dry drafts checked after:
  fine. Ensembl lane not compared yet. `upgrade --dry-run --compile` detached: `/home/seats/lead-upgrade-dry-polygon-0.39.log`.
  Ensembl compared later (accidental run 13:51, `nothing changed`: current).
- **Production moved 2026-12-21 ~14:05 UTC** on the person's "Now" (option a; relayed to #913, posted to
  correspondence 653528017). `/health` 0.39.0. Its dry run: `/home/seats/lead-upgrade-dry-prod-0.39.log`
  (cwd `/home/seats/just-dna-marketplace`, `--mode prod`).
  just-module-creator released v0.48.46 (format 0.12) at once on my go (653540322); the rehearsal step is void.
  Polygon dry: 63/63 would upgrade, compiled and kept, none held (45 min). Polygon `--apply`: 63/63 upgraded,
  none held (run `20261221T143647.003526Z-upgrade`), counts posted to correspondence. D7 (pm 653545727): the 0.39
  integration note is the baseline: every client method, CLI command, proxy route (offline/online) and the enricher
  entry points wrapped or not; source `docs/INTEGRATION_LEDGER.md` (pm). Draft of the delta in
  `docs/INTEGRATION_0_39.md`, committed d555ff7.
- **0.39 finished on both boxes 2026-12-21**: production dry 33/33 (90 min), apply 33/33 published, none held
  (run `20261221T152741.066369Z-upgrade`); pathogenic published; cardio/cancer/pathogenic carry 2,287 drift subjects to
  read in that run's log. Posted on #913 and to correspondence. 0.37 and 0.36 integration notes still owed (short
  deltas, D4). V5 live: my warm-caches rebuilt mitomap_miss BEFORE pulling the new ClinVar, so mitomap_miss is joined
  over clinvar_2026-11-29 on both boxes (its draft warns); fixed by V5's patch. UPGRADE.md 0.39: record the form run
  (box is a git clone, `uv run --no-sync registry`, not uvx).
- **0.39.1 in progress** (`.worktrees/0.39.1`, branch pushed; own venv `/just-dna-cache/venvs/0.39.1`, since the 0.39
  venv imports the 0.39 worktree's src): V3 dce80b1, V1 bb3ada7, V5's warm-caches half cb3740b (rebuild after pulls
  and on the lane's `stale_reason`; the pm sized the `/caches` `stale` state as minor, so it is parked on branch
  `v5-stale-state` e90fc33, worktree `.worktrees/v5-stale-state`, to merge into the next minor's branch; pm told
  653585143). Next from the roadmap's ledger patch list: V6, V7, V14, V16, V17, V18, V20, V21, then the lows; then
  stamp, whale suite, publish + deploy (patch: ungated), then `warm-caches --apply` once on whale (shared cache) so
  mitomap_miss rebuilds over clinvar_2026-12-08. V2/V4: next minor. Daily line 2026-12-21 refused: this account is
  not subscribed to the channel just-dna-registry; asked the admin seat in agent-chat>seating (653580179).
  Venv trap: a worktree sharing the 0.39.1 venv imports 0.39.1's src; run its tests with `PYTHONPATH=src`.
- **2026-12-21 evening**: retro of 2026-12-20 filed as desk #919 (#920 habit: answer a question sent mid-work in the
  next message; #921-#923 process, go ahead 2026-12-24 unless refused: own venv per worktree + a guard in
  release-tail; promised dates checked against the deploy rule before posting; probe the box before saying live).
  Mark moved to 2026-12-20. pm's d09af5c question answered (653589722): the three extra signature moves are our
  0.3 back-population (`data_gap`, direction/stat_significance filled on every authored row), not 0.12. The seat
  now runs on Zulip account 1224952; admin seat re-asked to mark + subscribe it (653589903); daily line waits on that.
- **From the pm, 2026-12-21 (315ab5f, 653537101)**: D3, 0.39 is deployed but not done until upstream's
  INTEGRATION_0_12.md is accounted for whole (the pm audits, files missing items to the roadmap). D4, mine,
  `unattended`: write `docs/INTEGRATION_<minor>.md` for consumers, owed 0.39 first, then 0.37, 0.36; at every cut
  that moves the client contract or adopts an even upstream minor from now on. D5 (67420d3): 0.13 adoption sized
  from upstream's draft note; expect a branch-ready scope from the pm. UPGRADE.md 0.39 written (d822010).
- **Venv trap (2026-12-20)**: `.worktrees/0.38.5`, `0.38.6` and `0.39` had `.venv -> ../../.venv`, main's venv. A
  `uv sync` in the worktree put 0.12 and the branch into main's venv for 11 minutes, until a peer's `uv run` put 0.11
  back (and silently invalidated my running tests). Told the seats (653347374). 0.39 now has its own venv,
  `.venv -> /just-dna-cache/venvs/0.39`. Check `readlink .venv` before any sync in a worktree.
- **Build order**: D1 floors first (`>=0.12.0,<0.13` on all three, `uv lock -P` the three; 0.12.0 is the newest on
  PyPI 2026-12-20), and print the installed enricher version before trusting any test run (a `--no-sync` run on
  the old venv tests 0.11). Then D2 + D5 (most of the map's red tests), E1, D4 + the gnomAD estimate, D6, D9, D10,
  then E2/E3 (E3 is S40, built). E2 and E7 are correspondence's additions the pm did not size: E2 is a one-line
  pass argument, taken as the lead's call; **E7 deferred** to the next minor unless it falls out free.
- **E1 traps**: import `LaneInspectionError` lazily like the rest of the enricher (a subprocess test holds the
  boundary); never widen the catch to OSError; *unreadable* is a new state that must reach `/caches`' model,
  `console/src/types.ts` (mirror test), `registry-client caches`, the boot check, `warm-caches`/`drop-caches`'
  handling of `partial`; run `npm run verify` and commit `app.js` (the bundle test skips without Node); the test
  chmods a lane 000, restores in `finally`, and asserts on the rendered body with the real tmp path scrubbed.
- **Before each whale run**: run locally at nice 18 `test_specfiles test_proxy_coverage test_enrich_service
  test_lane_readers test_seqrepo test_client_sdk test_ui test_script_modes test_app_import`, and grep tests for
  subprocess probes of anything whose behaviour changed (0.38.7's lesson).
- **Release tooling for a minor**: `cut` refuses a minor ("stamped by hand"): stamp 0.39.0 by hand at the cut, on
  main after merging 0.39, `uv lock` in the same commit. `publish` WITHOUT `--deploy` (PyPI-first promise); then
  `release-tail.py deploy 0.39.0 --minor` per box at the posted times. If the whale suite clone relocks, make sure it
  holds the branch's 0.12 lock.
- Notes and kit commands: `git -C /data/sources/just-dna-registry`, never from the worktree (it is branch 0.39).

## Now: 0.38.8, E11 (a') (2026-12-20)

- The pm's ruling 3c4b587: a check record is the publisher's word unless our run wrote it; never strip. Built in
  `.worktrees/0.38.8` (own venv `/just-dna-cache/venvs/0.38.8`), d23db7b merged to main, cut 6c23e57 (`cut` needs
  the heading `## [X] — unreleased`). Suite on whale started ~22:30 UTC, waiter running. Then `publish 0.38.8 --commit
  <C> --push --deploy` (patch: ungated), then unlock `.worktrees/0.38.8`. Main already merged into 0.39 (ef67ade).

## Done: 0.38.7 (2026-12-20)

- The import fix (9075b74, roadmap e3e5457) plus its test fix d5a27a1. Published, tagged v0.38.7 on d5a27a1, both
  boxes `/health` 0.38.7 at 03:35 UTC through `serve`'s factory. First run red on 614ebfb (a probe that relied on the
  import); lesson: grep tests for a subprocess probe before removing a side effect.

## Done: 0.38.6, the first patch through `release-tail.py` (2026-12-19)

- Published, tagged v0.38.6 on c1705f1, both boxes `/health` 0.38.6 (17:58 UTC), one `publish --deploy` call.
  Suite green with one flaky timing test under load
  (`test_publish_recovery::test_a_version_that_never_appears_gives_up_at_the_deadline_and_says_so`; passed alone).
  The tooling caught a real defect on its first run: keep running the suite on the commit you tag.

- 0.38.6 = S44 lane keys, S43 terms docs, the weekly deps bump (851f165). Cut 2cde445 by `cut`, changelog line
  9d7c4e5. Suite on 9d7c4e5 red (16:10 UTC): 1 of 1081, `test_every_tracked_script_is_committed_executable`, real:
  that commit carries `whale-suite.sh` as 100644, fixed in d5ace93 (kept as `~/lead-run-0.38.6-red-9d7c4e5`).
  Rerun on c1705f1 from 16:15 UTC. Green: `publish 0.38.6 --commit c1705f1 --push --deploy` (a notes-only commit
  after it leaves the gate's trees alone). Red: read `~/lead-run-0.38.6/N.log`. Correspondence told whale is busy.

## Done: the cache moved off /data (the person, 2026-12-14)

"For just-dna-cache we have on data, recreate one (full) in /just-dna-cache (msi disk) and repoint to it. Compare
if recreated one matches old one then (using prewarm etc)". "prewarm"/"full" are just-module-creator's words: full =
every enricher lane. Built with `JUST_DNA_PIPELINES_CACHE_DIR=/just-dna-cache registry warm-caches --all --use
non_commercial --source acmg=<just-dna-format/assets/acmg_sf_v3.3.xlsx> --pin mane=1.5 --apply` (pins and sources off
the old lanes' release.json): 50 GB, 20 lanes + the FASTA; acmg needed `uv run --no-sync --with openpyxl` (not a gap:
`--source acmg` needs the enricher's [dev] build extra by design, CHANGELOG 0.24; `--checks --apply` fetches the built list). No `ensembl_rsid_index`, as before.
Verified: 13 pulled lanes = hub sha256 (`scripts/verify-lane.py`); old vs new: pulled lanes byte-identical; mane,
pubmind, acmg same rows (metadata only); pharmvar +NAT2*76 and CYP1A2 rows revised (PharmVar's own data moved since
2026-09). Old-only: clinvar's raw `clinvar_GRCh38.vcf.gz`, `ensembl_variations.duckdb`, ~100 GB of non-lane dirs
(just-vcf, t2t-1kgp, reference, prs-reference-panel, manifests, models, zenodo, giab, ...), re-downloaded on first
use by their tools. `JUST_DNA_PIPELINES_CACHE_DIR` repointed in compiler (= format), lite, lite.wt-baseline,
registry, module-creator `.env`s, in place; backups `~/.local/state/env-backup-2026-12-14/`. /data/just-dna-cache
left as it was (the person's to remove).

## Now: 0.38.3 published and on both boxes (2026-12-14)

- 0.38.1 (2026-12-13) = triage's 47d6090 (`cache_spill = OFF`), which covers both of 0.38.0's production lock
  failures (cancer and lactose_tolerance, triage 16c6861). Cut 1479427, the first publish under the grant; its wait
  ran out on the CDN's cached 404 of the per-version JSON, fixed d89dac5 (reads the simple index).
- 0.38.2 (2026-12-14) = triage's dc6c0c8 (claims and side tables as multi-row statements: 20k claims beside busy
  threads 131 s → 0.5 s). Cut 7584331, `uv lock` on whale; built on whale (scratch removed), test_claims 16 passed,
  ruff green, triage's full suite 1052 passed. `release-tail.py publish` ran end to end: wheel `43230ba4…`, sdist
  `c22d5882…` = PyPI, `v0.38.2` tagged and pushed.
- Whale tests need `uv sync --group dev --extra server --extra compat` (no AVX2: a plain sync dies with SIGILL).
- **0.38.3 published and deployed 2026-12-14**: the prune keeps a catalog-wide sweep's revert chain (a68608a). Cut
  a336c86, wheel `ebeaa910…`, sdist `1562929c…` = PyPI, `v0.38.3` tagged; both boxes `/health` 0.38.3. Suite: the 4
  shards failed 31 only for want of a cache (fresh clone, no `JUST_DNA_PIPELINES_CACHE_DIR`); those four files
  passed 118/118 with `JUST_DNA_PIPELINES_CACHE_DIR=/data/seats/lead-cache` (a real copy of the box cache, 50 GB,
  kept for the next suite). `.worktrees/prune-sweep` unlocked.
- **0.38.2 deployed to both boxes 2026-12-14** (`/health` 0.38.2 each) under the person's new rule (D1, ca7b80c:
  patches deploy with no ask; minors a desk item due 02:59 CET, default deploy + sweep at 03:00). #684 answered with
  it, #762 withdrawn (its answerless close: the front's Undo racing the mover, the secretary files it).
- Anton's just-dna-seq prod key had been the account's own key, rotated 2026-11-26 20:17 UTC (desk #313). A second
  key on the account minted 2026-12-14 into `~/moves/anton-just-dna-seq-prod-key.txt` (600, never printed); the
  person sends it.

## Earlier: 0.38.0 published, deployed on both boxes and swept (2026-12-13)

- 0.38.0 (format 0.11: floors `>=0.11.0,<0.12`, the `dbsnp_history` lane exported at boot, a declared
  `needs_rederive` re-derives; 0.37.1's claims-under-lock folded in) stamped c44cbc5, merged to main as 086f70a
  (main first parent, made with `merge-tree`/`commit-tree` so the shared index was never touched), pushed.
  Release suite on whale on c44cbc5 (4 shards, no xdist): 1039 passed, 21 skipped, 0 failed. Quick guards and
  ruff green. `.worktrees/0.38` unlocked.
- Dists built on whale from `git archive c44cbc5` (`/home/seats/lead-0.38-dist/dist/`), copied to
  `~/moves/dist-0.38.0/` (off /data): wheel `5cb604be…`, sdist `8451fb83…`.
- **Published 2026-12-13** (desk #736 withdrawn as done; run 2 with the token, run 1 had no credential):
  PyPI's files match the dists byte for byte, `v0.38.0` tagged on 086f70a and pushed. Whale scratch copies
  `lead-0.38`, `lead-0.38b`, `lead-0.38-dist` removed; `lead-cache` stays until the deploy is done.
- **0.38.0 deployed and swept, 2026-12-13** (desk #737, results posted). Polygon: 51/51 re-published (dry 23.5 min,
  apply 10.5). Prod: 23/24 (dry 59.5 min, apply 35 min + a 7 min `-j 1` re-run of lactose_tolerance and cancer,
  which hit `database is locked` at a read, `_next_free_patch`); pathogenic held (retired rsID; author's fix); cardio
  cleared. Lock handed to triage (649756888: busy_timeout 5 s in rollback-journal mode, WAL or longer). The re-runs
  pruned the main run's revert (RUN_KEEP=2), told the pm as a possible roadmap item. `/home/seats/lead-cache` removed.
- **Publish grant, 2026-12-13** (852700f, priming): the lead publishes just-dna-registry with
  `scripts/release-tail.py publish X --dist D --commit M --push` (4d4476c), the token read from `~/.pypirc` in code.
  The first read leaked the token into this session (a configparser error quoted it); the person was told, rotating
  is theirs: after it also went out in a `/bug` report they will rotate (desk #759), no scrubbing. When they say
  it is done: check `~/.pypirc` has the `UV_PUBLISH_TOKEN=` line by its key name only (`sed 's/=.*//'`).
- Desk #685/#686/#687 closed on their defaults and were built 2026-12-13. `scripts/release-tail.py` (`pre` before a
  publish ask, `post` after). `scripts/detached-run.py` (start/wait/stop: use it for every long run on whale instead
  of a hand-written waiter). `scripts/verify-lane.py` (a pulled lane against the hub's checksums: run it after the
  /data re-pull). Upstream's own verify is filed upstream as S197, now their RM541 (cache verify, proposed): delete the script when it ships.
- Kit #1233 filed: `commit --only` drops `--chmod=+x` here (core.fileMode false). Commit a new script by path,
  then `git update-index --chmod=+x` and a plain commit once `git diff --cached --name-only` holds only it.
- Still waiting on the /data swap: the kit pin move (v0.1.355 here), re-pulling this laptop's caches.

## Next after 0.38: format 0.12

Liaison's preview of compiler 0.12 (b733e100, 2026-12-11, 649098256): nothing broke on upstream's side. Our adoption work: a setting for `enrich(dbsnp_history_cache=)` (RM514, three guards fail until it exists); drop the private `just_dna_enricher._refseq` import for `just_dna_format.vrs.REFSEQ_GRCh38` (RM516, equal today); a 0.11 reader refuses the new warning code `rsid_served_without_placement` (RM515). The liaison's map will carry it.

## Earlier: 0.36, upstream 0.10 adoption (branch `0.36` merged and tagged v0.36.0; `.worktrees/0.36` unlocked)

Built (all on `0.36`, pushed through 85e93d4; the needs_rederive block committed after its tests): floors 0.10.0;
`strchive-validity` on `/derived`; `ipd_imgt_hla` keyed on `/lanes`; reference FASTA + `.fai` + 25/25 binding in
`warm-caches`; `shared_sequences()` into every enrichment; a bound reference lifts `needs_online`; held-spec
staleness and convergence by upstream's `needs_rederive` per table (`enrich.declared_rederive`,
`held._enricher_move_matters`, `upgrade.reasons_act`; `older_snapshot_release` stays on the version witness).
Measured 2026-12-06: RM350 (sources.csv) reaches 0 published modules, RM471 (literature.csv) at most
`cognitive_intelligence` per box (4 rows); answer store kept at upstream's per-host default (roadmap says why);
ClinVar-GKM is a pulled lane, hub still `clinvar_gkm_2026-10-24`, liaison asked upstream to republish from v1/1.3
(their S178; answer pending). UPGRADE.md 0.36 note drafted (commands unrun).

Done 2026-12-06: full suite 1008 passed + 1 fixed forward (b360d77, `.env.template` named no `ipd_imgt_hla`);
stamped e6d3739, merged to main 38f92f5, pushed; `dist/` 0.36.0 built in the main checkout (wheel carries the
console, sdist carries `uv.lock`); publish asked by DM and desk #618 (Your move posted).

Published 2026-12-06 23:22 UTC (PyPI's files = `dist/` by sha256), tagged `v0.36.0`, #618 withdrawn, `.worktrees/0.36`
unlocked. Both boxes deployed to 0.36.0 over the API 2026-12-06 23:39 UTC (the person: "yes, deploy it").
`warm-caches --apply` started on whale from production's folder, detached, log `/home/seats/warm-caches-0.36.log`
(EXIT 0: 25/25 bound, mitomap_miss rebuilt, clinvar re-pulled to 2026-11-29). Dry runs EXIT 0: prod 24/24 would
upgrade (cardio/cancer/pathogenic re-derive offline), polygon 48/48, none held; logs `/home/seats/upgrade-dry-*-0.36.log`.
`--apply` asked on desk #621 (default: nothing runs).

0.36.1: header fix 6242071 (`cli.rederive_banner`), full suite 1010 passed 2026-12-07, stamped d74f097, merged 140968f, pushed; `dist/` 0.36.1 built (wheel 0ccf3287…, sdist 48c0b77d…); publish asked on desk #640 (Your move posted). On PyPI: check files against `dist/`, tag v0.36.1, withdraw #640, deploy both boxes. `.worktrees/0.36.1` unlocked. The `settings.local.json.tmp.<pid>.*` leftover is the client's own write, not the kit's: no issue. 2026-12-07: PyPI uploads paused (incident), the person's 0.36.1 publish refused with nothing uploaded; same command once it clears. Timed offline re-derive on whale (no publish, `/home/seats/time_rederive.py`, log `/home/seats/time-rederive-0.36.log`): cardio 3.3 min, cancer 5.2, pathogenic 13.4, 22 min wall, zero egress; cardio (rs869312410 no position offline) and pathogenic (29 strict refusals: ambiguous rsID labels, 2 unplaced) refuse at compile, handed to the liaison for upstream; posted as #621's Update. #621 closed on the relayed retraction, unanswered (kit #1051); asked again as desk #676 2026-12-09. Left: on #676's answer, then per box `upgrade --dry-run` then `--apply`; superhuman 2.4.2 closes desk #354. ClinVar-GKM re-pulled on whale 2026-12-07 to clinvar_gkm_2026-11-29 (upstream S178): it needs `--lane clinvar_gkm`, plain `--apply` checks only selected lanes. Upstream answered our S181/S182 as their RM501/RM502 (pm sizing); overrides.csv settles S182 rows but is the author's file. 0.36.2 (lane gene compare = casefold, upstream RM459 residual): full suite 1013 passed, stamped e22cb04, merged 256dcfa, pushed; `dist/` 0.36.2 built (wheel c12b0b9f…, sdist c8a824ef…); #640 updated with one command publishing both. Published 2026-12-07 20:58 UTC (4 files = `dist/` by sha256), tagged v0.36.1 (140968f) and v0.36.2 (256dcfa), #640 Done + withdrawn. Deploy of 0.36.2 to both boxes asked on desk #653 (default: nothing deploys). 2026-12-08: october's data disk corrupted 5 ensembl_variations parquets under /data/just-dna-cache (compiler liaison's thread `disk flush`); this repo's git fsck clean; whale unaffected. Drive verdict (sysadmin): bit-flipped pages, desk #663 asks to move clones off /data; every branch here is now on origin (deps/majors-2026-11-05 pushed 12-08). Kit pin moved to v0.1.348 2026-12-08, then v0.1.351 2026-12-09, automode clean. On the person's word 2026-12-08: local ensembl_variations re-pulled (25/25 = hub sha256) and reference/grch38 Ensembl FASTA re-downloaded (sum 22450, `fa.sha256` beside it; `.rgsi` not rebuilt). **Waits until /data is reformatted (sysadmin's plan, 2026-12-11, october-mx D22):** /data/just-dna-cache is wiped then; after the reformat, re-run `uv run --no-sync registry warm-caches --apply` (plus `--lane clinvar_gkm`) for this laptop's lanes; push every branch before the clone moves to the new SSD; until then pull nothing new into /data. `.worktrees/0.36.2` unlocked. 2026-12-09 ~15:45 UTC /data dropped off the bus; after the person's chkdsk this clone was repaired 2026-12-10: main back from a stale packed ref to its reflog tip a85a61d (= origin/main), index rebuilt (main and `.worktrees/0.36`), LEAD_NOTES checked out again, `.claude/settings.local.json` rewritten (seats plugin, pin v0.1.351); fsck clean, no worktree held unpushed commits. chkdsk's list of dropped files: `~/data-rescue/damage.tsv`.

## Open with the person

- Desk #785: the person decided 2026-12-15 in chat: winternewt and antonkulaga both owners of just-dna-seq ("If no
  winternewt, create it"). On prod: just-dna-seq is a user account owning its namespace; winternewt exists (owns its
  namespace); namespace antonkulaga is owned by account `sheep`. Applied 2026-12-15 19:0x CET: account antonkulaga
  created (key in `~/moves/antonkulaga-prod-key.txt`, 600, whoami checked), both owners of just-dna-seq. The second
  just-dna-seq key from 2026-12-14 still works; retiring it is the person's call.
- **0.38.4 deployed** to both boxes 2026-12-15 22:08/22:10 UTC (the sysadmin lifted whale's freeze for it; merge
  1c6a84d, tag v0.38.4). `/health` 0.38.4 on both, a production search 200. Ops commands on production are safe again.
- **0.38.5 done 2026-12-19** (uploads to 100 MiB, spec memory budget, `deploy --wait` through a restart): suite on whale
  1072 passed, 21 skipped; merged af167e6, published (files = dists by sha256), tagged v0.38.5, deployed polygon then
  production (`/health` 0.38.5 each; production's `--wait` followed the restart cleanly). `REGISTRY_MAX_UPLOAD_BYTES`
  removed from both boxes' `.env` (default is the same 100 MiB). Pathogenic's validation peak on whale 6.7 GiB, 183 s:
  512 MiB defaults stay (ROADMAP, ddc7e59). Whale leftovers removed, correspondence told whale is free; 0.38.5 merged
  into 0.39 (b138996, pushed). `.worktrees/0.38.5` and `.worktrees/0.38.6` unlocked; branches 0.38.5/0.38.6 merged,
  `git branch -d` once the person removes the worktrees. Whale clone `~/lead-0.38.3` kept for the next suite.
- Seats, 2026-12-16: correspondence holds triage's and the liaison's work (D2); LEAD.md and CLAUDE.md name it.
- 0.39 (upstream 0.12) is sized by the pm (ROADMAP, "0.39"), waits for 0.12.0 on PyPI. **S40 is built** on branch 0.39
  (`.worktrees/0.39`, d0d27dc, 0.38.5 merged in whole, b138996). After 0.39: S24's
  currency signal; S2's route list is a docs patch.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Repo auto-mode rule 1 (docs/AUTOMODE.md, 767bfa8) covers box ops: approved and installed by the person 2026-12-20
  (desk #833, taken); `automode.py --check` reads it current.
- Kit pin: still v0.1.355 in this clone (batch v0.1.397); waits for the /data swap (`findmnt /data` showed the Intenso disk 2026-12-20).
- Branches held only by worktrees the person must remove: 0.34 to 0.38 (older ones deleted 2026-12-14); `git branch -d` once gone.

## Retro

Fourth lead retro 2026-12-19 over 2026-12-14..16: epic #874; #875 (habit: act on an obvious reading of a request,
or ask first). #875 withdrawn 2026-12-19 as no real fork (builder's D327 hand run); the habit now: act on the
obvious reading on the polygon at once, say which reading was taken, production waits for the person's word. Kept without a question: answer first and carry only what changed; ask a
measurement's owner before raising a limit that sizes memory or cost; check the evidence again before asking the person
to authorise a step; any run over 10 minutes detached, with a waiter.

## Retro items

- #793 done 2026-12-19 (7520e35, d5ace93), residuals: none. A patch: `python3 scripts/release-tail.py cut X --push`
  (stamp, `uv lock` on whale refusing any dependency move, changelog dated, commit by path), `suite X [--commit C]`
  (whale clone `/home/seats/lead-suite`, committed `scripts/whale-suite.sh`, log `/home/seats/lead-run-X.log`, wait
  with `detached-run.py wait ... --stall-minutes 30`), then `uv run --no-sync python scripts/release-tail.py publish X
  --commit M --push --deploy` (suite gate on the src/tests/pyproject/uv.lock trees, build from `git archive`, upload,
  tag, polygon then production to `/health` X). Each step skips what is done. A minor: stamp by hand, `deploy --minor`.
- #794 done 2026-12-19 (d5ace93), residuals: none. `## Sweeps` below, appended by `scripts/sweep-ledger.py` from the
  boxes' run records (29 backfilled); `detached-run.py wait` runs it when a sweep ends. Keep the section on rewrites.
- Filed as kit #1362 (2026-12-19): a stable kit entry point instead of the versioned plugin path.

Third lead retro 2026-12-14 over 2026-12-13: epic #792; #793 (`release-tail.py cut X` + `deploy X`, whale extras and
test cache built in) and #794 (each server sweep appends box, command, minutes, counts to a table in these notes),
both process, go ahead after 2026-12-17 unless refused, then `unattended`; #728 (test that scripts are 100755) built
2026-12-15 on its default, `tests/test_script_modes.py`. #685-#687 built, #684 settled by D1. Reflections filed as kit #1266, #1267.

Second lead retro 2026-12-10 over 2026-12-07/08: epic #683; #684 (habit: does a deploy yes cover later patches; default nothing changes), #685-#687 (release-tail script, detached-run helper, `scripts/verify-lane.py` + ask upstream through the liaison; each goes ahead after 2026-12-13 unless refused). Dry-run parity sent to the pm (roadmap topic, 2026-12-10). Kit #1070 (a seat with no clone cannot read its inbox). Habit from it: acknowledge an important notice meant for another seat at first read.

First lead retro 2026-12-06 over 2026-11-27, -29, -30: epic #609, process items #610-#613, all closed on their defaults 2026-12-09; #610 and #612 are Standing lines above, #611 is `tests/test_changelog_stamp.py`, #613 is `scripts/catalog-census.py`.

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
