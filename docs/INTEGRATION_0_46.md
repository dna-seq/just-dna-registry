# Integrating registry 0.46 — what changes against 0.45

**For upstream's 0.16.0**, cut on 2027-01-01 (701589e0); their page is `docs/INTEGRATION_0_16.md`. This release follows as soon as PyPI serves those packages.
The items marked **[0.16]** come with them; upstream's review of them is closed. For **just-dna-lite**, **just-module-creator** and anyone else who calls the REST API
or `RegistryClient`.

## 1. What you must change

- **If you create organisations, organisation namespaces or accounts with a `test-` name on production**, send `allow_test_data=true`
  (`RegistryClient.create_org`, `create_org_namespace`, `register`). Without it each is `422 test_data_on_prod`, as `claim_namespace` has been
  since 0.14. Nothing changes on the polygon, for any other name, or for a name that exists already.

- **[0.16] Move to format 0.16 first, then to this release, a server and its clients together.** A 0.15 reader refuses a manifest that carries one of
  the four new warning codes: `logo_magic_mismatch`, `derived_rows_of_another_species`, `trait_category_unused`, `condition_source_terms_unknown`.
- **[0.16] If you keep your own list of authored file names, add eight**, or a re-upload loses them: `heritability.csv`, `condition_facts.csv`,
  `ancestry_markers.csv`, `ancestry_loadings.csv`, `ancestry_groups.csv`, `ancestry_axes.csv`, `ancestry_people.csv`, `ancestry_parameters.csv`. Each has a parquet of the same stem.
- **[0.16] If your spec has a file of your own under one of those eight names**, rename it, or give it the format's columns: a publish or `/check` refuses it otherwise (upstream
  RM776). Under 0.15 it was left out of the module without a refusal. No version stored on either server has such a file (2026-12-30).
- **[0.16] If you join `sv_extents.parquet` to `haplotypes.parquet`**, match `variant_chrom` and `variant_start` with `chrom` and `start`, and the allele, never `variant_key` (upstream RM784).
- **[0.16] Do not assume a module says something about a person's variants.** `ancestry_markers.csv` or `ancestry_loadings.csv` may lead a
  module with no variant of its own: its sites are a reference panel, `stats.variant_count` is `0`, and the variant catalogue (`/variants`) lists none of them.

- **[0.16] Do not send a `resolution.csv` written by enricher 0.16 to a server on 0.45**: its verdicts name the alleles they judged (upstream RM747), which
  a 0.15 compiler cannot read, so a strict publish may refuse the module. If you edit `alts` afterwards, run `just-dna-enricher enrich --rederive` again.
- **[0.16] If you enriched a spec with a preview build of 0.16**, run `just-dna-enricher enrich --rederive` with the released one before you publish it.
- **[0.16] If two rows of your `variants.csv` share an rsID and a coordinate that Ensembl spells differently**, check the second row's `alts`. 0.15 could pass it on the
  first row's verdict; 0.16 refuses a strict publish when that ALT is a different event (upstream RM747, RM783, RM808), and every publish here is strict. Correct the ALT or the
  coordinate, then run `just-dna-enricher enrich --rederive`. Re-deriving alone does not clear it. No latest version on either server has such a pair (2027-01-01).
- **[0.16] If your `literature.csv` already says a quote was not found, ask again**: the better search of section 2 does not reopen a stored answer. Run
  `just-dna-enricher literature --rederive` on the spec, or leave `literature.csv` out of what you send to `/check` or `/derived`. Our sweep does not touch that table.
- **[0.16] If your spec is about an animal and `withheld_rsids` names one of its rsIDs**, a row of `resolution.csv` may hold a position the reference contradicts, as its only
  one (upstream RM745). Delete that row and enrich again. No module on either server needs it (2027-01-01).
- **[0.16] If you score people (just-dna-lite)**, have `just-prs>=0.12.9` before you read a module compiled by 0.16: an identity score may carry one `covariate=constant` row, and
  0.12.8 and older refuse the whole module (upstream RM757).
