"""
API request/response models (SPEC §8). Distinct from the `ModuleManifest` contract: these are the
catalog's card/detail/version shapes, projected from stored manifests.
"""

import re
from typing import Any

from just_dna_format.manifest import ModuleManifest, Stats
from pydantic import BaseModel, Field, field_serializer, field_validator


class PublishedManifest(ModuleManifest):
    """What `POST .../versions` answers: the published manifest, and what the publish had to say about it (0.45)."""

    #: Never dumped: a caller that writes the answer to disk as the module's `manifest.json` must not add a key to it.
    publish_notes: list[str] | None = Field(
        default=None, exclude=True,
        description=(
            "What this publish changed, found or could not check, one line each: what it rewrote in the spec, the "
            "enrichment's findings (a reference allele that does not match, a retired rsID, a check that did not run "
            "and why). The lines a refused publish carries, on one that passed. About this run, so the stored "
            "`manifest.json` never holds it. `null`: not known (a server before 0.45, or a lost answer recovered)"
        ),
    )


class ImportedManifest(PublishedManifest):
    """What `POST .../versions/import` answers: the published manifest, and what the import could not carry (0.40).

    `import_notes` is about this import and not about the module, so the stored `manifest.json` never holds it."""

    import_notes: list[str] = Field(
        default_factory=list,
        description=(
            "What reversing a parquet-only archive dropped, in upstream's words: today, the verification records its "
            "manifest carried, which no parquet holds. Empty for a spec archive, where nothing is reversed"
        ),
    )


class CardStats(BaseModel):
    """Stats shown on a module card (genes truncated; full list lives in the manifest)."""

    variant_count: int = 0
    study_count: int = 0
    gene_count: int = 0
    genes: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    # Upstream's own words for what each count is over (rows, not variants; both tiers of a pair), read off
    # its model so the two cannot drift: the bare names were misread as variant counts (upstream S123, RM299).
    clinvar_count: int = Field(default=0, description=Stats.model_fields["clinvar_count"].description)
    pathogenic_count: int = Field(default=0, description=Stats.model_fields["pathogenic_count"].description)
    benign_count: int = Field(default=0, description=Stats.model_fields["benign_count"].description)
    clin_sig_variant_counts: dict[str, int] | None = Field(
        default=None,
        description="Distinct variants per ClinVar tier in the current version's authored "
        "`variants.csv` (format 0.8), every tier upstream counts, zeros included. null when the "
        "version was compiled before 0.8 and nothing was counted, which is not zero of each (the "
        "manifest spells that `{}`). Over `variants.csv` only.",
    )


class ResolutionInfo(BaseModel):
    """How well a version's variants were pinned to the genome, and how far to trust that (0.5).

    `mode` is the *policy* the compile ran under; `fully_resolved` is the *outcome*. They are kept as
    separate axes on purpose — a best-effort compile that happened to resolve everything is a
    different thing from a strict one, and collapsing them loses which.
    """

    mode: str | None = Field(default=None, description="strict | best_effort | null (legacy)")
    fully_resolved: bool = False
    trusted: bool | None = Field(
        default=None,
        description=(
            "Whether this version is fully-baked. false when the compiler reported a table that no "
            "VCF can join by position (rows with no chrom+start); otherwise `mode == strict or "
            "fully_resolved`. null = we cannot say — the version predates the contract, or it has no "
            "`variants.csv`, which makes `fully_resolved` an empty all() rather than a verdict."
        ),
    )
    vrs_alleles: int = 0
    vrs_alleles_identified: int = 0
    vrs_complete: bool | None = Field(
        default=None, description="null when there are no alleles — complete-out-of-zero is vacuous"
    )
    # ── 0.6 counters (RM44 / S31 / S33). `null` is *not measured*, and never `0`. ──
    #
    # Every one of these is `null` on a version compiled before 0.6, and `0` is a real answer for
    # each: "no variant rows were resolved", "this module carries no positional table", "resolution
    # found no one-to-many expansion". Coalescing the two would say something false about an existing
    # catalog — that a 1,482-row PGx artifact has no positional rows — which is the vacuous
    # `fully_resolved` failure re-made inside the fields written to close it.
    resolution_subjects: int | None = Field(
        default=None,
        description=(
            "Variant rows `fully_resolved` was evaluated over, after rsID expansion. Read it beside "
            "`fully_resolved`: `true` over `0` subjects is an empty all(), not a verdict. null = the "
            "version predates 0.6 and did not count."
        ),
    )
    positional_rows: int | None = Field(
        default=None,
        description="Rows across pharm_variants/haplotypes/heteroplasmy. 0 = no such table; null = not counted.",
    )
    positional_rows_placed: int | None = Field(
        default=None,
        description=(
            "Of those, how many carry chrom+start and therefore join to a VCF by position. Complete "
            "is `placed == rows` — parts rather than a ratio, so a shortfall's size is visible."
        ),
    )
    expanded_keys: int | None = Field(
        default=None,
        description="Authored identities that resolved onto more than one locus (null = not counted).",
    )
    expanded_rows: int | None = Field(
        default=None,
        description=(
            "Rows those keys became. Only one member per genotype can match; the difference from "
            "`expanded_keys` is **not** the count of non-matching rows."
        ),
    )
    sources: list[str] = Field(
        default_factory=list,
        description=(
            "Reference sources the resolution consulted. Populated on every surface since 0.19; "
            "through 0.18 a version-list row always reported `[]` regardless of the manifest, so an "
            "empty list there meant 'not projected' and 'none consulted' indistinguishably (S14)."
        ),
    )
    signature: str | None = Field(
        default=None,
        description=(
            "`compilation.resolution_signature` — the fact signature over what resolution decided. "
            "It moves when an upstream source revises an answer while `content_signature` stands "
            "still, which makes it the field a cross-version comparison keys on. Populated on the "
            "version list since 0.19 (S14); `null` means the version carries none, not that it was "
            "not read."
        ),
    )


class LicensingInfo(BaseModel):
    """What the module's sources permit, from `sources.csv` (0.5).

    Every permission is **tri-state**, and `null` is not `false`: a source whose terms could not be
    established has not been shown to permit anything, and has not been shown to forbid it either.

    The per-layer lists exist because only the **annotation** layer taints. A source consulted purely
    to look up a coordinate contributed a fact every reference reports identically, so marking the
    whole module share-alike for it would be a false positive.
    """

    commercial_use: bool | None = None
    redistribution: bool | None = None
    share_alike_layers: list[str] = Field(default_factory=list)
    noncommercial_layers: list[str] = Field(default_factory=list)
    nonredistributable_layers: list[str] = Field(default_factory=list)
    unknown_terms_sources: list[str] = Field(default_factory=list)
    licenses: list[str] = Field(default_factory=list)
    attributions: list[str] = Field(default_factory=list)
    declared_uses: list[str] = Field(default_factory=list)


class DraftedSource(BaseModel):
    """One source an author's own tables were drafted from, as the module's licensing ledger records it (0.43, S24)."""

    source: str = Field(description="The ledger's `source`, e.g. `clinvar`")
    dataset: str | None = Field(
        default=None,
        description="The release it was drafted from, in whatever spelling was recorded; `null`: the ledger names none",
    )


class WeightingInfo(BaseModel):
    """What the module says its authored `weight` column means (0.6, RM92). All three free text.

    Rendered **verbatim**, never parsed and never normalized. Upstream chose free text deliberately —
    a closed vocabulary would have had to enumerate scales nobody has surveyed — so any tidying here
    would be this catalog inventing a taxonomy the format refused to invent.

    **An absent block means the module has not said, which is not the same as "the weights are
    comparable".** That distinction is the entire point of the block existing: `weight` is a bare
    float with no unit column, every module means something different by it, and until 0.6 the
    artifact had no way to say so. A consumer aggregating weights across modules should read absence
    as *do not*.
    """

    scale: str | None = None
    method: str | None = None
    note: str | None = None


class GwasEffectsInfo(BaseModel):
    """The GWAS Catalog effect-size sidecar's facets (0.6, RM90).

    **`units` and `without_effect_allele` are surfaced beside `row_count`, not behind it**, on
    upstream's explicit warning that a row count alone reads as confidence. They are what tell a
    reader whether these effects are usable at all:

    * more than one entry in `units` means the betas are on **different scales** and must not be
      pooled — one real variant in the reference corpus carries twelve distinct unit spellings across
      62 traits, three of which are spellings of "SD";
    * `without_effect_allele` counts associations the Catalog published without establishing which
      allele carries the effect (it writes `rs4149056-?`) — 42 of 195 on that same module. Those rows
      are real evidence and cannot be used as a weight in any direction. They are counted rather than
      filtered precisely so that neither dropping them nor keeping them can happen by accident.

    This is **not** a substitute for the authored `weight`, and a consumer must not treat it as one:
    the two are different methodologies, and `weight` is positive-is-protective while a GWAS beta is
    positive on its effect allele.
    """

    row_count: int = 0
    variant_count: int = 0
    with_effect_allele: int = 0
    without_effect_allele: int = 0
    measures: list[str] = Field(default_factory=list)
    units: list[str] = Field(default_factory=list)
    traits: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    datasets: list[str] = Field(default_factory=list)


class VerificationCheck(BaseModel):
    """One check, and what putting it produced. Every field is the publisher's claim — see below."""

    check: str
    subjects: int = 0
    findings: int = 0
    skipped: str | None = Field(
        default=None,
        description="Why the check did not run. null = it ran. `subjects: 0` with no reason is a "
        "check that ran and had nothing to look at, which is not the same as one that was skipped.",
    )
    detail: str | None = None
    source: str | None = None
    release: str | None = None
    checked_at: str | None = None
    # Format 0.8 (RM292): the check names its witness. All four are upstream's, carried verbatim and
    # null on a record written before 0.8.
    checked_source: str | None = Field(
        default=None,
        description="Where the values the check read came from: `authored`, or the source they were "
        "copied from. null when nothing established it.",
    )
    witness_source: str | None = Field(
        default=None, description="The source(s) the values were compared against, `+`-joined."
    )
    independence: str | None = Field(
        default=None,
        description="Upstream's `independent` | `self_consistent`, derived from the two fields above; "
        "null when either is unstated. A string, not our copy of the vocabulary: a member added "
        "upstream must not fail this response.",
    )
    undecided: int | None = Field(
        default=None,
        description="Rows the check's tolerance left without a verdict: outside `subjects`, so an "
        "abstention does not read as agreement. null for a check with no tolerance class.",
    )
    drafted_copies: int | None = Field(
        default=None,
        description="Rows left out of the comparison because they were copied from the very release they would be "
        "compared with (format 0.13): outside `subjects`. 0 = none were copies; null = not reported, which is every "
        "record written before 0.13 and every skipped check.",
    )
    missing_ref_count: int | None = Field(
        default=None,
        description="On `reference_allele` alone (format 0.14): located rows that state no reference base, so nothing "
        "could be compared; outside `subjects`. It also stands beside `skipped: nothing_to_check`, where no row stated "
        "one. 0 = every located row states one; null = not reported.",
    )
    agreement_is_evidence: bool | None = Field(
        default=None,
        description="Ours, read off `independence`: true when the witness is independent of where the "
        "values came from, so agreement supports them; false when the check compared a value with the "
        "source it was copied from (`self_consistent`), where agreement proves nothing about the value "
        "and only a disagreement says something (that the source moved); null when it cannot be said.",
    )
    written_here: bool | None = Field(
        default=None,
        description="Ours (0.42): true when this registry's own enrichment run wrote the record; false when it "
        "arrived with the uploaded spec, so it is the publisher's word; null when that was not recorded (published "
        "before 0.42, or carried by an upgrade from a version that was).",
    )


#: `independence` members whose agreement this service reports as evidence, or not. Any other value,
#: today or added upstream later, is *cannot say*, never a guess.
_AGREEMENT_IS_EVIDENCE: dict[str, bool] = {"independent": True, "self_consistent": False}


def agreement_is_evidence(independence: str | None) -> bool | None:
    """Whether a check's agreement counts as evidence for the value, from upstream's `independence`."""
    return _AGREEMENT_IS_EVIDENCE.get(independence) if independence is not None else None


class VerificationInfo(BaseModel):
    """Whether anything this module asserts was ever *checked* (0.6, RM45) — as a claim, not a verdict.

    **Absent reads as *nothing was said*, never as *passed*.** Upstream marks every field of the
    manifest block untrusted for that reason, and the block is also absent when an attestation no
    longer matches the bytes it was made against, which reads correctly the same way.

    **How much of this is ours, measured rather than assumed** (pinned by
    `tests/test_specfiles.py::test_a_check_record_is_the_publishers_word_unless_this_servers_run_wrote_it`):

    * **Every record is the publisher's word unless this server's run wrote it, and `written_here` says
      which** since 0.42 (upstream's RM613; null for a version published before it). Through 0.38.7 this
      said a check this server runs "cannot be forged", which was false. Publish runs enrichment itself, and a record it writes as `ran` displaces whatever arrived
      under the same name. A record it writes as *skipped* (`offline`, `not_requested`,
      `nothing_to_check`, `no_reference`) does not: an uploaded `ran` record that binds the authored
      bytes publishes as sent (upstream's RM72). Production skips `genome_build_agreement` offline on
      every publish, so that one is always the uploader's when it says `ran`. Such records are also
      real answers (an author's own live `rsid_currency` run), so none is stripped. `producer` and
      `checked_at` are the uploader's to set too, so neither tells the two apart.
    * A check **this server does not run** survives verbatim and is unverifiable. Nothing here
      produces `acmg_secondary_findings`, so a fabricated one is carried into the manifest as sent.
      That is the residual surface and the reason nothing in this block is presented as a registry
      verdict.
    * `closed` is **hash-bound, not signed**: the compiler recomputes the binding against the authored
      bytes and drops the whole closure when it does not match, so a closure cannot outlive an edit.
      But the binding is computable by anyone holding the files, so `closed: true` is the publisher's
      word like every other field here, and `closed_by` is free text (measured 2026-11-10; this said
      "cannot be claimed by editing a JSON file" until then).
    * Since enricher 0.8.3 (RM423) a check this server does not run survives only from a document
      bound to the uploaded bytes; records bound to other bytes do not outlive the server's own run.

    Deliberately **not** a card facet and deliberately not a filter. A registry that let you sort by
    someone else's unverifiable pass would be lending it our credibility, which is the one thing this
    surface must not do.
    """

    closed: bool = Field(
        default=False,
        description="A closure survived the compiler's re-binding: a human declared this module "
        "final and the authored bytes have not moved since. The one field here with a check behind it.",
    )
    closed_at: str | None = None
    closed_by: str | None = Field(
        default=None, description="Free text. Who they say they are, not who they are."
    )
    producer: str | None = Field(
        default=None, description="Tool and version that last wrote the attestation. Untrusted."
    )
    produced_at: str | None = None
    checks: list[VerificationCheck] = Field(default_factory=list)


