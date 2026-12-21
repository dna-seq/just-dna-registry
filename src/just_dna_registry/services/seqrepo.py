"""SeqRepo's REST read surface over this box's bound reference FASTA (0.37).

A thin client mints an indel's VRS id, or left-aligns one, by reading the reference bases around it.
`just-module-creator` and every other authoring session without a 3 GB FASTA read them from the public
seqrepo service, one HTTP request at a time, from a server whose availability is not ours. This box holds
a bound GRCh38 FASTA (`services/reference.py`, 0.36), so it can answer the same three reads seqrepo's REST
service answers, and every client that speaks seqrepo (vrs-python's `SeqRepoRESTDataProxy`, upstream's
`SequenceProxy("seqrepo+https://...")`) points at `seqrepo+https://<host>/api/v1/seqrepo` and changes
nothing else.

**What it reads is what every enrichment here reads**: the one `FastaReference` behind
`enrich.shared_sequences()`, handed out only when `warm-caches` recorded that every GRCh38 primary contig
binds. Anything short of `bound` is a `503 reference_unavailable`, never a fallback to the remote service:
a proxy that silently fetched elsewhere would answer for bytes it does not hold. Reads go to the reader's
`get_sequence` and never through `SequenceProxy.subsequence`, whose memo counts entries rather than bytes
and is the enrichment's own; callers' windows would evict it.

**Names are upstream's.** The refget accessions are `just_dna_format.vrs.REFGET_GRCh38`, the RefSeq
names the table upstream's FASTA reader itself names contigs by. An identifier this module does not map
is a `404` decided here, before the file is opened, so a refusal never carries the reader's text (whose
configuration errors name the FASTA's path).

**Bounded per request.** A window longer than `MAX_WINDOW` is refused: serving a whole chromosome to an
anonymous caller is handing out the snapshot, and nothing that mints or aligns asks for one (measured,
see `MAX_WINDOW`).
"""

import logging
from dataclasses import dataclass
from typing import Any

from just_dna_format.vrs import REFGET_GRCh38, REFSEQ_GRCh38, refget_accession

from just_dna_registry.config import Settings
from just_dna_registry.services.enrich import enricher_available, shared_sequences

logger = logging.getLogger(__name__)

#: The assembly every name here belongs to. The FASTA binds GRCh38 primaries only (`reference.py`).
ASSEMBLY = "GRCh38"

#: The longest window one request reads, in bases. Measured on 2026-12-10 against this route on the real
#: NCBI FASTA, 30 repeat indels on chromosomes 1, 7, 13, X and MT (`tests/test_seqrepo.py` re-measures it):
#: upstream's minter (enricher 0.10, `seqrepo+http://`) reads one window of `2 x 1024 + len(ref)` bases per
#: indel, 2,051 at most; vrs-python's raw `normalize` over `SeqRepoRESTDataProxy` reads slices of 38 at
#: most; neither asked for an unbounded sequence. 20,000 leaves a literal REF of about 18 kb room under
#: upstream's window and keeps a whole mitochondrion (16,569) servable; no nuclear contig is. With the
#: default `rate_sequence_per_hour` (36,000) one caller can read at most 720 Mb an hour: a bound on bulk
#: copying of a public assembly, not on any authoring use.
MAX_WINDOW = 20_000


