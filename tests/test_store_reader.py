"""`RegistryClient` over a registry's store (D9): alone, and behind a registry that does not answer.

The hub is in process and answers as the real one does (read 2026-12-23): a `resolve` URL is a 307 to where the file is
kept, naming the commit in `x-repo-commit`. The catalog behind it is a real app's, so each answer is held to the API's."""

import json
import re
import tarfile
from pathlib import Path

import httpx
import pytest
from conftest import seed_into
from fastapi.testclient import TestClient
from just_dna_format.integrity import IntegrityError, sha256_bytes
from just_dna_format.manifest import FileEntry
from sdk_transport import sdk_transport
from typer.testing import CliRunner

from just_dna_registry import client_cli
from just_dna_registry import store as store_module
from just_dna_registry.api.app import create_app
from just_dna_registry.catalog_index import EXCLUDED_CARD_FIELDS, INDEX_FILE, CatalogIndex
from just_dna_registry.client import RegistryClient, RegistryError, VersionMismatchError
from just_dna_registry.config import Settings
from just_dna_registry.errors import StoreCannotAnswer
from just_dna_registry.services.index_build import build_index
from just_dna_registry.store import StoreTransport

_STORE = "hf://datasets/org/repo"
_SEQ = "just-dna-seq"


class _Hub(httpx.BaseTransport):
    """`resolve` over the files of one commit at a time."""

    def __init__(self) -> None:
        self.commits: list[dict[str, bytes]] = []
        self.requests: list[httpx.Request] = []
        self.down = False

    def commit(self, files: dict[str, bytes]) -> None:
        self.commits.append({**(self.commits[-1] if self.commits else {}), **files})

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("no route", request=request)
        self.requests.append(request)
        path = request.url.path
        if kept := re.fullmatch(r"/kept/(\d+)/(.+)", path):
            return httpx.Response(200, content=self.commits[int(kept[1])][kept[2]])
        found = re.fullmatch(r"/datasets/org/repo/resolve/(main|sha\d+)/(.+)", path)
        if found is None:
            return httpx.Response(401, text="Invalid username or password.")
        at = len(self.commits) - 1 if found[1] == "main" else int(found[1][3:])
        if at < 0 or found[2] not in self.commits[at]:
            return httpx.Response(404, text="Entry not found")
        return httpx.Response(307, headers={"location": f"/kept/{at}/{found[2]}", "x-repo-commit": f"sha{at}"})

    def fetched(self) -> list[str]:
        return [r.url.path.split("/resolve/")[1] for r in self.requests if "/resolve/" in r.url.path]


class _Down(httpx.BaseTransport):
    """A registry that can be up, unreachable, or behind a proxy that says it is not there."""

    def __init__(self, up: httpx.BaseTransport) -> None:
        self.up, self.failure, self.asked = up, None, 0

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.asked += 1
        if isinstance(self.failure, Exception):
            raise self.failure
        return httpx.Response(self.failure) if self.failure else self.up.handle_request(request)


def _seed(app, namespace: str, name: str, version: str, **kwargs) -> None:
    """A version as a publish leaves it: `manifest.json`, its input, a readme and a logo stored beside the parquets."""
    repo = app.state.repo
    if repo.account_by_name("owner") is None:
        repo.create_account("owner")
    if repo.namespace_owner(namespace) is None:
        repo.add_namespace(namespace, repo.account_by_name("owner")["id"])
    manifest = seed_into(app, namespace, name, version, genes=["APOE", "LPA", "TP53", "SOD2"],
                         categories=[kwargs.pop("category", "longevity")], **kwargs)
    prose, logo = f"# {name} {version}".encode(), b"\x89PNG"
    manifest.readme = FileEntry(name="README.md", sha256=sha256_bytes(prose), size=len(prose))
    manifest.logo = FileEntry(name="logo.png", sha256=sha256_bytes(logo), size=len(logo))
    app.state.storage.store_module(f"{namespace}/{name}/{version}", {
        "manifest.json": manifest.model_dump_json(indent=2).encode(), "README.md": prose, "logo.png": logo,
        "variants.csv": f"{namespace}/{name}@{version}:inputs".encode(),
    })
    repo.set_version_manifest(namespace, name, version, manifest.model_dump_json())
    repo.set_module_readme(namespace, name, prose.decode())


def _push(app, settings, hub: _Hub) -> None:
    root = Path(settings.local_storage_dir)
    files = {f"data/{p.relative_to(root).as_posix()}": p.read_bytes() for p in root.rglob("*") if p.is_file()}
    hub.commit(files | {INDEX_FILE: build_index(app.state.repo, settings).to_bytes()})