class ClinSigConcordanceInfo(BaseModel):
    """The clinical-significance concordance record's facets (format 0.7, RM130).

    **Three counters, and rendering only the first is the failure this block is shaped against.**
    `row_count` alone reads as confidence — *this module checked N subjects* — while what a reader
    needs is which way the check went. `opposed_count` is the disagreement that crosses the
    pathogenic/benign line, which is the finding worth acting on; `unchecked_count` is the subject an
    authority could not be consulted about, so the comparison is *incomplete* rather than clean. A
    shrinking record with a rising `unchecked_count` is a missing snapshot on the deployment that
    enriched it, not an improving module, and only the pair says which.

    That is this repo's sibling-field rule arriving in somebody else's block: a value two opposite
    histories can produce needs the field that says which happened. Both counters are carried for
    exactly that reason and neither is optional to render.

    **No consensus field, deliberately, and none is computed here.** Upstream omits one because
    resolving a split needs a weighting model the format does not have; inventing one at the catalog
    layer would publish a judgement as a fact. `authorities` says who was asked and the paired
    `clin_sig_authority_calls` table says what each of them answered — which authority spoke is data,
    never a rank.
    """

    row_count: int = Field(description="Contested subjects recorded, one per (variant_key, genotype)")
    call_count: int = Field(
        description=(
            "Rows in the paired per-authority detail table. Equal to `row_count` at one authority and "
            "higher above it, which is what makes the record's growth with N visible without counting"
        )
    )
    opposed_count: int = Field(
        description="Subjects where two calls sit in opposite camps rather than merely differing"
    )
    unchecked_count: int = Field(
        description=(
            "Subjects where an authority could not be consulted — incomplete, never clean. Read it "
            "beside `row_count`: a small record with a large value here checked almost nothing"
        )
    )
    authorities: list[str] = Field(
        default_factory=list, description="Who was consulted, sorted. Not a ranking"
    )
    datasets: list[str] = Field(
        default_factory=list, description="The authority releases the calls were read from"
    )
    concordance_states: list[str] = Field(
        default_factory=list, description="`authority_concordance` values present in the record"
    )
    authored_positions: list[str] = Field(
        default_factory=list, description="`authored_position` values present in the record"
    )


class FactTablesInfo(BaseModel):
    """Which derived fact tables a version carries, for the card and the search filters (0.6).

    Presence only — the counts and facets live on the detail, because a card is a grid cell and a
    reader scanning one wants "does this module carry GWAS effects at all", not 195. `weighting` is
    here for the same reason and is the odd one out in kind: it is authored rather than derived, and
    what it flags is that the module **said** what its weights mean. The last three (0.46) are authored tables too:
    without them a module that is only an ancestry panel shows `variant_count: 0` and reads as empty.
    """

    gene_validity: bool = False
    clinical_assertions: bool = False
    gwas_effects: bool = False
    frequencies: bool = False
    weighting_declared: bool = False
    heritability: bool = Field(default=False, description="Cited shares of a trait explained by inheritance (format 0.16)")
    condition_facts: bool = Field(default=False, description="Cited population figures about a condition (format 0.16)")
    ancestry_panel: bool = Field(
        default=False,
        description="An ancestry reference panel (format 0.16). Its sites are the panel's, never findings about a person",
    )


class SpeciesInfo(BaseModel):
    """Which organism a version is about (0.44, format 0.14), as `just_dna_format.manifest.module_species` reads it."""

    species: int | None = Field(
        default=None,
        description="NCBI taxon id. `null` means it cannot be said: match such a module against no genome",
    )
    name: str | None = Field(default=None, description="The author's label for the taxon, e.g. `Canis lupus familiaris`")
    source: str = Field(
        default="unknown",
        description=(
            "Where the taxon comes from: `stated` (the module names it), `pre_0_14_default` (compiled before format "
            "0.14 and says nothing, so human), `genome_build` (read off a build upstream knows) or `unknown`. A value "
            "not named here is one a later format added"
        ),
    )


class ModuleCard(BaseModel):
    """One entry in the list/search grid (SPEC §8.2)."""

    namespace: str
    name: str
    title: str
    description: str = Field(
        description="The **authored** subtitle, `module.description`, exactly as the spec carries it"
    )
    short_description: str | None = Field(
        default=None,
        description=(
            "The registry-held **override** of the subtitle a listing shows (format 0.7, RM133), at "
            "most 240 characters. `None` means the module has no override and a renderer shows "
            "`description` unchanged — which is not the same as an override set to the empty string, "
            "a deliberate blank. Held beside the module rather than in the spec so that amending it "
            "leaves `module_spec.yaml`'s bytes, and therefore `manifest.inputs`, `content_signature` "
            "and every closure over them, untouched. Render it as `short_description ?? description`"
        ),
    )
    icon: str
    icon_set: str = "fomantic"
    color: str
    logo_url: str | None = None  # served logo, when the module ships one; else fall back to icon
    latest_version: str | None
    genome_build: str
    species: SpeciesInfo = Field(default_factory=SpeciesInfo)
    license: str | None
    owner: str | None
    stats: CardStats
    downloads: int
    stars: int = 0
    views: int = 0
    created_at: str = ""  # first-publish time (distinct from updated_at)
    updated_at: str
    starred_by_me: bool = False  # true when the authenticated caller has starred this module
    featured: bool = False
    review_count: int = 0
    avg_rating: float | None = None  # mean 1-5 rating across reviews, None when unreviewed
    curated: bool = False  # ≥1 owner-highlighted `verified` review from outside the namespace (0.32, S33)
    author_funding_url: str | None = None  # latest version's author's donation link
    org_funding_url: str | None = None  # owning org's donation link (when the namespace is org-owned)
    # Projected from the latest version's manifest, the same way `stats` is (0.11).
    resolution: ResolutionInfo = Field(default_factory=ResolutionInfo)
    licensing: LicensingInfo = Field(default_factory=LicensingInfo)
    # Which derived fact tables the latest version carries (0.6 adoption). Presence only; the
    # facets that decide whether the data is *usable* are on the detail, where there is room to
    # render them honestly.
    facts: FactTablesInfo = Field(default_factory=FactTablesInfo)


class VersionSummary(BaseModel):
    """One entry in a version list (SPEC §8.4)."""

    version: str
    artifact_digest: str
    content_signature: str | None = Field(
        default=None,
        description=(
            "The version's name-independent data identity — `manifest.content_signature`, the value "
            "`409 duplicate_content` is keyed on. Beside `artifact_digest` deliberately: the digest "
            "names the compiled **bytes** and moves whenever a recompile restamps a timestamp, while "
            "this moves only when the authored data does, so 'did the content change between these "
            "two versions' is the question only this one answers. Added in 0.19 (S14), so that "
            "question costs one list call rather than one manifest fetch per version. `null` for a "
            "pre-0.5 manifest that carries none."
        ),
    )
    genome_build: str | None = Field(default=None, description="The assembly this version's coordinates are on")
    species: SpeciesInfo = Field(default_factory=SpeciesInfo)
    compile_success: bool
    yanked: bool
    signed: bool = False  # carries an Ed25519 signature over artifact.digest (SPEC §5)
    needs_upgrade: bool = Field(
        default=False,
        description=(
            "Set only by `registry revalidate --set-flag`: the stored spec fails the current contract. "
            "It is not whether `registry upgrade` would re-publish this version, and `false` does not "
            "mean current; `GET /upgrade/status` answers that."
        ),
    )
    # Per-compile, so it belongs on the version rather than the module (0.11). Read from the
    # projected columns, not by parsing `manifest_json`, so a version list gains no per-row parse.
    resolution: ResolutionInfo = Field(default_factory=ResolutionInfo)
    downloads: int = 0  # per-version download count (0.6.0)
    created_at: str
    changelog: str
    manifest_url: str
    toolchain: dict[str, str] | None = Field(
        default=None,
        description="The library releases that wrote this version's bytes (`compilation.toolchain`, "
        "format 0.8): `python` and `polars` today. null for a version compiled before 0.8, which "
        "recorded nothing: unknown, never an empty toolchain.",
    )
    digest_moved_by_toolchain: bool | None = Field(
        default=None,
        description="Against the previous version by semver, when the two carry the same "
        "`content_signature` and different `artifact_digest`s: true when a different toolchain wrote "
        "them (a polars release moves parquet bytes with the data unchanged), false when the same "
        "toolchain did (something else moved the bytes). null when there is no previous version, the "
        "content differs, the digests agree, or either side recorded no toolchain.",
    )


class ModuleDetail(ModuleCard):
    """Module detail: card + readme + full versions + inline latest manifest (SPEC §8.3).

    The three 0.6 blocks are projected here rather than onto the card, and each for its own reason.
    `verification` is an unverifiable third-party claim that must never be sortable; `gwas_effects`
    needs `units` and `without_effect_allele` rendered beside its count or the count misleads; and
    `weighting` is free prose that a grid cell would have to truncate into something the author did
    not write. All three are projected from the **latest** version's manifest, exactly as `stats`,
    `resolution` and `licensing` already are, so they describe the same version the card does.
    """

    readme: str
    versions: list[VersionSummary]
    latest_manifest: ModuleManifest | None
    verification: VerificationInfo | None = None
    weighting: WeightingInfo | None = None
    clin_sig_concordance: ClinSigConcordanceInfo | None = None
    authority_precedence: list[str] = Field(
        default_factory=list,
        description=(
            "The authorities this module's curator weighted, most-trusted first (format 0.7, RM134) "
            "— served **verbatim and computed with nowhere**. Nothing in the format derives a verdict "
            "from it and neither does this service: the first entry is not a winner, and reading it "
            "as one beside `clin_sig_concordance` would resolve a split the format deliberately "
            "leaves open. Empty means the module has not said, which is not the same as saying the "
            "authorities weigh equally. Shown where `weighting` and `authorship` are shown, because "
            "it is the same kind of statement: what the curator brought to the module, in their words"
        ),
    )
    gwas_effects: GwasEffectsInfo | None = None
    drafted_from: list[DraftedSource] | None = Field(
        default=None,
        description=(
            "Each source the latest version's authored tables were drafted from, with its release as recorded "
            "(0.43): the licensing ledger's rows on the `annotation` layer. The ledger travels with the spec, so this "
            "is the publisher's word, and a row may be written by hand. It carries no verdict: nothing here says a "
            "newer release exists. `[]`: there is a ledger and it names no such source. `null`: cannot say (the "
            "version has no ledger, the server has not read it yet, or the detail was read from a store)"
        ),
    )

    @field_serializer("latest_manifest")
    def _latest_manifest_as_stored(self, manifest: ModuleManifest | None) -> Any:
        """Without the fields the stored document never held, which an older format's reader refuses (`stored_manifest`)."""
        return manifest.model_dump(mode="json", exclude_unset=True) if manifest is not None else None


class Page[T](BaseModel):
    """Paginated envelope: `{items, total, page, per_page}`."""

    items: list[T]
    total: int
    page: int
    per_page: int


class NamespaceMembership(BaseModel):
    """One route by which the caller reaches a namespace it does not own (0.32, S31)."""

    namespace: str
    role: str = Field(description="`owner` | `admin` | `member` on this route")
    via: str = Field(description="`member` (an explicit grant) or `org:<org>` (an org the caller is in owns it)")


class OrgMembership(BaseModel):
    """An org the caller belongs to (0.32, S31), by its current handle."""

    org: str
    role: str


class WhoAmI(BaseModel):
    """Identity response for `GET /auth/whoami`. `email` is private — returned only here, to the
    account itself, never in public listings."""

    account: str  # the unique handle (used in URLs and as reviewer attribution)
    namespaces: list[str]
    type: str = "user"  # GitHub-style discriminator: `user` | `org`
    display_name: str | None = None
    avatar_url: str | None = None  # userpic (public http(s) URL)
    funding_url: str | None = None  # donation/sponsor link (public http(s) URL)
    email: str | None = None
    site_admin: bool = False  # registry-wide admin (0.28): owner on every existing namespace/org
    member_of: list[NamespaceMembership] = Field(
        default_factory=list,
        description=(
            "Every namespace the caller may act in without owning it (0.32): one row per route, so a "
            "namespace reached both ways is two rows and the higher role applies. `namespaces` keeps "
            "its meaning, the ones the caller owns. A site admin's reach is `site_admin`, not listed."
        ),
    )
    orgs: list[OrgMembership] = Field(default_factory=list, description="The orgs the caller belongs to (0.32)")


# Account identity vocab + light checks (regex-based, to avoid an email-validator / URL dep).
VALID_ACCOUNT_TYPES: frozenset[str] = frozenset({"user", "org"})
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HTTP_URL_RE = re.compile(r"^https?://\S+$")


class ProfileUpdate(BaseModel):
    """Body for `PATCH /auth/whoami` — the account edits its own profile. Omitted fields are left
    unchanged; an empty string clears a field. `type` is not self-editable (admin/creation-time)."""

    email: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None
    funding_url: str | None = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str | None) -> str | None:
        if v is None or v == "":  # "" clears the field
            return v
        if not _EMAIL_RE.match(v):
            raise ValueError("email must look like name@host.tld")
        return v

    @field_validator("avatar_url", "funding_url")
    @classmethod
    def _validate_http_url(cls, v: str | None) -> str | None:
        if v is None or v == "":  # "" clears the field
            return v
        if not _HTTP_URL_RE.match(v):
            raise ValueError("must be an http(s) URL")
        return v


