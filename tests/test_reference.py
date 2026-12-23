"""The local reference FASTA's provisioning (0.36): where it lives, what state it is in, and the download.

The network is stubbed with `httpx.MockTransport` serving a real gzipped FASTA and an NCBI-shaped checksum
file computed from it, so the md5 check, the resume and the unpack run on real bytes.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.config import Settings
from just_dna_registry.services import reference as ref
from just_dna_registry.services.enrich import publish_lanes

FOLDER = "https://ftp.example.org/genomes/all/GCF_X"
URL = f"{FOLDER}/GCF_X_genomic.fna.gz"
NAME = "GCF_X_genomic.fna"

FASTA = (b">NC_012920.1 Homo sapiens mitochondrion, complete genome\n" + b"GATCACAGGTCTATCACCCTATTAACCACTCACG\n" * 40)
PACKED = gzip.compress(FASTA)


def _settings(tmp_path: Path, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "db_path": tmp_path / "registry.db",
        "storage_backend": "local",
        "local_storage_dir": tmp_path / "artifacts",
        "reference_fasta_url": URL,
    }
    values.update(overrides)
    return Settings(**values)


class _Cut(httpx.SyncByteStream):
    """Serves `data` and then fails the read, as a connection dropped mid-transfer does."""

    def __init__(self, data: bytes) -> None:
        self.data = data

    def __iter__(self) -> Iterator[bytes]:
        yield self.data
        raise httpx.ReadError("connection dropped")


class _Server:
    """A folder holding the download and NCBI's checksum file, with a log of what was asked."""

    def __init__(self, *, md5: str | None = None, cut_first_at: int | None = None) -> None:
        self.md5 = md5 or hashlib.md5(PACKED, usedforsecurity=False).hexdigest()
        self.cut_first_at = cut_first_at
        self.ranges: list[str | None] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if str(request.url) == f"{FOLDER}/md5checksums.txt":
            return httpx.Response(200, text=f"0000  ./README.txt\n{self.md5}  ./{NAME}.gz\n")
        assert str(request.url) == URL
        assert request.headers.get("accept-encoding") == "identity"  # offsets and md5 are over wire bytes
        asked = request.headers.get("range")
        self.ranges.append(asked)
        if self.cut_first_at is not None and len(self.ranges) == 1:
            return httpx.Response(200, stream=_Cut(PACKED[: self.cut_first_at]))
        if asked:
            start = int(asked.removeprefix("bytes=").rstrip("-"))
            return httpx.Response(206, stream=httpx.ByteStream(PACKED[start:]))
        return httpx.Response(200, stream=httpx.ByteStream(PACKED))


@pytest.fixture(autouse=True)
def _no_retry_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ref, "RETRY_DELAYS", (0.0,) * len(ref.RETRY_DELAYS))


def _client(server: _Server) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(server))


def test_path_follows_the_setting_then_the_cache_base_then_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ref.CACHE_BASE_VAR, raising=False)
    assert ref.reference_path(_settings(tmp_path)) is None
    assert ref.reference_state(_settings(tmp_path)).state == "not_configured"

    monkeypatch.setenv(ref.CACHE_BASE_VAR, str(tmp_path / "cache"))
    assert ref.reference_path(_settings(tmp_path)) == tmp_path / "cache" / "grch38_reference" / NAME

    chosen = tmp_path / "elsewhere" / "grch38.fna"
    assert ref.reference_path(_settings(tmp_path, reference_fasta=chosen)) == chosen


@pytest.mark.parametrize("url", [f"{FOLDER}/plain.fna", "ftp://ftp.example.org/x.fna.gz", "x.fna.gz"])
def test_a_url_that_cannot_name_a_gzipped_fasta_refuses_the_settings(tmp_path: Path, url: str) -> None:
    """Refused at boot: the scrubber resolves the file's name on every served run log, so a late refusal
    would be a 500 there rather than a setting to fix."""
    with pytest.raises(ValidationError, match="reference_fasta_url"):
        _settings(tmp_path, reference_fasta_url=url)


