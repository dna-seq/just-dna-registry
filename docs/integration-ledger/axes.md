# Registry 0.39.0 against enricher v0.12.1: proxy parity, offline and online flavours, the enricher wrap

Audited 2026-12-21, read-only. Registry `main` at `933d727` (0.39.0). Upstream read at tag `v0.12.1`: `git archive`
of `schema/ compiler/ enricher/src` into the working copy (`up0121/`), imported with the registry's interpreter
(`uv run --no-sync`, `PYTHONPATH` pointed at the archive, no bytecode written). The registry `.venv` (0.11.0) was used
only for a 0.11 vs 0.12.1 roster diff.

**What moved 0.11.0 → 0.12.1 on the rosters**: `CACHE_LANES` 20 → 20 (no change); `DERIVED_PRODUCERS` gains one,
`(catalog_score_terms.csv, enrich)`; `CLIENT_FIELDS` 9 → 9; `KEY_COMPARES` unchanged; `DRAFT_PROVIDERS` gains
`prs_supplement` (7 → 8); `PANEL_SOURCES` unchanged (4).

**Live boxes** (`GET /api/v1/caches`, `/version`, `/seqrepo/1/ping`, `GET /lanes/{lane}` on the polygon, 2026-12-21):
production and polygon are identical. Both serve registry 0.39.0, format and compiler 0.12.1, `declared_use=non_commercial`.
Each holds 18 of 20 lanes; `ensembl_rsid_index` and `ipd_imgt_hla` are absent (404 `lane_not_available`). Every lane
reports `configured=False`, so no `REGISTRY_*` cache setting is set: every "pass the configured path" call hands
`None`, and the enricher's ladder (cache base) decides. The proxy's live legs: gnomAD **closed** on both,
AlphaGenome **open on both, production included**. The seqrepo ping answers `GRCh38, 25 sequences` on both, so a bound
FASTA exists and every "could pass `sequences=`" verdict below is fillable on both boxes.

**Anchors** (a search that must resolve before "missing" is believed): `enrich_clinical_assertions(sequences=)` is
passed at `services/passes.py:166` (E2 in `docs/UPSTREAM_COMPILER.md:515` is **fixed**). `draft_panel_from_civic(sequences=)`
is passed at `services/drafting.py:185`. `GET /lanes/clinvar` answers 200 with `rsid, gene, genes, variation_id, chrom,
start`. All 9 `CLIENT_FIELDS` are filled at `services/enrich.py:386-418`. The AST scan found 75 call sites; the scan
resolves names imported from `just_dna_enricher` (module level and lazy) and attribute calls on imported modules.

---

## Axis 1 — proxy parity

### 1a. Lanes (`caches.CACHE_LANES`): 20 upstream

The coverage marker claims all 20: `api/routers/lanes.py:18-24` reads `CACHE_LANES` into `proxies(lanes=...)` at `:143`,
so `EXEMPT_LANES` is empty (`proxy_coverage.py:37`) and the guard (`tests/test_proxy_coverage.py:31-43`) passes for any lane
upstream adds. **Claimed 20/20, served live 18/20, fully keyable 15/20.** Tables and keys are from the polygon's `GET /lanes/{lane}`.

