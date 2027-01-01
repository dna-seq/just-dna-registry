# Contract upgrades & the stale-module procedure

## 0.46 — format 0.16 (operator note — no lane, one sweep per box)

A coordinated cut: all three tiers at 0.16.0. A 0.15 reader refuses 0.16 output, so readers first, as in 0.45: both boxes move, and clients can, before
anything is compiled with it. The release and its sweep run together, polygon first (`docs/DECISIONS.md` D16). On the box, from its deployment folder, right
after the move (a git clone uses `uv run --no-sync registry --mode test|prod`):

```
registry upgrade --dry-run --compile
registry upgrade --apply
```

1. **No lane to warm.** Upstream's lane registry is the same as in 0.15.3.
2. **Let the box reach `https://pmc-oa-opendata.s3.amazonaws.com`.** The literature pass reads supplementary files from PMC's own store first (upstream RM767). A box that
   cannot reach it falls back to Europe PMC, and reads fewer files.
3. **The rehearsal comes before the sweep, on each box.** Two refusals are new under strict: a second row at one respelled coordinate whose ALT is a different event (RM808),
   and two extents for one haplotype allele (RM784). On 2027-01-01 no latest version on either box held a case.
4. **The sweep** makes one PATCH per module and re-derives every `resolution.csv` an older enricher wrote (RM745, RM747, RM783). No signature moves, so
   `rederive-signatures` is not needed. It does not touch `literature.csv` (RM789): a citation whose quote was not found keeps that answer until its author runs
   `just-dna-enricher literature --rederive`.

## 0.45 — format 0.15 (operator note — one lane, one sweep per box; run on both boxes 2026-12-27)

A coordinated cut: all three tiers at 0.15.0. A 0.14 reader refuses 0.15 output, so readers first: both boxes move, and clients can, before anything
is compiled with it. The release and its sweep run together, polygon first (`docs/DECISIONS.md` D16). On the box, from its deployment
folder, right after the move (a git clone uses `uv run --no-sync registry --mode test|prod`):

```
registry warm-caches --apply --lane gtex_eqtl --lane mitomap --lane mitomap_miss
registry warm-caches --verify --lane gtex_eqtl --lane mitomap --lane mitomap_miss
registry upgrade --dry-run --compile
registry upgrade --apply
```

1. **`gtex_eqtl`** (0.9 GB) is what `GET /hint/eqtl` reads; without it the route answers `503`. Both boxes share one cache, so one of them pulls it.
   Then ask the polygon for one variant of each `state`: the route has met only a small made-up snapshot so far.
2. **`mitomap`** is published again with upstream's cut, 23 ratings corrected (their RM285), and `mitomap_miss` is built from it.
3. **The rehearsal comes before the sweep, on each box.** Upstream drops placements off the primary chromosomes (RM707), so a strict compile can refuse a
   row that only such a placement hosted, and an animal's assembly with no `species` is refused (RM706). On 2026-12-25 neither box
   held a case: 230 and 472 versions, all GRCh38 and no off-primary row in any latest table. Modules are published daily, so read the rehearsal.
4. **The sweep** makes one PATCH per module and re-derives nearly every `resolution.csv` (upstream RM643, in the lock since 0.44.1 and left for
   this sweep; RM730; RM699, RM700, RM701 and RM747 in 0.15.0). No signature moves, so `rederive-signatures` is not needed. It never touches
   `gwas_summary_stats.csv`: the author deletes that file and runs `passes=gwas-summary-stats` (RM695).
5. **`.env` is still read by this service itself**, at start. Upstream's cache resolvers stopped exporting it (RM710), which matters only to a script
   of your own that imported them to get a credential.

Run on the polygon on 2026-12-27, all but the rehearsal, which ran on a copy first: the lanes in a minute and a half, then 67 of 67 modules in 18 minutes,
the slowest 3.7. None refused; no closure, signature or variant count moved (`scripts/sweep-check.py polygon`). `/hint/eqtl` gave each `state` on real rows.
`--verify` found every pulled file equal to the hub's; `mitomap_miss` reads `cannot_say`, being built on the box. Without `--lane` it checks the default lanes only.
Production's rehearsal the same evening, on a copy of its catalog: 38 of 38 compiled, none refused, 72 minutes, the slowest (`pathogenic`) 38.
Production's own sweep the same night: 38 of 38 in 79 minutes, the slowest (`pathogenic`) 53, on the HuggingFace store; none refused, no closure, signature or
count moved (`scripts/sweep-check.py production`).

**0.45.1 needs the move alone, no sweep**: the enricher's derivation record for 0.15.1 is empty and the compiler did not move. Pull CPIC's rebuilt snapshot beside it,
`registry warm-caches --apply --lane cpic`: it stops the wrong phenytoin drafts on a 0.45.0 server too.

## 0.44 — format 0.14 (operator note — one lane, one projection, one sweep per box; run on 2026-12-26)

A coordinated cut: all three tiers at 0.14.0. A 0.13 reader refuses 0.14 output, so move both boxes, and let clients move, before
anything is compiled with it: the release, then its sweep, the same night, polygon first (`docs/DECISIONS.md` D1, D10). On the box, from its
deployment folder, right after the move (a git clone uses `uv run --no-sync registry --mode test|prod`):

```
registry project-claims
registry warm-caches --apply --lane gwas_catalog
registry warm-caches --verify
registry rederive-signatures
registry upgrade --dry-run --compile
registry upgrade --apply
```

1. **Claims gain their reference allele**: a projection made before 0.44 has none.
2. **The new lane `gwas_catalog`** (43 MB, published) is what an offline `gwas` pass and `/drafts?source=gwas` read; without it both say so. Both
   boxes share one cache, so one of them pulls it and verifies the lanes. `gtex_eqtl` (about 1 GB) is read from the hub, so pull it only to
   answer with the hub down.
3. **No signature should move**: upstream measured none on its 24 reference modules. The command only reports; if it lists any, run it with
   `--apply` before the sweep, as in 0.42.
4. **The sweep** makes one PATCH per module. It re-derives `resolution.csv` where a release corrected it (upstream RM601 in 0.13.0, RM602 in 0.13.1).
   **It never re-derives `gwas_effects.csv`**, whose order of traits 0.14 corrects (RM607): the author deletes that file and runs `/derived?passes=gwas`
   again. On 2026-12-25 one polygon test module carried it, `test-sheep/test_hfe_hemochromatosis`, and none on production. The sweep **states `species: 9606`** in each module it re-publishes, except one its author closed, which keeps its
   closure and the warning `missing_species`.
   On a box that stores on HuggingFace the sweep makes one commit a module, and so does its revert (0.43.8). HuggingFace limits
   commits per hour, 100 to 128 by third parties' word, so leave an hour between a sweep of production and its revert.

Rehearsed on 2026-12-25 on copies of both catalogs, on a disk and not on HuggingFace: 66 of 66 polygon modules in 9 minutes and 35 of 35 of
production's in 66, none refused or held, no signature moved in 449 and 221 versions. 32 and 9 of them are closed and keep the warning.
`project-claims` took 1 and 5 minutes, and `rederive-signatures`, which reads every version's inputs, 1 and 14.

Run on both boxes on 2026-12-26, after `rederive-signatures` was read clean in the rehearsal: 68 of 68 on the polygon in 13 minutes and 35 of 35 on production in 67,
none refused, every closure kept. Production's wrote to HuggingFace, one commit a module, and met no limit. `warm-caches --lane gwas_catalog` also re-pulled three
other lanes that were behind the hub.

## 0.43 — what a module was drafted from (operator note — one command per box; run on 2026-12-24)

No sweep and no new module versions. After the move, on each box, from its deployment folder:

```
registry project-drafted
```

Run on both boxes on 2026-12-24, minutes after each move: 27 seconds for the polygon's 423 versions, 73 for production's 216,
none failing. It reads each published version's licensing ledger from storage and fills `drafted_from` on the module page. Until it has
run, every module published by an earlier release shows *Not known for this version*, 0.42's sweep included. It is logged and
revertible, names any version it could not read (exit 1), and running it again finishes those.

## 0.42 — format 0.13 (operator note — signatures first, then one sweep per box; run on 2026-12-23)

A coordinated cut: all three tiers at 0.13.0. A 0.12 reader refuses 0.13 output, so move both boxes before telling anyone a
fresh `registry-client` works against them. Polygon first, at 03:00 CET under the deploy rule (`docs/DECISIONS.md` D1, D10). On
the box, from its deployment folder, right after the move (a git clone uses `uv run --no-sync registry --mode test|prod`):

```
registry rederive-signatures
registry rederive-signatures --apply
registry warm-caches --verify
registry upgrade --dry-run --compile
registry upgrade --apply
```

1. **Signatures, within minutes of the move.** `content_signature` moves for a module whose DOI or ontology term is not
   written in its key form (RM545). Until the stored ones are recomputed, the same data uploaded under another name passes
   the `409 duplicate_content` check. No sweep does this for older versions, which it does not re-publish. The first
   command only reports. **It names any two published modules that now share a signature: stop there and decide**, since
   the sweep would refuse the second as a duplicate; `--apply` refuses such a pair without `--allow-merges`.
2. **The lanes' files against their digests.** It reads each lane whole, and exits 1 on a damaged one, and also when a lane
   is waiting to be provisioned. Both boxes share one cache, so one of them runs it.
3. **The sweep.** Expect one PATCH per module on each box: upstream declares RM545 a correction without saying which modules
   it can reach. The dry run settles it, and with `--compile` it keeps what it derived, so the apply does not pay twice. Four new warning codes may appear under `other`, by name:
   `haplotype_site_without_ref`, `citation_not_open_access`, `symbolic_deletion_spellable`, `study_effect_units_disagree`.

Run on 2026-12-23, both boxes at once, straight from 0.39.3 (0.40.1 and 0.41.0 were never deployed on their own):

| | signatures moved | dry run with `--compile` | apply | republished |
|---|---|---|---|---|
| polygon | 226 of 357, no merge | 15 minutes, `--jobs 3` | 9 minutes | 64 of 64 |
| production | 102 of 182, no merge | 64 minutes, `--jobs 3` | 59 minutes | 33 of 33 |

Nothing was held or refused. `warm-caches --verify` found every lane whole and exited 1 for two that waited: `ipd_imgt_hla`, which
nobody provisioned, and `mitomap_miss`, built by the older enricher. The second was rebuilt after both sweeps with
`registry warm-caches --lane mitomap_miss --no-ensembl --no-clinvar --exclude dbsnp_history --exclude civic --exclude clinvar_gkm --apply`:
without those five flags the same command also asks the hub about each pulled lane, and may pull a newer one.

## 0.41 — moving a box's files to HuggingFace (operator note — optional; run on production 2026-12-25)

