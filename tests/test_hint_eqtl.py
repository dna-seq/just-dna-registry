"""`GET /hint/eqtl` (0.45) over a small snapshot in GTEx's own shape, read by upstream's real reader, never a stub of it."""

import dataclasses
import json
from pathlib import Path

import polars as pl
import pytest
from fastapi.testclient import TestClient
from just_dna_enricher.gtex_eqtl import GTEX_EQTL_STATES, GtexEqtlAnswer, GtexEqtlEffect
from sdk_transport import sdk_transport
from test_preflight_api import _app, no_network, pinned_environment  # noqa: F401 — two autouse fixtures
from typer.testing import CliRunner

from just_dna_registry import client_cli
from just_dna_registry.client import RegistryClient, RegistryError
from just_dna_registry.models.api import EqtlEffectEntry, EqtlHintReport
from just_dna_registry.services import hints
from just_dna_registry.services.lane_readers import lane_readers, proxy_lanes

#: On chromosome 1: one variant with an eQTL, one tested with none, and one gene far from both.
_EQTL = {"chrom": "1", "start": 1_000_000, "ref": "A", "alt": "G"}
_NULL = {"chrom": "1", "start": 1_000_500, "ref": "C", "alt": "T"}


def _snapshot(root: Path, *, recorded_extra: int = 0) -> Path:
    data = root / "data"
    data.mkdir(parents=True)
    tables = {
        "significant.parquet": pl.DataFrame({
            **{k: [v] for k, v in _EQTL.items()}, "gene_id": ["ENSG00000000001.4"], "gene_symbol": ["NEAR"], "tissue": ["Liver"],
            "slope": [-0.5], "slope_se": [0.1], "pval_nominal": [1e-9],
        }),
        "tested_genes.parquet": pl.DataFrame({
            "gene_id": ["ENSG00000000001.4", "ENSG00000000001.4", "ENSG00000000002.1"], "tissue": ["Liver", "Lung", "Liver"],
            "chrom": ["1"] * 3, "tss": [1_000_100, 1_000_100, 90_000_000],
        }),
        "tested_variants.parquet": pl.DataFrame([_EQTL, _NULL]),
    }
    for name, frame in tables.items():
        frame.write_parquet(data / name)
    (root / "LICENSE.txt").write_text("notice")
    (root / "release.json").write_text(json.dumps({
        "dataset": "gtex_v8", "genome_build": "GRCh38",
        "row_counts": {name: frame.height + recorded_extra for name, frame in tables.items()},
    }))
    return root


