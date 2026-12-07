"""A lane reply that says it compares genes `by gene_key` compares them by upstream's `spelling.gene_key`.

Upstream's RM459 reads the `compares` field of a lane reply and trusts a stated `by gene_key`; through 0.36.1 the
cell side lowercased instead of casefolding, which agrees only on ASCII (`ß`, final `ς`, ligatures, and the
C0 separators `str.strip()` removes all differed).
"""

import unicodedata

import polars as pl
from just_dna_format.spelling import gene_key

from just_dna_registry.services.lanes import _folded


def _fold(values: list[str]) -> list[str]:
    return pl.DataFrame({"g": values}).select(_folded(pl.col("g"))).to_series().to_list()


def test_a_folded_cell_is_gene_key_on_every_code_point_this_python_assigns() -> None:
    chars = [
        chr(i) for i in range(0x110000)
        if not 0xD800 <= i <= 0xDFFF and unicodedata.category(chr(i)) != "Cn"
    ]
    assert len(chars) > 250_000  # the whole assigned repertoire, not an emptied range
    folded = _fold(chars)
    assert [c for c, f in zip(chars, folded, strict=True) if f != gene_key(c)] == []


def test_a_folded_cell_is_gene_key_on_whole_symbols() -> None:
    symbols = [
        "  Cyp2c19 ", "CYP2C19", "STRAßE", "ΟΔΟΣ", "ΣΑΣ ΣΑΣ", "\x1cBRCA1\x1f", "ﬁbrillin", "İSTANBUL",
        "ǅ", "HLA-DRB1", "",
    ]
    assert _fold(symbols) == [gene_key(s) for s in symbols]


def test_the_only_code_points_left_apart_are_ones_this_python_does_not_assign() -> None:
    """Where Rust's Unicode is newer than Python's, polars lowers a letter Python does not know; upstream's
    `gene_key` itself answers differently there under the next Python. Anything assigned is held above."""
    chars = [chr(i) for i in range(0x110000) if not 0xD800 <= i <= 0xDFFF]
    folded = _fold(chars)
    apart = {c for c, f in zip(chars, folded, strict=True) if f != gene_key(c)}
    assert {unicodedata.category(c) for c in apart} <= {"Cn"}
