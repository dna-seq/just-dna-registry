"""Which organism a module is about (0.44, format 0.14's RM652): served, filtered on, and never told as human to a reader
that cannot tell.

The upstream preview these ran on stamps itself 0.13.1, so a manifest that has to look compiled by 0.14 is stamped by
hand here: `module_species` reads an unstated species as human only below 0.14."""

import pytest
from conftest import _make_manifest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from just_dna_format.spelling import ASSEMBLIES
from sdk_transport import sdk_transport

from just_dna_registry.client import RegistryClient
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect, init_db
from just_dna_registry.services.index_build import build_index
from just_dna_registry.services.ingest import ingest_manifest
from just_dna_registry.store import _FILTERS
from just_dna_registry.version import reads_species

DOG, HUMAN = 9615, 9606
DOG_BUILD = "ROS_Cfam_1.0"
OLD, NEW = "just-dna-compiler 0.13.1", "just-dna-compiler 0.14.0"


def _seed(
    repo: Repository, name: str, *, species: int | None = None, build: str = "GRCh38", stamp: str = NEW,
    version: str = "1.0.0", label: str | None = None,
) -> None:
    manifest, _ = _make_manifest("ns1", name, version, genes=["G"], categories=["x"])
    manifest = manifest.model_copy(update={"species": species, "species_name": label, "genome_build": build})
    manifest.compilation.compiler_version = stamp
    ingest_manifest(repo, manifest, created_at=f"2026-01-0{version[-1]}T00:00:00Z")


@pytest.fixture
def kennel(repo: Repository) -> Repository:
    """One module per way of knowing the organism, and one that cannot be told."""
    assert ASSEMBLIES[DOG_BUILD].taxon == DOG and "MadeUp_1" not in ASSEMBLIES
    _seed(repo, "human_stated", species=HUMAN)
    _seed(repo, "human_old", stamp=OLD)
    _seed(repo, "human_build")
    _seed(repo, "dog_stated", species=DOG, build=DOG_BUILD, label="Canis lupus familiaris")
    _seed(repo, "dog_build", build=DOG_BUILD)
    _seed(repo, "untold", build="MadeUp_1")
    _seed(repo, "bad_stamp", stamp="a compiler of my own")
    return repo


def _names(client: TestClient, headers: dict[str, str] | None = None, **params: object) -> set[str]:
    resp = client.get("/api/v1/modules", params=params, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] == len(resp.json()["items"])
    return {i["name"] for i in resp.json()["items"]}


def test_every_card_and_version_says_which_organism_and_where_it_was_read(client: TestClient, kennel: Repository) -> None:
    told = {i["name"]: i["species"] for i in client.get("/api/v1/modules").json()["items"]}
    assert {n: (s["species"], s["source"]) for n, s in told.items()} == {
        "human_stated": (HUMAN, "stated"),
        "human_old": (HUMAN, "pre_0_14_default"),
        "human_build": (HUMAN, "genome_build"),
        "dog_stated": (DOG, "stated"),
        "dog_build": (DOG, "genome_build"),
        "untold": (None, "unknown"),
        "bad_stamp": (None, "unknown"),
    }
    assert told["dog_stated"]["name"] == "Canis lupus familiaris"
    detail = client.get("/api/v1/modules/ns1/dog_stated").json()
    listed = client.get("/api/v1/modules/ns1/dog_stated/versions").json()["items"]
    assert detail["species"] == detail["versions"][0]["species"] == listed[0]["species"] == told["dog_stated"]
    assert listed[0]["genome_build"] == DOG_BUILD


def test_the_filter_matches_a_taxon_and_never_an_organism_that_cannot_be_told(client: TestClient, kennel: Repository) -> None:
    human, dog = _names(client, species=HUMAN), _names(client, species=DOG)
    assert human == {"human_stated", "human_old", "human_build"} and dog == {"dog_stated", "dog_build"}
    assert _names(client) - human - dog == {"untold", "bad_stamp"}
    assert client.get("/api/v1/modules", params={"species": "dog"}).status_code == 422


def test_the_filter_reads_the_current_version(client: TestClient, repo: Repository) -> None:
    _seed(repo, "moved", species=DOG, build=DOG_BUILD)
    _seed(repo, "moved", species=HUMAN, version="1.0.1")
    assert _names(client, species=DOG) == set() and _names(client, species=HUMAN) == {"moved"}


