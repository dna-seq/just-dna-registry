**just-dna-registry, where it stands** (kept by the pm; updated 2026-12-10)

0.36.2 is released (2026-12-07); both servers serve 0.36.0 on upstream 0.10 (read 2026-12-10). Offline, the three ClinVar-scale modules re-derive in 22 minutes together, where the last online run took 13.5 hours; the one upgrade sweep per box waits only on the person's go.

**Results**
- ✅ Re-derivation cost (timed on the server, 2026-12-07, nothing published, zero outbound connections): cardio 3.3 min, cancer 5.2 min, pathogenic 13.4 min. Two of the three refuse at the strict compile over a handful of variants, held and kept by the sweep, and gone upstream.
- ✅ 0.36.1 and 0.36.2: the sweep's first line says an indel module is held only where it is; a lane lookup comparing genes `by gene_key` now casefolds as upstream's reader does. Client surface unchanged.
- ✅ 0.36.0: upstream 0.10 on all three tiers. `warm-caches` provisions NCBI's GRCh38 reference FASTA and its index, and once all 25 primary contigs bind it is the one sequence source of every enrichment, so a re-derivation reads no sequence over the network and a module with an indel re-derives offline. A held re-derivation now survives an enricher patch that upstream records as changing none of its tables. `POST .../derived` runs the STRchive grade pass, and the new HLA-names lane answers keyed lookups once a box builds it. Client surface unchanged.
- ✅ 0.35.0: upstream 0.9 on all three tiers; a lane lookup compares a key the way the lane's own reader does (gene case, `;`-joined cells, rsIDs) and says which compare ran (S36); a variant hint reads a lane this box does not hold from its published repo and says the route. (0.34.4's `compat` extra rides in it; 0.34.4 itself never went to PyPI.)
- ✅ Deployed (2026-11-26): both servers moved to a new host under the supervisor, 17 of 17 snapshot lanes present on each, daily backups; the keys leaked on 2026-10-08 are rotated and answer 401.
- ✅ 0.34.3: upstream 0.8.10 on all three tiers, which fixes the last cause behind the refused ClinVar modules, so the production upgrade can run. (0.34.4, the `compat` extra for a CPU without AVX2, runs on both servers from the tag; whether it goes to PyPI or folds into 0.35 is on the desk.)
- ✅ 0.34.2: a supervised box runs from PyPI through `uvx`, with no git clone, in the folder it starts in and on that folder's `.env`, installing exactly the lock the release was tested on; a move installs first and restarts in seconds.
- ✅ 0.34.1: a key holder rotates their own key over the API or from the client, writing the new key back into a `.env` without showing it; the server floors upstream 0.8.9, which fixes two of the three causes behind the refused ClinVar modules; and one supervisor per folder.
- ✅ 0.34.0: a site admin moves a box to another release, or back, with one API call, and a move that does not come up rolls itself back.
- ✅ 0.33.1: a compile refusal after a re-derivation keeps the re-derived spec, so a retry compiles it without spending the online requests again (while the enricher and the snapshot release are unchanged).
- ✅ 0.33.0: a lane lookup says which release it read, and when read remotely which commit; changing a review's verdict clears the owner's pin, so `curated` never counts a verdict the owner has not read.
- ✅ 0.32.1: a snapshot pulled before 2026-11-08 is repaired by a plain `warm-caches --apply`, and a lane lookup by positions matches them as pairs, never as every chromosome against every position.
- ✅ 0.32.0: a lane lookup states its licence terms; the server says which live sources it has switched off; a key says every namespace it may publish to and every org it is in; `/variants` accepts any spelling of a variant and says when a key matched nothing; a status route for a running upgrade; and `curated` counts only a `verified` review from outside the namespace, so neither a self-review nor a pinned critique reads as curation.
- ✅ 0.31.1: a re-derivation now publishes and reports how many modules have drift to read; an operator can hold results back for review and publish them later without going online.
- ✅ 0.31.0: which modules say what about one variant or gene, with a marker where two modules disagree. It moves to upstream 0.8.6, which logs the rsIDs a re-derivation drops.
- ✅ 0.30.1: on upstream 0.8.5, and the upgrade sweep says which modules need their data re-derived and why (written before format 0.8, against an older Ensembl release, an upstream correction since, or cannot tell).
- ✅ 0.30.0: the caching proxy, lane by lane and pass by pass; lookups by key from every held lane, whole restricted snapshots never handed out.
- ⚠ Upstream won't declare corrections like RM438 in its release records before 0.10 (their RM441, moved from 0.9 on 2026-11-16), so 0.30.1 measures that one directly.

**Next**
1. The one upgrade sweep per box, on 0.36: production 22 of 24 publish and 2 are held (the two compile refusals above); the polygon 48 of 48. The `--apply` waits on the person.
2. Upstream 0.11 (a fix minor, not yet cut): its adoption is sized from the liaison's map at the cut. The ClinVar-GKM snapshot is republished from the line 0.10 reads and re-pulled on the server.
3. Scoped re-derive (RM467) is not taken: offline, a whole-table re-derive costs minutes. It reopens if one passes an hour.
4. Remote lane reads: 0.35's hints read remote lanes through upstream's own reader; moving the lane proxy's remote read onto it is the lead's.
5. An Ensembl range read (S37) rides in the release that floors upstream at 0.12.