class MemberEntry(BaseModel):
    """One member: an account and its role (`owner` | `admin` | `member`)."""

    account: str
    role: str


class MemberList(BaseModel):
    """Members of a namespace (`GET /namespaces/{ns}/members`)."""

    namespace: str
    members: list[MemberEntry]


class OrgMemberList(BaseModel):
    """Members of an org (`GET /orgs/{org}/members`)."""

    org: str
    members: list[MemberEntry]


class MergeAccountsRequest(BaseModel):
    """Body for `POST /admin/accounts/{account}/merge`. `apply` defaults to false, so a request that
    forgets it reports instead of acting — the listing is the moment to notice a wrong name."""

    into: str
    apply: bool = False


class AccountMerge(BaseModel):
    """What folding one account into another moved (or, on a dry run, would move)."""

    source: str
    into: str
    applied: bool
    namespaces: list[str] = Field(description="Namespaces whose ownership moved to `into`")
    namespace_memberships: int
    org_memberships: int
    versions: int = Field(description="Versions whose `published_by` now names `into`")
    stars_moved: int
    stars_collapsed: int = Field(description="Stars both accounts gave: one is kept")
    reviews_moved: int
    reviews_kept_on_source: int = Field(
        description="Reviews both accounts wrote on one version: `source`'s stays under its name"
    )
    keys_revoked: int
    snapshot: str | None = Field(
        default=None, description="Backup file name taken before an applied merge (name only)"
    )
    owner_versions: list[str] = Field(
        default_factory=list,
        description="Versions whose manifest `owner` names `source` and is (or would be) amended to "
        "`into` (0.28); outside the digest, so nothing changes identity",
    )
    owner_amended: int = 0
    owner_failed: list[str] = Field(
        default_factory=list, description="Versions whose amendment failed; the merge itself stands"
    )


class CatalogStats(BaseModel):
    """Totals over the modules a listing with the same `namespace` / `group` would show (0.28).

    The keys `RegistryClient.catalog_stats()` has always returned, computed by the server in one
    request rather than by the client paging the whole listing. Per-module figures are the card's:
    `variants`, `studies`, `genes` sum each module's latest-version counts, so a gene two modules
    carry is counted twice."""

    modules: int
    namespaces: int
    downloads: int
    stars: int
    views: int
    reviews: int
    curated: int = Field(description="Modules with at least one highlighted `verified` review from outside the namespace")
    variants: int
    studies: int
    genes: int


class RotateKeyRequest(BaseModel):
    """Body for `POST /auth/rotate` (0.34.1)."""

    revoke_others: bool = Field(
        False,
        description="Also revoke every other key of the account, for a key that leaked and whose copies "
        "cannot all be found. The new key is then the account's only one.",
    )


class RotatedKey(BaseModel):
    """`POST /auth/rotate`: the account's new API key, shown this once. The key that called is dead."""

    token: str = Field(description="The new API key; the one that made this request no longer works")
    account: str
    revoked: int = Field(description="Keys revoked: 1 (the caller's), or all the account had with `revoke_others`")


class RenameSelfRequest(BaseModel):
    """Body for `POST /auth/rename`: the caller's new handle. `dry_run` reports without acting."""

    name: str
    dry_run: bool = False
    allow_test_data: bool = False


class RenameAccountRequest(BaseModel):
    """Body for `POST /admin/accounts/{account}/rename`. `apply` defaults to false, as merge's does:
    a request that forgets it reports, and the listing is the moment to notice a wrong name."""

    name: str
    apply: bool = False
    allow_test_data: bool = False


#: The response header naming a namespace's current name (0.29): on a request whose path named an alias
#: and was served under the namespace it now points to, and on a `409 namespace_taken` refusing a claim
#: of an alias. A header, never the `detail` string, which clients compare with `==`.
ALIAS_HEADER = "X-Namespace-Current"


class NamespaceRenameRequest(BaseModel):
    name: str = Field(description="The namespace's new name")
    dry_run: bool = Field(True, description="Report what would move, change nothing")
    allow_test_data: bool = Field(
        False, description="Proceed although production refuses a test-prefixed name (0.14 rule)"
    )


class NamespaceVersionMove(BaseModel):
    version: str = Field(description="`old/name@version`")
    to: str = Field(description="`new/name@version`")
    files: int = Field(description="Files copied to the new storage path (none deleted from the old)")


class NamespaceRename(BaseModel):
    """What renaming a namespace changed (or, on a dry run, would change), 0.29.

    `identity.namespace` and `canonical_id` are registry-stamped and outside `artifact.digest`,
    `content_signature` and the signature, so amending them moves no identity and breaks no
    verification. The old name stays an alias: reads and publishes addressed to it land here."""

    namespace: str = Field(description="The namespace before this request")
    name: str = Field(description="The namespace after it")
    applied: bool
    aliases: list[str] = Field(
        description="Names this namespace answers to after the rename; each stays reserved to it"
    )
    modules: list[str] = Field(description="`new/name` of every module that moves")
    versions: list[NamespaceVersionMove] = Field(description="Every version that moves")
    copied: int = Field(0, description="Versions whose files were copied by this request (0 on a dry run)")
    failed: list[str] = Field(
        default_factory=list,
        description=(
            "Versions whose copy failed; nothing in the catalog moved, and the same rename run again "
            "finishes it"
        ),
    )
    warnings: list[str] = Field(default_factory=list)
    snapshot: str | None = Field(
        default=None, description="Backup file name taken before an applied rename (name only)"
    )


class AccountRename(BaseModel):
    """What renaming a handle changed (or, on a dry run, would change).

    `owner` is outside `artifact.digest`, `content_signature` and the signature, so amending it on a
    published manifest moves no identity and breaks no verification."""

    account: str = Field(description="The handle before this request")
    name: str = Field(description="The handle after it")
    applied: bool
    aliases: list[str] = Field(
        description="Retired handles the account holds after the rename; each stays reserved to it"
    )
    versions: list[str] = Field(
        description="`ns/name@version` whose manifest `owner` is (or would be) amended to `name`"
    )
    versions_unattributed: list[str] = Field(
        default_factory=list,
        description=(
            "Of `versions`, those with no recorded publisher (`registry upgrade` successors, and "
            "versions from before 0.9): amended because their `owner` names this account"
        ),
    )
    conflicts: list[str] = Field(
        default_factory=list,
        description="Versions whose `owner` names this account but another account published: left as they are",
    )
    modules: list[str] = Field(description="`ns/name` whose card `owner` changes")
    namespaces_renamed: list[str] = Field(
        default_factory=list,
        description=(
            "`old -> new` for the namespace spelled like the old handle, which this account owns and "
            "which renames with it (0.29); the old name stays its alias"
        ),
    )
    namespaces_kept: list[str] = Field(
        default_factory=list,
        description=(
            "Namespaces spelled like a handle of this account that did not rename, each with why "
            "(another account owns it, or the new name is taken)"
        ),
    )
    amended: int = Field(0, description="Versions amended by this request (0 on a dry run)")
    failed: list[str] = Field(
        default_factory=list,
        description="Versions whose amendment failed; running the same rename again finishes them",
    )
    warnings: list[str] = Field(default_factory=list)
    snapshot: str | None = Field(
        default=None, description="Backup file name taken before an applied rename (name only)"
    )


class CreateOrgRequest(BaseModel):
    """Body for `POST /orgs` — create an org account and seed the caller as its owner."""

    name: str
    allow_test_data: bool = Field(
        default=False, description="Accept a `test-` handle on production (0.46)"
    )


class RoleUpdate(BaseModel):
    """Body for `PUT /orgs/{org}/members/{m}/role`."""

    role: str


class OrgSettings(BaseModel):
    """Body for `PATCH /orgs/{org}/settings` — org profile edits (funding link, display, etc.)."""

    display_name: str | None = None
    avatar_url: str | None = None
    funding_url: str | None = None
    email: str | None = None

    @field_validator("avatar_url", "funding_url")
    @classmethod
    def _validate_http_url(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return v
        if not _HTTP_URL_RE.match(v):
            raise ValueError("must be an http(s) URL")
        return v


class StarStatus(BaseModel):
    """Star toggle result for a module (`PUT`/`DELETE .../star`)."""

    namespace: str
    name: str
    stars: int
    starred_by_me: bool


# Optional audit tier on a review (a correctness attestation about the reviewed version). A plain
# review omits it and is just a rating + notes.
VALID_VERDICTS: frozenset[str] = frozenset({"verified", "concerns", "rejected"})


class ReviewRequest(BaseModel):
    """Body for posting a review/audit of a version — a 1-5 rating plus an optional audit verdict."""

    rating: int = Field(ge=1, le=5, description="Overall rating, 1-5")
    verdict: str | None = Field(
        default=None, description=f"Optional audit tier, one of {sorted(VALID_VERDICTS)}"
    )
    notes: str | None = Field(default=None, description="Free-text review/audit notes")

    @field_validator("verdict")
    @classmethod
    def _validate_verdict(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_VERDICTS:
            raise ValueError(f"verdict must be one of {sorted(VALID_VERDICTS)}")
        return v


class Review(BaseModel):
    """A published review/audit of a specific version."""

    reviewer: str = Field(description="Reviewer account name")
    version: str
    rating: int
    verdict: str | None = None
    notes: str | None = None
    highlighted: bool = False  # the namespace owner accepted/highlighted this review
    created_at: str
    updated_at: str


class AddMemberRequest(BaseModel):
    """Body for `POST /namespaces/{ns}/members`."""

    account: str
    role: str = "member"


# ── Pre-flight: validation & enrichment dry run (0.11) ────────────────────────
#
# These are what `POST .../validate` and `POST .../check` return. They exist because a publisher's
# real question is not "is this YAML well-formed" but "will my publish be rejected, and why" — so
# the shapes mirror the publish gates rather than the compiler's internals.
#
# One rule runs through all of them: **a finding is not an HTTP error.** A spec that will be refused
# comes back `200` with `valid: false` and the reasons in the body. Only a request we cannot even
# assemble a spec directory from is a 4xx. The endpoint's job is to report.


class VersionRef(BaseModel):
    """One published `(namespace, name, version)` a lookup matched."""

    namespace: str
    name: str
    version: str
    yanked: bool = False


class SpecStats(CardStats):
    """`ValidationResult.stats`, typed.

    Inherits the eight keys a card already models and adds the two only the validator reports. Every
    field defaults, because the compiler documents these keys as de-facto rather than frozen — an
    unknown or absent key should read as zero, not 500 the endpoint.
    """

    unique_rsids: int = 0
    module_name: str | None = None
    table_rows: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "Rows per 0.4-family table CSV (`pharm_variants.csv`, `haplotypes.csv`, …). Separate from "
            "`variant_count`, which counts `variants.csv` only — a PGx module has thousands of rows "
            "and a `variant_count` of 0."
        ),
    )


class ValidationReport(BaseModel):
    """`POST /modules/{ns}/{name}/validate` — the offline half of a publish dry run."""

    valid: bool
    strict: bool = Field(description="The mode the findings were graded under")
    errors: list[str] = Field(default_factory=list)
    errors_summary: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "`errors` counted by code (format 0.14, RM378): a member of the format's `VALID_ERROR_CODES`, or the "
            "warning code of a finding `strict` raised to an error. Sums to `len(errors)`. Branch on it, never on an "
            "error's wording, and treat a code you do not know as an error of a kind you cannot name"
        ),
    )
    warnings: list[str] = Field(default_factory=list)
    carried: list[str] = Field(
        default_factory=list,
        description=(
            "The subset of `warnings` **no edit to the spec directory can clear** (format 0.7, "
            "RM131): a limit of the tier or a fact of a source. Subtract it from `warnings` to get "
            "what the author still owes. Empty is a real answer here — it means every finding is "
            "actionable, not that nothing was classified; `warnings_summary` beside it is what "
            "distinguishes the two, since an unclassified channel withholds both"
        ),
    )
    warnings_summary: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "`warnings` counted by kind, keyed on the format's closed `VALID_WARNING_CODES`. Either "
            "empty — this run did not classify the channel — or its values sum to `len(warnings)` "
            "and account for the whole of it. Never complete-looking and short. Count and branch on "
            "this rather than substring-matching a message: a code names the finding and survives a "
            "rewording, which the prose does not"
        ),
    )
    info: list[str] = Field(
        default_factory=list,
        description="Accepted but noteworthy: keys the server dropped, a version it coerced",
    )
    stats: SpecStats = Field(default_factory=SpecStats)
    format_version: str | None = Field(
        default=None,
        description=(
            "The `just-dna-format` version these findings were graded against — the row schema this "
            "instance holds, not the one the caller runs. Unconditional, because a refusal an author "
            "cannot date is a refusal they cannot act on (S18), and a `curl` caller has no response "
            "header in front of them. None only on a server too old to report it."
        ),
    )
    format_advisory: str | None = Field(
        default=None,
        description=(
            "Present when the caller advertised a *newer* `just-dna-format` than `format_version` "
            "within the same minor — a patch-grain skew, which is legal on the handshake and can "
            "still fail a spec, because a column added by a patch release is rejected by an older "
            "instance in the same words as a typo. Context, never a diagnosis of the errors beside "
            "it: it is derived from the two version strings alone and never from what failed. "
            "Requires the caller to send `X-Format-Version` (every `RegistryClient` does)."
        ),
    )
    content_signature: str | None = Field(
        default=None,
        description="Content identity of the authored rows; None when a data CSV will not parse",
    )
    name_matches_path: bool = Field(
        default=True, description="Whether the spec's module.name matches {name}; publish 422s if not"
    )
    published_as: list[VersionRef] = Field(
        default_factory=list,
        description=(
            "Every version already built from identical data, including earlier versions of **this** "
            "module. Informational: a hit here does not by itself predict a `409` — see "
            "`published_elsewhere`, which is the subset that does."
        ),
    )
    published_elsewhere: list[VersionRef] = Field(
        default_factory=list,
        description=(
            "The subset of `published_as` under a *different* `(namespace, name)` — what publish "
            "actually refuses with `409 duplicate_content` (0.16). A later version of the same "
            "module with unchanged data is allowed by the gate, which is what a review pass is: an "
            "`authorship` entry added, no data touched. On a test instance the gate counts only your "
            "own account's versions, and so does this list (0.38.4): another account's copy is then in "
            "`published_as` alone, and production would refuse over it."
        ),
    )
    would_publish_module_level: bool = Field(
        default=False,
        description=(
            "The publish gates that do not scale with the variant count, composed into one field: "
            "the spec validates under `strict`, `module.name` matches the path, the data is not "
            "already published under another `(namespace, name)`, and an animal's `genome_build` comes with "
            "its `species` (0.45). **It is not `would_publish`.** It "
            "quantifies over the module-level gates only, so `true` means 'nothing here blocks a "
            "publish', never 'a publish would succeed' — the network tier can still refuse one on a "
            "reference mismatch or a withdrawn rsID, and only `/check` runs that tier."
        ),
    )


