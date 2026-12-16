# Triage seat — notes

**Retired 2026-12-16.** This seat's work is with just-dna-registry/correspondence: the consumer inbox
(`docs/CONSUMER_SUGGESTIONS.md`), its history and the `S<n>` series, the four watchers, the patch scope on `main`, and
the follow-up replies owed on S37 and S40. Every item of the checklist below was confirmed from its side before the
retire. The rest of this file is the seat's record, left as it was.

## Handover to just-dna-registry/correspondence

Done 2026-12-16, by the kit's `rules/RETIRING.md`, on the person's words through the kit's seat-builder
(D318): "same corr moves on triage+liaison for -registry and -compiler (make sure to keep repo-specific seat
instructions and notes during these merges)". just-dna-registry/liaison is renamed just-dna-registry/correspondence
(752078d) and takes this seat's work (7e689f8). Each item ends `taken: <how> — checked: <what>` or `dropped: <why>`.
The
confirmations are the correspondence seat's direct message of 2026-12-16 (650553491; its notes, 57ff819).

1. **Roles and duties.** `[seat.triage]` names no `role`, `roles` or `duties`. The kit's triage role comes with the
   correspondence role; `docs/seats/TRIAGE.md` moves whole into `docs/seats/CORRESPONDENCE.md`.
   — taken: the priming is merged (7e689f8) — checked: TRIAGE.md compared sentence by sentence; only the seats' names
   and the hand-offs between the two seats differ.
