"""`/check`'s legs over one authority (0.40, integration ledger V19 and V50): STRchive's repeat bands, the drug labels,
AlphaGenome's scores and LitVar's coverage. The checks are upstream's and run for real over this box's snapshots; what
is under test is that the answer, its denominator and the reason for a silence all reach the report."""

import importlib.util
import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from just_dna_enricher import litvar
from just_dna_enricher.net import PacingGate

from just_dna_registry.config import Settings
from just_dna_registry.models.api import EnrichmentReport
from just_dna_registry.services import hints, lane_checks
from just_dna_registry.services.lane_checks import LaneLegs, run_lane_legs
from just_dna_registry.services.lane_readers import lane_readers
from just_dna_registry.services.publish import PublishError

_CACHE = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache")
_HTT = "gene,repeat_unit,measure_min,measure_max,phenotype,conclusion\n"
_ALL = LaneLegs(repeat_bands=True, drug_labels=True, variant_impact=True, litvar=True)


def _needs(lane: str) -> pytest.MarkDecorator:
    return pytest.mark.skipif(not (_CACHE / lane).is_dir(), reason=f"needs this machine's {lane} snapshot")


def _run(tmp_path: Path, legs: LaneLegs, files: dict[str, str], *, use: str = "non_commercial", offline: bool = True,
         **settings: object) -> EnrichmentReport:
    spec = tmp_path / "spec"
    spec.mkdir(exist_ok=True)
    for name, text in files.items():
        (spec / name).write_text(text)
    before = {path.name for path in spec.iterdir()}
    report = EnrichmentReport()
    run_lane_legs(legs, report, spec, Settings(db_path=tmp_path / "r.db", **settings), offline=offline,
                  declared_use=use)
    # A dry run attests nothing: upstream's commands write `verification.json` beside the spec.
    assert {path.name for path in spec.iterdir()} == before
    return report


def test_a_leg_nobody_asked_for_is_absent_and_the_lanes_name_their_reader(tmp_path: Path) -> None:
    report = _run(tmp_path, LaneLegs(), {})
    assert (report.repeat_bands, report.drug_labels, report.variant_impact, report.litvar) == (None,) * 4
    for lane in ("strchive", "drug_labels", "alphagenome_avi"):
        assert "check: agreement" in lane_readers()[lane]


@_needs("strchive")
def test_repeat_bands_are_compared_with_the_catalogue(tmp_path: Path) -> None:
    """HTT's expanded band starts at 36 in STRchive. A module drawing it at 41 differs; one that agrees says so with
    the same denominator, so no difference is not the silence of a check that never ran."""
    catalogue = _CACHE / "strchive" / "STRchive-loci.json"
    moved = _HTT + "HTT,CAG,6,26,normal,n\nHTT,CAG,27,40,intermediate,i\nHTT,CAG,41,,expanded,e\n"
    leg = _run(tmp_path, LaneLegs(repeat_bands=True), {"repeat_alleles.csv": moved},
               strchive_catalogue=catalogue).repeat_bands
    assert leg.compared == 1 and leg.release and any("41" in finding for finding in leg.findings), leg
    agreed = moved.replace("27,40", "27,35").replace("41,", "36,")
    same = _run(tmp_path, LaneLegs(repeat_bands=True), {"repeat_alleles.csv": agreed},
                strchive_catalogue=catalogue).repeat_bands
    assert same.compared == 1 and not any("divides the axis" in finding for finding in same.findings), same


@_needs("drug_labels")
def test_drug_labels_are_compared_and_the_terms_are_the_callers(tmp_path: Path) -> None:
    spec = {"diplotypes.csv": "gene,haplotype_a,haplotype_b,conclusion,drug\nCYP2C19,*2,*2,poor,clopidogrel\n"}
    lane = {"drug_labels_cache": _CACHE / "drug_labels"}
    legs = LaneLegs(drug_labels=True)
    leg = _run(tmp_path, legs, spec, **lane).drug_labels
    assert leg.compared >= 1 and leg.release and leg.not_checked is None, leg

    undeclared = _run(tmp_path, legs, spec, use="unstated", **lane).drug_labels
    assert undeclared.not_checked == "not_permitted" and undeclared.compared == 0 and undeclared.warnings
    with pytest.raises(PublishError) as refused:
        _run(tmp_path, legs, spec, use="commercial", **lane)
    assert refused.value.detail == "license_refused"


@_needs("alphagenome_avi")
def test_variant_impact_counts_what_the_snapshot_scores_and_names_what_it_lacks(tmp_path: Path) -> None:
    spec = {"variants.csv": "chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
                            "Y,10001,C,A,A/C,0.1,risk,x,G,c\nY,1,A,T,A/T,0.1,risk,x,G,c\n"}
    leg = _run(tmp_path, LaneLegs(variant_impact=True), spec).variant_impact
    assert leg.compared == 1 and leg.release, leg
    assert len(leg.withheld) == 1 and leg.withheld[0].endswith("absent_from_snapshot")