class RefMismatchEntry(BaseModel):
    """An authored reference allele the genome does not agree with.

    `shift` is the finding that matters: when the authored `ref` matches the genome a base or two
    away, the wrong column is almost always `start`, not `ref` — which is what subtracting one from
    a VCF position produces, and what passes every offline check.
    """

    variant_key: str
    chrom: str
    start: int
    claimed: str
    actual: str
    genome_build: str = "GRCh38"
    shift: int | None = None


class ClinSigConflictEntry(BaseModel):
    """An authored clinical significance ClinVar's records do not support.

    Reported in both modes and never escalated to a refusal: making the compile arbitrate between
    expert panels is not the format's job, and it is not the registry's either.
    """

    variant_key: str
    chrom: str
    start: int
    authored: str
    clinvar: str
    condition: str | None = None
    opposed: bool = Field(
        default=False, description="Opposed calls (pathogenic vs benign), not merely different"
    )
    confidence: str = Field(default="unrated", description="How much review backs ClinVar's side")


class StaleRsidEntry(BaseModel):
    """What dbSNP currently says about an authored rsID."""

    rsid: str
    state: str = Field(description="live | merged | absent | withdrawn")
    current: str | None = Field(default=None, description="The surviving rsID, when merged")
    fatal: bool = Field(
        default=False,
        description=(
            "Refuses in both modes, not just strict: a `withdrawn` rsID with no placement. Since format 0.12 "
            "(RM546) a withdrawn rsID that Ensembl or the dbSNP history lane still places does not refuse; it is "
            "reported in `rsid_warnings` instead"
        ),
    )
    live_asked: bool | None = Field(
        default=None,
        description=(
            "Whether a live dbSNP batch gave this state (0.40): `false` is the history lane answering while dbSNP was "
            "out, so the state may be older than dbSNP's; `null` is no live batch asked"
        ),
    )
    replayed: bool | None = Field(
        default=None,
        description=(
            "Whether this server's stored answer supplied it (0.44): `true` is an answer kept from an earlier run "
            "under the dbSNP build NCBI reported this time, `false` was asked now, `null` is no completed live batch, "
            "or it cannot be said"
        ),
    )


class RsidWarningEntry(BaseModel):
    """An rsID dbSNP still serves with a warning attached (format 0.12, RM546/RM547): served without a placement,
    retracted but still placed, or a live answer that disagrees with the history lane. It does not refuse."""

    rsid: str
    state: str = Field(description="live | merged | absent | withdrawn, as the currency check read it")
    code: str | None = Field(
        default=None, description="The warning's code, a member of upstream's `VALID_WARNING_CODES`"
    )
    warning: str = Field(description="The warning in upstream's words")
    live_asked: bool | None = Field(
        default=None,
        description=(
            "Whether a live dbSNP batch gave this state (0.40): `false` is the history lane answering while dbSNP was "
            "out, so the state may be older than dbSNP's; `null` is no live batch asked"
        ),
    )
    replayed: bool | None = Field(
        default=None,
        description=(
            "Whether this server's stored answer supplied it (0.44): `true` is an answer kept from an earlier run "
            "under the dbSNP build NCBI reported this time, `false` was asked now, `null` is no completed live batch, "
            "or it cannot be said"
        ),
    )


class HlaAssignmentSummary(BaseModel):
    """Whether the module's HLA allele names are ones IPD-IMGT/HLA assigns (0.40). Every enrichment asks it."""

    subjects: int = Field(description="Distinct HLA allele names read from the haplotype and diplotype tables")
    findings: int | None = Field(
        default=None,
        description="Names deleted or never assigned in `release`. `null` means nothing was compared, never none found",
    )
    skipped: str | None = Field(
        default=None,
        description=(
            "Why nothing was compared: `offline` or `no_reference` (this deployment holds no allele lists, which "
            "only its operator can build), `unsupported` (a table that could not be read), or an outage. `null` when "
            "the names were compared"
        ),
    )
    detail: str = Field(default="", description="Upstream's account, naming the alleles and their rows; no paths")
    release: str | None = Field(default=None, description="The IPD-IMGT/HLA release the names were compared with")
    notice: str | None = Field(default=None, description="The attribution IPD-IMGT/HLA asks for, when it answered")


class AnswerUsageEntry(BaseModel):
    """One source and release: how many subjects were served from stored answers and how many asked live (0.40)."""

    source: str
    release: str | None = Field(default=None, description="`null` when the source states none")
    stored: int = 0
    live: int = 0
    store_enabled: bool = Field(default=True, description="`false`: the answer store was off, so all were live")


class DoiCitationEntry(BaseModel):
    """A work cited by DOI alone (`pmid=NONE`), and what Crossref said of it (0.40). Asked again on every online run."""

    doi: str
    exists: bool | None = Field(default=None, description="`null`: not asked or not answered; `asked` tells which")
    asked: bool = False
    title: str | None = Field(default=None, description="The title Crossref records. Reported, never compared")
    agency: str | None = Field(default=None, description="Who registered the DOI, when not Crossref")


class VrsCoverage(BaseModel):
    """GA4GH allele-identity coverage over the resolution table.

    Counted per ALT rather than per row, and a shortfall is never a failure: an indel with no
    sequence proxy, or a non-GRCh38 build, is the tier's limit rather than anything the author could
    write differently.
    """

    alleles: int = 0
    identified: int = 0
    complete: bool | None = Field(
        default=None, description="None when there are no alleles — complete-out-of-zero is vacuous"
    )
    unmintable_reasons: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "`reason -> allele count` for every slot left without an id. The actionable half: "
            "'no refget table for build GRCh37' is the tier's own limit, which no authored edit "
            "clears, and a publisher shown only a shortfall would hunt for a mistake that is not "
            "theirs. Grouped by reason rather than listed per row — forty lines each naming a "
            "different indel buries every other finding."
        ),
    )


class FrequencyCheck(BaseModel):
    """gnomAD allele-frequency coverage. Online only, and paced at roughly 6s per 20 variants."""

    covered: int = 0
    missing: list[str] = Field(default_factory=list)
    uncovered: list[str] = Field(
        default_factory=list, description="Never askable — distinct from asked and absent"
    )
    sources: list[str] = Field(default_factory=list)
    unanswered: list[str] = Field(
        default_factory=list,
        description=(
            "Alleles gnomAD answered with an error rather than a record (0.40): nothing was established "
            "about them. Never in `missing`, which is asked and absent. Re-run to ask again"
        ),
    )
    skipped_offline: bool = False
    unreachable: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that were asked and never answered — a 5xx, a timeout, a refused connection. "
            "Non-empty means every count and list beside it is *unchecked* rather than clean: this "
            "pass reached its upstream's error, not its data. A degradation of the report, never a "
            "finding about the module and never a publish gate"
        ),
    )
    retired: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that answered HTTP 410: the endpoint is retired (format 0.8, upstream RM361). "
            "Never in `unreachable` as well. A re-run does not help; upgrading the enricher does"
        ),
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Why the pass could not run — a degradation, never a module defect",
    )


class LiteratureCheck(BaseModel):
    """Citation existence, DOI agreement, and quote grounding. Online only."""

    missing_pmids: list[str] = Field(default_factory=list)
    missing_dois: list[str] = Field(default_factory=list)
    doi_conflicts: list[str] = Field(default_factory=list)
    quotes_authored: int = 0
    quotes_found: int = 0
    quotes_unchecked: int = Field(
        default=0, description="A quote that could not be checked is not a quote that passed"
    )
    quotes_checked: int = Field(
        default=0,
        description="Quotes a retrieved text settled (0.40), the denominator of `quotes_found`: the rest are misses",
    )
    quotes_unexamined: int = Field(
        default=0,
        description=(
            "Quotes authored after `literature.csv` pinned their citation, so no run has read them (0.40). A part of "
            "`quotes_unchecked`"
        ),
    )
    quotes_without_pmid: int = Field(
        default=0, description="Quotes on rows cited with `pmid=NONE`, which no PubMed lookup reaches (0.40)"
    )
    citations_without_pmid: int = Field(default=0, description="Rows cited with `pmid=NONE`, on any table (0.40)")
    doi_citations: list[DoiCitationEntry] = Field(
        default_factory=list, description="The works cited by DOI alone, one per DOI (0.40)"
    )
    fulltext_misses: list[str] = Field(
        default_factory=list,
        description=(
            "PMIDs whose article text lacks an authored quote while a supplementary file went unsearched (0.40), so the "
            "quote stays in `quotes_unchecked`. A quote that was looked for everywhere is in `quotes_not_found`"
        ),
    )
    quotes_not_found: list[str] = Field(
        default_factory=list,
        description=(
            "Citations (a PMID, or a DOI cited alone) whose text and supplementary files were all read and lack an "
            "authored quote (0.46): the claim to look at first. The quotes that `quotes_checked` counts and "
            "`quotes_found` does not, and those of `doi_citations`"
        ),
    )
    unread_supplements: dict[str, dict[str, list[str]]] = Field(
        default_factory=dict,
        description="Supplementary files this run did not read (0.44): citation, then upstream's reason (`size cap`, "
        "`unsupported type`, `could not fetch`, ...), then the file names, empty where even the names were not to be "
        "had. A quote not found on such an article is unchecked, never missing",
    )
    titles_as_quotes: list[str] = Field(
        default_factory=list,
        description=(
            "PMIDs whose `provenance_quote` is the cited article's own title. A title appears in its "
            "own fulltext, so the quote check cannot fail on one: these PMIDs are counted in "
            "`quotes_found` where the article's text was retrieved, and in `quotes_unchecked` where it "
            "was not (the title is compared from the summary either way). Nothing about the claim has "
            "been grounded. A warning about the evidence, never a publish gate"
        ),
    )
    skipped_offline: bool = False
    unreachable: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that were asked and never answered — a 5xx, a timeout, a refused connection. "
            "Non-empty means every count and list beside it is *unchecked* rather than clean: this "
            "pass reached its upstream's error, not its data. A degradation of the report, never a "
            "finding about the module and never a publish gate"
        ),
    )
    retired: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that answered HTTP 410: the endpoint is retired (format 0.8, upstream RM361). "
            "Never in `unreachable` as well. A re-run does not help; upgrading the enricher does"
        ),
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Why the pass could not run — e.g. a PGx-only module carries no studies.csv",
    )


class AcmgCheck(BaseModel):
    """Authored `acmg_sf` flags against the ACMG secondary-findings list."""

    list_version: str | None = None
    checked: int = 0
    mismatches: list[str] = Field(default_factory=list)
    unverifiable: list[str] = Field(
        default_factory=list, description="The question could not be put — not a negative answer"
    )
    clean: bool = Field(
        default=True,
        description=(
            "No mismatch was found. Vacuous when nothing was checked — read `checked` and "
            "`unreachable` beside it. A plain bool rather than the tri-state `IdentifierCheck.clean` "
            "carries, because retyping a published field is a major"
        ),
    )
    unreachable: list[str] = Field(
        default_factory=list,
        description=(
            "The list could not be read: a 5xx, a timeout, or a page whose shape the scrape guards "
            "refuse — which is the same state as an outage for a reader, since either way no gene "
            "was compared. Non-empty makes `clean: true` vacuous. Never a publish gate"
        ),
    )
    retired: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that answered HTTP 410: the endpoint is retired (format 0.8, upstream RM361). "
            "Never in `unreachable` as well. A re-run does not help; upgrading the enricher does"
        ),
    )
    warnings: list[str] = Field(default_factory=list)


class FunctionConflictEntry(BaseModel):
    """An authored allele function a nomenclature authority does not support."""

    gene: str
    allele: str
    authored: str | None = None
    reported: str | None = None
    source: str


class ThresholdSideEntry(BaseModel):
    """Which side of the caller's PHRED threshold one allele's AVI score is on (0.44, upstream RM658)."""

    variant: str
    side: str = Field(description="`above`, `below`, or `straddles`: the stored interval spans the threshold, undecided")
    tier: str = Field(description="What decided it: `snapshot` (this server's rounded copy) or `atlas` (asked live)")
    phred_lo: float
    phred_hi: float
    phred: float | None = Field(default=None, description="The Atlas's own score; `null` when it was not asked")


