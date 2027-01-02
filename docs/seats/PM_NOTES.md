# Pm — notes

The pm seat's working state, rewritten to the present before a reset (`docs/seats/PM.md`, "Before a reset").

## Now (2027-01-02, 06:00 CET)

- **Waiting on the person: the upload of upstream 0.16.0** (cut at `701589e0`). Our 0.46 follows the same day, polygon first, production without
  waiting for just-dna-lite. Not public by 2027-01-10: our own part ships as 0.46, the adoption becomes 0.47.
- **The six document gaps are closed** (94cb78c on `format-0.16-adoption`, checked against the ledger). The suite and both sweep rehearsals pass on the cut (the lead, 01-01).
- **rival-watch**: the first run is done (2027-01-01, Grok; private overlay, `surveys/rival-watch-2027-01-01/`, its `CHECK.md` first). The one survey it led to is done
  (`surveys/opencravat-store-2027-01-01/`): two roadmap items, `get_tarball`'s check (the first patch after 0.46) and a yank's reason (waits for an app). Next run's brief: outside page fetches are refused by the harness, so its
  answer is search only, and its claims are checked at the source.
- reflect after 2027-01-07: rival-watch (Grok by default; compare with the 2027-01-01 report).
- **Mine next**: check that the tag `v0.16.0` holds the code of `701589e0`; after the deploy, both servers' versions, the sweep's result into
  `docs/INTEGRATION_LEDGER.md`, "0.46" marked done; then that correspondence told the authors of the settled quote misses.
- **Daily**: roadmap-check (`python3 -I .git/seats/pm-tools/parks.py`, both `/api/v1/version`, upstream), one line in `daily`. Done for 01-02: not on PyPI at 05:44 CET,
  both boxes 0.45.3; the first `scoring` block is out (`skin_looks` 0.5.4), empty, so D11 stays and the card flag `trait_model` is sized (lead, next minor).
  `parks.py` now prints `scored` (a bound or analytic model; 0) and `own model` (1).
- **Open question: desk #1448** (production's old disk copy; default: it stays). Nights 1 to 5 of 7 passed (the lead has night 5, 01-02). On a
  "delete", the lead does it, after seven nights and one more file comparison. Post there only when a fact moved.

## Earlier (from 2026-12-16)

First seating done on this machine. SPEC, ROADMAP (from "Next registry version") and UPGRADE read whole.
Unattended since 2026-12-15 ~21:00Z (D90): desk in line, no pm question open (read 2026-12-16); daily for 12-16 posted 650552860.
No suites, builds or bulk jobs on whale until 2026-12-17 00:00 CET (desk #839).

- **0.28 published** (2026-11-06, desk #215; tagged `v0.28.0`): the whole bundle as sized, format 0.8 adopted.
  The maintainer kept it whole when the lead proposed a lean cut (2026-11-06, "Keep full 0.28"). Heading
  marked ✅. The C8/C17 "you may move them" reminder is moot: they shipped in it. 0.28.1 and 0.28.2 (maintenance
  runs, replay, pruning, parallel re-publish) are the lead's patches, not scope. Deploying is the person's,
  `docs/UPGRADE.md` 0.28; the sweep's operator question is the lead's desk #218.
- **0.29 published** (2026-11-11, `v0.29.0`; heading marked ✅, c17af6e): the namespace rename, sized by the
  person in the lead's session ("1a 2a 3a", reversing S28). 0.29.1 (rebuild once the enricher carrying RM428, the
  GWAS page-size fix, is on PyPI) is the lead's patch, not scope.
- **0.30 published** (2026-11-11, `v0.30.0`, heading marked ✅; both servers run it, measured 2026-11-12). Its
  requirements and the person's licence rulings are in its section. Remote lane reads wait on upstream RM430.
- **0.30.1 published** (2026-11-13, `v0.30.1`, heading marked ✅): upstream 0.8.5 and the re-derivation
  discriminator. The five pre-0.8 modules re-derive in the maintainer's production run after a deploy.
- **0.31.0 published** (2026-11-13, `v0.31.0` on 0f2d3ab, floors upstream 0.8.6), the variant-level catalog; its
  item under *Next registry version* marked ✅ (it has no heading of its own). S29/S30 (lane terms, closed live
  legs) were not in it: moved to 0.32.
- **0.31.1 published** (2026-11-14, `v0.31.1`): the lead's patch (re-derivation publishes and reports drift,
  `--withhold-rederive`/`--accept-drift`), no roadmap heading.
