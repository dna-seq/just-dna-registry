"""Keyed lookups of a snapshot lane's rows, from this box or from the lane's published repo (0.30).

The caching proxy's lane half. A caller with no snapshot asks for the rows of one lane's table that match
identifier keys, and gets the same rows the snapshot holds, read **locally** when this box has the lane and
**remotely** from the lane's published repo when it does not (the person dropped `alphagenome_avi` from the
server for its size and expected it proxied anyway). Upstream's own readers open local paths only (measured
2026-11-11; asked upstream as RM430/RM431), so this reads the snapshot's parquet directly with polars, whose
`hf://` reads prune row groups by the filter: a keyed read is not a download.

Four rules, from the person and the pm's requirements:

* **Keyed, always.** A request names identifier keys (rsID, gene, chromosome and position, ...); there is
  no unkeyed or enumerating query, whatever the lane's terms ("Serving = proxying to full snapshot. Any
  subslice = derivative work"). Keys and rows are bounded per request (`lane_max_keys`, `lane_max_rows`).
* **Bounded remotely too.** A remote table larger than `lane_remote_max_scan_bytes` needs a position key,
  which narrows the read to that chromosome's files; Ensembl by rsID alone cannot be pruned (upstream
  RM431 asks for an index).
* **No filesystem path leaves the process**: `served_from` is `local` or `remote:<repo>`.
* **One answer reads one revision** (0.33, S34). A remote read resolves the repo's head commit once per
  request, lists and reads every file at `@<sha>`, and reports the sha as `revision`, so an answer never
  straddles a commit the hub took between two file reads. A local copy keeps no revision (the enricher's pull
  record holds `repo`, `files`, `release_sha256`), so a local answer says `revision: null`. Both say the lane's
  `release` label as `/caches` reads it (`enrich.lane_release`), and the label names a release, never the
  bytes: RM445's stale copy carried the hub's newer `release.json` over older parquets.
* **A lane neither held nor published answers `lane_not_available`**, with why.

And every answer carries what upstream says of the lane's source (0.32, S29): its `terms` and why nothing
publishes its snapshot (`unpublished`), both verbatim from `CACHE_LANES`. A keyed read is a derivative and is
served whatever the terms (the person's ruling, 0.30 requirement 2); saying the terms beside the rows is
what lets a caller honour them. Upstream's `CacheLane.terms` is the declared-use gate, not the licence (S43):
it is `null` on a lane whose licence refuses no declared use (ClinVar, MITOMAP) and on one stating no terms
(`mane` and `acmg`, whose `unpublished` sentence says redistribution was never established). So `null` is
never a statement that the lane is unrestricted. The licence itself is `licence` since 0.44, and for Ensembl it is
the core's, because only the core's rows are served.
"""

import csv
import dataclasses
import functools
import io
import json
import logging
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from just_dna_registry.config import Settings
from just_dna_registry.proxy_coverage import EXEMPT_LANES
from just_dna_registry.services.enrich import (
    cache_lanes,
    lane_licence,
    lane_presence,
    lane_release,
    lane_table_terms,  # noqa: F401 — the route reads it from here
)

logger = logging.getLogger("registry.lanes")

#: Columns a lookup may key on: identifiers, never a category. `chrom` only together with `start`; `start` alone only
#: on a table with no `chrom` column (S44).
KEY_COLUMNS: tuple[str, ...] = (
    "rsid", "id", "gene", "gene_id", "genes", "symbol", "variant_id", "variation_id", "pmid", "allele",
    "study_locus_id", "efo_traits", "chrom", "start",
)
#: The numeric rsID column (`dbsnp_history`, `ensembl_rsid_index`): the digits after `rs`, as an integer. A table
#: that carries it is asked by `rsid`, like every other (0.39.2, integration ledger V6): the name is one vocabulary
#: for the caller, and the column's own spelling is not.
RS_COLUMN = "rs"
_RSID_KEY = re.compile(r"(?:rs)?([0-9]{1,18})", re.IGNORECASE)
#: The rsID column under the GWAS Catalog lane's two spellings (0.44, upstream RM607): text, so compared as an rsID.
RSID_COLUMNS: tuple[str, ...] = ("linked_rsid", "rs_id")
#: How an `rsid` key is compared with that column, in words, on a table upstream declares no compare for (the rsID
#: index). Where it declares one (`dbsnp_history`, RM647) the reply says upstream's words, which its reader matches.
RS_COMPARE = "as the rsID's number, with or without the `rs` prefix"
#: The position column under its spellings: a `start` key reads whichever one a table carries.
POSITION_COLUMNS: tuple[str, ...] = ("start", "pos", "position")
#: A shard or chromosome suffix on a file name, collapsed so one table is one name.
_SHARD = re.compile(r"-(chr[0-9XYMT]+|[0-9]+)$")
_CHROM_IN_NAME = re.compile(r"chr([0-9XYMT]+)$")