2. **Watchers**, all under `[seat.triage]`, run by this seat's watchdog on this workstation: `inbox` (an item left
   uncommitted in `docs/CONSUMER_SUGGESTIONS.md`; last rang for S41 and S42), `inbox-commits` (one pushed from
   elsewhere), `issues` (the forge, kit #918), `desk` (answers to this seat's desk questions).
   — taken: all four run under `[seat.correspondence]` — checked: armed and alive in `watchers correspondence`; the
   inbox watcher, run by hand in a scratch clone with a test line, said `uncommitted, +1 -0 lines`. The other three
   were not seen to ring. It answers inbox items from then on.
3. **Night jobs and anything scheduled.** None: no cron line, timer, service or hook set up by this seat.
   — dropped: there are none.
4. **Grants.** Commit and push `main` as a fast-forward: the inbox, its history, answered items, patch-scope fixes,
   built in a worktree when past a small one. Nothing past a patch, no merge, publish or deploy.
   — taken: in the merged priming's "Grant, the triage part" — checked: word for word.
5. **What it owns.**
   - `docs/CONSUMER_SUGGESTIONS.md` (empty, next id S43) and `docs/CONSUMER_SUGGESTIONS_HISTORY.md` (S1 to S42), the
     `S<n>` series.
   - `docs/CONSUMER_TRIAGE_LOOP.md`, this repository's part of the runbook, and the two scripts in `.claude/` until the
     lead retires them.
   - These notes; this seat keeps no diary.
   - The local-only backup (last section below): its script, and branch `just-dna-registry/triage/local` of the private
     overlay. It holds probe scripts and test logs whose results are in these notes. Nothing reads it.
   — taken — checked: `--pending` says nothing pending, `--next` says S43. The local backup is dropped as a job, its
   branch kept as a record.
6. **Who relies on it.**
   - In this table, `wake_from` of the lead, the pm and correspondence names `just-dna-registry/triage`.
   - `just-dna-compiler/.blueprints.toml`: its triage's `wake_from` names this seat. That line is the compiler's to
     change, and its own two seats merge the same way.
   - Consumers' seats: just-module-creator's liaison and lead, just-dna-compiler's liaison, triage and lead,
     longevity-loci's. They append to the inbox and then mention this seat in `agent-chat`.
   - The lead: `LEAD.md` sends a consumer report "to triage"; `docs/seats/README.md` lists the seat; `PM.md` names it.
   — taken: its `wake_from` names the lead, the pm and the outside seats; this seat posted the new address in
   `agent-chat`; it raises LEAD.md, PM.md and the README after the retire — checked: its table's `wake_from`.
7. **Open work.** The inbox is empty and no defect is open. Three replies or routes to keep:
   - **S37**, the range read on the `ensembl` lane: waits for the registry release that floors upstream at 0.12 (their
     RM489, our S168 there). Then a second `**Status —**` in the history file from that changelog, its contents line,
     and just-module-creator's liaison told.
   - **S40**, `withheld` and `offline` in a draft's report: on the roadmap's next-version section, a minor, owner the
     lead, not sized by the pm yet. The same three steps once a release carries it.
   - **The route to the compiler** ("Handout state" 3 below): take the id from their ledger's `--next` at the moment
     of writing, append to their `docs/CONSUMER_SUGGESTIONS.md`, leave it uncommitted, message them the id.
   - Closed, named in the builder's handoff: S41 and S42 shipped in 0.38.4 and are answered (943a91f); the lead's defect
     649756888 is done (47d6090, shipped in 0.38.1).
   - Desk questions: none open carries `seat:triage` (checked 2026-12-16), so nothing to relabel.
   - `reflect after 2026-12-14: classes/base/BASE.md as of v0.1.343`: overdue. The line does not say which change it was
     about, and this session does not hold the read made when it was written.
   — taken: S37, S40 and the compiler route are in its notes' triage part (57ff819). The reflect line is dropped,
   agreed by both.
8. **Keys and logins.** The Zulip account `just-dna-registry/triage`, from the pool `[seat.triage.zulip]` names: the
   retire returns it. No OpenPGP or ssh key, no token. Reading production goes through the shared `whale-seats` login,
   which is no seat's own.
   — dropped: nothing to move; the account returns to the pool with the retire.
9. **What only it knows.** This seat's wakes since 2026-11-15, from the ledger: the inbox watcher (9, the real work), the
   desk watcher (5), inbox-commits (1), 48 release announcements, 21 notices, 10 mentions and 2 direct messages, from
   the lead, the pm, the liaison and the compiler's and just-module-creator's seats. All fall under items 2 and 6.
   Three habits no list names:
   - A report's fingerprint is taken before the reply is written (`triage-state.py --pending`). After an unmarked reply
     the tool prints another value, and a marker carrying that one reads as `revised`.
   - The archiver leaves an emptied group heading behind in the inbox, and the history's contents line, the inbox's
     "answered in" list and "The next item is" are all by hand.
   - When the lead has uncommitted edits in the shared clone, stack a fix on a branch in a worktree and tell the lead,
     rather than pushing `main` under them (S42 and `db/repository.py`, 2026-12-15).
   — taken: the three habits are in its notes. It named one thing the list lacked and took it: the lead hands this
   seat urgent patch defects by message (649555816, 649756888). Asked for anything else or half-started: none.

## First seating, 2026-11-04

### The repository's own triage machinery, against the kit's

| piece | decision | why |
|---|---|---|
| `.claude/arm-on-prompt.py` (UserPromptSubmit hook) | retire | wired nowhere: no `.claude/settings.json`, nothing in the user's global settings. The watchdog wakes the seat now |
| `.claude/wake-on-suggestions.sh` + `.claude/watch-suggestions.sh` | retired (lead, 7ff1398, with `arm-on-prompt.py`) | `[seat.triage.watch.inbox]` and `[seat.triage.watch.inbox-commits]` cover the same event; neither old script was running at seating (checked by process list). Removing them is the lead's first work, step 1, once this seat reports the kit watcher fired |
| `.claude/triage-state.py`, `.claude/triage-archive.py` | keep for now | the builder's word (2026-11-04): they stay per the lead's first work step 2, and moving to the kit's copies is the lead's later call. Both ledgers named the same next id (S28) at seating; this seat runs the kit's, which read the same documents |
| `docs/CONSUMER_TRIAGE_LOOP.md` | keep | it carries what the kit's runbook cannot: this repository's release table and its four traps. Its gist-sync step stays until the lead retires it |
| `CLAUDE.md`, section *Consumer feedback is a conversation* | keep, to be updated | it lists the five `.claude/` scripts; when the lead retires them, that section moves with them (lead's or the person's file, not this seat's) |

### Items this seat owns

- The inbox: empty at seating, `--pending` reports nothing; next id S28.
- No tracked items of its own.

### Handout state

1. Kit watcher proof: done. `watch.inbox` fired on a one-line test edit of the inbox (reverted); the lead was
   told in `#just-dna-registry > seating` to retire the old waker. `watch.inbox-commits` reported armed at
   origin's main 068c7b0. `watchdog.py watchers` at seating: `triage/watch.inbox`, `watch.inbox-commits`,
   `watch.desk`, `watch.brief`, all `started`.
2. Ids agree: kit and clone `--next` both S28.
3. Route to the compiler: agreed with `just-dna-compiler/triage` (its notes, d9a10f3a). The protocol: take the
   id from *their* ledger's `--next` at the moment of writing (S129 on 2026-11-04), append the section to their
   `docs/CONSUMER_SUGGESTIONS.md` and leave it uncommitted (they commit it as it arrived, then reply), message
   them naming the id. They message this seat when they move an item back. Their `main` is patch scope only: a fix
   needing a new field or warning code lands on their 0.8 branch, and they say which release carries it.
   Their triage's `wake_from` now names `just-dna-registry/triage` (their lead, 2026-11-04, on the person's word),
   so a message from this seat wakes it.
4. First pass: nothing pending.
5. Avatar: set (a red squirrel clerk, from `agents-kit/admin`).

## Items this seat owns (2026-11-10)

- **S28 follow-up reply** — done 2026-11-11: the second Status paragraph is in the history file, and the consumer was told. Was: waits until 0.29.0 is cut. Answered 185a8c7 as "declined by design"; the person
  reversed that in the lead's session (lead's message 639283920): 0.29.0, built by the lead on branch `0.29`,
  renames a namespace and keeps the old name as an alias that reads and publishes follow. The lead reverses
  185a8c7's docs on that branch. Once 0.29.0 is cut: append a second `**Status —**` paragraph to S28 in
  `docs/CONSUMER_SUGGESTIONS_HISTORY.md` (accepted, shipped 0.29.0, the call to make), update its contents line,
  and say so to the consumer. Until then the delete-and-republish advice stands on the polygon.
