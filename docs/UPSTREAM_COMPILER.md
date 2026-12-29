# Upstream ledger: the compiler's three packages

`just-dna-format`, `just-dna-compiler` and `just-dna-enricher`, released together from
`dna-seq/just-dna-compiler` with tags `vX.Y.Z` (the tag names the cut; each package carries its own version).
Kept by the correspondence seat (`docs/seats/CORRESPONDENCE.md`); another seat that meets a symptom in these packages sends it
there rather than writing here.

Watched on this machine from a clone outside the repository, `/data/sources/just-dna-compiler` (its line in the
liaison state file): `[seat.correspondence.watch.compiler]` says each new tag, `[seat.correspondence.watch.compiler-next]` each
commit to `docs/CHANGELOG.md` on the coming minor's branch (`main` between the 0.8.0 cut and the opening of `0.9`).

## Read mark

**`v0.15.3`** read (2026-12-29: tag `v0.15.3` on `653ed3bb`, no package byte past the cut's merge `4ff43042`; all three packages on PyPI 00:54 UTC. Floors: compiler and enricher `just-dna-format>=0.15.3`, enricher `just-dna-compiler>=0.15.3`; our `~=0.15.0` pins admit it, a lock move of all three together. `RELEASE_RECORDS["0.15.3"]` a measured zero over 28 modules, `DERIVATION_RECORDS["0.15.3"] = ()`: no sweep reason. No closed member, no public name added. What reaches us: RM736 (`KeyCompare.members` returns a `cell_exact` cell as stored, and a GWAS trait cell of several ids matches on `/lanes` again; wire text unchanged), RM740 (`ClientAbsence` refuses an unknown `skip`; `lane_checks.py`'s `no_credential` and `unreachable` pass), RM738 (a resumed cache download restarts without its strong `ETag`), RM739 (a CPIC table added later is refused to a commercial read until classified), RM749 (`~/` in a cache variable or `JUST_DNA_ANSWER_STORE` is the home directory everywhere: the lead checks both boxes). RM733, RM734, RM735, RM737, RM765 touch nothing we call. Probed at `4ff43042`: four affected test files, 122 passed, 2 skipped; the bump's suite is the whole check.) **`v0.15.2`** read (2026-12-28: tag `v0.15.2` on the merge `7aefe84e`, the commit relayed at the cut (655799163); all three packages on PyPI 15:16 UTC. Floors: compiler and enricher `just-dna-format>=0.15.2`, enricher `just-dna-compiler>=0.15.2`; our `~=0.15.0` pins admit it, a lock move of all three together. `RELEASE_RECORDS["0.15.2"]` a measured zero over 28 modules (RM758 reaches no reference module); `DERIVATION_RECORDS["0.15.2"] = ()`: no sweep reason. No closed member, no public name added. RM758: a module read whole whose tables name no variant draws the existing `derived_row_orphan` once per fact table (frequencies, clinical assertions, ClinSig concordance and authority calls, GWAS effects and summary stats, the three Open Targets tables), a warning under strict too, in `manifest.json` only. RM756/RM760: an Atlas key rejected or restricted ends `check_variant_impact` as `skipped: no_credential` naming the reason; a `verification.json` written with a rejected key before 0.15.2 says the check ran and wants a re-run. RM759 (`faf95` description), RM752 part 1 (SV thresholds measured, no verdict moves; duplication overlap 0.6 in 0.16). Gates: 15455 passed at 52acc5e4, one red link fixed in the gates commit.) **`v0.15.1`** read (2026-12-27: tag `v0.15.1` on `38568134`, the cut merged at `e57f6097`, no package byte between them; the enricher alone on PyPI at 20:47 UTC, format and compiler stay 0.15.0. No `RELEASE_RECORDS` entry (the compiler did not move); `DERIVATION_RECORDS["0.15.1"] = ()`, so it gives `registry upgrade` no re-derive reason. RM754: a CPIC recommendation's genes counted from `lookupkey`, so phenytoin's and fosphenytoin's CYP2C9-and-HLA-B advice is no longer drafted as CYP2C9's alone; conflicting cells withheld (`conflicting CPIC advice`, `no matching activity score`), on an old snapshot too; rows already drafted stay (drafting appends). RM753: live CPIC and `cache rebuild --only cpic` work again. The `cpic` snapshot is republished after the publish, one row per `lookupkey` gene; RM754 stays open until then. No old-reader break, no floor moved. One public method added, `recommendation_scope(gene, drug)` on `CpicClient` and `CpicSnapshotClient` (INTEGRATION_0_15 at the tag; the cut's CHANGELOG line said no public name was added, and my 655559882 repeated it); nothing of ours calls it. Published from 38568134 (55ab0075); the `cpic` snapshot `cpic_snapshot_1e49c41a9993` republished the same evening and RM754 closed; our lead found it live on both boxes at 21:59 CET. Gates: full suite 15424 passed at 7d43b584. The patch 0.45.1 takes; relayed to lead and pm.) **`v0.15.0`** read (2026-12-27: tag `v0.15.0` on `6474bf62`, all three packages 0.15.0 on PyPI 16:50 UTC, the minor 0.45 adopts. `RELEASE_RECORDS["0.15.0"]` (previous 0.14.4) is a measured zero, `declared=[]`, 28/28 unmoved: RM688 `sv_extents`, RM687 `breed`, RM716, RM707 reach no reference module, so S279 (1)'s expected RM708/RM717/RM707 declarations are absent. `DERIVATION_RECORDS["0.15.0"]`: `resolution.csv` (RM699, RM700, RM701, RM747) and `gwas_summary_stats.csv` (RM695), so the 0.45 sweep reopens through the enricher record. RM747: a 0.14.4 `resolution.csv` needs one `enrich --rederive` before a strict compile. `mitomap` republished at the cut (commit 4b18c8a, builder 0.15.0). Known issues RM748, RM750, RM753/RM754 (CPIC, 0.15.1 this evening). Item by item in upstream's INTEGRATION_0_15 § 4; relayed to lead and pm 655531038.) **`v0.14.4`** read (2026-12-27: tag `v0.14.4`, merge `7d41e73b`, all three packages at 0.14.4, 43 commits past `v0.14.3`. `RELEASE_RECORDS["0.14.4"]` (previous 0.14.2) is a measured zero, 28/28 reference modules unmoved on every axis: RM729 gives `draft_rows.csv` an info line of its own (our S281, the lead's report), RM732 part 1 changes the `score_references.csv` `ancestry` description only (empty = not stated, never a match). `DERIVATION_RECORDS["0.14.4"] = (_correction("resolution.csv","RM730"),)`: RM730 (our S282) lets a `<DEL:n>` of its table's length at the authored anchor read `same_event`, so a strict compile keeps the rsID; like 0.14.2's RM643 it gives `registry upgrade` a re-derive reason for every module with a non-authored `resolution.csv` row. All three on PyPI at 02:43 UTC (an earlier read of the index JSON said format only: its cache). Told the lead.) **`v0.14.3`** read (2026-12-26: tag `v0.14.3`, merge `d7e6b036`, the enricher alone at 0.14.3, format and compiler stay 0.14.2. `DERIVATION_RECORDS["0.14.3"] = ()`: RM725 widens what `clinpgx check` matches (a single multi-base haploid allele on MT and Y outside the PARs), a verification record only; RM726 fixes the Atlas stub generation in the wheel build (our `atlas` extra); S280 silences a polars warning in the GWAS Catalog builder. Nothing to do; a bump may take it). **`v0.14.2`** read (2026-12-26: tag `v0.14.2`, merge `00ebe0a9`. `RELEASE_RECORDS["0.14.2"]` a measured zero over 28 modules; `DERIVATION_RECORDS["0.14.2"] = (_correction("resolution.csv", "RM643"),)`, so once our enricher reaches 0.14.2 `declared_derivation_reason` (upgrade.py:972) reopens every module with a non-authored `resolution.csv` row: one catalog-wide re-derivation, bounded by convergence. RM643 keys a missing cell as missing and folds chrom aliases and allele case; upstream sizes it low. RM712, RM720 (our drafting's `mitomap miss` wording), RM681, RM644 move nothing of ours. Told the lead and pm, 655134385). **`v0.14.1`** read (2026-12-25: all three at 0.14.1 on PyPI 13:36Z, tag `v0.14.1`, merge `e3c083e9`; a patch, not a gap. `RELEASE_RECORDS["0.14.1"]` is a measured zero on every axis over 26 modules, `DERIVATION_RECORDS["0.14.1"] = ()`. The one change is RM678: `validate` prints and `compile` logs at INFO the spec files it neither reads nor carries, never in `compilation.warnings`. Our `~=0.14.0` pins admit it; the lock stays at 0.14.0 until a bump takes it, and nothing here needs it). **`v0.14.0`** read (2026-12-25: all three at 0.14.0 on PyPI 10:14Z, tag `v0.14.0` at their merge `55c22f85`; the package sources read as a diff from `4b604237`, the upstream commit 0.44 was green on, see *Format 0.14.0 as published* below; the commits between are cut docs and notes). **`v0.13.1`** read (2026-12-24: on PyPI 07:44Z; read item by item into the relay to the lead and pm, 654613359: RM601, RM664, RM659, RM662; taken by registry 0.43.3). **`v0.13.0`** read (2026-12-23: on PyPI 05:56Z, tag at `7c204034`; read at the consumer preview below and relayed, 654202490; taken by registry 0.42.0). **`v0.12.1`** read (2026-12-21: all three at 0.12.1 on PyPI 00:59Z, tag `v0.12.1` at their merge `6be71aa0`, cut `ce6ab1f0`; read through the CHANGELOG's 0.12.1 entries, `RELEASE_RECORDS["0.12.1"]` and `DERIVATION_RECORDS["0.12.1"]`, see *Format 0.12.1* below). **`v0.12.0`** read (2026-12-20: all three at 0.12.0 on PyPI 19:41Z, tag `v0.12.0` at the re-cut `62f9664e`, past the first cut `f98c7a87` the map below was read at; the delta read through `INTEGRATION_0_12.md`'s re-cut sections and the source diff `f98c7a87..v0.12.0`, see *Format 0.12.0 as published: the re-cut* below). **`v0.11.0`** read (2026-12-10: all three at 0.11.0 on PyPI 14:49Z, tag `v0.11.0` at their merge `16c0734f`, cut `65c7dd08`; read through their `docs/INTEGRATION_0_11.md` and the full suite run against it on whale, see *The next minor: format 0.11* below). **`v0.9.0`** read (2026-11-26: all three at 0.9.0, cut `93160691` on their `cut/v0.9.0-2`, tagged `v0.9.0` at that commit; all three on PyPI 2026-11-26 21:11Z; read through their `docs/INTEGRATION_0_9.md` and the full suite run against it, see *The coming minor: format 0.9* below). **`v0.8.10`** read (2026-11-19: all three at 0.8.10, cut `65cfa25b`; all three on PyPI 2026-11-26 11:11Z, tagged `v0.8.10` at that commit shortly after; carries RM453, RM455, RM456). **`v0.8.9`** read (2026-11-18: all three at 0.8.9, cut `13b3be36`; all three on PyPI 2026-11-18 22:45Z, still untagged at 22:54Z; carries RM446-RM449, RM451, RM452). **`v0.8.8`** read (2026-11-16: enricher only, cut `655f1ebc`, untagged and not on PyPI when read; tagged at that commit and on PyPI 2026-11-17 02:17Z; carries RM445 alone; format and compiler stay 0.8.6). **`v0.8.7`** read (2026-11-14: enricher only, cut `3b65ab7a`, untagged and not on PyPI when read; tagged at that commit and on PyPI 2026-11-15 16:01Z; format and compiler stay 0.8.6). **`v0.8.6`** read (2026-11-13: tagged `2f03ab4`, the commit read at the cut, all three on PyPI). **`v0.8.5`** read (2026-11-12: tagged `c036c70`, the commit read at the cut, all three on PyPI). **`v0.8.4`** read (2026-11-11: tagged `36cbc20`, the commit read at the cut, all three on PyPI; installed by
registry 0.29.1). **`v0.8.3`** read (2026-11-10: tagged `725eb2b`, the commit read at the cut on 2026-11-09, all three packages at 0.8.3 on PyPI; RM425 to RM427 are past it). **`v0.8.2`** read (2026-11-08: all three packages at 0.8.2 on PyPI, tag `b98f7e9`, read commit by commit in the
backlog below). **`v0.8.1`** read (2026-11-07: enricher 0.8.1 on PyPI 16:47 UTC, tag `6330f90`, read at its recut below; format and compiler stay 0.8.0). **`v0.8.0`** read (2026-11-05): all three packages at 0.8.0, on PyPI since 19:56 UTC; the tag is `e97339a3` on
`main`, whose package sources are byte-identical to `edf2661c` on `0.8` (only `docs/` differs), so the map below,
read at the cut, is the read of the tag. Installed on `main`: all three at 0.8.0 since registry 0.28.0 (`c5a7840`,
2026-11-06; `>=0.8.0` floors, resolved from PyPI); 0.28.0 to 0.28.2 published (`v0.28.2`, 2026-11-07). Past the tag, `main` holds RM397
(`3f2dac4`, the enricher wheel drops its Atlas `.proto` sources; packaging only, nothing we import) and docs.

## Backlog

- **The 0.7.0 cut, read for levers.** 0.7 was adopted for what broke us (CLAUDE.md records each), not read for
  what it fixed of ours. C1 to C3, C5 and C6 come from the entries answering the registry's own filings; the
  rest gave C7 to C15 (second slice, 2026-11-04); 0.7.1 to 0.7.3 gave C16 to C19 (2026-11-05). Everything up
  to the read mark is read.
- ~~**`main` past `v0.7.3`** and **the `0.8` branch**~~: both reached `v0.8.0` (the main patches were merged into
  the cut; no `v0.7.4` was made). Read through the map below.
