"""A human-only pass asked of a module about another organism (0.44 item 4, upstream's RM667).

Two answers, and which one depends on who asked. A pass the caller named is `422 species_mismatch`, before a live leg is
charged or a permit taken. `enrich`, which every run makes, declines its human sources and says so: never a refusal, and
never a set of empty lists that read as a clean check."""

import inspect
import io
import json
import re
import tarfile

import pytest
from just_dna_enricher import pass_species
from just_dna_enricher.pass_species import PASS_SPECIES
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _VARIANTS,
    _YAML,
    _app,
    _parts,
    no_network,
    pinned_environment,
)

from just_dna_registry.api.routers import drafts as drafts_router
from just_dna_registry.api.routers import publish as publish_router
from just_dna_registry.services import drafting, enrich, lane_checks
from just_dna_registry.services.lane_checks import LaneLegs
from just_dna_registry.services.passes import SERVED_PASSES
from just_dna_registry.services.publish import PublishError
from just_dna_registry.services.species_gate import (
    CHECK_PASSES,
    DRAFTERS,
    derived_passes,
    enrich_declines,
    refuse_other_species,
)

DOG = 9615
_DOG_YAML = _YAML.replace("genome_build: GRCh38", f"genome_build: ROS_Cfam_1.0\nspecies: {DOG}\nspecies_name: Canis lupus familiaris")
_MODULE = "/api/v1/modules/just-dna-seq/coronary"
_HUMAN_ONLY = [name for name in CHECK_PASSES if name != "literature"]


def _post(client, url: str, yaml: str = _DOG_YAML, **params):
    return client.post(url, params=params, files=_parts(yaml=yaml), headers=_AUTH)


def _human_only(functions: tuple[str, ...]) -> bool:
    return all(PASS_SPECIES[f].taxa is not None for f in functions)


# ── which of upstream's passes each option runs ────────────────────────────────


def test_every_optional_check_is_mapped_to_the_upstream_functions_it_calls() -> None:
    """The map is ours, so it is held to the source: the functions named there are the gated ones the code calls."""
    options = set(inspect.signature(enrich.dry_run).parameters) & {
        "frequencies", "literature", "identifiers", "acmg", "pgx"
    } | {f for f in LaneLegs.__dataclass_fields__ if f not in ("impact_threshold", "caller_use")}
    assert len(options) >= 9 and options == set(CHECK_PASSES)
    called = {
        name for name in PASS_SPECIES
        if re.search(rf"\b{name}\(", inspect.getsource(enrich) + inspect.getsource(lane_checks))
    } - {"enrich"}
    assert {f for functions in CHECK_PASSES.values() for f in functions} == called


def test_every_draft_source_is_mapped_to_the_drafter_it_runs() -> None:
    assert set(DRAFTERS) == set(drafting.DRAFT_SOURCES)
    for source, functions in DRAFTERS.items():
        body = inspect.getsource(drafting.DRAFT_SOURCES[source].run)
        assert {name for name in PASS_SPECIES if re.search(rf"\b{name}\(", body)} == set(functions), source


def test_every_served_pass_is_one_upstream_gates() -> None:
    """A command upstream renames would map to nothing and be asked about nothing."""
    assert SERVED_PASSES
    assert all(derived_passes(SERVED_PASSES).values())


# ── what the caller named is refused ───────────────────────────────────────────


@pytest.mark.parametrize("option", _HUMAN_ONLY)
def test_check_refuses_a_human_only_pass_by_name(tmp_path, option: str) -> None:
    refused = _post(_app(tmp_path), f"{_MODULE}/check", offline=True, **{option: True})
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert detail["error"] == "species_mismatch" and detail["passes"] == [option] and detail["species"] == DOG
    assert len(detail["errors"]) == len(CHECK_PASSES[option]) and all(e.startswith(f"{option}: ") for e in detail["errors"])
    assert str(tmp_path) not in refused.text and "/tmp" not in refused.text


def test_derived_refuses_every_human_only_pass_and_names_them_all(tmp_path) -> None:
    refused = _post(_app(tmp_path), f"{_MODULE}/derived", passes=["gwas", "literature", "gene-metrics"])
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"]["passes"] == ["gwas", "gene-metrics"]


@pytest.mark.parametrize("source", sorted(DRAFTERS))
def test_no_drafter_drafts_human_rows_into_another_organism(tmp_path, source: str) -> None:
    refused = _post(_app(tmp_path), "/api/v1/drafts", source=source, gene="CYP2C19")
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"]["error"] == "species_mismatch"


def test_a_refusal_spends_nothing(tmp_path, monkeypatch) -> None:
    """Nothing ran, so the bucket's token comes back and no upstream allowance is charged."""
    client = _app(tmp_path, rate_enrich_per_hour=1)
    metered = []
    monkeypatch.setattr(publish_router.hint_router, "meter", lambda *a: metered.append(a))
    for _ in range(3):
        refused = _post(client, f"{_MODULE}/derived", passes="gwas", offline=False)
        assert refused.status_code == 422 and refused.json()["detail"]["error"] == "species_mismatch", refused.text
    assert not metered


# ── what nobody named is declined and said ─────────────────────────────────────


