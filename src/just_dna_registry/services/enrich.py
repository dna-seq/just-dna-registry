"""
Server-side enrichment: the one place `just-dna-enricher` is wired.

`just-dna-format` and `just-dna-compiler` never fetch (CONSTITUTION Principle 2). The enricher is
the only tier permitted to, and the division of labour is a *file*: the enricher writes
`resolution.csv` (rsid → coordinate, VRS allele ids, reference-allele check) and the compiler reads
it. A service that runs `enrich()` and then `compile_module()` is conformant and is the intended
deployment shape; what is forbidden is the compile path importing the enricher — which is exactly
what `compile_module(ensembl_cache=…)`'s deprecated shim does, and why the registry does not use it.

Two callers, one wiring:

* `enrich_spec` — the publish path. Best-effort, offline by default, and its failures become
  `PublishError`s.
* `dry_run` (added with the `/check` endpoint) — the pre-flight. Reports rather than refuses.

The import of `just_dna_enricher` is deliberately **lazy and guarded**, inside the functions. That
is not defensive style, it is the mechanism: a module-level import here would be transitively
reachable from `services/publish.py`, and "the compile path never imports the enricher" would stop
being checkable. `tests/test_enrich_service.py` asserts it.
"""

import asyncio
import json
import logging
import os
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from just_dna_compiler.compiler import content_signature, validate_spec
from just_dna_compiler.hints import DERIVED_TABLE_MODELS
from just_dna_format.layout import sidecar_key
from just_dna_format.normalize import IDENTITY_AUTHORITY_KEYS
from just_dna_format.release_records import parse_version

from just_dna_registry.config import Settings, get_settings
from just_dna_registry.models.api import (
    AcmgCheck,
    AlleleMismatchEntry,
    AnswerUsageEntry,
    CacheLaneStatus,
    CacheStatusReport,
    CheckReport,
    ClinSigComparisonSummary,
    ClinSigConflictEntry,
    DoiCitationEntry,
    EnrichmentReport,
    FrequencyCheck,
    FunctionConflictEntry,
    HlaAssignmentSummary,
    IdentifierCheck,
    LiteratureCheck,
    PgxCheck,
    PlacementSummary,
    RefMismatchEntry,
    RsidWarningEntry,
    SpeciesDeclined,
    SpeciesLinkReport,
    SpecStats,
    SpellableDeletionEntry,
    SpellingSummary,
    StaleRsidEntry,
    ValidationReport,
    VersionRef,
    VrsCoverage,
)
from just_dna_registry.services.reference import reference_state
from just_dna_registry.specfiles import SPEC_YAML
from just_dna_registry.steps import Step
from just_dna_registry.testdata import duplicate_scope_account
from just_dna_registry.version import VersionInfo, installed_enricher, schema_gap_advisory

logger = logging.getLogger("registry.enrich")

#: Snapshots that decide whether a **publish** works. Absent and offline, an rsID-authored module
#: cannot be placed and a strict publish fails — which is why `startup` warns about these at boot.
#:
#: Exactly the two the resolution chain reads. `constraint` sat here until it was noticed that no
#: registry pass reads it: the gene-metrics pass writes an authored sidecar (`gene_metrics.csv`) and
#: this service never runs it, so a missing constraint snapshot cannot cost a publish anything. Under
#: `enrich_require_cache` its presence here made the server *exit at boot* over a file nothing would
#: have opened, and it put "constraint" in the `/check` note that says nothing could be resolved —
#: the same false attribution the PGx set is kept out for.
RESOLUTION_REFERENCES: tuple[str, ...] = ("ensembl", "clinvar")

#: gnomAD gene constraint. Read by the `gene-metrics` pass of `POST .../derived` (since 0.30) and by the keyed
#: lane lookup, and by no publish and no `/check`, so it gates neither and never appears in a finding about a module.
METRICS_REFERENCES: tuple[str, ...] = ("constraint",)

#: The licence-gated PGx snapshots (enricher 0.5.1 / RM38). Kept apart from the three above because
#: they gate a *different* thing — only the opt-in `?pgx=` check reads them — and conflating the two
#: would greet every deployment that never asks for that check with three boot warnings about caches
#: it does not need. They matter for a **hosted** registry specifically: without them the check has
#: only two options, fetch a source that forbids sale live per request on the operator's own
#: acceptance and personal PharmVar key, or skip. Both published rate figures are per IP, so a server
#: multiplies its callers onto one allowance rather than each getting their own.
PGX_REFERENCES: tuple[str, ...] = ("cpic", "pharmvar", "clinpgx")

#: The ACMG SF secondary-findings list, read by the opt-in `?acmg=` pass and by nothing else.
#:
#: **It is a lane like the others and was invisible to `warm-caches` until 0.24**, which is the whole
#: argument for deriving the provisioning set instead of writing it down: the setting existed
#: (`acmg_snapshot_dir`), the pass read it, and the one command an operator runs to provision this box
#: never mentioned it. So a deployment that ran `warm-caches --apply` and saw everything green still
#: had the ACMG pass falling back to a live page — which through 0.6 served SF **v3.2** while the
#: current list is v3.3, a check silently answering about last year's genes.
#:
#: Nothing *upstream* publishes it: the SF workbook is ACMG/Elsevier supplementary material and no one
#: grants redistribution of it. Upstream's only route is therefore a local build from a workbook the
#: operator holds — which a deployment cannot run at all, since that build needs `openpyxl` (a `[dev]`
#: extra there, in no extra here). So `warm-caches` fetches the *built* list instead, from this repo's
#: `assets/acmg_sf/` via `acmg_snapshot_url`; see `cli._fetch_acmg_snapshot`. That
#: is a reason, not a failure, and `warm-caches` reports it as the lane's own recorded sentence.
CHECK_REFERENCES: tuple[str, ...] = ("acmg",)

#: The lanes `/check`'s agreement legs open (0.40, `services/lane_checks.py`), for `lane_readers`. Not in
#: `CHECK_REFERENCES`: that set is what a boot warns about, and a box without these loses one opt-in leg.
AGREEMENT_LANES: tuple[str, ...] = ("strchive", "drug_labels", "alphagenome_avi")

#: The snapshots a pass **in this service** reads. Keys are what `configured_caches` /
#: `available_references` are keyed by, and what the boot check and the `/check` notes name.
#:
#: Narrower than the lanes that exist: `provisionable_lanes()` is every lane the enricher knows about
#: most of which belong to authoring commands this server does not run. **The count is not stated
#: here on purpose** — upstream added a fifteenth in 0.7 and keeps adding them, and a number in prose
#: that no test reads is wrong the first time the registry grows correctly.
#: Naming a lane here is a claim that something on this box opens it, and a lane named here that
#: nothing reads is how `constraint` came to trigger boot warnings and appear in a `/check` note
#: about a resolution failure it could not have caused.
REFERENCE_NAMES: tuple[str, ...] = (
    RESOLUTION_REFERENCES + METRICS_REFERENCES + PGX_REFERENCES + CHECK_REFERENCES
)


#: The snapshot lanes `enrich()` opens, by its `<lane>_cache` parameters: what every enrichment here
#: reads (a publish, `/check`, `POST .../derived`). `enrich_spec` passes exactly these, and a test holds
#: the tuple to `enrich()`'s signature, so a lane upstream adds fails a test rather than resolving
#: ambiently.
#: `dbsnp_history` (format 0.11, RM501: an offline run places an rsID the Ensembl snapshot lacks from it) joined
#: in 0.39, when `enrich()` took its parameter (format 0.12, RM514). Through 0.38 it had none, so the configured
#: path was exported into the lane's own variable at boot.
ENRICH_LANES: tuple[str, ...] = ("ensembl", "clinvar", "pubmind", "civic", "clinvar_gkm", "dbsnp_history")

#: Lanes `enrich()` opens with no parameter for their path (the HLA name check, and since 0.44 a bound score's terms,
#: which it also stores there as it fetches them): `lane_readers` tags them `publish`, so `drop-caches` says what a drop costs. Boot's `export_lane_locations` is what aims them.
AMBIENT_ENRICH_LANES: tuple[str, ...] = ("ipd_imgt_hla", "pgs")

#: The lanes a re-derivation must not run without (0.38), named rather than read off `ENRICH_LANES`: a
#: re-derivation stamps the installed enricher into `verification.json`, so a table written without one of
#: these has converged without its answers and nothing re-derives it again. `missing_rederive_lane` walks it.
REDERIVE_REQUIRED_LANES: tuple[str, ...] = ("dbsnp_history",)


def cache_lanes() -> dict[str, Any]:
    """`{name: CacheLane}` — upstream's registry of every snapshot lane, or `{}` with no enricher.

    **Read this rather than hard-coding which snapshots exist** (format 0.7, RM176). Each lane
    carries its three stages (`resolve`, `rebuild`, `ensure`), where it lives, its licence terms, its
    publish repo, and — for each stage it lacks — the *reason* as a field rather than as an absence.
    A hand-kept list is what this replaced, and upstream's had drifted by three lanes; ours had
    drifted by eight.

    Lazy, like every other enricher import in this module: the compile path must never reach the
    network tier, and a client install has no enricher at all.
    """
    if not enricher_available():
        return {}
    from just_dna_enricher.caches import CACHE_LANES

    return {lane.name: lane for lane in CACHE_LANES}


def provisionable_lanes() -> tuple[str, ...]:
    """Every lane an operator could provision on this box, in the registry's own order.

    Wider than `REFERENCE_NAMES` on purpose. A lane this service never opens is still a lane an
    operator may want here — the same box often runs `just-dna-enricher` authoring commands — and
    `warm-caches` reports the full set so that decision is visible rather than made for them by a
    list nobody updated.
    """
    return tuple(cache_lanes())


def pullable_lanes() -> frozenset[str]:
    """Lanes with a published snapshot to download, derived from the lane's own `ensure` stage.

    **Not a list of names.** A lane without one is unpublished *for a recorded reason* — PharmVar's
    personal, non-transferable key; PubMind's absent terms; NCBI's policy on MANE; ACMG's
    supplementary material — and `lane.unpublished` carries that sentence, so a report can say why
    instead of showing a red cross an operator cannot act on.
    """
    return frozenset(name for name, lane in cache_lanes().items() if lane.ensure is not None)


def publish_lanes() -> tuple[str, ...]:
    """What `warm-caches` provisions with no flag: every lane an enrichment opens that has a published snapshot.

    Through 0.39.1 the default was Ensembl and ClinVar alone, while every publish opened six lanes and a
    re-derivation refused to run without `dbsnp_history` (integration ledger V7). A lane nothing publishes
    (`pubmind`, whose terms forbid it) stays asked for by name: building it is a choice, never a default."""
    pullable = pullable_lanes()
    return tuple(name for name in ENRICH_LANES if name in pullable)


def gated_lanes() -> frozenset[str]:
    """Lanes whose data is licence-gated, so acquiring one applies `declared_use`.

    Derived from `lane.terms`, which is the same object the enricher's own `cache pull` gates on.
    Under a data-usage policy the terms are accepted when the data is *taken*, and a download is
    taking it — so this is checked before the fetch, never after.
    """
    return frozenset(name for name, lane in cache_lanes().items() if lane.terms is not None)


class EnrichmentUnavailable(RuntimeError):
    """The network tier cannot run at all on this deployment.

    Distinct from "enrichment failed": nothing was attempted, because there is nothing to attempt it
    with. The router turns this into `503` — deliberately with no `Retry-After`, since retrying does
    not help until an operator changes the deployment.

    Note what this is **not**: a missing reference snapshot. An earlier cut of this raised here when
    `available_references` came back empty on an online run, which was exactly backwards — a snapshot
    is what makes *offline* resolution possible, and an online run falls through to live Ensembl and
    resolves perfectly well without one. That 503 refused the one configuration that works. A missing
    snapshot now degrades per-pass, with a reason in the report, the way every other finding does.
    """

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__(
            "the enrichment tier is unavailable: " + "; ".join(missing)
        )


@dataclass(frozen=True)
class EnrichOutcome:
    """What one enrichment pass did, in terms the publish path can act on.

    Note what is *not* an error here: unresolved variants. The enricher leaving a variant without a
    position is information, not a refusal — the refusal, if there is one, comes from the compiler's
    strict gate, which names the offenders in the compiler's own words. This carries the context
    that makes that refusal actionable ("offline, against this cache, N left over").
    """

    ran: bool
    mode: str = "best_effort"
    offline: bool = True
    skipped_reason: str | None = None
    fully_resolved: bool = True
    #: How many distinct variants the run considered (upstream RM686): `0` beside `fully_resolved` is nothing to
    #: resolve, never everything resolved. `None` is not counted, which is also a run that did not happen.
    subjects: int | None = None
    unresolved: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    #: Ref mismatches, clin-sig conflicts, stale rsIDs and PAR drops, pre-rendered one per line.
    #: All are reported and never repaired, so they travel as prose rather than as a verdict.
    notes: list[str] = field(default_factory=list)
    #: rsIDs live Ensembl could not be asked about (enricher 0.5.4 / S20). Structured beside the note
    #: in `notes`, because `unresolved_hint` branches on it: the advice for "no snapshot, no egress" and
    #: the advice for "Ensembl 5xx'd" have nothing in common, and the second is a re-run rather than a
    #: fix. Offline it is never a live failure: since format 0.11 (RM508) it holds the rsIDs this box's
    #: snapshots could not place (an unreadable Ensembl lane, or ClinVar the only reference), whose
    #: remedy is the operator's lane repair, never a re-run (integration ledger V1).
    unreachable_rsids: list[str] = field(default_factory=list)
    #: Format 0.8's three answered-but-withheld states (upstream RM272) and the placement comparison's
    #: withheld rsIDs (RM267). Each is a subset of `unresolved`, and `unresolved_hint` branches on them:
    #: only `unanchored_rsids` is transient, so only it earns "re-run".
    unanchored_rsids: list[str] = field(default_factory=list)
    non_nucleotide_rsids: list[str] = field(default_factory=list)
    reference_rejected_loci: list[str] = field(default_factory=list)
    placement_withheld: list[str] = field(default_factory=list)
    #: For another organism, why Ensembl's own species placed an rsID nowhere, or left a position out beside one it wrote:
    #: upstream's reason to the rsIDs (format 0.16, their RM731).
    withheld_rsids: dict[str, list[str]] = field(default_factory=dict)
    partially_withheld_rsids: dict[str, list[str]] = field(default_factory=dict)
    #: rsIDs answered at alleles the genotype cannot host (S85/RM382), and which of them a strand flip fits.
    allele_mismatches: list[str] = field(default_factory=list)
    strand_flipped: list[str] = field(default_factory=list)
    #: The enricher's own `MintResult` (0.5.1 / RM40), or `None` when minting did not run — which is
    #: not the same as a coverage of zero, and the reason this is not two integers.
    vrs: Any = None
    #: Whether this run re-derived (`enrich(rederive=True)`, M12): re-asked every recorded subject
    #: instead of filling gaps. Only `registry upgrade` asks for it; see `enrich_spec`.
    rederived: bool = False
    #: The module states an organism `enrich()`'s sources do not cover, so it asked none of them (upstream RM667):
    #: upstream's `SpeciesDecline`, or `None` when they were asked.
    declined: Any = None
    #: What was asked of the module's own species at Ensembl in place of those (upstream RM683): its `SpeciesLink`, or
    #: `None` when there was nothing to ask. `declined` stays set beside it: the human sources were still not asked.
    species_link: Any = None
    #: The `variant_key`s this run named for asking again (`enrich_spec(fill=)`, 0.37): an `--online` fill of a
    #: kept offline re-derivation's snapshot misses. Empty when nothing was named, which is every other run.
    filled: list[str] = field(default_factory=list)
    #: Under `rederived`, how many re-asked subjects moved, per upstream `DRIFT_CASES` arm (RM394).
    drift: dict[str, int] = field(default_factory=dict)
    #: Under `rederived`, the drift a person may want to read: one line per subject in an arm outside
    #: `QUIET_DRIFT`, upstream's own rendering (`str(SubjectDrift)`). Reported, never a hold (0.31.1).
    drift_to_read: list[str] = field(default_factory=list)
    #: The verification records this run itself wrote, upstream's own list (`own_verification_records`, RM613). A
    #: record in the published block that is not one of these arrived with the spec.
    own_checks: list[Any] = field(default_factory=list)


#: The re-derivation arms the sweep reports as counts only (upstream's guide § 2 step 5: `respelled`
#: "nothing to do", `gained_allele` and `gained_rsid` the source naming more of the same events). Every
#: other arm is listed subject by subject in the run's log and counted on the module's line: `moved`,
#: `lost_allele` and `renamed` want reading, and `undecided` asks for an online re-run. Written as the
#: quiet set, so an arm upstream adds later is listed until somebody decides it is quiet. Since 0.31.1
#: nothing here holds a publish; it decides what the report spells out.
QUIET_DRIFT: frozenset[str] = frozenset({"respelled", "gained_allele", "gained_rsid"})


_shared_clients: Any = None
_clients_lock = threading.Lock()
_shared_sequences: Any = None
_sequences_lock = threading.Lock()
_sequences_warned = False


def shared_sequences(settings: Settings | None = None) -> Any:
    """The one local reference-sequence source every enrichment here reads (0.36), or `None`.

    A re-derivation that left-aligns an indel, checks a reference allele or anchors an indel through the
    resolver reads GRCh38 bases. Upstream's default is the public seqrepo service, one HTTP read at a time,
    which was most of a 13-30 hour sweep; enricher 0.10 reads a local FASTA instead through a `SequenceProxy`
    (`fasta+file://`), which also answers **offline**. One proxy for the process, because it memoizes reads
    and upstream made it shareable across concurrent `enrich()` calls for exactly this host (RM404): every
    `enrich()`, the shared `EnsemblResolver`'s anchor reads (our S166) and the CIViC drafter get the same one.

    Handed out only when `warm-caches` recorded that **every** GRCh38 primary contig binds. Upstream withholds
    a contig whose digest differs and never falls back to the network for it, so a partly binding file would
    turn reads that work today into refusals. Anything short of `bound` answers `None`, which is upstream's
    default, the remote service, said once in the log; `registry upgrade` refuses a re-deriving sweep on it.
    Re-read on every call until bound, so a box provisioned while the server runs picks it up.
    """
    global _shared_sequences, _sequences_warned
    if _shared_sequences is not None:
        return _shared_sequences
    state = reference_state(settings or get_settings())
    if state.state != "bound":
        if not _sequences_warned:
            _sequences_warned = True
            logger.warning(
                "reference sequence is read from the public seqrepo service: the local FASTA is %s (%s)",
                state.state, state.detail,
            )
        return None
    with _sequences_lock:
        if _shared_sequences is None:
            from just_dna_enricher.sequences import SequenceProxy

            # `offline`: a contig the file does not bind is refused, never read from the public service. Enricher
            # 0.12 (RM504) falls back to it otherwise, and `/seqrepo/1/*` promises a 503 there.
            _shared_sequences = SequenceProxy(uri=f"fasta+file://{state.path}", offline=True)
    return _shared_sequences
#: Held around a publish's online `enrich()` while a pass that builds its own paced client is on (the
#: dataset-currency probes; the rsID check left it with enricher 0.8.3's RM418); see `enrich_spec`. Process-wide, for the reason the shared bundle is.
_UNSHARED_EGRESS = threading.Lock()


