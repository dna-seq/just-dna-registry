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
from just_dna_registry.services.publish import PublishError, normalize_module_block
from just_dna_registry.services.revalidate import _strict_recompile_blockers
from just_dna_registry.services.species_gate import (
    CHECK_PASSES,
    DRAFTERS,
    derived_passes,
    enrich_declines,
    refuse_other_species,
    whole_run_refusal,
)

DOG = 9615
_BUILD = "ROS_Cfam_1.0"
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


_UNSTATED_YAML = _DOG_YAML.replace(f"species: {DOG}\nspecies_name: Canis lupus familiaris", "").rstrip() + "\n"


@pytest.mark.parametrize(
    ("url", "params"),
    [(f"{_MODULE}/check", {}), (f"{_MODULE}/check", {"acmg": True}), (f"{_MODULE}/check", {"literature": True}),
     (f"{_MODULE}/derived", {}), (f"{_MODULE}/derived", {"offline": False}), (f"{_MODULE}/derived", {"passes": "gwas"}),
     (f"{_MODULE}/versions", {}), ("/api/v1/drafts", {"source": "cpic", "gene": "CYP2C19"})],
)
def test_an_animal_build_with_no_species_is_refused_with_the_line_to_add(tmp_path, url: str, params: dict) -> None:
    """Upstream's RM706 refuses it in `enrich` itself, so it is one answer about the module and never about a pass."""
    assert "ROS_Cfam_1.0" in _UNSTATED_YAML and "species" not in _UNSTATED_YAML
    client = _app(tmp_path)
    refused = client.post(url, params=params, data={"version": "1.0.0"}, files=_parts(yaml=_UNSTATED_YAML), headers=_AUTH)
    assert refused.status_code == 422, refused.text
    detail = refused.json()["detail"]
    assert (detail["error"], detail["species_to_state"], detail["genome_build"]) == ("species_unstated", DOG, _BUILD)
    assert "species" not in detail and "passes" not in detail, "the module states none, and no pass is at fault"
    assert len(detail["errors"]) == 1 and f"Add `species: {DOG}`" in detail["errors"][0]
    assert str(tmp_path) not in refused.text and "/tmp" not in refused.text and "/spec/" not in refused.text


def test_the_unstated_refusal_spends_nothing(tmp_path, monkeypatch) -> None:
    client = _app(tmp_path, rate_enrich_per_hour=1)
    metered = []
    monkeypatch.setattr(publish_router.hint_router, "meter", lambda *a: metered.append(a))
    monkeypatch.setattr(client.app.state.enrichment_gate, "try_acquire", lambda: pytest.fail("a permit was taken"))
    for url, params in ((f"{_MODULE}/check", {}), (f"{_MODULE}/derived", {"offline": False}), (f"{_MODULE}/check", {})):
        refused = _post(client, url, yaml=_UNSTATED_YAML, **params)
        assert refused.status_code == 422 and refused.json()["detail"]["error"] == "species_unstated", refused.text
    assert not metered and not client.app.state.pace_ledger._entries


def test_validate_does_not_promise_a_publish_that_is_refused(tmp_path) -> None:
    """`would_publish_module_level: true` says nothing here blocks a publish. It is the field a CI job branches on."""
    said = {
        yaml: _post(_app(tmp_path / str(i)), f"{_MODULE}/validate", yaml=yaml, strict=False).json()
        for i, yaml in enumerate((_UNSTATED_YAML, _DOG_YAML))
    }
    assert said[_UNSTATED_YAML]["valid"] is True and said[_UNSTATED_YAML]["would_publish_module_level"] is False
    assert any("species_unstated" in line and f"species: {DOG}" in line for line in said[_UNSTATED_YAML]["warnings"])
    assert said[_DOG_YAML]["would_publish_module_level"] is True, said[_DOG_YAML]
    unenriched = _post(_app(tmp_path / "off", enrich_enabled=False), f"{_MODULE}/validate", yaml=_UNSTATED_YAML, strict=False)
    assert unenriched.json()["would_publish_module_level"] is True, "a server that enriches nothing publishes it"


def test_the_line_the_refusal_names_is_the_one_that_works(tmp_path) -> None:
    client = _app(tmp_path)
    taxon = _post(client, f"{_MODULE}/check", yaml=_UNSTATED_YAML).json()["detail"]["species_to_state"]
    answered = _post(client, f"{_MODULE}/check", yaml=_UNSTATED_YAML + f"species: {taxon}\n", offline=True, strict=False)
    assert answered.status_code == 200 and answered.json()["enrichment"]["declined"]["species"] == taxon, answered.text


