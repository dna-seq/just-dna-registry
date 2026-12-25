# Integrating registry 0.44 — what changes against 0.43

**Complete for the release**, built on format 0.14.0. For **just-dna-lite**, **just-module-creator** and anyone else who calls
the REST API or `RegistryClient`. § 3 says what changed since the preview.

## 1. What you must change

- **Move to format 0.14 first, then to this release, a server and its clients together.** A 0.13 client is refused by a 0.44 server
  on every call that checks the contract, and refuses a 0.14 manifest itself. Upstream's list: their `docs/INTEGRATION_0_14.md`.
- **Read a module's `species` before you match it against a genome.** Match only the same species and build. `species: null` means
  it cannot be said: match nothing.

## 2. New in answers you already read

- Cards, details and version entries carry `species: {species, name, source}`: an NCBI taxon id, the author's label, and where the
  taxon was read (`stated`, `pre_0_14_default`, `genome_build`, `unknown`). Every module published before 0.14 reads 9606.
- Version entries carry `genome_build`.
- `GET /modules?species=9615`, and `list_modules(species=9615)`.
- **A client older than format 0.14 is not given a non-human module.** Its listing leaves them out, and a direct read answers
  `409 {"error": "client_format_too_old"}`. We tell by `X-Format-Version`, which `RegistryClient` sends. If you call the API without
  that header you are served everything, so read `species` yourself.
- **The HuggingFace store cannot tell who reads it.** Its `index.json` names every module with its `species`; a client on 0.13 is stopped
  when it opens a version, not when it lists.

- **`replayed`** on `/check`'s `stale_rsids` and `rsid_warnings`, and `rsid_replayed` on `/hint/variant`: `true` is an answer the
  server stored earlier, for the dbSNP build in force. `live_asked: true` covers both, so read this one to date an answer.
- **`spellable_deletions`** on `/check`: the plain alleles for each symbolic deletion the reference can spell. Read
  `spellable_deletions_not_checked` first: when it is set, the list is partial.
- **`licence` and `licence_reason`** on `/caches` and the lane routes: the terms of each source behind a lane. `terms` stays the
  declared-use gate; a lane with `terms: null` can still owe attribution, and `licence` is where it is stated.
- **`sides` and `side_counts`** on `/check?variant_impact=true&impact_threshold=N`: `above`, `below` or `straddles` per allele. For a live
  answer to a straddling one send `offline=false` and your own `declared_use=non_commercial`; `commercial` is `422 license_refused`.
- **`ref`** on each claim of `/variants` and `/genes/{symbol}/claims`. Do not match a claim on rsID and genotype where an allele is longer
  than one base and `ref` is null: `T/T` can be a non-carrier or a homozygous deletion.
- **`missing_ref_count`** on the detail's `verification.checks[]`, for `reference_allele`: located rows that state no reference base, so
  nothing was compared. `null` is not reported.
- **`compilation.diplotype_pairs`** in the manifest: per gene, how many diplotype pairs can be placed from the module's files alone
  (`placeable` of `total`). Below `total`, read the reference base from the VCF for the rest.
- **`compilation.diplotype_ambiguities`** in the manifest: per gene, the groups of diplotype pairs an unphased file cannot tell apart, by
  `kind` (`phase`, `identical`, `open`). The `open` groups come from `haplotype_open_positions.csv` (below). Withhold a call between the pairs of a group **whose `phenotype`, `direction` or `clin_sig` differ**; upstream still lists pairs that differ in `conclusion` alone, which is no reason to withhold (their known issue, fixed in 0.15). `open_complete: false` says the `open` groups
  were too many to list, so an absence there says nothing.
- **`unread_supplements`** on `/check?literature=true`: supplementary files the quote search did not read, with the reason. A quote not found
  on such an article is unchecked. A `literature.csv` may now say `quote_source: supplement`, which a 0.13 reader refuses.
- **`gwas_summary_stats.csv`** may arrive in a downloaded module's `derived/`, and its parquet beside the others.
- **`passes=gwas-summary-stats`** on `/derived` fills it: name the studies with `study=GCST...` (repeatable) and send `offline=false`. A variant
  with no row was not in the study, or in one that could not be read; the pass's `detail` says which. Neither is "no effect". Read an
  insertion's or a deletion's row against its `effect_allele` and `other_allele`: a mirrored pair at one position can both match one line (upstream RM695).
- **`passes=gwas` with `offline=true` now answers**, from the server's dated release, where it held none before. Each row's `dataset` names the
  release, and the live Catalog is ahead of it. `status: skipped` still means nobody was asked.
