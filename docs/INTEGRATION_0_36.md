# Integrating registry 0.36 — what changed against 0.35

For the registry's consumers: **just-dna-lite**, **just-dna-pipelines**, **just-module-creator** and anyone else who
calls the REST API or `RegistryClient`. Written on 2026-12-23, after the fact, for whoever still moves through 0.36:
both servers have been on 0.39 since 2026-12-21, whose note ([INTEGRATION_0_39.md](INTEGRATION_0_39.md)) describes the
whole surface. The operator's procedure is in [UPGRADE.md](UPGRADE.md), section 0.36.

**What 0.36 is.** The registry minor that adopts format 0.10 (`just-dna-format`, `-compiler`, `-enricher` `>=0.10.0`),
published 2026-12-06, with patches 0.36.1 and 0.36.2 the day after.

## 1. What you must change

**The contract handshake.** A client on format 0.9 gets `HTTP 409: just-dna-format contract mismatch` on every guarded
call (check, validate, publish, import, download) against a 0.36 server. Move the registry client and the format
package together. **For our two servers go straight to 0.39 or later**: they speak format 0.12 now and refuse a 0.36
client. For a 0.36 server of your own, pin `just-dna-format<0.11` as well: 0.36 does not cap its format pins, so a fresh
install resolves a later format and is refused.

**New closed members.** A 0.9 reader refuses 0.10 output: six new warning codes, `provisional` gene-validity grades and
the `hla_allele_assignment` check. Read them through the format package you pin, never through a copy of the list.

## 2. Client surface

Unchanged: no method was added, removed or given another signature.

## 3. What you may now use

- **`POST .../derived?passes=strchive-validity`** grades repeat loci as `gene_validity.csv` rows, submitter `STRchive`.
  It reads the server's snapshot whatever `offline` says, and answers `unavailable` where there is none.
- **An offline run checks reference alleles and left-aligns indels**, on a server that holds the bound reference FASTA
  (ours do). `/check?offline=true` can therefore report a `ref_mismatches` entry it could not see before.
- **`compares: gene_key` on a lane lookup is exact since 0.36.2**: it folds a symbol as upstream's `gene_key` does,
  outside ASCII too.

## 4. What you can ignore

`registry upgrade`, `warm-caches` and the held re-derivations are the operator's. **One line of the 0.36.0 changelog is
wrong**: the `ipd_imgt_hla` lane never answered keyed lookups. Since 0.39.2 the route says so, `404 lane_not_available`.
