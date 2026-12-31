"""
The spec memory budget (0.38.5): how many unpacked spec bytes are validated or compiled at once.

Validating `pathogenic` (199 MB unpacked) peaked at 6.8 GB, and nothing bounded how many such requests ran together.
These tests hold the budget's two promises: a dry run with no room is refused at once without spending the caller's
token, and a publish waits, in the coroutine, without holding the enrichment permit while it does.
"""

import asyncio
import io
import tarfile
import threading
from pathlib import Path
from types import SimpleNamespace

import anyio.to_thread
import pytest
from fastapi.testclient import TestClient
from sdk_transport import sdk_transport
from typer.testing import CliRunner

from just_dna_registry import client_cli
from just_dna_registry.api.app import create_app
from just_dna_registry.api.routers import publish as publish_router
from just_dna_registry.api.routers.publish import _queue_publish
from just_dna_registry.config import Settings
from just_dna_registry.services.enrich import EnrichmentGate
from just_dna_registry.services.publish import archive_spec_bytes
from just_dna_registry.services.spec_budget import EXEMPT_FRACTION, SpecBudget, run_holding

_YAML = """\
schema_version: "1.0"
module:
  name: coronary
  title: Coronary
  description: d
  report_title: R
genome_build: GRCh38
"""
_VARIANTS = (
    "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
    "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
)
_STUDIES = "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,1,T,0.05,E,U\n"
_AUTH = {"Authorization": "Bearer mk_live_testkey"}
_VALIDATE = "/api/v1/modules/just-dna-seq/coronary/validate"
_CAPACITY = 64 * 1024 * 1024


