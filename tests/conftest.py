"""Test fixtures: an isolated app (temp DB + local storage) plus a manifest-seeding helper."""

import thread_cap  # noqa: F401 - first: it sizes the thread pools, and polars reads its size at import

# isort: split
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from just_dna_format.identity import canonical_id
from just_dna_format.integrity import artifact_digest, sha256_bytes
from just_dna_format.manifest import (
    Artifact,
    Compilation,
    Display,
    FileEntry,
    Identity,
    ModuleManifest,
    Stats,
)

from just_dna_registry.api.app import create_app
from just_dna_registry.config import Settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.services import enrich as enrich_service
from just_dna_registry.services.ingest import ingest_manifest
from just_dna_registry.storage.base import version_key

# One shared artifact payload; content differs per module so digests differ.
_ARTIFACT_FILES = ("weights.parquet", "annotations.parquet", "studies.parquet")


def _make_manifest(
    namespace: str,
    name: str,
    version: str,
    *,
    genes: list[str],
    categories: list[str],
    genome_build: str = "GRCh38",
    owner: str = "antonkulaga",
    license: str = "CC-BY-4.0",
) -> tuple[ModuleManifest, dict[str, bytes]]:
    files = {
        fname: f"{namespace}/{name}@{version}:{fname}".encode() for fname in _ARTIFACT_FILES
    }
    entries = [
        FileEntry(name=n, sha256=sha256_bytes(data), size=len(data))
        for n, data in files.items()
    ]
    # Distinct per-module data inputs so each seed gets its own name-independent content signature
    # (mirrors real compiled manifests; keeps the dedup projection meaningful in tests).
    input_bytes = {"variants.csv": f"{namespace}/{name}@{version}:inputs".encode()}
    inputs = [
        FileEntry(name=n, sha256=sha256_bytes(data), size=len(data))
        for n, data in input_bytes.items()
    ]
    manifest = ModuleManifest(
        identity=Identity(
            namespace=namespace,
            name=name,
            version=version,
            canonical_id=canonical_id(namespace, name, version),
        ),
        display=Display(
            title=name.replace("_", " ").title(),
            description=f"{name} module",
            report_title=name.title(),
        ),
        genome_build=genome_build,
        license=license,
        owner=owner,
        stats=Stats(
            variant_count=len(genes) * 2,
            study_count=len(genes),
            gene_count=len(genes),
            genes=genes,
            categories=categories,
        ),
        compilation=Compilation(compile_success=True, compiled_by="marketplace-server"),
        inputs=inputs,
        artifact=Artifact(digest=artifact_digest(entries), files=entries),
    )
    return manifest, files


@pytest.fixture(autouse=True)
def _no_reference_download(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may fetch the 1 GB reference FASTA (0.36): a developer's `.env` usually sets the cache base,
    so a `warm-caches --apply` that forgot `--no-reference` would download it into their real cache. An
    `.invalid` host fails at once instead. `tests/test_reference.py` passes its own URL to a stub."""
    monkeypatch.setenv("REGISTRY_REFERENCE_FASTA_URL", "https://reference.invalid/GCF_test_genomic.fna.gz")


@pytest.fixture(autouse=True)
def _no_answer_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reads or writes upstream's live-answer store (enricher 0.10, RM468). It is on by default, at
    `live-answers.sqlite3` under the cache base, which a developer's `.env` points at their real cache: a test
    would write answers there, and a stored answer could let a zero-egress test pass without the code under
    test ever running. The variable set empty turns the store off; a test of the store passes its own path."""
    monkeypatch.setenv("JUST_DNA_ANSWER_STORE", "")


@pytest.fixture(autouse=True)
def _no_real_score_lane(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No test stores a PGS Catalog score in the real lane (0.44, upstream RM551): an online `enrich()` writes each bound
    score it fetches there, and a developer's `.env` points the cache base at the lanes other work reads."""
    monkeypatch.setenv("JUST_DNA_PGS_CACHE", str(tmp_path / "pgs-lane"))


@pytest.fixture(autouse=True)
def _no_httpfs_download(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test fetches duckdb's `httpfs` extension (0.39.3): `warm-caches --apply` installs it where it is missing, and
    duckdb downloads in C++, past every socket fence here, into the home folder of whoever runs the suite."""
    monkeypatch.setattr(enrich_service, "install_httpfs", lambda: "not fetched in tests")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        db_path=tmp_path / "registry.db",
        storage_backend="local",
        local_storage_dir=tmp_path / "artifacts",
    )


@pytest.fixture
def app(settings: Settings):
    return create_app(settings)


@pytest.fixture
def repo(app) -> Repository:
    return app.state.repo


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


def seed_into(app, namespace: str, name: str, version: str, **kwargs: object) -> ModuleManifest:
    """Seed a published version into *any* app, not only the `app` fixture's.

    The `seed` fixture below is this bound to that app, which covers almost every test. A test that
    builds its own app — one per `REGISTRY_MODE`, say, since the mode is fixed at construction —
    needs the same seeding against an app pytest did not make, and reaching into `_make_manifest`
    from a test module is the alternative worth avoiding.
    """
    created_at = str(kwargs.pop("created_at", "2026-01-01T00:00:00Z"))
    manifest, files = _make_manifest(namespace, name, version, **kwargs)  # type: ignore[arg-type]
    app.state.storage.store_module(version_key(namespace, name, version), files)
    ingest_manifest(app.state.repo, manifest, created_at=created_at)
    return manifest


@pytest.fixture
def seed(app) -> Callable[..., ModuleManifest]:
    """Seed a published version: store artifact bytes + index the manifest. Returns the manifest."""

    def _seed(
        namespace: str,
        name: str,
        version: str,
        *,
        genes: list[str],
        categories: list[str],
        created_at: str,
        **kwargs: object,
    ) -> ModuleManifest:
        return seed_into(
            app, namespace, name, version,
            genes=genes, categories=categories, created_at=created_at, **kwargs,
        )

    return _seed


@pytest.fixture
def api_key(repo: Repository) -> str:
    """An account 'antonkulaga' owning the 'just-dna-seq' namespace, with a usable key."""
    account_id = repo.create_account("antonkulaga")
    repo.add_namespace("just-dna-seq", account_id)
    repo.add_api_key("mk_live_testkey", account_id)
    return "mk_live_testkey"