| # | Lane | Published repo | Held prod/poly | Tables (keys the registry offers) | Upstream `KEY_COMPARES` columns | Verdict |
|---|---|---|---|---|---|---|
| 1 | ensembl | ensembl_variations_split | ✓/✓ | homo_sapiens (id, chrom, start); **manifest[json] (gene)** | homo_sapiens: id, chrom, start | served; `manifest` is a phantom table (G18) |
| 2 | ensembl_rsid_index | none (derived, local) | ✗/✗ | 404 | none declared | **not served**; column `rs` unkeyable even once built (G7, G9) |
| 3 | clinvar | clinvar | ✓/✓ | clinvar (rsid, gene, genes, variation_id, chrom, start); citations (variation_id, pmid) | clinvar: rsid, chrom, start, **ref, alt**, gene; citations: variation_id | served; ref/alt not offered (G7) |
| 4 | constraint | gnomad_constraint | ✓/✓ | gnomad_constraint (gene) | gene | served |
| 5 | dbsnp_history | dbsnp_history | ✓/✓ | **merged (none)**; unsupported (chrom, start) | none declared | partly: `merged` (`rs`, `target`) is unaskable, `unsupported` not by `rs` (G7) |
| 6 | clinpgx | clinpgx | ✓/✓ | annotations (rsid, gene) | gene (`;`-members), rsid | served |
| 7 | cpic | cpic | ✓/✓ | allele_definitions, alleles, diplotypes, genes, recommendations (gene) | recommendations: gene, **drug** | served; `drug` not offered (G7) |
| 8 | drug_labels | clinpgx_drug_labels | ✓/✓ | drug_labels (genes) | genes (`;`-members) | served |
| 9 | pharmvar | none (refused) | ✓/✓ | alleles (gene, allele); variants (rsid, gene, allele, chrom, start) | gene | served from local only |
| 10 | pubmind | none (refused) | ✓/✓ | pubmind (chrom, start) | chrom, start, **ref, alt** | served from local only; ref/alt not offered |
| 11 | civic | civic | ✓/✓ | civic (rsid, gene, variant_id, pmid, chrom, start) | gene, rsid | served |
| 12 | strchive | strchive | ✓/✓ | STRchive-loci[json] (gene) | none declared | served (small-table reader) |
| 13 | mitomap | mitomap | ✓/✓ | 4 tables (pmid / gene, allele) | none declared | served |
| 14 | mitomap_miss | none (derived) | ✓/✓ | mitomap_miss (gene, allele, chrom, start); citations (pmid) | none declared | served from local only |
| 15 | mane | none (unestablished) | ✓/✓ | summary, changed_select_accessions (symbol); **protein_coding_genes_not_in_mane (none)** | summary: symbol | served; one table unkeyed |
| 16 | acmg | none (unestablished) | ✓/✓ | acmg_sf[csv] (gene) | none declared | served from local only |
| 17 | opentargets | opentargets | ✓/✓ | 6 tables (study_locus_id / variant_id / gene / chrom, start) | variants: chrom, position, **ref, alt**; consequences, credible_set_members: variant_id | served |
| 18 | alphagenome_avi | alphagenome_avi | ✓/✓ | alphagenome_avi (chrom, start); avi_knots (none) | none declared | served; knots are a calibration table, unkeyed by design |
| 19 | clinvar_gkm | clinvar_gkm | ✓/✓ | clinvar_gkm-indels (rsid, chrom, start←pos) | rsid, chrom, pos | served |
| 20 | ipd_imgt_hla | none (refused, per host) | ✗/✗ | 404 | none declared | **not served**; once built the payload is `.txt` and lists no table (G8) |

The range route (`/lanes/ensembl/homo_sapiens/range`, `services/lanes.py:453-518`) serves upstream's one range reader,
`resolver.variants_in_region` (RM489): 1/1.

### 1b. Derived producers (`producers.DERIVED_PRODUCERS`): 18 upstream

| # | (table, command) | Served by | Status |
|---|---|---|---|
| 1 | resolution.csv, enrich | `POST .../derived` (`api/routers/publish.py:678`, `ENRICH_PRODUCERS`) | served |
| 2 | clin_sig_concordance.csv, enrich | same | served |
| 3 | clin_sig_authority_calls.csv, enrich | same | served |
| 4 | catalog_score_terms.csv, enrich | — | **exempt** (`proxy_coverage.py:40-49`). Reason re-read: still holds, `compiler/catalog_scores.py:280-282` at v0.12.1 is an error with no mode, so the modeless gate refuses before enrichment. The clause "the fetch has no upstream size limit before their RM574" is stale: our `BoundedPgsCatalogClient` caps it (`services/enrich.py:424-448`) (G17) |
| 5 | frequencies.csv, frequencies | `/derived?passes=` (`services/passes.py:306`) | served |
| 6 | gene_metrics.csv, gene-metrics | `passes.py:179` | served |
| 7 | gene_metrics.csv, dosage | `passes.py:333` | served |
| 8 | gene_validity.csv, gene-validity | `passes.py:353` | served |
| 9 | gene_validity.csv, strchive-validity | `passes.py:378` | served |
| 10 | clinical_assertions.csv, assertions | `passes.py:157` | served |
| 11 | gwas_effects.csv, gwas | `passes.py:287` | served |
| 12 | gwas_effects.csv, opentargets enrich | `passes.py:136` | served |
| 13 | literature.csv, literature | `passes.py:412` | served |
| 14 | expression_effects.csv, alphagenome expression | `passes.py:439` | served (switch) |
| 15 | locus_to_gene.csv, opentargets enrich | `passes.py:136` | served |
| 16 | colocalisations.csv, opentargets enrich | `passes.py:136` | served |
| 17 | consequences.csv, opentargets enrich | `passes.py:136` | served |
| 18 | ld_pairs.csv, ld-pairs | `passes.py:400` | served |

17/18 served, 1/18 exempt with a reason that still holds.

### 1c. `LookupClients.CLIENT_FIELDS`: 9 upstream

