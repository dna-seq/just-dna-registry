# Integration ledger

Kept by the pm (`docs/DECISIONS.md` D3). Every item of upstream's integration note for each format minor the registry
adopts is accounted for here: adopted (code and test named), not applicable (why), decided against (where), superseded
(by what), or missing. Beside the notes, four axes of our own: the caching proxy serves every lane and producer
upstream lists, each pass's offline flavour with `warm-caches` provisioning its snapshot, its online flavour through
the proxy, and the enricher's entry points called with every argument we can fill. A format adoption is not done until
its note is accounted for here.

## Read of 2026-12-21: registry 0.39.0 against upstream 0.8 to 0.12, at v0.12.1

Five read-only audits, one per note (read at upstream's v0.12.1; 0.8 to 0.11 from their `docs/history/`), and one on
the four axes, then an independent verifier over every gap they reported: each re-read against the code, with an
anchor search on an item known to be present before any absence was confirmed, and three adopted rows per note
spot-checked (18 of 18 held). Per-item tables: [integration-ledger/](integration-ledger/) (`0_8.md` to `0_12.md`,
`axes.md`), and the verified gap list, [verified.md](integration-ledger/verified.md), which is the one to build from.

| note | items | adopted | not applicable | superseded | decided against | partial | missing |
|---|---|---|---|---|---|---|---|
| 0.8 | 90 | 49 | 29 | 4 | 0 | 6 | 2 |
| 0.9 | 47 | 22 | 13 | 2 | 2 | 6 | 2 |
| 0.10 | 53 | 27 | 12 | 5 | 0 | 4 | 5 |
| 0.11 | 75 | 32 | 20 | 12 | 3 | 7 | 1 |
| 0.12 | 146 | 77 | 47 | 0 | 4 | 16 | 2 |

The gaps, merged across notes and axes (one fix each): **63**, of which **54 confirmed** (4 high, 17 medium, 33 low),
**3 refuted**, **5 unverifiable by reading** (each with what would settle it). Seven confirmed gaps sit on a decision
whose premise has since failed (map rows C7, C8, E9, M10, A8 of `docs/UPSTREAM_COMPILER.md`); they are reopened here.

**High**: V1, an offline `unreachable_rsids` (an unreadable lane) is reported and advised as a live Ensembl outage;
V2, a ClinVar cross-check that asked nothing reads as clean (`clin_sig_comparison` not carried); V3, the CPIC drafter
gets no reference sequence, so its indel and repeat rows are withheld on boxes that hold one (live); V4, an allele
gnomAD answered with an error lands in no list on `/check` (`unanswered` not carried).

**Added after the read**: V55 to V57 and two corrections (V53 has a half of ours; `axes.md` 2d's remote read is
online only), from the lead writing the 0.39 note and from correspondence filing V53 upstream as S235; at the end of
`verified.md`. 57 confirmed.

**What is filed**: the roadmap's *Integration ledger 2026-12-21* items under *Next registry version* (owner lead):
one patch for the patch-sized gaps, one minor for the response fields, the operator checks, and V53 for upstream
through correspondence.

**0.39 under D3**: 0.12's note is accounted for (146 of 146). 0.39 is done once its two missing items (V2, V22) and
its partial ones are built or decided, and `docs/INTEGRATION_0_39.md` (D4, D7) is written.

**0.39 under D3: done** (2026-12-23). A re-check of 0.12's 18 missing and partial rows against `main` (0.42.0) found
all 18 built, as 13 fixes. V2 landed in 0.40.0 and V22 in 0.39.2. `INTEGRATION_0_39.md` meets D7: its client, CLI and
proxy-route rosters equal the code at v0.39.0. Residuals are filed as the roadmap item "0.39's D3 residuals": V43's
header, a test for V17/V23's `unusable_snapshot` branch, V51's test skipping on the release box, and a pointer from
the 0.39 baseline to the later notes.

## Read of 2026-12-23: upstream 0.13, from the preview (d537508f), checked against the cut v0.13.0

The pm's read under D3 and D5, for registry 0.42. It is a read-only audit against `main` and nothing was run:
[`integration-ledger/0_13.md`](integration-ledger/0_13.md). Its 70 items: done 20, missing 18, partial 5, not
applicable 20, upstream's 6, cannot say 1. The missing and partial items come to ten fixes. They are folded into the
0.42 scope as "Corrections from the D3 read" in `docs/ROADMAP.md`. 0.42 is done under D3 once each one is built or
decided.

**0.42 under D3: done** (2026-12-23, v0.42.0, merge 6c8514d). The ten fixes are on `main`. Spot-checked one
anchor each: `drafted_copies` is served (`models/api.py`, `console/src/types.ts`); `/hint/citation` carries `code`;
`draft_rows.csv` is a recognised spec file; `TABLE_KINDS` is public; `repeated_in_batch` and `folded_*` are in the
draft report; `verify_lanes` is used in `services/enrich.py`; `live_asked` is read as a member. Both boxes still
need deploying and sweeping, which is the person's desk item, not D3.


## Our own notes (D4)

**0.43 under D4: done** (2026-12-24, read against `main` at 97c8cd1). 0.43 adopts no upstream minor and moves no call, so it
needed a note only for its two new answer fields; `docs/INTEGRATION_0_43.md` carries both, and each reaches the server
model (`models/api.py`), the console's types and `API-REFERENCE.md`'s 0.43 stamp: `drafted_from` on the module detail
(S24; a store read answers `null`, said in the note) and `closed_because` on `/caches`' live legs (S46 (b)). 0.43.1 and
0.43.2 move no client surface and need none; the request-isolation fault 0.43.1 fixes reaches self-hosted servers, and
correspondence relays the move to them. Per-module featuring (D13, 0.43.3) adds a flag on a field the card already has;
it needs a line in the next note only if the card or `catalog_index` gains a field.

**0.43.3 to 0.43.5: no note owed** (2026-12-24, from the lead's release posts, checked by the pm). Each says `Client
surface:` unchanged. 0.43.3 kept the card's `featured` field and moved what sets it (D13, verified on production at 09:14
CET). 0.43.4 opened the AlphaGenome leg on both boxes (S46 (a)), which is proxy parity under D3: `/caches` reads it
`open: true` and a live interval answered on each (the lead, 10:03 CET), and RM659's inclusive interval changes which
requests a server accepts, not the shape of any answer. 0.43.5 changes sweep behaviour only. The next note is 0.44's (D4).

**0.43.6 to 0.43.8: no note owed** (2026-12-25, from the changelog, checked by the pm). Each says `Client surface:`
unchanged. 0.43.7 (S49) changes what a manifest read returns, not a method: a field a version never had is now absent where
it was `null`, which the changelog states with the reader's remedy (read with defaults, as `ModuleManifest` does), and
correspondence relayed it to the three subscribers with the release. 0.43.6 takes a path out of a warning; 0.43.8 changes a
revert's commits on a HuggingFace store. Production stores on HuggingFace since 2026-12-25 09:50 CET (D9, D14): that changes
where a download redirects, not the API, and was relayed with its store URL (correspondence, 654971387).

**0.44 preview, subscriber reports (D8), as of 2026-12-24 evening.** just-module-creator ran the preview note at `2db165e`
against upstream 0.14 at `21335023`: 1691 passed, 16 failed, every failure one of their own field guards meeting a new
field (`declined`, `spellable_deletions`, `sides`, `replayed`, `gwas_summary_stats`, lane fields); "nothing in the note
blocks us". Triage: **blocks nothing**, their adoption is theirs. Their S48 (a `plan_only` expression derive over the cap
answered `planned`, the refusal only in prose) is built on `0.44` (7b1091a), so it ships with the cut. Their second run,
at `36f1858` against upstream `1e5eeb3e` (their 3932efe4, 2026-12-25): 1704 passed, 22 red, all their own guards on new
fields and the GWAS surface plus one upstream behaviour change (AlphaGenome's Atlas needs a declared use); "no registry
defect found". Triage: **blocks nothing**. just-dna-lite has not reported on this preview yet.

**0.44.0 cut (D3/D4), checked 2026-12-25 18:03 CET.** Published on PyPI, tag `v0.44.0` (merge 322ca13), floored at format 0.14.0 on all three tiers. `docs/INTEGRATION_0_44.md` reads *Complete for the release* with § 3 saying what moved since the preview; the changelog's `Client surface:` line names the moved signatures. The upstream accounting is `docs/integration-ledger/0_14.md`; its post-0.44 residue is roadmap 0.44 item 13. just-dna-lite's preview answer (654975698) reports no defect: it holds its app release for 0.14 and asks for posts at the switch, at the sweep's end and at once on a slip, which correspondence took (64fce04). Triage: **blocks nothing**. Both servers moved at 00:02 CET on 2026-12-26 on the person's word (D15), and the sweeps ended at 01:28 CET: 68 of 68 on the polygon, 35 of 35 on production, none refused (the lead, 655146494). **Deployed check, as of 01:33 CET 2026-12-26**: both `/api/v1/version` read registry 0.44.0, format 0.14.0, compiler 0.14.0. Upstream's v0.14.2 (RM643, a `resolution.csv` derivation correction) goes into 0.44.1's lock with no sweep; 0.45's sweep takes its re-derivation (the lead, 655139938).

**0.44.1 (D3/D4), checked 2026-12-26 20:09 CET.** On PyPI and on both servers since 02:20 CET (the lead, 655157142); both `/api/v1/version` read registry 0.44.1, format 0.14.2, compiler 0.14.2 as of the check. It takes upstream 0.14.2 into the lock with no sweep and builds roadmap 0.44 item 13 but `lookup_eqtl`; no client signature moved, so it owes no integration note (D4). just-module-creator read it at the tag: nothing of theirs moves (655327287). Upstream v0.14.3 (the enricher alone, empty derivation record) waits for the weekly bump, read in `docs/UPSTREAM_COMPILER.md`.

**0.45.0 (D3/D4), checked 2026-12-27 19:52 CET.** On PyPI since 18:43 CET (tag `v0.45.0`), floored at upstream 0.15.0 on all
three tiers (0.15.1 not yet on PyPI at the cut, so 0.45.1 takes it: roadmap 0.45 item 13). `docs/INTEGRATION_0_45.md` reads
*Complete for 0.45.0*; the changelog's `Client surface:` line names the new `hint_eqtl` and `publish_notes` and says every
existing call is unchanged. **The polygon** reads registry 0.45.0, format 0.15.0, compiler 0.15.0 as of the check; its sweep
republished 67 of 67 in 18 minutes, none refused, no closure, signature or variant count moved, slowest module 3.7 minutes, so
RM467 stays closed (the lead, 655543337). **Production** reads registry 0.44.1, format 0.14.2 as of the check, held there on
desk [#1379](https://github.com/fogbank-isles/desk/issues/1379)'s default until just-dna-lite 0.3.28 is out or 2027-01-05,
whichever is first, until the person answered "2" (D17): it moves from about 21:15 CET with its sweep, ETA 22:30 CET; the
rehearsal compiled 38 of 38 (c5fb92e).

**0.45.1 and production's move (D3/D4, D17), checked 2026-12-28 15:25 CET.** Production moved on the person's "2" (D17) and its
sweep ended at 22:35 CET 12-27: 38 of 38 in 79 minutes, none refused, no closure, signature or variant count moved, downloads verified
through the server and from the store alone; slowest `just-dna-seq/pathogenic`, 52.6 minutes, under RM467's hour (the lead,
655585130). 0.45.1 takes enricher 0.15.1 (RM753, RM754; no derivation record, so no sweep) and builds `0_15.md`'s gaps 2 to 9; its
`Client surface:` is unchanged, so it owes no note (D4). The corrected `cpic` lane is live on both boxes since 21:59 CET (the lead,
655579859). Both `/api/v1/version` read registry 0.45.1, format 0.15.0, compiler 0.15.0 as of the check. just-dna-lite 0.3.28 is out
since 21:48 CET 12-27, reading the store across formats (655578209).
just-dna-lite checked that a 0.45.0 / 0.15.0 client with `check_version=False` reads the newest version of all 19 of its default
modules from production on 0.44.1 (655539437), so their 0.3.28 can go out before the move. The upstream accounting,
`docs/integration-ledger/0_15.md`, accounts for the released note (D3): proxy parity unchanged, nine gaps triaged there.

**0.16.0** (cut 2027-01-01 at `701589e0`, not on PyPI when read): `docs/integration-ledger/0_16.md` accounts for the note and both records (D3). Proxy parity
unchanged, no code missing, six document gaps, the lead's, in 0.46 before its deploy. The sweep acts on every module.
