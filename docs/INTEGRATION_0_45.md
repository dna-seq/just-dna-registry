# Integrating registry 0.45 — what changes against 0.44

**Complete for 0.45.0.** § 4 says what changed since the preview. Built on upstream's 0.15.0, all three packages from PyPI. For **just-dna-lite**,
**just-module-creator** and anyone else who calls the REST API or `RegistryClient`. Upstream's own list is their
`docs/INTEGRATION_0_15.md`; this page names an item of theirs only where it changes an answer of ours.

## 1. What you must change

- **Move to format 0.15 first, then to this release, a server and its clients together.** A 0.14 client is refused by a 0.45 server on
  every call that checks the contract, and refuses a 0.15 manifest that carries one of the new warning codes or skip reasons.
- **State `species` in `module_spec.yaml` when the module's `genome_build` is an animal's assembly.** Without it a publish,
  `/check`, `/derived` and `/drafts` answer `422 species_unstated`, the last three before anything is charged. The body carries `genome_build` and
  `species_to_state`, the taxon to add. 0.44 ran and noted that its answers were about humans. A module that states its organism is
  treated as in 0.44, and a human module needs nothing. `/validate` answers `200` with `valid: true`, `would_publish_module_level: false` and
  the reason in `warnings`.
- **If you keep your own list of authored file names, add `sv_extents.csv`**, or a re-upload loses it. Its parquet is `sv_extents.parquet`.
- **If you branch on a pass's `status` in `/derived`'s `check.json`**, `gwas-summary-stats` now answers `unavailable` (re-run) or `retired`
  (re-running will not help) where every study failed for that one reason. Both were `failed`.
- **If you wrote CPIC as a source that forbids a sale, change that** (§ 2).
- **If you publish a structural variant with your own `resolution.csv` written by enricher 0.14.4**, run `just-dna-enricher enrich --rederive` on it once
  (upstream RM747): its verdict on a symbolic deletion did not name the allele it judged, and a strict publish refuses it.

## 2. New in answers you already read