@pytest.fixture
def hub(app, settings) -> _Hub:
    for version in ("1.0.0", "1.1.0", "2.0.0"):
        _seed(app, _SEQ, "apoe", version)
    _seed(app, _SEQ, "lipid", "1.0.0", category="heart", license="CC0-1.0")
    _seed(app, "eric-mods", "coffee", "1.0.0")
    _seed(app, "test-sheep", "wool", "1.0.0")
    app.state.repo.set_yanked(_SEQ, "apoe", "2.0.0", True)
    # The API's card keeps the prose last published, a yanked version's included; the store has the latest version's own.
    app.state.repo.set_module_readme(_SEQ, "apoe", "# apoe 1.1.0")
    app.state.repo.set_namespace_flags(_SEQ, featured=True)
    with app.state.repo.conn as conn:
        conn.execute("INSERT INTO namespace_aliases(name, target, retired_at) VALUES ('old-seq', ?, '2026-12-23')", (_SEQ,))
    hub = _Hub()
    _push(app, settings, hub)
    return hub


@pytest.fixture
def api(app, hub) -> RegistryClient:
    return RegistryClient("http://testserver", transport=sdk_transport(TestClient(app)))


@pytest.fixture
def offline(hub) -> RegistryClient:
    return RegistryClient(_STORE, "mk_live_secret", transport=hub)


#: What no copy of a catalog can say truly, and where the store names a file by its own URL.
_COUNTERS = set(EXCLUDED_CARD_FIELDS) - {"logo_url", "starred_by_me"}


def _comparable(body: dict) -> dict:
    out = {k: v for k, v in body.items() if k not in _COUNTERS | {"logo_url", "manifest_url"}}
    if "versions" in out:
        out["versions"] = [_comparable(v) for v in out["versions"]]
    return out


def test_every_read_says_what_the_api_says(api, offline) -> None:
    """Shape and content, field for field: a card, a detail, a version list, a manifest, the logs."""
    listed, mine = api.list_modules(), offline.list_modules()
    assert listed["total"] == mine["total"] == 3
    assert [_comparable(c) for c in mine["items"]] == [_comparable(c) for c in listed["items"]]
    assert all(set(a) == set(b) for a, b in zip(mine["items"], listed["items"], strict=True))
    for name in ("apoe", "lipid"):
        theirs, ours = api.get_module(_SEQ, name), offline.get_module(_SEQ, name)
        assert set(ours) == set(theirs) and _comparable(ours) == _comparable(theirs)
        assert ours["readme"].startswith(f"# {name}") and ours["stats"]["genes"] == ["APOE", "LPA", "TP53", "SOD2"]
        assert {ours[f] for f in _COUNTERS} == {None}
        assert ours["drafted_from"] is None  # the index does not carry it: cannot say, never "none"
        assert offline.manifest(_SEQ, name, "1.0.0") == api.manifest(_SEQ, name, "1.0.0")
        assert offline.logs(_SEQ, name, "1.0.0") == api.logs(_SEQ, name, "1.0.0")
    for page in (1, 2):
        theirs, ours = (c.versions(_SEQ, "apoe", page=page, per_page=2) for c in (api, offline))
        assert [_comparable(v) for v in ours.pop("items")] == [_comparable(v) for v in theirs.pop("items")]
        assert ours == theirs
    assert offline.resolve_version(_SEQ, "apoe", "latest") == "1.1.0"
    assert offline.server_version().format == api.server_version().format


@pytest.mark.parametrize("filters", [
    {"q": "LIPID"}, {"q": "nothing like it"}, {"category": "heart"}, {"license": "CC0-1.0"}, {"namespace": "eric-mods"},
    {"namespace": "test-sheep"}, {"namespace": "old-seq"}, {"namespace": "nobody"}, {"featured": True},
    {"featured": False}, {"group": "featured"}, {"group": "curated"}, {"group": "new"}, {"group": "all"},
    {"sort": "recent"}, {"genome_build": "GRCh37"}, {"has_frequencies": False}, {"weighting_declared": True},
    {"has_heritability": False}, {"has_condition_facts": True}, {"has_ancestry_panel": False},
    {"clin_sig": "pathogenic"}, {"owner": "antonkulaga"}, {"per_page": 1, "page": 2}, {"q": "apoe", "license": "CC0-1.0"},
])
def test_a_filter_keeps_what_the_api_keeps(api, offline, filters) -> None:
    theirs, ours = api.list_modules(**filters), offline.list_modules(**filters)
    named = [[(c["namespace"], c["name"]) for c in body["items"]] for body in (theirs, ours)]
    assert named[0] == named[1] and theirs["total"] == ours["total"]