@pytest.fixture
def held(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    lane = _snapshot(tmp_path / "eqtl-lane")
    monkeypatch.setattr(hints, "lane_presence", lambda settings: {"gtex_eqtl": lane})
    return _app(tmp_path)


def _ask(client: TestClient, **query) -> dict:
    answer = client.get("/api/v1/hint/eqtl", params=query)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_the_three_states_are_told_apart(held: TestClient) -> None:
    found = _ask(held, **_EQTL)
    assert (found["state"], found["tested_pairs"], found["effect_allele"]) == ("significant", 2, "G")
    assert [(p["gene_symbol"], p["tissue"], p["slope"]) for p in found["significant"]] == [("NEAR", "Liver", -0.5)]
    assert found["release"] == "gtex_v8" and found["licence"]
    assert found["cost"]["charged"] == {} and found["cost"]["served_from"] == ["gtex_eqtl"]
    null, never = _ask(held, **_NULL), _ask(held, **{**_NULL, "start": 1_000_501})
    assert (null["state"], null["tested_pairs"], null["significant"]) == ("tested_null", 2, [])
    assert (never["state"], never["tested_pairs"], never["effect_allele"]) == ("untested", 0, None)
    assert {found["state"], null["state"], never["state"]} == set(GTEX_EQTL_STATES)


def test_the_scope_narrows_what_was_tested(held: TestClient) -> None:
    assert _ask(held, **_EQTL, tissue="lung")["state"] == "tested_null"
    assert _ask(held, **_EQTL, gene_id="ENSG00000000001")["state"] == "significant"
    assert _ask(held, **_EQTL, gene_id="ENSG00000000002.1")["state"] == "untested"


def test_a_swapped_spelling_keeps_gtexs_slope_and_names_its_allele(held: TestClient) -> None:
    found = _ask(held, **{**_EQTL, "ref": "G", "alt": "A"})
    assert (found["ref"], found["alt"], found["effect_allele"]) == ("G", "A", "G")
    assert found["significant"][0]["slope"] == -0.5


@pytest.mark.parametrize("bad", [{"alt": "<DEL>"}, {"chrom": "77"}, {"tissue": "Elbow"}, {"gene_id": "NEAR"}])
def test_what_gtex_cannot_be_asked_is_a_422(held: TestClient, bad: dict) -> None:
    answer = held.get("/api/v1/hint/eqtl", params={**_EQTL, **bad})
    assert answer.status_code == 422 and answer.json()["detail"]["error"] == "bad_query"


def test_a_lane_not_read_is_never_untested_and_names_no_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _app(tmp_path)
    monkeypatch.setattr(hints, "lane_presence", lambda settings: {})
    absent = client.get("/api/v1/hint/eqtl", params=_NULL)
    assert (absent.status_code, absent.json()["detail"]["error"]) == (503, "snapshot_unavailable")
    # A file that lost rows still opens, so only the recorded counts tell it from a whole one.
    short = _snapshot(tmp_path / "short-lane", recorded_extra=1)
    monkeypatch.setattr(hints, "lane_presence", lambda settings: {"gtex_eqtl": short})
    unread = client.get("/api/v1/hint/eqtl", params=_NULL)
    assert (unread.status_code, unread.json()["detail"]["error"]) == (503, "lane_unreadable")
    assert "gtex_eqtl" in unread.text and str(tmp_path) not in unread.text


def test_a_refusal_gives_the_request_back(held: TestClient) -> None:
    limiter = held.app.state.rate_limiter
    taken: list[str] = []
    given: list[str] = []
    take, refund = limiter.take, limiter.refund
    limiter.take = lambda *a, **k: (taken.append("x"), take(*a, **k))[1]
    limiter.refund = lambda *a, **k: (given.append("x"), refund(*a, **k))[1]
    held.get("/api/v1/hint/eqtl", params={**_EQTL, "tissue": "Elbow"})
    assert len(taken) == len(given) == 1
    _ask(held, **_EQTL)
    assert (len(taken), len(given)) == (2, 1)


def test_the_report_carries_every_field_upstream_answers() -> None:
    answered = {f.name for f in dataclasses.fields(GtexEqtlAnswer)}
    assert len(answered) >= 10 and answered <= set(EqtlHintReport.model_fields)
    assert {f.name for f in dataclasses.fields(GtexEqtlEffect)} == set(EqtlEffectEntry.model_fields)


def test_the_lane_names_its_reader_and_the_proxy_provisions_it() -> None:
    assert "proxy: hints" in lane_readers()["gtex_eqtl"] and "gtex_eqtl" in proxy_lanes()


def test_the_sdk_and_the_command_say_it(held: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = RegistryClient("http://testserver", transport=sdk_transport(held))
    report = sdk.hint_eqtl(**{**_EQTL, "ref": "G", "alt": "A"})
    assert isinstance(report, EqtlHintReport) and report.state == "significant"
    with pytest.raises(RegistryError):
        sdk.hint_eqtl(**_EQTL, tissue="Elbow")
    monkeypatch.setattr(client_cli, "_client", lambda *a, **k: sdk)
    said = CliRunner().invoke(client_cli.app, [
        "hint", "eqtl", "--chrom", "1", "--start", "1000000", "--ref", "G", "--alt", "A",
    ])
    assert said.exit_code == 0, said.output
    for part in ("significant", "2 (gene, tissue) pair(s) tested, 1 significant", "per copy of G", "GTEx's ALT is your REF", "NEAR"):
        assert part in said.output, said.output