def shared_lookup_clients(settings: Settings | None = None) -> Any:
    """The process's one `LookupClients` bundle, built on first use.

    Shared rather than per-request because the pacing that keeps us inside gnomAD's and NCBI's stated
    limits lives *on the client object* (`PacingGate`), not in this process globally. N concurrent
    runs holding N bundles would each wait their own 6 seconds and collectively egress at N× the
    intended rate. Those limits are enforced by IP and gnomAD sells no key to raise them, so the
    consequence is the whole deployment being throttled — not the caller who overspent.

    **Sharing is now safe under concurrency, and it was not until enricher 0.5.4 (S15).** `PacingGate`
    was a plain dataclass that read `last`, slept, then wrote it, so two threads could both find the
    interval elapsed, both skip the sleep, and turn a published 3/s budget into 6/s — and this server,
    following the enricher's own advice to hold one bundle, was the arrangement that provoked it.
    Upstream now reserves each caller's slot under a lock and waits for it outside the lock, so N
    threads get N slots spaced one interval apart. Behaviour on a single thread is unchanged.

    That removes the *correctness* reason `enrich_max_concurrency` defaults to 1; it does not remove the
    reason. The budget itself is per IP and shared, so a second concurrent run does not egress faster —
    it waits its turn — which makes the limit a policy choice about latency rather than a race guard.
    Left at 1 deliberately: see `EnrichmentGate` and the setting's own comment.

    **Every member is constructed here.** Since enricher 0.7.0 (RM206) upstream's `lookup.*` legs fill
    an empty field on the bundle they are handed, through `LookupClients.ensure`, and `close()` walks
    `CLIENT_FIELDS`. That covers the `/hint` routes, which hand the bundle whole. It does not cover the
    passes below, which take one client each (`resolver=clients.ensembl`): handed an empty bundle, every
    one of those arguments would be `None`, each pass would build its own client with a fresh
    `PacingGate`, and the process-wide pacing this function exists for would not happen. Through 0.25
    that is exactly what this service did. Built once per process, on the first online run; an offline
    caller never asks for it.

    **The per-request timeout is `enrich_http_timeout_seconds`**, passed through each client's own
    constructor, the one knob upstream exposes for it, and read from the settings of whoever builds
    the bundle first: the server builds it at boot (`hints.observed_intervals(settings)`) with the
    app's own, and a CLI command's first online run passes none, so `get_settings()` answers, which is
    what the CLI itself runs on. Process-wide and first-build-wins for the reason the bundle is, the
    same shape `startup.export_enricher_credentials` documents. Unset keeps upstream's per-client
    values. Retries are not ours to set: attempts are upstream's floor-only `JUST_DNA_HTTP_RETRY_ATTEMPTS`
    and the backoff is fixed in their decorators.
    """
    global _shared_clients
    if _shared_clients is None:
        with _clients_lock:
            if _shared_clients is None:
                from just_dna_enricher.ensembl import EnsemblResolver, EnsemblSettings
                from just_dna_enricher.eutils import EutilsClient, EutilsSettings
                from just_dna_enricher.gnomad import GnomadClient, GnomadSettings
                from just_dna_enricher.grch37 import Grch37Client, Grch37Settings
                from just_dna_enricher.identifiers import OntologyClient
                from just_dna_enricher.literature import (
                    CrossrefClient,
                    EuropePmcClient,
                    PmcIdConverterClient,
                )
                from just_dna_enricher.lookup import LookupClients
                from just_dna_enricher.remote import RemoteSnapshots

                resolved = settings or get_settings()
                timeout = resolved.enrich_http_timeout_seconds
                given: dict[str, float] = {} if timeout is None else {"timeout": timeout}
                # `EutilsClient` reads `NCBI_API_KEY` at construction to pick its interval (3/s
                # without, 10/s with), which is why `export_enricher_credentials` runs at boot and
                # this is built on demand rather than at import.
                _shared_clients = LookupClients(
                    gnomad=GnomadClient(settings=GnomadSettings(**given)),
                    eutils=EutilsClient(settings=EutilsSettings(**given)),
                    europepmc=EuropePmcClient(
                        **given, supplement_seconds=resolved.literature_supplement_seconds
                    ),
                    crossref=CrossrefClient(**given),
                    ontology=OntologyClient(**given),
                    # The local reference for one-sided indel anchors (enricher 0.10, our S166); `None`
                    # keeps upstream's remote default where this box holds no bound FASTA.
                    ensembl=EnsemblResolver(
                        settings=EnsemblSettings(**given), sequences=shared_sequences(resolved)
                    ),
                    # **Every field, and eager on purpose.** Since enricher 0.7.0 (RM206, our S92)
                    # upstream's legs fill an empty field through one locked path
                    # (`LookupClients.ensure`), so a bundle handed whole to `lookup.*` (the `/hint`
                    # routes) fills itself. The passes in this module are handed *single* clients
                    # (`resolver=clients.ensembl`, `client=clients.ontology`, …), and an unfilled
                    # field would arrive as `None` and each pass would build its own unpaced client.
                    # So the bundle is filled here; `test_the_shared_bundle_actually_holds_clients`
                    # holds it to upstream's `CLIENT_FIELDS`.
                    pmc_idconv=PmcIdConverterClient(**given),
                    grch37=Grch37Client(settings=Grch37Settings(**given)),
                    # Enricher 0.9 (RM430): the remote half of a lane's read order, which a `/hint`
                    # leg reads when this box does not hold the lane. **Hugging Face only**:
                    # `proxy_url=""` keeps it from reading `$JUST_DNA_SNAPSHOT_PROXY_URL`, since the
                    # proxy it would name is this registry, asking itself. It pins each lane's head
                    # at its first remote read and keeps that pin for the process's life (the
                    # `/lanes` routes resolve the head per read instead, 0.33); a restart re-pins. The
                    # licence gate judges this box's declaration before any remote read.
                    snapshots=RemoteSnapshots(
                        proxy_url="", proxy_token="", declared_use=resolved.declared_use
                    ),
                )
    if _shared_clients.ensembl.sequences is None and (bound := shared_sequences(settings)) is not None:
        # The reference can bind while the server runs (`warm-caches --apply` in another process), and this bundle
        # lives as long as the process: through 0.39.2 its resolver kept the `None` it was built with and went on
        # reading indel anchors from the public service (integration ledger V49). Replaced rather than amended,
        # because a resolver keeps the reader its first anchor built, and on the **same gate**, so the pace holds. The
        # old one is not closed: a run that started before this may still be asking through it.
        with _clients_lock:
            old = _shared_clients.ensembl
            if old.sequences is None:
                _shared_clients.ensembl = type(old)(settings=old.settings, gate=old.gate, sequences=bound)
    return _shared_clients


_pgs_gate: Any = None


def pgs_catalog_client() -> Any:
    """A fresh PGS Catalog client for one check or one enrichment, paced by the process's one gate.

    The most terms one score may hold is `pgs_max_rows`, handed to `enrich()` as `max_score_terms`: since 0.14 (RM574)
    upstream refuses a score over it before the download where the record states its size, else while reading.

    The pace is shared the way `shared_lookup_clients` shares it, so N concurrent checks wait on one
    spacing rather than egressing N times as fast. The client itself is not shared: upstream calls its
    score cache per-run state, so a process-wide client would serve one request's answers to the next
    (the liaison's design, 2026-11-05; not a `LookupClients` field for that reason).

    The interval is upstream's private `pgs._REQUEST_INTERVAL`, read here and nowhere else, because the
    client keeps its gate private too and no public name exists. Upstream's to name; see the roadmap.
    """
    from just_dna_enricher import pgs
    from just_dna_enricher.net import PacingGate

    global _pgs_gate
    if _pgs_gate is None:
        with _clients_lock:
            if _pgs_gate is None:
                _pgs_gate = PacingGate(pgs._REQUEST_INTERVAL)
    return pgs.PgsCatalogClient(gate=_pgs_gate)


_leg_gates: dict[str, Any] = {}


def httpfs_installed() -> bool:
    """Whether duckdb's `httpfs` extension is on this machine: the shared bundle reads an unheld lane from the Hub
    through it, and upstream only ever *loads* it (`remote.RemoteSnapshots`), so without it that route is closed."""
    import duckdb

    with duckdb.connect(":memory:") as connection:
        row = connection.execute(
            "SELECT installed FROM duckdb_extensions() WHERE extension_name = 'httpfs'"
        ).fetchone()
    return bool(row and row[0])


def install_httpfs() -> str | None:
    """Fetch the extension from duckdb's own repository, once per duckdb version; the reason when it could not be."""
    import duckdb

    try:
        with duckdb.connect(":memory:") as connection:
            connection.install_extension("httpfs")
    except duckdb.Error as exc:
        return str(exc).splitlines()[0]
    return None


def paced_gate(service: str, interval: float) -> Any:
    """The process's one gate for a service whose upstream client paces itself per instance (GWAS Catalog, Ensembl LD).

    Each builds a fresh `PacingGate` when handed none, so two proxy runs would egress at twice the interval. One
    enrichment at a time hid it (`enrich_max_concurrency` is 1 by default, and it is a setting), integration ledger V33."""
    from just_dna_enricher.net import PacingGate

    with _clients_lock:
        return _leg_gates.setdefault(service, PacingGate(interval))


def close_lookup_clients() -> None:
    """Close and drop the shared bundle (application shutdown)."""
    global _shared_clients
    with _clients_lock:
        if _shared_clients is not None:
            _shared_clients.close()
            _shared_clients = None


def enricher_available() -> bool:
    """Whether the network tier is installed (it ships in the `server` extra, not the base install)."""
    try:
        import just_dna_enricher  # noqa: F401
    except ImportError:
        return False
    return True


def configured_caches(settings: Settings) -> dict[str, Path | None]:
    """The cache paths to hand the enricher — **as configured**, not as resolved.

    Every lane this service opens on some path, which since 0.25 means the authoring lanes too: the
    drafting endpoint reads seven that no publish reads. Still narrower than `provisionable_lanes()`
    only in the sense that a lane nothing here opens has no setting; `lane_destinations` covers the
    rest by falling through to each lane's own default.

    The distinction is load-bearing and cost a bug. `enrich()` runs the resolver ladder itself, and
    that ladder reads `None` as *"find one for me"*: explicit argument → `$JUST_DNA_ENSEMBL_CACHE` →
    `$JUST_DNA_PIPELINES_CACHE_DIR` → a platformdirs default. So passing the *resolved* value through
    inverts the intent — a configured-but-empty cache resolves to `None`, and `None` then licenses
    the very ambient discovery the explicit setting existed to prevent. A machine with a stray
    `~/.cache/just-dna-pipelines` would quietly enrich against it while the operator believed the
    deployment was pinned elsewhere.

    Passing the configured path keeps both behaviours honest: set it and discovery cannot happen;
    leave it unset and an existing just-dna-lite cache is reused, which is the documented default.
    """
    return {
        "ensembl": settings.ensembl_cache,
        "clinvar": settings.clinvar_cache,
        # Format 0.8's placement witness (RM267). `enrich()` opens it; not in `REFERENCE_NAMES`, the
        # same call as PubMind and CIViC: an optional lane must not raise a boot warning.
        "clinvar_gkm": settings.clinvar_gkm_cache,
        "constraint": settings.constraint_cache,
        "opentargets": settings.opentargets_cache,
        "gwas_catalog": settings.gwas_catalog_cache,
        "cpic": settings.cpic_cache,
        "pharmvar": settings.pharmvar_cache,
        "clinpgx": settings.clinpgx_cache,
        # The ACMG list, under the name it has had since the pass was written. It is in this map from
        # 0.24 so the one function that says *where this deployment's snapshots are* covers every lane
        # a pass here opens — it was outside, and so was invisible to `warm-caches` and to the boot
        # report while `_acmg_check` was reading it.
        "acmg": settings.acmg_snapshot_dir,
        # The authoring lanes (0.25). No publish pass opens these; the drafting endpoint does, and it
        # passes each drafter its snapshot explicitly for the reason above. Keys are the lane names in
        # `CACHE_LANES`, because `lane_destinations` and `lane_presence` index by those.
        "civic": settings.civic_cache,
        "strchive": settings.strchive_catalogue,
        "mitomap": settings.mitomap_cache,
        "mitomap_miss": settings.mitomap_miss_cache,
        "pubmind": settings.pubmind_cache,
        "drug_labels": settings.drug_labels_cache,
        "mane": settings.mane_cache,
        "dbsnp_history": settings.dbsnp_history_cache,
    }


def lane_destinations(settings: Settings) -> dict[str, Path | None]:
    """Where each **provisionable** lane would be written, as configured — `None` meaning its default.

    Wider than `configured_caches`, which answers only for the lanes a pass here opens. This one
    covers every lane in the enricher's registry, because `warm-caches` provisions them and an
    operator running authoring commands on the same box wants them in the same place. A lane with no
    setting of its own resolves under `$JUST_DNA_PIPELINES_CACHE_DIR` (or the platformdirs default),
    which is the shared base every lane already agrees on — so pointing the base at one directory is
    all a deployment normally has to do.
    """
    configured = configured_caches(settings)
    return {name: configured.get(name) for name in provisionable_lanes()}


def available_references(settings: Settings) -> dict[str, Path | None]:
    """Which reference snapshots this deployment can actually read, without downloading anything.

    Used for *reporting* — the boot check, `registry warm-caches`, and the `503` decision — never to
    build the arguments `enrich()` is called with (see `configured_caches` for why). Resolves through
    the same ladder the enricher would, so what this reports is what a run would find.

    **The resolvers are called with their default, so each reads its lane's variable from the nearest `.env`
    as the run does.** Never pass `load_dotenv_file=False` here: `enrich()` calls them with the default, so
    the report would stop predicting the run (S6's rule), and would fall through to platformdirs and
    describe whatever stray cache the host has, which `configured_caches` exists to forbid. A container
    shows it: the package in `site-packages`, the `.env` in the working directory. A real environment
    variable wins over the file, and the configured setting over both.

    Since enricher 0.15 (RM710) a resolver reads the file without exporting it into `os.environ`. What this
    service needs exported (credentials, `REGISTRY_*`), `config.py` loads itself at import.
    """
    if not enricher_available():
        return dict.fromkeys(REFERENCE_NAMES)

    # **The resolver comes off the lane, not from a map written here.** Six were listed by hand, and
    # a seventh (`acmg`) was resolved nowhere at all while its pass read the setting — the drift a
    # hand-kept list produces, arriving in the function whose whole job is to report what a run would
    # find. `lane.resolve` is the same callable `enrich()` reaches for, which is what makes this
    # report predict its own run rather than describe a parallel one.
    lanes = cache_lanes()
    configured = configured_caches(settings)
    return {
        name: resolve_lane(lanes[name], configured[name])
        for name in REFERENCE_NAMES
        if name in lanes
    }


def resolve_lane(lane: Any, configured: Path | None, unreadable: dict[str, str] | None = None) -> Path | None:
    """`lane.resolve(configured)`, with a lane this server cannot inspect answered as `None` (0.39).

    **Every resolve here goes through this.** Since format 0.12 (RM509) a resolver raises
    `LaneInspectionError` when it cannot inspect a lane (a directory or file the server's user may not read),
    where 0.11 logged and answered `None`. Uncaught, one such lane stopped the server booting and turned
    `/caches`, the keyed lane routes, the hints and `warm-caches` into failures. Upstream's own `enrich()`
    catches it and runs on without the lane, so a pass answers the same.

    `None` alone would say *absent*, and the remedy for absent (pull it) is wrong here: a pull would meet the
    same unreadable directory. So the reason is recorded in `unreadable` when the caller asks, keyed by lane,
    in words that carry no path (`inspection_reason`). Only that type is caught: a wider `OSError` would hide
    a fault upstream has not classified.
    """
    from just_dna_enricher.lane_io import LaneInspectionError

    try:
        return lane.resolve(configured)
    except LaneInspectionError as exc:
        if unreadable is not None:
            unreadable[lane.name] = inspection_reason(exc)
        return None


def inspection_reason(exc: BaseException) -> str:
    """Why a lane could not be inspected, without the path upstream's message carries (it names the file).
    The operating system's own words for the cause (`Permission denied`), else the cause's type."""
    # The chained cause for upstream's `LaneInspectionError`; the error itself for a plain `OSError` (0.39.1,
    # `lane_staleness`). `strerror` never carries the path: that is `filename`, and it is not read.
    cause = exc.__cause__ if isinstance(exc.__cause__, OSError) else exc if isinstance(exc, OSError) else None
    detail = (cause.strerror if cause is not None else None) or type(exc.__cause__ or exc).__name__
    return f"this server cannot read the lane's directory or a file in it ({detail}); fix its permissions"


@dataclass(frozen=True)
class LaneInspection:
    """Every provisionable lane resolved once: where it is (`present`, `None` for not here) and, for each lane
    that could not be inspected at all, why (`unreadable`). `lane_presence` is the first half."""

    present: dict[str, Path | None]
    unreadable: dict[str, str]


def lane_inspection(settings: Settings) -> LaneInspection:
    """`lane_presence` with the unreadable lanes named (0.39). `lane_status`, the boot check, the sweep's
    gate and `warm-caches` read the second half, so a lane that cannot be read is never reported absent."""
    lanes = cache_lanes()
    if not lanes:
        return LaneInspection(dict.fromkeys(provisionable_lanes()), {})
    configured = lane_destinations(settings)
    unreadable: dict[str, str] = {}
    present = {name: resolve_lane(lane, configured.get(name), unreadable) for name, lane in lanes.items()}
    return LaneInspection(present, unreadable)


@dataclass(frozen=True)
class LaneStaleness:
    """`lane_staleness`'s answer: present derived lanes over moved parents (`stale`), and those it could not
    judge (`unreadable`), each with its reason and no path."""

    stale: dict[str, str]
    unreadable: dict[str, str]


def lane_staleness(lanes: Mapping[str, Any], inspection: LaneInspection) -> LaneStaleness:
    """Each present derived lane whose parents moved since it was built, and why, in upstream's words (0.39.1).

    **Asked of the lane, never worked out here** (`CacheLane.stale_reason`, enricher 0.9, the state upstream's
    own `lane_status` calls `stale`). Through 0.39.0 nothing here asked it, so `warm-caches` rebuilt a derived
    lane only on its builder's version and did so before its pulls: on 2026-12-21 both boxes joined `mitomap_miss`
    over the ClinVar the same run then replaced (integration ledger V5). Not part of `lane_inspection`, which
    request paths call: only `warm-caches` reads this.

    The parents are the paths this box resolved, `None` for one it does not hold, which upstream leaves out: a
    parent it cannot compare did not move. As in upstream's own status projection, a lane whose parent is
    unreadable is unreadable too, and so is one whose `stale_reason` raises `OSError` reading a parent's record;
    that catch is at this call only, never around a resolve. `/caches` reads upstream's projection itself.
    """
    stale: dict[str, str] = {}
    unreadable: dict[str, str] = {}
    for name, lane in lanes.items():
        where = inspection.present.get(name)
        if where is None or getattr(lane, "stale_reason", None) is None:
            continue
        blocked = [parent for parent in lane.parents if parent in inspection.unreadable]
        if blocked:
            unreadable[name] = f"its parent {blocked[0]} cannot be read: {inspection.unreadable[blocked[0]]}"
            continue
        parents = {parent: inspection.present.get(parent) for parent in lane.parents}
        try:
            reason = lane.stale_reason(Path(where), parents)
        except OSError as exc:
            unreadable[name] = inspection_reason(exc)
            continue
        if reason:
            stale[name] = reason
    return LaneStaleness(stale, unreadable)


def lane_presence(settings: Settings) -> dict[str, Path | None]:
    """Which of **every** provisionable lane is readable on this box, resolved through its own ladder.

    The wide twin of `available_references`, which stays narrow on purpose: that one answers for the
    lanes a pass *here* opens, and is what the boot check and the `/check` notes are keyed by — a lane
    named there that nothing reads is how `constraint` came to trigger boot warnings about a file no
    pass would open.

    This one exists because a **report** has a different job from a gate. `warm-caches` lists all
    every lane, and reading presence out of the narrow map gave `None` for the ones it does not cover —
    so a lane genuinely provisioned on disk could never render as present, and under `--all` it
    rendered as *missing* and was queued for a download of bytes already there. Same class of defect
    as the one that command was rewritten to fix, arriving through the map rather than the list.

    An unreadable lane is `None` here, as a pass sees it; `lane_inspection` says which.
    """
    return lane_inspection(settings).present


def derived_tables(names: Iterable[str]) -> list[str]:
    """The names among `names` that are tables an enricher run writes (upstream's `DERIVED_TABLE_MODELS`,
    either spelling of the licence sidecar), sorted. Anything else in a spec is authored or unknown, and
    an enricher move says nothing about it."""
    known = {sidecar_key(name) for name in DERIVED_TABLE_MODELS}
    return sorted(name for name in names if sidecar_key(name) in known)


def declared_rederive(written_by: str | None, installed: str | None, table: str) -> bool | None:
    """Whether the enricher releases in `(written_by, installed]` declare a change to how `table` is derived
    (upstream's `derivation_records.needs_rederive`, RM399/RM441, our S161; adopted in 0.36).

    Three-valued, and `None` is *cannot say*, never "unchanged": upstream withholds an all-clear over an
    interval holding a release it never examined (0.8.3 and 0.8.8 today), and so does this for what it
    cannot ask at all: a version that is unknown or unparseable, an interval running backwards (a deploy
    rewound under a held spec), a table upstream does not know. A caller treats `None` as the rule this
    replaced, "any enricher move", so the declaration can only narrow a staleness, never invent one."""
    if not written_by or not installed:
        return None
    from just_dna_enricher.derivation_records import needs_rederive

    try:
        return needs_rederive(written_by, installed, table)
    except ValueError:
        return None