def _parts(padding: int = 0) -> list:
    variants = _VARIANTS + "".join(f"# {'x' * 98}\n" for _ in range(padding // 100))
    return [
        ("files", ("module_spec.yaml", _YAML.encode(), "text/yaml")),
        ("files", ("variants.csv", variants.encode(), "text/csv")),
        ("files", ("studies.csv", _STUDIES.encode(), "text/csv")),
    ]


def _app(tmp_path: Path, **over) -> TestClient:
    client = TestClient(create_app(Settings(
        db_path=tmp_path / "m.db", local_storage_dir=tmp_path / "a", ensembl_cache=tmp_path / "nc",
        clinvar_cache=tmp_path / "nc", constraint_cache=tmp_path / "nc",
        max_inflight_spec_bytes=_CAPACITY, **over,
    )))
    repo = client.app.state.repo
    account_id = repo.create_account("antonkulaga")
    repo.add_namespace("just-dna-seq", account_id)
    repo.add_api_key("mk_live_testkey", account_id)
    return client


# ── The budget itself ─────────────────────────────────────────────────────────


def test_the_budget_bounds_the_sum_and_still_runs_a_spec_larger_than_itself_alone() -> None:
    budget = SpecBudget(100 * EXEMPT_FRACTION)
    first = budget.try_acquire(60 * EXEMPT_FRACTION)
    assert first is not None
    assert budget.try_acquire(60 * EXEMPT_FRACTION) is None, "two would exceed the budget"
    assert budget.try_acquire(40 * EXEMPT_FRACTION) is not None, "the rest of it is free"
    first.release()
    first.release()  # twice is harmless: a lease gives back what it took once
    assert budget.in_use == 40 * EXEMPT_FRACTION

    alone = SpecBudget(100 * EXEMPT_FRACTION)
    huge = alone.try_acquire(10_000 * EXEMPT_FRACTION)
    assert huge is not None, "a spec over the whole budget is admitted when nothing else runs"
    assert alone.try_acquire(EXEMPT_FRACTION * 2) is None
    huge.release()
    assert alone.in_use == 0


def test_a_small_spec_never_waits_behind_a_large_one() -> None:
    """The common case is a spec of a few kilobytes; a panel being read must not turn it away."""
    budget = SpecBudget(100 * EXEMPT_FRACTION)
    assert budget.try_acquire(100 * EXEMPT_FRACTION) is not None
    assert budget.try_acquire(budget.exempt) is not None
    assert budget.try_acquire(budget.exempt + 1) is None


def test_a_request_cancelled_before_its_worker_starts_gives_its_room_back() -> None:
    budget = SpecBudget(100 * EXEMPT_FRACTION)

    async def scenario() -> None:
        limiter = anyio.to_thread.current_default_thread_limiter()
        limiter.total_tokens = 1
        busy = threading.Event()
        occupant = asyncio.create_task(anyio.to_thread.run_sync(busy.wait))
        await asyncio.sleep(0.05)
        ran: list[int] = []
        task = asyncio.create_task(run_holding(budget.try_acquire(50 * EXEMPT_FRACTION), ran.append, 1))
        await asyncio.sleep(0.05)
        assert budget.in_use and not task.done(), "admitted, and waiting for a threadpool worker"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        busy.set()
        await occupant
        assert ran == []

    asyncio.run(scenario())
    assert budget.in_use == 0


def test_a_request_cancelled_while_its_worker_runs_ends_at_once_and_the_worker_keeps_the_room() -> None:
    """anyio 4.17 waits for a thread it was not told to abandon, so a deadline would pass unanswered."""
    budget = SpecBudget(100 * EXEMPT_FRACTION)
    running, finish = threading.Event(), threading.Event()

    def work() -> None:
        running.set()
        finish.wait(20)

    async def scenario() -> None:
        task = asyncio.create_task(run_holding(budget.try_acquire(50 * EXEMPT_FRACTION), work))
        while not running.is_set():
            await asyncio.sleep(0.01)
        task.cancel()
        done, _ = await asyncio.wait({task}, timeout=5)
        try:
            assert done and task.cancelled(), "the caller is freed while the work goes on"
            assert budget.in_use == 50 * EXEMPT_FRACTION, "the spec is still in memory"
        finally:
            finish.set()
        for _ in range(500):
            if not budget.in_use:
                break
            await asyncio.sleep(0.01)

    asyncio.run(scenario())
    assert budget.in_use == 0


def test_a_check_past_its_deadline_is_answered_while_its_worker_still_runs(tmp_path, monkeypatch) -> None:
    finish, ended = threading.Event(), threading.Event()

    def worker(**_) -> None:
        finish.wait(20)
        ended.set()

    monkeypatch.setattr(publish_router.enrich_service, "dry_run", worker)
    resp = _app(tmp_path, enrich_timeout_seconds=0.5).post(
        _VALIDATE.replace("/validate", "/check"), files=_parts(), headers=_AUTH
    )
    answered_first = not ended.is_set()
    finish.set()
    assert resp.status_code == 504 and resp.json()["detail"] == "enrichment_timeout", resp.text
    assert answered_first


def test_the_worker_gives_the_room_back_even_when_it_raises() -> None:
    budget = SpecBudget(100 * EXEMPT_FRACTION)

    def boom() -> None:
        raise ValueError("refused")

    async def scenario() -> None:
        with pytest.raises(ValueError):
            await run_holding(budget.try_acquire(50 * EXEMPT_FRACTION), boom)

    asyncio.run(scenario())
    assert budget.in_use == 0


# ── A dry run: refused at once, the token handed back ─────────────────────────


def test_a_dry_run_with_no_room_is_a_503_that_spends_no_token(tmp_path: Path) -> None:
    client = _app(tmp_path, rate_validate_per_hour=1)
    budget = client.app.state.spec_budget
    held = budget.try_acquire(_CAPACITY)
    big = _parts(padding=2 * _CAPACITY // EXEMPT_FRACTION)

    busy = client.post(_VALIDATE, files=big, headers=_AUTH)
    assert busy.status_code == 503, busy.text
    assert busy.json()["detail"]["error"] == "spec_memory_busy"
    assert busy.headers["Retry-After"] == "60"

    small = client.post(_VALIDATE, files=_parts(), headers=_AUTH)
    assert small.status_code == 200, "the refused request spent nothing, so the one token is still there"
    held.release()
    assert budget.in_use == 0, "the small spec's worker gave its room back"


def test_a_dry_run_that_fits_runs_and_gives_its_room_back(tmp_path: Path) -> None:
    client = _app(tmp_path)
    resp = client.post(_VALIDATE, files=_parts(padding=2 * _CAPACITY // EXEMPT_FRACTION), headers=_AUTH)
    assert resp.status_code == 200, resp.text
    assert client.app.state.spec_budget.in_use == 0


def test_check_frees_its_enrichment_permit_when_the_budget_refuses(tmp_path: Path) -> None:
    client = _app(tmp_path)
    held = client.app.state.spec_budget.try_acquire(_CAPACITY)
    resp = client.post(
        "/api/v1/modules/just-dna-seq/coronary/check", params={"offline": True},
        files=_parts(padding=2 * _CAPACITY // EXEMPT_FRACTION), headers=_AUTH,
    )
    held.release()
    assert resp.status_code == 503 and resp.json()["detail"]["error"] == "spec_memory_busy"
    assert client.app.state.enrichment_gate.active == 0, "a refused check must not keep the gate"


# ── A publish: waits, without the enrichment permit ───────────────────────────


def test_a_publish_waits_for_room_without_holding_the_enrichment_permit() -> None:
    settings = Settings(enrich_enabled=True, enrich_offline=False)
    gate = EnrichmentGate(1, quiet_seconds=0, poll_seconds=0.01)
    budget = SpecBudget(100 * EXEMPT_FRACTION, poll_seconds=0.01)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(enrichment_gate=gate, spec_budget=budget)))
    other = budget.try_acquire(80 * EXEMPT_FRACTION)
    seen_while_waiting: list[int] = []

    async def scenario() -> None:
        task = asyncio.create_task(_queue_publish(request, settings, "publish x", 50 * EXEMPT_FRACTION))
        await asyncio.sleep(0.1)
        assert not task.done(), "no room yet, so the publish waits"
        seen_while_waiting.append(gate.active)
        other.release()
        permits = await asyncio.wait_for(task, 5)
        assert gate.active == 1 and budget.in_use == 50 * EXEMPT_FRACTION
        permits.release()
        permits.release()

    asyncio.run(scenario())
    assert seen_while_waiting == [0], "a check could run while the publish waited for memory"
    assert gate.active == 0 and budget.in_use == 0


def test_an_offline_publish_takes_no_permit_and_only_room() -> None:
    settings = Settings(enrich_enabled=True, enrich_offline=True)
    gate = EnrichmentGate(1)
    budget = SpecBudget(100 * EXEMPT_FRACTION)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(enrichment_gate=gate, spec_budget=budget)))
    permits = asyncio.run(_queue_publish(request, settings, "publish x", 50 * EXEMPT_FRACTION))
    assert gate.active == 0 and budget.in_use == 50 * EXEMPT_FRACTION
    permits.release()
    assert budget.in_use == 0


# ── What an import archive unpacks to ────────────────────────────────────────


def _tar(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def test_an_import_archive_is_charged_what_it_unpacks_to() -> None:
    settings = Settings(max_inflight_spec_bytes=_CAPACITY)
    spec = {"m/module_spec.yaml": _YAML.encode(), "m/variants.csv": b"a" * 1_000_000}
    packed = _tar(spec)
    assert archive_spec_bytes(packed, settings) == sum(map(len, spec.values()))
    assert len(packed) < 100_000, "the point: the wire says nothing about the cost"

    parquet_only = _tar({"m/weights.parquet": b"P" * 1000})
    assert archive_spec_bytes(parquet_only, settings) == _CAPACITY, "reversed into CSVs of unstated size: alone"
    assert archive_spec_bytes(b"not an archive", settings) == 0


def test_every_route_that_reads_a_spec_is_bounded(tmp_path: Path) -> None:
    """A route that takes a spec upload and is not charged would be the hole this closes, one route along."""
    source = Path("src/just_dna_registry/api/routers")
    readers = {
        path.name: path.read_text() for path in source.glob("*.py") if "_preflight_uploads(" in path.read_text()
        or "archive.read()" in path.read_text()
    }
    assert {"publish.py", "drafts.py"} <= set(readers), "the scan found the routes it should"
    publish = readers["publish.py"]
    assert publish.count("admit_dry_run(request, uploads)") == 4, "validate, check, derived, the species gate"
    assert publish.count("await _queue_publish(") == 2, "publish, import"
    assert "admit_dry_run(request, uploads)" in readers["drafts.py"]


def test_the_client_says_it_is_not_the_specs_fault(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A refusal only the JSON explains is half a fix: the command has to say nothing is wrong and when to retry."""
    client = _app(tmp_path)
    spec = tmp_path / "spec"
    spec.mkdir()
    for _, (name, data, _type) in _parts(padding=2 * _CAPACITY // EXEMPT_FRACTION):
        (spec / name).write_bytes(data)
    monkeypatch.setattr(client_cli, "_client", lambda *a, **k: client_cli._CliClient(
        "http://testserver", "mk_live_testkey", transport=sdk_transport(client), check_version=False))
    held = client.app.state.spec_budget.try_acquire(_CAPACITY)
    said = CliRunner().invoke(client_cli.app, ["validate", "just-dna-seq", "coronary", str(spec), "--token", "t"])
    held.release()
    assert said.exit_code == 1
    assert "Nothing is wrong with the spec" in said.output and "about 60s" in said.output
