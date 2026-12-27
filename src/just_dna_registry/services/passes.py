"""Upstream's derived-table passes, run by the caching proxy for a caller who has no snapshot (0.30).

Through 0.29 `POST .../derived` ran `enrich()` and so produced three of upstream's sixteen derived
tables; the other passes ran only on an author's own machine, against snapshots this box holds. A pass
here is one of upstream's `DerivedProducer.command`s, run over the uploaded spec after `enrich_spec`,
with the rules every pass on this server keeps:

* the **configured** cache, never the resolved one, and `download=False`, since a request path never
  pulls a snapshot (a missing one is a skip with its reason);
* `mode=settings.enrich_mode`, never strict, so a refusal still leaves the table to diagnose from;
* one `try` per pass, the `*Unavailable` subclass caught **above** its parent (the AST guard in
  `tests/test_enrich_service.py` walks this file too), and one pass's failure never drops another's table;
* every pass reports what happened to it (`PassOutcome`), because a table missing from the archive has
  two opposite histories and `files_absent` alone cannot tell them apart.

The enricher is imported lazily, as in `services/enrich.py`: a client install has none.
"""

import csv
import io
import logging
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from just_dna_registry.config import Settings
from just_dna_registry.models.api import ProxyLiveLeg
from just_dna_registry.services.enrich import configured_caches, paced_gate, shared_sequences
from just_dna_registry.services.publish import PublishError, normalize_spec

logger = logging.getLogger("registry.passes")

#: The order passes run in. `assertions`, `frequencies` and `gwas-summary-stats` read the `resolution.csv` that `enrich` wrote;
#: `opentargets enrich` fills columns on the rows `gwas` wrote; `gene-metrics` and `dosage` share one table.
#: `gwas-summary-stats` is last: it may use all the time the request has left, and the other tables are written by then.
PASS_ORDER: tuple[str, ...] = (
    "gwas", "opentargets enrich", "assertions", "frequencies", "gene-metrics", "dosage", "gene-validity",
    "strchive-validity", "ld-pairs", "literature", "alphagenome expression", "gwas-summary-stats",
)

#: The share of `enrich_timeout_seconds` a pass that reads until the deadline leaves for packing the archive.
PACKING_SHARE = 0.05


@dataclass(frozen=True)
class RunLimit:
    """How long a request's worker may go on: `deadline` on the monotonic clock, and `stop`, set once nobody waits.

    A timeout cancels the await and never the thread, so a pass that can read for an hour has to be told (upstream RM691)."""

    deadline: float
    stop: threading.Event

    @classmethod
    def within(cls, seconds: float) -> "RunLimit":
        return cls(time.monotonic() + seconds * (1 - PACKING_SHARE), threading.Event())

    @property
    def remaining(self) -> float:
        return self.deadline - time.monotonic()


#: What the caller can do about a study nobody could read, by upstream's `unread_reasons` member.
UNREAD_REMEDY: dict[str, str] = {
    "unreachable": "re-run",
    "retired": "the server's enricher needs an upgrade; re-running will not help",
    "time_limit": "the request ran out of time: re-run, or read it with just-dna-enricher's own command",
    "too_large": "re-running will not help here: read it with just-dna-enricher's own command",
    "mismatch": "re-running will not help: the published file is not what its record says",
    "not_published": "re-running will not help: the study publishes no harmonised file",
    "no_study": "check the accession: it is mistyped, or the study was withdrawn",
    "refused": "re-running will not help: the Catalog refused the request itself",
}

#: The same where several studies were asked: they share the request's time and its size limit, so one alone gets more.
UNREAD_AMONG_SEVERAL: dict[str, str] = {
    "time_limit": "the request ran out of time: ask for fewer studies at once",
    "too_large": "the studies of a request share its size limit: ask for this one alone, and if it is still too large read it "
    "with just-dna-enricher's own command",
}

#: The passes this server runs on request. Grows to `PASS_ORDER` (0.30); the coverage guard reads the
#: routes, and a route marks what it serves from this.
SERVED_PASSES: tuple[str, ...] = (
    "gwas", "opentargets enrich", "gwas-summary-stats", "assertions", "frequencies", "gene-metrics", "dosage",
    "gene-validity", "strchive-validity", "ld-pairs", "literature", "alphagenome expression",
)

#: Which `pacing.UPSTREAMS` budget each pass's live leg spends, for the charge taken before it runs.
PASS_UPSTREAMS: dict[str, tuple[str, ...]] = {
    "gwas": ("gwas_catalog",),
    "gwas-summary-stats": ("gwas_catalog",),
    "frequencies": ("gnomad",),
    "gene-metrics": ("gnomad",),
    "dosage": ("clingen",),
    "gene-validity": ("clingen", "gencc"),
    "ld-pairs": ("ensembl",),
    "literature": ("ncbi", "literature"),
    "alphagenome expression": ("alphagenome",),
}