def _straddler() -> tuple[str, dict[str, str], float]:
    """A real variant whose stored score is an interval, the spec naming it, and a threshold inside the interval."""
    import polars as pl

    lane = _CACHE / "alphagenome_avi"
    wide = pl.read_parquet(lane / "avi_knots.parquet").filter(pl.col("phred_hi") - pl.col("phred_lo") > 0.0001)
    # `alt0` is the first base other than the reference.
    row = (
        pl.scan_parquet(lane / "data" / "alphagenome_avi-chrY.parquet").head(2_000_000)
        .join(wide.lazy(), left_on="alt0", right_on="raw_score_e5").head(1).collect().to_dicts()[0]
    )
    alt = next(base for base in "ACGT" if base != row["ref"])
    spec = {"variants.csv": "chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
                            f"Y,{row['pos']},{row['ref']},{alt},{'/'.join(sorted((row['ref'], alt)))},0.1,risk,x,G,c\n"}
    return f"Y:{row['pos']} {row['ref']}>{alt}", spec, (row["phred_lo"] + row["phred_hi"]) / 2


@_needs("alphagenome_avi")
def test_a_score_too_close_to_the_threshold_is_named_never_decided(tmp_path: Path) -> None:
    """The snapshot holds a PHRED as an interval. A threshold inside one leaves the variant undecided on a server whose
    operator has not opened the Atlas, and the answer says that is why nobody asked."""
    variant, spec, inside = _straddler()
    leg = _run(tmp_path, LaneLegs(variant_impact=True, impact_threshold=inside, caller_use="non_commercial"), spec,
               offline=False).variant_impact
    assert leg.withheld == [f"{variant}: offline"] and leg.withheld_count == 1, leg
    (side,) = leg.sides
    assert (side.variant, side.side, side.tier, side.phred) == (variant, "straddles", "snapshot", None)
    assert side.phred_lo <= inside <= side.phred_hi and leg.side_counts == {"straddles": 1}
    assert any("REGISTRY_PROXY_ALPHAGENOME" in warning for warning in leg.warnings)
    away = _run(tmp_path, LaneLegs(variant_impact=True, impact_threshold=inside + 5), spec).variant_impact
    assert away.side_counts == {"below": 1} and away.withheld_count == 0


@_needs("alphagenome_avi")
def test_the_atlas_decides_a_straddling_score_only_under_the_callers_own_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where the operator opened the leg, a live check asks for the exact score. The declaration must be the caller's: a
    deployment that declares `non_commercial` for itself says nothing about who reads this answer."""
    from just_dna_enricher.alphagenome_check import AVI_SCORER

    variant, spec, inside = _straddler()
    asked: list[tuple] = []

    class Atlas:
        def score_variant(self, *site: object, scorers: tuple[str, ...]) -> tuple[object, ...]:
            asked.append(site)
            return (SimpleNamespace(scorer=AVI_SCORER, phred=inside + 0.00001),)

    monkeypatch.setattr(lane_checks, "leg_closed_because", lambda settings, upstream: None)
    monkeypatch.setattr(lane_checks, "_atlas_client", Atlas)
    legs = LaneLegs(variant_impact=True, impact_threshold=inside)

    undeclared = _run(tmp_path, legs, spec, offline=False, declared_use="non_commercial").variant_impact
    assert asked == [] and undeclared.withheld == [f"{variant}: not_permitted"], undeclared
    with pytest.raises(PublishError) as refused:
        _run(tmp_path, replace(legs, caller_use="commercial"), spec, offline=False)
    assert refused.value.detail == "license_refused" and asked == []

    mine = replace(legs, caller_use="non_commercial")
    assert _run(tmp_path, mine, spec, offline=True).variant_impact.side_counts == {"straddles": 1} and asked == []
    (side,) = _run(tmp_path, mine, spec, offline=False).variant_impact.sides
    assert (side.side, side.tier, side.phred) == ("above", "atlas", inside + 0.00001) and len(asked) == 1

    monkeypatch.setattr(lane_checks, "ATLAS_MAX_ALLELES", 0)
    over = _run(tmp_path, mine, spec, offline=False).variant_impact
    assert over.side_counts == {"straddles": 1} and len(asked) == 1, "over the cap asks nothing and keeps the snapshot's answer"
    assert any("could not complete" in warning for warning in over.warnings)


@_needs("alphagenome_avi")
@pytest.mark.skipif(importlib.util.find_spec("grpc") is None, reason="needs the `atlas` extra (grpc)")
@pytest.mark.parametrize(("key", "says", "unreachable"), [("", "no ALPHAGENOME_API_KEY", []), ("k", "could not be reached", ["alphagenome"])])
def test_an_atlas_with_no_client_says_whose_remedy_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, says: str, unreachable: list[str]
) -> None:
    from just_dna_enricher import atlas_client

    variant, spec, inside = _straddler()
    monkeypatch.setattr(lane_checks, "leg_closed_because", lambda settings, upstream: None)
    monkeypatch.setenv("ALPHAGENOME_API_KEY", key)

    def down(*_: object, **__: object) -> None:
        raise atlas_client.AtlasError("no answer")

    monkeypatch.setattr(atlas_client, "connect", down)
    legs = LaneLegs(variant_impact=True, impact_threshold=inside, caller_use="non_commercial")
    leg = _run(tmp_path, legs, spec, offline=False).variant_impact
    assert leg.side_counts == {"straddles": 1} and leg.withheld_count == 1 and leg.withheld[0].startswith(variant), leg
    assert sum(says in warning for warning in leg.warnings) == 1 and leg.unreachable == unreachable, leg


def test_litvar_asks_nothing_past_its_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A `/check` holds the one enrichment permit, so a module over the limit is told, never half asked."""
    asked = _litvar(monkeypatch, httpx.Response(200, json=[]))
    rows = "".join(f"rs{n},A/T,0.1,risk,x,HBB,c\n" for n in range(1, lane_checks.LITVAR_MAX_LOCI + 2))
    leg = _run(tmp_path, LaneLegs(litvar=True),
               {"variants.csv": "rsid,genotype,weight,state,conclusion,gene,category\n" + rows}, offline=False).litvar
    assert asked == [] and leg.loci == [] and "nothing was asked" in leg.warnings[0], leg