def test_check_says_nothing_was_asked_instead_of_reading_clean(tmp_path) -> None:
    body = _post(_app(tmp_path), f"{_MODULE}/check", offline=True, strict=False)
    assert body.status_code == 200, body.text
    report = body.json()["enrichment"]
    assert report["declined"]["species"] == DOG and report["declined"]["pass_name"] == "enrich"
    assert any("none was asked" in note for note in report["notes"])
    assert not any("no local snapshot" in note for note in report["notes"]), "a snapshot would change nothing"


def test_a_human_module_is_asked_as_before(tmp_path) -> None:
    for yaml in (_YAML, _YAML + "species: 9606\n"):
        report = _post(_app(tmp_path), f"{_MODULE}/check", yaml=yaml, offline=True, acmg=True).json()["enrichment"]
        assert report["declined"] is None and report["acmg"] is not None


def test_a_species_neutral_pass_runs_for_any_organism(tmp_path) -> None:
    answered = _post(_app(tmp_path), f"{_MODULE}/check", offline=True, strict=False, literature=True)
    assert answered.status_code == 200 and answered.json()["enrichment"]["literature"] is not None, answered.text
    derived = _post(_app(tmp_path), f"{_MODULE}/derived", passes="literature")
    assert derived.status_code == 200, derived.text
    with tarfile.open(fileobj=io.BytesIO(derived.content), mode="r:gz") as tar:
        report = json.loads(tar.extractfile("check.json").read())
    assert [p["pass"] if "pass" in p else p["command"] for p in report["passes"]] == ["literature"]


def test_a_publish_is_never_refused_over_the_species(tmp_path) -> None:
    client = _app(tmp_path)
    published = client.post(
        f"{_MODULE}/versions", data={"version": "1.0.0", "changelog": "dog"}, files=_parts(yaml=_DOG_YAML), headers=_AUTH
    )
    assert published.status_code == 201, published.text
    assert published.json()["species"] == DOG


def test_a_refused_publish_says_nothing_was_asked(tmp_path, monkeypatch) -> None:
    """The publisher reads the enrichment's notes on a refusal; a 201 answers the manifest alone, whose species says it."""
    client = _app(tmp_path)
    unplaced = _VARIANTS.replace("chrom,start,ref,alts,", "").replace("10,94781859,G,A,", "")
    assert "94781859" not in unplaced and "ref" not in unplaced
    refused = client.post(
        f"{_MODULE}/versions", data={"version": "1.0.0"}, files=_parts(yaml=_DOG_YAML, variants=unplaced), headers=_AUTH
    )
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert detail["error"] == "compile_failed"
    assert any("Author chrom" in e for e in detail["errors"]) and any("none was asked" in w for w in detail["warnings"])


def test_an_unplaced_variant_is_the_authors_to_place(tmp_path) -> None:
    """No snapshot and no live lookup can place another organism's rsID, so neither is advised."""
    declined = pass_species.SpeciesDecline("enrich", "Ensembl", DOG)
    hint = enrich.unresolved_hint(enrich.EnrichOutcome(ran=True, unresolved=["rs1"], declined=declined), settings=None)
    assert "Author chrom" in hint and "warm-caches" not in hint and "REGISTRY_" not in hint


# ── the edges of the gate ──────────────────────────────────────────────────────


@pytest.mark.parametrize("yaml", ["module: [", "- a list", f"speceis: {DOG}\n" + _YAML, "module:\n  name: x\nspecies: dog\n"])
def test_a_species_nobody_can_read_is_left_to_the_validation(yaml: str) -> None:
    refuse_other_species({"module_spec.yaml": yaml.encode()}, CHECK_PASSES)


def test_a_registry_key_we_drop_does_not_hide_the_species() -> None:
    """`_YAML` carries `module.namespace`, which the run normalizes away before upstream reads the file."""
    with pytest.raises(PublishError) as refused:
        refuse_other_species({"module_spec.yaml": _DOG_YAML.encode()}, CHECK_PASSES)
    assert refused.value.extra["passes"] == _HUMAN_ONLY
    assert all(_human_only(CHECK_PASSES[name]) for name in _HUMAN_ONLY) and not _human_only(CHECK_PASSES["literature"])


def test_a_draft_refusal_keeps_the_temporary_folder_to_itself(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(drafting, "resolve_snapshots", lambda *a: {"mitomap_miss": tmp_path})
    refused = _post(_app(tmp_path), "/api/v1/drafts", yaml=f"speceis: {DOG}\n" + _YAML, source="mitomap-miss")
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert detail["error"] == "draft_failed" and "module_spec.yaml" in detail["errors"][0], detail
    assert "/tmp" not in refused.text and "/spec/" not in refused.text and str(tmp_path) not in refused.text


def test_every_route_that_runs_a_gated_pass_over_an_upload_asks_first() -> None:
    """A route that hands an upload to one of these workers and forgets the gate would answer 500 on a dog."""
    workers = ("enrich_service.dry_run", "derived_service.build_derived_tree", "drafting_service.run_draft")
    seen = []
    for module in (publish_router, drafts_router):
        for name, route in inspect.getmembers(module, inspect.iscoroutinefunction):
            body = inspect.getsource(route)
            for worker in workers:
                if worker in body:
                    seen.append(worker)
                    assert "await refuse_other_species(" in body, name
    assert sorted(seen) == sorted(workers)


def test_the_gate_on_the_sweep_asks_about_enrich() -> None:
    assert enrich_declines(_DOG_YAML.encode()) and not enrich_declines(_YAML.encode())
    assert _VARIANTS  # the fixture the routes above read