| # | Field | Filled (`services/enrich.py`) | Handed to |
|---|---|---|---|
| 1 | gnomad | `:387` | `enrich(gnomad_client=)`, frequencies, gene-metrics, hints |
| 2 | eutils | `:388` | literature pass, hints; **not** `enrich()` (needs `clients=`, G2) |
| 3 | europepmc | `:389` | literature pass, hints |
| 4 | crossref | `:390` | literature pass, hints |
| 5 | pmc_idconv | `:405` | hints only (`enrich_literature` takes no such parameter) |
| 6 | ontology | `:391` | `check_identifiers(client=)`, hints |
| 7 | ensembl | `:394` (with `sequences=`) | `enrich(resolver=)`, hints |
| 8 | grch37 | `:406` | `enrich(grch37_client=)`, hints |
| 9 | snapshots | `:414` (`RemoteSnapshots`, HF only) | hints (remote read of an unheld lane) |

9/9 filled. `answer_store` (a non-field constructor argument) is not passed (G3).

### 1d. Lookup legs and other read-only entry points

| # | Upstream entry point (v0.12.1) | Registry route | Status |
|---|---|---|---|
| 1 | `lookup.lookup_variant` (CLI `hint variant`) | `GET /hint/variant`, `POST /hint/variants` (`services/hints.py:289`) | served; `rsid_index=` not passed (G4) |
| 2 | `lookup.lookup_old_assembly` (CLI `hint recover`) | `GET /hint/old-assembly` (`hints.py:410`) | served |
| 3 | `lookup.lookup_citation` | `GET /hint/citation` (`hints.py:342`) | served |
| 4 | `lookup.lookup_gene` | `GET /hint/gene` (`hints.py:371`) | served |
| 5 | `lookup.lookup_trait` | `GET /hint/trait` (`hints.py:386`) | served |
| 6 | `resolver.variants_in_region` | `/lanes/ensembl/homo_sapiens/range` | served |
| 7 | `litvar` (CLI `litvar coverage`, `litvar gene`; NCBI LitVar2, present since ≤0.10) | — | **no route; no roster names it** (G14) |
| 8 | `clinvar-gkm lookup` | generic `/lanes/clinvar_gkm/...` | served |
| 9 | `clinpgx check-labels` (drug_labels lane) | — | **not run** (G13) |
| 10 | `alphagenome check` (alphagenome_avi, RM193 `variant_impact_agreement`) | — | **not run** (G13) |
| 11 | `strchive check-repeat-bands` | — | **not run** (G13) |
| 12 | `check-acmg`, `check-identifiers`, `clinpgx check`, `pgx`, `dosage`, `frequencies`, `literature` | `/check?acmg=`, `?identifiers=`, `?pgx=`, ... (`services/enrich.py:2131-2740`) | served |

### 1e. Drafters

`draft.DRAFTABLE` is **not** an enricher symbol at v0.12.1: it is the compiler's authored-kind roster, read by
`tests/test_specfiles.py:1115`, and is out of this axis. The enricher's drafter roster is `drafting.DRAFT_PROVIDERS`
(8), plus `cli.panel_commands.PANEL_SOURCES` (4). The registry's guard reads only `PANEL_SOURCES`
(`tests/test_draft_api.py:178-189`).

