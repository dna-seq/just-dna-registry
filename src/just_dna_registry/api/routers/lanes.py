"""Keyed lookups of every snapshot lane, local or remote (0.30). See `services/lanes.py`."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from just_dna_registry.api.deps import rate_limit, refund_rate_charge, settings_dep
from just_dna_registry.config import Settings
from just_dna_registry.models.api import CacheLaneStatus
from just_dna_registry.proxy_coverage import EXEMPT_LANES, proxies
from just_dna_registry.services import lanes as lane_service

router = APIRouter(prefix="/lanes", tags=["hints"])
SettingsDep = Annotated[Settings, Depends(settings_dep)]


def _all_lanes() -> tuple[str, ...]:
    """Every lane upstream registers but the exempt ones: held here, or read from its repo."""
    try:
        from just_dna_enricher.caches import CACHE_LANES
    except ImportError:
        return ()
    return tuple(lane.name for lane in CACHE_LANES if lane.name not in EXEMPT_LANES)


class LaneLookup(BaseModel):
    keys: dict[str, list[Any]] = Field(
        description="Key column -> values, ANDed across columns: rsid, gene, chrom+start (start alone on a table with no chrom), ..."
    )


_TERMS = (
    "The lane's `terms` as the enricher's lane registry states them (0.32): licence, licence URL, attribution, "
    "notice, and the `share_alike` / `commercial_use` / `redistribution` axes. Upstream's field is the lane's "
    "declared-use gate, not its licence (S43): `null` where the licence refuses no declared use (ClinVar and "
    "MITOMAP, for example) as well as where no terms are stated (`mane`, `acmg`; read `unpublished` beside "
    "it). So `null` is never a statement that the lane is unrestricted, nor that it has no licence. A keyed "
    "read is served whatever the terms; honouring them is the caller's."
)
_LICENCE = CacheLaneStatus.model_fields["licence"].description
_LICENCE_REASON = CacheLaneStatus.model_fields["licence_reason"].description
_UNPUBLISHED = (
    "Why no snapshot of this lane is published, in the enricher's own sentence (0.32): `refused: ...` "
    "where the source's terms forbid passing the snapshot on, `unestablished: ...` where nobody has "
    "established that they allow it. `null` when the lane's snapshot is published."
)


_RELEASE = (
    "The lane's release label, read exactly as `GET /caches` reads a local lane's (0.33): from this box's "
    "copy, or from the published repo's `release.json` at `revision`. `null` where none is stated. A label "
    "names a release, never the bytes: a stale copy under the hub's newer `release.json` reads the new label."
)
_RELEASE_UNREADABLE = (
    "A `release.json` is there and could not be read (it does not parse, or the published repo's copy could not "
    "be fetched): the release is unknown, the rows still usable."
)
_REVISION = (
    "The hub commit every file of a remote read was read at (0.33), resolved once per request, so one answer "
    "never straddles a commit. `null` for a local copy, which keeps no commit."
)


class LaneRowsResponse(BaseModel):
    lane: str
    table: str
    served_from: str = Field(description="`local`, or `remote:<repo>` when read from the published repo")
    rows: list[dict[str, Any]]
    truncated: bool = Field(description="More rows matched than this server returns per request")
    terms: dict[str, Any] | None = Field(default=None, description=_TERMS)
    licence: list[dict[str, Any]] | None = Field(default=None, description=_LICENCE)
    licence_reason: str | None = Field(default=None, description=_LICENCE_REASON)
    unpublished: str | None = Field(default=None, description=_UNPUBLISHED)
    release: str | None = Field(default=None, description=_RELEASE)
    release_unreadable: bool = Field(default=False, description=_RELEASE_UNREADABLE)
    revision: str | None = Field(default=None, description=_REVISION)
    compares: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Per key column asked, how it was compared with the cells, in words (0.35, S36): upstream's "
            "declared compare (`key_compare.KEY_COMPARES`), so `cyp2c9` finds `CYP2C9` where the lane's own "
            "reader folds a gene and `CYP2C9` finds `CYP2C9;CYP4F2` where it reads members of a joined cell; "
            "`exactly` where nothing is declared. Read it to tell a short answer from an absent one."
        ),
    )


class LaneRangeQuery(BaseModel):
    chrom: str = Field(description="GRCh38 chromosome, with or without `chr`")
    start: int = Field(description="1-based, inclusive")
    end: int = Field(description="1-based, inclusive; at least `start`")
    limit: int | None = Field(default=None, description="Rows to return; default and maximum the server's per-request cap")


class LaneRangeResponse(BaseModel):
    lane: str
    table: str
    served_from: str = Field(description="Always `local`: upstream's range reader opens this box's copy only")
    chrom: str
    start: int
    end: int
    rows: list[dict[str, Any]] = Field(
        description="`id`, `chrom`, `start`, `ref`, `alt`: one row per nucleotide ALT in its trimmed spelling"
    )
    order: str = Field(description="The rows' order, upstream's, in words")
    limit: int = Field(description="The limit this answer was read at")
    truncated: bool = Field(description="Another row follows the last one returned")
    terms: dict[str, Any] | None = Field(default=None, description=_TERMS)
    licence: list[dict[str, Any]] | None = Field(default=None, description=_LICENCE)
    licence_reason: str | None = Field(default=None, description=_LICENCE_REASON)
    unpublished: str | None = Field(default=None, description=_UNPUBLISHED)
    release: str | None = Field(default=None, description=_RELEASE)
    release_unreadable: bool = Field(default=False, description=_RELEASE_UNREADABLE)


class LaneTablesResponse(BaseModel):
    lane: str
    served_from: str
    tables: list[dict[str, Any]]
    table_terms: dict[str, dict[str, Any]] | None = Field(
        default=None, description="Tables under terms of their own, not the lane's, by table (0.45); a rows answer states its table's"
    )
    terms: dict[str, Any] | None = Field(default=None, description=_TERMS)
    licence: list[dict[str, Any]] | None = Field(default=None, description=_LICENCE)
    licence_reason: str | None = Field(default=None, description=_LICENCE_REASON)
    unpublished: str | None = Field(default=None, description=_UNPUBLISHED)
    release: str | None = Field(default=None, description=_RELEASE)
    release_unreadable: bool = Field(default=False, description=_RELEASE_UNREADABLE)
    revision: str | None = Field(default=None, description=_REVISION)


def _refusal(request: Request, exc: lane_service.LaneLookupError) -> HTTPException:
    refund_rate_charge(request)
    return HTTPException(exc.status, detail={"error": exc.code, "errors": [str(exc)]})


@router.get("/{lane}", response_model=LaneTablesResponse, dependencies=[Depends(rate_limit("hint"))])
async def lane_tables(request: Request, settings: SettingsDep, lane: str) -> LaneTablesResponse:
    """What a lane holds, as tables with the key columns each can be asked by."""
    try:
        source, tables = await run_in_threadpool(lane_service.lane_tables, lane, settings)
    except lane_service.LaneLookupError as exc:
        raise _refusal(request, exc) from exc
    said = lane_service.lane_terms(lane)
    return LaneTablesResponse(
        lane=lane, served_from=source.served_from, tables=tables, terms=said.terms, licence=said.licence,
        table_terms=lane_service.lane_table_terms(lane_service.cache_lanes()[lane]),
        licence_reason=said.licence_reason, unpublished=said.unpublished,
        release=source.release, release_unreadable=source.release_unreadable, revision=source.revision,
    )


@router.post(
    "/{lane}/{table}", response_model=LaneRowsResponse,
    dependencies=[Depends(rate_limit("hint")), Depends(proxies(lanes=_all_lanes()))],
)
async def lane_rows(
    request: Request, settings: SettingsDep, lane: str, table: str, body: LaneLookup
) -> LaneRowsResponse:
    """The rows of one lane table matching identifier keys, from this box's snapshot or, when it does not
    hold the lane, from the lane's published repo. Keyed and bounded: nothing enumerates a lane."""
    try:
        found = await run_in_threadpool(lane_service.lookup, lane, table, body.keys, settings)
    except lane_service.LaneLookupError as exc:
        raise _refusal(request, exc) from exc
    said = lane_service.lane_terms(found.lane, found.table)
    return LaneRowsResponse(
        lane=found.lane, table=found.table, served_from=found.served_from, rows=found.rows,
        truncated=found.truncated, terms=said.terms, licence=said.licence,
        licence_reason=said.licence_reason, unpublished=said.unpublished,
        release=found.release, release_unreadable=found.release_unreadable, revision=found.revision,
        compares=found.compares,
    )


@router.post(
    "/{lane}/{table}/range", response_model=LaneRangeResponse,
    dependencies=[Depends(rate_limit("hint")), Depends(proxies(lanes=(lane_service.RANGE_LANE,)))],
)
async def lane_range(
    request: Request, settings: SettingsDep, lane: str, table: str, body: LaneRangeQuery
) -> LaneRangeResponse:
    """The Ensembl lane's variants in one GRCh38 window (0.39, format 0.12's range reader, S37). This box's copy
    only, bounded by rows; every other lane answers `range_not_offered` and stays keyed."""
    try:
        found = await run_in_threadpool(
            lane_service.range_rows, lane, table, body.chrom, body.start, body.end, body.limit, settings
        )
    except lane_service.LaneLookupError as exc:
        raise _refusal(request, exc) from exc
    said = lane_service.lane_terms(lane)
    return LaneRangeResponse(
        lane=lane, table=table, served_from="local", chrom=body.chrom, start=body.start, end=body.end,
        rows=found.rows, order=lane_service.RANGE_ORDER, limit=found.limit, truncated=found.truncated,
        terms=said.terms, licence=said.licence,
        licence_reason=said.licence_reason, unpublished=said.unpublished, release=found.release, release_unreadable=found.release_unreadable,
    )