- **[0.16] If you match a score's reference statistics by ancestry**, accept `multi` in `score_references.csv` and its parquets (upstream RM732): a pooled
  cohort. Match it to no single ancestry.
- **[0.16] If you place a person on a score's distribution**, skip the rows of `score_references.csv` whose `statistic` is `auc` (upstream RM653): that is how well
  the score separates a cohort, not a point on its distribution. Its optional `phenotype` names the outcome, for a score with several, and belongs to the row's key.

## 2. New in answers you already read

- **`warnings`** on the answers of those three routes: a list, empty unless a `test-` name was accepted on production on request. An older
  server sends no such key.
- **An older server ignores the flag** and accepts the name without a word, as it did.
- **`enrichment.literature.quotes_not_found`** on `/check`: the citations (a PMID, or a DOI cited alone) whose text and supplementary files were all read and
  lack an authored quote. Show it first. `fulltext_misses`, unchanged, is the open case: the text lacks the quote and a supplementary file went unsearched. An older server sends no such key.

- **[0.16] A logo whose bytes are not the image its name says** is a warning on a publish (`logo_magic_mismatch`) until format 1.0, while replacing the logo of
  a published version refuses it (`422 invalid_logo`, since 0.45.2). The two differ on purpose. A logo that cannot be read refuses a publish (`logo_unreadable`).
- **[0.16] A spec whose `species` contradicts its `genome_build`** is refused by `/drafts` too, `422 draft_failed`; a publish refused it already.
- **[0.16] `/check?literature=true` reads more**: every version of an open article's supplements from PMC's own store, Word files, and files packed in a
  `.zip` or `.tgz` (upstream RM774), so a quote that was unchecked may be found or be reported as missing. `unread_supplements` can name new reasons, and a packed
  file as `ARCHIVE/MEMBER`; show them, do not match them. A quote that stands only in a workbook's comment or drawing, or in a file attached to a PDF, still counts as absent (upstream RM800),
  and so does one in a table printed as an image on a PDF page that also has text; nothing reports that page as unread.
- **[0.16] A module with no variant and no gene table** (an ancestry panel) carries `stats.clin_sig_counts` and `clin_sig_variant_counts` with every tier at `0`, where both
  were `{}`. Read `{}` as *not counted* only on a version compiled before.
- **[0.16] A structural duplication matches a sample's call from an overlap of 0.6**, not 0.7, in upstream's `sv_extents.sv_call_verdict`. Nothing here calls it; if
  you store its answers, work out those of `DUP` rows again.

- **[0.16] `enrichment.withheld_rsids` and `partially_withheld_rsids`** on `/check` and in `check.json`: for a module about an animal, why Ensembl gave an rsID no
  usable position, by reason. Read the second even when `unresolved` is empty. Until now only the server's log said it.
- **[0.16] `facts` on a card and a module page gains `heritability`, `condition_facts` and `ancestry_panel`**: whether the latest version carries each. Use
  `ancestry_panel` to tell a panel from an empty module, since both count no variant. An older server sends none of the three.

## 3. New to call

- `registry-client claim-namespace` and `registry-client register` take `--allow-test-data`.
- **[0.16] `definitions`** on `POST /drafts?source=cpic`, `RegistryClient.draft` and `registry-client draft` (`--definitions/--no-definitions`): `false` leaves the
  star-allele definitions out under `non_commercial` too, `true` refuses the draft (`422 draft_failed`) where the declared use does not allow
  them. Unsent, nothing changes. An older server ignores it.
- **[0.16] `has_heritability`, `has_condition_facts` and `has_ancestry_panel`** filter `GET /modules` and `RegistryClient.list_modules`, reading a store without a
  registry included. Leaving one out does not filter; `false` keeps the modules without it. An older server ignores them and answers unfiltered.

## 4. Known limits

- **[0.16]** `ancestry_people.csv` holds published reference people (an id, a group, a place on the axes, no genotypes), and a public module publishes them.
- **[0.16]** An ancestry panel counts towards the size limits of a spec like any table. No route of ours reads a panel by population.
- **[0.16]** The module page says that `heritability.csv` or `condition_facts.csv` is there and shows none of the figures. Read the parquets.