@dataclass(frozen=True)
class LaneAge:
    """Which enricher built a present **derived** lane, against the one installed now.

    **A bandaid, and scoped as one.** `prepare_lane` leaves a present cache alone by design, so a
    derivation upstream corrects in a patch (RM293: MITOMAP's `:` deletions, 47 → 8 unmintable) never
    reaches a box that already built the lane. For a derived lane — one with `parents`, joined
    locally from snapshots already on disk, seconds and no network — rebuilding whenever the builder
    predates the installed enricher is cheap enough to do without asking which patch moved what.
    Lanes that build from a download, a personal key, a pinned release or a workbook are not
    covered: a rebuild there costs somebody's bandwidth or credential on every enricher patch.

    **Versions are compared, never dates.** `release.json` carries `builder_version`, and
    `built_at` would answer a different question (how old the bytes are, not which code made them).
    `stale` is tri-state: an unrecorded or unparseable stamp is *cannot say*, never "current", and
    `warm-caches` names it rather than rebuilding on a guess. A rebuild stamps the installed
    version, so the check converges after one run.
    """

    lane: str
    path: Path
    built_by: str | None
    installed: str | None

    @property
    def stale(self) -> bool | None:
        if self.built_by is None or self.installed is None:
            return None
        try:
            return parse_version(self.built_by) < parse_version(self.installed)
        except ValueError:
            return None


