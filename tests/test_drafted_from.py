"""`drafted_from` on the module page (0.43, S24): what a version's licensing ledger says its authored tables came from,
projected at publish, never read from storage on a request, and never a reason to fail a publish."""

import pytest
from fastapi.testclient import TestClient
from just_dna_enricher.licensing import DRAFTED_LAYERS as UPSTREAMS
from just_dna_format.layout import sidecar_spellings
from test_handle_rename import _auth, _spec, _user

from just_dna_registry.db.repository import Repository
from just_dna_registry.services import drafted
from just_dna_registry.storage.base import version_key

_NS, _NAME = "just-dna-seq", "coronary"
_LEDGER = (
    b"source,layer,license,dataset\n"
    b"PGS Catalog,annotation,EBI terms,PGS Catalog 2026-08\n"
    b"clinvar,annotation,public domain,clinvar_2026-06-27\n"
    b"civic,annotation,CC0-1.0,\n"
    b"gnomad,frequency,ODbL-1.0,gnomad_v4\n"
)
_DRAFTED = [
    {"source": "PGS Catalog", "dataset": "PGS Catalog 2026-08"},
    {"source": "civic", "dataset": None},
    {"source": "clinvar", "dataset": "clinvar_2026-06-27"},
]


def _publish(client: TestClient, repo: Repository, *, version: str = "1.0.0", ledger: bytes | None = _LEDGER) -> None:
    if repo.account_by_name("antonkulaga") is None:
        _user(repo, "antonkulaga", namespace=_NS)
    files = _spec(_NAME, f"-0.{version[-1]}1") | ({"licensing.csv": ledger} if ledger is not None else {})
    resp = client.post(
        f"/api/v1/modules/{_NS}/{_NAME}/versions", data={"version": version, "changelog": "x"},
        files=[("files", (n, d, "text/plain")) for n, d in files.items()], headers=_auth("mk_live_antonkulaga"),
    )
    assert resp.status_code == 201, resp.text


def _shown(client: TestClient) -> list[dict] | None:
    body = client.get(f"/api/v1/modules/{_NS}/{_NAME}").json()
    assert body["latest_version"], body
    return body["drafted_from"]


def test_the_layers_are_upstreams() -> None:
    assert drafted.DRAFTED_LAYERS == UPSTREAMS and UPSTREAMS


def test_a_publish_shows_the_drafted_legs_as_recorded(client: TestClient, repo: Repository) -> None:
    """A leg with no release stays, naming none; a leg on another layer is a lookup's and is left out."""
    _publish(client, repo)
    assert _shown(client) == _DRAFTED


def test_cpics_curation_and_its_definitions_keep_their_own_terms(client: TestClient, repo: Repository) -> None:
    """Upstream RM721 split CPIC in two: the curation is CC0, the allele definitions forbid sale, and the stricter row decides."""
    head = b"source,layer,license,commercial_use,declared_use,dataset\n"
    curation = b"cpic,annotation,CC0-1.0,true,%b,cpic_1\n"
    _publish(client, repo, ledger=head + curation % b"")
    versions = f"/api/v1/modules/{_NS}/{_NAME}/versions"
    assert client.get(f"{versions}/1.0.0/manifest").json()["sources"]["commercial_use"] is True
    both = head + curation % b"non_commercial" + b"cpic_definitions,annotation,CC BY-NC,false,non_commercial,cpic_1\n"
    _publish(client, repo, version="1.0.1", ledger=both)
    assert client.get(f"{versions}/1.0.1/manifest").json()["sources"]["commercial_use"] is False
    assert _shown(client) == [{"source": "cpic", "dataset": "cpic_1"}, {"source": "cpic_definitions", "dataset": "cpic_1"}]


def test_an_older_version_is_shown_with_its_own_once_the_newer_is_yanked(client: TestClient, repo: Repository) -> None:
    _publish(client, repo)
    _publish(client, repo, version="1.0.1", ledger=b"source,layer,dataset\nclinvar,annotation,clinvar_2026-11-15\n")
    assert _shown(client) == [{"source": "clinvar", "dataset": "clinvar_2026-11-15"}]
    repo.set_yanked(_NS, _NAME, "1.0.1", True)
    repo.recompute_latest(repo.get_module_row(_NS, _NAME)["id"])
    assert _shown(client) == _DRAFTED


def test_no_ledger_cannot_say_and_a_ledger_with_no_drafted_leg_says_none() -> None:
    assert drafted.project({}.get).sources is None
    only_lookup = {"licensing.csv": b"source,layer,dataset\nensembl,resolution,ensembl_116\n"}
    assert drafted.project(only_lookup.get).sources == []


@pytest.mark.parametrize("name", [*sidecar_spellings("sources.csv"), "derived/licensing.csv"])
def test_the_ledger_is_read_under_every_name_it_was_ever_stored_by(name: str) -> None:
    """A byte-order mark and a ledger older than `dataset` both read."""
    assert [s.model_dump() for s in drafted.project({name: b"\xef\xbb\xbf" + _LEDGER}.get).sources] == _DRAFTED
    old = drafted.project({name: b"source,layer\nclinvar,annotation\n"}.get).sources
    assert [s.model_dump() for s in old] == [{"source": "clinvar", "dataset": None}]


def test_a_projection_that_fails_never_fails_the_publish(client: TestClient, repo: Repository, monkeypatch) -> None:
    def broken(*_a, **_k):
        raise ValueError("a ledger the projector cannot read")

    monkeypatch.setattr(drafted, "project", broken)
    _publish(client, repo)
    assert _shown(client) is None


def test_a_backfill_fills_what_is_unread_or_older_and_leaves_the_rest(client: TestClient, repo: Repository, app) -> None:
    _publish(client, repo)
    _publish(client, repo, version="1.0.1")
    repo.conn.execute("UPDATE versions SET drafted_from = NULL WHERE version = '1.0.1'")
    repo.conn.execute("""UPDATE versions SET drafted_from = '{"projector": "0", "sources": []}' WHERE version = '1.0.0'""")
    repo.conn.commit()
    assert _shown(client) is None

    first = drafted.backfill(repo, app.state.storage)
    assert (len(first.projected), first.current, first.failed) == (2, 0, [])
    assert _shown(client) == _DRAFTED
    again = drafted.backfill(repo, app.state.storage)
    assert (again.projected, again.current) == ([], 2)
    assert drafted.backfill(repo, app.state.storage, namespace="nobody") == type(again)()

    # One ledger that cannot be read is named, stays unread, and does not stop the other.
    storage = app.state.storage
    stored = {n: storage.read_file(version_key(_NS, _NAME, "1.0.0"), n) for n in ("manifest.json",)}
    storage.store_module(version_key(_NS, _NAME, "1.0.0"), stored | {"licensing.csv": b"\xff\xfe\x00"})
    repo.conn.execute("UPDATE versions SET drafted_from = NULL")
    repo.conn.commit()
    broken = drafted.backfill(repo, storage)
    assert len(broken.failed) == 1 and "@1.0.0" in broken.failed[0] and broken.projected == [f"{_NS}/{_NAME}@1.0.1"]