@pytest.mark.parametrize("run", ["publish", "check"])
def test_enrich_refuses_it_where_no_route_asked_first(tmp_path, run: str) -> None:
    """The sweep, `revalidate` and a held result call the enrichment with no gate before it."""
    settings = _app(tmp_path).app.state.settings
    spec = tmp_path / "spec"
    spec.mkdir()
    for _, (name, body, _type) in _parts(yaml=_UNSTATED_YAML):
        (spec / name).write_bytes(body if isinstance(body, bytes) else body.encode())
    normalize_module_block(spec)
    with pytest.raises(PublishError) as refused:
        if run == "publish":
            enrich.enrich_spec(spec, settings)
        else:
            enrich._run_enrichment_passes(
                spec_dir=spec, settings=settings, offline=True, caches=enrich.configured_caches(settings),
                frequencies=False, literature=False, identifiers=False, acmg=False,
            )
    assert refused.value.detail == "species_unstated" and str(tmp_path) not in str(refused.value.errors)
    assert not (spec / "resolution.csv").exists()
    assert _strict_recompile_blockers(spec, settings) == refused.value.errors


def test_a_cause_upstream_adds_later_is_a_refusal_and_never_a_decline() -> None:
    from types import SimpleNamespace

    assert {"species_unstated", "taxon_outside_coverage"} == pass_species.SPECIES_MISMATCH_CAUSES
    refusal = whole_run_refusal(SimpleNamespace(cause="a_new_one", declined=None), _DOG_YAML.encode())
    assert refusal.detail == "species_mismatch" and "a_new_one" in refusal.errors[0]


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


# ── what Ensembl's own species is asked (upstream RM683) ───────────────────────

_BY_RSID = "rsid,genotype,weight,state,conclusion,gene,category\nrs22114085,C/T,0.1,risk,x,CYP2C19,p\nrs1,A/G,0.1,risk,x,CYP2C19,p\n"
_ITS_STUDIES = "rsid,pmid,population,p_value,conclusion,study_design\nrs22114085,12345678,dogs,0.01,x,cohort\nrs1,12345678,dogs,0.01,x,cohort\n"


class _Dogs:
    """Ensembl for one species: rs22114085 where the live service placed it on 2026-12-24, and nothing at rs1."""

    batch_size = 200

    def __init__(self, served: str = _BUILD, down: bool = False, left_out: bool = False) -> None:
        self.served, self.down, self.left_out, self.asked = served, down, left_out, []

    def served_assembly(self):
        from just_dna_enricher.ensembl_species import EnsemblSpeciesUnavailable, ServedAssembly

        if self.down:
            raise EnsemblSpeciesUnavailable("no answer")
        return ServedAssembly(self.served, None)

    def data_release(self) -> str:
        return "ensembl_116"

    def variations(self, rsids):
        self.asked += rsids
        return {}

    def place(self, rsid: str):
        from just_dna_enricher.ensembl_species import SpeciesPlacement

        self.asked.append(rsid)
        locus = {"chrom": "10", "start": 11226611, "ref": "C", "alts": "T"}
        if self.left_out:
            return SpeciesPlacement(loci=(locus,), off_contig=1) if rsid == "rs22114085" else SpeciesPlacement(loci=(), ref_mismatch=1)
        return SpeciesPlacement(loci=(locus,)) if rsid == "rs22114085" else None

    def close(self) -> None:
        return None


@pytest.fixture
def ensembl(monkeypatch: pytest.MonkeyPatch):
    from just_dna_enricher.enrich import species_placement

    def hold(**kw) -> _Dogs:
        dogs = _Dogs(**kw)
        monkeypatch.setattr(species_placement, "_species_client", lambda *a: dogs)
        return dogs

    return hold


def _dog(client, url: str, **params):
    return client.post(url, params=params, files=_parts(yaml=_DOG_YAML, variants=_BY_RSID, studies=_ITS_STUDIES), headers=_AUTH)


def _tree(resp) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(resp.content), mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def test_derived_online_hands_back_an_animals_positions_on_a_box_that_enriches_offline(tmp_path, ensembl) -> None:
    """Both boxes run `enrich` offline and no snapshot covers a dog, so the caller's `offline=false` is what asks. It is
    charged to Ensembl's budget, before anything is asked."""
    dogs = ensembl()
    client = _app(tmp_path, enrich_offline=True)
    resp = _dog(client, f"{_MODULE}/derived", offline=False)
    assert resp.status_code == 200, resp.text
    tree = _tree(resp)
    assert b"rs22114085,rs22114085,10,11226611,C,T" in tree["derived/resolution.csv"]
    assert json.loads(tree["check.json"])["enrichment"]["species_link"]["outcome"] == "asked"
    assert {up: e.spent for (_, up), e in client.app.state.pace_ledger._entries.items()} == {"ensembl": 2}
    assert set(dogs.asked) == {"rs22114085", "rs1"}


