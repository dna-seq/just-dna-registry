"""The row limit on a bound score's fetch (0.39, format 0.12's RM542; `services/pgs_limit.py`).

Driven through upstream's real download path with the network stubbed at `_download`, the one method that reads the
wire, so the record lookup, the staging and upstream's own error type are the shipped code."""

import gzip
from pathlib import Path

import pytest

from just_dna_registry.services import enrich as enrich_service

pgs = pytest.importorskip("just_dna_enricher.pgs")

from just_dna_registry.services.pgs_limit import BoundedPgsCatalogClient, scoring_file_rows  # noqa: E402


def _record(stated: int | None) -> dict:
    return {
        "id": "PGS000001",
        "variants_number": stated,
        "ftp_harmonized_scoring_files": {"GRCh38": {"positions": "https://example.org/PGS000001_hmPOS_GRCh38.txt.gz"}},
    }


def _write(part: Path, rows: int) -> None:
    lines = ["#pgs_id=PGS000001", "#genome_build=GRCh38", "rsID\teffect_allele\teffect_weight"]
    lines += [f"rs{i}\tA\t0.1" for i in range(rows)]
    with gzip.open(part, "wt", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> tuple[BoundedPgsCatalogClient, dict]:
    state: dict = {"record": _record(None), "rows": 0, "downloads": 0, "lookups": 0}

    def score(self, pgs_id: str) -> dict:
        state["lookups"] += 1
        return state["record"]

    def download(self, url: str, part: Path) -> None:
        state["downloads"] += 1
        _write(part, state["rows"])

    monkeypatch.setattr(pgs.PgsCatalogClient, "score", score)
    monkeypatch.setattr(pgs.PgsCatalogClient, "_download", download)
    return BoundedPgsCatalogClient(max_rows=5), state


def test_a_score_stated_over_the_limit_is_refused_before_any_download(client, tmp_path: Path) -> None:
    bounded, state = client
    state["record"] = _record(6)
    with pytest.raises(pgs.PgsCatalogError, match="REGISTRY_PGS_MAX_ROWS") as caught:
        bounded.download_scoring_file("PGS000001", "GRCh38", tmp_path / "terms.gz")
    assert state["downloads"] == 0
    assert "states 6 variants" in str(caught.value) and str(tmp_path) not in str(caught.value)


def test_a_record_that_undercounts_is_refused_by_the_file_and_leaves_nothing(client, tmp_path: Path) -> None:
    """PGS000028's shape: the record states fewer terms than its file holds."""
    bounded, state = client
    state["record"], state["rows"] = _record(2), 6
    target = tmp_path / "terms.gz"
    with pytest.raises(pgs.PgsCatalogError, match="holds 6 terms"):
        bounded.download_scoring_file("PGS000001", "GRCh38", target)
    assert state["downloads"] == 1 and not target.exists()


def test_a_score_within_the_limit_downloads_and_reads_its_record_once(client, tmp_path: Path) -> None:
    bounded, state = client
    state["record"], state["rows"] = _record(5), 5
    target = tmp_path / "terms.gz"
    bounded.download_scoring_file("PGS000001", "GRCh38", target)
    assert scoring_file_rows(target) == 5  # the anchor: the count reads the rows written, not 0
    assert state["lookups"] == 1, "the limit's read and upstream's read are one request"


def test_the_limit_is_the_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    from just_dna_registry.config import Settings

    made = enrich_service.pgs_catalog_client(Settings(pgs_max_rows=42))
    try:
        assert isinstance(made, BoundedPgsCatalogClient) and made.max_rows == 42
        assert Settings().pgs_max_rows == 1_000_000
    finally:
        made.close()
