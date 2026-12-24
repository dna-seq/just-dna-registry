"""A real `gwas_catalog` lane from upstream's own slice of one release, built by upstream's own builder (0.44, RM607).

Ten associations and eight genomic contexts of the 2026-11-19 release, cut by upstream (`assets/gwas_catalog_slice`).
Read from the format checkout, so a run without one skips."""

import json
from pathlib import Path

import pytest
from format_checkout import FORMAT_CHECKOUT

SLICE = FORMAT_CHECKOUT / "assets" / "gwas_catalog_slice"
#: Inside HFE by Ensembl's mapping, with several associations; and the gene.
RSID, GENE = "rs1800562", "HFE"

needs_slice = pytest.mark.skipif(not SLICE.is_dir(), reason="needs a just-dna-format checkout with the GWAS Catalog slice")


def build_lane(root: Path, also_inside: tuple[str, ...] = ()) -> Path:
    """`also_inside` places further rsIDs of the slice inside `GENE`: a constructed context, where the slice has one."""
    import polars as pl
    from just_dna_enricher.gwas_catalog_build import build_snapshot

    release = root / "2026" / "11" / "19"
    parquet = release / "experimental" / "parquet"
    parquet.mkdir(parents=True)
    for source, name in (("parquet_associations", "associations"), ("genomic-contexts", "genomic-contexts")):
        rows = json.loads((SLICE / f"{source}.json").read_text())
        if name == "genomic-contexts":
            rows += [{**row, "rs_id": rsid} for rsid in also_inside for row in rows if row["rs_id"] == RSID]
        pl.DataFrame(rows, infer_schema_length=None).write_parquet(parquet / f"{name}.parquet")
    (release / "gwas-catalog-ancestry.tsv").write_bytes((SLICE / "gwas-catalog-ancestry.tsv").read_bytes())
    lane = root / "lane"
    build_snapshot(lane, source=release)
    return lane