Nothing here is needed to run 0.41: a box on `REGISTRY_STORAGE_BACKEND=local` stays as it is, and no module is
recompiled. **Move one from 0.43.2 on**: before 0.43 a server can read an old folder
listing back from the store, and before 0.43.2 one that stores there can drop its own database locks. To move one, from its deployment folder, with `HF_TOKEN` (a key that writes the one dataset) in its `.env`:

1. `registry fill-store --store ORG/REPO` reports what would be sent, and names every file that is not what its manifest
   says. A version marked ✗ has a damaged artifact on the disk: put it right first.
2. `registry fill-store --store ORG/REPO --apply` creates the repo, public, if there is none, copies, and writes the index.
3. Set `REGISTRY_STORAGE_BACKEND=hf` and `REGISTRY_HF_REPO_ID=ORG/REPO`, and restart. `/health` reads `storage: hf`, and
   `index: current` within a minute.
4. Run step 2 again, for anything published between it and the restart. Its last line says `0 to send` when there is nothing.

**What this ends:** a `registry` run journaled before step 3 can no longer be reverted, since its files were written to the
disk and `revert-run` would put them back in the store. Keep the disk's copy: deleting it is a step of its own, decided
once the store has served. To go back, set the backend to `local`; a version published meanwhile is in the store alone.

## 0.39 — format 0.12 (operator note — warm the lanes, rehearse, then one sweep per box)

A coordinated cut: all three tiers at 0.12.1 (0.12.1, not 0.12.0, for what the sweep writes; see the changelog). A 0.11 reader refuses 0.12 output, so both boxes move before anyone
is told a fresh `registry-client` works against them. Under the deploy rule (`docs/DECISIONS.md` D1) the boxes move
at 03:00 CET, the polygon first; production follows on the night its desk item names. Move a box to 0.39.0
(`registry-client deploy 0.39.0 --wait` on a supervised box; `scripts/release-tail.py deploy 0.39.0 --minor`), then
on the box, from the folder `supervise` runs in:

```
uvx --from 'just-dna-registry[server]==0.39.0' registry warm-caches --apply
uvx --from 'just-dna-registry[server]==0.39.0' registry upgrade --dry-run --compile
uvx --from 'just-dna-registry[server]==0.39.0' registry upgrade --apply
```

