"""A PGS Catalog client that refuses a scoring file larger than this registry will parse (0.39, format 0.12).

Format 0.12 (upstream RM542) lets a module bind a published polygenic score, and an online `enrich()` fetches the
score's harmonized terms into `catalog_score_terms.csv`. Upstream puts no size limit on that fetch before its RM574,
and a score can hold millions of terms: PGS000013 has 6,630,150, and parsing 200,000 took 420 MB and 29 s (the
correspondence seat's measurement), so about 14 GB for that one. This client is how the limit is ours until then.

Two refusals, both upstream's own `PgsCatalogError`, which `catalog_terms.prepare_catalog_terms` catches: the score
stays unverifiable with this reason in its report, and the terms the spec already carries are kept.

* **Before any download**, when the score record states more variants than the limit (`variants_number`).
* **After the download and before any parse**, counted in the file, because a record can state fewer terms than its
  file holds (PGS000028). The count streams the compressed file, so it costs the download and no memory.

Imported only from `services/enrich.py`'s functions, like the enricher itself: a client install has no enricher.
"""

import gzip
from pathlib import Path
from typing import Any

from just_dna_enricher.pgs import PgsCatalogClient, PgsCatalogError

SETTING = "REGISTRY_PGS_MAX_ROWS"


class BoundedPgsCatalogClient(PgsCatalogClient):
    """`PgsCatalogClient` with a row limit on `download_scoring_file`. The score record is memoized per client,
    because the limit reads it and upstream's download reads it again; a client lives for one run."""

    def __init__(self, *, max_rows: int, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.max_rows = max_rows
        self._records: dict[str, dict] = {}

    def score(self, pgs_id: str) -> dict:
        if pgs_id not in self._records:
            self._records[pgs_id] = super().score(pgs_id)
        return self._records[pgs_id]

    def download_scoring_file(self, pgs_id: str, build: str, target: Path) -> None:
        stated = self.score(pgs_id).get("variants_number")
        if isinstance(stated, int) and stated > self.max_rows:
            raise PgsCatalogError(_over(pgs_id, f"states {stated:,} variants", self.max_rows))
        super().download_scoring_file(pgs_id, build, target)
        counted = scoring_file_rows(target)
        if counted > self.max_rows:
            target.unlink(missing_ok=True)
            raise PgsCatalogError(_over(pgs_id, f"holds {counted:,} terms", self.max_rows))


def scoring_file_rows(path: Path) -> int:
    """The data rows of a gzipped PGS Catalog scoring file: every line but its `#` header and its column line."""
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        lines = sum(1 for line in stream if line.strip() and not line.startswith("#"))
    return max(lines - 1, 0)


def _over(pgs_id: str, what: str, limit: int) -> str:
    return (
        f"{pgs_id} {what}, over this registry's limit of {limit:,} ({SETTING}); not fetched here, so the score "
        f"stays unverifiable: run the enricher on your own machine to fill catalog_score_terms.csv"
    )