class LaneAgreementCheck(BaseModel):
    """What one authority's snapshot says beside the module's own claims (0.40). A difference between two authorities,
    never a defect: it does not move `would_publish`. Shared by `repeat_bands`, `drug_labels` and `variant_impact`."""

    release: str | None = Field(default=None, description="The snapshot's release; `null` when none was read")
    compared: int = Field(
        default=0,
        description="How many of the module's claims the source spoke to. `0` with no findings found nothing out",
    )
    not_checked: str | None = Field(
        default=None, description="Why nothing was compared, as a code, where the source's check gives one"
    )
    findings: list[str] = Field(default_factory=list)
    withheld: list[str] = Field(
        default_factory=list,
        description="Claims nothing could be compared with, and why (the first 500). Never an absence",
    )
    withheld_count: int = Field(default=0, description="How many claims nothing could be compared with")
    sides: list[ThresholdSideEntry] = Field(
        default_factory=list,
        description="`variant_impact` with an `impact_threshold`: which side each scored allele is on (the first 500). "
        "Empty without a threshold, and for the other two checks",
    )
    side_counts: dict[str, int] = Field(
        default_factory=dict, description="How many alleles are `above`, `below` or `straddles`, all of them counted"
    )
    unreachable: list[str] = Field(
        default_factory=list,
        description="Sources asked that never answered. Non-empty means part of this is unchecked, never clean",
    )
    retired: list[str] = Field(
        default_factory=list, description="Sources whose endpoint is closed: upgrade the enricher, never re-run"
    )
    warnings: list[str] = Field(default_factory=list, description="Why the leg could not run, or ran in part")


class LitvarLocus(BaseModel):
    """What LitVar holds for one rsID, and at which tier. An allele's papers and a position's are different counts."""

    rsid: str
    asked_tier: str = Field(description="`allele` when the module names an allele there, else `position`")
    tier: str = Field(description="allele | position | absent | unchecked: the tier that answered")
    reason: str = Field(description="Upstream's code for how it landed there; `detail` says it in words")
    detail: str
    position_pmids: int | None = Field(default=None, description="Papers on the position; `null`: not established")
    allele_pmids: int | None = Field(default=None, description="Papers on this very allele; `null`: no such answer")
    position_only_pmids: int | None = Field(default=None, description="Position papers no allele claims")


class LitvarCheck(BaseModel):
    """Which papers NCBI's LitVar holds per locus (0.40). Online only. Coverage, never evidence for a claim."""

    loci: list[LitvarLocus] = Field(default_factory=list)
    without_rsid: list[str] = Field(default_factory=list, description="Loci with no rsID, which LitVar cannot be asked")
    skipped_offline: bool = False
    unreachable: list[str] = Field(
        default_factory=list,
        description="Sources asked that never answered. Non-empty means part of this is unchecked, never clean",
    )
    retired: list[str] = Field(
        default_factory=list, description="Sources whose endpoint is closed: upgrade the enricher, never re-run"
    )
    warnings: list[str] = Field(default_factory=list, description="Why the leg could not run, or ran in part")


class PgxCheck(BaseModel):
    """Authored PGx assertions against PharmVar, CPIC, ClinPGx and ClinGen dosage.

    `skipped` is the field to read first, and usually the reason nothing happened. PharmVar and
    ClinPGx forbid a sale, so with `declared_use="unstated"` (the default) neither is consulted: the
    registry will not assert a purpose on your behalf. Declare `non_commercial` to run them.

    Like every enricher check this reports and never repairs, and — like the `clin_sig` check — it
    does not escalate under strict: making the registry arbitrate between nomenclature authorities is
    not its job.
    """

    conflicts: list[FunctionConflictEntry] = Field(default_factory=list)
    skipped: list[str] = Field(
        default_factory=list, description="Sources not consulted, and why (usually declared_use)"
    )
    warnings: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list, description="Sources actually consulted")
    routes: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "`source -> snapshot | live | skipped`. Recorded rather than implied, because a pinned "
            "snapshot and a live API can differ by a release, and a reader has to be able to tell "
            "which answered — the same reason a gnomAD constraint row names its own dataset."
        ),
    )
    unreachable: list[str] = Field(
        default_factory=list,
        description=(
            "Legs asked that never answered. Per source rather than per pass, because the four run "
            "independently and one upstream's outage must not be read as silence from the other "
            "three — nor discard their findings. Distinct from `skipped` (a licensing refusal, "
            "nothing was asked) and from a `warning` (the source answered and something was odd)"
        ),
    )
    retired: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that answered HTTP 410: the endpoint is retired (format 0.8, upstream RM361). "
            "Never in `unreachable` as well. A re-run does not help; upgrading the enricher does"
        ),
    )
    offline: bool = Field(
        default=False,
        description="Whether this run was snapshot-only. Not a skip: a provisioned deployment gets "
                    "the full check with zero egress.",
    )
    declared_use: str = "unstated"
    recorded_use: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "`source -> declaration` for each leg that ran under the module's own recorded declaration "
            "(its licence table) because the request stated none (upstream S105/RM252). `declared_use` "
            "is what the request said; this is what a leg actually ran under, so a CPIC leg beside "
            "`declared_use: unstated` is not a contradiction. Empty when the request decided every leg"
        ),
    )
    pharmvar_enabled: bool = Field(
        default=False,
        description=(
            "Whether the PharmVar leg could run at all — a built snapshot **or** an API key. It was "
            "key-only through 0.11; a snapshot needs no credential, so the key stopped being the "
            "sole switch. PharmVar is also the one cache the registry cannot pull: its bulk data "
            "comes down under a key its terms make non-transferable, so an operator builds it."
        ),
    )


class IdentifierCheck(BaseModel):
    """Authored trait CURIEs (OLS4) and gene symbols (HGNC) against the registries that own them.

    The generalization of "is the source stale?" from datasets to identifiers: a dbSNP merge, an EFO
    retirement and an HGNC rename each leave a module perfectly well-formed and quietly out of date.
    rsIDs are **not** here — they are checked inside `enrich()`, because their verdict lands on
    `resolution.csv`'s own columns; see `EnrichmentReport.stale_rsids`.

    **Online only, and there is no snapshot to fall back on.** Offline the pass is not run at all and
    says so, because neither OLS4 nor HGNC publishes one and `check_identifiers` takes no `offline`
    parameter to defer the decision to.

    **Nothing here moves `would_publish`.** A publish never runs this pass, so a finding predicts
    nothing about one — it is advice to the author, and reporting it as a publish blocker would
    predict a rejection that will not happen.
    """

    checked_traits: int = 0
    checked_genes: int = 0
    stale_traits: list[str] = Field(
        default_factory=list, description="Obsolete or absent CURIEs, with the replacement when OLS4 names one"
    )
    stale_genes: list[str] = Field(
        default_factory=list, description="Symbols HGNC has retired (with the current one) or never approved"
    )
    unchecked: list[str] = Field(
        default_factory=list,
        description=(
            "Identifiers no question could be put about — a CURIE in an ontology this tier has no "
            "route to. Kept apart from the two above: never asked is not answered-clean"
        ),
    )
    gene_loci: list[str] = Field(
        default_factory=list,
        description=(
            "Rows whose `gene` names a chromosome the row's own variant is not on (enricher 0.5.4 / "
            "S24). A different question from `stale_genes`, which only asks whether HGNC approves the "
            "symbol: here both halves are individually true and the *relationship* is false. Either "
            "half may be the wrong one: a made-up rsID that resolves anyway (dbSNP is dense enough "
            "that almost any number hits something), or a real rsID beside the wrong gene; looking the "
            "rsID up tells them apart (upstream RM426). Chromosome granularity only, so a row naming a "
            "distal regulatory target is not accused"
        ),
    )
    gene_loci_not_checked: str | None = Field(
        default=None,
        description=(
            "Why the comparison above did not run, or null when it did. Read it before believing an "
            "empty `gene_loci`: HGNC may have returned no usable chromosome, or no row may have a "
            "known one. Same contract as `EnrichmentReport.clin_sig_not_checked`"
        ),
    )
    unreachable: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that were asked and never answered — a 5xx, a timeout, a refused connection. "
            "Non-empty means every count and list beside it is *unchecked* rather than clean: this "
            "pass reached its upstream's error, not its data. A degradation of the report, never a "
            "finding about the module and never a publish gate"
        ),
    )
    retired: list[str] = Field(
        default_factory=list,
        description=(
            "Sources that answered HTTP 410: the endpoint is retired (format 0.8, upstream RM361). "
            "Never in `unreachable` as well. A re-run does not help; upgrading the enricher does"
        ),
    )
    clean: bool | None = Field(
        default=None,
        description=(
            "`null` when nothing was checked — clean out of zero identifiers says nothing. Folds in "
            "`gene_loci`, so a gene/variant contradiction makes it false"
        ),
    )
    trait_tables_not_read: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Tables that carry `trait_efo_id` and were not read, with why (upstream S86). An absent "
            "optional table is the normal case (`not_present`); any other reason means traits the module "
            "carries went unchecked. Read this before believing `checked_traits`"
        ),
    )
    gene_tables_not_read: dict[str, str] = Field(
        default_factory=dict, description="The same pair for `gene`: tables not read, and why"
    )
    unreadable_tables: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Tables that exist and would not parse, across both columns: the actionable subset of the two "
            "maps above (upstream's `IdentifierReport.unreadable_tables`, which leaves out absent tables)"
        ),
    )
    pgs_ids: list[str] = Field(
        default_factory=list,
        description="PGS Catalog accessions the module authors (read locally, no request)",
    )
    stale_pgs: list[str] = Field(
        default_factory=list,
        description="Authored accessions the PGS Catalog does not hold as known (upstream RM163)",
    )
    pgs_not_checked: str | None = Field(
        default=None,
        description=(
            "Why the accessions were not checked (a verification skip: `unreachable`, `retired`, …), or "
            "null when they were or none was authored. Not checked is not current"
        ),
    )
    skipped_offline: bool = False
    warnings: list[str] = Field(
        default_factory=list,
        description="Why the pass could not run, or could only partly run — never a module defect",
    )


class AlleleMismatchEntry(BaseModel):
    """An rsID the source **has**, whose every locus cannot host the authored genotype (upstream S85,
    RM154; RM382 asks the next link before giving up). Not `not_found`: the source answered, and the
    answer did not match. Typically a genotype written on the other strand."""

    rsid: str
    genotype: str
    loci: list[str] = Field(default_factory=list, description="`chrom:start ref>alts` per locus offered")
    offered: list[str] = Field(default_factory=list, description="The allele sets the source published")
    strand_flip: bool = Field(
        default=False,
        description="True when reading the genotype on the other strand makes it fit. False is *not "
        "established*, never *established otherwise*",
    )


class ClinSigComparisonSummary(BaseModel):
    """What the ClinVar cross-check put and what came back (0.40): the denominators of `clin_sig_conflicts`.

    `compared: 0` with `not_asked` above zero is a check that ran and compared nothing."""

    compared: int = Field(default=0, description="Authored values ClinVar held a record to compare with")
    no_record: int = Field(default=0, description="Asked, and ClinVar holds nothing at those coordinates")
    not_asked: int = Field(default=0, description="Authored values withheld, so never put to ClinVar")
    not_asked_reasons: dict[str, int] = Field(
        default_factory=dict,
        description="How many were withheld for each reason, by upstream's own token. A new token may appear",
    )


class PlacementSummary(BaseModel):
    """Format 0.8's placement comparison (upstream RM267): an indel's placement is compared with a
    second authority, and a locus two authorities place as different events is **withheld**, never
    written. `compared` is the denominator; an empty `contested` with `compared: 0` checked nothing."""

    witnesses: list[str] = Field(
        default_factory=list, description="Second authorities loaded or asked; empty means none was"
    )
    compared: int = Field(default=0, description="rsIDs a second authority also placed")
    placed: int = Field(default=0, description="rsIDs the comparison looked at")
    contested: list[str] = Field(
        default_factory=list, description="rsIDs with at least one placement two authorities disagree on"
    )
    withheld: list[str] = Field(
        default_factory=list,
        description=(
            "rsIDs none of whose placements was written, because every locus was disputed. Each is "
            "also in `unresolved`. Not transient: a re-run asks the same authorities and gets the same "
            "answer. The remedy is authoring the coordinate, or reading which source is right"
        ),
    )
    undecided: list[str] = Field(
        default_factory=list, description="rsIDs whose respelling nothing could settle"
    )
    single_witness: list[str] = Field(
        default_factory=list,
        description="Placed rsIDs no independent second authority placed: agreement was not tested",
    )
    not_asked: list[str] = Field(
        default_factory=list, description="rsIDs a live witness was due to be asked and did not answer"
    )
    not_checked: str | None = Field(
        default=None, description="Why the comparison could not run at all, or null when it ran"
    )
    notes: list[str] = Field(
        default_factory=list, description="Upstream's counts beside the finding, one sentence per class"
    )


class SpellingSummary(BaseModel):
    """Format 0.8's spelling pass (upstream RM270): fills written left-aligned, and authored indel
    coordinates judged against their leftmost spelling. Reported, never repaired."""

    checked: int = Field(default=0, description="Authored coordinates judged")
    unknown: int = Field(default=0, description="Judged coordinates the reference could not settle")
    respelled: list[str] = Field(
        default_factory=list, description="Fills this run wrote left-aligned"
    )
    findings: list[str] = Field(
        default_factory=list, description="Authored coordinates whose leftmost spelling differs"
    )


class SpellableDeletionEntry(BaseModel):
    """A symbolic deletion (`<DEL:N>`) and the plain alleles the reference gives it (0.44, upstream RM656)."""

    chrom: str
    start: int = Field(description="The position as authored, read as a VCF anchor (1-based)")
    token: str = Field(description="The symbolic allele as authored")
    ref: str = Field(description="The reference bases at that anchor, the deleted ones included")
    alt: str = Field(description="The anchor base alone")


class SpeciesDeclined(BaseModel):
    """What `enrich` did not ask because the module is about another organism (0.44, upstream RM667)."""

    pass_name: str
    source: str = Field(description="The sources not asked, as upstream names them")
    species: int = Field(description="The NCBI taxon id the module states")


class SpeciesLinkReport(BaseModel):
    """What `enrich` did with the module's own species at Ensembl, in place of the human sources (0.44, upstream RM683)."""

    species: str = Field(description="Ensembl's name for the species, e.g. `canis_lupus_familiaris`")
    genome_build: str = Field(description="The module's assembly")
    served: str | None = Field(description="The assembly Ensembl serves this species on; null when it was not learned")
    outcome: str = Field(
        description="`asked`: each rsID was looked up on the module's assembly. `other_build`: Ensembl serves another "
        "assembly, so nothing was asked and nothing is lifted. `not_asked`: the run was offline, and no snapshot covers "
        "an animal. `unreachable`: Ensembl did not answer, re-run"
    )


