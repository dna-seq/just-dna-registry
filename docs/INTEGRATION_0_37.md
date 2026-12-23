# Integrating registry 0.37 — what changed against 0.36

For the registry's consumers: **just-dna-lite**, **just-dna-pipelines**, **just-module-creator** and anyone else who
calls the REST API or `RegistryClient`. Written on 2026-12-23, after the fact; the surface today is
[INTEGRATION_0_39.md](INTEGRATION_0_39.md)'s. The operator's procedure is in [UPGRADE.md](UPGRADE.md), section 0.37.

**What 0.37 is.** A registry minor on the same format, 0.10, published 2026-12-10. No contract move: a 0.36 client works
against it. (Our two servers speak format 0.12 now and refuse both: there, use 0.39 or later.) Its format pins are capped (`>=0.10.0,<0.11`), so a fresh install no longer resolves a format the server
refuses.

## 1. What you must change

Nothing. **If you asked for a variant by rsID alone, take it for this fix**: before 0.37 `RegistryClient.hint_variant(rsid=...)`
always failed with `422 int_parsing`, because the client sent its unset arguments as empty ones.

**If you read a miss in `hint_variants` as an absence, stop.** It asks the server's snapshots alone unless you pass
`offline=False` and a token, so an unanswered key is unchecked. Only the documentation changed.

## 2. Client surface

Three new methods, nothing else moved: `seqrepo_ping()`, `seqrepo_metadata(identifier)` and
`seqrepo_sequence(identifier, start, end)`.

## 3. What you may now use

**GRCh38 bases, with no FASTA of your own.** `GET /api/v1/seqrepo/1/ping`, `/metadata/{id}` and `/sequence/{id}` follow
seqrepo-rest-service's paths, so point a client that mints VRS ids there:
`seqrepo+https://module-registry.just-dna.life/api/v1/seqrepo`. It works for vrs-python's `SeqRepoRESTDataProxy` and for the
enricher's `SequenceProxy`, and needs no token.

- Ids are `ga4gh:SQ....`, `refseq:NC_...` or `GRCh38:chr1`.
- One window is at most 20,000 bases (`422 window_too_large`), and a caller gets 36,000 requests an hour. An indel takes
  3 requests through the enricher's minter and at worst 45 through vrs-python's `normalize`.
- `503 reference_unavailable` means the server holds no bound FASTA. It never fetches one for you.

If you only want the ids and not the bases, `POST .../derived` runs the enrichment on the server and returns
`resolution.csv` with them filled in.

## 4. What you can ignore

`registry upgrade --online` and `--dry-run --compile` are the operator's.