def test_why_ensembl_placed_an_animals_rsid_nowhere_is_said_where_the_author_reads(tmp_path, ensembl) -> None:
    """RM731: through 0.45 only the server's log said it. An rsID placed at one position while another was left out has
    an account of its own, which `unresolved` never shows."""
    ensembl(left_out=True)
    client = _app(tmp_path, enrich_offline=True)
    checked = _dog(client, f"{_MODULE}/check", offline=False, strict=False).json()["enrichment"]
    handed_back = json.loads(_tree(_dog(client, f"{_MODULE}/derived", offline=False))["check.json"])["enrichment"]
    for report in (checked, handed_back):
        assert report["withheld_rsids"] == {"ref_mismatch": ["rs1"]}
        assert report["partially_withheld_rsids"] == {"off_contig": ["rs22114085"]}
        assert any("ref_mismatch (rs1)" in note for note in report["notes"])
        assert any("off_contig (rs22114085)" in note for note in report["notes"])


def test_derived_offline_asks_nobody_and_charges_nothing(tmp_path, ensembl) -> None:
    dogs = ensembl()
    client = _app(tmp_path, enrich_offline=True)
    tree = _tree(_dog(client, f"{_MODULE}/derived"))
    assert json.loads(tree["check.json"])["enrichment"]["species_link"]["outcome"] == "not_asked"
    assert not dogs.asked and not client.app.state.pace_ledger._entries


def test_a_human_module_still_enriches_on_the_boxs_own_setting(tmp_path, monkeypatch) -> None:
    from just_dna_registry.services import derived

    seen = []
    real = derived.enrich_spec
    monkeypatch.setattr(derived, "enrich_spec", lambda *a, offline=None, **kw: seen.append(offline) or real(*a, offline=offline, **kw))
    assert _post(_app(tmp_path, enrich_offline=True), f"{_MODULE}/derived", yaml=_YAML, offline=False).status_code == 200
    assert seen == [None]


@pytest.mark.parametrize(
    ("ensembl_says", "outcome", "words"),
    [({}, "asked", "was asked where each rsID sits"), ({"served": "Dog10K"}, "other_build", "serves canis_lupus_familiaris on Dog10K"),
     ({"down": True}, "unreachable", "did not say which assembly")],
)
def test_check_says_what_became_of_an_animals_rsids(tmp_path, ensembl, ensembl_says: dict, outcome: str, words: str) -> None:
    ensembl(**ensembl_says)
    report = _dog(_app(tmp_path), f"{_MODULE}/check", offline=False, strict=False).json()["enrichment"]
    assert report["species_link"]["outcome"] == outcome and report["declined"]["species"] == DOG
    note = next(n for n in report["notes"] if "cover human only" in n)
    assert words in note and "no reference allele, rsID or classification was checked" in note
    assert ("nothing was resolved" in note) == (outcome != "asked")


def test_a_placed_animal_variant_is_still_refused_and_the_remedy_is_the_one_that_compiles(tmp_path, ensembl) -> None:
    """The compiler applies no resolution table off GRCh38, so even rs22114085, placed, has to be authored; and the
    pre-flight agrees with the publish. When upstream's compiler reads the table there, this fails and the hint goes."""
    ensembl()
    client = _app(tmp_path, enrich_offline=False)
    assert _dog(client, f"{_MODULE}/check", offline=False).json()["would_publish"] is False
    refused = client.post(
        f"{_MODULE}/versions", data={"version": "1.0.0"},
        files=_parts(yaml=_DOG_YAML, variants=_BY_RSID.replace("rs1,A/G,0.1,risk,x,CYP2C19,p\n", ""),
                     studies=_ITS_STUDIES.replace("rs1,12345678,dogs,0.01,x,cohort\n", "")), headers=_AUTH,
    )
    assert refused.status_code == 422, refused.text
    errors = refused.json()["detail"]["errors"]
    assert any("Author chrom, start and ref" in e and "derived --online" in e for e in errors), errors


