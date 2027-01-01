"""`get_tarball` and `download` put nothing at `dest` that the manifest does not vouch for, and leave what was there.

Each change is made in the registry's own storage, after the publish: a file altered or lost there is what a client can
catch. A sender who rewrites the manifest too is not, without a signature."""

import io
import json
import tarfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from just_dna_format.integrity import IntegrityError, sha256_bytes
from just_dna_format.manifest import FileEntry
from sdk_transport import sdk_transport

from just_dna_registry.bundle import verify_archive
from just_dna_registry.client import RegistryClient, RegistryError
from just_dna_registry.db.counts import Counts

_NS, _NAME, _V = "just-dna-seq", "apoe", "1.0.0"
#: The top level of a manifest compiled by format 0.5.1, read from `eric-mods/lactose_tolerance@1.0.0` on production.
_KEYS_0_5 = {
    "manifest_version", "schema_version", "identity", "display", "genome_build", "curator", "method", "license", "owner",
    "authors", "authorship", "created_at", "published_at", "stats", "compilation", "frequency", "gene_metrics",
    "literature", "sources", "inputs", "content_signature", "artifact", "logs", "provenance", "panel", "logo", "signature",
}


@pytest.fixture
def folder(app, settings, seed) -> Path:
    """The version's folder in the registry's storage, holding every file its manifest names."""
    manifest = seed(_NS, _NAME, _V, genes=["APOE"], categories=["longevity"], created_at="2026-01-01T00:00:00Z")
    prose = b"# apoe"
    manifest.readme = FileEntry(name="README.md", sha256=sha256_bytes(prose), size=len(prose))
    app.state.storage.store_module(f"{_NS}/{_NAME}/{_V}", {"README.md": prose, "variants.csv": f"{_NS}/{_NAME}@{_V}:inputs".encode()})
    app.state.repo.set_version_manifest(_NS, _NAME, _V, manifest.model_dump_json())
    return Path(settings.local_storage_dir) / _NS / _NAME / _V


@pytest.fixture
def sdk(app, folder) -> RegistryClient:
    return RegistryClient("http://testserver", transport=sdk_transport(TestClient(app, raise_server_exceptions=False)))


@pytest.fixture
def out(tmp_path) -> Path:
    """An empty folder of the caller's: the registry under test keeps its own files in `tmp_path`."""
    (tmp_path / "out").mkdir()
    return tmp_path / "out"


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _parquet(folder: Path) -> Path:
    return next(folder.glob("*.parquet"))


def test_what_arrives_whole_is_what_was_sent(sdk, app, out) -> None:
    sent = TestClient(app).get(f"/api/v1/modules/{_NS}/{_NAME}/versions/{_V}/download", params={"format": "tarball"}).content
    path = sdk.get_tarball(_NS, _NAME, _V, out / "new" / "a.tar.gz")
    with tarfile.open(path) as got, tarfile.open(fileobj=io.BytesIO(sent)) as raw:
        assert {m.name: got.extractfile(m).read() for m in got} == {m.name: raw.extractfile(m).read() for m in raw}
    assert _tree(out) == {"new/a.tar.gz": path.read_bytes()}, "nothing of the check is left beside it"
    (out / "m").mkdir()
    (out / "m" / "mine.txt").write_text("the caller's")
    sdk.download(_NS, _NAME, _V, out / "m", include_inputs=True)
    sdk.download(_NS, _NAME, _V, out / "fresh", include_inputs=True)
    assert _tree(out / "m") == _tree(out / "fresh") | {"mine.txt": b"the caller's"}
    assert {"manifest.json", "README.md", "variants.csv"} < set(_tree(out / "fresh"))
    assert sorted(p.name for p in out.iterdir()) == ["fresh", "m", "new"]


@pytest.mark.parametrize("name", ["parquet", "README.md", "variants.csv"])
def test_a_file_changed_in_storage_reaches_no_dest(sdk, folder, out, name) -> None:
    sdk.download(_NS, _NAME, _V, out / "m", include_inputs=True)
    sdk.get_tarball(_NS, _NAME, _V, out / "a.tar.gz")
    before = _tree(out)
    target = _parquet(folder) if name == "parquet" else folder / name
    target.write_bytes(target.read_bytes() + b"x")
    for there, anew in ((out / "a.tar.gz", out / "b.tar.gz"), (out / "m", out / "n")):
        for dest in (there, anew):
            with pytest.raises(IntegrityError, match=target.name):
                if dest.name.endswith(".gz"):
                    sdk.get_tarball(_NS, _NAME, _V, dest)
                else:
                    sdk.download(_NS, _NAME, _V, dest, include_inputs=True)
        assert not anew.exists()
    assert _tree(out) == before