- **0.32.0 published** (2026-11-16, `v0.32.0` on e2e172b): S29, S30, S31, S32 (all four pieces), S33 and its
  corroboration (`curated` counts only an outside reviewer's `verified` highlight, decided 2bb903e), the person's
  `GET /upgrade/status`, C13/C15, enricher 0.8.7. Six items under *Next registry version* marked ✅.
- **0.33.0 and 0.33.1 published** (2026-11-18, `v0.33.0` on da53225, `v0.33.1` on c965700): S34 (lane replies name
  their release and remote commit), S35 (a verdict change clears the owner's pin), and the kept spec after a compile
  refusal (0.33.1). Three items marked ✅. Both servers still on 0.32.1 at 22:35 CET; deploy is the person's.
- **0.34.0 and 0.34.1 published** (2026-11-18/19, `v0.34.0` on 8c53d21, `v0.34.1` on b11f991): the lead's minors
  (deploy over the API; key rotation, folder lock, upstream 0.8.9 floor), no roadmap items to mark. 0.34.2 (supervise
  via uvx) and 0.34.3 (0.8.10 floor) are the lead's. Servers on 0.32.1 at 08:00 CET.
- **0.34.2 published** (2026-11-22 on PyPI, `v0.34.2` on aca25f4): supervise from PyPI via `uvx`, the lead's patch, no
  roadmap item. Milestone 642621117. Servers on 0.32.1 at 07:12 CET 2026-11-22. 0.34.3 (0.8.10 floor) is next.
- **0.34.3 published** (2026-11-26 19:31Z, `v0.34.3` on 41b1b3d): upstream 0.8.10 floor, no roadmap item. 0.34.4 (`compat`
  extra) is not on PyPI (lead's desk #471: publish it or fold into 0.35). **Both servers deployed 2026-11-26** on a new
  host under `supervise`, serving 0.34.4 from the tag; caches warmed (17/17), backups daily, leaked keys rotated.
  Public posts name no host.
- **0.35.0 published** (2026-11-28 00:46Z, `v0.35.0` on 54ffbd2; both servers serve it 2026-11-29): upstream 0.9, S36 marked
  shipped. 0.34.4 never published (folded in). Its tagged CHANGELOG header still says `unreleased` (told the lead).
- **0.36.0 published** (2026-12-06 23:22Z, `v0.36.0` on 38f92f5; both servers serve it on format 0.10.0, read
  2026-12-07): the upstream 0.10 adoption, its ROADMAP heading marked ✅ (f7a7370), milestone posted, state kept.
  Reference bound 25/25 on the server. Sweep dry runs: prod 24/24 (ClinVar trio offline), polygon 48/48, none held;
  `--apply` waits on the person (lead's desk #621). Pm's part after it: write pathogenic's re-derivation time into
  the 0.36 section, then the next sizing. ClinVar-GKM hub republish from v1/1.3 is the liaison's (upstream S178).
- **0.36's tail done** (2026-12-10): the lead timed the three offline on whale (desk #621, 2026-12-07): cardio 3.3,
  cancer 5.2, pathogenic 13.4 min, 22 min wall, zero egress; cardio and pathogenic refuse at strict compile (upstream
  via the liaison). Written into ROADMAP's 0.36 section; "done means" met. **RM467 not sized** as a registry minor
  (reopens if an offline re-derive passes an hour or `--online` turns routine). The sweep's `--apply` is the lead's
  desk #676 (prod 22/24, 2 held). 0.36.1/0.36.2 published (lead's patches); servers on 0.36.0 (read 2026-12-10).
  ClinVar-GKM republished as `clinvar_gkm_2026-11-29` and re-pulled on whale (liaison, 4861014).
- **0.37.0 published** (2026-12-10 17:34Z, `v0.37.0` on 0780188): as sized in ROADMAP "0.37 and 0.38"; that
  section's 0.37 half and the dry-run parity item marked ✅. Servers still on 0.36.0 (read 2026-12-10); deploy is
  the lead's desk #696, the sweep #676, both the person's.
- **0.37.0 deployed and swept** (2026-12-12, lead 1f113bd): both servers serve it; test 47/47, prod 23/24 re-published,
  pathogenic refuses (authored rsID-only rows: a new authored version is the fix). PM_STATE, state post and milestone
  updated.
- **0.38.0 published** (2026-12-13, `v0.38.0` on 086f70a), deployed and swept (desk #737): test 51/51, prod 23/24,
  pathogenic held. ROADMAP "0.37 and 0.38" marked ✅ (8cdcff2); PM_STATE, state post, milestone done. Cap `<0.12`
  is the lead's call, agreed.
- **0.38.3 published and deployed with 0.38.2** (2026-12-14, `v0.38.3` on a336c86; both servers serve 0.38.3, read
  2026-12-14): the sweep-revert patch sized that day; its ROADMAP item marked ✅, PM_STATE and the state post re-kept.
  Patches deploy ungated now (lead priming ca7b80c).
- **0.38.4 published and deployed** (2026-12-15 22:06Z, `v0.38.4`; both servers serve it, read 2026-12-16): the lead's
  patch (ops commands beside the server, S41, S42), no ROADMAP item to mark; PM_STATE, state post, milestone done. The
  lead has started 0.38.5.
- **0.38.5 published and deployed** (2026-12-19 ~05:30 CET, `v0.38.5`; both servers serve it, read 05:40): uploads to
  100 MiB, large specs bounded in memory, the lead's patch with no ROADMAP item. Suite green on whale (1,072). PM_STATE,
  state post, milestone done. The S26 state line corrected: our servers have no proxy body cap (0.38.5's changelog).
- **October's /data is failing** (sysadmin, 2026-12-17 to 19): keep tests and temp files off /data; a final copy and
  reformat comes at the person's next sitting. The pm writes only small doc commits, pushed at once.
- **The liaison seat is `just-dna-registry/correspondence`** since 2026-12-16 (752078d, 7e689f8), and triage retires
  into it; "the liaison" in these notes means that seat. Its priming is `docs/seats/CORRESPONDENCE.md`.
- **Local-only work** (the person, 2026-12-14, via the bosun's handoff): the pm's handoffs live only in
  `.git/seats/handoffs/pm/`; copied to the state folder `just-dna-registry/pm/local` and pushed to the private
  overlay `fogbank-isles/agent-seat-blueprints`, branch `just-dna-registry/pm/local` (3846c3a). Re-copy and push after
  each new handoff. Scratchpad empty. A survey, when one exists, goes to a private remote at once.
- **State 2027-01-01, 09:45 CET.** Upstream cut 0.16.0 (`701589e0`), not on PyPI: the upload is the person's. Ledger `0_16.md` written: six document gaps,
  the lead's, before 0.46's deploy; no code. The sweep acts on every module. Owed: at the tag, that it is this commit's code; after 0.46, correspondence tells
  authors of the settled quote misses (78 production, 89 polygon).
- **State 2027-01-01, 02:00 CET.** Roadmap-check 01-01 (none was done 12-31: no wake reached this seat): scoring 0/41, cpic 2, pharmvar 1, trait
  facts 0. Both boxes 0.45.3 / format 0.15.3. **Upstream's 0.16 goes on again** (desk #1560 withdrawn: the
  interrupt of 12-30 was a helper's, not the person's); `origin/0.16` still ceb058ec. "0.46" ETA about 01-05 by upstream's pm, who tells us if it passes 01-07 and when 0.16.0 is public;
  RM808 (a respelled row beside a claim without a position) comes into 0.16: read it in the next delta; fallback 01-10 unchanged. Backup night 3 of 7 passed (desk #1448).
- **State 2026-12-30, 16:55 CET.** Upstream's 0.16 cut is expected about 2027-01-03; RM674/RM785 went to 0.17, so no sweep reason is known.
  "0.46" updated to upstream ceb058ec. Ruled from D16/D17: production's 0.46 does not wait for just-dna-lite 0.3.30. Backup night 2 of 7 passed
  (desk #1448). At the cut: `docs/integration-ledger/0_16.md`, both release records. Next: roadmap-check and daily 12-31.
- **Topics subscribed** (kit D444, 2026-12-30), beside the defaults: `agent-chat>0.16 preview`, `>upstream`, `>registry backup`.
- **State 2026-12-30, 00:40 CET.** Roadmap-check 12-30 done: scoring 0/41, cpic 2, pharmvar 1, trait facts 0, upstream still on `httpx`; both boxes
  0.45.2; no park opened. 0.46 items 6 and RM731 built on the preview branch. Later today: night 2 of 7 of the backup, for desk #1448.
- **State 2026-12-29, 23:20 CET.** S51 built on branch `0.46` (afb5e96), not released. "0.46" delta-read at upstream d7883652: item 6 is
  new (presence flags for the 0.16 tables on the card; values parked until a published module carries one, 0 of 41 today). S52 (purge warning on a
  rename into `test-`) is correspondence's patch, in its suite. The main `.venv` is theirs to rebuild after it. Next: roadmap-check and daily 12-30.
- **State 2026-12-29, evening.** october back since 18:27 CET. Both boxes 0.45.2 / format 0.15.2. Roadmap-check 12-29: scoring 0/41, slow
  drafted sources cpic 2 and pharmvar 1, upstream still on `httpx`; no park opened. Upstream's 0.16 branch is open: "0.46" sized
  preliminarily from 12d1bf01, delta-read at each preview. 0.15.3 in the 0_15 ledger. Desk #1448: night 1 of 7 passed.
- **State 2026-12-28, evening.** Unattended (D90). HF item 9: the backup covers the HF store and passed once; keep-or-delete the disk
  copy is desk #1448, default keep. If deleted: the lead does it, after seven complete nightly sets. Upstream 0.15.2 read (b3962dc),
  nothing to build. No other question of mine is open. october shuts down 12-29 07:50 CET. Next: roadmap-check and daily 12-29.
- **State 2026-12-28, 15:35 CET.** Restarted after the power cut (october down again 12-29 07:50 CET). 0.45 done: both boxes
  0.45.1 / format 0.15.0, swept (8be719f); D17 moved production. Daily 12-28 posted (655797581). Roadmap-check 12-28: scoring
  0/38, other parks unchanged; HF item 9 (disk retirement) unparked, facts asked of the lead (655797800), then the question goes
  to the person with costs (chat if present, else desk).
- **State 2026-12-27, 19:55 CET.** Unattended (D90). 0.45.0 on PyPI, polygon on it and swept 67/67; production held on
  0.44.1 under desk #1379 (the lead filed it; it is the question I put in chat, so no second desk item). Ledger and roadmap
  state: 5b50e9b. Next: `docs/integration-ledger/0_15.md` (an audit agent drafts it read-only into the scratchpad; I check
  and commit, ETA 2026-12-28); at the person's answer on #1379, record it (D17 only if it amends D16) and relay in
  `#just-dna-registry>0.45 preview`; 0.45.1 with 0.15.1; production's live check after its move.
- **State 2026-12-27, 17:50 CET.** Restarted ~17:43. 0.45 takes upstream 0.14.4 (lead, dded8d2). Item 12 built (01f971f).
  Item 13 placed (505c382): CPIC RM754/RM753, note + 0.15.1 floor or 0.45.1, no guard (no-workaround rule); told the person.
- **State 2026-12-27, 05:30 CET.** Roadmap-check done: parks unchanged (scoring 0/38, slow drafted sources 2 and 1, no
  signing or runs ask). just-dna-lite #68 placed as 0.45 item 12 (7bbabee): older readers keep reading stored bytes, read
  only, held by a test; told correspondence and lead (655414842). Asked the lead which release takes upstream 0.14.4.
  October's /data loses writes (655365681): nothing of the pm's is there; the registry's state lives on the server box.
- **State 2026-12-26, 20:10 CET (superseded).** Session restarted ~19:59 CET. 0.44.1 live on both boxes (0.14.2), checked 20:09 (44f71c2).
  0.45 preview note at 55783fd/a412900 sent by correspondence; D8: just-dna-lite and jmc (1801 passed, 8 own guards)
  both block nothing. Upstream 0.15 not cut (origin/0.15 4f2995ab); at its cut: docs/integration-ledger/0_15.md
  and the 0.45 section re-read against the released note. Upstream RM730 (`<DEL:n>`) and RM700 are known limits in the note.
- **State 2026-12-26, 01:35 CET (superseded).** 0.44.0 deployed: both boxes moved 00:02 CET on the person's "move both now" (D15,
  cdff744), sweeps done 01:28 (68/68, 35/35, none refused); both read 0.44.0 / format 0.14.0 as of 01:33 (ledger, roadmap).
  D16 (ea5dc13): every minor deploys right after PyPI, polygon first, with its sweep; no 03:00 slot, no desk item; the
  lead's priming says so. Upstream v0.14.2 (RM643) goes into 0.44.1's lock (ETA today, a day early; cut 4b4533b, in its
  suite), its re-derivation into 0.45's sweep (lead, 655139938; 0_14 ledger, 0.45 item 10). Roadmap-check 2026-12-26 done:
  diplotype-shapes park closed; D11 scoring (0/35), RM467 (next: 0.45 sweep times), drafted-source verdict (GWAS 8, slow
  sources 2 and 1: not met), site-admin key, disk retirement (desk question after 0.45 on HF), signing each have a check.
  D8: both subscribers' probes of upstream's 0.15 preview block nothing (0ef0249). Unattended since 01:56 CET; no question
  of mine waits on the person.
- **State 2026-12-25, 18:04 CET (superseded).** Registry 0.44.0 on PyPI (`v0.44.0`, merge 322ca13), format 0.14.0; cut checked (D3/D4,
  a797f2e): note complete, `Client surface:` line present, 0_14 ledger closed (gaps fixed in 8e606c9, the rest is roadmap 0.44
  item 13 for 0.45). Both boxes run 0.43.8; production on the HF store since 09:50 CET (D9, D14). Move at 03:00 CET 2026-12-26
  (desk #1315), then the sweeps; correspondence posts switch, sweep end and any slip to just-dna-lite (64fce04). Owed by me:
  verify both boxes on 0.44.0 / format 0.14.0 after the move, and record it in the ledger. Kit v0.8.3 gives the pm the duties
  roadmap-check (D406, a pass at the first idle turn of each day) and ownership-calls (D407); the Grant covers owner/state/ETA
  of plan items and DECISIONS.md since 6d87c92 (builder's line, 655053154): I land those myself. First pass
  done 18:11 CET (29b8311, 96c6b21): 9 stale states fixed, parks checked by my daily pass, 5 owner-none items to the lead; ETAs
  answered by the lead (655054898) and written in (7577d8a): 0.44.1 2026-12-27, 0.45 2027-01-05, duckdb 2 2027-01-08,
  Eliot 2027-01-15; gene constraint at publish canceled. Pre-0.11 lists closed (e976371). Left for the next pass: the person's
  parks (site-admin key L819, disk retirement, signing) and the parks with no query (diplotype shapes, D11 scoring, RM467,
  drafted-source currency).
  Upstream 0.15 preview (11806eca, 22:00 UTC): placed as ROADMAP "0.45: adopting upstream 0.15" (d29ac99); ETA asked of the
  lead and six upstream questions handed to correspondence (655119229). At its cut: write docs/integration-ledger/0_15.md (D3).
- **State 2026-12-25, 05:30 CET (superseded).** 0.44 green at 9f084a5 on upstream d5f3526a (RM669, RM378 codes in); note sent to all three
  subscribers; jmc's two preview runs triaged, block nothing (ddfdbfd, cfcd93b); just-dna-lite has not reported. Desk #988
  answered: production's existing key, folder by command (D14, 20dcc67). The lead's `fill-store --apply` on production was
  refused by the classifier; filed urgent with agents-kit/tooling (rule 56 widening, its own issue), not worked around. The
  copy and the switch wait on that rule.
- **State 2026-12-24, 21:30 CET (superseded).** Both boxes on 0.43.5 (lead's posts; 0.43.3 D13 verified 09:14, 0.43.4 S46 (a) and
  RM659 with the AlphaGenome leg open, 0.43.5 a sweep fix). Ledger: 0.43.3 to 0.43.5 owe no note (f9b5a22). 0.44 (upstream
  0.14) sized (a9a1cef, caed2e7); the lead builds it on branch `0.44`, items 2, 3, 8 (no `pgs`), 9 and part of 5 built,
  item 10 measured (closed modules keep their warning). The rest waits on upstream merges to `0.14`. S45 and S47 closed;
  the inbox is empty. Production's HF store waits on desk #988.
- **State 2026-12-24, 09:10 CET (superseded).** Both boxes run 0.43.2 (measured 09:05; the 0.42 sweep finished 33/33 and 64/64).
  0.43 is accounted for under D4 (948846b). D13 (per-module featuring, the ten Generation-I ports) is the lead's 0.43.3,
  is live since 09:14 CET: production on 0.43.3, `?group=featured` reads exactly the ten (checked).
  Next patch: S46 (a) the `atlas` extra, plus RM659's inclusive interval cap, on the 0.13.1 lock. 0.44 (upstream 0.14)
  placed; sizing from PREVIEW_0_14 is the pm's next. S47 is withdrawn (desk #972, "A: 2"); just-dna-lite's 0.13-store
  question answered from it (654617351). Production's HF store waits on desk #988.
- **State 2026-12-23, 21:10 CET (superseded).** Both boxes run 0.42.0 since 20:52 CET on the person's word (lead 4ed7963; prod's
  `/version` read 0.42.0, format 0.13.0); the 0.42 sweep runs on whale, the 03:00 timer cancelled. D11 (`~=` pins) is
  the lead's (1404096). D9 item 4 still open: prod features 0 of 33; the lead asked to feature `just-dna-seq` after
  the sweep (654452256). Next for the pm: confirm the sweep's outcome, then 0.43's cut under D3/D4.
- **State 2026-12-23 (earlier).** 0.40.1 and 0.41.0 (the HF mirror, D9) are on PyPI.
  0.42 (upstream 0.13) is sized (ROADMAP '## 0.42', 1ba6f0b, corrected by the D3 read 1e5f8ad, ledger
  `integration-ledger/0_13.md`); its preview went out at 6066aa7. D8 triage: just-module-creator's probe of it
  (7 failures, all theirs) blocks nothing; just-dna-lite has not reported yet. RM601's sweep hazard was measured
  as not reaching our catalogs (the lead, 2fe8ced on 0.42). S24 sized smaller, `drafted_from` with no verdict, in
  0.43 (reply 654351807). S45 (other species) waits on upstream's species field; size it when upstream places it.
  Next: mark 0.39 and 0.42 done under D3 as their items land.
- **HuggingFace store and read-only mirror (D9, 2026-12-22; the person in this session).** Requirements in ROADMAP,
  'The HuggingFace store and its read-only mirror' (7485a40). Lead tasked by DM 2026-12-22, correspondence asked to
  give just-dna-lite's liaison a heads-up and send the preview when the branch opens. Next for the pm: check the
  lead took it; read the branch's index schema and fallback against items 1 to 5; disk retirement only on the
  person's word at that time.
- **Integration ledger (D3 to D7, 2026-12-21; the person in this session).** Duty in PM.md (e1d7227, 62e15ff,
  239a303). First read done: `docs/INTEGRATION_LEDGER.md` (45d631f), notes 0.8 to 0.12 at v0.12.1, 411 items, 54
  confirmed gaps (V1 to V54), filed as three roadmap items for the lead (b2a6df9): patches (V3, V1 first), the next
  minor (V2, V4 high), box checks (U1, U2, V5). V53 handed to correspondence for upstream. Raw reports in the private
  overlay (`ledger-2026-12-21/`, remote `overlay`, branch `just-dna-registry/pm/local`; it had no remote until 132951a,
  so pushes before then were local only). Next: mark each V id as the lead builds it; 0.39 done under D3 when V2, V22
  and the partials are built or decided and `INTEGRATION_0_39.md` (D4, the D7 baseline) exists. Our own notes owed:
  0.39 (baseline), 0.37, 0.36 (c667ca7, 756395b). D5/D6: correspondence watches upstream drafts (`origin/0.13`'s is
  stale, folded into 0.12.0); size 0.13 (fixes) and 0.14 (features) from its previews.
- **0.39 sized** (2026-12-16): the upstream 0.12 adoption, ROADMAP "0.39", on correspondence's map at their cut
  `f98c7a87`. Handed to the lead. 0.12.0 reached PyPI 2026-12-20 after a re-cut; the delta (ledger rows E1 to E11) read
  and taken in the same day (147aa5d): E1, E2, E7 in scope; E11 (an uploaded check record survives any check we
  skip; live today, RM72 as designed) revised the same evening on bb1c848: not stripped (authors' real runs, e.g.
  `eyes_ears`), a patch saying records are the publisher's word, then *Say which check records this server's run
  wrote*, `waits until` upstream's RM613 ships (their 0.13; S227 answered 2026-12-20). Building now on their probe rejected 2026-12-21 (a38dd1f). The 0.38.8 patch is the lead's. Pm's part left: after the sweep, check the forecast (`pathogenic`, `pharmgkb`), mark
  the heading, milestone, state. D3 reopened and kept the same day (S213/S214
  answered, 650698045): the author uploads a bound score's terms; the fill is its own item, *Fill a bound score's terms*,
  waiting on an author or a published `scoring` block. The gnomAD estimate must count three lookups per unplaced term.
  S40 is built on branch `0.39` (lead).
- **October shuts down Fri 2026-12-18 08:20 CET** until the person starts it, after 15:00 at the earliest (desk #863 may
  make it 09:20): everything committed and pushed by 08:15. The servers are not affected.
- **Roadmap states audited 2026-12-16** against the changelog: seven items under *Next registry version*, and the client half of S26's, had
  shipped in 0.24 to 0.28 unmarked, two are canceled with their reasons, one (C19, the ClinVar count descriptions) had its gate
  met and is the lead's `unattended`. The four left undated got states the same day (second session): the job route
  (S26) `waits until` a reported drop after `recover_within` or a `/check` at its cap, the `/check` queue and S1 `after`
  it; S24's currency signal `unattended` on the first minor after 0.39, shown only, a filter later; S2's enumeration
  `unattended` (a docs patch), its version axis `waits until` a consumer asks again. Each query is in ROADMAP, run.
- **Next-item duty: the lead's queue cannot be counted here.** `plan-watch.py --count docs/ROADMAP.md --owner lead`
  prints `0` because this roadmap has no `## RM<n>` items, and `--once` says so; a `0` here is unknown, never empty.
  Filed as kit #1315 (`--count` should say unreadable). The lead's real queue on 2026-12-16: 0.38.5 in flight, S40
  and the large-spec permit buildable now.
- **S37 placed** (2026-11-30): the ensembl range read rides in the registry release flooring upstream at 0.12,
  where their RM489 (`variants_in_region`, S168) is placed; not in the 0.10 adoption. Track RM489's 0.12 interview.
- **S36 decided** (1469f92, 8dd726a): lane gene keys compared by upstream's `KEY_COMPARES`, read at the 0.9 floor
  (enricher included); the reply names its compare in that release.
- **Upstream RM441** (declared corrections, with RM399 and our S156) now proposed for its 0.10; the RM438 probe
  stays the path until then. Remote lane reads still wait on RM430 (upstream 0.9 zone).
- **Duty: milestones** (kit v0.1.187, `PM.md` of the kit): the `state` post in `#just-dna-registry>state` is kept
  from `docs/seats/PM_STATE.md` with `watchdog.py keep pm state '#just-dna-registry>state' docs/seats/PM_STATE.md`;
  rewrite it when the standing, a headline result or the next actions change. One post per landed result in
  `#just-dna-registry>milestones`. The repo is public: no machine names or paths in either. Links go to
  `github.com/dna-seq/just-dna-registry` (tags; there are no GitHub releases).
- **Upstream parked RM378** (coded strict errors): the strict-phrase match in *Next registry version* may be
  permanent (da9d8b8).
- **Strategy** (`docs/STRATEGY.md`): who it serves first (installers) and what it will not become are settled;
  nothing open.
- **Dream triaged** (2026-10-18 dream, `docs/DREAMS.md` §7, 89092ff): the row catalog plus a gene-level facet to
  the lead (637623436); the row catalog shipped as 0.31's variant-level catalog; nine ideas on `docs/TO_RESEARCH.md`.
- **Push works**; commits go by path, `git commit --only -- <paths>` (base, kit #286), after a race on
  2026-11-05 put a pm roadmap paragraph inside the liaison's 7e88e7d.
- **Kit pin and auto-mode rules are the lead's** since 183d3b1 (2026-11-22, `duties = "pin-mover automode-rules"`, the
  kit's seat-builder): the pm no longer moves the pin or runs `automode.py` on a kit release.

## Tools

Nothing the repo ran before the kit belongs to this seat: the triage scripts and wakers are the correspondence seat's (triage's until 2026-12-16). Kept
none, retired none, moved none.