class SeqRepoError(Exception):
    """A refusal with a status, a fixed code and a fixed sentence (never upstream's text)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class SequenceMetadata:
    """What `GET .../metadata/{id}` answers: the length and every name this sequence answers to."""

    length: int
    aliases: list[str]


def _refseq_names() -> dict[str, str]:
    """`{NC_ accession: chromosome}` for GRCh38's primaries, upstream's own table.

    The format's public `REFSEQ_GRCh38` since 0.39 (format 0.12, RM516, our S187); through 0.38 this imported the
    enricher's private `_refseq.GRCH38_ACCESSIONS`, the table `just_dna_enricher.fasta` names a FASTA's contigs by.
    `test_seqrepo.py` holds the two equal, so a name served here is still one that reader accepts as a header.
    """
    return dict(REFSEQ_GRCh38)


def accession_for(identifier: str) -> str | None:
    """The refget accession (`SQ.…`) an identifier names, or `None` for one this box does not serve.

    Accepted, as seqrepo accepts them: `ga4gh:SQ.…`, `refseq:NC_…`, `GRCh38:1` / `GRCh38:chr1` / `GRCh38:MT`,
    and a bare `SQ.…` or `NC_…`, which seqrepo reads in those two namespaces. A bare chromosome is not a
    name: `1` is a contig of every assembly.
    """
    namespace, sep, value = identifier.partition(":")
    if not sep:
        namespace, value = "", identifier
    namespace = namespace.lower()
    if namespace in ("", "ga4gh") and value in REFGET_GRCh38.values():
        return value
    if namespace in ("", "refseq") and value.startswith("NC_"):
        chrom = _refseq_names().get(value)
        return refget_accession(chrom) if chrom is not None else None
    if namespace == ASSEMBLY.lower() and value:
        return refget_accession(value)
    return None


def aliases(accession: str) -> list[str]:
    """Every name one sequence answers to, `ga4gh:` first (vrs-python takes the first `ga4gh:` alias)."""
    chrom = next(c for c, a in REFGET_GRCh38.items() if a == accession)
    ucsc = "chrM" if chrom == "MT" else f"chr{chrom}"
    refseq = sorted(nc for nc, c in _refseq_names().items() if c == chrom)
    return [
        f"ga4gh:{accession}",
        *(f"refseq:{nc}" for nc in refseq),
        f"{ASSEMBLY}:{chrom}",
        f"{ASSEMBLY}:{ucsc}",
    ]


def _unavailable(message: str) -> SeqRepoError:
    return SeqRepoError(503, "reference_unavailable", message)


def _reader(settings: Settings) -> Any:
    """The bound FASTA's reader, or a `503` saying why there is none."""
    if not enricher_available():
        raise _unavailable("this deployment does not install the network tier, which reads the reference")
    sequences = shared_sequences(settings)
    if sequences is None:
        raise _unavailable(
            "this deployment has no bound GRCh38 reference FASTA (its operator provisions one with "
            "`registry warm-caches --apply`); use another seqrepo service"
        )
    try:
        return sequences.proxy()
    except (OSError, ValueError) as exc:  # FastaConfigurationError is a ValueError naming the path
        logger.warning("the bound reference FASTA could not be opened: %s", exc)
        raise _unavailable("the reference FASTA could not be opened on this deployment") from exc


def _known(identifier: str) -> str:
    accession = accession_for(identifier)
    if accession is None:
        raise SeqRepoError(404, "unknown_sequence", f"no GRCh38 primary sequence is named {identifier!r}")
    return accession


def _length(reader: Any, accession: str) -> int:
    try:
        return int(reader.get_metadata(f"ga4gh:{accession}")["length"])
    except (OSError, ValueError) as exc:  # a contig the file withholds, or a file replaced mid-read
        logger.warning("the reference FASTA could not serve %s: %s", accession, exc)
        raise _unavailable("the reference FASTA on this deployment cannot serve this sequence") from exc


def ping(settings: Settings) -> int:
    """How many sequences this box serves, or a `503` when it serves none."""
    _reader(settings)
    return len(REFGET_GRCh38)


def metadata(settings: Settings, identifier: str) -> SequenceMetadata:
    """The length and aliases of one sequence, read off the bound FASTA."""
    accession = _known(identifier)
    return SequenceMetadata(length=_length(_reader(settings), accession), aliases=aliases(accession))


def sequence(settings: Settings, identifier: str, start: int | None, end: int | None) -> str:
    """Uppercase bases over the interbase interval `[start, end)` (seqrepo's coordinates).

    An omitted bound is the contig's end, as seqrepo reads it; the window is then capped like any other,
    so a whole mitochondrion is served and a whole chromosome is not.
    """
    accession = _known(identifier)
    reader = _reader(settings)
    length = _length(reader, accession)
    lo = 0 if start is None else start
    hi = length if end is None else end
    if not 0 <= lo <= hi <= length:
        raise SeqRepoError(
            422, "invalid_interval", f"[{lo},{hi}) is not an interval of {identifier} (length {length})"
        )
    if hi - lo > MAX_WINDOW:
        raise SeqRepoError(
            422, "window_too_large",
            f"[{lo},{hi}) is {hi - lo} bases; one request reads at most {MAX_WINDOW} (pass start and end)",
        )
    try:
        return str(reader.get_sequence(f"ga4gh:{accession}", lo, hi))
    except (OSError, ValueError) as exc:
        logger.warning("the reference FASTA could not read %s:[%d,%d): %s", accession, lo, hi, exc)
        raise _unavailable("the reference FASTA on this deployment cannot serve this sequence") from exc