class EnrichmentReport(BaseModel):
    """What the network tier found. Every entry is reported, never repaired.

    `mode` is always `best_effort`, whatever `?strict=` said. Strict enrichment *raises*, and an
    endpoint whose purpose is to report cannot be run in a mode that refuses to finish.
    """

    mode: str = "best_effort"
    offline: bool = False
    declined: SpeciesDeclined | None = Field(
        None,
        description="Set when the module states an organism these sources do not cover: none was asked, so every empty list "
        "below means *not checked*, positions excepted where `species_link` says `asked`. Null: they were asked",
    )
    species_link: SpeciesLinkReport | None = Field(
        None,
        description="Beside `declined`, never in place of it: whether Ensembl's own species was asked where the module's "
        "rsIDs sit. Null: a human module, a species Ensembl does not serve, or no rsID without a position. A position "
        "found this way still has to be authored: the compiler applies no resolution table outside GRCh38",
    )
    subjects: int | None = Field(
        None,
        description="How many distinct variants the run considered, those already placed included (0.45, upstream RM686). "
        "Read it beside an empty `unresolved`: `0` means nothing needed a position, not that every one was found. "
        "Null: not counted",
    )
    unresolved: list[str] = Field(default_factory=list)
    unreachable_rsids: list[str] = Field(
        default_factory=list,
        description=(
            "rsIDs live Ensembl could not be *asked* about — the request failed — so their absence is "
            "unchecked rather than established (enricher 0.5.4 / S20). A subset of the reasons behind "
            "`unresolved`, which is silent about why a key has no position: a row nothing could be "
            "asked about and a row Ensembl genuinely has no locus for look identical there, and only "
            "one of them may resolve on a re-run. **Offline** (`offline: true`) nothing was asked of live "
            "Ensembl, and since format 0.11 (RM508) this lists the rsIDs this box's snapshots could not "
            "place (an unreadable Ensembl lane, or ClinVar as the only reference): the remedy is the "
            "operator's lane repair, and a re-run against the same snapshot answers the same (0.39.1). "
            "It does not soften `would_publish`: under `?strict=true` an unresolved key still refuses, "
            "because the publish really would refuse — but online this says the refusal may be "
            "transient and worth re-running rather than an authoring defect to go fix"
        ),
    )
    # Format 0.8's answered-but-withheld states (upstream RM272). Each rsID here is also in
    # `unresolved`, which is silent about why; the three are disjoint, and the remedy differs.
    unanchored_rsids: list[str] = Field(
        default_factory=list,
        description=(
            "rsIDs live Ensembl answered with an indel whose anchor base could not be read, so no locus "
            "was written. Transient: a re-run that reads the reference fixes it"
        ),
    )
    non_nucleotide_rsids: list[str] = Field(
        default_factory=list,
        description=(
            "rsIDs whose every allele is not a base (dbSNP records no variation there). Permanent: a "
            "re-run gets the same answer"
        ),
    )
    allele_mismatches: list[AlleleMismatchEntry] = Field(
        default_factory=list,
        description=(
            "rsIDs the source has, at alleles the authored genotype cannot sit on, so no row was written "
            "(each is in `unresolved`). An answer, not an outage: re-running repeats it. Check the "
            "genotype, and its strand where `strand_flip` is true"
        ),
    )
    reference_rejected_loci: list[str] = Field(
        default_factory=list,
        description=(
            "Loci dropped because the reference shows their indel is a different event of the same size "
            "from the authored genotype's, as `<rsid> <chrom>:<start>`. Permanent, and per locus"
        ),
    )
    withheld_rsids: dict[str, list[str]] = Field(
        default_factory=dict,
        description=(
            "For another organism (0.46): why Ensembl's own species placed an rsID nowhere, reason to rsIDs. The reasons are "
            "upstream's (`no_mapping`, `ref_mismatch`, `off_contig`, ...) and may grow. `ref_unreadable` and `unanchored` are "
            "worth a re-run; the others are answers. An rsID may stand under several"
        ),
    )
    partially_withheld_rsids: dict[str, list[str]] = Field(
        default_factory=dict,
        description=(
            "The same, for an rsID that did get a position while another was left out. Can be filled when `unresolved` is empty"
        ),
    )
    placement: PlacementSummary | None = Field(
        default=None, description="The placement comparison (format 0.8); null on an older enricher"
    )
    spelling: SpellingSummary | None = Field(
        default=None, description="The spelling pass (format 0.8); null on an older enricher"
    )
    spellable_deletions: list[SpellableDeletionEntry] = Field(
        default_factory=list,
        description=(
            "Symbolic deletions the reference can spell as plain alleles, which a VCF states and a symbolic one "
            "does not match (0.44). Check the position is the anchor base, then author the alleles; nothing is rewritten"
        ),
    )
    spellable_deletions_not_checked: str | None = Field(
        default=None,
        description=(
            "Why some symbolic deletion could not be checked, or null when every one was. When set, "
            "`spellable_deletions` is **partial**, not necessarily empty: `no_reference` (at least one window of the "
            "reference could not be read) or `unsupported` (no reference is readable for this build; the list is empty)"
        ),
    )
    ref_mismatches: list[RefMismatchEntry] = Field(default_factory=list)
    clin_sig_conflicts: list[ClinSigConflictEntry] = Field(default_factory=list)
    #: Read this **before** believing an empty `clin_sig_conflicts` (enricher 0.5.2 / S4).
    clin_sig_not_checked: str | None = Field(
        default=None,
        description=(
            "Why the ClinVar clin_sig cross-check did not run, or null when it did. An empty "
            "`clin_sig_conflicts` means two opposite things on its own — 'compared everything, "
            "nothing disagreed' and 'never compared' — so a client must not read the first without "
            "checking this. Reasons: `not_requested` (the operator disabled it), `no_snapshot` (no "
            "ClinVar snapshot on this deployment), or prose saying the module declares it was "
            "drafted from the very snapshot the check reads, which makes the comparison a value "
            "against itself and its zero structurally guaranteed."
        ),
    )
    clin_sig_comparison: ClinSigComparisonSummary | None = Field(
        default=None,
        description=(
            "How many authored values the cross-check compared, found no record for, and never asked (0.40). "
            "Null when it did not run, which `clin_sig_not_checked` explains. Read it before an empty "
            "`clin_sig_conflicts`: a check that ran can have asked nothing"
        ),
    )
    stale_rsids: list[StaleRsidEntry] = Field(default_factory=list)
    rsid_warnings: list[RsidWarningEntry] = Field(
        default_factory=list,
        description=(
            "rsIDs the currency check answered with a warning that does not refuse (0.39, format 0.12). Empty "
            "offline, where no currency check runs (`verify_rsids`), as well as when nothing was found"
        ),
    )
    hla_assignment: HlaAssignmentSummary | None = Field(
        default=None,
        description="The HLA allele-name check (0.40). `null` when the module authors no HLA allele name",
    )
    answer_usage: list[AnswerUsageEntry] = Field(
        default_factory=list,
        description=(
            "Per source and release, subjects served from this deployment's stored answers and subjects asked live "
            "(0.40). Empty when no live source was needed. A stored answer is as old as its release"
        ),
    )
    par_twins_dropped: list[str] = Field(
        default_factory=list, description="Y pseudoautosomal spellings folded onto their X twin"
    )
    vrs: VrsCoverage = Field(default_factory=VrsCoverage)
    sources: list[str] = Field(default_factory=list)
    notes: list[str] = Field(
        default_factory=list,
        description="Degradations that are not findings — e.g. a snapshot that was not provisioned",
    )
    frequencies: FrequencyCheck | None = None
    literature: LiteratureCheck | None = None
    identifiers: IdentifierCheck | None = None
    acmg: AcmgCheck | None = None
    pgx: PgxCheck | None = None
    repeat_bands: LaneAgreementCheck | None = Field(default=None, description="Repeat bands vs STRchive (0.40)")
    drug_labels: LaneAgreementCheck | None = Field(
        default=None, description="PGx claims vs five regulators' drug labels (0.40); ClinPGx's terms, so `declared_use`"
    )
    variant_impact: LaneAgreementCheck | None = Field(
        default=None, description="Variants vs AlphaGenome's AVI scores (0.40); `compared` counts those with a score"
    )
    litvar: LitvarCheck | None = Field(default=None, description="Papers per locus, by tier (0.40)")


class CheckReport(BaseModel):
    """`POST /modules/{ns}/{name}/check` — the full publish dry run."""

    validation: ValidationReport
    enrichment: EnrichmentReport | None = None
    skipped_reason: str | None = Field(
        default=None,
        description="Why enrichment was not attempted, e.g. `invalid_spec` (nothing to enrich yet)",
    )
    would_publish: bool = Field(
        default=False,
        description="Whether a publish with these settings would succeed — the field CI branches on",
    )
    elapsed_seconds: float = 0.0


class LookupBatch(BaseModel):
    """Body for `POST /modules/lookup`: resolve many identities in one call.

    Two different identities, deliberately in one endpoint. `digests` names *compiled bytes* and
    answers "is this exact artifact published"; `signatures` names *authored data* and answers "is
    this module published, under any name, compiled against any reference". A client classifying a
    local corpus usually wants both.
    """

    digests: list[str] = Field(default_factory=list)
    signatures: list[str] = Field(default_factory=list)


class LookupMatch(BaseModel):
    """One key and everything published under it."""

    digest: str | None = None
    signature: str | None = None
    matches: list[VersionRef] = Field(default_factory=list)


class LookupBatchResponse(BaseModel):
    results: list[LookupMatch] = Field(default_factory=list)


class CacheLaneStatus(BaseModel):
    """One snapshot lane as `GET /caches` reports it — `services/enrich.lane_status()` builds these.

    Every field is derived from upstream's own `CacheLane` registry (`caches.CACHE_LANES`, RM176) or
    from a predicate `prepare_lane` already uses. Nothing here is a list kept by hand: that is what
    the registry replaced, and ours had drifted by eight lanes when it was one.

    **No filesystem path appears on this model, and none may be added.** Lane *presence* is already
    inferable from `/check`'s skip reasons one pass at a time, so the state is not new information;
    the server's directory layout is, and it is the half an anonymous reader has no business with.
    `configured` carries the operator-actionable part of what a path would have said — whether this
    deployment pinned the location or is letting the lane's own ladder find it.
    """

    name: str = Field(description="The lane's name in the enricher's registry, e.g. `clinvar`")
    serves: str = Field(description="What this snapshot is for, in the lane's own words")
    #: `present` / `partial` / `absent`. **`partial` is not a nicety** — it is a directory holding
    #: something that is not a readable snapshot (a build that died after its downloads, a payload
    #: deleted beside its `release.json`, a stray `.part`), and it is the one state where
    #: provisioning refuses to act rather than overwriting. Folding it into `absent` would send an
    #: operator to run a pull that will not fix it. **`unreadable`** (0.39, format 0.12 RM509) is a lane this
    #: server may not read at all, so it cannot even tell which of the other three it is; a pull would meet
    #: the same directory, so it is never folded into `absent` either.
    #: **`stale`** (0.40, upstream's state since enricher 0.9) is a derived lane present on disk over parents
    #: that moved since it was built: a `mitomap_miss` joined over last month's ClinVar. Upstream's readers
    #: refuse it and its drafter warns, so it is not called present; `warm-caches --lane <name> --apply` rebuilds it.
    state: str = Field(description="present | stale | partial | absent | unreadable")
    release: str | None = Field(
        default=None,
        description=(
            "Which release the snapshot on disk holds, as its own `release.json` states it. `null` "
            "means the snapshot does not say — never a placeholder, because a caller has to be able "
            "to tell a release from a snapshot that cannot name one."
        ),
    )
    release_unreadable: bool = Field(
        default=False,
        description=(
            "A `release.json` is present and could not be parsed. The snapshot is still usable, so "
            "this is reported beside `state: present` rather than downgrading it — a provenance "
            "failure is not a data failure."
        ),
    )
    unreadable_reason: str | None = Field(
        default=None,
        description=(
            "Why the lane could not be inspected, beside `state: unreadable` (0.39): the operating "
            "system's words for the cause and the remedy, never the path. `null` for every other state."
        ),
    )
    stale_reason: str | None = Field(
        default=None,
        description=(
            "Why a derived lane no longer matches its parents, beside `state: stale` (0.40): the lane's own "
            "`stale_reason` in upstream's words, naming each moved parent with the release it was built over "
            "and the one present now. `null` for every other state. `registry warm-caches --lane <name> --apply` rebuilds it."
        ),
    )
    partial_reason: str | None = Field(default=None, description=(
        "What is wrong with the files a `partial` lane holds, in upstream's words, where the lane can say (0.45); else `null`"
    ))
    route: str = Field(
        description=(
            "How this lane would arrive: `pullable` (published, download it), `buildable` (nothing "
            "publishes it, build it here) or `none`. Read from the lane's `ensure` and `rebuild` "
            "stages independently — never inferred from one, since a lane can have an `ensure` and "
            "no `rebuild` for an acquisition reason rather than a division of labour."
        )
    )
    route_reason: str | None = Field(
        default=None,
        description=(
            "Why a stage is missing, in the sentence upstream recorded beside the lane "
            "(`unpublished` / `unbuilt`) — a personal key, terms nobody publishes, a permission "
            "never established, or a snapshot another tier cuts. Never a sentence written here."
        ),
    )
    build_command: str | None = Field(
        default=None,
        description=(
            "The command that builds this lane, as an operator types it. Carried on the lane rather "
            "than composed from its name: two lanes are not `<name> build`, and composing printed "
            "commands that do not exist."
        ),
    )
    licence_gated: bool = Field(
        default=False,
        description="Acquiring this lane applies `declared_use`, because its source restricts use",
    )
    licence: list[dict[str, Any]] | None = Field(
        default=None,
        description=(
            "Each source's terms this lane is read under (0.44): `source`, `license`, `license_url`, `attribution`, `notice` "
            "and the three axes, as the enricher states them. A derived lane carries every source it joins. `[]` has "
            "its reason in `licence_reason`; `null` means the server predates the field. Ensembl's is its core's, "
            "and on `/caches` each optional column group this server holds follows with its own terms and its name in "
            "`group` (0.44.1)"
        ),
    )
    licence_reason: str | None = Field(
        default=None, description="Why `licence` is empty, in upstream's words; `null` where it is not (0.44)"
    )
    table_terms: dict[str, dict[str, Any]] | None = Field(
        default=None,
        description=(
            "Tables of this lane under terms of their own, by table (0.45): CPIC's curation tables are CC0 beside allele "
            "definitions that refuse a sale. A table not named here is under the lane's. `null` from an older server"
        ),
    )
    licence_skip: str | None = Field(
        default=None,
        description=(
            "Why this deployment's `declared_use` would decline to acquire the lane, if it would. "
            "A lane sitting absent behind this will never arrive from a pull no matter how often "
            "one is run, which is a different instruction to an operator from `not provisioned`."
        ),
    )
    read_here: bool = Field(
        default=False,
        description=(
            "Whether anything in *this service* opens the lane: true exactly when `readers` is "
            "non-empty. Deliberately narrower than the set of lanes an operator can provision: the "
            "same box often runs authoring commands, and a lane nothing here reads is still worth "
            "reporting rather than hiding. Through 0.28.4 it covered the `/check` groups only and "
            "answered false for five lanes every enrichment or the proxy opens."
        ),
    )
    readers: list[str] | None = Field(
        default=None,
        description=(
            "What in this service opens the lane (0.28.5): `publish` (every enrichment: publish, "
            "`/check`, `POST .../derived`), `check: <group>`, `proxy: hints|drafts|derived`, "
            "`builds: <lane>` for a parent of a derived lane something reads. `[]` means nothing "
            "here reads it; `null` means the server predates the field, so read `group` instead."
        ),
    )
    proxied: str | None = Field(
        default=None,
        description=(
            "How the caching proxy answers keyed lookups of this lane (0.30, `POST /lanes/{lane}/{table}`): "
            "`local` (this box holds it), `remote` (read from the lane's published repo), or "
            "`unavailable` (neither held nor published). `null` means the server predates the field."
        ),
    )
    group: str | None = Field(
        default=None,
        description=(
            "Which `/check` group of passes reads it here (`resolution`, `pgx`, …); null if none "
            "does. Narrower than `readers`: a lane only enrichment or the proxy opens has none."
        ),
    )
    configured: bool = Field(
        default=False,
        description=(
            "Whether this deployment pins the lane's location, as opposed to letting the enricher's "
            "own ladder find it. Not the path itself — see the class docstring."
        ),
    )
    parents: list[str] = Field(
        default_factory=list,
        description=(
            "Lanes this one is derived from. Empty for every lane that acquires its own bytes, "
            "which is all but one — and the field an operator asking why an increment is empty needs."
        ),
    )
    approx_mb: int | None = Field(
        default=None,
        description=(
            "Roughly what the lane stores, in MB, as the enricher's registry states it (`CacheLane.approx_mb`); "
            "`null` where it states none. A derived lane's figure is its own increment, not its parents'."
        ),
    )
    provision_lanes: list[str] = Field(
        default_factory=list,
        description=(
            "The lanes provisioning this one would fetch or build on this box now: its closure "
            "(`provisioning_closure`: parents first, then itself) less what is already present. Empty for a "
            "present lane."
        ),
    )
    provision_mb: int | None = Field(
        default=None,
        description=(
            "What provisioning it would cost here, in MB: `approx_mb` summed over `provision_lanes`. `0` for a "
            "present lane; `null` when any of those lanes states no size (cannot say, never zero)."
        ),
    )