#: The live legs the caching proxy runs only where the operator opened them (0.30), keyed by the budget
#: they spend: `(the Settings field that opens it, the /hint/variants flags that need it)`. Every gate on
#: these legs reads `leg_open`, and `GET /caches` reports `live_legs` (0.32, S30), so the report and the
#: skip a pass gives cannot disagree.
OPERATOR_GATED_LEGS: dict[str, tuple[str, tuple[str, ...]]] = {
    "gnomad": ("hint_allow_gnomad", ("frequencies",)),
    "alphagenome": ("proxy_alphagenome", ()),
}


def _atlas_client_available() -> bool:
    """Whether the installed enricher can build an Atlas client: its `[atlas]` extra carries one, and our `atlas`
    extra (0.43.4) installs that."""
    try:
        from just_dna_enricher import expression
    except ImportError:
        return False
    return bool(expression.ATLAS_CLIENT_AVAILABLE)


def leg_closed_because(settings: Settings, upstream: str) -> str | None:
    """Why this deployment does not run `upstream`'s live leg for the proxy, `None` when it does.

    Two histories close a leg, and the switch alone names one: through 0.42 a box with the Atlas switched on and no
    Atlas client was reported open, and every request for the pass then failed (0.43, S46)."""
    field_name = OPERATOR_GATED_LEGS[upstream][0]
    setting = f"{Settings.model_config.get('env_prefix') or ''}{field_name}".upper()
    if not getattr(settings, field_name):
        return f"the operator has not opened it to the proxy ({setting})"
    if upstream == "alphagenome" and not _atlas_client_available():
        return (
            f"the operator opened it ({setting}), but this server has no Atlas client: the `atlas` extra "
            f"is not installed here"
        )
    return None


def leg_open(settings: Settings, upstream: str) -> bool:
    """Whether this deployment runs `upstream`'s live leg for the proxy."""
    return leg_closed_because(settings, upstream) is None


def live_legs(settings: Settings) -> list[ProxyLiveLeg]:
    """`GET /caches`' `proxy_live_legs`: each gated leg, open or not, and what it reaches."""
    prefix = str(Settings.model_config.get("env_prefix") or "")
    return [
        ProxyLiveLeg(
            upstream=upstream, open=because is None, closed_because=because, setting=f"{prefix}{field_name}".upper(),
            passes=[command for command in PASS_ORDER if upstream in PASS_UPSTREAMS.get(command, ())],
            hint_flags=list(flags),
        )
        for upstream, (field_name, flags) in OPERATOR_GATED_LEGS.items()
        for because in (leg_closed_because(settings, upstream),)
    ]


#: The snapshot lane each snapshot-backed pass opens on this box, for `lane_readers` (`proxy: passes`).
PASS_LANES: dict[str, str] = {
    "gwas": "gwas_catalog",  # offline only: online the pass asks the live Catalog and never the lane (upstream RM607)
    "opentargets enrich": "opentargets",
    "assertions": "clinvar",
    "gene-metrics": "constraint",
    "strchive-validity": "strchive",
    "alphagenome expression": "mane",  # the transcript the interval is compared with, whatever the caller gave
}


@dataclass(frozen=True)
class ExpressionInterval:
    """The one gene interval an `alphagenome expression` request scores (0.30): 1-based, both ends in it."""

    gene: str
    chrom: str
    start: int
    end: int
    #: Say what the interval would cost and ask the Atlas nothing (0.42, upstream RM610).
    plan_only: bool = False

    @property
    def bases(self) -> int:
        """How many bases it scores. Inclusive, as upstream counts since 0.13.1 (RM659)."""
        return self.end - self.start + 1


#: The `error` of an interval over `proxy_alphagenome_max_bp`: the route refuses with it, and a plan names it.
INTERVAL_TOO_LARGE = "expression_interval_too_large"


@dataclass
class PassOutcome:
    """What one requested pass did: `ran`, `skipped` (it could not ask, with why), `unavailable` (it asked and the
    source did not answer: re-run), `retired` (the source has closed the endpoint, 0.40: upgrade the enricher, a
    re-run never helps), `failed` (the answer was a problem), or `planned` (0.42: only the cost was asked for)."""

    command: str
    status: str
    detail: str = ""
    tables: list[str] = field(default_factory=list)
    #: On a `planned` outcome: the `error` this server answers when the same request is sent without `plan_only`, or
    #: `None` when it would run it (0.44, S48). A field and not a status, so a reader of the six statuses is unchanged.
    would_refuse: str | None = None


def _unanswered(command: str, exc: BaseException, source: str | None = None) -> PassOutcome:
    """The outcome of a source that could not be asked: `retired` or `unavailable`, by upstream's own reading of the
    exception and its causes (`net.could_not_ask_reason`), as `/check` reads it. Never by the message."""
    from just_dna_enricher.net import RETIRED, could_not_ask_reason

    said = f"{source}: {exc}" if source else str(exc)
    if could_not_ask_reason(exc) != RETIRED:
        return PassOutcome(command, "unavailable", said)
    return PassOutcome(command, "retired", f"{said} The server's enricher needs an upgrade; re-running will not help.")


