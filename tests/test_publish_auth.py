"""Auth, publish (server-side recompile), and yank contract tests (SPEC §8.6–§8.9, §13)."""

import io
import tarfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from just_dna_format.integrity import verify_manifest
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.api.routers.publish import _publish_http_error
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect
from just_dna_registry.services import claims as claims_service
from just_dna_registry.services.publish import PublishError, publish_version
from just_dna_registry.storage.base import version_key

# A self-contained spec: variants carry positions, so publish compiles with resolve_with_ensembl
# off (the app fixture's default) — no Ensembl reference needed.
_MODULE_YAML = """\
schema_version: "1.0"
module:
  name: {name}
  title: Coronary
  description: Coronary artery disease risk
  report_title: Coronary
  icon: heart
  color: "#db2828"
genome_build: GRCh38
"""
_VARIANTS = (
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
)
_STUDIES = "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,1,T,0.05,E,U\n"


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _spec_files(name: str, *, with_studies: bool = True, studies: str = _STUDIES) -> list[tuple]:
    files = [
        ("files", ("module_spec.yaml", _MODULE_YAML.format(name=name).encode(), "text/yaml")),
        ("files", ("variants.csv", _VARIANTS.encode(), "text/csv")),
    ]
    if with_studies:
        files.append(("files", ("studies.csv", studies.encode(), "text/csv")))
    return files


def _publish(client, key, namespace, name, version, *, with_studies=True,
             studies=_STUDIES, extra_headers=None):
    return client.post(
        f"/api/v1/modules/{namespace}/{name}/versions",
        data={"version": version, "changelog": "initial"},
        files=_spec_files(name, with_studies=with_studies, studies=studies),
        headers={**_auth(key), **(extra_headers or {})},
    )


# ── Auth ────────────────────────────────────────────────────────────────────


def test_whoami_requires_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/whoami").status_code == 401
    assert client.get("/api/v1/auth/whoami", headers=_auth("bogus")).status_code == 401


def test_whoami_ok(client: TestClient, api_key: str) -> None:
    body = client.get("/api/v1/auth/whoami", headers=_auth(api_key)).json()
    assert body == {
        "account": "antonkulaga", "namespaces": ["just-dna-seq"],
        "type": "user", "display_name": None, "avatar_url": None,
        "funding_url": None, "email": None, "site_admin": False,
        "member_of": [], "orgs": [],  # 0.32: an owner with no memberships reaches nothing else
    }


# ── Publish guards ────────────────────────────────────────────────────────────


def test_publish_requires_auth(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"},
        files=_spec_files("coronary"),
    )
    assert resp.status_code == 401


def test_publish_rejects_unowned_namespace(client: TestClient, api_key: str) -> None:
    resp = _publish(client, api_key, "someone-else", "coronary", "1.0.0")
    assert resp.status_code == 403
    assert resp.json()["detail"] == "insufficient_capability"


def test_publish_rejects_bad_version(client: TestClient, api_key: str) -> None:
    resp = _publish(client, api_key, "just-dna-seq", "coronary", "not-semver")
    assert resp.status_code == 422
    assert resp.json()["detail"] == "invalid_version"


def test_publish_rejects_existing_version(
    client: TestClient, api_key: str, seed: Callable[..., ModuleManifest]
) -> None:
    seed("just-dna-seq", "coronary", "1.0.0", genes=["LPA"], categories=["cardio"],
         created_at="2025-03-01T00:00:00Z")
    resp = _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0")
    assert resp.status_code == 409
    assert resp.json()["detail"] == "version_exists"


def test_publish_invalid_spec_returns_422(client: TestClient, api_key: str) -> None:
    # Missing the mandatory studies.csv -> rejected before/at validation.
    resp = _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0", with_studies=False)
    assert resp.status_code == 422
    assert "detail" in resp.json()


def _newer_format() -> str:
    """One patch above what this process runs — computed, never written down (S18)."""
    from just_dna_registry.version import VersionInfo

    installed = VersionInfo.local().format
    assert installed is not None
    major, minor, patch = (int(part) for part in installed.split("."))
    return f"{major}.{minor}.{patch + 1}"


_UNKNOWN_COLUMN_STUDIES = (
    "rsid,pmid,population,p_value,conclusion,study_design,not_a_column_here\n"
    "rs4244285,1,T,0.05,E,U,x\n"
)


