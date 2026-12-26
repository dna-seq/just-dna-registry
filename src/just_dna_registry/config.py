"""
Service configuration (Pydantic settings).

Loads `.env` before reading the environment (per project rules): the working directory's since
0.28, see `choose_dotenv`. All runtime knobs live here;
nothing is hardcoded elsewhere.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: The two deployment modes. `test` is the polygon (`polygon.just-dna.life`); `prod` is the
#: catalog everyone else installs from.
VALID_MODES_PROD = "prod"
VALID_MODES_TEST = "test"
VALID_MODES = frozenset({VALID_MODES_PROD, VALID_MODES_TEST})

#: Default listen port per mode: prod 8000, polygon +100. One number apart so a misdirected client
#: gets a connection refusal rather than the wrong catalog answering on the right port.
DEFAULT_PORTS: dict[str, int] = {VALID_MODES_PROD: 8000, VALID_MODES_TEST: 8100}

@dataclass(frozen=True)
class DotenvChoice:
    """Which `.env` this process loaded, and which it passed over. Reported at boot (`startup`)."""

    #: The file loaded, or `None` when there was none to load.
    loaded: Path | None
    #: `"cwd"`: the working directory's, the rule since 0.28. `"package"`: the fallback, found by
    #: walking up from the installed package as every release through 0.27 did, used only when the
    #: working directory has none.
    source: str | None
    #: A `.env` above the installed package that 0.27 would have loaded and this process did not.
    passed_over: Path | None = None


def _nearest_dotenv(start: Path) -> Path | None:
    for directory in (start, *start.parents):
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None


def choose_dotenv(cwd: Path, package_dir: Path) -> DotenvChoice:
    """The `.env` the server reads: the one nearest the **working directory** (0.28).

    Through 0.27 a bare `load_dotenv()` walked up from this file, so a container with the package in
    `site-packages` and its `.env` beside the compose file read nothing, while the enricher (which
    looks from the working directory) read the right file: two settings sources in one process
    (S27). The fix could not simply flip the rule, because nothing in this repo can see how either
    box is launched, and a box whose configuration only the old walk found would boot on defaults
    and look healthy until a rule fired. So the old walk stays as a **fallback**, taken only when
    the working directory has no `.env`, and `startup.report_dotenv` says at boot which was read.

    The fallback retires when no box's boot log says `.env: fallback` any more; the query is
    `journalctl -u <unit> | grep -c '.env: fallback'` on each box (unrun here: the boxes are the
    operator's), and it is the operator's answer, not a release's.
    """
    here = _nearest_dotenv(cwd)
    walked = _nearest_dotenv(package_dir)
    if here is not None:
        other = walked if walked is not None and walked.resolve() != here.resolve() else None
        return DotenvChoice(here, "cwd", other)
    if walked is not None:
        return DotenvChoice(walked, "package")
    return DotenvChoice(None, None)


DOTENV: DotenvChoice = choose_dotenv(Path.cwd(), Path(__file__).resolve().parent)
if DOTENV.loaded is not None:
    load_dotenv(DOTENV.loaded)

API_PREFIX: str = "/api/v1"


class Settings(BaseSettings):
    """Registry settings, overridable via `REGISTRY_*` env vars or `.env`."""

    # `populate_by_name` so a field with a `validation_alias` can still be set by its own name.
    # Without it `Settings(hf_token=...)` / `Settings(pharmvar_api_key=...)` bind nothing and fall
    # back to the default — silently, which is how a test can "configure" a credential and assert
    # against a `None` it never noticed.
    model_config = SettingsConfigDict(
        env_prefix="REGISTRY_", extra="ignore", populate_by_name=True
    )

    # ── Deployment mode (0.12) ────────────────────────────────────────────────────────────────────
    #: `prod` | `test`. Two deployments of one image: production refuses test-prefixed data outright,
    #: and the polygon (test) instance gains the delete verb that makes a burner publish disposable.
    #:
    #: Defaults to `prod`, and that direction is deliberate. A missing or misspelled `REGISTRY_MODE`
    #: must land on the *strict* side: an instance that silently believes it is a test box would mount
    #: a delete endpoint on production data, where the opposite mistake only refuses a `test-` publish
    #: on the polygon and is obvious within one request.
    mode: str = "prod"
    #: The prefix that marks test data, in the namespace/account spelling. Module names allow no
    #: hyphens (`lowercase alphanumeric with underscores`), so the module form is derived rather than
    #: configured twice — see `services.purge.module_name_prefix`.
    test_data_prefix: str = "test-"

    # Catalog DB (SQLite for MVP; the DB is a projection of manifest.json).
    db_path: Path = Path("data/registry.db")

    # Where `registry backup` and the automatic pre-destructive snapshots write. `None` = `backups/`
    # beside `db_path`, which keeps a snapshot next to the thing it snapshots. The sequence only counts
    # up and never overwrites (see `backup.next_index`), so this directory grows until an operator
    # prunes it deliberately — pick a volume where that is fine.
    backup_dir: Path | None = None
    # Where maintenance runs live (`maintenance.py`): one directory per `registry` command, holding its
    # log, the catalog snapshot taken before it acted, and its storage journal. Default `runs/` beside
    # `db_path`.
    run_dir: Path | None = None
    # Where `registry upgrade --withhold-rederive` keeps a re-derivation it refused on drift, for
    # `--accept-drift` to publish without re-deriving (`services/held.py`). Default `held/` beside
    # `db_path`; not inside a run, because runs are pruned.
    held_dir: Path | None = None
    # How many revertible runs (and `replay-upgrade` scratch trees) every run keeps whole when it ends;
    # older runs keep `run.log` and `run.json` and lose their snapshot, journal, `storage/` and `replay/`
    # (`maintenance.plan_prune`). `0` turns the automatic prune off; `registry prune-runs` still works.
    run_keep: int = 2
    # Snapshot the DB before every destructive admin op. Off is supported (`--no-backup` per command,
    # or this globally) for a scripted teardown where the DB is disposable anyway, but the default is
    # on: the ops that call it are the irreversible ones.
    auto_backup: bool = True

    # Artifact storage. `local` is the dev/test backend; `hf` (HuggingFace Hub) is the
    # production backend and is wired in a later milestone.
    storage_backend: str = "local"
    local_storage_dir: Path = Path("data/artifacts")
    # The dataset repo of the `hf` backend, `org/name`. No default (0.41): a test box switched to `hf` would have
    # written into production's store. With `hf` and no name the server refuses to boot.
    hf_repo_id: str | None = None
    # HF write token used by the (pending) HfStorage backend to manage the dataset repo. Reads
    # REGISTRY_HF_TOKEN first, then the conventional HF_TOKEN that huggingface_hub itself uses.
    hf_token: str | None = Field(
        default=None, validation_alias=AliasChoices("REGISTRY_HF_TOKEN", "HF_TOKEN")
    )

    # Server-side recompile (M4) pins one Ensembl reference across the ecosystem.
    #
    # The split repo from format 0.8 (upstream RM372, the liaison's M8): dbSNP 157 / VEP 116, pulled into
    # the same `ensembl_variations` directory, and a cache holding files of both releases resolves to
    # nothing. The old repo is no longer written. Upstream names it in `locations.SNAPSHOT_REPO_IDS`
    # (RM384, our S130); it is spelled here because this module is imported on the compile path and by a
    # base install, neither of which may import the enricher, and `test_startup` holds the two equal.
    # Each box pulls 14.5 GB before the 0.28 deploy (docs/UPGRADE.md).
    ensembl_reference: str = "just-dna-seq/ensembl_variations_split"

    # --- Compile policy (format/compiler 0.5) -------------------------------------------------
    # `strict` is the compiler's all-or-nothing mode: it refuses to emit a partial artifact when
    # resolution left a variant without a position, and escalates a ladder of checks from warning to
    # error. The format's own guidance is that a publishing registry passes it, and that is what
    # makes `compiled_by="marketplace-server"` worth trusting — so it is on. It stays a setting
    # because turning it off is the escape hatch during a catalog migration: run
    # `registry revalidate --recompile-check` to see what a corpus would lose, fix or notify, then
    # turn it back on.
    compile_strict: bool = True
    # ACMG BA1 lint threshold (allele frequency above which a "pathogenic" claim is suspect).
    # Warning-only in both modes, so this tunes noise and never whether a publish succeeds.
    ba1_threshold: float = 0.05

    # --- Enrichment (just-dna-enricher — the only tier permitted to fetch) ---------------------
    # The enricher produces `resolution.csv` (rsid -> coordinate, VRS ids, reference-allele check),
    # which the compiler then consumes. It runs BEFORE the compile and as a separate step, never
    # from inside it: `compile_module`'s own `ensembl_cache=` shim reaches into the enricher from
    # within the compile path, which CONSTITUTION Principle 2 forbids and which is deprecated
    # upstream for removal at 1.0. We do not use it.
    enrich_enabled: bool = True
    # Always `best_effort`, and this is load-bearing rather than timid: `enrich(mode="strict")`
    # raises BEFORE it writes `resolution.csv`, so a strict failure leaves no table at all — nothing
    # to diagnose from, and a re-run repeats the whole network pass. Letting the compiler's strict
    # gate do the refusing keeps the table on disk and names the offending variants.
    enrich_mode: str = "best_effort"
    # Offline by default on the publish path. Three reasons: an online enrich holds a threadpool
    # worker for minutes; it makes `artifact.digest` a function of *when* you published; and it
    # turns publish into an egress surface driven by caller-supplied identifiers.
    enrich_offline: bool = True
    # Never provision a multi-hundred-MB snapshot from inside a request. `registry warm-caches`
    # is the operator step that does it.
    enrich_download: bool = False
    # Refuse to boot when enrichment is on, offline, and no snapshot is provisioned. In that state
    # every strict publish of an rsID module fails, and that should not be discovered one 422 at a
    # time. Off by default so a fresh dev checkout still starts.
    enrich_require_cache: bool = False
    enrich_use_clinvar: bool = True
    # gnomAD is paced at ~6s per 20 variants and is only reachable online; off by default so the
    # publish path cannot accidentally spend minutes on it.
    enrich_use_gnomad: bool = False
    enrich_mint_vrs: bool = True
    enrich_verify_ref: bool = True  # auto-skipped offline (needs the reference sequence)
    enrich_verify_clinsig: bool = True  # warning-only in both modes, by upstream design
    enrich_verify_rsids: bool = False  # live dbSNP only
    # Off by default (0.27.1, the liaison's C9). Upstream's `verify_datasets` (RM85) asks each source a
    # module's `sources.csv` names which release it publishes now, through clients of its own: outside
    # the shared bundle and outside the pace ledger, so on every publish and `/check` it is egress this
    # server cannot meter. Off, the verification record says `dataset_currency: not_requested`, which
    # is true. An operator who wants the check turns it on and accepts the unmetered requests.
    enrich_verify_datasets: bool = False
    # The most terms an online enrichment may fetch for one bound polygenic score (0.39, format 0.12's RM542).
    # A score can hold millions (PGS000013: 6.6 million, about 14 GB to parse by extrapolation). Over it the score stays
    # unverifiable with the reason and the terms the spec carries are kept; `None` upstream means no limit, so it is always
    # passed (`enrich(max_score_terms=)`, their RM574).
    pgs_max_rows: int = 1_000_000
    # The most bytes of one article's supplementary files the literature pass downloads, and again unpacks, to look for a
    # quote its body lacks (0.44, format 0.14's RM496). Upstream's own default is 100 MB, for a run on the author's machine.
    # Here the files are held in memory and the run holds the one enrichment permit, so it is lower. An article over it is
    # reported unread (`size cap`), never as lacking the quote.
    literature_supplement_max_bytes: int = Field(default=20_000_000, ge=1)
    # Seconds one supplement download may take, its retries included (0.44, upstream RM671); one read may overrun it.
    # Upstream's 300 is all of `enrich_timeout_seconds`, and the archive route's first byte took 10 to 65 s in its own
    # probe, so this is just over the slowest of those. It bounds one file, never the article or the run.
    literature_supplement_seconds: float = Field(default=75, gt=0)
    enrich_keep_par_twin: bool = False  # record a pseudoautosomal locus once, on X

    # The local GRCh38 reference FASTA (0.36; upstream 0.10's RM385 and our S166). A re-derivation that
    # left-aligns an indel or checks a reference allele reads sequence, and with no local copy it read it
    # one HTTP request at a time from the public seqrepo service: about six a second, which is most of a
    # 13-30 hour catalog sweep (2026-11-11, 2026-11-17). Upstream reads an uncompressed, indexed FASTA
    # instead, and the file is ours to provision: `registry warm-caches` downloads it from
    # `reference_fasta_url`, checks NCBI's md5 and unpacks it. `None` puts it under the shared cache base
    # (`$JUST_DNA_PIPELINES_CACHE_DIR/grch38_reference/`), and with no base either, no local reference is
    # configured. Only NCBI's RefSeq file binds all 25 GRCh38 primaries by refget digest: Ensembl's
    # primary assembly binds 10 (its ambiguity codes are N), and an unbound contig is withheld, never
    # read remotely (measured on upstream 135eed6d, 2026-11-28).
    reference_fasta: Path | None = None
    reference_fasta_url: str = (
        "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/001/405/GCF_000001405.40_GRCh38.p14/"
        "GCF_000001405.40_GRCh38.p14_genomic.fna.gz"
    )

    # Reference snapshot caches. ALWAYS passed explicitly to the enricher: with no path its
    # `resolve_*_reference()` helpers fall through to $JUST_DNA_ENSEMBL_CACHE /
    # $JUST_DNA_PIPELINES_CACHE_DIR / a platformdirs default, which would make CI and production
    # disagree about whether enrichment is even available. `None` here still means "not configured",
    # and the enricher's own env fallbacks are then what a just-dna-lite deployment reuses.
    # Resolution + fact snapshots: what a strict publish depends on.
    ensembl_cache: Path | None = None
    clinvar_cache: Path | None = None
    # ClinVar-GKM indels, the second placement witness `enrich()` compares an indel against (format 0.8,
    # RM267; upstream's guide calls it optional). Passed to both enrich() call sites as configured, as
    # every lane `enrich()` takes must be: omitted, the enricher would find one ambiently.
    clinvar_gkm_cache: Path | None = None
    # dbSNP history (format 0.11, RM501): offline `enrich()` places an rsID the Ensembl snapshot lacks
    # (merged or unsupported in dbSNP) from it. Passed to `enrich()` and the hints as configured since 0.39
    # (format 0.12, RM514); through 0.38 it was exported into the lane's own variable at boot.
    dbsnp_history_cache: Path | None = None
    constraint_cache: Path | None = None
    # The Open Targets lane (0.30): the caching proxy runs `opentargets enrich` from it. `None` follows the
    # lane's own ladder (`JUST_DNA_OPENTARGETS_CACHE`, the shared cache base), as every unset lane does.
    opentargets_cache: Path | None = None
    # The GWAS Catalog lane (0.44, upstream RM607): one dated release, about 50 MB. An offline `gwas` pass and
    # `/drafts?source=gwas` read it. `enrich_gwas` takes no path for it, so boot exports this into the lane's own
    # variable (`export_lane_locations`), which is how the pass and the drafter read one copy.
    gwas_catalog_cache: Path | None = None
    # The licence-gated PGx snapshots (enricher 0.5.1 / RM38). Only the `?pgx=` check reads these, so
    # a deployment that never uses it needs none of them — but a *hosted* one that does needs all
    # three, because the alternative is fetching a gated source live, per request, on the operator's
    # own acceptance and (for PharmVar) their personal key, while every published rate figure for
    # them is per IP. `registry warm-caches` provisions cpic and clinpgx; PharmVar is build-only by
    # upstream design — its bulk data comes down under a non-transferable key, so nothing is
    # published to pull and there is no `ensure_pharmvar_snapshot`. Build it once with
    # `just-dna-enricher pharmvar build --out <dir>` and point this at the result.
    cpic_cache: Path | None = None
    pharmvar_cache: Path | None = None
    clinpgx_cache: Path | None = None
    acmg_snapshot_dir: Path | None = None
    #: Where `warm-caches --checks --apply` fetches the built ACMG SF snapshot from when the lane is
    #: absent and no `--source` was given.
    #:
    #: **This lane is the one with no other route on a server, and openpyxl is why.** Upstream's only
    #: build path reads ACMG's supplementary *workbook* through `openpyxl`, which is a `[dev]` extra
    #: there and is not a dependency of any extra here — so a deployment cannot build this snapshot
    #: at all, whatever workbook it holds. Fetching the workbook would not help for the same reason.
    #: What travels instead is the *built* list: two small files that the pass reads with the standard
    #: library, so a box needs no new dependency and no checkout.
    #:
    #: Pointed at this repo's own `assets/acmg_sf/`, which is deliberately outside `src/` and so is
    #: **not** in the wheel — the derived list is fetched on request rather than shipped inside a
    #: published artifact. The workbook itself is ACMG/Elsevier supplementary material and is not
    #: redistributed; `release.json` carries the DOI and the workbook's `source_sha256`, so a fetched
    #: snapshot still says exactly what it was built from.
    #:
    #: Without it the `?acmg=` pass falls back to scraping NCBI's adaptation of ACMG Table 1, the only
    #: machine-reachable form of the list — and that page serves SF **v3.2** while ACMG published
    #: **v3.3** in June 2025. A disagreement against the page is then as likely to be the list being a
    #: year old as the module being wrong, which is why the enricher demotes those to `unverifiable`.
    acmg_snapshot_url: str = (
        "https://raw.githubusercontent.com/dna-seq/just-dna-registry/main/assets/acmg_sf"
    )

    # The authoring lanes (0.25). Nothing on the *publish* path reads these — they are what the
    # drafting endpoint runs against, which is the first thing here to open a lane no publish opens.
    #
    # Why they need settings at all, when `lane_destinations()` already falls through to each lane's
    # own default: a drafter is handed its snapshot **explicitly**, for the reason `configured_caches`
    # gives for `enrich()` one rule along — passing `None` licenses the enricher's ambient ladder
    # ($JUST_DNA_<LANE>_CACHE, then $JUST_DNA_PIPELINES_CACHE_DIR, then platformdirs), so a deployment
    # that pinned nothing would draft against whatever stray cache the host happens to carry. Unset
    # still means "not configured", and the lane's own ladder is then what a just-dna-lite box reuses.
    #
    # `strchive_catalogue` is a *file*, not a directory, and is named for what it is: the drafter
    # takes `catalogue=`, not `snapshot=`. A field named `..._cache` that had to be a JSON file is the
    # kind of mismatch that gets a directory pointed at it.
    civic_cache: Path | None = None
    strchive_catalogue: Path | None = None
    mitomap_cache: Path | None = None
    mitomap_miss_cache: Path | None = None
    pubmind_cache: Path | None = None
    drug_labels_cache: Path | None = None
    mane_cache: Path | None = None

    # Declared use — a THIRD axis, orthogonal to strict/offline (format Principle 5). `mode` says how
    # hard to fail on a finding; this says who is using the data and why, and it is checked at
    # *acquisition*, because under a data-usage policy that is when the terms are accepted.
    #
    # Three states, not a bool, because a bool cannot express the default and defaulting either way
    # would have the registry assert a purpose on a publisher's behalf:
    #   unstated (default) — a source that forbids sale is SKIPPED, with a reason
    #   non_commercial     — it is fetched and the declaration recorded
    #   commercial         — it is REFUSED, and nothing is fetched
    # "Unknown terms" is skipped in every column: not having established the terms is not permission.
    #
    # Only the annotation-layer passes consult it (`pgx`, `clinpgx`, ClinGen dosage): PharmVar and
    # ClinPGx are CC BY-SA *plus* a no-sale clause, CPIC's curation and ClinGen CC0. Resolution, frequency and gene-metrics never have
    # to ask, since none of those sources forbids sale; they record attribution instead.
    declared_use: str = "unstated"


    # Enrichment cost control. The per-caller token bucket below caps ONE caller; these cap the
    # process, which is the only thing that bounds our outbound rate. The upstreams are
    # unauthenticated and throttle by IP — gnomAD publishes a 10-per-60s budget and offers no API key
    # at any price — so exceeding it gets THIS SERVER throttled, for every user at once.
    # `enrich_max_concurrency > 1` used to *race* the enricher's `PacingGate` and so multiply our egress
    # rate; enricher 0.5.4 (S15) made the gate thread-safe, and this server sharing one client bundle
    # across a threadpool is what surfaced that. So raising this no longer breaks the pacing — but it
    # still does not buy throughput, because the pace is shared: two concurrent runs interleave on the
    # same spacing and each takes about twice as long. It is now a latency/queue-depth knob, and 1 stays
    # the default because the aggregate budget it protects is unchanged.
    enrich_max_concurrency: int = 1
    # `/check` only. Publish is deliberately NOT bounded by this: it is unattended, it has already
    # been queued behind every interactive caller, and a deadline on it would convert a slow upstream
    # into a lost upload. See `enrich_idle_*` below.
    enrich_timeout_seconds: float = 300
    # Refuse an ONLINE enrichment dry run over a module this large before spending anything on it:
    # 500 / 20 * 6s is already ~150s of pure pacing for the frequency pass. `/check` only, for the
    # same reason as the timeout — and because publish never runs the frequency pass, which is the
    # expensive one this bound is really about.
    #
    # It does not apply to `?offline=true`, which makes no outbound request for it to bound (S1).
    # Measured on the suite's own spec with the socket tripwire armed: 40,000 subjects offline in
    # 5.1s, linear from 100 — so applying it there refused, in zero time, a run costing under 2% of
    # `enrich_timeout_seconds`. Offline CPU is bounded by that timeout and by the gate above, which
    # are the bounds designed for it; a subject count is a proxy for pacing and nothing else.
    enrich_max_variants: int = 500

    # --- The idle lane: how publish yields to `/check` -------------------------------------------
    # Publish queues for an enrichment permit instead of failing on a full gate, and while queued it
    # costs an event-loop task rather than a threadpool worker — which is the concession that
    # actually matters, since that pool is what an interactive request needs in order to run.
    #
    # How long the gate must be free of interactive *demand* before a queued publish may start. Short
    # on purpose: this stops a publish winning a race against a `/check` that arrived in the same
    # moment, it is not a "wait for a quiet hour" policy. A rejected `/check` counts as demand.
    enrich_idle_quiet_seconds: float = 5.0
    enrich_idle_poll_seconds: float = 0.5
    # Nice increment for the publish worker thread (0 disables). Applies to the compile half, which
    # is real CPU; the enrichment half is mostly paced sleeping and gains nothing either way. The
    # thread is created per publish and discarded, because raising a nice value is unprivileged and
    # LOWERING IT BACK IS NOT — a reused worker could never be restored. See `lowpriority.py`.
    publish_nice: int = 10

    # Outbound retry floor, exported to the enricher as `JUST_DNA_HTTP_RETRY_ATTEMPTS` (0.5.1 / RM42).
    # Its clients already retry — tenacity, exponential jitter, and paced *before* the retry, so an
    # extra attempt spends a budget slot rather than bursting past it — but their own 3-4 attempts are
    # tuned for an author at a terminal who would rather see the failure. A server publish is
    # unattended and a transient 502 costs a whole re-upload. Upstream treats this as a FLOOR: gnomAD
    # and eutils keep their higher defaults, and a value below a client's own is a no-op.
    http_retry_attempts: int = 5
    # Per-request timeout, in seconds, for every live client in the shared lookup bundle (Ensembl,
    # GRCh37, gnomAD, NCBI eutils, OLS4/HGNC, Europe PMC, Crossref, the PMC id converter), passed
    # through each client's own constructor. Unset keeps upstream's per-client values: 15 s for
    # Ensembl and GRCh37, 30 s for the rest. Applied when the bundle is first built, once per process.
    #
    # Why the default is not shorter, measured 2026-11-07: a cold Ensembl REST `/variation` lookup
    # takes 7-18 s at the server and a repeat 0.2 s, and a request abandoned at 4 s left the next one
    # just as cold (7.8, 18.1, 11.6 s). A shorter timeout therefore turns slow answers into retries that
    # start cold again. The tail past 15 s is where the cost is: one 522-row module spent 395 of its
    # 660 online seconds in 26 timed-out attempts, 5 rsIDs giving up after three. Raising it (30) is
    # the direction the measurement points; try it on a sweep and compare the timed-out count.
    enrich_http_timeout_seconds: float | None = None

    # How many modules `registry upgrade --apply` (and `replay-upgrade`) re-publishes at once; the
    # `--jobs` flag overrides it per run. A module's re-publish is mostly waiting (a cold Ensembl lookup
    # is 7-18 s, asked one rsID at a time) or CPU (snapshot read, compile), so N workers overlap those
    # instead of queueing them. It does not multiply the egress rate: every live request still goes
    # through the one shared client bundle and its pacing gates, an online enrichment that would build
    # an unshared paced client (`enrich_verify_rsids`, `enrich_verify_datasets`) takes a process lock,
    # and publishes still commit one at a time.
    upgrade_jobs: int = 4

    # Upload bounds, applied to every spec upload (publish, import, validate, check).
    #
    # Two numbers because there are two costs, and conflating them is what let the ClinVar panels be
    # *published* but not *rehearsed*. `max_upload_bytes` bounds the bytes that cross the wire —
    # summed multipart part sizes, or an archive's compressed size — and is checked from the spooled
    # sizes before anything is read. `max_extracted_bytes` bounds what an archive expands to, read
    # from the member headers before a single file is written.
    #
    # So a 180 MiB spec is legal via a 10 MiB archive on every route and illegal as a 180 MiB raw
    # multipart body on all of them. That is the intended shape: the raw route pays 180 MiB of
    # transfer for the same work, and every route now agrees about it.
    #
    # 100 MiB (25 until 0.38.5). It must not exceed the request-body cap of a proxy in front, where there is
    # one: then the proxy cuts the connection before our structured `413 upload_too_large` can answer, so raise
    # the proxy first. Our own two boxes have no such cap (their HAProxy passes TLS through and Caddy sets no
    # limit, read 2026-12-16; 60 and 99 MiB bodies reached the polygon and 101 MiB got our 413), so there this
    # number is the only bound. A spec that still does not fit is sent packed.
    max_upload_bytes: int = 100 * 1024 * 1024
    # Deliberately not `max_upload_bytes`: until 0.11.1 `_extract_archive` had no expansion bound at
    # all, so the archive route accepted 25 MiB (the bound then) compressed and wrote out however much that became.
    # Reusing the transfer bound here would have closed the hole by breaking the one route the large
    # panels publish through.
    max_extracted_bytes: int = 512 * 1024 * 1024
    max_spec_files: int = 64
    # Unpacked spec bytes validated or compiled at once, over every request (`services/spec_budget.py`). Validating
    # holds about 34 times a spec's size (6.8 GB for 199 MB, measured 2026-12-16 on one module; 45 times for a score
    # table), so the default is some 17 to 24 GB at the worst. One spec always runs when nothing else does, so a
    # smaller number never refuses a module; it makes them take turns. A dry run with no room is
    # `503 spec_memory_busy`, a publish waits.
    max_inflight_spec_bytes: int = 512 * 1024 * 1024

    # Politeness credentials for the enricher's NCBI / Europe PMC calls. Both OPTIONAL: the key only
    # *tightens* NCBI pacing (1 request per 3s → 1 per 0.1s) and the email is the polite-pool contact.
    # Neither applies to gnomAD, which has no authentication of any kind — its limit is enforced on
    # our IP and cannot be raised. (PharmVar is the one credential that gates a leg rather than just
    # tightening its pacing — see `pharmvar_api_key` below.) The enricher reads these from the
    # process environment at client construction rather than taking parameters, so `startup.py`
    # exports them (without overwriting anything already set).
    ncbi_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("REGISTRY_NCBI_API_KEY", "NCBI_API_KEY")
    )
    # PharmVar, unlike the two above, is a REQUIRED credential for the leg that uses it — and unlike
    # gnomAD/CPIC/NCBI it is tied to a person: PharmVar's terms §2 make an account non-transferable,
    # which is why the enricher keeps the key in a request header and never writes it to a module,
    # fixture, log or snapshot. Setting it here enables the PharmVar half of the `?pgx=` check;
    # leaving it unset disables that half and leaves CPIC (open, keyless) doing the work. There is no
    # separate on/off switch — presence of the key *is* the switch.
    #
    # Operator note: on a PUBLIC deployment this means third parties query PharmVar on your account.
    pharmvar_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("REGISTRY_PHARMVAR_API_KEY", "PHARMVAR_API_KEY"),
    )
    contact_email: str | None = Field(
        default=None,
        validation_alias=AliasChoices("REGISTRY_CONTACT_EMAIL", "JUST_DNA_CONTACT_EMAIL"),
    )

    # Pagination.
    default_per_page: int = 20
    max_per_page: int = 100

    # Community self-service onboarding (0.3). Accounts register with an install-id (proof-of-work,
    # see installid.py) and may claim up to `namespaces_per_account` namespaces. Community-first:
    # self-register is on by default; the install-id PoW deters random spambots, not determined ones.
    allow_self_register: bool = True
    install_id_difficulty: int = 20
    namespaces_per_account: int = 5
    # A rename keeps the old handle reserved to the account for good (0.28), so an uncapped rename
    # is a way to hoard handles. A self-service rename refuses once the account would hold more than
    # this many retired handles; a site admin is not capped.
    max_handle_aliases: int = 3
    lookup_batch_max: int = 256  # cap on digests per batch /modules/lookup

    # Rate limiting (SPEC §7), per caller (API key or IP) × category. In-memory token buckets.
    rate_limit_enabled: bool = True
    rate_publish_per_hour: float = 10
    rate_download_per_hour: float = 1000
    rate_search_per_min: float = 60
    rate_social_per_min: float = 30  # star/unstar toggles (0.6.0)
    # Pre-flight (0.11). `validate` is server CPU only — cheaper than a publish, hence a looser
    # bucket, but not free: it runs the real compiler over arbitrary uploaded CSVs. `enrich` spends
    # the deployment's shared standing with IP-throttled upstreams, plus minutes of pacing, so it is
    # the tightest bucket in the service.
    rate_validate_per_hour: float = 60
    rate_enrich_per_hour: float = 5
    # Drafting (0.25). No egress — snapshot-only by construction — so this is not the shared-standing
    # bound `enrich` is; it is CPU over a gene panel, and an access bound on snapshots this
    # deployment acquired under its own declared use.
    rate_draft_per_hour: float = 10
    # The hint proxy (0.25). Burst control only — the real bound on egress is the per-upstream pace
    # ledger below, because a request bucket caps one caller and is unbounded in the number of them.
    rate_hint_per_hour: float = 600
    # Self-service handle renames (0.28). Each one rewrites every manifest the account published,
    # one storage commit per version, so it is priced like a publish rather than like a profile edit.
    rate_rename_per_hour: float = 5
    # The seqrepo surface (0.37): reference bases from this box's bound FASTA, no egress, each read capped
    # at `seqrepo.MAX_WINDOW`, so burst control only. Sized from requests per indel, measured against this
    # route on 2026-12-10 (30 repeat indels): upstream's minter costs 3 per indel in a fresh run (ping,
    # metadata, one window) and 1.2 per indel over one run (36 for 30); vrs-python's raw `normalize` costs
    # 18.6 on average and 45 at worst, one read per slice it rolls. 36,000 an hour (10 a second) is an
    # hour's burst of about 2,000 indels through the chattiest client and 30,000 through upstream's.
    rate_sequence_per_hour: float = 36_000

    # --- The hint proxy -------------------------------------------------------------------------
    # **The anonymous tier is the product, not a consolation prize.** A thin client with no Ensembl
    # snapshot getting an rsID placed onto a coordinate, for free, at zero egress to anyone, is this
    # whole surface working as designed — so anonymous callers are allowed, clamped to `offline=true`.
    #
    # Anonymous *online* is refused on both instances and that does not vary by mode: gnomAD's limit
    # is keyed on our IP and cannot be bought, so one anonymous caller can throttle every publisher on
    # the box, and the pace ledger needs a stable identity to mean anything (a shared NAT makes the
    # IP branch worthless as a cooldown key).
    hint_enabled: bool = True
    hint_allow_anonymous: bool = True
    # gnomAD behind its own switch, default off. 512 frequency lookups is 51 minutes of serialized
    # pacing and 85% of what gnomAD grants the WHOLE deployment in an hour — the same allowance
    # `/check?frequencies=true` draws on to gate a publish.
    hint_allow_gnomad: bool = False
    # The AlphaGenome Atlas through the caching proxy (0.30; the person: "Add override"). Off by default:
    # the Atlas runs on this operator's ALPHAGENOME_API_KEY and declared terms, so turning it on is the
    # operator accepting that callers spend that key. Each request is one gene interval, at most
    # `proxy_alphagenome_max_bp` bases (upstream measures ~1,091 SNVs/s, 3 per base: 20 kb is about a
    # minute), because a gene with its flanks is ~50 minutes and would hold a worker for all of it.
    proxy_alphagenome: bool = False
    proxy_alphagenome_max_bp: int = 20_000
    # The `gwas-summary-stats` pass (0.44, upstream RM609) reads named studies' files from EBI's FTP host, live only.
    # Per request: how many studies, how many lookups (studies times the module's variants, one paced request each at
    # two a second, so 300 is 150 s of pacing), and how many MB of files with no index are streamed, the studies sharing it. Upstream's own
    # stream limit is 1,000 MB, for an author's machine; here a run holds the one enrichment permit. A file over it
    # comes back unread with its size, never as a study without the variant (GCST006696 is 473 MB).
    gwas_summary_stats_max_studies: int = Field(default=5, ge=1)
    gwas_summary_stats_max_lookups: int = Field(default=300, ge=1)
    gwas_summary_stats_max_stream_mb: int = Field(default=200, ge=1)
    # Keyed lane lookups (0.30, `POST /lanes/{lane}/{table}`): per-request bounds, so no request
    # enumerates a lane ("any subslice is a derivative work"; the whole snapshot is never served), and a
    # remote table bigger than this many bytes needs a position key to bound its read.
    lane_max_keys: int = 100
    lane_max_rows: int = 1_000
    lane_remote_max_scan_bytes: int = 2_000_000_000
    # A batch is bounded by what can finish inside the request, not by a round number: an online batch
    # runs its misses sequentially at the upstream's own pace.
    hint_max_batch: int = 256
    hint_max_batch_online: int = 20
    # Waits up to this are absorbed in the coroutine; longer ones come back as `429` with a
    # `Retry-After`. Past a couple of seconds, holding the connection open is a slowloris we consented
    # to, and the header carries the same information for free.
    hint_inline_wait_seconds: float = 2.0
    hint_max_interval_seconds: float = 300.0
    hint_max_tier: int = 6
    hint_min_daily_units: int = 4

    # Listing groups (0.8.0). Namespaces whose name matches this regex are classified as
    # "test/sandbox" — surfaced only under `?group=test` and hidden from every other tab (`all`,
    # `featured`, `popular`, `new`). Server-owned policy (not a client-supplied regex) so all
    # consumers agree on membership; namespace names are hyphen-delimited (identity rules).
    test_namespace_pattern: str = r"^(sandbox|test)([-_]|$)"

    # Optional Ed25519 artifact signing (SPEC §5). When `signing_key` points at an Ed25519 private
    # key PEM, the server signs each published version's `artifact.digest` and the public key is
    # served at `GET /api/v1/pubkey` for clients to pin. Unset (default) → signing off, unsigned
    # manifests (0.4 behaviour unchanged).
    signing_key: Path | None = None

    # Optional JWT sessions (backwards-compatible). Static API keys always work; if `jwt_secret`
    # is set, POST /auth/tokens exchanges a key for a short-lived JWT that's also accepted as a
    # bearer. Unset (default) → JWT disabled, static-keys-only (0.4 behaviour unchanged).
    jwt_secret: str | None = None  # use ≥32 bytes (HS256); unset = JWT off
    jwt_ttl_seconds: int = 86400

    # Observability. `debug` turns on verbose structured logging to stdout (request tracing +
    # Eliot publish/import step logs + third-party DEBUG). Off = `log_level` (default INFO).
    # ── Console (0.23) ────────────────────────────────────────────────────────────────────────────
    #: Serve the browser console at `/ui/` (and redirect `/` there). It is a static page over the
    #: same API this process serves — no extra dependency, no extra route in the OpenAPI schema —
    #: so it is on by default. Off for a deployment that fronts the API with its own site, or that
    #: wants `/` to stay a 404.
    ui_enabled: bool = True

    debug: bool = False
    log_level: str = "INFO"
    #: The server's own log file (0.28.4), beside stdout: what `serve` and uvicorn log, API keys
    #: redacted, rotated at `log_file_max_bytes` keeping `log_file_backups` old files. Unset = stdout
    #: only. `serve` is not a maintenance run, so this is its only log that outlives the process's output.
    log_file: Path | None = None
    log_file_max_bytes: int = 10 * 1024 * 1024
    log_file_backups: int = 5

    # ── Deploy over the API (0.34, `services/deploy.py`, `registry supervise`) ───────────────────────
    #: Whether `POST /admin/deploy` may ask this box's supervisor to move the server to another release.
    #: Off by default: a site-admin key that can call it can swap the running code, which is more than
    #: yanking. Set it on a box started with `registry supervise`, once its admin keys are its own.
    deploy: bool = False
    #: Where the supervisor and the API exchange requests and state. Default `deploy/` beside `db_path`.
    deploy_dir: Path | None = None
    #: Extras a move syncs (`uv sync --inexact --extra ...`), space-separated; the admin CLI and the
    #: server need `server`.
    deploy_extras: str = "server"
    #: How long the moved server has to answer `/health` with `status: ok` and the target's version
    #: before the supervisor restores what ran before.
    deploy_health_seconds: int = 180
    #: How long a stopping server may finish its open requests before it is killed.
    deploy_stop_seconds: int = 600


    @property
    def is_test_instance(self) -> bool:
        """Whether this deployment is the polygon. Read this, never `mode == "test"` at call sites."""
        return self.mode == VALID_MODES_TEST

    @field_validator("mode")
    @classmethod
    def _validate_mode(cls, v: str) -> str:
        """Refuse an unknown mode at boot rather than defaulting it.

        A typo (`REGISTRY_MODE=testing`) must not resolve to either mode: falling back to `prod` would
        deny the polygon its delete verb with no explanation, and falling back to `test` would arm a
        delete endpoint on production. Neither is discoverable from a running server, so the mistake
        belongs at startup, where it is one line in the log and the process does not come up.
        """
        v = (v or "").strip().lower()
        if v not in VALID_MODES:
            raise ValueError(f"mode must be one of {sorted(VALID_MODES)}, got: {v!r}")
        return v

    @field_validator("test_data_prefix")
    @classmethod
    def _validate_test_prefix(cls, v: str) -> str:
        """Never empty. An empty prefix makes the production guard match every publish."""
        v = (v or "").strip()
        if not v:
            raise ValueError("test_data_prefix must not be empty (it would match every module)")
        return v

    @field_validator("reference_fasta_url")
    @classmethod
    def _validate_reference_fasta_url(cls, v: str) -> str:
        """A gzipped FASTA over http(s), refused at boot otherwise.

        The unpacked file is named after the download (its `.gz` stripped), and the path scrubber resolves that
        name on every served run log, so a URL that cannot name a file would surface as a 500 on `/admin/runs`
        rather than as a setting to fix.
        """
        parts = urlsplit(v)
        if parts.scheme not in ("http", "https") or not parts.path.endswith(".gz"):
            raise ValueError(f"reference_fasta_url must be an http(s) URL of a .gz FASTA, got: {v!r}")
        return v

    @field_validator("declared_use")
    @classmethod
    def _validate_declared_use(cls, v: str) -> str:
        from just_dna_format.vocab import VALID_DECLARED_USE

        if v not in VALID_DECLARED_USE:
            raise ValueError(f"declared_use must be one of {sorted(VALID_DECLARED_USE)}, got: {v!r}")
        return v


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