def test_a_lane_that_cannot_be_read_says_so_without_its_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Never clean, and never a path: `compared` is 0 and the reason stands beside it."""
    hidden = tmp_path / "hidden"
    monkeypatch.setenv("JUST_DNA_ALPHAGENOME_AVI_CACHE", str(hidden))
    spec = {
        "repeat_alleles.csv": _HTT + "HTT,CAG,6,26,normal,n\n",
        "diplotypes.csv": "gene,haplotype_a,haplotype_b,conclusion,drug\nCYP2C19,*2,*2,poor,clopidogrel\n",
        "variants.csv": "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
                        "rs334,11,5227002,T,A,A/T,0.1,risk,x,HBB,c\n",
    }
    report = _run(tmp_path, _ALL, spec, strchive_catalogue=hidden / "loci.json", drug_labels_cache=hidden)
    for leg in (report.repeat_bands, report.drug_labels, report.variant_impact):
        assert leg.compared == 0 and leg.findings == [] and leg.warnings, leg
    assert report.litvar.skipped_offline and [locus.tier for locus in report.litvar.loci] == ["unchecked"]
    assert str(tmp_path) not in report.model_dump_json()


def _litvar(monkeypatch: pytest.MonkeyPatch, answer: httpx.Response) -> list[str]:
    asked: list[str] = []

    def reply(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        return answer

    client = litvar.LitvarClient(client=httpx.Client(transport=httpx.MockTransport(reply)), gate=PacingGate(0))
    monkeypatch.setattr(lane_checks, "litvar_client", lambda: client)
    return asked


def test_litvar_tells_no_papers_from_a_closed_route(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real client over a stubbed transport: an empty index is an answer, and a 410 is no answer at all."""
    spec = {"variants.csv": "rsid,genotype,weight,state,conclusion,gene,category\nrs334,A/T,0.1,risk,x,HBB,c\n"}
    asked = _litvar(monkeypatch, httpx.Response(200, json=[]))
    held = _run(tmp_path, LaneLegs(litvar=True), spec, offline=False).litvar
    assert asked and [locus.tier for locus in held.loci] == ["absent"], held
    assert held.unreachable == [] and held.retired == [] and not held.skipped_offline

    _litvar(monkeypatch, httpx.Response(410))
    gone = _run(tmp_path, LaneLegs(litvar=True), spec, offline=False).litvar
    assert [locus.tier for locus in gone.loci] == ["unchecked"] and gone.retired == ["litvar"], gone
    assert gone.unreachable == []


def test_the_gene_hint_counts_every_node_and_lists_allele_nodes_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """LitVar answers this route in Python `repr()` lines, read by upstream's own parser."""
    lines = "\n".join(str(node) for node in (
        {"_id": "litvar@#1#p.A1B", "name": "p.A1B", "pmids_count": 9},
        {"_id": "litvar@rs1800562##", "rsid": "rs1800562", "pmids_count": 5},
        {"_id": "litvar@CA1#rs1800562##", "rsid": "rs1800562", "clingen_id": "CA1", "pmids_count": 2},
    ))
    _litvar(monkeypatch, httpx.Response(200, text=lines))
    answer = hints.run_litvar_gene(gene="HFE", limit=2)
    assert answer.payload["total"] == 3 and sum(answer.payload["tiers"].values()) == 3
    assert [node["tier"] for node in answer.payload["nodes"]] == ["clingen", "rsid"]
    assert answer.charges == {"ncbi": 1}