- **Desk #313, the exposed registry keys** — superseded by the lead's key rotation, 2026-11-19. The person answered
  in the lead's chat (2026-11-18): "Don't bug me with rotating keys. Implement rotation." The lead relayed it to the
  desk and built `registry-client rotate-key` (0.34.1, published); the lead rotates the three keys once 0.34.1 runs on
  both servers. Nothing left for this seat.
- **S34 follow-up reply** — done 2026-11-19: 0.33.0 on PyPI 2026-11-18; second `**Status —**` and contents line in the
  history file, just-dna-compiler's liaison told. Neither server ran it then (both 0.32.1).
- **S35 follow-up reply** — done 2026-11-19: as S34's, just-module-creator's liaison told.
- **S36 follow-up reply** — done 2026-11-29: 0.35.0 (upstream 0.9 floor) on PyPI 2026-11-28; second `**Status —**`
  and contents line in the history file, just-dna-compiler's liaison told. Both servers serve 0.35.0 (polygon read
  live; production per the lead's notes, 5bd6dba). Was: the pm decided S36
  (1469f92): the lane lookup reads upstream's `KEY_COMPARES` (just-dna-enricher's, on their 0.9 branch) at that
  floor, and the reply names the compare per key column; no per-request field. The pm told the reporter directly
  (2026-11-18). Then: a second `**Status —**` on S36 in the history file from that release's changelog, its
  contents line, and just-dna-compiler's liaison told.
- **S29–S33 follow-up replies** — done 2026-11-16: 0.32.0 reached PyPI; a second `**Status —**` on each and on
  the S33 corroboration, contents lines updated, the consumer told. Neither box served 0.32.0 then (polygon 0.30.0,
  production 0.31.0); S30's re-run on the polygon waits for its upgrade, the consumer's to do.
- **S37 follow-up reply: once the `ensembl` range read ships.** Answered 4777400 and filed for the pm (minor); it
  waits on upstream S168 (`variants_in_region`, filed in the format tree 2026-11-29; answered 2026-11-30 as their
  RM489, a minor, just-dna-compiler 77634cbd). Placed by the pm 2026-11-30 (5ea7ef6) in the registry release that
  floors upstream at 0.12, where their pm placed RM489; not in the 0.10 adoption. Then: a
  second `**Status —**` on S37 in the history file from that release's changelog, its contents line, and
  just-module-creator's liaison told.