class ProxyLiveLeg(BaseModel):
    """One live leg the caching proxy runs only where this deployment's operator opened it (0.32, S30).

    Reported up front so a client learns a source is closed before spending a run on a pass that will
    skip it. Covers the proxy only (`POST .../derived?passes=` and `/hint/*`), never `/check`, whose
    sources follow this deployment's publish enrichment settings.
    """

    upstream: str = Field(description="The rate budget the leg spends (`gnomad`, `alphagenome`), as `/hint` charges name it")
    open: bool = Field(description="Whether this deployment runs the leg for a caller who asks online")
    closed_because: str | None = Field(
        default=None,
        description="Why the leg does not run here (0.43): the operator's switch is off, or it is on and this server "
        "lacks the client. `null` when open, and from a server before 0.43",
    )
    setting: str = Field(description="The operator's switch, as an environment variable")
    passes: list[str] = Field(
        default_factory=list, description="The `passes=` commands whose live leg this is; closed, they skip it"
    )
    hint_flags: list[str] = Field(
        default_factory=list,
        description="`/hint/variants` flags that need it; closed, they are `403` (`frequencies` → `gnomad_not_enabled`)",
    )


class CacheStatusReport(BaseModel):
    """`GET /caches` — which snapshots this deployment holds, and for the rest, why not.

    Anonymous, and the licence for that is the same one `/health` already runs on: it publishes the
    enrichment gate's occupancy unauthenticated, and lane state is the same class of operational fact
    about the box. Note that *"a caller could already enumerate this through `/check`"* is **not** the
    argument — `/check` requires the `PUBLISH` capability and an anonymous caller has none. If
    `/health` ever stops reporting operational state, this endpoint's licence goes with it.
    """

    enricher_available: bool = Field(
        description=(
            "Whether the network tier is installed at all. `false` makes every lane `absent` with no "
            "route, which is a deployment fact rather than one failure reported per lane."
        )
    )
    declared_use: str = Field(
        description="The deployment's declared use, which is what `licence_skip` is computed against"
    )
    lanes: list[CacheLaneStatus] = Field(default_factory=list)
    proxy_live_legs: list[ProxyLiveLeg] | None = Field(
        default=None,
        description=(
            "The caching proxy's operator-gated live legs and whether each is open here (0.32). `null` "
            "means the server predates the field, never that every leg is open."
        ),
    )


class HintCost(BaseModel):
    """What one hint spent, where it was answered from, and whether a limit shaped the answer.

    **`charged` is reported even when it is empty**, and that is the field this whole surface exists
    to teach: an `offline=true` answer costs the deployment nothing. Without it a caller has no way to
    learn which of their traffic is free — and "you are being throttled" has two opposite histories,
    spent egress or a plain request bucket, with opposite remedies.
    """

    charged: dict[str, int] = Field(
        default_factory=dict,
        description=(
            "Units committed per upstream. Charged from the *shape* of the request rather than "
            "measured, because nothing downstream reports what it actually spent — so it is an upper "
            "bound, and a request served entirely from a snapshot charges nothing at all."
        ),
    )
    served_from: list[str] = Field(
        default_factory=list,
        description=(
            "Which snapshots or live sources answered, by lane name. Never a filesystem path: the "
            "enricher records the snapshot's location here and it is mapped back to the lane."
        ),
    )
    limit: str | None = Field(
        default=None,
        description=(
            "`pace` when the per-upstream ledger slowed this answer, `bucket` when the request "
            "limiter did, null when nothing did. The sibling that tells those two apart — the "
            "remedies are opposite and 'you are being throttled' cannot distinguish them."
        ),
    )
    waited_seconds: float = Field(
        default=0.0, description="Seconds this request was held to keep the caller inside its pace"
    )
    remedy: str | None = Field(
        default=None,
        description=(
            "What to do about it, per upstream reached, and only past the free tier. It is never "
            "'obtain an API key' where no key exists — gnomAD sells none at any price, NCBI's paces "
            "whoever holds it, OLS4 and HGNC issue none."
        ),
    )


class VariantHintReport(BaseModel):
    """`GET /hint/variant` — what is known about one variant, and what of it is the author's to type.

    Nothing here is written anywhere and nothing is decided: a one-to-many rsID returns every locus
    rather than picking one, and a position matching several rsIDs returns every candidate. Every
    entry in `alterations` carries `applied: false` and a `refusal`, because almost every fact here
    is cross-examined later by a check that only works if the author wrote the value independently.
    """

    rsid: str | None = None
    rsid_state: str | None = Field(
        default=None, description="dbSNP merge status: live, merged, withdrawn, unchecked"
    )
    rsid_current: str | None = Field(
        default=None, description="The id this one was merged into — reported, never written"
    )
    rsid_live_asked: bool | None = Field(
        default=None,
        description=(
            "Whether `rsid_state` came from a live dbSNP batch (0.39, enricher 0.12 RM529): `true` a "
            "completed live batch, `false` the live batch failed and the dbSNP history lane answered "
            "instead (an outage), `null` no live batch was asked (an offline lookup). The same state "
            "from two opposite histories, so this is its sibling."
        ),
    )
    rsid_replayed: bool | None = Field(
        default=None,
        description=(
            "Whether this server's stored answer supplied it (0.44): `true` is an answer kept from an earlier run "
            "under the dbSNP build NCBI reported this time, `false` was asked now, `null` is no completed live batch, "
            "or it cannot be said"
        ),
    )
    rsid_warning: str | None = Field(
        default=None, description="Why the state needs a second look, in upstream's words (0.40). It does not refuse"
    )
    rsid_warning_code: str | None = Field(
        default=None, description="That warning's code, a member of upstream's `VALID_WARNING_CODES` (0.40)"
    )
    rsid_source_release: str | None = Field(
        default=None, description="The dbSNP history release that gave the state, when a snapshot did (0.40)"
    )
    rsid_history_targets: list[str] = Field(
        default_factory=list,
        description="Every rsID this one was finally merged into, by the dbSNP history (0.40). More than one is a split",
    )
    source: str | None = Field(
        default=None,
        description=(
            "The resolution link that supplied the final `loci` (0.39, enricher 0.12 RM528), e.g. "
            "`dbsnp`, `cache`, `clinvar`; other links can still appear in `cost.served_from`. "
            "`null` when nothing placed the variant."
        ),
    )
    loci: list[dict] = Field(default_factory=list)
    rsid_candidates: list[str] = Field(default_factory=list)
    populations: list[dict] = Field(default_factory=list)
    clin_sig: list[dict] = Field(default_factory=list)
    routes: dict[str, dict] | None = Field(
        default=None,
        description=(
            "Per lane this box does not hold and read from Hugging Face instead (enricher 0.9): "
            "`route` (`hf`), `release` (the label at the commit read), `revision` (that commit), "
            "`served_from` and `release_unreadable` (null on this route). Null when no lane was read "
            "remotely, which is every offline lookup and every lookup this box's snapshots answered."
        ),
    )
    pubmind: list[dict] = Field(
        default_factory=list,
        description=(
            "PubMind's records at each resolved allele — every PVID, never one winner. **An empty "
            "list is two opposite histories**: the corpus holds nothing there, or no snapshot was "
            "consulted. `cost.served_from` is what tells them apart, since a PubMind answer names "
            "that lane and a run without the snapshot names nothing."
        ),
    )
    vrs_id: str | None = Field(
        default=None,
        description=(
            "Filled only when exactly one allele answered. A multi-allelic locus leaves it null and "
            "puts a `vrs_id` on each `populations` row instead"
        ),
    )
    ambiguous: bool = Field(
        default=False, description="More than one locus or rsID candidate — the author must choose"
    )
    findings: list[dict] = Field(default_factory=list)
    alterations: list[dict] = Field(default_factory=list)
    cost: HintCost = Field(default_factory=HintCost)


class CitationHintReport(BaseModel):
    """`GET /hint/citation` — does this citation exist, and what is its other identifier?

    **Existence is not identity.** PMIDs are densely allocated, so a recalled or invented number is
    very likely to be a real record for a different paper, and `pmid_exists` alone cannot catch a
    fabrication. The bibliographic fields arrive in the same response that answers existence, so
    naming the paper costs nothing and is the only thing that makes the answer checkable.
    """

    pmid: str | None = None
    doi: str | None = None
    pmcid: str | None = None
    pmid_exists: bool | None = None
    doi_exists: bool | None = None
    registry_doi: str | None = None
    open_access: bool | None = None
    abstract_available: bool | None = None
    title: str | None = None
    journal: str | None = None
    year: str | None = None
    first_author: str | None = None
    findings: list[dict] = Field(default_factory=list)
    alterations: list[dict] = Field(default_factory=list)
    cost: HintCost = Field(default_factory=HintCost)


class GeneHintReport(BaseModel):
    """`GET /hint/gene` — is this gene symbol approved or retired? HGNC exact, never fuzzy search."""

    symbol: str | None = None
    state: str | None = None
    current: str | None = None
    hgnc_id: str | None = None
    location: str | None = None
    cost: HintCost = Field(default_factory=HintCost)


class LitvarNodeEntry(BaseModel):
    node_id: str
    tier: str = Field(description="clingen | rsid | gene | mention. A `mention` is mined text and names no allele")
    rsid: str | None = None
    clingen_id: str | None = None
    name: str | None = None
    pmid_count: int | None = Field(default=None, description="`null` when the listing does not say, never a zero")


class LitvarGeneHintReport(BaseModel):
    """`GET /hint/litvar`: every node LitVar holds under a gene symbol, by tier (0.40)."""

    gene: str | None = None
    tiers: dict[str, int] = Field(default_factory=dict, description="Tier to how many nodes, over all of them")
    total: int = 0
    nodes: list[LitvarNodeEntry] = Field(default_factory=list, description="The first `limit`, allele nodes first")
    cost: HintCost = Field(default_factory=HintCost)


class EqtlEffectEntry(BaseModel):
    """One significant (gene, tissue) pair."""

    gene_id: str = Field(description="GTEx's Ensembl id, version included")
    gene_symbol: str
    tissue: str
    slope: float = Field(description="Per copy of `effect_allele`, which is not always the `alt` you asked")
    slope_se: float
    pval_nominal: float