- **An app on an older format may go on reading what is published** (just-dna-lite's #68). A module's card, version list, manifest, logs, files and download are never
  refused over the caller's format, a module not known to be human apart (`409 client_format_too_old` below format 0.14), and each file is served as stored. The
  promise is about bytes: a newer version may not parse on your format, so walk `versions` down to the first one that validates. Construct
  `RegistryClient(url, check_version=False)` for it; the same switch reaches a HuggingFace `store=`. Every other call still needs one format minor on both sides.
- **`publish_notes`** on the answer of a publish and an import: what the server rewrote in the spec, what the enrichment found, and each check that
  did not run, with why. `null` is not known: an older server, or an answer the client recovered after a lost connection. It is not
  part of the manifest: `RegistryClient` leaves it out when you dump the answer. If you call the API without the client, take the key
  out before you write the answer to disk as `manifest.json`.
- **CPIC's own curation is CC0** (upstream RM721); its star-allele definitions still refuse a sale. In our answers:
  - `/check?pgx=true` asks CPIC without a declaration (`unstated`), where it was skipped. PharmVar and ClinPGx still need `non_commercial`.
    `commercial` is still `422 license_refused` for the whole request wherever a source that forbids a sale would be asked: PharmVar on a server that
    has it, ClinPGx for a module with `pharm_variants.csv`. Send `unstated` to have CPIC alone.
  - `/drafts?source=cpic` into a fresh folder answers under any `declared_use`. **`haplotypes.csv` and `haplotype_open_positions.csv` come only with
    `declared_use=non_commercial`**; otherwise they are absent and the report's `warnings` says so. Do not read their absence as a gene
    without definitions.
  - **A folder that already has a licence table is read by it.** Where that table records `non_commercial` and you send no `declared_use`, the recorded one
    applies: the definitions come, the report still says `declared_use: unstated`, and a line in `warnings` names the recorded use. Where
    it holds a CPIC row that refuses a sale, `commercial` is refused: `422 draft_failed` on `/drafts`, `422 license_refused` on `/check?pgx=true`.
  - With them the licence table carries a second row, `cpic_definitions`, which refuses a sale, and a module page's `drafted_from` names both.
    The stricter row decides the module's `commercial_use`.
  - A module drafted before 0.45 keeps its old row, and what that row forbids. To separate the two, draft into a fresh folder.
  - `terms` on a keyed lane answer is the table's own. `table_terms` on `/caches` and `/lanes/{lane}` names each table whose terms differ from its lane's;
    a table it does not name is under the lane's. `null` is an older server.
- **`enrichment.subjects`** on `/check` and in `check.json`: how many variants the run considered. `0` beside an empty `unresolved` means there was
  nothing to place, not that all of it was. `null` is not counted.
- **`partial_reason`** on `/caches`: what is wrong with the files a `partial` lane holds, where the lane can say.
- **`efo_traits`** is a key of `POST /lanes/gwas_catalog/associations`, matched on each id inside the cell; `EFO:0004611` and `EFO_0004611` are the same.
  `compares.gene_id` on `gtex_eqtl` keeps its meaning and is worded by upstream now: show it, do not compare it.
- **`gwas-summary-stats` ends with your request** and runs after every other pass. A study it had no time for says so in the pass's `detail`: ask for fewer at once.
- **`/check?variant_impact=true`**: an allele the Atlas could not be asked about reads `no_credential` (the server has no key) or `unreachable`, where both
  read `no_client`.
- **`errors_summary` can say `not_utf8` or `csv_malformed`** (upstream RM693) for a table nobody can decode or parse. A file that is not UTF-8 answered a bare
  `500` on `/validate`, `/check` and `/derived`.
- **Three checks 0.44's note asked you to make by hand:**
  - `include_flank` drafts: a variant between genes has an empty `gene` now, not the nearest one (upstream RM704). Rows drafted on 0.44 keep the
    gene they were given, so look at those once.
  - `/check?pgx=true` warns itself of a genotype the cited ClinPGx deletion cannot produce (upstream RM703).
  - `gwas_summary_stats.csv` no longer gains a row for a mirrored insertion or deletion (upstream RM695). A table filled on 0.44 may hold one, and
    running the pass again keeps it: delete the file, then run `passes=gwas-summary-stats`.
- **A module compiled by a compiler whose version nobody can read** takes its `species` from its `genome_build` (upstream RM696); it was *cannot say*.
- **`compilation.diplotype_ambiguities`** in the manifest compares two pairs by `phenotype`, `direction`, `clin_sig`, `response` and
  `recommendation_strength`, context by context (upstream RM708, RM717). `conclusion` counts only where a row states no phenotype, so the filter 0.44's note
  asked for is not needed on a module compiled on 0.15. An `open` group is compared only where both pairs state the context. **A `phase` or
  `identical` group is listed too when one pair is silent about a context the other states**: withhold the call there. A module keeps its old list
  until it is compiled again.
- **23 more MITOMAP variants carry a rating**: `[VUS*]` reads `uncertain_significance` on `/lanes/mitomap`, where 0.44 withheld it, and
  `/drafts?source=mitomap-miss` drafts such a variant (upstream RM285).

## 3. New to call

- **`GET /hint/eqtl`**, `RegistryClient.hint_eqtl`, `registry-client hint eqtl`: what GTEx v8 says of one placed GRCh38 allele, for every gene and tissue or for
  one. Free, no token.
  - Read `state`: `significant`; `tested_null`, tested with none significant; `untested`, nothing known either way. An empty
    `/lanes/gtex_eqtl` answer cannot tell the last two apart, so ask here instead.
  - Read each `slope` against `effect_allele`, which is your `ref` where GTEx spells the substitution the other way round.
  - `gene_id` is an Ensembl id, never a symbol. A server without the snapshot answers `503 snapshot_unavailable`.
- **`sv_extents.csv`**: how exactly a paper placed a structural variant. To match a sample's structural call to a row, call upstream's
  `sv_extents.sv_call_verdict` and withhold on `None`. The variant catalogue (`/variants`) does not read this table.
- **`breed`** in `studies.csv` (upstream RM687): kept and served like any column. No filter of ours reads it.

## 4. What changed since the preview

The preview was this page at 01f971f, on upstream's branch at b719156f.

- **The floor is upstream's 0.15.0 from PyPI.** Their code did not change after 0d3078e2, which our full suite had passed on.
- **`/check?variant_impact=true`** says `no_credential` or `unreachable` on the allele itself (upstream RM727), where the preview's packages said it only in `warnings`.
- **A symbolic deletion's verdict is bound to its allele** (upstream RM747): new in § 1.
- **`gwas-summary-stats`** tells a study the host timed out on, or a range it would not serve, apart from a withdrawn one (upstream's second review round).
- **CPIC's phenytoin defect** (upstream RM754): new in § 5.
- `GET /admin/runs/{id}` carries `seconds` and `drift_to_read` per module. Site admins only.

## 5. Known limits

- **Fixed in 0.45.1: delete any phenytoin or fosphenytoin row drafted from CPIC before it** (upstream RM754). CPIC gives this advice by *CYP2C9* and
  *HLA-B* together. `/drafts?source=cpic` read it as *CYP2C9* alone: it wrote "No adjustments needed" and dropped "do not use" for carriers of
  HLA-B\*15:02. It now drafts none and says why in its warnings. A draft never removes a row you already hold, so delete those by hand.
- **Fixed in 0.45.1: a live CPIC lookup failed for 73 of its 109 drugs** (upstream RM753), because CPIC changed the shape of an answer.
- **A strict publish accepts a deletion that states both its rsID and a symbolic allele** (`rs1667266283` with `<DEL:926>`) where the length is the one its table names (upstream
  RM730); 0.44 refused every one. One of another length is still `rsid_coordinate_disagrees`: leave out the rsID or write the deletion's bases.
- **Stating a module's species does not remove human facts already in it.** If a pass ran while an animal module still read as human, delete the derived
  files it wrote (`gene_metrics.csv` among them; a strict compile publishes them), saving your own and the animal's placements in
  `resolution.csv` first, then run the checks again. Deleting `verification.json` also drops the other checks and any closure. A refusal here does not name
  those files.
- **The warning on a `phase` or `identical` group says the rows conflict even where one pair is only silent** (upstream RM750, its 0.16). Read the two rows.
- After a species pass (`enrichment.species_link: asked`), an rsID left unresolved because the assembly's reference base disagrees is not told apart
  from one with no position: upstream says it in the server's log alone (RM700); a result field
  that names the reason is planned for its 0.16 (RM731).
- After this release's sweep a module may have moved one PATCH with no change of its author's: placements off the primary chromosomes are gone
  from its `weights.parquet` (upstream RM707), or its `resolution.csv` was read again (RM643). `content_signature` does not move.