| # | `DRAFT_PROVIDERS` member | Registry `DRAFT_SOURCES` (`services/drafting.py:236`) | Status |
|---|---|---|---|
| 1 | clinvar | clinvar | served |
| 2 | pubmind | pubmind | served |
| 3 | clinpgx | clinpgx | served |
| 4 | cpic | cpic | served; `sequences=` not passed (G5) |
| 5 | civic | civic | served |
| 6 | mitomap | mitomap-miss (PANEL_SOURCES spelling) | served |
| 7 | strchive | strchive | served |
| 8 | **prs_supplement** (new in 0.12; `draft_model_terms`, a paper's supplement → `model_terms.csv`) | — | **not served, not guarded** (G10; ledger D12 left it to the pm) |

Not in any roster: `civic_citations.draft_civic_citations` (CLI `civic citations`), authoring-side. Noted, not counted.

---

## Axis 2 — offline flavour

`warm-caches` selection (`cli.py:2066-2079`): no flag = `RESOLUTION_REFERENCES` (ensembl, clinvar); `--constraint`;
`--pgx` = cpic, pharmvar, clinpgx; `--checks` = acmg; `--proxy` = `lane_readers.proxy_lanes()` (ensembl, clinvar,
pubmind, civic, clinvar_gkm, dbsnp_history, cpic, clinpgx, mitomap_miss, strchive, opentargets, constraint, and parent
mitomap); `--all`; `--lane NAME`. `REFERENCE_NAMES` = ensembl, clinvar, constraint, cpic, pharmvar, clinpgx, acmg
(`services/enrich.py:124`). `lane_readers` tags from live `/caches`.

### 2a. The legs inside `enrich()` (publish, `/check`, `/derived`'s enrich step): 8 legs

| # | Leg (v0.12.1) | Offline answer | warm-caches flag | In `REFERENCE_NAMES` | Passed explicitly | Held prod/poly |
|---|---|---|---|---|---|---|
| 1 | rsID → coordinate | ensembl | default | ✓ | `ensembl_cache` | ✓/✓ |
| 2 | rsID index (RM431) | ensembl_rsid_index | `--lane` only (upstream `named_only`) | ✗ | **no** (`rsid_index=`, G4) | ✗/✗ |
| 3 | ClinVar fill and `verify_clinsig` | clinvar | default | ✓ | `clinvar_cache` | ✓/✓ |
| 4 | placement witness (RM267) | clinvar_gkm | `--proxy`/`--all` | ✗ | `clinvar_gkm_cache` | ✓/✓ |
| 5 | merged/unsupported rsIDs (RM501/514) | dbsnp_history | `--proxy`/`--all` | ✗ | `dbsnp_history_cache` | ✓/✓ |
| 6 | concordance (`clin_sig_concordance`, authority calls) | clinvar, civic, pubmind | `--proxy`/`--all` | clinvar only | `civic_cache`, `pubmind_cache` | ✓/✓ |
| 7 | HLA allele names (`hla_allele_assignment`) | ipd_imgt_hla | `--lane`/`--all` | ✗ | **no parameter upstream** (`ipd_imgt_hla.check_module_names`, ambient) | ✗/✗ |
| 8 | bound score terms (RM542) | none: PGS Catalog live only | — | — | `pgs_client` online | — |

Plus the local FASTA (not a lane, `warm-caches --reference`), passed as `sequences=shared_sequences()` at both calls.
`ENRICH_LANES` (6) names legs 1, 3-6; the default `warm-caches` provisions only legs 1 and 3 (G11), and
`REDERIVE_REQUIRED_LANES` names dbsnp_history, which the default does not provision.

### 2b. `/check` legs beyond enrichment: 7

| # | Leg | Offline lane | warm-caches flag | `REFERENCE_NAMES` | Held |
|---|---|---|---|---|---|
| 1 | pgx (`enrich_pgx`) | cpic, pharmvar | `--pgx` | ✓ | ✓/✓ |
| 2 | clinpgx (`enrich_clinpgx`) | clinpgx | `--pgx` | ✓ | ✓/✓ |
| 3 | acmg (`verify_acmg_sf`) | acmg | `--checks` | ✓ | ✓/✓ |
| 4 | identifiers | none (OLS4/HGNC/PGS live) | — | — | — |
| 5 | frequencies | none (gnomAD live) | — | — | — |
| 6 | literature | none | — | — | — |
| 7 | dosage | none (ClinGen live, CC0, no snapshot) | — | — | — |

### 2c. Proxy passes (`/derived?passes=`): 11

| # | Pass | Offline lane | `PASS_LANES` (`passes.py:88-93`) | warm-caches flag | Offline behaviour |
|---|---|---|---|---|---|
| 1 | opentargets enrich | opentargets | ✓ | `--proxy` | snapshot only (no live leg upstream) |
| 2 | assertions | clinvar (+FASTA) | ✓ | default | snapshot; `sequences=` passed |
| 3 | gene-metrics | constraint | ✓ | `--constraint`/`--proxy` | snapshot; API leg behind gnomAD switch |
| 4 | strchive-validity | strchive | ✓ | `--proxy` | always offline |
| 5 | alphagenome expression | mane (span, consulted even with an explicit interval) | **✗** | `--all`/`--lane` | skipped offline; `mane_cache=` not passed (G6) |
| 6 | gwas | none | — | — | skipped offline |
| 7 | frequencies | none | — | — | skipped offline |
| 8 | dosage | none | — | — | skipped offline |
| 9 | gene-validity | none | — | — | skipped offline |
| 10 | ld-pairs | none | — | — | skipped offline |
| 11 | literature | none | — | — | runs, looks nothing up |

### 2d. Hints and drafts

Hints: `HINT_LANES` = ensembl, clinvar, pubmind, dbsnp_history (`services/hints.py:260`), passed as configured; an
unheld lane is read remotely through the bundle's `RemoteSnapshots`. `/hint/citation|gene|trait|old-assembly` have no
snapshot: offline reports nothing asked. Drafts: offline only by design (`api/routers/drafts.py:74`); every source's
lanes are tagged `proxy: drafts`, and all 7 sources' lanes are held on both boxes.

---

## Axis 3 — online flavour

Charges come from `pacing.UPSTREAMS` (9: ncbi, ensembl, literature, ontology, gwas_catalog, clingen, gencc, alphagenome,
gnomad). `/derived` meters only `passes` and only when `offline=false` (`api/routers/publish.py:769-773`). Every
`/derived` and `/check` run takes an enrichment-gate permit (`try_acquire`); publish takes `acquire_idle`.

| # | Pass | Live upstream | Online via proxy? | Charge (`PASS_UPSTREAMS`) | Switch | Shared client | Gate permit |
|---|---|---|---|---|---|---|---|
| 1 | enrich (on `/derived`) | Ensembl REST, dbSNP eutils, gnomAD, GRCh37, dataset probes, PGS Catalog | **only if the operator sets `enrich_offline=false`**: follows the box, not the caller (`services/derived.py:164`) | none per upstream (`enrich` rate bucket only) | `REGISTRY_ENRICH_OFFLINE` (default on) | resolver, gnomad, grch37 ✓; eutils ✗ (G2); probes per run (`_UNSHARED_EGRESS`) | ✓ |
| 2 | gwas | GWAS Catalog REST | ✓ | gwas_catalog × rsIDs | — | ✗ `client=None`: own `PacingGate` per instance (upstream `gwas.py:254`) (G15) | ✓ |
| 3 | opentargets enrich | none | n/a | — | — | — | ✓ |
| 4 | assertions | none with `download=False` | n/a | — | — | — | ✓ |
| 5 | frequencies | gnomAD | ✓ | gnomad × (rsIDs + model terms ×1 or ×3) | `REGISTRY_HINT_ALLOW_GNOMAD` (off both boxes) | ✓ gnomad | ✓ |
| 6 | gene-metrics | gnomAD API | ✓ | gnomad × genes | same switch | ✓ gnomad | ✓ |
| 7 | dosage | ClinGen file | ✓ | clingen 1 | — | no client parameter | ✓ |
| 8 | gene-validity | ClinGen + GenCC files | ✓ | clingen 1, gencc 1 | — | no client parameter | ✓ |
| 9 | strchive-validity | none | n/a | — | — | — | ✓ |
| 10 | ld-pairs | Ensembl LD REST | ✓ | ensembl × proxy rsIDs | — | ✗ `client=None`: `LdClient` builds its own gate (`ld_pairs.py:146-147`), beside the resolver's Ensembl gate (G15) | ✓ |
| 11 | literature | eutils, Europe PMC, Crossref, PMC BioC | ✓ | ncbi × pmids, literature × pmids | — | eutils, europepmc, crossref ✓; `bioc` ✗ (not a `CLIENT_FIELDS` member) | ✓ |
| 12 | alphagenome expression | AlphaGenome Atlas | ✓ | alphagenome 1 | `REGISTRY_PROXY_ALPHAGENOME` (**open on both**) | ✗ `client=None` | ✓ |
| 13 | `/hint/variant[s]` online | Ensembl, dbSNP, gnomAD, remote HF lanes | ✓ (token) | ncbi, gnomad, ensembl (reconciled) | gnomAD switch for `frequencies` | ✓ whole bundle | **✗** (G16) |
| 14 | `/hint/citation`, `/gene`, `/trait`, `/old-assembly` | NCBI, Crossref/EPMC, OLS4/HGNC, GRCh37 | ✓ | ncbi, literature, ontology | — | ✓ | **✗** (G16) |
| 15 | `/check` legs (pgx, clinpgx, dosage, frequencies, literature, identifiers, acmg) | PharmVar, CPIC, ClinGen, gnomAD, NCBI, OLS4, PGS | ✓ (caller's `offline`) | **none per upstream** | — | partly: pgx's `pharmvar_client`/`cpic_client` and dosage build their own | ✓ |
| 16 | drafts | — | **no**: offline only by design | — | — | — | none needed |

---

## Axis 4 — the enricher wrap

**Denominator: 69 call sites** (75 found, minus 6 that are not enricher calls: `SNAPSHOT_REPO_IDS.get`,
`DERIVED_PRODUCERS.values`, 2× `PgsCatalogError(...)`, 2× `AcmgReport.by_gene`). Rows with `**` were resolved by hand.
**Blind spots of the scan**: instance and dynamic calls (`lane.resolve/ensure/rebuild` through `resolve_lane`,
`prepare_lane`), `BoundedPgsCatalogClient`'s `super().__init__`, and lanes `enrich()` opens with no parameter
(ipd_imgt_hla).

| # | Call site | Upstream callable | Not passed (v0.12.1 defaults) | Fillable? / verdict |
|---|---|---|---|---|
| 1 | `services/enrich.py:1355` (`enrich_spec`) ** | `enrich.enrich` | `declared_use`, `rsid_index`, `clients`, `answer_store`, `release_probes`, `genome_build`, `verify_written_only`, `keep_staging`, `progress` | **`declared_use`**: we hold `settings.declared_use` → G1. **`clients`**: we hold the bundle → G2. **`answer_store`**: a setting we should hold → G3. **`rsid_index`**: lane path → G4. `release_probes`: would retire `_UNSHARED_EGRESS`'s dataset half, but we hold no probes; follow-up. `genome_build`, `verify_written_only`, `keep_staging`, `progress`: legitimate defaults. All six `*_cache` are passed via `ENRICH_LANES` (`:1372`) |
| 2 | `services/enrich.py:1962` (`run_enrichment`, `/check`) ** | same | same, plus `rederive`, `rederive_subjects` | same as row 1. `declared_use` is a parameter of this function (`:1949`) and still not forwarded |
| 3 | `services/hints.py:289` ** | `lookup.lookup_variant` | `rsid_index` | fillable → G4; the 4 `*_cache` come from `HINT_LANES` |
| 4 | `services/enrich.py:386` | `lookup.LookupClients` | `answer_store` | fillable → G3 |
| 5 | `services/enrich.py:387-406` ** | `GnomadClient`, `EutilsClient`, `EuropePmcClient`, `CrossrefClient`, `OntologyClient`, `PmcIdConverterClient`, `Grch37Client` and their settings | `gate`, endpoints, intervals, `contact_email` | legitimate: `timeout` passed through `**given`; upstream picks the gates |
| 6 | `services/enrich.py:394` | `EnsemblResolver` | `gate` etc. | legitimate; `sequences=` passed |
| 7 | `services/enrich.py:414` | `RemoteSnapshots` | `huggingface`, `hf_base_url` | legitimate |
| 8 | `services/enrich.py:317` | `SequenceProxy` | private fields | legitimate (`offline=True` passed, D14 closed) |
| 9 | `services/drafting.py:214` | `pgx_draft.draft_gene` | `client`, **`sequences`** | **`sequences` fillable** (`shared_sequences()`), and with `offline=True` and none, DEL/INS/repeat notation rows are withheld (upstream `pgx_draft.py:126-139, 678`) → G5. `client`: legitimate (built from `cpic_cache`) |
| 10 | `services/drafting.py:181` | `civic_draft.draft_panel_from_civic` | `registry` (ClinGen Allele Registry client) | legitimate while drafts are offline-only (`:178` says so) |
| 11 | `services/drafting.py:150,164,192,202,227` | clinvar, pubmind, mitomap-miss, clinpgx, strchive drafters | none | — |
| 12 | `services/passes.py:140` | `enrich_opentargets` | none | — |
| 13 | `services/passes.py:161` | `enrich_clinical_assertions` | none | **E2 fixed** (`sequences=` at `:166`) |
| 14 | `services/passes.py:191` | `enrich_gene_metrics` | `dataset` | legitimate |
| 15 | `services/passes.py:291` | `enrich_gwas` | `client`, `dataset`, `study_facts` | `client` fillable with a process-wide client or gate → G15; rest legitimate |
| 16 | `services/passes.py:320`, `enrich.py:2131` | `enrich_frequencies` | `populations`, `dataset` | legitimate |
| 17 | `services/passes.py:342`, `enrich.py:2635` | `enrich_dosage_sensitivity` | `curation_text`, `url` | legitimate |
| 18 | `services/passes.py:365` | `enrich_gene_validity` | `rederive`, `export_text`, `url` | legitimate |
| 19 | `services/passes.py:389` | `enrich_strchive_validity` | `rederive` | legitimate |
| 20 | `services/passes.py:404` | `enrich_ld_pairs` | `client` | fillable with a process-wide `LdClient` → G15 |
| 21 | `services/passes.py:426`, `enrich.py:2199` ** | `enrich_literature` | `bioc`, `check_fulltext`, `check_doi`, `regex_timeout` | `eutils`/`europepmc`/`crossref` come through `**shared`. `bioc` has no bundle field: an upstream ask (G15); rest legitimate |
| 22 | `services/passes.py:457` | `enrich_expression` | **`mane_cache`**, `client`, `min_score`, `max_rows`, `dataset` | `mane_cache` fillable (`settings.mane_cache`) → G6; rest legitimate |
| 23 | `services/enrich.py:2293` | `check_identifiers` | `variants`, `check_traits`, `check_genes`, `declared_use` | `declared_use` fillable; cosmetic with `write=False` (it stamps the reported PGS licence rows) |
| 24 | `services/enrich.py:2427` | `verify_acmg_sf` | `variants`, `url`, `page_text` | legitimate |
| 25 | `services/enrich.py:2509` | `enrich_pgx` | `pharmvar_client`, `cpic_client` | legitimate (snapshots passed); online legs pace per run |
| 26 | `services/enrich.py:2580` | `enrich_clinpgx` | none | — |
| 27 | `services/enrich.py:2290` | `identifiers.authored_identifiers` | `exclude` | legitimate |
| 28 | `services/enrich.py:1084` | `enrich.collect_subjects` | `genome_build`, `include_study_proxies` | legitimate |
| 29 | `services/enrich.py:818` | `caches.RebuildRequest` | `declared_use`, `pin`, `source`, `named` | derived lanes only (`LaneAge`); `declared_use` matters only to a gated lane, and the derived ones are not gated: legitimate |
| 30 | `services/lanes.py:509` | `resolver.variants_in_region` | none | — |
| 31 | `cli.py:2295` | `caches.prepare_caches` | none | — |
| 32 | other 37 sites (`pulled_from_elsewhere` ×3, `pull_record_repo` ×3, `rebuild_lane`, `needs_rederive`, `read_release`, `check_declared_use` ×2, `provisioning_closure`, `could_not_ask_reason`, `PacingGate`, `lane_compare`, `write_fasta_index`, `FastaReference`, and the rest) | — | none, or private dataclass fields | — |

**The guards cannot see rows 1-3's gaps**: `tests/test_enrich_service.py:213,256` and `tests/test_lane_readers.py:24` read
only `*_cache` parameters, and `:299` only `resolver`/`*_client`. So `rsid_index`, `clients`, `sequences`,
`answer_store`, `release_probes` and `declared_use` escape every signature guard.

---

## Gaps

Sizes: **patch** = no client-surface move; **minor** = a new route or query parameter (client surface).

| # | Gap (evidence) | One-line fix | Size |
|---|---|---|---|
| G1 | `enrich()` gets no `declared_use` at `services/enrich.py:1355,1962`. Upstream uses it for a bound score's PGS licence row (`orchestration.py:3268`), and an academic score written as `unstated` refuses at compile in both modes (`docs/UPSTREAM_COMPILER.md:553`, measured). Reachable through `upgrade --online` | Pass `declared_use=settings.declared_use` (and the dry run's own) at both calls, and add `declared_use` to the signature guard | patch |
| G2 | No `clients=` to `enrich()`, so the dbSNP witness and merge check build their own `EutilsClient` without `enrich_http_timeout_seconds` (`orchestration.py:236-242,462,1467`). Ledger A7 (`UPSTREAM_COMPILER.md:733`) called this optional; it is now the only way to reach eutils | Pass `clients=shared_lookup_clients()` online (explicit `resolver=` etc. still win, and nothing is closed) | patch |
| G3 | The answer store is ambient: no `answer_store` anywhere in `src/` (`LookupClients` at `services/enrich.py:386`, both `enrich()` calls). The ledger says otherwise: `UPSTREAM_COMPILER.md:692` claims `shared_lookup_clients()` passes our store, and B1 (`:706`) asks for "a setting of ours, never ambient". Production and the polygon share one store (`docs/UPGRADE.md:119-121`) | Add a `REGISTRY_ANSWER_STORE` setting, pass it to `LookupClients(answer_store=)` and both `enrich()` calls; correct the ledger line | patch |
| G4 | `rsid_index` is not passed to `enrich()` (×2) or `lookup_variant` (`services/hints.py:289`). Upstream docstrings name "the registry's enrich step" and "the registry's hints" as the hosts it is for. The guards filter `_cache` and miss it. The lane is unbuilt on both boxes | Pass the configured index path (a setting, or `lane_destinations`), extend the guard to `rsid_index`; operator: `just-dna-enricher cache rebuild --only ensembl_rsid_index` on each box (about 42 min, 6 GB) | patch (+ operator) |
| G5 | `draft_gene` (cpic) runs `offline=True` with no `sequences=` (`services/drafting.py:214-219`), so DEL/INS/repeat notation rows are withheld though both boxes bind a FASTA. `_civic` at `:181-186` passes it. E2's twin | Pass `sequences=shared_sequences()` | patch |
| G6 | `enrich_expression` gets no `mane_cache` (`services/passes.py:457`), though upstream consults MANE even with an explicit interval (`expression.py:258-262`, `distance_to_gene`). `PASS_LANES` (`:88-93`) lacks `mane`, so `/caches` tags mane `proxy: lookup` only and `drop-caches` would take it without `--force` | Pass `mane_cache=settings.mane_cache` and add `"alphagenome expression": "mane"` to `PASS_LANES` | patch |
| G7 | `KEY_COLUMNS` (`services/lanes.py:55-58`) lacks the upstream-declared `drug` (cpic/recommendations), `ref`/`alt` (clinvar, pubmind, opentargets/variants), and `rs` (dbsnp_history/merged and unsupported, ensembl_rsid_index). Live: `dbsnp_history/merged` offers no key at all | Derive the key set from `KEY_COMPARES` ∪ ours and add `rs` (accept `rsid` and map it to the integer) | patch |
| G8 | `ipd_imgt_hla` cannot be served even once built: its payload is `Allelelist.txt`/`Deleted_alleles.txt` (`ipd_imgt_hla_snapshot.py:17`), and `_local_files` keeps only `.parquet/.json/.csv` (`services/lanes.py:157`). `.env.template:246` promises keyed lookups. The lane is absent on both boxes | Add a reader for the two `#`-headed files keyed by `Allele`/`AlleleID`; operator: `registry warm-caches --lane ipd_imgt_hla --use non_commercial --apply` per box | patch (+ operator) |
| G9 | The lane guard is vacuous: `_all_lanes()` (`api/routers/lanes.py:18-24,143`) claims every lane, so `EXEMPT_LANES` stays empty while 2 lanes answer 404 and 1 table is unaskable | Have the guard require, per lane, a readable table with at least one key (against `KEY_COMPARES` where declared), or exempt a lane with a checkable reason (unbuilt here, payload format) | patch |
| G10 | `DRAFT_PROVIDERS` has 8 and the registry 7: `prs_supplement` (`draft_model_terms`, new in 0.12) is unserved, and no guard reads `DRAFT_PROVIDERS` (`tests/test_draft_api.py:178-189` reads `PANEL_SOURCES` only). Ledger D12 left serving it to the pm | Add a guard over `DRAFT_PROVIDERS` with an exemption map; serve `prs_supplement` (supplement upload, `model`, `source`) or exempt it with the pm's reason | patch (guard) / minor (serve) |
| G11 | Default `warm-caches` selects `RESOLUTION_REFERENCES` only (`cli.py:2068`), while every publish opens `ENRICH_LANES` (6) and re-derivation requires dbsnp_history (`REDERIVE_REQUIRED_LANES`). A fresh box provisioned by default publishes without the RM267 witness and the dbSNP history. Both boxes hold them today | Default to `ENRICH_LANES` (the `publish` readers) | patch |
| G12 | `pullable_lanes()` treats "has `ensure`" as "published" (`services/enrich.py:174`), so `/caches` shows `ipd_imgt_hla` as `route=pullable` with an empty `route_reason`, although it is built per host from the curators' source (`per_host=True`, no publish repo) | Read `per_host`/`publish_repo`, and report "fetched and built on this host" with upstream's `unpublished` sentence | patch |
| G13 | Three upstream check passes on lanes both boxes hold are not run here: `clinpgx check-labels` (drug_labels), `alphagenome check` (alphagenome_avi, about 30 GB per box, RM193), `strchive check-repeat-bands`. Each lane's only reader is the keyed lookup | Add `/check` legs (`?labels=`, `?alphagenome=`, `?repeat_bands=`) or record them as out of scope beside `EXEMPT_PRODUCERS` | minor |
| G14 | LitVar (`litvar coverage`/`gene`, NCBI, upstream since ≤0.10) has no route, and no roster names it, so no guard will ever ask | Add `/hint/litvar` (ncbi budget), or record the exclusion | minor |
| G15 | Live clients paced per run, not per process: `enrich_gwas(client=None)` (own `PacingGate` per instance, `gwas.py:254`), `enrich_ld_pairs(client=None)` (own gate against Ensembl REST beside the resolver's), `enrich_literature(bioc=None)` (no bundle field). Serialized today only by `enrich_max_concurrency=1` | Process-wide gates or clients as `pgs_catalog_client` does (`services/enrich.py:424-448`); file `bioc` as a `CLIENT_FIELDS` member upstream | patch |
| G16 | `/hint/*` online takes the shared bundle without an enrichment-gate permit (`api/routers/hints.py:176-186`), against CLAUDE.md's "anything that takes the shared bundle must also take a gate permit". The router's own doc (`:12-14`) reasons the order, so this looks deliberate | Write the hint exception into CLAUDE.md (PaceLedger plus client pacing in place of the permit), or add the permit | patch (doc) |
| G17 | The `catalog_score_terms` exemption reason is half stale: "no upstream size limit before their RM574" (`proxy_coverage.py:41-44`), now capped by `BoundedPgsCatalogClient`. The gate half holds at v0.12.1 | Reword the comment to the gate reason alone | patch |
| G18 | The ensembl lane lists a phantom `manifest` table keyed `gene`: the local filter keeps `manifest.json` (`services/lanes.py:157`), the remote one drops it (`:175`), and a non-parquet table defaults to `["gene"]` (`:259`) | Drop `manifest.json` locally as remotely | patch |
| G19 | Doc drift: `METRICS_REFERENCES` (`services/enrich.py:83-86`) and the `warm-caches` help (`cli.py:1989`) say nothing here reads `constraint`; live `/caches` tags it `check: metrics` and `proxy: passes` | Fix both sentences | patch (doc) |

**Decisions, not defects** (recorded for the lead): `/derived`'s enrich step follows the box's `enrich_offline`, not the
caller's `offline` (D3), so `resolution.csv`'s online flavour is never proxied. Drafts are offline-only by design. `/check`
legs are not charged in `PaceLedger`. Every lane on both boxes is `configured=False`, so the "configured, not resolved"
discipline is inert there, and the ladder (cache base) decides.

The registry tree was clean of my changes. `git status` shows `docs/seats/LEAD_NOTES.md` modified, by another session.
