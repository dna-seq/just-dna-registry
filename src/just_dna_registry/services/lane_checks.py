"""The `/check` legs that ask a published module question of one lane or index (0.40, integration ledger V19 and V50).

Upstream ships each as a command of its own: `strchive check-repeat-bands`, `clinpgx check-labels`, `alphagenome
check` and `litvar coverage`. None was reachable through the registry, although both boxes hold the three lanes. Like
every optional leg of `/check` they report and never decide: a catalogue and an author drawing a line in different
places are two authorities, and `would_publish` does not move.

Every text goes through `PathScrubber`: upstream's skip sentences quote the operating system on a lane it could not
read, and that names the path.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from just_dna_registry.config import Settings
from just_dna_registry.models.api import (
    EnrichmentReport,
    LaneAgreementCheck,
    LitvarCheck,
    LitvarLocus,
    ThresholdSideEntry,
)
from just_dna_registry.services.enrich import _could_not_ask, paced_gate
from just_dna_registry.services.passes import leg_closed_because
from just_dna_registry.services.runs import PathScrubber

#: How many "could not be compared" lines a leg lists; `withheld_count` has the number.
WITHHELD_LISTED = 500

#: The most loci one `/check` asks LitVar about. A locus is at least three requests (find the node, read it, its papers)
#: and two more per allele node, 0.34 s apart, so 60 take minutes: under `enrich_timeout_seconds`, which frees the caller
#: and not the enrichment permit a publish waits for.
LITVAR_MAX_LOCI = 60

#: The most alleles one `/check` asks the Atlas about (upstream's own cap is 200). A run holds the process's one
#: enrichment permit, and an Atlas that has stopped answering costs each allele its retries.
ATLAS_MAX_ALLELES = 20


@dataclass(frozen=True)
class LaneLegs:
    """Which of these legs a `/check` asked for."""

    repeat_bands: bool = False
    drug_labels: bool = False
    variant_impact: bool = False
    impact_threshold: float | None = None
    litvar: bool = False
    #: The use the caller declared, `unstated` where they declared none. The Atlas's terms ask who uses the answer, so
    #: this deployment's own declaration never stands in for it (0.44, upstream RM668).
    caller_use: str = "unstated"


def run_lane_legs(
    legs: LaneLegs, report: EnrichmentReport, spec_dir: Path, settings: Settings, *, offline: bool, declared_use: str
) -> None:
    if legs == LaneLegs():
        return
    scrub = PathScrubber(settings)
    if legs.repeat_bands:
        report.repeat_bands = _repeat_bands(spec_dir, settings, scrub)
    if legs.drug_labels:
        report.drug_labels = _drug_labels(spec_dir, settings, scrub, declared_use)
    if legs.variant_impact:
        report.variant_impact = _variant_impact(spec_dir, settings, scrub, legs, offline)
    if legs.litvar:
        report.litvar = _litvar(spec_dir, scrub, offline)


def _withheld(said: list[str]) -> dict[str, Any]:
    """The first `WITHHELD_LISTED` and how many there are: a ClinVar panel has a line for tens of thousands."""
    return {"withheld": said[:WITHHELD_LISTED], "withheld_count": len(said)}


def _unread(source: str, exc: Exception, scrub: Callable[[str], str]) -> LaneAgreementCheck:
    """The lane is configured and could not be read: nothing was compared, and re-running changes nothing here."""
    return LaneAgreementCheck(
        warnings=[scrub(f"{source}: this deployment's snapshot could not be read, so nothing was compared: {exc}")]
    )


def _repeat_bands(spec_dir: Path, settings: Settings, scrub: Callable[[str], str]) -> LaneAgreementCheck:
    from just_dna_enricher.strchive import StrchiveError, StrchiveUnavailable, check_repeat_bands
    from just_dna_format.binning import format_group_key

    try:
        result = check_repeat_bands(spec_dir, catalogue=settings.strchive_catalogue, write=False)
    except StrchiveUnavailable as exc:
        return _unread("strchive", exc, scrub)
    except StrchiveError as exc:
        return LaneAgreementCheck(warnings=[scrub(f"the repeat-band check could not complete: {exc}")])
    return LaneAgreementCheck(
        release=result.dataset,
        compared=len(result.compared),
        findings=[scrub(str(finding)) for finding in result.findings],
        **_withheld([f"{format_group_key(key)}: {why}" for key, why in result.withheld]),
        warnings=[scrub(warning) for warning in result.warnings],
    )


def _drug_labels(
    spec_dir: Path, settings: Settings, scrub: Callable[[str], str], declared_use: str
) -> LaneAgreementCheck:
    from just_dna_enricher.drug_labels import DrugLabelError, DrugLabelUnavailable, check_drug_labels
    from just_dna_enricher.licensing import LicenseRefusal

    from just_dna_registry.services.publish import PublishError

    try:
        result = check_drug_labels(
            spec_dir, snapshot=settings.drug_labels_cache, declared_use=declared_use, write=False
        )
    except LicenseRefusal as exc:
        # As `?pgx=`: a declaration that contradicts the source's terms is refused, never reported as a finding.
        raise PublishError("license_refused", errors=[str(exc)]) from exc
    except DrugLabelUnavailable as exc:
        return _unread("drug labels", exc, scrub)
    except DrugLabelError as exc:
        return LaneAgreementCheck(warnings=[scrub(f"the drug-label check could not complete: {exc}")])
    warnings = [scrub(warning) for warning in result.warnings]
    if result.unstated_labels:
        warnings.append(
            f"{len(result.unstated_labels)} label(s) state no testing level: unknown, never read as no clinical PGx"
        )
    return LaneAgreementCheck(
        release=result.dataset,
        not_checked=result.not_checked,
        compared=len(result.compared),
        findings=[str(finding) for finding in result.findings],
        **_withheld([f"{subject}: {why}" for subject, why in result.withheld]),
        warnings=warnings,
    )


def _variant_impact(
    spec_dir: Path, settings: Settings, scrub: Callable[[str], str], legs: LaneLegs, offline: bool
) -> LaneAgreementCheck:
    """The snapshot decides nearly every variant. One whose stored interval spans the threshold is asked of the Atlas when
    the caller asked for a live check and declared a use its terms allow, and the operator opened that leg (0.44: since
    RM658 the answer carries the score). Measured 2026-12-23 over the whole lane: 460 variants 6 s, 46,000 variants 59 s
    and 0.3 GB."""
    from just_dna_enricher.alphagenome_check import VariantImpactError, check_variant_impact
    from just_dna_enricher.licensing import LicenseRefusal

    from just_dna_registry.services.publish import PublishError

    threshold = legs.impact_threshold
    closed = leg_closed_because(settings, "alphagenome")
    supplied: list[Any] = []

    def atlas() -> Any:
        supplied.append(_atlas_client())
        return supplied[-1]

    warnings: list[str] = []
    try:
        result = check_variant_impact(
            spec_dir, threshold=threshold, offline=offline or closed is not None, write=False,
            declared_use=legs.caller_use, client_factory=atlas,
            refinement_cap=ATLAS_MAX_ALLELES,
        )
    except LicenseRefusal as exc:
        raise PublishError("license_refused", errors=[str(exc)]) from exc
    except VariantImpactError as exc:
        warnings.append(scrub(f"the variant-impact check could not complete: {exc}"))
        if exc.result is None:
            return LaneAgreementCheck(warnings=warnings)
        result = exc.result  # over the cap: the snapshot's own answers stand
    warnings = [scrub(warning) for warning in result.warnings] + warnings
    undecided = [side for side in result.sides if side.side == "straddles"]
    if undecided:
        warnings.append(
            f"{len(undecided)} variant(s) sit too close to PHRED {threshold} for the snapshot to decide: it "
            f"holds their score rounded, as an interval that spans the threshold. A threshold slightly off that value "
            f"decides them"
        )
        if closed is not None and not offline:
            warnings.append(f"AlphaGenome's Atlas, which holds the exact score, was not asked: {closed}")
    # The absence's own skip beside the per-variant reasons, which upstream writes `no_client` whatever the cause (RM727).
    reasons = {reason for _, reason in result.unanswered} | {getattr(client, "skip", None) for client in supplied}
    return LaneAgreementCheck(
        release=result.dataset,
        compared=len(set(result.decided)),
        findings=[scrub(str(finding)) for finding in result.findings],
        **_withheld([f"{variant}: {reason}" for variant, reason in result.unanswered]),
        sides=[ThresholdSideEntry(**asdict(side)) for side in result.sides[:WITHHELD_LISTED]],
        side_counts=dict(Counter(side.side for side in result.sides)),
        unreachable=["alphagenome"] if "unreachable" in reasons else [],
        retired=["alphagenome"] if "retired" in reasons else [],
        warnings=warnings,
    )


def _atlas_client() -> Any:
    """A client on the process's one Atlas gate, or upstream's `ClientAbsence` with the skip that names the remedy (RM711).
    Upstream calls it only once it has an allowed, bounded request to make, and lets an exception from it through."""
    from just_dna_enricher.alphagenome_check import ClientAbsence
    from just_dna_enricher.atlas_client import ATLAS_REQUEST_INTERVAL, AtlasError, connect
    from just_dna_enricher.locations import env_value

    key = env_value("ALPHAGENOME_API_KEY")
    if not key:
        return ClientAbsence(skip="no_credential", detail="this server has no ALPHAGENOME_API_KEY, which is its operator's to add.")
    try:
        return connect(key, gate=paced_gate("alphagenome", ATLAS_REQUEST_INTERVAL))
    except AtlasError as exc:
        return ClientAbsence(skip="unreachable", detail=f"AlphaGenome's Atlas could not be reached ({exc}); re-run.")


def _litvar(spec_dir: Path, scrub: Callable[[str], str], offline: bool) -> LitvarCheck:
    from just_dna_enricher.clingen_allele import ClingenAlleleClient
    from just_dna_enricher.litvar import LitvarError, check_literature_coverage, coverage_reason, module_loci

    try:
        asked = len(set(module_loci(spec_dir).rsids))
        if not offline and asked > LITVAR_MAX_LOCI:
            return LitvarCheck(warnings=[
                f"nothing was asked: the module names {asked} rsIDs and one request here asks LitVar about at most "
                f"{LITVAR_MAX_LOCI}. `just-dna-enricher litvar coverage` on your own machine has no such limit"
            ])
        report = check_literature_coverage(
            spec_dir, offline=offline, client=None if offline else litvar_client(),
            registry=None if offline else ClingenAlleleClient(),
        )
    except LitvarError as exc:
        unreachable, retired, remedy = _could_not_ask("litvar", exc)
        return LitvarCheck(unreachable=unreachable, retired=retired, warnings=[scrub(f"litvar: {exc} ({remedy})")])
    except ValueError as exc:
        return LitvarCheck(warnings=[scrub(f"the literature-coverage check could not complete: {exc}")])
    # Upstream records an outage per locus and returns a whole report, so the source lists are read off its codes.
    reasons = {locus.reason for locus in report.loci}
    return LitvarCheck(
        loci=[
            LitvarLocus(
                rsid=locus.rsid, asked_tier=locus.asked_tier, tier=locus.tier, reason=locus.reason,
                detail=coverage_reason(locus), position_pmids=locus.position_pmids, allele_pmids=locus.allele_pmids,
                position_only_pmids=locus.position_only_pmids,
            )
            for locus in report.loci
        ],
        without_rsid=list(report.not_asked),
        skipped_offline=offline,
        unreachable=[
            source for source, reason in (("litvar", "index_unreachable"), ("clingen", "registry_unreachable"))
            if reason in reasons
        ],
        retired=["litvar"] if "index_retired" in reasons else [],
        warnings=[
            scrub(f"{table} could not be read ({why}), so its loci were not asked about")
            for table, why in sorted(report.tables_not_read.items()) if why != "not present"
        ],
    )


def litvar_client() -> Any:
    """A LitVar client on the process's one gate: upstream's paces itself per instance (as `paced_gate` says)."""
    from just_dna_enricher.litvar import _REQUEST_INTERVAL, LitvarClient

    return LitvarClient(gate=paced_gate("litvar", _REQUEST_INTERVAL))