- **The next patch on their `main` (0.8.1)** carries RM400, RM401 and RM403 (S132, S133 below). At its tag: check
  each shipped, then tell the lead, who holds four modules for RM400 and re-measures the sweep on RM401. Whether
  the floor must rise to it is read then: four modules are held for RM400, so a floor below it would let them
  be re-derived without the fix.
  **Cut as `v0.8.1`** (`f38d677` on their `main`, 2026-11-07): enricher 0.8.1 only; format and compiler stay 0.8.0
  and carry no release record (nothing to recompile). Not yet on PyPI or tagged. Read from its changelog: RM400
  (live REST drops GRCh38 patch/alt-contig loci; `--rederive` leaves recorded ones out, counted in one warning),
  RM401 (20 rsIDs per POST), RM403 (a WARNING per retry on `just_dna_enricher.net`, and the give-up names attempts and
  seconds), RM397 (packaging). **No public name is added** (`b6ea746`): the batch size (20) and the POST's read
  timeout (120 s) are private constants until 0.9's RM404, so there is nothing for us to pass, and our
  `enrich_http_timeout_seconds` (`services/enrich.py:325`, `EnsemblSettings(timeout=...)`) does not bound a batch
  read in 0.8.x. At the publish: the enricher floor rises to `>=0.8.1`, a hard floor (the four modules held for
  RM400 must not be re-derived below it); format and compiler stay `>=0.8.0`. It ships in registry 0.28.3 (the lead's, held by the person meanwhile).
- **0.8.1 recut** (`6330f90`, 2026-11-07, before any publish): **RM407** (an indel's VRS mint reads one reference
  window per locus, not one read per normalize step: 2,472 reads, ~354 s, in the lead's replay; no id moves) and
  **RM398** (the third placement witness is dbSNP's record from the merge check's `esummary`, no new request; our
  S132's (a)(b)(d)) join it. Read against us: new `resolution.csv` rows name `dbsnp` as `placement_witness` and
  `sources.csv` gains a `dbsnp` resolution row; we carry witness names verbatim (`models/api.py:207`, no copy of the
  vocabulary) and charge `/hint` for a live Ensembl *answer* only (`services/hints.reconcile_ensembl`), so nothing
  here moves. A run with the merge check off counts those indels as not asked. RM406 filed and parked.
- **Their `main` past `v0.8.1`, unreleased** (read 2026-11-07): **RM408** (`7c075b7`) gives the Open Targets lane
  `publish_repo` (`just-dna-seq/opentargets`) and a pull route, a patch with no new public name. Nothing here
  moves in code: `warm-caches` takes the route off the lane, and `drop-caches` asks `--force` only for a lane
  whose route is not `pull` (`services/cache_drop.py:170`), so a pulled Open Targets lane drops without it once
  shipped. At its publish, one sentence goes stale: `services/cache_drop.py:19` ("OpenTargets a long build"); the
  lead's to change with the floor, if the floor moves.
  **RM411** (`01600ee`): `cache rebuild --dry-run` fetches and builds nothing; `rebuild_lane` is split, its behaviour
  unchanged, and we call neither (`prepare_caches` only). **RM413** (`e7befd8`): their cut gate, no lane with a
  repository left unpublished; tests and docs only. Nothing here moves for either. 
  **RM414/RM415** (`89610c3`, module-creator's S136/S137): two repeat-bin warnings reworded; codes, firing and the
  published fragments unchanged, and a compiler patch is no recompile gap here.
  **RM410/RM416** (`21f5976`): the `constraint` lane builds gnomAD 4.1.2 by default and `enrich_gene_metrics` takes
  a row from any snapshot release, so a 4.1 pull here stays good; a `--pin` on a lane whose adapter ignores it is now
  refused. We pass no pin (`warm-caches` goes through `prepare_caches`), and `constraint` is only in
  `METRICS_REFERENCES` (`services/enrich.py:81`). Nothing moves.
  **RM417** (`19b3634`): rows from the live gnomAD constraint API are labelled `gnomad_api_constraint`, no longer
  `gnomad_v2.1.1_constraint`; old rows are not rewritten. Nothing here reads either label.
- **Cut as `v0.8.2`** (`b98f7e9` on their `main`, 2026-11-07; tagged and on PyPI 2026-11-08): all three packages to
  0.8.2, their inter-package floors `>=0.8.2`. Carries RM408, RM410, RM411, RM413-RM417, each read above: no public
  name, field, table, flag or warning code. Release record `0.8.2` (from 0.8.0, 22 reference modules): only
  `compilation.warnings` moved, in 2, **declared as an addition**, so `declared_movement` does not act and no sweep
  follows. **Not a hard floor here**: our floors may stay (`>=0.8.0`, enricher `>=0.8.1`); a lock that takes enricher
  0.8.2 takes format and compiler 0.8.2 with it. It rides the weekly bump once on PyPI (a patch, the liaison's under
  its grant), with the `services/cache_drop.py:19` sentence (RM408) fixed in the same patch.
- **Their `main` past `v0.8.2`, unreleased** (read 2026-11-08): **RM418** (`d28c74b`, RM404's patch half): an
  `EutilsClient` built without a gate takes one process-wide gate per (service, interval), so `check_rsids`' own
  client and the literature pass, or two `enrich()` runs on two threads, pace against one NCBI budget; all new names
  private. Against us: `_UNSHARED_EGRESS` (`services/enrich.py:263`, taken at `:1095` when `enrich_verify_rsids` or
  `enrich_verify_datasets` is on) exists for exactly the first. Once our enricher floor reaches the release carrying
  RM418, the `verify_rsids` half of that condition is upstream's; the `verify_datasets` half stays until **RM419**
  (filed: the same class beyond NCBI, Ensembl REST first) ships. The lock is narrowed when the floor moves, not on a
  release we merely lock to. Check: `uv run python -c "import inspect,just_dna_enricher.net as n; print('_service_gate' in inspect.getsource(n))"`
  (run 2026-11-08 on the installed enricher: `False`; a `True` is a prompt to read `net`, not proof).
  **RM420** (`dd900ff`, unreleased): `prepare_lane` and `cache pull` hand each lane's `ensure` a private
  `_follow_hub`, so a **present** cache pulled from the lane's own repo is re-pulled when the hub publishes another
  `release_label` (gnomAD constraint 4.1 → 4.1.2, STRchive v2.26.0 → v2.28.0); a cache built here is left alone with
  both labels, an unreadable hub serves it as it is, and `enrich`'s own `ensure` still never reads the hub. No
  public name moves; `pulled_from_elsewhere` and `pull_record_repo`, which we call, are unchanged. **Against us
  the fix does not arrive by itself**: `warm-caches` hands `prepare_caches` only the absent lanes plus
  `lanes_to_repull` (`services/enrich.py:574`: a record naming another repo, or none), so a present lane whose record
  names its current repo never reaches the new comparison, the 0.28.1 shape again. Once our enricher floor carries
  RM420, every present pullable lane (selected, or all: the lead's call; the cost is one small hub read per lane)
  goes to `prepare_caches`, and `lanes_to_repull`'s docstring and CLAUDE.md's "a present pulled lane whose record
  names another repo (or none)" move with it. The derived-lane bandaid (`LaneAge`) stays: a built lane is still
  left alone. Check: `uv run python -c "import inspect,just_dna_enricher.download as d; print('_follow_hub' in inspect.signature(d.ensure_constraint_snapshot).parameters)"`
  (run 2026-11-08 on the installed enricher: `False`).
  **RM409** (`e0ceaa2`, unreleased): `net.stream_to_file` takes a private `_stop` event, so Ctrl-C or a first
  failure stops the Open Targets mirror and the AlphaGenome AVI build within a chunk instead of joining every
  in-flight part. We call neither build nor `stream_to_file` (a build would reach us only through `prepare_caches`);
  nothing moves here.
  **RM421** (`83182f8`, unreleased): `stream_to_file`'s timeout defaults to a private 120 s where it was `None` (no
  timeout), so a source that accepts and goes silent fails a build instead of hanging it. Reaches us only through
  `warm-caches` → `prepare_caches` (the CIViC, ClinVar GKM, MANE builds among others): a hang there becomes a lane
  reported failed, which `warm-caches` already prints and counts. No code or doc here moves.
  **RM422** (`61a2056`, unreleased; module-creator's S138): `validate_spec` adds one more `derived_row_orphan` arm, a
  `resolution.csv` row whose `variant_key`/`rsid` no authored locus table names, a warning in both modes, no new code
  or name. Nothing here keys on that code (`sweep_report` types it by its code like any other). Expect it on `/check`
  and in `registry upgrade` sweeps over a stored table that kept rows for variants an author later removed, since the
  enricher merges rather than clobbers; a warning, never a hold. Nothing moves.
  **RM423** (`b74d4f0`, unreleased; module-creator's S139): `merge_records(existing_still_binds=False)` keeps only
  this run's records, so a run over edited authored bytes no longer re-signs an earlier check's record under the new
  `module_hash`; `record_verification` logs each check it drops. Defaults and unchanged bytes behave as before; no
  public name moves. Against us: our publish and `/check` call `enrich()` over the uploaded spec, which writes
  `verification.json` through that path, so from the next patch an upload whose `verification.json` predates an edit
  loses those records on the server (a log warning, no field of ours). **Not repaired**: a document 0.8.2 already
  wrote that way binds to its bytes and is carried on, so published manifests may hold such records; only the author
  can re-run. Upstream calls it a corrected derivation: at the cut, read the release record for a declared
  `correction` and its `requires` before deciding whether `registry upgrade` acts (`declared_movement`). No code here
  moves now.
- **Cut as `v0.8.3`** (`725eb2b` on their `main`, 2026-11-09; read untagged at 07:4x CET, tagged `v0.8.3` at that commit and on PyPI 2026-11-10): all
  three packages to 0.8.3, inter-package floors `>=0.8.3`. Carries RM418, RM420, RM409, RM421, RM422, RM423, each
  read above, plus `7a4ac41` (RM409's stop signals subclass `BaseException`, private) and `4fef32f` (RM421's test
  walk); no public name, field, table, flag or warning code. Release record `0.8.3` (from 0.8.2, 22 reference
  modules): **every axis measured `False`, `declared=[]`**, so RM423's corrected derivation is not a declared
  `correction` and `registry upgrade` acts on nothing. **Not a hard floor**, but two of our items wait on a floor of
  0.8.3, both the lead's: the `verify_rsids` half of `_UNSHARED_EGRESS` (RM418) and `warm-caches` handing present
  pulled lanes upstream (RM420). The weekly bump takes 0.8.3 instead of 0.8.2 once it is on PyPI.
- **Their `main` past the 0.8.3 cut**: **RM425** (`290acb5`, module-creator's S140): `ExpressionEffectRow.effect_size`'s
  field description says it is the single strongest track, not an aggregate; wording only. Nothing here reads that
  model or repeats the sentence. Nothing moves.
  **RM426** (`249c18d`, module-creator's S141): `GeneLocusConflict`'s closing sentence no longer says "a real symbol
  beside an invented rsID"; it names both readings (a made-up rsID, or a real one beside the wrong gene) and the lookup
  that tells them apart. The fact sentence is unchanged byte for byte. **We repeat the retracted guess**: the
  `gene_loci` field description (`models/api.py:1181`, served in the OpenAPI schema) and `docs/CLIENT.md:555` call
  the finding the signature of an invented rsID beside a real symbol; `services/enrich.py:1981` already says which
  half is wrong is unknowable. A wording fix, the lead's (handed 2026-11-09); no floor needed, nothing reads the
  sentence.
  **RM427** (`e7fa81d`, module-creator's S142): the ClinVar clinical-assertion pass's no-snapshot skip, a log
  warning in `assertions.py` and a CLI line, named `clinvar pull`, which no app registers. It now names `cache pull
  --only clinvar` or `clinvar build`. Nothing in this repo names either command or reads the sentence (a grep of
  `src`, `docs`, `console`), and we import no symbol from `assertions`. Nothing moves.
  **RM428** (filed 2026-11-10 from module-creator's S143, sized for 0.8.4, not landed): the GWAS Catalog pass asks
  v2 `/associations` with `size=1000`, which the Catalog answers 400 above 500, and 0.7.3's v1 path now answers 410, so
  `enrich_gwas` returns nothing on every installable release. Only `gwas.py` and the enricher's CLI call it; we import
  neither, and `enrich()` does not reach it. We only read a published `gwas_effects` sidecar (`services/catalog.py:251`).
  Nothing moves here. **Landed** as `f0433de` (2026-11-11): `_PAGE_SIZE` 500, a refused first page asked once more
  with no size, a `size_refusals` count on the pass's own report; nothing we read. Unreleased (0.8.4).
- **Cut as `v0.8.5`** (`c036c70` on their `main`, 2026-11-12; read untagged, tagged `v0.8.5` at that commit and on PyPI the same day): all three to
  0.8.5, floors `>=0.8.5`, the enricher's `tenacity` floor down to `>=9.0.0`. Carries RM432, RM434, RM436 and RM438,
  each read in this file (RM433 is a roadmap note only); no public name, field, table, flag or warning code. Two
  behaviours change for a direct caller: RM432's raises and RM438's withheld rsID; we call neither directly.
  Release record `0.8.5` (from 0.8.4, 22 reference modules): a measured zero on every axis, and it **does not
  measure** RM438's `resolution.csv` correction, so `declared_movement` will not act on it. Measured here: nothing
  published moves (RM438 below). Residuals filed as their RM439 and RM440. **For the lead at PyPI**: a patch (the
  weekly bump's, or the lead's own floor), and the five modules on pre-0.8 tables (`cancer`, `cardio`, `pathogenic`,
  `blood_groups`, `pharmgkb`) are re-derived on it, not before.
- **Their `main` past the 0.8.9 cut**: **RM453** (`0301397e`, merged `19a7cdb0`, 2026-11-18, for 0.8.10, a declared
  corrected derivation): `unplaced` on every spelling of a mirrored ins/del site now keeps both spellings filled (said
  once per rsID under the borrowed `rsid_expanded_to_multiple_loci`), as `undecided` or an empty cell does; a one-sided
  witness still fills only its spelling. This **removes 0.8.9's one new strict refusal**, online and offline alike
  (`unplaced` both ways is a witness that held no counterpart, e.g. ClinVar filing a deletion under a merged rsID). So
  under 0.8.9 our online re-runs can still refuse such a row; 0.8.10 will not.
  **RM455** (`e63a8d8c`, `5799c2c9`, `78b8fb3f`, built `97b1770c`, 2026-11-18, for 0.8.10; synced into 0.9 `4a238152`),
  enricher only, three hardenings: (1) a pull record whose bytes are not UTF-8 reads as *unreadable* in
  `download._pull_record`, `locations.pull_record_repo`/`pulled_from` and `snapshot_record_missing` instead of a
  `UnicodeDecodeError` traceback, which is the path `registry upgrade` and `warm-caches` read through
  `download.pulled_from_elsewhere`; a hardening for us, no code to change; (2) a `batch_size` below 1 is refused on the
  gnomAD, eutils, Europe PMC and PMC-id clients (nothing here sets one: `grep batch_size src/` is empty); (3) a new
  `CacheLane.payload_filename` (strchive, acmg) replaces two `lane.name == "strchive"` checks in their `cache rebuild
  --publish`; nothing here compares a lane by name. No floor reason of its own.
- **Cut as `v0.8.9`** (`13b3be36`, 2026-11-18 05:27, all three packages 0.8.9, floors `>=0.8.9` throughout, no
  third-party floor; on PyPI 2026-11-18 22:45Z, all three; no `v0.8.9` tag at 22:54Z): RM446, RM447, RM448, RM449 (a declared corrected
  derivation), RM451, RM452 (each read below). **Format moves to 0.8.9 for its release record alone** (no vocabulary,
  model or field moves; a 0.8.6 reader reads 0.8.9 output), and that record is what makes RM449 visible to us:
  `declared_movement` reads `release_records` from the *installed format*, so the registry must take all three at
  0.8.9 for `registry upgrade` to act on the correction. The record declares RM449 a correction scoped on
  `compilation.expanded_keys` (measured on their `pathogenic_clinvar`: `expanded_keys` 11 -> 9, two weights rows fewer)
  and RM451 an addition on `parquet_bytes`; `content_signature` moved in 0 of 21. Known issue **RM453** (for 0.8.10): an
  *offline* re-derivation leaves a mirrored site unplaced and strict refuses it; online clears it. **For the lead at
  PyPI**: a patch, floors `>=0.8.9` on all three; then cardio, cancer and pathogenic re-derive online under it, and
  `upgrade` should pick up superhuman@2.4.1 and polygon thrombophilia@2.0.1 by the record.
- **Their `main` past the 0.8.8 cut** (read 2026-11-17; now cut as 0.8.9, above): **RM446** (`6318392d`, enricher only, additive): a run
  reads `retired_mark(client)` before it asks and names a route retired only for a 410 met after that mark, so a reused
  client's earlier 410 stops telling a later run's plain outage to upgrade (RM361's sticky message itself unchanged).
  **For us a patch worth taking**: we are exactly that host, one shared `LookupClients` for the process's life, so on a
  long-running server one Ensembl or Crossref 410 would label every later outage on `/check`, the hint routes and
  publish enrichment as a retirement. It reaches us inside `enrich()` and the literature pass with no code of ours
  moving (our bundle is upstream's, so it has the counter). **RM447** (`86de38e9`, `1bbcd65f`, compiler only): a
  resolved-allele refusal on a row Ensembl REST answered now says REST serves an older dbSNP build (156 at release 116,
  the snapshot's dump 157) and qualifies `--rederive` to a host with the snapshot; pinned phrases stay, no column, code
  or vocabulary moves. Nothing here reads that sentence, so not load-bearing for us. Both sized as patches on their
  `main`; take at the cut. **Then, for the 0.8.9 cut** (their `a5289b86`, 2026-11-18 04:35, pushed, uncut):
  **RM448** (`55ccb701`, enricher): a witness holding one ALT of a multi-allelic indel site no longer withholds the
  site (S158's missing rows). **RM449** (`91eefe36`, `84a256ef`, `12b1bb00`, `43914f21`; a **declared corrected
  derivation**): at a site where an insertion and a deletion share allele strings, an rsID row's genotype fills only
  the spelling a witness placed; witnessed both ways or never asked, both stay and a warning says so
  once per rsID (named `rsid_genotype_reads_as_two_events` on their main, then **borrowed codes for 0.8.9**, below); witnessed neither, neither fills; an authored coordinate
  row wins over an expansion onto its exact key at a mirrored site (a paralog collision still refuses). The ClinVar
  drafter now writes indels by coordinate. **RM451** (`dae4e0c8`): `reverse` stops inventing a `resolution.csv` row
  for a coordinate row the table never filed (`resolution_loci` is `[]` there, not null); one upstream example digest
  moves. **For us**: RM448 + RM449 are what production's cardio, cancer and pathogenic wait on (a re-derive under
  0.8.9, since RM448 is in what the enricher writes); RM449's release record should make `registry upgrade` act on
  superhuman@2.4.1 and polygon thrombophilia@2.0.1 by itself. The new warning code needs nothing here: the sweep reads
  codes through `CARRIED_WARNING_CODES` and shows an unnamed one as `other`. `services/claims.py` reads
  `resolution_loci or []`, so `[]` vs null is the same to it; the prebuilt import's `reverse_module` gets RM451's fix.
  **RM452** (`9a8c7c89`, enricher): a NULL `start` in the Ensembl snapshot places nothing (one warning names the rsID)
  instead of raising `TypeError`; no published snapshot carries one (0 rows), so nothing for us now.
  **RM449's last shape for 0.8.9** (`e1714779`, `90e27c40`, `b9b4f8c7`, 2026-11-18): a recorded `undecided` on both
  spellings now reads as no verdict, so the expansion stays; `unplaced` on both (a witness's answer, online or offline)
  still fills neither, and **strict then refuses that row as unresolved** where 0.8.8 compiled it (measured upstream on
  `rs80356821` in their `pathogenic_clinvar`). The new code does **not** ship in 0.8.9: a format 0.8.6 reader refuses an
  unknown `warnings_summary` key, so the sentences borrow `rsid_no_hosting_locus` (no position written) and
  `rsid_expanded_to_multiple_loci` (one or more filled); format stays 0.8.6, the code arrives in 0.9. **For us**: an
  upgrade sweep under 0.8.9 can count more `rsid_expanded_to_multiple_loci` (a narrowed site counts as an expansion,
  the filled arms sit in `compilation.carried`) and can newly refuse an rsID-only indel row no witness placed either way.
- **Cut as `v0.8.8`** (`655f1ebc`, 2026-11-16, enricher only; tagged at that commit and on PyPI 2026-11-17 02:17Z): RM445 alone (read
  below); enricher floors stay `>=0.8.6`, no third-party floor; no release record. Upstream's INTEGRATION_0_8 now floors
  the enricher at `>=0.8.8`. For us a floor worth taking (the lead adopts it in 0.32.1): it is what makes `warm-caches`
  repair a pre-RM420 lane, a silent wrong answer under a current label.
- **Their `main` past the 0.8.7 cut** (now cut as 0.8.8, above): **RM445** (`1051670b`..`b78c44aa`, 2026-11-16, enricher only, a patch, uncut): a
  pull no longer places the hub's `release.json` over kept files nothing attests (a pre-RM420 pull did, so old bytes
  stated the new release); `cache pull`/`cache prepare` re-pull a pre-RM420 record (no `release_sha256`) even at an
  equal label and compare kept files with the listing (size, LFS sha256 up to 256 MiB), outcome `refreshed`; a pull
  never fetches beside a local build. New refusal: `ensure_*_snapshot` raises when `release.json` cannot be fetched
  and the cache is absent or unfinished (Ensembl now asks for one on every pull). Reaches us through `warm-caches` →
  `prepare_caches` (we read outcomes back, never the route), so it repairs our stale lanes on its own once installed.
  **Operator step before any `warm-caches`/`drop-caches` on either box**: read each pulled lane's `pull-record.json`;
  no `release_sha256` key means modules enriched against that lane since its date may carry old answers under the new
  label (upstream cannot say which). Lead told.
- **Cut as `v0.8.7`** (`3b65ab7a`, 2026-11-14, enricher only; untagged and not on PyPI when read): carries RM442 and
  RM444 (both read below), text only; no public name, field, warning code, outcome or raise moves; enricher floors stay
  `>=0.8.6`, no third-party floor. Nothing for us to change: it is an optional float, taken by the next weekly bump
  (2026-11-19) or the next lock, no floor raise needed (no behaviour we rely on moves). RM443 (S154) is parked for 0.9.
- **Their `main` past the 0.8.6 cut** (now cut as 0.8.7, above): **RM442** (`fd9763e`, enricher only): the AlphaGenome Atlas and AVI rows'
  `license` and `notice` strings corrected to the terms they quote (the Output Terms' own dates, 2025-06-25 and
  2026-10-09; the AVI training bar cited from Output Terms restriction 2, not the Additional Terms' prohibition 4). No
  licence axis moves and no gate reads `notice`. Reaches us as text only: 0.32's lane `terms` (5e55a19) passes the
  registry's fields through, so `/lanes/alphagenome_*` serve the new sentences once an enricher carrying it is
  installed; a module re-enriched after it gets the new `licensing.csv` text, so its `artifact.digest` moves and its
  `content_signature` does not (the sidecar is outside `SIGNATURE_INPUTS`). Nothing here restates either string.
  **RM444** (`35cfabad`, enricher only, from just-module-creator's S155): `grch37.recover_rsid`'s result *text* stops
  over-claiming (a `none` beside overlapping records no longer says dbSNP records nothing; a position-only `recovered`
  says so). No outcome or field changes. Nothing for us: `src/` calls `recover_rsid` nowhere (grep, 2026-11-14).
- **Cut as `v0.8.6`** (`2f03ab4` on their `main`, 2026-11-13; untagged and not on PyPI when read, tagged and on PyPI later that day): all three to
  0.8.6, floors `>=0.8.6`, no third-party floor. Carries RM439 and RM440 (read below) and RM437's doc half; no
  public name, field, table, flag or warning code, no behaviour change for a direct caller. Release record `0.8.6`:
  a measured zero. **Not a hard floor here**; worth taking before the lead's re-derive of the five pre-0.8 modules,
  since RM440's log line says which back-filled rsIDs that re-derive drops. Heard on PyPI by `watch.upstream-index`.
- **Their `main` past the 0.8.5 cut**: **RM439** (`2fe759a`): a variant row's `stat_significance` description says it
  is the module author's verdict across the evidence; a description only, as RM434. **RM440** (`5da19a3`): a
  re-derivation that drops a back-filled rsID on RM438's no-host arm now logs one warning (the count and the first
  five keys); no warning code, table unchanged. Reaches us in `registry upgrade`'s re-derive of the five pre-0.8
  modules: the line lands in the run's log and the sweep counts it under its logger's package, never by its
  sentence. Nothing moves.
- **Their `main` past the 0.8.4 cut**: **RM434** (`5e124df`, from longevity-loci's S147, for 0.8.5): `StudyRow.stat_significance`'s
  description says the level is the authors' verdict at their own test's threshold, and `p_value_num` is the column
  to threshold on a common scale. A description only, no digest moves. We name the column only as one of the 0.3
  columns `upgrade` back-populates and never restate its meaning. Nothing moves.
- **RM436** (`0ccd50f`, 2026-11-12, for 0.8.5, from just-dna-lite's S149): the enricher's `tenacity` floor drops
  from `>=9.2.1` to `>=9.0.0`, so it resolves beside `google-genai` (which caps `<9.2.0`); a private shim picks the
  backoff keyword by the installed constructor. We have no `google-genai` and lock tenacity 9.2.1, which still
  satisfies it. Nothing moves.
- **RM438** (open, a patch, for 0.8.5 if it lands first; from just-dna-lite's S151, S152 folded in): one hosting rule
  for both rsID back-fill paths. `enrich` keeps pick-and-flag but narrows candidates by the row's `alts`, else its
  genotype, so a row moves `ambiguous` → `resolved` only where one rsID hosts it; declared a **corrected
  derivation**. Their triage asked us to size the exposure. **Measured 2026-11-12 on production** (latest version of
  all 24 modules, downloaded read-only): 439,752 `resolution.csv` rows, **0 `ambiguous`**, 0 with
  `rsid_alternates`, so nothing published changes. But only 1,632 rows name a `source_release`: the three ClinVar
  panels `just-dna-seq/cancer` 2.0.0, `cardio` 2.0.0 and `pathogenic` 2.0.0 (141,331 coordinate-keyed rows between
  them) plus `blood_groups` and `pharmgkb` still carry pre-0.8 tables, never re-derived. **Their re-derivation
  is where RM438 bites**, so it is best run with RM438 installed. Polygon not measured (rehearsal data).
  **Landed** as `d71a850` and `9d08278` (2026-11-12, unreleased): `resolver._hosting_rsids`, private; their
  declaration names our 0 and an unmeasured resolved arm (a single back-filled rsID the genotype refutes now gets
  none). **That arm measured the same day**: 7 coordinate-keyed rows carry a snapshot (`cache`) back-filled rsID,
  all in `antonkulaga/smell` 0.1.1, each one's authored genotypes within the row's own ref/alts, so none is refuted.
  51,249 more carry a ClinVar back-fill, all in the three un-re-derived panels; ClinVar is RM438's fall-through,
  not narrowed by it.
- **Cut as `v0.8.4`** (`36cbc20` on their `main`, 2026-11-11 01:15 CET; read untagged; **on PyPI** when checked 2026-11-11, tagged `v0.8.4` at that commit later the same day): all three
  to 0.8.4, inter-package floors `>=0.8.4` (the compiler's source is unchanged; it moves only for the floor). Carries
  RM425 to RM428, each read above, their fence-test fix and their own lock bump; no published requirement moved, no
  field, table, flag or warning code. One public name after all (their CHANGELOG, corrected in `aec2b74`):
  `GwasCatalogClient.size_refusals`, which nothing here reads (we never build that client). Release record `0.8.4` (from 0.8.3, 22 reference modules): a
  measured zero on every axis, so `registry upgrade` acts on nothing. RM428's 0.7.4 was declined (their desk #252).
  **The lead waits on it**: the person's "rebuild once gwas fix drops in" (2026-11-11), floored as registry 0.29.1;
  told in `#just-dna-registry > upstream` 2026-11-11, once on PyPI. RM426's wording fix (`models/api.py:1181`,
  `docs/CLIENT.md:555`) can ride the same patch.
- **RM404** (`enrich()` takes the eutils client, from S133): the lead asked their triage (2026-11-07) for it in a
  0.8.x patch; their pm keeps it in 0.9, since no new public parameter lands on their `main`, even an additive one.
  `_UNSHARED_EGRESS` stays the answer until 0.9.

## What the registry uses

From the module-level and lazy imports under `src/` (an AST walk, 2026-11-04). A release is read against this
list; a symbol that moves here is a change to read whole.

### just-dna-format

- `manifest`: `ModuleManifest`, `Contribution`, `FileEntry`, `GenePanelSpec`, `LOGO_EXTENSIONS`,
  `MARKETPLACE_COMPILED_BY`, `read_manifest`, `write_manifest`. Fifteen files: the catalog, publish, ingest,
  rebuild, revalidate, upgrade, facets, the client.
- `identity`: `canonical_id`, `is_valid_namespace`, `is_valid_version`, `latest`, `parse_version`.
- `integrity`: `sha256_bytes`, `verify_manifest` (client, publish).
- `signing`: `sign_digest`, `public_key_b64_from_pem`.
- `layout`: `DERIVED_SUBDIR`, `LICENSING_CSV`, `SOURCES_CSV`, `VERIFICATION_JSON`, `SIDECAR_SPELLINGS`,
  `is_deprecated_spelling`, `preferred_spelling`, `sidecar_spellings` (`specfiles.py`, `services/upgrade.py`).
- `normalize`: `IDENTITY_AUTHORITY_KEYS`, `PRESENTATION_AUTHORITY_KEYS`.
- `release_records`: `DeclaredChange`, `RECOMPILE_DRIVING_AXES`, `needs_recompile`, `parse_version`
  (`services/rebuild.py`, `services/enrich.py`).
- `vocab`: `TEMPLATE_PLACEHOLDER`, `VALID_DECLARED_USE`.
- `spec`: `Defaults`, `ModuleInfo`, `ModuleSpecConfig`, `StudyRow`, `VariantRow`, `extract_pmids`.
- Row models, all in `services/upgrade.py`: `assertions.ClinicalAssertionRow`, `binning.{ActivityPhenotypeRow,
  CopyNumberRow, HeteroplasmyRow, RepeatAlleleRow}`, `frequency.FrequencyRow`, `gene_metrics.GeneMetricsRow`,
  `gene_validity.GeneValidityRow`, `gwas.GwasEffectRow`, `literature.LiteratureRow`, `pgs.PgsRow`,
  `pgx.{AlleleFunctionRow, DiplotypeRow, HaplotypeRow, PharmVariantRow}`, `sources.SourceRow`.

### just-dna-compiler

- `compiler`: `compile_module`, `validate_spec`, `content_signature`, `module_stats`, `spec_tables`,
  `reverse_module`, `UNJOINABLE_PHRASE` (publish, revalidate, rebuild, signatures, facets, enrich, the client).

### just-dna-enricher

Imported lazily inside functions (CONSTITUTION Principle 2; a test holds the boundary).

- `enrich`: `enrich`, `EnrichmentError`; `ensembl.EnsemblResolver`, `grch37.Grch37Client`.
- The check passes and their errors, each caught subclass-first (CLAUDE.md, "Catch the unavailability subclass
  above its parent"): `acmg.{verify_acmg_sf, AcmgReport, AcmgSfError, AcmgListUnavailable}`,
  `clingen.{enrich_dosage_sensitivity, ClinGenError, ClinGenUnavailable}`, `clinpgx.{enrich_clinpgx,
  ClinPgxEnrichmentError}`, `cpic.CpicError`, `frequencies.{enrich_frequencies, FrequencyEnrichmentError,
  FrequencyUnavailable}`, `identifiers.{check_identifiers, IdentifierCheckError, IdentifierUnavailable,
  OntologyClient}`, `literature.{enrich_literature, LiteratureEnrichmentError, LiteratureUnavailable,
  CrossrefClient, EuropePmcClient, PmcIdConverterClient}`, `pgx.{enrich_pgx, PgxEnrichmentError}`,
  `pharmvar.PharmVarError`, `licensing.{check_declared_use, LicenseRefusal}`.
- Clients: `gnomad.GnomadClient`, `eutils.EutilsClient`; `lookup.{LookupClients, lookup_variant, lookup_gene,
  lookup_trait, lookup_citation, lookup_old_assembly}` (`services/enrich.py`, `services/hints.py`).
- Drafters (`services/drafting.py`): `clinvar_draft.{draft_gene_panel, DEFAULT_CLIN_SIG}`,
  `civic_draft.draft_panel_from_civic`, `clinpgx_draft.draft_pharm_variants`, `mitomap_draft.
  draft_panel_from_mitomap_miss`, `pgx_draft.draft_gene`, `pubmind_draft.draft_gene_panel_from_pubmind`,
  `strchive_draft.draft_repeat_loci`.
- Caches: `caches.{CACHE_LANES, prepare_caches, rebuild_lane, RebuildRequest}`, `locations.{read_release,
  RELEASE_FILENAME}`; `transaction.STAGING_SUFFIX` (publish).

## Verdicts

Each open item is the lead's to build; its state is said beside it.

- **C1 — S90 / RM201 shipped in 0.7.0 and we do not read it. *Fixed what we worked around.*** `DeclaredChange`
  gained `requires` (the manifest paths a module must carry for a change to reach it; `()` every module, `None`
  unknown). `services/rebuild.py:224,322` read `target`, `item` and `axis` and never `requires`, so a declared
  correction still reaches every module and a sweep over-reaches, bounded at one PATCH per module (CLAUDE.md,
  "a declared change says what a release did, never which artifacts"). That paragraph and CLAUDE.md:132 still
  say "filed upstream as S90", which upstream answered on 2026-09-11. Fix: filter `declared_movement` by
  `requires` against the manifest, `None` keeping today's behaviour; correct both texts. About an hour with
  tests. Sent to the lead 2026-11-04.
- **C2 — S92 / RM206 shipped in 0.7.0. *A piece of ours the upstream now does.*** `LookupClients.ensure(name,
  factory)` makes every leg's lazy build one path under a lock; `close()` walks `CLIENT_FIELDS`.
  `services/enrich.py:226` `shared_lookup_clients()` still constructs all eight eagerly, and CLAUDE.md
  ("It said 'six' until 0.25 ... Filed upstream as the real fix") describes an upstream that no longer exists.
  Ours is not wrong, only redundant: eager costs eight connections on the first online run. ~~Fix: hand over an
  empty shared bundle and let `ensure` fill it~~ **Wrong, corrected by the lead (2026-11-05):** `services/enrich.py`
  hands the passes single clients (`resolver=clients.ensembl`, `client=clients.ontology`), not the bundle, so an
  empty bundle passes `None` and each pass builds its own unpaced client; only the `/hint` routes pass the bundle
  whole, where `ensure` fills it. So the bundle stays filled. **Done, narrowed** (e64801f, registry 0.27.1): the
  docs and a test over `CLIENT_FIELDS`. The lesson for this seat: a fit that removes a piece of ours is read
  against every call site first, not against the call site the upstream entry describes.
- **C3 — S81 / RM146 shipped in 0.7.0. *A lever to weigh.*** Every authored field carries `since(...)`, read back
  by `base.field_first_seen(model)`. `version.schema_gap_advisory` (`version.py:121`) still cannot say which
  release introduced a refused column, and CLAUDE.md says that "needs an input-side roster from upstream (S81)".
  The catch: the server runs the *older* format, so it cannot look up a column it does not know; only the newer
  side can. The lever is in `registry-client` (it holds the newer models) or in the advice text. Weigh before
  building; no estimate yet. Sent to the lead 2026-11-04 as a question, not a task.
- **C4 — `services/upgrade.py:188` `_ROW_MODELS` is already stale on 0.7. *Breaks us, quietly.*** It lists
  the table kinds and six fact sidecars, and lacks four tables 0.7.3 reads with `extra="forbid"` models:
  `overrides.csv` (in `_INPUT_FILES`), `expression_effects.csv`, `clin_sig_concordance.csv` and
  `clin_sig_authority_calls.csv` (in `_FACT_TABLES`). An unknown column in one of them is neither trimmed nor
  reported blocked by `registry upgrade`, and fails the recompile instead, which is the 0.10 failure the
  roster's own comment describes. 0.8 adds six more (M2 below). Fix: derive the roster from upstream's
  (`_TABLE_KINDS` and `_FACT_TABLES` carry the model beside each CSV; 0.8 adds the public
  `AUTHORED_NON_KIND_TABLES`) with a denominator floor, as `tests/test_specfiles.py` already ties back the
  file lists. About an hour. Sent to the lead 2026-11-04.

- **C5 — S91 / RM204 shipped in 0.7.0. *A piece of ours the upstream now does.*** `caches.lane_status(lanes)`
  returns one `LaneStatus` per lane (`state`, `looked_in`, `path`, `release`, `release_unreadable`,
  `size_bytes`), with `occupied` for what we call `partial`. `services/enrich.py` `lane_status(settings)` (read by
  `api/routers/caches.py:65`) still runs its own loop over `lane_presence`. Ours adds what upstream's cannot: the
  `declared_use` licence skip and no path in the response. Fix: compose upstream's and keep those two; one
  vocabulary for the third state. About two hours. Low priority. Sent to the lead 2026-11-04.
- **C6 — S95 / RM203 shipped in 0.7.0. *Fixed what we worked around, partly.*** `PacingGate.spent` counts the
  upstream attempts a gate admitted. `pacing.py:291-296` still says "nothing downstream reports what it actually
  spent (filed upstream as S92)", which is no longer true and names the wrong filing (S95). The design under it,
  charging before the call so the meter can refuse, stands on its own reasons. Fix: correct the docstring; whether
  to reconcile the meter from `spent` is the lead's call. Minutes for the text. Sent to the lead 2026-11-04.

The second slice (2026-11-04): the 57 entries of 0.7.0 read by a helper against the use list; each item below
re-checked against the code and the installed packages before it was written.

- **C7 — RM134 §B, RM170: `enrich()` takes `pubmind_cache=` and `civic_cache=`, and we pass neither. *Breaks
  us.*** Both `enrich()` calls (`services/enrich.py:893`, `:1334`) pass `ensembl_cache` and `clinvar_cache` only,
  though `configured_caches` holds both lanes (`:350`, `:354`). The server never runs `export_lane_locations`
  (only `cli.py:1128`, inside `warm-caches`), so `None` licenses ambient discovery, which CLAUDE.md's "always pass
  the configured cache path" forbids, and what it finds feeds `published_refutation` and the
  `evidence_status_currency` check into `verification.json`. Fix: pass both, one test. Half an hour.
- **C8 — RM155, RM156, RM163: `check_identifiers` reads every table that carries the columns, and checks PGS
  accessions. *Breaks us.*** `services/enrich.py:1627` returns "no variants.csv … nothing to check" before
  calling it, so a PGx-only module gets that answer from `/check`. `IdentifierReport` gained
  `trait_tables_not_read`, `gene_tables_not_read`, `pgs`, `pgs_not_checked` (and their `*_read` siblings), which
  the adapter does not carry ("a pass that could not run reports why"). The PGS leg (`check_pgs=True` by default)
  builds its own `PgsCatalogClient`, outside the shared bundle and `pacing.UPSTREAMS`; and `write=True` by
  default merges licence rows into the scratch spec. Fix: drop the early return, carry the fields, decide
  `check_pgs` (off, or a paced client) and `write=False`. Two to three hours with the models and renderers.
  *2026-11-05, no filing:* the lead asked whether `LookupClients` should gain a PGS field. Not needed:
  `PgsCatalogClient(gate=...)` takes a `PacingGate` and calls its gate and cache per-run state, so one gate per
  process and a fresh client per check shares the pace without sharing a cache. On 0.28 the leg is off,
  reported by `pgs_not_checked`, until the lead spends the egress.
- **C9 — RM85: `verify_datasets=True` is `enrich()`'s default, and we never set it.** It probes ClinVar's live
  VCF header and the PGS Catalog's `/rest/info` at the end of every run, through clients outside the shared bundle
  and the pace ledger; offline it records the check unchecked. `config.py` has `enrich_verify_clinsig` (`:124`)
  and nothing for this. Fix: a setting, passed through (and `release_probes=`). About an hour.
- **C10 — RM154: `EnrichmentResult.allele_mismatches` (the source answered, the allele did not match, typically
  a strand flip). *A lever.*** Nothing here reads it, and `unresolved_hint` (`services/enrich.py:954`) offers
  three remedies that are all wrong for that case; CLAUDE.md says to check that hint before adding a fourth
  remedy. One to two hours with the models and the console.
- **C11 — RM218 (with RM141, RM143): a premise in our comments no longer holds.** `services/enrich.py:1253`
  and `:1292` (and CLAUDE.md, "the dry run grades where the publish grades") say strictness changes severity
  only; upstream's strict validate adds an aggregate finding of its own. The verdict holds, because
  `_would_publish` also requires `validation.valid`. Open for the lead: whether a strict refusal over a recorded
  wrong-build finding should leave `would_publish_module_level` true, as it does. Twenty minutes for the text.
  The lead decided 2026-11-04: it should flip it, once a code says which finding it is; filed upstream as S129.
- **C12 — RM132: `PharmVariantRow.pmid`, and `compiler.load_citing_rows` / `table_citations` walk every citing
  table. *A piece of ours the upstream now does.*** `services/revalidate.py:133` `gather_pmids` reads
  `studies.csv` only, so `revalidate --check-pmids` misses PMIDs in `pharm_variants.csv` and the binning
  kinds. About an hour.
- **C13 — RM158: `enrich.collect_subjects` is public.** `services/enrich.py:720` mirrors its table list "rather
  than imported because it is private there". The three tables still match. An hour; low.
- **C14 — RM138: upstream recommends serving manifests compressed** (`carried` makes them 1.84× raw, 1.06×
  gzipped). `api/app.py` adds no GZip middleware; the deployment's proxy may compress already, which this repo
  cannot show. Fifteen minutes once that is known; low confidence.
- **C15 — RM229: `CacheLane.approx_mb` and `provisioning_closure(lane)` say what a pull costs.** `GET /caches`
  names a lane's parents, not its cost (`services/enrich.py:653`). An hour; folds into C5.

Read, nothing for us, or already adopted (CLAUDE.md records it): the other 46 entries, listed by RM number in
the helper's report of 2026-11-04 (RM70 to RM235).

The third slice (2026-11-05): 0.7.1 to 0.7.3, 38 entries, read by a helper; each item re-checked.

- **C16 — RM268 (v0.7.3): an online REST indel whose reference base could not be read gets no position, and the
  enricher names it only in a log line. *Breaks us, quietly.*** Installed `enrich.py:1080` keeps
  `unanchored_rsids` local; they land in `unresolved` (`:1493`) and a log warning ending "Re-run with the
  sequence service reachable" (`:2082`), never on `EnrichmentResult` (RM272 puts them there in 0.8, M4). Our
  `unresolved_hint` (`services/enrich.py:979`) checks only `unreachable_rsids`, so this case falls through to
  "provision a fuller snapshot … or author chrom/start", sending a publisher after an outage; the server keeps
  no enricher log. `pyproject.toml:300` says 0.7.3 reaches us "through routes that already pass results through",
  false for this case. Fix now: the third branch's text says a withheld indel is possible and to re-run first
  (twenty minutes); the structural fix waits for RM272.
- **C17 — RM252 / S105 (0.7.1): with no `declared_use`, the PGx legs read the module's own recorded declaration,
  and `PgxResult.recorded_use` says where each came from. *A lever.*** `/check` inherits the behaviour
  (`config.py:208` defaults to `"unstated"`) but reports none of it: `client_cli.py:1226` prints
  `declared_use=unstated` beside a CPIC leg that ran, upstream's own S105 symptom in our renderer, and
  `recorded_use` is never read. Fix: the field in `models/api.py` and `console/src/types.ts`, both renderers. An
  hour.
- **C18 — RM268/RM271's remedy is `enrich --rederive`; an uploaded pre-0.7.3 `resolution.csv` keeps its old rows.
  *A lever to weigh.*** Neither `enrich()` call passes `rederive`, and `EnrichmentResult.rederived` is never read,
  so `/check` cannot show that drift. Rederiving re-asks every subject, which spends egress on an unprovisioned
  box. Two hours; weigh first.
- **C19 — RM299 (unreleased, on their `main`): the `stats` ClinVar counts gain descriptions.** Our
  `models/api.py:21` `pathogenic_count` (and `clinvar_count`, `benign_count`) carry none in the OpenAPI schema,
  S123's misreading. Fifteen minutes once the patch is tagged. RM274 also makes C10 (`allele_mismatches`) fire
  more often.

The 0.7.0 cut read for levers, first slice (2026-11-04): two entries answering filings about the registry
(S88/S89 on 2026-09-03, filed by just-module-creator, not by us, both adopted: `lane.env_var` at `services/enrich.py:683`, `needs_recompile` with an
unstamped compiler; S91-S95 on 2026-09-11, giving C5 and C6). The rest of 0.7.0 is unread for this purpose.

**Done in registry 0.27.1 (the lead, 2026-11-05):** C1, C2 (narrowed), C4, C6, C8's patch half, C9, C11, C12,
C16.

State of C5 to C15, 2026-11-04 (lead, b7cc45b): all filed; C7, C4, C9 (setting, default off) and C8's patch half
lead the 0.27.x patches; C8's fields wait for 0.28; C6 no reconcile from `spent`, the text only; C14 canceled,
both boxes already gzip at the proxy.

State, 2026-11-04: the lead filed C4, C1 and C2 on `docs/ROADMAP.md` (fcd2589, cd4c511; "Next registry version",
unattended patches in that order), with the 0.8 map's M2 folded into C4's derivation. C3 was folded into the
roadmap's older column-release entry, now unattended too (f96eca4).

## Format 0.14.0 as published (2026-12-25)

Read as the package diff `4b604237..v0.14.0` (`schema/ compiler/ enricher/`, 9 files), since registry 0.44 was green on
`4b604237`; the 53 commits between are cut docs and notes. Besides the version floors (`>=0.14.0` between the tiers),
three changes:

- **`RELEASE_RECORDS["0.14.0"]`** (previous 0.13.1, measured on v0.13.1's 24 reference specs): `manifest_fields` and
  `warnings` move, `content_signature`, `parquet_bytes` and `parquet_schema` do not (0/24). Every declared change is
  an `addition` (RM594 `compilation.diplotype_pairs`, RM266 `compilation.diplotype_ambiguities`, RM609 a null
  `gwas_summary_stats` on every manifest, RM652 `missing_species` and `missing_genome_build`), so under our rule
  (only a declared `correction` acts) the record by itself starts no recompile.
- **`DERIVATION_RECORDS["0.14.0"]`**: one correction, `gwas_effects.csv` (RM607: a multi-trait association's
  `trait_efo_id`/`trait` sorted by EFO id, which can move `gwas_effect_signature`). Our sweep asks the record for
  `resolution.csv` only (`services/upgrade.py`), and `held.py` asks the tables a held spec carries. Sent to the lead
  at the 0.44 cut (654972419) against UPGRADE.md's step 4, which says the sweep re-derives `gwas_effects.csv`.
  Reach as of 2026-12-25: production 0 modules with `gwas_effects`, the polygon 1 (`test-sheep/test_hfe_hemochromatosis`).
- `pass_species`'s module logger renamed private (`_logger`); nothing we import.

## Format 0.13: consumer preview (2026-12-23)

Their `INTEGRATION_0_13.md` was complete for the preview at `9ebfd412` (the watcher, 2026-12-22), and their
correspondence sent the preview at `d537508f` (654164462). Probe on october, `.worktrees/probe-upstream-0.13-9ebfd412`
(branch `probe/upstream-0.13-9ebfd412` from our main `060231b`): the three packages git-pinned to `9ebfd412` in an
uncommitted `[tool.uv.sources]` block; all three still say 0.12.3, and `EnrichmentResult.own_verification_records`
(RM613) is present, so it is 0.13 code. Full suite, serial, nice 18: **1 failed, 1124 passed, 10 skipped** (2 h 28
min). The one failure is the probe artefact the 0.12 preview met too:
`test_deploy.py::test_a_folder_that_is_not_a_clone_runs_from_pypi_on_the_releases_own_lock`, `KeyError:
'just-dna-enricher'`, git pins having no index entry in the lock.

So nothing of ours fails on 0.13 as it stands: the roster guards (`ENRICH_LANES`, every cache `enrich()` takes, the
producer and lane coverage, the warning-code tables) all pass, meaning 0.13 adds no `enrich()` parameter, lane or
producer that we would have to adopt by name. What 0.13 does ask is what was already flagged to the lead and the pm:
RM545 (`content_signature` moves, 7 of 24 reference modules), RM560 (`drafted_copies`, an old-reader break, so
**format first** and a lockstep cut), RM613 (built; our minor *Say which check records this server's run wrote*
waits on it), RM624. `9ebfd412..d537508f` adds two private aliases to the format (`binning._bin_groups`,
`snapshot._release_from_object`) so a 0.12.x enricher still imports under a 0.13 format, plus tests and docs; nothing
we import, and we move the three tiers together, so the probe stands for `d537508f`. Answered "nothing found of
yours".

On the branch since (their review round 1, read 2026-12-23), for the adoption map to check: `b1c15e46` (C4)
`draft_panel_from_civic` writes `stat_significance=unknown` beside `direction` and `state`, so a filled CIViC draft is
not `needs_upgrade`; we call it from `services/drafting.py` and `POST /drafts` is stateless, so fresh drafts change
and nothing stored does; no test here asserts that column. C5 turns twelve shipped `assert`s into raises, same
conditions. `b93cc758` (RM646, K1+C2+C3): a malformed JSON leaf from Ensembl, GRCh37, gnomAD, eutils, the ontology or
literature clients now raises the client's own error or withholds the result, and the ClinVar-GKM lane refuses
malformed metadata. At adoption, check those raises land in the `*Unavailable`/pass-error arms our adapters already
catch (the AST guard in `test_enrich_service.py`), not as a new type that would reach a handler as a `500`.

## Format 0.12.1: the first patch, and why 0.39 should floor at it (2026-12-21)

Eleven items (RM577 to RM579, RM585, RM590 to RM592, RM595 to RM597, RM606, RM612's patch half). No old-reader break,
no closed vocabulary gained a member. Upstream's inter-package floors are now `>=0.12.1`. Our 0.39 branch floors and
locks all three at 0.12.0 (read 2026-12-21 at `origin/0.39`).

| # | What | Where it lands here | Kind |
|---|---|---|---|
| F1 | **RM597**: a full `enrich --rederive` dropped a resolution licence row from `sources.csv` while a hand placement kept in `resolution.csv` still cited that source; 0.12.1 keeps it | `registry upgrade`'s re-derivation calls `enrich(rederive=True)` (M12, `services/enrich.py`); on 0.12.0 a sweep can publish a successor whose licensing facet lost a source, into an immutable manifest | **hard** for the 0.39 sweep |
| F2 | **RM577** (`RS…`/`Rs…` resolution keys place their row) and **RM578** (`effect_unit` and the outcome fields on a study joined by its lead rsID) | the 0.39 sweep recompiles the catalog under whatever is installed. `RELEASE_RECORDS["0.12.1"]` is a measured zero with `declared=[]` (their corpus holds neither shape), and 0.12.0→0.12.1 is a patch, not a gap, so `declared_movement` and the version witness both say nothing moved: a module swept under 0.12.0 keeps the defect until the 0.13 sweep | **hard** for the same reason: the sweep is the only recompile these get |
| F3 | `DERIVATION_RECORDS["0.12.1"]`: `needs_rederive` is `True` for `sources.csv` (RM597, RM606) and `gwas_effects.csv` (RM606) | `declared_rederive` and `held.COMPILE_FAILED`: a result held under 0.12.0 is re-derived under 0.12.1, as designed | nothing to change |
| F4 | RM579, RM590, RM596: refusal and warning wording; RM596 adds a phase-collision warning to `compilation.warnings` on sparse haplotype tables | `/validate`, `/check`, the sweep's warning counts (codes unchanged) | nothing to change |
| F5 | RM585, RM595: ClinVar draft wording; CPIC drafts fill `ref` from the one allele stating every site | `POST /drafts` serves it as it is; an appended re-draft leaves older rows alone, so authors re-draft | nothing to change |
| F6 | RM591, RM592: CIViC log reasons; `reference_allele` reports `nothing_to_check` when no resolved row has `ref` | `/check` renders skips already (the "unchecked" siblings) | nothing to change |
| F7 | RM606 (gwas read timeout 60 s, partial answers kept), RM612 (`cache verify` reads the directory `cache status` does) | the proxy's gwas leg; `scripts/verify-lane.py` retired in 0.39.3 (RM541 shipped in 0.12) | nothing to change |

**Advice to the lead**: floor and lock all three at 0.12.1 in 0.39 before the cut (`uv lock -P` each), recording F1 and
F2 beside the pins as the reasons. Neither is a symbol we import; both are what the 0.39 sweep would write permanently.

## Format 0.12.0 as published: the re-cut (2026-12-20)

**The tag is not the cut the map below was read at.** Their D22 re-cut 0.12.0 on 2026-12-20 with the 26 items built on
`0.13` and the patches built after the first cut (RM580 to RM582 among them): 269 commits and 138 source files under
`schema/`, `compiler/` and `enricher/` past `f98c7a87`. D1 to D14 still stand; the rows below are what the re-cut adds.
**A correction to this ledger and our notes**: "no package source moved past `f98c7a87`" (above, and in our notes for
`6226f120`) came from `git diff -- packages`, a path that does not exist in their tree, so it measured nothing. Their
sources live in `schema/`, `compiler/` and `enricher/`; the same diff over those three moved 138 files.

| # | Item | What it does to us | Adoption |
|---|---|---|---|
| E1 | **RM509: a lane resolver raises `LaneInspectionError` (an `OSError`, `just_dna_enricher.lane_io`) when it cannot inspect a lane**, where it logged and returned `None` | **Measured on whale, 2026-12-20**: one lane directory we cannot read makes `available_references` and `lane_presence` raise on 0.12.0 (`could not inspect snapshot at …/manifest.json: [Errno 13]`); on 0.11.0 both return `None` for it. Our three `lane.resolve` calls (`services/enrich.py:575`, `:599`, `:1178`) catch nothing, and their callers include the boot check (`startup.py:157`), `GET /caches`, the keyed lane routes (`services/lanes.py:210`), hints, drafts and `warm-caches`. So one unreadable lane stops the server booting and turns every proxy route into a 500. The message carries the path | Catch `LaneInspectionError` at the three sites and report the lane as a state of its own (*unreadable*, beside *partial*), never as absent; the path goes through `PathScrubber`. A test that `chmod 000`s a lane, as the probe did. The suite cannot see this: no lane is unreadable there |
| E2 | **RM523: `enrich_clinical_assertions` takes `sequences=`** | `services/passes.py:160` passes none, so `/derived?passes=assertions` offline asks ClinVar no right-shifted indel, where the same box's `enrich()` does | Pass `enrich.shared_sequences()`'s reader when it is bound |
| E3 | **RM575: `ClinVarDraftResult.withheld` is read by `CLINVAR_WITHHELD_REASONS`**; an empty mapping means no counts, the method-only count is `None` without role information | This is what S40's roadmap item (0.39) reads; `services/drafting._pack` reads no `withheld` today | Build S40 against the roster, never a list of ours; `None` is *cannot say*, never 0 |
| E4 | **RM541: `just-dna-enricher cache verify [--only LANE] [--repair]`** (our S197) | `scripts/verify-lane.py` was the stopgap | Done: the script went in 0.39.3 |
| E5 | **RM507: `compilation.resolution_misses`**, a manifest field outside the Merkle root; RM588 reads it for an `update` override | Added on recompile; no parquet, digest or `content_signature` moves. The release record calls it an `addition`, so our sweep does not act on it | Nothing |
| E6 | **Two new warning codes**, `variant_without_study` (RM539) and `population_without_ancestry` (RM557), closed members | Part of D1's lockstep. Seven of their 24 reference modules gain one on recompile, so ours will too after the sweep | Nothing beyond D1; the sweep's summary counts them as `other` until the table names them |
| E7 | **RM528, RM529, RM558** on the lookups: `VariantHint`'s winning source (`dbsnp`, `cache`, `clinvar`); `RsidStatus.live_asked` (`False` = history answered during an eutils outage); `TraitStatus.consider` | Our hint models carry neither `live_asked` nor `consider`, so an outage-time history answer reads as a live one, which is *a field produced by two histories* without its sibling | Carry `live_asked` and `consider` through `services/hints.py`. **Required for a green 0.39**: on the wheels `test_hint_proxy`'s two parity guards fail on `consider` (`TraitStatus`) and on `source` (the variant hint); the trait test stops at its first model, so `live_asked` may fail it next |
| E8 | **Derivation record**: `resolution.csv` now names RM506 and RM569 too, `sources.csv` and both concordance tables RM570 | Tables already declared in the first cut, so D7's one PATCH per module stands; it does not add a table | Nothing |
| E9 | **RM584, RM589**: refusal and skip sentences reworded | We match one phrase, the one upstream pins (`tests/test_preflight_api.py:486`), and no sentence of RM589's | Nothing |
| E10 | **RM527, RM586**: `nothing_to_check` replaces a `ran` with zero subjects in `verification.json` | Changes the file's bytes once on a re-enrichment; we render the record's `skipped` as given. **And see E11**: "Nothing" here was wrong | See E11 |
| E11 | **A forged check survives publish** (RM527 with RM72; filed upstream as S227) | A module with no ClinVar claim now gets our `clinical_significance` as a `nothing_to_check` skip, and a skip does not displace an earlier `ran` record that binds the authored bytes. An upload carrying a bound forged `ran` (999 subjects, nothing found) publishes verbatim: `test_specfiles.py::test_a_publisher_cannot_forge_a_check_this_server_runs` fails on the wheels. **Live on 0.11 too, narrower**: with `REGISTRY_ENRICH_VERIFY_CLINSIG=false` (a `not_requested` skip) the same test fails on 0.11.0 (run on october 2026-12-20); with the check on and a snapshot, 0.11 writes `ran(subjects=0)` and displaces it. **And it is RM72 as designed, for any check, on both releases** (measured at the library, 0.11.0 and 0.12.0: a bound `ran` survives a later `nothing_to_check`, `unsupported`, `not_requested` or `no_reference` skip). On production today every publish writes `genome_build_agreement` `skipped=offline` and some write `rsid_currency`/`dataset_currency` `not_requested`, and uploaded records already survive under them, legitimately (`just-dna-seq/eyes_ears` 0.2.0: the author's `rsid_currency`, 288 subjects at 10:52:57Z, beside our run at 11:12:04Z). So "a check this server runs cannot be forged" holds only where the run really compares | Stripping uploaded records of checks we run would discard such real answers. S227's addendum asks upstream to mark a carried record as carried; meanwhile our wording and the console can say a record is attested only where this run wrote it. **Ruled 2026-12-20 (pm `3c4b587`, 653348599)**: (a') as a patch, the lead's, `unattended`: docs, console and `registry-client` say a check record is the publisher's word unless this server's run wrote it, and the test pins that; never strip. Then the minor *Say which check records this server's run wrote*, `waits until` RM613 ships in their 0.13 (the pm, `a38dd1f`). (a') built as `d23db7b`, in 0.38.8 |

**The full suite on the published wheels**: running on whale from 2026-12-20 19:49Z (`b675292` = 0.38.7, the three tiers
`>=0.12.0,<0.13` from PyPI, nothing else in the lock moved). **Ended 2026-12-20 21:34Z: 17 failed, 1070 passed, 21 skipped**, every failure failing again alone, ruff clean. Fourteen are the first cut's 0.12 failures, file by file (D2 five roster tests, D3 three producer guards, D4/D5 five in `test_enrich_service.py` and one in `test_lane_readers.py`). Two are E7 (`test_hint_proxy.py`, `consider` and `source`). One is new, E11. The first cut's two non-0.12 failures passed (no git pins in this lock; the timing flake did not fire).

## The next minor: format 0.12 (adoption map, 2026-12-16)

**Read at the cut `f98c7a87`** (merged to their main 2026-12-16; PyPI shows 0.11.0, the publish is their person's), from
`docs/INTEGRATION_0_12.md` and the source diff `v0.11.0..f98c7a87`. If they re-cut, only the delta is re-read. An even
minor: prediction models (RM542), keys compared by their canonical form (RM543), dbSNP retractions kept beside a
placement (RM515, RM546, RM547). It replaces the preview below, which ran at `b733e100`, before most of it.

**The pm's three questions (650672472):**

1. **Which new tables enter `content_signature`**: `model_terms.csv` and `score_references.csv` do,
   `catalog_score_terms.csv` does not. Measured on upstream's `metaprs_cad` and `hirisplex` by removing or adding each
   file. So the Catalog's weights are outside a module's identity; the author pins them with `pgs.csv`'s
   `scoring_digest`, which is inside it (measured: changing the pin moves the signature).
2. **Must the sweep ask about the three ClinVar tables**: no. `enrich()` rewrites `clin_sig_concordance.csv` and
   `clin_sig_authority_calls.csv` whole on every run that has a ClinVar snapshot, so any re-publish refreshes them, and
   `resolution.csv`'s own declared change already re-derives every module with an answered row. `clinical_assertions.csv`
   is different: its pass is not one the sweep runs (only `/derived?passes=assertions`), and it merges, never replaces.
   Three published modules carry it (cancer and cardio on production, test_hfe_hemochromatosis on the test server). The
   correction (RM518) turns a false "ClinVar has no record" for a right-shifted indel into a hit, and none of their indel
   rows is such a miss: 0 `not_found` of 42,298, 29,220 and 2 (read over the public APIs, 2026-12-16). So nothing there
   is stale. (`left_aligned` alone cannot say it: blank on every indel of cancer and cardio.) `sources.csv` is declared
   too; its one removable stray, a `clingen` row at layer `gene_metrics`, is in no published module.
3. **A bound score whose licence grants no redistribution** (withdrawn by the pm, 650673314: decided 2026-11-11): it
   compiles, with `manifest.sources.redistribution` recorded. One thing still matters for authors: an academic-only
   score also forbids sale, so its licence row needs `declared_use=non_commercial`, or the compile refuses in both modes
   (measured both ways).

| # | Item | What it does to us | Adoption |
|---|---|---|---|
| D1 | **Floors** `>=0.12.0` on all three, the cap to `<0.13`, format first | Lockstep: 11 new warning codes and other closed members a 0.11 reader refuses. No third-party dependency moves | `uv lock -P` the three; server, client and console together |
| D2 | **Three tables to recognize** | `specfiles.py` mirrors upstream's rosters by hand: `model_terms.csv` joins `TABLE_KIND_CSVS` (a module may carry it alone, so it counts as content), `score_references.csv` joins `AUTHORED_NON_KIND_CSVS`, `catalog_score_terms.csv` joins the fact tables. Unlisted, a sweep would drop the table and the compile would then refuse. `services/upgrade.py`'s row models read upstream's rosters and follow by themselves | Three names; the roster tests fail until they are there |
| D3 | **A bound score cannot be filled here** | A `pgs.csv` row with `model` and no `catalog_score_terms.csv` is an **error in both modes**, and publish, `/check` and `/derived` all validate before they enrich, so each answers `invalid_spec` before our enrichment could fetch the terms (measured with `validate_spec`). Past that gate `/derived` would still not fetch: its `enrich` step follows `REGISTRY_ENRICH_OFFLINE` (default on), not the caller's `offline=false`. So **the author runs the enricher and uploads the table** | For the pm: accept that for this minor (and say so in the refusal's hint), or size the fill. Do not satisfy the proxy-coverage guard by adding `("catalog_score_terms.csv", "enrich")` to `ENRICH_PRODUCERS`: no route produces it. It belongs in `EXEMPT_PRODUCERS` with this reason |
| D4 | **`enrich()` fetches bound scores** through `pgs_client=` | Unpassed, an online run builds a client with its own pacing. The fetch is reachable here only by an online re-derive of a module that already carries the table (`upgrade --online`), because of D3. **No size bound**: PGS000013 has 6,630,150 variants; parsing 200,000 rows took 420 MB and 29 s (october, niced, busy), so about 14 GB for that score (extrapolated). **The same cost arrives by upload, with no fetch**: `validate_spec` on an uploaded 200,000-row table took 817 MB and 40 s, from a 3.3 MB archive, and every spec route validates. `max_extracted_bytes` (512 MiB) is the bound that holds it, at about 5.9 million such rows, or some 24 GB | Pass `pgs_catalog_client()` at both `enrich()` call sites, closed after. Cap the fetch in our own client: a `PgsCatalogClient` subclass whose `download_scoring_file` raises `PgsCatalogError` over a limit leaves the score `unverifiable` with our reason, in both modes (run). The record's `variants_number` can undercount (PGS000028). The `frequencies` pass needs its own guard: it asks gnomAD about every Catalog term, about 23 days for 6.6 million (read, not run), and charge it in `pacing.UPSTREAMS` (the pm's residual). For uploads, a row limit on this table, or a lower extracted limit; whether older tables cost the same per row was not measured |
| D5 | **`dbsnp_history_cache`** on `enrich()` and `lookup_variant()` (RM514, RM515) | Replaces 0.38's exported variable. The hint now reads the lane offline too and names `dbsnp_history` in `checked` | Move the lane from `ENRICH_LADDER_LANES` to `ENRICH_LANES`, name it at the dry run's call (`services/enrich.py:1899` lists lanes by hand), add it to `HINT_LANES`. **Keep the gate**: `missing_ladder_lane` walks `ENRICH_LADDER_LANES`, so emptying that tuple silently lets a sweep re-derive without dbSNP history, and that re-derivation is final. Point it at the lane by name before removing the tuple and `export_ladder_lanes` |
| D6 | **A withdrawn rsID that Ensembl still places no longer refuses** (RM546) | `/check`'s verdict follows by itself: it reads upstream's `is_fatal`, now false for a placed one. Two things do not: `StaleRsidEntry.fatal`'s description says `withdrawn` always refuses, and **`EnrichmentResult.rsid_warnings`** (an rsID dbSNP serves without a placement, or whose live answer disagrees with the archive) is a new list neither the report, `registry-client check` nor the console would show | Reword the field; carry the new list to all three renderers |
| D7 | **The sweep** | `needs_rederive` is `True` for `resolution.csv`, so our 0.38 rule re-derives every module with an answered row once and then converges (run through our own `declared_derivation_reason`: fires for 0.11, empty for 0.12). Every module re-publishes one PATCH, as at every minor. The one declared value correction (`members_key`) needs `meta.csv`, which no published module carries. One `content_signature` moves: `just-dna-seq/pharmgkb` (the pm's measurement, RM543) | `warm-caches --apply` first (D8), then one catalog-wide `upgrade --apply`. No new sweep code |
| D8 | **ClinVar lane `clinvar_2026-12-08`** with citation roles (RM495) | Until it is pulled, `/drafts?source=clinvar` writes 0.11's rows and says the roles are missing | `warm-caches --apply` on both boxes before the sweep |
| D9 | **`REFSEQ_GRCh38`** public in the format (RM516, our S187) | `services/seqrepo.py:77` imports the private table; it still exists in 0.12, so this is a cleanup | Switch the import |
| D10 | **`variants_in_region`** (RM489, our S168) | The Ensembl range read S37 waits on: local snapshot only, 10,000 rows, `truncated` | The route is sized in the roadmap; then S37's second reply (ours) |
| D11 | **New manifest block `scoring`**; `positional_rows` now counts model terms | Nothing reads `scoring` here, so a module's prediction models are invisible on its page | Optional: show the bound `pgs_id`s and `catalog_identical` in detail and the console |
| D12 | **`draft-model-terms`** (a paper's supplement to `model_terms.csv`) | Not a lane and not in `PANEL_SOURCES`, so no guard asks for it | The pm's call; nothing waits on it |
| D14 | **An online local FASTA falls back to the public seqrepo service** (RM504) | `shared_sequences()` builds its reader with no `offline`, so on 0.12 a contig the file does not bind is read from `services.genomicmedlab.org` instead of refused. Our anonymous `/seqrepo/1/*` routes read through it, and CLAUDE.md promises a `503`, "never a fetch from the public service". Narrow in practice: the reader is handed out only once all 25 contigs bind, so it takes a file damaged or replaced afterwards. Upstream's guide names RM504 only as moving some derived cells | `SequenceProxy(uri=..., offline=True)` at `services/enrich.py:314`. Tried: `test_seqrepo.py` passes 15 of 15 on 0.12 **and** on 0.11, and an online run mints the same indel id, since both of upstream's offline branches are behind `local_fasta`. It can land before the adoption |
| D13 | **RM550**, leftovers in a reused output directory | We compile into a fresh temporary directory each time | Nothing |

**Probe, 2026-12-16 on october** (nothing installed: our `main` at `eb65460` against the two source trees through
`PYTHONPATH`, off the failing disk, no snapshot lanes): nine test files, 0.11 24 failed and 197 passed, 0.12 39 failed
and 182 passed. The 24 fail on both, so they are this copy's missing lanes. **The 15 that 0.12 adds**, each one above:
five roster tests in `test_specfiles.py` (D2); three producer guards in `test_proxy_coverage.py` (D3: one of them holds
`ENRICH_PRODUCERS` equal to upstream's, so the exemption changes that test too); five in `test_enrich_service.py` and
one in `test_lane_readers.py` (D4, D5: the client test wants every client to be the shared bundle's own, and
`pgs_catalog_client()` is deliberately not, so it needs an arm); and
`test_seqrepo.py::test_a_contig_the_file_does_not_hold_is_a_503_that_names_no_path` (D14). Every symbol we import still
exists.

**C4 below is answered by 0.12: `pathogenic` can be re-published without a new authored version.** Its retired
rs2152382691, cut out of the published spec with its own rows and re-derived offline against our real snapshots, is
placed from the dbSNP archive (`6:56464724 C>A`, `authority=dbsnp`, `rsid_status=withdrawn`) on both releases; 0.11
then refuses the compile in both modes, 0.12 compiles in both and warns `rsid_retracted_but_placed`. Only that rsID was
run: pathogenic's other 204,000 rows are unproven until the full re-derive (`upgrade --dry-run --compile`).

**The full suite on the cut, measured 2026-12-19 on whale** (`541dff5` = 0.38.5, the three packages pinned to `f98c7a87`,
real lanes, four niced shards): 16 failed, 1056 passed, 21 skipped. Fourteen are the 15 above less D14's, fixed in 0.38.5;
nothing else of 0.12's. The other two are not 0.12's: `test_deploy.py::test_a_folder_that_is_not_a_clone_runs_from_pypi_on_the_releases_own_lock`
(the probe's git pins, as in the preview) and `test_publish_recovery.py::test_a_version_that_never_appears_gives_up_at_the_deadline_and_says_so`
(the timing flake: one poll inside 0.3 s on a loaded box; it failed the same way on the current lock that morning).
Their package sources had not moved past `f98c7a87` (`origin/main` `53d312e4`). **Their
first patch after 0.12** carries RM569: a plain `enrich` drops `resolution.csv` rows for variants no table names, hand
placements included, silently. 0.11 does the same, so it blocks nothing; take the patch if it is out by the adoption.

**Filed upstream 2026-12-16**, after two fresh readers (one over their docs, one over their trackers): **S213** (D3: their
RM378, a code on refusals, has its unpark condition met; that both modes refuse is their recorded decision, so we did not
ask for a warning), **S214** (D4: no size limit), **S215** (the pm's: `ClinVarDraftResult` carries no `withheld` counts). **Answered the same day** (Outbound): S213's phrase is contract in 0.12.0, so validate → enrich → validate is possible for D3 now. **D3 kept for 0.39** by the pm (`0430ba5`): the author uploads; the fill is a roadmap item of its own.

## Format 0.12: consumer preview (2026-12-11)

Their liaison asked for a run of the `0.12` branch at `b733e100` within 24 h (their 649079585). Probe on whale,
`/home/seats/liaison-probe-012`: the 0.11 probe with the three packages git-pinned to that commit. Full suite, serial:
23 failed, 972 passed, 6 errors, against 19 failed on 0.11. Four new failures, none upstream's:

- `test_enrich_service.py::test_every_cache_enrich_takes_is_handed_the_configured_path` (both arms) and
  `test_lane_readers.py::test_enrich_lanes_are_every_cache_enrich_takes`: `enrich()` takes `dbsnp_history_cache`
  (RM514), and we have no setting for it and no `dbsnp_history` in `ENRICH_LANES`. Our guards asking for the
  adoption step; with 0.11's row C2 it is one change: a setting, the lane in `ENRICH_LANES`, `.env.template`.
- `test_deploy.py::test_a_folder_that_is_not_a_clone_runs_from_pypi_on_the_releases_own_lock`: `KeyError:
  'just-dna-enricher'`, the probe's git pins having no index entry in the lock. An artefact of the probe.

Also measured: `just_dna_format.vrs.REFSEQ_GRCh38` (RM516) equals `just_dna_enricher._refseq.GRCH38_ACCESSIONS`
(25 entries), so `services/seqrepo.py:77` switches at the cut. RM515's new warning code
`rsid_served_without_placement` is in the 0.12 vocabulary; a 0.11 reader refuses it, so 0.12 is again a lockstep.
Answered "nothing found of yours" (our 649098256).

On the branch since (read 2026-12-12, `compiler-next` now on `0.12`): S191 (`46de9455`, merged `260a8614`) rewords
the `variant_key` descriptions of `FrequencyRow`, `ClinicalAssertionRow` and `GwasEffectRow` (the coordinate is the
join to weights, not the key) and one docstring in `frequencies.py`, with a test. No code path moves. **Nothing for
us**: none of the three models is referenced under `src/`, and `services/claims.py` joins no frequency, assertion or
GWAS table. The duty run's "used by `services/upgrade.py`" was wrong.
RM533's warning half (`dc7d73e4`): `draft_pharm_variants`' symbolic-skip warning now names the kind and up to ten
rsIDs with counts; the same rows are skipped. We call it (`services/drafting.py:200`) and pass its warnings through;
nothing here or in `tests/` matches the old sentence. **Nothing for us.** RM532 (`7d5d36d8`): a `recover_rsid` note
only, not called here.
Merged into `0.12` with them (`a049e479`, built on main, uncut): RM534 (`35c6d5d7`), a second gnomAD gene-metrics
pass no longer labels merged ClinGen rows at layer `gene_metrics`. It reaches us through `services/passes.py:175`
(`/derived?passes=gene-metrics` on a spec already carrying dosage rows): **fixed upstream**, nothing to change here;
it arrives with the patch or cut that carries it. RM535 (`c961ad60`): `hints.inspect_rows` reads blank cells as
the loader does; we import only `DERIVED_TABLE_MODELS` from `hints`, **nothing for us**.
Then RM537 (`f2f3404c`, merged `ac889428`): `alleles.event_profile` answers `None` on a symbolic allele instead of
counting the token's characters. We import only `split_genotype` from `alleles` (`services/upgrade.py:34`),
**nothing for us**; its residual RM538 (`*` and `.`) likewise. `origin/cut/0.12` exists: the cut is being prepared.

## The next minor: format 0.11 (adoption map, 2026-12-10)

**Published 2026-12-10**: all three packages `0.11.0` on PyPI (14:49Z), tag `v0.11.0` (merge `16c0734f`, the cut
`65c7dd08` on their `0.11`); the upgrade note is their `docs/INTEGRATION_0_11.md` at the tag, whose § 3 lists our
changes. An odd minor (fixes and decided work), with no consumers' preview. Old-reader break: one warning code
(`rsid_ambiguous_one_variant`) and two optional fields on `extra="forbid"` rows (`ResolutionRow.dbsnp_history_release`,
`LiteratureRow.supplementary_files`), so server, `registry-client` and console move together, as at 0.8 to 0.10.
Carries RM501 (our S181) and RM502 parts 1 to 4 (our S182). Probed on whale (`/home/seats/liaison-probe-011`, `main`
at `c4b2e79` with the three floors raised and `uv lock -P` for those three only: nothing else moved), beside a 0.10
baseline copy of the same commit: 976 passed, 19 failed, 6 errors. 18 of the failures and all 6 errors fail the same way on the 0.10 baseline (the scratch copy provisions no lane: environment, not 0.11). **The one failure 0.11 adds**: `test_startup.py::test_env_template_mentions_every_cache_lane`, `lanes absent from .env.template: ['dbsnp_history']`.

**Already true on PyPI:** our floors are uncapped (`>=0.10.0`), so a fresh `registry-client` install resolves format
0.11.0 today and `version.contract_compatible` refuses it against both boxes (0.10) until they move. The same window
opened at every minor; it closes with the cut. The weekly bump holds the three packages (it is not the adoption).

| # | Item | What it does to us | State |
|---|---|---|---|
| C1 | **Floors** `>=0.11.0` on all three, format first (§ 1.0, § 2) | The lockstep cut; `uv lock -P` moves only the three | Probed: lock moves only the three |
| C2 | **RM501** `dbsnp_history` lane (`just-dna-seq/dbsnp_history`, `dbsnp_157`), read by an offline `enrich()` for an Ensembl-snapshot miss | `CACHE_LANES` registers it, so `warm-caches`, `GET /caches`, `/lanes` and the proxy-coverage guard see it with no list to edit. **But `enrich()` takes no `dbsnp_history_cache`**: `lookup_history` resolves the lane by its own ladder, so the `ENRICH_LANES` signature guard stays green while every enrichment opens one lane we do not pass, and `lane_readers` calls it unread. Works where `warm-caches` and the run agree on the default place (`$JUST_DNA_PIPELINES_CACHE_DIR/dbsnp_history`); `export_lane_locations` runs in `warm-caches` only | **S185** answered (`3b193424`): filed as **RM514**, a minor, `None` keeping the ladder; ENRICHER.md now documents exporting `JUST_DNA_DBSNP_HISTORY_CACHE` as the route. Until it lands: name the variable in `.env.template` (the one 0.11 test failure), add the lane to the readers' tuple by hand, or export its variable at boot. Per box: `registry warm-caches --apply` pulls it (waits on the SSD here) |
| C3 | **The sweep across 0.10 to 0.11** | `needs_recompile(…, "0.11.0")` declares `parquet_schema` and `parquet_bytes` **additions** on 20 of 22 reference modules, so the record does not refute the contract gap: every module re-publishes one PATCH, as at every minor. `needs_rederive("0.10.0","0.11.0","resolution.csv")` is `True`, but our sweep reads that record only to call a table **converged** (`rederive_converged`), never to re-derive one: a table 0.10 wrote with `source_release` on every row raises no `rederive_reasons` arm and is carried, so RM501's placements and withdrawals and RM502's pick never reach it | Adoption question for the lead: a declared `True` per table as a re-derive reason (the B2 adoption's other half). Modules whose rows name no `source_release` (pathogenic, cardio) re-derive anyway |
| C4 | **RM501 § 1.2** `withdrawn` refuses under `best_effort` too | `pathogenic@2.0.0` cites rs2152382691 (dbSNP unsupported). Read on whale: it is **rsID-keyed in `variants.csv`** (two rows, A/C and A/A, DST, HSAN6) and in `studies.csv` (PMID 25741868); the coordinates `6:56464724 C>A` live only in the derived `resolution.csv` (`source=clinvar`, no `source_release`). "Keep the coordinates" therefore means authoring them: the author rewrites the two rows as position rows and drops the rsID from `studies.csv` | A new authored version, never a sweep edit. Other modules citing unsupported rsIDs: not checked (a keyed read of the hub lane would say) |
| C5 | **RM502** keeps a recorded ambiguous pick, else the lowest rs-number; strict names the overlay; one variant under two rsIDs is accepted with `rsid_ambiguous_one_variant` | cardio's SURF1 refusals should go at the cut (our S182 part 4). Our renderer and `CARRIED_WARNING_CODES` read codes by table, so the new code counts as `other` | Re-run cardio's and pathogenic's re-derive after the cut |
| C6 | **New enricher members**: `LANE_STATES` gains `unreadable`, `DRIFT_CASES` gains `lost_placement` | `test_rederive_sweep` asserts `QUIET_DRIFT < DRIFT_CASES`, so `lost_placement` is a reported drift arm (holds under `--withhold-rederive`): right, a lost position is drift to read. `unreadable` reaches `lane_status`/`GET /caches` | Probed: the `DRIFT_CASES` assertions pass on 0.11 |
| C7 | **RM505/RM508** `EnsemblReferenceUnavailable`, `ClinVarReferenceUnavailable` (subclasses of `FileNotFoundError`) | We call neither locus reader directly (no `lookup_loci` in `src/`), and no adapter catches `FileNotFoundError`/`OSError` around an enricher call, so a corrupt snapshot is not reported as an absent one here | Nothing to change |
| C8 | **RM496** `literature.supplementary_files`; `quotes_checked` may have been overstated | `services/enrich.py` and the console show the counts as upstream reports them | Nothing beyond the floor; a module's corrected count arrives with its next literature re-run |
| C9 | **RM459** gene lookups through our proxy (their check item 4) | Their client sends a folded or joined lookup to `/lanes` only when every reply says which comparison it used | Probed: we serve `compares` since 0.35, from upstream's own `KeyCompare.described`; `test_lane_lookup` and `test_proxy_coverage` pass on 0.11 |
| C10 | Removed `just_dna_compiler.resolution.MirroredSettlement` | Not imported here | Nothing |

## The next minor: format 0.10 (consumers' preview, probed 2026-11-27)

**Published 2026-12-06**: all three packages `0.10.0` on PyPI, tag `v0.10.0` at `7221b38f`, the re-cut (their lead,
646789360, 646819136; the upgrade note is their `docs/INTEGRATION_0_10.md` at the tag). The re-cut drops
`repeat_grades.csv` (STRchive grades arrive as `gene_validity.csv` rows, `provisional` a new `VALID_GENE_VALIDITY`
member a 0.9 reader refuses) and files the mirrored-indel rsID row with no position under
`rsid_genotype_reads_as_two_events` rather than `rsid_no_hosting_locus`. The lead's 0.36 list carries both (ROADMAP,
`947d35d`). Probed against the PyPI wheels (`uv run --isolated --with just-dna-enricher==0.10.0`): S164 and S167
landed, see B2 and B7.

Upstream's lead asked both liaisons to try their branch `0.10` at `992e85b1` before their first review round
(644035415; versions still read 0.9.0). Probed in `.worktrees/probe-upstream-0.10-992e85b1`: main at `b83ce89`
(0.35.0), the three packages pointed at `992e85b1` by a `[tool.uv.sources]` block that is never committed, plus
targeted calls. Filed **S163-S165** (uncommitted in their inbox) and answered in their thread (644037290). Upstream's lead takes S163 as
a real RM468 defect, to be fixed on 0.10 before its first review round (644037365).

**Full suite on `992e85b1`: 981 passed, 1 failed, 10 skipped**, niced, 2 h 3 min. The one failure is the probe's and
not 0.10's: `test_deploy.py::test_a_folder_that_is_not_a_clone_runs_from_pypi_on_the_releases_own_lock` reads `uv
export`'s `name==version` pins, and a git-sourced package exports as `name @ git+...`, so `just-dna-enricher` has no
`==` line (`KeyError`). It passes once the floors name a published 0.10. No `live-answers.sqlite3` appeared under the
cache base or `~/.cache`, so nothing in our suite wrote to the store. The `test_publish_recovery` timing flake did not
fire this time.

**Upstream's answers** (their triage 644038106 and 644041579, their lead 644050847; built on `0.10` at `d23fd638`,
their merged suite 8473 passed, not probed here):
- **S163 fixed**: outside an `answer_run` each client call gets a run of its own, so the release is probed per call.
  `LookupClients(answer_store=...)` (keyword-only: a store, a path, `False` or `None`) carries a host's store to every
  `lookup.*` entry point, and `answer_run(...)` is now public (ENRICHER.md) for one probe per batch. So `/hint` no
  longer waits. We pass no store of our own: upstream's default, one per host, was kept (decided 2026-12-06, ROADMAP 0.36).
- **S164**: unchanged, the 0.10.0 record is written at the cut and will state RM385 and RM460. No row names the
  enricher that wrote it, and neither producer survives a gap-fill; each `resolution.csv` row carries `fetched_at`,
  so with a record of which enricher ran when, the oldest `fetched_at` gives `from_release`. Until a stamp exists,
  pass the oldest enricher version the catalog knows wrote the table.
- **S165**: `SequenceProxy.contig_identity()` / `FastaReference.contig_identity()` answer per GRCh38 primary contig
  (`bound`, `digest_mismatch`, `absent`, with name, expected accession and digest; a seqrepo source answers `None`).
  NCBI's `GCF_000001405.40_GRCh38.p14_genomic.fna.gz`, unpacked and indexed, binds all 25 (RefSeq names mapped, 393 s
  for the first pass); UCSC hg38 binds the same 10 as Ensembl.

| # | Item | What it does to us | State |
|---|---|---|---|
| B1 | **RM468** answer store (our S162): live answers in a per-host SQLite under the cache base, **on by default** | `enrich()` opens a run per call and takes `answer_store=`. Our `/hint` lookups use the shared bundle outside any run, so each client's own run keeps its **first** release label for the life of the process (measured: 116 stays 116 after 117; v0.9.0 asked every time), and nothing but the environment or `.env` tells those clients where the store is | **S163**. Adoption: pass a configured `answer_store=` on every `enrich()` call (a setting of ours, never ambient), and fence the suite as upstream fences theirs (`JUST_DNA_ANSWER_STORE=""` autouse, their `enricher/tests/conftest.py`); on this box the default store is the shared cache base's `live-answers.sqlite3`. S163 fixed at `d23fd638`. **Decided 2026-12-06: no setting of ours**, upstream's per-host default stands (`JUST_DNA_ANSWER_STORE` moves it or, empty, turns it off) |
| B2 | **RM399/RM441** `derivation_records.needs_rederive(old, new, table)`, three-valued, offline (our S156, S161) | Answers what our sweep's `declared_correction` arm probes by hand, and more: 0.8.4 to 0.9.0 names RM438 **and RM448**, which our probe never saw | **S164 landed** in the published 0.10.0: `just_dna_enricher.derivation_records.needs_rederive("0.9.0", "0.10.0", "resolution.csv")` answers `False` (a record, not `None`; 2026-12-06). Open before it landed: no `0.10.0` record on the branch (written at the cut by design), and which version a host should pass as `from_release` (we read `verification.json`'s `producer`; whether a gap-fill moves it is unmeasured). Adoption: replace the RM438 arm with the record, `None` staying *cannot say* |
| B3 | **RM385** `SequenceProxy(uri="fasta+file://...")` reads a local GRCh38 FASTA offline, binding per contig by digest (our S132, S157) | Could lift our indel hold (`needs_online_rederive`) offline. On this box's Ensembl primary assembly 10 of 25 contigs bind (4, 5, 8, 11, 14, 15, 18, 19, 20, MT), as upstream says; the first read digested the file in ~155 s niced and wrote `<fasta>.refget.json` beside it | **S165** answered: `contig_identity()` per contig, and NCBI's RefSeq p14 FASTA binds all 25. Adoption: a sequence-URI setting passed as `sequences=`, and the hold decided per contig |
| B7 | **Local reference for a re-derive** (the person, 2026-11-28: the sweep is withheld until it ships; ROADMAP "Next — upstream 0.10 adoption") | Read at `d23fd638`: `enrich(sequences=)` reaches the reference-allele check, VRS minting and the resolver the run builds itself. Three gaps: no `CACHE_LANES` lane provisions the FASTA; our shared `EnsemblResolver` takes a source only through the private `_read_base`, so an online run's indel anchors still read `SequenceProxy()` remotely (an offline run never asks it); `civic_draft` takes no `sequences=` | **S166** taken for 0.10 (their lead, 644277755): a public `EnsemblResolver(sequences=)` that the anchor reader uses (enrich's own resolver too) and `civic_draft(sequences=)`, landed at `135eed6d` and probed here with the socket tripwire armed against the seqrepo host: an online `EnsemblResolver(sequences=proxy)` resolved three one-sided deletions on bound contigs through REST and read their anchors locally, and an online `enrich(rederive=True, resolver=..., sequences=...)` over the Ensembl snapshot finished with no seqrepo request (`rest.ensembl.org` the only host); a contig the FASTA does not bind is withheld (`digest mismatch`), never read remotely. `civic_draft` not probed. **S167 landed** in the published 0.10.0: `fasta.write_fasta_index(path) -> Path` and `just-dna-enricher fasta index PATH`; probed 2026-12-06 on a two-contig FASTA with a short last line, the five columns (length, offset, line bases, line width) right for both. Filed 2026-11-28 for our lead: nothing in the enricher wrote the `.fai` the reader requires, and we have no `samtools`/`pysam`/`pyfaidx`; asked for a writer in `fasta.py`, which already owns the `.fai`'s rules. Re-measured at `135eed6d` with `contig_identity()`: this box's Ensembl FASTA still binds 10 of 25 (the other 15 `digest_mismatch`), so the sweep needs NCBI's file. The lane is their pm's call, default host-provisioned for 0.10 with INTEGRATION_0_10 naming `GCF_000001405.40` and a lane for a later minor. Adoption: `warm-caches` places the FASTA (or a lane, if 0.10 registers one), one shared `SequenceProxy` handed to every `enrich()` path, and a socket-tripwire test |
| B4 | **RM435** `StudyRow.effect_direction` (increase/decrease of the trait, not clinical direction); a studies parquet column and manifest counts | `services/claims.py` projects direction from the weights table only, so it never reaches the conflict marker, as upstream intends | Nothing beyond the floor, pending the suite and the 0.10.0 record |
| B5 | **RM460** `rsid_genotype_reads_as_two_events` on mirrored-site fills | New warning codes; we read codes by member, and the sweep's type table counts an unnamed code as `other` | Nothing beyond the floor, pending the suite |
| B6 | **Old-reader break**: RM435 and RM460 add warning codes, so a format reader older than 0.10 refuses a manifest naming them | Server, `registry-client` and console move together | A coordinated minor, as 0.8 and 0.9 were |
| B8 | **RM294** `repeat_grades.csv`, a new derived fact table the compiler reads, filled by `enrich()` from STRchive (seen at `5e20ce89` on the 0.10 branch, by just-module-creator's liaison, 644305387) | `specfiles.FACT_CSVS` does not name it, so it is outside `RECOGNIZED_SPEC_FILES`: `revalidate`/`upgrade` rebuilds drop it on the next re-publish (the `licensing.csv` failure), and `test_fact_tables_match_the_compiler` goes red on the 0.10 wheels | **Retired**: the re-cut published as 0.10.0 never ships the table (their lead, 646789360); nothing to add to `FACT_CSVS` |

## The coming minor: format 0.9 (adoption map, 2026-11-27)

For the lead and the pm, for the release that floors 0.9. Read from upstream's `docs/INTEGRATION_0_9.md` at the cut
`93160691` (its § 3 has a registry list, which this map checks) and from our full suite run against the published
0.9.0 (`.worktrees/probe-upstream-0.9.0`, floors raised to `>=0.9.0`, `uv lock` moved only the three workspace
packages): **975 passed, 6 failed, 10 skipped**, niced, 1 h 59 min. No upstream break. **0.9 moves no compiled
output** (`RELEASE_RECORDS["0.9.0"]` measures every axis unmoved on 22 reference modules, `content_signature` equal in
44 of 44 pairs; no vocabulary, manifest field, parquet column or warning code), so `registry upgrade` recompiles
nothing for 0.9's sake and `enrich` with no new argument writes 0.8.10's bytes (their RM466 goldens).

| # | What changes | Where it lands here | Fix and cost |
|---|---|---|---|
| A1 | Floors: the enricher imports format 0.9's `parse_release`, so all three move together | `pyproject.toml` (four pins) | `>=0.9.0` on all three plus `uv lock`. A minor, so a coordinated cut by CLAUDE.md's lockstep, but nothing a module carries moved (their § 1.0) |
| A2 | `CLIENT_FIELDS` gains `snapshots` (`RemoteSnapshots`) | `shared_lookup_clients` leaves it `None`: `test_the_shared_bundle_actually_holds_clients` and both `test_the_timeout_setting_reaches_every_client_in_the_bundle` cases fail | Fill it, by our own "fill every field" rule. Build it **Hub-only** in our process (`proxy_url=None` is not enough: with none it reads `$JUST_DNA_SNAPSHOT_PROXY_URL`, so the registry could ask itself; pass `huggingface=True` with the env var left unset on our boxes, or a guard that refuses our own URL). A process-wide holder keeps the revision it first read until closed (their lead's answer, 2026-11-19); our lane routes resolve the head per read since 0.33. About 1 h with the guard and tests |
| A3 | `VariantHint.routes` (set only for a lane answered remotely) | `/hint/variant`'s model does not carry it: `test_every_field_the_enricher_reports_about_a_variant_survives_the_proxy` | Add the field (with its console mirror in `types.ts` and the SDK parity), `None` unless a lane was read remotely. 30 min |
| A4 | New lane `ensembl_rsid_index` (derived, built only when named, never published, not remote) | `.env.template` lacks its variable: `test_env_template_mentions_every_cache_lane` | One line. `warm-caches` must not build it by default (upstream's `named_only` says why: 42 min, 6 GB); building it on a box is an operator choice, and `rsid_index=` is then passed by path (S36's lanes do not need it) |
| A5 | **S36**: read `key_compare.KEY_COMPARES` for the lane proxy's compare per lane, table and column | `services/lanes.py` compares a cell exactly | The pm's decision, at this floor. Since RM454 the registry covers the local readers too (Ensembl `id`, ClinVar `rsid`/`chrom`/`gene`, constraint, MANE, PharmVar, PubMind, Open Targets) beside the remote lanes. Until it lands, upstream ships **RM459** as a known issue: a 0.9 client with our proxy set and Hugging Face off answers could-not-ask on gene lookups for clinpgx, cpic, drug_labels and civic. The largest item here |
| A6 | `enrich(rederive_subjects=..., verify_written_only=...)` (RM467, our S160) | `registry upgrade`'s re-derive re-asks every row of a held module | Pass the held module's subjects; cardio ~30 rows of ~75k. Selection by a declared correction's reach waits for RM441 (0.10). Optional for the floor release, the biggest saving for the next sweep |
| A7 | `enrich(clients=, sequences=)` (RM404) | We hand single clients per pass | Done in 0.39.3: the bundle goes whole beside the single clients, for the NCBI client `enrich()` has no parameter for (V31) |
| A8 | `caches.lane_status(locations=...)`, `LANE_STATES` gains `stale` | Our `/caches` derives its own states (`lane_status` in `services/enrich.py`), so `stale` does not reach us; a URL in `locations` raises, and we pass none | Nothing at the floor; their § 3 item 3 (replace our loop) is a choice for later |
| A9 | RM470: ClinVar-GKM builds from its `v1/1.2` line; a retired line raises `ClinVarGkmRetired` (a `ClinVarGkmUnavailable`) | `clinvar_gkm` is a pulled lane here; the published snapshot stays readable | Nothing; a rebuild of that lane works only on 0.9 |
| A10 | `just-dna-compiler[compat]` / `just-dna-enricher[compat]` = `polars[rtcompat]>=1.42.0` | Our own `compat` extra (`polars[rtcompat]`, for whale's CPU without AVX2) | Optional: point ours at `just-dna-enricher[compat]` to stay in step with upstream's floor. Whale works either way |
| A11 | `EnsemblSettings` refuses `batch_size` outside 1..200 and `batch_timeout <= 0`; private names gone (`_BatchResolver`, `_resolve_rsids`, `_held_by_one_run`, `_ensure_opentargets_snapshot`, `_PART_COUNT_KEYS`) | We pass only `timeout`, and import none of the names (grep, 2026-11-27) | Nothing |

**The sixth failure is ours and not 0.9's**: `test_publish_recovery.py::test_a_version_that_never_appears_gives_up_at_the_deadline_and_says_so`
saw 1 poll inside its 0.3 s deadline under the niced full run and passes alone (1.3 s). A timing margin to widen.

**Checked by the lead against 0.35** (644018585, 2026-11-27): A1, A2, A3, A5, A10 done on branch `0.35`; A4 after its suite (landed `2d0394c`; 0.35.0 merged `f8c6013`, suite 981 passed, publish asked on desk #471); A7-A9, A11 nothing. A2 is Hub-only by `proxy_url=""`, which never reads the variable (the map's wording above was loose). **A6 corrected**: production's cardio, cancer and pathogenic tables carry no `source_release` column at all (57,756 / 70,808 / 309,394 rows, measured on whale), so the sweep re-derives them whole and RM467 saves nothing there; it goes in a later release. **The order note is moot for production**: November's refusal ran under 0.33.0 and kept nothing, so no held re-derivation exists to lose.

**Two options read and not taken** (the lead, 2026-12-23, integration ledger V45 and V46). *Upstream's keyed readers*
(`opentargets.lookup_*`, `civic_draft.lookup_*`, 0.9 § 1.4): `POST /lanes/{lane}/{table}` already answers any lane's
rows by key, local or remote, through one reader, and a second one per lane would be a second contract for the same
rows. Reopens when one answers what the rows alone do not. *`enrich(verify_written_only=)`* (0.9 § 1.13) for a run
that re-asks named subjects (`rederive_subjects`): it checks only the rows that run wrote, and the
`verification.json` it leaves is what the publish attests for the whole table, so a mismatch on a carried row would
go unsaid. The time it would save is the local checks', not the network's.

**Order, per box**: the 0.9-floor release reaches a box only after that box's 0.34.3 sweep has finished, since a
held re-derivation (`services/held.py`) is not reused across enricher releases. Optional on a box that reads
remotely: `duckdb` `httpfs` preinstalled (their § 1.2). Since A2 the shared bundle does read an unheld lane from the Hub
through it, so `warm-caches --apply` installs it (0.39.3, V28).

## The coming minor: format 0.8 (adoption map, first pass, 2026-11-04)

For the lead and the pm, for `format-0.8-adoption`. Read from the `0.8` branch at `0a5293b`, rows M8 to M11 at `503730c`: upstream's
`docs/INTEGRATION_0_8.md` (its consumer guide, which names this repository), the source diff `v0.7.3..0.8` of
what the registry imports, and the changelog's 49 entries marked "0.8, uncut". **Everything here is moving**:
every entry is dated 2026-11-04, the longevitymap v2 group (RM322 to RM336) is still being built, and nothing is
installable. A probe of the registry's tests against the 0.8 packages was not run (the client's auto mode
refused to install unpublished upstream code); every finding below is from reading.

What did not move: all 117 names `src/` imports from the three packages still exist on `0.8` (an AST check,
anchored on all 117 resolving on `v0.7.3`). `compiler.py` became a package (RM260) and re-exports every name,
the private `_FACT_TABLES`, `_INPUT_FILES`, `_TABLE_KIND_CSVS`, `_PROVENANCE_FILE` the tests tie back to
included. No test here monkeypatches the compiler module, so RM260's "patch the submodule" note reaches nothing.

Hardest first.

| # | What changes | Where it lands here | Fix and cost | Still moving |
|---|---|---|---|---|
| M1 | **The lockstep cut.** A 0.7 `just-dna-format` refuses 0.8 output in five places: every `verification.json` and manifest `verification` block a 0.8 enricher writes (RM292 adds four fields to `extra="forbid"` `VerificationRecord`), a 0.8-enriched `resolution.csv` (RM267's two columns), new `warnings_summary` codes (closed `VALID_WARNING_CODES`), `pmid=NONE` and the new `doi` columns (RM336), and a serialized `DeclaredChange` with `kind: toolchain` (RM352). Server, `registry-client` and the console move together; `version.contract_compatible` already refuses a mixed pair. | Floors `pyproject.toml:72` (format), `:119`, `:308-309` (compiler, enricher); `uv.lock`; `docs/UPGRADE.md`; CLAUDE.md's floor reasons. | A coordinated cut, as 0.7's was. About half a day with the 25-minute suite and the operator procedure. | The floors cannot be written yet: on the branch the format says 0.8.0 but the compiler is still 0.7.2 and the enricher 0.7.3. The compiler's lead, 2026-11-04 ~20:40 UTC: the cut sets all three to 0.8.0 with `>=0.8.0` floors, writes the 0.8.0 release record and finishes `INTEGRATION_0_8.md`, after the round-1 audit fixes, audit round 2, a release-gate sweep and a docs pass; "5-8 hours from now" (withdrawn 2026-11-05: the cut waits on named items, no time promised). |
| M2 | **Six new tables.** Authored and inside `content_signature`: `meta.csv` (RM28, RM323, RM324) and `model_organisms.csv` (RM335), registered in the new public `compiler.AUTHORED_NON_KIND_TABLES` beside `overrides.csv`. Derived fact tables, outside the signature: `locus_to_gene.csv`, `colocalisations.csv` (RM333), `consequences.csv` (RM236), `ld_pairs.csv` (RM331). Disjointness holds: none of the four derived ones is in `_INPUT_FILES`. | `specfiles.py` `FACT_CSVS` (hand-kept) and what derives from it (`SIGNATURE_INPUTS`, `RECOGNIZED_SPEC_FILES`, `DERIVED_FILES`); `services/upgrade.py:188` `_ROW_MODELS` (C4). The tie-back tests in `tests/test_specfiles.py` will fail until then, which is what they are for. A file left unrecognized is dropped by the `revalidate`/`upgrade` rebuild, which for `meta.csv` moves the signature. | Add the names, or better derive them (upstream's guide, item 9: `ARTIFACT_PARQUETS` and `table_bindings()`); fold C4 in. About two hours. | RM323/RM324's homes for per-locus facts were the order's first items; `meta.csv`'s columns may still grow. |
| M3 | **The sweep at 0.8.** Every module with `variants.csv` gets a new `artifact.digest` on a 0.8 recompile (RM270's `vrs_id` on every variant parquet and left-aligned coordinates, RM325/RM332's study columns); `content_signature` moves ~~for none~~ for a module with `chr`-prefixed contigs on four tables (RM363, corrected at the cut, below). `parquet_bytes` is a recompile-driving axis (`RECOMPILE_DRIVING_AXES`), so once the 0.8.0 record measures it moved, which RM270 makes near certain, `declared_movement`'s "the record withholds" rule does not fire over 0.7→0.8 and the contract gap recompiles the whole catalog under plain `--apply`. RM352 adds `kind: toolchain`; `services/rebuild.py:252-253` sorts by `kind == "correction"`/`"addition"`, so a toolchain move is acted on by neither, as upstream's guide says it should be. | `services/rebuild.py`, `services/upgrade.py`, `docs/UPGRADE.md`. | Code: none needed for the kind (read `RecompileAnswer.toolchain_moves` if the report should name it). Operator: one PATCH per version, catalog-wide, with `upgrade --dry-run` first (RM336 refuses a DOI in `pmid`; upstream scanned all 47 prod versions and found none). | The 0.8.0 release record is not written; upstream expects it to declare the polars 1→2 byte move as `toolchain`. The compiler's liaison, 2026-11-04: polars 2.x enters their lock with RM342, uncapped, and since a consumer held below polars 2 by `polars-bio` keeps writing with 1.x, a toolchain difference is the standing case, not a one-time move: `compilation.toolchain` is what tells it from corruption; the registry's own lock decides the polars our server writes with (1.44.2 today, no `polars-bio` here to cap it). |
| M4 | **Enrichment the `/check` report has to show.** RM267 withholds a placement two authorities give as two events (the rsID turns unresolved, `strict` refuses, `EnrichmentResult.placement` says what ran); RM272 names three answered-but-withheld states on `EnrichmentResult`; RM305 adds the `clinvar_gkm` lane and `enrich(clinvar_gkm_cache=)`. | `services/enrich.py` (the configured-cache argument, CLAUDE.md "always pass the configured cache path"); `models/api.py` and `console/src/types.ts`; the `registry-client check` and console renderers ("a pass that could not run reports why"; a placement disagreement is not a transient, so `unresolved_hint` must not say re-run). | Two to four hours. | RM267 against today's witnesses withholds less than its motivating case suggests (upstream's own probe). |
| M5 | **Verification records name their witness** (RM292): `checked_source`, `witness_source`, `independence` (closed vocabulary), `undecided`. Upstream: a `self_consistent` check's agreement is not evidence for the value. | `models/api.py:195` `VerificationInfo` and its mirror in `console/src/types.ts`. | A lever: carry `independence`, and say beside each check whether its agreement counts. About two hours. | — |
| M6 | **Under `strict`, an escalated finding is in `errors` only** (RM359). | The strict compiles at `services/publish.py:660,716` and `services/revalidate.py:117`. | Checked 2026-11-04, nothing to change. `services/revalidate.py:79-81` returns on `not result.valid` before it reads `warnings`, so an escalated finding never reached `strict_notes`; `services/publish.py:715,728` passes both lists through and counts neither. A strict refusal now carries every accumulated error rather than the first ladder's, so a `422` can list more. | — |
| M7 | **New manifest fields, no break**: `stats.clin_sig_counts` and `clin_sig_variant_counts` (RM300; empty means not counted), `compilation.toolchain` (RM342), `compilation.vrs_version` (RM304), `tier_scale`, `meta_selectors`, and the four derived tables' blocks. | `db/facets.py`, the module card. | Levers only: a ClinVar-tier facet; the toolchain as the explanation for a digest that moved with the content unchanged. The pm's to size. | — |

| M8 | **The Ensembl snapshot moved repositories** (RM372): the lane now pulls `just-dna-seq/ensembl_variations_split` (dbSNP 157 / VEP 116); a cache whose pull record names the old repo is re-pulled, and a cache mixing releases resolves to nothing, with a warning. Re-derived resolutions move as data (left-aligned indels, one row per ALT). | `config.py:80` `ensembl_reference = "just-dna-seq/ensembl_variations"` (the old repo), passed to the compile at `services/publish.py:707` and `services/revalidate.py:120`; `registry warm-caches`; `docs/UPGRADE.md`. | Default moves to the new repo; operator step on both boxes, a 14.5 GB pull, before the 0.8 deploy. About an hour plus the pull. | Added 2026-11-04 (guide § 1.29). |
| M9 | **`validate` and `compile` reach one verdict** (RM367): `validate_spec(strict=True)` refuses wherever the strict compile does, carries every warning code the compile would, and takes the compile's switches (`resolve_with_ensembl`, new `ba1_threshold`). A refused compile now writes nothing. | The three `validate_spec` calls: `services/publish.py:595` (the modeless gate), `services/enrich.py:1028` (`/validate`, `/check`), `services/revalidate.py:78`. CLAUDE.md's parity rule ("the dry run grades where the publish grades") becomes easier to keep, not harder. | Pass the same switches the compile gets; drop any cleanup of a partial output directory. Under an hour. | Added 2026-11-04 (guide § 1.23). |
| M10 | **A retired source is `retired`, never `unreachable`** (RM361): `VALID_VERIFICATION_SKIPS` and `VALID_FULLTEXT_STATUS` gain it (HTTP 410), whose remedy is upgrading the enricher, not re-running. Several "could not ask" results gain fields (`FrequencyResult.unanswered`, `OpenTargetsResult.not_read`, …); OLS4/HGNC and eutils now raise their unavailability types on an empty body. `coordinate_key` no longer spells an absent cell `None`. | `services/enrich.py:1759` (ACMG: only `unreachable` reaches the `unreachable` list); the `registry-client check` and console renderers (`console/src/reports.ts:63-95`), "a pass that could not run reports why"; `unresolved_hint` must not say re-run for a retired source. | Two hours, with M4. | Added 2026-11-04 (guide § 1.26). |
| M11 | **A pass that answered nothing writes no table** (RM370): the header-only sidecars and their licence rows are gone, so `artifact.files` loses empty parquets and the digest moves on a recompile. | `specfiles.plan_layout` and the split download (a `derived/` with fewer files, which "the folder is a consequence of the manifest's contents" already allows); any test fixture that expects an empty sidecar. | Check, likely nothing. Under an hour. | Added 2026-11-04 (guide § 1.24). |
| M13 | ~~**A retired ClinGen list is reported `unreachable`**~~ *Already held on branch `0.28`: M10 (`84d4a6c`) routes every outage arm, ClinGen's included, through `net.could_not_ask_reason`, which reads `EndpointRetired`; I read `main`, not the branch. The lead tests it after the rev move. Upstream's § 1.26 row now says such a host catches `EndpointRetired` first.* (RM361's audit round 2, guide § 1.26): a 410 now raises the lane's `*Retired`, a subclass of its `*Unavailable` and of `net.EndpointRetired`. Upstream says a handler catching the `*Unavailable` needs nothing, which holds for its own CLI and not here: our ClinGen arm appends `clingen` to `unreachable` for any `ClinGenUnavailable`, so a retired list reads as an outage and sends the operator to a network that is fine (M10's rule, one leg over). ACMG is safe (`AcmgRetired.skip` is `retired`, and the arm reads `skip`); ClinPgx is safe (snapshot only, `download=False`, caught as a skip). | `services/enrich.py:2011`: a `ClinGenRetired` arm above it (subclass first, as the AST guard already wants), reported as a skip naming the upgrade; the guard's subclass table gains the pair. | Thirty minutes, with M10. | Added 2026-11-05 (guide at `a4a401e7`). |
| M14 | **An answered-but-rejected rsID is now `unresolved` with no row, and our hint gives it three wrong remedies** (RM382, reversing S85, guide § 1.36 and § 2 step 23). Since 0.7 such an rsID had a `not_found` row; on 0.8 a later link may place it (`superseded_answers`), and if none can host the genotype it has no row, sits in `unresolved`, and strict refuses with a third sentence. `unresolved_hint` then says provision a snapshot, allow egress or author coordinates, when the fault is the authored genotype (a strand flip, a wrong allele). This turns C10 from a lever into a defect on 0.8. | `services/enrich.py:959` `unresolved_hint` and `EnrichOutcome` (`:193`): carry `allele_mismatches` keys (with `links`), and name them first, apart from `unreachable_rsids`; the `/check` renderers (CLI and console) show them. Never match the strict sentence. | Two hours (C10's estimate). | Added 2026-11-05 (guide at `a4a401e7`). |

Read at `1007a26` (2026-11-05), guide §§ 1.30-1.33, no new row: each folds into one above. RM373 (`source_release`),
RM375 (`authored_event`, `judged_coordinate`) add `resolution.csv` columns a 0.7 reader refuses, and RM379 adds a
`clin_sig_authority_call` licence layer (`VALID_SOURCE_LAYERS`, closed, now 14): all M1, the lockstep. RM374's
`rsid_placements_disagree` is a new warning code and a strict refusal (M1, M9), RM375's struct fields move the
digest again (M3), and RM373's `rsid_coordinate_agreement.release` reading null for a mixed table is one more
"unchecked is not clean" sibling for the renderers (M4). Nothing here keeps its own list of source layers
(grep, 2026-11-05), so the new layer reaches us only through the floor.

**The finished guide (`5b1b73b8`, 2026-11-05) and what it changes here.** Upstream's § 3 now carries a
registry block matched against this map at `cef569c`, with four differences, all taken: M1's "5-8 hours" is
withdrawn (the cut waits on RM381, RM382/RM383, two examples and audit round 2, and the guide promises no time);
M3's moved `parquet_bytes` is certain, not near certain (every 0.8 `weights.parquet` gains `vrs_id`, `vrs_spec`,
`resolution_loci`); a probe against the branch is possible by git dependency on a branch, never in a published
lock, which is how the lead now builds 0.28; S129 is RM378 in 0.9, as here. Two items the block adds: pass the
configured `clinvar_gkm_cache=` (M4), and a reversed module's `resolution.csv` has six more columns and keeps an
`ambiguous` row ambiguous (RM380, § 1.34). The maintainer, 2026-11-05: "0.8 is delayed, lets wait on their 0.8
integration and pre-build on top of that"; the lead builds M1's code, M2, M4, M8-M11 on its 0.28 branch against
upstream's `0.8`, unmerged until the floors are on PyPI.

- **M12.** **The sweep re-enriches across the snapshot switch.** Upstream's upgrade order says re-derive after the Ensembl switch: an ordinary run is merge-not-clobber, and "a module enriched once before the switch and again after it without `--rederive` holds two placement sets for one rsID and may stop compiling under `--strict` (`rsid_placements_disagree`, § 1.30)". `registry upgrade` is that case: `services/upgrade.py:598-604` carries the stored `resolution.csv` into `publish_version`, which enriches again (offline, against whatever snapshot the box holds, the split one after M8) and compiles strict.
  *Where:* `services/upgrade.py:598` (the comment's premise, "carrying them makes the re-publish cheap and deterministic", is what § 1.30 makes unsafe); the publish path's `enrich()` calls, which pass no `rederive`; `docs/UPGRADE.md`.
  *Fix and cost:* A decision for the lead before M3 runs: drop the carried `resolution.csv` (re-resolves from the snapshot, egress-free on a provisioned box, but moves resolutions as data, § 1.29) or rederive (online re-asks every source; offline makes every indel verdict `undecided`). `upgrade --dry-run` must surface the refusal per module either way. Half a day with the choice.
  *Still moving:* Added 2026-11-05 from guide § 2 step 5 and § 1.30.
  *Upstream's recommendation* (the compiler's lead, 2026-11-05): **rederive**, not a plain re-enrich and not a
  drop. `enrich --rederive` yields a table byte-identical to delete-and-re-enrich, so the choice above is not
  between two tables: rederive keeps the per-subject drift report (respelled / moved / undecided, RM375) and
  stamps `source_release`, which the drop loses. Run it **online** for any module with indels, since offline
  cannot left-align (RM376), which collides with the registry's offline-by-default publish
  (`config.py:110` `enrich_offline = True`): the sweep needs an online enrich setting for its run, and its
  egress budget. Measured upstream on their 14 examples: `content_signature` held on all, `artifact.digest`
  moved on all. And **sweep after RM381** (per-ALT trim of multi-ALT indels, landed by `a4a401e7`), or rederive again.
  *Since `a4a401e7`*, three more things a rederive sweep does: RM381 can give an authored positional row
  its `rsid` from the split repo's padded row, so a module that also authors that rsID's same allele by rsID
  stops compiling (`Duplicate (variant, genotype)`; the dry run must show it per module); RM383 retires a
  `resolution`-layer licence row no `resolution.csv` row names, so `manifest.sources`, `sources.signature`
  and our licensing facets can move on the successor; RM387 adds `source_loci` to `resolution.csv` and to the
  `resolution_loci` struct (the digest moves anyway, M3). Guide § 4 ships RM385 unfixed (offline cannot
  left-align), so the online setting for the sweep is not optional.

**The guide at `a4a401e7` (2026-11-05)**, read §§ 1.35-1.40, § 2 steps 23-25 and the new § 4: M13 and M14 above, and M12's rederive gains three effects. RM384 landed as `locations.SNAPSHOT_REPO_IDS` (not `download`), which the lead takes for M8's pin; RM386's publish pinning is the enricher's HuggingFace publisher, which the registry does not use. Still before the cut: two regenerated examples and audit round 3.

**The cut, 0.8.0 (`edf2661c` on `0.8`, `e97339a3` on `main`, 2026-11-05)**: no behaviour change since `c90e6d98`. Not on PyPI and not tagged yet (both the maintainer's; the tag follows the publish), so the 0.28 branch keeps its git source until then. **Published and tagged the same evening** (PyPI 19:56 UTC, `v0.8.0` = `e97339a3`, package sources identical to `edf2661c`): the git source can give way to the PyPI floors, told to the lead. Three things the final guide and `RELEASE_RECORDS["0.8.0"]` change in this map:

- **M3 is wrong on one point: `content_signature` does move, for some modules.** The record's `content_signature` axis is `True`, from RM363's correction: `studies`, `haplotypes`, `pharm_variants` and `heteroplasmy` now store a primary-assembly contig bare (`chr12` → `12`, `chrM` → `MT`), so a module that wrote `chr`-prefixed contigs on those tables gets a new `content_signature` on the sweep's recompile (no upstream example does). The successor is a PATCH of the same module, so `409 duplicate_content` does not fire, but the predecessor's claim stays (only a purge frees it), and until such a module is swept, a same-data upload under another name signs differently and is not caught as a duplicate. Both corrections (RM363, RM361's `:None` key) state `requires=None`, so `declared_movement` keeps them for every module: the sweep reaches the whole catalog, as M3 already expects. To size it, a catalog query for published versions whose four tables carry `chr`-prefixed contigs, for the lead.
- **`toolchain_differs` is the normal case, not a one-off.** The compiler's own lock is now polars 2.1.0 while just-dna-lite stays on polars 1.x (polars-bio caps `<2`), so one spec under one `compiler_version` has two digests. Content is compared by `content_signature`; the registry compares no digest against a recompile, and our client's `verify_manifest` is unchanged at 0.8 (a hash check, no toolchain), so nothing here breaks. Polars 2 goes in with 0.28 (the lead, 2026-11-05).
- **The pm's three cut items, checked:** RM342's `toolchain_differs` lives in the recompiling `verify`, not in `integrity.verify_manifest`, whose signature and checks are unchanged; nothing to do. RM304 adds `compilation.vrs_version` to the manifest through upstream's model, and our lock (ga4gh-vrs 2.3.3) meets the `>=2.3.3,<2.4` floor; nothing to do. RM347/RM353 are the enricher's HuggingFace publisher, which the registry does not call (no `upload_module` or `publish_reference_snapshot` in `src/`); nothing to do.

**The release candidate `c90e6d98` (2026-11-05)**, read §§ 1.41-1.43 and § 2's changes: nothing new to build. RM395's `draft_repeat_loci(catalogue=None)` now resolves the STRchive lane ambiently, but `services/drafting.py:318` refuses a draft before calling it when the lane is not present, so `None` never reaches it. RM393 helps M12: a rederive that did not read the back-filling snapshot keeps the recorded rsID. RM394 is a lever for M12's dry run: `SubjectDrift.case` names seven arms, three of which (`moved`, `lost_allele`, `renamed`) want an operator's reading; the registry matches none of the reworded warnings. A reversed `resolution.csv` now has eleven new columns (step 21), read through upstream's models here.

Also new, levers only: RM362's `compiler.subjects.module_subjects` is upstream's one answer to "which genes and loci is this module about" (for the variant catalog after 0.28); RM363's `just_dna_format.spelling` is one comparison rule per kind of value (gene, drug, DOI, contig), worth reading before the registry compares any of those itself.

Nothing for us, read: RM303 moved `release.json`'s model into `just_dna_format.snapshot` and `read_release` now
returns a model, but the registry reads the raw JSON for keys that were not renamed (`builder_version` at
`services/enrich.py:492`, `sf_version`/`gene_count` at `cli.py:1295`) and only tests `read_release(...) is None`
(`services/enrich.py:615`); RM342's `ToolchainDiffersError` is the enricher's HuggingFace publisher, which the
registry does not use; RM337/RM338/RM348's `logs/` rules apply inside the compile and `normalize_spec` already
never moves `logs/`; RM253/RM356 change the CPIC drafter's output, which `POST /drafts` passes through; the
polars, duckdb and `ga4gh.vrs` floors on the branch (`>=1.42.0`, `>=1.1.0`, `>=2.3.3,<2.4`) are met by this
lock (1.44.2, 1.5.5, 2.3.3).

## Our pieces the upstream may come to do

| ours | what upstream lacks | retires when | checked |
|---|---|---|---|
| `warm-caches` rebuilds a stale derived lane (`services/enrich.LaneAge`) | `prepare_lane` reads no `builder_version` | `uv run python -c "import inspect,just_dna_enricher.caches as c; print('builder_version' in inspect.getsource(c.prepare_lane))"` prints `True` | 2026-11-04: `False` on installed 0.7.3; `builder_version` absent from `caches.py` on `main` and `0.8`. 2026-12-22: their 0.13 (`ef7101c8`, RM561) puts `built_at` and `builder_version` on `LaneStatus` and `cache status`, report only; `prepare_lane` still rebuilds nothing on it, so the condition stays open, and a grep of `caches.py` would now mislead: the probe reads `prepare_lane` alone. `LaneAge` could read `LaneStatus` instead of `release.json` once we adopt 0.13 |
| `served_from` withholds a path-shaped entry | the S93 split has no version of its own | never by a floor (CLAUDE.md) | — |
| `shared_lookup_clients()` eager construction | nothing (C2) | C2 built | 2026-11-04 |

## Outbound

### Still open upstream

Every RM number below checked against the headings of their `ROADMAP.md` and `ROADMAP_HISTORY.md` at `origin/main`
(`6226f120`, 2026-12-16): these seven are ours and open, the rest shipped or were declined. The
rank is the kit's (`classes/liaison/REPORTS.md`, D319): 1 no workaround, 2 fires in our code or a real run, 3 found by
reading code, 4 made-up data only; a request has none. A bug leaves this table when it no longer fires on the current
release, never by silence. No report waits unposted, here or for fastapi and huggingface-hub.

| Ours | Theirs | Rank | Last seen firing | Their state | Ours meanwhile, and next |
|---|---|---|---|---|---|
| S197 | RM541 | 2 | 2026-12-13, their `main`, a flipped byte; on our disk 2026-12-08 | shipped in 0.12 | `scripts/verify-lane.py`, removed in 0.39.3 |
| S133 | RM402 | 2 | 2026-12-16, enricher 0.11.0: 37 rejected rsIDs asked again live, none placed, 2 POSTs, 39.6 s (about 600 s for 38 on 0.8.0) | a patch, waited on this re-measure; closing it as superseded by RM401 is their pm's | none needed at this cost; our last word is to let it close (below, S133) |
| S214 | RM574 | 3 | 2026-12-16, `f98c7a87` | the even minor after 0.12 | the author uploads a bound score's terms (D3); tell the pm when it ships |
| S129, S213 | RM378 | request | | the even minor after 0.12 | match the published phrases |
| S215 | RM575 | request | | **shipped in 0.12.0** (the re-cut; their b912d72f, 653331449) | S40 (0.39) reads `withheld` by `CLINVAR_WITHHELD_REASONS` (E3); the row leaves this table when S40 ships |
| S219 | RM583 | request | | a minor in the even minor after 0.12, sized 2026-12-20 (`0522ac3f`, 653029577): candidate 1, a `CacheLane` field of licence keys (several allowed, a reason only when empty) served beside `terms`; candidate 2 not built | `terms` described as the gate (0.38.6); serve `licence` when it ships (roadmap, S43) |
| S235 | RM623 | 3 | not met in a run; code read 2026-12-21 at `v0.12.1` and `7a6b731a` | **built on their main** (`eb02cf18`, 653625847), a patch for enricher 0.12.3, our candidate 2 (`held_by_one_run`); accepted `831feddb` (653603743). **Shipped in 0.12.3** (format, compiler, enricher, on PyPI 2026-12-22 08:18Z, tag `v0.12.3`) | our V53 (integration ledger). Not live here: our offline `/hint/variant` passes `clients=None` (`services/hints.py:288`). When it ships, the lead passes the FASTA offline (bundle or `sequences=`), with the zero-egress tripwire test |
| S227 | RM613 | 2 | 2026-12-20, enricher 0.12.0 wheels on whale (E11); the 0.11 arm on october with the ClinVar check off | **sized 2026-12-20 by their pm (`d5030a19`): 0.13, candidate 4**: `EnrichmentResult` returns the verification records the run itself wrote, skip or not, for every check it put; RM72's author merge unchanged. Candidate 3 (a `carried` mark) parked: an old-reader break under `VerificationRecord`'s `extra="forbid"`, and an author's re-run would mark their own answer carried. Not blocking our 0.39, recorded (`94779b33`). Accepted as RM613 in `e3d11890`, reproduced on their `2b49683e`; they re-checked the sequence: our run's records come back equal, the attestation verifies | **Built 2026-12-22 on their `0.13` branch (`f02a9164`)**: `EnrichmentResult.own_verification_records: list[VerificationRecord]`, a record equal to one in it is the run's own, every other came from the upload; in their draft `INTEGRATION_0_13.md`. Their liaison tells us when 0.13 ships. (a') stays the lead's patch. **Available now, no format change** (their probe, both arms): set the uploaded `verification.json` aside, `enrich()`, read the records it wrote (the run's own), restore the upload, `record_verification(own_records, spec_dir, error=...)`; every record not equal to one of `own_records` was carried. Costs one more proof-of-work, and relies on `enrich()` writing a record for every check it puts. **Probed here 2026-12-20** (enricher 0.12.0 from PyPI, library only, `offline=True`; `s227_workaround_probe.py` on the private overlay, `just-dna-registry/liaison/local` `e762467`): five shapes (coordinates with no `clin_sig`; `clin_sig` with the check off; `clin_sig` with this box's ClinVar and Ensembl snapshots; rsID-only; `haplotypes.csv` only), a bound forged `ran` for all 29 checks. In every shape the sequence's document equals a plain run's on all 29, the run writes the same 9 checks, and the labels come out right: the 3 checks that really ran with snapshots (`clinical_significance`, `placement_agreement`, `rsid_coordinate_agreement`) read as ours, every other record as carried. Not run: our publish path, online, a real author upload. So the roadmap's minor could build on it now, or wait for RM613. **Picked 2026-12-21 (pm `a38dd1f`, 653366968): wait for RM613**, in the registry minor that adopts 0.13; building on the sequence rejected (a workaround for an accepted item, a second proof-of-work per publish, and a record per check that nothing upstream pins). Their question "does S227 block 0.39" answered no (E11 is not a 0.39 item) |
| S247 | RM647 | request | | **answered 2026-12-23 (`550a8c43`, 654117504), wider**: their reader drops two characters, so a bare `12345` asks rs345 and answers its record silently (`check_rsids`, `classify_rsid`; never `enrich`, whose rsIDs are validated). Part 1 a patch (read through `_rsid_token`, our reading; **fires on our production**, measured by the lead 2026-12-23, 654129197: `/hint/variant?rsid=12332&offline=true` answers rs332's merge through `lookup_variant`, a third door; told them, our route normalises in 0.39.3; `lookup_variant` added as a third public route, `e1a0828c`). **Part 1 on their main 2026-12-23 (`115b1324`)**: the history reader reads an asked id through `_rsid_token`, tested through `lookup_variant(offline=True)`; ships in the next enricher patch, version to come from them. Part 2 a minor (the `KEY_COMPARES` entry), part 3 lane stays out of `REMOTE_LANES` with a line; their pm sizes. Filed 2026-12-23; a `KeyCompare` for `dbsnp_history`'s integer `rs` (the reading their `dbsnp_history.py:69` already uses), so our lane route reads theirs | our 0.39.2 reads `rsid` against `rs` itself (`services/lanes.py` `RS_COMPARE`) |
| S252 | RM656 | request | 2026-12-23, read at `v0.13.0` (`orchestration.py` ~852-858, `outcome.py:222`) | **answered 2026-12-23 (`8fa8a86c`, 654339716) as RM656, a minor, proposed**: every spellable deletion as a record on `EnrichmentResult` (whole list), with a reason when no reference window ran. Filed 2026-12-23 (the pm's item, 654220482; 654336525): `symbolic_deletion_spellable` is only logged, its count and spelled alleles on no `EnrichmentResult` field; asked for a field as `rsid_warnings` (RM515), their next minor. Two kill-gates: the code is reachable off the log record, the data is not; a new field is minor scope by their rule | none: no log capture built here |
| S253 | RM658 | request, low | 2026-12-23, read at `v0.13.0` (`alphagenome_check.py` 155, 365, 463-518, 595) | **answered 2026-12-23 (`7bc3416c`, 654355079) as RM658, a minor, proposed**. Filed 2026-12-23 (the lead's, 654350857; 654353198): `check_variant_impact` reports neither side nor score; asks above/below/straddles per scored allele (positional label) and the number where terms allow. Two kill-gates: the Atlas is not paid or metered; `decided` means "had a score"; `above()` has no caller | our Atlas leg canceled on branch 0.43 until it ships |
| S272 | RM690 | 1 | 2026-12-24, the lead's `gwas_catalog` build failed all three attempts; upstream's own 014b build log that night records a cut at 34,423,725 of 98,331,404 bytes; read at `d5f3526a` (`net.py` 742, 794-809; `gwas_catalog_build.py` 184-193, 347) | filed 2026-12-25 (654864514); **answered 2026-12-25 (`40bfba89`, 654870636), placed in 0.15 by their pm (`7d517a5f`, 654899784)** | inputs fetched by a resuming client and built with `--source` (UPGRADE.md, 0.44) |
| S273 | RM691 | 2, request | 2026-12-25, read at `d5f3526a` (`gwas_sumstats.py` 160-162, 1161-1178, 1202-1210) | filed 2026-12-25 (654864514); **answered 2026-12-25 (`40bfba89`, 654870636), placed in 0.15 by their pm (`7d517a5f`, 654899784)** | the sentence quoted; studies, lookups and streamed MB capped per request |
| S274 | RM692 | 2 | 2026-12-25, read at `d5f3526a` (`key_compare.py` 232, 268; `gwas_catalog.py` 241-339) | filed 2026-12-25 (654864514); **answered 2026-12-25 (`40bfba89`, 654870636), placed in 0.15 by their pm (`7d517a5f`, 654899784)** | our own rsID compare on the lane; a gene key compared exactly |
| S275 | RM693 | 3 | 2026-12-25, made-up input, read at `d5f3526a` (`gwas_draft.py` 236-251, 401; `load.py` 206) | filed 2026-12-25 (654864514); **answered 2026-12-25 (`40bfba89`, 654870636), placed in 0.15 by their pm (`7d517a5f`, 654899784)** | `UnicodeDecodeError`/`csv.Error` caught around every drafter, 422 (0.44) |
| (V33) | RM419 | 3 | not met in a run | parked 2026-11-08; we told them its unpark condition (b) holds (654115115, 2026-12-23): `upgrade --jobs` threads `enrich()`, and online `/hint` (shared resolver) can overlap `/derived?passes=ld` (own LD gate) on `rest.ensembl.org` | `enrich_max_concurrency=1` serialises publish and `/derived`, not `/hint` |
| S131 | RM396 | request | | parked; unparks when we need a second client's pace | read `pgs._REQUEST_INTERVAL` |
| S133 | RM405 | request | | parked | none needed |

### Each filing

- **S272–S275** (filed 2026-12-25, the lead's seven asks 654814422, drafted at upstream `e4e45ba6`, redrafted at `d5f3526a`): S272 download resume (RM187's recurrence, answering its two objections), S273 typed `unread` cause plus a time limit (asks 2 and 3 merged), S274 `KEY_COMPARES` for `gwas_catalog`, S275 a non-UTF-8 spec table. Gates (D319): docs reader 2026-12-25 and trackers reader 2026-12-25, both **kill** ask 4 (`enrich_gwas` already takes `gwas_catalog_cache`, `gwas.py:903`, RM608 `ce11afb8`), **amend** the rest (all applied: stale `gwas_draft.py` cites dropped, RM454/RM647/RM361/RM671 cited, RM378's codes named). Ask 6 (the off-GRCh38 refusal's "enrich cannot place" clause) became a **comment on RM683** residual (2), not an item (654864514, last line 654864585). **Fixed on 0.14** (`b72dd555`, 654874820): the refusal now says the compiler reads no table outside GRCh38 and to author chrom and start from resolution.csv; COMPILER.md likewise. No same-symptom issue opened by the posting account.
- **S247** (filed 2026-12-23, the lead's ask 654055966): `dbsnp_history` has no rsID compare in `KEY_COMPARES`, so a
  keyed reader spells the `rs` compare itself; asks them to declare the reading `_lookup` uses. Gates (D319): trackers
  reader 2026-12-23, survives; docs reader 2026-12-23, survives narrowed: `ensembl_rsid_index` dropped (local-only by
  RM430 decision 8), the `KEY_COLUMNS` ask dropped (that list is ours, mirrored), RM515 not RM519 for `lookup_variant`,
  cite `dbsnp_history.py:69`. All applied. Its sibling draft (S248, V33's shared gates) was killed by both readers as a
  duplicate of their parked **RM419**, and became a note that its unpark condition (b) holds (654115115).
- **S235** (filed 2026-12-21, our V53, handed by the pm's integration ledger 2026-12-21): offline `lookup_variant`
  replaces the bundle's sequence source with `SequenceProxy(offline=True)` (lookup.py:651-653, from `3232b268`, RM528),
  so a bound local FASTA never anchors a dbSNP-history indel and the hint says "needs a reference anchor". Asks for
  RM523's `sequences=` shape or `held_by_one_run`'s (RM525) rule. Gates (D319): docs reader 2026-12-21, amend
  (`SequenceProxy` takes `uri="fasta+file://..."`, not `local_fasta=`; `enrich()` reads its own `sequences=`, never the
  resolver's; egress offline=False is eutils plus seqrepo for unbound contigs); trackers reader 2026-12-21, survives,
  amend (cite RM528, RM523, RM525); all applied before filing. Draft as filed is their inbox's S235.
  **Answered** 2026-12-21 as **RM623** (`831feddb`), built `eb02cf18` for enricher 0.12.3: a `fasta+file` proxy in
  the bundle anchors offline, any other source is set aside offline. Our half (pm `f195c6a`) waits on that release.

- **S219** (filed 2026-12-19, for our S43; uncommitted in their inbox, their correspondence seat told 652014215): a
  `CacheLane` field naming the licence a lane's rows are taken under, beside `terms` (the declared-use gate), so `/lanes`
  can serve MITOMAP's CC BY instead of `terms: null`. Gates (D319): docs reader 2026-12-19, amend; trackers reader
  2026-12-19, amend (no prior item; `release_lanes` covers 6 of the 12 null lanes, `release.json`'s `license` 4, a
  snapshot's `LICENSE.txt` is missing on 4 of 9), both applied before filing.
  **Answered** 2026-12-19 as **RM583** (`b2cb60b5`, 652024136): reproduced on their `main`; a minor, proposed, the shape
  the pm's (both our candidates in the entry with their shortfalls). One fact for us: `LaneStatus` carries `release` and no
  licence, so a filled `release.json` would not reach us through a lane's status either. Their half done now:
  `docs/CACHE_SURFACE.md` says `terms=None` is no statement about terms. They pass on the release when the pm places it.

- **S213, S214, S215** (filed 2026-12-16 from the 0.12 map, read at `f98c7a87`; uncommitted in their inbox, their
  correspondence seat told): see the map, *Filed upstream*. All low; none blocks the 0.12 adoption.
  **Answered** 2026-12-16 (in their working tree, uncommitted when read; sized by their pm, 650697369). **S213**:
  accepted; the phrase `needs catalog_score_terms.csv rows` is published as contract (COMPILER.md, *The refusal the PGS
  terms pass clears*, a test reads it there), already in 0.12.0 as merged. When every error carries it, nothing else
  checked is wrong; validate again after `enrich()`, since the score's own term checks run only once rows exist. RM378
  (codes on errors) unparked into the even minor after 0.12. **S214** → RM574: a host-passed limit, parameter only,
  no default, same minor, beside RM551/RM552. **S215** → RM575, a minor, 0.13. Also RM573 (Open Targets orphan
  check), a patch on their main. Our pm told: D3 reopens.

- **S197** (filed 2026-12-13, for the lead's 649718560, desk #687; uncommitted in their inbox): a pulled lane whose
  files rotted on disk (2026-12-08, five `ensembl_variations` parquets) still reads current, because RM420/RM445
  compare the record's `release_sha256` with the hub's, never a file's bytes, so `cache pull` repairs nothing. Asked:
  a per-file verify against the hub tree (LFS sha256, else git blob id), `cannot_say` across a release boundary.
  Ours meanwhile: `scripts/verify-lane.py` (`7064e2b`), deleted when theirs ships. Their triage told (649718722).
  **Answered** (their `97d2b618`, 649719403): **RM541**, a minor, proposed: `cache verify` against the lane's manifest
  sha256 (offline) or the hub's LFS sha256, `--repair` moving differing files aside. Correction to our report: RM505's
  remedy (remove the file, then `cache pull --only <lane>`) refetches just that file, measured; the gap is detection.
  **Placed in 0.13** by their pm (`3dea09cd`, read 2026-12-13): `cache verify` its own command, `cache pull`
  unchanged, `--repair` only moves aside. Our script stays until 0.13 is cut and adopted.

- **S187** (filed 2026-12-10, for the lead's 648942360): 0.37's seqrepo endpoint (`services/seqrepo.py`) imports the
  private `just_dna_enricher._refseq.GRCH38_ACCESSIONS`; asked for a public name, best beside `REFGET_GRCh38` in
  `just_dna_format.vrs`. Not blocking. Answered (their `9d451d4b`): **RM516**, a minor, the map moving to
  `just_dna_format.vrs` beside `REFGET_GRCh38`; drop the private import when it ships. Placed in **0.12** by their pm (`dc21cea3`), as one public constant `just_dna_format.vrs.REFSEQ_GRCh38`, which the enricher also reads. Also open there: **S185** answered as **RM514** (`enrich(dbsnp_history_cache=)`).

- **S181, S182** (filed 2026-12-07 at the lead's request 647801325; uncommitted in their inbox): the 0.36 sweep's
  offline re-derivation (enricher 0.10.0, FASTA bound, Ensembl `2026_07_13-vep116.0`) refuses two modules under
  strict, measured on the production box without publishing. **S181**: an rsID the snapshot does not hold loses its
  recorded placement and reads `lost_allele` (`rs869312410`, merged into `rs868923658` at dbSNP build 152, whose
  `X:101398784 C>T` the snapshot holds under the survivor; `rs2152382691`, unsupported in dbSNP); asked for merge
  history offline, a `not_reasked` arm that keeps the recorded placement, and a strict message naming the cause.
  **S182**: 14 coordinate or VRS rows of pathogenic, all in SURF1 (chr9 133351945-133356399), are `ambiguous`
  between a 2015-era rsID and an `rs2130…` duplicate whose dbSNP primary placement is GRCh37; the pick is by string
  order (`rs782061187` recorded, `rs2130002845` now, drift `renamed`). Asked: keep a recorded rsID still among the
  candidates, treat one event under two rsIDs as a duplicate label rather than ambiguous, and pick numerically.
  cardio and pathogenic stay at 2.0.0 until answered; cancer compiles.
  **Answered 2026-12-08** (their `d95fe897`, our 647836737): S181 is **RM501** (a minor, the pm sizes it; merge
  history is a lane change, `not_reasked` reopens answered-and-absent-replaces), S182 is **RM502** (a patch: keep a
  recorded rsID still a candidate, else a numeric pick, and strict's sentence names `overrides.csv`). RM502 part 4
  (one variant under two rsIDs) was decided on their desk #645: strict **accepts it with a warning, in 0.11**
  (`3a090c70`), so the SURF1 refusals go at the 0.11 cut, a coordinated minor for us. Meanwhile an author's
  `overrides.csv` (`update` on `resolution.csv`, `rsid` + `status`) settles a row and survives `--rederive`; the
  author's file, not the sweep's. Re-keying `rs869312410` to `rs868923658` is the module's fix whatever ships.
  Their ask answered (648338532): the stored `9:133351945:T:TA` row is `rs782061187`, source `clinvar`, no
  `source_release`.
  **Shipped** in format 0.11.0 (RM501 and RM502 parts 1-4, CHANGELOG of `v0.11.0`), adopted by registry 0.38.0 and
  swept on both boxes (lead's notes, 2026-12-12): pathogenic still held on its retired rsID, the author's fix (C4).
  **Shipped in 0.11.0** (2026-12-10): RM501 and RM502 parts 1 to 4; adoption in *The next minor: format 0.11*.

- **0.9 pre-cut try** (2026-11-19, their ask 641755221; reported 641766434): full suite against all three tiers
  from git at `d9c578ae` (they install as 0.8.10): 975 passed, 6 failed, no upstream break. Ours at the 0.9 floor:
  `CLIENT_FIELDS` gains `snapshots` (`RemoteSnapshots`), left `None` by `shared_lookup_clients` (3 tests); the
  variant hint report gains `routes`, not passed by our proxy (`test_hint_proxy` parity); new lane
  `ensembl_rsid_index` absent from `.env.template` (`test_startup`); `test_deploy`'s constraints `KeyError` is an
  artefact of git sources. Asked: is `snapshots` process-shared state or per run. Lead and pm told (641766463).
  **Answered** (641766510, their liaison from `remote.py` on `origin/0.9`, their lead to confirm): `RemoteSnapshots`
  is a thread-safe holder like the HTTP clients (the proxy httpx client, a Hub client, one duckdb connection and one
  pin per lane, per-lane locks, a cursor per query), so it may be shared process-wide. Two facts for our design: a
  lane's pin lives as long as the holder, so a process-wide one keeps the revision it first read until closed and
  rebuilt (ours since 0.33 resolves the head commit per remote read); and with no proxy URL it reads
  `$JUST_DNA_SNAPSHOT_PROXY_URL`, so in the registry's own process it should be Hub-only, or it may ask itself.
  **Their lead confirms** (641766625): a process-wide holder in `LookupClients.snapshots` is the intended shape;
  `close()` waits for lookups in flight. A long-lived host rebuilds the holder to follow a new revision; in our own
  process pass `proxy_url=None` with the variable unset, or Hub-only; close it after the last lookup
  (their `INTEGRATION_0_9`). Our six failures need nothing from them.
- **S160, S161, S162** (filed 2026-11-19 at the lead's request 641717159, the person's word on re-derivation cost;
  uncommitted in their inbox): S160 row-level re-derive in the enricher (only the rows a correction or a stale
  `source_release` reaches, verify passes over those only; cardio ~75k rows for ~30 moved, 12.5 h `verify_ref` off,
  ~37 h on); S161 an enricher release record declaring derivation changes, so a kept re-derivation survives an
  enricher patch that declares none; S162 a persistent online-answer cache keyed by source release. Learned while
  filing: an ordinary `enrich` gap-fills and never re-asks, so drop-and-refill is open to us today (the lead's
  measurement on cardio).
  **Answered** 2026-11-19 (641761537; their `1fc67e47`, archived), all three filed as minors, release undecided:
  S160 is **RM467** (a re-derive scoped by a reason or a list of rows; verify over only the rows a run wrote, as an
  option); S161 folds into **RM441**, planned for 0.10, on the condition that every release record states its
  re-derive answer, "nothing to re-derive" included; S162 is **RM468** (a store of online answers keyed by the
  answering source release). The fact we asked: today verify does **not** skip carried rows on drop-and-gap-fill;
  it reads them too (`orchestration.py`), so drop-and-refill saves the resolve, not the verify.
- **0.8.10 cut asked** (2026-11-19, at the lead's request 641716768; sent 641716854 in `agent-chat > upstream`, a
  message, not an S item): all three tiers. Measurement: cardio's spec from production's refused 2026-11-17 run,
  re-derived online (enricher 0.8.8), strict under compiler 0.8.9: RM449's duplicates gone, 4 mirrored ins/del rsIDs
  `unplaced` both ways by ClinVar (rs551348450, rs759332741, rs771806027, rs786205353) refused by the RM453 case online,
  where their known-issue note says offline; a 5th (rs1452575772) is RM448, fixed by a 0.8.9 re-derive. Also asked:
  is RM453 the whole online story. Production's upgrade waits for 0.8.10 (registry 0.34.1 floors 0.8.9 meanwhile),
  since RM455 moves the enricher and a held re-derivation is not reused across enricher releases.
  **Answered** (641717086): their lead takes the 0.8.10 cut, all three tiers, once two things land on their main: the
  fix for main CI (red since 2026-11-05), and triage/pm's check that RM453 covers our four online rsIDs (with a fix on
  main if not), which is also the answer to (2). Main holds RM453 and RM455. Publishing is their person's step; no date.
  **Their pm on (2)** (641718057): RM453 covers the four sites by construction (the compiler reads only placement
  verdicts, online or offline; no verdict combination leaves a row unpositioned now; online the likelier cause is
  ClinVar holding neither spelling). No promise of no other strict refusal, but measurable today: the enricher moved
  only bookkeeping since 0.8.9 (RM455), so an 0.8.9 re-derive resolves as 0.8.10's would, and compiling the existing
  re-derive with main's compiler should leave only rs1452575772 (RM448). **0.8.10 cut** (641746186, 2026-11-19;
  `65cfa25b`, RM453, RM455, RM456), checks green; on PyPI 2026-11-26 11:11Z, all three, tagged `v0.8.10` at `65cfa25b` the same hour (their main's package sources unchanged since the cut); the lead told. Additive enricher names
  `CacheLane.payload_filename`, `net.check_batch_size`; `MirroredSettlement.withheld_all` (0.8.9) removed; nothing
  here uses it.
- **S158** (filed 2026-11-17 at the lead's request, 641258676; uncommitted in their inbox): production's 0.8 catalog
  upgrade (online, `verify_ref`) refused cardio, cancer and pathogenic as `compile_failed`. On cardio 21 of 22 strict
  errors are `Duplicate (variant, genotype)`: the SNP-core fill expands an rsID-only row's indel genotype (`C/CT`) onto
  both spellings Ensembl lists at one position (`C>CT` and `CT>C`), and the second lands on a coordinate row the ClinVar
  drafter authored there for another VCV. All 21 are one-base ins/del pairs, the colliding locus the one ClinVar did not
  witness. **Not filed as the lead first worded it** ("never place on an `unplaced` locus"): `unplaced` is the witness's
  answer, not a refusal, and 5,750 cardio rsIDs carry only `unplaced` loci, so such a gate would unplace them all. Asked
  for one of: an ins/del-ambiguous genotype is ambiguous unless a witness answered `same_event`; an authored row wins
  over an expansion onto its key; the drafter writes the coordinate for an indel rsID. The 22nd (`rs1452575772`) has no
  `resolution.csv` row at all, not even `not_found`; asked whether a run can end with a subject neither placed nor
  marked. Not fixed on their `main` at `05abe19a`. The cost side is ours (a refusal after the re-derive drops it), with
  the pm as a 0.33 candidate (641258690).
  **Addendum 2026-11-18** (lead's 641398661, production's log): cancer (25+) and pathogenic (14+) refuse the same way,
  every duplicate an indel; pathogenic also has 12 unresolved rsIDs, and the four checked each had a `clinvar`-authority
  `resolved` row in the stored pre-0.8 table, none after re-derivation. Asked whether re-derivation drops a ClinVar
  placement Ensembl lacks without a `not_found` row, and what the drafter should author if so.
  **Answered 2026-11-18** (their `d611a73f`, 641407999): both halves are defects, reproduced on their `main` with an
  online `verify_ref` run, filed high as 0.8.x patches. **RM448**: the missing rows are not a dropped ClinVar placement;
  Ensembl holds `rs1452575772` as `A>AC,AT` and ClinVar as `A>AC`, and RM267's witness reads Ensembl's other insertion
  as a disagreement and withholds the whole locus (our run log should say `Placement disagreement` for those ids;
  reproduced for all four). **RM449**: the duplicates, and the silent case is real (an rsID row alone compiles under
  strict with its claim on both `C>CT` and `CT>C`); our remedy 1 recommended, 3 beside it, 2 rejected as hiding the
  silent case. Their pm sizes both now. **For us**: the three production modules wait on that patch; the retry is
  0.33.1's kept-spec path once a re-derive under the fixed enricher is not needed (RM448 changes what a re-derive
  writes, so that retry likely has to re-derive after all). Lead told.
  **RM449 on the catalog** (lead's 641415076, passed to their triage 2026-11-18): 2 of 69 latest 0.8.x-compiled versions
  carry the silent case: prod `just-dna-seq/superhuman@2.4.1` `rs766212849` `A/A` protective, placed on `A>AAACTT`
  (hom-ref) and on `AAACTT>A` (homozygous deletion); polygon `thrombophilia@2.0.1` `rs1572088853` `C/CC`. Their fix
  reaches these only by a recompile (a corrected derivation, so `registry upgrade` once its release record says so).
  6,183 single-locus `unplaced` rows across the catalog are not this: `unplaced` there means one witness, by design.
- **S157** (filed 2026-11-16 at the lead's request, 640870607, from desk #330's measurement): `enrich()` builds
  its one `SequenceProxy` at `DEFAULT_SEQREPO_URI` and takes no URI or proxy, so a re-derivation cannot read a
  local reference; one remote read is about 0.34 s, and cardio (57,756 rows) took 6.9 h with `verify_ref` and
  3.4 h without, same table. Asks a seqrepo URI or proxy through `enrich()`, ideally a GRCh38 lane. Filed as
  the online half of their **RM385** (a local reference for offline runs, in 0.10's scope). Not urgent.
  **Answered 2026-11-16** (their `c0671870`, 640872037): online is **RM404 in 0.9**, decided:
  `enrich(..., sequences: SequenceProxy | None = None)` replaces the per-run proxy, and the minter, `verify_ref`
  and left-alignment read through it, so a proxy built with `uri="seqrepo+file:///…"` serves a re-derivation.
  Our environment must then carry `biocommons.seqrepo`, which the enricher does not install. `offline` still
  outranks an injected proxy, so offline and the GRCh38 lane stay RM385 (0.10). A minor; nothing in 0.8.x.
  Lead told.

- **S156** (filed 2026-11-16 at the lead's request): `services/upgrade.rederive_converged` compares a table's
  `producer` with the *installed* enricher because nothing installed says which release last changed a derivation
  (no derived-table axis, RM441; no record at all for an enricher-only patch, 0.8.1 and 0.8.7). So every enricher
  patch re-derives every module whose table carries a reason (hours online per ClinVar panel; zero such modules on
  2026-11-15). Asks RM441's design to answer it too: a record for every release (an enricher-only "no derived table
  moved"), or a per-table "newest version whose derivation could differ" readable offline. Our side, once it ships:
  compare `producer` to that.
  **Answered 2026-11-16** (their `0431e934`): taken into **RM441 as a fourth ask**, a minor in 0.9, one design with
  RM399. Their fact: release records live in `just_dna_format`, which an enricher-only patch does not release, so a
  record per enricher patch needs a format release each time or records moved into the enricher; a per-table constant
  in the enricher is readable from the package that moved. Which side holds it is decided in the design. Our
  over-derive default stays until it ships. Lead told.
  **Corrected the same day** (640579065): their pm sized it inside RM441 with the answer held **in the enricher**, a
  per-table value beside `CACHE_LANES`; RM441 and RM399 are now *proposed for 0.10*, not 0.9, placement theirs (their
  desk #326). Lead told.
  **Placed** 2026-11-16 (640865880, their pm `8076cf54`): RM441 with RM399 in **0.10**, after the enricher-only 0.9;
  desk #326 applied on its default, the maintainer may still veto.

- **S154** (filed 2026-11-14 at the lead's request, roadmap C5): `caches.lane_status()` resolves every lane from its
  env var or default directory, and we pass configured paths to each resolver and never export them (two apps per
  process in the suite), so composing it would report on the wrong directory for any configured lane. Asks
  `lane_status(lanes, locations: Mapping[str, Path | None] | None = None)`; every resolver already takes the override
  as its first argument (all seventeen, checked on 0.8.6); also asks whether `load_dotenv_file` passes through. Our
  side, once it ships: `services/enrich.lane_status` composes it and drops its own loop.
  **Answered 2026-11-14** as **RM443, a minor** (0.9 at the earliest; their `f65c2a04`, unpushed). They add: every
  `resolve()` exports the whole `.env` into `os.environ` by design, so a status call through it writes the process
  environment today; the `load_dotenv_file` passthrough is decided in the same change. Keep our loop until it ships. Lead told.

- **S153** (filed 2026-11-12 at the pm's request for 0.30.1; their triage told): no release-record axis covers a
  derived table, so 0.8.5's record reads as "nothing moved" though RM438 corrects `resolution.csv`. Asks: an axis
  for derived tables, a `requires` that names the reach, RM438 declared on it in the next record. Our side, once it
  exists: `declared_movement` acting on that axis means a re-derive, not a recompile.
  **Answered 2026-11-12** as **RM441, a minor** (their pm sizes it; 0.9 at the earliest). Two design points: a new
  axis would join `RECOMPILE_DRIVING_AXES` by default, so it needs a re-derive route of its own; and RM438's reach is
  `None` (not stated) in today's `requires` grammar, which our `declared_movement` keeps, so a sweep would over-reach,
  bounded at one PATCH per module. Pm told.

- **S145 / RM430 made a 0.9 zone** (2026-11-15, their maintainer; asks 1-7, ROADMAP `5ddfd16f`): their readers go
  local disk, then **our lane proxy** if a host configures it (explicit, unset by default), then Hugging Face. Our lead
  answered the interface (640484735: `/lanes/{lane}/{table}`, fall through on 429/404/503/504/timeout, never on 422;
  polygon for their trial). Their pm measured the polygon (640494791): 0.22-0.37 s, plus three findings relayed to our
  lead (stale polygon ClinPGx; an Ensembl id-only lookup scans locally for 21.5 s since `remote_needs_position` guards
  remote reads only; chrom x start batches are a cross product).
  **RM461** (`c85ed125` on their `0.9`, 2026-11-26, RM430's rest, read): their `RemoteRoute` now carries our proxy's `release_unreadable` (served on every lane reply since 0.33), kept when every reply of a split agrees; a split now takes the column holding the most values (`start` on a tie), which our route answers on any key column under `lane_max_keys`; their `caches.lane_status` refuses a URL in `locations`, and we call only our own `enrich.lane_status`. Nothing moves here. **RM458, RM462, RM463, RM466** (0.9 branch, same day: the group preflight reads the pulled manifest, `lookup_variant` asks remote ClinVar twice at most, the public per-run sequence view, goldens for `enrich` with neither new argument) wait for the 0.9 cut, as planned; the duty run's `affects` on each named the paths, not a change we must make before then.
  **RM454** (`9a0f91a7`, merged `ae2dfc0a`, second part `1ab11fdb`, 0.9, 2026-11-26; `key_compare`, read early for S36): `KEY_COMPARES` now declares the local readers' keys too (Ensembl `id`, ClinVar `rsid`/`chrom`/`gene`/citations, constraint, MANE, PharmVar, PubMind, Open Targets) beside 0.9's remote lanes, each reader building its SQL from its entry; gene keys fold by `gene_key` on both sides (Unicode whitespace and casefold), contigs by the format tier's reading. For S36 at our 0.9 floor: the lane proxy reads its compare per lane and table off that registry, so more of our `/lanes` tables get a declared compare than when the pm decided S36; read each entry, never a list of ours. **RM467** (`93cd4955`, merged `172ef801`, 0.9) is our **S160**: `enrich(rederive_subjects=[...])` re-asks only the named `variant_key`s and carries every other `resolution.csv` row byte for byte (`reasked`, `rederived` as `SubjectDrift`); `verify_written_only=True` verifies only fresh rows, the scope recorded in `verification.json`. Both default off. For `registry upgrade` at the 0.9 floor: a held module's re-derive can name its subjects instead of re-asking ~75k cardio rows; selection by a declared correction's reach waits for RM441 (0.10). Lead and pm told.

- **S145** and **S146** (filed 2026-11-11, appended to `/data/sources/just-dna-format`'s inbox, uncommitted; their
  triage told in `agent-chat > upstream`): the lead's 0.30 handoff (remote keyed lane reads). S145: no lane reads
  remotely through the enricher, since a URL collapses in `Path`, every `resolve_*_reference` and
  `snapshot.read_release` answer `None`, and the connectors check locally; plus an rsID index for the Ensembl split
  repo, keys on the whole-table readers (ClinPGx, drug labels, CIViC, ClinVar GKM), a keyed Open Targets function, and
  fsspec in `read_local_scores`. The lead measured the keyed SQL pruning over `hf://` (ClinVar 3.1 s / ~2.4 MB,
  resolver by position 3.5 s / ~5.4 MB of 200 MB). S146: `gene_metrics.lookup_snapshot` and the CIViC row reader
  return `{}` / `[]` over an unreadable snapshot. Also learned: the ClinPGx and CPIC mirrors read anonymously
  (public, ungated); duckdb `httpfs` must be preinstalled on a server with no route to the extension repo.
  **Answered 2026-11-11** (archived, open, their pm sizes): S145 is **RM430** (asks 1-3; the format tier never fetches,
  so a remote `release.json` is read by the enricher, not `just_dna_format.snapshot`) and **RM431** (asks 4-7); S146
  is **RM432**. Lead told.
  **RM431, first part on `0.9`** (`f3b8c657`, 2026-11-18, unreleased): `mitomap_miss` now declares a `stale_reason`
  from `stale_parents` (a moved ClinVar or MITOMAP parent makes `cache status` say stale; a gone parent leaves it
  present), and a walk over `CACHE_LANES` holds every lane with parents to one. Not asks 4-7 of S145 yet (the remote
  reads). It is a parent-moved axis, not the builder-version one our `LaneAge` bandaid in `warm-caches` covers
  (CLAUDE.md, "One bandaid"), so the bandaid stays; re-check the retire condition when 0.9 is cut.
  **RM432 landed** (`ac3f1bc`, 2026-11-11, unreleased): `gene_metrics.lookup_snapshot` and `civic_snapshot_rows` raise
  `FileNotFoundError` on a reference with no parquet (no new name); inside the enricher the gene-metrics pass reads it
  as not consulted (offline it had written `not_found` rows for a snapshot it never opened), the CIViC refutation
  check skips with a could-not-read warning, the citations pass warns. We call neither reader directly; we reach
  them only through `enrich()`'s gene-metrics pass, whose reference we resolve first (`resolve_constraint_reference`
  already answers `None` without parquet), so the new arm is unreachable here today. Nothing moves; a direct keyed
  read in 0.30 catches it as "snapshot unreadable", never as empty.

- **S129** (filed 2026-11-04, appended to the compiler checkout's inbox, uncommitted; its triage told): a strict
  refusal's errors carry no code, so `build_disagreement_error` (module-level) cannot be told from the
  unresolved aggregate (per-row) without reading wording; asks for coded errors / an `errors_summary`, or a
  narrower field. From C11, on the lead's decision. **Answered 2026-11-04** (their 549321a6, on their `main`,
  unpushed): (a) filed as RM378, placed in 0.9 by their pm (0.8 is near its cut, and a code vocabulary is permanent); (b) not taken. Meanwhile RM377 publishes the two
  strict-only refusals' phrases in their `docs/COMPILER.md` ("The refusals only strict adds"), pinned by a test
  there: both open with `strict compile: `; `genome_build_disagreement` = "whose coordinates the enricher
  diagnosed as another assembly's", `unresolved_positions` = "have unresolved genomic positions after
  resolution". A frozen fragment, like `UNJOINABLE_PHRASE`, so matching it is the documented interim. Both
  phrases are already in the installed 0.7.2 compiler. Closes when RM378 ships and our pin reaches it.
  **RM378 parked** after the 0.8.0 cut (their `6934fd3e`, 2026-11-05), no longer in 0.9: RM377's phrases stay our
  way to tell the refusals apart, and their triage unparks RM378 if we need to tell apart a refusal those two do not
  cover (RM382's third strict arm does not need it: M14 reads `allele_mismatches`, not the sentence).
  Last checked: 2026-11-05.

- **S130** (filed 2026-11-05, appended to the compiler checkout's inbox, uncommitted; its triage told): the
  Ensembl lane's repository (`just-dna-seq/ensembl_variations_split`) has no public name on `0.8`: the lane's
  `publish_repo` is `None` and the string is private (`download._ENSEMBL_HF_PREFIX`); the public
  `SNAPSHOT_REPO_PREFIXES["ensembl"]` holds it as an fsspec prefix, not a repo id. Asks for a public
  `DEFAULT_ENSEMBL_REPO_ID` or a lane → repo id map, or upstream's view that a pin should be the release
  (`locations.ensembl_release_label`). From the lead's M8 pre-build (59ddcd9 on branch 0.28), which spells
  the repo in `config.py` with a test reading the private prefix. **Answered 2026-11-05**: accepted as (b),
  filed as RM384 (a minor their pm places): one public lane → repo-id map with every prefix derived from it,
  `DEFAULT_*_REPO_ID` kept as aliases (every pulled lane spelled its repo twice, untied). On the release label:
  not as the pin alone, since `ensembl_reference` documents `org/repo@<rev>`, which names bytes, and the label
  names data. Keep the spelled repo until RM384 ships; then read the map. RM384 is placed in their 0.8
  (their triage, 2026-11-05), so at the cut M8's drift test moves to it. Last checked: 2026-11-05.
- **S131** (filed 2026-11-05, appended to the compiler checkout's inbox, uncommitted): the PGS Catalog
  client's pace has no public name (`pgs._REQUEST_INTERVAL`, `self._gate`, both private), so the lead's C8 leg
  on 0.28 (`ffe263d`: one `PacingGate` per process, a fresh `PgsCatalogClient(gate=...)` per check) reads the
  private interval. Asks for (a) a public interval or (b) a public `gate`. **Answered 2026-11-05**: filed as
  RM396, a public gate and interval on six clients, the private names kept as aliases. **Parked** by their pm
  (`a617b4f3`): our read of `pgs._REQUEST_INTERVAL` stays the answer, and no patch renames it. Tell their triage
  to unpark it when we need a second client's pace (or `clingen_allele`'s), or a private name we read is about
  to be renamed.

- **S132** (filed by the lead, 2026-11-06, from the 0.28 rederive sweep). **Answered** (their `819553ea`, unpushed):
  the six moved insertions are RM267's class, fixed by 0.8's snapshot (dbSNP's SPDI matches the 0.8 spelling for all
  six), so accepting them is ours; the 23 undecided are RM385 (0.9); the 11 `lost_allele` are their defect, **RM400**,
  the next patch on `main`, both halves together, so the four refused modules should clear on a re-derivation under
  it; (a)(b)(d) are **RM398**, parked (unparks when a release plans a snapshot move, or on a second report); (e) is
  **RM399**, a release declaring a moved snapshot, in 0.9. The lead took it into desk #218: the six and the 23 for
  `--accept-drift` now, the four held for RM400.
- **S133** (filed by the lead, 2026-11-06, the sweep's live-lookup cost). **Answered** (their `ec7752a8`, unpushed):
  **RM401** (batch the live link and the REST witness) and **RM403** (log every retry and give-up) in the next patch;
  **RM402** (no live Ensembl ask for an rsID the snapshot answered and RM382 rejected) waits on RM401 and a
  re-measure, likely superseded; **RM404** (`enrich()` takes the eutils client and the sequence proxy) in 0.9;
  **RM405** (the offline floor) parked. Lowering the retry floor is declined until RM401 ships and is re-measured;
  the lead re-measures then. On `multimorbidity_aging_v3`, enrich already warns that 38 rejected genotypes fit the
  other strand; the lead passes that to its author.
  **RM402 re-measured 2026-12-16** (enricher 0.11.0, one run): `data/input/multimorbidity_aging_v3.zip`, its CSVs only,
  `enrich(rederive=True, write=False, use_gnomad=False, answer_store=False)`, every verify pass off, local Ensembl and
  ClinVar snapshots, a resolver timing `resolve_rsids_batched`. The live link asked the 37 rsIDs the snapshot had
  answered and the hosting rule rejected; all 37 answered, all rejected again. The whole run took 280 s.

Before S129, upstream's inbox held nothing from the registry open. The
registry's filings named in CLAUDE.md (S38, S81, S90, S92, S93) are answered in its history; S81, S90, S92 and S93
shipped in 0.7.0.

**Audit of the rest** (2026-11-07, read-only, over upstream's three history files): the registry filed 27 items (S1
to S134; S9 sits under our 0.5.2 heading but was filed from just-dna-lite). 14 are tracked already (S129-S133 above;
S7, S26, S37, S38, S62, S81, S90, S92, S93 in CLAUDE.md). Of the other 13: **adopted** S1 (RM17), S2, S8 (RM45),
S13 (RM44), S14, S25 (`manifest.readme`), S65 (`dropped_rows`), S124 (RM301), S126 (RM339); **levers** S91 (RM204,
`caches.lane_status()`, unused; ours at `services/enrich.py:693` still says `partial` where upstream says
`occupied`) = C5, and S95 (RM203, `PacingGate.spent`) left unread by C6's decision; **parked** S94 (the
peer-registry resolver rung, upstream's 0.7 idea-book, no RM: waits on serving answers from gated snapshots,
unparks if a thin client asks); **noted** S134 (the admin runs routes). Nothing waiting, nothing unanswered.
CLAUDE.md's S1, S2, S6, S17, S18 and S23 are our own inbox's ids, not upstream's.