def test_an_unanswered_rsid_is_a_re_run_and_an_unrelated_refusal_gets_no_position_advice() -> None:
    from types import SimpleNamespace

    link = SimpleNamespace(species="canis_lupus_familiaris", genome_build=_BUILD, served=_BUILD, outcome="asked")
    declined = pass_species.SpeciesDecline("enrich", "Ensembl", DOG)
    silent = enrich.EnrichOutcome(ran=True, unresolved=["rs1"], unreachable_rsids=["rs1"], declined=declined, species_link=link)
    assert enrich.unresolved_hint(silent, settings=None).startswith("Ensembl did not answer for 1 rsID(s) (rs1)")
    refused = enrich.EnrichOutcome(
        ran=True, unresolved=["rs1"], declined=declined, species_link=link, withheld_rsids={"no_mapping": ["rs1"]})
    assert "no_mapping (rs1)" in enrich.unresolved_hint(refused, settings=None)
    placed = enrich.EnrichOutcome(ran=True, declined=declined, species_link=link)
    assert enrich.unresolved_hint(placed, settings=None).startswith("Ensembl placed every rsID")


def test_a_dog_module_refused_over_its_genotype_is_not_told_to_author_positions(tmp_path) -> None:
    refused = _app(tmp_path).post(
        f"{_MODULE}/versions", data={"version": "1.0.0"}, headers=_AUTH,
        files=_parts(yaml=_DOG_YAML, variants=_VARIANTS.replace("94781859,G,A", "94781859,C,T")),
    )
    assert refused.status_code == 422, refused.text
    assert not any("Author chrom" in e for e in refused.json()["detail"]["errors"]), refused.text


@pytest.mark.parametrize("table", ["variants.csv", "pharm_variants.csv"])
def test_an_animals_rsids_are_counted_in_every_table_and_bounded(tmp_path, ensembl, table: str) -> None:
    dogs = ensembl()
    body = (_BY_RSID if table == "variants.csv" else "rsid,genotype,drug,conclusion\nrs22114085,C/T,x,y\nrs1,A/G,x,y\n").encode()
    files = [p for p in _parts(yaml=_DOG_YAML) if p[1][0] == "module_spec.yaml"] + [("files", (table, body, "text/csv"))]
    client = _app(tmp_path, enrich_max_variants=1, rate_enrich_per_hour=1)
    for _ in range(2):
        refused = client.post(f"{_MODULE}/derived", params={"offline": False}, files=files, headers=_AUTH)
        assert refused.status_code == 422 and refused.json()["detail"]["error"] == "too_many_variants", refused.text
    assert not dogs.asked and not client.app.state.pace_ledger._entries


def test_the_species_client_waits_on_the_bundles_ensembl_gate() -> None:
    """`enrich()` builds this client itself, with no way to hand it one, so only a shared gate keeps one pace."""
    from just_dna_enricher.ensembl_species import EnsemblSpeciesClient

    enrich.close_lookup_clients()
    try:
        own = EnsemblSpeciesClient(species="canis_lupus_familiaris", genome_build=_BUILD)
        assert own.gate is enrich.shared_lookup_clients().ensembl.gate
    finally:
        enrich.close_lookup_clients()


def test_an_outcome_upstream_adds_later_is_named_and_never_read_as_asked() -> None:
    from types import SimpleNamespace

    from just_dna_enricher.ensembl_species import SPECIES_LINK_OUTCOMES

    declined = pass_species.SpeciesDecline("enrich", "Ensembl", DOG)
    said = {
        outcome: enrich.declined_sentence(
            declined, SimpleNamespace(species="canis_lupus_familiaris", genome_build=_BUILD, served=_BUILD, outcome=outcome)
        ) for outcome in (*SPECIES_LINK_OUTCOMES, "a_new_one")
    }
    assert len(SPECIES_LINK_OUTCOMES) >= 4 and {o for o, s in said.items() if "nothing was resolved" not in s} == {"asked"}
    assert {o for o, s in said.items() if "canis_lupus_familiaris: " in s} == {"a_new_one"}, "only an unknown one goes by its name"
    assert "a_new_one" in said["a_new_one"]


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
                    # At the depth of the `try` it sits in: under an `if`, a request naming no pass would skip it.
                    assert re.search(r"^ {8}await refuse_other_species\(", body, re.MULTILINE), name
    assert sorted(seen) == sorted(workers)


def test_the_gate_on_the_sweep_asks_about_enrich() -> None:
    assert enrich_declines(_DOG_YAML.encode()) and not enrich_declines(_YAML.encode())
    assert not enrich_declines(_UNSTATED_YAML.encode()), "refused, so there is nothing to size or skip"
    assert _VARIANTS  # the fixture the routes above read
