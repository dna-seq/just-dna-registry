"""A download from a server whose store is a hub: `/files/` answers a redirect, and only a client that follows one may
be sent it. Through 0.40 `RegistryClient` did not, so `download()` kept the redirect's empty body as the file."""

import httpx
import pytest
from conftest import seed_into
from fastapi.testclient import TestClient
from just_dna_format.integrity import verify_manifest
from sdk_transport import sdk_transport

from just_dna_registry.client import RegistryClient
from just_dna_registry.version import follows_redirects

_HUB = "https://hub.invalid"


class _ServerAndHub(httpx.BaseTransport):
    """The registry in process, and the hub its redirects name."""

    def __init__(self, app, tc: TestClient) -> None:
        self.api, self.storage = sdk_transport(tc), app.state.storage
        self.seen: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "hub.invalid":
            return self.api.handle_request(request)
        self.seen.append(request)
        namespace, name, version, rel = request.url.path.lstrip("/").split("/", 3)
        return httpx.Response(200, content=self.storage.read_file(f"{namespace}/{name}/{version}", rel))


@pytest.fixture
def world(app, monkeypatch) -> _ServerAndHub:
    repo = app.state.repo
    repo.add_namespace("just-dna-seq", repo.create_account("owner"))
    seed_into(app, "just-dna-seq", "apoe", "1.0.0", genes=["APOE"], categories=["longevity"])
    monkeypatch.setattr(app.state.storage, "file_url", lambda key, name: f"{_HUB}/{key}/{name}", raising=False)
    return _ServerAndHub(app, TestClient(app, follow_redirects=False))


def _download(world: _ServerAndHub, dest, advertised: str) -> None:
    with RegistryClient("http://testserver", "mk_live_secret", transport=world) as c:
        c._http.headers["X-Registry-Client-Version"] = advertised
        verify_manifest(dest, c.download("just-dna-seq", "apoe", "latest", dest))


def test_a_client_that_follows_is_redirected_and_sends_the_hub_no_key(world, tmp_path) -> None:
    _download(world, tmp_path, "0.41.0")
    assert len(world.seen) == 3  # the artifact's files
    assert not [r for r in world.seen if "authorization" in r.headers]


@pytest.mark.parametrize("advertised", ["0.40.1", "0.7.1", "0.0.0+unknown", "nonsense"])
def test_a_client_that_does_not_is_served_the_bytes(world, tmp_path, advertised) -> None:
    _download(world, tmp_path, advertised)
    assert world.seen == []


def test_anyone_else_is_redirected(world, app) -> None:
    """A browser, curl, another library: the documented answer, and it names no client version."""
    tc = TestClient(app, follow_redirects=False)
    path = "/api/v1/modules/just-dna-seq/apoe/versions/1.0.0/files/weights.parquet"
    assert tc.get(path).status_code == 302
    assert follows_redirects(None) and follows_redirects("0.41.0") and follows_redirects("1.0.0")
    assert not follows_redirects("0.40.9")