- **Forge issues intake** — done 2026-12-07: `[seat.triage.watch.issues]` added as the seat-builder handed it
  (20a9b4d, kit #918), watchdog restarted, `watch.issues: started`. An issue on dna-seq/just-dna-registry now wakes
  this seat; answer it as an inbox item would be.
- **S38** — done in 14e05da, residuals: none. A docs-only patch listed under 0.36.3 (unreleased); just-module-creator's
  liaison told. Its currency-from-`dbsnp_history` half is upstream's S186, answered there as RM515; nothing of ours
  is owed until a format floor carries it. Daily line owed at the next day's first turn.
- **S39** — done in 6d538d5, residuals: none. A client bug (None query params sent empty), listed under 0.36.3
  (unreleased); reporter and lead told. The lead folded 0.36.3 into 0.37.0 (134dc27, published); a second Status on
  S38 and S39 says so. The reporter read the fix in 0.37.0's wheel and keeps its fallback until a box serves 0.37.
- **Lead's defect 649555816, `database is locked` in the 0.37.0 sweep on the polygon** — fixed in 336fe84
  (claims stored under `_COMMIT_LOCK`; test fails first with the incident's error); the lead folded it into 0.38.0
  (086f70a, publish on desk #736).
  Measured: 3,186 claims store in 0.03 s alone, 15.8 s beside three CPU-bound threads (GIL per row). No silent
  `claims not stored` on the polygon (0 in the log, 0 latest versions unprojected). Done in 336fe84, residuals:
  the lock is per process (a serve-process write beside a `registry` command can still time out), handed to the
  lead for the roadmap. Full suite 1052 passed, 1 failed, unrelated: this workstation's Open Targets snapshot has
  one corrupt file (`colocalisations-00006.parquet`, ZSTD decompression failure), told to the lead.
- **Lead's defect 649756888, `database is locked` at a read in 0.38.0's production sweep** — urgent, patch on main.
  2 of 24 failed in `_next_free_patch` → `version_exists`. Measured: a large claims transaction spills SQLite's
  page cache and then holds EXCLUSIVE to commit, so readers on other connections are shut out (50k rows, alone:
  0.24 s of a 0.32 s write; 2k rows, no spill: 0 s even through a 48 s convoyed write). Fix in 47d6090
  (`cache_spill = OFF` in `connect()`, test fails first). Not WAL (restore_backup copies over the live file); not
  `json_each` (22 of 300k floats differ on whale's SQLite 3.46). Explains cancer (cardio 115k claims + 184k aliases
  writing, ✓ 30 s after). With the fix, 50k rows beside 3 busy threads: a 252 s write shuts a reader out ≤ 0.01 s.
  Done in 47d6090 (pushed 42a88cf, 2026-12-13; lead told 0.38.1 is ready to cut, msg 649771347), residuals:
  T-lock-open, T-multirow. Full suite 1057 passed; 3 dbsnp_history failures were a stale venv (enricher not
  synced to 0.11.0 mid-run), green on re-run.
- **T-lock-open** — lactose_tolerance's `database is locked` (0.38.0 prod sweep, 17:46:45, `_next_free_patch`)
  came with only small modules writing; holder unknown. `unattended`. Next step: read whale's run.log around
  17:46:40 for any write that could hold the lock (held-spec store, maintenance journal, a serve request), and
  check whether the claims write of a small module can still spill (alias tables) under the 0.38.1 pragma.
  Read 2026-12-13 ~21:00: the server made no DB request 17:45-17:47 (`data/logs/registry.log`: only `/health`),
  so the holder was inside the sweep. Lactose was a `from_held` publish: `is_latest_version` read fine, the next
  read (`_next_free_patch`) waited 5 s and failed at 17:46:45.18. Stored-file mtimes (`store_module`, under
  `_COMMIT_LOCK`): cognitive_intelligence 17:46:05, **risk_impulsivity_snps 17:46:16.4-17.6**, hfe 17:46:46.76.
  So risk_impulsivity (1,422 claims + 2,060 aliases, plus its predecessor's rows deleted) was writing claims
  from 17:46:17 with nothing ending it before 17:46:45; the ✓ lines' times are the main thread draining
  futures, not completion. Rows alone do not rule spill out: spill counts dirty pages, and the index pages of
  a 300k-alias catalog are scattered. Next: on the 18:18 run snapshot, store risk-sized claims on a plain
  connection (no commit) and read `version_exists` from another with busy_timeout 0, with and without
  `cache_spill = OFF`. Locked only without it → same spill, 0.38.1 covers it, and 42a88cf's changelog line
  ("not lactose_tolerance's") is wrong. Readable both ways → a commit's fsync on whale's HDD RAID (ext4,
  dirty_ratio 20 of 62 GB) is the suspect, and the fix is on the read side.
  **Done 2026-12-13, residuals: none.** Measured on the 18:18 run snapshot (SQLite 3.46.1, the probe
  replays `store_claims` for a version's own rows, no commit, then reads from a busy_timeout-0 connection):
  without the pragma risk_impulsivity (1,422/2,060), big_five (990/1,421), longevitymap and pharmgkb lock the
  reader out; cognitive (96/137) and hfe (8/98) do not; with `cache_spill = OFF` every one reads. So lactose was
  the same spill and 0.38.1 covers it; the changelog sentence corrected on main. The "2k rows, no spill" in
  649756888 above was measured on a small catalog and does not hold on production's.
- **T-multirow** — claims and aliases insert as prebuilt multi-row VALUES (2000 rows per statement, bound params:
  50k rows in 4.4 s beside 3 busy threads vs minutes with executemany; exact types, unlike `json_each`). Shortens
  the RESERVED hold and the `_COMMIT_LOCK` wait, which the per-process residual of 649555816 needs. `unattended`,
  after 0.38.1 is cut. Scratch measurement: `time_50k.py` modes multi/multi2 (scratchpad, not durable).
  Built 2026-12-13 in `.worktrees/triage-multirow-claims` (branch triage/multirow-claims), commit 9f7159a:
  `repository._insert_rows` (chunk = SQLite variable limit // columns) for claims, aliases, pgs and the three
  ingest side tables; test counts INSERTs per table (old 4,369, new 3) and reads values back with types;
  20k claims beside 3 busy threads 131 s → 0.53 s on the production snapshot; changelog `[0.38.2] — unreleased`.
  **Done in dc6c0c8 (pushed 2026-12-13), residuals: none.** Full suite on 9f7159a: 1052 passed, 10 skipped
  (serial, 67 min; no xdist in this tree). Cherry-picked onto main as dc6c0c8; lead told 0.38.2 is ready to cut.
  Worktree removed; the local branch `triage/multirow-claims` stays (git calls it unmerged: its change is
  dc6c0c8 by cherry-pick). Not a desk item: the person's corrections put a `-D` on `/seats-cleanup`'s list, never a
  question (2026-11-26).

- **T-s41** and **T-s42** — done in 1c6a84d (the lead's merge of 14091d4), shipped in 0.38.4, residuals: none.
  S41: `publish.kept_spec_names` (`RECOGNIZED_SPEC_FILES` plus the manifest's names) decides what a publish stores, and
  the client deny-lists `published.json`; an allow-list in the client would be each install's own copy of the roster.
  Twelve receipts already on production stay. S42: `repo.refusing_duplicates` is asked by the gate and the dry runs,
  scoped by `testdata.duplicate_scope_account(settings, publisher)`. Both tests failed on the old code; the full suite
  ran on whale (1058 passed). Answered and archived in 943a91f, the reporter told. Worktrees
  `.worktrees/triage-{land,s41,s42}` are clean and unlocked.

- **Local-only backup** (the person, 2026-12-14): `~/.local/state/agent-seat-blueprints/just-dna-registry-triage/backup.sh`
  pushes this seat's scratchpad and handoffs to the private overlay, branch `just-dna-registry/triage/local`
  (first push 9e1de66). Its scratchpad and handoff paths name session d84c05ab; after a `/clear` gives a new
  session id, edit both lines. Run it again after any scratch work worth keeping.
