**just-dna-registry, where it stands** (kept by the pm; updated 2026-12-03)

0.35.0 is released (2026-11-28) and both servers serve it, on upstream 0.9 (measured 2026-11-29, 21:56 CET). The upgrade sweep waits, by the person's decision of 2026-11-28, for upstream 0.10's local reference sequence.

**Results**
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
1. Upstream 0.10 adoption: a re-derivation reads reference sequence from a local copy instead of one HTTP read at a time (the person, 2026-11-28: a ClinVar-scale re-derive is 13-30 h of those reads, "a scaling blocker"). The reference download and its setting are built on the registry's `0.36` branch; upstream answered both asks in 0.10 (the local source reaches a caller's resolver, and a FASTA index writer). Upstream 0.10.0 is cut and waits on its PyPI publish; the registry's wiring and timing follow it.
2. The one upgrade sweep per box, on 0.10: production re-derives cardio, cancer and pathogenic and republishes superhuman; the polygon republishes thrombophilia. The three keep serving 2.0.0 meanwhile.
3. Re-derivation cost: RM467 (scoped re-derive) is in upstream 0.9 and not yet taken; RM468 (online-answer store) and RM441 (release records declaring re-derivation) are in upstream's 0.10.
4. Remote lane reads: 0.35's hints read remote lanes through upstream's own reader; moving the lane proxy's remote read onto it is the lead's.