def test_a_relative_setting_is_made_absolute(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Upstream's `fasta+file://` URI takes an absolute path only."""
    monkeypatch.chdir(tmp_path)
    assert ref.reference_path(_settings(tmp_path, reference_fasta=Path("ref/x.fna"))) == tmp_path / "ref" / "x.fna"


def test_provisioning_downloads_checks_and_unpacks(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    settings = _settings(tmp_path, reference_fasta=target)
    assert ref.reference_state(settings).state == "absent"
    lines: list[str] = []

    state = ref.provision_reference(settings, lines.append, client=_client(_Server()))

    assert target.read_bytes() == FASTA
    # Indexed and read by upstream's own code. The test file holds one contig that is not GRCh38's chrM, so
    # nothing binds, and a file that binds nothing is never reported usable.
    assert state.state == "unbound", state
    assert "0 of 25" in state.detail and "absent" in state.detail and "digest_mismatch: MT" in state.detail
    assert {f"{NAME}.fai", f"{NAME}{ref.BINDING_SUFFIX}"} <= {p.name for p in target.parent.iterdir()}
    assert any("md5 matches" in line for line in lines)


def test_a_dropped_download_resumes_from_where_it_stopped(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    server = _Server(cut_first_at=len(PACKED) // 3)

    ref.provision_reference(_settings(tmp_path, reference_fasta=target), lambda _: None, client=_client(server))

    assert target.read_bytes() == FASTA
    assert server.ranges == [None, f"bytes={len(PACKED) // 3}-"]


def test_a_download_whose_md5_disagrees_is_removed_and_nothing_reads_as_a_fasta(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    settings = _settings(tmp_path, reference_fasta=target)

    with pytest.raises(ref.ReferenceFastaError, match="md5"):
        ref.provision_reference(settings, lambda _: None, client=_client(_Server(md5="0" * 32)))

    assert not target.exists()
    assert ref.reference_state(settings).state == "absent"


def test_an_unfinished_provisioning_reads_as_partial_and_resumes(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    target.parent.mkdir()
    half = len(PACKED) // 2
    (target.parent / f"{NAME}.gz.part").write_bytes(PACKED[:half])
    settings = _settings(tmp_path, reference_fasta=target)
    assert ref.reference_state(settings).state == "partial"
    server = _Server()

    ref.provision_reference(settings, lambda _: None, client=_client(server))

    assert target.read_bytes() == FASTA
    assert server.ranges == [f"bytes={half}-"]


def test_a_present_fasta_is_left_alone_and_asks_nothing(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    target.parent.mkdir()
    target.write_bytes(FASTA)

    def refuse(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"asked {request.url}")

    state = ref.provision_reference(
        _settings(tmp_path, reference_fasta=target), lambda _: None,
        client=httpx.Client(transport=httpx.MockTransport(refuse)),
    )
    assert state.state == "unbound"  # indexed and read locally, with no request


def _provisioned(tmp_path: Path) -> tuple[Path, Settings]:
    target = tmp_path / "ref" / NAME
    target.parent.mkdir()
    target.write_bytes(FASTA)
    return target, _settings(tmp_path, reference_fasta=target)


def test_an_index_older_than_its_fasta_is_written_again(tmp_path: Path) -> None:
    target, settings = _provisioned(tmp_path)
    assert ref.reference_state(settings).state == "unindexed"
    ref.index_reference(target)
    assert ref.reference_state(settings).state == "unchecked"
    os.utime(target, ns=(time.time_ns(), time.time_ns() + 10**9))  # the FASTA replaced after its index
    assert ref.reference_state(settings).state == "unindexed"


def test_the_binding_record_holds_only_for_the_files_it_was_read_from(tmp_path: Path) -> None:
    """A dry run reports the binding from our record, never by hashing again; a FASTA or index replaced
    since makes the record stale, and the file reads as unchecked rather than as what it was."""
    target, settings = _provisioned(tmp_path)
    ref.index_reference(target)
    contigs = ref.bind_reference(target)
    assert set(contigs) >= {"1", "X", "MT"} and len(contigs) == 25
    assert ref.reference_state(settings).state == "unbound"
    ref.index_reference(target)  # same content, a new index file: not the file the record was read from
    assert ref.reference_state(settings).state == "unchecked"


def test_only_a_file_every_primary_contig_of_which_binds_reads_as_bound(tmp_path: Path) -> None:
    target, settings = _provisioned(tmp_path)
    ref.index_reference(target)
    contigs = ref.bind_reference(target)
    record = json.loads(ref._binding(target).read_text())
    record["contigs"] = dict.fromkeys(contigs, "bound")
    ref._binding(target).write_text(json.dumps(record))
    state = ref.reference_state(settings)
    assert (state.state, state.detail) == ("bound", "all 25 GRCh38 primary contigs bind")


def test_a_second_provisioning_of_the_same_file_is_refused_while_one_runs(tmp_path: Path) -> None:
    target = tmp_path / "ref" / NAME
    with ref._exclusive(target), pytest.raises(ref.ReferenceFastaError, match="another provisioning"):
        ref.provision_reference(_settings(tmp_path, reference_fasta=target), lambda _: None, client=_client(_Server()))


def _warm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *args: str) -> tuple[int, str]:
    """`warm-caches` with every lane left out, so the reference alone decides the outcome."""
    monkeypatch.setenv("REGISTRY_DB_PATH", str(tmp_path / "m.db"))
    monkeypatch.setenv(ref.CACHE_BASE_VAR, str(tmp_path / "cache"))
    monkeypatch.setenv("REGISTRY_REFERENCE_FASTA_URL", URL)
    # Every lane a bare run selects (0.39.2): `--apply` would download it.
    left_out = [arg for name in publish_lanes() for arg in ("--exclude", name)]
    cli.get_settings.cache_clear()
    try:
        result = CliRunner().invoke(cli.app, ["warm-caches", *left_out, *args])
    finally:
        cli.get_settings.cache_clear()
    return result.exit_code, result.output


def test_the_dry_run_lists_the_reference_under_its_own_heading_and_asks_for_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out = _warm(tmp_path, monkeypatch)
    assert code == 1
    assert out.index("lanes:") < out.index("reference:")
    assert f"✗ {tmp_path / 'cache' / 'grch38_reference' / NAME}: not provisioned" in out
    assert "The reference FASTA to provision" in out

    code, out = _warm(tmp_path, monkeypatch, "--no-reference")
    assert code == 0, out
    assert "(--no-reference)" in out


def test_httpfs_is_reported_and_installed_only_on_apply(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """V28: without the extension a lane this box lacks cannot be read from the Hub, and upstream only loads it. The dry
    run says so, `--apply` installs it, and an install that fails is said and fails nothing: held lanes do not need it."""
    from just_dna_registry.services import enrich as enrich_service

    installs: list[str] = []
    outcome: list[str | None] = [None]

    def install() -> str | None:
        installs.append("asked")
        return outcome[0]

    monkeypatch.setattr(enrich_service, "install_httpfs", install)
    monkeypatch.setattr(enrich_service, "httpfs_installed", lambda: True)
    code, out = _warm(tmp_path, monkeypatch, "--no-reference", "--apply")
    assert code == 0 and "httpfs extension is installed" in out and not installs, out

    monkeypatch.setattr(enrich_service, "httpfs_installed", lambda: False)
    code, out = _warm(tmp_path, monkeypatch, "--no-reference")
    assert code == 0 and "httpfs extension is not installed" in out and not installs, out
    code, out = _warm(tmp_path, monkeypatch, "--no-reference", "--apply")
    assert code == 0 and "✓ remote reads" in out and installs == ["asked"], out
    outcome[0] = "no route to the extension repository"
    code, out = _warm(tmp_path, monkeypatch, "--no-reference", "--apply")
    assert code == 0 and "could not be installed — no route to the extension repository" in out, out


def test_apply_provisions_the_reference_and_the_next_dry_run_finds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server, real = _Server(), httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **_: real(transport=httpx.MockTransport(server)))

    code, out = _warm(tmp_path, monkeypatch, "--apply")

    assert code == 0, out
    target = tmp_path / "cache" / "grch38_reference" / NAME
    assert target.read_bytes() == FASTA
    # No green over a file upstream's reader would withhold: this one binds no GRCh38 contig.
    assert f"– reference: {target} is not usable — 0 of 25" in out
    assert "✓ reference" not in out
    # The next dry run reads the binding from the record, says the file cannot serve, and asks nothing more.
    code, out = _warm(tmp_path, monkeypatch)
    assert f"✗ {target}: 0 of 25 GRCh38 primary contigs bind" in out
    assert "The reference FASTA to provision" not in out