class EqtlHintReport(BaseModel):
    """`GET /hint/eqtl`: what GTEx v8 says of one placed GRCh38 allele (0.45).

    An association is a statement about expression in a tissue. It is not a claim that the gene causes a trait."""

    state: str = Field(description=(
        "`significant`: at least one tested pair in scope is. `tested_null`: GTEx tested the variant in scope and no "
        "pair is significant. `untested`: GTEx did not test it, so nothing is known either way. A server that cannot "
        "read the lane answers `503`, never `untested`."
    ))
    chrom: str = Field(description="The variant as compared: alleles trimmed, a chrY PAR locus at its X partner")
    start: int
    ref: str
    alt: str
    gene_id: str | None = Field(default=None, description="The gene asked for, without its version; `null` for every gene")
    tissue: str | None = Field(default=None, description="The tissue asked for, as GTEx spells it; `null` for every tissue")
    effect_allele: str | None = Field(default=None, description=(
        "The allele every `slope` is stated on: GTEx's ALT. **It is your `ref` when GTEx spells the substitution the other "
        "way round**; the slope is GTEx's own, never negated here. `null` when the variant was not tested."
    ))
    other_allele: str | None = None
    tested_pairs: int = Field(description="(gene, tissue) pairs in scope GTEx tested for this variant, significant ones included")
    significant: list[EqtlEffectEntry] = Field(default_factory=list)
    release: str = Field(description="The snapshot's release label")
    terms: dict[str, Any] | None = Field(default=None, description="The lane's declared-use gate, as on `/lanes`")
    licence: list[dict[str, Any]] | None = Field(default=None, description="Each source's licence and attribution, as on `/lanes`")
    licence_reason: str | None = None
    unpublished: str | None = None
    cost: HintCost = Field(default_factory=HintCost)


class TraitHintReport(BaseModel):
    """`GET /hint/trait` — is this trait CURIE current, obsolete or unknown? (OLS4.)"""

    curie: str | None = None
    state: str | None = None
    label: str | None = None
    replaced_by: str | None = None
    consider: list[str] = Field(
        default_factory=list,
        description=(
            "An obsolete term's OBO `consider` CURIEs, in the record's order (0.39, enricher 0.12 "
            "RM558): candidates to review, never a successor, so never folded into `replaced_by`. "
            "Empty when the record names none or the term is not obsolete."
        ),
    )
    cost: HintCost = Field(default_factory=HintCost)


class OldAssemblyHintReport(BaseModel):
    """`GET /hint/old-assembly` — an hg19 coordinate to an rs-number. Recovery, never liftover.

    An rs-number authored into `variants.csv` resolves through the ordinary chain into a coordinate a
    later check can cross-examine. A lifted-over position becomes the row's sole identity with nothing
    to check it against, which is an unverifiable-by-construction identity — so candidates are
    reported and never written, and never picked when there is more than one.
    """

    chrom: str | None = None
    start: int | None = None
    outcome: str | None = None
    ref: str | None = None
    alts: str | None = None
    rsids: list[str] = Field(default_factory=list)
    candidates: list[dict] = Field(default_factory=list)
    note: str | None = None
    service_error: str | None = Field(
        default=None,
        description="The GRCh37 service's own error for a place it does not have, when it gave one (0.39, enricher 0.12)",
    )
    starting_here: list[dict] = Field(
        default_factory=list,
        description=(
            "Records starting at this position with other alleles (0.39, enricher 0.12): shown for comparison, "
            "never candidates"
        ),
    )
    findings: list[dict] = Field(default_factory=list)
    alterations: list[dict] = Field(default_factory=list)
    cost: HintCost = Field(default_factory=HintCost)


class VariantKey(BaseModel):
    """One variant to resolve in a batch: an rsID, a coordinate, or both."""

    rsid: str | None = None
    chrom: str | None = None
    start: int | None = None
    ref: str | None = None
    alts: str | None = None


class VariantHintBatch(BaseModel):
    """Body for `POST /hint/variants`."""

    keys: list[VariantKey] = Field(default_factory=list)


class VariantHintBatchResponse(BaseModel):
    """`POST /hint/variants` — snapshot first for every key, live only for what missed.

    The per-key `cost.charged` is where the caching proxy becomes visible: on a provisioned
    deployment a whole module's worth of keys comes back charging nothing, because the snapshot
    answered and only a miss costs anything.
    """

    results: list[VariantHintReport] = Field(default_factory=list)
    total_charged: dict[str, int] = Field(
        default_factory=dict, description="Units committed across the batch, per upstream"
    )
    cost: HintCost = Field(
        default_factory=HintCost,
        description=(
            "The batch's own meter result — what it waited and why, and the remedy if it was paced. "
            "Per-key `charged` says which keys cost anything; this says what the batch as a whole "
            "was held to."
        ),
    )


# ── Maintenance runs over REST (0.28.3) ─────────────────────────────────────────────────────────────


class RunSummary(BaseModel):
    """One maintenance run, as `run.json` records it, with every filesystem path scrubbed.

    Served only for the commands that exercise the enricher (`services.runs.DIAGNOSTIC_COMMANDS`), to
    site admins. `invocation` is the command line, paths replaced by labels such as `<cache:ensembl>`."""

    id: str
    command: str
    invocation: str
    started: str | None = None
    ended: str | None = None
    #: `ok`, or `failed: <exception class> (exit N)`; `None` while the run is still going.
    outcome: str | None = None
    changed: bool | None = None
    #: When `prune-runs` (or the auto-prune) took the run's snapshot; the log and the sweep stay.
    pruned: str | None = None
    reverted_by: str | None = None
    has_log: bool = False
    #: Whether a structured per-module result (`GET /admin/runs/{id}`'s `sweep`) was kept: `upgrade`
    #: and `replay-upgrade` from 0.28.3 on. `false` for earlier runs, whose `run.log` holds the same blocks.
    has_sweep: bool = False


class RunSweepItem(BaseModel):
    """One module's outcome in a sweep: the line the terminal got, and the detail the log got."""

    label: str
    status: str
    code: str
    #: The coarse class the summary counts by (`network`, `drift`, `reliability`, ...).
    problem_type: str
    head: str
    detail: list[str] = Field(default_factory=list)
    #: The successor's `compilation.warnings_summary`, for a module the sweep published.
    warnings_summary: dict[str, int] = Field(default_factory=dict)
    #: The compiler's refusals counted by code, for a module it refused (0.44); empty in an earlier sweep.
    errors_summary: dict[str, int] = Field(default_factory=dict)
    #: Recorded subjects an online re-derivation re-asked (or, in a dry run, would).
    online_subjects: int = 0
    #: A published re-derivation's subjects whose drift is worth reading, listed in `detail`.
    drift_to_read: int = 0
    #: How long the module's re-publish took, whatever came of it (0.45). `null`: decided at planning, or an
    #: earlier sweep, which kept no time.
    seconds: float | None = None


class RunSweep(BaseModel):
    """Everything one `upgrade` sweep said, structured: what `sweep.json` beside `run.log` holds."""

    #: Modules per status (`would_upgrade`, `held`, `failed`, ...).
    counts: dict[str, int] = Field(default_factory=dict)
    #: The summary lines the terminal printed: problems by type, then warnings.
    problems: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    #: WARNING-and-above records upstream logged during the sweep, by logger name.
    logged_warnings: dict[str, int] = Field(default_factory=dict)
    items: list[RunSweepItem] = Field(default_factory=list)


class RunDetail(BaseModel):
    """`GET /admin/runs/{id}`: the run's record and, where it was kept, its structured sweep."""

    run: RunSummary
    sweep: RunSweep | None = None


# ── Deploy over the API (0.34) ──────────────────────────────────────────────────────────────────────


class DeployRequest(BaseModel):
    """`POST /admin/deploy`: the release to move this box to."""

    version: str = Field(
        description="A release, `X.Y.Z` (a git tag `vX.Y.Z` on a clone, the published version on a PyPI "
        "install), or `previous` for what ran before the last move. Never below `floor`."
    )


class DeployPoint(BaseModel):
    """What the box ran: a release and, on a git clone, the commit."""

    version: str | None = None
    revision: str | None = Field(None, description="The commit on a git clone; `null` when run from PyPI")
    pinned_at: str | None = Field(
        None,
        description="Run from PyPI (0.34.2): the release's upload time its dependencies were resolved as of "
        "(uv `--exclude-newer`), so a restart installs what the release was published against",
    )


class DeployRecord(BaseModel):
    """One move, as the supervisor recorded it. Commands and versions only, never a path."""

    id: str
    version: str = Field(description="The release asked for")
    requested_by: str
    requested_at: str
    phase: str = Field(
        description="`pending`, `preparing`, `stopping`, `applying`, `checking`, `rolling_back`, or `done`"
    )
    outcome: str | None = Field(
        None,
        description="`null` while it runs; `deployed`; `refused` (nothing was stopped); `rolled_back` (the "
        "move did not come up and the box serves what it did before); `failed` (neither came up: the shell "
        "is needed); `interrupted` (the supervisor stopped mid-move)",
    )
    detail: str | None = Field(None, description="Why, for every outcome but `deployed`")
    started: str | None = None
    ended: str | None = None
    from_version: str | None = Field(None, description="The release serving when it was asked")
    from_revision: str | None = None


class DeployStatus(BaseModel):
    """`GET /admin/deploy`: what this box runs, what it ran before, and how the last move went."""

    enabled: bool = Field(description="`REGISTRY_DEPLOY` on this box; off, every request is refused")
    supervised: bool = Field(description="A `registry supervise` heartbeat is fresh; without one nothing moves")
    source: str | None = Field(None, description="`git` (a clone) or `uvx` (run from PyPI, 0.34.2)")
    supervisor_version: str | None = Field(
        None, description="The supervisor's own release: it moves at its own next start, not with the server's"
    )
    running: str = Field(description="The release serving this answer")
    floor: str = Field(description="The oldest release a move may go to: the first that has this route")
    current: DeployPoint | None = None
    previous: DeployPoint | None = Field(None, description="What `version: previous` moves to")
    pending: DeployRecord | None = Field(None, description="A request the supervisor has not picked up yet")
    last: DeployRecord | None = None
    history: list[DeployRecord] = Field(default_factory=list, description="Finished moves, newest first")
    busy: list[str] = Field(
        default_factory=list, description="Maintenance runs still going; a move is refused while there are any"
    )


# ── Upgrade status (0.32) ───────────────────────────────────────────────────────────────────────────


class UpgradeSweepVerdict(BaseModel):
    """What the newest recorded `registry upgrade` sweep said about one exact version.

    Read from that run's `sweep.json` (kept since 0.28.3, never pruned). Codes only: the run's own
    sentences and detail stay behind `GET /admin/runs/{id}`, for site admins."""

    started: str | None = Field(None, description="When that sweep started (UTC)")
    applied: bool = Field(
        description="`true` for `upgrade --apply`, `false` for a dry run (which publishes nothing)"
    )
    status: str = Field(description="The sweep's status for this version: `refused`, `held`, `failed`, "
                        "`blocked`, `anomaly`, `would upgrade`, `unchanged`, `published`")
    code: str = Field(description="The status's code, e.g. `rederive_drift_needs_reading`, `needs_online`")
    problem_type: str = Field(description="The class the sweep's summary counted it under")
    drift_to_read: int = Field(0, description="Subjects in a drift arm worth reading, where counted")


class UpgradeStatusItem(BaseModel):
    """One module's current version, and whether `registry upgrade` has left it behind."""

    namespace: str
    name: str
    version: str = Field(description="The module's current (non-yanked) latest version")
    state: str = Field(description=(
        "`held`: the newest recorded sweep refused, held, failed or blocked this exact version, or a "
        "re-derivation of it is kept for `--accept-drift`. `would_upgrade`: the newest recorded sweep "
        "was a dry run that would re-publish it. `behind`: no recorded sweep has a verdict on it and it "
        "was compiled under an older contract than this server's compiler. `unknown`: no verdict, and "
        "the compiler that built it cannot be identified. `current`: none of these. With `last_sweep` null that "
        "is read off the compiler stamp alone, so it means nothing found yet: a sweep can still re-publish it "
        "for what only its stored files show (a stale `resolution.csv`, measured drift); `registry upgrade "
        "--dry-run` is the full answer."
    ))
    compiled_under: str | None = Field(None, description="The compiler version stamped on its manifest")
    gap: str = Field(description="The version comparison against this server's compiler: "
                     "`none`, `patch`, `contract` or `unknown`")
    last_sweep: UpgradeSweepVerdict | None = Field(
        None, description="The newest recorded sweep's verdict on this exact version; `null`: none on record"
    )
    kept: bool = Field(False, description="A re-derivation of it is kept on this box for `--accept-drift`")
    kept_stale: str | None = Field(
        None, description="Why that kept result may not be published now (another toolchain derived it)"
    )


class UpgradeStatusReport(BaseModel):
    """`GET /upgrade/status`: which current versions `registry upgrade` has not brought up to date.

    Two witnesses, kept apart. The **recorded sweeps** (`sweep.json` of every `upgrade` run on this box,
    newest verdict per version, reverted runs skipped) say what the sweep did and why. The **version
    comparison** (the manifest's compiler stamp against this server's compiler) covers what no recorded
    sweep has seen: a sweep run before 0.28.3 kept no record. Neither reads storage, so the planner's
    other reasons to act (a resolution table to re-derive, a measured drift) are visible only through a
    sweep; `registry upgrade --dry-run` is the full answer."""

    items: list[UpgradeStatusItem]
    total: int
    page: int
    per_page: int
    counts: dict[str, int] = Field(description="Current versions per `state`, over the whole catalog")
    compiler: str | None = Field(None, description="This server's compiler, the comparison's other side")
    swept: int = Field(description="Current versions some recorded sweep has a verdict on")
    sweeps_on_record: int = Field(description="`upgrade` runs whose `sweep.json` was read")
    sweeps_since: str | None = Field(None, description="When the oldest of those started; `null`: none")

