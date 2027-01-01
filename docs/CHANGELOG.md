# Changelog

All notable changes to **just-dna-registry**. Format follows
[Keep a Changelog](https://keepachangelog.com/); versions are [SemVer](https://semver.org/).

Full API: [API-REFERENCE.md](API-REFERENCE.md) · client: [CLIENT.md](CLIENT.md) · plan:
[ROADMAP.md](ROADMAP.md).

## [Unreleased]

**Client surface:** `create_org_namespace`, `create_org` and `register` take `allow_test_data=False` (0.46). On a production server, a call to one of them
with a `test-` name and no flag is now `422 test_data_on_prod`; every other call is unchanged.

- **Format 0.16, in preview** (branch `format-0.16-adoption`, on upstream's 0.16.0 cut, 701589e0; the pins move when it is on PyPI). Its eight authored
  tables are kept through a publish, a sweep and a download: `heritability.csv` and `condition_facts.csv` (cited facts about a trait), and
  six for an ancestry reference panel, which may be a module alone: `ancestry_markers.csv`, `ancestry_loadings.csv`, `ancestry_groups.csv`,
  `ancestry_axes.csv`, `ancestry_people.csv` and `ancestry_parameters.csv`. `POST /drafts`,
  `RegistryClient.draft` and `registry-client draft` take `definitions` for `source=cpic` (upstream RM755).
  A card's and a module page's `facts` say whether it carries `heritability`, `condition_facts` or an `ancestry_panel`, `GET /modules` filters on each
  (`has_heritability`, `has_condition_facts`, `has_ancestry_panel`), and the console shows them. For a module about an animal, `/check`, `check.json` and a
  refused publish say why Ensembl gave an rsID no position (upstream RM731), which only the server's log did.

- **Production asks the `test-` rule at every door that creates a name** (S51, just-module-creator). An organisation could claim a `test-`
  namespace that the personal claim refuses, and `POST /orgs` and `POST /auth/register` took a `test-` handle that a rename refuses. All three
  now answer `422 test_data_on_prod`, and with `allow_test_data=true` they accept the name and say so in `warnings`, a new field of their
  answers. It matters for a handle because `registry purge-test-data` deletes an account by the same prefix, its keys included. A fresh key
  for an account that already exists is never refused. `registry issue-key` (a new account) and `registry create-org` ask it too, and
  `registry-client claim-namespace` and `register` have the `--allow-test-data` their refusal tells you to use. The polygon asks nothing, as before.

- **A catalog database older than 0.11 can be brought up to date again.** The first facet migration wrote every facet the code knew, so it stopped on a
  column a later migration adds. Neither of our servers is affected: both passed it long ago.

- **`/check?literature=true` names the article a quote is missing from**: `enrichment.literature.quotes_not_found`, in `registry-client check` and the
  console too. A quote looked for in the text and every supplementary file, and not found, was only a count (`0 of 1`). `fulltext_misses` was
  described as that list and is the other one: the text lacks the quote and a supplementary file went unsearched. Its values are unchanged.

- **`registry revalidate --check-pmids` asks about every table that cites.** Citations in `meta.csv`, `model_organisms.csv` and
  `score_references.csv` were never put to NCBI, because upstream's loader reads the table kinds only.

- **`registry-client check` says what to do after replacing a quote that was only the article's title**: delete that article's row from the
  spec's `literature.csv`. The stored row is fetched again only when the number of quotes changes, so the new quote kept the title's
  "found" even where the article does not contain it (upstream RM809, to be fixed in format 0.17).

## [0.45.3] — 2026-12-31

**Client surface:** unchanged.

- **A `HEAD` moves no popularity counter.** FastAPI 0.170 answers a `HEAD` with the `GET` handler, where it answered `405`, so a link checker
  would have raised the public download count on `…/download` and `…/files/{path}`, and the `views` and `search_hits` behind
  `sort=popular` on a module's card and the listing.
- **Renaming an account or a namespace into `test-` on a test instance says what the purge would then delete** (S52, just-module-creator).
  `warnings` was empty there, where production already said it. A dry run shows it too, and nothing is refused.
- **A module's card describes its latest version, whichever was published last** (S53, just-module-creator). A patch to an older line
  rewrote the card's `title`, `description`, `icon`, `color`, `genome_build`, `license`, `owner` and `readme` while `latest_version`
  stayed, so a listing, and `?license=` with it, gave the current version another version's licence. All but the readme now follow
  `latest_version` through a publish, a yank, an unyank and a delete, and a start corrects the cards already wrong. The readme
  changes with a publish or an amend of the latest version only; after a yank or a delete of it, amend the readme of the version the
  card now shows. Production had no such card on 2026-12-30 (41 read); the polygon had two, both the reporter's probes.
- **A `/check` or `/derived` past its time limit answers its `504` at once with anyio 4.17 too.** That release waits for a worker thread
  it was not told to abandon, so the answer would have come only when the work ended, and the worker of a `/derived` was told to stop
  no sooner. An install that resolves anyio by itself, not from this lock, has this on any earlier version.
- **Upstream 0.15.3, all three packages, in the lock** (the floors stay). A keyed lookup on `/lanes` finds a GWAS trait cell that names
  several ids again (RM736), and a cache download that is resumed after the file changed upstream starts over (RM738). No compiled byte
  moves, so no sweep. The weekly bump with it: FastAPI 0.170.9, huggingface-hub 2.9.0, Typer 0.35.0, anyio 4.17.0, httpx2 2.18.4,
  python-dotenv 1.2.5.

## [0.45.2] — 2026-12-28

**Client surface:** unchanged.

- **A logo amend refuses bytes that are not the image its name says** (S50, just-module-creator). `POST …/versions/{v}/logo` read
  only the file name's extension, so plain text named `logo.png` was stored, put on the card, and answered `200`. A part whose
  leading bytes are not PNG's signature (for `.png`) or JPEG's (for `.jpg`, `.jpeg`) is now `422 invalid_logo`, the error a wrong
  extension already gave, read from upstream's `LOG_IMAGE_MAGIC`. The part is also bounded by `max_upload_bytes` before it is read (`413 upload_too_large`), as an
  archive is; it was read whole. A logo inside a published spec is checked by its extension only, in the compiler: upstream's
  RM764 (a warning first).
- **Upstream 0.15.2, all three packages, in the lock** (the floors stay). `/check?variant_impact=true` on a server whose AlphaGenome key the
  Atlas rejects or restricts now answers `no_credential` for the variants it could not score, where each was a finding (RM756, RM760). A
  module that names no variant but carries frequency, clinical, GWAS or Open Targets rows gets a `derived_row_orphan` warning, once per
  table (RM758). No compiled byte moves, so no sweep.

## [0.45.1] — 2026-12-27

**Client surface:** unchanged.

- **A CPIC draft no longer writes phenytoin or fosphenytoin advice as *CYP2C9*'s alone** (upstream RM754, enricher 0.15.1). CPIC gives it by *CYP2C9* and
  *HLA-B* together; the draft wrote "No adjustments needed" and dropped "do not use" for carriers of HLA-B\*15:02. It now writes no row for
  either drug and says why: it names *HLA-B* once the box holds CPIC's rebuilt snapshot, and reports conflicting advice on the older one. **Delete such a row if you hold one**: a draft only adds.
- **Live CPIC lookups work again** (upstream RM753); 73 of its 109 drugs failed. Format and compiler stay at 0.15.0, and no sweep is needed.
- **The publish and import steps are written by the standard logger**, and `eliot` is no longer a dependency (with it go `boltons`, `pyrsistent` and
  `zope-interface`). Under `REGISTRY_DEBUG` the lines are the same kind of JSON, now from the logger `just_dna_registry.steps`: `task_uuid`,
  `action_type`, `action_status` and `message_type` keep their names, and one request's lines still share one `task_uuid`. `task_level` and
  Eliot's own `timestamp` are gone; the log line carries the time.
- **A publish of test-prefixed data accepted on production says so**, in `publish_notes` and in the server's log. 0.14 promised both; the
  publish wrote it at debug level only, and its answer said nothing.

## [0.45.0] — 2026-12-27

**Client surface:** new `hint_eqtl`; `publish` and `import_module` answer with `publish_notes` beside the manifest; every existing call is unchanged.

- **A publish that passes says what it found.** `publish_notes` on the answer of `POST .../versions` and `.../versions/import`: what the server rewrote in
  the spec, the enrichment's findings, and each check that did not run, with why. Only a refused publish said so until now. The
  notes are about the run: the stored `manifest.json` never holds them, and dumping the client's answer leaves them out. `null` means not
  known: an older server, or an answer the client recovered after a lost connection. `registry-client publish` and `import` print them.
- **`GET /caches` reads each lane's state from upstream's own report**, where a second loop here answered it. `partial_reason` is new: what is wrong
  with the files a `partial` lane holds, where the lane can say. States keep their names, and no path is in any reason. The
  console and `registry-client caches` print it.
- **Whether a variant is an eQTL, with *tested, none* told from *never tested*.** `GET /hint/eqtl` (`hint_eqtl`, `registry-client hint eqtl`) asks
  upstream's own GTEx v8 reader about one placed GRCh38 allele, for every gene and tissue or for one. An empty `significant` answer from
  `/lanes/gtex_eqtl` could mean either. A substitution spelled the other way round is found, and its slopes are named as on
  GTEx's ALT (`effect_allele`). A server that does not hold the lane says so (`503`); it never answers `untested`. **An operator pulls the lane once**:
  `registry warm-caches --lane gtex_eqtl --apply`, about 0.9 GB.
- **An app on an older format may go on reading what is published**, now a promise with a test (just-dna-lite's #68): no read of a module is refused over the
  caller's format, a module not known to be human apart. It is about bytes: a reader picks the newest version its own format validates. Nothing changed in the answers.
- **A sweep records how long each module took.** `GET /admin/runs/{id}` carries `seconds` per module, `null` for one decided without a re-publish and
  in every earlier sweep. `drift_to_read`, kept in the run's record since 0.31.1, now reaches the answer; the response model dropped it.
- **Format 0.15.0 on all three tiers.** A 0.14 client and a 0.45 server refuse each other: move both. What to change is in
  [INTEGRATION_0_45.md](INTEGRATION_0_45.md), and the operator's steps, a sweep among them, in [UPGRADE.md](UPGRADE.md).
- **Known defect: `/drafts?source=cpic` writes wrong phenytoin and fosphenytoin advice** (upstream RM754, in every release until now). It drops "do not use" for carriers
  of HLA-B\*15:02. Draft none until 0.45.1, which takes upstream's fix. Production holds none; the polygon holds one test module.
- **An animal's assembly with no `species` stated is refused, with the line to add** (upstream RM706): `422 species_unstated` from a publish, `/check`,
  `/derived` and `/drafts`; the last three are refused before anything is charged. 0.44 let such a module through and noted that every answer in it was about
  humans; that note is gone. `/validate` says it with `would_publish_module_level: false`. `species_to_state` names the taxon of the module's `genome_build`. A module that states another organism is
  treated as before.
- **A summary-statistics pass ends with its request** (upstream RM691). It could read for an hour after the caller had its `504`, holding the one
  enrichment permit. It stops at the request's own time now, runs after every other pass so that their tables are not lost to it, and
  says for each unread study what to do: re-run, ask for fewer studies, or nothing helps. A study the host did not answer for is `unavailable`, no longer `failed`.
  A mistyped or withdrawn accession, and a request the Catalog refuses, are told apart from a study with no published file.
- **A variant-impact check that could not ask AlphaGenome's Atlas says whose remedy it is** (upstream RM711): no key on this server, or no answer,
  once and in one line, where both read as *no client*.
- **A lane can be asked by an ontology trait** (upstream RM692): `efo_traits` is a key of the GWAS Catalog's `associations`, matched on each id inside the
  cell, `EFO:0004611` and `EFO_0004611` alike. Where upstream reads a cell by a rule of its own, that rule is what runs here too, never an exact match that
  would answer nothing. `compares.gene_id` on GTEx now says upstream's words.
- **`sv_extents.csv` is kept, hashed and served** (upstream RM688): how exactly a paper placed a structural variant. It is authored, so it is part of the
  `content_signature`. It states no claim of its own, and the variant catalogue does not read it.
- **CPIC's terms are said per table** (upstream RM721): a keyed read of its curation tables answers CC0, one of `allele_definitions` the terms that refuse a
  sale. `table_terms` on `GET /caches` and `GET /lanes/{lane}` names the tables that differ from their lane.
- **`/check?pgx=true` asks CPIC without a declaration** (upstream RM721), where the default `unstated` skipped it: CPIC's own curation is CC0. PharmVar and
  ClinPGx still need `non_commercial`, and `commercial` is still refused whole where either would be asked. A module whose licence table records
  no-sale terms keeps them.
  `/drafts?source=cpic` into a fresh folder answers under any declaration, and hands out the star-allele definitions only under `non_commercial`.
- **An empty `unresolved` says whether anything needed a position** (upstream RM686): `subjects` on `/check`'s `enrichment` and in `/derived`'s
  `check.json` counts the variants considered, and `0` is nothing to resolve. The console and `registry-client check` say it.
- **`registry warm-caches --source` checks the path before any lane downloads** (upstream RM705): a file, or a release folder for the lanes whose
  builder reads one (`gwas_catalog`, `gtex_eqtl`).
- **A module compiled by a compiler whose stamp nobody can read** takes its organism from its genome build (upstream RM696), where it was *cannot say*.
- **A table that is not UTF-8 is a coded finding, `not_utf8`** (upstream RM693), where `/validate`, `/check` and `/derived` answered a bare `500`.
- **`registry revalidate --recompile-check` reads on past a version whose enrichment is refused**, and names the refusal as what blocks it.
  It ended the whole run there.
- **`registry-client signature` on a spec that cannot be read** says why and exits 2 (upstream's review of 0.15). A broken `module_spec.yaml` got a
  signature computed without its genome build.

## [0.44.1] — 2026-12-26

**Client surface:** unchanged.

- **A server that does not hold the Ensembl lane answers it from the hub again.** The published snapshot keeps optional column groups
  (`groups/cadd/` and six more) under the core's own file names. `POST /lanes/ensembl/homo_sapiens` read all 200 files as one table and
  failed on a missing `start`; so would a server that had pulled a group. A group is no table now: it states no position and is read
  only joined to the core.
- **`GET /caches` states the terms of each Ensembl column group a server holds** (upstream RM437, RM583): after the core's, one `licence`
  entry a group, its name in `group`. CADD's scores are non-commercial in a snapshot whose core refuses no use. Neither of our servers holds one.
- **A lane keyed on a number says upstream's words for the compare** (upstream RM647): `compares.rsid` on `dbsnp_history` is now
  the text the enricher declares. How a key is read has not changed.
- **Upstream 0.14.2** in the lock; the floors stay `~=0.14.0`.
  - `/validate`, `/check` and a refused publish may carry a new `info` line, *Files not carried into the artifact and not uploaded*
    (RM678), naming each file the compiler neither reads nor carries. It speaks of the compiled artifact: `draft_rows.csv` is named there and
    is still stored with the version, which our own line beside it says.
  - `/check?pgx=true` compares ClinPGx genotypes allele by allele (RM712). It compared sorted letters, so `CTC/TTT` met `CTT/CTT`.
  - `/validate` no longer says a selector matches nothing when the row it names was refused (RM681).
- **No sweep.** Upstream corrects `resolution.csv` (RM643, low severity), so `registry upgrade` now plans to re-derive nearly every module.
  Leave that for 0.45, whose sweep re-derives them anyway: one PATCH a module, not two.

## [0.44.0] — 2026-12-25

**Client surface:** `list_modules` gains `species=`, `derived` gains `study=`, `draft` gains `trait=`, `include_flank=`, `max_p=` and
`max_variants=`; every existing call is unchanged.

- **Which organism a module is about** (format 0.14's species). A card, a detail and each entry of a version list carry
  `species: {species, name, source}`: the NCBI taxon, the author's label, and where the taxon was read. A version entry carries its
  `genome_build` too. `GET /modules?species=9615` lists the modules about one organism; one whose organism cannot be said matches
  none, human included. The console, `registry-client list` and the store's index show it. A database gains the column, filled from the
  stored manifests, when the server starts.
- **A module not known to be human is withheld from a client older than format 0.14**, which drops the species without a word and
  would match a dog module against a person. By its `X-Format-Version`, such a client's listing holds human modules only, and
  a read of another module is `409 client_format_too_old`. A request that names no format (a browser, `curl`) is served, with the
  species beside the module.

- **A human-only pass asked of a module about another organism is refused by name** (upstream RM667): `422 species_mismatch` from
  `/check`, `/derived` and `/drafts`, with `passes` and the `species` stated, before anything is charged. `literature` answers for
  any organism. A publish is never refused over it: `enrich` asks none of its human sources and says so. `/check` carries that as
  `enrichment.declined`, because every empty list beside it means *not checked*; the console and `registry-client check` print it.
  A sweep leaves such a module's `resolution.csv` alone.
- **A check says when an rsID's state is an answer the server stored earlier** (upstream RM633): `replayed` beside `live_asked` on
  `stale_rsids` and `rsid_warnings`, `rsid_replayed` on `/hint/variant`. Through 0.43 a stored answer read as asked now.
- **A check names every symbolic deletion that has a plain spelling** (upstream RM656): `spellable_deletions`, with the reference and
  alternate alleles a VCF would state. `spellable_deletions_not_checked` beside it says when the list is partial.

- **A snapshot lane states its licence** (S43, upstream RM583): `licence` on `/caches` and on the lane routes lists each source's terms,
  attribution included, and `licence_reason` says why where none is stated. `terms` keeps its meaning, the declared-use gate, and is
  `null` on a CC BY lane. The console, `registry-client caches`, `lanes` and `lane-rows` print it.
- **`registry warm-caches --verify` prints why a file could not be judged** as upstream's code (`hub_unavailable`, `no_pull_record`, ...).

- **`registry upgrade` states `species: 9606` on a module older than the field**, on a human build, when it re-publishes it, so the
  successor does not carry `missing_species` for good. `content_signature` does not move. It is never a reason to re-publish by itself.
  **A module its author closed is left as it is**: the added line would drop the closure, so it keeps the warning and reads as human.

- **`/check?variant_impact=` says which side of `impact_threshold` each allele is on** (upstream RM658): `sides` and `side_counts`. A score
  the snapshot cannot place is asked of AlphaGenome's Atlas on a live check, where the operator opened that leg, and only under a
  `declared_use` the caller stated (RM668): the server's own declaration never stands in for it. At most 20 per request.
- **`gwas_summary_stats.csv` is carried, attested and served** (upstream RM609): harmonised GWAS tests, null results included.
- **`/derived?passes=gwas-summary-stats&study=GCST...&offline=false` fills that table** from the GWAS Catalog studies you name (upstream
  RM609): what each measured for the module's variants, with a study it could not read named apart from one that lacks the variant.
  Live only, charged to the `gwas_catalog` allowance, at most 5 studies and 300 lookups per request, and a study whose file has no index
  only up to 200 MB, shared by the request's studies (`REGISTRY_GWAS_SUMMARY_STATS_*`).
- **`/drafts?source=gwas` starts a module from one gene or one trait** (upstream RM608): a `variants.csv` row per rsID the GWAS Catalog
  associates with it, for a person to finish, and the published effects in `gwas_effects.csv`.
- **An offline `gwas` pass answers from a dated GWAS Catalog release** (upstream RM607) where the server holds the new lane `gwas_catalog`;
  through 0.43 it only said it was offline. `POST /lanes/gwas_catalog/...` answers by `rsid` in both tables. The lane `gtex_eqtl`
  (GTEx v8 eQTLs, upstream RM555) answers by `chrom` and `start`, and by `gene_id`, an Ensembl id with or without its version. Upstream has published both.
- **A lane whose snapshot is not published yet answers `404 lane_not_available`**, and a hub that does not answer `503 lane_unreachable`.
  Both were a `500`.
- **A check of a module on an animal's assembly that states no species says its answers are about humans**, in `enrichment.notes` on `/check`
  and `/derived`. Upstream asks the human sources of such a module and says so in the server's log alone.
- **An animal module's rsIDs get positions from Ensembl's own species** (upstream RM683): dog, cat, cattle, horse and mouse, on the assembly
  Ensembl serves today. `/derived?offline=false` hands them back in `resolution.csv`, `/check` reports `enrichment.species_link`. The
  compiler does not apply them yet, so the author copies them into `variants.csv`; a refused publish says so.
- **`registry-client derived` prints what every pass said**, one that ran included: a study left unread, or an rsID nobody answered for, was
  silent there.
- **Two modules' claims about one rsID compare only where the reference allele agrees** (upstream RM533). At a site with both an insertion and
  a deletion, `T/T` is a non-carrier of one and homozygous for the other. Each claim carries its `ref`, and `incomparable` gains
  `other_reference_allele` and `no_reference_allele` (an unplaced row with an allele longer than one base).
- **A bound polygenic score's terms are kept once fetched** (upstream RM551), in the lane `pgs`, so a second run needs no network. The lane
  answers `POST /lanes/pgs/...` like any other. The size limit is upstream's own now (`REGISTRY_PGS_MAX_ROWS` still sets it).
- **A plan says when this server would refuse to run it** (S48): `would_refuse` beside `status: planned` in `/derived`'s `check.json`, the same
  `error` the request gets without `plan_only`. It was only in the sentence.
- **A request turned away because the server is busy costs none of the caller's daily allowance** on `/derived`. It kept the charge.
- **A failed `alphagenome expression` pass says what it had found before it stopped** (upstream RM665).
- **The reference-allele check says how many rows gave it nothing to compare** (upstream RM592): `missing_ref_count` on the detail's
  `verification.checks[]`, and a column in the console. The manifest also counts, per gene, the diplotype pairs that can be placed from
  the module's files alone (`compilation.diplotype_pairs`, RM594), and lists the pairs an unphased file cannot tell apart
  (`compilation.diplotype_ambiguities`, RM266).
- **A citation check looks for a quote in the article's supplementary files too** (upstream RM496), where the article is open access.
  `literature.unread_supplements` on `/check` names each file it did not read and why; a quote not found there is unchecked, not missing.
  The console and `registry-client check` print it. A server reads at most 20 MB per article: `REGISTRY_LITERATURE_SUPPLEMENT_MAX_BYTES`,
  and waits at most 75 seconds per file: `REGISTRY_LITERATURE_SUPPLEMENT_SECONDS`.
- **A species name that belongs to another taxon is refused, and so is a non-human module that states no `genome_build`** (upstream
  RM679), by `/validate`, `/check` and a publish alike. Two modules on `T2T-CHM13` and `T2T-CHM13v2.0` are on one build where claims are compared.
- **Every refusal of a spec says why by code** (upstream RM378): `errors_summary` beside `errors`, counted by code, on `/validate` and
  `/check`, on the `422` of a publish and of `/derived`, and per module in a sweep's record. The console and `registry-client` print it. A
  wrong genome build is read by its code here too, where through 0.43 it was matched in the sentence.
- **`haplotype_open_positions.csv` is carried, attested and served** (upstream RM669): the positions where a star allele accepts more than one
  base. `/drafts?source=cpic` writes it, where it used to drop those positions. Its rows count toward the variant limits.

## [0.43.8] — 2026-12-25

**Client surface:** unchanged.

- **Undoing a sweep on a HuggingFace store takes one commit a version, not one a file.** `registry revert-run` put files back one at a
  time, and on HuggingFace each was a commit: 22 for a sweep of two small modules, so some hundreds for a whole catalog. HuggingFace
  limits commits per hour, so such a revert could stop partway. It also lists each version once instead of asking file by file. On a disk
  nothing changes but the count of requests.
- `registry upgrade` on a HuggingFace store is now tested whole: the sweep, its index, its revert, and a hub that refuses one module, which
  costs that module a retry and no second re-derivation. The hub in the test is in memory; no sweep has run against the real one yet.

## [0.43.7] — 2026-12-25

**Client surface:** unchanged.

- **A published manifest is served as it was stored** (S49). `GET .../versions/{v}/manifest`, the version's archive and the detail's
  `latest_manifest` were written out through this server's own model, so a version compiled by an older format came back with every field a
  newer one had added, as `null`, and a reader of the older format refused it. A field the version never had is now absent there, so read a
  manifest with defaults, as `ModuleManifest` does. What was stored is right and needs no repair: none of the 664 manifests on our two servers
  held such a field.
- **Changing a logo, a readme, an owner or a namespace's name changes that alone in the manifest.** Each rewrote the whole document the same way,
  and so did the copy to a HuggingFace store where the catalog's manifest differed from the disk's.

- **Weekly dependency bump of 2026-12-24**: httpx2 and httpcore2 2.18.2, a patch of each. Nothing else in the lock moves.

## [0.43.6] — 2026-12-24

**Client surface:** unchanged.

- **`/check` no longer prints where a server keeps its snapshots.** With `acmg=true` on a server that has no ACMG list, the warning
  named the folder it had looked in. Every optional pass's warnings now name the lane instead, as the lane checks do.
  Both our servers hold the list, so neither printed it.

## [0.43.5] — 2026-12-24

**Client surface:** unchanged.

- **A sweep no longer drops an author's closure from a module it has nothing to migrate in.** `registry upgrade` rewrote every
  `variants.csv` it re-published with other line ends and empty columns, which moves the file's hash, and a closure holds only over the
  exact bytes. Such a file now goes through unchanged. A module whose rows are migrated still loses its closure: its rows did change.
  Be on this release before the next `upgrade --apply`; nothing else asks for a sweep.

## [0.43.4] — 2026-12-24

**Client surface:** unchanged.

- **A server can be installed with the AlphaGenome Atlas client** (S46): the extra `atlas`, beside `server`. A server whose operator opened
  that leg and lacked the client answered `skipped`; with it, `alphagenome expression` runs and `/caches` reads the leg `open`. A box
  run by `registry supervise` gets it from `REGISTRY_DEPLOY_EXTRAS` (add `atlas`, then restart the service once).
- **An expression interval counts both its ends**, as the enricher does since 0.13.1 (their RM659). One base (`start` equal to `end`) is
  accepted, an interval one base over the server's limit is refused, and an `end` before `start` is `422 expression_needs_interval`.
- **Format, compiler and enricher 0.13.1.** No reader refuses anything new. Upstream asks that `resolution.csv` be re-derived for
  haplotype sites authored with a reference base (RM601): the next `registry upgrade` does that, and this release asks for none.

## [0.43.3] — 2026-12-24

**Client surface:** unchanged.

- **An operator features modules by name, not only a whole namespace** (D13). `registry feature-module NAMESPACE NAME...` and
  `unfeature-module` set a flag of the module's own, for every name given or for none. A card's `featured`, the featured-first order,
  `?featured=true`, `?group=featured` and the store's index read a module as featured when it or its namespace is.
  A database gains the column when the server starts; nothing changes until a flag is set.

## [0.43.2] — 2026-12-24

**Client surface:** unchanged.

- **Every view, search hit and download is counted, however many arrive together.** 0.43.1 gave a count up when the database
  stayed busy for a quarter of a second: 204 of 641 page reads in a burst on the polygon went uncounted, 18 of 85 on production.
  A read now adds to a tally in memory, and one thread writes the tally about once a second, waiting as long as the database is
  busy. A page shows its new count up to a second or so later, and a server killed outright loses what it had not written yet.
- **A server that stores on HuggingFace no longer drops its own database locks.** After every write request it opened the
  database file to see whether the catalog had moved, and on Linux closing that file releases every lock the process holds on it:
  a `registry` command could then write in the middle of the server's own write. It asks SQLite instead. Neither of our servers
  stores there yet, so neither was affected. Be on this release before moving one.

## [0.43.1] — 2026-12-24

**Client surface:** unchanged.

- **Requests that arrive together no longer see each other's rows.** One database connection served every request thread, and two
  lookups running at the same moment could swap answers. Most raised, as a `500` or a false `404` (133 on production on
  2026-12-23). Some did not: a page answered for another module, and a request made with one key could be handled as
  another key's account. In a test of 140,000 key lookups by 32 threads at once, 890 named the wrong account. Every request, and every
  publish or check that outlives its request, now has a connection of its own. Every earlier release has the fault: move to this one.
- **A page read during a large publish answers at once.** Its view or download is not counted if the database stays busy for a
  quarter of a second. Any other write waits up to 30 seconds for the publish's own.

## [0.43.0] — 2026-12-23

**Client surface:** unchanged.

- **A module's page says what it was drafted from** (S24). `drafted_from` on the module detail: each source the latest
  version's authored tables came from, with its release as recorded ("clinvar, clinvar_2026-06-27"), read from the version's
  licensing ledger at publish and kept in the catalog. It is the publisher's word and carries no verdict: nothing says a
  newer release exists. `null` is *cannot say*, `[]` a ledger that names no such source. The console has a *Drafted from*
  block. For versions already published, an operator runs `registry project-drafted` once after the move.
- **`/check?variant_impact=` no longer sends an author to the Atlas for a variant too close to `impact_threshold`.** The run it
  named (`just-dna-enricher alphagenome check`) asks, and reports neither the score nor the side. The warning says what
  the snapshot holds, a rounded interval, and that a slightly different threshold decides the variant.
- **A server on the HuggingFace store no longer works from an old folder listing.** The library remembers each folder it has
  looked at, and never learns of our own writes. So a file stored after a look at its folder read as missing: the first live
  trial's `revert-run` put every file back and then reported them not restored. Every read now names the head commit, asked
  again after each write. A box storing on its own disk was never affected. Move a box to the store from 0.43, not before.
- **`GET /caches` no longer calls the AlphaGenome leg open on a server that cannot run it** (S46). The polygon had the switch
  on and no Atlas client, so every `alphagenome expression` request failed, a `plan_only` one too. Such a leg now reads
  `open: false`, the new `proxy_live_legs[].closed_because` says why, and the pass is `skipped` with the same sentence,
  free of charge. `registry-client caches` and the console print it.
- **Weekly dependency bump**: fastapi 0.168.4, starlette 1.11.2, python-multipart 0.0.37, huggingface-hub 2.8.0, typer 0.29.5 and five
  small ones. Nothing the registry calls changed. An upload whose multipart part header holds a bare line feed is now refused.
- **The docs name the servers by their short hosts**, `registry.just-dna.life` and `polygon.just-dna.life`. The longer
  `module-registry.` and `module-polygon.` names serve the same two boxes and stay, so nothing configured has to change.
- **The upstream packages are pinned as `~=0.13.0`** (D11): this minor and no other, the one the registry and its client speak.
  The same range as `>=0.13.0,<0.14` before it, so no install resolves differently.
- **The release suite reads upstream's examples** (V51): a clone at the locked format release, so the four tests that skipped on
  the release box run there. The reference's header names 0.39's hint fields (V43).

## [0.42.0] — 2026-12-23

**Client surface:** no call breaks. A client older than 0.42 cannot read what a 0.42 server compiles: format 0.13 is a
lockstep, so upgrade `registry-client` and the server together.

- **Format, compiler and enricher floor at 0.13.0.** A 0.12 reader refuses every verification record a 0.13 enricher
  writes (`drafted_copies`, upstream RM560) and any manifest with one of the four new warning codes. `content_signature`
  moves for a module whose DOI or ontology term is not written in its key form (RM545), so run `registry
  rederive-signatures` right after the move, dry run first: until then the duplicate check misses such data uploaded
  under another name, older versions included, which no sweep re-publishes.
- **A module's page says who wrote each of its check records** (upstream RM613). `verification.checks[].written_here`:
  `true` when this registry's own run wrote the record, `false` when it came with the uploaded spec, so it is the
  publisher's word, `null` when that was not recorded (published before 0.42, or upgraded from such a version). Kept in
  the catalog beside the version, never in the manifest, which anyone can write. The console has a *written by* column.
- **A draft's report counts a key it drafted twice on its own** (`repeated_in_batch`, RM562), apart from a row your spec
  already held (`already_present`); `registry-client draft` prints both. A row status added upstream later is counted
  under `other`, by its name.
- **The `gwas` pass of `POST .../derived` says how many rsIDs the GWAS Catalog never answered for** (RM606).
- **`POST .../derived?plan_only=true` says what an AlphaGenome interval would cost before it is scored** (RM610), where
  the operator opened the Atlas: free, for any size. `RegistryClient.derived(plan_only=)`, `registry-client derived
  --plan-only`.
- **`registry warm-caches --verify` reads each selected lane's files and compares them with their recorded digests**
  (RM612). A damaged or missing file is named, nothing is provisioned, and it exits 1. Not part of the plain dry run,
  because it reads the lanes whole.
- **`registry rederive-signatures` lists a split only where two modules shared a signature.** It listed every module
  whose versions differ, 124 on the test server, around the merges an operator has to read.
- **An uploaded `draft_rows.csv` is kept with the version** (RM560), so an upgrade knows which rows were copied from a
  source and does not count a copy as agreement with it. Both upload forms carry it, and the answer says that a download
  does not. `POST /drafts` hands it back with the drafted tables.
- **`verification.checks[].drafted_copies`**: the rows a check left out as copies of the release it compares with. The
  console has a column for it.
- **Every finding of the `/hint/*` routes carries its `code`** (RM634), so a caller matches
  `citation_not_open_access` rather than the sentence; `null` where upstream names none.
- **A CIViC draft counts the evidence items that share a row** (`folded_variants`, `folded_studies`).

## [0.41.0] — 2026-12-23

**Client surface:** no call breaks. `RegistryClient` takes a new optional `store`, and `hf://datasets/ORG/REPO` as its URL.
For a consumer: [INTEGRATION_0_41.md](INTEGRATION_0_41.md).

No public store exists yet: production moves to HuggingFace after a live trial, which has not run. What reads and writes
the hub here is tested against a stand-in for it.

- **`RegistryClient` reads a registry's store with no registry running** (D9), alone or as the fallback of one that does
  not answer. Listings, module details, versions, manifests and downloads keep their return types and their checks; a
  write, a hint or a filter the store's index cannot apply refuses by name, and a counter comes back `None`. In
  `registry-client`: `--url hf://datasets/ORG/REPO`, or `REGISTRY_STORE` beside a registry's URL.
- **A download from a server that stores on HuggingFace works, from old clients too.** Such a server answers a file with a
  redirect to the hub, and `RegistryClient` never followed one: `download()` would have kept the redirect's empty body
  as the file and failed its own check. It follows now, sending the hub no key, and the server gives the bytes themselves
  to a `RegistryClient` older than 0.41. Neither of our servers ran on this backend, so nobody met it.

- **A registry that stores on HuggingFace keeps an index of its catalog in the repo** (D9). `index.json`, at the root:
  every module with its card, its versions (each as the API lists it, with the commit that holds its files), its latest one, and the retired namespace names, so the repo can be read as
  a catalog with no registry running. The server brings it up after every write request and at boot, a `registry`
  command at its end, and neither writes it when it already says the same. A hub that refuses fails no publish: the
  index stays behind until the next change, and `/health` says so (`index`, on this backend only).
- **`registry fill-store --store ORG/REPO` moves a server's files to HuggingFace** (D9). It copies every stored version from
  the box's disk, one commit per module, and writes the index. It sends only what the store lacks, holds each file to the
  hash in the catalog's manifest and to the hub's own listing, and deletes nothing; a run that stopped is finished by the
  next. A version whose artifact is damaged on the disk is named and not sent, and then no index is written. Reports only
  without `--apply`. `docs/UPGRADE.md` has the order.
- **The `hf` backend's repo has no default name, and must be public.** `REGISTRY_HF_REPO_ID` defaulted to production's
  store, so a test server switched to `hf` would have written into it. With no name, or a private repo, whose modules
  nobody could download, the server refuses to boot. Neither of our servers runs on `hf` yet.
- **A lane table with no `chrom` column answers `start` alone** (S44). MITOMAP's `mitomap-mmutation` and
  `mitomap-rtmutation` hold chrMT rows only and carry no `chrom`, so a position could not be asked there at all:
  `start: [3243]` now returns their m.3243 rows, and `GET /lanes/mitomap` lists `start` for both. A table that has a
  `chrom` still refuses `start` alone (`422 position_needs_both`), read off the table's own columns.
- **Every route and its client method, in one list** ([ROUTES.md](ROUTES.md), S2's second half). Generated from the
  table the parity test reads, for both deployment modes, and a test fails when it falls behind the app. The table
  existed since 0.8 and could only be read in the tests.

## [0.40.1] — 2026-12-23

**Client surface:** unchanged.

- **A snapshot-only `/hint/variant` places a withdrawn indel** (integration ledger V53). dbSNP's history records an
  insertion or deletion without the base before it, and the offline lookup was handed no reference to read it from, so
  it answered "needs a reference anchor" on a server holding the whole genome. It now reads the server's own bound
  FASTA, still asking nobody and charging nothing. Without a bound reference the answer is as before.
- **Format, compiler and enricher floor at 0.12.3.** gnomAD's answer for a multi-allelic rsID (`rs334`) no longer loses
  the whole batch it was asked in (upstream RM631). A fresh install of the `server` extra resolved duckdb 2, on which
  enricher 0.12.1 refuses every folded-key lookup (RM629): the floor carries the fix, and duckdb is held below 2 as
  well, because duckdb 1 cannot open a file duckdb 2 wrote and our servers share one cache folder.
- **No sweep is asked for, and the next one re-derives more** (operators). Upstream declares `resolution.csv` derived
  differently since 0.12.3 (RM631, gnomAD's live link), so the next `registry upgrade --apply`, whatever it is run for,
  re-publishes every module whose table an older enricher wrote, one PATCH each. Read its `--dry-run` first.
- Tests: the two-publisher lock test no longer fails on a slow disk.

## [0.40.0] — 2026-12-23

**Client surface:** no call breaks. `check` takes five new optional keywords, `hint_litvar` is new, and `import_module`
returns `ImportedManifest`, a `ModuleManifest` with `import_notes`. For a consumer: [INTEGRATION_0_40.md](INTEGRATION_0_40.md).

- **A ClinVar cross-check that asked nothing no longer reads clean** (V2). `/check` gains `clin_sig_comparison`: how many
  authored values were compared, had no ClinVar record, and were never asked, with why. Through 0.39 a run that
  withheld every value answered `clin_sig_conflicts: []` beside `clin_sig_not_checked: null`. The check, the publish
  notes, `registry-client check` and the console say it.
- **An allele gnomAD answered with an error is named** (V4), in `frequencies.unanswered`; it was in no list. The
  `frequencies` pass of `POST .../derived` counts them in its line.
- **`/check` carries what the enricher already reported** (V8, V9, V10, V12). `hla_assignment`: whether the HLA allele
  names are ones IPD-IMGT/HLA assigns, `findings: null` where nothing was compared. `answer_usage`: per source, how many
  subjects this registry answered from its stored answers and how many it asked live. `live_asked` on `stale_rsids` and
  `rsid_warnings`: `false` when dbSNP was out and its history answered. `literature` gains its denominators
  (`quotes_checked`, `quotes_unexamined`, `fulltext_misses`) and what is cited by DOI alone (`doi_citations`,
  `citations_without_pmid`, `quotes_without_pmid`). `registry-client check` and the console print them.
- **A ClinVar draft hands back its `panel_provenance`** (V11), the `module_spec.yaml` block recording which panel was
  asked for; the drafter leaves writing it to the caller, and a remote one never saw it. `unjudged_links` (V24) counts
  the citations kept although ClinVar does not say what they support.
- **`/hint/variant` carries the rest of dbSNP's answer** (V13): `rsid_warning` and its code, `rsid_source_release` and
  `rsid_history_targets`.
- **`POST .../derived` says `retired`** (V15) for a pass whose source has closed its endpoint, where it said
  `unavailable`, an outage worth a re-run. `registry-client derived` prints every pass that did not run, and why.
- **An import says what it dropped** (V20): `import_notes` beside the published manifest, when a parquet-only archive's
  manifest carried verification records, which the server cannot rebuild. Through 0.39 only the server's log said so.
- **Four more legs on `/check`** (V19, V50), each what a published module says beside one authority, none moving
  `would_publish`. `repeat_bands`: `repeat_alleles.csv` against STRchive. `drug_labels`: gene and drug claims against
  five regulators' labels (ClinPGx's terms, so `declared_use`). `variant_impact`: variants against AlphaGenome's AVI
  scores, with an optional `impact_threshold`; it reads the snapshot and never asks the Atlas. `litvar` (online, at most
  60 rsIDs a request): how many papers NCBI's LitVar holds per locus, for this allele or only for its position. The CLI flags are
  `--repeat-bands`, `--drug-labels`, `--variant-impact`, `--litvar`; the console offers all four.
- **`GET /hint/litvar?gene=`** lists LitVar's nodes under a gene by tier (`RegistryClient.hint_litvar`,
  `registry-client hint litvar`).
- `drop-caches` asks for `--force` on the AlphaGenome and drug-label lanes, since a check now reads them.
- **`GET /caches` reads a derived lane over parents that moved as `state: stale`, with `stale_reason`** (V5; 0.39.1
  carried the `warm-caches` half): the lane's own words, naming each parent's pinned and current release.
  `registry-client caches` and the console render it, and a lane whose staleness cannot be read is `unreadable`. An
  older client renders the unknown state as absent, which is why this waited for a minor.
- **`registry warm-caches --lane ensembl_rsid_index --apply` builds the lane.** Upstream builds it only when named and
  its provisioning call never does, so the plain run offered a build `--apply` then declined. Named, an absent or stale
  one is now built beside its place, after the run's pulls, and swapped in whole; unnamed, the listing says how to ask.

## [0.39.3] — 2026-12-23

**Client surface:** unchanged.

The integration ledger's remaining small patches (`docs/integration-ledger/verified.md`).

- **`registry warm-caches --apply` installs duckdb's `httpfs` extension** (V28), and the plain run says whether it is
  there. The hint routes read a lane this box lacks from the Hub through it, and upstream only loads it, so a box
  without it (ours) had that route closed. An install that fails is said and fails nothing.
- **A dry run no longer calls a gnomAD or live dbSNP placement stale for naming no release** (V47): those links have
  none to name, in any release. A placement from an older dbSNP history than the box holds is now called stale, as an
  older Ensembl or ClinVar one already was.
- **An online `assertions` pass never reads bases from the public sequence service** (V56). On a box with no bound
  reference FASTA it did, under no budget; it answers from the ClinVar snapshot alone there, as offline.
- **A hint asked for a bare number is answered for that number.** `GET /hint/variant?rsid=12332` said it was merged
  into rs121909001, which is rs332's record: upstream's dbSNP-history reader drops the first two characters of an id
  (their RM647), and `/hint/variant` and `/hint/variants` handed the key on as typed. `12332` and `RS12332` are now
  asked, and reported, as `rs12332`.
- **Pacing and timeouts reach every client.** Concurrent GWAS Catalog and Ensembl LD runs share one pace each (V33);
  the NCBI client an enrichment's dbSNP check asks through is the process's own, with
  `REGISTRY_ENRICH_HTTP_TIMEOUT_SECONDS` (V31); and a reference FASTA provisioned while the server runs reaches the
  shared Ensembl resolver without a restart (V49).
- **New guards** over upstream's rosters: every lane path `lookup_variant` takes (V41), every draft provider (V40), and
  at least one askable table per held lane (V35). 0.12's three prediction-model tables are published, downloaded and
  swept in one test (V51), on upstream's metaPRS example.
- **Docs:** the hint table's 0.39 fields (V43), the answer store as decided (V30), why the hint routes take no
  enrichment permit (V34), and two upstream options read and not taken (V45, V46). `scripts/verify-lane.py` is gone;
  `just-dna-enricher cache verify` does its job (V42).

## [0.39.2] — 2026-12-23

**Client surface:** unchanged.

The integration ledger's medium patches (`docs/INTEGRATION_LEDGER.md`) and the small ones beside them.

- **`registry warm-caches --apply` with no flag provisions every lane an enrichment opens that has a published
  snapshot** (V7): CIViC, ClinVar-GKM and dbSNP's history beside Ensembl and ClinVar. Through 0.39.1 it was those two
  alone, so a box set up by it could publish and was then refused its first re-derivation for want of `dbsnp_history`.
  PubMind, whose terms forbid publishing it, is still built only by name. `--exclude LANE` leaves one out. A boot of an
  offline server names the ones it lacks and starts all the same; `REGISTRY_ENRICH_REQUIRE_CACHE` is still about the
  two that decide a publish.
- **`POST /lanes/dbsnp_history/{table}` answers by `rsid`** (V6). Its tables key on an integer `rs`, so `merged`
  offered no key at all and `unsupported` none but a position. `rs332`, `RS332` and `332` read alike; anything else is
  `422 unknown_key`. A table with a `chrom` and no position no longer lists `chrom`, every use of which was refused
  (V52, CPIC's `genes`), and the Ensembl lane no longer lists its `manifest.json` as a table (V38).
- **`ipd_imgt_hla` is refused with its reason** (V14, V36, V37): its payload is two text lists no reader here opens, so
  a box that built the lane answered `unknown_table`, and the curators ask hosts not to mirror them. The lane routes
  answer `404 lane_not_available` saying so; `GET /caches` says `buildable` with upstream's sentence where it said
  `pullable`, and names it as read by every publish, whose HLA name check opens it. 0.36.0's entry said it answers
  keyed lookups "like every lane"; it never did.
- **`POST .../derived` says what its passes could not answer** (V16, V17, V22). Open Targets' line counts the variants
  asked, those not in the release, and each it withheld or could not look up, with why; `assertions` says a ClinVar
  snapshot that is here and unreadable, where it said none was held, and counts the variants nobody asked about. The
  `/check` and publish note on an unreadable ClinVar says the same in words instead of `unusable_snapshot` (V23).
- **Every enrichment records the deployment's declared use** (V18) on a bound PGS score's licence row; it was written
  `unstated`, which refuses an academic score at the compile. `/check` records the request's.
- **Two hint charges go to the upstream that was asked.** `GET /hint/old-assembly` asks Ensembl's GRCh37 service, twice
  at most, and was charged to NCBI (V21). `GET /hint/variant` records the live-Ensembl unit its answer spent, as the
  batch route already did (V55). An online batch observes each source's release once, not once per key (V29).
- **Smaller:** a lane upstream builds only when named (`ensembl_rsid_index`, about 42 minutes) is not rebuilt by
  `warm-caches` after an enricher patch (V27); the expression pass reads the configured MANE lane, and `/caches` says
  so (V32); the console names the release of a verification check that ran over mixed releases (V25); `warm-caches
  --help` says what reads `constraint` (V39). `drop-caches --lane` removes a **partial** lane directory without
  `--force` whatever reads the lane, as `--leftovers` did: no route can read one.
- **Tests over real snapshots run on the release box.** They named a path only one machine had, so whale's suite had
  skipped them since they were written; they follow `JUST_DNA_PIPELINES_CACHE_DIR` now.

## [0.39.1] — 2026-12-22

**Client surface:** unchanged.

- **`POST /drafts?source=cpic` reads this box's reference FASTA** (integration ledger V3), as `civic` already did. The
  CPIC drafter was handed none, so on a box with a bound reference it withheld every deletion, insertion and repeat
  row as reference-unreadable. A test now reads each upstream drafter's signature and fails when one that takes the
  reference is not handed it.
- **An offline `unreachable_rsids` sends the operator to the lane, never the publisher to re-run** (integration
  ledger V1). Offline nothing is asked of live Ensembl, and since format 0.11 (RM508) the field lists the rsIDs the
  box's own snapshots could not place: an unreadable Ensembl lane, or ClinVar as the only reference. The publish
  hint, the `/check` note, `registry-client check`, the field's description, `docs/API-REFERENCE.md` and
  `docs/CLIENT.md` all said a live request had failed and advised re-running, which against the same snapshot
  answers the same forever. Offline they now name the lane repair (`registry warm-caches`, then `drop-caches` and
  `warm-caches --apply --lane` for the lane it names); online is unchanged.
- **`warm-caches` rebuilds a derived lane after its pulls, and when its parents moved** (integration ledger V5). On
  2026-12-21 both boxes joined `mitomap_miss` over the previous ClinVar: this command rebuilt derived lanes before
  `prepare_caches`, then pulled the new ClinVar, and decided staleness only from the builder's version. It now asks
  each derived lane's own `stale_reason` (enricher 0.9), lists one over moved parents as stale, and rebuilds only after
  the pulls, reading staleness again so a parent this run re-pulled counts too. A lane upstream builds only when named
  (`ensembl_rsid_index`) is listed with its command and never rebuilt unasked. After deploying, one `registry
  warm-caches --apply` per cache rebuilds `mitomap_miss` over the ClinVar it holds (the previous build is kept beside
  it). `GET /caches` still reads such a lane `present`: the `stale` state is a contract change and waits for the next
  minor.

## [0.39.0] — 2026-12-21

**Client surface:** unchanged; one new method, `lane_range`.

- **Format 0.12** (`just-dna-format`, `just-dna-compiler`, `just-dna-enricher` `>=0.12.1,<0.13`, all three): a 0.11
  reader refuses 0.12 output (thirteen new warning codes, 91 to 104, and other closed members), so the server,
  `registry-client` and the console move together. A registry before 0.39 and a 0.12 install refuse each other, as
  at every minor. No other dependency moved. The floor is 0.12.1, not 0.12.0, for what the catalog sweep writes for
  good: 0.12.0 can drop a licence row a hand placement still cites (RM597) and mishandles `RS`-spelled keys (RM577,
  RM578), and nothing would re-sweep a module for them before format 0.13.
- **Format 0.12's three new tables are carried** (D2): `model_terms.csv` (a prediction model's terms, a table kind of
  its own), `score_references.csv` (published statistics of its score, authored) and `catalog_score_terms.csv` (the
  PGS Catalog's terms behind a bound score, fetched). `revalidate` and `registry upgrade` rebuild a spec from these
  lists, so before this a sweep would have dropped them and the compile would then have refused.
- **The `dbsnp_history` lane is passed to every enrichment and to the hints** (D5, upstream RM514/RM515), as every
  other lane is, instead of being exported into its own variable at boot. `/hint/variant` and `/hint/variants` now
  read it offline too. A sweep still refuses to re-derive on a box without it.
- **A snapshot lane the server may not read no longer stops it booting** (E1, upstream RM509). Since format 0.12 a
  lane resolver raises on a lane it cannot inspect, where 0.11 answered "not here"; one such lane stopped the server
  booting and made `/caches`, the keyed lane routes and the hints fail. It is now a state of its own, `unreadable`,
  with `unreadable_reason` beside it (the operating system's words, never the path), shown by `/caches`,
  `registry-client caches`, the console, the boot check, `warm-caches` (never queued for a pull) and `drop-caches`
  (never removed). A sweep refuses to re-derive with the reason. Enrichment runs on without the lane, as upstream's
  own `enrich()` does.
- **The hints say more of what upstream knows** (E7, upstream RM528, RM529, RM558). `/hint/variant` and
  `/hint/variants` carry `source` (the resolution link that placed the variant: `dbsnp`, `cache`, `clinvar`) and
  `rsid_live_asked` beside `rsid_state`: `false` means the live dbSNP batch failed and the history lane answered, so
  an outage-time answer no longer reads as a live one. `/hint/trait` carries an obsolete term's `consider` CURIEs,
  candidates to review and never a successor. `registry-client hint variant` and `hint trait` print both.
  `/hint/old-assembly` carries the GRCh37 service's own `service_error` and `starting_here`, the records at that
  position with other alleles (shown for comparison, never candidates).
- **`POST .../derived?passes=assertions` reads the box's local reference** (E2, upstream RM523), once it binds, so an
  offline run asks ClinVar about a right-shifted indel at its left-aligned position, as every enrichment here already
  did.
- **An online enrichment fetches a bound score's terms through this registry's own PGS Catalog client** (D4, upstream
  RM542), paced on the process's one PGS gate and limited to `REGISTRY_PGS_MAX_ROWS` terms (default 1,000,000). Over
  it, judged first by the score's stated size and then by the downloaded file, nothing is parsed: the score stays
  unverifiable with that reason and the terms the spec carries are kept. Upstream sets no limit before its RM574, and
  one published score holds 6.6 million terms.
- **`POST .../derived?passes=frequencies` charges the model terms it will ask gnomAD about** (D4): since format 0.12
  the pass asks about every term in `model_terms.csv` and `catalog_score_terms.csv`, one lookup for a placed term and
  up to three for an unplaced one, so a large score is refused by the caller's allowance before any request.
- **A withdrawn rsID that Ensembl still places warns instead of refusing** (D6, upstream RM546). The report's
  `stale_rsids[].fatal` now says so, and a new `rsid_warnings` list carries every rsID dbSNP answered with a warning
  that does not refuse (served without a placement, retracted but placed, a live answer the history disagrees with),
  shown by `/check`, `registry-client check` and the console.
- The `/seqrepo/1/*` routes name contigs by the format's public `REFSEQ_GRCh38` (D9, upstream RM516) instead of the
  enricher's private table; the two are identical and a test holds them so.
- **`POST /lanes/ensembl/homo_sapiens/range` reads the Ensembl lane's variants in one GRCh38 window** (D10, upstream
  RM489; asked as S37 by just-module-creator): `chrom`, `start`, `end`, 1-based and inclusive, one row per nucleotide
  ALT in upstream's order, at most `limit` rows (the server's per-request cap) with `truncated`. No span limit: the
  row limit bounds the work, and a whole chromosome reads in under a second. This box's copy only; every other lane
  stays keyed (`range_not_offered`). SDK: `RegistryClient.lane_range`.
- **A bound polygenic score's `catalog_score_terms.csv` is the author's to upload** (D3): a `pgs.csv` row naming a
  `model` without it is `invalid_spec` at publish, `check` and `/derived`, and no route here fetches the PGS
  Catalog's terms. `docs/CLIENT.md` says how to produce the table; the proxy-coverage guard names the exemption.
- `POST /drafts`' report counts what the drafter held back (S40): `withheld`, reason to count, as upstream's drafter
  returns it (`null` for ClinPGx and CPIC, which keep no such account; ClinVar's counts the citation links it
  excluded, a reason it could not measure as `null` and `{}` for a table it did not consult), MITOMAP's `withheld_brackets` beside
  it, and `offline: true`, since no live registry is asked here. CIViC rows that only the ClinGen Allele Registry
  could place add a sentence to `next_step` on how to try them from your own machine. `registry-client draft` prints
  the reasons that held something back, and now prints the next step on a dry run too.

## [0.38.8] — 2026-12-20

**Client surface:** unchanged.

- **A module's check records no longer read as this registry's word.** The API reference, the model's description
  and the console said a check this server runs "cannot be forged". That was false: only a record our own run writes
  as `ran` replaces an uploaded one, and a check our run skips (every publish here skips `genome_build_agreement`
  offline) keeps whatever record was uploaded for it, as upstream's RM72 intends. Such records are often real (an
  author's own live `rsid_currency` run), so none is removed. Each record is now described as the publisher's word
  unless this server's run wrote it, and the console says so above the table; nothing yet says which records our run
  wrote (a later minor, waiting on upstream's RM613). `registry-client` prints no check records, so it has nothing
  to correct. The test that claimed the opposite now pins the true behaviour (E11, measured by the correspondence
  seat 2026-12-20).

## [0.38.7] — 2026-12-20

**Client surface:** unchanged.

- Importing `just_dna_registry.api.app` no longer builds an app. The module ended in `app = create_app()`, which
  opened and initialised the default catalog at import, so test processes started together in one fresh clone
  migrated its `data/registry.db` at once and died with `database is locked`; a server started twice against a
  fresh catalog could do the same. `registry serve` hands uvicorn the factory instead. By hand, the server is
  `uv run uvicorn --factory just_dna_registry.api.app:create_app`; `just_dna_registry.api.app:app` no longer exists.

## [0.38.6] — 2026-12-19

**Client surface:** unchanged.

- `GET /lanes/{lane}` no longer lists `start` as a key of a table with no `chrom` column. A position is `chrom` and
  `start` together, so every lookup by it was refused: `position_needs_both` alone, `unknown_key` with `chrom`
  (MITOMAP's `mmutation` and `rtmutation`; S44). Answering `start` alone on such a table is on the roadmap.
- The lane answers' `terms` is described as what upstream's field is: the lane's declared-use gate, not its licence
  (S43). It is `null` on a lane whose licence refuses no declared use (ClinVar, MITOMAP and others under CC0, CC BY
  or public domain) as well as on one stating none, so a CC BY lane's attribution duty holds although `terms` is
  `null`. The schema, the reference, the client's docstring and `registry-client lane` said "none stated"; no value
  changes. Serving the licence itself waits on upstream.
- `titles_as_quotes` says where those PMIDs are counted: in `quotes_found` when the article's text was retrieved,
  else in `quotes_unchecked` (S43).
- Carries the weekly dependency bump of 2026-12-17 (uvicorn 0.58.0, fastapi 0.168.1, typer 0.29.4, duckdb 1.5.6,
  urllib3 2.8.1 and six smaller); the format packages stay below 0.12.

## [0.38.5] — 2026-12-17

**Client surface:** unchanged.

- An upload may be up to 100 MiB (`max_upload_bytes`, 25 MiB before), loose files or an archive. Where a proxy with
  a request-body cap stands in front, raise that first or set `REGISTRY_MAX_UPLOAD_BYTES` to match it: past the
  proxy's cap an upload is cut off instead of getting our `413 upload_too_large`. The 25 was said to mirror such a
  cap in front of our own servers; there is none. What an archive may expand to is unchanged, 512 MiB.
- Large specs no longer add up in memory. Validating holds a spec at many times its size (`pathogenic`, 199 MB
  unpacked, peaked at 6.8 GB), and nothing bounded how many ran together. Now the **unpacked** bytes validated or
  compiled at once are bounded by `REGISTRY_MAX_INFLIGHT_SPEC_BYTES` (512 MiB). With no room, `/validate`, `/check`,
  `/derived` and `/drafts` answer `503 spec_memory_busy` with `Retry-After` and spend no token; a publish or import
  waits, without holding the enrichment permit. One spec always runs when nothing else does, and a spec under 1 MiB
  never waits. `registry upgrade` and `revalidate` are separate processes and are not counted.
- A `/check` or `/derived` cancelled while it waited for a worker kept its enrichment permit until a restart. It gives
  it back now.
- The local reference FASTA is opened offline, so a contig it does not hold is refused (`/seqrepo/1/*` answers its
  `503`) and never read from the public service. Nothing changes under enricher 0.11; 0.12 would otherwise fall back.
- The API schema says what a card's `clinvar_count`, `pathogenic_count` and `benign_count` count: authored
  `variants.csv` **rows**, not variants, with `likely_pathogenic` under pathogenic and `likely_benign` under benign.
  The text is format's own description, read from its model. No value changes.
- `registry-client deploy X --wait` follows a move through the restart behind a proxy. While the server restarts,
  HAProxy answers 502 (or 503, 504) rather than refusing the connection, and the wait stopped on the first such
  answer with `RegistryError: HTTP 502`, though the move it followed went on and deployed (production's 0.38.4
  move, 2026-12-15). Those three now mean "still moving"; any other error still ends the wait.

## [0.38.4] — 2026-12-15

**Client surface:** unchanged.

- An ops command beside the server no longer makes it fail a read or wedges the database. Every `registry`
  command digests the catalog before and after itself, and that was one long read of the live file: on 2026-12-15
  a search on production waited out its five seconds to count its hits, answered 500, and left its transaction
  open, which refused every other connection (ops commands included) until the server's next write. The digest now
  reads a private copy, so the server is held off for a file copy only; a commit that fails is rolled back, so
  nothing stays locked and a write reported as failed cannot land later; and the popularity counters (views,
  search hits, downloads) log a missed count instead of failing the read they count. A command needs free space
  for one uncompressed copy of the catalog beside it while it digests, and one that finds the catalog locked by
  another connection for 30 s fails rather than waiting for ever.
- A publish stores only the uploaded files something can use again (S41). The carry step put every
  non-parquet upload into the version's storage, so a file that is not part of the spec stayed there: no route
  serves it (`/files` answers what the manifest attests) and no `revalidate` or `upgrade` rebuild reads it.
  Production held twelve of just-module-creator's `published.json` receipts this way, each version keeping the
  receipt of the one before it. Now a publish stores what a rebuild reads (`RECOGNIZED_SPEC_FILES`) and what the
  manifest names (inputs, derived tables, logs, logo, readme). The compile still sees the whole upload, so a
  spec that compiled before compiles the same. Already stored files are left where they are.
- On a test instance `/validate`, `/check` and `/derived` count duplicates the way the publish there does (S42).
  The polygon's publish refuses `409 duplicate_content` over your own account's versions only, while the dry runs
  counted everyone's, so the second of two people rehearsing the same data read `would_publish: false` and then
  published with a `201`. Gate and dry runs now ask one query under one scope. `published_as` still lists another
  account's copy, since production would refuse over it, and `registry-client validate` says so. Production's
  answers do not change.
- `gather_spec_files`, behind every spec upload of the client, no longer sends a `published.json` receipt.
  It stays a short deny-list rather than an allow-list of spec files: an allow-list would be the client
  install's own copy of the spec roster, and a server on a newer format could then compile without a table an
  older client left out.

## [0.38.3] — 2026-12-14

**Client surface:** unchanged.

- A catalog-wide sweep stays revertible through the re-runs that finish it. Every run ends by pruning older
  ones to the newest `REGISTRY_RUN_KEEP` revertible runs (default 2), and a module that failed the sweep on a
  transient error is re-run alone, each re-run a revertible run of its own: in 0.38.0's production sweep two such
  re-runs pruned the sweep itself, the one run the practice of one sweep per box exists to keep revertible. An
  `upgrade --apply` that selects no namespace, module or limit now records `catalog_wide` in its `run.json`, and
  the prune keeps whole every revertible run from the newest such sweep onward, so `revert-run` walks back through
  the re-runs into the sweep. The next catalog-wide sweep releases the older one to the ordinary count, and a
  reverted sweep holds nothing. `prune-runs` names the sweep it is keeping. A sweep run before 0.38.3 recorded
  nothing and is pruned on the count, as before.

## [0.38.2] — 2026-12-14

**Client surface:** unchanged.

- A publish stores its claims, aliases and side-table rows in multi-row statements, as many rows each as
  SQLite's parameter limit allows, instead of one statement per row. The sqlite3 module gives up the GIL at
  every statement it steps, so beside a sweep's busy workers each row waited for a thread switch: 20,000 claims
  took 131 s with three CPU-bound threads running and take 0.5 s now (measured on a copy of production's
  catalog). That write holds SQLite's write lock throughout, and the serving process meets it with a 5 s busy
  timeout of its own, which `_COMMIT_LOCK` cannot cover. The values are still bound, so each is stored with the
  type it had.

## [0.38.1] — 2026-12-13

**Client surface:** unchanged.

- A read beside a large publish no longer fails with `database is locked`. In 0.38.0's production sweep cancer
  failed that way at a plain read while cardio stored its claims (115k claims, 184k aliases): the transaction
  outgrew SQLite's page cache, spilled it, and so held the exclusive lock until commit, and a sweep's busy threads
  stretch that write past the 5 s busy timeout. The sweep's other such failure (lactose_tolerance, at
  `version_exists`) was the same spill, from a module that is not large: risk_impulsivity_snps was storing 1,422
  claims and 2,060 aliases, and against a catalog already holding cardio's rows, writes of about a thousand claims
  dirty enough scattered index pages to spill (measured on the sweep's own snapshot; a first version of this entry
  said its cause was not found). Every connection now keeps a transaction's pages in memory until it
  commits (`cache_spill = OFF`), so a reader waits only for the commit. The catalog stays in rollback-journal mode:
  WAL would also need `restore-backup`, which copies a file over the live catalog, to learn about the `-wal` file.

## [0.38.0] — 2026-12-12

**Client surface:** unchanged.

- Adopts format 0.11 on all three tiers (`just-dna-format`, `-compiler`, `-enricher` `>=0.11.0,<0.12`). A 0.10
  reader refuses 0.11 output (one new warning code, two optional fields on closed rows), so the server,
  `registry-client` and the console move together, as at every minor; both boxes move before a fresh client
  meets them. The cap moves to `<0.12` rather than being lifted: its reason is the lockstep, which every minor
  renews, and format 0.12 was previewed before this release (the lead's call, 2026-12-12, against lifting it
  outright as 0.37's note said).
- The `dbsnp_history` lane (format 0.11, upstream RM501) is read by every enrichment here: an offline run places an
  rsID the Ensembl snapshot lacks (merged or unsupported in dbSNP) from it. `enrich()` takes no path for it until
  upstream's RM514, so a configured `REGISTRY_DBSNP_HISTORY_CACHE` is exported into the lane's own variable at
  boot, never over an operator's own export; unset, the lane resolves under the shared cache base. `GET
  /caches` and `warm-caches` now tag it `publish` and `proxy: derived`. The export happens at boot (`create_app`,
  the CLI's root callback), never from a worker mid-run. Provision it with `registry warm-caches --apply --lane
  dbsnp_history` (about 160 MB); `registry upgrade` refuses to re-derive without it, because the enricher only logs
  its absence and a table re-derived then is final. A test fails the day `enrich()` takes the parameter, so the
  export becomes a passed path.
- `registry upgrade` re-derives a stored `resolution.csv` when upstream's derivation record declares that the
  table is derived differently since the enricher that wrote it (`declared_derivation`, counted in the rows a
  re-derivation re-asks). A table a 0.10 run wrote names its release on every answered row, so no arm read off the
  table fired, and RM501's placements and withdrawals and RM502's kept ambiguous pick would have reached a module
  only at some later sweep. Only a declared `True` adds it: *cannot say* keeps the version witness, and a table the
  installed enricher wrote never carries it, so the sweep converges after one re-derivation (read off the
  producer `verification.json` records, which a box with enrichment switched off never rewrites). Only
  `resolution.csv` is asked: `literature.csv`, also declared changed (RM496), is not re-derived by a sweep.
- A publish stores its variant claims under the commit lock, beside the version's other writes. `registry upgrade
  --apply` publishes on several workers, one database connection each; with the claims stored after the lock, one
  worker's claims transaction held the database while another's catalog write waited out SQLite's 5 s busy
  timeout and failed with `database is locked`. 3,186 claims take 0.03 s to store alone and 15.8 s beside three
  CPU-bound threads (measured), and the polygon's 0.37.0 sweep lost one module of 47 that way (vo2max, published by
  a re-run). A publish now waits for the other one at the lock instead. The lock is per process, so a write from
  the serving process during a `registry` command can still meet the timeout.

## [0.37.0] — 2026-12-10

**Client surface:** unchanged. New methods: `RegistryClient.seqrepo_ping()`, `seqrepo_metadata(identifier)`,
`seqrepo_sequence(identifier, start, end)`.

- The three format pins are capped below 0.11 (`just-dna-format`, `-compiler`, `-enricher` `>=0.10.0,<0.11`). Format
  0.11 reached PyPI before this release adopts it, and a fresh `registry-client` resolving it is refused by a box
  on 0.10; 0.38 adopts 0.11 and lifts the cap.
- `registry upgrade --online` asks live Ensembl about the snapshot misses of a kept re-derivation. On a box with a
  bound reference (0.36) nothing needs the network to re-derive, so `--online` acted on nothing there, and a
  subject the snapshot does not hold (cardio's rs869312410 on production) could never be placed. A re-derivation
  the strict compile refused is kept (0.33.1); under `--online` its `not_found` rows are now named to the enricher,
  which never re-asks a recorded subject otherwise (measured), and every other row is carried. The dbSNP check
  stays at the server's setting. One `--online` run takes both steps: a re-derivation the compile refuses is kept
  and its snapshot misses are asked at once, from what was kept, with nothing derived twice. A fill the compile
  still refuses is kept again: what it got an answer for is not asked twice, what got none (no reply) is asked
  again. The dry run marks the module `kept online_fill` and names
  the fill and the compile as gates it did not run.
- `registry upgrade --dry-run` says which gates it did not run, and `--dry-run --compile` runs them. A plan-only
  dry run never re-derives and never runs the strict compile, so on 2026-12-06 it read 24 of 24 clean on
  production and the re-derivation the next day refused two at compile. Each acting module's line now ends
  `planned, not run: re-derive, strict compile` (or the gates that apply), and the sweep's last line says so once.
  `--dry-run --compile` runs the publish path up to and including the strict compile and stores nothing: a
  refusal is reported with the compiler's findings and kept as a publish's is, a pass is kept as `rehearsed`, and
  the `--apply` after it publishes the kept spec without re-deriving it (same staleness rule as a kept refusal: the
  enricher's derivation record and the snapshot releases must not have moved). Plain `--dry-run` stays the cheap
  plan.
- **A seqrepo service over the bound reference FASTA**: `GET /api/v1/seqrepo/1/ping`, `/metadata/{id}` and
  `/sequence/{id}`, on seqrepo-rest-service's paths, so vrs-python's `SeqRepoRESTDataProxy` and the enricher's
  `SequenceProxy` take `seqrepo+https://module-registry.just-dna.life/api/v1/seqrepo` and mint an indel's VRS
  id with no FASTA of their own. Anonymous, read from the FASTA every enrichment here reads, and `503
  reference_unavailable` on a box where it does not bind. Ids are `ga4gh:SQ.…`, `refseq:NC_…` or `GRCh38:chr1`;
  a window is at most 20,000 bases (`422 window_too_large`). A new `sequence` bucket,
  `REGISTRY_RATE_SEQUENCE_PER_HOUR` (36,000), sized from measured requests per indel: 3 through upstream's
  minter in a fresh run, 45 at worst through vrs-python's raw `normalize`. Both clients, pointed at a live
  server, mint the ids the FASTA mints directly (30 of 30 repeat indels on the real NCBI file).
- `hint_variants` and `POST /hint/variants` say in their docs that the online pass for the misses runs only with
  `offline=false` and a token. Both default to the offline pass alone, which the client's and the route's
  docstrings and API-REFERENCE did not say, so a caller following them asked offline and read an unchecked key as
  an absence (S38, from just-module-creator).
- `RegistryClient.hint_variant(rsid=…)` works: an unset `chrom`/`start` was sent as an empty `start=`, which the
  route refused with `422 int_parsing`, so every rsID-only single lookup failed. The client now leaves any unset query
  parameter out, below every method, which also stops `hint_citation` and `hint_old_assembly` sending their unset
  keys empty (S39, from just-module-creator).

## [0.36.2] — 2026-12-07

**Client surface:** unchanged.

- A lane lookup that says it compares genes `by gene_key` now does, on every symbol. The cells were lowercased,
  where upstream's `spelling.gene_key` casefolds, so the two disagreed outside ASCII (`ß` against `ss`, a final
  `ς`, ligatures, and the C0 separators `str.strip()` removes), and an enricher reading the stated compare
  (their RM459) would have trusted a match it could not get. The fold is mapped onto polars' lower case per code
  point, read off the installed polars and Python; it agrees with `gene_key` on every code point this Python
  assigns (upstream's note to our liaison, 2026-12-07).

## [0.36.1] — 2026-12-07

**Client surface:** unchanged.

- `registry upgrade`'s first line says an indel module is held only where it is. 0.36.0 printed "a module
  carrying an indel is held (pass --online)" on every offline sweep, including one over a bound local reference,
  where nothing is held for that reason and the indel is placed offline. The line now follows the same two facts
  the planning reads, `--online` and the reference's binding (`warm-caches --apply`), and names the binding as the
  second way out when it is the reason a module is held.

## [0.36.0] — 2026-12-06

**Client surface:** unchanged.

### Upstream 0.10, all three tiers

All three floors move to `>=0.10.0`, a coordinated cut, format first: a 0.9 reader refuses 0.10 output (six new
warning codes, `provisional` gene-validity grades, the `hla_allele_assignment` check), so the server,
`registry-client` and the console move together.

### `POST .../derived` runs `strchive-validity`

Upstream 0.10 grades repeat loci through STRchive as `gene_validity.csv` rows, submitter `STRchive`, from a new
pass. `passes=strchive-validity` runs it, from this box's STRchive snapshot only, whatever `offline` says: STRchive
has no live API, and the pass's online arm would download the whole lane inside the request. A box holding no
snapshot answers `unavailable`, never `ran`. It spends no budget.
The new per-host lane `ipd_imgt_hla` (HLA allele names, CC BY-ND, built here and never published) answers keyed
lookups on `POST /lanes/ipd_imgt_hla/{table}` like every lane, once a box builds it; no route lists it whole.

### `warm-caches` provisions the local reference FASTA (upstream 0.10, first part)

A re-derivation that left-aligns an indel or checks a reference allele read its sequence one HTTP request at a
time from the public seqrepo service, which was most of a 13-30 hour catalog sweep. Upstream 0.10 reads an
uncompressed, indexed FASTA instead and leaves the file to the host. `registry warm-caches` now lists it under its
own `reference:` heading and, under `--apply`, downloads NCBI's RefSeq GRCh38.p14 FASTA
(`REGISTRY_REFERENCE_FASTA_URL`), checks it against NCBI's published md5, and unpacks it to
`REGISTRY_REFERENCE_FASTA`, or by default `$JUST_DNA_PIPELINES_CACHE_DIR/grch38_reference/` (about 1 GB to download, 3.3 GB
unpacked). A dropped download resumes; a wrong md5 removes the download; two instances sharing one cache base
cannot provision it at once; a bad `REGISTRY_REFERENCE_FASTA_URL` (not an http(s) `.gz`) refuses to boot. Then it writes the `.fai` with upstream's indexer and reads which GRCh38 primary contigs the
file binds (upstream's `contig_identity()`, about 7 minutes), recorded beside it in `<fasta>.binding.json` so a
dry run reports the binding without reading 3 GB again; a FASTA or index replaced since reads as unchecked. Only
a file all 25 of whose contigs bind is green. `--no-reference` leaves it out. Only NCBI's file binds all 25 GRCh38 primaries:
Ensembl's primary assembly binds 10. Run logs served to site admins name its folder `<reference>`.
Once every contig binds, the file is the one sequence source of every enrichment here: publish, `/check`,
`registry upgrade`, `POST .../derived`, the shared Ensembl resolver's indel anchors and the CIViC drafter,
through one process-wide `SequenceProxy`. It answers offline too, so an offline run now compares authored
reference alleles (it said `no sequence access` before). Short of all 25 bound, sequence is read from the
public seqrepo service as before, and the log says so once.

### A kept re-derivation outlives an enricher patch that changes none of its tables

A re-derivation `registry upgrade` keeps (a drift hold, or a strict compile refusal waiting on a compiler fix) went
stale on any enricher move, so a patch that changed nothing it holds discarded hours of work. Upstream 0.10 records,
per enricher release and per derived table, which releases change how a table is derived (`needs_rederive`, their
RM441, our S161). A kept result now goes stale only when that record says the move reaches a table it carries, or
cannot say (a release nobody examined, a deploy rewound below it); 0.8.9 → 0.8.10, for example, keeps it. The same
record decides when a stored `resolution.csv` has converged: a table written by an older enricher whose newer
releases declare no change to it is no longer re-derived once more on every enricher patch. A snapshot that moved
on the box is not in upstream's record, and still re-derives a table an older enricher wrote.

Over 0.9 → 0.10 the record declares changes to `sources.csv` (RM350, HLA attribution) and `literature.csv` (RM471, a
quote check a loaded machine left unanswered). Neither moves the sweep, measured on both catalogs on 2026-12-06:
RM350's attribution is written for HLA allele names in an allele-function table, which no published module has,
and a plain 0.10 run writes it where one appears; RM471 can reach only `cognitive_intelligence` on each catalog (4
rows with a quote check and no answer, which may also mean no open full text), and `registry upgrade` does not run
the literature pass, so those rows stay as their publisher wrote them until the publisher re-runs it.

So `registry upgrade` no longer holds a module that carries an indel as `needs_online` on a box whose reference
binds: offline 0.10 left-aligns it against the FASTA (upstream RM385), and the module re-derives from the
snapshots with no request. `--online` still adds the live witnesses (dbSNP's merge record). On a box without a
bound reference the hold stands and now names `warm-caches --apply` beside `--online`.

## [0.35.0] — 2026-11-28

**Client surface:** unchanged. `GET /hint/variant` and `POST /hint/variants` answer one new field, `routes`.

### Upstream 0.9, all three tiers

All three floors move to `>=0.9.0`, a coordinated cut: the enricher imports a function new in format 0.9. Nothing
a compiled module carries moved, and upstream's release record measures every axis unmoved, so `registry upgrade`
recompiles nothing for 0.9's sake (the 0.8.10 sweep of 0.34.3 is still the one to run). The `compat` extra is now
upstream's (`just-dna-compiler[compat]`). The shared enrichment bundle fills 0.9's new `snapshots` member, the
remote half of a lane's read order, Hugging Face only: a `/hint` lookup reads a lane this box does not hold from
the lane's published repo. The variant hint passes `routes` through: per lane read remotely, the route, release
and revision; null when this box's snapshots answered.
`.env.template` names 0.9's new lane, `ensembl_rsid_index`: built from this box's own Ensembl core, only when
named (about 42 minutes, 6 GB), with no setting of ours.

### A lane lookup compares a key the way the lane's own reader does (S36)

`POST /lanes/{lane}/{table}` compared every cell exactly, so `cyp2c9` missed `CYP2C9` and `CYP2C9` missed a
ClinPGx row for `CYP2C9;CYP4F2`, and the short answer said nothing. Each key column now follows the enricher's
declared compare (`key_compare.KEY_COMPARES`, read, never copied): genes fold where the lane's reader folds them,
`;`-joined cells match by member where it splits them, rsID keys are read as rsIDs. The reply's new `compares`
says per key column which compare ran, and `registry-client lane-rows` prints it.

## [0.34.4] — 2026-11-26

**Client surface:** unchanged.

### A box without AVX2 runs: the `compat` extra

The registry moves to a host whose CPU lacks AVX2, FMA and BMI, which polars' default runtime needs: there the
server died at import with SIGILL (exit 132) before it logged a line. The new optional extra `compat` installs
polars' compat runtime beside the default one, and polars prefers it by itself. A supervised box selects it with
`REGISTRY_DEPLOY_EXTRAS="server compat"`, which every later move keeps; any other box leaves it out and keeps the
faster runtime.

## [0.34.3] — 2026-11-26

**Client surface:** unchanged.

### Upstream 0.8.10, all three tiers: the production upgrade of the ClinVar modules can run

All three floors move to `>=0.8.10` (the reasons are beside the pins in `pyproject.toml`). RM453 is what
production waited for: 0.8.9's `--strict` refused an rsID row at a mirrored insertion and deletion that no
witness placed as either spelling, which is four of cardio's sites in its online table (measured 2026-11-19).
0.8.10 keeps both spellings under a warning, and its release record declares that as a corrected derivation, so
`registry upgrade` finds the modules it reaches by itself. RM455 and RM456 change nothing this service sets or
calls. Also carries the weekly dependency bumps since 0.34.2 (polars 2.2.0, pydantic 2.14.4). See
[UPGRADE.md](UPGRADE.md), 0.34.3, for the one sweep per box.

## [0.34.2] — 2026-11-19

**Client surface:** unchanged. `GET /admin/deploy` answers `source: uvx` for a box run from PyPI, and
`pinned_at` beside each `version`.

### A supervised box runs from PyPI with `uvx`, on the release's own lock

The person, 2026-11-19: "checkout detach.... maybe uvx from pypi with proper env would be a better solution?"
and "with uvx: the cwd'd .env is to be respected". `registry supervise` started in any folder that is not a git
clone of this package runs the server as `uvx --from 'just-dna-registry[server]==X.Y.Z' registry serve`, in that
folder, so the server reads that folder's `.env` as the supervisor did. No clone, project or lock file is kept
on the box. A move installs the target into uv's cache before it stops anything and restarts in seconds; a
rewind needs no install. The sdist now carries `uv.lock`, which the supervisor exports into constraints for
`uvx -c`, so a box installs exactly what the release was tested on; every release is also pinned to its upload
time (`--exclude-newer`), which is all a release from before 0.34.2 gets. A restarted supervisor serves the
release last recorded, never the one its start command names. `--root` is gone: the supervisor and the
server always read the `.env` of the folder `supervise` is started in. The 0.34.0 mode for a uv project that
pinned the package is replaced by this one.

## [0.34.1] — 2026-11-19

**Client surface:** one new method, `rotate_key(revoke_others=False)`; nothing existing moved.

### A key holder rotates their own key, on demand

The person, 2026-11-18: "Don't bug me with rotating keys. Implement rotation." Through 0.34.0 replacing a
key took someone on the box (`issue-key`, then `revoke-key`). `POST /auth/rotate`, called with the key itself,
answers a new key for the same account and kills the calling key in the same transaction;
`revoke_others: true` kills every other key of the account too, for a key that leaked. Nothing rotates on a
schedule: a key lives until its holder rotates it or an operator revokes it. The route is not rate-limited,
since every call spends the key that made it. A JWT session cannot rotate (`422 rotate_needs_api_key`): it
names an account, not a key.

`registry-client rotate-key --env-file PATH --env-var NAME` reads the key from a `.env`, rotates it and writes
the new one back to the same line, so neither key reaches the terminal; without `--env-file` it prints the
new key once. The SDK's `rotate_key()` switches the client to the new key itself.

### Upstream 0.8.9: two of the three causes behind the refused ClinVar modules are fixed

Format, compiler and enricher floor at **0.8.9** (our S158). On 2026-11-17 production's online upgrade
re-derived cardio, cancer and pathogenic for 12.5 hours and the strict compile refused all three: RM448
(enricher) left rsIDs unresolved where a witness held one ALT of a multi-allelic indel site, and RM449
(compiler) placed an rsID row's indel genotype on both events of a mirrored insertion and deletion, which
produced duplicate rows. RM449 is a declared corrected derivation in format 0.8.9's release record, so the
next `registry upgrade --apply --online` also republishes the modules it reached (production's superhuman
2.4.1, where one rsID could match an all-sites VCF on the wrong event). **Still refused under 0.8.9: RM453**, a
mirrored insertion and deletion that ClinVar records as `unplaced` on both spellings. Upstream filed it as
offline-only, but cardio's online re-derivation carries four such rsIDs (measured 2026-11-19: its refused
spec compiled strict under compiler 0.8.9 has no duplicates left and refuses exactly those four plus one
RM448 row a 0.8.9 re-derive fills). It is fixed in 0.8.10, so **run the production upgrade of cardio,
cancer and pathogenic on the release that floors 0.8.10, not on this one**.

### One `registry supervise` per folder

A move checks out a tag or pins a version in the folder the server runs from, so two servers started from
one clone (production and the test server, say) would each move the other's code. A second `supervise` in a
folder another one runs from now refuses to start, before it touches anything, and names the first one's
pid. The lock (`.registry-supervise.lock`, git-ignored) goes with the process, so a crash leaves nothing to
clear by hand.

## [0.34.0] — 2026-11-18

**Client surface:** two new methods, `deploy_status()` and `deploy(version)`; nothing existing moved.

### A site admin moves a box to another release over the API

The person, 2026-11-18: "rewind git deployments or run server from pypi with an admin API call from here.
Less ssh logins for me". `registry supervise` runs the server as its child and replaces `serve` as the
box's start command. `POST /admin/deploy {"version": "X.Y.Z" | "previous"}` leaves a request; the
supervisor prepares with the server still serving (on a clone, `git fetch --tags` and the tag `vX.Y.Z`; on a
PyPI-installed folder, the version on PyPI), stops it, checks out or pins, syncs (on a clone `uv sync --frozen`, the release's own lock), starts
it, and reads `/health` for `status: ok` and the new version. A move that does not come up is rolled back to
the commit or version that ran before, and `GET /admin/deploy` says which happened (`deployed`, `refused`,
`rolled_back`, `failed`, `interrupted`), with the history of moves. `registry-client deploy [VERSION]
[--wait]` wraps both.

Refused when the box has not opted in (`REGISTRY_DEPLOY`, off by default: a key that can move the box can
swap its code), when no supervisor is running, while a `registry` command still runs on the box (run
records now name their `pid`) or a publish holds the enrichment gate, and for anything but a plain release
at or above 0.34.0: no branch, no commit, and no rewind below the release that has the route back. The
operator note is docs/UPGRADE.md, 0.34; the first switch to `supervise` is one last ssh step per box.

## [0.33.1] — 2026-11-17

**Client surface:** unchanged.

### `registry show-keys ACCOUNT` recovers a lost key

An agent or a person who lost an API key had two ways back: `issue-key` minting a new one, or `export-keys`
printing every account's keys at once. `registry show-keys ACCOUNT` prints just that account's live keys, one
per line on stdout (the account, its namespaces and how many keys on stderr), following a retired handle to
the account that holds it now. It reads only: a successful run keeps no run directory, and any log the
registry writes masks keys. Where the key may have leaked rather than been lost, mint a new one and revoke the
old instead.

### A strict compile refusal keeps the re-derivation for the retry

`registry upgrade` re-derives a module's resolutions (online, production's three ClinVar modules took about
37 hours on 2026-11-17) and then compiles strictly. When the compile refused, the re-derived spec went with
the temporary directory, so the retry after a compiler fix asked every source again. A refused re-derivation
is now kept under `held/` (`reason: compile_failed`, with the snapshot releases it read), and a later
`upgrade --apply` compiles it without re-deriving, under a newer compiler if one is installed. It is used
only while the enricher version and those snapshot releases are unchanged; otherwise the module re-derives
and its line says why. `GET /upgrade/status` reports such a kept spec and its staleness as it does a drift
hold. See UPGRADE.md, 0.33.1.

## [0.33.0] — 2026-11-17

**Client surface:** unchanged (`lane_tables` and `lane_rows` return three more keys; no signature moved).

### A lane lookup says which release it read (S34)

`GET /lanes/{lane}` and `POST /lanes/{lane}/{table}` said `served_from` and never which release; only
`GET /caches` named a held lane's. Both now carry `release` and `release_unreadable`, read by the same function
`/caches` uses, and `revision`: a remote read resolves the published repo's head commit once per request and
reads every file, `release.json` included, at that commit, so an answer can no longer mix files from two
commits (through 0.32 each file opened the head again). A held lane's answer says `revision: null`, since the
local copy keeps no commit. The label names a release, not the bytes: the stale copies enricher 0.8.8 repairs
(RM445) carried the hub's newer label over older files. `registry-client lanes` and `lane-rows` print the
release and the commit.

### A changed verdict unpins a highlighted review (S35)

`PUT .../versions/{v}/reviews` kept the owner's `highlighted` flag over any re-post, so an outside reviewer whose
`concerns` review the owner had pinned could re-post it as `verified`, and since 0.32 counts verified highlights
only, the card, `?group=curated` and `GET /stats` then read the module as curated with no act by the owner. A
re-post whose verdict differs from the stored one (no verdict to a verdict included) now clears the highlight, and
the owner re-pins what they have read; a rating- or notes-only edit keeps it, so rewritten notes on a pinned review
still keep the pin. It is done in the upsert, so stored reviews need no migration.

## [0.32.1] — 2026-11-17

**Client surface:** unchanged.

### `warm-caches` repairs a snapshot pulled before 2026-11-08 (enricher 0.8.8, RM445)

A lane pulled before the enricher recorded each release's checksum (its `pull-record.json` has no
`release_sha256`) could hold old files under the hub's new release label, so `/caches`, the upgrade sweep's
snapshot check and every check reading it took them as current. Enricher 0.8.8 re-pulls such a lane even when
the labels match and compares the files it keeps with the hub's listing; `warm-caches --apply` already hands
every present pulled lane to it, so on 0.32.1 a plain `warm-caches --apply` repairs them, downloading what
differs. The floor is `>=0.8.8`. Production held nine such lanes on 2026-11-17 (Ensembl among them), re-pulled
by hand before its upgrade.

### A lane lookup matches positions as pairs

`POST /lanes/{lane}/{table}` with `chrom` and `start` lists of equal length matches `chrom[i]` with `start[i]`.
It answered `chrom IN (...) AND start IN (...)`, so 13 positions returned 22 rows (the compiler pm's probe of the
polygon, 2026-11-16). A pair is one cell of that product, so a request can only lose rows it never asked for;
lists of unequal length keep the any-of-each meaning. The reference now also says that on a box holding the lane
a key with no position scans the whole table (an Ensembl lookup by `id`, its rsID column, took 21.5 s), and that
only a remote read refuses it.

## [0.32.0] — 2026-11-15

### A lane lookup says the lane's terms (S29)

`GET /lanes/{lane}` and `POST /lanes/{lane}/{table}` carry `terms` and `unpublished` beside the rows,
verbatim from the enricher's lane registry: the source's licence record (licence, URL, attribution,
notice, and the commercial-use, share-alike and redistribution axes) and the reason no snapshot of the lane
is published (`refused: ...`, `unestablished: ...`). A keyed read is still served whatever the terms (the
0.30 ruling); the answer now says them, so an agent leaning a module on PubMind rows knows they are NC-ND.
`terms: null` means none are stated, never "unrestricted": `mane` and `acmg` state none, and their
`unpublished` says redistribution was never established. `registry-client lanes` and `lane-rows` print both.
The API reference called `/caches`' field `remote_reason`; it is `route_reason`.

### `GET /caches` says which live legs the proxy runs here (S30)

`proxy_live_legs` names the operator-gated live legs of the caching proxy, gnomAD
(`REGISTRY_HINT_ALLOW_GNOMAD`) and AlphaGenome's Atlas (`REGISTRY_PROXY_ALPHAGENOME`), whether each is
open, and the `passes=` commands and `/hint/variants` flags each reaches. A client learns a source is
closed before it spends a run, not from the skip afterwards. The report and every gate read one table
(`passes.OPERATOR_GATED_LEGS`), and the field is read per request, outside the report's 30-second memo.
`registry-client caches` and the console print it.

### `whoami` says which namespaces the caller may act in, and its orgs (S31)

`GET /auth/whoami` and the `register` response gain `member_of`, one row per route by which the caller
reaches a namespace it does not own (`{namespace, role, via}`, `via` being `member` or `org:<org>`), and
`orgs` (`{org, role}`). `namespaces` keeps its meaning, the namespaces the caller owns; the API reference
had described it as every namespace the caller is a member of. Authorization is unchanged: it always read
`effective_role()`, and a test holds the new list equal to it over every namespace. The console's account
page shows both.

### `GET /upgrade/status`: which modules the upgrade sweep has not brought up to date

Per listed module, its current version's state: `held` (the newest recorded sweep refused, held or
failed that exact version, or a re-derivation of it is kept for `--accept-drift`), `would_upgrade` (a dry
run would re-publish it), `behind` (no sweep verdict, and built under an older compiler contract than this
server's), `unknown` (the compiler cannot be identified), or `current`, with the sweep's status and code
and the compiler comparison. `counts` covers every state, zeros included, beside how many versions a
recorded sweep has seen, so "0 held" says what was checked. Sweeps are read from each `upgrade` run's
`sweep.json` (0.28.3 on, never pruned; replays and reverted runs skipped); a sweep before that left no
record, which is why the compiler comparison is there. Anonymous, codes only: run ids, sentences and paths
stay behind `GET /admin/runs`. `RegistryClient.upgrade_status()`, `registry-client upgrade-status`.
Asked for after `needs_upgrade` read `false` on every polygon module, four of them held by the 0.8 sweep:
that flag is `revalidate`'s and now says so in its description.
`current` with no sweep verdict is read off the compiler stamp alone, so it means nothing found yet: a
sweep can still re-publish for what only the stored files show (an old `resolution.csv`, measured drift).
The description and `registry-client upgrade-status` say so; `registry upgrade --dry-run` is the full answer.

### `/variants?key=` folds the spellings a reader pastes, and says when nothing matched (S32)

The key is folded onto the stored forms before the lookup (`spellings`): `RS429358`, `chr19:44908684:T:C` and
`19-44908684-T-C` now find the claims `rs429358` finds, where 0.31 answered `claims: []`. Only spellings of
the same statement: never a strand, a build or a chromosome renaming. `matched` says whether any spelling is
stored for a visible module, so an unknown key and a variant its modules name without a claim no longer
read alike; `registry-client variant` prints which. A haplotype claim carries its `haplotype` name (`*4`):
two haplotypes defined by one allele projected as identical claims. The projector is version 2, so
`registry project-claims` re-projects what 0.31 wrote. `RegistryClient.gene_claims` quotes the symbol into
the path.

### `curated` counts only verified reviews from outside the namespace (S33)

The card's `curated`, `?group=curated` and `GET /stats`' `curated` count a highlighted review only when its
reviewer holds no role on the namespace (no grant, not the owner, not in an owning org, not a site admin),
read at query time, and its verdict is `verified`. A highlighted `concerns` or `rejected` review is the owner
pinning a critique, and a rating with no verdict asserts nothing was checked: both stay listed and never
curate. The group's description says so. The 0.8.0 rule was "curation must come from outside", and an owner could highlight their
own review and mark their module curated. Inside reviews are still accepted, listed and highlightable; a
self-highlight already stored stops counting with no migration. Stars are unchanged.

### `GET /caches` says what provisioning a lane costs

Each lane carries `approx_mb` (what it stores, from the enricher's registry), `provision_lanes` (its
provisioning closure, parents first, less what this box already holds) and `provision_mb` (their summed
size; `null` when any states none). A derived lane that stores under a megabyte can cost a ClinVar
download, and now says so. `registry-client caches` and the console print it (the liaison's C15).

### Upstream 0.8.7 (enricher only)

The enricher floors at 0.8.7; format and compiler stay at 0.8.6. Text only, no release record: the two
AlphaGenome licence rows say what the saved terms say (RM442), which the lane routes' `terms` now serve, and
`recover_rsid` words its answer no wider than it matched (RM444), which nothing here calls. A module whose
AlphaGenome rows were enriched before keeps the old wording in its `sources.csv` until it is re-enriched; no
licence axis or gate reads it, and nothing needs re-running on upgrade.

### Fixed

- The online-check ceiling (`REGISTRY_ENRICH_MAX_VARIANTS`) counts what the enricher will ask: upstream's
  own `collect_subjects`, deduplicated by `variant_key`, instead of a hand-kept table list that missed a
  study's LD proxy (`studies.csv` `proxy_rsid`, a subject since enricher 0.8). A module leaning on
  proxies was under-counted, the direction that spends the deployment's rate limit; one naming a variant
  across several PGx rows is now counted once, as it is asked. If upstream refuses a table, the count falls
  back to the row sum, `studies.csv` included (the liaison's C13).
- A `REGISTRY_HELD_DIR` set outside the data directory is named `<held>` in what `GET /admin/runs…`
  serves, as every other root this service writes to is, rather than falling to the generic `<path>`.

**Client surface:** new methods only: `upgrade_status`. `gene_claims` now quotes the symbol into the path; its
signature is unchanged. Responses gain fields; none a client already reads moves.

## [0.31.1] — 2026-11-13

### A re-derivation publishes in one pass

`registry upgrade --apply` re-derives a module and publishes it in the same run. Through 0.31.0 a module
whose re-derivation moved an answer was refused after the whole re-derivation had run, and
`--accept-drift` ran it again, asking every online source a second time. Now the module's line ends
`drift to read: N`, the run's log lists each subject before → after, and the successor's changelog counts
every arm, as before. A successor you disagree with is yanked.

To read before publishing, `--withhold-rederive` holds such a module as 0.31.0 did but keeps the
re-derived spec beside the catalog, and `--accept-drift` now publishes what was kept without asking any
source again (and acts on nothing else). A kept result made under another compiler or enricher is never
published. Modules a 0.31.0 run held were not kept, and re-derive once more.

Ctrl-C during `registry upgrade --apply` names the modules still running; a second Ctrl-C exits at once.
Through 0.31.0 it waited for them, hours on an online sweep, and swallowed every further Ctrl-C.

**Client surface:** unchanged.

## [0.31.0] — 2026-11-13

### A variant-level catalog: what published modules say about one variant, or one gene

Every publish now records what its version says about each variant (genotype, direction, trait, gene, every
spelling of the variant), read from its parquets, for each module's latest version.
`GET /variants?key=rs429358` answers by rsID, VRS id or coordinates; `GET /genes/{symbol}/claims` by authored
gene; `?pgs_id=` filters the listing. A disagreement marker lists two modules giving the same allele, genotype
and trait opposite directions, and counts every pair it could not compare, by reason, so silence never reads
as agreement; it is a fact about two statements, never a verdict, and nothing ranks one claim over another.
`registry project-claims` fills the catalog for versions published before this. `registry-client variant` and
`gene` print it.

### Upstream 0.8.6

All three `just-dna-*` tiers floor at 0.8.6, a patch that moves nothing a caller reads. Taken before the five
pre-0.8 modules re-derive: the enricher now logs which back-filled rsIDs a re-derivation drops (RM440), and
`registry upgrade` counts that line in its summary and keeps it in the run's log.

**Client surface:** unchanged (`variant_claims`, `gene_claims` and `list_modules(pgs_id=)` are new).

## [0.30.1] — 2026-11-13

### On upstream 0.8.5, and `registry upgrade` says which modules need re-deriving

All three tiers floor at 0.8.5 (RM438: the rsID back-fill at a position two rsIDs share follows the row's
genotype). The person asked for "some discriminator to determine which items need rederivation": the dry
run now names, per module, every reason its `resolution.csv` needs re-deriving, with the rows behind it:
`no_source_release` (written before 0.8; authored rows no longer count, since they name no release by
construction), `older_snapshot_release` (rows from a snapshot older than the one this box holds, which 0.28
did not see), `declared_correction` (RM438, undeclared in 0.8.5's release record, probed from the table: a
back-filled rsID that cannot hold the authored genotype), and `cannot_say` (the installed snapshot's release
unreadable). A reason now acts on its own, so `--apply` re-derives exactly the flagged modules, whatever
their compiler gap, when the table was written by an older enricher than the installed one (its
`verification.json` producer); a table the installed enricher wrote never acts on its reasons alone, so the
sweep converges (a fresh 0.8.5 publish still leaves `source_release` blank on rows it carries).

### The proxy's live passes follow the caller, not the box's `enrich_offline`

0.30.0 let `REGISTRY_ENRICH_OFFLINE`, which is on by default and governs this box's own publish
enrichment, override a caller's `offline=false` on `POST .../derived?passes=`. Every live pass, AlphaGenome
included, answered "skipped: offline" whatever the operator's switches said. The caller now decides, as on
`/hint/*`: live legs are charged per caller and gated per source (`REGISTRY_HINT_ALLOW_GNOMAD`,
`REGISTRY_PROXY_ALPHAGENOME`), and the box's publish enrichment stays offline (also reported as S30 by
just-module-creator). The build backend is bounded
(`uv-build>=0.12.23,<0.13`), which silences `uv build`'s upper-bound warning.

### Documentation

- API-REFERENCE.md (endpoints 46–47) now says that a keyed lane lookup answers every held lane whatever
  its terms, and that the refusal `GET /caches` gives covers only the whole snapshot. This is the
  maintainer's 0.30 ruling, which had been written only in the roadmap (S29, just-module-creator).

**Client surface:** unchanged.

## [0.30.0] — 2026-11-11

### A caching proxy by lane and by pass, held to upstream's rosters

The person: "we have a goddamn CACHING PROXY feature, not a transit." Through 0.29 the proxy was built per
surface, so 14 of upstream's 17 snapshot lanes and 13 of its 16 derived-table producers had no route here.

- **Every lane answers keyed lookups**: `GET /lanes/{lane}` (its tables and key columns) and
  `POST /lanes/{lane}/{table}` (rows by rsID, gene, chromosome and position, ...), from this box's snapshot
  or, when it does not hold the lane, read remotely from the lane's published repo: a dropped
  `alphagenome_avi` answers two chr22 positions in about 4 s. Keyed and bounded per request; nothing
  enumerates a lane. `registry-client lanes` / `lane-rows`.
- **Every producer runs through `POST .../derived?passes=`**: GWAS, Open Targets, ClinVar assertions,
  frequencies, gene metrics, dosage, gene validity, LD pairs, literature, AlphaGenome expression.
  Snapshot answers are free; a live leg needs `offline=false` and is charged per upstream first (three new
  budgets: GWAS Catalog, ClinGen, GenCC). `check.json` says what each pass did.
- **Operator switches, off by default**: `REGISTRY_PROXY_ALPHAGENOME` (the Atlas on the operator's key, one
  interval up to `REGISTRY_PROXY_ALPHAGENOME_MAX_BP`), and the existing `REGISTRY_HINT_ALLOW_GNOMAD`.
  New: `REGISTRY_OPENTARGETS_CACHE`, `REGISTRY_LANE_MAX_KEYS`, `REGISTRY_LANE_MAX_ROWS`,
  `REGISTRY_LANE_REMOTE_MAX_SCAN_BYTES`.
- **Coverage guards**: a lane or producer upstream adds fails a test until served or exempted with a reason.
- `GET /caches` says per lane how it is proxied (`proxied`); `warm-caches` and `drop-caches` tag every lane
  `proxy: lookup` and stop calling any "nothing here"; a published lane only the lookup reads drops without
  `--force`.

**Client surface:** `derived` gains `passes`, `offline`, `gene`, `chrom`, `start`, `end` (all optional;
existing calls unchanged); `lane_tables` and `lane_rows` are new.

## [0.29.1] — 2026-11-11

### On upstream 0.8.4

All three tiers floor at 0.8.4, whose release record moves nothing, so `registry upgrade` has nothing to do.
Its point is upstream's GWAS fix (RM428: the GWAS Catalog refuses more than 500 rows a page, and 0.8.3 asked
for 1000, so its GWAS pass found nothing). No route of this server runs that pass; the fix reaches whoever
runs `just-dna-enricher` against a box's install. The `gene_loci` field description and CLIENT.md no longer
repeat the guess upstream retracted (RM426): either half of a gene/locus mismatch may be the wrong one.

**Client surface:** unchanged.

## [0.29.0] — 2026-11-11

### A namespace renames, and its old name stays an alias (S28, reversed)

0.28 renamed handles and said a namespace never renames, which left S28's reporter (an owner moving a
polygon namespace) with delete-and-republish. Now `POST /namespaces/{ns}/rename` (its owner, or a site
admin; `RegistryClient.rename_namespace`, `registry-client rename-namespace`, `registry
rename-namespace`) moves every version: files copied to the new storage path, each manifest's
`identity.namespace` and `canonical_id` amended (registry-stamped, outside the digest,
`content_signature` and the signature, so every download still verifies), and the catalog moved in one
transaction. The old name stays an alias for good: reads and publishes addressed to it land on the new
one with an `X-Namespace-Current` header, `?namespace=` follows it, and every door that claims a
namespace refuses it. Renaming back reclaims it. The old copies are kept; a hard delete removes them
with the rest. An account rename now carries the namespace spelled like its old handle
(`namespaces_renamed`). A failed copy, or a version published mid-rename, moves nothing; run it again.

**Client surface:** unchanged in signature; `rename_namespace` is new and `RegistryError` gains
`namespace_current`. Two behaviours move: `rename_account` now also moves the handle-spelled namespace
(storage copies included), and `AccountRename.namespaces_kept` now lists only namespaces that did not
rename, each with why. A `DELETE` addressed to an old name finds nothing; name the current one.

## [0.28.6] — 2026-11-10

### On upstream 0.8.3: `upgrade --jobs` checks rsIDs concurrently, and `warm-caches` follows the hub

All three tiers floor at 0.8.3. Its release record moves no axis and declares nothing, so `registry
upgrade` recompiles nothing. Two of its changes reach code here, and the reasons are beside the pins.

- **The dbSNP check no longer serializes a publish** (upstream RM418). `upgrade --jobs` and the server's
  threadpool ran each online publish with `REGISTRY_ENRICH_VERIFY_RSIDS` on one at a time, because the
  check built an NCBI client of its own that paced alone. From 0.8.3 every such client in a process paces
  on one gate, the one the shared bundle's client uses too, so an online sweep's rsID checks overlap and
  together keep NCBI's rate. `REGISTRY_ENRICH_VERIFY_DATASETS` still serializes, until upstream's RM419.
- **`warm-caches --apply` compares each selected present pulled lane with the release the hub publishes**
  (upstream RM420), and upstream re-pulls one that came from a pull and holds another release (gnomAD
  constraint 4.1 → 4.1.2, a newer STRchive). A cache built here is left alone, and upstream's line beside
  it names both releases. It costs one small hub read per lane on every `--apply`; the dry run reads
  nothing and marks these lanes "checked against the hub's on --apply".
- **OpenTargets drops without `--force`** once pulled: upstream published the lane in 0.8.2 (RM408), so
  `drop-caches` no longer counts it as a lane with no snapshot to pull back.

### `drop-caches` finds what an interrupted download or build left behind

A killed `warm-caches` build of Open Targets on enricher 0.8.1 (whose Ctrl-C waited on every in-flight
part, fixed upstream by RM409 in 0.8.3) left its raw mirror, gigabytes of it, in the lane's directory
under `source/`. `drop-caches` could not show it: its listing named only lanes that resolve, and
`--leftovers` looked only beside the lanes. Now:

- the listing (`registry drop-caches`, no flags) also shows each **partial** lane directory, one holding
  files that is not a readable snapshot, with its size;
- `--leftovers` removes partial lane directories too, and inside a present lane the `*.part` files a cut-off
  fetch leaves, a build's `data.building` staging and the Open Targets `source/` mirror. A present lane's
  `data/` is never touched. Not while a `warm-caches` is running: a lane mid-download reads as partial.

### Upstream 0.8.3 narrows what an uploaded verification document can carry, and a claim corrected

RM423: an uploaded `verification.json` bound to other bytes than the ones uploaded keeps none of its
records past this server's own enrichment, so a check the server does not run survives only from a
document bound to the upload. Measuring that showed the docs overclaimed one thing: a closure written
with the correct binding publishes as sent, because the binding is computable from the files. `closed:
true` is the publisher's word like the rest of the block; the API reference and the model now say so.

### Documentation

- `rename_account`, `registry-client rename-account` and CLIENT.md now say that a namespace is never
  renamed, and that on the polygon `delete_module` is how a module's data moves to another namespace
  (S28, just-module-creator).

**Client surface:** unchanged.

## [0.28.5] — 2026-11-09

### `GET /caches` says what reads each lane, and `read_here` is right for five more

`read_here` followed the `/check` groups alone, so the API said nothing in the server reads `pubmind`,
`civic` and `clinvar_gkm` (every enrichment opens them) or `strchive` and `mitomap_miss` (`POST /drafts`),
while 0.28.4's `warm-caches` and `drop-caches` on the same box said otherwise. Each lane now carries
`readers`, the same list those commands print, and `read_here` is true exactly when it is non-empty.
`group` keeps its narrower `/check` meaning. `registry-client caches` prints the readers, and against a
server before this one (`readers` is `null`) falls back to the group as before. The console's
"N of M read here are missing" counts the wider set.

**Client surface:** unchanged (`CacheLaneStatus` gains `readers`).

## [0.28.4] — 2026-11-07

### `warm-caches` and `drop-caches` say what reads each lane; `warm-caches --proxy` and `--exclude`

Both commands tagged a lane with its `/check` group or `[not read here]`, and the second was wrong for
five lanes: every enrichment (publish, `/check`, `POST .../derived`) opens `pubmind`, `civic` and
`clinvar_gkm`, and `POST /drafts` opens `strchive` and `mitomap_miss` (built from `mitomap`). So
`drop-caches` removed them without `--force` while saying nothing here used them (0.28.3, unpublished
behaviour for most boxes). The tag now names the readers, read from the lists the call sites themselves
pass (`[publish; check: resolution; proxy: derived, hints, drafts]`, `[nothing here]`), and
`drop-caches` needs `--force` for any lane with one.

`warm-caches --proxy` provisions the caching proxy's lanes (`/hint/*`, `POST /drafts`, `POST
.../derived`) and the parents they build from, without the rest of `--all`. `--exclude LANE`,
repeatable, is applied last and overrides `--all`, `--proxy`, a group flag, `--lane` and the default
`ensembl`/`clinvar` pair. The `/caches` API's `read_here` field is unchanged here; 0.28.5 aligns it.

### The server keeps a log file of its own (`REGISTRY_LOG_FILE`)

`registry serve` logged only to stdout, and it is the one command that is not a maintenance run, so a
server that stopped answering left nothing on the box unless whatever ran it kept its output (the polygon
answered 502 for hours on 2026-11-07 with nothing to read). Set `REGISTRY_LOG_FILE` and the app's records
and uvicorn's own (start-up, an app that fails to import, access lines) also go to that file, plain text,
API keys redacted as in a run's log, rotated at `REGISTRY_LOG_FILE_MAX_BYTES` (10 MiB) keeping
`REGISTRY_LOG_FILE_BACKUPS` (5). Unset, nothing changes.

**Client surface:** unchanged.

## [0.28.3] — 2026-11-07

### Enricher 0.8.1: what an upgrade sweep re-derives is corrected, and it asks dbSNP

The enricher floor is `>=0.8.1`, hard; format and compiler stay 0.8.0 (upstream cut the enricher alone).
It is hard for what an online re-derivation **writes** into an immutable successor: on 0.8.0 a locus live
REST had mapped on a GRCh38 patch or alt contig re-derived as `lost_allele` (upstream RM400), which is
why four polygon modules were held, and they should now re-derive with nothing to accept. Live Ensembl is
asked 20 rsIDs per request (RM401), the slow part of S133's measurement, and every retry now writes a
WARNING on `just_dna_enricher.net`, which the sweep's summary counts as `network` (RM403).

**`registry upgrade --online` turns the dbSNP merge check on for the modules it takes online**, whatever
`REGISTRY_ENRICH_VERIFY_RSIDS` says. Since 0.8.1 the third placement witness for an indel is dbSNP's own
record, which that check fetches (RM398); 0.8.0 asked live REST instead, unconditionally, so leaving the
check at its default (off) would have made the same command check less. Two consequences: those modules'
enrichments take the unshared-egress lock, so they run one at a time under `--jobs`, and a module carrying
an rsID dbSNP has withdrawn is refused (`enrich_failed`) rather than re-published. New `resolution.csv`
rows name `dbsnp` as `placement_witness`, and `sources.csv` gains a `dbsnp` row (public domain). Publish
and `/check` keep the setting as it is.

**Client surface:** unchanged.

### Upgrade logs over REST, for site admins

`GET /api/v1/admin/runs` lists the maintenance runs of the commands that exercise the enricher (`upgrade`,
`replay-upgrade`, `revalidate`, `warm-caches`), newest first; `GET /admin/runs/{id}` returns one run's
record and, new, its structured sweep: per module the status, code, detail lines, the successor's warning
counts and the online subjects it re-asked, plus the summary counts and what upstream logged by logger.
`GET /admin/runs/{id}/log` returns `run.log` as text (`?tail=N` for the end). The point is diagnosing the
enricher against a real catalog without carrying a zip off the box: the format project reads why a
module was held by its `code`, never by parsing a sentence.

Site admins only, on both instances. Filesystem paths are replaced by labels (`<cache:ensembl>`,
`<runs>`, ...) on the way out; the copy on the box is untouched. A run of any other command (an account
merge or rename names accounts) is a `404`. Every sweep now keeps `sweep.json` beside `run.log`; it is a
few KB and `prune-runs` leaves it, as it leaves the log.

**Client surface:** unchanged (new: `RegistryClient.runs`, `run`, `run_log`).

### `registry drop-caches` removes a snapshot lane from this box

The inverse of `warm-caches`, one lane at a time. With no flags it lists every lane on the box, largest
first, with its size and path. `--lane NAME` (repeatable) removes the directory the running server would
read, resolved the same way `warm-caches` and `GET /caches` resolve it, never a path you type; a `partial`
directory (one `warm-caches` refuses to overwrite) is removable too. `--leftovers` removes what no
resolver reads: `<lane>.pre-<version>` builds kept by a derived-lane rebuild, failed rebuild staging, and
an interrupted removal. Dry run by default; `--apply` deletes.

Two kinds of lane need `--force`: one a pass here reads (`ensembl` and `clinvar` decide whether a publish
works, the PGx and ACMG lanes feed opt-in checks), and one nothing publishes, which comes back only by a
local build (PharmVar, ACMG, MANE, OpenTargets). A directory that contains anything else (another lane,
the shared cache base, the catalog, its storage or its runs) is refused whatever the flags say, and one
refused or unforced lane stops the whole selection. Each path is renamed aside before it is deleted, so
no resolver reads it half-gone. The dry run prints the restore line beside each pulled lane, and names
the derived lanes built from a parent (they keep working; their next rebuild needs it back).

It is a maintenance run that always keeps its log, so the removal is on record; `revert-run` does not
bring a lane back, since the disk is the point and the restore is the pull. A server that has one of the
files open keeps that space until it restarts.

## [0.28.2] — 2026-11-07

### `registry upgrade --apply` re-publishes several modules at once (`--jobs`)

`upgrade` and `replay-upgrade` take `--jobs N` (default `REGISTRY_UPGRADE_JOBS`, 4). The plan is still read
in catalog order on one thread; each acting version is re-published on a worker, at most N at once, and its
one line is printed whole when it finishes (its detail to `run.log`), so the output and the returned
result are in completion order. A module's re-publish is mostly waiting (an online module's cold Ensembl
lookups at 7-18 s each, the compile), so the workers overlap the waits; they do not raise the request rate,
since every live client paces through the one shared bundle, and an online enrichment with
`enrich_verify_rsids` or `enrich_verify_datasets` on (whose clients `enrich()` builds per run) takes a
process lock. Each worker opens its own catalog connection, publishes still commit one at a time, and the
run's storage journal is now thread-safe on its own: a capture file was named by the entry count, so two
writers could take one name. `--limit` counts versions that would act or were handed to a worker, rather
than versions published. What it does not speed up, measured: an offline re-derivation is ~9 s of duckdb
scanning the Ensembl snapshot per module, already on every core (six modules: 45 s on one worker, 50 s on
four), so the gain is on `--online`, where a module waits on live lookups.

**Client surface:** unchanged.

### `REGISTRY_ENRICH_HTTP_TIMEOUT_SECONDS` sets the live clients' per-request timeout

Every client in the shared lookup bundle (Ensembl, GRCh37, gnomAD, NCBI eutils, OLS4/HGNC, Europe PMC,
Crossref, the PMC id converter) takes it through its own constructor. Unset keeps upstream's values,
15 s for Ensembl and GRCh37 and 30 s for the rest, and that is the default on purpose: measured on
2026-11-07, a cold Ensembl `/variation` lookup takes 7-18 s at the server, a repeat 0.2 s, and a request
abandoned early leaves the next one just as cold, so a shorter timeout only buys cold retries. On a
522-row module re-derived online, 26 of 59 Ensembl requests timed out at 15 s (395 of 660 online
seconds) and five rsIDs gave up after three attempts. The measurement points at 30; try it on a sweep.
Retries are not configurable from here: upstream's attempt count can only be raised and its backoff is
fixed.

**Client surface:** unchanged.

### An online enrichment hands the enricher the shared GRCh37 client

`enrich()` takes a `grch37_client` for its wrong-build diagnosis, and neither call site (publish and
`/check`) passed the one the shared bundle already holds, so every online run built its own with a
fresh pacing gate. Both pass it now, and a test reads every client `enrich()` accepts off its signature
and requires the bundle's own on both paths, so the next client upstream adds fails a test rather than
pacing per call.

**Client surface:** unchanged.

### `registry prune-runs`, and every run prunes the old ones when it ends

`registry prune-runs [--keep N] [--apply]` keeps the newest N revertible runs whole (default
`REGISTRY_RUN_KEEP`, or 2), and the newest N `replay-upgrade` scratch trees; every other run loses its
catalog snapshot, journal, `storage/` and `replay/` and keeps `run.log` and `run.json`, marked `pruned`.
Dry run by default, listing each run and the bytes it would free. `revert-run` on a pruned run refuses
and names the prune. The same prune runs at the end of every command, per the new
`REGISTRY_RUN_KEEP` (default 2, `0` turns it off), so a box nobody watches stays bounded. `prune-runs` is
not itself a run. `list-runs` shows each run's size, the total, and the catalog copy every command
briefly needs free while it runs.

### `registry upgrade` prints one line per module; the detail is in the run's log

The terminal now gets one line per module, written whole once the module is done (so a concurrent sweep
cannot interleave them): `✓ ns/m@1.0.0 → 1.0.1 [contract_gap, rederive_snapshot]`, `✗ …:
rederive_drift_needs_reading`, `… held …: needs_online` or `snapshot_not_current`, `· …: unchanged
patch_gap`, `✗ …: failed TimeoutError`. The sweep ends on the same distribution line as before, then
counts by type (`by type: drift to read 2 (refused rederive_drift_needs_reading 2)`, network, snapshot,
timeout, validation, …), the compile warnings in the published successors by upstream warning code
(actionable and carried apart), the upstream warnings logged during the sweep by logger, and the path of
`run.log`. Every count is keyed by a code the sweep already had, never by a sentence. Drift subjects,
refusal reasons, digests and enricher warnings go to `run.log` only; `upgrade --verbose` prints them too.
A module that fails unexpectedly no longer ends the sweep: it is one `failed` line, its traceback is in the
log, and the command exits 1. `replay-upgrade` reads the sweep's returned result rather than its printed
lines, and its comparison block prints a held or refused module's reason under it.

### A run's backups are stored gzipped

The catalog copy a run takes before it acts is now `db.sqlite.gz` (sqlite's backup API into a temporary
file, then compressed, so a server writing beside it is still safe), and the prior bytes of each stored
file it overwrote or removed are `storage/NNNNNN.gz`. `revert-run` decompresses and reads both back to
the byte. Runs written by 0.28.1 (raw `db.sqlite`, raw captures) still revert. `replay/` stays readable.

**Client surface:** unchanged.

## [0.28.1] — 2026-11-07

### Every maintenance command is logged, snapshotted first, and revertible

Every `registry` command except `serve` is now a **run**: a directory under `runs/` beside the DB
(`REGISTRY_RUN_DIR` moves it) holding its log (everything it printed, colour stripped, and log records at
INFO and above), the catalog as it was before the command acted, and a journal of every stored file it
added, overwrote or removed, with the bytes they had. `registry list-runs` lists them and
`registry revert-run <id>` undoes one: the stored files back first, then the catalog, each read back
afterwards, so nothing the run wrote is left behind. A revert goes newest first, refuses when the catalog
or a journaled file changed since the run (a server's write, another command) unless `--force`, and is a
run itself, so it can be undone too. A run that changed nothing is deleted, except for the commands whose
report is the point (`upgrade`, `revalidate`, `merge-accounts`, `rename-account`, `purge-test-data`,
`rederive-signatures`, `warm-caches`, `replay-upgrade`, `revert-run`), which keep their log.

Through 0.28.0 four commands took a database snapshot through their own `--backup` flag and the rest took
none: `upgrade --apply`, which mints immutable versions, had none, no command kept a log, and no snapshot
covered stored files, so undoing an upgrade or a removal left storage behind. The `--backup/--no-backup`
flags on `reset-db`, `remove-module`, `remove-version`, `remove-namespace` and `purge-test-data` are gone;
the run's snapshot replaces them and cannot be switched off. `registry backup`, `list-backups` and
`restore-backup` stay, for a snapshot taken outside any command.

**Client surface:** unchanged.

### `registry replay-upgrade` recovers a sweep's lost report

Replays `registry upgrade --apply` from the predecessors of the versions an earlier sweep published, on a
copy of the catalog and over a storage overlay, so the real catalog and storage are not touched. It prints
the report the lost run would have printed (held modules and why, each re-derivation, drift) and compares
each replayed successor with the published one. Online lookups answer as they do today, so an `--online`
replay can differ from the original where a live source changed since.

### `registry warm-caches` re-pulls an Ensembl cache of the old release

Format 0.8 moved the Ensembl snapshot to a new repo under the same file names, so a 0.7 cache reads as
present, and 0.28.0's `warm-caches` left every present lane alone: the upgrade guide had to send
operators to `just-dna-enricher cache pull`. Now a present pulled lane whose pull record names another
repo is marked `⟳` and re-pulled by `--apply`, one with no pull record is checked against the published
files once, and each record is read back afterwards, so a re-pull that did not take is a failure rather
than a green line. `registry upgrade`'s refusal names `registry warm-caches --apply` as the fix.
UPGRADE.md's 0.28 step 1 also covers two servers sharing one cache directory.

### `.env.template` no longer sets the 0.7 Ensembl repo

Through 0.27 the template set `REGISTRY_ENSEMBL_REFERENCE=just-dna-seq/ensembl_variations`, and a `.env` copied
from it overrides 0.28's default (the split repo), so the retired name would be recorded in every manifest the
server publishes. The line is commented out now, and a test holds every text value the template writes to the
code's default. A box whose `.env` carries the old line should comment it out before deploying 0.28
(docs/UPGRADE.md, 0.28 step 1).

### `?gene=` and `?category=` match the current version

They matched a module if **any** non-yanked version carried the gene or category, so a gene dropped from a
module two releases ago kept it in the results, while the reference said they read the current version, as
every other facet does. They now read the current version. A search can return fewer modules than before;
each one it drops no longer carries that gene or category.

**Client surface:** unchanged.

## [0.28.0] — 2026-11-06

**Client surface:** `catalog_stats()` keeps its signature and keys and makes one request to the new
`GET /stats` (paging the listing only against an older server). `publish()` gains `recover_within=600.0`: a publish whose response was lost may
now return the version that landed instead of raising, after waiting up to that long. `whoami()`
gains a `site_admin` field; `merge_accounts()`, `rename_account()` and `admin_rename_account()` are
new; `list_modules()` gains `clin_sig=`; no other method moves.

### Filter the catalog by ClinVar tier

`GET /modules?clin_sig=pathogenic` (`list_modules(clin_sig=)`, `registry-client list --clin-sig`, a filter
in the console) keeps modules whose current version has variants in that tier, from format 0.8's
`stats.clin_sig_variant_counts`, counted over `variants.csv`. A module compiled before 0.8 was not counted
and does not match until `registry upgrade` recompiles it; its card says `null` rather than zeros. The
detail shows the tiers as clickable chips. An existing catalog is indexed at start.

### Strict findings are in `errors` only, and nothing here read them elsewhere

Format 0.8 moves a finding strict escalates into `errors` only (RM359). Checked: `revalidate` returns on
an invalid result before it reads `warnings`, and publish passes both lists through, so nothing changes.

### A version list says when a toolchain moved the digest

Format 0.8 records the library releases that wrote a version's bytes (`compilation.toolchain`, RM342).
Each entry of a version list now carries `toolchain`, and `digest_moved_by_toolchain` beside it: against
the previous version, when the content is the same and the digest is not, `true` if a different toolchain
wrote the two (a polars release moves parquet bytes with the data unchanged) and `false` if the same one
did. Anything compiled before 0.8 recorded no toolchain and reads as not known. The console marks such a
version `toolchain`.

### Catalog totals in one request

`GET /api/v1/stats?namespace=&group=` returns the totals `catalog_stats()` used to compute by paging the
whole listing: modules, namespaces, downloads, stars, views, reviews, curated modules, variants, studies,
genes, over exactly what the listing would show. `catalog_stats()` uses it and returns the same keys.
Paging also counted a search hit against every module it listed; the route does not.

### `registry-client validate` and `check` name the columns a behind instance does not know

When the server's `format_advisory` says your `just-dna-format` is newer within one minor, the CLI now lists,
for each table you sent, the columns that first appeared after the server's format (S18, S21, C3): for a
0.6.1 instance and a 0.6.6 client, `studies.csv: curator (0.6.5)`. A refused column in the list means the
instance is behind; one in no list is a typo. Computed on the client from upstream's schema
(`field_first_seen`, `model_for`), never from the error text; it needs the compiler extra, and says so
when it is missing.

### A verification check says whether its agreement counts

Format 0.8's verification records name their witness (RM292). The module detail carries
`checked_source`, `witness_source`, `independence` and `undecided` on each check, and
`agreement_is_evidence` beside them: `false` for a check that compared a value with the source it was
copied from, where agreeing proves nothing about the value. The console's verification table has an
agreement column. Records written before 0.8 show these as not stated.

### The server reads the `.env` where it runs

Through 0.27 the server and the admin CLI read the `.env` found by walking up from the installed package,
so in a container (package in `site-packages`, `.env` beside the compose file) they read none while the
enricher read the right one (S27). From 0.28 the working directory's `.env` is read. When the working
directory has none, the old walk is the fallback, so no box loses its configuration; the boot log says
which file was read (`.env: working directory`, `.env: fallback`), and names a `.env` the old walk would
have read and this one did not. `docs/UPGRADE.md` step 2 says what to check after deploying.

### A publish whose response was lost returns the version that landed

A large publish holds one connection through the whole enrich and compile, and a proxy can close it
first while the server finishes and indexes the version. `publish()` now waits for it (default 600
seconds, `recover_within=0` or `--recover-within 0` turns it off) and returns the manifest when the
version appears with every authored table the call sent. `module_spec.yaml` is compared but not
required, because the server rewrites registry-owned keys in it. When it gives up, it re-raises the
original error with a note saying whether the version never appeared or appeared with other tables.
A connection that failed before the upload left is not waited on. Client-side only; it works against
any server. The job route remains the real fix and is not in this release.

### An account can rename its handle, and keeps the old one

`POST /auth/rename` (`RegistryClient.rename_account`, `registry-client rename-account NEW`) renames the
caller's handle; a site admin renames any account, an org's included, through
`POST /admin/accounts/{account}/rename` (`admin_rename_account`, `registry rename-account OLD NEW`). The
old handle stays reserved to the account at every door that creates one, and old links (`?owner=`, an
org's routes) follow it to the current name. `owner` is amended on every stored manifest naming the
account; it is outside the digest and the signature, so every published version still verifies. A
session issued before a rename acts under the new handle, and a version published after it, by an old
session or by `registry upgrade`, carries the new one. Running the same rename again finishes a sweep a
storage error interrupted. Self-service is capped at three retired handles. `export-keys` and
`import-keys` carry the retired handles, and an import that would hand one to another account refuses.

### Format 0.8's six new spec tables are carried (pre-built against upstream's 0.8 branch)

`meta.csv` and `model_organisms.csv` are authored and inside `content_signature`; `locus_to_gene.csv`,
`colocalisations.csv`, `consequences.csv` and `ld_pairs.csv` are derived. All six are recognized on upload,
stored, and carried by `revalidate` and `registry upgrade`, so a rebuild neither drops a derived table nor
moves a module's signature by dropping an authored one. `registry upgrade`'s column check reads the authored
non-kind tables off upstream's `AUTHORED_NON_KIND_TABLES`.

### The enricher's indel placement witness is configured, not discovered

Format 0.8's enricher compares an indel's placement with ClinVar-GKM's (RM267) and takes the snapshot as
`clinvar_gkm_cache`. `REGISTRY_CLINVAR_GKM_CACHE` sets it, and both enrichment paths pass it as configured,
so an unset one is never found on its own somewhere on the host. It is optional and raises no boot warning.
The test that guards this now fails on any snapshot the enricher takes that has no setting here, rather
than only checking the ones it already knew.

### `registry upgrade` re-derives resolutions written before format 0.8

A published version whose stored `resolution.csv` predates 0.8 (its rows name no `source_release`) is
re-derived on re-publish, not carried: carried across the Ensembl switch, a 0.7 table keeps its old
placements and can refuse under strict. Modules carrying an indel re-derive only with `--online`, since
offline 0.8 cannot left-align one; the rest egress nothing. A re-derivation that moved, lost or renamed an
answer, or could not decide one, publishes nothing until the operator reads it and passes
`--accept-drift`. Before re-deriving anything the sweep checks that the box's Ensembl snapshot is the new
release. One module's refusal no longer stops the sweep. Each successor's changelog says it was
re-derived and counts what moved. The procedure is in `docs/UPGRADE.md`.

### The Ensembl reference is format 0.8's split snapshot

`REGISTRY_ENSEMBL_REFERENCE` defaults to `just-dna-seq/ensembl_variations_split` (dbSNP 157 / VEP 116), the
repository format 0.8's enricher pulls; the old `just-dna-seq/ensembl_variations` is no longer written.
**Operators:** the Ensembl cache on each box has to be pulled again (14.5 GB) before this release is
deployed, because a cache holding files from both releases resolves nothing. The procedure is in
`docs/UPGRADE.md`.

### `/validate` and `/check` grade at the publish's frequency threshold

Format 0.8 makes `validate` reach the compile's verdict when it is given the compile's switches, and adds
`ba1_threshold` to it. Every validation here (the publish pre-gate, `/validate`, `/check`, `POST .../derived`
and `revalidate`) now passes `REGISTRY_BA1_THRESHOLD`, the value the compile already used, so a dry run
cannot pass a frequency finding the publish then raises.

### `/check` says why the sources' answer was withheld (pre-built against upstream's 0.8 branch)

Format 0.8's enricher withholds a placement it answered in four cases, and the report now names each:
`unanchored_rsids` (the anchor base was not read; transient), `non_nucleotide_rsids` (dbSNP records no
variation there), `reference_rejected_loci` (the reference shows a different event of the same size), and
`placement.withheld` (two authorities place the indel as different events). The new `placement` and
`spelling` objects carry the indel placement comparison and the left-alignment pass, each with the field
that says whether anything was compared. The console and `registry-client check` render all of them, and a
strict publish's refusal gives each case its own remedy: only the first says re-run.

### A retired upstream says `retired`, not `unreachable` (pre-built against upstream's 0.8 branch)

Format 0.8's enricher tells a source that answered HTTP 410 (the endpoint is retired) apart from one that
did not answer. Each `/check` pass that names unreachable sources now has a `retired` list beside it, and a
source is in exactly one of the two. The remedy differs and the report says so: an outage is worth a
re-run, a retired endpoint needs the server's enricher upgraded. The console and `registry-client check`
show both.

### `/check` says when the source has the rsID and the genotype does not fit (pre-built against upstream's 0.8 branch)

When every source a key was asked of answers at alleles the authored genotype cannot sit on, the key has
no position and was reported only as `unresolved`, with advice to provision a snapshot or author the
coordinate, neither of which helps. `allele_mismatches` now lists each such rsID with what the source
offered, and says when the genotype fits on the other strand. A strict publish's refusal names this case
first and tells the author to check the genotype, or write it on the reference's strand.

### A PGx check says when a leg ran under the module's own declared use

With no `declared_use` on the request, the PGx legs read the module's recorded declaration from its
licence table, and the report printed `declared_use=unstated` beside a CPIC leg that had plainly run.
`pgx.recorded_use` now names each leg that ran under the module's own declaration, and both renderers show
it beside `declared_use`.

### The identifier check reports which tables it read and which PGS accessions it skipped

0.27.1 put these in the identifier check's `warnings`. They are now fields: `trait_tables_not_read` and
`gene_tables_not_read` (each table not read, and why), `unreadable_tables` (the ones that exist and would
not parse, which is when identifiers went unchecked), and `pgs_ids`. **The PGS Catalog accession check now
runs**: `stale_pgs` names an accession the Catalog does not hold, and `pgs_not_checked` says why the leg
could not ask, when it could not. Its requests share one rate-paced gate across the server, so concurrent
checks do not multiply them.

### A card subtitle may be 240 characters

`PATCH /modules/{ns}/{name}/short-description` now accepts up to **240** characters, up from 120,
which is about four card rows. The card clamps at four lines to match, and the console's input
allows the same length. The bound is now ours rather than imported from
`just_dna_format.normalize`. Upstream's comment leaves enforcement to the storing authority, and
the value lives only in this registry's `modules` table, never in a manifest.

### Site admin: repair a namespace whose owner lost their key

An account can now carry a **registry-wide admin** flag (`registry issue-key <acct> --site-admin`,
or `registry site-admin <acct> --grant|--revoke`). A site admin acts as `owner` on every namespace
and org that exists, over HTTP: yank and un-yank, amend, publish, and grant members. The common use
is the lost-key case. `nam1` is stuck because its key is gone, and the person has published on as
`name2`. The admin grants `name2` ownership of `nam1` (`POST /namespaces/nam1/members`), and from
then on the person manages both without the admin.

What it does not do:

- **It reaches no namespace nobody claimed.** An unclaimed name still answers `403`, so the flag
  cannot publish into a name it never had to claim.
- **It adds no hard delete on production.** The delete routes are still mounted on the polygon
  only, and production deletion stays `registry remove-version` / `remove-module` on the box, with
  their backup guard. If `name2` holds the *same data* you want back under `nam1`, that copy's
  `content_hash` claim still blocks the republish with `409 duplicate_content` until an operator
  purges it. Yanking does not free the claim.

### Merge a lost-key account into the new one

`POST /admin/accounts/{account}/merge` (`RegistryClient.merge_accounts`, `registry-client
merge-accounts <lost> <into>` with a site-admin token, or `registry merge-accounts` on the box) is the permanent version of the member grant above, and it is for
site admins only. It moves namespace ownership, roles (keeping the higher one), `published_by`,
stars and reviews to the new account, and revokes the lost account's keys. Nothing is deleted
apart from those keys. A star both accounts gave collapses to one, and a review both wrote on one
version stays under the old handle. The request is a dry run unless `apply` is true. The dry run
runs the same statements and rolls them back. An applied merge snapshots the DB first. Org
accounts do not merge, and `site_admin` never moves. It then amends `owner` from the lost handle to
the new one on every manifest the lost account published (`owner_versions`, `owner_amended`), as a
rename does, so the cards name the account the person uses.

The flag is read from the account row on every request, never from a JWT claim, so a revocation
binds sessions that were already issued. Every elevated answer logs a WARNING on
`registry.auth`. `export-keys` / `import-keys` carry the flag, and an export taken before it
existed imports as not-admin.

### `registry-client` reads the `.env` where it runs, not the one beside its install (S27)

The CLI called a bare `load_dotenv()` at import, and python-dotenv walks up from the *calling file*,
so it found the `.env` above the installed package rather than the one in the directory the command
ran from. In a checkout that is the checkout's own `.env`: run from a project whose `.env` named the
polygon, `registry-client` read the production URL and an owner token and talked to production. It
now loads `find_dotenv(usecwd=True)`. The regression test drives a script file in a subprocess, not
`python -c`, because python-dotenv treats `-c` as interactive and searches from the working directory
anyway, so a `-c` probe passes on the broken code. The Python client was never involved: importing
`RegistryClient` loads no dotenv, and CLIENT.md now says so.

S27's own trigger was not ours. The consumer's `os.environ` was filled by `just_dna_enricher`'s
`EutilsSettings` and `CrossrefClient` constructors, which load the working directory's `.env` under
upstream's RM100 and offer no opt-out. That is filed upstream as their S124. The server's `config.py`
has the same package-relative walk and is left unchanged, because changing it changes which file a
running deployment loads. The roadmap carries it with the operator step it needs.

### The triage loop is woken by the seats kit, not by its own scripts

Repository tooling only; nothing the service or the client runs moves. The consumer inbox is now
watched by the triage seat's kit watchers (`[seat.triage.watch.*]` in `.blueprints.toml`), so the
repository's own watcher, wake wrapper and arming hook (`.claude/watch-suggestions.sh`,
`.claude/wake-on-suggestions.sh`, `.claude/arm-on-prompt.py`) are removed. The hook had never been
registered. They went once the kit's file watcher had fired on a real edit of the inbox. The two ledger
scripts stay. `docs/CONSUMER_TRIAGE_LOOP.md` §2 describes the new wake-up.

## [0.27.1] — 2026-11-05

**Client surface:** unchanged.

### A configured PubMind or CIViC snapshot is the one the enricher reads

Both enrichment paths, the publish and the `/check` dry run, now hand `enrich()` the configured
`pubmind_cache` and `civic_cache`. Through 0.27.0 they passed only the Ensembl and ClinVar
paths, so the enricher resolved the other two itself, from its own environment variable or its
default directory, whatever this server's settings said. What it found there feeds
`published_refutation` and the `evidence_status_currency` check in `verification.json`. A
configured path that holds no snapshot now reads as *no snapshot*, as it already did for
Ensembl and ClinVar. A deployment that configures neither setting behaves as before. A test
reads every `*_cache` parameter of the installed `enrich()` and fails if either path leaves
one to its default, so the next lane upstream adds is caught the same way.

### `registry upgrade` checks the columns of every table the compiler reads

`--trim` and the blocked report used to know nineteen tables from a list kept here, which had fallen
four behind format 0.7: `overrides.csv`, `expression_effects.csv`, `clin_sig_concordance.csv` and
`clin_sig_authority_calls.csv`. A stored version with an unknown column in one of those was neither
trimmed nor reported blocked, and its recompile failed instead. The list is now read from the compiler's
own table registries, so a table upstream adds is checked without a change here, and a test fails if
upstream ever reads a table the roster does not cover.

### An online publish refused over a withheld indel says to re-run first

Enricher 0.7.3 withholds an indel whose reference base the sequence service did not return, and says so
only in its own log. On an online run that indel reached the strict refusal with the advice for a missing
locus: provision a fuller snapshot or author coordinates. The refusal's hint now also says an indel may
have been withheld over an upstream failure and to re-publish once before changing anything. Offline runs
keep the old advice, since nothing was asked. A field naming the withheld variants arrives with format 0.8.

### The dataset-release probe is off unless an operator turns it on

Every publish and `/check` inherited the enricher's `verify_datasets`, which asks ClinVar and the PGS
Catalog which release they publish now through clients outside this server's shared ones and its pace
ledger: egress nothing metered. `REGISTRY_ENRICH_VERIFY_DATASETS` (default `false`) now decides it, and with
it off the verification record says the check was not requested. Set it to `true` for the old behaviour.

### `/check?identifiers=true` checks a module that has no `variants.csv`

A PGx or binning module was told there was nothing to check, while the enricher reads `gene` and
`trait_efo_id` off every authored table that carries them. The check now runs on every module. Two parts of
the pass are held back and said so in its `warnings`: the PGS Catalog accession check, whose client this
server does not pace yet, and any table that exists but would not parse. The pass no longer writes into the
spec it is checking. Fields for both arrive in 0.28.

### A strict `/check` says a module whose rows are another assembly's fails as a module

When the enricher has recorded that a module's coordinates belong to another genome build than the one
it declares, a strict compile refuses it. `/check?strict=true` already reported that refusal, but kept
`would_publish_module_level: true`, telling an author the module itself was fine. The field is now
`false` for that refusal. Rows left without a position under strict still count as per-row and leave it
alone.

### `revalidate --check-pmids` checks the PMIDs a module's annotation tables cite

The PMID check read `studies.csv` only, so a PGx or binning module's own citations (`pmid` on
`pharm_variants.csv` and the binning tables) were never put to NCBI. It now reads every table that cites,
using the compiler's own list of them. A citing table that will not parse is reported as a failed PMID
check for that version, not as a version with no PMIDs.

### `registry upgrade` re-baselines a module only for corrections that can reach it

A release record declares what each release corrected, and since format 0.7 it also says which modules a
correction can reach: the manifest blocks a module must carry for the change to apply. `registry upgrade`
now reads that, so a correction to `gene_metrics` no longer re-publishes a module that has no
`gene_metrics` block. A correction whose reach upstream does not state still applies to every module.

### Debug logging no longer prints every Hugging Face request

huggingface-hub 2.0 sends its requests through `httpx2` and `httpcore2`, which log under their own
names, and `REGISTRY_DEBUG` quieted only `httpx` and `httpcore`. Both are now held at WARNING
with the others. A test checks every installed HTTP transport, so the next renamed pair is caught.

## [0.27.0] — 2026-09-27

**Client surface:** `RegistryClient.publish` gains `pack=` and accepts an archive path in place of
`spec_dir` (S25). Nothing else moves: no endpoint is added, `POST /versions` gains an optional
`archive` part beside `files`, and no response field changes. A 0.27 client's `pack=True` needs a
0.27 server; against an older one the route refuses the archive part.

**Adopts upstream `v0.7.3`: `just-dna-format` 0.7.1, `just-dna-compiler` 0.7.2,
`just-dna-enricher` 0.7.3.** All three move by a patch and every floor is the not-load-bearing
kind: upstream adds no field, table, parameter, public function or warning code, and no symbol we
import moved. **No sweep follows.** Upstream's gate compiled its 16 reference modules under
compiler 0.7.1 and 0.7.2 and moved nothing on any axis, a compiler patch is not a gap for
`registry upgrade`, and there is no `RELEASE_RECORDS` entry past 0.7.0 for `declared_movement` to
read, so the version comparison answers, and it answers *no gap*.

### What reaches our routes

The corrections are all in what the enricher *derives*, and each arrives through a route that
already passes its result through unchanged:

- **Ensembl resolution (RM268, RM271)**, on publish, `/check` and `/hint/variant`. A one-sided REST
  indel is anchored on the preceding base (`rs8176719` now resolves to `9:133257521 T>TC`), and a
  non-base allele (`dbSNP_novariation`, `<.>`, an `N` run) is withheld instead of served as a locus.
  When every allele is withheld, `/hint/variant` now carries a warning finding saying so, where it
  used to report no position with no reason.
- **Same-size indels (RM274)** are settled against the GRCh38 reference rather than kept as
  undecided.
- **`POST /drafts`**: `strchive` names a drafted locus STRchive itself grades Refuted or Disputed,
  and counts Provisional ones apart (RM276). `civic` left-aligns a ClinGen-anchored indel and
  `pubmind` warns that its indels are not left-normalized (RM273). Both reach the caller in the
  draft's `warnings`.
- **`mitomap-miss` (RM293)** joins MITOMAP's `:` deletions, which it used to report as unmintable
  (47 → 8). That lane is derived and never published, so a box picks it up only by rebuilding it,
  which `registry warm-caches --apply` now does (below).

### `warm-caches` rebuilds a derived lane an older enricher built

`prepare_lane` leaves a present cache alone by design, so an upstream fix to a *derived* lane never
reached a box that had built the lane once. `registry warm-caches` now reads each present derived lane's
`release.json` `builder_version`. If that is older than the installed enricher, the dry run marks
the lane `⟳ … rebuild`, and `--apply` rebuilds it beside itself and swaps it in. The previous build
is kept as `<lane>.pre-<version>`, never deleted. Parents are passed as this deployment resolves
them, so no `JUST_DNA_*` export is needed. Versions are compared, not dates, and a missing stamp is
reported as *cannot judge* rather than rebuilt on a guess. This is scoped to derived lanes (today
only `mitomap_miss`): they join snapshots already on disk in seconds, while the other build-only
lanes would spend a download, a key or a pin on every enricher patch.

RM264 rewrites the manifest's `Literature.quotes_found`/`quotes_unchecked` descriptions: an
abstract-only miss is unsettled, not missing. Our `/check` literature pass reads the enricher's run
result rather than that block, so nothing here renders the old reading. Giving `LiteratureCheck` an
abstract-only sibling would be a new response field, which is a minor, so it is left as a
candidate for 0.27.

Upstream's *after upgrading* advice (`enrich --rederive`, the literature pass online) is for module
authors. Nothing on this server re-drafts or re-enriches a published module.

### A publish that finishes second no longer overwrites the version that finished first

The route asks `version_exists` before any work, and a publish then spends minutes enriching and
compiling. A second request for the same version, arriving in that window, passed the same check.
Both runs then stored under one key, so the second **overwrote the bytes of a version the first had
already indexed**, then failed its own insert on `UNIQUE(module_id, version)` as a `500`. The stored
`manifest.json` and parquets no longer matched the indexed manifest, and every download of that
version would have failed verification. The ordinary trigger is a retry after a proxy drops a large
publish's response (S26).

`_finalize` now re-checks under a process-wide lock held across *check → store → index*, and the late
refusal is the same bare `409 version_exists` the route's early check returns, so a client cannot tell
the two apart by timing. Found by probing S26's "naive retry" case, not reported. The regression test
was run against the unfixed code first and failed with the `IntegrityError`.

The lock is process-wide only. The deployment is one process over one SQLite file; a second replica
would need the same exclusion from the database.

### `POST /versions` takes a compressed spec (S25)

`/versions` was the one spec route with only loose `files=` parts, against this repo's own rule that
every spec route takes both wire forms. So a spec over the 25 MiB transfer bound could be published
only through `/versions/import`, which packs differently, and a caller published three ClinVar panels
with no logo that way while the same spec directories carried one through `publish`. The import route
was never at fault: it carries every archive member, and a logo in the tar would have landed.

- **`POST /modules/{ns}/{name}/versions` accepts one `archive` part** (`.tar.gz`/`.zip`) in place of
  `files`. Every member is carried, logo and logs included, exactly as the loose parts are; sending
  both is `422 ambiguous_upload`. The dry runs keep their spec-only filter.
- **`RegistryClient.publish(..., pack=True)`** compresses the directory client-side, and `spec_dir`
  may be an archive path. `registry-client publish --pack` is the CLI form; an archive path is not
  stamped with the returned manifest, since there is no directory to stamp.
- API-REFERENCE §10/§11 and CLIENT.md now say what an archive may carry, that `--icon`/`--color` set no
  logo, and that a dropped connection on a large publish is not a failed publish (S26): verify with
  `list`, the version's manifest, or `is_published` before retrying.

S26's decoupling (a `202` job route) was recorded in 0.4.4 as "tracked in ROADMAP 0.5" and no roadmap
since carried it. It is restored under *Next registry version* with the candidates and why two of
them are wrong.

## [0.26.2] — 2026-09-25

**Client surface: unchanged.** No endpoint and no `RegistryClient` method moves. One response field
gains a description (`VariantHintReport.vrs_id`); none is added or retyped.

**Adopts `just-dna-enricher` 0.7.2.** The enricher moves alone: `just-dna-format` stays at **0.7.0**
and `just-dna-compiler` at **0.7.1**, so `uv sync` installs `0.7.0 / 0.7.1 / 0.7.2`. **No sweep
follows**: the enricher runs before the compile and touches no model, parquet or manifest field, so
nothing recompiles and `registry upgrade` has nothing to detect. Upgrade by `uv sync` and stop.

### RM255 reaches `/hint/variant`, and it is a silence that now answers

On 0.7.1, `GET /hint/variant?frequencies=true` for a multi-allelic locus asked gnomAD nothing and
returned `populations: []` with no finding beside it, so *gnomAD has no data* and *nobody asked* read
the same. A common GWAS lead SNP like `rs3752246` (`19:1056493 G>C,T`) was that case. On 0.7.2 every
allele of every resolved locus is asked in one batched call, `alts=` filters that set, and the ways
the question cannot be put each come back as a finding.

What that changes on our side:

- **Each `populations` row now carries `allele`, `variant_id` and `vrs_id`**, because a multi-allelic
  locus answers with one row per ancestry group per allele. The field is `list[dict]` here and passes
  through untouched; `registry-client hint variant` prints the row as it arrives.
- **`vrs_id` at the top level is filled only when exactly one allele answered.** That is upstream's
  rule, and the field now says so in the schema, because a null there has two histories (no answer,
  or several).
- **The meter did not move and is now right.** `variant_charges` commits one gnomAD unit per online
  frequency lookup. On 0.7.1 that unit was an overcharge for exactly these loci, since no request was
  made; on 0.7.2 the request is made. Upstream's docstring says it batches twenty variant ids per
  request, so a locus with more than twenty alleles would spend more than the one we charge. Not
  observed here.

### RM254 does not reach this service

RM254 widens the enricher's `[atlas]` import guards to catch protobuf's gencode `VersionError`, which
killed every enricher command at import beside dagster's `protobuf<7` (just-dna-lite, their S107).
This registry installs no `[atlas]` extra and imports none of the guarded modules, so there was
nothing here to die. The floor moves because the lock resolved 0.7.2 and this release's suite ran on
it; the `pyproject.toml` comment records it as a floor that is not load-bearing.

## [0.26.1] — 2026-09-21

**Client surface: unchanged.** No endpoint and no `RegistryClient` method moves; no response field
is added or retyped.

**Adopts `just-dna-compiler` and `just-dna-enricher` 0.7.1.** A partial cut — `just-dna-format` stays
at **0.7.0** — so `uv sync` now installs `0.7.0 / 0.7.1 / 0.7.1`. **No sweep follows this release**:
nothing recompiles, no signature or digest moves, and `registry upgrade` detects no gap, because a
compiler patch is deliberately not one. An operator upgrades by `uv sync` and stops.

### The one item that reaches this service, and it was a `500`

Upstream's theme for 0.7.1 is *a check that could not run answered as a check that passed* — the
rule this file states as "a pass that could not run reports why, and never reports clean", found in
their own tier. **RM234** is the ACMG half: `AcmgReport.clean` was `not self.mismatches`, and a run
that obtained no list gave every row `unchecked`, left `mismatches` empty and answered `True`. The
repair retypes the property from `bool` to a **`Verdict`** dataclass — falsy when it carries a code
from the closed `VALID_VERDICT_CODES` vocabulary, with the reason (`offline`, `mismatched_assertions`)
travelling beside the answer instead of inside it. RM235 does the same to `IdentifierReport.clean`.

`services/enrich._acmg_check` passed that property straight into the `bool` field on `AcmgCheck`.
Pydantic refuses a dataclass where it wants a bool, so on 0.7.1 `POST /check?acmg=true` was a
**`500` on every module whose list was actually read**, and green everywhere it was not — the
outage arms return before the line that broke. The suite was green too, for the same reason: every
ACMG test stubbed `verify_acmg_sf` to *raise*, none returned a report, so the adapter's success path
had only ever run against the real type in production. A test now drives it with a real
`AcmgReport` across `agree`, `not_listed` and `denied`.

**`AcmgCheck.clean` keeps its published meaning and reads the vocabulary member, not
`bool(verdict)`.** The field has said *no mismatch was found* since 0.11, with vacuity carried by
`checked`, `list_version` and `unreachable` beside it, and the `AcmgListUnavailable` arm already
answers `clean: true` + `unreachable` for the very fact upstream's `offline` code names. `bool()`
would answer `false` there with `mismatches: []`, so one fact would read two ways depending on which
path reported it. The adapter reads `"mismatched_assertions" in report.clean` — a pinned catalogue,
not a sentence — and the response is byte-for-byte what 0.26.0 produced.

The identifiers adapter never read `IdentifierReport.clean` (it scopes its own verdict to the traits
and genes it asked about, since 0.11) and is unaffected. RM235's new `tables_unreadable` arm — a
gene-bearing table that will not parse leaving its ids unchecked — cannot arrive through `/check`,
whose modeless validate gate answers `invalid_spec` before any pass runs; verified by uploading one.

### What else moved upstream, and why none of it lands here

- **The compiler is cut only because the enricher needs it**: `resolver` imports
  `just_dna_compiler.resolution_findings`, a module RM244 added after `v0.7.0` was tagged, so a
  0.7.0 compiler wheel beside a 0.7.1 enricher is a `ModuleNotFoundError`. The `compiler` extra's
  floor moves for the reason 0.6.4's did — the lock resolved it and this release's suite ran on it —
  and the `pyproject.toml` comment says which kind each floor is.
- **RM244 reworded four resolution-finding sentences** (the compiler's `rsid_unresolved`,
  `rsid_without_resolution_label` and positional cross-build skip; the enricher's
  `resolution_not_injected` remedy). Nothing here matches any of them; the one warning fragment this
  registry does read (`db/facets.positionally_joinable`, pre-0.6 versions only) is not among them.
- **RM242's `alphagenome check` fix** is on a pass this service does not run. **RM247 is not a
  pass: it is the enricher wheel being importable at all.** Its Atlas bindings were generated by a
  newer `protoc` than the runtime `grpcio` the floor allowed, and two modules import `atlas_client`
  at module scope, so `enrich` and `literature` — both of which `services/enrich.py` imports — died
  with it wherever the Atlas extra was installed. It never bit here because this deployment does not
  install that extra: `grpcio` is absent from our lock, and the guard's `ImportError` arm is the one
  that runs. 0.7.1 pins the pair, so a box that does add the extra gets a working import rather than
  a working guard.
- **RM249–RM253 are *not* in 0.7.1** — upstream's changelog files them inside the uncut line past it.
  In particular RM251, which changes what `enrich` writes into `resolution.csv` for a row authoring
  both an rsID and a coordinate, is not on either box after this release.

### Found by the relock, not by the cut

`uv lock` swept `huggingface-hub` 1.31.0 → 1.32.0, which stopped re-exporting `CommitOperationAdd`
from `huggingface_hub.hf_api`. `storage/hf.py` imported it from there — a private module path that
happened to work — so every server-tier import failed at collection and the suite could not start.
It now imports from the package root, where the symbol has been exported since before the
`>=0.34.0` floor. No floor moves.

## [0.26.0] — 2026-09-20

**A `429` now says which bucket and how long, and a busy gate no longer spends the token (S23).**
`just-module-creator` fired eleven `POST /check` in a batch at the polygon and got one answer, four
`503 enrichment_busy` and six `429 rate_limited`; a retry at five and at ten minutes was `429`
again. Three things were wrong, and only one of them was the one reported.

- **`Retry-After` was sent, and it was wrong.** Every `429` carried `Retry-After: 60` whatever the
  bucket — and the 5/h `enrich` bucket refills one token per 720s, so the header sent the caller
  back twice inside the wait it described. It is now computed from the bucket's own refill
  (`ceil((1 - tokens) / refill)`), the way `429 hint_pace_decayed` already did. The reporter saw
  *no* header because **`RegistryError` dropped it**: the SDK kept the status and body only, so a
  header the server sent and the console proxy forwarded reached no Python caller.
- **The bucket name is a header, `X-RateLimit-Bucket`, not a change to the body.** The report asked
  for `rate_limited: enrich` in `detail`; that string has been compared with `==` since 0.4.4 (our own
  tests do it), so a colon in it is a rename, and a rename is a major release for a field nobody
  asked to move. The body is byte-identical to what it was.
- **Found while reproducing, not reported: a `503 enrichment_busy` was costing an `enrich` token.**
  The bucket is a route dependency and resolves before the handler reaches the concurrency gate, so
  a refusal that ran nothing spent the token that prices a run. The reporter's numbers are the
  arithmetic — one run plus four busy refusals is five tokens, the whole hour, and the six `429`s
  followed. Both busy sites (`/check`, `/derived`) now refund through `refund_rate_charge`; a
  `504 enrichment_timeout` does not (it ran), and neither does `503 enrichment_unavailable` (that
  box cannot run the tier at all, so no token is saved by giving one back).

The renderers carry it: `registry-client` explains a `429` once, for every command, from the
client's `__exit__` — the bucket, the wait, and for `enrich` that `validate` is the pre-flight for a
batch — and the console's `ApiError` reads both headers (the standalone proxy's whitelist gained the
new one). `RateLimiter.allow` is gone; `take` returns a `RateVerdict` and `refund` is beside it.

**Client surface: unchanged.** No `RegistryClient` method moved. `RegistryError` gained `headers`,
`retry_after` and `bucket`, all additive; its two positional arguments are as they were.

**The `hint` rate bucket was asked for by six routes and registered by none, so the hint proxy
shipped unlimited.** `rate_hint_per_hour` (600) has been in `Settings` and `.env.template` since 0.25,
every `/hint/*` route carries `rate_limit("hint")`, and API-REFERENCE promises anonymous callers
"the `hint` request bucket" — but `RateLimiter.allow` answers `True` for a category nobody put in
`default_limiter`, and `hint` was in neither that dict nor `CATEGORIES`. The bucket is registered
now, at the documented default. The per-upstream pace ledger was always the bound on egress, so
nothing reached an upstream faster than it should have; what was missing was the burst control one
caller gets before the ledger starts charging.

**The guard that should have caught it compared two hand-kept sets to each other.**
`test_every_route_bucket_is_registered` asserted `CATEGORIES == default_limiter().limits`, and both
lacked `hint` in perfect agreement. It now reads the route side off the app — every
`rate_limit(...)` dependency tags itself with its category, and the test walks the routes in both
modes — with a denominator floor, which is what caught the walk itself returning empty on the first
run: FastAPI 0.141 includes a router lazily as one entry rather than flattening it, so a flat scan of
`app.routes` sees seven routes and none of the API. A second test trips the bucket on a real route.
Found while reproducing S23, not reported by anyone; it is in this release because the S23 fix
touches the same function.

## [0.25.2] — 2026-09-12

**`REGISTRY_ACMG_SNAPSHOT_DIR` was made mandatory by mistake.** The fetch read
`lane_destinations()`, whose `None` means *"the lane's own default"* — the docstring says so — and
treated it as "unresolved", so a box that configured nothing got
`FAILED — no destination resolved`. By that point `export_lane_locations` has already published any
configured path into `JUST_DNA_ACMG_CACHE`, so the lane's bare `default_dir()` **is** the configured
one; that is the same reasoning `_lane_directory` records for the reporting path. The setting is an
override of where the snapshot lives, never a requirement: with nothing set the fetch now lands under
the shared cache base and the pass reads it there. Verified with no `REGISTRY_*` cache variable at all.

**A licence-gated lane now says what the gate is *in the listing*.** `drug_labels` reported only
`not provisioned — pull (licence-gated)` — naming neither the source, the term, nor the flag — while
`pharmvar` beside it carried its whole reason ("a key PharmVar's terms §2 make personal and
non-transferable"). So two lanes blocked for completely different causes read as the same
unexplained failure, and the one that was one flag away from working looked like the harder case.

The information already existed: `--apply` prints upstream's full sentence. It just never reached the
pre-apply listing, which is what an operator reads first and decides from — this repo's *"a new
report field is only half a fix"* rule, arriving at the renderer again. The listing now predicts the
outcome per declaration by **calling `check_declared_use`** — the same function `prepare_caches`
gates on — so the forecast cannot drift from what `--apply` then does.

**Deriving it was not the first attempt, and the first attempt was wrong in the expensive
direction.** `gated_lanes()` means *"has recorded terms"*, not *"forbids sale"*, and a version of
this line restated the rule in our own words on that assumption. `alphagenome_avi` records terms and
has `commercial_use=True`, so `check_declared_use` returns `None` for it on every declaration and no
declaration is needed — but the line told an operator it "forbids sale and no use is declared".
Predicting a refusal that will not happen is worse than saying nothing: it sends someone to argue
with a licence they already satisfy. A test now asserts no lane permitting sale can be described as
skipped, refused, or forbidding sale, with floors on both halves of the partition.

Worth stating because it is the counter-intuitive part: **declaring more gets you less.**
`commercial` is a harder refusal than saying nothing, because the licence forbids sale outright —
`unstated` is merely "nobody has said", which is a skip.

**`warm-caches --checks --apply` now fetches the ACMG SF list, and the advice it replaces was wrong
in a way worth naming.** This file and `docs/UPGRADE.md` told an operator to provision the lane with
`--source acmg=<workbook.xlsx>`, "with a workbook you hold". Two things were wrong with that. A
deployment **cannot run that build at all**: upstream's only build path reads ACMG's supplementary
workbook through `openpyxl`, a `[dev]` extra there and a dependency of no extra here — so holding the
workbook would not have helped, and neither would fetching it. And the first correction attempted
here was worse — it pointed at `../just-dna-format/assets/`, a sibling checkout, which exists on a
dev box and on no deployment.

What travels is the **built** list: `acmg_sf.csv` plus a `release.json`, read by the pass with the
standard library, so a box needs no new dependency and no checkout. It is fetched from this repo's
`assets/acmg_sf/`, deliberately outside `src/` and therefore **not** in the published wheel — the
derived list is served on request rather than shipped inside an artifact we publish.
`REGISTRY_ACMG_SNAPSHOT_URL` repoints it at a fork, a mirror or an air-gapped copy, and an explicit
`--source acmg=<workbook>` still wins for whoever does have the build extra.

Provenance survives: `release.json` carries the DOI (`10.1016/j.gim.2025.101454`) and the workbook's
own `source_sha256`, so a fetched snapshot says exactly what it was built from. The workbook itself
is ACMG/Elsevier supplementary material and is not redistributed here.

**It parses before it writes**, because a directory holding something that is not a readable snapshot
is the `partial` state provisioning refuses to act on — so a bad fetch would turn a missing lane into
one an operator has to clear by hand. Driven end to end over HTTP: v3.3, 84 genes; a 404 and an HTML
page served with a `200` both fail leaving nothing on disk. A failed fetch also drops the lane from
the provisioning set rather than passing it to `prepare_caches`, which has no route for it and was
reporting a *second*, different failure naming a path the fetch never used — two contradictory
sentences about one lane, with the misleading one last.

**What this does not change:** v3.2 is not something we fetch by choice. NCBI's adaptation of ACMG
Table 1 is the only machine-reachable form of the list and it is a year behind, which is why a
disagreement against it is demoted to `unverifiable` rather than counted as a mismatch. Configuring
the snapshot is what replaces a guess with an answer.

Also corrected: the lane count had gone stale at **fourteen** in four places (`docs/UPGRADE.md` and
three in `docs/API-REFERENCE.md`) now that `alphagenome_avi` is the fifteenth — the
`@counted-prose-needs-a-fixed-field` failure again, a number no test reads being true the day it is
written. The UPGRADE.md sentence now points at `caches.CACHE_LANES` instead of restating the number.


**`.env.template` had gone stale by 38 of 83 settings, and `REGISTRY_MODE` was one of them.** The
file was last touched on 2026-08-10, before 0.12 introduced deployment modes — so the one variable
that governs every irreversible decision on a box, and that refuses to boot on a typo, was
discoverable only by reading `config.py`. Also absent: the whole 0.25 hint proxy (nine settings), six
rate-limit buckets, the console switch, backups, artifact signing, self-registration and quotas,
five enrichment switches, and seven of the fifteen cache lanes.

Found from a report that the AlphaGenome API key had no entry. It still does not have a
`REGISTRY_`-prefixed one, and the template now says why rather than leaving the absence to be read
as an oversight: nothing in this service reads that key. The registry neither runs the AlphaGenome
check nor builds its data — the key belongs to the enricher's AVI *build* path, which is
authoring-side and gated, and provisioning the `alphagenome_avi` lane here is a **pull** from
HuggingFace (the 88.5 GB source sits behind an eligibility gate this tier cannot pass), so it needs
`HF_TOKEN` instead. `ALPHAGENOME_API_KEY` is documented as the bare variable the enricher reads
directly, beside `NCBI_API_KEY` and `PHARMVAR_API_KEY`, with its output terms noted — they travel
inside derivatives.

`alphagenome_avi` is also the one lane of fifteen with no per-lane setting, and that is by design
rather than drift: `lane_destinations` resolves a lane with no override under the shared base every
lane already agrees on. The template says so, because 14 of 15 having one makes the fifteenth look
like a gap.

**Three tests now hold the file to the code**, since the real defect was that nothing did. Every
`Settings` field must appear, every `REGISTRY_*` name in the file must still be a field (documenting
a removed knob is worse than documenting none — an operator sets it, sees no effect, and cannot tell
a typo from a retirement), and every lane in `CACHE_LANES` must be mentioned. A field with a
`validation_alias` counts under any of its choices, which is how `HF_TOKEN` and `NCBI_API_KEY` pass
under the conventional spellings the template documents on purpose.

**The first version of the settings test passed with `REGISTRY_MODE` deleted from its own block**,
because it searched the whole file for the string and the prose two paragraphs up says the words
"`REGISTRY_MODE` in a unit file". Prose is not a documented knob — an operator copies this file and
uncomments lines — so the match is anchored to the start of a line with an optional comment marker.
That is this repo's vacuous-assertion rule at a new haystack: the check was reporting on itself, and
only deliberately breaking the file in three ways showed which of the three checks could actually
see it.

**Client surface: unchanged.**

## [0.25.1] — 2026-09-12

**`python -m just_dna_registry.cli` was serving a CLI six commands short, and `backup` was one of
them.** The `if __name__ == "__main__": app()` guard sat above the 0.11 operator block rather than at
the end of the file, so under `-m` the module executed top to bottom and called `app()` before
`warm-caches`, `backup`, `list-backups`, `restore-backup`, `purge-test-data` and
`rederive-signatures` had been registered. The console script (`registry`) imports the module and
never trips the guard, so it listed all 31 — `--help` was right and wrong at the same time depending
on how you started it, which is the hard direction to notice.

Found while checking that `registry warm-caches`, which `docs/UPGRADE.md` step 4 tells an operator to
run, exists at all: it does, and the probe was reading the entry point that cannot see it. The
missing one that matters is `backup`, because every destructive ops command here is documented as
snapshotting first — and the guard hid it from the entry point somebody reaching for a
module-qualified command is most likely to use.

The regression test drives **both** entry points as subprocesses and diffs the command sets, because
an import-based check cannot see this: importing the module runs every decorator regardless of where
the guard sits. It carries a denominator floor for the same reason the console's guards do, and a
first version of it reported 24 of 31 and blamed the CLI — `info.name` is `None` for a bare
`@app.command()`, so the Nones have to resolve to the callback name rather than be filtered out. It
was run against the reintroduced bug before being kept: it names the six.

**Client surface: unchanged.**

## [0.25.0] — 2026-09-12

**Release gate, and it is not a formality: deploy both instances on format 0.7 *before* this package
reaches PyPI.** 0.25.0's base dependency is `just-dna-format>=0.7.0` (`pyproject.toml:67`), so the day
this is published a `uv sync` on any clean consumer checkout resolves format to 0.7.0 — and both live
boxes still answer `0.6.1` (re-measured 2026-09-11). **Upstream cut 0.7.0 on 2026-09-12, so the gate
is now live rather than hypothetical**: the tag and the GitHub release are the whole of this cut, and
the PyPI upload is deliberately withheld until both instances serve 0.7. Tagging reaches no index —
there is no CI in this repo, checked rather than assumed — so the artifacts exist without arming
anything. `assert_compatible` then refuses `validate`,
`check`, `publish`, `import` and `download` against production *and* the polygon, with reads still
working, which is what makes it read as a partial outage rather than a version skew.

That is `just-module-creator`'s **S20** exactly, and publishing first would arm it **from our side**,
with no consumer having chosen anything. The window where a fresh install cannot publish should be
zero, not however long an upgrade takes to schedule. See the S20 reply and the roadmap item for the
sequencing.

**Nothing in this release has ever been driven over a socket.** Every route added here — `GET
/caches`, `POST .../derived`, `POST /drafts`, the six `/hint/*` — has been exercised through
`TestClient` and by no other means, on either side of the seam: `just-module-creator` built their
thin client against these fixtures and says so in their own changelog too. That is an honest state to
ship a branch in and a poor one to *deploy* from, because `TestClient` is exactly the client that
cannot see a proxy.

So before this serves traffic, drive these five over the wire. Each is a shape where something
between the caller and the app can change the answer without any test here noticing.

**If only one gets run, run № 4.** The other four have *some* in-process coverage — the logic is
tested, only the proxy in front of it is not. `max_upload_bytes` is different in kind: it exists
**solely** to mirror a cap that lives in HAProxy, so no in-process client can exercise the mirroring
at all, and it has therefore never once been observed doing its job. A guard whose whole mechanism
has never been watched working is not a tested guard, whatever the suite says.

1. **An anonymous online hint must be `401`**, not a reverse proxy's own `403` or a redirect.
   `GET /api/v1/hint/variant?rsid=rs4244285&offline=false` with no bearer. The free tier is the
   product; the refusal is what keeps the paid one attributable.
2. **The contract-mismatch `409`**, by sending an `X-Format-Version` the server disagrees with. It is
   the error the whole 0.7 sequencing turns on and its body has to survive whatever sits in front.
3. **A real multipart upload with a genuine boundary**, to any spec route. The `Content-Type`
   boundary is the header the console's own proxy had to be taught to forward, and nothing
   in-process generates one the way a browser does.
4. **A body over `max_upload_bytes`** — see above; run this one first. An oversized upload has to
   come back as our structured `413`, not as a severed connection. If the two caps disagree, the
   setting is worse than absent: it promises a diagnosis it cannot deliver.
5. **`registry-client ui` against the deployed host**, which exercises the header whitelist and the
   bearer injection in the one configuration they exist for.

**And the version was stamped before the surface it names was finished.** `pyproject.toml` went to
`0.25.0` at 03:45; `draft()` landed at 03:57 and the six `hint_*` methods at 04:09. So commits exist
in this tree carrying `0.25.0` with two of the release's nine new client methods, and a consumer
pinning `just-dna-registry>=0.25.0` **from a source checkout** gets whatever that checkout held rather
than what this entry describes. Nothing was built or published from those commits, so no artifact
carries the mismatch — but it is the same "one release number, several answers" problem this release
documents inheriting from upstream, minted locally instead. `just-module-creator` found it from the
outside and had already made their own probe symbol-based, which is why it cost nobody anything.
Stamp at the cut next time.

**`just-dna-format` 0.7.0 is cut, and `uv.lock` resolves the whole tier from PyPI again.** For most of
this branch's life 0.7.0 was bumped upstream and tagged nowhere, so the lock was held at main's
content (PyPI 0.6.6) on purpose, `uv sync` was not to be run here, and the suite ran either against
the venv directly or with `UV_FIND_LINKS` pointed at the sibling checkout's `dist/`. Upstream
published on 2026-09-12 and the relock landed here, which is where it always belonged. `uv run
pytest -q` is the plain form again, and the branch note in `CLAUDE.md` that carried the workaround is
deleted — its stated condition was met, which is the point of writing a condition instead of a date.

Two things were measured rather than assumed before that was written down, because a version number
is not an identity. Every installed file is byte-identical to its PyPI wheel's own `RECORD` — 144 of
144 across the three packages — and the sibling's local `dist/` wheels and sdists hash equal to what
PyPI serves, all six. So the artifacts this branch was developed against and the published ones are
the same bytes, not merely the same version. The `Generator:` line differs between the tiers
(`uv 0.12.13` for format and compiler, `hatchling 1.32.0` for the enricher) and that is upstream's
own build choice, visible inside the PyPI wheels themselves; it is not a local-build tell, which is
the thing it most looks like.

The relock also swept up roughly twenty transitive pins along with the tier — anyio 4.14.2 → 4.15.1,
click 8.4.2 → 8.5.0, cryptography 50.0.0 → 50.0.1 among them. That assembly is the one the suite is
green on (555 passed) and the one this release was cut from; relocking minimally afterwards would
have shipped an assembly nobody had run, which is the argument the 0.6.4 floor was taken on.

**Client surface: unchanged.** No `RegistryClient` method moved. Nine were added —
`cache_status()`, `derived()`, `draft()` and the six `hint_*` wrappers — with one route each; a new
method breaks nobody, which is what that word means here. No existing response model changed.

The release turns this service into a **caching proxy for the clients that cannot hold the
snapshots**. The enricher's lanes are fourteen multi-gigabyte artifacts, and every consumer that is
not a provisioned server — a module author, an agent, a `just-module-creator` session, a
`just-dna-lite` install — has none of them, so the whole authoring half of the ecosystem was
available only to whoever had already downloaded them. This box has them. The standing position from
here: **a thin client's cache miss is answered by the registry, and the registry's own miss is
answered by the remote source.** Install-time annotation is untouched and stays self-contained; this
is an authoring and publish-time surface, and saying so is what stops it becoming a runtime
dependency for every install.

### The meter has to come before the proxy, because the budget cannot be bought

`pacing.PaceLedger` lands ahead of the routes that will use it. A proxy puts every caller's egress on
this deployment's single IP, and the upstreams throttle by IP: gnomAD publishes ten requests per
sixty seconds and sells no API key at any price, so there is no quota to top up and no per-caller
scoping — and it is the same allowance `/check?frequencies=true` needs to gate a publish. A proxy
sized wrongly eats the publishing capability.

- **The units are not exchangeable.** One fungible egress counter would let a caller spend the
  ten-per-minute gnomAD allowance at the price of a three-per-second eutils call, so each upstream
  carries its own budget and its own spacing. gnomAD's allowance is two orders of magnitude below the
  others and the reason sits in `UPSTREAMS` beside the number.
- **The boundary is strict.** "The first N queries at the usual pace" has to include the Nth, so tier
  1 begins at N+1. Computed by doubling rather than through `log2`, which lands on the wrong side of
  an exact power of two often enough to matter.
- **The cooldown is on the allowance, not the tier.** Carrying the tier down one step per clean day
  was the first attempt and has a hole a caller can sit in forever — spending exactly twice the
  allowance every day ends each day at tier 1, carries 0, and returns the whole free tier every
  morning. Halving the allowance per consecutive over-day ratchets; one clean day restores it.
- The remedy sentence is **per upstream**, because "obtain a personal key" is wrong for all three and
  a caller can check: gnomAD sells none, NCBI's paces whoever holds it (so ours would not help them
  and theirs must not be sent here), Ensembl issues none. The one remedy true everywhere is the point
  of the release — provision the snapshot, or run the enricher yourself.

Process-wide for the reason `shared_lookup_clients()` is, and deliberately not in the catalog DB:
that database is a rebuildable projection of the published manifests, and a pace ledger is derivable
from no manifest, so a rebuild would either wipe it or have to preserve rows it cannot derive.

### `/derived` says what it did **not** produce

A table missing from the archive and a table with nothing in it are the same bytes — no member — and
`just-module-creator`'s displacement diff went silent on exactly that. `check.json` now carries
`files_absent`, every derived name this run did not produce, and the note says how to read it.

It deliberately does not claim to know *which* history. `enrichment.notes` carries a pass's own
reason where there is one, and some skips leave none at all: a gated source whose credential this
deployment lacks — Atlas, for `expression_effects.csv` — writes nothing and says nothing. So the
entry means *not produced here*, never *this module has none*, and the question may be about the
server rather than the module. That is this tier's standing rule about empty collections applied to
an empty *file set*, which is where it had not been applied.

**The parity guard covered one hint shape of four, which is why the inversion was caught at all.** A
sibling session's rebuild put the venv four upstream rounds ahead in a day, and their honest summary
of it was that no test broke — which is a weaker statement than that nothing we read changed, and the
`checked`/`snapshots` split is proof the gap between those two is real. A meaning moving under an
unchanged name has no symptom: nothing raises, nothing goes red, the answer is simply about a
different thing, and no roster or route test can see it.

So the guard that caught it now covers the other three — `CitationHint`, `OldAssemblyHint`,
`GeneStatus`, `TraitStatus` — with `recovery` as the single deliberate exception, asserted by
inlining every field of the nested type rather than waved through. A second guard names the fourteen
`CacheLane` attributes the dashboard reads, on a tier whose registry grew a lane and three fields in
one release.

**A floor cannot express a change that landed after its number did.** `served_from` passes `checked`
through unmapped, which is right on the wheels this branch pins — but the split that made `checked`
label-only arrived *after* `0.7.0` existed as a version, so an install can satisfy
`just-dna-enricher>=0.7.0` and still hand us `str(reference)`. No floor distinguishes them. So an
entry that looks like a path is now **withheld**: passing it on leaks, and mapping it back to a lane
would invent a vocabulary of ours inside a field that is upstream's and be wrong for any snapshot
this deployment does not configure. Nothing is lost — *a snapshot answered* is already said by the
labels beside it and by the hint's own findings. Asserted on the shape (no member may contain a
separator) rather than against paths this box happens to hold. `just-module-creator` reached the same
answer independently for their in-process read, which is what turned "the floor probably holds" into
a thing worth checking.

**And the note's own advice had the defect it was written to prevent.** It named
`layout.sidecar_key`, which arrives with format **0.7.0** and is absent from the wheels this branch
pins — so every consumer reading it today would have gone looking for a function that is not there,
which is advice that cannot be followed handed out under our name. It now names
`SIDECAR_SPELLINGS`/`DEPRECATED_SPELLINGS`, which have been there since 0.6 and work portably, and
marks `sidecar_key` with the release it arrives in. A test asserts that any `layout` symbol the note
names either exists on the format we run or carries that release number, and it was demonstrated
failing on the unmarked version.

The same note names the sidecar spelling to drop. `DERIVED_FILES` emits `licensing.csv` and never
`sources.csv`, so a consumer resolving the member name against a spec still carrying the deprecated
one finds nothing, reports no change, and writes under the other name — the bug they hit and filed as
format-tree S96, answered upstream by `layout.sidecar_key` (RM224). Our side cannot fix their
resolution; it can say which name arrives and which to delete, and point at the helper.

### The wheels moved, and an S-filing came back as an inverted fix

A sibling session rebuilt `just-dna-format`'s wheels against their current 0.7 branch, which is
several RMs ahead of the Sep 9 build this work was written on. One test went red and it was a good
one to go red.

**`VariantHint` gained `snapshots`, and `checked` changed meaning under an unchanged name.** This is
upstream adopting our own **S93** — we reported that `checked` held an absolute snapshot path and a
finding interpolated the same path, so a host had to scrub two places and re-audit on every new
field. They did not add a scrub; they **split** the field. `checked` is now labels only, `snapshots`
is the label → path map, and their docstring calls it *"the one place a path lives in the payload, so
a host that does not want to publish its layout drops this field and audits nothing else"*.

So the fix inverted rather than grew, and a passthrough would have been wrong in both directions —
still scrubbing a field that no longer needs it, while serializing the one that does:

- `checked` is reported **as given**. `HintScrubber.served_from` no longer maps, and the absence of a
  mapping is now the assertion: translating it would re-derive what upstream states, and a mapping
  that passes an unrecognized entry through unchanged is exactly how a path would escape silently if
  one ever returned.
- `snapshots` is **never serialized**, and the field-parity guard names it as the third deliberate
  exception beside `checked` and `rsid_status`.
- **One scrub survives**, for the reason upstream gives: a duckdb error's own first line contains the
  file it could not read, kept deliberately as evidence. It now prefers the hint's own `snapshots`
  map — exact for that lookup — over the deployment-wide one it falls back on.

The general form is worth more than the fix: **a filing that gets adopted changes the meaning of a
name without changing the name.** The red test was the field-parity guard added three days earlier
because a consumer asked what the shape was; it caught this for the same reason it caught `pubmind`.

**Also confirmed by that rebuild**, and it is the better-stated half of S22: a tie-back test is only
as current as the wheels it imports. `test_fact_tables_match_the_compiler` was green for days against
a stale artifact, not because the rosters agreed.

### S22 — answered by a test that was already there, and a roster guard that was not

`just-module-creator` reported `expression_effects.csv` as present in the compiler's `_FACT_TABLES`,
`ARTIFACT_PARQUETS` and `OVERRIDABLE_TABLES` and absent from our `RECOGNIZED_SPEC_FILES` — the S19
shape at a fourth table, and they were right that it reads as the AlphaGenome round landing after our
0.7 roster sweep.

**Both of their sub-questions have an unambiguous answer**: it sits in `_FACT_TABLES`, so it is a
**fact table** — same class as the two concordance tables — and it is **not** in `_INPUT_FILES`, so it
never touches `content_signature`. It would go in `FACT_CSVS`, which folds it into
`RECOGNIZED_SPEC_FILES` and `DERIVED_FILES` and leaves the signature alone.

**And it should not be added yet.** Adding it was the tempting fix and is wrong twice over.
`test_fact_tables_match_the_compiler` asserts an **equality** with the compiler this branch pins, not
a subset — a name we carry that the compiler does not read advertises a file that can never exist.
More to the point it cannot prevent anything: a table the pinned compiler does not read is a table
nothing produces, so there is nothing to drop. That test goes red on the wheel bump, which is exactly
when the name becomes both necessary and testable. Its docstring now says so, so the next person to
meet it red knows it is a prompt rather than a break.

**What was genuinely missing is the authored half.** The existing equality covers derived tables
against a *private* symbol; nothing compared our roster to `draft.DRAFTABLE`, the 14 authored kinds.
That check now exists beside a second one asserting coverage is never bought by widening
`SIGNATURE_INPUTS` — the two lists answer opposite questions, and a derived table in the signature
would make a re-derivation mint a fresh `409 duplicate_content` claim on data that did not change.

Worth recording that this is the **second** time a consumer's suite caught our roster before ours did.
Their check is the one we now run.

### Adopted from upstream's post-review docs (RM202, RM216, RM217)

Their 0.7 tree moved after we built against it. Three things landed here, one of which was a live bug.

- **`POST /drafts` answered a mid-authoring spec with a traceback.** `enrich.source_build_mismatch`
  runs before any provider writes a coordinate and raises `EnrichmentError` on a `module_spec.yaml`
  it cannot read — a spec carrying only `name:`, which is an ordinary state to be in. Nothing caught
  it. That is the shape recorded for `/check` before enricher 0.6.2: an endpoint whose entire
  contract is to report, failing over the thing it exists to report on. Reproduced, then fixed.

  Upstream had already hit exactly this and answered it with a **shared** tuple rather than two more
  `except` clauses, *"so the next provider inherits the handling instead of rediscovering it"*. We
  were the next provider and rediscovered it. `draft_errors()` now carries the three shared
  preconditions (`DraftError`, `EnrichmentError`, `LicenseRefusal`) plus each source's own type, and
  a test resolves every entry so the list cannot name a class that moved and silently catch nothing.
  Deliberately not a bare `except Exception`: a drafter failing in a way nobody predicted is a defect
  and should reach the logs as one, not be flattened into a `422` telling a publisher to fix a spec
  that is fine.

  RM216 is what made this findable — their error roster went from a ten-row table to all 83 classes,
  grouped by what raises them, walked against the package.
- **The lane count came out of our prose, in thirteen places.** Upstream is at **15** lanes and ours
  said "fourteen". Their own rule (`@counted-prose-needs-a-fixed-field`) is that a number no test
  reads is true the day it is written and quietly wrong the first time the registry grows correctly —
  which had already happened. Nothing computed on it; every use was narrative, and every one of them
  was already false.
- **Our source names are a vocabulary and upstream owns four of the seven.** `cli.PANEL_SOURCES` is
  now asserted to be a subset of `DRAFT_SOURCES`, so a rename there fails here instead of leaving us
  offering a source nobody else calls by that name. A superset check rather than an equality, because
  `cpic`, `clinpgx` and `strchive` are standalone commands upstream with no shared constant.

**Checked and needing nothing.** RM202's `publish_command` is an enricher-operator field, not a
dashboard one. `alphagenome_avi` — the fifteenth lane, `rebuild=None` **with** an `ensure` — is
exactly the case our route derivation was written against, and reports `pullable` correctly because
the two stages are read independently. RM207, RM209 and RM212 are upstream behaviour we inherit with
the next wheel.

### `/hint/*` — the lookups, and the first anonymous surface that spends anything

`just_dna_enricher.lookup` was already the right shape: snapshot first, live only for what the
snapshot missed, and it **writes nothing** — every answer is an `Alteration` with `applied=false` and
a `refusal`, because almost every fact there is cross-examined later by a check that only works if the
author wrote the value independently. Proxying it changes none of that. It changes who holds the
snapshots.

**Named `hint`, not `lookup`.** `/modules/lookup`, `lookup_by_digest` and the console's Lookup page
already mean *"is this content published?"*. `hint` is the enricher's own word for this surface, so it
collides with nothing and matches what a user of that CLI already types.

- **Three tiers, and the free one is the product.** Anonymous callers may ask anything with
  `offline=true` — a thin client with no Ensembl snapshot getting an rsID placed onto a coordinate,
  at zero egress to anyone. Anonymous *online* is refused on both instances and does not vary by
  mode: gnomAD rate-limits by IP and sells no key at any price, so one anonymous caller could throttle
  every publisher on the box, and the cooldown needs a stable identity. gnomAD sits behind its own
  switch on top of that, default **off**.
- **Use the batch, not a loop, and the reason is not politeness.** An online single lookup egresses
  unconditionally — dbSNP merge status has no snapshot in this tree, so `_check_rsid_currency` runs
  whatever the cache said. `POST /hint/variants` runs the offline pass over every key at no cost and
  goes online only for the misses, so on a provisioned deployment a module's worth of keys charges
  nothing. A test asserts exactly that with the socket tripwire armed: zero charge **and** zero
  egress. If that stops holding, this is a proxy and not a cache.
- **`cost` is on every answer, including when it is empty.** An empty `charged` is what teaches a
  client which of its traffic is free; without it *"you are being throttled"* has two opposite
  histories with opposite remedies, and `limit` is the sibling that separates them.
- **The decay is expressed in the upstream's own spacing, read off the client that does the pacing.**
  `EutilsClient` picks 10/s with `NCBI_API_KEY` set and 3/s without, so the constant in
  `pacing.UPSTREAMS` describes the wrong deployment half the time; `PaceLedger(intervals=…)` is filled
  at boot from the live clients. `UPSTREAMS` gains `literature` and `ontology` — Crossref and Europe
  PMC share a budget because they serve one leg, and a caller must not be able to spend one to dodge
  the other.
- **No filesystem path appears in any hint.** `VariantHint.checked` holds an absolute snapshot path
  and one finding interpolates it into prose; both are mapped to lane names. Filed upstream: a source
  *label* beside the path would make the payload safe by construction rather than by audit.

**And a real unpaced-egress hole closed on the way.** `shared_lookup_clients()` filled six of
`LookupClients`' eight fields. That dataclass carries **three different lazy-build semantics** and
which one a field gets is invisible at the call site: `_lookup_live_loci` and `lookup_old_assembly`
assign their client *back onto* the bundle (so a shared bundle ends up pacing those), while
`_check_pmcid` and `_lookup_frequencies` build-and-close per call (so an unfilled field there is
per-request pacing however shared the bundle is). `gnomad` was filled and `pmc_idconv` was not, which
made the citation route the one leg that would have egressed unpaced. All eight are filled now, and
the underlying inconsistency is filed upstream rather than papered over here.

### `POST /drafts` — the drafters rented out, not adopted

Drafting is still authoring-side and this service still drafts nothing of its own. The recorded
position — *"the honest answer for this service was that it has none"* — was about a `registry
upgrade` sweep and it stays true: a re-draft is not a catalog migration, and nothing here re-drafts a
published module. What changes is that a client that cannot run a drafter can ask a box that can.
That client is concrete: `just-module-creator` is a Claude Code / Codex plugin reaching this registry
over HTTPS from an author's machine, and its own `.env.template` warns that author that *"the Ensembl
snapshot alone is ~14 GB"*. It has the enricher package — it calls these drafters as a Python API
already — and what it does not reliably have is the snapshots.

- **Stateless is the safety argument.** `CLAUDE.md` records that a re-draft over an existing spec
  appends corrected rows *beside* the ones they supersede, so the publisher needs a fresh spec
  directory. Nothing is held between calls, so the server cannot do that to anyone across two calls;
  what a caller can still do to themselves is drafted into the `already_present` and `differs`
  counts, and `dry_run` is the documented first move.
- **Snapshot-only, forced — and for a sharper reason than convenience.** `pgx_draft.draft_gene` takes
  a bare `client=` and `LookupClients` has no CPIC field at all, so an online CPIC draft would build
  an unshared, unpaced client per request — the violation *one shared bundle per process* exists to
  prevent. Filed upstream rather than worked around. The consequence is that a draft makes no
  outbound request, takes no enrichment permit, and cannot be slowed by a running `/check`.
- **A parameter the chosen source does not read is a `422`, never dropped.** One route over seven
  drafters means a union of parameters, and a silently ignored `min_evidence_level` produces a draft
  answering a different question from the one asked.
- **A missing lane is `503 snapshot_unavailable`**, naming the lane, its route and the route's own
  recorded reason — not `enrichment_unavailable`, which means the tier is absent entirely. Both are
  un-retryable; only one is fixed by installing an extra.
- **`needs_curation` is read off the bytes, and the test is what found that.** The first version
  claimed every drafted table needs a curator and named everything the source writes. A real ClinVar
  draft of `F5` writes `variants.csv` (genotype and conclusion — a curator's) *and* `studies.csv`
  (rsid and pmid — nobody's judgement), so the report was telling authors to fill cells that were
  already complete. It now names only the tables that actually hold a placeholder. The dry-run case
  gets its own sentence for the sibling-field reason: an empty `needs_curation` there means *nothing
  was written*, not *nothing is owed*.
- The seven upstream result classes are **not** uniform — `StrchiveDraftResult` carries `report`
  singular, `PubMindDraftResult` has no `skipped` at all, and the derived count properties differ per
  class. So the counts are computed from `RowOutcome.status`, which all seven share.

`ratelimit.CATEGORIES` gains `draft` in the same commit as the route, because `RateLimiter.allow`
returns `True` for a category nobody registered — a route asking for an unregistered bucket is
silently *unlimited*.

### `POST .../derived` — the one thing a client without the caches cannot make for itself

The compiler never fetches, so `resolution.csv` is what places rsID-authored rows onto coordinates,
and producing it needs the Ensembl and ClinVar snapshots. This service already builds that tree on
every publish and every `/check`, and then throws it away. Handing it back is the smallest complete
version of the whole idea: unpack the archive over a spec directory and the module compiles where it
sits.

- **It runs what a publish runs, not what `/check` runs.** `normalize_spec` then `enrich_spec`, and
  none of the opt-in check passes — those are egress spent producing a verdict, and a caller asking
  for the tree did not ask for one. The shared normalize-then-enrich order is what stops the two
  describing different specs.
- **The tree is flat on disk; the split is constructed on the way out.** `normalize_spec_layout`
  removes the directories it empties, so `derived/` does not exist at the moment enrichment finishes.
  The folder in the archive is a layout for readers, and it is safe for the reason it always was:
  `SIGNATURE_INPUTS` is entirely root-level, so nothing that can live there can move a module's
  content identity.
- **The folder appears only when something lands in it**, as with `download(layout="split")`. An
  archive advertising an empty `derived/` would say a pass ran and found nothing, when nothing ran.
- **`check.json` carries a SHA-256 per member, and that is not an attestation.** There is no manifest
  before a compile. It lets a caller check what arrived; holding this service to *"these are the
  bytes it would have compiled"* is done by publishing and comparing `artifact.digest`.
- **A spec too broken to enrich is a `422`, not a `200` with an empty archive.** Deliberately the
  opposite of `/validate` and `/check`: their contract is to report a finding, so a finding is a 200.
  This route's contract is to produce.
- `WHERE-THIS-CAME-FROM.md` travels in the archive because the collision it describes is the
  likeliest support ticket: a derived `licensing.csv` beside an authored `sources.csv` is two
  spellings of one fact table, and `layout.resolve_sidecar` raises rather than choosing.

**One bug caught in the act while building it.** `registry-client derived` wanted the name of that
note file, and importing `services.derived` to get it would have pulled `just_dna_compiler` — an
optional extra — through `services.publish` into every base install, turning `registry-client` into
an `ImportError` for anyone who had not asked for a server. The constant moved to `specfiles`, which
both sides already share, and `test_the_client_path_imports_nothing_the_base_install_lacks` now walks
the module-level imports of `client.py` and `client_cli.py` so the next one fails in CI rather than
at a user's terminal. It checks top-level imports only, on purpose: a guarded `try/except ImportError`
inside a function is the documented exception and is how `content_signature` reaches the compiler
tier without requiring it.

### `GET /api/v1/caches` — the question a thin client has to be able to ask

Anonymous, read-only, and it reports every lane rather than the seven a pass here opens.

- **Three states, not two.** `partial` — a directory holding something that is not a readable
  snapshot — is the one state provisioning *refuses* to act on rather than overwriting, since it
  never deletes. Reporting it as `absent` tells an operator to run a pull that is going to decline.
- **Every absent lane carries the reason as a field**, in the sentence upstream recorded beside the
  lane, plus `licence_skip` for the case that makes a pull futile no matter how often it is run.
- **No filesystem path is on the wire, and none may be added.** Lane presence is the same class of
  operational fact `/health` already publishes unauthenticated; the directory layout is not. The
  argument that does *not* license the endpoint, and is written down so it is not reached for: a
  caller cannot enumerate this through `/check`, which requires the `PUBLISH` capability.
- It composes `lane_presence()` (0.24.1) rather than resolving a second time. Two projections of one
  registry is the drift upstream's `CACHE_LANES` and our own `6ddd430` each exist to end.

### Consumer triage: S19–S22 answered

Three field notes from `just-module-creator`, filed against the uncut 0.7 branch. All three are
answered in [CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md); none of them changed
code in this release, and two of them changed what we had written down.

- **S19** corroborates the `overrides.csv` item in 0.24.0 below from the consumer side, with the measurement attached.
  Nothing further was needed: their snippet reproduces green here, and both sub-questions they
  declined to guess at — `overrides.csv` in `SIGNATURE_INPUTS`, the two concordance tables in
  `DERIVED_FILES` — were already resolved that way, the first of them by a test that reads the
  compiler's own `_INPUT_FILES` rather than a list of ours. What they are still waiting on is a
  release, which is S20.
- **S20** is the sequencing, and it is the reason that release is now a roadmap item rather than an
  assumption. 0.25.0's base dependency is `just-dna-format>=0.7.0`, so publishing this package before
  the instances are deployed arms the same `409` from our own side, with no consumer having chosen
  anything: **deploy both boxes on format 0.7, then publish.** They asked whether a format *ceiling*
  belongs in our dependencies and we argued against it — a floor states our own code's requirements
  and is true whatever anyone deployed, while a ceiling would state a third party's release schedule,
  and it never protects independently of the floor it travels with. The argument is in the roadmap
  because it will be proposed again.
- **S21** is a correction to our own roadmap. The 0.24 note said the filename → row-model map needed
  to name a rejected column's release was private (`compiler._TABLE_KINDS`) and asked upstream for a
  way around it; `hints.model_for` is public and is that map, and upstream's S81 was answered by RM146
  months before we re-read our own bullet. What survives is smaller and different: the map is
  compiler-tier, so the surface degrades on a thin client; it cannot run on the server, which holds
  the *older* models by definition; and it cannot read the finding, because errors are `list[str]` and
  recovering the column from the sentence is the matching the advisory exists not to do. The legal
  shape is a client-side enumeration of the whole version gap, written out in the roadmap, and it is
  scheduled after the S20 deployment because the advisory is a patch-grain surface that the pair which
  motivated it never reaches.

- **S22** is the same lesson at the dependency instead of the roadmap. `expression_effects.csv`
  (RM194/RM200) is a compiler fact table this tree did not carry, so a server-side rebuild would drop
  it. It is now in `FACT_CSVS`, which folds it into `DERIVED_FILES` and `RECOGNIZED_SPEC_FILES` by
  derivation — one name, because those two are computed rather than kept.

  **The detector was never missing.** `test_fact_tables_match_the_compiler` asserts set *equality*
  against `_FACT_TABLES`, which is stronger than the subset check the report proposed. It was green
  because this branch imported wheels built on 9 September, four upstream rounds before the table
  existed: `ARTIFACT_PARQUETS` was genuinely 22 here. Rebuilding the sibling's wheels took it to 23
  and the assertion went red at once, with `expression_effects.csv` as the single difference. **A
  tie-back test is only as current as the artifact it ties back to**, and it cannot say that about
  itself — a green equality means *these two agree*, never *these two are both current*.

  The bump is also what makes the entry honest rather than tidy: adding the name beforehand was tried
  and reverted, because a table the pinned compiler does not read is one nothing produces and nothing
  can drop, so the roster edit would have advertised a file that could not exist while preventing
  nothing.

The general one, and it is why the roadmap edits are the deliverable here: **a blocker recorded in a
roadmap is a claim with a date on it, and nothing re-checks it.** Two of these three items exist
because a consumer read something we wrote, went and looked, and found it had stopped being true —
once about a file list, once about what upstream had shipped.

**The triage scripts lost half of S19 on the way to the history file, and that is fixed rather than
worked around.** `.claude/triage-state.py` and `.claude/triage-archive.py` found a section's span with
`^#{1,2} ` and knew nothing about code fences, so the `# ['clin_sig_authority_calls.csv', …]` output
comment inside S19's own snippet ended the section there: 55 of 112 lines archived, the rest orphaned
in the live inbox, and every fingerprint verified intact because both halves hashed the same truncated
span. Upstream's S62 is the same failure already spent. `fence_mask` / `boundary_at` mask fenced lines
out of every boundary test in both scripts; S19 re-stamped `fdf6d180940a` → `68d1c403938d` over prose
nobody touched, and all 18 previously archived items stayed `current`, which is the check that the fix
disturbs nothing else. The standing advice in `CLAUDE.md` — do not write a flush-left `#` in a fenced
block — is demoted from *the thing preventing data loss* to ordinary writing guidance, because it was
never something we could ask of a report already filed. Owed to the gist, which holds the same bug.

## [0.24.0] — 2026-09-11 (tagged retrospectively at the 0.7 cut; never published to an index)

**Client surface: unchanged.** No `RegistryClient` method *moved*. One was added —
`set_short_description` — and one route with it, `PATCH /modules/{ns}/{name}/short-description`; a
new method breaks nobody, which is what that word means here. Three response models grew fields:
`ValidationReport` (`carried`, `warnings_summary`), `ModuleDetail` (`clin_sig_concordance`,
`authority_precedence`) and `ModuleCard` (`short_description`).

**Read this line before planning against the release.** `just-dna-format` 0.7.0 is **bumped upstream
and not cut**: all three of their `pyproject.toml` files read `0.7.0` and their tags stop at `v0.6.6`,
so nothing here is installable from an index yet. This branch was developed against the wheels in
their `dist/`, which were built one commit before their AlphaGenome work landed — so the snapshot we
adopted against carries no `variant_impact_agreement` in `VALID_VERIFICATION_CHECKS` (RM193), which is
harmless here for exactly one reason: nothing in this repo validates a check name against a copy of
that vocabulary. **`uv.lock` is deliberately not regenerated**, because a lock resolving 0.7.0 out of a
sibling checkout's `dist/` is machine-specific and would pin a pre-cut snapshot for everyone. So
`uv sync` on this branch fails on the floor until 0.7.0 is published, which is the honest state and the
loud one; relock at the cut. *Answered, in the tree, cut and installable are four different states* —
upstream's rule, and it applies to this entry.

**Settled on 2026-09-12, and both halves of the paragraph above moved.** Upstream cut 0.7.0 to PyPI,
so the relock happened in 0.25.0 and this entry's "not installable from an index" is history rather
than a warning. The `variant_impact_agreement` caveat is also retired: the published 0.7.0 carries it
(`VALID_VERIFICATION_CHECKS` holds 26 members, RM193 among them), because the `dist/` wheels were
rebuilt from post-AlphaGenome upstream before the upload — and those rebuilt wheels hash equal to what
PyPI now serves. The reason the caveat was harmless is the part worth keeping, since it is a rule and
not a fact about one snapshot: nothing in this repo validates a check name against its own copy of
that vocabulary. The tag on this version is a marker for where the work landed; nothing was ever
built or published from it.

### The overlay, and the one item with a deadline

Format 0.7 adds **`overrides.csv`** (RM124): one authored row per correction a curator is making to a
*derived* value, with `reason` required, which is what makes it a record rather than a knob. It is
recognized here, and upstream called that the one item in the release with a deadline. The reason is
worse than for an ordinary table — an overlay row is the author's recorded judgement that a derived
value is wrong, so a re-publish that dropped it would silently restore the value they rejected while
the module went on compiling green. That is the `licensing.csv` loss of 0.16.2 with the evidence
removed instead of the data.

It is also the first file to join `SIGNATURE_INPUTS` since that tuple was written: the compiler hashes
it by its **value cells only** (S87/RM180 excludes `reason`/`decided_by`/`decided_at`), so changing what
the overlay *does* moves the module's content identity while rewording the justification does not. Both
halves are asserted by a test that drives a real publish, because a signature is this service's one
permanent global claim on a `409 duplicate_content` slot and only a purge frees one.

`clin_sig_concordance.csv` and `clin_sig_authority_calls.csv` join the recognized set beside it. They
are derived, so a drop is recoverable by re-running `enrich` — but the shrinkage is invisible from
outside, because a record that was never carried and a module with nothing contested render identically.

### `warm-caches` knew about six lanes and the enricher had fourteen

`caches.CACHE_LANES` (RM176) is upstream's registry of every snapshot lane, carrying its three stages,
its `env_var`, its licence terms and — for each stage it lacks — the **reason** as a field. Ours had
drifted by eight lanes, and the drift was silent in the worst way: `acmg` had a setting here and a pass
here read it, and the one command an operator runs to provision this box never mentioned it. A
deployment could run `warm-caches --apply`, see everything green, and still have the ACMG check falling
back to a live page — which served SF **v3.2** while the current list is v3.3.

- Every lane is reported, tagged with the group that reads it here or `[not read here]`, and
  provisioned through `prepare_caches`: **the route is a property of the lane, never a flag.** A
  published lane is pulled, an unpublished one is built, and the ones that are neither say why in
  their own recorded words. `cache pull` stopped at the first kind, which is how a deployment came to
  run with buildable caches permanently absent and the checks reading them skipping themselves.
- `--checks` provisions the ACMG list; `--lane`, `--all`, `--source` and `--pin` reach the lanes no
  pass here reads, because the same box often runs authoring commands.
- `ready` is tri-state, and the middle arm is the point: a lane needing a workbook only the operator
  holds has **not** failed, and counting it as a failure would make the exit code useless.
- `export_lane_locations` publishes the configured paths into the lane variables the enricher
  provisions by, or a pull lands where the running server never looks — a green pull followed by a
  boot warning about the same lane.

### The version comparison was standing in for a measurement

`release_records.needs_recompile` (RM126/RM127 — our own S62) is adopted as the third witness in
`registry upgrade`, beside the version gap and 0.21's output probes. It answers per **interval** what
the probes answer per **field**, and it reaches the parquet bytes no local probe can.

- **Only a declared `correction` acts.** Upstream separates `correction` (what we published was wrong)
  from `addition` (it was absent) because a differ cannot, and a registry must route them differently:
  re-publishing to repair is what a re-baseline is for, re-publishing to gain an optional field mints an
  immutable PATCH for nothing. Acting on the `parquet_bytes` axis alone would re-baseline the catalog on
  every dependency bump — 10 of 16 reference modules move `artifact.digest` across a pure *patch*
  interval. This reaches the case 0.20 had to answer with `--force`: RM121's correction to `stats.genes`,
  the field this catalog's gene index is built from, shipped in a patch.
- **The record can also withhold.** A contract-scale version gap over an interval the record covers with
  every driving axis measured `False` moved nothing, so re-publishing would reproduce the stored bytes.
  That is the retirement: the version comparison stops being a parallel derivation and becomes the
  fallback for every artifact compiled before the first release that has a record.
- **`compilation.dropped_rows`** closes the S65 residue in the false-drift guard, and reaches a case the
  `variant_count` comparison never could — a drop inside a *kind* table moves no published counter at
  all. Only a non-empty value is evidence: the field has a default, so a pre-0.7 manifest parses as `{}`
  exactly like a 0.7 compile that dropped nothing.
- The upgrade's immutable changelog entry now names what it repaired.

Filed back as **S90**: a `DeclaredChange` says what a release did and not which artifacts it did it to,
so a sweep spends a permanent PATCH on every module to repair a value most of them never carried. We
ship it that way on purpose — the false positives are bounded at one per module ever, because the
successor's interval is the self-interval — rather than guessing applicability from a target's spelling.

### The dry run graded strictly before it enriched

RM141 makes `validate --strict` refuse what `compile --strict` refuses on a partial resolution table.
Applied to the *pre-enrichment* tree it inverted `/check`: an rsID-authored module has no positions
until the enricher supplies them, so `/check?strict=true` returned `invalid_spec` with
`enrichment: null` — for the commonest module shape there is, at the endpoint whose whole contract is
to report. `publish_version` never had the bug; its own pre-pass is modeless with the reason written
beside it. The gate is modeless now and the grading happens over the enriched tree, which is the state
`compile_module` meets. `would_publish_module_level` is carried from the modeless gate, which is the
field's own definition: strictness changes severity only, so a strict-only error is a per-row judgement
belonging to the tier `enrichment` reports on.

### Rendered

- **`clin_sig_concordance`** (RM130) on the module page, with `opposed_count` and `unchecked_count`
  beside `row_count` and never `row_count` alone: a bare count reads as confidence, while the two
  splits say whether the disagreement matters and whether the check ran. Absent and empty stay apart.
- **`authority_precedence`** (RM134) verbatim, computed with nowhere. The first entry is not a winner;
  resolving a split needs a weighting model the format does not have.
- **`carried` and `warnings_summary`** (RM131) on `/validate` and `/check`, and in both renderers — the
  CLI greys a carried finding, the console renders it as info. By set membership, never by matching
  prose. They describe the compiler's own channel and not the notes this server adds about an upload,
  because a digest that looks complete and is short is one a reader trusts and is wrong about.

### The subtitle a card shows, held beside the module instead of inside it

`short_description` (RM133) is the last of the release's registry items and the only one that adds a
write path: `PATCH /modules/{ns}/{name}/short-description`, publish rights on the namespace,
`registry-client set-short-description`.

**Module-level, where the readme and the logo are per version**, because those describe an artifact
and this describes the module a search finds — a subtitle that differed by version would be a card
whose text changed when a patch was published.

**And out of the module's identity entirely, which is the whole reason it is a registry field rather
than a spec key.** `module.description` remains the authored subtitle and a module with no override
shows it unchanged; the override lives beside the module, so amending it leaves `module_spec.yaml`'s
bytes and therefore `manifest.inputs`, `content_signature` and the global `409 duplicate_content`
claim untouched. On a registry where a published version is immutable and a spent version number is
spent permanently, rewording a subtitle must not cost one. A test reads the digest and the signature
either side of an amend and asserts they did not move.

`null` clears the override and `""` sets a deliberately blank one — two states, kept apart by a
nullable column, a `??` in the renderer and a `--clear` flag rather than a spelling of the empty
string. An authored `short_description:` in `module_spec.yaml` is dropped with a note, the way every
other registry-owned key is: adopting it would put the subtitle inside `content_signature`, which is
exactly the coupling the field exists to avoid.

### What moved that nothing here had to change

- **`artifact.digest` no longer reproduces across two compiles of one spec** wherever a concordance
  record is produced. Measured, and the cause is named rather than guessed at: the record carries a
  `checked_at` stamped to the second, so two enrichments that straddle a second write different
  bytes — the same shape as `sources.csv`'s `fetched_at`, and the digest doing its job rather than an
  upstream defect. `content_signature` held and every other parquet was byte-identical. That is the digest naming bytes
  and the signature naming data, and two tests that had been asking the digest a question only the
  signature answers were corrected. Anything holding stored digests should re-pin at this boundary.
- **`reverse_module` now writes a `version:` key** into `module_spec.yaml` (RM103). Nothing here calls
  it, so this is recorded rather than adopted.
- **`gene_validity.classifications` narrowed** to the current rows (RM108) and
  `gene_metrics.constraint_flags` was corrected (RM110). This catalog renders neither, so both arrive
  as facts about recompiled manifests rather than as work.

## [0.23.0] — 2026-09-02

**Client surface: unchanged.** No `RegistryClient` method moved or was added; the API gained no
route. One command was added to `registry-client` (`ui`), which breaks nobody.

### A page of its own, twenty-two releases in

The registry has been a REST service with `curl`, `/docs` and two CLIs as its whole surface, by
design — the webui's Store is where people *install* modules. What that left uncovered is the
publisher's and operator's questions: did my rehearsal land on the polygon, what did `/check`
actually say, which version is yanked, does this licensing ledger allow commercial use. 0.23 adds
the **console**: one HTML shell, one stylesheet and a TypeScript program bundled into one script,
no framework and no runtime dependency, over the same API. The sources live in `console/` at the
repo root and the bundle is committed, so Python, the wheel and a deployment need no Node; a test
proves the bundle is built from the sources wherever Node is present, and another holds
`console/src/types.ts` equal, field for field, to `models/api.py`. [docs/UI.md](UI.md) is the
reference.

- **`/ui/` on every server** (`/` and `/ui` redirect there), off with `REGISTRY_UI_ENABLED=false`.
  Nothing it serves enters `/openapi.json` — a page is not a route, `/docs` being the precedent —
  so the SDK parity guard is unaffected and `API-REFERENCE.md` gains no section.
- **`registry-client ui --url …`** serves the same page from the client-only install and proxies
  `/api`, `/health` and `/docs` to any registry: the server sets no CORS policy, on purpose, so a
  local page needs something in between. The proxy forwards a whitelist of headers rather than
  everything, streams bodies (a tarball never sits in memory), and with `--token` adds the bearer
  only to requests that carry none, so the key never enters the browser. That makes the socket as
  powerful as the key: it binds to loopback, and pairing a token with another host needs
  `--expose-token` said explicitly.
- **What it renders**: the catalog with server-defined group tabs (descriptions included, so `all`
  reads differently on the polygon — S17), search and facet filters; a module's readme, versions,
  trust and licensing, files with their digests, the manifest as a tree, reviews; signed in, the
  yank/changelog/readme/logo amends, starring, reviewing, namespace onboarding with the
  `requires_allow_test_data` pre-flight, proof-of-work registration in a Web Worker; the
  `/validate` and `/check` dry runs with **both wire forms** (a picked directory as loose parts,
  or one archive) and their reports in full; publish and import, confirmed before a production
  publish. The instance badge — **PRODUCTION** or **POLYGON · test**, from `/health` — is the first
  thing in the header, for the reason S3 gave: a rehearsal that cannot see which instance answered
  cannot prove it is not about to spend a version number on production.
- **Two of this repo's rules restated for a page, each pinned by a test.** Server text is escaped
  before it is rendered (readmes, changelogs, review notes and display names are publisher content;
  the markdown renderer passes no HTML through and links only to `http(s)`). And every count in the
  check report is rendered beside the sibling that says whether it was measured — `unreachable`,
  `unreachable_rsids`, `clin_sig_not_checked`, `gene_loci_not_checked`, `quotes_unchecked`,
  `titles_as_quotes`, `skipped_offline`, `skipped_reason`, `format_version`, `format_advisory` —
  because the terminal renderer once printed `✓ would publish` over an outage, and a page is a
  renderer too.
- **The page ↔ API contract is a test**, the SDK parity idea one consumer over: every path the
  script fetches lives in one `ROUTES` table, each template is checked against `app.openapi()` in
  both modes, and an `/api/v1/…` literal anywhere else in the file fails the suite. A path the page
  fetches that the server does not serve is a panel that says "nothing here" forever, which is the
  failure that looks most like working.
- **Delete controls render only when the host said `mode: test`.** Consistent with *never gate the
  client on the mode*: the page asks `/health` first, which is what that rule asks of a client.

What it is not: not the Store (installing stays the webui's), not an admin panel (keys, moderation,
backups and purges stay `registry` CLI commands with a shell and a mode flag), and not a facet
service — filters are free text with suggestions drawn from the loaded page, and a facet-values
route, the obvious next request, should arrive as an API route with a client method.

## [0.22.0] — 2026-08-31

**Client surface: unchanged.** No method signature moved and no method was added. `ValidationReport`
gains two fields, which a `v1` client that ignores them keeps working against; the client already
sent the request header this release starts reading.

### A refusal an author could not date (S18)

`just-module-creator` took a single-variant module green through every local gate — `validate`,
`enrich`, `compile`, all strict — and then `registry_check` against both live instances came back:

```
valid: false — studies.csv line 2 [curator]: Extra inputs are not permitted
```

`StudyRow.curator` is a real column, added upstream in format **0.6.5** (RM120). The instances they
reached validate at **0.6.1**, every spec row model is `extra="forbid"`, and pydantic's sentence for
an unknown column is the sentence for a **typo**. So the module was one column from publishable, the
column was one our own authoring guidance tells authors to fill, and the only remedy visible from
the error was to go looking for a misspelling that was not there.

**Reproduced, and the sharp half is that the two causes are indistinguishable.** Against the real
validator at 0.6.6, `curator` passes and `curatr` returns `studies.csv line 2 [curatr]: Extra inputs
are not permitted` — the same line, differing only in the column name. A server *cannot* tell a
future column from a slip by reading its own error, so this release does not try. It reports the one
thing it knows for certain: which format it graded against, and whether the caller's is newer.

- **`format_version`** — on every `ValidationReport`, unconditionally, valid runs included. A
  `curl` caller has no response header in front of them, and a refusal nobody can date is a refusal
  nobody can act on.
- **`format_advisory`** — a sentence, present when the caller advertised a *newer* `just-dna-format`
  than the instance holds **within the same minor**. Derived from the two version strings and
  nothing else: it never reads the findings beside it, which is asserted as a signature test rather
  than left as a comment, because matching on pydantic's wording is precisely the mistake this
  codebase has a standing rule against.
- **It rides on the `422 invalid_spec` body too**, from `publish` and `/versions/import`, keyed on
  the error *code*. `/check` is where S18 was met; publish is where it costs a whole re-upload.
- **`registry-client validate` and `check` print it** as a yellow `!` line above the verdict. A
  report field that reaches only the JSON is how this service once rendered an outage as
  `✓ would publish`, and the two renderers share `_echo_findings` for exactly this reason.

**The server now reads `X-Format-Version` off the request.** The client has sent it on every request
since 0.7.1 and the server has answered with its own on every response, but nothing ever read the
request side — so the pair was knowable only from the client's end, which is the end that could not
act on it.

### The handshake was right, and its docstring was the defect

`contract_compatible` passes a 0.6.6 client against a 0.6.1 server, and **that is correct**: within a
`0.x` minor the parquet contract and `artifact.digest` really do hold, and narrowing it to patch
grain would refuse every pair we actually run. What it never certified — and never said it did not —
is the **authored row schema**, which tightens at patch grain under `extra="forbid"`. The consumer
read the handshake as covering the whole exchange, wrote that reading into their own workspace docs,
and found out at a publish. So the docstrings on `contract_compatible` and `compatibility_error` now
state the scope, and `schema_gap_advisory` carries the residue as advice rather than as a refusal.

Note the grain: the consumer's own wording says "newer than the server's format minor", and a
**minor** gap is already fatal — `compatibility_error` refuses that pair outright. The gap that
certifies and then fails is a **patch**.

### What this does not fix, and the part that is not code

Naming the introducing release — *`curator` is a 0.6.5 field* — needs a field-to-release map this
service does not hold and must not hand-keep. Upstream shipped `just_dna_format.release_records` in
format **0.7** (RM126), which records what a release changed about compiled **output**; reading its
`parquet_schema` additions as a roster of when authored columns became legal would be the same
category error as using `artifact.digest` to ask "same module?". Filed upstream as **S81**, and the
input-side answer arrives here with the format 0.7 adoption, which is a lockstep cut of its own.

**The consumer's incident is a deployment, not a defect.** Both live instances answer
`{"registry": "0.18.2", "format": "0.6.1"}` — three minors of this service behind, and 0.20.0 already
pins all three tiers at 0.6.6. Their module publishes unchanged on any deployment running 0.20+;
their decision to keep the column and stop was right, and stripping it would have been the one
action that moves the module's `content_signature`.

## [0.21.1] — 2026-08-22

**Client surface: unchanged.** No method signature moved. Two behaviours a client sees change **on a
`mode=test` deployment only**: the default listing and `?q=` answer for the whole catalog, and
`GET /modules/groups` describes `all` differently there. Production is untouched, so a `v1` client
against production cannot tell this release happened.

### The polygon could not show an author their own rehearsal

`just-module-creator` published into `test-sheep` on the polygon, searched for it, and got `total: 0`
from every read path an author has — the default listing, `group=all`, and free-text search — on an
instance whose `/health` counted 17 modules (**S17**). Two independent unattended runs concluded the
publish had failed, which is the correct inference from what they could see and is wrong.

Nothing was broken. `groups.group_filters` hides test/sandbox namespaces from every tab except
`test`, exactly as designed in 0.8.0 and documented since. The defect is that the rule was
**instance-blind**: it is a single-catalog UI assumption ("a sandbox space is noise in the default
tab") applied to a two-instance world, and on the box where the sandbox spaces are the *entire*
catalog it hides everything. The service already reads `settings.is_test_instance` at the publish
gate, in the CLI, at the delete router's mount and in the test-data check; the listing was the one
place that never asked. So `group_filters` now asks, and on the polygon there is no exclusion.

`group=test` is deliberately **not** special-cased alongside it. It still means "the test/sandbox
spaces" on both instances — which on the polygon is usually everything — so a client that names the
tab gets the same answer wherever it points. What differs is only the default.

**`GET /modules/groups` moved with it.** The keys and their order are identical on both modes, but
`all`'s description said "test/sandbox spaces excluded", which on the polygon would now be a label
contradicting the list underneath it. A UI that renders the description it is served stays honest;
one with the string baked in does not, which is why the fix is server-side.

**`RegistryClient.catalog_stats()` is repaired without changing.** It aggregates by paging the
default listing, so on the polygon every total it returned was zero. It had no way to notice it was
being filtered — which is exactly the argument for fixing the server rather than the caller. Its
docstring now says so, and names `group="test"` as the workaround against an older test instance.

### The premise under `/health`'s catalog counts was false on one instance

`Repository.catalog_counts` justifies publishing four counts on an unauthenticated endpoint on the
grounds that they are *"only facts a reader could already enumerate through `GET /modules`"* — S4's
reply said the same. On the polygon that was untrue: `/health` was the **only** route reporting the
instance was non-empty. The counts stay (they were the one thing telling an author the publish had
landed) and the listing is what changed, but the docstring now records that the enumerability claim
is what licenses them, and to re-check it whenever a listing filter becomes instance-dependent again.

Answered: **S17**, moved to
[CONSUMER_SUGGESTIONS_HISTORY.md](CONSUMER_SUGGESTIONS_HISTORY.md).

## [0.21.0] — 2026-08-21

**Client surface: unchanged.** No route, no response field, no `RegistryClient` signature —
`VersionUpgradePlan` is internal and never API-serialized. Minor because `registry upgrade --apply`
now acts on versions it previously skipped: the release table's *"an existing `registry` invocation
doing more or different work by default, while still succeeding"*, which is 0.18.0's precedent exactly.

### The third axis, measured

Two questions were already answered, and both answered *correctly* while a defect sat in the catalog:
`revalidate` asks whether the stored spec is still legal (`ok` — nothing is wrong with those specs) and
`ContractGap` asks whether the compiler is contract-incompatible (`patch` — the parquet shape did not
move). Neither is the question upstream RM121 raised, which is **would recompiling produce a different
manifest?**

`services/rebuild.py` answers it without a compile. For a manifest field that is a pure function of the
authored rows, the current answer can be recomputed from stored inputs using `compiler.spec_tables`
(RM116) and `compiler.module_stats` (RM121) — both public since 0.6, neither needs enrichment, parquet
or network. `VersionUpgradePlan.files` already holds the prepared inputs, so the probe costs a temp dir
and a CSV parse. One field pair is probed, `stats.genes`/`stats.gene_count`, because it is the one a
compiler patch actually moved; the others each carry a compile-side adjustment this recomputation
cannot see, and probing them would manufacture drift on modules that are current.

`RebuildVerdict` is **tri-state** — `yes` / `no` / `cannot_say`, never a bool, because the two histories
behind a `False` are *checked and current* and *nothing could check*. `cannot_say` names what it could
not see rather than returning an empty list.

### A measured gap acts without `--force`, and the reason is a delegation argument

`--dry-run` against `--apply` is already this command's look-versus-act discriminator. `--force` exists
to act **despite** the detector — to override what it concluded, and to remedy an overlook. Requiring
`--force` for a gap the software has just measured asks an operator to confirm something the software
already knows, which is the same misplacement 0.18.0 named one axis over: *the tool could not see a gap
it had everything it needed to compute, and the fix belonged in the tool.* `--force` keeps its meaning
exactly, and is still the only way to act on `artifact.digest` and `compilation.warnings`.

**This does not make 0.20's `--force` a mistake.** With nothing able to measure the drift, it was the
only thing between an operator and a dead end — which is what a fallback is for. What 0.21 changes is
that the dead end is gone, so the lever goes back to being an exception handler. The rule worth
carrying: **a fallback being exercised routinely is a signal the detector is missing something**, which
is a different finding from 0.17 step 2, where `--force` was the documented normal path *because the
detector was broken*.

### The anomaly branch is what keeps it convergent

Drift measured against the **identical** compiler cannot be repaired by recompiling — the recompile
derives the same value again — so acting would mint a fresh PATCH every sweep, the precise failure the
patch rule exists to prevent, re-entering through a different door. Those versions are reported in red
and never acted on. This also bounds every false positive to **one** wasted PATCH per module ever,
because the successor is always `gap=none`.

It is reachable, not theoretical: `validate_spec` computes `stats` over the full row set
(`compiler.py:3822`) while `compile_module` re-derives them over the survivors **only when the
symbolic-allele drop removed something** (`compiler.py:4131`). A disagreeing `variant_count` is the
structural signal that a drop happened, and it downgrades the comparison to `cannot_say` rather than
reporting drift — cheaper and far more durable than reading warning prose, which upstream is free to
reword. The residue is a drop inside a *kind* table, which moves no counter a published manifest
carries; that is upstream hint 4 below.

### S62 was answered while this was being built, and the reply changed the code

**Accepted, filed as RM126 (the surface) and RM127 (the release class that sizes it, which blocks the
first).** Nothing ships upstream yet, and their reply widened the case rather than narrowing it. They
compiled all sixteen `reference_examples/` under `v0.6.1` and again under `0.6.6` — a pure patch
interval, spec inputs byte-identical — and measured **16 of 16** changing at least one published
manifest field, **10 of 16** moving `artifact.digest` (RM120's new `curator` column grew
`studies.parquet` by 257 bytes apiece), and **0 of 16** moving `content_signature`. So the parquet
schema *does* move across a patch interval, every rule we have is sound, and the composition was still
blind. That is written into `UNPROBED_SURFACES` as the reason a digest comparison cannot stand in for
this axis.

**Two corrections to our own S62, carried rather than edited away.** RM106 is **not** an instance: their
release table sizes a warning or a count as patch-level legibility work, so `compilation.warnings` was
never promised stable across a patch and 0.20.1's changelog and test docstring claimed otherwise. The
correction is worth keeping because it is the case *for* separating the axes — warning text is
patch-legal and a corrected derivation is not, so one "did the output change" bit would have been
useless here. And `version.contract_compatible` is **ours**, in `just_dna_registry/version.py`; S62
attributed it to them, and a symbol nobody can grep for is exactly what survives in a record for years.

**One instruction taken literally.** Their sweep is an offline compile, so it says nothing about
enricher-written output; they asked that those be treated as *unmeasured rather than unchanged*.
`literature.quotes_unchecked` (RM119) moved on three of the sixteen and is a published manifest field we
cannot recompute — it derives from a sidecar, not from authored rows — so the enricher-written blocks
are now named in `UNPROBED_SURFACES` rather than quietly assumed current.

### Fed back to upstream as S65

S62 was answered and archived the same day, so the follow-up is a new item. Five implementation hints,
all earned by building this rather than by predicting it. The load-bearing
one: **recomputability splits their planned API in half.** A per-release hints table is only needed for
what a consumer *cannot* recompute, so publishing a roster of which manifest fields are pure functions
of authored rows **shrinks** the surface they are planning. Also: convergence is a hard requirement on
any acts-by-default trigger (their interval-keyed shape gets it free, and that is load-bearing rather
than incidental); the pre-drop/post-drop asymmetry is the exact boundary that roster must draw; a
`compilation.dropped_rows` counter would close the residue; and a hint that still needs a human to read
a changelog and pass an override has relocated the work rather than removed it.

**Retirement path, by construction.** `_DRIFT_PROBES` is the seam: when S62 lands, an upstream source
attaches beside it (it answers per *interval*, not per field-value), and any probe whose field the hint
covers retires by deletion from that tuple. Keeping one afterwards is a legitimate hedge rather than an
oversight — a recomputation checks the artifact in front of us, a hint states what a release did in
general.

### S16 answered — accepted, tracked, no code this release

`just-module-creator` filed the card subtitle: `ModuleCard.description` is unbounded, and the `Display`
block is out of `artifact.digest` and `content_signature` yet unamendable, because it arrives inside
`module_spec.yaml` and that file is a `manifest.inputs` member. Both halves are accepted and both are in
[ROADMAP.md](ROADMAP.md); neither ships here, and the reasons are gates rather than effort.

The endpoint half (`amend_display`) waits on upstream **S64**, which the reporter filed as the
prerequisite — and it is **conditional**, not deferred: S64 offers format two exits, and if they justify
the binding rather than split it, that entry closes as will-not-build. The card half (prefer a bounded
`short_description`, fall back to `description`) waits only on the field existing, which is the weaker
condition, so the two are tracked separately.

**Two shortcuts rejected on the record.** An interim length warning from `/validate` would invent the
number the schema is being asked to own — the sidecar-map lesson — and format's own `max_length` will
surface through `/validate` for free once it lands. A registry-owned display override carried like
`manifest.readme` would need nothing from format and was the tempting one; it pre-empts S64 in both
directions, and it would make a downloaded spec stop reproducing the card it came from.


## [0.20.1] — 2026-08-21

**Client surface: unchanged.** No route, no response field, no `RegistryClient` signature. A patch:
`registry upgrade` prints one more line and takes no new action.

### The sweep stopped reporting a decision as a silence

`upgrade` scores each published version's `compilation.compiler_version` against the installed
compiler and acts only on a **contract** gap. A **patch** difference deliberately does not act — acting
would mint an immutable PATCH per module every time a dependency moved, and the next upstream patch
would start the sweep over. That rule is unchanged and still right.

What was wrong was the report. A patch-different version was skipped with a bare `continue`, so a
whole-catalog dry run printed `0 version(s) would upgrade` and said nothing about the versions it had
just decided not to act on — *nothing to do* and *something this comparison cannot see* rendered
identically. That is the empty-list trap this codebase names everywhere else, arriving at the one
command an operator runs to find out whether a re-baseline is owed. `unknown` has been counted and
named since 0.18.0 for exactly this reason; `patch` now is too, with the versions listed and the reason
stated.

**It is not a cosmetic distinction, which is why this is worth a release.** 0.20.0 adopted compiler
0.6.6, whose RM121 changed `manifest.stats.genes` — the published field this catalog's gene index is
built from — and whose RM106 changed a published warning count. Both arrived in a *patch*. So the
premise the patch rule rests on ("a compiler patch changes nothing about compiled output") is no longer
reliable, while the rule itself remains the only sane default.

### Filed upstream as S62 rather than worked around here

The missing fact is *what a release changes about compiled output*, per interval — and only the
compiler can state it cheaply. We can already compute it exactly, by enriching into a scratch dir and
recompiling, but that is the operation we are trying to decide whether to run. The upstream ask is a
machine-readable, offline-queryable `rebuild_hints(compiled_under, current)` with three properties: an
explicit `unknown_interval` (never an empty result standing in for *nothing changed*), `content_signature`
on its own axis (a signature here is a permanent global `409 duplicate_content` claim), and a guard that
derives the declaration from a diff of the reference examples rather than from an author's recollection.
Deliberately **not** asking for a `should_rebuild` verdict: the same fact costs a free cache rebuild in
one consumer and an immutable version number here, so the decision stays ours.

**Rejected on the way**: teaching the detector that `0.6.6` specifically is worth acting on. That is
dating a stored artifact by a landmark, which is the defect 0.18.0 removed, and a hardcoded list of
interesting versions is that defect with more entries. The shape recorded for whoever builds our half is
a **defect predicate** — does a stored version's gene-bearing tables carry a gene its `stats.genes` does
not? — because unlike the 0.6.3 re-draft case the evidence is carriable: `revalidate` already rebuilds a
spec dir from stored inputs.

## [0.20.0] — 2026-08-21

**Client surface: unchanged.** No `RegistryClient` method signature moves and no route is added. One
new **response** field reaches `check()` callers without the wrapper being touched —
`enrichment.literature.titles_as_quotes` — so a `v1` client that ignores it keeps working. Minor rather
than patch because the field is additive contract, per the release table in
[CONSUMER_TRIAGE_LOOP.md](CONSUMER_TRIAGE_LOOP.md).

Adopts `just-dna-format`, `just-dna-compiler` and `just-dna-enricher` **0.6.6**, from `0.6.1 / 0.6.1 /
0.6.4`. Operator procedure in [UPGRADE.md](UPGRADE.md) § 0.20.

### The three tiers align again, and this time a partial cut was not available

0.18.x took three deliberate enricher-only floors and the reasoning behind each still stands. It stops
applying here: from upstream 0.6.5 the compiler and the enricher read format symbols that exist only at
that release (`base.merge_key`, `TableKey.fallback`, `compiler.spec_tables`, `Literature.quotes_unchecked`)
and upstream's inter-package floors are `>=0.6.6`, so the three no longer resolve apart. Checked rather
than assumed; 0.6.5 was tagged but never published, so every floor here is 0.6.6.

**The format floor is hard for a reason this file has not carried before: a new authored *column*.**
`StudyRow` inherits `AuthoredModel`, whose config is `extra="forbid"`, and 0.6.5 adds `StudyRow.curator`
(RM120) — who located this row's quote. Every tool writing a `studies.csv` may emit it from that release
on, and against 0.6.1 such a spec is not merely lossy, it is **refused**: `/validate` errors and publish
returns `422` on a module upstream calls valid. Strictness is what promotes an additive column to a
floor. The twin is worth knowing for being the opposite: `ProvenanceItem.outranks` (RM117) sits on a
plain `BaseModel`, so 0.6.1 discards it silently. Read a model's `extra` before assuming which you have.

### `?gene=` could not find a PGx module, and the field it reads was the reason (upstream RM121)

`manifest.stats.genes` was derived from `variants.csv` alone, and `db/repository.py` fills this
registry's gene side table from exactly that field. A module led by `haplotypes.csv`, `diplotypes.csv`,
`allele_function.csv` or `copynumbers.csv` therefore published `gene_count: 0, genes: []` however many
of its rows named a gene — measured upstream at 1,332 `CYP2C19` rows against an empty list — so the
modules a gene facet most obviously exists for were the ones it could not return. From 0.6.6 the
compiler unions the `gene` column over every authored gene-bearing kind, derived fact sidecars excluded.

**No code here changed to read it**, which is the shape worth noting: the defect was upstream, the
symptom was ours, and the repair arrives as a correct number in a field we were already indexing. The
test drives a real publish of a `haplotypes.csv`-only module and asserts through `?gene=` rather than
off the manifest — a count nobody joins on is not an index — and it was run against the old trio first,
where it fails.

**It reaches published versions only through an explicit `--force`.** A compiler patch is deliberately
not a gap (0.18.0), so `registry upgrade` finds nothing to do and every already-published table-only
module keeps its empty list. That is the detector working, not a bug in it — but it means the
re-baseline is a decision an operator makes, and it costs a PATCH per module. UPGRADE.md § 0.20 has the
commands. Saying this in the release rather than leaving it to be inferred is 0.18.2's lesson, at the
release where the sweep genuinely *would* fix something and still will not run itself.

### A quote that is the cited article's own title (upstream RM118, their S54)

`/check?literature=true` gains `titles_as_quotes`. A `provenance_quote` that repeats the article's
title appears in that article's fulltext by construction, so the grounding check **cannot** fail on it:
the pass returns `quotes_authored == quotes_found` with `quotes_unchecked: 0` and nothing about any
claim has been evidenced. Upstream measured 3,668 such quotes across four published modules.

This is this repo's standing rule — a value two opposite histories can produce needs a sibling saying
which — arriving at the one pass where the green number *was* the whole finding. And per the other half
of that rule, the field reaches the renderer: `registry-client check` prints a yellow line naming the
PMIDs, because the literature pass prints no summary of its own and a finding that lives only in JSON
reaches nobody. It never moves `would_publish`: a weak citation is the author's to fix, not grounds for
this server to refuse a publish.

Adopting it is what makes the **enricher** floor hard again where 0.6.4's was deliberately soft — the
attribute does not exist below 0.6.6, and reading it on 0.6.4 is an `AttributeError` inside a handler.
Worth noticing that the floor followed the adoption rather than forcing it.

### A tightening to know before deploying: duplicate licensing rows now refuse (upstream RM107)

Two rows under one `(source, layer)` pair compiled green through 0.6.5, even under `--strict`, with a
moved `source_signature` and the pair free to carry opposite `commercial_use` in the one file the
compile gate reads. From 0.6.6 both `validate_spec` and `compile_module` refuse it, naming the key. **A
publish that succeeded before can now be a `422`**, and a `--force` recompile of such a version will
fail on an already-published module — so `--dry-run` first. Swept `data/input/`'s 27 sample specs
before taking the floor: none carries one. The endpoints report it the way they report every other spec
error, so no status contract moves; what moved is upstream's judgement of what a licensing ledger may
say.

### What did not move, and why it is not an omission

Four of the six enricher fixes in 0.6.5/0.6.6 land on passes this service does not run, and they are
named in `pyproject.toml` beside the floor so the next reader does not re-derive it: **RM104** (the
gene-metrics re-run raising `UnboundLocalError` past the `except` written for that caller — a genuine
0.6.4 landmine, but `enrich()` runs no gene-metrics pass and neither does any leg of `/check`),
**RM109** (its fetch-suppression key), **RM105** (the enricher's own HuggingFace publisher dropping an
attested `logo.jpeg` — not the storage backend this service uses) and **RM125** (two `lookup_variant`
message strings, a surface with no caller here). **RM106** deduplicates the `faf95` arithmetic warning
that `validate_spec` and the compile side each published, so a client counting
`manifest.compilation.warnings` on a newly compiled module may see one fewer; the text is unchanged and
nothing here counted them.

`content_signature` does not move, so there is no `rederive-signatures` and no trust migration — the
same shape as the 0.17 adoption, for the same reason: `stats` is compile *output*, outside
`SIGNATURE_INPUTS`, and the format minor stays `0.6` so `version.contract_compatible` refuses nobody it
did not already refuse.

## [0.19.0] — 2026-08-20

**Client surface: unchanged.** No `RegistryClient` method signature moves and no route is added. Two
new **response** fields reach `versions()` callers without the wrapper being touched — `VersionSummary.
content_signature` and `resolution.signature`/`sources` on every copy — so a `v1` client that ignores
them keeps working. Minor rather than patch because the fields are additive contract, per the release
table in [CONSUMER_TRIAGE_LOOP.md](CONSUMER_TRIAGE_LOOP.md).

Answers **S14** and **S15**, both from `just-module-creator`, both found while building a tool that
compares two published versions of a module — the question the format tier says nothing owns.

### The version list can now answer what moved (S14)

It is the only cross-version endpoint, and through 0.18 it could not compare the versions it lists.
`resolution.signature` was `null` on every row while the *same* field was populated on the module card
and in each manifest, and there was no `content_signature` at all — so "did the authored data move
between 1.0.0 and 2.0.0" cost one manifest fetch per version from the endpoint that had already walked
those rows. Both are on the row now, and `resolution.sources` came with them.

**The stated reason for withholding them was false, which is what made this small.** `_resolution_from_row`
said the version list "must not reparse `manifest_json` N times" — while `_version_signed`, two
functions below and called from the same builder on the same rows, parsed the whole manifest on every
one of them to fill a single boolean. The parse was already paid for. `_version_summary` now parses
**once** and hands the result to both, so this release does strictly less work per row than 0.18 did:
no new column, no migration, no backfill. `content_signature` needed even less — `versions.content_hash`
has been an indexed column holding exactly that value since 0.11, and `SELECT *` was already carrying
it. Neither value is recomputed on read; both are what the publisher attested.

`sources` deserves its own line, because it was not merely absent — it was `[]`, this codebase's named
trap: one value meaning "no sources consulted" and "not projected" indistinguishably. Filling it
retires the ambiguity outright, which beats adding a sibling field to describe it.

**Declined, with the work shown: `resolution_subjects` is not going to pass a pre-0.6 `0` through.**
The reporter read the row's `null` against the manifest's `0` as the projection contradicting the
document. It is not: the era gate in `db/facets._counters` is applied once and shared, so the row and
the **card** both say `None` and only the raw manifest differs — which it must, since its job is to
report its own stored bytes. `resolution_subjects` is the only one of the five counters that is a
plain `int` defaulting to `0` upstream; projected raw, every 0.5-era version in the catalog would
report *nothing was resolved*, indistinguishable from a module where that is true. That is the vacuous
`fully_resolved` failure re-made inside the field added to close it, and 0.11.3 is where we last paid
for it. `resolution.signature` is deliberately **not** gated: nullable since 0.5, so absence is already
`None` with no default to mistake for a measurement.

### The upgrade changelog names what it moved, not what it might have (S15)

`_upgrade_changelog` hardcoded *"back-populated the 0.3 axes (direction/stat_significance/clin_sig)"*
while `_UPGRADED_COLUMNS` holds six names. On the reporter's module that sentence was wrong in both
directions at once: those three did not move — two were already authored, the third arrived empty —
and `state`, named nowhere, was rewritten on 990 of 990 rows. A changelog is the only human-readable
record of what a version changed, it is written by this service rather than by the publisher, and it
is immutable in practice once published.

Naming all six would trade one inaccuracy for another, since which of them move is a property of the
spec. So `plan_variants_upgrade` now measures the rewrite — `changed_cells` (column → rows actually
changed) and `added_columns` — and the sentence reads only what moved. `clin_sig` is reported as
*added* rather than *changed*, the distinction the old sentence could not draw: a column can arrive and
be empty on every row, changing the file's shape and no value. `registry upgrade --dry-run` prints the
same columns; it showed a bare row count before, so an operator could not preview any of this.

**Prospective only.** Changelogs already published keep their sentence. They are mutable metadata and
`PATCH …/versions/{v}` can amend one, but rewriting the human record of what happened is an operator's
decision about their own catalog, not a migration to run on everyone's behalf.

### The two items are one episode

S15 reports `2.0.0` silently reverting the `state` trim `1.0.1` applied, with nothing in either
changelog recording it. A `state` rewrite moves `content_signature` — measured — so with S14's field
on the row that chain reads `1.0.0: X`, `1.0.1: Y`, `2.0.0: X` in one list call, and the revert the
reporter had to download and parse both specs to see is on the wire.

And S15 is S13 one layer down: a sentence restating a fact stated authoritatively elsewhere, drifting
from it while reading as current. There a docstring against `manifest.derived`, here a changelog
against `_UPGRADED_COLUMNS`. Both fixes are the same move — derive it, do not restate it.

## [0.18.3] — 2026-08-20

**Client surface: unchanged.** No endpoint, no `RegistryClient` method, no signature. This release
changes a docstring and the tests behind it.

### A comment that outlived its own fix

`split_derived` in `client.py` closed with a paragraph saying the derived CSVs are stored server-side
but *"the manifest attests none of them, so a downloader only receives what
`artifact.files`/`inputs`/`logs` list"*, and pointed at an open filing upstream. That stopped being
true in **0.17**, when format 0.6 landed `manifest.derived` (upstream `S26`, answered by RM49) — and
forty lines below it in the same file, `download` had been reading `manifest.derived` and
`verify_manifest(check_derived=True)` ever since. Two sentences describing one mechanism, disagreeing,
in the file a client author reads *instead of* the reference. Reported as **S13** by
`just-module-creator`, who were writing author-facing guidance from it and correctly refused to
believe it.

Note where the staleness was and was not: [CLIENT.md](CLIENT.md) has said the right thing since 0.17,
names `S26`, and describes the hash-check. The reference doc was updated and the docstring beside the
code was not, which is the reporter's point rather than an aside — a stale *reference* is found by the
next person who reads the reference, and a stale docstring is found by nobody, because it reads as
current by construction. It carries no date and no version guard.

The paragraph is **replaced, not deleted**, as the reporter argued: it answers a question a reader
genuinely has at that point ("does the folder I am creating actually get anything in it?"), and the
current answer is a good one. It now says what lands there, that `manifest.derived` attests each name,
that `file_entries` skips absent files so a module with no sidecars gets no folder rather than an empty
one, and — a nuance the report did not have — that names are matched at the **root** only because
`normalize_spec` flattened them there before the compile. Upstream a `FileEntry.name` may carry
`derived/…` for a tree compiled elsewhere; such a module downloads straight into the folder and the
split is a no-op.

### The half nobody reported: nothing in the suite disagreed with the docstring

`test_download_split_layout` already published and downloaded with `include_inputs=True,
layout="split"` — and asserted only that the authored files and parquets were on disk. It said nothing
about `derived/`, so the end-to-end behaviour 0.17 shipped had no test, and two docstrings could go on
denying it against a green suite. `test_split_and_flatten_are_inverses` carried the same stale sentence
in its own docstring, where it was doing worse than describing: it was the stated *reason* the test
worked on a hand-built tree.

The download test now asserts the correspondence — every name in `manifest.derived` lands in `derived/`
and nothing is left at the root — against the manifest rather than a literal list, because what a
server-side compile writes is the enricher's business and only the correspondence is ours. Measured on
the real path, a publish of the SDK fixture spec attests `resolution.csv` and `verification.json`. The
inverses test keeps its hand-built tree and now says why: a real publish only produces the sidecars its
own enrichment produced, so covering all of `DERIVED_FILES` needs one built by hand.

This is not a test that would have caught the bug — the code was correct throughout, and only the prose
was wrong. It is a test that pins the behaviour the prose denied, so the next such claim contradicts
something green.

### Citing an inbox that empties on reply

Filed by the reporter as data rather than as an item, and adopted: a comment pointing at
`docs/CONSUMER_SUGGESTIONS.md` cannot ever come to *look* false, because an answered item is moved out
of that file by design. The citation outlives its subject and reads as a live limitation forever. A new
guard in `tests/test_client_sdk.py` requires any `CONSUMER_SUGGESTIONS` reference under `src/` to name
an `S<n>` alongside it, over a small window so wrapped prose still counts. It is deliberately not a ban
on naming the inbox: filing an item that is still open is a reasonable thing to record and it has no
history entry to point at yet. The id is what makes either state checkable by hand, so the id is what
is required. The guard demonstrably fires on the 0.18.2 text it was written for; `src/` has no
remaining offender.

### Two hazards in the triage loop itself

Both found by running it on S13 and recorded in
[CONSUMER_TRIAGE_LOOP.md](CONSUMER_TRIAGE_LOOP.md) §5; both are pattern-level rather than
repo-level, so the gist owes an update and the runbook header now says so rather than letting the
two copies drift silently.

`--backfill` stamps a fingerprint that can never match, if used on a reply written in the same pass:
with no marker present the ledger cannot tell where a multi-paragraph reply ends, so it hashes our
own prose as the reporter's. The marker then terminates the reply properly and every later run
disagrees with it. Write the marker by hand, carrying the value the ledger printed while the section
still read `new`.

And a document footer after the last section is archived as that section's prose — the inbox's own
`*One item is open: S13.*` followed S13 into the history file, under an item that is closed. The
archiver's fingerprint check reports the move clean because the footer sat inside the fingerprint on
both sides. It is the same shape as the known title-is-not-a-group failure, at the other end of the
file: a verifier that checks one property is silent while a different one breaks.

## [0.18.2] — 2026-08-19

**Client surface: unchanged.** No endpoint and no `RegistryClient` method moves. The lint sweep below
touches many files and none of their signatures.

**Adopts `just-dna-enricher` 0.6.4** — a fourth partial cut, `just-dna-format` and `just-dna-compiler`
stay at **0.6.1**, so `uv sync` installs `0.6.1 / 0.6.1 / 0.6.4`. **No sweep follows this release**:
nothing recompiles, no signature or digest moves, no revalidate step. An operator upgrades by
`uv sync` and stops. Also adopts `ruff` as the project linter and applies it.

### 0.6.4 is the first enricher floor here that is not hard, and the note says so

Every floor above it in `pyproject.toml` was forced by something concrete: a symbol that did not exist
(0.5.x), a subclass whose meaning changed (0.6.2), an argument that went from inert to live (0.6.3).
0.6.4 is none of those. It is one fix inside upstream's `clinvar_draft.py` adding one private helper,
in the ClinVar **drafter** — authoring-side code this service does not have and never calls. No public
symbol moves and no pass this server runs behaves differently; a deployment left on 0.6.3 loses
nothing.

It moves anyway, for assembly rather than function. The lock had already resolved 0.6.4 on its next
relock (the constraint was `>=0.6.3`), and this release's suite ran on exactly `0.6.1 / 0.6.1 / 0.6.4`
— so a floor left behind would permit a trio nobody tested while shipping a lock for one we did. The
distinction is recorded rather than flattened: a reader who treats every floor in that file as
load-bearing will not question the next one either.

### The part that matters: advice this project published was incomplete

[0.18.1](#0181--2026-08-19) relayed upstream's remediation for the 0.6.3 drafting fixes as *those
modules need a fresh upload from their publisher*. Upstream 0.6.4 (S45) is them measuring the half the
0.6.3 note explicitly did not claim to have measured, and the answer was worse than assumed. Our
sentence is not wrong so much as readable in the way that fails.

**The two 0.6.3 drafting fixes remediate differently.** S44 *skipped* rows, so a re-draft recovers them
exactly — a stale ClinPGx module of 18,691 rows re-drafts to 18,895 with 0 missing and 0 stale, which
is a fresh draft, and needs no caveat. S41 *wrote rows under an identity that has since moved*, and
drafting **appends and never mutates**. Re-running the fixed drafter over the same spec therefore adds
the coordinate-keyed rows **beside** the collapsed rsid-only row they replace rather than in place
of it, and the leftover is the row bearing the mislabelled expansion. Measured on `MLH1` at
`min_review_stars=2`: a stale module of 996 rows re-drafts to **1,061** against a fresh draft's
**1,030** — 0 identities missing, but **31 rows a fresh draft does not contain**. Following the shorter
instruction leaves a module worse-formed than either the old one or a new one.

So the remediation to pass to a publisher is a **fresh spec directory reconciled against the old
module**, not a re-draft of the directory they have. [UPGRADE.md](UPGRADE.md) is corrected to say so.
From 0.6.4 a re-draft at least *names* what it superseded (`_superseded_rsid_rows`, reported after the
append) but never removes it, which is the right call: by then a drafted row is authored material
whose `genotype`, `state` and `conclusion` a human may have curated, and deleting curated work to
repair a drafting defect is a trade only the author can make.

**There is no registry-side check to add, and that is worth recording before someone tries to build
one.** The superseded rows are undetectable from inside a published module — a coordinate-identity row
carries no `rsid`, so the obvious predicate (an rsid-only row whose rsID also appears on a coordinate
row) finds **0 of the 31**. Only the running pass can identify them, because only it holds the set of
rsIDs it is writing by coordinate that run. A facet, a `revalidate` rule or an `upgrade` gap test would
each report clean on an affected module, which is worse than having none.

This is the same shape as the rule 0.18.1 added to `CLAUDE.md` — *a version-gap check belongs to the
thing that has versions* — met from the other side. Last time the point was that this service has no
drafter, so there is no sweep to run. This time it is that the advice we forwarded on the drafter's
behalf was ours to correct once it turned out to be wrong.

### ruff, configured and applied

`[tool.ruff]` mirrors `just-dna-format`'s config rather than being invented here: the two repos are
edited in the same sitting, and a rule that fires in one and not the other turns a lint run into a
question about which checkout you are standing in. Three local differences are recorded in the block —
`.claude/` excluded (those scripts are a gist-synced copy, one-way by hand), the `tests/*` glob rooted
for a single suite instead of three member packages, and FastAPI's `Depends`/`Query`/`File` defaults
folded into the existing B008 Typer exemption. `ruff>=0.8.0` joins the dev group; `uv run ruff check .`
is clean and the suite is unchanged at **417 passing**.

403 findings went to zero across 54 files. Most were mechanical (330 `Optional[X]` → `X | None`, import
ordering, `typing` → `collections.abc`). Four things in it were not:

- **A lint rule that would have introduced a real bug.** `SIM118` wants `"downloads" in row.keys()`
  rewritten to `"downloads" in row`. Catalog rows are `sqlite3.Row`, whose `__contains__` scans
  **values**, not keys — `'colA' in row` is `False` for a column that genuinely exists. Applying it
  would have silently switched off `featured`, `needs_upgrade`, `downloads` and the signed check
  across every listing. The four sites carry a `noqa` and `services/catalog.py` carries the proof.
- **A shadowed method, live since 0.12.0.** `db/repository.py` held two `namespaces_for_account`
  definitions — a 0.9.0 one reading `namespace_members` and a 0.12.0 one reading the `namespaces`
  ownership grant — and Python kept the later. The dead one is removed with **no behaviour change**,
  since it never ran. See the reporting gap below.
- **`B904` chaining on 18 sites**, `from exc` where the cause informs a reader and `from None` on the
  two `typer.Exit` control-flow paths. No status code, response body or exit code moves.
- **An "unused" import that was a re-export.** Removing `LICENSING_CSV` from `specfiles.py` broke test
  collection, because the suite imports it from us. Restored with a `noqa`. A `--fix` on this codebase
  needs the suite behind it.

`Capability` becomes a `StrEnum` and `Page` / `run_at_low_priority` take PEP 695 type parameters; the
first was checked against every use in `src` and `tests` before applying, since `StrEnum` changes what
`str(cap)` produces and that enum is the RBAC vocabulary.

### Known: `whoami` under-reports namespaces (not fixed here)

The shadowing above has a consequence that outlived it. `Account.namespaces` — what `GET /auth/whoami`
and the `issue-key` response return — is the **ownership** grant only, so a non-owner member of someone
else's namespace does not appear in their own identity response. **This is not an authorization
defect**: every gate runs through `deps.effective_role()`, which reads the per-namespace membership and
the org cascade directly and never consults that list. The removed 0.9.0 query was not the fix either —
claiming a namespace writes a `namespaces` row and no `namespace_members` row, so it would have
answered `[]` for an ordinary owner. The correct value is the union of the two, which changes what an
existing response field contains and is therefore minor-sized rather than patch-sized under this
project's own sizing rule. The reasoning is written beside `effective_role` in `api/deps.py`, and
`CLAUDE.md`'s description of `403 not_namespace_member` describes a gate that no longer exists in `src`
— both to reconcile in one edit when the field is widened.

## [0.18.1] — 2026-08-19

**Client surface: unchanged.** No endpoint and no `RegistryClient` method moves.

**Adopts `just-dna-enricher` 0.6.3.** A third partial cut — `just-dna-format` and `just-dna-compiler`
stay at **0.6.1**, so `uv sync` now installs `0.6.1 / 0.6.1 / 0.6.3`. **No sweep follows this
release**: nothing recompiles, no signature or digest moves, and there is no revalidate step. An
operator already on 0.6.2 upgrades by `uv sync` and stops.

### The one item that reaches this service: a flag we passed that had never done anything

Most of upstream 0.6.3 is their ClinVar and ClinPGx **drafters** (S41, S44) — code this registry does
not have and never calls, because drafting happens where a spec is authored. Their note that *modules
published before this need a re-draft* is therefore a message for module authors, not a job for
[UPGRADE.md](UPGRADE.md) step 2: recompiling an already-drafted `variants.csv` reproduces exactly the
rows the drafter dropped. Those modules need a fresh upload from their publisher, and no command here
substitutes for one. *(**0.18.2 sharpens this**: upstream S45 measured the remediation and a re-draft of
the existing spec is not enough — it appends the corrected rows beside the ones they supersede. The
publisher needs a **fresh spec directory**, not a re-draft of the one they have.)*

What does land is upstream **S39**. `load_dotenv_file` had reached none of the six cache resolvers —
each `resolve_*_reference` passes its `default_*_cache_dir()` as an *argument*, evaluated before the
resolver looks at its own flag, and `_cache_dir` loaded the `.env` unconditionally. 0.6.3 threads the
flag through, and that makes **keeping** the argument the behaviour change rather than the upgrade.

`services/enrich.available_references` had passed `load_dotenv_file=False` since it was written, on
the reasoning that `config.py` loads the `.env` at import. That reasoning is false off a checkout, and
the argument is now dropped. The two loads do not search the same place: `config.py` uses
python-dotenv's frame-walking `find_dotenv()`, which starts from wherever the package is *installed*,
while the enricher uses `usecwd=True` and starts from the process **CWD**. In a checkout those are one
tree, which is why this was invisible here. In a container — package in `site-packages`, `.env` beside
the compose file — they are not.

Measured rather than argued, in a subprocess with the two directories deliberately separated: with the
flag left in place, `available_references` does not merely report the snapshot absent, it falls through
to **platformdirs** and reports whatever stray `~/.cache/just-dna-pipelines` the host happens to have.
That is the ambient discovery `configured_caches` exists to forbid, arriving through the reporting door
instead. A deployment pointing at its snapshots from a working-directory `.env` would have had its boot
check and `registry warm-caches` describe someone else's cache while enrichment ran against the right
one — the report contradicting the run it exists to predict, which is S6's rule one layer down.

`enrich()` calls the same resolvers with the default, so dropping the flag makes the report match the
run in every layout, and makes 0.6.2 and 0.6.3 behave identically here. The floor still moves to 0.6.3
so the pair cannot be mis-assembled. `override=False` throughout, so a real environment variable still
wins and a configured setting still beats both; the double load is idempotent. It does mutate
`os.environ` from library code (upstream's RM102, a genuine sharp edge) — but it is the same mutation
the run path already performs, so matching it is the honest option and diverging silently is not.

**Two rules worth carrying forward.** Check the flags you already *pass* on a dependency bump, not only
the symbols you already import: an inert argument becoming live is a behaviour change with no import to
grep for. And an off-switch needs a probe — upstream tagged this `@off-switch-needs-a-probe` after two
in two days, and the test added here (`test_the_report_reads_the_same_dotenv_the_run_would`) runs the
*disabling* value in a controlled CWD for exactly that reason. It was watched failing against the
restored flag before being kept.

## [0.18.0] — 2026-08-18

**Client surface: unchanged.** No endpoint and no `RegistryClient` method moves.

**What changes is what `registry upgrade` does, and one direction of it could surprise you: plain
`--apply` now acts on versions compiled under an older contract, where it previously skipped them in
silence.** If you scripted `--apply --force` per 0.17's procedure, nothing changes — `--force` is a
superset, and an already-re-baselined version is not a gap, so a sweep half-finished under `--force` can
be finished under plain `--apply` with no cleanup. Read [UPGRADE.md](UPGRADE.md) § 0.17 step 2 before the
next one: the command in it got shorter.

### `upgrade` detects the contract gap instead of being told about it

The trigger for "this version needs recompiling" was `content_signature is None` — true only of a
pre-0.5 manifest. **A witness for one era is a witness that stops being one.** The moment this server
moved to 0.6, every 0.5-era version answered *no gap*, so the re-baseline that flag exists to automate
became a no-op. Measured at the 0.6 cut: **5 of 11** reference modules skipped, digests still on the 0.5
parquet shape, and the sweep reporting success. 0.17 corrected the operator doc to `--apply --force`.
That was the wrong repair — the tool had everything it needed to compute the answer — and this is the
right one.

`ContractGap` compares the version's `compilation.compiler_version` stamp against the installed
compiler, under `version.contract_compatible`: the **same** rule that refuses a 0.5 client on a 0.6
server. A 0.5-compiled artifact in a 0.6 catalog is that disagreement with nobody to report it to, which
is what a re-baseline fixes. Four scales, and the three that do *not* act matter as much as the one that
does:

- **`contract`** — differing MAJOR, or differing MINOR while MAJOR is 0. Acts without `--force`.
- **`patch`** — same contract, different compiler patch. **Does not act.** It moves no schema, so acting
  would mint a PATCH per module to record a dependency bump and the next upstream patch would restart
  the sweep. That is what `--force` is for.
- **`unknown`** — a foreign compiler, or the compiler's own `"just-dna-compiler unknown"` fallback.
  Does not act, and is **counted and named** in the summary: "unidentifiable" and "up to date" are the
  same silence otherwise, and that silence is the whole defect. `--force -m <module>` once you know.
- **`none`** — compiled here, under this contract. Keeps the sweep idempotent.

`witness` records which comparison decided, because "I compared 0.5.4 against 0.6.1" and "I found no
signature, which only means older than 0.5" are different claims. The pre-0.5 signature test is kept as
the fallback for a manifest with no parseable stamp — it still reaches where the stamp does not.

**A second defect the same freeze caused, and this one wrote to immutable data.** The re-publish
changelog said "recompiled under just-dna-format 0.5" as a literal, so every version the 0.6 sweep did
touch would have carried that wrong date in its published manifest forever. The sentence now names the
versions out of the gap. A migration that misdates its own record is worse than one that says less.

`--force` keeps working and keeps gating `--trim`; its help now says what it means. Pinned in
`tests/test_upgrade.py`: all four scales, the fallback witness, and an end-to-end sweep on a version
whose 0.3 drift is exhausted first — so the contract gap is the only possible reason to act, which is
the shape the 0.6 cut actually skipped. The scale test and the end-to-end one were both shown failing
under the old one-era rule before the new one was kept; the *fallback* test passes under both, which is
correct rather than weak — the old rule is exactly the witness it covers, and the point of keeping it is
that it still reaches a manifest with no parseable stamp.

The first draft of the end-to-end test passed under the old rule, and the reason is worth recording: the
fixture spec carries legacy `state` cells, so the 0.3 data gap made the upgrade act for a reason that had
nothing to do with the contract. A test that cannot fail for the right reason is not a test of that
reason — the drift is now exhausted first.

**416 passed**, three more than 0.17.1.

### One latent flake removed next door

`test_recompile_republishes_on_contract_version` asserted two publishes of one spec share an
`artifact.digest`. They share `content_signature`; the digest is a coin flip on how long the compile
took, because a spec authoring no `sources.csv` gets a fresh one per compile with `fetched_at` at second
resolution and `sources.parquet` is in `ARTIFACT_PARQUETS`. Same defect 0.16.1 removed one file over,
surviving in a second place. Now asserts the data identity, which is what the test meant.

## [0.17.1] — 2026-08-18

**Client surface: unchanged.** Nothing in `RegistryClient` moves and no endpoint changes. Both fixes
are on the admin CLI and the `upgrade` path behind it, found by an operator running 0.17's own step 2
on the polygon.

### `registry upgrade` could not re-publish test-prefixed data, on either instance

`upgrade --apply --force` died with `PublishError: test_data_on_prod` at the first `test-`/`test_`
prefixed module, and there was no flag to pass and no way past it. **The prospective guard cannot be
about an `upgrade` re-publish.** It exists so a mistyped namespace cannot spend a version number and a
global `content_hash` that only a purge frees — a question about an identifier arriving for the first
time. By the time `upgrade` runs, the module is already in the catalog under that exact name, admitted
either by an `allow_test_data=true` override (0.14) or by an instance whose mode says this is the data
it holds, and the successor is a PATCH of that same identifier. Nothing was left to prevent, and
refusing made a catalog-wide re-baseline impossible to finish.

`upgrade_version` now passes `allow_test_data=True` with that reasoning written beside it. The
override's warning still fires and is still logged, so production holding test-prefixed data stays as
findable as it was before the re-publish. Pinned in `tests/test_upgrade.py`, driven on a **prod**-mode
instance on purpose — that is the case a mode flag cannot fix, because the data is legitimately there.

### `--mode` moved to the root, because the env var never reached the operator's shell

A deployment sets `REGISTRY_MODE` in its unit file or compose env. That reaches the *server* process
and not an interactive shell — so `registry upgrade` run by hand on the polygon read the default,
`prod`, and applied production's rules to the test box's catalog. The mode was invisible until a rule
fired, and the flag that would have said otherwise existed on exactly one command out of thirty.

- **Every command takes `--mode` now**, before the subcommand: `registry --mode test upgrade --apply
  --force`. One helper (`_apply_mode`) shared with `serve --mode`, which still works and still means
  the same thing. A typo is refused with the valid values named, and omitting the flag stamps nothing —
  a deployment's own `REGISTRY_MODE` is not overridden by silence.
- **`revalidate` and `upgrade` echo `mode=… db=…` before doing anything.** They are the two long
  catalog-wide operations, the mode changes what their re-publish accepts, and a line up front turns a
  refusal three minutes in into a self-diagnosis.

`RegistryClient` is untouched: the mode stays a server concept and a client still must not be gated on
it — a method that vanished depending on where you pointed it would be worse than a documented `405`.

**413 passed**, three more than 0.17.0. Both defects were reproduced before either was touched: the
`upgrade` refusal fails on the pre-fix tree at `publish.py:499` with the operator's own error, and the
mode test drives the real CLI so the flag's position — before the subcommand — is covered too.

## [0.17.0] — 2026-08-18

**Client surface: unchanged.** `list_modules` gains five optional keyword arguments,
`get_module`/`download` return more, and every `check` pass returns an `unreachable` list (rendered by
`registry-client check`); no method signature moved and nothing a consumer calls today behaves
differently — except that a `check` against an upstream that is down now answers `200` with a reason
where it used to answer `500`. **But this release is not drop-in**: see below, which is about the *contract*
rather than the client API.

### Format 0.6 adoption

`just-dna-format` and `just-dna-compiler` move to **0.6.1**, `just-dna-enricher` to **0.6.2**. This is the second
contract cut after 0.11's, and it has the same shape: every `artifact.digest` moves, and
`version.contract_compatible` treats a `0.x` minor as breaking, so **a 0.5 client is refused by a 0.6
server**. Bump clients first; the operator sequence is [UPGRADE.md](UPGRADE.md) § 0.17.

**The floors name `0.6.1`, not `0.6.0`, and the patch is not cosmetic.** Upstream cut 0.6.0 on
2026-08-17 and 0.6.1 the following day, fixing eight defects a code-first re-reading of its own
documents found (RM93–RM100). No schema surface moves in either direction, so nothing in the adoption
below changes — but three of the eight land squarely on paths this server runs, and one of them lands
on `content_signature`, which is the one identity here that is a permanent global claim:

- **RM95** — a closed vocabulary is meant to accept `-` for `_` and store the canonical member;
  `MeasureBinRow` stored the input, so `measure_kind=copy-number` went **into `content_signature`** as
  a value the vocabulary does not contain, and every subclass then refused what the base model had just
  accepted. A floor below the fix is a floor that lets a `409 duplicate_content` slot — which only a
  purge frees — be minted over a spelling upstream calls invalid.
- **RM93** — two table-level checks ran in `compile` and not in `validate_spec`, so `validate --strict`
  could pass a spec that `compile --strict` then refused (a module with `frequencies.csv`; a table-only
  module with `studies.csv`). `/validate` and `/check` exist to predict the publish compile, and S6's
  rule is that a read-only pre-flight must predict the operation it precedes. For those two shapes, on
  0.6.0, they could not.
- **RM98 / RM99** — an `--offline` pass with no cache recorded `status="not_found"`, a definite
  negative nobody established; and three passes wrote their sidecar to the spec root regardless of
  layout, so an `enrich` run against a `derived/` tree could leave both copies for
  `layout.resolve_sidecar` to refuse as a collision *our* upload appeared to have caused.

RM97 is the fourth, and it is answered on both sides — see below.

It is a shorter migration than 0.11's, for a reason worth stating plainly: **`content_signature` does
not move** (upstream measured 0/11 across the reference corpus). So there is no `rederive-signatures`
step, no dedup claim changes hands, and no module loses the right to republish its own data.

**No trust migration ships either, unlike 0.11.3**, and that is checked rather than asserted. The
trust rule did change — it reads RM44's counters now instead of matching warning prose — but only for
manifests carrying those counters, and no version in an existing catalog does. The pre-0.6 branch is
the 0.5 rule unchanged, asserted over the whole 24-shape pre-0.6 space in `tests/test_format_06.py`.

### The trust facet reads counts, and keeps the sentence for what predates them

`resolution_subjects` (RM44) is the denominator `fully_resolved` quantifies over, and
`positional_rows`/`positional_rows_placed` (S31) say how many of how many rows join to a VCF, where
the warning only ever said *some do not*. Both are surfaced on every `resolution` object, along with
`expanded_keys`/`expanded_rows` (S33), and all five are `int | null` where **null means *not
measured* and is never `0`** — each has a meaningful zero, so coalescing them would tell a consumer
that a 1,482-row PGx artifact has no positional rows.

`CLAUDE.md` and the 0.11.3 ROADMAP entry both said to delete the `UNJOINABLE_PHRASE` match once RM44
landed. **That instruction was wrong and is now recorded as superseded.** Every published artifact
predates the counters, so for them the sentence is still the only record a reindex can see — deleting
it would have silently re-granted trust to precisely the modules 0.11.3 took it from. Upstream's own
integration note says the same. It retires when the last pre-0.6 version leaves a catalog.

**One verdict genuinely moves, and the compiler is what moved.** RM43's positional fill places
rsID-keyed rows from `resolution.csv`, so the reference CPIC example goes from 0 of 106 rows placed to
106 of 106 and flips `trusted: false → true`. Nothing about the module changed; the compiler learned
to do what the warning had been complaining about. A side effect worth recording: nothing in the
upstream corpus is unjoinable any more, so the negative half of that facet is now driven by a written
fixture rather than by an example that could quietly stop exercising it.

### `specfiles.py` stops guessing where a sidecar lives

Where a machine-written table may sit and what it may be called is imported from
`just_dna_format.layout` rather than restated here. That module exists for the four parties who have
to agree — compiler reads, enricher writes, publisher uploads, registry re-splits — and 0.16.2 was a
disagreement between two of them.

- **The licensing rename inverted.** 0.5 renamed `licensing.csv` → `sources.csv` because our compiler
  read only the old name. 0.6 reads both, prefers the new one, and warns that the old goes at format
  1.0 — so left pointing backwards this would have written a deprecation warning into every published
  manifest, permanently, and stored the spelling that stops being read at all. The direction is now
  *derived* from `SIDECAR_SPELLINGS`, so the next such rename arrives with a floor bump.
- **Both spellings present is refused (`422`) instead of preferred.** `layout.resolve_sidecar` raises,
  so carrying the loser through as an extra file no longer produces a publish with a warning — it
  produces a `SidecarCollision` out of the compiler with our own upload as the cause. Upstream's
  reasoning is why agreeing beats working around it: these tables are fact-hashed and hand-editable,
  so two copies are two claims and preferring either discards somebody's curation silently.
- **The three new fact tables** — `gene_validity.csv`, `clinical_assertions.csv`, `gwas_effects.csv` —
  are recognized. Missing from that list means dropped by every rebuild, which is exactly how
  `licensing.csv` was lost.

### The readme travels, and so do the sidecars

`manifest.readme` (S25) closes the asymmetry `amend_logo` has had since 0.5: the readme was the one
projection no manifest could produce. `amend_readme` now records its swap on the manifest, so a
downloader can verify prose that changed after publish, and `/files/{path}` and the tarball admit it
without their rules changing — both serve what the manifest attests, which is also how
`manifest.derived` (RM49) made the machine-written sidecars fetchable. `download(include_inputs=True)`
therefore returns a module that **recompiles where it lands**, which it could not before: the compiler
never fetches, so `resolution.csv` has to arrive with it. That is the registry half of S26.

Prose stays out of both identities, so amending it moves no digest and cannot collide with the
`409 duplicate_content` claim of the module it describes.

### Three new blocks on the module detail

- **`weighting`** (RM92) — what the module says its authored `weight` column means, verbatim, free
  text. `null` when it has not said, which a consumer must read as *do not combine these weights*,
  not as *safe*. Filterable as `?weighting_declared=`, where `false` is the useful direction.
- **`gwas_effects`** (RM90) — with `units` and `without_effect_allele` rendered **beside**
  `row_count`, on upstream's warning that a count alone reads as confidence. More than one unit means
  those betas must not be pooled; the rows naming no effect allele are real evidence that cannot be
  weighted in any direction.
- **`verification`** (RM45) — the publisher's attestation, never a card facet and never a filter,
  because ranking by someone else's unverifiable pass would lend it our credibility. How much of it is
  ours was **measured**, not assumed, and is pinned as a test: a check this server runs cannot be
  forged (our record displaces theirs), a check it does not run is carried verbatim, and `closed` is
  hash-bound — the compiler drops a closure whose binding no longer matches the authored bytes.

Presence of each fact table is projected into indexed columns and filterable on `GET /modules`, scoped
to a module's current version like `gene` and `category`. Those columns are plain booleans rather than
tri-state, which is right here and wrong one file over: a manifest predating a block belongs to a
module that carried no such table, so `0` is honest — unlike the counters, where it would not be.

### An upstream that does not answer is a finding, not a `500`

Found while reading RM97, which is upstream's half of it: `gnomad` and `eutils` leaked raw `httpx`
exceptions past handlers written to catch the enricher's own error types. Ours is the other half, and it
was the older bug — every pass adapter in `services/enrich.py` caught the *pass's* error type
(`FrequencyEnrichmentError`, `LiteratureEnrichmentError`, `AcmgSfError`) while the pass itself lets its
**client's** error type through untranslated: `enrich_frequencies` carries no `except` at all, and
`enrich_literature` calls `esummary` inside a bare `try/finally`. So a gnomAD 503, a PubMed 502 or a
ClinGen connection refusal walked straight past the handler written for exactly that case and out of the
request. `/check` answered **500** — a reporting endpoint failing over somebody else's outage, which is
the opposite of the rule this repo states as *a pass that could not run reports why, and never reports
clean*. Reproduced against all three before anything was changed, and all three are asserted end to end in
`tests/test_preflight_api.py` — each raises the tier's error straight out of the request on the pre-fix
tree, which is how they were checked to be guards rather than decoration.

- **Each pass now catches its client's error type as well as its own**, and answers `200` with the
  reason in `warnings`.
- **`unreachable` is a new field on all five check objects** — `frequencies`, `literature`,
  `identifiers`, `acmg`, `pgx` — naming the sources that were asked and did not answer. It exists
  because `covered: 0` beside `missing: []` reads identically whether gnomAD had nothing or was never
  reached, which is the empty-list trap `clin_sig_not_checked` was added for one field over. A test
  walks `EnrichmentReport`'s own fields rather than a list, so a sixth pass cannot ship without it.
- **`AcmgCheck.clean` defaults to `true`**, so the failure return used to publish a verdict nobody
  earned: `checked: 0, mismatches: [], clean: true`. The count was honest and the verdict was not.
  `clean` stays a plain bool — narrowing a published field to the tri-state `IdentifierCheck.clean`
  carries would be a major — and `unreachable` is what separates a vacuous `clean` from an established
  one.
- **The three PGx passes — four sources between them — get one `try` each**
  (`_pgx_leg_nomenclature` / `_pgx_leg_clinpgx` / `_pgx_leg_clingen`). They shared one, so the unguarded `fetch_curation_list` inside
  `enrich_dosage_sensitivity` discarded the PharmVar/CPIC and ClinPGx findings already collected on its
  way out — three sources' work lost to one source's outage. That is the rule `enrich_pgx` already
  applies between PharmVar and CPIC one level down. `LicenseRefusal` stays *outside* the legs on
  purpose: a `declared_use` contradiction is one statement about the whole request, so the first
  refusal ends it rather than being reported three times.
- **`registry-client check` prints it**, above any findings, because for three of the five passes it is
  the *only* place an outage becomes visible: `frequencies`, `literature` and `acmg` print no summary
  line of their own, so a gnomAD 503 rendered as `✓ would publish` with nothing else on screen.
  Reproduced before the renderer was written and pinned in `tests/test_client_sdk.py`.
- **A failed leg gains no `routes` entry.** `routes` records what answered; `unreachable` records what
  did not. And ClinPGx is never `unreachable` whatever it raises — the API was retired, so it has no
  live route to be unreachable on, and its causes (a configured path with no snapshot in it, an
  unparseable `pharm_variants.csv`) are skips with a reason.
- **`ClinGenError` covers two opposite histories and the cause chain separates them**, since matching
  the sentence would pin prose upstream is free to reword: `fetch_curation_list` raises `from` the
  transport error, while an unparseable local `gene_metrics.csv` is raised on its own. Only the first
  claims `unreachable`.

None of this moves `would_publish`. An upstream outage is a degradation of the report, never a finding
about the module — the same reason a missing snapshot is not one.

### The fix for that arrived from upstream mid-release, and reintroduced it once

The above was filed upstream as **S37** and answered the same day as **RM101** in `just-dna-enricher`
**0.6.2** — a partial cut, format and compiler unchanged at 0.6.1. Every pass now raises its own type
with unavailability as a **subclass** (`FrequencyUnavailable(FrequencyEnrichmentError)` and five
siblings), which is what our filing asked for and which upstream's own reply called "keeps working
unchanged" for a consumer in our position.

**It did not keep working, and the way it failed is the point.** Our two arms were separate — a plain
warning for a structural problem, `unreachable` for an outage — with the parent first, so the new
subclass landed in the parent arm and the outage arm went dead. Measured: `unreachable` came back `[]`
where it had been `["gnomad"]`, on three of the four handlers. Nothing raised, nothing 500'd, and
`/check` reported a clean pass while the source was down — the same defect S37 exists to end,
reintroduced by its own fix, silently. Filed back as **S38**, since upstream's upgrade table assumes one
`except (PassError, ClientError)` tuple and has no row for two arms. **Answered the same day**: a fourth
row in the table, a dated correction on S37's reply rather than an edit to it, and they adopted the AST
walk for their own three packages.

Their review also found a flaw in ours worth keeping, because it is about what a guard costs when it is
wrong: **a parent and its subclass inside one `except (A, B)` tuple is redundant, not dead.** Every
instance is still caught and the arm still runs, so reporting it is crying wolf on working code — which
is how a guard gets deleted rather than fixed. The walk now compares each clause against *earlier arms
only*, and a self-test drives all three shapes (parent-first → one finding; subclass-first → none;
one-tuple → none), because a guard reporting zero proves nothing until it is shown able to report one.

- **Every `*Unavailable` arm now precedes its parent**, and a test walks `services/enrich.py`'s AST to
  fail on any `except` clause shadowed by an earlier one — naming the line. It discovers the pass
  modules from the file's own imports, so an adapter added later is covered without anybody remembering.
- **The client-type catches are gone rather than kept beside the new ones.** The pass owns its
  translation now, so `services/enrich.py` imports `httpx` nowhere — including the `identifiers` arm,
  which was raw `httpx` until 0.6.2 because RM97 left `OntologyClient` leaking for a whole release.
- **The parent arm stopped being redundant**: it now means *the question was put and the answer is a
  problem* — a `variants.csv` that will not load, a strict refusal — which is worth reporting
  differently from silence.
- **`AcmgListUnavailable.skip` is honoured instead of flattened**, and this one we had wrong before
  either upgrade. It carries a `VALID_VERIFICATION_SKIPS` member decided where the failure happened, so
  `no_reference` (offline with no snapshot, a re-laid-out page) is no longer reported as an outage
  sending an operator to check a network that is fine. Both values are driven in the tests.
- **`ClinGenError`'s `__cause__` inspection is gone**, replaced by `ClinGenUnavailable`. Reading a
  private detail worked; a type is better. Matching the message was never on the table — neither string
  is in the pinned warning-text catalogue, so a reword upstream would have flipped the verdict from
  "unchecked" to "your table is broken".

### The operator procedure was driven over the real 0.5.4 corpus, and step 2 was wrong

The 0.17 procedure had been written against the contract delta rather than run. Driving all **11
`v0.5.4` reference example specs** through this registry's own publish and upgrade path — from the tag,
not the working tree, since the checkout carries 0.6-era specs — found two documentation defects:

- **Step 2 needs `--force`.** It read `registry upgrade --apply`, which acts only where there is
  *back-population* to do; a module already on-contract is a deliberate no-op, so plain `upgrade`
  skips exactly the population a schema-only re-baseline exists for. Five of eleven were skipped and
  kept their 0.5 parquet shape. An operator following the step would have declared the catalog
  re-baselined with 45% of it untouched.
- **The 0.3 back-population *does* move `content_signature`**, four lines below §0's promise that it
  does not. Both are true and they are about different things: 0.6 the *contract* moves no signature
  (0/11 upstream, 0/11 again here), while `upgrade` rewrites authored cells on the six modules
  carrying legacy `state`/booleans — 2 to 328 rows each — and rewritten authored data is new content by
  definition. The successor claims a new `409 duplicate_content` slot; the predecessor keeps its own.

Both are pinned in `tests/test_upgrade.py`, driven over the real corpus and asserted as partitions
rather than as counts, so the numbers can move with the corpus while the properties cannot. The
`name_mismatch` guard also earned its keep in passing: three of the eleven live in a directory named for
their subject rather than their module (`grch37_build` declares `hfe_grch37`), and publish refused the
directory name.

### Measured, not assumed

**The suite is green on 0.6.1 with nothing else changed**: 395 passed, which is the measurement that
says the patch bump itself costs no adoption work — everything below it is ours. **410 with the fifteen
new guards** (0.6.2 adds four: the AST ordering walk and its own self-test, the ACMG `skip` pair, and
the parent arm that is not an outage).

The fifteenth came out of the pre-merge review of this release, and it closes the half of the
`unreachable` story the model-side guard cannot see. That guard fails when a sixth pass ships without
an `unreachable` list; it says nothing about whether anything **prints** one, and for `frequencies`,
`literature` and `acmg` the renderer is the only place an outage reaches a screen. So the pass names
`registry-client check` walks are now a named constant pinned against `EnrichmentReport`'s own fields
by the same walk, and it was shown to fail on a pass removed from the tuple before being kept. Same
review dropped a `_facts_from_row` in `services/catalog.py` that was never called: `search_modules`
selects `m.*`, so a card row carries no `versions` columns, and wiring the function in as its docstring
described would have rendered every card's `facts` all-false while the filters reading those same
columns kept working.

**All 16 upstream reference examples publish through this registry under 0.6**, driven end to end
through the real publish path (enrich → strict compile → store → project). Upstream measured 16/16
through *their* publisher after the RM89 fix; this is the same corpus through a different path, which
is the part their number could not tell us.

Every one of the 16 comes back with an attested readme, a verification block, a surviving closure and
between 2 and 8 `derived` entries — so the new attestation surfaces are exercised by real modules
rather than only by fixtures. `hfe_hemochromatosis` carries both `gwas_effects` and `weighting`.
Two results worth reading as confirmations rather than curiosities: `cyp2c19_star_alleles` reports
106 of 106 positional rows placed (RM43's fill, the verdict flip described above), and
`cyp2c9_warfarin_grch37` reports **2 of 26** — a GRCh37 module the fill cannot help, which is exactly
the population the counters exist to make visible and which a single boolean could not have
distinguished from the first.

## [0.16.2] — 2026-08-17

**Client surface: unchanged.**

### A licensing ledger nobody read, and a card that then advertised the wrong terms

Nothing was pending in the inbox, so this is the standing ROADMAP item found on 2026-08-12 while
running the suite — the one red test at HEAD, and the smaller half of what was wrong with it.

Format 0.6 renamed the licensing/attribution ledger from `sources.csv` to `licensing.csv` (upstream
RM51) and deprecated the old spelling for removal at 1.0. Every current authoring tool writes the new
name, the enricher writes it, and the PGx reference examples were rewritten onto it. This deployment
compiles on 0.5.4, whose compiler reads `sources.csv` and nothing else.

So the file arrived, was carried into storage as an unrecognised extra, and never reached the compile.
What made that worse than a dropped file is what took its place: the enricher records the terms of
every source *its own* resolution pass consulted, so `manifest.sources` came back holding one Ensembl
row — `commercial_use: true`, `licenses: ["Apache-2.0"]` — and the card published that as the module's
licensing facet. `cyp2c19_star_alleles` carries a CPIC row reading *"CPIC/ClinPGx data may not be sold
for private or commercial use"*. A marketplace was advertising it as sellable. A facet meaning
"permitted", produced by a history that only means "nobody told us".

**`licensing.csv` is now renamed to `sources.csv` on upload**, in `plan_layout`, so the ledger reaches
the compiler under the name it knows. Same mechanism as `MODULE.md` → `README.md` and the same
justification read from the other side: there the corpus lagged our advice, here we lag the corpus,
and either way the author wrote the name they were told to write. Both spellings present → the
readable one wins, the other is carried unchanged, and a warning says so.

The ROADMAP had planned a warning for this release and deferred the repair to the 0.6 lockstep
upgrade, reasoning that passing the bytes through would put them in front of a reader that does not
know the name. True of *recognising* the file, not of renaming it, and three checks are what turn the
difference into a fix rather than a gamble:

- The two names are **one table with one row model** upstream, so nothing is being guessed at — which
  is precisely why `readme.md` and `README.txt` still only earn a warning (S7).
- The 0.6 header is **field-for-field** the installed 0.5.4 `SourceRow`, and that model is
  `extra="forbid"` — a schema drift would have failed the compile loudly rather than published
  something subtly wrong.
- The destination is a fact sidecar: **outside `SIGNATURE_INPUTS`**, so no spelling can move a
  `content_signature` or the global `409 duplicate_content` claim keyed on it, and **inside
  `RECOGNIZED_SPEC_FILES`**, so `revalidate` and `upgrade` carry the renamed file forward instead of
  dropping it on the next rebuild.

Both renames now live in one map (`RENAMED_ON_UPLOAD`) instead of a special case in the planner, and a
test asserts those last two properties over every entry rather than for one file — the next name added
to that map cannot quietly become a signature input or a file storage forgets.

**Not done, and deliberately: upstream refuses a module carrying both spellings (RM49) and we warn.**
Turning a publish that succeeds today into a refusal is a major, and their own resolver arrives with
the 0.6 lockstep upgrade. Recognising `licensing.csv` belongs to that same pass; until then there is
nothing left under that name to round-trip.

`tests/test_specfiles.py::test_the_licensing_facet_surfaces_a_no_sale_clause` is green again with no
change to what it asserts. It now checks the reference example's *shape* first: it drives a sibling
working tree, and when upstream renamed the file the failure surfaced as a bare `assert True is False`
— a wrong permissive licence reported as an arithmetic surprise. If the example stops shipping a
ledger under either spelling, it now says so in a sentence.

Also checked while here, and recorded in the ROADMAP so it stops reading as open work: S2's option 2
(marking client methods public-vs-internal) is **already satisfied** — `RegistryClient` has 54 public
methods and exactly three underscored helpers, and the convention is the underscore rather than
`__all__`. What that item still wants is the surface *published* as a versioned contract, which is the
other half of the same entry.

## [0.16.1] — 2026-08-16

**Client surface: unchanged.**

### `artifact.digest` is the byte identity, and our docs had been calling it the content identity

Found by running the suite with nothing pending in the inbox:
`tests/test_import.py::test_a_real_agent_zip_keeps_its_prose_its_log_and_its_logo` failed on a digest
comparison, passed six times in a row when run alone, and failed again inside the full suite. It was a
coin flip on machine load. `hepatic_fibrosis_v1.zip` authors no `sources.csv`, so the enricher records
the terms of every source its resolution pass consulted and writes one — with `fetched_at` stamped at
second resolution. Two publishes of that spec produce `sources.parquet` files that differ in one
column, `artifact.digest` is a Merkle root over those bytes, and the two agree only when both compiles
land inside the same second.

The digest was doing its job: the bytes really did differ. The defect was ours, in two places.

- **The test asserted the wrong identity.** Its subject is that a run log and a logo stay out of the
  artifact, and `content_signature` — asserted on the line above, invariant across all of this — is
  what says so. It now checks what "out of the digest" concretely means: neither file appears in
  `artifact.files`, the list the root is taken over, and no compiled file's bytes move between the two
  publishes except `sources.parquet`. A log or logo reaching the compile still fails it.
- **The docs conflated the two identities**, which is the reading that makes a moved digest look like
  a data change. SPEC §5 and §6, `CLAUDE.md`, `API-REFERENCE.md` and four docstrings now say **byte**
  identity for `artifact.digest` and reserve *content* identity for `content_signature`. The lookup
  endpoint (3, and 29–30) says which question each key answers, and that a plain recompile can move
  the digest.

`just-dna-format` answered the same report as their **S7** and fixed the same wording in their
`SCHEMAS.md` at 0.5.4; the registry's copy outlived it. Nothing filed upstream — their reasoning holds
and the remaining half was ours. No published data is affected: every digest still names the bytes that
were written, and `409 duplicate_content` was never keyed on it.

`tests/test_v05.py::test_a_run_log_stays_out_of_the_content_identity` compares digests across two
compiles the same way and is not exposed: its variants carry coordinates, so no pass consults a source
and no `sources.csv` is written. That is the shape to check before writing another such comparison —
the trap is a spec that leaves a source to be looked up, not the comparison itself.

## [0.16.0] — 2026-08-16

Answers **S10**, **S11** and **S12**, all filed by `just-dna-format` after reading this tree while
mapping what happens to a module *after* its first compile.

**Client surface: unchanged.** No method signature moved. Added: two optional keywords
(`namespace=`, `name=`) on `is_published()`, and `published_elsewhere` on the validation report.

### The pre-flight refused a publish the gate allows (S10)

A review pass — publish `1.0.0`, a human reads it, changes no data, appends one `authorship` entry,
publishes `1.0.1` — has a `content_signature` identical to its predecessor. The publish gate allows
that deliberately: `_reject_duplicate_content` refuses a signature published under a *different*
`(namespace, name)`, and says so in its docstring. The pre-flight ran the same lookup with no such
carve-out, because the namespace was never threaded into `_validate_worker`, so `/validate` and
`/check` answered `would_publish{_module_level}: false` for a publish that then returned `201`.

- **`published_elsewhere`** is the new field: the subset of `published_as` under another
  `(namespace, name)` — what publish actually refuses. `published_as` still lists everything,
  including your own earlier versions, because "this data is already published as 1.0.0" is how an
  author confirms they changed nothing. The verdict now quantifies over the former.
- **The false negative was the actionable half.** S1 settled that a `true` verdict never promises a
  publish will succeed; that caveat is about false *positives* and does not cover this. A publisher
  branching on the field — the field the docs tell it to branch on — declined its own legal publish,
  on the commonest second-pass shape there is.
- **`RegistryClient.is_published(spec_dir, namespace=…, name=…)`** filters the same way, and its
  docstring no longer claims "empty list = free to publish" unconditionally: unfiltered, the lookup
  is name-independent by design, which is right for classifying a corpus and wrong for a verdict.
  Passing half a module name is a `ValueError` rather than a silent unfiltered answer.
- **`registry-client validate` prints the two differently** — `✗` for a refusal, `·` for identical
  data already in this module. Printing a legal review pass in red is how a publisher concludes it
  is blocked.
- **Our own test had pinned the bug.** `test_the_module_level_verdict_composes_the_three_gates`
  asserted `false` for exactly this scenario; it now asserts it against a rename, which is what the
  gate refuses, and two new cases drive the review pass end to end through `/validate`, `/check` and
  the publish that follows.

### `verification.json` is recognised, so a rebuild stops dropping it (S11)

The enricher's attestation — per check, what was checked and how many subjects, or the reason a check
did not run — was uploaded, written into the spec dir and copied into storage, and then absent from
`RECOGNIZED_SPEC_FILES`, which is what `revalidate` and `upgrade` rebuild a spec directory from. That
is the `README.md` failure of 0.14 at a different file, as the reporter pointed out by quoting our own
comment about it.

- **Recognised, and deliberately not read.** Nothing here parses it. This server compiles what it
  publishes, which is what makes a published digest ours to stand behind; the attestation is the
  author's word about what their enricher saw against live sources, which we cannot reproduce
  offline and must not launder into a claim of ours. `manifest.verification` and its signed `closure`
  block are unreleased format 0.6 work; what to surface, and how to mark it as the author's word, is
  in [ROADMAP.md](ROADMAP.md) rather than decided here.
- **Out of `SIGNATURE_INPUTS`**, so shipping one cannot move a module's identity or its
  `409 duplicate_content` claim — asserted, not assumed. It is carried by `upgrade` where
  `provenance.json` is not: provenance describes how the predecessor was built, while the attestation
  is hash-bound to the authored bytes and invalidates itself if they move.

### Which instrument records a review (S12)

Asked, and answered in [API-REFERENCE.md](API-REFERENCE.md) beside the reviews endpoints rather than
in a reply that only one reader sees: a **`reviews` row** by default — no version number, projected
onto the card, drives `?group=curated`, moderatable, and postable by someone who is not the author —
and an **`authorship` entry** when the record must travel inside the module or be covered by its
signature, which a `reviews` row cannot be at any price. Both, when both properties are wanted; they
are not substitutes. The registry does not project `authorship` onto a card, and that is policy: it is
the author's statement, and rendering it beside a moderated review count would present the two as the
same kind of fact.

### Two tests were describing this machine rather than the code

Both pre-existing, both surfaced by running the suite for this batch, neither caused by it. The PGx
caches (`cpic`, `pharmvar`, `clinpgx`) were left unset in `tests/test_preflight_api.py::_app` and in
`test_a_missing_snapshot_is_not_an_unavailability`, so the enricher's resolver ladder found whatever
was in `~/.cache/just-dna-pipelines` — and the day a ClinPGx snapshot appeared there, two assertions
about *unprovisioned* deployments began failing with no code change behind them. An unset cache is not
an absent one; every cache is now pinned at an empty directory, which is what those fixtures already
claimed to do for the other three.

## [0.15.0] — 2026-08-12

Answers **S8** and **S9** from `just-module-creator`, both about 0.14.0's readme work: one wrong
address in a comment, and the one amend a shell could not reach.

**Client surface: unchanged.** No method signature moved and no method was added. `registry-client`
gained `amend-readme`.

### `amend_readme` is now a CLI command too (S9)

`RegistryClient.amend_readme` shipped in 0.14.0 and `registry-client` did not gain a command, while
`amend-changelog` and `amend-logo` both had one. Three post-publish repairs, two reachable from a
shell — and the missing one is the readme, which is where a module says what it is *not* and the
field the amend exists for. Someone with a published module, a blank card and no Python had nothing
to run.

- **`registry-client amend-readme NS NAME VERSION PATH`**, mirroring `amend-logo`: out of
  `artifact.digest`, no version bump, no second `content_hash`.
- **`PATH` may be `-`, which reads stdin.** The client method takes a path *or* the text, and this is
  how a shell spells that; a `--text` flag would have been the wrong shape for multi-line prose the
  shell can already pipe.
- **An empty file is refused, and `--clear` blanks a card deliberately.** The API takes `""` and
  clearing is a real operation, but an empty file is indistinguishable from a typo'd path or an
  editor that saved nothing — and a silently blank card is the exact failure this amend repairs.
- **A test discovers the amends off `RegistryClient`** rather than listing them, so a fourth amend
  fails the suite the day it is added instead of the day a consumer reports it. The command is also
  driven end to end against the real routes (file, stdin, empty, `--clear`).
- **[CLIENT.md](CLIENT.md) documented `amend_changelog` and neither of the others** — no glance row
  and no prose for `amend_logo` or `amend_readme`, which is most of why the gap was invisible. All
  three are now in the table, in the writes section as the post-publish repair verbs, and in the CLI
  section.

### `write_module_md` belongs to `just-dna-pipelines`, not to `just-module-creator` (S8)

A record correction, reported by the plugin it was attributed to. `specfiles.py`'s
`LEGACY_README_FILE` comment and the 0.14.0 entry above both said `MODULE.md` is "what
`just-module-creator`'s `write_module_md` tool writes". That tool has never existed in that plugin —
no match in its tree, none in its history. It is
`just-dna-pipelines`' `agents/module_creator.py::write_module_md`, and two things called some form of
"module creator" is the whole of the mix-up.

Nothing about the rename decision changes: the 26 sample zips in `data/input/` still carry
`MODULE.md`, and renaming rather than refusing is still the call. What the misattribution cost was an
address — anyone wanting the *producer* to emit `README.md` at the source would have grepped the
wrong repo, and found nothing that tells them whether the tool was removed or never existed. Both
places now name `just-dna-pipelines`, and both keep the wrong name visible next to the correction so
a grep for it lands on this rather than on silence.

## [0.14.0] — 2026-08-12

Answers **S5**, **S6** and **S7** from `just-module-creator`, and turns the production test-data ban
into an opt-in override at the operator's request.

**Client surface: unchanged.** No existing method signature moved. Added: `amend_readme()`, an
`allow_test_data=` keyword on `publish()` and `claim_namespace()`, `include_inputs=` and `layout=`
keywords on `download()`, and two fields on the namespace availability response.

### `readme` was declared, stored, returned — and never written (S5)

Every module card was blank, and had been since the field was introduced. Confirmed with a
`TestClient` probe before designing anything: `README.md` and `MODULE.md` both upload, both land in
storage under the version key, and the card stayed `""` either way.

- **Publish now projects `README.md` onto the module.** One recognised filename, and it is
  `README.md` — the ecosystem default, and what the reporter tried first. `MODULE.md` was named by a
  comment in `services/upgrade.py` *and* by this project's API reference, for two releases, with no
  reader behind either; both are corrected.
- **`README.md` joined `RECOGNIZED_SPEC_FILES`**, which is what makes `upgrade` carry it forward and
  `revalidate` materialise it back out of storage — both rebuild a spec directory from that list and
  would otherwise drop it. (An earlier draft of this entry said `/versions/import` filtered archives
  through `is_spec_file` and so lost readmes the loose upload kept. It does not; `import_archive`
  compiles the extracted root unfiltered. The filter is on the *dry-run* pair, and it is real — see
  the layout entry below.)
- **`MODULE.md` is renamed rather than tolerated**, which is the half that decides whether any of
  this reaches the existing corpus. Every one of the 26 sample zips in `data/input/` ships a
  `MODULE.md` — it is what the upstream authoring agent writes (`write_module_md` in
  `just-dna-pipelines`, `agents/module_creator.py`; this line credited the `just-module-creator`
  plugin until **S8** corrected it) — so settling on
  `README.md` without a rename would have left the entire published corpus with a blank card and
  charged each author a republish for a name *we* changed. An upload carrying both keeps its
  `README.md`; the legacy file is carried unchanged and a warning says why.
- **A readme under any other spelling now warns instead of vanishing** (S7, filed independently
  against 0.13.0 by a second `just-module-creator` session while S5 was being fixed). `readme.md`,
  `Readme.md`, `README.txt` and a bare `README` come back as a warning naming `README.md` and
  pointing at `amend_readme`, on `/validate`, `/check` and publish. Deliberately not renamed the way
  `MODULE.md` is: we told authors to write `MODULE.md`, so repairing that is ours to do, but guessing
  that `README.txt` meant the card would be inventing intent. Silent in both directions was the
  reporter's phrasing and the right diagnosis — the silence is what got fixed.
- **New `POST /modules/{ns}/{name}/versions/{v}/readme`** (+ `RegistryClient.amend_readme`), mirroring
  the logo amend: out of `artifact.digest`, no version bump. That matters more here than for a logo —
  a readme is where a module says what it is *not*, and a badly phrased caveat must be fixable without
  burning a version number and a `content_hash` that `yank` would not release.
- **A republish with no readme leaves the existing one alone** rather than blanking it. `None` means
  "unchanged", `""` clears. The caller that would pass `None` is the one that knows nothing about
  readmes — a future reindex walking manifests — and it must not wipe every card as a side effect.
- **The half that is upstream's, stated rather than hidden:** the manifest has a `logo` field and no
  `readme` field, so the prose reaches the catalog card and no further. `/files/{path}` and the tarball
  are both built from what the manifest attests, which is exactly why the logo is fetchable and the
  readme is not. Filed upstream as **S25**; a test pins the limitation so whoever lands the field
  finds it.

### A spec directory now says which files the author wrote

A spec mixes two provenances and marks neither. `variants.csv` and `studies.csv` are authored;
`resolution.csv` and the fact sidecars are `just-dna-enricher` output, and `sources.csv` is both —
the author's rows with the enricher's merged in. An author reading the flat listing cannot tell which
files are theirs to edit. The format says nothing about folders, so the layout is ours to pick.

- **`derived/` on the way in, flattened before anything reads the spec.** A recognised spec file is
  lifted to the root from *any* subdirectory, not only from `derived/` — producers already ship
  `metadata/` and `enriched/` trees and accepting whichever arrived costs nothing, while blessing a
  second name in the code would mean keeping it. `logs/` is the one subtree never touched: the
  manifest records those paths verbatim, so hoisting one would rename a file the manifest attests.
- **It cannot move a module's identity, and that is why it is safe to offer at all.**
  `SIGNATURE_INPUTS` is entirely root-level, so nothing that may sit in `derived/` is in
  `content_signature`. A test asserts the disjointness rather than trusting it. The same module
  published flat and split is one module with one `409 duplicate_content` claim.
- **Two paths claiming one root name is `422 ambiguous_spec_layout`**, never a guess. Only the author
  knows which copy is current, and picking one silently publishes the wrong table under a signature
  that looks perfectly valid.
- **The dry runs predict it.** `normalize_spec` is called by `_finalize` and by both dry-run workers,
  so `/validate` and `/check` report the renames on `info[]` and refuse the same conflicts — the S6
  lesson applied to layout. Getting there needed the pre-flight's archive filter widened: it kept a
  member only if the *full path* was a recognised spec file, so `derived/resolution.csv` and
  `MODULE.md` were dropped before the normalisation could ever see them.
- **`download(layout="split")` on the way out** (+ `--layout split`), applied **after**
  `verify_manifest` and never before: the manifest attests flat names, so a tree split first is a
  tree that fails to verify.
- **`download(include_inputs=True)`** (+ `--with-inputs`), because the split had nothing to be about
  otherwise: `/download` lists `artifact.files` only, so a downloaded module was the compiled
  parquets and the authored CSVs stayed on the server. They are hash-checked against
  `manifest.inputs` when fetched.
- **What it still cannot separate, said plainly:** the manifest attests `logs`, `logo`, `provenance`
  and the authored `inputs`, and *none* of the derived CSVs — only their parquets. So a downloader
  cannot receive them at all, and `derived/` is created only when something lands in it. Filed
  upstream as S26, together with the reason this layer is transport-only: the compiler discovers
  authored tables at the spec root, so a separated tree is one `just-dna-compiler compile` refuses.

### Production accepts test data when asked explicitly (operator request, and S6)

`422 test_data_on_prod` was an absolute ban. It is now the **default**, with `allow_test_data=true`
as the way through — a form field on publish and import, a body field on the namespace claim, and
`--allow-test-data` on `issue-key`. Four doors, one rule, still in `testdata.py`.

- **The default stays "refuse", deliberately.** The failure it prevents is silent and permanent: a
  mistyped namespace spends a version number and a global `content_hash` that only a purge frees. The
  cost of asking explicitly is one parameter; the cost of finding out afterwards is a purge.
- **An accepted override always warns**, on the response and in the log, because production is then
  holding test-prefixed data and nothing else would say so. The warning names
  `registry purge-test-data`, which is the sharp edge here: the purge selects on exactly the prefix
  that was waved through, so data kept on purpose is data a routine cleanup would remove. It lists
  before it deletes, and that listing is the moment to notice.
- **Refusal messages now name the parameter**, so the dead end is navigable.

### The availability pre-flight stopped contradicting the claim (S6)

`GET /namespaces/{ns}` reported `valid: true, available: true` for a `test-`prefixed name on
production, which `POST /namespaces` then refused — a read-only check for an irreversible act
reporting the opposite of what the act would do. It now carries `requires_allow_test_data` and a
`warnings` list, and a test asserts the two endpoints agree.

Deliberately **not** `valid: false`, which is what the report asked for: the policy moved underneath
it in this same release, so the name genuinely *is* claimable there now. Flipping that field would
have been the same contradiction rewritten backwards.

## [0.13.0] — 2026-08-11

Answers **S1**, **S2** and **S3** from `just-module-creator`, and **S4** from the operator, and adopts
**compiler/enricher 0.5.4**. Nothing here changes a status code, an error `code`, or a field a client
already reads.

**Client surface: unchanged.** No `RegistryClient` method signature moved. Added: `expect_mode=` on
the constructor (optional), `ValidationReport.would_publish_module_level`, `VersionInfo.mode`,
`EnrichmentReport.unreachable_rsids`, `IdentifierCheck.gene_loci` and `.gene_loci_not_checked`.

### compiler + enricher 0.5.4: two answers that used to be one, and a phrase we no longer spell

The floor moves to `just-dna-compiler>=0.5.4` / `just-dna-enricher>=0.5.4` in the `server` extra and
`just-dna-compiler>=0.5.4` in `compiler`. A hard floor: three of the four items below are attributes this
tier now reads unguarded. `just-dna-format` deliberately stays at `>=0.5.0` — upstream bumped it to the
shared number for legibility ("a 0.5.4 compiler naming a 0.5.0 schema is a version pair nobody can
read"), not as a schema cut, so a 0.5.0 client still exchanges artifacts with a 0.5.4 server and
`version.contract_compatible` still says so.

- **An unreachable Ensembl is now `unreachable_rsids`, not silence (enricher S20).** `resolve_rsid`
  used to fuse "asked, no GRCh38 locus" and "the request never completed" into one empty answer, so a
  failed lookup was reported as a definite negative — and `loci: []` beside "Ensembl has no locus for
  it" is exactly the fingerprint of a fabricated rsID. The consumer who found it put two published
  variants (`rs6567160`, a long-standing *MC4R* BMI locus, and `rs13010010`) in the fabricated pile.
  `enrichment.unreachable_rsids` on `/check` names them, `notes` says it in prose, and the publish
  path's strict-refusal hint now says **re-publish** for this case instead of offering the three
  remedies that assume somebody's spec or cache is at fault. It does not soften `would_publish`: a
  strict publish against an Ensembl that will not answer really does refuse. What changes is that the
  refusal no longer reads as an authoring defect.
- **A gene that names another chromosome is its own finding (enricher S24).** `?identifiers=true` gains
  `gene_loci` and `gene_loci_not_checked`. Previously the pass asked whether HGNC approves the symbol,
  which is a different question — `FTO` is approved whatever variant sits beside it — so a row pairing a
  real symbol with an rsID on another chromosome passed everything, both halves being individually true
  and only the relationship false. Chromosome granularity only: a row may legitimately name a distal
  regulatory target, and a pseudoautosomal X/Y disagreement is a spelling. It moves `clean` and, like
  everything else in that pass, not `would_publish`.
- **`db/facets.py` imports the phrase it used to spell** (`compiler.UNJOINABLE_PHRASE`, upstream S13).
  The trust facet keys on a warning substring because the manifest carries no structured record of what
  resolution was applied to (still owed, still upstream's, tracked as RM44 for format 0.6). Upstream now
  freezes the fragment as a named constant whose docstring names this consumer, so a reword is a
  deliberate act with someone to tell rather than a silent re-granting of trust to modules that annotate
  nothing. The pinning test stays and its job narrows: an import proves the spellings agree, not that
  the warning still fires and still reaches `manifest.compilation.warnings`.
- **`PacingGate` is thread-safe upstream now (S15), and this server was the reported cause.** Sharing
  one `LookupClients` bundle across a threadpool is what the enricher's own docstring advises, and the
  gate read `last`, slept, then wrote it — so two threads could both skip the sleep and turn a 3/s
  budget into 6/s. That removes the *correctness* reason `enrich_max_concurrency` defaults to 1; the
  default stays 1 because the reason it protects — one shared, IP-scoped, unbuyable budget — has not
  changed, and a second concurrent run now interleaves on the same pace rather than going faster. The
  comments in `config.py`, `shared_lookup_clients` and `EnrichmentGate` that said the limit is what
  makes sharing correct were true and are now wrong, so they say what is left instead.

Two upstream changes arrive as new **validate/check warnings** with no code here: a `.csv` whose name is
one edit from a real table (`varaints.csv` — previously silent, so the rows were dropped and the compile
was green) and a binning table asserting thresholds with no `studies.csv` anywhere. Both are warnings in
both modes and neither gates a publish. One warning also *stops*: a hand-declared `literature`-layer
row in `sources.csv` is no longer reported as unused when the module carries `studies.csv`, which had
been telling authors to delete the exact row the licence gate exists to read.

### The ceiling withheld the check on exactly the modules that needed it (S1)

Three repairs to the pre-publish dry run.

### The ceiling bounds pacing, so it now bounds only the runs that egress

`enrich_max_variants` exists because the paced passes cost ~6s per twenty subjects against gnomAD's
IP-scoped budget — its own comment said so, and said publish is exempt "because publish never runs
the frequency pass, which is the expensive one this bound is really about". It was nonetheless
enforced unconditionally, including on `?offline=true`, which issues no request for it to bound.

- **`?offline=true` has no ceiling.** Measured on the suite's own spec with the socket tripwire
  armed: 40,000 enrichment subjects offline in **5.1s**, linear from 100 — the ceiling was refusing
  in zero time a run costing under 2% of `enrich_timeout_seconds`. Offline CPU stays bounded by that
  timeout and by `enrich_max_concurrency`, which are the bounds designed for it; a subject count is
  a proxy for pacing and nothing else. So a ClinVar-scale panel is now checkable against whatever
  snapshots a deployment holds, which is the configuration those panels were always going to use.
- **Online runs are unchanged** — resolution still egresses per subject there, so the bound still
  describes a real cost.
- Loosening a refusal, so no client breaks; sized minor rather than patch because it changes what a
  deployment does with a request it used to reject.

### A refusal that still answers what it had computed

`/check` runs `validation_report()` and *then* checks the ceiling, so the `422` was discarding a
module-level verdict the server already held. The inversion this produced is the sharpest statement
of S1: an **invalid** spec over the ceiling has always returned `200` with a full report
(`invalid_spec` short-circuits earlier), so the ceiling withheld the check precisely on the specs
that pass it.

- **`422 too_many_variants` now carries `subject_count`, `limit`, the full `validation` report and
  `would_publish_module_level`.** The `error` code and the status are untouched; the four fixed keys
  of the error body win any collision, so a client branching on them cannot be affected.
- The message names the two ways through — `offline=true`, or `/validate` — instead of only naming
  the knob an author cannot turn. `registry-client check` prints all of it rather than `HTTP 422`.

### `would_publish_module_level` on `/validate`

The publish gates that do not scale with the variant count — the spec validates under `strict`,
`module.name` matches the path, no version is already built from identical data — composed into one
branchable field on a route with no ceiling and no egress. Derived from the same expression
`_would_publish` builds on, so the two cannot drift; `registry-client validate` now exits on the
server's verdict instead of its own fourth copy of those three gates.

**It is deliberately not `would_publish`.** This is the trap the release turns on: a skip must never
produce a positive verdict. `invalid_spec` is safe because it yields `would_publish: false`, but a
`true` beside an unrun network tier is the empty-collection ambiguity `clin_sig_not_checked` was
introduced to end, one level up. So the weaker question got a name that says what it quantifies over
rather than a shared name and a caveat. `true` means nothing module-level blocks a publish, never
that one would succeed — the tier only `/check` runs can still refuse on a reference mismatch or a
withdrawn rsID.

Paging or sampling the *online* variant tier — S1's second option — needs the async job queue and is
tracked in [ROADMAP.md](ROADMAP.md#next-registry-version-post-011).

### The deployment mode is now observable, and assertable (S3)

`REGISTRY_MODE` governs every irreversible decision on the box, and nothing over the wire reported
it. A client could only infer it from a hostname or by testing whether the polygon's `DELETE` routes
happened to be mounted — inferring a deployment's identity from the shape of its route table.

- **`mode` on `GET /health` and `GET /api/v1/version`.** One additive field on each; old clients
  ignore it. Both, because they serve different callers: `/health` needs no token and is what an
  operator or a proxy check curls, `/api/v1/version` is what the SDK already fetches for its
  contract guard. A test asserts the advertised mode agrees with which routes are mounted — a field
  that could disagree with the route table would be worse than the probe it replaces.
- **`RegistryClient(..., expect_mode="test"|"prod")`** raises `ModeMismatchError` before the first
  call that could spend anything, on the same six methods the contract guard already covers (publish,
  import, download, validate, check, is_published). It checks what the *server* says, never the
  hostname. Independent of `check_version`: someone who silenced the contract check has not thereby
  agreed to publish on an unidentified instance. **A server that reports no mode fails the check** —
  asking for verification and getting silence is not a pass, and that direction's remedy is a server
  upgrade, while the other's is an irreversible publish.
- The receipt half of S3's option 3 (the publish response naming the instance that stamped it) is
  **not** in: the publish response *is* the manifest, so it needs either a format field or the
  response-envelope change already queued in [ROADMAP.md](ROADMAP.md). Left for that work.

### `/health` reports enough to run a deployment from (S4)

Filed by the operator on bringing the polygon up, and the timing is the argument: with both instances
live they answered **byte-identical** payloads — `{"status":"ok","version":"0.12.0","storage":"local"}`
from production and from the polygon alike. Three fields, none of them the one that decides whether a
publish can be undone.

- **`mode`, `uptime_seconds`, `enrichment` and `catalog`** alongside the existing fields.
  `enrichment` is the gate — `{active, queued, limit}` — so `503 enrichment_busy` is explicable from
  outside instead of mysterious. `catalog` is `{modules, versions, yanked, namespaces}`, four indexed
  `COUNT(*)`s. `uptime_seconds` is monotonic, so it survives an NTP step.
- **Only publicly enumerable facts.** `/health` takes no token, so account and API-key counts are
  deliberately absent and should stay absent — everything reported here is already reachable through
  the listing routes. `versions` includes yanked ones with `yanked` beside it rather than subtracted
  out, because "how many are hidden" is its own question.
- **A sick catalog degrades the response instead of failing it**: `status: "degraded"`, `catalog:
  null`, and `degraded_reason` naming the exception type. A liveness probe that 500s on a database
  hiccup tells a balancer to pull a process that is still serving every read it has, and withholds
  the diagnosis at the moment it is most wanted. Probe on the HTTP status; read `status` to decide
  whether to page someone.

### The client surface is legible without reading the release (S2)

A consumer calling eight methods against a 35-endpoint API could only answer "did this release touch
anything I call?" by reading the release or diffing the client — which for 0.9.1 → 0.12.0 cost them
a full read to conclude nothing had moved. Verified here: none of those eight signatures has changed
since the 0.9.0 rename.

- **A `Client surface:` line per release**, at the top of the entry — *unchanged*, or the methods
  whose signatures moved. A new method counts as unchanged: it breaks nobody. The convention is
  recorded in [CLAUDE.md](../CLAUDE.md) so it cannot quietly lapse.
- **Both reference docs are stamped** with the version range they are normative for. An unstamped
  schema is what made a consumer write defensive code (`pick("version", "latest_version")`, tolerating
  an `identity` key that does not exist) against a `ModuleCard` we had specified exactly.
- **`module-marketplace.just-dna.life` is purged from the docs** in favour of
  `module-registry.just-dna.life`, including from 0.12.0's own entry above, which named it as
  production and sent a consumer looking for a third deployment. The retired names are now listed in
  [CLAUDE.md](../CLAUDE.md) rather than merely deleted — a purge with no record is how a dead name
  comes back. `compiled_by="marketplace-server"` is untouched and stays: it is baked into every
  published manifest and clients verify against that literal.

### Fixed

- **`REGISTRY_MODE` leaked out of `tests/test_modes.py`** into every test module that ran after it,
  because a `finally` used `monkeypatch.delenv` to undo an env var `cli.serve` had set behind
  monkeypatch's back — so teardown *restored* it. Every later test therefore built its app on
  polygon defaults, silently arming the delete routes on the fixture that documents itself as a
  production instance. Found by asserting `/health` reports `prod` there.

## [0.12.0] — 2026-08-11

Two deployments of one image: **production** (`module-registry.just-dna.life`) and the **polygon**
(`module-polygon.just-dna.life`, `REGISTRY_MODE=test`). Plus the ops safety net that makes cleaning up
after a test survivable.

### Why a mode exists at all

A published `(namespace, name, version)` is immutable, and its authored data is claimed by a
name-independent `content_hash` that **`yank` does not release**. Measured, not assumed: publish to a
sandbox namespace → publish the same data for real → `409 duplicate_content`; yank the sandbox copy →
still `409`; hard-purge it → `201`. So on a single instance every rehearsal permanently burns both a
version number and the right to publish that data under any other name. That is the burner-test trap,
and it is why a test subtree in production is not a workable answer.

- **`REGISTRY_MODE`** = `prod` (default) | `test`. An unknown value **refuses to boot** — falling back
  either way is invisible from a running server, and one direction arms a delete endpoint on production.
- **`registry serve --mode prod|test`** as a convenience over the env var. It works by *exporting*
  `REGISTRY_MODE`, because uvicorn imports the app in the worker — under `--reload` a separate process —
  where it builds its own settings from the environment; handing a value to a `Settings` object in the
  CLI would configure the CLI and nothing that serves a request. Omitting the flag leaves an operator's
  existing `REGISTRY_MODE` untouched.
- **Default port follows the mode**: prod 8000, polygon 8100. A hundred apart so a misdirected client
  gets a connection refusal instead of the wrong catalog answering on a plausible port.
- **Production refuses test data** at both doors: publishing into a `test-`prefixed namespace, publishing
  a `test_`prefixed module name, and *claiming* such a namespace (`422 test_data_on_prod`). Blocking only
  the publish would leave the name claimed and the caller's quota spent on a dead namespace. `issue-key`
  refuses it too — the CLI is the other way into the same table.
- **Two spellings, one flag.** Namespaces and account handles allow hyphens; a module name is validated
  `lowercase alphanumeric with underscores`, so `test-panel` is a `422` at publish and can never exist.
  The prefix is normalised per identifier (`purge.module_name_prefix`) rather than configured twice.
- **The polygon scopes `duplicate_content` to the publisher.** A shared test box has several people
  rehearsing overlapping data, and blocking on someone else's rehearsal is noise. Within-account is kept
  so the gate is still exercised. This is one contract with two behaviours, so a polygon run cannot prove
  a *cross-account* duplicate would be refused in production — that stays covered by unit tests.
- **`DELETE` on a module/version, polygon only.** Authenticated and namespace-scoped (the box answers on
  public DNS, so "open" means available, not unauthenticated). Frees the version number *and* the content
  claim. Production refuses it at the router with `405` — the paths exist for GET/POST, so "method not
  allowed" is the accurate answer, and there is no handler to authorize.
- **SDK**: `RegistryClient.delete_version()` / `.delete_module()`, always present and mode-free — a
  client cannot know a host's mode before asking, so the limitation lives in the docstring instead.

### Rolling backups, and a purge that reports before it removes

- **`registry backup`** snapshots the catalog DB via SQLite's online-backup API (atomic against a live
  writer). Filenames are `registry-00001-<utc>-<reason>.db`: a **rolling index that only counts up and
  never overwrites**. Not a ring buffer — snapshot 3 is still snapshot 3 after snapshot 8 exists, and
  deleting a middle one does not let the number be reused. They accumulate on purpose; pruning is a
  separate, explicit act. `list-backups`, `restore-backup` (which snapshots what it replaces first).
- **Automatic pre-flight snapshot** on every destructive op — `reset-db`, `remove-module`,
  `remove-version`, `remove-namespace`, `purge-test-data` — taken after the confirmation and before the
  first mutation. `--no-backup` / `REGISTRY_AUTO_BACKUP=false` is honoured but *announced*.
- **`registry purge-test-data`**, dry run by default. Removes test accounts, namespaces, modules and the
  orphans under them, in an order that respects the foreign keys.
- **A prefix-matching module in a *production* namespace is reported and skipped** unless
  `--include-prod-namespaces`. It may be a real published module with users; its name matching is not
  consent to delete it.
- **A production version authored by a purged account is kept and only disowned** (`published_by` →
  `NULL`). The three options were: delete the module (catastrophic), fail the purge (a test account that
  ever published to prod could never be removed), or keep the module. The third, reported in the plan.
- **An empty prefix matches nothing**, guarded in the repository, the planner and the CLI. That is the one
  bug that would make this command indistinguishable from `reset-db` on a live box.
- New `delete_account` handles what a naive delete could not: `PRAGMA foreign_keys = ON` and six tables
  reference `accounts(id)` with only `reviews` cascading, so the order *is* the function.

### Also

- **The parity guard now enumerates both modes.** It compared a production app's routes, so the polygon's
  `DELETE` endpoints would have shipped unwrapped with the gate passing — exactly the drift that blocked
  webui publishing in 0.8.1. It also asserts the polygon's route set is a strict superset, so a mode can
  never hide an endpoint.
- **Scope note**: `purge-test-data` does not become redundant now that production refuses test data. The
  guard is prospective only; everything published before it existed, or while a box was still a polygon,
  still has to be swept.

## [0.11.3] — 2026-08-11

Adopts `just-dna-compiler` / `just-dna-enricher` **0.5.3**. `just-dna-format` stays at **0.5.0**.
Digest-neutral upstream (all eleven reference examples recompile byte-identical), so no republish —
but this release **does change a stored facet**, and ships a migration for it.

### A module that joins to no VCF is no longer advertised as trusted

Compiler 0.5.3 reports what a VCF cannot join: resolution is scoped to `variants.csv`, so an
rsid-authored PGx or heteroplasmy table compiles clean, validates, publishes — and has a null
`chrom`/`start` on every row, matching nothing. That finding exposed a defect on our side.

`is_trusted` read `resolution_mode == "strict" or fully_resolved`. For a module with no
`variants.csv`, `fully_resolved` is `all()` over an empty list — vacuously `True` — so the disjunction
granted trust on an empty quantifier. Measured on the format's own reference examples:
`pgx_slco1b1_simvastatin` (9 of 9 rows unplaced) and `cyp2c19_star_alleles` (106 of 106 `haplotypes.csv`
rows carrying a `start` with no `chrom` — CPIC puts the position on `sequence_location` and the
chromosome on `gene`, so there is no `chrom` column at all). Both were served under the fully-baked
facet while annotating nothing.

- **`trusted` is now three-valued in earnest.** `false` when the compiler reported any positional
  table that joins by rsID only — checked *before* the mode, since `resolution_mode` and
  `fully_resolved` both describe `variants.csv` alone and a module can resolve its SNP core perfectly
  while shipping an unjoinable `haplotypes.csv`. `null` when nothing was ever resolved and no warning
  was raised (a coordinate-authored PGx module is probably fine, and "probably" is not a verdict).
  `true` otherwise, unchanged.
- **Not blame.** rsid-only identity is legal by the format's own models, and 0.5.3 keeps it a warning
  in both modes on purpose. The facet answers "can a consumer use this", and for the unjoinable part
  the answer is no.
- **Migration, not a republish.** The manifests are correct and immutable; only our reading of them
  moved. `_migrate_0_11_3_trust` re-projects `trusted` for exactly the two affected populations, with
  predicates that stop matching once fixed (idempotent without a marker table). `fully_resolved` is
  left as the compiler stamped it — this reinterprets, it never edits.
- **Prose-coupled, deliberately and visibly.** The verdict keys off the compiler's warning text,
  because the manifest carries no structured record of which checks ran — the thing we asked upstream
  for as S8 (tracked there as RM43). A test compiles a real spec through the real compiler and asserts
  the marker still matches, so a reword breaks the build rather than silently re-granting trust.

### The enrichment cost guard was blind to the module family that needed it

`enrich_max_variants` counted `validation.stats.variant_count` — `variants.csv` and nothing else. The
enricher has collected subjects from the PGx tables since 0.5 and from `heteroplasmy.csv` since 0.5.3,
so a PGx module reported **0** subjects to a guard that then let every row through. Verified on
`pgx_slco1b1_simvastatin`: `variant_count` absent, nine subjects.

- `SpecStats.table_rows` now carries the compiler's per-table row counts, and
  `enrichment_subject_count()` sums `variants.csv` plus each table the enricher actually asks about.
- An upper bound on purpose: the enricher de-duplicates by `variant_key`, so a locus named in three
  tables is counted three times and asked once. Over-counting costs a publisher a `422` they can
  argue with; under-counting costs the deployment the rate limit it cannot buy back.
- The `422 too_many_variants` message now says "enrichment subject(s)" rather than "variants".

### Also

- **Free from upstream**: `heteroplasmy.csv` joined the enricher's subject list, so such a module
  resolves at all now (previously it enriched to nothing, and 0.5.3's new warning would have named a
  gap no tool could close).
- Incidental transitive bumps came with the lock refresh: **starlette 1.4.1 → 1.6.0**, platformdirs
  4.11.0 → 4.11.2, typing-inspection 0.4.2 → 0.4.3. Full suite green on all of them.

## [0.11.2] — 2026-08-10

Adopts `just-dna-compiler` / `just-dna-enricher` **0.5.2**. `just-dna-format` stays at **0.5.0**:
like 0.5.1, this was a two-package network-tier release that touched no model, parquet column or
manifest field, which is what makes it patch-legal inside the closed 0.5 digest window. Nothing about
a published artifact's identity changes, so no republish and no reindex.

### An empty `clin_sig_conflicts` now says which empty it is

`clin_sig_conflicts: []` meant two opposite things — "compared everything, nothing disagreed" and
"never compared" — rendered identically, with `would_publish: true` beside them. A deployment with no
ClinVar snapshot, or with `REGISTRY_ENRICH_VERIFY_CLINSIG=false`, was reporting a clean cross-check it
had never run.

- **`enrichment.clin_sig_not_checked`** on `/check`: `null` when the check ran, else `not_requested`,
  `no_snapshot`, or the enricher's prose for a module that declares it was drafted from the very
  snapshot the check reads (making the comparison a value against itself, and its zero structurally
  guaranteed). Structured, because a CI job needs a token to compare rather than a sentence to match.
- **The same reason in prose** on `enrichment.notes`, and on a failed publish's `warnings` — rendered
  from one helper beside the conflicts it qualifies, so the two can never diverge.
- **`not_requested` is reported here although the enricher's own CLI suppresses it.** There it is the
  author's `--no-verify-clinsig` echoed back; here it is a server setting the publisher cannot see.
- Never counts against `would_publish`, and must not start to: a check the *operator* disabled or has
  no snapshot for is not a defect in the module.

### What came for free from 0.5.2

- **The ClinVar panels are publishable in bounded time.** A batch coordinate lookup was
  `(chrom=? AND start=? AND ref=? AND alt=?) OR …`, which DuckDB cannot fold into a hash probe, so it
  scanned every row per allele — upstream measured a 297-gene panel at two hours and 12% CPU, which
  reads as a deadlock, against 0.21s for the temp-table join that replaced it. This is the tier the
  publish path's threadpool worker and `enrich_timeout_seconds` were sized against.
- **The tautology skip is where most of that check's cost was**: upstream measured 27.1s → 2.6s on a
  7,818-row provider-drafted panel, for a zero that was never evidence.
- `--no-resolve` with a `resolution.csv` present now warns instead of succeeding with no coordinate on
  any row. The registry always passes `resolve_with_ensembl=True`, so this cannot fire here; the floor
  is 0.5.2 anyway, since it is the only compiler-side change this tier could observe.
- `_cache_dir` loads `.env` itself, fixing a first-resolve-in-the-process asymmetry the registry was
  structurally immune to (`config.py` loads `.env` at import). `available_references` passes
  `load_dotenv_file=False`, which no longer covers the whole ladder; the docstring now says so rather
  than claiming a suppression that is no longer complete.

## [0.11.1] — 2026-08-10

### The dry runs now accept what the publish accepts

`POST /versions/import` has always taken a compressed spec archive; `/validate` and `/check` took
only loose multipart parts. Since `max_upload_bytes` bounds the bytes on the wire, that split meant
a large module could be **published but never rehearsed**: the three ClinVar panels are 34–180 MiB
authored, so the raw form is a `413` on every route, and the compressed form existed on exactly the
routes that write. A dry run that cannot accept the input the publish accepts predicts nothing.

- **Both pre-flight routes take `archive=`** (`.tar.gz` / `.zip`), resolved through the same guarded
  extraction the import route uses, including a nested module root so `tar czf spec.tar.gz spec/`
  works. Sending `files=` and `archive=` together is `422 ambiguous_upload`.
- **SDK + CLI**: `RegistryClient.validate(…, pack=True)` / `.check(…, pack=True)` compress a spec
  directory client-side, and either method accepts a path that already *is* an archive.
  `registry-client validate|check … --pack` is the same thing from the shell. Packing reuses
  `gather_spec_files`, so compiled parquets and `manifest.json` are still never uploaded.
- **Measured, not asserted**: packed, the panels are 2.2 MB (cancer), 1.8 MB (cardio) and 10.2 MB
  (pathogenic) — all comfortably inside the unchanged 25 MiB bound.

**`max_upload_bytes` stays at 25 MiB, and that is the point.** It mirrors the HAProxy request-body
cap in front of the deployment, so the registry answers an oversized body with its own structured
`413 upload_too_large` rather than letting the proxy cut the connection with something no client can
parse. Raising it does not raise the real ceiling — it moves the failure upstream and makes it
opaque. The proxy's limit is the constraint; the archive form is how a 180 MiB spec gets under it.

### Archive expansion is bounded (was: not at all)

0.11 added `max_upload_bytes` and checked it against an archive's *compressed* size, then extracted
whatever that became. Compression ratio is unbounded, so the archive route was the one path where a
25 MiB body could write arbitrarily much to disk — and widening it to two more routes without a
bound would have made that worse.

- New `max_extracted_bytes` (default **512 MiB**), summed from zip/tar member headers **before** any
  file is written, so a refusal leaves nothing behind. Over it → `413 archive_too_large`.
- Deliberately a separate knob from `max_upload_bytes`: reusing the transfer bound would have closed
  the hole by breaking the one route the large panels publish through (180 MiB extracted).

## [0.11.0] — 2026-08-08

Adopts `just-dna-format` **0.5.0** plus `just-dna-compiler` / `just-dna-enricher` **0.5.1**, and with
them the network tier the format grew in this release.

### Adopts 0.5.1 — the gated sources get a cache, and four workarounds are deleted

0.5.1 is a two-package network-tier patch (format stays at 0.5.0, since nothing in it touches a
model, a parquet or a manifest field). It answers the four RMs this repo filed during the 0.5 seam
audit, and adds the cache that makes a *hosted* `?pgx=` check legitimate rather than merely possible.

- **`?pgx=` is snapshot-first for every source (RM38).** PharmVar and CPIC were live-only, so the
  endpoint's real options were to fetch a source that forbids sale live, per request, on the
  operator's own acceptance and *personal* PharmVar key, or to skip. Both published rate figures are
  per IP, so a server multiplies its callers onto one allowance. Each leg is now snapshot → live →
  skipped-with-a-reason, `offline` means snapshot-only rather than "PGx is off", and
  `PgxCheck.routes` records which route answered, because a pinned file and a live API can differ by
  a release. New settings `REGISTRY_CPIC_CACHE` / `REGISTRY_PHARMVAR_CACHE`; **`REGISTRY_CLINPGX_SNAPSHOT`
  is renamed `REGISTRY_CLINPGX_CACHE`** for symmetry with the other five (free to rename — 0.11 is
  unreleased).
- **PharmVar no longer needs a key when a snapshot is present**, which is the configuration a public
  deployment wants: that key is non-transferable under PharmVar's terms §2, so serving third parties
  on it is the thing to avoid. It is also the one cache nothing publishes — the bulk data comes down
  under that same key — so `warm-caches` reports it as build-it-yourself rather than as a failure.
- **`registry warm-caches` covers all six snapshots**, in two groups, because they gate different
  things: resolution decides whether a *publish* works, PGx decides whether the *check* does. Only
  the resolution three are behind `enrich_require_cache` and the boot warning; folding the PGx ones in
  would have made a hosted PGx snapshot a condition of starting the server. `--pgx` opts in, and
  `--use` gates the two licence-gated pulls, because downloading is *taking* the data.
- **`src/just_dna_registry/retries.py` is deleted (RM42).** It walked the enricher's package at boot
  and assigned `policy.stop` on tenacity's objects. The floor is now
  `JUST_DNA_HTTP_RETRY_ATTEMPTS`, exported beside the other credentials and read per call — still a
  floor, so gnomAD and eutils keep their higher own defaults. `REGISTRY_HTTP_RETRY_ATTEMPTS` is
  unchanged for operators.
- **VRS coverage is the enricher's, not a recount (RM40).** `EnrichmentResult.vrs` carries the
  `MintResult` `enrich()` always computed and used to drop, so `services/enrich.py` no longer
  re-implements per-ALT slot counting — and cannot disagree with the manifest a publish stamps, which
  a new test asserts by doing both to one spec. It also brings `unmintable_reasons`, previously
  reachable only as a log line: surfaced on `VrsCoverage`, because "no refget table for GRCh37" is
  the tier's limit and a publisher shown only a shortfall would hunt for a mistake that is not theirs.
- **The ACMG check hands over a directory (RM41).** `verify_acmg_sf(spec_dir=…)` replaces loading
  `variants.csv` here through the compiler's *private* `_load_csv_rows` — which is now public as
  `load_csv_rows`, alongside `load_spec_variants`. The registry holds no copy of the empty-cell and
  build-injection rules, and in fact gained the second one: the hand-rolled call never re-stamped for
  a non-GRCh38 module.
- **The ClinGen dosage guard is gone (RM39).** It was the one pass with no `offline` parameter, so
  this file hoisted an `if not offline:` around it; it now takes the flag and reports
  `skipped_offline` itself.

### Changed
- **Publish is now enrich → compile strict, as two steps.** The enricher resolves rsIDs and writes
  `resolution.csv`; the compiler then consumes that file and never fetches for itself. This is the
  shape the format's constitution intends — what it forbids is the *compile path* importing the
  network tier, which is exactly what `compile_module(ensembl_cache=…)` does, so that parameter is
  gone from the registry entirely (it is deprecated upstream for removal at 1.0).
  **This is a breaking change for publishers.** `strict` refuses to emit a partial artifact when a
  variant is left without a genomic position, so an rsID-authored module that published on 0.4 now
  fails with `422 compile_failed` unless the server has a reference snapshot. That is the point —
  it is what makes `compiled_by=marketplace-server` worth trusting — but see the migration note.
- **`Settings.resolve_with_ensembl` is gone**, replaced by `compile_strict` + the `enrich_*` block.
  In 0.5 that flag gated the entire resolution path rather than just network lookups, so leaving it
  at its old default would have made the whole adoption a silent no-op. A stale
  `REGISTRY_RESOLVE_WITH_ENSEMBL` in a deployment's `.env` now logs a warning at boot rather than
  being swallowed.
- **`module.version` is no longer stripped.** 0.4 made the `module:` block `extra="forbid"` and the
  registry dropped the key to keep the pre-0.4 corpus importable; 0.5 turned it back into a real
  advisory field, so it is now *normalized* instead — an unquoted YAML integer (`version: 3`, which
  the entire legacy corpus has) is quoted, and the format coerces it to SemVer while recording the
  original. The registry still stamps `Identity.version`, which always wins.
- **Adopted the compiler's canonical `content_signature`** in place of the registry's own
  manifest-inputs Merkle root. It hashes the authored rows *as parsed* — `defaults:` folded in, the
  declared build included — so it survives a reformat, a row reorder, and a recompile against a
  different reference. `src/just_dna_registry/content.py` is deleted.
- **The SDK's new methods return Pydantic models rather than dicts.** The direction of travel for
  the rest of the client.

### Added
- **`POST /modules/{ns}/{name}/validate`** — validate a spec server-side without publishing. Returns
  findings, stats, the content signature, and any versions already built from identical data. A
  finding is a `200`, not a `422`.
- **`POST /modules/{ns}/{name}/check`** — the full publish dry run, including the network-tier checks
  (reference allele, `clin_sig` vs ClinVar, rsID currency, VRS coverage, optional gnomAD frequencies
  / literature / ACMG). Returns `would_publish`. Rate-limited hard and backed by a process-wide
  concurrency gate: the upstreams are unauthenticated and throttle by IP, so an overspend penalises
  the deployment rather than the caller, and gnomAD offers no key to raise the ceiling.
- **`?pgx=` on `/check`** — authored `function_status` against PharmVar, CPIC, ClinPGx and ClinGen
  dosage, plus **`?declared_use=`** (and `REGISTRY_DECLARED_USE`) gating all four. Every PGx upstream
  forbids sale, so on the default `unstated` each is skipped with a reason rather than queried;
  `commercial` is refused at acquisition with `422 license_refused`. PharmVar has no separate switch —
  the presence of `PHARMVAR_API_KEY` is the switch, so it cannot disagree with reality.
- **Content-signature lookup** on `GET`/`POST /modules/lookup` (`?signature=`), so a publisher can
  pre-check dedup *before* uploading. Requested by the format in `PROPOSAL_0_4_1.md`.
- **Trust and licensing facets** on cards and versions: `resolution` (mode, `fully_resolved`,
  `trusted`, VRS coverage) and `licensing` (tri-state `commercial_use`/`redistribution`, per-layer
  share-alike lists). `trusted` is deliberately nullable — `null` means the version predates the 0.5
  contract, which is not the same as untrustworthy.
- **`registry warm-caches`** — provision the reference snapshots enrichment needs. Dry-run doubles as
  a health check.
- **`registry rederive-signatures`** — the one-time content-signature migration, with a split/merge
  collision report and a refusal to apply a merge without `--allow-merges`.
- **`registry revalidate --strict-check` / `--recompile-check`** and a new `strict_blocked` status,
  so an operator can measure what a strict flip would cost *before* flipping it.
- **`registry upgrade --limit`**, and automatic detection of versions that predate the 0.5 contract
  (so the catalog migration is `--apply` rather than a `--force` people forget).
- **SDK**: `content_signature`, `is_published`, `lookup_by_signature(s)`, `validate`, `check` — plus
  `health()` and `issue_jwt_token()`, closing the two endpoints that had no client method.
- **CLI**: `registry-client validate` / `check` / `signature`. Note `signature --lookup` inverts
  `find-by-hash`'s exit code: it is a pre-publish gate, so a match is the failure.

### Fixed
- **The SDK dropped `genome_build` on import.** `import_module`'s `display` dict was filtered
  through a hardcoded five-key tuple, so the one form field that is *inside* `artifact.digest` never
  left the client: an SDK import of a bare GRCh37 archive was reversed as the GRCh38 default, minting
  `variant_key`s against the wrong assembly. Nothing downstream catches it — the recompile is
  internally consistent and `verify_manifest` re-derives the same wrong digest. `registry-client
  import-module --genome-build` too. The raw-HTTP path had been correct and tested since 0.11; only
  the wrapper was short, which is the half the webui and CLI call.
- **`versions()` could only ever see the first page.** The endpoint is paged server-side and the
  wrapper sent neither `page` nor `per_page`.
- **`list_modules(**filters)` is now fully named and keyword-only.** A server ignores a query param
  it does not know, so a misspelled facet was not an error — it came back as a *wider* result set
  that looks like a working search. `registry-client list` grew the filters it was missing
  (`--genome-build`, `--namespace`, `--owner`, `--license`, `--featured`) and paging.
- **SDK↔API parity is now asserted structurally**, not left to review: `test_client_sdk.py` compares
  the OpenAPI surface against a table of wrapping client methods, so a new route fails the suite by
  name. It also checks that every pre-flight query flag is spellable from both the SDK and the CLI —
  the drift that recurs, since each new enrichment pass adds one and a flag the client cannot send
  reads as a clean report on a question nobody asked.
- **Authenticated path traversal on the multipart publish path.** `spec_dir / filename` was written
  with no containment check, while the archive path had been guarded since it was written — so a part
  named `../../../x` escaped the temp directory. All four upload routes now share one bounded,
  containment-checked reader.
- **No upload bounds existed.** Added `max_upload_bytes` (25 MiB) and `max_spec_files` (64), checked
  from the spooled part sizes *before* anything is read.
- **Every JWT caller shared one rate-limit bucket.** `_rate_identity` keyed on the bearer's first 16
  characters, and every HS256 token begins `eyJhbGciOiJIUzI1`. Now keyed on the resolved account.
- **PGx-only modules could not be published, revalidated, or upgraded.** Three services hardcoded a
  `(module_spec.yaml, variants.csv, studies.csv)` triple that has been incomplete since format 0.3.
  Composition is the compiler's rule now; `specfiles.py` is the single recognized-file set.
- **Upgrade silently dropped every 0.5 sidecar.** It carried `manifest.inputs`, which by construction
  excludes `resolution.csv` and the fact tables — losing licence facts and, with them, the resolution
  table a strict recompile needs.
- **Two modules differing only in `defaults.curator` hashed equal** (RM37), so a genuinely distinct
  module could be refused as a duplicate. Fixed by the canonical signature.

#### From the 0.5 seam audit

A pass over every call into `just-dna-format` / `just-dna-compiler` / `just-dna-enricher`, against
those packages' own docs and their live signatures. Six findings, all in this repo.

- **`?frequencies=`, `?literature=` and `?acmg=` on `/check` raised `NameError`.** The router exposed
  all three; the functions they dispatch to did not exist anywhere in the package. Nothing caught it
  because no test had ever passed the flags — so they are now implemented, and each has one.
- **Every optional pass built its own enricher clients.** The outbound pacing that holds us inside
  gnomAD's 10-per-60s and NCBI's 3-per-second budgets lives *on the client object*, so a frequency
  pass with a fresh `GnomadClient` started its interval from zero and doubled the rate the resolution
  chain in the same request had just been paced at. All passes now take the shared bundle.
- **The publish path did neither.** It built fresh clients *and* took no concurrency permit, so on a
  deployment with `REGISTRY_ENRICH_OFFLINE=false` two concurrent publishes egressed at twice the
  intended rate against an IP-scoped budget with no key to raise it. Publish now shares the bundle
  and takes a permit from the same gate `/check` uses — but only when it will actually reach the
  network, since serializing an offline publish behind a limit of 1 would buy nothing.
- **An offline `?pgx=` skipped ClinPGx**, on the reading that the whole PGx family is online-only.
  That is true of PharmVar, CPIC and ClinGen and false of ClinPGx, which is snapshot-based and takes
  no `offline` argument at all — so a deployment with a snapshot built was skipping a check it could
  have completed with zero egress.
- **A legacy GRCh37 archive imported as GRCh38.** `genome_build` reaches a compiled module through
  `manifest.json` and no parquet column, so a bare parquet archive reverses to the format's default —
  and the build decides the identity key, so the recompile minted `ga4gh:VA.…` ids naming a base the
  module never carried, with a moved digest and nothing downstream able to notice. `import` takes a
  `genome_build` form field; the manifest still wins when the archive has one.
- **`?declared_use=` was passed through unvalidated**, so `non-commercial` — the enricher CLI's own
  hyphenated spelling — reached a gate whose entire job is that an undeclared purpose means *do not
  fetch*. Now `422 invalid_declared_use`.

Four upstream API asymmetries the same audit surfaced were filed as RM39–RM42 in
`just-dna-format`'s `docs/PROPOSAL_0_5_1.md`. **All four shipped in `just-dna-enricher` /
`just-dna-compiler` 0.5.1, and the workarounds are gone** — see *Adopts 0.5.1* below.

#### Publish became the idle lane

Following from the audit, and a behaviour change worth reading before deploying with
`REGISTRY_ENRICH_OFFLINE=false`.

- **Publish queues for an enrichment permit instead of failing on a full gate, with no deadline.**
  A dry run has someone waiting on the answer, so a full gate stays a fast `503`; a publish has
  nobody waiting and an upload already spent, and `503` there means re-uploading a module over a
  condition that clears in seconds. Publish is correspondingly exempt from
  `enrich_timeout_seconds` and `enrich_max_variants` — both were always `/check`-only bounds, and
  the variant cap is really about the frequency pass, which publish never runs. **Raise your client
  and reverse-proxy timeouts to match.**
- **A queued publish holds no threadpool worker.** It waits in the coroutine, so a backlog cannot
  starve the fixed pool that `/check` and every other blocking handler need in order to run. This
  is the concession that actually bites; the rest are scheduling hints.
- **A running publish gets its own niced thread**, discarded afterwards, rather than a shared
  worker. It has to be disposable: raising a thread's nice value is unprivileged and *lowering it
  back is not*, so a pooled worker niced once could never be restored and would hand the penalty to
  whichever request it served next — quite possibly the `/check` this exists to protect.
  `REGISTRY_PUBLISH_NICE` (default 10), `REGISTRY_ENRICH_IDLE_QUIET_SECONDS` (default 5).
- **Deference is at entry only, and the docs say so.** Once a publish is enriching it keeps the
  permit until it finishes and a concurrent `/check` still gets `503`. Nothing can preempt it —
  `enrich()` is one opaque call and Python cannot interrupt a thread. Real preemption needs a job
  queue with a broker, which is the horizontal-scaling answer rather than this one.
- **The enricher's outbound retry ceiling is raised to 5 attempts at boot**
  (`REGISTRY_HTTP_RETRY_ATTEMPTS`). It already retried — tenacity, exponential jitter, paced
  *before* the retry so an extra attempt spends a budget slot rather than bursting past it — but at
  `stop_after_attempt(3..4)` baked into import-time decorators, tuned for an author at a terminal
  who would rather see the failure than wait. Unattended server work wants the opposite. Raised
  only, never lowered, and the nine clients are **discovered** rather than listed, so one added
  upstream is covered; a test asserts the walk still finds them all.

### Migration
Run both, in order, in the same maintenance window:

1. `registry warm-caches --apply` — publish now *requires* enrichment. A server with no snapshot
   cannot publish an rsID-authored module at all.
2. `registry rederive-signatures --apply` — until this runs, pre-0.5 versions carry an empty
   signature and drop out of the dedup gate (safe, but incomplete).

Then, before enabling strict: `registry revalidate --recompile-check` reports which existing modules
a strict flip would stop accepting. `REGISTRY_COMPILE_STRICT=false` is the escape hatch while you
work through them.

**Bump clients to 0.5 first.** The version guard already treats a 0.x minor as a breaking contract
change, so a 0.4 client against a 0.5 server is refused — and the first symptom otherwise is a
blanket publish rejection with no obvious cause. Note also that 0.5 re-baselined `variant_key` onto
the VRS allele identity, so every recompiled module gets a new `artifact.digest`. Predecessors stay
published and verifiable; a pinned client is unaffected.

## [0.10.0] — 2026-07-15

### Changed
- **Adopted `just-dna-format` / `just-dna-compiler` 0.4** (pins `>=0.4.0`). 0.4 is a contract minor —
  the parquet schema and `artifact.digest` move — so the version-mismatch guard now requires client
  and server to both run `0.4` (mixed 0.3/0.4 pairs are rejected with an actionable message). New
  authored columns and the frozen `variant_key` flow through the server recompile automatically.

### Added
- **Structured per-version `authorship`** (format RM14) rides the manifest end to end: a
  `module_spec.yaml` `authorship:` block is recorded into the manifest (out of `artifact.digest`) and
  surfaces on the detail endpoint's inline `latest_manifest`, so consumers can route scrutiny by
  author-kind. No DB or API-model change — it flows through the whole-manifest projection.
- **`strip_registry_owned_keys`** on the server compile path. 0.4 made the `module:` block
  `extra="forbid"`, which rejects the registry-owned `module.version` (and `namespace`/`owner`/
  `canonical_id`) that every pre-0.4 spec archive carried. The server drops that set from the authored
  block before validate/compile on **publish, import, and upgrade**, and before the `revalidate` drift
  check — so importing/upgrading the pre-0.4 corpus keeps working and a legacy `module.version` alone
  is not misread as un-fixable drift. Byte-preserving on a clean spec; kept permanently.

- **Cross-name content dedup on publish** (`409 duplicate_content`). Publish/import now rejects a
  spec whose data is already published under a *different* `(namespace, name)`, so the same module
  can't be re-listed under another name. It keys on a name-independent signature over the data inputs
  (`variants.csv`/`studies.csv` hashes, excluding `module_spec.yaml`) — `artifact.digest` can't gate
  this because the module name is baked into the compiled parquets, so a rename yields a different
  digest. A collision under the *same* module (a later version with unchanged data) is still allowed.
  New `versions.content_hash` column (backfilled from stored manifests on migration) +
  `Repository.find_versions_by_content`.

- **`registry upgrade --force` / `--trim`** for migrating the catalog onto the 0.4 parquet shape.
  `--force` (alias `--recompile`) re-emits an already-on-contract module in the current schema even
  with no 0.3 drift (non-lossy). `--trim` drops columns *and* `module_spec.yaml` keys 0.4 now rejects
  (older schemas only warned) so a legacy spec compiles — LOSSY, so it requires `--force`; a version
  with such offenders and no `--trim` is reported *blocked*, never crashing. New
  `prepare_version_upgrade` + `offending_columns`/`trim_unknown_columns` and `offending_yaml_keys`/
  `trim_unknown_yaml_keys` in `services/upgrade.py`. Registry-owned `module:` keys are excluded from
  the trim (the always-on strip handles them).

### Dependencies
- Added `pyyaml` to the `server` extra (the publish path now parses `module_spec.yaml` directly to
  normalize registry-owned keys).

## [0.9.1] — 2026-07-10

### Added
- **`latest` version sentinel** for downloads. `registry-client download <ns> <name> latest <dest>`
  (and `--tarball`) resolves the module's current latest non-yanked version server-side; the SDK's
  `download`/`get_tarball` accept `"latest"` too (via `RegistryClient.resolve_version`).

### Fixed
- **The 0.9 rename silently moved the default DB path** `data/marketplace.db` → `data/registry.db`
  (the rebrand sweep hit the default string in `config.py`), orphaning existing local-backend
  catalogs. **Recovery:** `mv data/marketplace.db data/registry.db` (or set
  `REGISTRY_DB_PATH=data/marketplace.db`). New **startup guard** (`validate_db_path`): the server now
  **refuses to boot** if the configured DB is absent but a non-empty legacy `marketplace.db` sits
  beside it, instead of silently serving an empty catalog — with a message telling you to `mv` or
  set `REGISTRY_DB_PATH`.
- **`export-keys` no longer creates a stray empty DB / crashes with `no such table`.** Read-only ops
  refuse a missing/empty DB with a clear message showing the **resolved absolute path** (and the
  legacy-`marketplace.db` hint when present), before `connect()` can create a stray file; they also
  run the additive migration so a pre-0.9 DB is brought up to schema before reading. `reset-db`
  prints the resolved absolute path in its confirmation. The DB-location knob is `REGISTRY_DB_PATH`
  (documented in `.env.template`).

## [0.9.0] — 2026-07-09

**Renamed `just-dna-marketplace` → `just-dna-registry`.** "Marketplace" implied a paid/commercial
component that doesn't exist; this is a package **registry** (publish/version/install, like
npm/PyPI/Docker), and the app-store-style *one-click-install UI* is the **Store** — a webui concern
(`WEBUI-STORE.md`), not this backend. Hard rename (no compat aliases — nothing hardwired it yet).

### Added
- **Org accounts + fine-grained RBAC.** A `type='org'` account is now a first-class entity with
  members (`org_members`) whose role cascades to every namespace the org owns. Roles are
  hierarchical **owner ⊃ admin ⊃ member** (was owner/contributor), assignable at the org level
  *and* per-namespace; the effective role on a namespace is the highest of the two. Capability model
  (`permissions.py`): member = publish + amend/yank **own**; admin = + amend/yank **any** + manage
  namespaces/members + curate; owner = + assign roles + settings. Gates are now a single live
  `require_capability` resolver. New endpoints: `POST /orgs`, `GET/POST/DELETE /orgs/{org}/members`,
  `PUT /orgs/{org}/members/{m}/role`, `PATCH /orgs/{org}/settings`, `POST /orgs/{org}/namespaces`;
  CLI `create-org` / `{add,remove,list}-org-member` / `set-funding`; client `create_org`,
  `org_members`, `add_org_member`, `set_org_role`, `remove_org_member`, `update_org_settings`,
  `create_org_namespace`.
- **Per-version author tracking** (`versions.published_by`), captured at publish — drives own-scoping
  and the author funding link.
- **Donation / funding links.** `accounts.funding_url` (public http(s)) on both user and org
  accounts; settable via `PATCH /auth/whoami` (+ `issue-key`/`set-funding`) and `PATCH
  /orgs/{org}/settings`. Module cards/detail surface **two** links: `author_funding_url` (the latest
  version's author) and `org_funding_url` (the owning org).
- **Fixed the amend/logo/yank gap:** these said "Owner-only" but only required membership; they are
  now capability-gated (own for a member, any for admin+).
- **Admin ops for keys + reset.** `registry export-keys [-o file]` / `registry import-keys <file>`
  dump/restore the auth graph (accounts + API keys + namespaces + memberships) — for backup or a
  preprod→prod migration (the export holds live tokens; keep it secret). `registry reset-db`
  wipes the catalog (modules/versions/stars/reviews) but **keeps accounts + API keys** by default
  (`--wipe-keys` to clear them too); gated behind a typed **`RESET`** confirmation, and it never
  touches artifact storage. The Ed25519 signing key is a PEM file (`REGISTRY_SIGNING_KEY`), not in
  the DB — copy it directly to reuse across envs; `reset-db` leaves it alone.

### Changed
- **RBAC role rename `contributor` → `member`** (migrated in place). ⚠️ **Tightening:** an old
  contributor could amend/yank *any* version; a `member` is own-only. Re-grant `admin` to preserve
  broad rights. Versions published before 0.9.0 have no recorded author, so only admin+ can
  amend/yank them.
- Package `just-dna-registry`; module `just_dna_registry`; CLIs `registry` / `registry-client`;
  env vars `REGISTRY_*`; client class `RegistryClient` (+ `RegistryError`); version headers
  `X-Registry-*` and the `/version` field `registry`; discovery scheme `registry://`.
- **Consumers must update** (hard rename): the `registry://` source scheme + package/CLI/env names in
  just-dna-lite / discovery, and the live domain (`module-registry.just-dna.life`).
- **Retained deliberately:** the internal trust token `compiled_by="marketplace-server"` (a
  just-dna-format constant enforced by `verify_manifest`) is **unchanged** — it's not user-facing,
  and pivoting it would invalidate every published manifest until re-baked. Retire at the next
  format major cleanup. Server-side Ed25519 signing is unaffected (`REGISTRY_SIGNING_KEY`; the key
  is a PEM file, never hashed/stored in the DB — reuse it across envs to avoid re-signing).

## [0.8.1] — 2026-07-09

### Added
- **Userpic.** Optional `avatar_url` on the account (public http(s) URL) — settable via
  `PATCH /auth/whoami` and `issue-key --avatar-url`, returned by `whoami`. `""` clears it.
- **`RegistryClient` now mirrors the full API** (was the webui-publishing blocker). New methods:
  `whoami` / `update_profile`; `star` / `unstar`; `reviews` / `review` / `delete_review` /
  `highlight_review`; `yank` / `unyank`; `members` / `add_member` / `remove_member`; `groups`; and
  `catalog_stats(namespace=None, group=None)` — client-side aggregation of the card fields, since
  there's no dedicated stats endpoint. Previously these were HTTP-only (raw `client._http`).
- **Test infra:** `pytest-asyncio` (`asyncio_mode = "auto"`); the client SDK suite now drives the
  real app in-process (no stubbed HTTP) via Starlette's ASGI transport, bridging the sync client
  onto a worker thread.

### Fixed
- **Upgrade no longer re-upgrades a superseded version (immutability bug).** `registry upgrade`
  re-publishes a drifted version's spec as a *new* PATCH, but the original is immutable and stays
  drifted — so once `1.0.0` had produced `1.0.1`, every subsequent run minted another patch
  (`1.0.2`, `1.0.3`, …) from the same un-upgraded `1.0.0`, and `revalidate` flagged `1.0.0`
  `upgradable` forever. Now **only a module's latest non-yanked version is upgrade-eligible**: an
  older version masked by a newer one is skipped by `upgrade` and reported as **`superseded`** (not
  `upgradable`/`needs_upgrade`) by `revalidate` (`is_latest_version` in `services/upgrade.py`). A
  future contract that drifts the *latest* still upgrades it once.

## [0.8.0] — 2026-07-09

Listing groups + reviews/audits + account profiles — additive, registry-layer catalog features.
No contract change (pins stay `>=0.3.0`); `just-dna-format` is untouched. New tables/columns are
created idempotently by `init_db`, so a live catalog upgrades in place.

### Added — listing groups
Server-owned namespace grouping behind the webui's tabs. Membership is defined server-side (not in a
consumer) so the webui, the CLI, and any client agree on what each tab contains.
- **`?group=` on `GET /modules`** — `all | featured | curated | popular | new | test`, each a preset
  over the existing primitives: `featured`→`featured=true`, `curated`→has an owner-highlighted review,
  `popular`→`sort=popular`, `new`→`sort=recent`, `all`→everything. A group wins over the equivalent
  raw `sort`/`featured` params.
- **Test/sandbox isolation.** Namespaces matching `REGISTRY_TEST_NAMESPACE_PATTERN` (default
  `^(sandbox|test)([-_]|$)`) are classified `test`: surfaced only under `?group=test` and **hidden
  from every other tab** (including the default listing). A test space stays reachable by exact
  `?namespace=`. The regex is server config, never a client-supplied param (consistency + no ReDoS
  surface).
- **`GET /api/v1/modules/groups`** — discovery endpoint returning `[{key, label, description}]` so a
  UI renders tabs from server truth instead of hardcoding.
- Client CLI: `registry-client list --group <tab>`.

### Added — reviews & audits
A registry-layer social record about a published version. **Not a module feature: the manifest is
untouched** (reviews are mutable social data; the manifest is the immutable, content-addressed
artifact).
- **Open, version-scoped reviews.** `PUT/DELETE /api/v1/modules/{ns}/{name}/versions/{v}/reviews`
  (bearer) — anyone authenticated posts one review per version: a `rating` (1-5) plus an optional
  audit `verdict` (`verified|concerns|rejected`) and `notes`. Re-posting replaces (one per account
  per version). `GET .../reviews` (and `GET /modules/{ns}/{name}/reviews` across versions) list them,
  highlighted first. Anonymous reads.
- **Owner highlight (SO accepted-answer style).** `PUT/DELETE
  .../versions/{v}/reviews/{reviewer}/highlight` — the **namespace owner** highlights the good
  reviews; any number may be highlighted ("the more the merrier"). A highlighted review is the trust
  signal that `?group=curated` and the card `curated` flag key on (and, once a reputation system
  lands, will accrue to the reviewer as demonstrated expertise).
- **Card fields** `review_count`, `avg_rating` (mean 1-5, null when unreviewed), and `curated` (has a
  highlighted review).

### Added — account profiles
The `accounts` row is the single user primitive (auth stays token-based; no separate `users` table).
- **`email`** (private — returned only from `whoami`, unique when set) and **`display_name`** (human
  name, distinct from the `name` handle) columns, plus a GitHub-style **`type`** discriminator
  (`user` | `org`) so one identity primitive can be a person or an organization.
- **`PATCH /api/v1/auth/whoami`** — the account edits its own `email`/`display_name` (omitted fields
  unchanged; `""` clears; duplicate email → `409 email_taken`). `whoami` now returns `type`,
  `display_name`, `email`. `type` is set at creation by the admin CLI, not self-editable.
- `registry issue-key` gains `--email`, `--display-name`, `--type user|org`.

### Note
- Grouping operates over the **module listing** (which modules show per tab). A namespace-browse view
  (list spaces with aggregate stats) was considered and deferred — not needed for the tabbed listing.
- Reviews are **version-scoped**: an audit vouches for specific bytes; a new version starts
  un-highlighted. Editing a review leaves the owner's highlight untouched.

## [0.7.1] — 2026-07-08

Adopts **just-dna-format / just-dna-compiler 0.3.0** (pins bumped to `>=0.3.0`) and adds the
automation and the client/server guard that a contract bump needs. The 0.3 columns are additive and
the server recompiles every spec, so published modules gain them on their next publish with no
migration.

### Added
- **`registry upgrade`** (+ `services/upgrade.py`) — back-populates the additive 0.3 axes
  (`direction`, `stat_significance`, `clin_sig`, and a trimmed `state`) from the legacy
  `state`/ClinVar booleans by applying the format's own `VariantRow.upgraded()` derivation, then
  re-publishes as the next PATCH through the normal server-side compile path. Dry-run by default;
  `--apply` publishes; `-n`/`-m` scope it. The predecessor is never mutated, the transform is
  idempotent, and the logo carries forward (logs/provenance do not — they describe the predecessor).
- **Server/client version-mismatch guard.** The server advertises its versions — `GET
  /api/v1/version` (`{api, registry, format, compiler}`) plus `X-Registry-Version` /
  `X-Format-Version` / `X-API-Version` on **every** response — and the client sends its own as
  request headers. Before publish/import/download the client calls `assert_compatible()` and raises
  `VersionMismatchError` (409) with an actionable message when the API version or the
  `just-dna-format` contract can't interoperate (same MAJOR; and same MINOR while `0.x`, since a 0.x
  minor moves the parquet schema / `artifact.digest` — the 0.2→0.3 case). A differing registry
  *app* version is **not** fatal (the API is path-versioned). Escape hatch
  `REGISTRY_SKIP_VERSION_CHECK=1` (or `RegistryClient(check_version=False)`);
  `registry-client version` prints both sides and the verdict. Logic in `version.py`.

### Changed
- **`revalidate` now reports `ok` / `upgradable` / `needs_upgrade` / `skipped`.** Because the 0.3
  columns are additive, a legacy module still *validates* — the new `upgradable` status flags a
  version whose 0.3 axes can be losslessly back-populated (re-publish with `registry upgrade`),
  distinct from `needs_upgrade` (fails the current validator). `--set-flag` marks both.
- Contract pins `just-dna-format` / `just-dna-compiler` → `>=0.3.0`.
- Coding-standards doc (`CLAUDE.md`): logging policy switched to stdlib `logging` (Eliot is being
  retired); the new `version.py` / `client.py` follow it.

## [0.6.0] — 2026-07-08

Community & discovery features. No `just-dna-format`/`just-dna-compiler` change (pins stay `>=0.2.0`).
All schema changes are additive `ALTER`s / new tables applied idempotently by `init_db`, so an
existing live catalog upgrades in place — a pre-0.6 single-owner namespace is backfilled as an
`owner` membership automatically.

### Added
- **GitHub-style stars.** `PUT`/`DELETE /api/v1/modules/{ns}/{name}/star` (auth) toggle a favourite;
  the stargazer count and the caller's `starred_by_me` appear on the card, and `?sort=stars` ranks
  by count. Idempotent (starring twice keeps one star). A `module_stars` table is the source of
  truth; `modules.stars` is its maintained cache.
- **Namespace membership (owner / contributor).** Namespaces are no longer single-owner. A
  `namespace_members` join table grants access: both roles publish/amend/yank, but only an **owner**
  can add/remove members, promote to owner, or revoke access. `GET/POST/DELETE
  /api/v1/namespaces/{ns}/members` (owner-gated mutations; last owner cannot be removed) and ops
  commands `registry add-member|remove-member|list-members`. Revocation is **namespace-scoped**
  (removes the membership), not a global API-key kill.
- **Popularity.** `modules.views` (bumped on a module-detail view) and `modules.search_hits` (bumped
  for every module surfaced in a search page) blend into `?sort=popular`.
- **Download & last-updated refinements.** Per-version download counts (`VersionSummary.downloads`);
  artifact-file fetches via `.../files/<parquet>` now count as downloads (so presigned/CDN redirects
  are counted while log/provenance/logo fetches are not); a distinct module-level `created_at`
  (first publish) surfaced on the card alongside `updated_at`. (Download counts and `updated_at`
  themselves already existed since 0.x — this release refines them.)

### Note
- New sort keys: `?sort=stars|popular` (in addition to `downloads|recent|name`).
- New rate-limit category `social` (star toggles), configurable via `REGISTRY_RATE_SOCIAL_PER_MIN`
  (default 30/min).

## [0.5.0] — 2026-07-07

Accommodates **just-dna-format / just-dna-compiler 0.2.0** (pins bumped to `>=0.2.0`). The DB stores
each version's whole `manifest.json`, so the new manifest fields round-trip with **no schema
migration**; this release *surfaces* and *serves* them.

### Added
- **Structured provenance + gene-panel surfacing.** A published spec's `provenance.json` (per-variant
  rationale) is compiled, hashed, and served at `.../files/provenance.json`; the manifest carries the
  lean `provenance` summary. A `panel` (gene-panel) declaration and `display.icon_set` round-trip and
  appear on the module card.
- **ClinVar stat surfacing.** `CardStats` gains `clinvar_count` / `pathogenic_count` / `benign_count`.
- **Module logo.** A published `logo.{png,jpg,jpeg}` is compiled out of `artifact.digest`, served at
  `.../files/<logo>`, included in the download tarball, and exposed as `logo_url` on the card
  (consumers fall back to `icon`/`icon_set` when absent).
- **`POST .../versions/{version}/logo`** — owner-scoped logo replacement, mirroring `amend-changelog`.
  Metadata-only: the artifact/digest — and any signature over it — stay immutable, so **no version
  bump**. Client `amend_logo(...)` + `registry-client amend-logo`.
- **Optional Ed25519 signing (SPEC §5).** Set `REGISTRY_SIGNING_KEY` to an Ed25519 private-key PEM
  and the server signs each version's `artifact.digest`; `GET /api/v1/pubkey` serves the public key
  for clients to pin. `VersionSummary.signed` flags signed versions; `client.download(...,
  public_key=...)` enforces a pinned key. Unset (default) → unsigned, 0.4 behaviour unchanged.

## [0.4.5] — 2026-07-07

### Added
- **`GET /health` now reports `version` and `storage`** — so you can confirm which build is live
  without shell access to the box (`{"status":"ok","version":"0.4.5","storage":"hf"}`). The version
  is read from installed package metadata (`importlib.metadata`), not hardcoded — the FastAPI
  `app.version` (and `/openapi.json`) track it automatically on every bump.

### Note
- This does **not** change the large-publish path. A publish still couples one HTTP connection to
  the full server-side compile (~90 s for genome-wide modules); if that connection is severed
  (proxy header-timeout, or the worker dying — e.g. OOM on a 674k-variant compile) the client sees
  `RemoteProtocolError: Server disconnected`. Decoupling publish (`202` + background compile + poll)
  is tracked in ROADMAP 0.5.

## [0.4.4] — 2026-07-07

### Added
- **`registry remove-version <ns> <name> <v>`** — ops-only hard delete of a *single* version
  (row + facet rows + artifacts), recomputing the module's latest. Complements the whole-module
  `remove-module` and per-version `yank` — for surgically dropping one bad/partial version so it can
  be re-uploaded. `repo.delete_version(...)`.

## [0.4.3] — 2026-07-07

### Fixed
- **Publish no longer blocks the event loop.** `compile_module` (CPU-heavy — up to minutes for
  large modules) now runs in a worker thread (`run_in_threadpool`) instead of synchronously in the
  async handler. Previously a big publish froze the whole server for the duration and the
  connection was dropped mid-request (`RemoteProtocolError: Server disconnected`), even though the
  compile eventually finished with 201. Fixes publishing large modules (e.g. `pathogenic`, ~89 s).
- SQLite `busy_timeout=5000` to absorb brief write contention now that publishes run concurrently.

### Changed
- Client HTTP timeout default 120 s → **600 s**, and env-configurable via `REGISTRY_TIMEOUT`.

> Deployment note: a reverse proxy in front of the server (Caddy) must also allow long upstream
> responses for large publishes; otherwise it will cut the connection before the compile finishes.

## [0.4.2] — 2026-07-07

### Added
- **Amend changelog** — `PATCH /modules/{ns}/{name}/versions/{v}` updates a published version's
  changelog (metadata only; the artifact/digest stay immutable — not a re-publish). Owner-only,
  `append` option. Client `amend_changelog(...)` + CLI `amend-changelog`.

## [0.4.1] — 2026-07-07

### Added
- **Optional JWT sessions** — `POST /auth/tokens` exchanges a static API key for a short-lived JWT,
  also accepted as a bearer. Backwards-compatible: static keys always work; JWT is off unless
  `jwt_secret` (≥32 bytes) is set (`501 jwt_disabled` otherwise). Config: `jwt_secret`,
  `jwt_ttl_seconds`.

### Removed
- **Prebuilt-parquet upload / "trust-but-verify" mode** — dropped as planning legacy. It existed to
  avoid bundling the compiler, but the server recompiles from spec, so there's no prebuilt artifact
  to ingest. (Reproducibility, if ever needed, is better checked via parquet frame-shape +
  canonically-sorted content than byte digests.)

## [0.4.0] — 2026-07-07

Moderation, ops hardening, HuggingFace storage, and the webui page deliverable.

### Added
- **Featured namespaces** — `featured` flag; featured modules float to the top of every listing,
  `?featured=true` restricts, cards carry `featured`. Admin CLI `feature`/`unfeature`.
- **Blacklisted namespaces** — hidden from default `GET /modules`/search; reachable via
  `?namespace=`, `?include_blacklisted=true`, or direct detail. Admin CLI `blacklist`/`unblacklist`.
  New list filters: `namespace`, `featured`, `include_blacklisted`.
- **Key revocation** — `registry revoke-key` / `revoke-account`.
- **Rate limiting** (SPEC §7) — in-memory token buckets per caller × category on
  search/download/publish; `429 rate_limited` + `Retry-After`. Config: `rate_limit_enabled`,
  `rate_publish_per_hour`, `rate_download_per_hour`, `rate_search_per_min`.
- **`HfStorage` backend** — HF dataset repo (`data/{ns}/{name}/{version}/…`); commit writes,
  `HfFileSystem` reads, `302` to HF `resolve` URLs. Select with `storage_backend=hf`.
- **Docs** — `WEBUI-STORE.md` (registry-page deliverable for the webui).

### Migrations
- `namespaces.featured` / `namespaces.blacklisted` columns (idempotent, in-place).

### Deferred (see ROADMAP 0.4)
- Ed25519 signing, presigned PUT, prebuilt "trust-but-verify" mode, JWT/OAuth + orgs, download
  analytics. → 0.5: Postgres, FTS5/search. Excluded: S3/MinIO.

## [0.3.0] — 2026-07-07

Community-first, self-service onboarding — publish from the just-dna-lite UI without leaving the app.

### Added
- **Install-id proof-of-work** (`installid.generate_install_id` / `validate_install_id`, exported
  at top level) — the lite app mints one at first run; SHA-256 with ≥ `install_id_difficulty`
  (default 20) leading zero bits. Deters random/bulk spambot ids; O(1) to verify.
- **Self-registration** — `POST /api/v1/auth/register {install_id, account}` mints an account +
  API key (one per install-id). Gated by `allow_self_register` (default on).
- **Namespace claim** — `GET /api/v1/namespaces/{ns}` (availability) + `POST /api/v1/namespaces`
  (claim), up to `namespaces_per_account` (default 5) per account; `409 namespace_taken` /
  `403 namespace_limit_reached`.
- **Batch digest lookup** — `POST /api/v1/modules/lookup {digests:[…]}` (cap `lookup_batch_max`) to
  classify many local modules at once.
- **Client + CLI** — `RegistryClient.register / namespace_available / claim_namespace /
  lookup_by_digests`; `registry-client register | namespace-available | claim-namespace`.
- Provenance: `registry-client publish` now **stamps** the returned manifest into the local spec
  dir so a module is discernible as published-by-you (no `module_spec.yaml` change).
- Config: `allow_self_register`, `install_id_difficulty`, `namespaces_per_account`,
  `lookup_batch_max`.

### Changed
- DB: `accounts.install_id` (unique, nullable) added via an idempotent in-place migration.

## [0.2.1] — 2026-07-07

### Added
- **HF token startup guard** — when `storage_backend=hf`, the server validates on startup that the
  configured HF token is present, valid, and has **write** access to the dataset repo, and exits
  with code `1` otherwise. No-op for the local backend.
- Docs: `API-REFERENCE.md` (exhaustive REST reference), `CLIENT.md` (Python + CLI surface),
  `CHANGELOG.md`.

## [0.2.0] — 2026-07-07

Client-first packaging + a live deployment at <https://module-registry.just-dna.life>.

### Changed
- **Client-first library layout.** The default install is now the reference **client** only
  (deps: `httpx`, `typer`, `python-dotenv`, `just-dna-format`); `from just_dna_registry import
  RegistryClient`. The server (FastAPI app, `just-dna-compiler`, storage, admin CLI) moved to
  the **`server` optional extra** — `pip install just-dna-registry[server]`.
- Depends on the published PyPI packages `just-dna-format>=0.1.0` + `just-dna-compiler>=0.1.0`
  (no local path sources).

### Fixed
- `GET /modules/{ns}/{name}` (detail) now returns the **full** `stats.genes` list (SPEC §8.3);
  only list/search cards truncate to the top 3.

## [0.1.0] — 2026-07-06

Initial registry service (internal builds; superseded by 0.2.0 packaging).

### Added
- **Read / catalog API** — `GET /modules` (search `q`, facet filters `category`/`gene`/
  `genome_build`/`owner`/`license`, `sort=name|downloads|recent`, pagination), module detail,
  version list, full manifest.
- **Publish (server-side recompile)** — `POST …/versions` takes a multipart **spec** upload; the
  server runs `validate_spec` + `compile_module(compiled_by="marketplace-server")`, fills the
  registry manifest fields, stores the version, and indexes it. Guards: `401` auth, `403`
  namespace ownership, `422 invalid_version`, `409 version_exists`, `422 {invalid_spec|compile_failed|
  name_mismatch}`.
- **Archive import** — `POST …/versions/import` accepts a **zip/tar.gz**: a spec archive is
  recompiled directly; a legacy parquet-only archive is reverse-engineered (`reverse_module`, with
  client-supplied display metadata) then recompiled. Path-traversal-safe extraction.
- **Download + integrity** — `…/versions/{v}/download?format=files` (per-file `{name,url,sha256,
  size}`) and `?format=tarball` (streamable `tar.gz` of the whole version); `…/files/{path}` serves
  any manifest-listed file (parquet, log, input) or `302`-redirects. Verify-then-install via
  `just_dna_format.verify_manifest`.
- **Provenance logs over the API** — `…/versions/{v}/logs` lists per-version run logs (top-level
  `*.log` + a `logs/` per-role subtree), fetched through the files endpoint.
- **Digest lookup** — `GET /modules/lookup?digest=` returns published versions matching an
  `artifact.digest` (dedup / "already published?").
- **Auth** — static API-key bearer; `GET /auth/whoami`; namespace ownership gate on writes.
- **Yank / un-yank** — `POST …/versions/{v}/yank`; drops from default listings + `latest`, keeps
  the artifact fetchable.
- **Version-scoped storage** (`{ns}/{name}/{version}`) behind a `StorageBackend` interface;
  `LocalStorage` shipped (`HfStorage` pending). `artifact.digest` remains the content identity.
- **Debug logging** behind `REGISTRY_DEBUG` — request tracing, always-on exception tracebacks,
  and Eliot-structured publish/import step logs (one `task_uuid` per request).
- **Reference client** (`RegistryClient`) + **`registry-client` CLI** (list, download
  [+`--tarball`], publish, import-module, find-by-hash, update-module-version).
- **Admin CLI** (`registry`) — `serve`, `init-db`, `issue-key`, and ops-only hard removal
  `remove-module` / `remove-namespace` (purges DB rows + artifacts, frees the namespace; not yank).
- `.env.template`, `docs/SPEC.md`, `docs/ROADMAP.md`.

[0.8.1]: #081--2026-07-09
[0.9.1]: #091--2026-07-10
[0.9.0]: #090--2026-07-09
[0.8.0]: #080--2026-07-09
[0.7.1]: #071--2026-07-08
[0.6.0]: #060--2026-07-08
[0.5.0]: #050--2026-07-07
[0.4.5]: #045--2026-07-07
[0.4.4]: #044--2026-07-07
[0.4.3]: #043--2026-07-07
[0.4.2]: #042--2026-07-07
[0.4.1]: #041--2026-07-07
[0.4.0]: #040--2026-07-07
[0.3.0]: #030--2026-07-07
[0.2.1]: #021--2026-07-07
[0.2.0]: #020--2026-07-07
[0.1.0]: #010--2026-07-06