def test_a_parquet_lost_from_storage_refuses_and_a_lost_input_does_not(sdk, app, folder, out, monkeypatch) -> None:
    (folder / "variants.csv").unlink()
    sdk.get_tarball(_NS, _NAME, _V, out / "a.tar.gz")
    counted: list[tuple] = []
    monkeypatch.setattr(Counts, "add", lambda *a: counted.append(a))
    lost = _parquet(folder)
    lost.unlink()
    with pytest.raises(RegistryError) as caught:
        sdk.get_tarball(_NS, _NAME, _V, out / "b.tar.gz")
    assert caught.value.status_code == 500 and "artifact_file_missing" in str(caught.value.detail) and lost.name in str(caught.value.detail)
    assert counted == [], "an archive nobody got is not a download"
    with pytest.raises(RegistryError):
        sdk.download(_NS, _NAME, _V, out / "m")
    assert [p.name for p in out.iterdir()] == ["a.tar.gz"]


def test_an_older_manifest_is_verified_by_a_client_that_skips_the_version_check(app, folder, out) -> None:
    """How just-dna-lite installs across formats: `check_version=False`, a manifest of its own format or older."""
    document = json.loads(app.state.repo.get_manifest_json(_NS, _NAME, _V))
    old = {k: v for k, v in document.items() if k in _KEYS_0_5}
    assert set(document) - set(old), "the shape is no longer older than this format's: nothing is tested"
    app.state.repo.set_version_manifest(_NS, _NAME, _V, json.dumps(old))
    client = RegistryClient("http://testserver", transport=sdk_transport(TestClient(app)), check_version=False)
    with tarfile.open(client.get_tarball(_NS, _NAME, _V, out / "a.tar.gz")) as tar:
        assert json.loads(tar.extractfile("manifest.json").read()) == old
    _parquet(folder).write_bytes(b"other")
    with pytest.raises(IntegrityError):
        client.get_tarball(_NS, _NAME, _V, out / "b.tar.gz")


def _archive(members: dict[str, bytes], link: str | None = None) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        if link is not None:
            info = tarfile.TarInfo(link)
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/hostname"
            tar.addfile(info)
    return buf.getvalue()


def test_an_archive_a_server_should_never_send_is_refused(app, sdk, folder, out) -> None:
    """Cut short, not an archive, with no manifest, short of a parquet, or holding what the manifest does not name."""
    whole = sdk.get_tarball(_NS, _NAME, _V, out / "a.tar.gz").read_bytes()
    with tarfile.open(fileobj=io.BytesIO(whole)) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar}
    parquet = _parquet(folder).name
    unread = json.loads(files["manifest.json"]) | {"identity": None}
    bad = {
        "cut": whole[: len(whole) // 2], "text": b"<html>busy</html>", "empty": b"",
        "no manifest": _archive({k: v for k, v in files.items() if k != "manifest.json"}),
        "no parquet": _archive({k: v for k, v in files.items() if k != parquet}),
        "extra": _archive(files | {"extra.txt": b"x"}), "outside": _archive(files | {"../out.txt": b"x"}),
        "absolute": _archive(files | {"/tmp/out.txt": b"x"}),
        "link": _archive({k: v for k, v in files.items() if k != parquet}, link=parquet),
        "unreadable manifest": _archive(files | {"manifest.json": json.dumps(unread).encode()}),
    }
    for what, content in bad.items():
        answer = httpx.MockTransport(lambda request, content=content: httpx.Response(200, content=content))
        with pytest.raises(IntegrityError, match=f"{_NS}/{_NAME}@{_V}"):
            RegistryClient("http://testserver", transport=answer).get_tarball(_NS, _NAME, _V, out / "b.tar.gz")
            pytest.fail(f"{what}: accepted")
        assert [p.name for p in out.iterdir()] == ["a.tar.gz"], what
    (out / "w").mkdir()
    assert verify_archive(_archive(files), out / "w").identity.name == _NAME


@pytest.mark.parametrize("held", [[{"name": "maps/later.bin"}], {"name": "maps/later.bin"}])
def test_a_kind_of_file_a_later_format_attests_is_checked_and_not_refused(sdk, out, held) -> None:
    """A published client keeps this rule for good: format 0.6 added `derived` and `readme`, and another will add more."""
    with tarfile.open(sdk.get_tarball(_NS, _NAME, _V, out / "a.tar.gz")) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar}
    for entry in held if isinstance(held, list) else [held]:
        entry["sha256"] = sha256_bytes(b"later")
    files["manifest.json"] = json.dumps(json.loads(files["manifest.json"]) | {"invented": held}).encode()
    (out / "w").mkdir()
    verify_archive(_archive(files | {"maps/later.bin": b"later"}), out / "w")
    assert (out / "w" / "maps" / "later.bin").read_bytes() == b"later"
    for content in ({"maps/later.bin": b"changed"}, {"other.bin": b"later"}):
        with pytest.raises(IntegrityError, match=next(iter(content))):
            verify_archive(_archive(files | content), out / "w")