- **`source=gwas`** on `/drafts`, with exactly one `gene` or one `trait` (`EFO_0004611`, matched exactly, no child terms), and
  `include_flank`, `max_p`, `max_variants` (default 200, at most the server's own module limit, 500). Over `max_variants` nothing is
  written and the error gives the count. The report's `gwas_effects` covers the second table: `rows: null` is not asked for, `error` is a
  failure after the rows of `variants.csv` were written. Every drafted row needs a person: genotype, state and conclusion are placeholders.
  With `include_flank`, also check `gene`: a variant outside every gene gets the nearest one there (upstream RM704).
- **`/check?pgx=true` can pass a genotype a deletion cannot produce** (upstream RM703), on rows citing a ClinPGx deletion annotation (42 rsIDs).
  Check such a row's genotype against the annotation yourself.
- **`enrichment.species_link`** on `/check` and in `/derived`'s `check.json`, for a module about a dog, cat, cow, horse or mouse. `outcome`:
  `asked`; `other_build` (Ensembl serves another assembly, named in `served`); `not_asked` (offline); `unreachable` (re-run). Treat a
  value you do not know as not asked. `declined` stays set beside it, since nothing human was asked.
- **To place an animal's rsIDs**, leave out any `resolution.csv` made before the module stated its species (upstream reads its old human row as
  placed and does not ask), call `/derived?offline=false`, then copy `chrom`, `start`, `ref` and `alts` from `resolution.csv` into
  `variants.csv`. Upstream's compiler does not apply that table outside GRCh38, so a publish that relies on it is refused.
- **`would_refuse`** on each entry of `check.json`'s `passes`: on a `planned` one, the `error` this server would answer without `plan_only`
  (`expression_interval_too_large`), or `null` when it would run it. `status` is unchanged.
- **`errors_summary`** beside `errors`, `{code: count}`: on `/validate`, on `/check`'s `validation`, and in the `422` body of a publish and of
  `/derived` (`invalid_spec`, `compile_failed`). Branch on it instead of an error's wording. The codes are the format's
  `VALID_ERROR_CODES` (upstream's `docs/COMPILER.md`, "Error codes"), or a warning's code where `strict` raised it; treat one you do not know
  as an error of a kind you cannot name. On `compile_failed` this server may append a hint of its own to `errors`, which is not counted.
- **`haplotype_open_positions.csv`** may arrive in a downloaded module and in a CPIC draft, with its parquet: positions where a named star
  allele accepts any base in `allowed`, or no call. Read it beside `haplotypes.csv`. If you skip it you keep today's answer, which reads each such
  position as the reference base, **but only while the module's `haplotypes.csv` keeps its rows** (upstream RM694). A module whose author deleted a
  defining row to take the open one changes your answer: with CYP2C19 `*2` at rs3758581 you would rule a G/G carrier out. **If you publish such a
  module, do it only once its consumers read this table.**
  **If you keep your own list of authored file names, add this one**, or a re-upload loses it.
- **`lane_unreachable`** (`503`) on the lane routes: the hub did not answer, re-run. A lane upstream has registered and not published is
  `404 lane_not_available`, and so is one upstream does not publish (`mane`, `acmg`, `pgs`) on a server that has not built it. `gwas_catalog`
  answers by `rsid`, and `gtex_eqtl` by position or by `gene_id`, an Ensembl id with or without the version. **No row in `gtex_eqtl`'s
  `significant` table is not "no eQTL"**: look the variant and the gene up in `tested_variants` and `tested_genes` too.

- **`422 species_mismatch`** where you name a human-only pass for a module that states another organism: `/check`'s options, `/derived`'s
  `passes=`, a `/drafts` source. `passes` lists the ones to drop, `species` is the taxon stated; nothing ran and no token is spent.
- **`enrichment.declined`** on `/check`: set for such a module, because `enrich` itself asked nothing. Read it before any empty list in
  the report, which then means *not checked*.

## 3. What changed since the preview

Since the note at a813517, which was built on upstream's branch at 4b604237:

- **It floors at the released 0.14.0** of all three packages, so install from PyPI and drop any preview wheel. No field of ours moved.
- **A module that states no `species` reads by its `genome_build`**, or as `unknown`. The preview's packages were stamped 0.13, so every such module
  read as human.
- **`gwas_catalog` is published.** An offline `gwas` pass and `/drafts?source=gwas` need no build of the lane any more.
- Added above: three known issues of upstream's (RM695, RM703, RM704), and which lanes still answer `404`.
- 0.43.7 and 0.43.8 are in it: a manifest is served as it was stored, so a field a version never had is absent and not `null`.

## 4. Known limits

- After this release's sweep a module older than 0.14 states `species: 9606`, unless its author closed it: a closed one keeps its
  closure and carries the warning `missing_species`. Read `species` on the card or version, which answers 9606 for both.
- **Two species mistakes are now refused** at `/validate`, `/check` and publish: a `species_name` that is another taxon's, and a stated
  non-human `species` with no `genome_build`.
- **State `species` on a module about another organism, even where its assembly says it.** The human-only gate reads the stated key
  alone (upstream's rule): with `genome_build: ROS_Cfam_1.0` and no `species`, the card reads dog, and `enrich` and `/check?acmg=true`
  still ask the human sources. Such a module carries the warning `missing_species`, which names the taxon to add, and `enrichment.notes` on
  `/check` and `/derived` says that what was looked up is human. Upstream's 0.15 will refuse such a module.
- `GET /variants` and `/genes/{symbol}/claims` name each claim's `genome_build` and not its species.