Run on 2026-12-21, in the form a box that is a git clone uses (`uv run --no-sync registry --mode test|prod ...` from
the deployment's folder; the `uvx` form above is unrun): the polygon's dry run took 45 minutes and its apply 16, all 63
modules published; production's 90 and 57, all 33 published, none held on either. The polygon adds `--mode test` after `registry`; both instances share one cache base on
whale, so `warm-caches` runs from one of them only. **Run `warm-caches --apply` from 0.39.1 or later**: 0.39.0's rebuilt
`mitomap_miss` before it pulled ClinVar, so the lane was joined over the old one. A box warmed by 0.39.0 runs it once
more (`registry warm-caches` first: it lists `mitomap_miss` as stale). It brings the new ClinVar lane
(`clinvar_2026-12-08`, with citation roles, RM495); until it is pulled `/drafts?source=clinvar` writes 0.11's rows.
The dry run with `--compile` runs every gate and keeps what it re-derived, so the apply does not pay twice.

What the sweep should do (the pm's forecast, to be checked against the dry run): every module republishes one PATCH,
since upstream declares a change to how `resolution.csv` is derived over 0.11 → 0.12, and it converges after one run.
`just-dna-seq/pharmgkb` alone gets a new `content_signature` (keys compared by their canonical form, RM543).
`just-dna-seq/pathogenic`, held since 0.37 on a retired rsID, should publish without a new authored version: 0.12
places rs2152382691 from the dbSNP archive and warns `rsid_retracted_but_placed` instead of refusing (RM546). Its
other rows are unproven until the dry run. Seven of upstream's 24 reference modules gained a warning code on
recompile (`variant_without_study`, `population_without_ancestry`); the summary counts them under `other`, by code.
Two things change on the boxes with no command: a cache lane the server cannot read is reported `unreadable` and no
longer stops the server booting, and an online enrichment fetches a bound score's PGS Catalog terms only up to
`REGISTRY_PGS_MAX_ROWS` (default 1,000,000). To check a pulled lane's bytes against
the hub's, run `just-dna-enricher cache verify --only LANE` (upstream RM541; our stopgap script went in 0.39.3).

## 0.38 — format 0.11 (operator note — one new lane, then one sweep per box)

A coordinated cut: all three tiers at 0.11.0, format first. A 0.10 reader refuses 0.11 output, so move both boxes
before telling anyone a fresh `registry-client` works against them. Move the box to 0.38.0 (`registry-client deploy
0.38.0 --wait` on a supervised box, the polygon first), then on the box, from the folder `supervise` runs in:

```
uvx --from 'just-dna-registry[server]==0.38.0' registry warm-caches --apply --lane dbsnp_history
uvx --from 'just-dna-registry[server]==0.38.0' registry upgrade --dry-run --compile
uvx --from 'just-dna-registry[server]==0.38.0' registry upgrade --apply
```

Not yet run as written, except the first line, which ran against a scratch copy of the lanes on whale
(2026-12-12: `dbsnp_history: pulled`, and `mitomap_miss` rebuilt under 0.11 by the derived-lane rule). The polygon
adds `--mode test` after `registry`, and since both instances share one cache base on whale, `warm-caches` runs
from one of them only. `dbsnp_history` (about 160 MB) is the lane format 0.11 reads for an rsID the Ensembl
snapshot lacks; a plain `--apply` provisions only the resolution pair, so it is named. **The sweep refuses to
re-derive until it is there** (`snapshot_not_current`, naming the lane): the enricher only logs its absence, and a
table re-derived without it is stamped 0.11 and would never be re-derived for RM501 again.

What the sweep should do (to be checked against the dry run): every version compiled under 0.10 republishes one
PATCH on the contract gap, and every stored `resolution.csv` written by an enricher older than 0.11 is re-derived,
offline, because upstream declares a change to how that table is derived over that span (`declared_derivation` on
the module's line). That re-derivation is what carries RM501's placements and withdrawals and RM502's kept pick
into the catalog. It is a re-derivation of every rsID-bearing module, not only of the ClinVar three, so expect what
re-deriving brought before: reported drift (`lost_placement` is new in 0.11) and a possible compile refusal, kept
for the next run; on a box whose reference is not bound, an indel module holds `needs_online` (both whale boxes
are bound). `literature.csv`, which upstream also declares changed (RM496), is not re-derived by the sweep. cardio's SURF1 compile refusals (our S182, part 4) should go here, since 0.11 keeps a recorded ambiguous pick and accepts one variant under two rsIDs with the warning `rsid_ambiguous_one_variant`, which the summary counts under `other`, by its code; if cardio still refuses, that is a finding for upstream. `pathogenic@2.0.0` cites rs2152382691, which 0.11 marks withdrawn and refuses under any mode: it holds,
and its fix is a new authored version from its publisher (position rows in `variants.csv`), never a sweep edit.

## 0.37 — `--online` on a box with a bound reference (operator note)

No contract change and no dependency floor moves. What changes for the operator is what `registry upgrade
--online` does on a box whose reference FASTA is bound (whale, since 0.36). There nothing needs the network to
re-derive, so through 0.36 `--online` acted on nothing, and a subject the Ensembl snapshot does not hold stayed
unplaced however the sweep was run (cardio's rs869312410, which refused cardio at the strict compile on
2026-12-07). From 0.37 a re-derivation kept after a compile refusal has its snapshot misses (`not_found` rows)
asked again of live Ensembl under `--online`, by name; every other row of the kept table is carried, and the
module's other passes run as an online publish runs them. The dry run marks such a module `kept online_fill` and says the fill and the compile are not run by it:

```
uvx --from 'just-dna-registry[server]==0.37.0' registry upgrade --dry-run --online -m cardio
uvx --from 'just-dna-registry[server]==0.37.0' registry upgrade --apply --online -m cardio
```

Not yet run as written. One `--online` run takes both steps: where no re-derivation is kept yet (production's
cardio: its 2026-12-07 re-derivation was timed, not kept), the run re-derives offline, the compile refuses over the
snapshot miss, and the same run asks it live from what it just kept. A fill the compile still refuses is kept again
with what it asked, so the next `--online` run asks only what got no answer.

**The dry run now says what it did not run.** A plain `--dry-run` plans only: each acting module's line ends
`planned, not run: re-derive, strict compile`. To know what the apply will publish, rehearse it:
`registry upgrade --dry-run --compile` (add `--online` for the fill) re-derives and compiles, stores nothing, and
keeps each re-derivation, so the `--apply` after it publishes what was kept and spends nothing twice. Offline that
costs what the apply's re-derivation would (22 minutes for the three ClinVar-scale modules on whale, 2026-12-07). Without `--online` a kept spec is reused offline, as in 0.36. Pathogenic is not
helped by a fill: its refusals are ambiguous rsID labels and a withdrawn rsID, which live Ensembl answers no
differently.

## 0.36 — upstream 0.10 (operator note — the local reference first, then one sweep per box)

A coordinated cut: all three tiers at 0.10.0, format first. Move the box to 0.36.0 (`registry-client deploy 0.36.0
--wait` on a supervised box), then on the box, from the folder `supervise` runs in, in this order:

```
uvx --from 'just-dna-registry[server]==0.36.0' registry warm-caches --apply
uvx --from 'just-dna-registry[server]==0.36.0' registry upgrade --dry-run
uvx --from 'just-dna-registry[server]==0.36.0' registry upgrade --apply
```

The polygon adds `--mode test` after `registry`. Production and the polygon share one cache base on whale, so run
`warm-caches --apply` from one of them only. It downloads NCBI's GRCh38 FASTA (about 1 GB, 3.3 GB unpacked; about
16 minutes measured here), indexes it and reads which contigs bind (3 to 7 minutes). Its `reference:` line must say
all 25 bound before the sweep: then `registry upgrade` re-derives cardio, cancer and pathogenic **offline**, with
no `--online` and no request to the public sequence service, which is what held the sweep since 2026-11-28. Short
of 25, the three stay held `needs_online`, and the line names why.

What the sweep does, by module, is for the dry run to say; read it before the apply, since the 2026-11-28 counts
were taken under 0.35. Expected: every version compiled before 0.10 republishes as a PATCH on the contract gap;
production re-derives cardio, cancer and pathogenic (tables with no `source_release`), and superhuman publishes
2.4.2 under RM449's correction (desk #354). Over 0.9 → 0.10 upstream declares changes to `sources.csv` (RM350) and
`literature.csv` (RM471); neither moves this sweep (no published module has an HLA allele table, and
`cognitive_intelligence`'s 4 unanswered quote checks are its publisher's to re-run; see the changelog). The three
lines above are not yet run as written. The run is revertible (`registry revert-run`) while it is among the newest
`REGISTRY_RUN_KEEP`.

The answer store (upstream RM468) is on by default at `live-answers.sqlite3` under the cache base, shared by both
instances: its rows are public answers keyed by source release. `JUST_DNA_ANSWER_STORE=<path>` in one instance's
`.env` splits it; an empty value turns it off.

## 0.34.3 — upstream 0.8.10 (operator note — one sweep per box)

Move the box to 0.34.3 (`registry-client deploy 0.34.3 --wait` on a supervised box), then on the box, from the
folder `supervise` runs in, look before acting:

```
uvx --from 'just-dna-registry[server]==0.34.3' registry upgrade --dry-run
uvx --from 'just-dna-registry[server]==0.34.3' registry upgrade --apply --online
```

The polygon adds `--mode test` after `registry`. What it does on production, by module: cardio, cancer and
pathogenic re-derive online and publish a PATCH each (the re-derivation refused on 2026-11-17 by the 0.8.9
compile was not kept, since 0.33.0 ran, so it is spent once more: about 37 hours); superhuman publishes 2.4.2
under RM449's and RM453's declared corrections, replacing 2.4.1 as the latest. On the polygon the same record
reaches thrombophilia 2.0.1 (both measured 2026-11-18). The dry run names every module it would touch; read it before
the apply. The two `uvx` lines are not yet run as written (the form is the one `supervise` runs from, 0.34.2).
The run is revertible (`registry revert-run`) while it is among the newest `REGISTRY_RUN_KEEP`.

## 0.34 — moving a box to another release over the API (operator note)

A box started with `registry supervise` instead of `registry serve` can be moved to another release by a
site admin, with no shell: `registry-client deploy 0.34.1 --wait` (or `previous` to rewind). The supervisor
runs the server as its child, checks out the tag `vX.Y.Z` (a git clone) or pins the published version (a
PyPI-installed folder), syncs, restarts the server, and reads `/health`; a release that does not come up is
rolled back to what ran before. Each move is refused while a `registry` command is still running on the box
(the 12-hour `upgrade` shares the environment a move replaces) or a publish holds the enrichment gate.

**Off by default.** A site-admin key that can move the box can swap its code, so a box opts in with
`REGISTRY_DEPLOY=true`. Rotate any admin key that has been seen outside the box before turning it on.

**The one ssh step, per box: run it from PyPI with `uvx`** (0.34.2; the person, 2026-11-19: "maybe uvx from
pypi with proper env would be a better solution?"). Start it from the folder that holds the box's `.env` and
`data/` (today's clone folder works as it is: nothing in it is read but those):

```
cd /home/web/just-dna-marketplace
REGISTRY_DEPLOY=true uvx --from 'just-dna-registry[server]==0.34.2' registry supervise --host 127.0.0.1 --port 8000
```

The polygon: `--mode test --port 8100`, from its own folder. **The `.env` of that folder is the one read**, by
the supervisor and by the server it starts there: under uvx the package sits in uv's cache, with no `.env` of its
own to fall back to. Keep paths in it absolute or relative to that folder. Run it where `serve` ran (tmux, or a
unit's `ExecStart` with `WorkingDirectory=` set to that folder).

From then on a move installs the target with `uvx` into uv's cache while the old server still serves (an
install that fails is `refused`, nothing stopped), then restarts the server from it in seconds; a rewind
restarts the previous one, still cached. **The dependencies are the release's own lock**: from 0.34.2 the sdist
carries `uv.lock`, the supervisor exports it into `deploy/constraints/<version>.txt` and passes it as
`uvx -c`, so a box runs the set the release was tested on. A release from before 0.34.2 has no lock in its
sdist and gets its upload time as `--exclude-newer` alone, which can resolve a newer dependency than was
tested (0.34.1 measured: fastapi 0.165.0 where the lock had 0.162.5). A restarted supervisor serves the
release the deploy state last recorded, not the one its start command names, so a reboot never quietly
rewinds a box.

**A git clone still works**: `supervise` started inside a clone of this package moves by checking out the tag
`vX.Y.Z` and `uv sync --inexact --frozen`, and refuses a clone with local edits. Each server needs its own
folder either way: a second `supervise` in a folder another one runs from refuses to start (0.34.1).

**What it does not do.** No move goes below 0.34.0 (it would remove the route back). The supervisor's own
code moves at its own next start, not with the server's (`GET /admin/deploy` shows both versions).
`warm-caches`, `project-claims` and the catalog `upgrade` are still run on the box. If even the rollback
does not come up, the move's outcome is `failed` and the shell is needed; the supervisor's own output (in
its terminal or the unit's journal) holds each failing command's last lines.

## 0.33.1 — a compile refusal keeps the re-derivation (operator note)

Production's online upgrade of 2026-11-17 re-derived cardio, cancer and pathogenic for about 37 hours, then
the strict compile refused all three (`compile_failed`, an upstream placement defect filed as their S158).
Through 0.33.0 the re-derived specs went with the publish's temporary directory, so the retry after
upstream's fix would have spent the 37 hours again. From 0.33.1 a re-derivation the compile refuses is kept
under `held/`, as `--withhold-rederive` keeps one. The module's log line says
`the re-derivation is kept: a later registry upgrade --apply -m NAME compiles it without re-deriving`.

The retry is a plain `--apply` (no `--online` needed, nothing is asked of any source). It uses the kept spec
while the **enricher version and the snapshot releases** it was derived under are unchanged; the compiler
may differ, since a fixed compiler is what the retry waits for. When either moved, the kept spec is not
used: the module re-derives as before and its log line says why. The three modules refused on
2026-11-17 kept nothing (0.33.0 ran), so their first retry re-derives; only refusals from 0.33.1 on are kept.

```
uv run registry upgrade --dry-run -m cardio     # "kept" on its line; run.log says why when it is not used
uv run registry upgrade --apply -m cardio       # compiles what was kept
```

## 0.31.1 — a re-derivation publishes in one pass (operator note)

`registry upgrade --apply` no longer holds a re-derived module on drift. Through 0.31.0 a module whose
re-derivation moved an answer (`moved`, `lost_allele`, `renamed`, `undecided`) was refused as
`rederive_drift_needs_reading` after the whole re-derivation had run, and `--accept-drift` ran it again,
spending every online request twice. Now it publishes what it answered: the module's line ends
`drift to read: N`, the run's `run.log` lists each subject before → after, and the successor's changelog
counts every arm. The predecessor is untouched; a successor you disagree with is yanked, never edited.

To read the drift before anything publishes, gate it: `--withhold-rederive` refuses such a module as
0.31.0 did, but first keeps the re-derived spec under `held/` beside the catalog (`REGISTRY_HELD_DIR`).
`--accept-drift` then publishes what was kept, asking no source again, and acts on nothing else. A kept
result is never published under another compiler or enricher than the one that derived it
(`held_result_stale`). Runs of 0.31.0 and earlier kept nothing, so a module they held re-derives once
more.

```
uv run registry upgrade --dry-run
uv run registry upgrade --apply --online                          # re-derive and publish, drift reported
# or, gated:
uv run registry upgrade --apply --online --withhold-rederive      # re-derive, keep, hold
uv run registry upgrade --apply --accept-drift [-m <module>]      # publish what was kept, no re-derivation
```

Ctrl-C during `--apply` waits for the modules already running (a worker thread cannot be stopped) and
names them; a second Ctrl-C exits at once and abandons them. Through 0.31.0 every further Ctrl-C was
swallowed until those modules finished.

## 0.31 — the variant-level catalog (operator note — one backfill)

The new tables are created at boot. Published versions have no recorded claims until projected, and the routes
say so (`not_projected`). After deploying, once: `uv run registry project-claims` (a maintenance run: logged,
snapshotted, revertible; it reads each module's latest version's parquets from storage). Running it again
finishes what a failure left. New publishes record their own.

## 0.30 — the caching proxy by lane and by pass (operator note — nothing required)

No catalog moves. Two switches to decide on, both off by default: `REGISTRY_PROXY_ALPHAGENOME=true` lets
callers spend this box's `ALPHAGENOME_API_KEY` on one bounded interval at a time, and
`REGISTRY_HINT_ALLOW_GNOMAD=true` (already there) lets the proxy's passes spend gnomAD's per-IP allowance.
Set `REGISTRY_OPENTARGETS_CACHE` if the Open Targets lane is not under the shared cache base. A lane this box
does not hold is read from its published repo on the hub, so the box needs outbound HTTPS to
huggingface.co for those lookups; dropping a large published lane (`drop-caches`) no longer stops it
being served.

## 0.29 — namespace rename (operator note — nothing to run)

The `namespace_aliases` table is created at boot. No catalog row moves until somebody renames a
namespace. A namespace renamed here keeps its old copies in storage; `registry remove-*` and
`purge-test-data` remove them with the rest. A backup restored from before a rename restores the old
names and leaves the new copies orphaned in storage, which is a complete revert except after a rename
back to an old name (`a → b → a`), whose `a/` manifests were rewritten. The console's error banner does
not yet show the new name on a refused claim: that needs the bundle rebuilt where Node is installed.

## 0.28.6 — upstream 0.8.3, all three tiers (operator note — no sweep)

Upstream's release record moves no axis and declares nothing, so `registry upgrade` has nothing to do.

1. Deploy 0.28.6 (`uv sync` pulls format, compiler and enricher 0.8.3).
2. `uv run registry warm-caches --apply` once. It now compares every selected present pulled lane with
   the release the hub publishes and re-pulls one that differs: gnomAD constraint (4.1 to 4.1.2) and
   STRchive are the ones published since most boxes pulled. Upstream's line beside each lane names both
   releases. A cache built on the box is left alone and says so.

The 0.28.3 note below says online modules enrich one at a time under `--jobs`. From 0.28.6 that holds
only with `REGISTRY_ENRICH_VERIFY_DATASETS` on: the dbSNP check now paces on one NCBI gate per process.

## 0.28.3 — enricher 0.8.1 (operator note — re-measure, then the held modules)

No schema moves and no sweep is triggered by the bump itself: the compiler is unchanged, so nothing
compiled needs recompiling. What changes is how an online re-derivation answers (RM400, RM398, RM401),
which is exactly the state of the polygon's 12 held modules.

1. Deploy 0.28.3 (`uv sync` pulls enricher 0.8.1). No cache moves: no HuggingFace snapshot changed.
2. Re-measure on a scratch copy, which also shows what the held modules now do:
   `uv run registry --mode test replay-upgrade --compiler 0.8 --online`
   Its run is readable afterwards at `GET /api/v1/admin/runs?command=replay-upgrade` (site admin).
3. Read the replay. The four that refused on `lost_allele` should now publish with nothing to accept; the
   eight with drift to read still need `--accept-drift`, each read first (since 0.31.1 they publish in
   the sweep and the drift is listed in `run.log`; see the 0.31.1 note). A module the dbSNP witness
   now withholds a row of, or refuses over a withdrawn rsID, is new information: read it before acting.
4. Apply per module, as in the 0.28 note below.

Online modules enrich one at a time under `--jobs` (the dbSNP check paces per run); offline modules still
overlap. Set `NCBI_API_KEY` to raise NCBI's pace from 3 to 10 requests a second.

## 0.28 — format 0.8 (operator note — a coordinated cut)

All three tiers move to 0.8.0 together (`>=0.8.0`). Five steps, in order, on each box (the polygon first,
with `registry --mode test`). Steps 3–5 are new commands and **have not been run against a real catalog
yet**; the tests drive them against a fixture catalog.

**1. Re-pull the Ensembl cache before deploying** (upstream RM372). Format 0.8 reads
`just-dna-seq/ensembl_variations_split` (dbSNP 157 / VEP 116), about 14.5 GB, into the same
`ensembl_variations` directory, and a cache holding files from both releases resolves to nothing, with a
warning.

**Check the box's `.env` for `REGISTRY_ENSEMBL_REFERENCE` first.** The template set it to the 0.7 repo
(`just-dna-seq/ensembl_variations`) through 0.27, so a `.env` copied from it still does, and 0.28 would stamp
that retired name into every manifest it publishes, the sweep's successors included, which are immutable.
Comment the line out so the default applies (`grep -n ENSEMBL .env`). Found on the staging box before its deploy.

**Two servers sharing one cache directory cannot move one at a time.** The pull replaces the files a 0.27
server reads, and it then finds no Ensembl answer until it is upgraded too. Where the polygon and
production share `JUST_DNA_PIPELINES_CACHE_DIR` (they do on the OVH box), give the one upgrading first its
own Ensembl directory in its `.env`, pull there, and point the second at the same directory when it
upgrades, which then needs no pull of its own:

```
REGISTRY_ENSEMBL_CACHE=<a new directory>/ensembl_variations
```

From 0.28.1, from the deploy's checkout so it reads the server's `.env`:

```
uv run registry warm-caches                 # ⟳ ensembl: pulled from …/ensembl_variations/data …; re-pull
uv run registry warm-caches --apply
```

It hands a present cache whose pull record names the old repo to upstream, which re-pulls it, and checks
one with no pull record against the published files, replacing any they do not attest; then it reads the
record back. On 0.28.0, `warm-caches` leaves a present lane alone, so use the enricher's own pull
instead, exporting the directory it reads (the enricher knows `JUST_DNA_ENSEMBL_CACHE`, not the
`REGISTRY_` name):

```
JUST_DNA_ENSEMBL_CACHE=<the same directory> uv run just-dna-enricher cache pull --only ensembl
```

The development box's cache was pulled that way (its `pull-record.json`, written 2026-11-04, names
`datasets/just-dna-seq/ensembl_variations_split/data`). **`registry upgrade` checks it either way**: it
reads the pull record before re-deriving anything, and holds every module that would re-derive while the
record names the old repo or no repo.

**2. Deploy 0.28, then read which `.env` it loaded.** From 0.28 the server reads the `.env` nearest its
**working directory**; through 0.27 it read the one found walking up from the installed package, which in
a container is not the one beside the compose file (S27). Nothing is dropped on the way: a box whose
working directory has no `.env` still reads the old one, and says so. Right after the restart, the boot
log has one of these lines:

```
journalctl -u <the registry unit> -b | grep '\.env:'      # or: docker compose logs registry | grep '\.env:'
```

- `.env: working directory (<path>)`: the intended state.
- `.env: fallback: read <path> ...`: the box runs from a directory with no `.env`. It works as before;
  start it where its `.env` is (or move the variables into the unit or compose file) and check again.
- `.env: <path> above the installed package is no longer read`: two files existed and the old one lost.
  Compare them; a setting only the old one held is now at its default.

Not run against either box (they are the operator's). The fallback is removed once neither box logs
`fallback`.

**Every `registry` command is a run (0.28.1)**: its log, the catalog as it was before it, and the stored
files it wrote, under `runs/<id>/` beside the DB (since 0.28.2 the catalog copy and the stored files'
prior bytes are gzipped; a 0.28.1 run's raw copies still revert). Every run ends by pruning older ones
(`REGISTRY_RUN_KEEP`, default 2: the newest two revertible runs and the newest two replays stay whole, the
rest keep only `run.log` and `run.json`), so revert a run before two newer changing commands follow it,
or set `REGISTRY_RUN_KEEP` higher for the sweep. Since 0.38.3 a catalog-wide `upgrade --apply` (no `-n`, `-m`
or `--limit`) and every revertible run after it stay whole until the next such sweep, so the re-runs that finish
a sweep no longer push it out. `registry prune-runs` frees room by hand; `list-runs`
shows each run's size. The path is printed first and last. Read the drift each re-derived module
published with out of `run.log`; `registry revert-run <id>` undoes an `--apply`, stored files
included (stop the server first). On 0.28.0, `tee` the output and `registry backup` by hand.

**Lost a sweep's output?** `registry replay-upgrade --since <the run's date> --compiler 0.8` replays it on a
copy (0.28.1), prints the report again and compares it with what was published. Run it in a quiet window
when the sweep ran `--online`: it re-asks the same subjects.

**3. Dry run the sweep.** 0.7 → 0.8 is a contract gap, so the sweep acts on every latest version without
`--force`, unless upstream's 0.8.0 release record says the interval moved nothing for it:

```
uv run registry upgrade --dry-run
```

**What is new is how it enriches.** A stored `resolution.csv` written before 0.8 names no
`source_release` on its rows, and the sweep **re-derives** it (`enrich(rederive=True)`) instead of
carrying it. Upstream's upgrade order requires this: carried, a 0.7 table keeps its old placements, and
one that gains a second placement set for an rsID refuses under strict (`rsid_placements_disagree`). The
dry run prints, per acting version, `⇧ ns/name@1.0.0: would upgrade [contract_gap, rederive_snapshot]`
(or `rederive_online`), and `run.log` (or `--verbose`) carries the sentence, `re-derive N recorded
subject(s) from the snapshot`. It lists what it will hold, by code:

- `… held ns/name@1.0.0: needs_online`: the module carries an indel. Offline 0.8 cannot left-align one
  (upstream RM385, fixed in 0.9), so it re-derives only with the network.
- `… held ns/name@1.0.0: snapshot_not_current`: step 1 has not happened on this box (the reason is in
  `run.log`, and printed once at the top).

**What the terminal shows (0.28.2).** One line per module, written whole once that module is done:
`✓ … → 1.0.1 [codes]` published, `✗ …: <refusal code>` refused, `… held …: <code>`, `· …: unchanged
<bucket>` (`current`, `patch_gap`, `compiler_unidentifiable`, `no_spec_inputs`), `✗ …: failed <exception
type>`, `! …: anomaly …`. Then the distribution line, `by type:` counts of the refusals, holds and
failures (drift to read, network, snapshot, timeout, validation, …, each with its codes), the compile
warnings in the published successors by upstream's warning code (actionable and carried kept apart), the
upstream warnings logged during the sweep by logger, and `full detail: <run.log>`. Every drift subject,
refusal reason, digest and enricher warning is in that `run.log`; `upgrade --verbose` prints them on the
terminal too. A module that fails unexpectedly is one `failed` line (its traceback is in the log), the
sweep goes on, and the command exits 1.

**4. Apply from the snapshot, then online.**

```
uv run registry upgrade --apply
uv run registry upgrade --apply --online
```

The first publishes every module that needs no network and egresses nothing. The second re-derives the
modules held for an indel against live sources. It prints how many recorded subjects it re-asks, and its
pacing is this process's own, not shared with the running server: run it in a quiet window.

Both re-publish four modules at once (`--jobs N`, default `REGISTRY_UPGRADE_JOBS`); each module's line
prints whole when it finishes, so the order is completion order. More workers overlap the waits and do not
raise the request rate, which every live client paces through one shared bundle. Where an online module
spends its time, measured 2026-11-07: a cold Ensembl lookup is 7-18 s at the server and they are asked one
rsID at a time, so a module whose snapshot answers fall through to live Ensembl costs minutes (660 s for
38 lookups, 26 of them timing out at 15 s). `REGISTRY_ENRICH_HTTP_TIMEOUT_SECONDS=30` lets the slow tail
answer once instead of timing out and retrying cold; a shorter timeout makes it worse. Workers help
the waiting, not the snapshot pass: an offline re-derivation spends ~9 s of its ~10 s in duckdb scans of
the Ensembl snapshot by rsID, which already use every core, so six modules took 45 s on one worker and
50 s on four. Expect `--jobs` to pay off on `--online` and leave the offline sweep where it was.

**5. Read the drift the sweep published.** A re-derivation reports each subject whose answer changed, in
one of upstream's seven arms, and publishes (since 0.31.1; 0.28.0 to 0.31.0 held the module and made
`--accept-drift` re-derive it a second time). Every arm is counted in the successor's changelog. The arms
outside `respelled`, `gained_allele` and `gained_rsid` (`moved`, `lost_allele`, `renamed`, `undecided`)
are counted on the module's line as `drift to read: N` and listed subject by subject, before → after, in
`run.log` (or on the terminal with `--verbose`). A successor you disagree with is yanked; the predecessor
is untouched. To read before publishing, `--withhold-rederive` then `--accept-drift` (the 0.31.1 note).

**What moves on a successor, and is not a fault.** `artifact.digest` on every one. `content_signature`
only where a module wrote `chr`-prefixed contigs on its positional tables (upstream RM363, guide § 1.22).
A re-derived `resolution.csv` can be **shorter**: 0.8 drops a pre-0.8 `not_found` row, and a subject no
source answer can host gets no row (§ 1.36). A `resolution`-layer licence row no resolution row names is
retired (§ 1.37), so `manifest.sources` and the licensing facets can move. Each successor's changelog
says the resolutions were re-derived, online or offline, and counts the drift by arm.

## 0.27.1 — no dependency moves (operator note — no sweep)

Nothing upstream moves and the catalog needs nothing; upgrade with `uv sync` from the tag. Two behaviours
an operator may notice:

- **The dataset-release probe is off by default.** Publishes and `/check` no longer ask ClinVar and the PGS
  Catalog which release they publish now, because those requests went outside the pace ledger. The
  verification record then says `dataset_currency: not_requested`. Set `REGISTRY_ENRICH_VERIFY_DATASETS=true`
  to restore the old behaviour.
- **`registry upgrade` acts on fewer modules.** A declared correction re-baselines only modules carrying the
  manifest blocks it requires. The next sweep after 0.27.1 may therefore report less to do than one before
  it would have, which is the intended change.

## 0.27.0 — upstream v0.7.3: format 0.7.1, compiler 0.7.2, enricher 0.7.3 (operator note — no sweep)

**All three tiers move by a patch, and the catalog needs nothing.** Upstream's sweep gate moved no
axis between compiler 0.7.1 and 0.7.2, and a compiler patch is not a gap, so `registry upgrade` has
nothing to find. Upgrade with `uv sync` from the tag.

**One box-side step, and only if the deployment serves `POST /drafts?source=mitomap-miss`.** RM293
corrects the derived `mitomap_miss` lane. Run the dry run first, then apply:

```
uv run registry warm-caches
uv run registry warm-caches --apply
```

The dry run marks the lane `⟳ … built by enricher 0.7.2, 0.7.3 is installed; rebuild`. `--apply`
rebuilds it and keeps the old build as `mitomap_miss.pre-0.7.3` beside it, and a second dry run
lists it as `✓`. Both were run on the dev box on 2026-09-27, against a copy of the lane: the rebuild
reported `unmintable 8, rated_miss 2`. `--apply` also provisions any *selected* lane that is missing,
so read the dry run's `to provision` line before applying.

## 0.26.2 enricher 0.7.2 (operator note — no sweep)

**The enricher moves alone; format stays 0.7.0 and the compiler 0.7.1.** The enricher runs before
the compile and changes nothing compiled, so there is no gap for `registry upgrade` to find. Upgrade
by `uv sync` from the tag and stop. The one visible change is that `/hint/variant?frequencies=true`
now answers for multi-allelic loci (see the changelog). `/api/v1/version` should read
`"registry":"0.26.2"` with format and compiler unchanged; it does not report the enricher, so the
registry version is the witness.

## 0.26.1 compiler + enricher 0.7.1 (operator note — no sweep)

**A partial cut: `just-dna-format` stays at 0.7.0, the other two tiers move to 0.7.1.** Nothing
recompiles and no signature or digest moves — a compiler patch is deliberately not a gap, so
`registry upgrade --dry-run` reports nothing to do and `--force` is not the answer either. Upgrade by
`uv sync` from the tag and stop. The one thing that changed on the wire is that `POST /check?acmg=true`
answers again where 0.26.0 on 0.7.1 was a `500` (see the changelog); no client moves.

**If you are doing the 0.7 sweep below for the first time, check out `v0.26.1` rather than `v0.25.0`
and do it once.** The recompile then runs under compiler 0.7.1 and stamps `compilation.compiler_version`
accordingly; a box that already swept under 0.7.0 needs no second pass, because the patch interval
declares no correction. After `uv sync`, `/api/v1/version` should read `"format":"0.7.0",
"compiler":"0.7.1"`.

## 0.24 format 0.7 adoption (operator note — a coordinated cut)

**Runnable as of 2026-09-12: `just-dna-format` 0.7.0 is published.** The gate that used to open this
section is met — upstream cut all three packages to PyPI, `uv.lock` is regenerated on `main`, and
`uv sync` resolves the floor. Nothing needs `UV_FIND_LINKS` any more.

**But this package is not on PyPI yet, and that ordering is the point.** 0.25.0's base dependency is
`just-dna-format>=0.7.0`, so publishing it before the instances are upgraded would make
`assert_compatible` refuse `validate`, `check`, `publish`, `import` and `download` while reads kept
working — a partial outage rather than a version skew, arming `just-module-creator`'s S20 from our
side. So the instances go first, from the tagged wheel:

    # on each box, from a checkout at the tag
    git fetch --tags && git checkout v0.25.0
    uv sync

Confirm the tier actually moved before going on — the version the box *serves* is the one that
matters, not the one in the lock. `/health` does **not** carry it; `/api/v1/version` does, and the
field is `format`. Both of these were run verbatim on 2026-09-12 before being written here:

    curl -s https://registry.just-dna.life/api/v1/version
    curl -s https://polygon.just-dna.life/api/v1/version

On that date both answered `{"api":"v1","registry":"0.18.2","format":"0.6.1","compiler":"0.6.1",…}`
— so **the live boxes are seven releases behind**, and the jump crosses what were two coordinated
cuts when they landed separately, 0.6.1 → 0.6.6 and 0.6.6 → 0.7.0.

**It is still one sweep, not three, and this is worth being precise about.** A version stamped
`0.6.1` is not `contract_compatible` with an installed `0.7.0` — the minor differs — so
`compute_gap` scores it `GAP_CONTRACT` (`services/upgrade.py:442`), and `contract` is the one scale
that acts on its own. One `registry upgrade --apply` recompiles it, under compiler 0.7.0, which
carries RM121. So the `stats.genes` fix arrives with the contract recompile rather than needing
0.20's `--force`: that fallback is superseded twice over, by 0.21 measuring the drift and by the
contract gap subsuming it here. Read 0.20's and 0.21's sections to know *what* the one sweep picks
up and how to read its output — do not run their sweeps in sequence first.

Both must report `"format": "0.7.0"` before this package is published to PyPI.

**It is a contract cut.** The format minor moves 0.6 → 0.7, so `version.contract_compatible` refuses
every client still on 0.6 — align them in the same window — and `registry upgrade` scores every
published version as a contract gap. Read the whole of this section before running step 3: one of the
steps below is new, and one of the reasons it exists is that a *patch* interval can now act too.

**1. `uv sync`, then `registry --mode <prod|test> upgrade --dry-run`.** The mode flag is on the root
callback and it is not optional on the polygon: `REGISTRY_MODE` in a unit file reaches the server
process and not your shell, which is how 0.17's own step 2 died on `test_data_on_prod`.

**2. Read what the dry run says it will repair.** New in 0.24: the sweep consults upstream's release
record (`release_records.needs_recompile`) as well as the version gap and the output probes, and names
the **corrections** a re-baseline picks up. `gene_validity.classifications` (RM108),
`gene_metrics.parquet` and `gene_metrics.signature` (RM110) are the three declared over 0.6.6 → 0.7.0.
They are narrow in reality — RM110 reaches only modules compiled from the gnomAD v4.1 constraint
snapshot. Through 0.27.0 the sweep acted on every module for them. From 0.27.1 it reads each change's
stated reach (upstream answered our **S90** with `DeclaredChange.requires`), so a module carrying no
`gene_validity` and no `gene_metrics` block is no longer re-baselined by these three. A reach upstream
does not state still acts, bounded at one PATCH per module ever; it is not a reason to skip the sweep.

**3. `registry upgrade --apply`, then run it again.** The second pass must report nothing to do. That
property is what separates the detector from a trigger that can never finish, and it is worth checking
on your own catalog: a version compiled under the release you now hold has an empty interval, so
nothing is declared and nothing acts.

**4. `registry warm-caches --all` before you decide you are provisioned.** The command reported six
lanes through 0.23 and the enricher's registry now carries **fifteen** (`alphagenome_avi` is the
fifteenth, added after this note first said fourteen), so a box that looked fully warmed may not be.
Read the count from `caches.CACHE_LANES` rather than from this sentence — that is the whole point of
deriving the set instead of writing it down.

The one that matters here is **`acmg`**: this service reads it for the `?acmg=` check, the setting
existed, and the provisioning command never mentioned it — so a deployment with no ACMG snapshot has
been falling back to a live page serving SF **v3.2** while the current list is v3.3. A lane that
cannot run unattended is reported as such and is **not** a failure.

**"A workbook you hold" was the stale part, and there is now nothing to hold.** `warm-caches` fetches
the built list:

    registry --mode <prod|test> warm-caches --checks --apply

**Why a fetch and not a build.** Upstream's only build path reads ACMG's supplementary workbook
through `openpyxl` — a `[dev]` extra there, and a dependency of no extra here — so a deployment
cannot run that build *whatever* workbook it has, and fetching the workbook would not change that.
Nor is a checkout an answer: a deployment has none. What travels is the **built** list, two small
files the pass reads with the standard library, so a box needs no new dependency. It comes from this
repo's `assets/acmg_sf/`, deliberately outside `src/` and therefore not inside the published wheel;
`REGISTRY_ACMG_SNAPSHOT_URL` repoints it at a fork, a mirror or an air-gapped copy, and an explicit
`--source acmg=<workbook.xlsx>` still wins for whoever does have the build extra.

Provenance survives the fetch: `release.json` carries the DOI (`10.1016/j.gim.2025.101454`) and the
workbook's own `source_sha256`, so a fetched snapshot says exactly what it was built from. The
workbook itself is ACMG/Elsevier supplementary material and is not redistributed. Driven end to end
over HTTP on 2026-09-12 — v3.3, 84 genes; a 404 and an HTML page served with a `200` both fail
without writing anything, since a directory holding a non-snapshot is the `partial` state
provisioning refuses to touch.

The distinction worth keeping: **v3.2 is not something we fetch by choice, it is what the only
scrapeable source publishes.** NCBI's adaptation of ACMG Table 1 is the sole machine-reachable form
and it is a year behind; a disagreement against it is as likely to be the list being old as the
module being wrong, which is why the enricher demotes those to `unverifiable` rather than
`mismatches`. Configuring the snapshot is what replaces a guess with an answer — and with neither a
snapshot nor a network the pass reports `unchecked`, a question never put rather than a negative.

**5. Re-pin anything holding an `artifact.digest`.** Every module's digest moves at a contract cut, and
from 0.7 a digest no longer reproduces across two compiles of one spec wherever a clinical-significance
concordance record is produced — those two parquets are re-derived per publish. `content_signature` did
not move on any measured module and is what `409 duplicate_content` keys on, so nothing about
identity or dedup changes. If you compare digests in CI, that comparison needs re-baselining and, for
modules with a concordance record, retiring.

**What you do not have to run.** No `rederive-signatures`: `content_signature` moved on 0 of 15
measured reference modules. No trust migration: adopting 0.7 re-judges nothing already stored, and
verdicts move only as versions are recompiled by step 3. Nothing here re-drafts a module — that is
authoring-side and `registry upgrade` has no answer for it.

**One behaviour change that can refuse a publish that used to work.** RM141 makes `validate --strict`
refuse a spec whose variants have no position after resolution, which `compile --strict` was already
going to refuse. On this service that only moves the failure earlier, and `/check` was corrected to
grade after enrichment rather than before it — but a CI job calling `/validate?strict=true` directly on
a spec that ships no `resolution.csv` will now see the error, because that endpoint does not enrich.
`/check` is the endpoint that answers "would this publish".

## 0.21 output drift (operator note — the sweep measures instead of asking you to)

**`registry upgrade` now recompiles a published version when it can *measure* that the current
compiler would derive a published field differently** — no `--force`, no reading an upstream changelog
first. Concretely: 0.20.0's gene-index re-baseline is now `registry upgrade --apply`, scoped by the
detector to the versions that actually drifted, instead of a catalog-wide `--force` that mints a PATCH
per module whether or not it needed one.

Nothing else about the command changed. A contract gap still acts, `--dry-run` still previews, `--trim`
is still opt-in and lossy.

**What it measures, and what it cannot.** For a manifest field that is a pure function of the authored
rows, the current answer can be recomputed from stored inputs with no compile — upstream's
`compiler.spec_tables` plus `compiler.module_stats`, both public since 0.6. Today one field pair is
probed, `stats.genes` / `stats.gene_count`, because that is the one a compiler patch actually moved
(RM121). The surfaces that still need a real compile — `artifact.digest` and `compilation.warnings` —
are named in the dry-run output, and `--force` is how you act on those. That is the split filed
upstream as **S62**.

**Three outputs to expect from a sweep:**

```
⇧ ns/name@1.0.1: would upgrade [output_drift] → next PATCH
· ns/other@1.2.0: unchanged patch_gap
! ns/name@2.0.0: anomaly identical_compiler_drift
…
3 version(s) sit on a different compiler patch (…). Every probed field was recomputed and is
current; what cannot be checked without recompiling is artifact.digest (the parquet bytes),
compilation.warnings.
```

(Each line's sentence, such as `stats.genes is stale: 1 gene(s) this compiler finds and the manifest does
not (CYP2C19)`, is in `run.log`, or on the terminal with `--verbose`.)

The third is an **anomaly** and the sweep deliberately will not act on it: the version was compiled by
the compiler now installed, so a recompile derives the same value again and acting would mint a fresh
PATCH on every run forever. It means something other than a compiler upgrade put a stale value into a
published manifest — investigate the stored inputs. The most likely benign cause is a symbolic-allele
row drop, which moves `stats` on the compile side and which a published manifest gives us no counter
for; that gap is upstream hint 4 on S62.

**Run `--apply` twice.** The second pass must report nothing to do. That is the property that separates
this from a trigger that can never finish, and it is worth checking once on your own catalog.

## 0.20 format 0.6.6 adoption (operator note — **not** a cut, with one re-baseline worth running)

**All three tiers go to 0.6.6, and the partial-cut era ends here.** From upstream 0.6.5 the compiler
and enricher read format symbols that exist only at that release, and upstream's own inter-package
floors are `>=0.6.6` — so `0.6.1 / 0.6.1 / 0.6.4` was the last trio that could be pinned apart. `uv
sync` installs `0.6.6 / 0.6.6 / 0.6.6`. (0.6.5 was tagged but never published to PyPI; the floor is
0.6.6 for all three and nothing resolves to 0.6.5.)

**This is not a contract cut.** The format minor stays `0.6`, so `version.contract_compatible` refuses
nobody it did not already refuse, no `artifact.digest` moves for a version already on 0.6, and there is
no `rederive-signatures` and no trust migration to run. An operator on 0.17-or-later upgrades by
`uv sync` — but read the two items below before deciding you are finished, because one of them
*is* worth a sweep and the other can refuse a publish that used to work.

**1. `stats.genes` was reading one table, and it feeds `?gene=` (upstream RM121).** Through compiler
0.6.5 the field was derived from `variants.csv` alone, so a module led by `haplotypes.csv`,
`diplotypes.csv`, `allele_function.csv` or `copynumbers.csv` published `gene_count: 0, genes: []`
however many of its rows named a gene — and this registry's gene side table is fed from exactly that
field. The modules a gene search most obviously exists for were the ones it could not find. From 0.6.6
the compiler unions the `gene` column over every authored gene-bearing kind.

**Nothing back-fills that for you, and `registry upgrade` will not.** A compiler *patch* is
deliberately not a gap (see `--force` below), so the sweep finds nothing to do and every already-
published table-only module keeps its empty `genes` list. The re-baseline is therefore an explicit
`--force`, which is precisely what `--force` means — *no gap detected, do it anyway*:

```
registry --mode <prod|test> upgrade --dry-run --force
registry --mode <prod|test> upgrade --apply --force
```

Scope it with `-m <module>` if you know which ones carry no `variants.csv`; a whole-catalog `--force`
mints a PATCH per module.

> **Superseded for the `stats.genes` half by 0.21 — see the section above.** The `--force` below was
> the correct use of a fallback and not a mistake to learn from: with nothing able to *measure* the
> drift, it was the only thing standing between an operator and a dead end, which is exactly what a
> fallback is for. 0.21 removes the dead end by measuring, so the everyday case is now plain `--apply`
> and `--force` goes back to being the exception handler. The rule worth carrying: **a fallback being
> exercised routinely is a signal the detector is missing something** — which is a different finding
> from 0.17's step 2, where `--force` was documented as the normal path *because the detector was
> broken*. Do not conflate them.

**And `--force` here is not the 0.18.0 defect returning — it is the first case that strains the rule
0.18.0 established.** That release stopped `upgrade` from needing `--force` for a *contract* gap
(0.5-compiled bytes in a 0.6 catalog), and it still does not: 0.6.1 → 0.6.6 is a patch inside one
contract, and a patch deliberately does not act, because acting on one would mint a PATCH per module
every time a dependency moved. What is new is that this patch changed a **published field the catalog
indexes**, which the "a patch changes nothing worth recompiling for" premise did not anticipate. The
fix is *not* to teach the detector that 0.6.6 is special — that is dating an artifact by a landmark,
which is what 0.18.0 removed. It is to look for the stale field itself, which is a `revalidate`
predicate nobody has written yet; see `ContractGap.acts_by_default`.

**From 0.20.1 the sweep at least tells you the bucket exists.** `upgrade --dry-run` now lists the
versions it skipped for being on a different compiler *patch*, and says that whether that patch moved
any published field is not something a version comparison can see. It still does not act on them —
`--force -m <module>` is how you act, after reading the upstream changelog for the interval. It costs a version number per module either way, so it is a decision, not
housekeeping. If you skip it, the catalog is not *wrong* — it is as findable as it was yesterday, and
every version published from here on is findable correctly.

**2. A duplicate `(source, layer)` row is now a compile error (upstream RM107).** Through 0.6.5 a
`licensing.csv`/`sources.csv` carrying two rows under one `(source, layer)` pair compiled green even
under `--strict`, with a moved `source_signature` and the two rows free to claim opposite
`commercial_use` in the one file the compile gate reads. From 0.6.6 both `validate_spec` and
`compile_module` refuse it, naming the key. Consequences in both directions:

* A publisher whose spec carries one now gets a `422` on a module that published before. Re-running the
  enricher's licensing writer collapses the pair, but it keeps the **last** row under the key — so
  where the two rows disagree, which is the case worth catching, choosing between them is the author's
  call and not a tool's.
* **A `--force` recompile of such a version will fail**, and it is an already-published module, so
  there is nothing to fix in place. `--dry-run` first, always; that is what it is for. Swept
  `data/input/`'s 27 sample specs before taking this floor and none carries a duplicate, so this is a
  hazard to check for rather than one to expect.

**And one report field is new**: `/check?literature=true` returns `titles_as_quotes` — the PMIDs whose
authored `provenance_quote` is the cited article's own title, which the grounding check cannot fail on
and which therefore inflates `quotes_found` without evidencing anything. `registry-client check` prints
it. It never moves `would_publish`.

## 0.17 format 0.6 adoption (operator note — a coordinated cut)

**This is the second contract cut, and it has the same shape as 0.11's.** `just-dna-format` and
`just-dna-compiler` move to **0.6.1** and `just-dna-enricher` to **0.6.2**, `artifact.digest` moves on
every module, and `version.contract_compatible` treats a `0.x` minor as breaking — so a 0.5 client talking
to a 0.6 server is **refused**, and the first symptom of skipping step 0 is a blanket publish
rejection with no obvious cause.

**The enricher runs ahead of the other two, and that is not a typo.** 0.6.2, 0.6.3 and 0.6.4 are all
enricher-only cuts (upstream RM101, then S39/S41–S44, then S45); format and compiler are unchanged at
0.6.1, so `uv sync` installed `0.6.1 / 0.6.1 / 0.6.4` from registry 0.18.2 through 0.19.0, and that was
the correct state for those releases (**superseded by the 0.20 section above**, where all three align at
0.6.6). The **0.6.2** floor is a hard one rather than a preference: this server's `/check` adapters
catch the unavailability subclasses it introduces, and on 0.6.1 nothing raises them — those handlers
would be dead code and an upstream outage would go back to being a `500`. **0.6.4 is not hard**, and
the difference is worth carrying: it is one fix in the ClinVar drafter, nothing this service runs, and
a deployment left on 0.6.3 is not broken. It is the floor because it is the trio the release was
tested on.

**Nothing in this document changes for 0.6.3 or 0.6.4, and that is the point of saying so.** Neither
moves a schema, a signature or a digest, so an operator already on 0.6.1/0.6.1/0.6.2 upgrades by
`uv sync` and stops — there is no revalidate and no re-baseline to run. In particular, upstream's note
that ClinVar-drafted modules published before 0.6.3 need a **re-draft** is not a job for step 2 below:
drafting happens where the spec is authored, this registry has no drafter, and recompiling an
already-drafted `variants.csv` reproduces exactly the rows the drafter dropped.

**And "needs a re-draft" turned out to be an incomplete instruction — 0.6.4 is upstream measuring the
half 0.6.3 did not claim to have measured (S45).** The two 0.6.3 drafting fixes remediate differently.
S44 *skipped* rows, so a re-draft recovers them exactly: a stale ClinPGx module of 18,691 rows
re-drafts to 18,895 with 0 missing and 0 stale, which is a fresh draft. S41 *wrote rows under an
identity that has since moved*, and drafting **appends and never mutates** — so re-running the fixed
drafter over the same spec adds the coordinate-keyed rows **beside** the collapsed rsid-only row they
replace, rather than instead of it. On `MLH1` at `min_review_stars=2`: a stale module of 996 rows
re-drafts to **1,061** where a fresh draft is **1,030** — 0 identities missing, but **31 rows a fresh
draft does not contain**, and the stale one carries the mislabelled expansion. A re-draft in place
leaves the module worse-formed than either the old one or a new one.

So the remediation to pass on to a publisher is a **fresh spec directory, reconciled against the old
module** — not a re-draft of the directory they have. From 0.6.4 a re-draft at least *names* the
superseded rows (`_superseded_rsid_rows` reports them after the append) but deliberately never removes
them: by the time a re-draft runs, a drafted row is authored material whose `genotype`, `state` and
`conclusion` a human may have curated, and deleting curated work to repair a drafting defect is a
trade only the author can make.

**There is no registry-side detection to build here, and the reason is worth recording before someone
tries.** The superseded rows are invisible from inside a published module: a coordinate-identity row
carries no `rsid`, so the obvious predicate — an rsid-only row whose rsID also appears on a coordinate
row — finds **0 of the 31**. Only the running pass can tell, because only it holds the set of rsIDs it
is writing by coordinate this run. A facet, a `revalidate` check or an `upgrade` gap test would all
report clean on an affected module, which is worse than not having one.

**Install `0.6.1`, never `0.6.0`.** Upstream cut 0.6.0 on 2026-08-17 and 0.6.1 the next day with eight
defects fixed; this repo's floors name `0.6.1` and `uv sync` will refuse the older one. It changes no
schema surface, so nothing in the sequence below moves — the reason it is a hard floor rather than a
preference is that one of the eight (RM95) let a non-vocabulary `measure_kind` spelling into
`content_signature`, and a signature is the one thing here that cannot be taken back: it claims a
global `409 duplicate_content` slot that only a purge frees. Two others land on this service's own
endpoints; `docs/CHANGELOG.md` § 0.17 names all four.

Do the whole sequence in one maintenance window. It is shorter than 0.11's, and the reason is worth
knowing before you start: **`content_signature` does not move.** Upstream measured 0/11 over the
reference corpus and this repo's suite checks the consequence. So there is **no `rederive-signatures`
step**, no risk of merged dedup claims, and no version loses its `409 duplicate_content` slot.

**Every command below takes `--mode`, and on the polygon you must pass it (0.17.1).** A deployment
sets `REGISTRY_MODE` in its unit file or compose env, which the server process inherits and your shell
does not — so `registry upgrade` run by hand on the polygon applies *production's* rules to the test
box's catalog. Spell it: `registry --mode test upgrade --apply`. The flag goes before the
subcommand, and `revalidate`/`upgrade` echo `mode=… db=…` up front so a wrong one is visible before it
refuses anything. On production the default is already right and the flag is optional.

**0. Bump clients to 0.6 first.** Same rule as 0.11, same failure if skipped.

**1. `registry revalidate --recompile-check` — before anything else, and read the report.**
This is the step that is new in kind rather than a repeat. 0.6 tightens two checks that can refuse a
spec which published perfectly well at 0.5.4:

- **RM50** — a `PMC ` id in a `pmid` cell. `PMC 3110566` used to be accepted as PMID 3110566, which
  is a real id for an unrelated article.
- **RM48** — a wrong-build coordinate: a position past its contig's end, or a contig only the other
  assembly names. It is arithmetic rather than judgement, so it is an error in **both** modes and
  `--strict` is not the switch that turns it off.

Neither fired on the upstream corpus, but neither had to: the point is that your catalog is not that
corpus. A version that fails here cannot be recompiled by step 2, so find them now and notify their
publishers, rather than discovering it a third of the way through a catalog-wide sweep.
`just-dna-enricher hint recover` reports which rs-number GRCh37 dbSNP records at a coordinate, which
is the diagnostic for an RM48 refusal.

**2. `registry upgrade --apply --limit N` — the digest re-baseline.** Every module recompiled
under 0.6 gets a different `artifact.digest`, exactly as 0.5 did to 0.4. This is a one-time,
catalog-wide event and it is not corruption: `upgrade` re-publishes as a new PATCH and never mutates
the predecessor, so old versions stay published and verifiable and a client pinned to one is
unaffected. Only a client tracking `latest` sees new bytes, which is what a new PATCH means. With
enrichment in the loop this is still the longest-running operation the registry has — batch it.

**`--force` is no longer needed here, and the history of this line is worth two minutes (0.18.0).**
It first read `--apply` alone; driving the real `v0.5.4` reference corpus showed **five of eleven**
skipped as no-ops (`apoe_epsilon`, `cyp2c19_star_alleles`, `hfe_compound_het`, `htt_repeat_expansion`,
`slco1b1_simvastatin`) with their digests still on the 0.5 parquet shape, so the line was corrected to
`--apply --force`. That was the wrong repair: the tool could not see a gap it had everything it needed
to compute, and the fix belonged in the tool. `upgrade` now compares each version's
`compilation.compiler_version` stamp against the installed compiler, under the same rule that refuses a
0.5 client on a 0.6 server — so a stale parquet is found the way a stale client is, and those five
upgrade under plain `--apply`.

What `--force` means now is what its name says: recompile where there is **no** detectable gap. Two
cases. A version already on this contract (you are re-emitting for some other reason). And a version
whose compiler cannot be identified — a foreign `compiled_by`, or a stamp the compiler wrote as
`unknown`. Those are **counted and named** in the summary rather than silently skipped, because
"unidentifiable" and "up to date" are the same silence otherwise, and that silence is what made this
step wrong for two releases. Aim `--force -m <module>` at them once you know what they are.

A compiler **patch** difference is deliberately not a gap: it moves no schema, so acting on it would
mint a new PATCH per module to record a dependency bump, and the next upstream patch would start the
sweep over. `--force` is the switch for that too, if you ever want it.

This is the same distinction § "Upgrading a stale module" draws between an additive-column upgrade and
a schema-only migration; 0.6 needs the second for the whole catalog and the first for whatever
`revalidate` also flagged. Both are now detected, so one command does both.

**And back-population *does* move `content_signature`, which is not a contradiction of §0's promise.**
0.6 moves no signature — measured 0/11 upstream, and 0/11 again here through this registry's own
publish path. What moves one is the **0.3** back-population that `upgrade` applies on the way past: it
rewrites authored cells (`direction`/`stat_significance`/`clin_sig` derived from the legacy
`state`/booleans), and rewritten authored data is by definition new content. Six of the eleven are in
that state, carrying 2 to 328 upgradable rows each. Two consequences worth knowing before you start:

- The successor claims a **new** `409 duplicate_content` slot; the predecessor keeps its own. Nothing
  is lost and nothing is merged, but a re-publish of the *original* data under another name is still
  claimed by the version that already holds it.
- A consumer keying on `content_signature` to mean "same authored data" sees the upgraded version as
  different data, correctly — the cells really did change. This is why the migration is a new PATCH
  rather than an in-place fix.

**What you do *not* have to run, and why.**

- **No `rederive-signatures`.** *The contract* moved no `content_signature` — measured 0/11 upstream and
  0/11 again through this registry's publish path. Running it anyway is not harmful, but it is a long
  read of every stored spec to confirm nothing changed. Note this is a different statement from step 2's:
  the **0.3 back-population** does move a signature on the six corpus modules that carry legacy
  `state`/boolean cells, because it rewrites authored data. `rederive-signatures` recomputes a signature
  from unchanged bytes; `upgrade` changes the bytes. Neither is the other's substitute.
- **No trust migration**, unlike 0.11.3. The trust rule *did* change — it reads RM44's counts now
  instead of matching warning prose — but only for manifests that carry the new counters, and no
  version already in your catalog does. The pre-0.6 branch is the 0.5 rule unchanged, asserted
  exhaustively over the 24-shape pre-0.6 space in `tests/test_format_06.py`. Stored verdicts move
  only as step 2 recompiles versions.
- The schema migration (new fact-table columns) runs itself on first `init_db`, i.e. on
  `registry serve` startup. It reads `manifest_json` only and backfills every existing row to "no
  such table", which is honest rather than a downgrade: `gwas_effects.csv` did not exist when those
  modules were compiled.

**What visibly changes after step 2.** Expect these and do not treat them as regressions:

- **Some PGx modules flip from `trusted: false` to `true`.** Compiler RM43 ships a positional fill:
  rsID-keyed rows in `haplotypes.csv`/`pharm_variants.csv`/`heteroplasmy.csv` now take coordinates
  from `resolution.csv`, so tables that joined to no VCF now join. The reference CPIC example goes
  from 0 of 106 rows placed to 106 of 106. Nothing about those modules changed; the compiler learned
  to do what the warning had been complaining about.
- **`resolution_subjects` and the positional counters appear** on `/modules` and version lists. On a
  version compiled before 0.6 they are `null`, which means *not measured* and is **not** `0`.
- **`licensing.csv` becomes the stored spelling** of the licence ledger. An upload under either name
  keeps working; `sources.csv` is renamed on the way in, because 0.6 deprecates it for removal at
  format 1.0 and a published manifest is immutable — left alone, every publish would carry a
  deprecation warning forever. A spec carrying **both** spellings is now refused (`422`) instead of
  preferring one, because the 0.6 compiler raises on the collision rather than picking.
- **The readme and the machine-written sidecars are downloadable**, since format 0.6 attests them
  (`manifest.readme`, `manifest.derived`). `/files/{path}` and the tarball serve what the manifest
  records, so this needed no change to the guard — and `download(include_inputs=True)` now returns a
  module that recompiles where it lands.

**If a publisher asks why their module suddenly warns about a closure**: 0.6 warns when a spec
records none (`just-dna-compiler close`). It is a warning in 0.6 and a gate only at 1.0. It does not
block a publish and there is nothing for an operator to configure.

## 0.12 deployment modes (operator note)

**Existing production deployments need no change.** `REGISTRY_MODE` defaults to `prod`, and that is the
strict side: production refuses `test-`prefixed data and serves no delete verb. An unrecognised value
refuses to boot rather than guessing.

**Standing up the polygon** (`polygon.just-dna.life`): same image, `REGISTRY_MODE=test`, its **own**
`REGISTRY_DB_PATH` and artifact storage — never production's. It listens on **8100** by default (prod
8000), a hundred apart so a misdirected client is refused rather than answered by the wrong catalog.
`registry serve` prints the mode and, on a polygon, the three behaviours that differ.

What the polygon does differently, and nothing else does: it accepts test-prefixed data, scopes
`409 duplicate_content` to the publishing account, and serves `DELETE` on modules and versions
(authenticated, namespace-scoped). Note the deliberate consequence — a polygon run cannot prove a
*cross-account* duplicate would be refused on production.

**Cleaning historical test data from production.** The new guard is prospective only: it refuses new
test-prefixed publishes and does nothing about what is already in the catalog. Stop the server and run
`registry purge-test-data` (a dry run) first, read the plan, then `--apply`. A prefix-matching module
sitting in a *production* namespace is reported and skipped — it may be a real published module — and
`--include-prod-namespaces` is the explicit opt-in. A production version authored by a purged account is
kept and only loses its `published_by` pointer.

**Backups now happen on their own.** Every destructive command snapshots the DB first, to
`backups/registry-NNNNN-<utc>-<reason>.db` beside the DB (`REGISTRY_BACKUP_DIR` to move them). The index
only counts up and never overwrites, so snapshots accumulate — put them somewhere with room, and prune
deliberately. `registry list-backups` / `restore-backup`. A snapshot is the **index, not the artifacts**:
restoring past a purge that removed artifact bytes gives rows pointing at storage keys that are gone.

## 0.11.3 trust re-projection (operator note — automatic)

Nothing to run. Starting the server applies `_migrate_0_11_3_trust`, which re-projects the `trusted`
column for versions whose stored value was computed under the pre-0.11.3 rule. It reads
`manifest_json` only — no storage, no network — which is why it is a migration rather than an ops
command, and it is idempotent.

**What visibly changes**: PGx and other table-only modules that previously showed as trusted now show
`false` (the compiler reported a table no VCF can join by position) or `null` (nothing was ever
resolved, so we have no verdict to offer). Nothing is republished and no `artifact.digest` moves —
the manifests were always right, and only our reading of them was wrong. Expect the log line
`0.11.3: re-projected `trusted` for N version(s).` once, then never again.

If a module drops to `false` and you disagree, the fix is authored coordinates in the positional
table (or upstream RM43, which would let the compiler apply `resolution.csv` to those tables) — not a
registry setting. rsid-only identity stays legal and still publishes; the facet is a statement about
joinability, not a gate.

## 0.11 reference caches + content-hash re-signing (operator note)

0.11 adopts format/compiler/enricher **0.5**, and two of its changes need a deliberate act before the
server is correct. Do both in the same maintenance window.

**0. Bump clients to 0.5 first.** The version guard treats a `0.x` minor as a breaking contract
change, so a 0.4 client talking to a 0.5 server is refused. Skipping this makes the first symptom a
blanket publish rejection with no obvious cause.

**1. `registry warm-caches --apply`.** Publish now enriches before it compiles, and with
`REGISTRY_COMPILE_STRICT` on (the default) a server holding no reference snapshot **cannot publish an
rsID-authored module at all** — it refuses rather than emitting a partial artifact. `/check` still
answers `200`, with the shortfall as a note: a snapshot is what makes *offline* resolution possible,
and an online run reaches live Ensembl without one. The dry run (`--dry-run`, the default) reports what the running
server would find, so it doubles as a health check. Already running just-dna-lite on the same host?
Point `JUST_DNA_PIPELINES_CACHE_DIR` at its cache and reuse it.

**2. `registry rederive-signatures --apply`.** 0.11 replaced the registry's own manifest-inputs
Merkle root with the compiler's canonical row-level `content_signature`. The new value cannot be
computed from a manifest — it reads the authored CSVs out of storage — so it is an ops command rather
than a schema migration. Until it runs, versions predating 0.5 carry an empty signature and drop out
of the dedup gate: publishing stays *safe* (nothing false-positives) but is *incomplete* (a genuine
re-list of old data under a new name would not be caught).

Read its report before applying. **Splits** are benign and expected — two modules differing only in
`defaults.curator` used to hash equal, so anything previously refused as `duplicate_content` against
one of them is now publishable. **Merges** are not: they mean two already-published modules will now
be considered duplicates of each other, so the next version of one gets a 409. The command refuses to
apply a merge without `--allow-merges`.

**3. Measure before you tighten.** `registry revalidate --recompile-check` enriches and
strict-compiles every published version exactly as a publish would, and reports `strict_blocked` for
the ones a strict flip would stop accepting. Run it, fix or notify, *then* leave
`REGISTRY_COMPILE_STRICT=true`. Running a migration off `REGISTRY_COMPILE_STRICT=false` is the
supported path in the meantime.

**On the digest re-baseline.** 0.5 moved `variant_key` onto the VRS allele identity, so every module
recompiled under it gets a different `artifact.digest`. This is a one-time, catalog-wide event and it
is not a corruption. `registry upgrade` re-publishes as a new PATCH and never mutates the
predecessor, so old versions stay published and verifiable and a client pinned to one is unaffected;
only a client tracking `latest` sees new bytes, which is what a new PATCH means. Use
`registry upgrade --apply --limit N` to batch it — with enrichment in the loop it is the
longest-running operation the registry has.

## 0.9 default DB path moved (operator note)

The 0.9 `marketplace → registry` rebrand changed the **default** `db_path` from `data/marketplace.db`
to `data/registry.db` (local backend). If you deployed on the default, adopt the existing DB before
starting 0.9:

```bash
mv data/marketplace.db data/registry.db     # or set REGISTRY_DB_PATH=data/marketplace.db (.env.template)
```

The schema itself is migrated **additively in place** the first time `init_db` runs — i.e. on
`registry serve` startup, or `registry init-db` (adds `funding_url`, account `type`, `org_members`,
`versions.published_by`; renames role `contributor→member`). Read-only CLI ops (`export-keys`) now
also run that migration and **refuse a missing/empty DB** (showing the resolved path + the
legacy-`marketplace.db` hint) instead of creating a stray empty file. The server **refuses to boot**
if `registry.db` is absent while a non-empty `marketplace.db` sits beside it (`validate_db_path`).

## 0.9.0 RBAC migration (operator note)

0.9.0 renamed the namespace role `contributor` → `member` (migrated in place by `init_db`) and made
authorization capability-based. **This tightens permissions:** an old `contributor` could
amend/yank *any* version in the namespace; a `member` can only amend/yank versions **it published**
(`versions.published_by`). To restore broad rights for someone, grant them `admin`
(`registry add-member <ns> <account> --role admin`). Also: versions published **before** 0.9.0 have
no recorded author, so only `admin`+ can amend/yank them (fail-closed). Orgs (`type='org'`) now have
members whose role cascades to org-owned namespaces — see the org endpoints/CLI. No artifact or
manifest is affected; this is a DB-projection + authorization change only.

---

`just-dna-registry` pins a `just-dna-format` / `just-dna-compiler` contract version. Bumping it
can tighten a validator (the archetype: `StudyRow.pmid` gaining a `PMID_PATTERN` rule in 0.2.0).
This doc is the agreed procedure for such events, so a contract bump can never silently strand
published modules.

## What is and isn't at risk

A contract bump does **not** break anything already deployed:

- **Published manifests are immutable and stay valid.** They were compiled under the contract in
  force at publish time; `artifact.digest` is unchanged; existing installs keep verifying by digest.
- **Every version self-declares its contract** — `compilation.compiler_version` (e.g.
  `"just-dna-compiler 0.2.0"`) and `schema_version` are in each manifest. Since 0.18.0 `upgrade` reads
  that first field rather than asking an operator whether a re-baseline is due; this line was already
  true when the detector was a one-era landmark test, which is what makes the old version of it a
  missed opportunity rather than a missing capability.
- **Spec inputs are retained** — `module_spec.yaml` / `variants.csv` / `studies.csv` are stored as
  `inputs[]`, so any version can be re-validated on demand.

What *is* at risk: a **re-compile / re-publish** of an old spec under the new server, and **catalog
truth** — knowing which published modules would fail *today's* contract.

## The mechanism

1. **Prefer additive, verbatim-preserving changes.** 0.2.0's PMID rule keeps the original string and
   only rejects references with no PMID token at all (e.g. a bare dbSNP URL, which grounds zero
   studies anyway). Audited against the Gen-I corpus → nothing published was invalidated.
2. **Audit with `registry revalidate`.** It re-runs the *current* `validate_spec` over every
   published version's stored spec inputs and reports `ok` / `upgradable` / `needs_upgrade` /
   `skipped` (spec inputs not retrievable). Published artifacts are never touched.
   - `needs_upgrade` — the spec no longer **validates** (a tightened rule, e.g. the 0.2 PMID pattern).
   - `upgradable` — the spec still validates, but one or more variant rows can be **losslessly
     back-populated** to an *additive* contract (the 0.3 `direction`/`stat_significance`/`clin_sig`
     axes, derived from the legacy `state`/booleans). Optional-but-recommended.
   - `--set-flag` persists a non-destructive `needs_upgrade` flag on both (surfaced in the versions
     API as `needs_upgrade: true`). The version stays fetchable and keeps verifying.
   - `--check-pmids` additionally verifies each study PMID resolves at NCBI E-utilities (the online
     "curl validator"). This is a **registry ops** call — the contract libs stay strictly offline;
     `just-dna-format` only does the cheap regex (`extract_pmids`).
3. **Upgrade a flagged version** by re-publishing, never mutating old bytes:
   - **Additive-column upgrades (0.3) are automated: `registry upgrade`.** It applies the format's
     own `VariantRow.upgraded()` derivation to the stored `variants.csv` (back-populate
     `direction`/`stat_significance`/`clin_sig`, trim `state` to its derived legacy mirror), then
     re-publishes as the next PATCH through the normal server-side compile path. Dry-run by default;
     `--apply` publishes. Scope with `-n`/`-m`. **Only a module's latest non-yanked version is
     upgraded** — the original is immutable and stays drifted, so an older version already superseded
     by a newer one is skipped (and `revalidate` reports it `superseded`, not `upgradable`).
     Idempotent: once the latest is on-contract, re-running does nothing (no endless patch chain).
   - **Schema-only migration is plain `registry upgrade` too, since 0.18.0.** After a contract minor
     that only moves the parquet shape (e.g. 0.3→0.4), an already-on-contract module has no
     back-population to do — but it *does* have a stale parquet, and the planner now sees that by
     comparing the version's `compilation.compiler_version` stamp against the installed compiler. So
     one command brings a whole catalog onto the new shape; it is non-lossy (the authored data is
     unchanged, only the compiled `artifact.digest` moves) and it is idempotent, because a version this
     server compiled is not a gap. `--force` (aka `--recompile`) remains for the two cases no
     comparison can settle: a version already on this contract that you want re-emitted anyway, and one
     whose compiler cannot be identified — those are counted and named in the summary rather than
     skipped in silence.
   - **Columns/keys the new contract rejects need `--trim` (LOSSY, so `--force`-gated).** 0.4 made
     the row models *and* the `module_spec.yaml` blocks (`module:`/`defaults:`/`panel:`/`authorship:`
     + top level) `extra="forbid"`; older lax schemas only *warned* on an unknown column/key, so a
     pre-0.4 `variants.csv`/`studies.csv`/`module_spec.yaml` can carry one a 0.4 compile now rejects.
     Without `--trim` such a version is reported **blocked** (never crashes the planner);
     `registry upgrade --trim --force` drops the offending columns/keys so the spec compiles. It
     discards data, hence opt-in and manual. (The registry-owned `module.version` etc. are not
     trimmed — the always-on strip handles them non-lossily.)
   - **Validator-failure upgrades** stay a manual transform + publish: apply the fix to the spec
     inputs (for PMID: `extract_pmids` → digit-only; drop or fix references that don't resolve
     online), then `registry-client publish … <new PATCH version>` under the new contract.
   - Either way the predecessor stays fetchable (existing installs keep working); yank it once the
     successor is live if you want it out of `latest`/listings.
4. **Out-of-digest assets never trigger this.** `logs`, `provenance`, and `logo` are hashed but
   excluded from `artifact.digest`; a logo change is a PATCH via `amend-logo`, not a re-publish.
5. **Registry-owned keys are normalized, not a drift class (0.4).** 0.4 made the `module:` block
   `extra="forbid"`, which would otherwise reject the `module.version` (and `namespace`/`owner`/
   `canonical_id`) that every pre-0.4 spec archive carried — keys the registry fills itself. The
   server strips that registry-owned set from the authored `module_spec.yaml` before validate/compile
   on every path (publish, import, upgrade) and before the `revalidate` check
   (`strip_registry_owned_keys`), so a legacy `module.version` alone reads as `ok`, not
   `needs_upgrade`, and the pre-0.4 corpus imports/upgrades cleanly. This is a permanent, contract-
   independent normalization (the registry is the identity authority), not a per-bump migration step.

## Boundary: where the network lives

The contract libraries (`just-dna-format`, `just-dna-compiler`) are a stated no-network zone. So:

- **Regex validation** (does the string carry a PMID token?) → `just-dna-format` (`PMID_PATTERN` /
  `extract_pmids`).
- **Existence verification** (does the PMID resolve at NCBI?) → registry ops
  (`services/pmid_check.verify_pmids`, reached via `revalidate --check-pmids`) or the authoring tier.
