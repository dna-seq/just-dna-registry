"""The parts of a module's detail that are read off its manifest alone. In the base install because two sides build a
detail: the server from its catalog (`services/catalog.py`) and the store reader from the repo (`store.py`)."""

from just_dna_format.manifest import ModuleManifest, VerificationRecord, module_species
from pydantic import BaseModel

from just_dna_registry.models.api import (
    CardStats,
    ClinSigConcordanceInfo,
    DraftedSource,
    GwasEffectsInfo,
    ModuleCard,
    ModuleDetail,
    SpeciesInfo,
    VerificationCheck,
    VerificationInfo,
    VersionSummary,
    WeightingInfo,
    agreement_is_evidence,
)


class OwnChecks(BaseModel):
    """Which verification records this registry's own runs wrote for one version (0.42, upstream RM613).

    Kept in the catalog (`versions.own_checks`), never in the manifest: the manifest's block travels with the spec and
    anyone can write one, so a mark inside it would be the publisher's to set. `complete` is whether every other record
    is known to have arrived with an upload. It is false when an upgrade carried a version published before this was
    recorded, whose records may be an earlier run's of ours: those read as *cannot say*, never as the publisher's.
    """

    records: list[VerificationRecord] = []
    complete: bool = True

    def wrote(self, record: VerificationRecord) -> bool | None:
        # The whole record, as upstream compares it: a name alone would claim an upload's `ran` record that sits
        # where our run wrote a skip.
        if record in self.records:
            return True
        return False if self.complete else None


class DraftedFrom(BaseModel):
    """`versions.drafted_from`: what one version's licensing ledger said its authored tables came from (0.43).

    `sources` is `None` for a version with no ledger. The column itself is NULL where nothing has read one yet, which
    is what `registry project-drafted` fills; both reach a reader as *cannot say*.
    """

    projector: str
    sources: list[DraftedSource] | None


def species(manifest: ModuleManifest | None) -> SpeciesInfo:
    """The module's organism, through upstream's reader and never the raw key: an unstated one is human only for a
    manifest compiled before 0.14. Under a compiler stamp nobody can read the genome build says it (upstream RM696),
    and an unknown build is *cannot say*, not human."""
    if manifest is None:
        return SpeciesInfo()
    try:
        read = module_species(manifest)
    except ValueError:
        return SpeciesInfo(name=manifest.species_name)
    return SpeciesInfo(species=read.species, name=manifest.species_name, source=read.source)


def verification(manifest: ModuleManifest | None, own: OwnChecks | None = None) -> VerificationInfo | None:
    """The publisher's attestation, or `None` when the module said nothing.

    `None` and an empty block are **not** collapsed: absent means no attestation survived into the
    manifest, which is a different statement from an attestation that recorded no checks. Both read
    as "nothing was verified", but only one of them is a claim someone made.
    """
    if manifest is None or manifest.verification is None:
        return None
    block = manifest.verification
    closure = block.closure
    return VerificationInfo(
        closed=closure is not None,
        closed_at=closure.closed_at if closure else None,
        closed_by=closure.closed_by if closure else None,
        producer=block.producer,
        produced_at=block.produced_at,
        checks=[
            VerificationCheck(
                check=record.check,
                subjects=record.subjects,
                findings=record.findings,
                skipped=record.skipped,
                detail=record.detail,
                source=record.source,
                release=record.release,
                checked_at=record.checked_at,
                checked_source=record.checked_source,
                witness_source=record.witness_source,
                independence=record.independence,
                undecided=record.undecided,
                drafted_copies=record.drafted_copies,
                missing_ref_count=record.missing_ref_count,
                agreement_is_evidence=agreement_is_evidence(record.independence),
                written_here=own.wrote(record) if own is not None else None,
            )
            for record in block.checks
        ],
    )


def weighting(manifest: ModuleManifest | None) -> WeightingInfo | None:
    """What the module says its weights mean — verbatim, or `None` if it has not said."""
    if manifest is None or manifest.weighting is None:
        return None
    return WeightingInfo(
        scale=manifest.weighting.scale,
        method=manifest.weighting.method,
        note=manifest.weighting.note,
    )


def authored_tables(manifest: ModuleManifest | None) -> dict[str, bool]:
    """Which of format 0.16's cited facts and reference panels a version carries, for the card and the filters (0.46).

    Read off the compiled files, because the manifest has no block for these tables. A panel is led by its markers or its
    PCA loadings."""
    held = {entry.name for entry in manifest.artifact.files} if manifest is not None else set()
    return {
        "heritability": "heritability.parquet" in held,
        "condition_facts": "condition_facts.parquet" in held,
        "ancestry_panel": not held.isdisjoint({"ancestry_markers.parquet", "ancestry_loadings.parquet"}),
    }


def gwas_effects(manifest: ModuleManifest | None) -> GwasEffectsInfo | None:
    """The GWAS sidecar's facets, with the two that decide usability carried alongside the count."""
    if manifest is None or manifest.gwas_effects is None:
        return None
    block = manifest.gwas_effects
    return GwasEffectsInfo(
        row_count=block.row_count,
        variant_count=block.variant_count,
        with_effect_allele=block.with_effect_allele,
        without_effect_allele=block.without_effect_allele,
        measures=list(block.measures),
        units=list(block.units),
        traits=list(block.traits),
        sources=list(block.sources),
        datasets=list(block.datasets),
    )


def clin_sig_concordance(manifest: ModuleManifest | None) -> ClinSigConcordanceInfo | None:
    """The concordance record's facets, or `None` when the module carries no record.

    `None` and a record with `row_count: 0` are **not** collapsed, for the same reason `verification`
    keeps its two absences apart: no record means nothing compared the authorities, while an empty one
    means they were compared and nothing came out contested. Both render as "no disagreement here" to
    a careless reader, and only one of them is a check that ran.
    """
    if manifest is None or manifest.clin_sig_concordance is None:
        return None
    block = manifest.clin_sig_concordance
    return ClinSigConcordanceInfo(
        row_count=block.row_count,
        call_count=block.call_count,
        opposed_count=block.opposed_count,
        unchecked_count=block.unchecked_count,
        authorities=list(block.authorities),
        datasets=list(block.datasets),
        concordance_states=list(block.concordance_states),
        authored_positions=list(block.authored_positions),
    )


def module_detail(
    card: ModuleCard, *, readme: str, versions: list[VersionSummary], manifest: ModuleManifest | None,
    own_checks: OwnChecks | None = None, drafted_from: DraftedFrom | None = None,
) -> ModuleDetail:
    """The card, its versions, and everything the latest manifest says that a card has no room for."""
    data = card.model_dump()
    if manifest is not None:
        # Detail carries the FULL gene list (SPEC §8.3); only cards truncate.
        data["stats"] = manifest.stats.model_dump(include=set(CardStats.model_fields))
        data["stats"]["clin_sig_variant_counts"] = manifest.stats.clin_sig_variant_counts or None
    return ModuleDetail(
        **data,
        readme=readme,
        versions=versions,
        latest_manifest=manifest,
        verification=verification(manifest, own_checks),
        weighting=weighting(manifest),
        gwas_effects=gwas_effects(manifest),
        clin_sig_concordance=clin_sig_concordance(manifest),
        drafted_from=drafted_from.sources if drafted_from is not None else None,
        # Verbatim, and `list()` rather than a copy of the reasoning: nothing here orders, ranks or
        # derives from it. See `ModuleDetail.authority_precedence`.
        authority_precedence=list(manifest.authority_precedence) if manifest else [],
    )