def test_a_reader_older_than_0_14_is_listed_human_modules_only(client: TestClient, kennel: Repository) -> None:
    human = {"human_stated", "human_old", "human_build"}
    assert _names(client, {"X-Format-Version": "0.13.1"}) == human
    assert _names(client, {"X-Format-Version": "0.13.1"}, species=DOG) == set()
    everything = _names(client)
    assert human < everything and _names(client, {"X-Format-Version": "0.14.0"}) == everything


def _module_reads(app: FastAPI) -> list[str]:
    return sorted(
        path for path, methods in app.openapi()["paths"].items()
        if path.startswith("/api/v1/modules/{namespace}/{name}") and "get" in methods
    )


def test_every_read_of_a_module_is_withheld_from_a_reader_that_cannot_tell(
    app: FastAPI, client: TestClient, kennel: Repository
) -> None:
    """Read off the app, so a read route added later without the guard fails here. The star and review routes answer
    about people's opinions of a module, and carry none of its data."""
    routes = [r for r in _module_reads(app) if not r.endswith(("/star", "/reviews"))]
    assert len(routes) >= 6
    for route in routes:
        for name, refused in (("dog_stated", True), ("untold", True), ("human_old", False)):
            path = route.format(namespace="ns1", name=name, version="1.0.0", file_path="not-attested.txt")
            old = client.get(path, headers={"X-Format-Version": "0.13.1"}, follow_redirects=False)
            said = isinstance(old.json().get("detail"), dict) and old.json()["detail"].get("error") if old.status_code == 409 else None
            assert (said == "client_format_too_old") is refused, (route, name, old.status_code)
            # A browser names no format, and is shown the species: the answer is the route's own.
            assert client.get(path, follow_redirects=False).status_code != 409, (route, name)


def test_a_version_the_catalog_lacks_stays_a_404_for_an_old_reader(client: TestClient, kennel: Repository) -> None:
    old = {"X-Format-Version": "0.13.1"}
    assert client.get("/api/v1/modules/ns1/dog_stated/versions/9.9.9/manifest", headers=old).status_code == 404
    assert client.get("/api/v1/modules/ns1/nobody", headers=old).status_code == 404


@pytest.mark.parametrize(("version", "reads"), [
    (None, True), ("", True), ("0.14.0", True), ("0.15.2", True), ("1.0.0", True),
    ("0.13.9", False), ("0.6.1", False), ("not a version", False),
])
def test_which_formats_read_a_species(version: str | None, reads: bool) -> None:
    assert reads_species(version) is reads


def test_an_existing_catalog_is_filled_at_start_and_an_unknown_is_asked_again(kennel: Repository, settings) -> None:
    before = dict(kennel.conn.execute("SELECT m.name, v.species FROM versions v JOIN modules m ON m.id = v.module_id").fetchall())
    assert before["dog_build"] == DOG and before["untold"] is None
    kennel.conn.execute("ALTER TABLE versions DROP COLUMN species")
    kennel.conn.commit()
    conn = connect(settings.db_path)
    init_db(conn)
    after = dict(conn.execute("SELECT m.name, v.species FROM versions v JOIN modules m ON m.id = v.module_id").fetchall())
    assert after == before
    # A build upstream learns later: the NULL is read again at the next start.
    conn.execute("UPDATE versions SET manifest_json = replace(manifest_json, 'MadeUp_1', ?)", (DOG_BUILD,))
    init_db(conn)
    assert conn.execute("SELECT v.species FROM versions v JOIN modules m ON m.id = v.module_id WHERE m.name = 'untold'").fetchone()[0] == DOG
    conn.close()


def test_the_client_filters_by_taxon(client: TestClient, kennel: Repository) -> None:
    with RegistryClient("http://testserver", transport=sdk_transport(client), check_version=False) as sdk:
        # The preview's format still says 0.13, so this client is itself one that is shown human modules only.
        sdk._http.headers["X-Format-Version"] = "0.14.0"
        assert {m["name"] for m in sdk.list_modules(species=DOG)["items"]} == {"dog_stated", "dog_build"}


def test_the_store_index_carries_it_and_its_filter_agrees_with_the_api(client: TestClient, kennel: Repository, settings) -> None:
    index = build_index(kennel, settings)
    cards = {i["name"]: i["species"] for i in client.get("/api/v1/modules").json()["items"]}
    assert {m.name: m.species.model_dump() for m in index.modules} == cards
    for taxon in (HUMAN, DOG):
        assert {m.name for m in index.modules if _FILTERS["species"](m, str(taxon))} == _names(client, species=taxon)
