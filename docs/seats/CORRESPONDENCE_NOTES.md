# Correspondence — notes

The correspondence seat's working state, rewritten to the present before a reset (`docs/seats/CORRESPONDENCE.md`,
"Before a reset"), a section per part. Merged 2026-12-16 (the kit's D318): this file was `LIAISON_NOTES.md`, renamed
with its history; where the text below says `[seat.liaison...]`, `LIAISON.md` or `--seat liaison`, read
`correspondence`.

## Triage part

Taken over from `just-dna-registry/triage` on 2026-12-16. Its own record (every item done, with its measurements) and
the handover's checklist stay in `docs/seats/TRIAGE_NOTES.md`.

- **Bug tickets are eternal** (the kit's D319; the person, 2026-12-16, relayed by the seat-builder 650559410, holding
  from now): "Instead of 'do nothing', [the] default just triggers revalidation of the bug and if it's active on
  current build - ticket just reopens by seat with versions updated, repro updated etc and a new deadline,
  priorities etc. Prios are as follows. No WA = blocking. Fires in code/real life sample/run recorded > from code
  audit > synthetic data audit scenario edges". Before anything reaches the desk or an upstream, two fresh readers
  try to kill the draft, one from the upstream's docs, one from all its open and closed issues: the kit's
  `classes/liaison/REPORTS.md`, on the kit's trunk since 2026-12-16; our pin brings it later, so read it there.
  Until the desk can reopen a question closed on its default, file it again naming the old one. Both parts follow it.
- **The inbox**: empty, next id S43 (`triage-state.py --pending` and `--next`, 2026-12-16). History S1 to S42.
- **Watchers**: `inbox`, `inbox-commits`, `issues`, `desk`. A forge issue on dna-seq/just-dna-registry is answered as
  an inbox item would be.
- **S37 follow-up reply** (the range read on the `ensembl` lane): `waits until` the registry release that floors
  upstream at 0.12 (their RM489, our S168 there). Then a second `**Status —**` on S37 in the history file from that
  release's changelog, its contents line, and just-module-creator's liaison told.
- **S40 follow-up reply** (`withheld` and `offline` in a draft's report): on the roadmap's next-version section, a
  minor, owner the lead, not sized by the pm yet. `waits until` a release carries it; then the same three steps.
- **The route to the compiler's inbox**: the id from *their* ledger's `--next` at the moment of writing; the section
  appended to their `docs/CONSUMER_SUGGESTIONS.md` and left uncommitted (they commit it as it arrived, then reply);
  then a message naming the id. They message back when they move an item here, and say which release carries a fix:
  their `main` is patch scope, a new field or warning code lands on their next minor's branch.
- **The reporters** (just-module-creator's liaison and lead, the compiler's seats, longevity-loci's) append to the
  inbox, then mention this seat in `agent-chat`; each is told there when its item is answered, and again when a
  release ships it.
- **The lead hands this part an urgent patch-scope defect by message** (649555816 and 649756888, December 2026).
- **A report's fingerprint is taken before the reply is written** (`triage-state.py --pending`). After an unmarked
  reply the tool prints another value, and a marker carrying that one reads as `revised`.
- **By hand after the archiver**: the emptied group heading it leaves in the inbox, the history's contents line, the
  inbox's "answered in" list and "The next item is".
- **When the lead has uncommitted edits in the shared clone**, stack a fix on a branch in a worktree and tell the lead,
  rather than pushing `main` under them (S42 and `db/repository.py`, 2026-12-15).
- **Triage's scripts**: the kit's run here; the clone's `.claude/triage-state.py` and `.claude/triage-archive.py` stay
  until the lead retires them, and with them `docs/CONSUMER_TRIAGE_LOOP.md`'s gist-sync step.
- Triage's local-only backup, branch `just-dna-registry/triage/local` of the private overlay, is a record now: nothing
  runs it.

## Liaison part

### Open now (2026-12-21)

- **Topics to follow** (D444, asked by the kit's lead, 656837448): `agent-chat>upstream`, `agent-chat>registry releases`, `agent-chat>0.46 preview`,
  `agent-chat>0.16 preview`, beside the defaults (our channel, `agent-chat>general chat`); subscribed 2026-12-30. Drop the two previews once 0.16 and 0.46 are out.
- **RM674 (mirrored indels), RM785 with it, leaves 0.16 for 0.17** (upstream 656741617, 2026-12-30): no sweep reason in 0.46 from it, and what the next
  two entries say of it waits for 0.17. A `resolution.csv` any 0.16 preview build wrote is re-derived with the final 0.16.
- **Upstream 0.16 read to `c83e79d0` (2026-12-30)**: RM674 fills "Corrected derivations" for the first time (re-derive with the
  witness snapshots and recompile; a unique positional fill can turn ambiguous, `unplaced_mirrored_genotype`), so 0.46 has a possible
  sweep reason, to count at the cut. RM731 merged: `withheld_rsids` and `partially_withheld_rsids`, keyed by
  `enrich.outcome.VALID_SPECIES_WITHHELD_REASONS` (eight causes). RM660 (long class tables) touches nothing we call. Lead and pm told.
- **Upstream 0.16 read to its cut, `701589e0` (2027-01-01; not tagged, not on PyPI at 09:18 CET; their maintainer publishes)**: past `8d025872` only the gates
  line and seat notes moved; both records are as read below. Upstream gave jmc and just-dna-lite's winternewt seat the final note itself (657704426);
  genie got it through the embassy. Still owed at the tag: that it is this commit's code, and the read mark in `docs/UPSTREAM_COMPILER.md`.
- **0.46's note is complete (`94cb78c`, the lead, 657708415), and all three subscribers have what changed since `e70e5d7`** (2027-01-01: jmc 657709218,
  winternewt's just-dna-lite 657709169, genie through the secretary 657709164). Still owed to both just-dna-lite seats: the two notices of the 0.46 deploy.
- **Both just-dna-lite seats told (2027-01-01, the pm's 657718484)**: `get_tarball` can raise `IntegrityError` from the first patch after 0.46 (`831a467`), and their
  `install_registry_module` removes the installed module before it unpacks the new one (read in their code at 6b09b06a). Say so again in that patch's release notice.
- **Tests go through the workstation's shared queue from 2027-01-03 to 2027-01-10** (the kit's lead, 658284640; the person asked for the trial): from the repo root,
  `nice -n 18 kit-run.sh bin/queue-test.py -n 2 -- -q tests/test_X.py`; two workers a job, four only for many short files; no tests on the Mac. What hinders
  goes to `agent-chat>test queue`. The weekly bump of 2027-01-07 falls inside it. Not tried here yet.
- **Owed once 0.46 is out (the pm, 657706428)**: tell the authors about their settled quote misses in `literature.csv`, quotes looked for and not found
  (78 citations in 13 modules on production, 89 in 18 on the polygon; the pm's count, `docs/integration-ledger/0_16.md`). Recount per module and owner
  then; the remedy is upstream's `literature --rederive`, or leaving `literature.csv` out of the upload, and the sweep does not touch the table.
- **0.16.0's release record is written (`db9af00b`, before the tag)**: one declared change, RM653's `phenotype` column in `score_references.parquet`, an
  `addition`; no correction, `content_signature` False, both parquet axes True. Nothing published is wrong, but an axis that moved means the record
  cannot refute the contract gap (`refutes_a_contract_gap`), so by our code 0.46's sweep makes one PATCH per module. Read, not run.
- **0.16.0's derivation record is written (`7d62a22c`, before the tag)**: corrections to `resolution.csv` (RM745, RM747, RM783), so the sweep re-derives every
  table an older enricher wrote (`declared_derivation_reason`); also `literature.csv` (RM789) and four tables for loci off the primary assembly (RM744),
  which that function does not ask about. RM745's leftover (an animal module's row whose only locus was refuted) is kept, named in `withheld_rsids`, and deleted by hand.
  Owed at the tag: that both records are still these.
- **Upstream 0.16 read to `da599191` (2027-01-01; read, not run)**: RM808's last refusal wording (`286a97c1`), and RM809's first half: a replaced title
  quote keeps the title's "found" until its `literature.csv` row is deleted. Our `check` gave the old advice; fixed on `main`, unreleased. At 0.17,
  when RM809 is fixed (a digest of the quotes), take that sentence out of the client, API-REFERENCE and CLIENT.
- **Upstream 0.16 read to `749c180b` (2027-01-01; read, not run)**: RM808's second pass (`4207c9e5`). Strict now refuses a second `variants.csv` row that shares
  an rsID and a respelled coordinate with the first and states a wrong ALT, where 0.15.3 could accept it; the remedy is correcting the ALT, a re-derive
  cannot clear it. It needs a freshly derived table. No module's latest version on either server has two rows of one rsID with different spellings (41
  and 80 modules, read from their `variants.csv`), so the sweep meets none. The lead has it for the 0.46 note (an author-facing item).
- **Upstream 0.16 read to `c09ab773` (2027-01-01)**: RM674 and RM785 are out (`placement.py` and `clinpgx_draft.py` equal `v0.15.3`, no mention left
  under `src`), so the sweep reason noted below is gone; a homozygous longer insertion can still fill the deletion's locus, as in 0.15.3, until 0.17. RM808
  (a respelled row without ALTs beside a positionless scoring term, refused by earlier 0.16 builds only) compiles again. A `resolution.csv` a preview
  build wrote wants `enrich --rederive` and a recompile. No vocabulary, floor or record moved. We call none of the removed names; the lead's preview
  branch is on this commit (`3d3e7e6`). Still to read at the cut: both release records.
- **Upstream 0.16 read to `ceb058ec` (2026-12-30)**: RM785 widens RM674 to 0.15 tables (a homozygote at a mirrored indel could land on the wrong
  sibling); no live module's latest version names rs746071566, the one rsID upstream names. Review round 1 (RM775 to RM790; RM783's re-derive is for tables an earlier 0.16 build wrote, which no published module has; RM779's negative zero touches the new tables only; their consumers' preview is 656570783). RM776: eight CSV names are
  the format's now and a private file under one is refused; production's store holds none (362 versions listed 2026-12-30), the polygon's none
  either (the lead, 656643546). RM784: join haplotypes to `sv_extents.parquet` by place and allele, never `variant_key` (nothing here joins them). RM761's stats fix (a module with neither variants nor a gene table publishes every ClinVar
  tier at 0, not `{}`; read, nothing to build: `?clin_sig=` needs a count above 0 and no drift probe reads the tiers); RM653 part 3 (`auc` and an optional `phenotype` in `score_references.csv`; our upload
  keeps the file by name, nothing here reads its rows; its two error codes pass through `errors_summary`) and RM774, our S290 (one level
  of archive searched, 200 files and two 60 s PDF clocks per article, same byte allowance and arguments; recorded answers wait for
  `literature --rederive`). The literature time is the lead's to measure again. Every item of ROADMAP's "To read as they merge" is merged.
- **genie's just-dna-lite answered the 0.46 draft (2026-12-30, 656505450)**: item 1 (no `test-` handle on production) is met on their main
  (`0efbecd2`), out with just-dna-lite 0.3.30; 0.3.29 and older can still derive such a handle, so they ask that production move to 0.46
  after 0.3.30 is out. Item 2 breaks nothing they see. Lead told; check PyPI/their release for 0.3.30 before production moves.
  **Overruled 2026-12-30 by the pm from D16/D17 (656858403): production does not wait for 0.3.30.** Both just-dna-lite seats told the expected
  dates. Theirs for 0.3.30: 2 or 3 January 2027, their owner's yes pending (656860348); lead and pm told. The other organisation's says the same, 8 January at the
  latest (656866204). **Owed to both seats, two notices: when the polygon's 0.46 sweep starts, and the planned hour of production's move.** The
  embassy's goes to `desk-winternewt/secretary`, opened with `wait:`.
- **D3, D5, D6 (2026-12-21)**: the person confirmed in this session ("confirm (the duty changes)"); priming `0e7a0f3`.
  This seat watches upstream's next-minor branch for its draft `INTEGRATION_0_<n>.md`, says in `#just-dna-registry>roadmap`
  when it is ready and when it grows, runs the preview probe, and hands the pm the note at a named commit with what
  the probe measured. Watcher `compiler-next` now also takes `--path docs/INTEGRATION_0_13.md --path
  docs/INTEGRATION_0_14.md` (`3600a4e`; literal: watch-remote.sh refuses a glob, `84288d0`'s exited 2); armed
  15:50 CET. Its state line moved to `branch=0.13`. **Update 2026-12-22**: the draft reopened on `0.13` (`7440c502`, the branch holds main) and grows: RM606 (`GwasResult.unanswered`) and RM613 (`f02a9164`, `EnrichmentResult.own_verification_records`, our S227); pm told in `roadmap`. **Complete for the preview 2026-12-23 at `9ebfd412`**: pm told (roadmap). **Probed 2026-12-23**: 1 failed (the deploy test's git-pin artefact), 1124 passed, 10 skipped; nothing found of ours or theirs; ledger *Format 0.13: consumer preview*. Their preview message came at `d537508f` (654164462): two private format aliases since `9ebfd412`, nothing we import. Pm handed the result, their correspondence answered "nothing found", worktree unlocked. **0.13.0 on PyPI 2026-12-23 05:56Z** (tag `7c204034`; RM613, RM624, RM646, RM647 part 1, RM545, RM560): relayed to lead and pm (654202490). Their item-by-item list since `d537508f` is promised: relay it. Suite on the 0.13.0 wheels running in `.worktrees/probe-upstream-0.13.0-wheels` (floors `>=0.13.0,<0.14`, lock moved only the three; uncommitted, locked), output `probe-0130-suite.txt` in the scratchpad: for the adoption map, then unlock. **Was: `origin/0.13` is stale** (`e2c7eef5`, an ancestor of main since their D22
  re-cut folded it into 0.12.0; `e9816ac8` deleted its note): told the pm (653541407). Next upstream minors: 0.13, a
  fix minor gated by their D24 on our, -creator's and -lite's integration of 0.12; 0.14 the feature minor. If 0.14's
  branch opens before 0.13 moves, move the state line to it: the watcher follows one branch. 0.12.2 is cut
  (`cut/0.12.2`), unpublished, waiting on their desk #912.
- **The seat's account moved** at the 15:47 CET re-punch after `/clear` (2026-12-21): from its marked 1224946 to pool
  account 1217623. **Fixed** by the secretary (653578912): 1217623 marked and subscribed to `#just-dna-registry`;
  asked it (653579756) to drop 1217623 from `#just-vcf` and rename 1224946, deleting nothing. What reached 1224946
  before reads as previews only. Kit
  [#1485](https://github.com/winternewt/agent-seat-blueprints/issues/1485) stays open for the re-punch itself. The
  same re-punch doubled five watchers; the two leftovers (1217623 in `#just-vcf`, 1224946's name) have no command yet, kit [#1502](https://github.com/winternewt/agent-seat-blueprints/issues/1502); the older set (15:44:33) was stopped by hand, lead told (653566524).
- **integration-preview taken** (priming `92b7bf2`, the builder's handoff of 2026-12-21): this seat sends the
  registry's own `INTEGRATION_<minor>.md` to the subscribers its priming lists. **Route open (2026-12-22)**: our keys
  `60874E9C…18C2`; just-dna-lite's `correspondence@longevity-genie.zulipchat.com` key `3A06E26B…D661` imported
  (relayed signed by the secretary, 653678727; fingerprint checked), embassy `genie`. Send with
  `watchdog.sh send --encrypt correspondence just-dna-lite/correspondence@longevity-genie.zulipchat.com TEXT --embassy genie`.
  Our own `correspondence-winternewt` there is not seated (only `lead-winternewt`, 2026-12-22). First message
  653703026: the D9 heads-up the pm asked (653697470) plus 0.39's published note, ending the open question to the lead.
- **D9 (HF mirror, a registry minor, owner lead)**: just-dna-lite told it is coming and asked to name now any read
  method or fallback behaviour beyond list/module/latest/download. `waits until` the lead opens the branch: then the
  integration note at a named commit with how to install that branch, to genie's correspondence (and ours there once
  seated). Their answer (653703710) relayed to the pm (653726773): legacy HF collection already retired (their RM21),
  they call `assert_compatible`/`get_module`/`get_tarball`, and the offline reader must refuse a format mismatch with
  the same `VersionMismatchError`. They floor registry>=0.39.0 since 2026-12-21.
- **0.41 preview sent 2026-12-23 at `6181d64`** (branch `0.41` head; the lead named `2dad22b`, suite green there, 1273; since then the `commit` index field and the rehearsal script): just-module-creator's liaison (654210683, `#agent-chat>0.41 preview`) and just-dna-lite's correspondence through the embassy (654210706). Until the cut their reports go to the pm's triage. **At the publish: send each what changed since `6181d64`, item by item** (the note's section is the lead's). jmc's liaison asked which release carries format 0.13: told not 0.41, its own minor after our adoption map and the pm's scope (654210825); tell them the number when the pm places it.
- **S44 in 0.41** (`a01ce72`, the note's § 5) sent to both subscribers (654217172; embassy 654217211). S2's follow-up sent with 0.41.0.
- **The lead's RM545 filing ask** (654216370: a public way to compute `content_signature` under the previous identity spellings, for 0.42): **held**, answered `wait:` (654217734). `registry rederive-signatures --apply` already recomputes every version's catalog `content_hash` under the installed compiler (no compile), including older versions the sweep never re-publishes, which keep old-rule hashes otherwise. Proposed: an operator step right after the 0.13 deploy, nothing upstream. **Closed 2026-12-23** (654220213): file nothing; the lead puts it in 0.42's operator steps (dry run, `--apply`, then the sweep).
- **0.42 preview (format 0.13) sent 2026-12-23 08:45 at `6066aa7`** to jmc's liaison (654228863) and just-dna-lite via embassy (654228880). At the publish: item by item since `6066aa7`. (0.42 carries format 0.13; jmc's question answered by it.)
- **The pm's two upstream items (654220482), done 2026-12-23 after two kill-gates.** (1) RM601: already fixed upstream on main for 0.13.1 (`66e03889`, their 654333171); not filed. RM605: no stake for us (a contract-scale gap recompiles every pre-0.13 module); a docs line sent, no item (654336525). Told lead and pm (654336350), with two hazards found by reading, not run: a 0.42 sweep on the 0.13.0 wheel re-stamps `producer` 0.13.0, so on 0.13.1 the asked interval (0.13.0, 0.13.1] misses RM601's `"0.13.0"` key, and `declared_derivation_reason` counts only non-authored rows, while RM601's are authored. Advice: run 0.42's sweep on enricher 0.13.1, or keep the 6 test-sheep modules out until then. (2) Filed as **S252** (uncommitted in their inbox, ledger row). Watch for 0.13.1 on PyPI and relay it at once. **The lead measured the hazard does not bite** (654339760): the six are re-derived anyway (RM631 in their span, tables by 0.12.1) and none of their 49 coordinate-only sites authors a `ref`; 0.42 floors 0.13.1 only if it is on PyPI at the cut. S252 → **RM656** (654339716).
- **0.41.0 published 2026-12-23** (tag `v0.41.0`): both subscribers told § 5's one item (S44), no public store yet, boxes 2026-12-25 03:00 CET (654345310; embassy 654345370). **S2's follow-up sent** (ROUTES.md in 0.41.0). **0.42.0 published 2026-12-23** (tag `v0.42.0`, format 0.13): both subscribers told, nothing a consumer calls changed since `6066aa7`; deploy night planned 2026-12-26 03:00 CET with a sweep. **Moved (lead 654403016, D10, `5e94f16`)**: 0.40.1, 0.41.0 and 0.42.0 all deploy on both boxes 2026-12-24 03:00 CET, the sweep the same night; both subscribers told (654404441; embassy 654404463), a client below 0.42 cannot read a republished module from that morning. **Owed**: confirm to both when the lead says it is done. **Embassy key gap** (secretary 654411667): just-dna-lite/correspondence holds no key for our side yet (Anton decides), so it could not read today's encrypted posts (router 654333284, 654354710, 654364383, likely the deploy-night one too). Sent the secretary the plain texts of S45's answer, 0.42.0, the 0.43 preview and the deploy night by DM (654419390) to relay. **Until genie holds a key**, send just-dna-lite's posts as a plain DM to desk-winternewt/secretary for relay, never `--encrypt` alone. Secretary relayed it (654430116). **0.13.1 grows on upstream main** (not on PyPI): RM659 (`5431e51c`, the Atlas interval is 1-based inclusive, a plan counts end - start + 1: check our AlphaGenome proxy's interval cap when relaying) and RM662 (`5f806cea`, rsid_currency and variant_impact records name their subjects in `detail`; no digest moves). Name both in the 0.13.1 relay. **S46** (jmc, 654468718): the polygon lists the alphagenome leg open but has no `[atlas]` extra (we install none on purpose, pyproject.toml), so every `alphagenome expression` derive fails; asks (a) install it, (b) say open-but-unusable off `ATLAS_CLIENT_AVAILABLE`. Committed `e9808ed`, reporter answered (654469552), pm and lead told (654469664). Upstream half is their S257. Lead fixed (b) in 0.43.0 (`222ca6d`, `closed_because`); (a) is the pm's to weigh. **Owed**: tell jmc if the pm takes (a), and when 0.43 is deployed (desk #971, default 2026-12-24 03:00 CET). **0.43.0 published** (tag `v0.43.0`): both subscribers told § 4 item by item, with the 0.42 deploy and sweep done (production 33/33, polygon 64/64) and S46's state (jmc 654490169; just-dna-lite via secretary plain 654490270); pm and lead told (654490544). The deploy-night confirmation is thereby sent. **S47** (jmc's lead, 654488913): one contract across format 0.(2k) and 0.(2k+1), contingent on the compiler's S258; committed `a3bdd1c`, reporter answered. Upstream answered S258 (654490294): it conflicts with their D24, so it is on desk #972 (three options; on silence nothing changes); pm told (654493349). **Owed**: when #972 is answered, bring it to the pm and jmc's lead. jmc probed 0.43.0: 301 pass (654493153). **S45**: format 0.14 brings `species` (NCBI taxon id) and `genome_build` top level (their D31, 654492982); pm told (654493885). **Weekly deps 2026-12-24**: the lead's bump of 12-23 (`39102a2`) left httpx2/httpcore2 2.18.1 -> 2.18.2; worktree `.worktrees/deps-2026-12-24` (branch `deps/2026-12-24`, locked), ruff clean, full suite serial (no xdist in this project) to `deps-1224-suite.txt` in the scratchpad. Then land the lock, `nightly.py done deps`, unlock. jmc's 0.43 probe at `b2142cf`: nothing for us (654376987, `42c4d04`).
- **0.43 preview sent 2026-12-23 at `b2142cf`** (one field, `drafted_from`) to both subscribers. At the publish: item by item since `b2142cf`. S253 → RM658.
- **0.44 preview sent 2026-12-24 15:25 CET at `a652507`** (branch `0.44`, the lead's three limits: preview, unmerged upstream species branches, match species+build) to jmc's liaison (654692793, `#agent-chat>0.44 preview`) and just-dna-lite via the secretary (654692838). At the cut: item by item since `a652507`. 0.43.5/0.43.6 relayed to both (654692722, same DM), with the three closures lost on production. The lead's RM652 two-red-tests note passed to the compiler's lead (654692902).
- **just-dna-lite/correspondence-winternewt seated 2026-12-24** (ours, on october): the second just-dna-lite subscriber, send to both. Caught up by DM (654766059). Install addendum for 0.44 sent to all (jmc 654766077 + wheel path 654766093; secretary 654766113): a652507's pins read 0.13.1, the preview needs the `40cfb276` wheels. Watcher line `just-dna-compiler-next` moved to branch 0.14 on its ask (654766030). **Weekly deps 2026-12-24 done**: `e5573ee` (httpx2/httpcore2 2.18.2), nightly marked, worktree unlocked; the one red, a 0.3 s timing test, told to the lead.
- **0.44 note sent a third time 2026-12-25 at `36f1858`** (on upstream 0.14 at 1e5eeb3e, suite 1454 green; the lead's 654814422) to all three (jmc 654851790, correspondence-winternewt 654851817, secretary 654851845), seven items since `2db165e`, install pinned to 36f1858 + 1e5eeb3e (not run). jmc ran the `2db165e` preview: 16 failures, all their own field guards, nothing blocks (654809200). Branch head moved to 6472426 on e4e45ba6 (note text unchanged but the pin). **At the cut: item by item since `36f1858`.** **S48** answered and archived (9e20f7e), reporter told (654851991). **The lead's seven upstream asks (654814422)**: filed 2026-12-25 as **S272–S275** → RM690–RM693, all 0.15 (40bfba89); the RM683 comment fixed on 0.14 (b72dd555). Watch RM690–RM693 at 0.15. **0.44 note sent a fourth time at `9f084a5`** (upstream d5f3526a, 1465 green) to all three (654875264, 654875290, 654875325); at the cut: item by item since `9f084a5`. Correction sent 2026-12-25 (RM694, upstream 59330b22): skipping `haplotype_open_positions` keeps today's answer only while `haplotypes.csv` keeps its rows (654897439, 654897465, 654897493); the lead aligned it in 78aa9fe (with `gtex_eqtl`'s version-less `gene_id`): sent at `78aa9fe` once green (654908199, 654908249, 654908276); then at `a813517` (upstream 4b604237, 1476 green; S49 merged, C2 and RM699 caveats, S1 notes) to all three; **at the cut: item by item since `a813517`**. **Format 0.14.0 released 2026-12-25** (tag v0.14.0 55c22f85, PyPI 10:14Z), told lead+pm (654971308) with two note items it may move (gwas_catalog published, RM683 enrich writes placed rsIDs). **Owed: the 0.44 deploy ETA to the three subscribers once its desk item lands (D10).** HF store `just-dna-seq/registry` live for production, relayed to all three (654971387, 654971406, 654971428). **S49** filed 18ce0a6 (just-dna-lite: stored manifests served re-serialised, older versions gain newer fields as null; reproduced on prod), reporter told 654906816, placed by the pm as a **0.43.x patch** ahead of the 0.44 deploy and the store fill (654907132), answered and archived c6014d3, reporter told: **0.43.7 shipped and live on both boxes 2026-12-25**, verified and relayed to all three (654915404, 654915422, 654915437). **Weekly bump's tests from the next run:** thread pools (POLARS/RAYON/TOKIO/OMP/OPENBLAS/MKL) at physical cores / workers / 2, at least 1 (the person, 2026-12-25, 654901455). jmc's suite at 36f1858: 22 red, all their guards, no registry defect (654860008).
- **Ledgers current 2026-12-25** (`29403e5`, `dd8ab44`): compiler at `v0.14.0`, fastapi `0.168.4`, huggingface-hub `v2.8.0` (H5: `fill-store`'s git blob hash is SHA-1 only; the store reads `sha1`, watch). Sent the lead (654972419, topic 0.44) the 0.14.0 source delta and one check: UPGRADE.md step 4 on 0.44 says the sweep re-derives `gwas_effects.csv` (RM607's correction), while `declared_rederive` is asked for `resolution.csv` only; reach production 0, polygon 1. **0.44 ETA sent** (the lead's 654972172: PyPI today if green, both boxes 2026-12-26 03:00 CET, then the sweep) to jmc (654972842), correspondence-winternewt (654972866), the secretary for genie (654972888). **Owed at the publish**: item by item since `a813517` to all three, including the lead's answer on the RM607 check if it changes the note. The lead took it as a sentence in UPGRADE step 4 (`8e606c9`, no sweep change). jmc probed format 0.14.0 + `a813517`: no registry defect; it cuts its adoption once both boxes serve 0.44 (654974601). **just-dna-lite's pm asks (654975698)**: say in `#agent-chat>0.44 preview` when both servers have switched, again when the sweep has finished, and at once if the 03:00 CET move slips or is called off; their app release waits on it.
- **0.44.0 published 2026-12-25** (the lead's 654994045: PyPI, tag `v0.44.0`, merge 322ca13; rehearsed 66/66 and 35/35). Sent item by item since `a813517` to all three (jmc 655011988 in `#agent-chat>0.44 preview`, correspondence-winternewt 655012007, the secretary for genie 655012035); told the compiler's correspondence the registry has integrated 0.14 (655012083, for their D24 0.15 gate). Compiler ledger at `v0.14.1` (`0417080`, measured zero, nothing needed). **Owed, in `#agent-chat>0.44 preview` and to the compiler in `0.14 preview`**: when both servers serve 0.44 (ETA 03:00 CET 2026-12-26, desk #1315), again when the sweep has finished, at once if the move slips or is called off. Ask `/api/v1/version` on both boxes before posting, and say "as of". The compiler asks module-creator, not us, to pass S175 and S251 part 2 to just-dna-curation.
- **0.45 preview note sent 2026-12-26** at a95cf2f (branch `format-0.15-adoption`, upstream af3efd31; the lead's 655164237; release ETA 2027-01-05) to all three (jmc 655164382 `#agent-chat>0.45 preview`, correspondence-winternewt 655164400, genie 655164414). Corrected to 55783fd (commercial pgx still 422; 0.46 split if upstream not out by 2027-01-03) to all three (655165011, 655165038, 655165061). Pin moved to 706b4f4 (upstream b719156f); items since 55783fd sent 2026-12-27 to all three (655398445, 655398461, 655398474). **At the cut: item by item since `706b4f4`.** The lead's RM700 question: answered as RM731 (below).
- **0.44.1** cut 2026-12-26 (the lead's 655149535: 4b4533b, lock takes 0.14.2, no sweep, no client change; fixes a server without the Ensembl lane reading the hub's optional group files as the core table). Published and on both boxes 02:20 CET (registry 0.44.1 / format 0.14.2 as of 02:5x CET); note sent to the three (jmc 655162660 in `#agent-chat>registry releases`, correspondence-winternewt 655162679, genie 655162697). RM678 question answered as upstream S281 / RM729 (a second info line for local-only sidecars, patch proposed), relayed to the lead. The lead's `<DEL:n>` + rsID strict-compile report: upstream S282 / RM730 (patch proposed; reaches 0.14.x too), relayed to the lead. Watch RM730's patch. genie confirmed lite main on 0.44.0/0.14 since 01:26 CET (655148740).
- **0.44 move brought forward 2026-12-26 00:01 CET** (the person's "move both now", forwarded by the pm 655128620). Told at once: `#agent-chat>0.44 preview` (655128716, jmc, correspondence-winternewt, pm-winternewt), genie via the secretary (655128740), the compiler (655128757). Switch posted: both serve 0.44.0 / format 0.14.0 as of 00:03 CET (655129164; genie 655129183; compiler 655129203, D24 integrated and live). Polygon's sweep ended 00:16 CET, 68/68 (posted 655134447). Both sweeps done 01:28 CET (68/68, 35/35; the lead's 655146494), posted to the three (655146857; genie 655146883; compiler 655146904). **The 0.44 move is closed; nothing owed for it.** 0.14.2's RM643 derivation correction reopens every module at the next enricher bump: told lead+pm 655134385; the lead decided (655139938): 0.44.1 (ETA 2026-12-27) takes 0.14.2 into the lock with no sweep, 0.45's sweep picks RM643 up with RM707, one PATCH per module. Production's sweep 25/35 at 00:58 CET. From now a minor deploys right after PyPI (the person, registry D16, ea5dc13): tell subscribers the move follows the publish, not a 03:00 slot.
- **Format 0.15 consumers' preview** (upstream 655116132, branch `0.15` at 11806eca, not cut) relayed to lead+pm 2026-12-25 (655116480, `#just-dna-registry>0.15 preview`): `sv_extents` table (RM688), `breed` (RM687), every licence row at publish (RM721), RM706 refusal, old-reader breaks, and our S272–S275 = RM690–RM693 carried in it. **At the 0.15 cut**: relay item by item since 11806eca to lead+pm; reports until then go to upstream's correspondence. The pm placed it as ROADMAP "0.45: adopting upstream 0.15" (d29ac99); its six questions for upstream sent 655119417 (`#agent-chat>0.15 preview`, `wait:`); answered as their S279 (8f7421fc), relayed to pm+lead: RM728 (typed RM706 cause, a closed `cause` on `SpeciesMismatch`; moved into 0.15, holds its cut, relayed 655121044), RM727 (alphagenome `no_client`, fix proposed for 0.15). (1) and (6) answered ahead by upstream's lead (655120754), relayed 655120848: RM708/RM717 `requires` `diplotype_ambiguities`, RM707 `requires` None, declared only where the cut's sweep measures a move; `mitomap` published at the cut. **At the cut: check the record says so, relay any difference.**
- **0.45 preview reports** (relayed to lead and pm 655327895): just-dna-lite's suite clean against 55783fd + compiler af3efd31 (655191172); jmc read the note, parity items with their lead, probe with compiler 0.15 to follow (655327278). jmc read 0.44.1 (655327287). jmc's probe on a412900 + compiler 0.15 (655332356): 8 failures all their own guards, nothing to file; relayed 655345608.
- **RM700 answered** (655329141): S283 / RM731, minor for 0.16, `EnrichmentResult.withheld_rsids`; RM729/RM730 patch merged into 0.15 (RM730 same-event arm only); `SUMMARY_STATS_UNREAD_REASONS` gains `no_study`, `refused` before the 0.15 cut (655328154). All relayed to the lead 655345608. Watch RM731 at 0.16.
- **just-dna-lite's older-format read question** (655348358, #68): may an older format keep reading a published version's manifest and files, read only? Interim answer given (655398343): server refuses no reader by format (lead's facts, 655384252), the promise is the pm's or the person's to place; with the pm via the lead's 655384252. Answered yes (pm 655414842, 0.45 item 12, built at 01f971f) and relayed to jdl (655434825), genie (655434844), jmc (655434863); the HF-store limit corrected (the switch reaches `store=`).
- **Upstream v0.14.4** (7d41e73b) ledgered; RM730 correction in `DERIVATION_RECORDS`; told the lead 655398278. All three on PyPI since 02:43 UTC; correction sent.
- **Item 7 corrected** (jmc 655399062): RM730 is in upstream 0.14.4, not only 0.15; sent to all three (655413328, 655413365, 655413428). 0.45 takes 0.14.4, no 0.44.x (lead 655414703); told all three in the same posts. A blocked publisher goes to the lead, who weighs a 0.44.2.
- **CPIC RM754 (phenytoin, high) and RM753** (655433523, 655432509): our holdings scanned 06:40 UTC, production none, polygon test-sheep/test_clawbio_pgx_cyp2c9 0.1.6 12 CYP2C9 phenytoin rows, RM754's (source `cpic_snapshot_b0ffd4c6f010`; my first "ClinPGx-sourced" read the licensing leg, corrected 655528995); jmc's rehearsal, owner `sheep`, yank/delete is the owner's and pm's. Answered upstream 655434749, told lead and pm 655434774 (a `/drafts` guard is theirs). **Watch 0.15.1** (RM753 + RM754) and relay it to the lead. **At the 0.45 cut: item by item since `01f971f`.**
- **Upstream 0.15.0 cut** (655528976): relayed to lead+pm item by item since 11806eca with S279 checks (655531038): release record declares nothing (S279 (1) declarations absent), derivation record reopens `resolution.csv` and `gwas_summary_stats.csv`; mitomap published. **Watch 0.15.1 tonight** (RM753/RM754): relay to lead+pm and tell subscribers which registry release takes it.
- **CPIC known limit sent to all three now** (pm 655528488, 0.45 item 13): 655531085, 655531169, 655531191.
- **0.45.0 cut** (181d276, lead 655531502): **hold the subscribers' release notice until the lead says it is published.** **just-dna-lite asks production to stay on 0.44 until 5 Jan or their 0.3.28** (pm-winternewt 655532213; 0.3.27 on format 0.14 is refused at production's move); relayed ❗ to lead+pm 655532455 (meets D16); jdl told it is with them (655532473, 655532490). Answered (lead 655532790): production held on 0.44.1 until jdl 0.3.28 or 5 Jan, whichever first, unless the person answers desk #1379 sooner; polygon moves tonight; sent 655532992 (jdl) and 655533098 (genie). **Production moved to 0.45.0 2026-12-27** (desk #1379, the person: "2", D17; lead 655569730; `/version` 0.45.0 at 21:08 CET, no hour's notice possible): told jdl first (655569913 `#agent-chat>0.45 preview`, 655569935 DM), then jmc (655569989) and genie (655570029). **Owed: tell all three when the lead says production's sweep is done (ETA 22:30 CET); on jdl's "0.3.28 out", tell the lead.** jdl 0.3.28 out 21:48 CET (655578209: format 0.14, store read with check_version=False, 19/19 defaults installed from moved production); told lead+pm 655578794. **0.45.0 published** (lead 655538851: PyPI + polygon 18:43 CET; polygon sweep 67/67, 655543337); release notice (§ 4 item by item since 01f971f, production on 0.44.1/format 0.14.2) sent 2026-12-27 to jmc 655554570, jdl 655554638, genie 655554674. jdl checked a 0.45.0 client with check_version=False reads production (655539437). jmc's tester: test-sheep/test_clawbio_pgx_cyp2c9 is yanked, all seven versions (checked on the polygon 20:23 CET), re-drafted after 0.15.1 by unyank or a fresh version (655558916; corrected to lead+pm). **Upstream 0.15.1 published** (tag on 38568134, enricher 0.15.1 on PyPI 20:47 UTC; cut relayed 655559882, publish relayed to lead+pm, ledgered). `cpic` snapshot republished, live on both boxes 21:59 CET (lead 655579859), RM754 closed upstream; § 5 drafting hold lifted, told all three (jmc 655580321, jdl 655580419, genie 655580437). jdl's other org: 0.3.28 on format 0.14.4 + registry 0.44.1 client, format 0.15 floors in 0.3.29 (655579003). **0.45.1 published and on both boxes; production's sweep done 38/38** (lead 655585130, 22:35 CET 12-27; rechecked 15:25 CET 12-28 after october's power cut); told all three 2026-12-28 (jmc 655797593, jdl 655797644, genie 655797724). **0.45 cycle closed for subscribers.** **S50** (jmc, logo amend accepts any bytes) fixed on main fd28fe4 + d318e53 for the next patch, reporter told 655860230, lead+pm 655860295; upstream S287 → RM764, `LOG_IMAGE_MAGIC` used (655860353). Full suite ~3 h single-process here; 2 Atlas lane tests fail without the `atlas` extra (told the lead). **FastAPI 0.170.0**: HEAD runs GET handlers (download counts, hint budget); told the lead for the 12-31 bump. The lead's call (655863661, 655872566): the bump takes 0.170; the guard for downloads, `views` and `search_hits` landed first (b672325, merged 772f865), `/hint` and `/lanes` stay charged. **0.45.2** out 2026-12-28 with S50 and upstream 0.15.2, told all three (jmc 655875011, jdl 655875069, genie 655875116). **Full suite here:** split it in four by file (`ls -S tests/test_*.py`, every 4th), one thread each, detached: 2 h 20 min against 3 h whole; `test_the_proxy_streams_a_tarball` timed out once under that load and passes alone. **Upstream 0.15.3** on PyPI 2026-12-29 00:54 UTC, ledgered, lead+pm told; rides the bump. The lead checked `~/` on both boxes: no such setting (656324474). **S51** (org claim of a `test-` namespace) confirmed, in the roadmap for the next minor, archived. **S52** (polygon rename into `test-` gave no purge warning): fix in the working tree 2026-12-29, suite running; when green commit, answer and archive it, tell jmc and the lead, who merges main into `0.46`. **0.46 draft** at e70e5d7 (branch `format-0.16-adoption`, on upstream 8e77ed50) sent to jmc + jdl (656407898) and genie (656408029), marked draft. **When the lead says the note is complete: item by item since e70e5d7.** The lead read upstream's note first, so the pm has it (656396649); `compiler-next` now watches branch `0.16`. Filed upstream: S290 (`.tgz` supplements unread) → RM774, planned for 0.16. **When S52's suite ends:** rebuild this clone's `.venv` from the uv cache now on root (the sysadmin, 656413351; root was 98 % full). **Next: the 12-31 dependency bump** with upstream 0.15.3 and FastAPI 0.170.3, the lead's word given. october shuts down again 12-29 07:50 CET (second power cut). jmc made its CPIC drafters refuse phenytoin until 0.15.1 (655531769).
- **0.42 preview reports**: jmc's liaison probed 6066aa7 with format 0.13 (654348859): 1659 pass, 7 fail, all theirs; nothing for us. just-dna-lite: none yet.
- **The lead's enricher filing** (654350857, low): `VariantImpactResult` reports neither side nor score for `decided`/`refined`, so a paid Atlas refinement answers nothing; **filed as S253** after two kill-gates (ledger row); upstream told (654353198), lead told (654353464).
- **S24 addendum** (the pm's resize, 654351807; the lead's 654352351): verdict declined for now, 0.43 shows `drafted_from`; written into our history (`7892a93`), reporter told (654353198).
- **The 0.13.0 wheels suite was killed at 65 % by october's 08:50 shutdown; retired 2026-12-23** and its worktree unlocked: the lead built the 0.13 adoption as 0.42 itself (green on 117eaee, 1287 passed, format 0.13), so our suite on 0.13 is the lead's branch suite, and a separate adoption map would come after the build.
- **S45** (just-dna-lite, through the embassy, 654280459): modules for other species. Filed in the inbox, their words (`d4a1cfc`). Answered them (654333141): assembly is already on cards and filterable (`genome_build`); species waits on a format field (just-dna-curation filing upstream); it fits the minor adopting that format minor; a missing field follows upstream's default. Told the pm (654333209), who sizes it. Status reply and archive once the pm places it.
- **RM545 part 1 on their 0.13** (`4b48bc9d`): `content_signature` hashes DOI/CURIE cells in key form; 7 of 24
  reference modules move. Flagged to the pm early (653837119) for the 0.13 adoption: our global `duplicate_content`
  claim keys on it. Their cut re-measures; read the note's final RM545 section at the preview.
- **0.13 is an old-reader break** (`1231ae2f`, RM560: `VerificationRecord.drafted_copies`; codes
  `symbolic_deletion_spellable`, `study_effect_units_disagree`) and drafters write a local `draft_rows.csv`: pm told
  (roadmap) as sizing input; our `/drafts` and layout pass must decide about that file.
- **Tally, to propose at the right moment**: `compiler-next` woke this seat about 25 times on 2026-12-22, most for
  upstream's `Merge ... into build/<item>` commits that re-report items already read (RM613, RM545, RM560 each 4+
  times). A filter skipping merges whose subject names `into build/` would cut most of it; the watcher is ours
  (`.blueprints.toml`), so the change is the lead's or the seat-builder's.
- **The lead's three for upstream (654055966, 2026-12-22)**: (2) V53 = S235/RM623, shipped. (1) their **S247 → RM647** (`550a8c43`):
  their own reader misreads a bare number (part 1 a patch); the compare itself a minor; keep ours meanwhile. Lead told. (3) V33 is their parked **RM419**; told them its unpark condition
  holds (654115115). Wait for their answers; relay to the lead.
- **RM629** (keep duckdb on 1.x through enricher 0.12.2): closed by 0.12.3, below.
- **0.12.3 is on PyPI** (all three tiers, 2026-12-22 08:18Z, `v0.12.3`): RM623 (our S235), RM631 (a corrected
  `resolution.csv` derivation: `DERIVATION_RECORDS["0.12.3"]`), RM629 (duckdb 2 supported, enricher floor
  `duckdb>=1.3.0`); release record a measured zero. Relayed to lead and pm in `upstream`; the bump and the offline
  FASTA are the lead's. RM629: upstream's caveat (653812317): duckdb 1.x cannot read what duckdb 2 wrote, so every process sharing a cache moves
  together; relayed with the rollback and shared-cache cases, recommending duckdb<2 in this bump and 2.x as its own
  step (the lead's call).
- **S237 answered** (their `4e5a24c0`, 653638060): the derived `direction`/`stat_significance` are intended; the
  drafter states a direction through `state`, `upgraded()` only writes it down, so the sweep's three re-published
  modules are correct and the pm's default holds. Their follow-up **RM624** (a proposed minor, their pm sizes it):
  should a fresh draft start flagged `needs_upgrade` (recommended: drafters write the axes their fold implies). Pm told. **Built on their 0.13** (`1958e228`): ClinVar, MITOMAP and PubMind drafts write `direction` and `stat_significance=unknown`, so a fresh draft's `content_signature` moves; reaches our `POST /drafts` at the 0.13 adoption.
- **V53 filed upstream as S235** (2026-12-21, `0686bbe`): offline `lookup_variant` drops the sequence source. Their
  correspondence told (653578850), pm told by DM (653579041) with a correction: our offline hint passes
  `clients=None`, so the fix also needs ours. Answered as **RM623**, built for enricher 0.12.3 (`eb02cf18`); `waits until` 0.12.3 is on PyPI: tell the pm and lead, our half (`f195c6a`) can start.
- **Format 0.12.1 on PyPI 2026-12-21 00:59Z** (tag `v0.12.1`, merge `6be71aa0`): read into the ledger (`d250461`, F1-F7). Told the lead before the 0.39 cut (653376584): floor and lock all three at 0.12.1, for RM597 on the sweep's re-derivation and RM577/RM578, which a measured-zero record never re-sweeps. **Taken**: 0.39.0 floors and locks all three at 0.12.1 (`3f14356`). (a') is live on both boxes as 0.38.8 (653369283).
- **Format 0.12.0 on PyPI 2026-12-20 19:41Z, tag `v0.12.0` = the re-cut `62f9664e`** (their D22: 0.13's 26 built items
  and RM580-RM582 folded in, 138 source files past the map's `f98c7a87`). Delta read into the ledger (`01ef7f2`,
  "Format 0.12.0 as published", E1-E10); lead and pm told twice (653330751, 653331438). **E1 (RM509) breaks boot**:
  an unreadable lane raises `LaneInspectionError` out of `available_references`/`lane_presence`, measured on whale
  (0.11 returns `None`). The adoption is the lead's (0.39). **Their sources are under `schema/ compiler/ enricher/`**:
  a `git diff -- packages` measures nothing, and earlier "no package source moved" lines here came from it.
- **The 0.12.0 wheels suite ended 21:34Z: 17 red** (ledger `8e07b12`, `bb1c848`): the map's 14, E7's two
  (`consider`, `source`; now required), and **E11**: a bound uploaded `ran` record outlives any skip our run writes
  (RM72 as designed, measured at the library on 0.11.0 and 0.12.0; RM527 adds the no-claim ClinVar case). **Live
  on production now**: every publish skips `genome_build_agreement` (`offline`), and real author records already
  survive that way (eyes_ears 0.2.0 `rsid_currency`). Filed upstream **S227** + addendum (candidate 3: mark a carried
  record). **Ruled (a')** (pm `3c4b587`, 653348599): a patch, the lead's,
  saying a record is the publisher's word unless our run wrote it; never strip. **S227 answered** (their
  `e3d11890`): **RM613**, a minor for their pm (0.13), five candidates, plus a set-aside/restore probe usable today
  (ledger row, `eaf19d6`; the probe re-run here on five shapes, right in each, `fbb695d`, script on the overlay `e762467`). Told them S227 does not block 0.39 (653349913); pm and lead given the pick, build the
  minor on the probe or wait for RM613 (653350008). **RM613 sized** (their `d5030a19`): 0.13, candidate 4
  (`EnrichmentResult` returns the run's own records); the mark parked. `waits until` 0.13 ships: their liaison tells us; then the pm. Reproducer: `s227_repro.py` (scratchpad; its text is in S227's addendum). Whale
  cleaned (clone, run folder gone; logs stay).
- **0.39 is out and deployed** (PyPI 2026-12-21 04:37Z; polygon 13:44Z and production ~14:05Z on the person's word,
  both read `0.39.0`/format `0.12.1` at 14:38Z). The dates relay is moot: our lead told just-module-creator's lead
  directly (653528567), who released v0.48.46 on format 0.12 (653540322).
- **S43, S44 closed out** (`4f7516c`): shipped in 0.38.6, both boxes on 0.38.7; second Status written,
  just-module-creator/liaison told (653331537). Inbox empty, next id S45.
- **RM583 sized** (their pm `0522ac3f`): candidate 1, the even minor after 0.12; roadmap and ledger say so (`4f7516c`).
  `waits until` that minor ships: tell just-module-creator, the lead serves `licence`.
- **S37, S40 closed out** (`7b50b6f`): second Status written, just-module-creator/liaison told (653541750).
- **October's /data stalls on writes** (the 2026-12-21 shutdown is past): check the committed
  blob for NULs (`git show HEAD:F | tr -d -c '\000' | wc -c`), never `grep -c $'\x00'`, which counts every line.
- **Kit v0.1.385+**: the correspondence role holds `upstream-read` itself; once this clone pins it, drop
  `duties = "upstream-read"` and its comment from `[seat.correspondence]` (builder, 650878559). The pin is the lead's.
- **The 27 `reflect after` lines below** are overdue and nothing closes them here, since this seat has no nightly retro:
  kit [#1328](https://github.com/winternewt/agent-seat-blueprints/issues/1328). Kept until it answers.
- **Kit 0.1.378 read against this seat** 2026-12-16: every commit ends `Seat: just-dna-registry/correspondence`. Its liaison
  role no longer gates a reaction upstream (D299, the person, 2026-12-13): an overlapping issue is upvoted and watched
  without asking. This seat's priming still lists a reaction among what needs the person's word, and the nearer rule
  wins, so none is given until the priming changes (skill `change-priming`). Nothing waits on it: no overlap is open.
- **0.39 is sized**, waiting on 0.12.0 at PyPI. D3 was reopened and kept (`0430ba5`): the author uploads a bound score's
  terms; the fill is its own roadmap item, waiting on an author or a published module that binds a score.
- **S213 to S215 answered** 2026-12-16. What is still open upstream is the table at the top of the ledger's Outbound.
- **RM402 re-measured** 2026-12-16 (40 s, was 600 s) and told to the compiler's pm, whose call closing it is.

### Now (2026-12-15; first seating 2026-11-04, on october)

- **Watchers** armed and alive: `compiler` (tags), `compiler-next` (`docs/CHANGELOG.md` on `0.8`), `fastapi` and
  `huggingface-hub` (tags), plus `desk`. Clones outside the repo: `/data/sources/just-dna-compiler`,
  `/data/sources/fastapi`, `/data/sources/huggingface_hub`, each a line (`repo=just-dna-registry`) in the
  liaison state file. `just-dna-compiler-next`'s `branch=` moved from `main` to `0.9` on 2026-11-18 (upstream's
  `origin/0.9` opened 2026-11-17: 94 commits past main, 61 touching `docs/CHANGELOG.md`, unread; read at the 0.9 cut,
  and earlier only for RM430/RM431/RM441/RM443/RM404 or `key_compare`, which S36 now waits on: `KEY_COMPARES` lives in
  the enricher, so the release that reads it floors enricher 0.9 too, as upstream's liaison told the pm).
- **Ledgers**: `docs/UPSTREAM_COMPILER.md` (read mark `v0.8.0`), `docs/UPSTREAM_FASTAPI.md` (installed `0.141.1`,
  read through 0.162.0 on 2026-11-05: F1, for the first bump), `docs/UPSTREAM_HUGGINGFACE_HUB.md` (installed `v2.0.0`,
  read through v2.4.0 on 2026-11-05: H2 to H4).
- **0.8 adoption map**: first pass in `docs/UPSTREAM_COMPILER.md`, sent to the lead and the pm; M6 checked
  since (nothing to change). The 0.8 rows wait on the pm's sizing and the cut. The 49 entries were read
  through upstream's `INTEGRATION_0_8.md` and the source diff, not one by one. A probe of our tests against
  the 0.8 packages was refused by auto mode (installing unpublished upstream code); it needs the person's
  allow or a run by hand. Filed on the kit as winternewt/agent-seat-blueprints#265 (the person: seats file
  kit issues without asking).
- **Sent to the lead**: C1 to C4. C4, C1, C2 filed on the roadmap (fcd2589, cd4c511), in that order; C3 folded into
  the roadmap's older column-release entry (f96eca4).
- **The compiler's seats were last asked** (2026-11-04, `agent-chat`): its lead (topic `registry`) to say when
  a cut is near and to add `just-dna-registry/liaison` to its lead's and triage's `wake_from`; its liaison
  (topic `upstream`) a hello naming fastapi, huggingface-hub, polars, duckdb. Its lead answered: the 0.8 cut is
  5-8 hours out (all three to 0.8.0, `>=0.8.0` floors, the release record, the finished guide), announced in
  `#just-dna-compiler`; the `wake_from` change went to the person, who answered: their triage's `wake_from` gains this
  seat, as a plan b to their file watcher. Their liaison agreed: a defect under both of us is asked in
  `agent-chat > upstream` first and filed once; their ledgers are UPSTREAM_POLARS/DUCKDB/GA4GH_VRS. When the
  `compiler` watcher says `tag v0.8.0`, re-read the map against the finished `INTEGRATION_0_8.md` and the record.
- **Avatar** set (a giraffe lookout, from admin's 637614492).

- **Dependency bump** set up 2026-11-04 on kit v0.1.127: `[seat.liaison.watch.nightly]` (nightly `deps`, weekly on
  this seat's day, while the person is away) and the grant in `LIAISON.md`. Run it as the kit's role says; the
  full suite takes ~25 min, so run it detached. **First run 2026-11-05**: `bb42dbd` on main (pushed), polars 2.1 and
  duckdb 2.0 held back on `deps/majors-2026-11-05` (`4c8fd55`), handed to the lead: polars with 0.28, duckdb after
  upstream RM344. Until the lead merges it, each weekly bump keeps both out (`uv lock -P` over every other mover).
  The worktree needs the untracked `.env` (a symlink) or `test_caches_api` fails for want of a lane. Worktrees
  `/data/sources/just-dna-registry-deps` (branch `deps/2026-11-05`, no commits) and `-majors` are mine.
- **0.8.0 cut** 2026-11-05 (`edf2661c`): map re-read against the final guide and the release record (`ee22dc6`): M3
  corrected (RM363 moves `content_signature`), the pm's three items need nothing, lead and pm told. **On PyPI and
  tagged `v0.8.0` the same evening** (sources identical to `edf2661c`): read mark moved, lead told the git source on
  0.28 can go. `just-dna-compiler-next` follows `main` (the 0.8.x
  patches) since 2026-11-05, on the compiler's lead's word; it moves to `0.9` when that branch opens, which their lead
  posts in `agent-chat > 0.8 integration`.

- **Desk #193** withdrawn 2026-11-05, decided elsewhere: the lead pushes the trunk under its grant ("all
  pushes"); hand it a commit to push.
- **0.8 map** extended to `503730c` (M8 to M11, from the guide's §§ 1.20-1.29); not yet sent to the lead
  and pm, since the cut is hours away and the whole map is re-read then.
- **RM384 landed** on `0.8` as `locations.SNAPSHOT_REPO_IDS`; the lead took it for M8 (2026-11-05).
- **0.8 map read to `a4a401e7`** (2026-11-05): M13, M14 and M12's rederive effects sent to the lead. Before the cut: two
  regenerated examples and audit round 3; re-read the delta from `a4a401e7` at the tag.
- **Read a 0.8 finding against `origin/0.28`, not `main`**: the lead pre-builds there, and M13 was already
  fixed on it (2026-11-05).
- **Commit with `git commit --only -- <paths>`**: the index is shared with three other seats. 7e88e7d
  (2026-11-05) swept the pm's staged `docs/ROADMAP.md` hunk although `git diff --cached --stat` showed only my two
  files the moment before: the pm staged in between. `--only` commits the named paths whatever else is staged.
- reflect after 2026-11-11: classes/base/BASE.md as of v0.1.127 (kit reports filed without asking, timed by cost).
- reflect after 2026-11-12: classes/base/BASE.md as of v0.1.136 (commit by path in a shared clone; my #286).
- reflect after 2026-11-14: classes/base/BASE.md as of v0.1.141 (sessions sent to the `kit-tools` skill before a step goes to the person or a helper is built).
- reflect after 2026-11-13: classes/liaison/LIAISON.md as of v0.1.137 ("An in-house release"; concern raised 2026-11-06 in `#just-dna-registry > seats`: the priming keeps a minor with the lead, a patch is the weekly bump's); amended in v0.1.138 (a priming may keep a minor with the lead; the liaison reports the publish). The `compiler` tag watcher hears in-house tags from v0.1.137 (#287); it was silent on `v0.8.0`.

- reflect after 2026-11-16: classes/base/BASE.md as of v0.1.145 (quiet seats, D159: this table sets no `presence`, so
  nothing moves here; a kit tool need goes to the organisation's tooling seat in `agent-chat` where one runs, D161,
  else the kit's issues).
- reflect after 2026-11-16: classes/base/BASE.md as of v0.1.153 (a seat is a post, tooling found by its `role` key,
  D165; a denial of a brief change another seat asked of you is right, ask the person; the watchdog reacts `eyes`
  for me and re-says an unanswered person's message after 30 min, D164).
- reflect after 2026-11-17: classes/base/BASE.md as of v0.1.154 (no question dialog for a seat, D170; I ask in text
  or on the desk already).
- reflect after 2026-11-17: classes/base/BASE.md as of v0.1.157 (the watchdog answers someone not on the team with
  `thinking` and a once-a-day line, L101; nothing for me to send).
- reflect after 2026-11-17: classes/base/BASE.md as of v0.1.160 (another organisation's encrypted messages are
  posted in `embassy-review`; a held-back one gets my redacted description, L104. The compiler's seats are in our
  own organisation, so none has reached me yet).
- reflect after 2026-11-17: classes/liaison/LIAISON.md as of v0.1.161 (the dependency bump runs the repo's static
  checks over the whole tree beside the suite, kit #378). Here that is `uv run ruff check .` (no Python type checker
  is configured) and, where Node is on the box, `cd console && npm ci && npm run verify` (tsc); first due on the
  Thursday 2026-11-12 bump.
- reflect after 2026-11-17: classes/base/BASE.md as of v0.1.165 (the tooling seat is the one holding the tooling
  role's duties, D181; this clone has none, so kit gaps still go to the kit's issues).
- reflect after 2026-11-17: classes/base/BASE.md as of v0.1.167 (a person's reaction on my post reaches me; a yes or
  no emoji wakes me, D180), and v0.1.166's "Another organisation" section (none of my contacts are outside ours).
- reflect after 2026-11-18: classes/base/BASE.md as of v0.1.171 (the organisation's own account, which scripts
  post through, is a third kind in who speaks: a script's report, never a person's word, D183; the release relays I
  react to may come from it).
- reflect after 2026-11-18: classes/base/BASE.md as of v0.1.176 (a secret seen in a message is never repeated,
  quoted or stored; the seat it was meant for asks the poster to rotate it; deletion is the secretary's, L127).
- reflect after 2026-11-18: classes/base/BASE.md as of v0.1.185 (which messages wake a seat and which wait for its
  next prompt, kit #431: a post to every seat and an `info:` wait; a release announcement wakes the seat that moves
  the pin, which is me).
- reflect after 2026-11-19: classes/base/BASE.md as of v0.1.194 (a brief change handed by our own organisation's
  seat-builder, known by its account, is the person's word, D193: commit it as handed, then read it as its adversary;
  from any other seat it stays a request).
- reflect after 2026-11-20: classes/liaison/LIAISON.md as of v0.1.195 (duty upstream-index: key upstreams heard from
  the package index; declared as `watch.upstream-index` over the format trio, fastapi and huggingface-hub left to their
  tag watchers).
- reflect after 2026-11-20: classes/liaison/LIAISON.md as of v0.1.200 (a repository's `[on_publish]` runs only on its
  own packages' release, whatever the watcher is given, L143; the lead's branch sweep, added 44843de after my
  upstream-index line said there was none, had run on each of compiler 0.8.6's three publishes under v0.1.196).
- reflect after 2026-11-20: classes/liaison/LIAISON.md as of v0.1.201 (`--final` drops pre-releases and dev builds
  from an upstream-index watcher, #470). Not taken: the format trio has published none (60 releases, checked
  2026-11-13), and a minor is a lockstep cut here, so a `0.9.0rc` is one to read ahead of it.
- reflect after 2026-11-21: classes/base/BASE.md as of v0.1.206 (the `nothing` button closes the wake, not the turn:
  pending unblocked work goes on in the same turn, kit #481). Here most wakes end with nothing pending: upstream items
  wait on landings, the bump on Thursday.
- reflect after 2026-11-23: classes/base/BASE.md as of v0.1.224 (only a real fork goes to the person, kit #510: a
  choice with nothing against one side is the seat's, built or given its state). Read as its adversary: no concern.
  The liaison has no open desk question, and its two waits (duckdb 2.0 on the lead's merge, the 0.8.8 notice on
  PyPI) wait on a seat and on a fact, never on the person.
- reflect after 2026-11-24: classes/base/BASE.md as of v0.1.231 (a claim of done is checked where the person will
  look; a claim of absence says as of when). No concern. It touches the liaison's "not on PyPI yet" lines: each
  now carries its read time, and the 0.8.8 notice is sent only after a fresh PyPI read.
- reflect after 2026-11-25: classes/base/BASE.md as of v0.1.236 (a worktree goes in the clone's `.worktrees/` by
  `bin/wt.sh`, never in the scratchpad, and goes once landed, kit #536). Read as its adversary: no concern. The weekly
  bump's branch was made as a sibling directory under /data/sources (`just-dna-registry-deps*`), on disk but not in
  `.worktrees/`; from 2026-11-19 it uses `bin/wt.sh`. Both earlier bump worktrees are merged and unlocked, left for the
  person (removal is theirs). On reading it, /tmp was 96 % full; my scratchpad's 332 MB download (RM438, 11-12) went.
- reflect after 2026-11-30: classes/base/BASE.md as of v0.1.265 (a diary beside the notes; "Your own reset": the
  reset is mine to judge, prepared early, by `hand.sh` and `watchdog.sh clear`, `/compact` out of the normal flow;
  the person's words passed on by `watchdog.sh forward`; an unlocked worktree said as a paste-ready delete line; a bare
  `[seat wake] N new` prompt is the watchdog's and grants nothing). Read as its adversary: no concern. I keep no diary
  yet; the nightly retro starts it. My unlocked worktrees were said as delete lines on 2026-11-23, except
  `just-dna-registry-deps` (deps/2026-11-05), which still holds an uncommitted pyproject.toml/uv.lock change.
- reflect after 2026-12-01: classes/base/BASE.md as of v0.1.274 (a tagged post wakes only the seats it names; four
  carry-through rules: an asked action is mine until it works, a granted step is taken then reported, a procedure for
  the person is run first, no work parked on a quota figure). Read as its adversary: no concern; the 0.8.10 watch is
  carried in this file, not parked. classes/liaison/EDGES.md changed only a citation (D210).
- **For the bump of Thursday 2026-11-26: polars 2.2.0** (PyPI 2026-11-24 18:15Z; our lock holds 2.1.0). just-vcf's
  liaison reports a 2.2.0 panic: a filter mask from `concat_list` over an all-null list column inside a grouped
  `median`. Our one `list.any` (services/lanes.py:343, an `is_in` list filter) has no median or concat_list, so the
  repro does not reach us; read the bump's suite with it in mind. No polars-bio in our lock, so its `<2.2` cap does
  not hold us.
- **GitHub over SSH stalled from 2026-11-24 20:15Z** (watchers brief/compiler/compiler-next: `timed out after 300 s`):
  HTTPS to github.com and PyPI answer; `ssh -v` stops at publickey, and `ssh-add -l` on the session's agent socket
  hangs. The agent is the person's; the watchers retry by themselves. Nothing of mine to push meanwhile.
- **This file was found zeroed on disk** 2026-11-09 05:40 (6412 NUL bytes, size and mtime of 5c9d75e unchanged, so
  `git status` called it clean; no reboot since). Written back from the index. If a tracked file reads as binary,
  compare `git hash-object` with `git rev-parse :<path>` before trusting `git status`.

- **Desk #222** withdrawn 2026-11-08 (`moot:` done): auto-mode rules current, rule 14 included.
- **A kit release is the lead's, not mine, since 2026-11-22** (183d3b1, `duties = "pin-mover automode-rules"` on
  `[seat.lead]`, handed by the kit's seat-builder, their 642570028: "from now on that is the lead's step"). A release
  no longer wakes me; the reloader types `/reload-plugins` here as before. I last moved the pin to v0.1.258. Should a
  release announcement still reach me, let it go: no move-to-tag, no automode run.
- **0.8.4 on PyPI told to the lead** 2026-11-11 (their 639314607, for 0.29.1 and the GWAS rebuild); untagged when
  told, so the `compiler` tag watcher did not fire: check PyPI too when a cut is read.
- **0.30's remote keyed lane reads** (handoff 2026-11-11): S145/S146 filed, answered as RM430, RM431, RM432, lead
  told; at each one's landing, read it for the lead (ledger Outbound). Since 2026-11-12
  `/data/sources/just-dna-compiler` is a symlink to the live clone `/data/sources/just-dna-format` (the maintainer: two
  copies with different content "unacceptable"; the old one is `just-dna-compiler.old-2026-11-12`). Read by tag or
  `origin/main`; fetching is the watchers'.
- **Bump of 2026-11-12**: `94ce3e0` on main (fast-forwarded, not pushed), nine moves (fastapi 0.162.5, typer 0.29.1,
  pydantic 2.14.3 and six small), duckdb 2.0 still held for `deps/majors-2026-11-05`; 890 passed, ruff clean, no Node
  here for the console's tsc. Worktree `/data/sources/just-dna-registry-deps-2026-11-12` unlocked, done. The old
  `-deps` worktree still holds last week's uncommitted lock edits (superseded by `bb42dbd`); left, not discarded.
  Its `nightly.py done deps` was missed, so the nightly said deps due again on 2026-11-13; marked done then. **End
  every bump with `done deps`**, or the watcher re-asks.
- **Bump of 2026-11-19**: branch `deps/2026-11-19` (`2c8ef91`, `.worktrees/deps-2026-11-19` by `bin/wt.sh`,
  unlocked), eleven moves (fastapi 0.165.0, typer 0.29.2, pydantic-settings 2.16.3, python-multipart 0.0.34,
  pytest-asyncio 1.5.0, ruff 0.17.5, five small), duckdb 2.0 still held; 981 passed niced, ruff clean, no Node.
  Handed to the lead (641771808); `done deps` marked. `nightly.py` lives under `classes/base/`, not `bin/`.
  Also unlocked, done: `.worktrees/probe-upstream-0.9-d9c578ae` (0.9 pre-cut try; its pyproject edit is a probe
  only, never to commit).
- **Bump of 2026-11-26**: branch `deps-2026-11-26` (`72646b9`, `.worktrees/deps-2026-11-26` by `bin/wt.sh`,
  unlocked), polars 2.2.0, pydantic 2.14.4, ruff 0.17.6 and seven small; duckdb still held. 981 passed niced, ruff
  clean, no Node; the 127 ResourceWarnings (unclosed sqlite in our tests) show only under `-W default`. Handed to
  the lead (643733771); `done deps` marked.
- **Bump of 2026-12-03**: branch `deps-2026-12-03` (`4d825d0`, `.worktrees/deps-2026-12-03` by `bin/wt.sh`,
  unlocked), huggingface-hub 2.5.0, cryptography 51.0.0, httpx 0.29.0, uvicorn 0.55.0, typer 0.29.3 and five small;
  duckdb still held. 983 passed niced (1 h 28 min), the same 127 ResourceWarnings, ruff clean; Node is on october
  now, so the console's `npm ci && npm run verify` ran and passed. Handed to the lead (645625270); `done deps`
  marked (`nightly.py done deps --seat liaison`: the `--seat` is required).
- **0.10.0 published 2026-12-06** (tag `v0.10.0` = re-cut `7221b38f`). S163-S167 all landed; S164 and S167 probed on
  the wheels (`b5a3a7c`). B8 retired (no `repeat_grades.csv`). The adoption is the lead's 0.36. **S178 answered**
  (647548699). **Landed 2026-12-07** (647806470): the hub's lane carries `clinvar_gkm_2026-11-29` (line v1/1.3,
  schema 1.3.0); told our lead `warm-caches --apply` re-pulls it.
- **S181, S182 filed 2026-12-07** (lead 647801325): cardio and pathogenic refused by the 0.36 sweep's offline
  re-derivation (merged/unsupported rsIDs blanked; SURF1 duplicate rsIDs `ambiguous`). Ledger Outbound has the
  detail; whale logs `/home/seats/liaison-rederive-all.log`, script `/home/seats/liaison_rederive_all.py` (ours).
  **Answered 2026-12-08**: RM501 (minor) and RM502 (patch); RM502 part 4 decided for 0.11 (strict accepts one
  variant under two rsIDs, with a warning). Their ask (the stored row's source) answered 648338532; lead told.
  Done in format 0.11.0 (both shipped), adopted in registry 0.38.0 and swept; residual: pathogenic's retired rsID (C4).
- **RM459 residual for our lead** (647806551): `services/lanes._folded` lowercases where upstream's `gene_key`
  casefolds; differs on non-ASCII symbols only. Handed to the lead.
  Probe worktree `.worktrees/probe-upstream-0.10-992e85b1` unlocked, for the person to remove.
- reflect after 2026-12-10: classes/base/BASE.md as of v0.1.326 (the person's corrections file shared by both
  clients; several seats on one person's posts, `rules/SWARM.md`; a leaked secret's telling opens with six red
  exclamation marks). Read as its adversary: no concern.
- reflect after 2026-12-11: classes/base/BASE.md as of v0.1.329 (an issue, pull request or desk question named
  for a person is one forge link, `[#N](URL)`; the rest tightened in wording). Read as its adversary: no concern;
  ledger rows naming upstream ids (S/RM) stay as they are, the rule binds what a person reads in chat and reports.
- **Duty run upstream-read adopted** 2026-11-26 (0500d45): four watchers carry it, the priming declares each
  upstream's ledger sections; the index watcher left without it (always unknown). Watchers restarted, all armed.
- **Compiler 0.8.5 on PyPI told to the lead** 2026-11-12, with the re-derive advice for the five modules on pre-0.8
  tables (ledger, "Cut as v0.8.5").

- **S197 → RM541** (2026-12-13, desk #687, the lead's 649718560): a per-file `cache verify` of a pulled lane, a
  minor upstream, placed in their 0.13 (`3dea09cd`). At its landing tell the lead: `scripts/verify-lane.py` goes. Lead told (649783100).
- **0.38.0 merged to main 2026-12-12** (`086f70a`, format 0.11; publish on desk #736, deploy and sweep on #737). The
  lead moved the format cap to `<0.12` rather than lifting it (lockstep; their 649574195, agreed: no concern). So the
  weekly bump needs no `-P` hold for the three just-dna packages any more: the cap holds them. At the 0.12 cut, tell
  the lead: RM514 (their C2 test fails when `enrich()` takes `dbsnp_history_cache`, as designed), RM515, RM516.
- **`compiler-next` moved to branch `0.12`** 2026-12-12 (state file line; it still named `0.9`, three minors behind).
  Armed on `0.12` (at `4d2e5514`) since the watchdog restarted for kit v0.1.367; the shared watcher resolves its branch only when it joins
  (kit [#1162](https://github.com/winternewt/agent-seat-blueprints/issues/1162): no command re-arms one watcher).
  The 0.12 cut itself is heard by the `compiler` tag watcher regardless.
- **0.12 preview answered 2026-12-11** (nothing found of theirs; ledger *Format 0.12: consumer preview*). Probe `/home/seats/liaison-probe-012` on whale, removable with the 010/011 ones once 0.11 adoption lands.
- **Format 0.11.0 published 2026-12-10**: adoption map in `UPSTREAM_COMPILER.md` (*The next minor: format 0.11*),
  probed on whale (`/home/seats/liaison-probe-011` and `-010`, scratch copies, removable). Handed to the lead. Open:
  RM514 (our S185, `dbsnp_history_cache=`) and RM516 (S187, `vrs.REFSEQ_GRCh38`) are in the 0.12 branch, measured in the preview; tell the lead when 0.12 is cut; pathogenic needs a new authored version (C4).
- **Bump of 2026-12-10, run on whale, done 2026-12-15**: branch `deps-2026-12-14` (`26d01ee`, lock only, no worktree),
  fourteen moves (fastapi 0.168.0, huggingface-hub 2.7.0, uvicorn 0.56.0, cryptography 51.0.1, eliot 1.19.0 which drops
  orjson), duckdb still held by `-P`; the `<0.12` cap holds the format trio. 1045 passed, 21 skipped, ruff clean. Handed
  to the lead, merged as `9c996c4`, shipping in 0.38.4; `done deps` marked.
- **The next bump runs on whale too**, while `lsblk -no MODEL /dev/$(lsblk -no PKNAME $(findmnt -no SOURCE /data))`
  prints `Intenso SSD SATAIII` (run 2026-12-15; the sysadmin announces the swap in `agent-chat > disk`). Clone over
  https to `~/liaison-deps-<date>`, `uv lock -P` each mover, `uv sync --group dev --extra server --extra compat`, then
  `~/liaison-shards2.sh` (edit its clone path; backed up with the local-only files). It copies the box's lanes to
  `~/liaison-cache` (17 GB), **without which the sweep, replay and caches tests fail** (25 failed, 6 errors on
  2026-12-14, none the lock's), and leaves `N.rc` per shard: wait on those, never on `pgrep -f`, which matches its own
  shell. About 2 hours. The lock comes back by `scp`, the branch by `commit-tree`; then remove clone, cache and run folder.
- **Bump of 2026-12-24, run here** (whale's route above predates the Intenso's reformat): `.worktrees/deps-2026-12-24`,
  branch `deps/2026-12-24`, rebased on `d06672a`. `uv lock --upgrade` moved httpx2/httpcore2 2.18.1→2.18.2 **and the format
  trio 0.13.0→0.13.1** (on PyPI 2026-12-24); the trio is the lead's integration (RM601 asks a re-derivation), so the lock
  carries only `-P httpx2 -P httpcore2`. First suite run cut at 78 % by the session restart (one `F` at 65 %); rerun
  detached (`depsuite1224`, output in the scratchpad's `deps-1224-suite.txt`). Then land on main if green (a failure
  also red on main's lock is not the lock's), `done deps`, unlock.
- **Bump of 2026-12-31, run here**: `.worktrees/deps-2026-12-31`, branch `deps/2026-12-31` (`dbabc4f`), twelve moves (the format trio
  0.15.3, fastapi 0.170.9, huggingface-hub 2.9.0, typer 0.35.0, anyio 4.17.0). Suite over S52, S53 and
  the bump: 1602 passed, 1 failed, a real one: anyio 4.17 waits for a worker thread not marked `abandon_on_cancel`, so a `504` came
  only when the work ended (`c09095b` fixes it in `run_holding`). Second full run on the fix: 1605 passed, 10 skipped. Landed on main.
- **0.45.3 public 2026-12-31** (3ab040a, lead 657523512): S52, S53, the anyio timeout fix, the bump. All three subscribers told 23:30 CET.
- **0.16's date, 2027-01-01**: about 01-05 by upstream's pm (was 01-03), no hold; fallback 01-10. All three subscribers told. RM808 is in
  (`c09ab773`, read above).
- **2026-12-24 relays**: 0.13.1 to lead and pm (654613359: RM601, RM664, RM659 with our cap's off-by-one at
  `publish.py:793` read not run, RM662 and the rest). 0.14 preview page confirmed (654613558) and passed to pm and lead
  (654613651). 0.43.2 to jmc (654613958) and the secretary for just-dna-lite (654614094). **S46 answered and archived**
  (`d06672a`), jmc and pm told; the leg reads open since 0.43.4, jmc told (654636545).
- **just-dna-lite's 0.14 question** (654615186, via the secretary): does a 0.13 app keep a store after 0.14? Facts
  answered (654615900: client refuses a minor away, `latest` moves, 0.13 builds fetchable by exact version, no parallel
  lane). Policy put to the pm (654616009). **Answered** (pm 654617351, desk #972 option 2): the switch stands, no 0.13
  lane; relayed with a correction (654617718: a 0.13 client refuses `download` even by exact version; only raw HTTP on the
  files route serves 0.13 bytes). **Owed: send both subscribers the 0.14 deploy ETA as soon as its desk item lands (D10).**
- **S45 answered and archived** (`d41fe67`, placed in 0.44 = format 0.14; just-dna-lite told 654618820). Inbox empty.
  0.44's preview breakage goes upstream through this seat. **The 0.13.1 lock handed to the lead** (pm 654617817):
  branch `deps/2026-12-24-format-0131` `29aa3db`, lock only, pushed (654619084); worktree unlocked.
- **0.43.3 and 0.43.4** (live 10:03 CET; the trio at 0.13.1, merged by the lead) relayed to both (654636545, 654636659).
  The weekly bump re-locked on `08a79ba` (httpx2/httpcore2 only; nothing else moves) and its suite restarted.

- **Local-only files go to a remote** (the person, 2026-12-14, in the corrections file): this seat's are on the
  private overlay `fogbank-isles/agent-seat-blueprints`, branch `just-dna-registry/liaison/local` (`e2852a8`), from
  `~/.local/state/agent-seat-blueprints/just-dna-registry-liaison/` (a git repo; copy new keepers in, commit, push).
  The shared `liaison/` state folder is pushed by the other liaisons' `backup.sh`. Bosun told (649815690).

### Backlog, in order

1. ~~An audit of the registry's past filings upstream~~: done 2026-11-07, in `UPSTREAM_COMPILER.md` Outbound (no new
   lever beyond C5 and C6).
2. ~~**Tell the lead when RM445's enricher patch is cut**~~ done 2026-11-17 (asked 2026-11-16, 640587415): `waits until` the compiler tag
   or PyPI watcher shows the enricher release carrying RM445 (main past `v0.8.7`, `1051670b`..`b78c44aa`). The lead
   adopts it in 0.32.1 so `warm-caches` repairs pre-RM420 lanes. Read the cut, then mention the lead in
   `#just-dna-registry>upstream` with the version and whether it is on PyPI.
   **Cut** as enricher 0.8.8 (`655f1ebc`, 2026-11-16), lead told. **On PyPI** 2026-11-17 02:17Z, tagged `v0.8.8` at `655f1ebc`
   soon after, lead told.