@pytest.mark.parametrize("filters", [
    {"gene": "APOE"}, {"pgs_id": "PGS000001"}, {"sort": "downloads"}, {"sort": "popular"}, {"group": "popular"},
    {"group": "test"}, {"include_blacklisted": True},
])
def test_a_filter_the_index_cannot_apply_is_refused_and_not_ignored(offline, filters) -> None:
    with pytest.raises(StoreCannotAnswer, match=next(iter(filters))):
        offline.list_modules(**filters)


def test_what_is_not_there_is_the_apis_404(api, offline) -> None:
    for call in (lambda c: c.get_module(_SEQ, "nope"), lambda c: c.manifest(_SEQ, "apoe", "9.9.9"),
                 lambda c: c.manifest(_SEQ, "nope", "1.0.0"), lambda c: c._fetch_file(_SEQ, "apoe", "1.0.0", "secrets")):
        refused = []
        for client in (api, offline):
            with pytest.raises(RegistryError) as caught:
                call(client)
            refused.append((caught.value.status_code, "not_found" in str(caught.value.detail)))
        assert refused[0] == refused[1] == (404, True)


def test_a_download_is_the_one_the_api_gives(api, offline, hub, tmp_path) -> None:
    """Latest and an old and yanked version, by the current name and a retired one, the archive too."""
    trees = {}
    for where, client in (("api", api), ("store", offline)):
        for namespace, version in ((_SEQ, "latest"), (_SEQ, "2.0.0"), ("old-seq", "1.0.0")):
            dest = tmp_path / where / version
            client.download(namespace, "apoe", version, dest, include_inputs=True)
            client.get_tarball(namespace, "apoe", version, dest / "all.tar.gz")
            with tarfile.open(dest / "all.tar.gz") as tar:
                packed = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
            (dest / "all.tar.gz").unlink()
            files = {p.relative_to(dest).as_posix(): p.read_bytes() for p in dest.rglob("*") if p.is_file()}
            assert {"manifest.json", "weights.parquet", "README.md", "logo.png", "variants.csv"} <= set(files)
            trees.setdefault(where, []).append((files, packed))
    assert trees["api"] == trees["store"]
    assert not [r for r in hub.requests if "authorization" in r.headers]
    assert hub.fetched().count(f"sha0/data/{_SEQ}/apoe/1.1.0/manifest.json") == 1


def test_everything_that_writes_or_counts_is_refused_by_name(offline, tmp_path) -> None:
    (tmp_path / "module_spec.yaml").write_text("module: {name: apoe}\n")
    for call, named in (
        (lambda: offline.publish(_SEQ, "apoe", "3.0.0", tmp_path), "POST /modules/just-dna-seq/apoe/versions"),
        (lambda: offline.yank(_SEQ, "apoe", "1.0.0"), "yank"), (lambda: offline.star(_SEQ, "apoe"), "PUT .*star"),
        (lambda: offline.claim_namespace("mine"), "POST /namespaces"), (lambda: offline.whoami(), "whoami"),
        (lambda: offline.catalog_stats(), "GET /stats"), (lambda: offline.hint_gene(symbol="APOE"), "hint"),
        (lambda: offline.lookup_by_digest("sha256:0"), "lookup"), (lambda: offline.groups(), "groups"),
    ):
        with pytest.raises(StoreCannotAnswer, match=named):
            call()


def test_a_reader_keeps_to_one_commit_until_it_reads_the_index_again(app, settings, offline, hub, monkeypatch) -> None:
    """A version published meanwhile, and prose amended in place: neither half-appears."""
    assert offline.get_module(_SEQ, "lipid")["latest_version"] == "1.0.0"
    _seed(app, _SEQ, "lipid", "1.1.0")
    _push(app, settings, hub)
    assert offline.get_module(_SEQ, "lipid")["latest_version"] == "1.0.0"
    assert not [f for f in hub.fetched() if f.startswith("sha1/")]
    monkeypatch.setattr(store_module, "INDEX_SECONDS", -1.0)
    assert offline.get_module(_SEQ, "lipid")["latest_version"] == "1.1.0"


def _index(hub: _Hub, **changes) -> None:
    body = json.loads(hub.commits[-1][INDEX_FILE])
    hub.commit({INDEX_FILE: json.dumps(body | changes).encode()})