def served_producers() -> tuple[tuple[str, str], ...]:
    """The `(table, command)` pairs `SERVED_PASSES` produce, for the route's coverage marker. Empty where
    the enricher is not installed: the route then answers `503 enrichment_unavailable` anyway."""
    try:
        return producers_of(SERVED_PASSES)
    except ImportError:
        return ()


def producers_of(commands: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    """`(table, command)` for every table upstream says these commands produce."""
    from just_dna_enricher.producers import DERIVED_PRODUCERS

    return tuple(
        (p.table, p.command)
        for entries in DERIVED_PRODUCERS.values() for p in entries if p.command in commands
    )


def _opentargets(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.opentargets import OpenTargetsError, enrich_opentargets

    try:
        result = enrich_opentargets(
            spec_dir, mode=settings.enrich_mode, write=True, snapshot=settings.opentargets_cache,
            declared_use=settings.declared_use,
        )
    except OpenTargetsError as exc:
        return PassOutcome("opentargets enrich", "failed", str(exc))
    if result.skipped:
        return PassOutcome("opentargets enrich", "skipped", str(result.skipped))
    counts = {
        "locus_to_gene": len(result.locus_to_gene), "colocalisations": len(result.colocalisations),
        "consequences": len(result.consequences), "gwas_effects": len(result.gwas_effects),
    }
    return PassOutcome(
        "opentargets enrich", "ran",
        "; ".join([", ".join(f"{k} {v}" for k, v in counts.items()), *_opentargets_caveats(result)]),
    )


def _opentargets_caveats(result: Any) -> list[str]:
    """What the row counts cannot say (0.39.2, V16): who was asked, and every variant that got no answer for a
    reason other than absence. Upstream keeps `not_read` apart from `not_in_release` because a part of the release
    that could not be read may hold it, so it is unknown and never absent."""
    said = [f"{len(result.asked)} variant(s) asked, {len(result.not_in_release)} not in this release"]
    counted = (
        (result.not_read, "unknown: the part of the release that may hold them could not be read"),
        (result.off_build, "not asked: resolved on another genome build"),
        (result.allele_ambiguous, "withheld: several of the release's alleles fit"),
        (result.shared_allele_keys, "withheld in part: one release allele under two module keys"),
        (result.allele_supplied, "answered at an allele the release supplied, which the module did not author"),
        (result.allele_unstated_withheld, "withheld: no ALT authored, and the release's candidates do not decide it"),
        (result.allele_unstated_no_rsid, "not asked: neither an ALT nor an rsID"),
        (result.allele_unstated_unasked, "not asked: no ALT, and this snapshot's allele table carries no rsIDs"),
    )
    said += [f"{len(keys)} {why}" for keys, why in counted if keys]
    said += [f"{name}: {read} of {total} parts read" for name, (read, total) in sorted(result.partial.items())]
    return said


def _assertions(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.assertions import ClinicalAssertionError, enrich_clinical_assertions

    sequences = shared_sequences(settings)
    # With no bound reference this pass's only live leg is the public sequence service, which no budget here covers,
    # so it runs on the snapshot alone (0.39.3, V56; the seqrepo routes refuse the same way).
    offline = offline or sequences is None
    try:
        result = enrich_clinical_assertions(
            spec_dir, mode=settings.enrich_mode, offline=offline, clinvar_cache=settings.clinvar_cache,
            download=False, write=True,
            # 0.39 (enricher 0.12, RM523): the local reference, once bound, so an offline run asks ClinVar about a
            # right-shifted indel at its left-aligned position too, as this box's `enrich()` already does.
            sequences=sequences,
        )
    except ClinicalAssertionError as exc:
        return PassOutcome("assertions", "failed", str(exc))
    if result.snapshot_error:
        # Here and not usable, which is not absent (0.39.2, V17; the rule `lane_inspection` keeps). Upstream sets
        # `skipped_no_snapshot` on both; its sentence names the path, so the log keeps it and the report does not.
        logger.warning("assertions pass skipped: %s", result.snapshot_error)
        return PassOutcome(
            "assertions", "skipped",
            "this deployment's ClinVar snapshot is here but could not be read; repairing it is the operator's",
        )
    if result.skipped_no_snapshot:
        return PassOutcome("assertions", "skipped", "this deployment holds no ClinVar snapshot")
    return PassOutcome(
        "assertions", "ran",
        f"{len(result.rows)} assertion(s); {len(result.covered)} variant(s) covered, "
        f"{len(result.missing)} with none"
        # Nobody asked, which is not ClinVar having no record (V22).
        + (f", {len(result.not_asked)} not asked" if result.not_asked else ""),
    )


def _gene_metrics(spec_dir: Path, settings: Settings, offline: bool, clients: Any) -> PassOutcome:
    from just_dna_enricher.gene_metrics import (
        GeneMetricsEnrichmentError,
        GeneMetricsUnavailable,
        enrich_gene_metrics,
    )

    # The live leg is gnomAD's API, whose allowance is the deployment's and cannot be bought, so it is
    # used only where the operator opened it for the proxy (`hint_allow_gnomad`) and the caller asked
    # online; otherwise the constraint snapshot answers alone.
    live = not offline and leg_open(settings, "gnomad")
    try:
        result = enrich_gene_metrics(
            spec_dir, mode=settings.enrich_mode, offline=not live,
            constraint_cache=settings.constraint_cache, download=False, write=True,
            client=clients.gnomad if live and clients is not None else None,
        )
    except GeneMetricsUnavailable as exc:
        return _unanswered("gene-metrics", exc)
    except GeneMetricsEnrichmentError as exc:
        return PassOutcome("gene-metrics", "failed", str(exc))
    return PassOutcome(
        "gene-metrics", "ran",
        f"{len(result.rows)} row(s); {len(result.covered)} gene(s) covered, {len(result.missing)} missing"
        + ("" if live else "; snapshot only (the gnomAD API leg is off for this proxy)"),
    )


def _csv_rows(data: bytes) -> list[dict[str, str]]:
    """An uploaded CSV's rows for an estimate, read as the compiler reads it: any line ending, headers stripped. Empty
    where it does not parse, which the run then refuses."""
    try:
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8", errors="replace"), newline="")))
    except csv.Error:
        return []
    return [{str(k).strip(): v for k, v in row.items() if isinstance(v, str)} for row in rows]


def _csv_column(data: bytes | None, column: str) -> set[str]:
    """The distinct non-empty values of one column of an uploaded CSV, for estimating a charge."""
    if not data:
        return set()
    return {value.strip() for row in _csv_rows(data) if (value := (row.get(column) or "").strip())}


#: The model-term tables the gnomAD pass asks about on format 0.12 (upstream's `model_frequencies`, RM542/RM574): the
#: author's `model_terms.csv` and the PGS Catalog's `catalog_score_terms.csv`. Their names, not their rows' models.
MODEL_TERM_TABLES: tuple[str, ...] = ("model_terms.csv", "catalog_score_terms.csv")

#: gnomAD lookups one model term with no position can cost: its rsID, then the two alleles in either order
#: (upstream RM574: 3,000 lookups measured for 1,000 unplaced terms). A placed term costs one.
UNPLACED_TERM_LOOKUPS = 3


def _model_term_lookups(data: bytes | None) -> int:
    """An upper bound on the gnomAD lookups one model-term table costs (0.39). A term with no effect allele is not
    asked about; one with a `chrom` and `start` costs one, and one without costs `UNPLACED_TERM_LOOKUPS`, since a
    placement `resolution.csv` would supply cannot be known before the run."""
    if not data:
        return 0
    total = 0
    for row in _csv_rows(data):
        if not (row.get("effect_allele") or "").strip():
            continue
        placed = (row.get("chrom") or "").strip() and (row.get("start") or "").strip()
        total += 1 if placed else UNPLACED_TERM_LOOKUPS
    return total


#: Requests one study costs the summary-statistics pass before its first variant: the study record, the folder
#: listing, the index and the file's header, with two spare for a host that refuses connects (upstream RM609).
STUDY_REQUESTS = 6


def _spec_table(uploads: dict[str, bytes], name: str) -> bytes | None:
    """The upload's `name` table: the one nearest the root, and never a log's copy, as `plan_layout` reads it."""
    found = [rel for rel in uploads if rel.rsplit("/", 1)[-1] == name and not rel.startswith("logs/")]
    return uploads[min(found, key=lambda rel: rel.count("/"))] if found else None


def spec_subjects(uploads: dict[str, bytes]) -> list[Any]:
    """The module's own variants, by upstream's reading of the normalized spec: every table that names one (0.44).

    What a live leg is sized from. A count off `variants.csv` alone let a spec whose variants sit in another table, or
    under a decoy, ask for any number at the price of none. Empty where the spec cannot be read: the run refuses it."""
    from just_dna_compiler.compiler import load_spec_variants
    from just_dna_enricher.enrich import EnrichmentError, collect_subjects, spec_genome_build

    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = Path(tmp) / "spec"
        for rel, data in uploads.items():
            dest = spec_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        try:
            normalize_spec(spec_dir)
            variants, _errors, _warnings = load_spec_variants(spec_dir)
            return collect_subjects(spec_dir, variants, spec_genome_build(spec_dir), include_study_proxies=False)
        except (EnrichmentError, PublishError, yaml.YAMLError, UnicodeDecodeError, csv.Error):
            return []


def estimate_charges(
    uploads: dict[str, bytes], commands: list[str], settings: Settings, studies: list[str] | None = None,
    lookups: int = 0,
) -> dict[str, int]:
    """What the requested passes' live legs will spend, per `pacing.UPSTREAMS` budget, read off the spec
    before anything runs, so a caller past their allowance is told before the work rather than after.

    An upper bound by construction: a variant the snapshot answers costs nothing upstream, and the
    estimate charges it anyway, which is the same side `/hint/variants` errs on."""
    def table(name: str) -> bytes | None:
        return _spec_table(uploads, name)

    rsids = _csv_column(table("variants.csv"), "rsid")
    genes = _csv_column(table("variants.csv"), "gene")
    proxies = _csv_column(table("studies.csv"), "proxy_rsid")
    pmids = _csv_column(table("studies.csv"), "pmid")
    charges: dict[str, int] = {}

    def add(upstream: str, units: int) -> None:
        if units:
            charges[upstream] = charges.get(upstream, 0) + units

    if "gwas" in commands:
        add("gwas_catalog", len(rsids))
    if "gwas-summary-stats" in commands and studies:
        add("gwas_catalog", STUDY_REQUESTS * len(studies) + lookups)
    if "frequencies" in commands and leg_open(settings, "gnomad"):
        # Since format 0.12 the pass also asks about every model term (0.39), so a genome-wide score is refused by
        # the allowance before any request rather than after its first thousand.
        add("gnomad", len(rsids) + sum(_model_term_lookups(table(name)) for name in MODEL_TERM_TABLES))
    if "gene-metrics" in commands and leg_open(settings, "gnomad"):
        add("gnomad", len(genes))
    if "dosage" in commands:
        add("clingen", 1)
    if "gene-validity" in commands:
        add("clingen", 1)
        add("gencc", 1)
    if "ld-pairs" in commands:
        add("ensembl", len(proxies))
    if "literature" in commands:
        add("ncbi", len(pmids))
        add("literature", len(pmids))
    if "alphagenome expression" in commands and leg_open(settings, "alphagenome"):
        add("alphagenome", 1)
    return charges


def _skipped_or(result: Any, command: str, ran: str) -> PassOutcome:
    if getattr(result, "skipped_offline", False):
        return PassOutcome(command, "skipped", "offline: this pass needs a live source (ask with offline=false)")
    return PassOutcome(command, "ran", ran)


def _gwas(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.gwas import (
        DEFAULT_REQUEST_INTERVAL,
        GwasCatalogClient,
        GwasError,
        GwasNotFound,
        GwasRetired,
        enrich_gwas,
    )

    # Ours, so concurrent runs share one pace (0.39.3, V33); a caller's client is the caller's to close.
    client = None if offline else GwasCatalogClient(gate=paced_gate("gwas_catalog", DEFAULT_REQUEST_INTERVAL))
    try:
        result = enrich_gwas(
            spec_dir, mode=settings.enrich_mode, offline=offline, write=True,
            declared_use=settings.declared_use, client=client,
            # Upstream refuses the argument on a live run, which never reads the lane.
            gwas_catalog_cache=configured_caches(settings)["gwas_catalog"] if offline else None,
        )
    except (GwasRetired, GwasNotFound) as exc:
        return _unanswered("gwas", exc)
    except GwasError as exc:
        return PassOutcome("gwas", "failed", str(exc))
    finally:
        if client is not None:
            client.close()
    if result.skipped_offline:
        # Since 0.14 (RM607) an offline run reads the lane, so the reason is the lane's: none here, or one that
        # cannot answer. Its sentence can name the folder; `derived` scrubs every detail.
        return PassOutcome("gwas", "skipped", f"offline, {result.skipped_reason}; ask the live Catalog with offline=false")
    return PassOutcome(
        "gwas", "ran",
        f"{len(result.rows)} association(s); {len(result.covered)} variant(s) covered, "
        f"{len(result.missing)} with none"
        + ("; from this server's dated GWAS Catalog release, which trails the live Catalog" if offline else "")
        # `missing` is the Catalog's empty answer; these timed out after their retries (format 0.13, RM606).
        + (f"; the GWAS Catalog did not answer for {len(result.unanswered)}, so nothing is known of them: re-run"
           if result.unanswered else ""),
    )


def _positions_to_ask(spec_dir: Path) -> int:
    """Distinct positions the summary-statistics pass would look up in each study, from the table it reads."""
    from just_dna_compiler.compiler import load_csv_rows
    from just_dna_enricher.enrich import EnrichmentError
    from just_dna_enricher.enrich.subjects import module_resolution_rows
    from just_dna_format.resolution import ResolutionRow

    table = spec_dir / "resolution.csv"
    if not table.is_file():
        return 0
    rows, _errors, _warnings = load_csv_rows(table, ResolutionRow, table.name)
    try:
        asked = module_resolution_rows(spec_dir, rows)
    except EnrichmentError:
        return 0  # the pass reads the same rows before it asks anything, and refuses in its own words
    return len({(r.chrom, r.start) for r in asked if r.start is not None})


def _unread_studies(result: Any, asked: int) -> tuple[str, str]:
    """The sentence on every study that could not be read, and the status where none was: by `unread_reasons` alone,
    with a member we do not know quoted and given no remedy."""
    remedies = UNREAD_REMEDY | UNREAD_AMONG_SEVERAL if asked > 1 else UNREAD_REMEDY

    def said(study: str, why: str) -> str:
        remedy = remedies.get(result.unread_reasons.get(study, ""))
        return f"{study} could not be read, so nothing is known of its variants: {why}" + (f" ({remedy})" if remedy else "")

    reasons = set(result.unread_reasons.values())
    status = {frozenset({"unreachable"}): "unavailable", frozenset({"retired"}): "retired"}.get(frozenset(reasons), "failed")
    return "; ".join(said(study, why) for study, why in sorted(result.unread.items())), status


def _summary_stats(
    spec_dir: Path, settings: Settings, offline: bool, studies: list[str], limit: RunLimit | None = None
) -> PassOutcome:
    """Named studies' harmonised tests of the module's variants, nulls included (0.44, upstream RM609). Live only.

    A study that could not be read never raises: it lands in `unread` with upstream's sentence and, in
    `unread_reasons`, the member that says whether a re-run helps."""
    from just_dna_enricher.gwas_sumstats import (
        DEFAULT_REQUEST_INTERVAL,
        SummaryStatsClient,
        SummaryStatsError,
        SummaryStatsUnavailable,
        enrich_gwas_summary_stats,
    )

    command = "gwas-summary-stats"
    if offline:
        return PassOutcome(command, "skipped", "offline: studies' files are read live, there is no snapshot (ask with offline=false)")
    if not studies:  # the route refuses this before the run; said here so the pass never guesses
        return PassOutcome(command, "skipped", "no study was named")
    positions = _positions_to_ask(spec_dir)
    if positions * len(studies) > settings.gwas_summary_stats_max_lookups:
        # The route refused on the module's subjects; `resolution.csv` can place one of them at many positions.
        return PassOutcome(
            command, "skipped",
            f"nothing was asked: {positions} position(s) in resolution.csv times {len(studies)} study(ies) is over this "
            f"server's {settings.gwas_summary_stats_max_lookups} lookups per request",
        )
    limit = limit or RunLimit.within(settings.enrich_timeout_seconds)
    seconds = limit.remaining
    if seconds <= 0:
        return PassOutcome(command, "skipped", "nothing was asked: the request's other work used all of its time")
    client = SummaryStatsClient(gate=paced_gate("gwas_summary_stats", DEFAULT_REQUEST_INTERVAL))  # as in `_gwas`
    try:
        result = enrich_gwas_summary_stats(
            spec_dir, studies, mode=settings.enrich_mode, offline=False, write=True, client=client,
            declared_use=settings.declared_use,
            run_seconds=seconds, study_seconds=seconds, stop=limit.stop,
            # Upstream's limit is per file; ours is per request, so the studies share it.
            max_stream_mb=max(1, settings.gwas_summary_stats_max_stream_mb // len(studies)),
        )
    except SummaryStatsUnavailable as exc:
        return _unanswered(command, exc)
    except SummaryStatsError as exc:
        return PassOutcome(command, "failed", str(exc))
    finally:
        client.close()
    unread, unread_status = _unread_studies(result, len(studies))
    not_asked = [
        f"{len(keys)} variant(s) not asked: {why}"
        for keys, why in ((result.off_build, "resolved on another build than GRCh38"),
                          (result.unplaced, "no GRCh38 position and allele")) if keys
    ]
    if not result.read:
        if unread:
            return PassOutcome(command, unread_status, "; ".join([unread, *not_asked]))
        return PassOutcome(command, "skipped", "; ".join(not_asked) or "no variant has a GRCh38 position to look up")
    said = [
        f"{len(result.read)} of {len(studies)} study(ies) read, {len(result.found)} variant test(s) found, "
        f"{len(result.not_in_study)} not in the study (which is not 'no effect')"
    ]
    said += [
        f"{count} {why}" for count, why in (
            (len(result.other_alleles), "at a position the study holds with other alleles only"),
            (len(result.unreadable), "unknown: the study's lines there could not be read"),
            (sum(result.withheld.values()), "matched line(s) withheld: " + ", ".join(sorted(result.withheld))),
        ) if count
    ]
    return PassOutcome(command, "ran", "; ".join([*said, *not_asked, *([unread] if unread else [])]))


def _frequencies(spec_dir: Path, settings: Settings, offline: bool, clients: Any) -> PassOutcome:
    from just_dna_enricher.frequencies import (
        FrequencyEnrichmentError,
        FrequencyUnavailable,
        enrich_frequencies,
    )

    if not offline and not leg_open(settings, "gnomad"):
        return PassOutcome(
            "frequencies", "skipped",
            "gnomAD's allowance is this deployment's and cannot be bought; the operator has not opened it "
            "to the proxy (REGISTRY_HINT_ALLOW_GNOMAD)",
        )
    try:
        result = enrich_frequencies(
            spec_dir, mode=settings.enrich_mode, offline=offline, write=True,
            client=clients.gnomad if clients is not None and not offline else None,
        )
    except FrequencyUnavailable as exc:
        return _unanswered("frequencies", exc)
    except FrequencyEnrichmentError as exc:
        return PassOutcome("frequencies", "failed", str(exc))
    return _skipped_or(
        result, "frequencies",
        f"{len(result.rows)} row(s); {len(result.covered)} variant(s) covered"
        + (f"; gnomAD answered {len(result.unanswered)} with an error, so nothing is known of them: re-run"
           if result.unanswered else ""),
    )


def _dosage(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.clingen import (
        ClinGenError,
        ClinGenRetired,
        ClinGenUnavailable,
        enrich_dosage_sensitivity,
    )

    try:
        result = enrich_dosage_sensitivity(
            spec_dir, mode=settings.enrich_mode, declared_use=settings.declared_use, offline=offline,
            write=True,
        )
    except (ClinGenUnavailable, ClinGenRetired) as exc:
        return _unanswered("dosage", exc)
    except ClinGenError as exc:
        return PassOutcome("dosage", "failed", str(exc))
    return _skipped_or(result, "dosage", f"{len(result.rows)} gene(s) with a dosage call")


def _gene_validity(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.gene_validity import (
        GeneValidityError,
        GeneValidityRetired,
        GeneValidityUnavailable,
        enrich_gene_validity,
    )

    # Both authorities upstream names for the table, one run each; each run merges into the table.
    said: list[str] = []
    for source in ("clingen", "gencc"):
        try:
            result = enrich_gene_validity(
                spec_dir, source=source, mode=settings.enrich_mode, offline=offline, write=True,
            )
        except (GeneValidityUnavailable, GeneValidityRetired) as exc:
            return _unanswered("gene-validity", exc, source)
        except GeneValidityError as exc:
            return PassOutcome("gene-validity", "failed", f"{source}: {exc}")
        if getattr(result, "skipped_offline", False):
            return _skipped_or(result, "gene-validity", "")
        said.append(f"{source} {len(result.rows)} assertion(s)")
    return PassOutcome("gene-validity", "ran", "; ".join(said))


def _strchive_validity(spec_dir: Path, settings: Settings) -> PassOutcome:
    """STRchive's locus grades as `gene_validity.csv` rows (enricher 0.10, RM498), from this box's snapshot only.

    Always `offline=True`, whatever the caller asked: STRchive has no live API, and upstream's online arm is
    a download of the whole lane when none is held, which a request path never does (a missing snapshot is
    reported, never a pull inside a handler). So it spends no budget and has no `PASS_UPSTREAMS` entry. The
    configured catalogue is passed as configured; `None` lets upstream follow the lane's own variable."""
    from just_dna_enricher.gene_validity import GeneValidityError, GeneValidityUnavailable
    from just_dna_enricher.strchive_validity import enrich_strchive_validity

    try:
        result = enrich_strchive_validity(spec_dir, catalogue=settings.strchive_catalogue, offline=True, write=True)
    except GeneValidityUnavailable as exc:
        return _unanswered("strchive-validity", exc)
    except GeneValidityError as exc:
        return PassOutcome("strchive-validity", "failed", str(exc))
    return PassOutcome(
        "strchive-validity", "ran",
        f"{len(result.rows)} assertion(s); {len(result.covered)} gene(s) with a locus, {len(result.missing)} without",
    )


def _ld_pairs(spec_dir: Path, settings: Settings, offline: bool) -> PassOutcome:
    from just_dna_enricher.ld_pairs import (
        LD_MIN_INTERVAL,
        LdClient,
        LdError,
        LdRetired,
        LdUnavailable,
        enrich_ld_pairs,
    )

    client = None if offline else LdClient(gate=paced_gate("ensembl_ld", LD_MIN_INTERVAL))  # as in `_gwas`
    try:
        result = enrich_ld_pairs(spec_dir, offline=offline, write=True, client=client)
    except (LdUnavailable, LdRetired) as exc:
        return _unanswered("ld-pairs", exc)
    except LdError as exc:
        return PassOutcome("ld-pairs", "failed", str(exc))
    finally:
        if client is not None:
            client.close()
    return _skipped_or(result, "ld-pairs", f"{len(result.rows)} pair(s)")


def _literature(spec_dir: Path, settings: Settings, offline: bool, clients: Any) -> PassOutcome:
    from just_dna_enricher.literature import (
        FulltextRetired,
        FulltextUnavailable,
        LiteratureEnrichmentError,
        LiteratureRetired,
        LiteratureUnavailable,
        enrich_literature,
    )

    shared = {} if clients is None or offline else {
        "eutils": clients.eutils, "europepmc": clients.europepmc, "crossref": clients.crossref,
    }
    try:
        result = enrich_literature(
            spec_dir, mode=settings.enrich_mode, offline=offline, write=True,
            supplement_max_bytes=settings.literature_supplement_max_bytes, **shared,
        )
    except (LiteratureUnavailable, LiteratureRetired, FulltextUnavailable, FulltextRetired) as exc:
        return _unanswered("literature", exc)
    except LiteratureEnrichmentError as exc:
        return PassOutcome("literature", "failed", str(exc))
    return PassOutcome(
        "literature", "ran",
        f"{len(result.rows)} citation row(s)" + ("; offline: nothing was looked up" if offline else "")
        + (f"; supplementary files left unread on {len(result.unread_supplements)} article(s), so a quote not found there "
           "stays unchecked" if result.unread_supplements else ""),
    )


def _expression(
    spec_dir: Path, settings: Settings, offline: bool, interval: ExpressionInterval | None
) -> PassOutcome:
    from just_dna_enricher.expression import ExpressionError, ExpressionUnavailable, enrich_expression

    closed = leg_closed_because(settings, "alphagenome")
    if closed:
        return PassOutcome("alphagenome expression", "skipped", f"AlphaGenome's Atlas is closed here: {closed}")
    if offline and not (interval and interval.plan_only):
        return PassOutcome(
            "alphagenome expression", "skipped",
            "offline: the Atlas is live only, there is no snapshot (ask with offline=false)",
        )
    if interval is None:  # the route refuses this before the run; said here so the pass never guesses
        return PassOutcome("alphagenome expression", "skipped", "no gene interval was given")
    try:
        result = enrich_expression(
            spec_dir, interval.gene, chrom=interval.chrom, start=interval.start, end=interval.end,
            declared_use=settings.declared_use, offline=False, write=True, mane_cache=settings.mane_cache,
            plan_only=interval.plan_only,
        )
    except ExpressionUnavailable as exc:
        return _unanswered("alphagenome expression", exc)
    except ExpressionError as exc:
        # Since 0.14 (RM665) the error carries what the pass had said before it stopped.
        said = list(exc.result.warnings) if exc.result is not None else []
        return PassOutcome("alphagenome expression", "failed", "; ".join([str(exc), *said]))
    if result.skipped:
        return PassOutcome("alphagenome expression", "skipped", str(result.skipped))
    if interval.plan_only:
        if not result.planned:  # upstream stopped short of the plan and says why
            return PassOutcome("alphagenome expression", "skipped", "; ".join(result.warnings) or "no plan was made")
        size = interval.bases
        limit = settings.proxy_alphagenome_max_bp
        return PassOutcome(
            "alphagenome expression", "planned",
            f"{size:,} bp is {result.estimated_snvs:,} variants, about {result.estimated_seconds:,.0f} s of Atlas time; "
            f"nothing was asked"
            + (f". This server scores at most {limit:,} bp per request, so split it" if size > limit else ""),
            would_refuse=INTERVAL_TOO_LARGE if size > limit else None,
        )
    return PassOutcome(
        "alphagenome expression", "ran",
        f"{len(result.rows)} row(s) for {interval.gene} {interval.chrom}:{interval.start}-{interval.end}",
    )


def run_passes(
    spec_dir: Path, settings: Settings, commands: list[str], *, offline: bool, clients: Any = None,
    interval: ExpressionInterval | None = None, studies: list[str] | None = None, limit: RunLimit | None = None,
) -> list[PassOutcome]:
    """Run each requested pass in `PASS_ORDER`, each on its own, and say what happened to every one."""
    runners = {
        "gwas": lambda: _gwas(spec_dir, settings, offline),
        "opentargets enrich": lambda: _opentargets(spec_dir, settings, offline),
        "gwas-summary-stats": lambda: _summary_stats(spec_dir, settings, offline, studies or [], limit),
        "assertions": lambda: _assertions(spec_dir, settings, offline),
        "frequencies": lambda: _frequencies(spec_dir, settings, offline, clients),
        "gene-metrics": lambda: _gene_metrics(spec_dir, settings, offline, clients),
        "dosage": lambda: _dosage(spec_dir, settings, offline),
        "gene-validity": lambda: _gene_validity(spec_dir, settings, offline),
        "strchive-validity": lambda: _strchive_validity(spec_dir, settings),
        "ld-pairs": lambda: _ld_pairs(spec_dir, settings, offline),
        "literature": lambda: _literature(spec_dir, settings, offline, clients),
        "alphagenome expression": lambda: _expression(spec_dir, settings, offline, interval),
    }
    outcomes = []
    for command in PASS_ORDER:
        if command in commands:
            outcome = runners[command]()
            outcome.tables = [table for table, cmd in producers_of((command,))]
            logger.info("pass %s: %s %s", command, outcome.status, outcome.detail)
            outcomes.append(outcome)
    return outcomes