def test_a_publish_refused_over_the_schema_says_what_format_it_graded_against(
    client: TestClient, api_key: str
) -> None:
    """S18's refusal at the door that costs the most: `/check` reports, but publish is the loss.

    A column the instance does not know is rejected in pydantic's words for a typo, so a publisher
    whose format is newer than the server's is sent looking for a misspelling that is not there.
    The advisory is derived from the two version strings — never from the findings, which cannot
    tell the two causes apart — so it rides on the refusal without reading it.
    """
    resp = _publish(
        client, api_key, "just-dna-seq", "coronary", "1.0.0",
        studies=_UNKNOWN_COLUMN_STUDIES,
        extra_headers={"X-Format-Version": _newer_format()},
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "invalid_spec"
    assert any("not_a_column_here" in line for line in detail["errors"]), detail["errors"]
    assert "just-dna-format skew" in detail["format_advisory"]


def test_a_publish_refusal_carries_no_advisory_without_a_gap(
    client: TestClient, api_key: str
) -> None:
    """Same refusal, matched versions: the note is absent, so its presence stays informative."""
    resp = _publish(
        client, api_key, "just-dna-seq", "coronary", "1.0.0", studies=_UNKNOWN_COLUMN_STUDIES
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error"] == "invalid_spec"
    assert "format_advisory" not in detail


def test_publish_rejects_duplicate_content_under_other_name(
    client: TestClient, api_key: str
) -> None:
    # Identical variant/study data under a *different* name must be refused (409 duplicate_content),
    # naming where it already lives. The module name is baked into the compiled parquets, so
    # `artifact.digest` differs across names — the check keys on the name-independent data-input
    # signature instead. The registry recompiles both, so that signature is server-produced/trusted.
    first = _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0")
    assert first.status_code == 201

    dup = _publish(client, api_key, "just-dna-seq", "cardio", "1.0.0")
    assert dup.status_code == 409
    detail = dup.json()["detail"]
    assert detail["error"] == "duplicate_content"
    assert "just-dna-seq/coronary@1.0.0" in detail["errors"][0]


def test_publish_allows_same_content_new_version_same_module(
    client: TestClient, api_key: str
) -> None:
    # A digest collision under the *same* `(namespace, name)` is fine — a later version whose
    # content happens to be unchanged is a legitimate republish, not a cross-name duplicate.
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0").status_code == 201
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.1").status_code == 201


def test_publish_name_mismatch_returns_422(client: TestClient, api_key: str) -> None:
    # module_spec.yaml says name=coronary but the path says lipids.
    resp = client.post(
        "/api/v1/modules/just-dna-seq/lipids/versions",
        data={"version": "1.0.0"},
        files=_spec_files("coronary"),
        headers=_auth(api_key),
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "name_mismatch"


# ── Publish end-to-end (server-side recompile) ────────────────────────────────


def test_publish_compiles_indexes_and_serves(client: TestClient, api_key: str, tmp_path) -> None:
    resp = _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0")
    assert resp.status_code == 201, resp.text
    manifest = resp.json()
    assert manifest["identity"]["canonical_id"] == "just-dna-seq/coronary@1.0.0"
    assert manifest["owner"] == "antonkulaga"
    assert manifest["compilation"]["compile_success"] is True
    assert manifest["compilation"]["compiled_by"] == "marketplace-server"
    assert manifest["stats"]["genes"] == ["CYP2C19"]

    # It now appears in the catalog with the right latest version.
    listing = client.get("/api/v1/modules").json()
    card = next(i for i in listing["items"] if i["name"] == "coronary")
    assert card["latest_version"] == "1.0.0"

    # Download + integrity-verify the compiled artifact end to end.
    base = "/api/v1/modules/just-dna-seq/coronary/versions/1.0.0"
    listing = client.get(f"{base}/download").json()
    module_dir = tmp_path / "install"
    module_dir.mkdir()
    for f in listing["files"]:
        (module_dir / f["name"]).write_bytes(client.get(f"{base}/files/{f['name']}").content)
    full = ModuleManifest.model_validate(client.get(f"{base}/manifest").json())
    verify_manifest(module_dir, full)  # digests match + trusted compiled_by


def test_publish_immutability_second_time_409(client: TestClient, api_key: str) -> None:
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0").status_code == 201
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0").status_code == 409


def test_a_publish_that_finishes_second_cannot_overwrite_the_version_that_finished_first(
    app, client: TestClient, api_key: str, tmp_path: Path
) -> None:
    """The route asks `version_exists` before minutes of compiling, so two requests for one version
    can both pass it (S26: a retry after a proxy dropped the first response). Before `_COMMIT_LOCK`
    the second one stored its bytes over the first's indexed version and then 500'd on the insert.

    Driven at the service, because that is exactly what the second request is once it has passed the
    route's check: a `publish_version` call for a version indexed while it ran. The second upload
    differs (a readme and a logo), so an overwrite is visible in the bytes, not only in the status.
    """
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0").status_code == 201
    base = "/api/v1/modules/just-dna-seq/coronary/versions/1.0.0"
    indexed = ModuleManifest.model_validate(client.get(f"{base}/manifest").json())

    late = {name: data for _, (name, data, _) in _spec_files("coronary")}
    late |= {"README.md": b"# the late writer\n", "logo.png": b"\x89PNG late"}
    with pytest.raises(PublishError) as refused:
        publish_version(
            repo=app.state.repo, storage=app.state.storage, settings=app.state.settings,
            namespace="just-dna-seq", name="coronary", version="1.0.0", changelog="late",
            owner="antonkulaga", files=late,
        )
    assert refused.value.detail == "version_exists"
    # Same wire shape as the route's early check, so a client cannot tell the two apart by timing.
    http = _publish_http_error(refused.value)
    assert (http.status_code, http.detail) == (409, "version_exists")

    key = version_key("just-dna-seq", "coronary", "1.0.0")
    storage = app.state.storage
    assert not storage.exists(key, "README.md") and not storage.exists(key, "logo.png")
    module_dir = tmp_path / "install"
    module_dir.mkdir()
    for f in indexed.artifact.files:
        (module_dir / f.name).write_bytes(storage.read_file(key, f.name))
    assert indexed.artifact.files, "an empty file list would verify vacuously"
    verify_manifest(module_dir, indexed)
    stored = ModuleManifest.model_validate_json(storage.read_file(key, "manifest.json"))
    assert stored.artifact.digest == indexed.artifact.digest


def test_a_publish_waits_for_another_publishs_claims_rather_than_failing_on_the_database_lock(
    app, client: TestClient, api_key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 0.37.0 sweep on the polygon (2026-12-12): four workers, one connection each, and vo2max failed
    with `database is locked` in `upsert_module`, under `_COMMIT_LOCK`. The write lock was held by another
    worker's `store_claims`, which ran outside that lock: 3,186 claims take 0.03 s alone and 15.8 s beside
    three CPU-bound threads, because `executemany` gives the GIL up on every row, so the transaction
    outlived SQLite's 5 s busy timeout.

    Two publishes of one module on two connections, the second with a short busy timeout. The first is
    held inside its claims transaction until the second has computed its projection (the last step before
    the lock), then for longer than that timeout. Outside the lock the second meets the database lock and
    fails; inside it, the second waits on the lock and publishes."""
    assert _publish(client, api_key, "just-dna-seq", "coronary", "1.0.0").status_code == 201
    settings = app.state.settings
    second_repo = Repository(connect(settings.db_path))
    second_ready = threading.Event()

    project = claims_service.project

    def project_then_signal(*args: object, **kwargs: object) -> object:
        projection = project(*args, **kwargs)
        if threading.current_thread().name == "second":
            # Short from here on, where the test's subject starts. The reads before it are outside the commit lock and
            # wait out the other publish's commits, which took over 200 ms on a loaded box (0.39.3's and 0.40.0's
            # suites); the servers allow 5 s.
            second_repo.conn.execute("PRAGMA busy_timeout = 200")
            second_ready.set()
        return projection

    drop = Repository._drop_claims_of_superseded

    def held_inside_the_claims_transaction(self: Repository, version_id: int) -> None:
        drop(self, version_id)
        if threading.current_thread().name == "first":
            assert self.conn.in_transaction, "the hold must be inside the write, or it proves nothing"
            assert second_ready.wait(120), "the second publish never reached its claims projection"
            time.sleep(1.0)  # five times the second connection's busy timeout

    monkeypatch.setattr(claims_service, "project", project_then_signal)
    monkeypatch.setattr(Repository, "_drop_claims_of_superseded", held_inside_the_claims_transaction)

    files = {name: data for _, (name, data, _) in _spec_files("coronary")}
    outcome: dict[str, object] = {}

    def run(label: str, repo: Repository, version: str) -> None:
        try:
            outcome[label] = publish_version(
                repo=repo, storage=app.state.storage, settings=settings,
                namespace="just-dna-seq", name="coronary", version=version, changelog=label,
                owner="antonkulaga", files=files,
            )
        except Exception as exc:  # noqa: BLE001 - the failure is the assertion's subject
            outcome[label] = exc

    first = threading.Thread(target=run, args=("first", app.state.repo, "1.0.1"), name="first")
    second = threading.Thread(target=run, args=("second", second_repo, "1.0.2"), name="second")
    first.start()
    second.start()
    first.join(300)
    second.join(300)
    second_repo.conn.close()

    # What each thread ended on: this failed once on a loaded box (0.39.3's suite) and said only `False`.
    assert second_ready.is_set(), outcome
    assert isinstance(outcome["first"], ModuleManifest), outcome["first"]
    assert isinstance(outcome["second"], ModuleManifest), outcome["second"]
    versions = {r["version"] for r in app.state.repo.list_all_versions("just-dna-seq")}
    assert {"1.0.0", "1.0.1", "1.0.2"} <= versions



def _spec_archive(name: str, *extra: tuple[str, bytes]) -> bytes:
    """The same three files `_spec_files` sends loose, packed as one `.tar.gz`, plus extras."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for _, (member, data, _) in _spec_files(name):
            info = tarfile.TarInfo(member)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for member, data in extra:
            info = tarfile.TarInfo(member)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


_LOGO = b"\x89PNG\r\n\x1a\n a logo"


def test_publish_takes_an_archive_and_carries_the_logo_the_loose_form_carries(
    client: TestClient, api_key: str
) -> None:
    """S25: the compressed form of `/versions` publishes the same module the loose form does.

    Until 0.27 `/versions` took only loose parts, so a spec over the transfer bound went through
    `/versions/import` and three panels published with no logo. The logo is the assertion because it
    is the file a spec-only filter would drop, and the one the reporter lost. Same module, two
    versions, so `409 duplicate_content` does not intervene and the identities can be compared.
    """
    base = "/api/v1/modules/just-dna-seq/coronary/versions"
    loose = client.post(
        base,
        data={"version": "1.0.0", "changelog": "loose"},
        files=[*_spec_files("coronary"), ("files", ("logo.png", _LOGO, "image/png"))],
        headers=_auth(api_key),
    )
    assert loose.status_code == 201, loose.text
    packed = client.post(
        base,
        data={"version": "1.0.1", "changelog": "packed"},
        files={"archive": ("spec.tar.gz", _spec_archive("coronary", ("logo.png", _LOGO)),
                           "application/gzip")},
        headers=_auth(api_key),
    )
    assert packed.status_code == 201, packed.text

    a, b = loose.json(), packed.json()
    assert a["logo"] is not None and b["logo"] is not None
    assert (b["logo"]["name"], b["logo"]["sha256"]) == (a["logo"]["name"], a["logo"]["sha256"])
    assert b["content_signature"] == a["content_signature"]
    assert {e["name"] for e in b["inputs"]} == {e["name"] for e in a["inputs"]} != set()
    assert client.get(f"{base}/1.0.1/files/logo.png").content == _LOGO


def test_publish_refuses_loose_parts_and_an_archive_together(client: TestClient, api_key: str) -> None:
    """Which of two specs to publish is the author's call, never a guess; nothing is spent on it."""
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/versions",
        data={"version": "1.0.0"},
        files=[*_spec_files("coronary"),
               ("archive", ("spec.tar.gz", _spec_archive("coronary"), "application/gzip"))],
        headers=_auth(api_key),
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "ambiguous_upload"
    assert client.get("/api/v1/modules/just-dna-seq/coronary/versions/1.0.0/manifest").status_code == 404

# ── Yank ──────────────────────────────────────────────────────────────────────


def test_yank_hides_version_from_latest(
    client: TestClient, api_key: str, seed: Callable[..., ModuleManifest]
) -> None:
    seed("just-dna-seq", "longevity_variants_2026", "1.0.0", genes=["CGAS"],
         categories=["x"], created_at="2025-01-01T00:00:00Z")
    seed("just-dna-seq", "longevity_variants_2026", "2.0.0", genes=["CGAS"],
         categories=["x"], created_at="2025-06-01T00:00:00Z")
    base = "/api/v1/modules/just-dna-seq/longevity_variants_2026"
    assert client.post(f"{base}/versions/2.0.0/yank", headers=_auth(api_key)).json()["yanked"] is True
    assert client.get(base).json()["latest_version"] == "1.0.0"
    client.post(f"{base}/versions/2.0.0/yank", json={"yanked": False}, headers=_auth(api_key))
    assert client.get(base).json()["latest_version"] == "2.0.0"


def test_yank_unknown_version_404(client: TestClient, api_key: str) -> None:
    resp = client.post(
        "/api/v1/modules/just-dna-seq/ghost/versions/1.0.0/yank", headers=_auth(api_key)
    )
    assert resp.status_code == 404