def test_a_store_of_another_format_is_refused_as_its_registry_would_be(hub, offline, tmp_path) -> None:
    server = json.loads(hub.commits[-1][INDEX_FILE])["server"]
    _index(hub, server=server | {"format": "0.3.0"})
    dest = tmp_path / "module"
    for call in (offline.assert_compatible, lambda: offline.download(_SEQ, "apoe", "latest", dest),
                 lambda: offline.get_tarball(_SEQ, "apoe", "1.0.0", dest),
                 lambda: offline.get_module(_SEQ, "apoe")):
        with pytest.raises(VersionMismatchError):
            call()
    assert not dest.exists()
    assert offline.list_modules()["total"] == 3  # the index is not in that format, and says so
    knowingly = RegistryClient(_STORE, transport=hub, check_version=False)
    assert knowingly.download(_SEQ, "apoe", "latest", dest).identity.version == "1.1.0"


def test_a_later_index_is_read_and_one_of_another_shape_is_refused(hub) -> None:
    """A field added at any level is no break: `index_schema` moves for one that is."""
    def grown(node):
        if isinstance(node, dict):
            return {k: grown(v) for k, v in node.items()} | ({"added_later": 1} if "name" in node or "mode" in node
                                                             or "version" in node or "commercial_use" in node else {})
        return [grown(v) for v in node] if isinstance(node, list) else node

    body = json.loads(hub.commits[-1][INDEX_FILE])
    later = grown(body) | {"added_later": 1}
    assert json.dumps(later).count("added_later") >= 10
    assert CatalogIndex.model_validate(later) == CatalogIndex.model_validate(body)
    _index(hub, index_schema=2)
    with pytest.raises(RegistryError, match="schema 2"):
        RegistryClient(_STORE, transport=hub).list_modules()


def test_a_store_that_is_not_one_says_so(hub) -> None:
    hub.commits = [{"README.md": b"some dataset"}]
    with pytest.raises(RegistryError, match="not a registry's store"):
        RegistryClient(_STORE, transport=hub).list_modules()
    with pytest.raises(RegistryError, match="401"):
        RegistryClient("hf://datasets/org/private", transport=hub).list_modules()
    for name in ("repo", "a/b/c", "https://huggingface.co/org/repo", ""):
        with pytest.raises(ValueError, match="org/repo"):
            StoreTransport(name)
    with pytest.raises(ValueError, match="already"):
        RegistryClient(_STORE, store="org/repo")


@pytest.mark.parametrize("name", ["weights.parquet", "README.md", "variants.csv"])
def test_a_changed_file_is_never_handed_over(hub, offline, tmp_path, name) -> None:
    hub.commit({f"data/{_SEQ}/apoe/1.0.0/{name}": b"tampered"})
    with pytest.raises(IntegrityError):
        offline.download(_SEQ, "apoe", "1.0.0", tmp_path / "d", include_inputs=True)
    with pytest.raises(IntegrityError):
        offline.get_tarball(_SEQ, "apoe", "1.0.0", tmp_path / "t.tar.gz")
    assert not (tmp_path / "t.tar.gz").exists()


def test_a_manifest_swapped_for_another_versions_is_refused(hub, offline, tmp_path) -> None:
    hub.commit({f"data/{_SEQ}/apoe/1.0.0/manifest.json": hub.commits[-1][f"data/{_SEQ}/apoe/1.1.0/manifest.json"]})
    with pytest.raises(IntegrityError, match="index"):
        offline.manifest(_SEQ, "apoe", "1.0.0")


def test_a_missing_parquet_fails_the_archive_and_a_missing_input_does_not(hub, offline, tmp_path) -> None:
    folder = f"data/{_SEQ}/apoe/1.0.0"
    del hub.commits[-1][f"{folder}/variants.csv"]
    offline.get_tarball(_SEQ, "apoe", "1.0.0", tmp_path / "t.tar.gz")
    del hub.commits[-1][f"{folder}/weights.parquet"]
    with pytest.raises(IntegrityError, match="has none"):
        offline.get_tarball(_SEQ, "apoe", "1.0.0", tmp_path / "u.tar.gz")


# ── Behind a registry ─────────────────────────────────────────────────────────


@pytest.fixture
def registry(app, hub) -> _Down:
    return _Down(sdk_transport(TestClient(app)))


@pytest.fixture
def both(registry, hub) -> RegistryClient:
    return RegistryClient("http://testserver", "mk_live_secret", transport=registry,
                          store=StoreTransport("org/repo", transport=hub))


def test_a_registry_that_answers_is_the_only_one_asked(both, hub, tmp_path) -> None:
    both.download(_SEQ, "apoe", "latest", tmp_path)
    with pytest.raises(RegistryError, match="404"):
        both.get_module(_SEQ, "nope")
    both.list_modules(gene="APOE")
    assert hub.requests == [] and both.answered_by_store == 0