def _builder_version(path: Path) -> str | None:
    """The `builder_version` a snapshot's `release.json` records, or None if it records none."""
    stamp = (path if path.is_dir() else path.parent) / "release.json"
    if not stamp.is_file():
        return None
    try:
        data = json.loads(stamp.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    value = data.get("builder_version") if isinstance(data, dict) else None
    return value if isinstance(value, str) else None


def lanes_to_repull(present: Mapping[str, Path | None], selected: set[str]) -> dict[str, str]:
    """Present pulled lanes whose pull record does not name the repo the lane publishes from now, and why.

    **`warm-caches` handed upstream only the lanes that were absent, so a present cache never met the
    check upstream already makes** (0.28.1). `prepare_lane` re-pulls a cache whose record names another
    repo (RM372: Ensembl moved to `ensembl_variations_split` under the same file names, so a 0.7 cache
    resolves as present) and checks a record-less one against the published manifest once, replacing what
    it does not attest (RM339). The 0.28 upgrade guide sent operators around this command to
    `just-dna-enricher cache pull` instead. Two arms:

    - **pulled from elsewhere**: re-pulled whether or not the lane was selected, as a stale derived lane
      is rebuilt, because it is already here and the operator chose to have it.
    - **no repo recorded**: only for a selected lane, since checking it hashes every file of unknown
      origin once. `registry upgrade` refuses a record-less Ensembl cache (`snapshot_not_current`), so
      this is the route that clears it.

    The decision stays upstream's: this only chooses which present lanes to hand `prepare_caches`, and
    the caller reads the record back afterwards rather than trusting the outcome's route. Since enricher
    0.8.3 (RM420) `warm-caches` also hands every other selected present pulled lane over, for upstream to
    compare its release with the hub's; those need no read-back, since a cache left on another release
    is upstream's stated answer (built here), not a failure.
    """
    from just_dna_enricher.download import pulled_from_elsewhere
    from just_dna_enricher.locations import pull_record_repo

    pullable = pullable_lanes()
    reasons: dict[str, str] = {}
    for name, where in present.items():
        if where is None or name not in pullable:
            continue
        elsewhere = pulled_from_elsewhere(name, where)
        if elsewhere is not None:
            reasons[name] = f"pulled from {elsewhere}, which this lane no longer publishes from; re-pull"
        elif name in selected and pull_record_repo(where) is None:
            reasons[name] = (
                "no pull record says which release it holds; check it against the published files "
                "(replaces any file they do not attest)"
            )
    return reasons


def repull_left_undone(name: str, where: Path | None) -> str | None:
    """Why a lane `lanes_to_repull` named is still not a recorded pull of its current repo, or `None`."""
    from just_dna_enricher.download import pulled_from_elsewhere
    from just_dna_enricher.locations import pull_record_repo

    if where is None:
        return "it no longer resolves"
    elsewhere = pulled_from_elsewhere(name, where)
    if elsewhere is not None:
        return f"its pull record still names {elsewhere}"
    if pull_record_repo(where) is None:
        return "it still carries no pull record"
    return None


def verify_lane_files(settings: Settings, names: Iterable[str]) -> dict[str, tuple[Any, ...]]:
    """Each named lane's files against the digests its build or its hub release recorded (upstream RM612), by lane.

    Upstream's `CacheFileVerification` rows: `answer` is `equal`, `differs`, `missing` or `cannot_say`. The locations are
    exported first, because upstream resolves each lane from its own variable. No names is no lanes here: upstream reads
    an empty selection as every lane, which would hash tens of gigabytes nobody asked about.
    """
    from just_dna_enricher.caches import verify_lanes

    wanted = sorted(set(names))
    if not wanted:
        return {}
    export_lane_locations(settings)
    return {checked.lane.name: checked.files for checked in verify_lanes(wanted)}


def derived_lane_ages(settings: Settings) -> list[LaneAge]:
    """Every **present** lane with parents, and which enricher built it.

    Never one upstream builds only when named (`named_only`, the rsID index: about 42 minutes): once a box built it,
    every enricher patch would have rebuilt it here unasked (integration ledger V27)."""
    present = lane_presence(settings)
    installed = installed_enricher()
    return [
        LaneAge(name, Path(where), _builder_version(Path(where)), installed)
        for name, lane in cache_lanes().items()
        if lane.parents and lane.named_only is None and (where := present.get(name)) is not None
    ]


def rebuild_derived_lane(settings: Settings, age: LaneAge) -> tuple[bool | None, str]:
    """Rebuild a derived lane beside itself, then swap it in. The previous build is **kept**.

    Built into a sibling staging directory and moved across only once finished, because resolvers
    read the target by globbing and a half-written parquet is still a parquet. The old directory is
    renamed to `<name>.pre-<installed>` rather than removed: provisioning never deletes. Parents are
    passed as this deployment resolves them, so a box configuring them only as `REGISTRY_*` paths
    needs no `JUST_DNA_*` export for the build to find them.
    """
    from just_dna_enricher.caches import RebuildRequest, rebuild_lane

    target = age.path
    if not target.is_dir():
        return None, f"{target} is not a directory; rebuild it with `just-dna-enricher cache rebuild`"
    lane = cache_lanes()[age.lane]
    present = lane_presence(settings)
    parents = {name: Path(where) for name in lane.parents if (where := present.get(name)) is not None}
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.rebuild-", dir=target.parent))
    outcome = rebuild_lane(lane, RebuildRequest(out_dir=staging, parents=parents))
    if outcome.built is not True:
        return outcome.built, f"{outcome.detail} (staging left at {staging}; the live lane is untouched)"
    # `mkdtemp` makes the directory 0700, and a server running as another user must still read it.
    staging.chmod(target.stat().st_mode & 0o7777)
    backup = target.with_name(f"{target.name}.pre-{age.installed}")
    suffix = 1
    while backup.exists():
        suffix += 1
        backup = target.with_name(f"{target.name}.pre-{age.installed}.{suffix}")
    target.rename(backup)
    staging.rename(target)
    return True, f"{outcome.detail}; the {age.built_by} build is kept at {backup}"


def build_named_lane(settings: Settings, name: str) -> tuple[bool | None, str]:
    """Build a lane upstream builds only when named (`CacheLane.named_only`, the rsID index), where it is read (0.40).

    `prepare_caches` answers such a lane with the command to run and builds nothing, even when it is asked for by
    name, so `warm-caches --lane` offered a build that `--apply` then declined. A present one (over a parent that
    moved) is swapped as every derived lane is, the old build kept. An absent one is staged beside its place, so no
    reader ever resolves half of it, and a directory already holding something else is refused, never cleared.
    """
    from just_dna_enricher.caches import RebuildRequest, rebuild_lane

    present = lane_presence(settings)
    if (where := present.get(name)) is not None:
        return rebuild_derived_lane(settings, LaneAge(name, where, _builder_version(where), installed_enricher()))
    lane = cache_lanes()[name]
    target = _lane_directory(lane, lane_destinations(settings).get(name))
    if target is None:
        return None, f"no place to build it is configured; set {lane.env_var}"
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        return False, f"{target} holds something that is not a readable snapshot: move it aside first"
    parents = {parent: Path(held) for parent in lane.parents if (held := present.get(parent)) is not None}
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.rebuild-", dir=target.parent))
    outcome = rebuild_lane(lane, RebuildRequest(out_dir=staging, parents=parents))
    if outcome.built is not True:
        return outcome.built, f"{outcome.detail} (staging left at {staging})"
    staging.chmod(target.parent.stat().st_mode & 0o7777)  # `mkdtemp` makes it 0700; the server may be another user
    staging.rename(target)
    return True, outcome.detail


#: Which group of passes here reads each lane, for the one field `REFERENCE_NAMES` cannot carry: a
#: bare `read_here: true` says something opens it and not *what*, and an operator deciding whether a
#: missing snapshot matters needs the second half. Derived from the same four tuples the boot check
#: and `warm-caches` are grouped by, so a lane cannot appear here and be absent from them.
LANE_GROUPS: dict[str, str] = (
    dict.fromkeys(RESOLUTION_REFERENCES, "resolution")
    | dict.fromkeys(METRICS_REFERENCES, "metrics")
    | dict.fromkeys(PGX_REFERENCES, "pgx")
    | dict.fromkeys(CHECK_REFERENCES, "checks")
    | dict.fromkeys(AGREEMENT_LANES, "agreement")
)


def _lane_directory(lane: Any, configured: Path | None) -> Path | None:
    """Where this lane's snapshot would sit — the configured path, else the lane's own default.

    **Not `lane.default_dir()` alone**, which is what `prepare_lane` uses. That function is entitled
    to: `export_lane_locations` has already published the configured path into the lane's own
    variable by the time it runs, so the bare default *is* the configured one. A request path has
    done no such thing, so asking the lane where it would look would answer for a deployment that
    configured nothing.
    """
    if configured is not None:
        return Path(configured)
    try:
        return lane.default_dir()
    except Exception:  # noqa: BLE001 — a resolver that cannot name a default is not a report failure
        return None


def lane_release(lane: Any, where: Path) -> tuple[str | None, bool]:
    """`(release, release_unreadable)` of a snapshot directory, the one reading `/caches` and the lane routes
    share (0.33, S34), so a lane's label reads the same on every route that names it.

    The label is upstream's `release_label`. Present-and-unparseable is not absent, and it is not a data
    failure either: the snapshot is usable and only its provenance is not. The enricher's own `cache
    status` draws the same line. **A label names a release, never the bytes**: a stale copy under the hub's
    newer `release.json` (RM445) reads the new label."""
    from just_dna_enricher.locations import RELEASE_FILENAME, read_release

    release = lane.release_label(where)
    unreadable = not release and (where / RELEASE_FILENAME).exists() and read_release(where) is None
    return release or None, unreadable


def lane_licence(lane: Any) -> tuple[list[dict[str, Any]], str | None]:
    """`(licence, licence_reason)`: every source's terms a lane is read under, or upstream's reason there are none (0.44).

    From `CacheLane.licence_sources` (upstream RM583, our S219): keys into upstream's own terms registry, so a lane
    joined over two sources carries both. `CacheLane.terms` is the declared-use gate and answers another question."""
    from just_dna_enricher.licensing import TERMS_BY_SOURCE

    return [asdict(TERMS_BY_SOURCE[source]) for source in lane.licence_sources], lane.no_licence_sources_reason


def lane_table_terms(lane: Any) -> dict[str, dict[str, Any]]:
    """The tables of a lane that are under terms of their own, not the lane's (0.45, upstream RM721), by table."""
    return {table: asdict(terms) for table, terms in lane.table_terms}


def held_group_licences(where: Path) -> list[dict[str, Any]]:
    """The terms of each optional column group a pull put beside the Ensembl core at `where`, with its name in `group`.

    A group can be stricter than the core: CADD's scores are non-commercial in a snapshot whose core refuses no use
    (0.44.1, upstream RM437's `snapshot_group_terms`). Read off the pull record, so a group on the hub that this box never took is
    not stated. A record that is there and unreadable says so as unknown terms: no groups would be a claim."""
    from just_dna_enricher.licensing import SourceTerms, snapshot_group_terms
    from just_dna_enricher.locations import (
        SNAPSHOT_MANIFEST_FILENAME,
        EnsemblGroupReleaseError,
        LaneInspectionError,
        pulled_groups,
        read_snapshot_manifest,
    )

    try:
        held = sorted(pulled_groups(where))
        manifest = read_snapshot_manifest(where / SNAPSHOT_MANIFEST_FILENAME) if held else None
    except (EnsemblGroupReleaseError, LaneInspectionError) as exc:
        logger.warning("cannot say which column groups %s holds: %s", where, exc)
        unknown = "the snapshot's own records could not be read, so nothing says which optional groups are here"
        return [asdict(SourceTerms(source="ensembl groups", notice=unknown)) | {"group": None}]
    stated = (manifest.groups or {}) if manifest is not None else {}
    return [
        asdict(snapshot_group_terms(name, stated[name].licence if name in stated else None)) | {"group": name}
        for name in held
    ]


def lane_status(settings: Settings, readers: Mapping[str, tuple[str, ...]]) -> CacheStatusReport:
    """Every snapshot lane, its state, and for an absent one the reason and the route it would take.

    The read-only projection behind `GET /caches` and `registry-client caches`. It reads only — no
    download, no build, nothing written — so it is safe on a box with no network and it is the first
    thing to run when a `/check` reports that a source was skipped.

    **Each lane's state is upstream's `caches.lane_status`** (0.45, C5), asked with every path this server
    configured (`locations`, since enricher 0.9), so it reads no `.env` and exports nothing. Through 0.44 a loop
    here answered it a second time. What this adds is what a dashboard needs beside it: the route, the terms,
    who reads the lane, and no path in any sentence. Upstream's `occupied` stays `partial` on the wire.

    **Three states, because `absent` and `partial` send an operator to different places.** A lane whose
    directory holds something that is not a readable snapshot — a build that died after its downloads,
    a payload deleted beside its `release.json`, a stray `.part` — is exactly the case `prepare_lane`
    **refuses** rather than overwrites, since provisioning never deletes. Reporting it as `absent`
    would tell an operator to run a pull that is going to decline.

    **`licence_skip` is the other half of "not provisioned".** A licence-gated lane under a
    `declared_use` that declines it will never arrive from a pull however many times one is run, and
    that is a different instruction from "nobody has pulled it yet". Computed with the enricher's own
    `check_declared_use`, so the report agrees with the gate that will later refuse — the same reason
    `available_references` resolves through the lane's own resolver.

    **`readers` is `lane_readers.lane_readers()`, passed in** because that module is assembled from
    tuples defined here and in modules that import this one, so it cannot be imported back. It is a
    required argument rather than a default: through 0.28.4 `read_here` came off `REFERENCE_NAMES`,
    which names the `/check` groups only and answered false for every lane only enrichment or the
    proxy opens. `REFERENCE_NAMES` stays what the boot check reads.
    """
    declared_use = settings.declared_use
    lanes = cache_lanes()
    if not lanes:
        return CacheStatusReport(enricher_available=False, declared_use=declared_use, lanes=[])

    from just_dna_enricher.caches import lane_status as upstream_status
    from just_dna_enricher.caches import provisioning_closure
    from just_dna_enricher.licensing import LicenseRefusal, check_declared_use

    from just_dna_registry.services.runs import PathScrubber

    scrub = PathScrubber(settings)
    configured = lane_destinations(settings)
    said = {status.lane.name: status for status in upstream_status(list(lanes.values()), configured)}
    statuses: list[CacheLaneStatus] = []
    # A lane the box does not hold is still answered by the caching proxy when it has a repo to read
    # remotely (0.30, `services/lanes.py`); upstream's map is the one the pull itself uses.
    from just_dna_enricher.locations import SNAPSHOT_REPO_IDS

    published = set(SNAPSHOT_REPO_IDS)
    for name, lane in lanes.items():
        status = said[name]
        where = status.path

        skip: str | None = None
        if lane.terms is not None:
            try:
                skip = check_declared_use(lane.terms, declared_use)
            except LicenseRefusal as exc:
                # A refusal and a skip are different outcomes upstream and stay different here: this
                # one is the operator having asked for something the terms forbid, not nobody having
                # asked.
                skip = f"refused: {exc}"

        # What a pull costs on this box (the liaison's C15, upstream RM229/S97): the lane's closure, parents
        # first, less what is already present. `mitomap_miss` stores under a megabyte; its closure is ClinVar.
        fetch = [
            member.name for member in provisioning_closure(lane)
            if said[member.name].path is None and said[member.name].state != "unreadable"
        ]

        if lane.per_host:
            # 0.39.2 (V36): each host fetches its own copy from the source, and nothing publishes a snapshot to
            # download (`ipd_imgt_hla`, whose curators ask hosts not to mirror); upstream's sentence says why.
            route, reason = "buildable", lane.unpublished
        elif lane.ensure is not None:
            route, reason = "pullable", None
        elif lane.rebuild is not None:
            route, reason = "buildable", lane.unpublished
        else:
            route, reason = "none", lane.unbuilt

        licence, licence_reason = lane_licence(lane)
        if name == "ensembl" and where is not None:
            licence += held_group_licences(where)
        statuses.append(CacheLaneStatus(
            licence=licence,
            licence_reason=licence_reason,
            table_terms=lane_table_terms(lane),
            name=name,
            serves=lane.serves,
            state="partial" if status.state == "occupied" else status.state,
            release=status.release or None,
            release_unreadable=status.release_unreadable,
            unreadable_reason=f"{scrub(status.unreadable_reason)}; fix its permissions" if status.unreadable_reason else None,
            stale_reason=scrub(status.stale) if status.stale else None,
            partial_reason=scrub(status.occupied_reason) if status.occupied_reason else None,
            route=route,
            route_reason=reason,
            build_command=lane.build_command,
            licence_gated=lane.terms is not None,
            licence_skip=skip,
            read_here=bool(readers.get(name)),
            readers=list(readers.get(name, ())),
            proxied="local" if status.state in ("present", "stale") else "remote" if name in published else "unavailable",
            group=LANE_GROUPS.get(name),
            configured=configured.get(name) is not None,
            parents=list(lane.parents),
            approx_mb=lane.approx_mb,
            provision_lanes=fetch,
            provision_mb=None if any(lanes[n].approx_mb is None for n in fetch)
            else sum(lanes[n].approx_mb or 0 for n in fetch),
        ))
    return CacheStatusReport(
        enricher_available=True, declared_use=declared_use, lanes=statuses
    )


def export_lane_locations(settings: Settings) -> dict[str, str]:
    """Publish this deployment's configured cache paths into the lane variables the enricher reads.

    **The one thing that makes `prepare_caches` provision where this deployment keeps its snapshots.**
    `prepare_lane` calls `lane.resolve()` and `lane.default_dir()` with no argument, on purpose — the
    route is a property of the lane, not of the caller — so it follows the lane's own ladder:
    `$JUST_DNA_<LANE>_CACHE`, then the shared base. A registry that configures
    `REGISTRY_CLINVAR_CACHE` and nothing else would therefore have its snapshot downloaded somewhere
    the running server never looks, and `warm-caches` would report a green pull followed by a boot
    warning about the same lane.

    `lane.env_var` (format 0.7, S89/RM184) is the variable each lane's own resolver reads, published
    beside the lane rather than restated here — which is what makes this loop right by construction
    rather than by a table somebody has to keep in step.

    **Never overwrites**, matching `export_enricher_credentials`: an operator who exported a lane
    variable directly outranks one who wrote a path into the registry's settings. Returns what it
    actually set, so a caller can report it rather than claim it.
    """
    exported: dict[str, str] = {}
    lanes = cache_lanes()
    for name, path in lane_destinations(settings).items():
        lane = lanes.get(name)
        if lane is None or path is None or os.environ.get(lane.env_var):
            continue
        os.environ[lane.env_var] = str(path)
        exported[lane.env_var] = str(path)
    return exported


def vrs_coverage(mint: Any) -> VrsCoverage:
    """Project the enricher's `MintResult` onto the API model. `None` in → nothing claimed.

    Through 0.11 this counted the slots itself, over `EnrichmentResult.rows`, because `enrich()`
    computed a `MintResult` and dropped it. Enricher 0.5.1 returns it (RM40), so the counting is
    gone — and with it the two rules a re-implementation had to get right and could silently get
    wrong: per **ALT slot** rather than per row, and an *absent* `vrs_id` cell counting as
    `len(alts)` unnamed slots rather than as no slots at all. The second is the dangerous one, since
    getting it wrong reports a table where nothing minted as flawless coverage out of a denominator
    of nothing. Now the numbers are the enricher's, so a dry run cannot disagree with the manifest a
    publish would stamp.

    What arrived with them is `unmintable_reasons` — the actionable half, previously reachable only
    as a log line. "No refget table for build GRCh37" and "needs the reference sequence" are the
    tier's own limits, which no authored edit clears; a publisher shown only a shortfall would go
    looking for a mistake that is not theirs.
    """
    if mint is None:
        return VrsCoverage()
    return VrsCoverage(
        alleles=mint.alleles,
        identified=mint.identified,
        # Derived upstream, not stored twice. Vacuous on an empty table — "complete out of zero"
        # says nothing, so it is `None` rather than `True`.
        complete=mint.complete if mint.alleles else None,
        unmintable_reasons=dict(mint.unmintable_reasons),
    )


#: The tables the stats fallback below counts beside `variants.csv`, when upstream's own collection refuses
#: a table and an exact count cannot be had. `studies.csv` is here because a study's `proxy_rsid` is a
#: subject since enricher 0.8 (RM331); counting every study row over-counts, the safe direction.
FALLBACK_SUBJECT_TABLES: tuple[str, ...] = (
    "pharm_variants.csv",
    "haplotypes.csv",
    "haplotype_open_positions.csv",
    "heteroplasmy.csv",
    "studies.csv",
)


def enrichment_subject_count(spec_dir: Path, stats: SpecStats) -> int:
    """How many subjects an `enrich()` on this spec would ask about: upstream's own `collect_subjects`.

    Not `variant_count`, which counts `variants.csv` and nothing else: a PGx module has none and hands the
    network tier its PGx rows (the format's `pgx_slco1b1_simvastatin`: nine rows naming one variant, so one
    subject; `variant_count` absent). The cap exists because these upstreams throttle by IP and gnomAD sells no key, so an overspend
    throttles the whole deployment.

    **Upstream's collection, not a mirror of it** (the liaison's C13; public since RM158). Through 0.32 this
    summed a hand-kept list of tables, which missed what upstream added: a study's LD proxy (RM331, 0.8)
    is a subject and was counted nowhere, so a module leaning on proxies under-counted, the direction
    that costs the deployment its rate limit. Now the count is upstream's list, deduplicated by
    `variant_key` as the run will. The declared build does not move a count (a key is build-free).

    Called after the modeless gate passed, so upstream's refusal of a table (`EnrichmentError`) is
    unexpected; it falls back to the stats bound over `FALLBACK_SUBJECT_TABLES`, which over-counts.
    """
    from just_dna_compiler.compiler import load_spec_variants
    from just_dna_enricher.enrich import EnrichmentError, collect_subjects

    variants, _, _ = load_spec_variants(spec_dir)
    try:
        return len(collect_subjects(spec_dir, variants))
    except EnrichmentError:
        return stats.variant_count + sum(stats.table_rows.get(n, 0) for n in FALLBACK_SUBJECT_TABLES)


def clin_sig_partial_note(comparison: Any) -> str | None:
    """The line for a cross-check that ran and withheld some authored values, or `None` (0.40, V2).

    `clin_sig_not_checked` stays `None` for it, so without this a run that asked ClinVar nothing read as a clean
    one. The sentence is upstream's own (`str(ClinSigComparison)`), which words each reason."""
    if comparison is None or not comparison.not_asked:
        return None
    return f"clin_sig cross-check was partial: {comparison}. The conflict list says nothing about the ones not asked."


def _clin_sig_comparison(comparison: Any) -> ClinSigComparisonSummary | None:
    if comparison is None:
        return None
    return ClinSigComparisonSummary(
        compared=comparison.compared, no_record=comparison.no_record, not_asked=comparison.not_asked,
        not_asked_reasons=dict(Counter(reason for _key, reason in comparison.not_asked_reasons)),
    )


def _hla_assignment(check: Any, settings: Settings) -> HlaAssignmentSummary | None:
    """Upstream's `HlaAssignmentCheck` as the report carries it (0.40, V9). A skipped one can quote the operating
    system on a file it could not open, so its text goes through the scrubber the run logs use."""
    if check is None:
        return None
    from just_dna_registry.services.runs import PathScrubber

    return HlaAssignmentSummary(
        subjects=check.subjects, findings=check.findings, skipped=check.skipped, release=check.release,
        notice=check.notice, detail=PathScrubber(settings)(check.detail),
    )


def clin_sig_skip_note(reason: str | None) -> str | None:
    """Turn `EnrichmentResult.clin_sig_not_checked` into a line for a publisher, or `None`.

    Exists because an empty `clin_sig_conflicts` is ambiguous in the one direction that matters:
    "compared everything, nothing disagreed" and "never compared" render identically, and only the
    first is reassuring. Enricher 0.5.2 (S4) supplies the reason; this tier's job is to say it in
    terms of *this deployment*, since a publisher cannot see the server's settings.

    Which is why `not_requested` is reported here and deliberately **not** by the enricher's own CLI.
    There it is the author's own `--no-verify-clinsig` echoed back at them, so it is noise; here it is
    `REGISTRY_ENRICH_VERIFY_CLINSIG=false`, a choice the operator made and the publisher has no way
    to observe. Suppressing it would hand back a silence that reads as a clean check.

    The tautology reason arrives as prose rather than a token, and is passed through as written — it
    names the pins that matched, which is the part a publisher needs in order to agree with it.
    """
    if reason is None:
        return None
    if reason == "not_requested":
        return (
            "clin_sig cross-check did not run: this deployment has it switched off "
            "(REGISTRY_ENRICH_VERIFY_CLINSIG=false), so no authored clin_sig was compared against "
            "ClinVar. An empty conflict list here is not a clean bill of health."
        )
    if reason == "no_snapshot":
        return (
            "clin_sig cross-check did not run: no ClinVar snapshot is provisioned on this "
            "deployment, so no authored clin_sig was compared. Run `registry warm-caches --apply` "
            "to make the check possible. An empty conflict list here means unchecked, not clean."
        )
    if reason == "unusable_snapshot":
        # 0.39.2 (V23): a bare token through 0.39.1. Absent and unreadable are the two histories a pull and a repair
        # tell apart; upstream's `clinvar_inspection_error` names the path, so the reason is ours in words.
        return (
            "clin_sig cross-check did not run: this deployment's ClinVar snapshot is here but could not be read, "
            "so no authored clin_sig was compared. Repairing it is the operator's (`registry warm-caches` names a "
            "lane it cannot read). An empty conflict list here means unchecked, not clean."
        )
    return f"clin_sig cross-check did not run: {reason}"


def offline_unreachable_sentence(rsids: list[str]) -> str:
    """What an offline `unreachable_rsids` means, and who fixes it (integration ledger V1).

    Offline nothing is asked of live Ensembl, so a key upstream reports as unreachable there was left
    unplaced by this box's own snapshots: an Ensembl lane it could not read, or ClinVar answering alone
    (format 0.11, RM508). A re-run against the same snapshot gives the same answer, so the remedy is the
    operator's lane repair, and the sentence names it rather than sending a publisher round again.
    """
    listed = ", ".join(rsids[:5]) + (f" … ({len(rsids)} total)" if len(rsids) > 5 else "")
    return (
        f"{len(rsids)} rsID(s) could not be placed from this box's snapshots ({listed}): the run was offline, so "
        f"nothing was asked of live Ensembl, and their absence is unchecked rather than established. The cause is "
        f"a snapshot that could not answer (an unreadable Ensembl lane, or ClinVar as the only reference), which "
        f"is the operator's to repair: `registry warm-caches` shows which lane is unreadable or absent; drop an "
        f"unreadable one with `registry drop-caches --lane <lane> --apply`, then `registry warm-caches --apply "
        f"--lane <lane>`. Re-running against the same snapshot gives the same answer."
    )


def declined_sentence(declined: Any, link: Any = None) -> str:
    """Why the enrichment lists beside this are empty: the human sources were not asked, which is not nothing being found.

    `link` is what happened at Ensembl's own species (upstream RM683), read by its `outcome` member. An outcome upstream
    adds later is named as it is, never read as asked."""
    human = f"the module states species {declined.species}, and {declined.source} cover human only, so none was asked"
    unchecked = "no reference allele, rsID or classification was checked"
    if link is None:
        return f"{human}: nothing was resolved, and {unchecked}"
    if link.outcome == "asked":
        return (
            f"{human}; Ensembl's {link.species} was asked where each rsID sits on {link.served}, and {unchecked}. "
            f"The compiler does not apply those positions: copy them from resolution.csv into variants.csv"
        )
    why = {
        "other_build": f"Ensembl serves {link.species} on {link.served}, not on this module's {link.genome_build}",
        "not_asked": f"this run was offline, and only live Ensembl knows {link.species}",
        "unreachable": f"Ensembl did not say which assembly it serves {link.species} on",
    }.get(link.outcome, f"Ensembl's {link.species}: {link.outcome}")
    return f"{human}: nothing was resolved ({why}), and {unchecked}"


def _place_another_organism(link: Any) -> str:
    """What the author of a non-human module does about a variant with no position.

    Writing it into `variants.csv` is the only thing that compiles: the compiler applies `resolution.csv` on GRCh38
    alone, placed rows included (measured 2026-12-24 on upstream 1e5eeb3e; its own refusal says the table is not read)."""
    author = "Author chrom, start and ref for them in variants.csv: the compiler reads no resolution table for this build"
    if link is None:
        return f"{author}. Or check the species if this module is about a person."
    ask = "`registry-client derived --online` hands Ensembl's positions back in resolution.csv, to copy from"
    if link.outcome == "other_build":
        return f"{author}. Ensembl can place them only on {link.served}, for a module on that assembly."
    if link.outcome == "unreachable":
        return f"{author}. {ask}; Ensembl did not answer this time, so re-run."
    return f"{author}. {ask}."


def species_withheld_notes(withheld: dict[str, list[str]], partly: dict[str, list[str]]) -> list[str]:
    """Why Ensembl's own species gave no position, or not every one, by upstream's reason (their RM731).

    The reason is upstream's token, shown as it is: a word of ours for each would miss the next one they add."""
    def causes(found: dict[str, list[str]]) -> str:
        return "; ".join(
            f"{reason} ({', '.join(rsids[:5])}{' …' if len(rsids) > 5 else ''})" for reason, rsids in sorted(found.items())
        )

    notes = []
    if withheld:
        notes.append(f"Ensembl answered, and nothing it gave could be written as a position: {causes(withheld)}")
    if partly:
        notes.append(f"Ensembl placed these rsIDs, and also gave a position that was left out: {causes(partly)}")
    return notes


def _render_notes(result: Any, *, offline: bool = False) -> list[str]:
    """Flatten an `EnrichmentResult`'s findings into one line each.

    Every one of these is reported-never-repaired by design, so they stay prose. The ref-mismatch
    line names the shift when the enricher established one, because a `+1` shift is almost always a
    wrong `start` rather than a wrong `ref` — the single most expensive authoring mistake in the
    format, and one that passes every offline gate.

    The clin_sig *skip* is here beside the clin_sig *conflicts* on purpose: the two are mutually
    exclusive and a reader of one needs the other, so they are never rendered from separate places.
    For the same reason the unreachable-rsID line sits immediately above the stale-rsID ones: they are
    the two halves of what happened to an rsID, and one of them is "we never found out".
    """
    notes: list[str] = [declined_sentence(result.declined, result.species_link)] if result.declined is not None else []
    notes += species_withheld_notes(result.withheld_rsids, result.partially_withheld_rsids)
    for mismatch in result.ref_mismatches:
        shift = getattr(mismatch, "shift", None)
        detail = (
            f" — the authored ref matches {shift:+d} base(s) away, so `start` is likely wrong, "
            f"not `ref`"
            if shift
            else ""
        )
        notes.append(
            f"ref mismatch {mismatch.variant_key} at {mismatch.chrom}:{mismatch.start}: "
            f"authored {mismatch.claimed!r}, reference has {mismatch.actual!r}{detail}"
        )
    for conflict in result.clin_sig_conflicts:
        notes.append(
            f"clin_sig conflict {conflict.variant_key}: authored {conflict.authored!r}, "
            f"ClinVar says {conflict.clinvar!r} ({conflict.confidence})"
            + (" — opposed calls" if conflict.opposed else "")
        )
    skipped = clin_sig_skip_note(result.clin_sig_not_checked)
    if skipped:
        notes.append(skipped)
    partial = clin_sig_partial_note(result.clin_sig_comparison)
    if partial:
        notes.append(partial)
    unreachable = list(result.unreachable_rsids)
    if unreachable and offline:
        notes.append(offline_unreachable_sentence(unreachable))
    elif unreachable:
        # Never folded into the unresolved count. That count says how many keys have no position; this
        # says that for some of them nobody established there is none — the request failed. An
        # empty-answer and a no-answer are indistinguishable in `unresolved`, and only one of them is
        # worth re-running, which is the whole of S20.
        notes.append(
            f"{len(unreachable)} rsID(s) could not be asked of live Ensembl (the request failed, so "
            f"the answer is unchecked rather than empty): {', '.join(unreachable[:5])}"
            + (f" … ({len(unreachable)} total)" if len(unreachable) > 5 else "")
            + ". Re-run before treating these as rsIDs Ensembl does not have."
        )
    for status in result.stale_rsids:
        current = f" (now {status.current})" if status.current else ""
        notes.append(f"rsID {status.rsid} is {status.state}{current}")
    for rsid, chrom, start in result.par_twins_dropped:
        notes.append(
            f"pseudoautosomal {rsid} recorded once on X; the {chrom}:{start} spelling was dropped"
        )
    return notes


def rsid_warning_entries(statuses: Iterable[Any]) -> list[RsidWarningEntry]:
    """Upstream's `EnrichmentResult.rsid_warnings` (format 0.12, RM546/RM547) as the report carries them: the
    warning's sentence and its code, which a `CodedWarning` holds and a plain string does not."""
    return [
        RsidWarningEntry(
            rsid=s.rsid, state=s.state, code=getattr(s.warning, "code", None), warning=str(s.warning),
            live_asked=s.live_asked, replayed=s.replayed,
        )
        for s in statuses
        if s.warning is not None
    ]


def snapshot_not_current(settings: Settings) -> str | None:
    """Why this box's Ensembl snapshot is not the release a re-derivation must read, or a lane it reads
    is missing (`missing_rederive_lane`, 0.38), or `None`.

    Asked once, before `registry upgrade` re-derives anything (M12). Re-deriving against the old
    release reads the old answers back, and every module it re-publishes is a PATCH that has to be
    re-done (upstream's guide § 2 step 5: "pull the lane first ... re-deriving against it repeats the
    line"). The lane moved repos under the same file names (RM372), so only its pull record tells the
    two apart, and upstream's `download.pulled_from_elsewhere` is the one reading of it (the record
    spells the repo as its fsspec prefix, `datasets/<org>/<repo>/data`, so comparing it with a repo id
    here would refuse every correctly pulled cache). It reads an unfinished switch as the old repo. A
    cache whose record names no repo is not evidence either way upstream, and **refuses here**: the
    sweep's PATCHes are permanent, and the pull that settles it costs nothing on a box that already
    holds the new release.
    """
    from just_dna_enricher.download import pulled_from_elsewhere
    from just_dna_enricher.locations import pull_record_repo

    pull = "registry warm-caches --apply"
    cache = available_references(settings)["ensembl"]
    if cache is None:
        unreadable = lane_inspection(settings).unreadable.get("ensembl")  # 0.39: never "pull it" for this
        if unreadable is not None:
            return f"the Ensembl snapshot is on this box but {unreadable}"
        return f"no Ensembl snapshot is provisioned on this box; run `{pull}` first"
    if pull_record_repo(cache) is None:
        return (
            f"the Ensembl snapshot at {cache} records no repo it was pulled from, so it cannot be told "
            f"from the old release; run `{pull}` first"
        )
    elsewhere = pulled_from_elsewhere("ensembl", cache)
    if elsewhere is not None:
        return f"the Ensembl snapshot at {cache} was pulled from {elsewhere}, the old release; run `{pull}` first"
    return missing_rederive_lane(settings)


def missing_rederive_lane(settings: Settings) -> str | None:
    """Why a re-derivation would run without a lane it must read, or `None` (0.38).

    Part of `snapshot_not_current`, for the same reason: a re-derivation stamps the installed enricher into
    `verification.json`, and from then on the table has converged, so one run without `dbsnp_history` (format
    0.11, RM501) writes the catalog's one 0.11 re-derivation without its placements and withdrawals, and
    nothing would re-derive it again until a later release declared another change. The enricher only logs
    the lane's absence, at INFO."""
    lanes, configured = cache_lanes(), configured_caches(settings)
    for name in REDERIVE_REQUIRED_LANES:
        lane = lanes.get(name)
        unreadable: dict[str, str] = {}
        if lane is not None and resolve_lane(lane, configured.get(name), unreadable) is None:
            if name in unreadable:
                return f"the {name} snapshot is on this box but {unreadable[name]}; a re-derivation run without it is final"
            return (
                f"the {name} snapshot is not provisioned on this box, and a re-derivation run without it is "
                f"final; run `registry warm-caches --apply --lane {name}` first"
            )
    return None


def rederive_changelog(outcome: EnrichOutcome) -> str:
    """The paragraph a re-derived successor's changelog carries (M12), from what the run reported.

    Counted by upstream's arm and in upstream's words for the arm, so the record says what moved
    without restating the enricher's judgement. A table that answered identically says that too: an
    absent paragraph would read the same as a sweep that never re-derived.
    """
    where = "offline, from this registry's snapshots" if outcome.offline else "online"
    if not outcome.drift:
        moved = "no recorded resolution answers differently"
    else:
        moved = ", ".join(f"{count} {case}" for case, count in sorted(outcome.drift.items()))
        moved = f"re-asked subjects that answer differently: {moved}"
    return f"\n\nResolutions re-derived ({where}) against the current reference snapshot; {moved}."


def fill_changelog(outcome: EnrichOutcome, placed: int) -> str:
    """The paragraph an `--online` fill adds to the successor's changelog (0.37), from what it asked."""
    asked = len(outcome.filled)
    drift = ", ".join(f"{count} {case}" for case, count in sorted(outcome.drift.items()))
    moved = f" ({drift})" if drift else ""
    return (
        f"\n\nSnapshot misses asked again online: {asked} subject(s) the offline re-derivation left unplaced, "
        f"{placed} placed by live Ensembl{moved}; every other resolution carried as re-derived."
    )


def enrich_spec(
    spec_dir: Path,
    settings: Settings,
    *,
    action: Step | None = None,
    rederive: bool = False,
    fill: Collection[str] | None = None,
    offline: bool | None = None,
) -> EnrichOutcome:
    """Produce `resolution.csv` in `spec_dir`, ahead of the compile. Never raises on findings.

    Synchronous and blocking — it belongs on the same threadpool worker as the compile that follows
    it, which is why the publish router's single `run_in_threadpool` wraps both and this adds none
    of its own.

    Runs `mode="best_effort"` regardless of `compile_strict`, and that is load-bearing rather than
    lenient: `enrich(mode="strict")` raises *before* writing, so a strict failure would leave no
    resolution table at all — nothing to diagnose from, and a re-run that repeats the entire network
    pass. Letting the compiler's strict gate refuse instead keeps the table on disk and produces an
    error that names the variants.

    Raises `PublishError("enrich_failed")` only when the enricher itself refuses (a withdrawn rsID,
    an unreadable CSV) — never for unresolved variants, which ride on the outcome.

    `rederive` re-asks every recorded subject rather than filling gaps (M12, upstream's guide § 2
    step 5), and is the sweep's alone: an ordinary publish keeps merge-not-clobber, because the
    `resolution.csv` an author uploads is theirs and a publish is not the place to re-open it. Not a
    setting for the same reason: a setting is one edit away from re-deriving every publish.

    `fill` names `variant_key`s to ask again although `resolution.csv` already records them (upstream's
    `rederive_subjects`; 0.37). An unplaced subject is recorded too, as a `not_found` row, and merge-not-clobber
    never re-asks a recorded subject, so an online pass over an offline table leaves every snapshot miss as it was
    (measured 2026-12-10). `registry upgrade --online` passes the kept table's unplaced subjects here; every
    other recorded row is carried verbatim.
    """
    from just_dna_registry.services.publish import PublishError
    from just_dna_registry.services.species_gate import whole_run_refusal

    if not settings.enrich_enabled:
        return EnrichOutcome(ran=False, skipped_reason="enrichment disabled")

    if not enricher_available():
        logger.warning("enrichment requested but just-dna-enricher is not installed")
        return EnrichOutcome(
            ran=False,
            skipped_reason="just-dna-enricher is not installed (install the `server` extra)",
        )

    from just_dna_enricher.enrich import EnrichmentError, enrich
    from just_dna_enricher.pass_species import SpeciesMismatch

    caches = configured_caches(settings)
    # `offline` is the caller's word, given only by `/derived` for an organism no snapshot here covers.
    offline = settings.enrich_offline if offline is None else offline
    refs = available_references(settings)
    if offline and refs["ensembl"] is None and refs["clinvar"] is None:
        # Not fatal here: a spec that authors its own coordinates needs no resolution at all, and
        # refusing would break those modules for no reason. The strict compile is the gate that
        # knows whether this actually cost anything.
        logger.warning("offline enrichment with no provisioned snapshot — resolution will be empty")

    # The same shared bundle `/check` uses, for the same reason: the outbound pacing lives on the
    # client object, so a publish that built its own would start its interval from zero and egress
    # on top of whatever a concurrent dry run was already spending — against one IP, on a budget
    # gnomAD sells no key to raise. Only constructed online: offline the enricher builds neither a
    # resolver nor a gnomAD client, so there is nothing to share and nothing to pace.
    clients = None if offline else shared_lookup_clients()
    # **A pass that builds its own paced client runs one enrichment at a time.** The dataset-currency
    # probes (`verify_datasets`) build their own clients and `enrich()` accepts none for them, so their
    # pacing is per run, and N concurrent publishes (`upgrade --jobs`, or a server's threadpool) would
    # ask each source at N times its rate. Held only online with that pass on: with the defaults every
    # live request paces through the shared bundle and nothing waits here.
    # The dbSNP check (`verify_rsids`) needed the same lock through enricher 0.8.2: `check_rsids` builds
    # a fresh `EutilsClient`. Since 0.8.3 (RM418, our floor) a client built without a gate takes the
    # process's one gate for its service and interval, which our bundle's `EutilsClient` takes too, so
    # every NCBI request in this process paces together and the rsID check runs concurrently. The
    # dataset half waits for upstream's RM419 (the same class beyond NCBI).
    serialized = not offline and settings.enrich_verify_datasets
    # Format 0.12 (RM542): an online run fetches a bound score's terms. Our client, so the fetch is paced on the
    # process's one PGS gate; built per run, since its score cache is per-run state.
    pgs_client = None if offline else pgs_catalog_client()
    if serialized:
        _UNSHARED_EGRESS.acquire()

    try:
        result = enrich(
            spec_dir,
            mode=settings.enrich_mode,
            offline=offline,
            # Recorded on a bound PGS score's licence row (0.39.2, V18): `unstated`, its default, refuses an
            # academic score at the compile although this deployment declared a use it allows.
            declared_use=settings.declared_use,
            # The bundle beside the single clients: `enrich()` has no parameter of its own for the NCBI client its dbSNP
            # witness asks through, and built one without `enrich_http_timeout_seconds` (integration ledger V31).
            clients=clients,
            resolver=clients.ensembl if clients else None,
            pgs_client=pgs_client,
            max_score_terms=settings.pgs_max_rows,
            gnomad_client=clients.gnomad if clients else None,
            # The wrong-build diagnosis asks the GRCh37 service. Left out through 0.28.1, so every
            # online run built its own `Grch37Client` with a fresh `PacingGate` beside the bundle's:
            # the "fill every field" hole one level down, at the call rather than the construction,
            # and N concurrent runs (a `--jobs` sweep) egressed at N times the interval.
            grch37_client=clients.grch37 if clients else None,
            # Every lane `enrich()` takes, never one left to its default: an omitted `*_cache` is
            # `None`, and `None` is the ambient discovery the configured path exists to forbid.
            # PubMind and CIViC were omitted through 0.27.0, so a server's came from wherever the
            # enricher looked, into `published_refutation` and `verification.json`. `ENRICH_LANES`
            # is the list, and what `drop-caches` and `warm-caches --proxy` read as "publish opens".
            **{f"{lane}_cache": caches[lane] for lane in ENRICH_LANES},
            use_clinvar=settings.enrich_use_clinvar,
            # Passed as configured, `offline` beside them. `enrich()` already gates both on it —
            # the gnomAD link and the dbSNP currency check are live-only — and an `and not offline`
            # here would only take the decision away from the pass that reports on it: with the
            # setting on and the run offline, the enricher says *why* the rsID check did not run.
            # Silencing that turns "could not be checked" into an indistinguishable "was not asked
            # for", which is the one distinction this tier exists to keep.
            use_gnomad=settings.enrich_use_gnomad,
            download=settings.enrich_download,
            write=True,
            mint_vrs=settings.enrich_mint_vrs,
            verify_ref=settings.enrich_verify_ref,
            verify_clinsig=settings.enrich_verify_clinsig,
            verify_rsids=settings.enrich_verify_rsids,
            verify_datasets=settings.enrich_verify_datasets,  # unpaced probes; see config
            keep_par_twin=settings.enrich_keep_par_twin,
            rederive=rederive,
            rederive_subjects=sorted(fill) if fill else None,
            # The local reference FASTA (0.36), on- and offline: it is what makes an offline indel
            # left-align possible and an online sweep stop reading sequence over HTTP.
            sequences=shared_sequences(settings),
        )
    except SpeciesMismatch as exc:  # a ValueError, so no arm below would take it (upstream RM706)
        raise whole_run_refusal(exc, (spec_dir / SPEC_YAML).read_bytes()) from exc
    except EnrichmentError as exc:
        # In best-effort the reachable causes are an invalid CSV (which validation should already
        # have caught) and a withdrawn rsID, which is fatal in both modes because dbSNP repudiating
        # the variant means the annotation may describe nothing.
        raise PublishError(
            "enrich_failed", errors=[part.strip() for part in str(exc).split(";")]
        ) from exc
    finally:
        if serialized:
            _UNSHARED_EGRESS.release()
        if pgs_client is not None:
            pgs_client.close()

    outcome = EnrichOutcome(
        ran=True,
        mode=result.mode,
        offline=offline,
        fully_resolved=result.fully_resolved,
        subjects=result.subjects,
        unresolved=list(result.unresolved),
        unreachable_rsids=list(result.unreachable_rsids),
        **_withheld_states(result),
        placement_withheld=_placement_withheld(result),
        allele_mismatches=[m.rsid for m in result.allele_mismatches],
        strand_flipped=[m.rsid for m in result.allele_mismatches if m.strand_flip],
        sources=list(result.sources),
        notes=_render_notes(result, offline=offline),
        vrs=result.vrs,
        rederived=rederive,
        filled=sorted(fill) if fill else [],
        drift=dict(Counter(d.case for d in result.rederived or [])),
        drift_to_read=[str(d) for d in result.rederived or [] if d.case not in QUIET_DRIFT],
        own_checks=list(result.own_verification_records),
        declined=result.declined,
        species_link=result.species_link,
    )
    if action is not None:
        action.add_success_fields(
            enriched=True,
            enrich_offline=offline,
            enrich_sources=outcome.sources,
            resolution_rows=len(result.rows),
            unresolved=len(outcome.unresolved),
            declined_species=outcome.declined.species if outcome.declined is not None else None,
            # In the audit log beside the unresolved count, not folded into it: an operator reading why
            # a publish refused needs to know whether the answer was "no locus" or "no reply", and the
            # second is a fact about this deployment's egress rather than about the module.
            unreachable_rsids=len(outcome.unreachable_rsids),
            # Stored answers served and live ones asked, per source and release (0.40, V10), in upstream's words.
            enrich_answers=[str(usage) for usage in result.answer_usage],
            vrs=(
                f"{result.vrs.identified}/{result.vrs.alleles}" if result.vrs else "not minted"
            ),
        )
    return outcome


def _species_link(result: Any) -> SpeciesLinkReport | None:
    link = result.species_link
    if link is None:
        return None
    return SpeciesLinkReport(
        species=link.species, genome_build=link.genome_build, served=link.served, outcome=link.outcome
    )


def _withheld_states(result: Any) -> dict[str, Any]:
    """Format 0.8's three answered-but-withheld lists (upstream RM272), disjoint subsets of `unresolved`, and 0.16's two
    accounts by reason for another organism (RM731), which may repeat an rsID of the first two."""
    return {
        "unanchored_rsids": list(result.unanchored_rsids),
        "non_nucleotide_rsids": list(result.non_nucleotide_rsids),
        "reference_rejected_loci": list(result.reference_rejected_loci),
        "withheld_rsids": dict(result.withheld_rsids),
        "partially_withheld_rsids": dict(result.partially_withheld_rsids),
    }


def _placement_withheld(result: Any) -> list[str]:
    """rsIDs the placement comparison withheld whole (RM267). `enrich()` always sets `placement`."""
    return list(result.placement.withheld) if result.placement is not None else []


def _placement_summary(result: Any) -> PlacementSummary | None:
    """The placement comparison (RM267), passed through; `None` only for a hand-built result."""
    placement = result.placement
    if placement is None:
        return None
    return PlacementSummary(
        witnesses=list(placement.witnesses),
        compared=placement.subjects,
        placed=placement.placed,
        contested=list(placement.contested),
        withheld=list(placement.withheld),
        undecided=list(placement.undecided),
        single_witness=list(placement.single_witness),
        not_asked=list(placement.not_asked),
        not_checked=placement.not_checked,
        notes=list(placement.sentences()),
    )


def _spelling_summary(result: Any) -> SpellingSummary | None:
    """The spelling pass (RM270), passed through; `None` only for a hand-built result."""
    spelling = result.spelling
    if spelling is None:
        return None
    return SpellingSummary(
        checked=spelling.checked,
        unknown=spelling.unknown,
        respelled=list(spelling.respelled),
        findings=list(spelling.findings),
    )


def _spellable_deletions(result: Any) -> list[SpellableDeletionEntry]:
    """The symbolic deletions the reference spells (upstream RM656), every one of them: its warning names a few."""
    return [
        SpellableDeletionEntry(chrom=d.chrom, start=d.start, token=d.token, ref=d.ref, alt=d.alt)
        for d in result.spellable_deletions
    ]


def _could_not_ask(source: str, exc: BaseException) -> tuple[list[str], list[str], str]:
    """`(unreachable, retired, remedy)` for a source a pass could not ask (format 0.8, RM361).

    A source that answered 410 has retired the endpoint, which a re-run never fixes, and upstream's
    `net.could_not_ask_reason` reads that off the exception and its causes. So the source lands in
    exactly one of the two lists, and the remedy names the right actor: retry for an outage, upgrade the
    enricher for a retirement. Never read from the message.
    """
    from just_dna_enricher.net import RETIRED, could_not_ask_reason

    if could_not_ask_reason(exc) == RETIRED:
        return [], [source], "the endpoint is retired; upgrading the enricher is the remedy, not a re-run"
    return [source], [], "most likely transient; re-run"


def unresolved_hint(outcome: EnrichOutcome, settings: Settings) -> str:
    """Why the compiler's strict refusal happened, and what to do about it.

    The compiler names *which* variants have no position; it cannot know that the reason was an
    offline enrichment against an unprovisioned cache. This supplies that half, so the 422 is
    actionable by whichever of the two people can act — the publisher (author coordinates) or the
    operator (provision a snapshot, or allow egress).

    **There is a third case, and giving it the standard advice was wrong.** When Ensembl was asked and
    never answered (enricher 0.5.4 / S20), nothing about the module, the cache or the egress policy is
    at fault and none of the three remedies applies — the honest instruction is to re-run. Before 0.5.4
    the registry could not tell that case apart from a genuine "Ensembl has no such locus", so it told
    the publisher to go author coordinates for variants that are perfectly findable.
    """
    if not outcome.ran:
        return (
            f"no resolution table was produced ({outcome.skipped_reason}), so any variant authored "
            f"by rsID alone has no position."
        )
    if outcome.declined is not None:
        if outcome.unreachable_rsids:
            # Asked and not answered, for some or all: the author has nothing to fix until a re-run.
            return (
                f"Ensembl did not answer for {len(outcome.unreachable_rsids)} rsID(s) "
                f"({', '.join(outcome.unreachable_rsids[:5])}), so nothing is known of where they sit: re-run first. "
                f"{_place_another_organism(outcome.species_link)}"
            )
        why = "".join(f" {note}." for note in species_withheld_notes(outcome.withheld_rsids, {}))
        placed = "Ensembl placed every rsID" if not outcome.unresolved else f"{len(outcome.unresolved)} variant(s) have no position"
        return (
            f"{placed}, and "
            f"{declined_sentence(outcome.declined, outcome.species_link)}.{why} {_place_another_organism(outcome.species_link)}"
        )
    if outcome.unreachable_rsids and outcome.offline:
        return (
            f"the enricher left {len(outcome.unresolved)} variant(s) unresolved. "
            + offline_unreachable_sentence(outcome.unreachable_rsids)
            + " Re-publishing before that repair cannot help, and nothing in the module is at fault."
        )
    if outcome.unreachable_rsids:
        count = len(outcome.unreachable_rsids)
        listed = ", ".join(outcome.unreachable_rsids[:5]) + (
            f" … ({count} total)" if count > 5 else ""
        )
        return (
            f"the enricher left {len(outcome.unresolved)} variant(s) unresolved, and live Ensembl "
            f"could not be asked about {count} of the rsID(s) involved "
            f"({listed}) — the request failed, so nothing established that those rsIDs have no "
            f"locus. Re-publish before changing anything: this is most likely a transient upstream or "
            f"network failure rather than a defect in the module."
        )
    where = settings.ensembl_cache or "the enricher's default cache location"
    hint = (
        f"the enricher ran offline={outcome.offline} against {where} and left "
        f"{len(outcome.unresolved)} variant(s) unresolved. Provision a fuller snapshot "
        f"(`registry warm-caches --apply`), allow live lookups "
        f"(REGISTRY_ENRICH_OFFLINE=false), or author chrom/start in variants.csv."
    )
    # Format 0.8 says why a key the sources *did* answer was withheld (RM272, RM267), and the remedy
    # differs by case. Only `unanchored` is transient; the other three are answers, and a re-run gets
    # the same one, so none of them may say re-run (upstream's guide, the registry block, item 5).
    # They replace the 0.27.1 online sentence, which had to guess at the first case from a log line.
    flipped = set(outcome.strand_flipped)
    cases = [
        # First, because it is the commonest and the most often mis-remedied (the liaison's C10/M14): the
        # source has the rsID, and the genotype is written at alleles it cannot sit on.
        ([r for r in outcome.allele_mismatches if r in flipped],
         "the source has the rsID, and the genotype fits only on the other strand. Write it on the "
         "reference's strand"),
        ([r for r in outcome.allele_mismatches if r not in flipped],
         "the source has the rsID, at alleles the authored genotype cannot sit on. Check the genotype "
         "against the alleles it offers"),
        (outcome.unanchored_rsids,
         "the sequence service did not return the indel's anchor base, so no locus was written. "
         "Re-publish once before changing anything: this one is transient"),
        (outcome.placement_withheld,
         "two authorities place the indel as different events, so neither placement was written. A "
         "re-run asks the same sources; author chrom/start for the event you mean"),
        (outcome.non_nucleotide_rsids,
         "every allele the sources give is not a base: dbSNP records no variation there. Check the "
         "rsID, or author the coordinate"),
        (outcome.reference_rejected_loci,
         "the reference shows the indel at that locus is a different event of the same size from the "
         "authored genotype. Check the genotype's spelling against the locus"),
    ]
    said = [
        f"{len(keys)} ({', '.join(keys[:3])}{' …' if len(keys) > 3 else ''}): {advice}"
        for keys, advice in cases
        if keys
    ]
    if not said:
        return hint
    return f"{hint} Of these, the sources answered but the answer was withheld for " + "; ".join(said) + "."


#: The code of the one strict-only refusal that is about the module rather than its rows: the recorded build
#: disagreement (`compiler.build_disagreement_error`). Through 0.43 it was read off a phrase, since errors had no code
#: before format 0.14 (upstream RM378).
BUILD_DISAGREEMENT_CODE: str = "genome_build_disagreement"


def refuses_module_under_strict(errors_summary: dict[str, int]) -> bool:
    """Whether a strict grade's errors, counted by code, include the one strict-only refusal about the module itself."""
    return BUILD_DISAGREEMENT_CODE in errors_summary


def validation_report(
    spec_dir: Path,
    repo: Any,
    namespace: str,
    name: str,
    strict: bool,
    *,
    scope_account: int | None,
    ba1_threshold: float,
    normalized: list[str] | None = None,
    extra_warnings: list[str] | None = None,
    client_format: str | None = None,
) -> ValidationReport:
    """The offline half of a dry run: validate, sign the content, and pre-check dedup.

    Shared by `/validate` (which stops here) and `/check` (which continues into the network tier).

    `normalized` is what the server rewrote before validating, and `extra_warnings` is what it
    noticed but did not act on (a `MODULE.md` left alone because a `README.md` was also sent). Both
    are reported rather than hidden: the point of a dry run is to predict a publish, and a publish
    that silently quotes your version, drops your `namespace:` key or flattens your `derived/` folder
    is doing something the author should be able to see.

    **`namespace` is here to reproduce the gate's carve-out, and that is the whole reason it is a
    parameter** (S10). `_reject_duplicate_content` refuses a signature published under a *different*
    `(namespace, name)` and explicitly allows a later version of the same module with unchanged data
    — the shape a review pass has, where an author adds an `authorship` entry and nothing else. The
    pre-flight computed the same lookup without the carve-out, so it answered `would_publish
    {_module_level}: false` for a publish that then succeeded: a false negative, on the commonest
    second-pass shape there is, in the one field the docs tell a CI job to branch on.

    **`scope_account` is the gate's other half** (S42): the account whose versions count as duplicates on
    this instance, or `None` for everyone's. It is required, so a new caller has to ask
    `testdata.duplicate_scope_account` rather than inherit production's answer on a test instance.

    `client_format` is what the caller advertised in `X-Format-Version`, and it is used for **one**
    thing: deciding whether to attach `format_advisory`. It never reaches `validate_spec` and never
    changes a verdict — the findings are the ones this instance's own row models produce, which is
    the only honest answer a server can give about a spec it would have to compile itself.
    """
    # The compile's own switches (format 0.8, RM367, the liaison's M9): `validate_spec` and
    # `compile_module` reach one verdict only when they are handed the same ones. `ba1_threshold`
    # moves which frequency findings fire; `resolve_with_ensembl` stays at its default on both sides.
    result = validate_spec(
        spec_dir, IDENTITY_AUTHORITY_KEYS, strict=strict, ba1_threshold=ba1_threshold
    )
    server_format = VersionInfo.local().format

    # Cheap (no reference, no parquet) and the same value publish will gate `409 duplicate_content`
    # on, so a caller can see the rejection coming. `ValueError` when a data CSV will not parse —
    # which the validation findings already explain, so it degrades to `None` rather than 500ing.
    try:
        signature: str | None = content_signature(spec_dir)
    except ValueError:
        signature = None

    published_as = [
        VersionRef(namespace=r["namespace"], name=r["name"], version=r["version"],
                   yanked=bool(r["yanked"]))
        for r in (repo.find_versions_by_content(signature) if signature else [])
    ]
    # Listed *and* separated, rather than filtered out of `published_as`. "This data is already
    # published as 1.0.0" is worth knowing on a review pass — it is how an author confirms they
    # changed nothing — while only what the gate refuses over stops one, so that list is the gate's own
    # query. One list answers "where does this data exist", the other "what stops me".
    published_elsewhere = [
        VersionRef(namespace=r["namespace"], name=r["name"], version=r["version"],
                   yanked=bool(r["yanked"]))
        for r in (
            repo.refusing_duplicates(signature, namespace, name, scope_account=scope_account)
            if signature else []
        )
    ]
    stats = result.stats or {}
    return ValidationReport(
        valid=result.valid,
        strict=strict,
        errors=list(result.errors),
        errors_summary=dict(result.errors_summary),
        warnings=list(result.warnings) + list(extra_warnings or []),
        # **The compiler's own channel, never the concatenation above.** `carried` and
        # `warnings_summary` are computed by `validate_spec` over the findings it emitted, each of
        # which names a code. `extra_warnings` is this server's prose about the *upload* (a layout it
        # normalized), which no format code covers — folding it in would make the summary short while
        # looking complete, which is the one shape upstream refuses to produce. So the two fields
        # describe `result.warnings`, and a caller subtracting `carried` from `warnings` gets the
        # actionable set plus our own notes, which is the right answer either way.
        carried=list(result.carried),
        warnings_summary=dict(result.warnings_summary),
        info=list(normalized or []) + list(result.info),
        stats=SpecStats.model_validate(
            {k: v for k, v in stats.items() if k in SpecStats.model_fields}
        ),
        format_version=server_format,
        format_advisory=schema_gap_advisory(server_format, client_format),
        content_signature=signature,
        name_matches_path=stats.get("module_name") in (None, name),
        published_as=published_as,
        published_elsewhere=published_elsewhere,
        # The publish gates that do not scale with the variant count, composed here so a caller gets
        # one branchable field without reimplementing the contract — and so `_would_publish` below
        # can build on it rather than restate it, which is what would let the two drift. The drift
        # that actually happened was with neither: it was with the gate, over `published_elsewhere`.
        would_publish_module_level=(
            result.valid and stats.get("module_name") in (None, name) and not published_elsewhere
        ),
    )


def dry_run(
    *,
    settings: Settings,
    repo: Any,
    uploads: Mapping[str, bytes],
    namespace: str,
    name: str,
    publisher: int,
    strict: bool,
    offline: bool,
    frequencies: bool = False,
    literature: bool = False,
    identifiers: bool = False,
    acmg: bool = False,
    pgx: bool = False,
    declared_use: str = "unstated",
    client_format: str | None = None,
    legs: Any = None,
) -> CheckReport:
    """The `/check` worker: validate, then (unless the spec is broken) enrich and report.

    Owns the temp spec directory for the whole run, because the enrichment passes read
    `resolution.csv` back off disk between steps — the directory has to outlive `enrich()`, and it
    must not outlive the request.

    Synchronous and blocking; the router hands it to a threadpool worker through `spec_budget.run_holding`,
    which releases the request's permits when this returns, not when the request ends.

    Never raises on a *finding*. It raises only where no answer exists to give:
    `EnrichmentUnavailable` (nothing provisioned to check against) and `PublishError` (a module too
    large to enrich, or an enricher refusal).
    """
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = Path(tmp) / "spec"
        for rel, data in uploads.items():
            dest = spec_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        return _dry_run_inner(
            settings=settings, repo=repo, spec_dir=spec_dir,
            namespace=namespace, name=name, publisher=publisher, strict=strict,
            offline=offline, frequencies=frequencies, literature=literature,
            identifiers=identifiers, acmg=acmg, pgx=pgx, declared_use=declared_use,
            client_format=client_format, started=started, legs=legs,
        )


def _dry_run_inner(
    *,
    settings: Settings,
    repo: Any,
    spec_dir: Path,
    namespace: str,
    name: str,
    publisher: int,
    strict: bool,
    offline: bool,
    frequencies: bool,
    literature: bool,
    identifiers: bool,
    acmg: bool,
    pgx: bool,
    declared_use: str,
    client_format: str | None,
    started: float,
    legs: Any = None,
) -> CheckReport:
    from just_dna_registry.services.publish import PublishError, normalize_spec

    normalization = normalize_spec(spec_dir)
    scope_account = duplicate_scope_account(settings, publisher)
    # **The gate is modeless, and the grading happens after enrichment — the same two steps, in the
    # same order, as `publish_version`.** A dry run that grades where the publish does not is not a
    # rehearsal, which is S6's rule about this pair of endpoints.
    #
    # Format 0.7 (RM141) is what made the difference visible. `validate --strict` now refuses what
    # `compile --strict` refuses on a partial resolution table — a genuine improvement, and applied to
    # the *pre-enrichment* spec it inverts this endpoint: an rsID-authored module has no positions
    # until the enricher supplies them, so `/check?strict=true` answered `invalid_spec` with no
    # enrichment report at all, for the commonest module shape there is and at the one endpoint whose
    # whole contract is to report. Publish never had the bug — its own pre-pass is deliberately
    # modeless with the reason written beside it — and this is that reasoning arriving here.
    gate = validation_report(
        spec_dir, repo, namespace, name, False,
        scope_account=scope_account,
        ba1_threshold=settings.ba1_threshold,
        normalized=normalization.info, extra_warnings=normalization.warnings,
        client_format=client_format,
    )

    # The strongest cost guard in the design: a spec that cannot compile is not worth an outbound
    # request, and its findings are already the answer the caller needs. Re-graded under the caller's
    # own mode for the body, because a report that says `strict: true` has to be the strict findings —
    # a modeless list under a strict header is the two histories one value can have, again.
    if not gate.valid:
        return CheckReport(
            validation=gate if not strict else validation_report(
                spec_dir, repo, namespace, name, True,
                scope_account=scope_account,
                ba1_threshold=settings.ba1_threshold,
                normalized=normalization.info, extra_warnings=normalization.warnings,
                client_format=client_format,
            ),
            skipped_reason="invalid_spec",
            would_publish=False,
            elapsed_seconds=round(time.monotonic() - started, 3),
        )
    validation = gate

    if not enricher_available():
        raise EnrichmentUnavailable(
            ["just-dna-enricher is not installed on this server (it ships in the `server` extra)"]
        )

    subject_count = enrichment_subject_count(spec_dir, validation.stats)
    # `not offline` is the whole of the condition, and it is the bound's own rationale applied
    # honestly: this cap exists because the paced passes cost ~6s per twenty subjects against an
    # IP-scoped budget, and an offline run makes no request at all. Measured on this suite's own
    # spec, offline and with the socket tripwire armed: 40,000 subjects in 5.1s, linear from 100 —
    # so the ceiling was refusing in zero time a run costing under 2% of `enrich_timeout_seconds`.
    # CPU on the offline path stays bounded by that timeout and by the concurrency gate, which are
    # the bounds designed for it; a subject count never was.
    if not offline and subject_count > settings.enrich_max_variants:
        # 422 rather than 413: the request body is fine, the amount of *work* it asks for is not.
        #
        # The validation above is carried into the error body rather than discarded. The server has
        # already computed the module-level verdict by this point, and throwing it away made the dry
        # run answer specs that could not publish (`invalid_spec` short-circuits earlier, with a
        # report) while refusing the ones that could.
        raise PublishError(
            "too_many_variants",
            errors=[
                f"{subject_count} enrichment subject(s) exceeds the limit of "
                f"{settings.enrich_max_variants} for an online check. Re-run with `offline=true`, "
                f"which has no ceiling and answers everything a local snapshot can; POST "
                f"/validate for the module-level verdict alone; or ask the operator to raise "
                f"REGISTRY_ENRICH_MAX_VARIANTS."
            ],
            extra={
                "subject_count": subject_count,
                "limit": settings.enrich_max_variants,
                "validation": validation.model_dump(mode="json"),
                "would_publish_module_level": validation.would_publish_module_level,
            },
        )

    enrichment = _run_enrichment_passes(
        settings=settings, spec_dir=spec_dir, offline=offline,
        caches=configured_caches(settings),
        frequencies=frequencies, literature=literature, identifiers=identifiers, acmg=acmg,
        pgx=pgx, declared_use=declared_use, legs=legs,
    )
    # Re-graded over the **enriched** tree, which is the state `compile_module` will meet. The
    # findings that only exist at this point are exactly the ones worth predicting: a resolution table
    # that came back short refuses a strict compile, and now the report says so beside the enrichment
    # findings that explain *why* it is short — which of the publisher and the operator has work to do.
    # `resolve_with_ensembl` stays at its default here and in the compile: a pre-flight that silenced
    # the fill would be more optimistic than the compile it precedes, which is the one disagreement
    # direction the parity rule forbids.
    if strict:
        graded = validation_report(
            spec_dir, repo, namespace, name, True,
            scope_account=scope_account,
            ba1_threshold=settings.ba1_threshold,
            normalized=normalization.info, extra_warnings=normalization.warnings,
            client_format=client_format,
        )
        # **The module-level verdict is carried from the modeless gate**, because
        # `would_publish_module_level` answers *do the gates that do not scale with the variant count
        # pass* — the name matches the path, the data is not already published elsewhere, the spec is
        # well-formed — and most of what strict adds is a per-row judgement belonging to the tier
        # `enrichment` reports on. Letting those flip this field would collapse the two halves it
        # exists to keep apart.
        #
        # **But strict is not only a change of severity** (upstream RM218 corrected the docstring that
        # said so). It adds two refusals of its own, and one of them is about the module, not a row:
        # the verification record says the module's rows are another assembly's than its declared
        # `genome_build`. That one flips the field (the liaison's C11), read by its code
        # (`BUILD_DISAGREEMENT_CODE`). The other, rows left without a position, is
        # per-row and leaves the field alone.
        validation = graded.model_copy(
            update={
                "would_publish_module_level": gate.would_publish_module_level
                and not refuses_module_under_strict(graded.errors_summary)
            }
        )
    return CheckReport(
        validation=validation,
        enrichment=enrichment,
        would_publish=_would_publish(validation, enrichment),
        elapsed_seconds=round(time.monotonic() - started, 3),
    )


def _would_publish(validation: ValidationReport, enrichment: EnrichmentReport) -> bool:
    """Whether a publish with the server's current settings would succeed.

    Derived here rather than left to the caller so the strict-publish contract lives in one place —
    a CI job branching on this must not have to reimplement the gates and drift from them.

    `unresolved` only blocks under strict, which is the one place `?strict=` reaches the enrichment
    half of the report. Ref mismatches and withdrawn rsIDs block in both modes. Clin-sig conflicts
    and VRS shortfalls never block — nor does `clin_sig_not_checked`, and it must not start to: a
    check the *operator* disabled or has no snapshot for is not a defect in the module, and failing
    a publish over it would make a publisher answer for a deployment they cannot configure.

    `unreachable_rsids` (S20) does not soften the strict verdict either, and that is the honest answer
    rather than a kind one: this field predicts what a *publish* would do, and a publish under strict
    against an Ensembl that will not answer really does refuse. What the field changes is the reading —
    `false` here plus a non-empty `unreachable_rsids` means "re-run", not "go fix your spec" — which is
    why the report says so in `notes` and `unresolved_hint` says so on the publish path.

    The module-level half is `validation.would_publish_module_level` rather than a second copy of
    those three gates, so the field `/validate` publishes cannot disagree with the verdict here.

    **`validation.valid` is the first conjunct and it is not redundant — 0.24 made it load-bearing.**
    The module-level field is now carried from the *modeless* gate, deliberately: strictness changes
    severity only, so a strict-only finding is a per-row judgement and must not flip a field that
    answers about the module. That severed the link this composition used to get for free. A
    strict-only error which is *not* an unresolved position — `effect_allele` naming a base that is
    not at the locus (RM91), and the table-level checks of RM93 — would otherwise pass a modeless
    gate, run enrichment, fail the strict re-grade, and still be composed into `would_publish: true`,
    while the publish it predicts refuses: `compile_module` re-runs the mode ladder at strict
    severity. `registry-client check` would print `✓ would publish` over it, which is this codebase's
    named worst case at the endpoint that exists to prevent it. For a non-strict run the conjunct is
    a no-op — `validation` is the gate, and an invalid gate never reaches here.
    """
    return (
        validation.valid
        and validation.would_publish_module_level
        and not enrichment.ref_mismatches
        and not any(s.fatal for s in enrichment.stale_rsids)
        and not (validation.strict and enrichment.unresolved)
    )


def _run_enrichment_passes(
    *,
    settings: Settings,
    spec_dir: Path,
    offline: bool,
    caches: dict[str, Path | None],
    frequencies: bool,
    literature: bool,
    identifiers: bool,
    acmg: bool,
    pgx: bool = False,
    declared_use: str = "unstated",
    legs: Any = None,
) -> EnrichmentReport:
    """Run `enrich` plus whichever optional passes were asked for, and project the findings. `legs` is a
    `lane_checks.LaneLegs` (0.40)."""
    from just_dna_enricher.enrich import EnrichmentError, enrich
    from just_dna_enricher.pass_species import SpeciesMismatch

    from just_dna_registry.services.publish import PublishError
    from just_dna_registry.services.species_gate import whole_run_refusal

    # Only reached online: with `offline=True` the enricher constructs neither a resolver nor a
    # gnomAD client, so there is nothing to share and nothing to pace.
    clients = None if offline else shared_lookup_clients()
    pgs_client = None if offline else pgs_catalog_client()  # as in `enrich_spec`

    try:
        result = enrich(
            spec_dir,
            mode="best_effort",  # see EnrichmentReport.mode — strict raises, and this reports
            offline=offline,
            declared_use=declared_use,  # the request's, which defaults to the deployment's
            clients=clients,  # as in `enrich_spec`
            resolver=clients.ensembl if clients else None,
            pgs_client=pgs_client,
            max_score_terms=settings.pgs_max_rows,
            gnomad_client=clients.gnomad if clients else None,
            grch37_client=clients.grch37 if clients else None,  # as in `enrich_spec`
            **{f"{lane}_cache": caches[lane] for lane in ENRICH_LANES},  # as in `enrich_spec`: never omit a lane
            use_clinvar=settings.enrich_use_clinvar,
            use_gnomad=settings.enrich_use_gnomad,  # `offline` gates it inside `enrich()`
            download=False,  # never provision a multi-hundred-MB snapshot inside a request
            # Required, not incidental: the optional passes below read `resolution.csv` back off
            # disk. The spec dir is a temp dir that is discarded when the request ends.
            write=True,
            mint_vrs=settings.enrich_mint_vrs,
            verify_ref=settings.enrich_verify_ref,
            verify_clinsig=settings.enrich_verify_clinsig,
            verify_rsids=settings.enrich_verify_rsids,  # ditto — live dbSNP is the only oracle
            verify_datasets=settings.enrich_verify_datasets,  # unpaced probes; see config
            keep_par_twin=settings.enrich_keep_par_twin,
            sequences=shared_sequences(settings),  # as in `enrich_spec`: the dry run reads what the publish reads
        )
    except SpeciesMismatch as exc:  # a ValueError, so no arm below would take it (upstream RM706)
        raise whole_run_refusal(exc, (spec_dir / SPEC_YAML).read_bytes()) from exc
    except EnrichmentError as exc:
        raise PublishError(
            "enrichment_failed", errors=[part.strip() for part in str(exc).split(";")]
        ) from exc
    finally:
        if pgs_client is not None:
            pgs_client.close()

    # A missing snapshot is a degradation to report, not a refusal. Offline it means nothing can be
    # resolved; online it only means the slower path was taken, since live Ensembl needs no snapshot.
    #
    # Scoped to the resolution snapshots, not every reference this deployment could hold: since
    # enricher 0.5.1 that set also contains the three PGx caches, and they have nothing to do with
    # placing a variant. Listing them here would tell a publisher their coordinates went unresolved
    # for want of a CPIC snapshot. The `?pgx=` check reports its own sources itself.
    present = available_references(settings)
    missing = [name for name in RESOLUTION_REFERENCES if present[name] is None]
    notes: list[str] = []
    if result.declined is not None:
        notes.append(declined_sentence(result.declined, result.species_link))
        notes += species_withheld_notes(result.withheld_rsids, result.partially_withheld_rsids)
    elif missing and offline:
        notes.append(
            f"no local snapshot for {', '.join(missing)}, and this run is offline — nothing could be "
            f"resolved that the spec did not already carry. Run `registry warm-caches --apply`, or "
            f"re-run without offline to use the live APIs."
        )
    elif missing:
        notes.append(
            f"no local snapshot for {', '.join(missing)}; resolution used the live APIs instead, "
            f"which is slower. `registry warm-caches --apply` makes this offline-capable."
        )
    # Said in prose as well as in the field below, and not folded into the missing-snapshot lines
    # above even when it duplicates one. Those explain why *resolution* degraded; this says a named
    # check produced no verdict, which is a different claim about a different empty list — and the
    # one a reader is most likely to mistake for a pass.
    skipped_clinsig = clin_sig_skip_note(result.clin_sig_not_checked)
    if skipped_clinsig:
        notes.append(skipped_clinsig)
    partial_clinsig = clin_sig_partial_note(result.clin_sig_comparison)
    if partial_clinsig:
        notes.append(partial_clinsig)
    # Said in prose as well as in the field, for the reader who is looking at an unresolved list and
    # deciding what to do about it. Deliberately not merged with the missing-snapshot lines above: those
    # say resolution took a slower route, this says a question came back with no answer at all.
    if result.unreachable_rsids and offline:
        notes.append(offline_unreachable_sentence(list(result.unreachable_rsids)))
    elif result.unreachable_rsids:
        notes.append(
            f"live Ensembl could not be reached for {len(result.unreachable_rsids)} rsID(s) "
            f"({', '.join(result.unreachable_rsids[:5])}"
            + (" …" if len(result.unreachable_rsids) > 5 else "")
            + "), so their absence is unchecked rather than established. Re-run the check before "
            "reading them as rsIDs Ensembl does not have, or before authoring coordinates for them."
        )

    report = EnrichmentReport(
        mode=result.mode,
        offline=offline,
        declined=SpeciesDeclined(**result.declined._asdict()) if result.declined is not None else None,
        species_link=_species_link(result),
        subjects=result.subjects,
        unresolved=list(result.unresolved),
        unreachable_rsids=list(result.unreachable_rsids),
        **_withheld_states(result),
        allele_mismatches=[
            AlleleMismatchEntry(
                rsid=m.rsid, genotype=m.genotype, loci=list(m.loci), offered=list(m.offered),
                strand_flip=m.strand_flip,
            )
            for m in result.allele_mismatches
        ],
        placement=_placement_summary(result),
        spelling=_spelling_summary(result),
        spellable_deletions=_spellable_deletions(result),
        spellable_deletions_not_checked=result.spellable_deletions_not_checked,
        sources=list(result.sources),
        ref_mismatches=[
            RefMismatchEntry(
                variant_key=m.variant_key, chrom=m.chrom, start=m.start, claimed=m.claimed,
                actual=m.actual, genome_build=m.genome_build, shift=getattr(m, "shift", None),
            )
            for m in result.ref_mismatches
        ],
        clin_sig_conflicts=[
            ClinSigConflictEntry(
                variant_key=c.variant_key, chrom=c.chrom, start=c.start, authored=c.authored,
                clinvar=c.clinvar, condition=c.condition, opposed=c.opposed,
                confidence=c.confidence,
            )
            for c in result.clin_sig_conflicts
        ],
        # Structured, beside the prose copy appended to `notes` above: a CI job branching on "was my
        # clin_sig actually checked" needs a token it can compare, not a sentence it has to match.
        clin_sig_not_checked=result.clin_sig_not_checked,
        clin_sig_comparison=_clin_sig_comparison(result.clin_sig_comparison),
        stale_rsids=[
            StaleRsidEntry(
                rsid=s.rsid, state=s.state, current=s.current, fatal=s.is_fatal, live_asked=s.live_asked,
                replayed=s.replayed,
            )
            for s in result.stale_rsids
        ],
        rsid_warnings=rsid_warning_entries(result.rsid_warnings),
        hla_assignment=_hla_assignment(result.hla_assignment, settings),
        answer_usage=[
            AnswerUsageEntry(
                source=u.source, release=u.release, stored=u.stored, live=u.live, store_enabled=u.store_enabled
            )
            for u in result.answer_usage
        ],
        par_twins_dropped=[f"{rsid} {chrom}:{start}" for rsid, chrom, start in result.par_twins_dropped],
        notes=notes,
        vrs=vrs_coverage(result.vrs),
    )

    # Every optional pass is handed the *shared* bundle rather than left to build its own. The
    # pacing that keeps us inside gnomAD's 10-per-60s and NCBI's 3-per-second budgets lives on the
    # client object, so a frequency pass with a fresh `GnomadClient` would start its interval from
    # zero and double the rate the resolution chain above was just paced at — against the same IP,
    # in the same request.
    if frequencies:
        report.frequencies = _frequency_check(spec_dir, offline, clients)
    if literature:
        report.literature = _literature_check(spec_dir, settings, offline, clients)
    if identifiers:
        report.identifiers = _identifiers_check(spec_dir, offline, clients)
    if acmg:
        report.acmg = _acmg_check(spec_dir, settings, offline)
    if pgx:
        report.pgx = _pgx_check(spec_dir, settings, offline, declared_use)
    if legs is not None:
        from just_dna_registry.services.lane_checks import run_lane_legs

        run_lane_legs(legs, report, spec_dir, settings, offline=offline, declared_use=declared_use)
    _scrub_pass_prose(report, settings)
    return report


def _scrub_pass_prose(report: EnrichmentReport, settings: Settings) -> None:
    """Take this box's paths out of what the optional passes say, as `lane_checks` does for its own legs (0.43.6).

    A pass that finds no snapshot names the folder it looked in, and its adapter passes the sentence on. One place
    rather than one per adapter, so a pass added to the report is covered by being in this tuple."""
    from just_dna_registry.services.runs import PathScrubber

    scrub = PathScrubber(settings)
    for check in (report.frequencies, report.literature, report.identifiers, report.acmg, report.pgx):
        if check is None:
            continue
        check.warnings = [scrub(said) for said in check.warnings]
        if isinstance(check, PgxCheck):
            check.skipped = [scrub(said) for said in check.skipped]


def _rows_note(rows: list[int], limit: int = 5) -> str:
    """`rows 1, 2, 3 …` — a row list that stays readable when a gene carries hundreds of them."""
    head = ", ".join(str(row) for row in rows[:limit])
    return f"rows {head}" + (f" … ({len(rows)} total)" if len(rows) > limit else "")


def _frequency_check(spec_dir: Path, offline: bool, clients: Any) -> FrequencyCheck:
    """gnomAD allele frequencies for the coordinates `enrich()` just resolved.

    `write=False`: a dry run answers a question, it does not leave a `frequencies.csv` behind in a
    temp directory nobody will read. The pass still returns every row it built.

    The list fields are different answers and are deliberately not merged. `unanswered` (0.40) is an allele gnomAD
    answered with an error: through 0.39 it was in no list at all. `covered` is
    an allele gnomAD served counts for; `missing` is one it was asked about and does not have — a
    fact about a locus it does cover; `uncovered` is one it cannot cover at all (the Y
    pseudoautosomal region is hard-masked), where recording an absence would state something nobody
    established.

    **A skipped-offline run reports no absences at all**, and that is the same rule again rather
    than a special case. gnomAD is the one pass with no snapshot to fall back on (the v4.1 sites
    VCFs are 58 GB / 742 GB), so offline it returns `skipped_offline=True` with `missing` holding
    every allele that no existing `frequencies.csv` already pins — an honest statement of *what is
    not pinned*, which is not the question this field answers. Surfaced verbatim it said gnomAD had
    been asked about 57 alleles and had none of them, having asked about nothing: `unchecked`
    reported as `not_found`. The count is still worth having, so it travels as a warning that says
    which of the two it is.
    """
    from just_dna_enricher.frequencies import (
        FrequencyEnrichmentError,
        FrequencyUnavailable,
        enrich_frequencies,
    )

    try:
        result = enrich_frequencies(
            spec_dir,
            mode="best_effort",
            offline=offline,
            write=False,
            client=clients.gnomad if clients else None,
        )
    except FrequencyUnavailable as exc:
        # **Subclass first, and the order is the whole of the rule** — `FrequencyUnavailable` derives
        # from `FrequencyEnrichmentError` (enricher 0.6.2 / RM101, our S37), so the arm below would
        # otherwise swallow it and report an outage as a structural note with no `unreachable`. That
        # is a silent downgrade rather than a crash, which is why the guards below assert the field
        # rather than merely a `200`.
        #
        # The history this replaces: `enrich_frequencies` carries no `except` at all, so through
        # 0.6.1 `fetch_frequencies` raised straight through it — `GnomadError`, and raw
        # `httpx.HTTPStatusError` before RM97 — past a handler written for exactly this case, and
        # `/check` answered 500 over somebody else's outage. Catching the client's type here was our
        # workaround; the pass now owns it, so the workaround is gone rather than kept beside it.
        unreachable, retired, remedy = _could_not_ask("gnomad", exc)
        return FrequencyCheck(
            unreachable=unreachable,
            retired=retired,
            warnings=[
                f"gnomAD could not be asked ({exc}; {remedy}), so no allele was checked. Unchecked "
                f"rather than clean: this says nothing about whether gnomAD holds these frequencies."
            ],
        )
    except FrequencyEnrichmentError as exc:
        # In best-effort the reachable causes are structural — no `resolution.csv` (a module with no
        # coordinate-bearing table at all) or one that will not parse. A degradation to report, not
        # a reason to fail a dry run whose other findings are perfectly good. Since 0.6.2 this arm
        # means *the question was put and the answer is a problem*, which is what the split buys.
        return FrequencyCheck(warnings=[str(exc)])
    if result.skipped_offline:
        return FrequencyCheck(
            covered=len(result.covered),
            sources=list(result.sources),
            skipped_offline=True,
            warnings=[
                f"gnomAD was not consulted: this run is offline and there is no frequency snapshot "
                f"to fall back on. {len(result.missing)} allele(s) have no frequency pinned by an "
                f"existing frequencies.csv — which is a coverage gap, not an absence from gnomAD."
            ],
        )
    return FrequencyCheck(
        covered=len(result.covered),
        missing=list(result.missing),
        uncovered=list(result.uncovered),
        unanswered=list(result.unanswered),
        sources=list(result.sources),
        skipped_offline=False,
        warnings=[
            f"gnomAD answered {len(result.unanswered)} allele(s) with an error rather than a record, so nothing "
            f"was established about them. Re-run to ask again."
        ] if result.unanswered else [],
    )


def _quotes_not_found(result: Any) -> tuple[list[str], list[str]]:
    """The citations whose quote was looked for everywhere and is not there, and a warning when one cannot be named.

    Upstream counts these and names none: its `fulltext_misses` holds the misses it could *not* settle. A row pinned to
    an older set of quotes is left out of its counts, and only the counts show that, so the names stand when they add up.
    """
    missed = {row.pmid: row.quotes_checked() - (row.quotes_found or 0) for row in result.subject_rows}
    named = sorted((pmid for pmid, count in missed.items() if count > 0), key=int)
    warnings: list[str] = []
    settled = result.quotes_checked - result.quotes_found
    if sum(missed.values()) != settled:
        named = []
        if settled:
            warnings.append(
                f"{settled} quote(s) were looked for and not found, and `literature.csv` holds rows from an older set of "
                f"quotes, so the articles cannot be named. Remove those rows and run the check again."
            )
    named += [c.doi for c in result.doi_citations if c.quotes_checked() > (c.quotes_found or 0)]
    return named, warnings


def _literature_check(spec_dir: Path, settings: Settings, offline: bool, clients: Any) -> LiteratureCheck:
    """Citation existence (PubMed), identifier agreement (Crossref) and quote grounding (Europe PMC).

    `quotes_found` and `quotes_unchecked` are kept apart because a hit and a miss are not
    symmetric: a phrase absent from a 200-word abstract says nothing about the body of the paper,
    so a quote that could not be checked must never be reported as a quote that failed.
    """
    from just_dna_enricher.literature import (
        LiteratureEnrichmentError,
        LiteratureUnavailable,
        enrich_literature,
    )

    try:
        result = enrich_literature(
            spec_dir,
            mode="best_effort",
            offline=offline,
            write=False,
            supplement_max_bytes=settings.literature_supplement_max_bytes,
            eutils=clients.eutils if clients else None,
            europepmc=clients.europepmc if clients else None,
            crossref=clients.crossref if clients else None,
        )
    except LiteratureUnavailable as exc:
        # Subclass before base, for the reason spelled out in `_frequency_check`.
        unreachable, retired, remedy = _could_not_ask("pubmed", exc)
        return LiteratureCheck(
            unreachable=unreachable,
            retired=retired,
            warnings=[
                f"PubMed (eutils) could not be asked ({exc}; {remedy}), so no citation was checked. An "
                f"empty `missing_pmids` here means nothing was asked, not that every PMID exists."
            ],
        )
    except LiteratureEnrichmentError as exc:
        # Most often "no studies.csv", which is the correct and complete shape of a PGx-only module
        # (one CSV, one concern) rather than a defect in it.
        return LiteratureCheck(warnings=[str(exc)])
    not_found, warnings = _quotes_not_found(result)
    return LiteratureCheck(
        missing_pmids=list(result.missing),
        missing_dois=list(result.doi_missing),
        doi_conflicts=[str(conflict) for conflict in result.doi_conflicts],
        quotes_authored=result.quotes_authored,
        quotes_found=result.quotes_found,
        quotes_unchecked=result.quotes_unchecked,
        # 0.40 (V8): the denominators. `found X of authored Y` cannot tell a miss from a quote nobody read.
        quotes_checked=result.quotes_checked,
        quotes_unexamined=result.quotes_unexamined,
        quotes_without_pmid=result.quotes_without_pmid,
        citations_without_pmid=result.citations_without_pmid,
        doi_citations=[
            DoiCitationEntry(doi=c.doi, exists=c.exists, asked=c.crossref_asked, title=c.title, agency=c.agency)
            for c in result.doi_citations
        ],
        fulltext_misses=[row.pmid for row in result.fulltext_misses],
        quotes_not_found=not_found,
        warnings=warnings,
        unread_supplements=result.unread_supplements,
        # Enricher 0.6.6 / RM118. `quotes_found` counts a title as a found quote, correctly — it *is*
        # in the fulltext — so on a module whose quotes are all titles the three counters above agree
        # with each other and establish nothing. This is the sibling field that says which of the two
        # histories produced them, and it is why the enricher floor is hard again.
        titles_as_quotes=list(result.titles_as_quotes),
        skipped_offline=result.skipped_offline,
    )


def _identifiers_check(spec_dir: Path, offline: bool, clients: Any) -> IdentifierCheck:
    """Authored trait CURIEs against OLS4 and gene symbols against HGNC.

    The one optional pass with **no offline route of any kind**: neither registry publishes a
    snapshot, and `check_identifiers` takes no `offline` parameter, so there is no decision here to
    defer to the pass the way `offline=` is deferred everywhere else. Guarding is the only option,
    and what it must not do is come back empty — an unasked question reported as a clean answer is
    the failure mode this whole tier is arranged against. So the skip is explicit and `clean` stays
    `None`.

    HGNC's `unknown` and OLS4's `absent` are findings; a CURIE in an ontology this tier has no IRI
    route for comes back `unchecked` and is reported apart from both, because the enricher's own
    `clean` counts it as clean and it is not a statement about the module.

    **Since enricher 0.5.4 this pass answers a second, sharper question (S24): does the row's `gene`
    name the chromosome the row's own variant sits on?** Symbol currency and gene/variant agreement are
    different axes — `FTO` is approved whatever variant is beside it — so a row pairing a real symbol
    with an rsID on another chromosome passed every check this tier had. It is also the shape a
    generated citation fails in, since dbSNP is dense enough that almost any invented rs number
    resolves to something. Reported as `gene_loci`, never repaired: which of the two identifiers is
    wrong is not knowable here.

    That comparison works on this endpoint because of the ordering upstream: `enrich()` ran with
    `write=True` just before, so `resolution.csv` is on disk beside the spec and an rsID-only row has a
    chromosome to compare against. The pass reads that table and fetches nothing for it — a currency
    check must not depend on a resolver. Without it the comparison would come back
    `gene_loci_not_checked`, which is why that field is surfaced rather than dropped.

    Degrades on a transport failure rather than failing the dry run: OLS4 being down says nothing
    about the spec, and the other passes' findings are still worth returning.
    """
    from just_dna_enricher.identifiers import (
        IdentifierCheckError,
        IdentifierUnavailable,
        authored_identifiers,
        check_identifiers,
    )

    # No early return on a module without `variants.csv` (0.27.1, the liaison's C8). Since enricher
    # 0.7 (RM155/RM156) the pass reads `trait_efo_id` and `gene` off every authored table that
    # declares them, so a PGx or binning module has identifiers to check, and the old "nothing to
    # check" was a wrong answer rather than a skip.
    if offline:
        return IdentifierCheck(
            skipped_offline=True,
            warnings=["offline: OLS4 and HGNC are live-only and neither publishes a snapshot, so "
                      "nothing was asked. That is not the same as nothing being found."],
        )

    # The roster read is local (no request). A client is built only for a module that authors an
    # accession, so a module without one makes no PGS request and holds no connection.
    pgs_ids = authored_identifiers(spec_dir, "pgs_id").ids
    pgs_client = pgs_catalog_client() if pgs_ids else None
    try:
        report = check_identifiers(
            spec_dir=spec_dir,
            client=clients.ontology if clients else None,
            # The PGS Catalog leg (RM163) on a client paced by the process's one gate (0.28). Built per
            # check and closed below, since its score cache is per-run state.
            check_pgs=True,
            pgs_client=pgs_client,
            # The default writes licence rows into the spec. On a dry run that is a scratch copy, and
            # a check that edits what it reports on is not reporting.
            write=False,
        )
    except ValueError as exc:
        # An authored table will not load, which the validation findings already explain in full, so
        # this is a note rather than a second, worse-worded copy of them.
        return IdentifierCheck(warnings=[str(exc)])
    except IdentifierUnavailable as exc:
        # **This one was raw `httpx` until enricher 0.6.2**, and it is the reason RM101 was wider than
        # S37 filed it: RM97 declared the leaking-transport class closed while `OntologyClient` kept
        # leaking `HTTPStatusError` from both its methods for a whole release, because the guard that
        # would have caught it walked a hand-written list of eight modules. So this arm was
        # `except httpx.HTTPError`, and it is the only one of ours that a *client* fix — rather than a
        # pass fix — turned off. Catching the leaked type is exactly the trap RM101 names.
        unreachable, retired, remedy = _could_not_ask("ols4/hgnc", exc)
        return IdentifierCheck(
            unreachable=unreachable,
            retired=retired,
            warnings=[f"OLS4/HGNC could not be asked: {exc} ({remedy}). Nothing was checked."],
        )
    except IdentifierCheckError as exc:
        # The question was put and the answer is a problem — distinct from the arm above since 0.6.2.
        return IdentifierCheck(warnings=[str(exc)])
    finally:
        if pgs_client is not None:
            pgs_client.close()

    unchecked = [
        f"{t.curie}: not an ontology this tier can resolve, so its currency is unknown"
        for t in report.traits
        if t.state == "unchecked"
    ]
    # What the pass did not read, as warnings until 0.28 carries the fields (C8's minor half). Only the
    # tables that exist and would not parse: an absent optional table is every module's normal shape,
    # and listing those would bury the one line that means identifiers went unchecked.
    skipped = [
        f"{name} was not read ({why}), so the identifiers it carries were not checked"
        for name, why in sorted(report.unreadable_tables.items())
    ]
    # The PGS leg does not raise (upstream: an outage at the Catalog must not mark OLS4/HGNC
    # unreachable), so its could-not-ask state arrives as `pgs_not_checked`, said here too.
    if report.pgs_not_checked is not None:
        skipped.append(f"PGS Catalog accessions not checked ({report.pgs_not_checked[0]}): {report.pgs_not_checked[1]}")
    return IdentifierCheck(
        warnings=skipped,
        # The fields the 0.27.1 warnings stood in for (C8's minor half), passed through as upstream
        # wrote them; `warnings` keeps the sentence for a reader of the prose.
        trait_tables_not_read=dict(report.trait_tables_not_read),
        gene_tables_not_read=dict(report.gene_tables_not_read),
        unreadable_tables=dict(report.unreadable_tables),
        pgs_ids=pgs_ids,
        stale_pgs=[f"{p.pgs_id} is {p.state}" for p in report.stale_pgs],
        pgs_not_checked=report.pgs_not_checked[0] if report.pgs_not_checked else None,
        checked_traits=len(report.traits) - len(unchecked),
        checked_genes=len(report.genes),
        stale_traits=[
            f"{t.curie} is {t.state}"
            + (f" — OLS4 replaces it with {t.replaced_by}" if t.replaced_by else "")
            for t in report.stale_traits
        ],
        stale_genes=[
            f"{g.symbol} is {g.state}"
            + (f" — HGNC now approves {g.current}" if g.current else "")
            for g in report.stale_genes
        ],
        unchecked=unchecked,
        gene_loci=[str(conflict) for conflict in report.gene_loci],
        # The sibling field that says which kind of empty `gene_loci` is (S24, same contract as
        # `clin_sig_not_checked`). Passed through as the enricher wrote it: the reasons name a missing
        # HGNC chromosome or an absent resolution table, both of which are facts about the run rather
        # than about this deployment's settings, so there is nothing for this tier to re-word.
        gene_loci_not_checked=report.gene_loci_not_checked,
        # Scoped to what this pass asked. `IdentifierReport.clean` also folds in `rsids`, which this
        # call never populates (they are checked inside `enrich()` and reported as `stale_rsids`), so
        # reading it would let one pass answer for another's field. `gene_loci` *is* included — it is
        # this pass's own finding, and upstream folded it into their `clean` in 0.5.4 for the same
        # reason.
        clean=(
            not (report.stale_traits or report.stale_genes or report.gene_loci or report.stale_pgs)
            if (report.traits or report.genes or report.pgs)
            else None
        ),
    )


def _acmg_check(spec_dir: Path, settings: Settings, offline: bool) -> AcmgCheck:
    """Authored `acmg_sf` flags against the ACMG secondary-findings gene list.

    Offline-capable, and only because of `acmg_snapshot_dir`: `just-dna-enricher acmg build` turns
    ACMG's own version-pinned workbook into a snapshot, which is both the offline route and the
    *better* one — NCBI's scrapeable page still serves v3.2 while ACMG published v3.3 in June 2025,
    so a disagreement against the page is as likely to be the list being old as the module being
    wrong. The enricher demotes those to `unverifiable`, which is why that field is reported apart
    from `mismatches` rather than folded into it. With neither a snapshot nor a network the pass
    reports `unchecked` — a question never put, not a negative answer.

    Findings are grouped **by gene**, because that is what the column is about: `acmg_sf` is
    gene-level list membership, so a per-row list prints one identical sentence once per variant
    (thirteen times for the HFE reference example).
    """
    from just_dna_enricher.acmg import (
        AcmgListUnavailable,
        AcmgReport,
        AcmgSfError,
        verify_acmg_sf,
    )

    if not (spec_dir / "variants.csv").is_file():
        return AcmgCheck(
            warnings=["no variants.csv — `acmg_sf` is a variants-table column, so there is nothing "
                      "to check"]
        )
    if offline and settings.acmg_snapshot_dir is None:
        return AcmgCheck(
            warnings=["offline with no ACMG SF snapshot configured (REGISTRY_ACMG_SNAPSHOT_DIR); "
                      "build one with `just-dna-enricher acmg build`. Nothing was checked — which "
                      "is not the same as nothing being found."]
        )

    try:
        # `spec_dir=` is enricher 0.5.1 (RM41). Until then this check took rows only, so a caller had
        # to load `variants.csv` itself — and the only loader that does it the way the compiler will
        # (an empty cell becomes `None`, and the module's declared build is injected into each row)
        # was the compiler's *private* `_load_csv_rows`. Handing over the directory is not just
        # tidier: `load_spec_variants` behind this reads `module_spec.yaml` for the build and
        # re-stamps, which the hand-rolled call here did not do.
        report = verify_acmg_sf(
            spec_dir=spec_dir,
            mode="best_effort",
            offline=offline,
            snapshot_dir=settings.acmg_snapshot_dir,
        )
    except AcmgListUnavailable as exc:
        # **The one pass whose subclass predates 0.6.2** (RM72), and the one that carries a `skip`
        # member rather than being a single shape. `exc.skip` is decided where the failure happened
        # and is a `VALID_VERIFICATION_SKIPS` member, so `unreachable` (asked, no answer) and
        # `no_reference` (nothing to compare against — offline with no snapshot, a re-laid-out page,
        # a list too short to trust) are upstream's own distinction rather than one we infer.
        #
        # Only the first is an outage. Reporting `no_reference` as `unreachable` would send an
        # operator to check a network that is fine when the fix is `just-dna-enricher acmg build` —
        # the same error the three standard `unresolved` remedies make, one pass over.
        #
        # `clean` defaults to `True` either way, so this return used to publish a pass nobody ran:
        # `checked: 0, mismatches: [], clean: true`. The count was honest and the verdict was not.
        return AcmgCheck(
            # `retired` (format 0.8, RM361) is the third skip: a 410, cleared by an upgrade, not a re-run.
            unreachable=["acmg-sf-list"] if exc.skip == "unreachable" else [],
            retired=["acmg-sf-list"] if exc.skip == "retired" else [],
            warnings=[f"the ACMG SF list could not be read ({exc.skip}): {exc}. Nothing was checked."],
        )
    except AcmgSfError as exc:
        # A list *was* read and something else refused — the strict disagreement, or a `variants.csv`
        # that will not load. Never `unreachable`: the question was put and answered.
        return AcmgCheck(warnings=[f"the ACMG SF check could not complete: {exc}"])

    return AcmgCheck(
        list_version=report.version,
        checked=report.checked,
        mismatches=[
            f"{message} ({_rows_note(rows)})"
            for _gene, rows, message in AcmgReport.by_gene(report.mismatches)
        ],
        unverifiable=[
            f"{message} ({_rows_note(rows)})"
            for _gene, rows, message in AcmgReport.by_gene(report.unverifiable)
        ],
        # **`report.clean` is a `Verdict` since enricher 0.7.1 (RM234), not a `bool`** — a frozen
        # dataclass that is falsy when it carries a code from the closed `VALID_VERDICT_CODES`
        # vocabulary. Passing it straight into this `bool` field was a `ValidationError` inside the
        # handler, so `/check?acmg=true` 500'd on every module whose list *was* read and stayed green
        # wherever it was not, because every test stubbed the pass to raise and none returned a report.
        #
        # Read the member, not `bool(verdict)`. Upstream's verdict is a *gate*: it answers `no` on the
        # `offline` arm (no list obtained) as well as on a mismatch, and its reasons travel beside it.
        # Our `clean` has a published meaning since 0.11 — *no mismatch was found*, with vacuity said
        # by `checked`, `list_version` and `unreachable` beside it — and the `AcmgListUnavailable` arm
        # above answers `clean: true` + `unreachable` for exactly the fact upstream's `offline` code
        # names, so `bool(verdict)` would make the two paths disagree about one thing. This is not the
        # tautology RM234 fixed (`not mismatches` with nothing saying whether anything was compared):
        # the sibling fields are what carry that here, and they always have.
        clean="mismatched_assertions" not in report.clean,
        warnings=list(report.warnings),
    )


def _pgx_leg_nomenclature(
    spec_dir: Path,
    check: PgxCheck,
    sources: set[str],
    *,
    offline: bool,
    declared_use: str,
    use_pharmvar: bool,
    caches: dict[str, Path | None],
) -> None:
    """PharmVar + CPIC allele nomenclature, via `enrich_pgx`.

    One leg, one `try`. The three PGx legs share nothing but the report they write into, so a source
    that falls over must cost its own findings and none of the others' — the rule `enrich_pgx` already
    applies between PharmVar and CPIC one level down. They shared a single `try` until 0.17: a ClinGen
    outage discarded the CPIC and ClinPGx findings already collected and then surfaced as a 500.
    """
    from just_dna_enricher.cpic import CpicError
    from just_dna_enricher.pgx import PgxEnrichmentError, enrich_pgx
    from just_dna_enricher.pharmvar import PharmVarError

    try:
        pgx_result = enrich_pgx(
            spec_dir, mode="best_effort", offline=offline, declared_use=declared_use,
            use_pharmvar=use_pharmvar, use_cpic=True, write=False,
            cpic_cache=caches["cpic"], pharmvar_cache=caches["pharmvar"],
        )
    except PgxEnrichmentError as exc:
        # Structural, not a transport failure: a `haplotypes.csv` / `pharm_variants.csv` that will not
        # parse. Nothing was asked, and the reason is the module's own table — so this is a warning
        # naming it, not an `unreachable` claiming an upstream fell over.
        check.warnings.append(f"pharmvar/cpic: {exc}")
        return
    except (PharmVarError, CpicError) as exc:
        # `enrich_pgx` translates these around `resolve()` and `read()`, so reaching here means one
        # escaped from somewhere it does not (a cache load, a client construction). Which of the two
        # is in the message and not in the type, so the entry names the pair — same compromise as
        # `ols4/hgnc`, and for the same reason.
        unreachable, retired, remedy = _could_not_ask("pharmvar/cpic", exc)
        check.unreachable.extend(unreachable)
        check.retired.extend(retired)
        check.warnings.append(
            f"pharmvar/cpic: no answer ({exc}; {remedy}), so no authored allele function was "
            f"compared. Unchecked rather than agreed."
        )
        return
    check.skipped.extend(pgx_result.skipped)
    check.skipped.extend(pgx_result.skipped_offline)
    check.warnings.extend(pgx_result.warnings)
    check.routes.update(pgx_result.routes)
    # Where each leg's declaration came from, when not the request (C17, upstream S105/RM252).
    check.recorded_use.update(pgx_result.recorded_use)
    # `routes`, not `rows`. `PgxResult.rows` is the *merged* `sources.csv` — the module's own
    # authored rows plus whatever this run emitted, existing-wins — so reading sources off it
    # reported a source the module happened to declare as one the registry had consulted. A
    # module carrying an authored CPIC row got `sources: [cpic]` on a run whose very next line
    # said cpic was skipped for want of a snapshot, and picked up `ensembl` from the resolution
    # row `enrich()` had just written. `routes` gains an entry only where a client answered.
    #
    # Which is also why no failure handler in this family writes to `routes`: a leg that did not
    # answer has no route, and `unreachable` is the field that says so.
    sources.update(pgx_result.routes)
    check.conflicts.extend(
        FunctionConflictEntry(
            gene=c.gene, allele=c.allele, authored=c.authored, reported=c.reported,
            source=c.source,
        )
        for c in pgx_result.conflicts
    )
    if not use_pharmvar:
        check.skipped.append(
            "pharmvar: this deployment has neither a built snapshot "
            "(REGISTRY_PHARMVAR_CACHE, `just-dna-enricher pharmvar build`) nor an API key, so "
            "only CPIC was consulted. The key is personal to a PharmVar account (their terms "
            "§2) and its bulk data is therefore never published for pulling — a hosted "
            "deployment builds the snapshot once instead."
        )


def _pgx_leg_clinpgx(
    spec_dir: Path,
    check: PgxCheck,
    sources: set[str],
    *,
    offline: bool,
    declared_use: str,
    caches: dict[str, Path | None],
    present: dict[str, Path | None],
) -> None:
    """Authored evidence levels against the ClinPGx snapshot. Snapshot-only — it has no live route."""
    from just_dna_enricher.clinpgx import ClinPgxEnrichmentError, enrich_clinpgx

    try:
        cp = enrich_clinpgx(
            spec_dir, mode="best_effort", declared_use=declared_use,
            snapshot=caches["clinpgx"], offline=offline,
            download=False,  # never provision inside a request; `registry warm-caches` does it
            write=False,
        )
    except ClinPgxEnrichmentError as exc:
        # **Never `unreachable` here**, whatever the cause: the API was retired, so this leg has no
        # live route to be unreachable on. What it does have is a configured path with no snapshot
        # inside it — the case the skip below was written for, which a raised exception used to jump
        # straight past — and a `pharm_variants.csv` that will not parse. Both are skips with a
        # reason.
        check.skipped.append(f"clinpgx: {exc}")
        return
    check.warnings.extend(cp.warnings)
    check.routes.setdefault("clinpgx", "snapshot" if cp.rows or cp.dataset else "skipped")
    sources.update(row.source for row in cp.rows)
    # A different axis from the allele-function conflicts above — an authored *evidence level*
    # the record does not support — so it is rendered rather than forced into the gene/allele
    # shape it does not have.
    check.conflicts.extend(
        FunctionConflictEntry(
            gene=c.rsid or "?", allele=c.drug, authored=c.authored, reported=c.reported,
            source="clinpgx",
        )
        for c in cp.conflicts
    )
    if cp.unmatched:
        check.warnings.append(
            f"clinpgx: {len(cp.unmatched)} authored row(s) matched nothing in the snapshot"
        )
    # Keyed on "did it answer", not on "was a path configured". The earlier condition also
    # required `caches["clinpgx"] is None`, so an operator who pointed REGISTRY_CLINPGX_CACHE at
    # a directory holding no snapshot got silence — the one case where the setting *looks* done
    # and is not.
    if not (cp.rows or cp.dataset) and present["clinpgx"] is None:
        check.skipped.append(
            "clinpgx: no snapshot found (REGISTRY_CLINPGX_CACHE); provision one with "
            "`registry warm-caches --apply --use non_commercial`. It has no live route to fall "
            "back on — the API was retired."
        )


def _pgx_leg_clingen(
    spec_dir: Path,
    check: PgxCheck,
    sources: set[str],
    *,
    offline: bool,
    declared_use: str,
) -> None:
    """ClinGen dosage sensitivity — CC0, live-only, so `offline` skips it and no snapshot exists."""
    from just_dna_enricher.clingen import ClinGenError, ClinGenUnavailable, enrich_dosage_sensitivity

    try:
        cg = enrich_dosage_sensitivity(
            spec_dir, mode="best_effort", declared_use=declared_use, offline=offline, write=False
        )
    except ClinGenUnavailable as exc:
        # Two histories that were one exception type until enricher 0.6.2 — an unfetchable curation
        # list, and a local `gene_metrics.csv` that will not parse. We separated them by reading
        # `exc.__cause__` (chained for the fetch, bare for the table), which worked and was a private
        # detail to depend on; RM101 makes it a type, so the `isinstance` is gone. **Not the message**,
        # then or now: neither string is in the pinned warning-text catalogue, so a reword upstream
        # would have flipped this verdict from "unchecked" to "your table is broken".
        unreachable, retired, remedy = _could_not_ask("clingen", exc)
        check.unreachable.extend(unreachable)
        check.retired.extend(retired)
        check.warnings.append(
            f"clingen dosage: the curation list could not be fetched ({exc}; {remedy}), so no gene "
            f"was checked against it. Unchecked, not no-curation-found."
        )
        return
    except ClinGenError as exc:
        check.warnings.append(f"clingen dosage: {exc}")
        return
    if cg.skipped_offline:
        check.skipped.append(
            "clingen dosage: a CC0 curation TSV fetched live, and this run is offline. There is "
            "no snapshot for it, so re-run without offline to consult it."
        )
    if cg.source_row is not None:
        sources.add(cg.source_row.source)
    if cg.missing:
        check.warnings.append(
            f"clingen dosage: no curation for {len(cg.missing)} gene(s): "
            f"{', '.join(cg.missing[:5])}"
        )


def _pgx_check(
    spec_dir: Path, settings: Settings, offline: bool, declared_use: str
) -> PgxCheck:
    """Authored PGx assertions against every nomenclature and clinical-annotation authority we can
    reach: PharmVar + CPIC (`enrich_pgx`), ClinPGx (`enrich_clinpgx`), ClinGen dosage
    (`enrich_dosage_sensitivity`).

    **`declared_use` is asked per source, by upstream's own gate.** PharmVar and ClinPGx are CC BY-SA
    *plus* a no-sale clause, so on the default `unstated` each is skipped with a reason rather than
    queried: the registry will not declare a purpose on a publisher's behalf. Declaring `commercial` is
    a direct contradiction and raises, which surfaces as `422 license_refused`. CPIC's own curation and
    ClinGen are CC0 and refuse no declaration (CPIC since enricher 0.15, RM721), unless the module's
    licence table already records no-sale terms; under `commercial` they still answer only where
    neither of the other two is asked, since one refusal ends the request. (The resolution / frequency / gene-metrics passes never consult it: none of
    *those* sources forbids sale, so they record attribution and move on.)

    **Snapshot first, live second, skipped with a reason third** — the shape enricher 0.5.1 gave the
    whole family (RM38), and the one that makes a *hosted* registry legitimate. Before it, PharmVar
    and CPIC were live-only, so this endpoint's two options were to fetch a licence-gated source per
    request on the operator's own acceptance and personal key, or to skip. Neither is a service.
    Every published rate figure for these is per IP, so a server multiplies its callers onto one
    allowance rather than each getting their own; a provisioned cache is what removes the question.

    So `offline` is no longer the axis it was. It now means *snapshot only*, per leg, and a
    deployment that has run `registry warm-caches --apply` gets the full check with zero egress.
    Which route each source actually took is **recorded, not implied** — `PgxResult.routes`, surfaced
    on `PgxCheck.routes` — because a pinned file and a live API can differ by a release, and a
    consumer must be able to tell which answered.

    Per source:

    * **CPIC** — open, no credential. Snapshot (`cpic_cache`) → live.
    * **PharmVar** — snapshot (`pharmvar_cache`) → live-with-a-key. Note the consequence: a built
      snapshot enables this leg with **no key at all**, so the key is no longer the only switch it
      was through 0.11. PharmVar is the one cache the registry cannot pull for you — its bulk data
      comes down under a key its terms §2 make personal and non-transferable, so nothing is
      published and an operator builds it.
    * **ClinPGx** — snapshot only; it has no live route at all (the API was retired). `download` is
      forced off here, as everywhere on a request path: provisioning a snapshot mid-request is an
      operator's job, not a caller's wait.
    * **ClinGen dosage** — CC0 and online-only, so `declared_use` never refuses it but `offline`
      skips it. It gained its own `offline` parameter in 0.5.1 (RM39); through 0.11 this function
      hoisted a guard around it because it was the one pass that ignored the flag.
    """
    from just_dna_enricher.licensing import LicenseRefusal

    from just_dna_registry.services.publish import PublishError

    caches = configured_caches(settings)
    present = available_references(settings)
    has_key = bool(settings.pharmvar_api_key or os.environ.get("PHARMVAR_API_KEY"))
    # A snapshot needs no credential, so the leg is worth running whenever *either* is available.
    use_pharmvar = has_key or present["pharmvar"] is not None
    check = PgxCheck(
        declared_use=declared_use, pharmvar_enabled=use_pharmvar, offline=offline
    )

    sources: set[str] = set()
    try:
        # Three passes, three genuinely different result shapes — hence three explicit adapters
        # rather than one clever loop. `ClinGenResult` alone has no `warnings`, no `skipped`, and
        # `rows` of `GeneMetricsRow` (whose source lives on a separate `source_row`), so a generic
        # `getattr` walk would have quietly dropped findings from whichever one it did not fit.
        # Each owns its own `try` — see `_pgx_leg_nomenclature`.
        _pgx_leg_nomenclature(
            spec_dir, check, sources, offline=offline, declared_use=declared_use,
            use_pharmvar=use_pharmvar, caches=caches,
        )
        _pgx_leg_clinpgx(
            spec_dir, check, sources, offline=offline, declared_use=declared_use,
            caches=caches, present=present,
        )
        _pgx_leg_clingen(spec_dir, check, sources, offline=offline, declared_use=declared_use)
    except LicenseRefusal as exc:
        # `commercial` against a source that forbids sale. A contradiction, not a finding — refused
        # at acquisition, so nothing was fetched. Deliberately *not* handled per leg, unlike every
        # transport failure below it: the declaration is one statement about the whole request, so
        # the first refusal ends it rather than being reported three times.
        raise PublishError("license_refused", errors=[str(exc)]) from exc

    check.sources = sorted(sources)
    return check

class EnrichmentGate:
    """A process-wide cap on simultaneous enrichment runs, on top of the per-caller token bucket.

    Three reasons this exists, and only the first is about cost:

    1. The token bucket caps one caller. N accounts × 5/h is unbounded in N, and self-registration
       is one proof-of-work away.
    2. The enricher's outbound pacing lives on the client object (`PacingGate`, ~6s between gnomAD
       requests — exactly gnomAD's published 10-per-60s budget). Concurrent runs holding separate
       bundles egress at N× that. gnomAD is unauthenticated and throttles by IP, so the penalty lands
       on *this server* and everyone using it, and there is no key to buy a higher ceiling.
    3. Latency. Since enricher 0.5.4 (S15) `PacingGate` is thread-safe — it reserves a slot under a
       lock and waits outside it — so concurrent runs sharing one bundle no longer race it, and reason
       3 stopped being "a limit of 1 is what makes sharing correct". What is left is that the pace is
       shared: two concurrent runs interleave on the same 6-second spacing, so each takes roughly twice
       as long rather than the pair going twice as fast. Raising the limit buys queue depth, not
       throughput, and the two lanes below already order the queue by who is waiting.

    Deliberately **not** an `asyncio.Semaphore`. `asyncio.wait_for` cancels the await, not the
    thread — Python cannot kill a thread — so a run that blows its timeout keeps working. The permit
    is therefore acquired by the coroutine (queued callers must not each occupy an anyio worker and
    exhaust Starlette's thread limiter) and released by the worker's own `finally`, so occupancy
    reflects reality rather than who is still waiting for an answer.

    Process-local, like the rate limiter beside it: with two replicas the effective limit is 2×.
    Horizontal scaling needs a shared gate, not just a shared bucket.

    ## Two lanes, because the two callers want opposite things

    `/check` is **interactive**: a person or a CI job is waiting on the answer, so a full gate is a
    fast `503` rather than a queue — queueing behind a multi-minute paced run only turns a quick
    rejection into a slow timeout.

    Publish is **idle**: nothing is watching, the upload already succeeded as far as the publisher
    can tell, and failing it for busy-ness would cost a whole re-upload. So it queues instead, with
    no deadline, and it *defers*: `acquire_idle` will not take a permit while an interactive caller
    has asked for one in the last `quiet_seconds`. That window is short on purpose. It is there to
    stop a publish winning a race against a check that arrived at the same moment, not to hold
    publishes until the server is quiet for a long stretch.

    **What deference cannot do, stated plainly:** once a publish holds the permit it keeps it until
    the enrichment finishes, and a `/check` arriving in that window still gets `503`. Nothing here
    can preempt it — Python cannot interrupt a thread, and `enrich()` is one opaque call with no
    yield point to hand back. The concessions are real but they are all made at *entry* (defer
    before starting) and *outside the permit* (a queued publish costs an event-loop task rather than
    a thread, and runs niced — see `run_at_low_priority`). Genuine preemption would need enrichment
    to be a job queue with a broker, which is the horizontal-scaling answer, not this one.
    """

    def __init__(self, limit: int, *, quiet_seconds: float = 5.0, poll_seconds: float = 0.5) -> None:
        self.limit = max(1, limit)
        self.quiet_seconds = quiet_seconds
        self.poll_seconds = max(0.01, poll_seconds)
        self._active = 0
        self._lock = threading.Lock()
        #: When an interactive caller last *asked*, granted or not. A rejected `/check` counts:
        #: demand is demand, and a stream of them is exactly when a publish should stay out of
        #: the way.
        self._last_interactive = float("-inf")
        #: FIFO among queued publishes. Without it, waiters poll on their own timers and whichever
        #: happens to wake first wins, so a publish can be overtaken indefinitely by later arrivals.
        self._next_ticket = 0
        self._waiting: set[int] = set()

    def occupancy(self) -> dict[str, int]:
        """A snapshot for `/health`: permits in use, publishes queued, and the ceiling.

        Read under the lock and returned as plain ints, so a reporting caller cannot observe a
        half-updated pair or retain anything that keeps mutating after it is serialized. It is a
        snapshot in the honest sense — true when taken, stale immediately, which is all a health
        endpoint ever offers.
        """
        with self._lock:
            return {"active": self._active, "queued": len(self._waiting), "limit": self.limit}

    def try_acquire(self) -> bool:
        """Interactive: take a permit if one is free, else fail immediately. Never blocks."""
        with self._lock:
            self._last_interactive = time.monotonic()
            if self._active >= self.limit:
                return False
            self._active += 1
            return True

    async def acquire_idle(self, *, label: str = "publish") -> None:
        """Idle: wait — for as long as it takes — for a permit no interactive caller wants.

        Awaited in the **coroutine**, never in a worker thread. That is the load-bearing half of
        conceding to `/check`: Starlette's threadpool is a fixed, small pool, so a queued publish
        blocking a worker would starve the very requests it is supposed to yield to. Queued here, a
        publish costs one suspended task.

        Cancellation (the client hanging up) propagates as `CancelledError` and drops the ticket,
        because a caller nobody is waiting for should not hold a place in the queue.
        """
        with self._lock:
            ticket = self._next_ticket
            self._next_ticket += 1
            self._waiting.add(ticket)

        started = time.monotonic()
        announced = False
        try:
            while True:
                if self._take_idle_permit(ticket):
                    waited = time.monotonic() - started
                    if waited > self.poll_seconds:
                        logger.info("%s waited %.1fs for an enrichment permit", label, waited)
                    return
                if not announced:
                    logger.info(
                        "%s is queued for enrichment behind %d active run(s) and %d waiter(s); "
                        "it will start when the gate is free and no /check has asked within %.0fs. "
                        "There is no deadline on this by design.",
                        label, self.active, self.waiting - 1, self.quiet_seconds,
                    )
                    announced = True
                await asyncio.sleep(self.poll_seconds)
        finally:
            with self._lock:
                self._waiting.discard(ticket)

    def _take_idle_permit(self, ticket: int) -> bool:
        """One non-blocking attempt: my turn, a free permit, and no recent interactive demand."""
        with self._lock:
            if self._active >= self.limit:
                return False
            if self._waiting and ticket != min(self._waiting):
                return False
            if time.monotonic() - self._last_interactive < self.quiet_seconds:
                return False
            self._active += 1
            return True

    def release(self) -> None:
        with self._lock:
            self._active = max(0, self._active - 1)

    @property
    def active(self) -> int:
        with self._lock:
            return self._active

    @property
    def waiting(self) -> int:
        """Queued idle callers. Interactive callers never wait, so they are never counted here."""
        with self._lock:
            return len(self._waiting)