class LaneLookupError(ValueError):
    """A lookup this server will not make. `code` is the wire's `error`; `status` its HTTP status."""

    def __init__(self, code: str, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass
class LaneTable:
    name: str
    #: Where the files are: local paths, or `hf://` URLs with their sizes.
    files: list[str]
    sizes: list[int]
    kind: str  # parquet | json | csv
    keys: list[str] = field(default_factory=list)


@dataclass
class LaneSource:
    """Where one request reads a lane: the tables, and which release and commit it is reading."""

    served_from: str
    tables: dict[str, LaneTable]
    #: The lane's release label as `/caches` reads it, or `None` where its `release.json` states none.
    release: str | None = None
    #: A `release.json` is there and does not parse: the provenance is unknown, the data still usable.
    release_unreadable: bool = False
    #: The hub commit every file of a remote read was read at; `None` for a local copy, which keeps none.
    revision: str | None = None


@dataclass
class RemoteListing:
    """A published repo listed once, at one commit."""

    revision: str
    #: Data files as `hf://datasets/<repo>@<revision>/...` with their sizes.
    files: list[tuple[str, int]]
    #: The repo's `release.json` at that commit (an `hf://` path), or `None` where it has none.
    release_file: str | None


@dataclass
class LaneRows:
    lane: str
    table: str
    served_from: str
    rows: list[dict[str, Any]]
    truncated: bool
    release: str | None = None
    release_unreadable: bool = False
    revision: str | None = None
    #: Per key column asked, how it was compared with the cells, in words (S36, 0.35).
    compares: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LaneTerms:
    """What upstream's lane registry says of a lane's source, passed through as it says it."""

    #: `SourceTerms` as a mapping, field for field (licence, URL, attribution, notice, the three axes), or
    #: `None` where the lane records no terms. Not re-typed here: a field upstream adds arrives with it.
    terms: dict[str, Any] | None
    #: Every source's terms the lane is read under, or why none is stated (0.44, `enrich.lane_licence`).
    licence: list[dict[str, Any]]
    licence_reason: str | None
    #: The lane's `unpublished` reason (why no snapshot of it is published: `refused: ...`,
    #: `unestablished: ...`), or `None` where its snapshot is published.
    unpublished: str | None


#: How a text `gene_id` is compared where upstream declares no rule for the lane, in words. GTEx has one of its own; Open
#: Targets and gnomAD's constraint store plain Ensembl ids, and one carried over from GTEx (`ENSG00000154217.16`) matched
#: nothing there, which reads as nothing found.
GENE_ID_COMPARE = "by the Ensembl id without its version, case-insensitively"


def lane_terms(lane: str, table: str | None = None) -> LaneTerms:
    """The lane's terms, or one table's where the caller names it and upstream states that table's own (0.45, RM721):
    CPIC's curation tables are CC0 in a lane whose allele definitions refuse a sale."""
    found = cache_lanes().get(lane)
    if found is None:
        return LaneTerms(None, [], None, None)
    stated = found.terms if table is None else found.terms_for_table(table=table)
    terms = dataclasses.asdict(stated) if stated is not None else None
    if table is not None and terms is not None and found.table_terms:
        return LaneTerms(terms, [terms], None, found.unpublished)
    return LaneTerms(terms, *lane_licence(found), found.unpublished)


def _table_name(stem: str) -> str:
    return _SHARD.sub("", stem)


def _is_group_file(relative: str) -> bool:
    """Whether a snapshot file, by its path under the snapshot's root, belongs to an optional column group.

    A split Ensembl snapshot keeps each group in `groups/<name>/` under the core's own file names, so read as tables
    they merged into the core's `homo_sapiens` and every keyed read of the published repo failed on a missing `start`
    (0.44.1). A group is read joined to the core on
    `row_idx`, never alone (it states no position), so it is no table here."""
    from just_dna_enricher.locations import ENSEMBL_GROUPS_DIRNAME

    return relative.startswith(f"{ENSEMBL_GROUPS_DIRNAME}/")


def _repo(lane: str) -> str | None:
    from just_dna_enricher.locations import SNAPSHOT_REPO_IDS

    return SNAPSHOT_REPO_IDS.get(lane)


def _local_files(root: Path) -> list[tuple[str, int]]:
    return [
        (str(p), p.stat().st_size) for p in sorted(root.rglob("*"))
        if p.is_file() and p.suffix in (".parquet", ".json", ".csv")
        and p.name not in ("release.json", "manifest.json")  # provenance, never a table (as `_remote_files`)
        and not p.name.endswith("pull-record.json") and not p.name.startswith(".")
        and not _is_group_file(p.relative_to(root).as_posix())
    ]


def _remote_files(repo: str) -> RemoteListing:
    """The repo at its head commit, resolved once: every path names `@<sha>`, so nothing read through this
    listing can come from a later commit (polars and `HfFileSystem` both read a pinned `hf://` path)."""
    from huggingface_hub import HfApi, HfFileSystem

    revision = HfApi().dataset_info(repo).sha
    found = HfFileSystem().find(f"datasets/{repo}@{revision}", detail=True)
    root = f"datasets/{repo}@{revision}/"
    return RemoteListing(
        revision=revision,
        files=[
            (f"hf://{path}", int(info.get("size") or 0)) for path, info in sorted(found.items())
            if path.endswith((".parquet", ".json", ".csv"))
            and not path.endswith(("release.json", "manifest.json")) and "/." not in path
            and not _is_group_file(path.removeprefix(root))
        ],
        release_file=f"hf://{root}release.json" if f"{root}release.json" in found else None,
    )


def _published(lane: str, repo: str) -> RemoteListing:
    """`_remote_files`, with the hub's two refusals in our words: a repo it does not serve, and a hub that did not answer.

    A lane can be registered as published before its snapshot is, as two of 0.44's were at its cut, and the hub
    answers 401 for a repo that does not exist, which read as a 500 here."""
    import httpx
    from huggingface_hub.errors import HfHubHTTPError, RepositoryNotFoundError

    try:
        return _remote_files(repo)
    except RepositoryNotFoundError as exc:
        raise LaneLookupError(
            "lane_not_available",
            f"this box does not hold {lane}, and the hub serves no public {repo}: its snapshot is not published yet",
            status=404,
        ) from exc
    except (HfHubHTTPError, httpx.HTTPError) as exc:
        logger.warning("could not list %s for %s: %s", repo, lane, exc)
        raise LaneLookupError(
            "lane_unreachable", f"this box does not hold {lane}, and the hub did not answer for {repo}: re-run", status=503
        ) from exc


def _remote_release(lane: str, release_file: str | None) -> tuple[str | None, bool]:
    """The remote `release.json` read by the same reader as a local one: `lane_release` asks the lane's own reader,
    which opens a directory, so the one small file is copied into a temporary one. Format 0.9's `parse_release`
    reads bytes, and does not replace it: a lane's label is not always in `release.json`'s fields it reads."""
    if release_file is None:
        return None, False
    from huggingface_hub import HfFileSystem
    from huggingface_hub.errors import HfHubHTTPError
    from just_dna_enricher.locations import RELEASE_FILENAME

    with tempfile.TemporaryDirectory(prefix="lane-release-") as tmp:
        try:
            if release_file.startswith("hf://"):
                HfFileSystem().get_file(release_file.removeprefix("hf://"), str(Path(tmp) / RELEASE_FILENAME))
            else:
                shutil.copyfile(release_file, Path(tmp) / RELEASE_FILENAME)
        except (OSError, HfHubHTTPError) as exc:
            # A provenance failure is not a data failure: the listing named a `release.json` that could not be
            # fetched, so the release is unknown and the rows are still served. Same answer as one that does
            # not parse: present, and not read.
            logger.warning("could not fetch %s's release.json (%s); release reported unreadable", lane, exc)
            return None, True
        return lane_release(cache_lanes()[lane], Path(tmp))


def lane_source(lane: str, settings: Settings) -> LaneSource:
    """Where a lane is read for one request: this box's copy when it holds one, else its published repo at
    the commit it is at now."""
    if lane not in cache_lanes():
        raise LaneLookupError("unknown_lane", f"no lane named {lane!r}", status=404)
    if lane in EXEMPT_LANES:
        raise LaneLookupError("lane_not_available", f"{lane} is not served: {EXEMPT_LANES[lane]}", status=404)
    where = lane_presence(settings).get(lane)
    release: str | None = None
    unreadable = False
    revision: str | None = None
    if where is not None:
        served_from, listed = "local", _local_files(Path(where))
        release, unreadable = lane_release(cache_lanes()[lane], Path(where))
    elif (repo := _repo(lane)) is not None:
        remote = _published(lane, repo)
        served_from, listed, revision = f"remote:{repo}", remote.files, remote.revision
        release, unreadable = _remote_release(lane, remote.release_file)
    else:
        raise LaneLookupError(
            "lane_not_available",
            f"this box does not hold {lane}, and it has no published repo to read from",
            status=404,
        )
    tables: dict[str, LaneTable] = {}
    for path, size in listed:
        name = path.rsplit("/", 1)[-1]
        stem, _, suffix = name.rpartition(".")
        table = tables.setdefault(_table_name(stem), LaneTable(_table_name(stem), [], [], suffix))
        table.files.append(path)
        table.sizes.append(size)
    return LaneSource(served_from, tables, release, unreadable, revision)


def _parquet_columns(table: LaneTable) -> list[str]:
    import polars as pl

    return list(pl.scan_parquet(table.files[0]).collect_schema().names())


def lane_tables(lane: str, settings: Settings) -> tuple[LaneSource, list[dict[str, Any]]]:
    """What a caller can ask of a lane: each table with the key columns it carries."""
    source = lane_source(lane, settings)
    out = []
    for table in source.tables.values():
        columns = _parquet_columns(table) if table.kind == "parquet" else []
        keys = [c for c in KEY_COLUMNS if c in columns]
        if "rsid" not in columns and any(c in columns for c in (RS_COLUMN, *RSID_COLUMNS)):
            keys.insert(0, "rsid")
        # The listing offers what `lookup` answers. A `chrom` with no position beside it (V52, CPIC's `genes`) is
        # refused, so it is not listed; a position is listed with or without a `chrom` column (S44).
        if not any(c in columns for c in POSITION_COLUMNS):
            keys = [c for c in keys if c != "chrom"]
        elif "start" not in keys:
            keys.append("start")
        out.append({
            "table": table.name, "kind": table.kind, "files": len(table.files),
            "keys": keys if columns else ["gene"],
        })
    return source, sorted(out, key=lambda t: t["table"])


POSITION_NEEDS_BOTH = "a position key is chrom and start together"


def _chrom_forms(value: str) -> list[str]:
    bare = value.removeprefix("chr")
    return [bare, f"chr{bare}"]


def lookup(
    lane: str, table_name: str, keys: dict[str, list[Any]], settings: Settings
) -> LaneRows:
    """The rows of `lane`'s `table_name` matching every key given (a column → values filter, ANDed)."""
    if not keys or not any(keys.values()):
        raise LaneLookupError("lane_needs_keys", "a lane lookup needs at least one key; nothing enumerates")
    unknown = sorted(set(keys) - set(KEY_COLUMNS))
    if unknown:
        raise LaneLookupError("unknown_key", f"not a key column: {', '.join(unknown)}")
    if "chrom" in keys and "start" not in keys:
        raise LaneLookupError("position_needs_both", POSITION_NEEDS_BOTH)
    count = sum(len(v) for v in keys.values())
    if count > settings.lane_max_keys:
        raise LaneLookupError(
            "too_many_keys", f"{count} key values; this server answers at most {settings.lane_max_keys}"
        )
    source = lane_source(lane, settings)
    tables = source.tables
    table = tables.get(table_name)
    if table is None:
        raise LaneLookupError(
            "unknown_table", f"{lane} has no table {table_name!r} (it has {', '.join(sorted(tables))})",
            status=404,
        )
    if table.kind != "parquet":
        if "start" in keys and "chrom" not in keys:
            # These answer by gene and read no other key, so a `start` let through would be ignored in silence.
            raise LaneLookupError("position_needs_both", POSITION_NEEDS_BOTH)
        rows = _small_table_rows(table, keys)
        compares = {column: SMALL_TABLE_COMPARE for column in keys if column in ("gene", "symbol")}
    else:
        rows, compares = _parquet_rows(lane, table, keys, settings, remote=source.served_from != "local")
    truncated = len(rows) > settings.lane_max_rows
    return LaneRows(
        lane, table.name, source.served_from, rows[: settings.lane_max_rows], truncated,
        release=source.release, release_unreadable=source.release_unreadable, revision=source.revision,
        compares=compares,
    )


#: How the small JSON/CSV lanes (STRchive's catalogue, the ACMG list) compare a gene: upstream declares no
#: compare for them (`KEY_COMPARES` covers parquet tables), and this reader has always folded case.
SMALL_TABLE_COMPARE = "case-insensitively"
#: How a chrom key is compared: with or without the `chr` prefix, on every lane (ours since 0.25; a superset of
#: each lane's declared normalization, which reads a key into the one spelling that lane stores).
CHROM_COMPARE = "with or without the `chr` prefix"


@functools.cache
def _casefold_table() -> tuple[str, dict[str, str]]:
    """What `str.strip()` removes, and where polars' lower case is not Python's casefold, read off the installed
    polars and Python over every code point, so the two stay in step as either moves to a newer Unicode.

    Polars has no casefold, so its `to_lowercase` is mapped onto it. Where one lowered spelling comes from
    characters that casefold apart, no mapping can tell them apart and none is made: that happens only where
    Rust's Unicode is newer than Python's (Unicode 17 letters Python 3.14 does not assign), and upstream's own
    `gene_key` answers differently there from one Python to the next. Polars' bare `strip_chars` follows
    Rust's White_Space, which keeps U+001C..U+001F that `str.strip()` removes. Built once per process (~1 s)."""
    import polars as pl

    chars = [chr(i) for i in range(0x110000) if not 0xD800 <= i <= 0xDFFF]
    lowered = pl.Series(chars).str.to_lowercase().to_list()
    folds: dict[str, set[str]] = {}
    for char, low in zip(chars, lowered, strict=True):
        folds.setdefault(low, set()).add(char.casefold())
    table = {low: next(iter(f)) for low, f in folds.items() if len(f) == 1 and low not in f}
    return "".join(c for c in chars if c.isspace()), table


def _folded(expr: Any) -> Any:
    """`spelling.gene_key` (`strip().casefold()`) as a polars expression (upstream RM459: a lane reply says
    `by gene_key`, so it must be that compare on every symbol, not only the ASCII ones where lower case and
    casefold agree; `ß` folds to `ss`, `ς` to `σ`)."""
    whitespace, table = _casefold_table()
    return expr.str.strip_chars(whitespace).str.to_lowercase().str.replace_many(table)


def _key_clause(column: str, dtype: Any, compare: Any, values: list[Any]) -> tuple[Any, str]:
    """The filter for one non-position, non-chrom key column under upstream's declared compare (S36), and the
    compare in words. Keys are read by `compare.key` (folded, an rsID spelled as the snapshots spell it, a
    drug normalized); cells by the compare's own rule: folded, split on its separator, or whole and exact."""
    import polars as pl

    read = sorted({compare.key(v) for v in values})
    if isinstance(dtype, pl.List):
        member = _folded(pl.element().cast(pl.String)) if compare.fold else pl.element().cast(pl.String)
        return pl.col(column).list.eval(member.is_in(read)).list.any(), f"any list member, {compare.described}"
    cell = pl.col(column).cast(pl.String)
    if compare.separator is not None:
        member = _folded(pl.element()) if compare.fold else pl.element()
        clause = cell.str.split(compare.separator).list.eval(member.is_in(read)).list.any()
    elif compare.fold:
        clause = _folded(cell).is_in(read)
    else:
        clause = cell.is_in(read)
    return clause.fill_null(False), compare.described


def _reads_cells_itself(compare: Any) -> bool:
    """Whether upstream's compare reads a cell by a rule of its own class (0.45, RM692), which the flags `_key_clause`
    translates do not state: GTEx's gene without its version, an ontology id inside a list of structs."""
    from just_dna_enricher.key_compare import KeyCompare

    return type(compare) is not KeyCompare and not compare.cell_exact


def _declared_clause(frame: Any, column: str, dtype: Any, compare: Any, values: list[Any]) -> tuple[Any, str]:
    """The filter for a compare that reads cells itself: upstream's own `members`, asked of each distinct value once.

    Never translated here, so a compare it adds or changes needs nothing of ours. `frame` is already filtered by the
    request's other keys. Distinct, not row by row: 0.2 s against 9 s on the GWAS Catalog's 1.2 million associations."""
    import polars as pl

    asked = {compare.key(value) for value in values}
    listed = isinstance(dtype, pl.List)
    cells = pl.col(column).explode() if listed else pl.col(column)
    distinct = frame.select(cells.unique()).collect().to_series()
    matching = distinct.filter(pl.Series(
        [not asked.isdisjoint(compare.members([cell] if listed else cell)) for cell in distinct.to_list()], dtype=pl.Boolean
    )).implode()
    clause = (
        pl.col(column).list.eval(pl.element().is_in(matching)).list.any() if listed else pl.col(column).is_in(matching)
    )
    return clause.fill_null(False), compare.described


def _rs_numbers(values: list[Any]) -> list[int]:
    """The numbers of rsID keys, or a refusal naming the first that is not one: `int()` on it would be a 500."""
    numbers = []
    for value in values:
        read = _RSID_KEY.fullmatch(str(value).strip())
        if read is None:
            raise LaneLookupError("unknown_key", f"not an rsID: {str(value)[:40]!r}")
        numbers.append(int(read[1]))
    return numbers


def _parquet_rows(
    lane: str, table: LaneTable, keys: dict[str, list[Any]], settings: Settings, *, remote: bool
) -> tuple[list[dict], dict[str, str]]:
    import polars as pl
    from just_dna_enricher.key_compare import KeyCompare, lane_compare

    files = table.files
    if "chrom" in keys:
        wanted = {c.removeprefix("chr") for c in map(str, keys["chrom"])}
        by_chrom = [
            f for f in files
            if (m := _CHROM_IN_NAME.search(f.rsplit("/", 1)[-1].rsplit(".", 1)[0])) and m.group(1) in wanted
        ]
        files = by_chrom or files
    if remote and "chrom" not in keys:
        scanned = sum(size for path, size in zip(table.files, table.sizes, strict=True) if path in files)
        if scanned > settings.lane_remote_max_scan_bytes:
            raise LaneLookupError(
                "remote_needs_position",
                f"{table.name} is {scanned / 1e9:.1f} GB on the hub and this box does not hold it; a key "
                f"without a position cannot be bounded there. Give chrom and start (upstream RM431 asks for "
                f"an index by rsID).",
            )
    frame = pl.scan_parquet(files)
    columns = set(frame.collect_schema().names())
    if "start" in keys and "chrom" not in keys and "chrom" in columns:
        # Alone, `start` is a key only where the table has no `chrom` to pair it with: MITOMAP's mutation tables, whose
        # every row is chrMT by construction (S44). Read off the columns, never off a list of single-contig lanes.
        raise LaneLookupError("position_needs_both", POSITION_NEEDS_BOTH)
    if "start" in keys and "start" not in columns:
        position = next((c for c in POSITION_COLUMNS if c in columns), None)
        if position is not None:
            keys = {(position if k == "start" else k): v for k, v in keys.items()}
    by_number = "rsid" in keys and "rsid" not in columns and RS_COLUMN in columns
    rsid_column = "rsid" if "rsid" in columns else next((c for c in RSID_COLUMNS if c in columns), "rsid")
    missing = sorted(set(keys) - columns - ({"rsid"} if by_number or rsid_column in columns else set()))
    if missing:
        raise LaneLookupError("unknown_key", f"{table.name} has no column {', '.join(missing)}")
    condition = None
    compares: dict[str, str] = {}
    position = next((c for c in POSITION_COLUMNS if c in keys), None)
    if position is not None and "chrom" in keys and len(keys["chrom"]) == len(keys[position]) > 1:
        # Paired (0.32.1): `chrom[i]` with `start[i]`, never chrom IN (...) AND start IN (...), whose cross product
        # answered 22 rows for 13 positions (the compiler pm's probe, 2026-11-16). Only equal lengths pair, and a
        # pair is one of the cross product's cells, so a request can only lose rows it never asked for. Unequal
        # lengths keep the any-of-each meaning, so no v1 request that answered starts refusing.
        condition = pl.any_horizontal([
            pl.col("chrom").cast(pl.String).is_in(_chrom_forms(str(c))) & (pl.col(position) == int(s))
            for c, s in zip(keys["chrom"], keys[position], strict=True)
        ])
        compares.update({"chrom": CHROM_COMPARE, position: "exactly, paired with chrom"})
        keys = {k: v for k, v in keys.items() if k not in ("chrom", position)}
    schema = frame.collect_schema()
    own_rule: list[tuple[str, KeyCompare, list[Any]]] = []
    for column, values in keys.items():
        if column == "rsid" and by_number:
            declared = lane_compare(lane, table.name, RS_COLUMN)
            clause = pl.col(RS_COLUMN).is_in(_rs_numbers(values))
            compares[column] = declared.described if declared.rsid else RS_COMPARE
        elif column == "rsid" and rsid_column != "rsid":
            clause, compares[column] = _key_clause(
                rsid_column, schema[rsid_column], KeyCompare(rsid=True), list(values)
            )
        elif column == "chrom":
            forms = [v for c in values for v in _chrom_forms(str(c))]
            clause, compares[column] = pl.col(column).cast(pl.String).is_in(forms), CHROM_COMPARE
        elif column not in POSITION_COLUMNS and _reads_cells_itself(compare := lane_compare(lane, table.name, column)):
            own_rule.append((column, compare, list(values)))
            continue
        elif column == "gene_id" and schema[column] == pl.String and lane_compare(lane, table.name, column).exact:
            stable = [str(v).strip().split(".")[0].upper() for v in values]
            clause = pl.col(column).str.split(".").list.first().str.to_uppercase().is_in(stable).fill_null(False)
            compares[column] = GENE_ID_COMPARE
        elif column in POSITION_COLUMNS:
            clause, compares[column] = pl.col(column).is_in([int(v) for v in values]), "exactly"
        else:
            clause, compares[column] = _key_clause(
                column, schema[column], lane_compare(lane, table.name, column), list(values)
            )
        condition = clause if condition is None else condition & clause
    for column, compare, values in own_rule:  # last, so each is asked of the rows the other keys leave
        within = frame if condition is None else frame.filter(condition)
        clause, compares[column] = _declared_clause(within, column, schema[column], compare, values)
        condition = clause if condition is None else condition & clause
    result = frame.filter(condition).head(settings.lane_max_rows + 1).collect()
    return json.loads(result.write_json()), compares


def _small_table_rows(table: LaneTable, keys: dict[str, list[Any]]) -> list[dict]:
    """A JSON or CSV lane (STRchive's catalogue, the ACMG list): small, read whole, filtered by gene."""
    from huggingface_hub import HfFileSystem

    path = table.files[0]
    if path.startswith("hf://"):
        with HfFileSystem().open(path.removeprefix("hf://"), "rb") as handle:
            raw = handle.read()
    else:
        raw = Path(path).read_bytes()
    text = raw.decode("utf-8", errors="replace")
    if table.kind == "csv":
        records = list(csv.DictReader(io.StringIO(text)))
    else:
        loaded = json.loads(text)
        records = loaded if isinstance(loaded, list) else loaded.get("loci") or loaded.get("rows") or []
    wanted = {str(v).upper() for col in ("gene", "symbol") for v in keys.get(col, [])}
    if not wanted:
        raise LaneLookupError("unknown_key", f"{table.name} answers by gene only")
    return [
        r for r in records if isinstance(r, dict)
        and str(r.get("gene") or r.get("symbol") or r.get("gene_symbol") or "").upper() in wanted
    ]


#: The one lane and table upstream's range reader reads (0.39, format 0.12's RM489, our S168 / just-module-creator's
#: S37): `resolver.variants_in_region` over a local Ensembl snapshot. Every other lane stays keyed.
RANGE_LANE, RANGE_TABLE = "ensembl", "homo_sapiens"
#: Upstream's row order, in words, for the reply: the reader's own, never re-sorted here.
RANGE_ORDER = "by trimmed start, then id, then ALT, then ref; one row per nucleotide ALT in its trimmed spelling"


@dataclass
class LaneRange:
    """One window of the Ensembl lane, as upstream's reader returns it."""

    rows: list[dict]
    truncated: bool
    limit: int
    release: str | None
    release_unreadable: bool


def range_rows(lane: str, table: str, chrom: str, start: int, end: int, limit: int | None, settings: Settings) -> LaneRange:
    """The Ensembl lane's variants whose trimmed 1-based start lies in `[start, end]` on GRCh38 (0.39).

    **Bounded by rows, not by span**, as upstream bounds it: measured 2026-12-21 on october, a whole chromosome 1 at
    10,000 rows took 0.9 s and 460 MB of process, a 2.5 Mb window 1.3 s, so a span limit would refuse nothing a row
    limit does not already make cheap. `limit` defaults to and may not exceed `lane_max_rows`. **This box's copy
    only**: upstream's reader opens a local reference, so a box without the lane has no answer and says so, never a
    remote read. A range is an enumeration of the window, which the keyed routes never are; the pm placed it for
    this lane (0.30's requirement 2 bars it only where the lane's terms refuse or never established redistribution),
    and the refusal below reads that from upstream's `unpublished`, never from a list of ours.
    """
    from just_dna_enricher.resolver import EnsemblReferenceUnavailable, variants_in_region
    from just_dna_format.vrs import normalize_chrom

    found = cache_lanes().get(lane)
    if found is None:
        raise LaneLookupError("unknown_lane", f"no lane named {lane!r}", status=404)
    if lane != RANGE_LANE or table != RANGE_TABLE:
        raise LaneLookupError(
            "range_not_offered",
            f"a range is read from {RANGE_LANE}/{RANGE_TABLE} only (upstream's range reader); ask {lane}/{table} by keys",
            status=404,
        )
    if found.unpublished is not None:
        raise LaneLookupError("range_not_offered", f"{lane}'s snapshot is not redistributable: {found.unpublished}")
    cap = settings.lane_max_rows
    limit = cap if limit is None else limit
    if limit < 1 or limit > cap:
        raise LaneLookupError("limit_out_of_range", f"limit must be 1 to {cap} on this server (got {limit})")
    if start < 1 or end < start:
        raise LaneLookupError("bad_window", f"a window is 1-based and inclusive, start <= end (got {start}-{end})")
    contig = normalize_chrom(chrom)
    if not contig:
        raise LaneLookupError("bad_window", f"{chrom!r} is not a chromosome")
    where = lane_presence(settings).get(lane)
    if where is None:
        raise LaneLookupError(
            "lane_not_available", f"this box does not hold {lane}, and a range is read from a local copy only", status=404
        )
    try:
        window = variants_in_region(Path(where), contig, start, end, limit=limit)
    except EnsemblReferenceUnavailable as exc:
        # Its message can name the file it could not read: the log keeps it, the reply does not.
        logger.warning("range read on %s failed: %s", lane, exc)
        raise LaneLookupError("lane_unreadable", f"this box's {lane} snapshot could not be read", status=503) from exc
    release, unreadable = lane_release(found, Path(where))
    return LaneRange(
        rows=[dataclasses.asdict(row) for row in window.rows], truncated=window.truncated, limit=limit,
        release=release, release_unreadable=unreadable,
    )
