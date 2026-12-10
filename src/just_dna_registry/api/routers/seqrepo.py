"""SeqRepo's REST read surface over the bound reference FASTA (0.37). See `services/seqrepo.py`.

The paths are seqrepo-rest-service's (`/1/ping`, `/1/sequence/{id}`, `/1/metadata/{id}`), so a client
built on vrs-python's `SeqRepoRESTDataProxy` takes `seqrepo+https://<host>/api/v1/seqrepo` as its URI and
nothing else changes. Anonymous, because that client sends no bearer: the `sequence` bucket is per IP.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from just_dna_registry.api.deps import rate_limit, settings_dep
from just_dna_registry.config import Settings
from just_dna_registry.services import seqrepo as seqrepo_service

router = APIRouter(prefix="/seqrepo/1", tags=["hints"])
SettingsDep = Annotated[Settings, Depends(settings_dep)]
_BUCKET = [Depends(rate_limit("sequence"))]


class SeqRepoPing(BaseModel):
    status: str = Field(description="`ok`: the bound reference answers reads")
    assembly: str = Field(description="The assembly every sequence served here belongs to (`GRCh38`)")
    sequences: int = Field(description="How many sequences are served: GRCh38's primary contigs")


class SeqRepoMetadata(BaseModel):
    length: int = Field(description="The sequence's length in bases")
    aliases: list[str] = Field(
        description=(
            "Every name the sequence answers to, as `namespace:value`: `ga4gh:SQ.…` (first), "
            "`refseq:NC_…`, `GRCh38:1` and `GRCh38:chr1`. Any of them is accepted as the path's identifier."
        )
    )


def _refusal(exc: seqrepo_service.SeqRepoError) -> HTTPException:
    return HTTPException(exc.status, detail={"error": exc.code, "errors": [str(exc)]})


@router.get("/ping", response_model=SeqRepoPing, dependencies=_BUCKET)
async def seqrepo_ping(settings: SettingsDep) -> SeqRepoPing:
    """Whether this deployment answers sequence reads: `503 reference_unavailable` when it has no bound
    reference FASTA, which is also what a seqrepo client's health check reads."""
    try:
        count = await run_in_threadpool(seqrepo_service.ping, settings)
    except seqrepo_service.SeqRepoError as exc:
        raise _refusal(exc) from exc
    return SeqRepoPing(status="ok", assembly=seqrepo_service.ASSEMBLY, sequences=count)


@router.get("/metadata/{identifier}", response_model=SeqRepoMetadata, dependencies=_BUCKET)
async def seqrepo_metadata(settings: SettingsDep, identifier: str) -> SeqRepoMetadata:
    """A sequence's length and aliases. `404 unknown_sequence` for a name that is not a GRCh38 primary."""
    try:
        found = await run_in_threadpool(seqrepo_service.metadata, settings, identifier)
    except seqrepo_service.SeqRepoError as exc:
        raise _refusal(exc) from exc
    return SeqRepoMetadata(length=found.length, aliases=found.aliases)


@router.get(
    "/sequence/{identifier}",
    response_class=PlainTextResponse,
    dependencies=_BUCKET,
    responses={200: {"content": {"text/plain": {}}, "description": "Uppercase bases, no newline"}},
)
async def seqrepo_sequence(
    settings: SettingsDep,
    identifier: str,
    start: Annotated[int | None, Query(ge=0, description="Interbase start (0-based); omitted is 0")] = None,
    end: Annotated[int | None, Query(ge=0, description="Interbase end; omitted is the sequence's end")] = None,
) -> PlainTextResponse:
    """Bases over `[start, end)`, at most `MAX_WINDOW` per request (`422 window_too_large` past it)."""
    try:
        bases = await run_in_threadpool(seqrepo_service.sequence, settings, identifier, start, end)
    except seqrepo_service.SeqRepoError as exc:
        raise _refusal(exc) from exc
    return PlainTextResponse(bases)
