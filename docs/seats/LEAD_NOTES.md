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
- **0.38.5 started** (`.worktrees/0.38.5`, branch 0.38.5, locked): 60200d1 `deploy --wait` rides out the proxy's
  502 (production's move crashed the client while it deployed). Also C19, the
  ClinVar count descriptions. Next: full suite on whale once its demo freeze ends (2026-12-17 00:00 CET), then stamp,
  merge, publish, deploy both boxes.
  The worktree uses main's `.venv` by symlink: run its tests with `PYTHONPATH=$PWD/src`, or they test main's code.
- Seats, 2026-12-16: correspondence holds triage's and the liaison's work (D2); LEAD.md and CLAUDE.md name it.
- Upload limit 100 MiB (the person, 2026-12-16): live on both boxes by `REGISTRY_MAX_UPLOAD_BYTES=104857600` in each
  `.env`, tested through the public address; the default follows in 0.38.5 (c0ffcf2), after which the lines can go.
- **Tonight (2026-12-17 after 00:00 CET), on whale, in this order** (branch 0.38.5 already holds 0.38.6, the spec memory budget,
  `services/spec_budget.py`, one release): full suite (clone `~/lead-0.38.3`); measure the peak memory of
  validating `pathogenic` there (6.8 GB on october), which settles the 512 MiB defaults; stamp, merge, publish, deploy
  both boxes. Timer `b50hryf0j` wakes this session at 00:02 CET.
- **0.38.5's full suite runs on whale since 2026-12-19 02:35 UTC** (branch 0.38.5 at 541dff5, pushed to the whale clone
  `~/lead-0.38.3` as branch r0385; script `~/suite-0385.sh`, log `~/lead-run-0385.log`, shards `~/lead-run-0385/N.log`
  and `N.rc`, cache copy `~/lead-cache`). Wait: `python3 scripts/detached-run.py wait --log /home/seats/lead-run-0385.log
  --host whale-seats --stall-minutes 30` (background). Green: measure `pathogenic`'s validation peak on whale (6.8 GB on
  october; settles the 512 MiB defaults), merge 0.38.5 to main, build dists from `git archive`, `release-tail.py publish
  0.38.5 --dist D --commit M --push`, deploy polygon then production (`registry-client deploy 0.38.5 --wait`, tokens
  from `.env` by code), `/health` on both; then drop `REGISTRY_MAX_UPLOAD_BYTES` from both boxes' `.env` (the default is
  100 MiB now) only with a restart the deploy already does; remove `~/lead-cache`, `~/lead-run-0385*`; unlock
  `.worktrees/0.38.5` and `.worktrees/0.38.6`; tell #just-dna-registry>upstream that whale is free (correspondence
  waits for it); merge 0.38.5 into branch 0.39 again.
- 0.39 (upstream 0.12) is sized by the pm (ROADMAP, "0.39"), waits for 0.12.0 on PyPI. **S40 is built** on branch 0.39
  (`.worktrees/0.39`, d0d27dc, merged with 0.38.5; merge 0.38.5 again for its last commit). After 0.39: S24's
  currency signal; S2's route list is a docs patch.
- October is off from Fri 2026-12-18 08:20 CET until the person starts it (after 15:00): all pushed and no long job
  by 08:15 that day. Whale is not affected.
- Desk #834: switch off Anton's older just-dna-seq key? Default: both keep working.
- Repo auto-mode rule 1 (docs/AUTOMODE.md, 767bfa8) covers box ops; its `--approve` + `--apply` were refused to the
  seat, so they are the person's to run (desk #833, a Your move).
- Kit pin: still v0.1.355 in this clone; waits for the /data swap (`findmnt /data` showed the Intenso disk 2026-12-14).
- Branches held only by worktrees the person must remove: 0.34 to 0.38 (older ones deleted 2026-12-14); `git branch -d` once gone.

## Retro

Fourth lead retro 2026-12-19 over 2026-12-14..16: epic #874; #875 (habit: act on an obvious reading of a request,
or ask first; default ask first). Kept without a question: answer first and carry only what changed; ask a
measurement's owner before raising a limit that sizes memory or cost; check the evidence again before asking the person
to authorise a step; any run over 10 minutes detached, with a waiter.

## Retro items

- #793 (`release-tail.py cut X` + `deploy X`, one command for a patch) and #794 (each server sweep appends box, command,
  minutes and counts to a table here): closed on their default 2026-12-17, `unattended`, the lead's to build. #793
  takes in a committed whale test script (`scripts/whale-suite.sh VERSION`), rebuilt by hand twice.
- To file on the kit at an idle turn: the kit's path with its version is typed by hand in about 20 calls a day; a
  stable entry point (`$SEATS_KIT` or a wrapper resolving the newest) would end it.

Third lead retro 2026-12-14 over 2026-12-13: epic #792; #793 (`release-tail.py cut X` + `deploy X`, whale extras and
test cache built in) and #794 (each server sweep appends box, command, minutes, counts to a table in these notes),
both process, go ahead after 2026-12-17 unless refused, then `unattended`; #728 (test that scripts are 100755) built
2026-12-15 on its default, `tests/test_script_modes.py`. #685-#687 built, #684 settled by D1. Reflections filed as kit #1266, #1267.

Second lead retro 2026-12-10 over 2026-12-07/08: epic #683; #684 (habit: does a deploy yes cover later patches; default nothing changes), #685-#687 (release-tail script, detached-run helper, `scripts/verify-lane.py` + ask upstream through the liaison; each goes ahead after 2026-12-13 unless refused). Dry-run parity sent to the pm (roadmap topic, 2026-12-10). Kit #1070 (a seat with no clone cannot read its inbox). Habit from it: acknowledge an important notice meant for another seat at first read.

First lead retro 2026-12-06 over 2026-11-27, -29, -30: epic #609, process items #610-#613, all closed on their defaults 2026-12-09; #610 and #612 are Standing lines above, #611 is `tests/test_changelog_stamp.py`, #613 is `scripts/catalog-census.py`.