@pytest.mark.parametrize("failure", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), 502, 503, 504])
def test_a_registry_that_does_not_is_read_from_its_store_which_is_said(
    both, registry, tmp_path, caplog, failure
) -> None:
    registry.failure = failure
    manifest = both.download(_SEQ, "apoe", "latest", tmp_path)
    assert manifest.identity.version == "1.1.0" and (tmp_path / "weights.parquet").is_file()
    assert both.answered_by_store > 3
    said = [r.getMessage() for r in caplog.records if r.name == "registry.client"]
    assert len(said) == 1 and "org/repo" in said[0] and "testserver" in said[0]
    assert registry.asked == 1  # and then left alone for a while


def test_the_registry_is_asked_again_and_its_own_version_checked(both, registry, monkeypatch) -> None:
    """The store passed the version check while the registry was away; that is not the registry's pass."""
    registry.failure = httpx.ConnectError("refused")
    both.assert_compatible()
    assert not both._compat_checked
    registry.failure = None
    monkeypatch.setattr(both._fallback, "_ask_again_at", 0.0)
    answered = both.answered_by_store
    both.assert_compatible()
    assert both._compat_checked and both.answered_by_store == answered


def test_nothing_is_written_on_what_the_store_said(both, registry, tmp_path) -> None:
    """The registry is back between the check and the upload, and may be another deployment."""
    (tmp_path / "module_spec.yaml").write_text("module: {name: apoe}\n")
    registry.failure = httpx.ConnectError("refused")
    both.assert_compatible()
    registry.failure, asked = None, registry.asked
    with pytest.raises(StoreCannotAnswer, match="nothing was sent"):
        both.publish(_SEQ, "apoe", "3.0.0", tmp_path)
    assert registry.asked == asked


def test_when_neither_answers_the_registrys_failure_is_the_one_reported(both, registry, hub) -> None:
    registry.failure, hub.down = httpx.ConnectError("refused"), True
    with pytest.raises(httpx.ConnectError, match="refused") as caught:
        both.list_modules()
    assert "org/repo" in caught.value.__notes__[0] and both.answered_by_store == 0
    registry.failure = 502
    with pytest.raises(RegistryError, match="502"):
        both.list_modules()
    hub.down, registry.failure = False, httpx.ConnectError("refused")
    with pytest.raises(httpx.ConnectError):  # a filter only the registry has
        both.list_modules(gene="APOE")
    with pytest.raises(httpx.ConnectError):  # not the store's to answer at all
        both.groups()


# ── The CLI ───────────────────────────────────────────────────────────────────


def test_the_cli_reads_a_store_and_refuses_a_write_plainly(hub, tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("REGISTRY_STORE", raising=False)
    monkeypatch.setattr(client_cli, "_client", lambda _u, _t, **_k: client_cli._CliClient(_STORE, transport=hub))
    run = CliRunner()
    listed = run.invoke(client_cli.app, ["list"])
    assert listed.exit_code == 0 and f"{_SEQ}/apoe@1.1.0" in listed.output and "None" not in listed.output
    got = run.invoke(client_cli.app, ["download", _SEQ, "apoe", "latest", str(tmp_path / "d")])
    assert got.exit_code == 0 and (tmp_path / "d" / "weights.parquet").is_file(), got.output
    refused = run.invoke(client_cli.app, ["list", "--gene", "APOE"])
    assert refused.exit_code == 1 and "gene" in refused.output and "Traceback" not in refused.output


def test_the_cli_takes_the_store_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("REGISTRY_STORE", "org/repo")
    monkeypatch.delenv("REGISTRY_URL", raising=False)
    with client_cli._client("http://registry.invalid", None) as c:
        assert c._fallback is not None and c._fallback._store.repo == "org/repo"
    with client_cli._client(_STORE, None) as c:
        assert c._fallback is None
    assert CliRunner().invoke(client_cli.app, ["ui", "--url", _STORE]).exit_code == 2


def test_the_polygons_own_listing_is_its_stores(tmp_path) -> None:
    """There the test namespaces are the catalog."""
    box = Settings(mode="test", db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "art")
    app = create_app(box)
    _seed(app, "test-sheep", "wool", "1.0.0")
    hub = _Hub()
    _push(app, box, hub)
    offline = RegistryClient(_STORE, transport=hub, expect_mode="test")
    offline.assert_compatible()
    assert [c["name"] for c in offline.list_modules()["items"]] == ["wool"]
