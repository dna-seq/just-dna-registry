"""M12: `registry upgrade` re-derives a resolution table written before format 0.8, instead of carrying it.

Upstream's upgrade order (INTEGRATION_0_8 § 2 step 5): after the Ensembl snapshot switch an ordinary
enrich fills gaps and leaves a 0.7 row as it was, and a table holding both releases' placements for one
rsID refuses under `strict` (`rsid_placements_disagree`). So the sweep re-derives, online where a module
carries an indel (offline 0.8 cannot left-align one, RM385), and holds drift a person has to read, because
the successor is immutable.

The network is stubbed by never letting a test go online; the report is never stubbed. The enrich runs
for real, offline against this box's snapshot, and the drift a hold test needs is upstream's own
`SubjectDrift`, whose constructor refuses a case that contradicts its `respelled`.
"""

import csv
import dataclasses
import io
import json
import logging
import os
import shutil
import threading
from pathlib import Path
from typing import Any

import just_dna_enricher.enrich as enricher
import pytest
from fastapi.testclient import TestClient
from just_dna_enricher.enrich import SubjectDrift
from just_dna_enricher.enrich.rederive_words import DRIFT_CASES
from just_dna_format.manifest import ModuleManifest, VerificationDoc
from just_dna_format.resolution import ResolutionRow
from typer.testing import CliRunner

from just_dna_registry import cli
from just_dna_registry.config import Settings, get_settings
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect
from just_dna_registry.maintenance import SNAPSHOT_FILE, SWEEP_FILE, db_digest, run_root
from just_dna_registry.replay import SweepLines
from just_dna_registry.services import enrich as enrich_service
from just_dna_registry.services import held
from just_dna_registry.services.enrich import QUIET_DRIFT, declared_rederive, snapshot_not_current
from just_dna_registry.services.publish import PublishError
from just_dna_registry.services.upgrade import (
    UpgradeHeld,
    installed_snapshot_releases,
    needs_online_rederive,
    prepare_version_upgrade,
    reasons_act,
    rederive_converged,
    resolution_needs_rederive,
    upgrade_version,
)
from just_dna_registry.specfiles import RESOLUTION_CSV
from just_dna_registry.storage.base import version_key
from just_dna_registry.sweep_report import HELD_SNAPSHOT, HELD_STALE
from just_dna_registry.version import installed_enricher

_NS, _NAME = "just-dna-seq", "coronary"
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
    "rs1801133,1,11796321,G,A,A/G,0.4,protective,het,MTHFR,folate\n"
)
_STUDIES = (
    "rsid,pmid,population,p_value,conclusion,study_design\n"
    "rs4244285,29165669,T,0.05,E,U\nrs1801133,29165669,T,0.05,E,U\n"
)


#: A stored table from before 0.8: no row names a `source_release`.
_OLD_TABLE = (
    "variant_key,rsid,chrom,start,ref,alts,genome_build,source\n"
    "rs4244285,rs4244285,10,94781859,G,A,ROS_Cfam_1.0,ensembl\n"
)


def _publish(client: TestClient, key: str, name: str = _NAME) -> ModuleManifest:
    resp = client.post(
        f"/api/v1/modules/{_NS}/{name}/versions",
        data={"version": "1.0.0"},
        files=[
            ("files", ("module_spec.yaml", _YAML.replace("coronary", name).encode(), "text/yaml")),
            # A second module needs data of its own, or the publish is `409 duplicate_content`.
            ("files", ("variants.csv", (_VARIANTS if name == _NAME else _VARIANTS.replace("-0.8", "-0.7")).encode(), "text/csv")),
            ("files", ("studies.csv", _STUDIES.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {key}"},
    )
    assert resp.status_code == 201, resp.text
    return ModuleManifest.model_validate(resp.json())


def _changelog(app, version: str, name: str = _NAME) -> str:
    changelog = app.state.repo.get_version_changelog(_NS, name, version)
    assert changelog is not None
    return changelog


def _rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def _as_0_7_table(app, name: str = _NAME) -> None:
    """Rewrite a stored `resolution.csv` the way a 0.7 run left it: no `source_release` on any row."""
    key = version_key(_NS, name, "1.0.0")
    rows = _rows(app.state.storage.read_file(key, RESOLUTION_CSV).decode())
    assert rows, "the fixture must have resolved something, or there is nothing to re-derive"
    assert any(row.get("source_release") for row in rows), "a 0.8 run must have stamped a release"
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows({**row, "source_release": ""} for row in rows)
    app.state.storage.store_module(key, {RESOLUTION_CSV: out.getvalue().encode()})


@pytest.fixture
def enrich_calls(monkeypatch):
    """Every `enrich()` call's keywords, with the real enrich still run (offline, against the snapshot)."""
    calls: list[dict] = []
    real = enricher.enrich

    def spy(spec_dir, **kwargs):
        calls.append(kwargs)
        return real(spec_dir, **kwargs)

    monkeypatch.setattr(enricher, "enrich", spy)
    return calls


def _inject_drift(monkeypatch, *drift: SubjectDrift) -> None:
    real = enricher.enrich

    def with_drift(spec_dir, **kwargs):
        result = real(spec_dir, **kwargs)
        return dataclasses.replace(result, rederived=list(drift)) if kwargs.get("rederive") else result

    monkeypatch.setattr(enricher, "enrich", with_drift)


# ── The trigger and the indel test, read off the tables ──────────────────────────────────────────────


def test_the_trigger_reads_the_column_upstream_writes() -> None:
    # Guards the column name: an absence test over a renamed column would call every table current.
    assert "source_release" in ResolutionRow.model_fields
    header = "variant_key,chrom,start,ref,alts,source_release\n"
    assert resolution_needs_rederive(header + "rs1,1,10,G,A,\n")
    assert resolution_needs_rederive(header + "rs1,1,10,G,A,ens-116\nrs2,1,11,G,A,\n")
    assert not resolution_needs_rederive(header + "rs1,1,10,G,A,ens-116\n")
    # A 0.7 table has no such column at all.
    assert resolution_needs_rederive("variant_key,chrom,start,ref,alts\nrs1,1,10,G,A\n")


def test_only_an_allele_offline_cannot_place_asks_for_the_network() -> None:
    res = "variant_key,chrom,start,ref,alts\n"
    var = "rsid,chrom,start,ref,alts,genotype\n"
    snv = {RESOLUTION_CSV: (res + 'rs1,1,10,G,A\nrs2,1,20,C,"A,T"\n').encode()}
    assert not needs_online_rederive(snv)
    assert needs_online_rederive({RESOLUTION_CSV: (res + "rs1,1,10,TA,T\n").encode()})
    assert needs_online_rederive({RESOLUTION_CSV: (res + 'rs1,1,10,G,"A,GA"\n').encode()})
    # An rsID-only authored row has nothing resolved yet: its genotype is the only allele on record.
    assert needs_online_rederive({"variants.csv": (var + "rs1,,,,,TA/T\n").encode()})
    assert not needs_online_rederive({"variants.csv": (var + "rs1,,,,,A/G\n").encode()})


def test_an_arm_upstream_adds_is_listed_until_somebody_decides_it_is_quiet() -> None:
    # Floored: an emptied foreign set would make "every quiet arm is upstream's" vacuous.
    assert len(DRIFT_CASES) >= 7
    assert QUIET_DRIFT < DRIFT_CASES
    assert {"moved", "lost_allele", "renamed", "undecided"} <= DRIFT_CASES - QUIET_DRIFT


# ── The publish path ─────────────────────────────────────────────────────────────────────────────────


def test_an_ordinary_publish_never_re_derives(
    client: TestClient, api_key: str, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    assert enrich_calls and all(call["rederive"] is False for call in enrich_calls)


def test_the_sweep_re_derives_a_0_7_table_and_says_so_in_the_changelog(
    client: TestClient, api_key: str, app, settings: Settings, enrich_calls: list[dict]
) -> None:
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    prep = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest)
    assert prep is not None and prep.rederive and not prep.needs_online
    assert prep.rederive_subjects == 2
    enrich_calls.clear()

    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace=_NS, name=_NAME, version="1.0.0", manifest=manifest,
    )

    assert result is not None
    assert [call["rederive"] for call in enrich_calls] == [True]
    assert enrich_calls[0]["offline"] is True
    assert "Resolutions re-derived (offline" in _changelog(app, result[0])
    # The successor's table is a 0.8 run's again, so the next sweep carries it.
    stored = app.state.storage.read_file(version_key(_NS, _NAME, "1.0.1"), RESOLUTION_CSV).decode()
    assert not resolution_needs_rederive(stored)


def test_a_table_already_on_0_8_is_carried_as_before(
    client: TestClient, api_key: str, app, settings: Settings, enrich_calls: list[dict]
) -> None:
    manifest = _publish(client, api_key)
    prep = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest)
    assert prep is not None and not prep.rederive
    enrich_calls.clear()
    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace=_NS, name=_NAME, version="1.0.0", manifest=manifest,
    )
    assert result is not None
    assert [call["rederive"] for call in enrich_calls] == [False]
    assert "re-derived" not in _changelog(app, result[0])


def test_drift_worth_reading_publishes_in_the_one_run_and_is_listed(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    """0.31.1: a re-derivation publishes what it answered and reports the drift; it never holds.

    Through 0.31.0 a `moved` subject refused the publish until `--accept-drift`, after the paced
    re-derivation had run, so accepting asked every source a second time.
    """
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    moved = SubjectDrift(
        variant_key="rs4244285", before="10:94781859 G>A", after="10:94781860 G>A",
        respelled=False, case="moved",
    )
    _inject_drift(monkeypatch, moved)
    enrich_calls.clear()
    drift: list[str] = []
    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace=_NS, name=_NAME, version="1.0.0", manifest=manifest, drift_out=drift,
    )
    assert result is not None and result[0] == "1.0.1"
    assert app.state.repo.version_exists(_NS, _NAME, "1.0.1")
    assert [call["rederive"] for call in enrich_calls] == [True]  # one re-derivation, not two
    assert drift == [str(moved)]
    assert "1 moved" in _changelog(app, result[0])


def test_quiet_drift_publishes_and_is_recorded(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    _inject_drift(
        monkeypatch,
        SubjectDrift(variant_key="rs4244285", before="a", after="b", respelled=True, case="respelled"),
    )
    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace=_NS, name=_NAME, version="1.0.0", manifest=manifest,
    )
    assert result is not None
    assert "1 respelled" in _changelog(app, result[0])
    assert "accepted" not in _changelog(app, result[0])


def test_an_indel_module_is_held_offline_and_goes_online_only_when_allowed(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    prep = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest)
    assert prep is not None and prep.rederive
    # The indel test itself is `needs_online_rederive`'s, above; here the plan carries its answer, so the
    # stored table stays one the validator accepts.
    prep = prep.model_copy(update={"needs_online": True})
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest, "prepared": prep,
    }

    with pytest.raises(UpgradeHeld, match="--online"):
        upgrade_version(**args)

    # Online: the one publish runs with egress allowed. Stopped at the enrich, so nothing egresses here.
    seen: list[dict] = []

    class Stop(Exception):
        pass

    def record(spec_dir, **kwargs):
        # Whether the unshared-egress lock is held while the enrich runs. The dbSNP witness no longer
        # takes it (RM418: its `EutilsClient` paces on the process's NCBI gate); only the dataset probes do.
        free = enrich_service._UNSHARED_EGRESS.acquire(blocking=False)
        if free:
            enrich_service._UNSHARED_EGRESS.release()
        kwargs["serialized"] = not free
        seen.append(kwargs)
        raise Stop

    monkeypatch.setattr(enricher, "enrich", record)
    with pytest.raises(Stop):
        upgrade_version(**args, online=True)
    assert seen[0]["offline"] is False and seen[0]["rederive"] is True
    # RM398: online, the dbSNP witness is asked; since RM418 that does not serialize the sweep.
    assert seen[0]["verify_rsids"] is True and seen[0]["serialized"] is False
    # The process's own settings are untouched: only that one publish went online.
    assert settings.enrich_offline is True and settings.enrich_verify_rsids is False


# ── The snapshot check ───────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("record", "refused"),
    [
        ('{"repo": "datasets/just-dna-seq/ensembl_variations_split/data", "files": []}', None),
        ('{"repo": "datasets/just-dna-seq/ensembl_variations/data", "files": []}', "the old release"),
        (
            '{"repo": "datasets/just-dna-seq/ensembl_variations_split/data", '
            '"replacing": "datasets/just-dna-seq/ensembl_variations/data", "files": []}',
            "the old release",
        ),
        ('{"files": []}', "records no repo"),
        (None, "records no repo"),
    ],
)
def test_the_sweep_refuses_to_re_derive_against_anything_but_the_new_snapshot(
    settings: Settings, tmp_path: Path, monkeypatch, record: str | None, refused: str | None
) -> None:
    cache = tmp_path / "ensembl_variations"
    cache.mkdir()
    if record is not None:
        (cache / "pull-record.json").write_text(record)
    monkeypatch.setattr(enrich_service, "available_references", lambda _s: {"ensembl": cache})
    monkeypatch.setattr(enrich_service, "missing_rederive_lane", lambda _s: None)  # its own test below
    answer = snapshot_not_current(settings)
    if refused is None:
        assert answer is None
    else:
        assert answer is not None and refused in answer
        assert "warm-caches --apply" in answer


def test_a_re_derivation_without_the_dbsnp_history_lane_is_refused(
    settings: Settings, tmp_path: Path, monkeypatch
) -> None:
    """0.38, the critic's finding: the enricher only logs a missing `dbsnp_history` lane, and the table it then
    writes is stamped with the installed enricher, so it has converged and RM501 never reaches it. The sweep
    refuses to re-derive until the lane is there, as it does for an old Ensembl snapshot."""
    good = tmp_path / "ensembl_variations"
    good.mkdir()
    (good / "pull-record.json").write_text('{"repo": "datasets/just-dna-seq/ensembl_variations_split/data", "files": []}')
    monkeypatch.setattr(enrich_service, "available_references", lambda _s: {"ensembl": good})
    lane = enrich_service.cache_lanes()["dbsnp_history"]
    monkeypatch.delenv(lane.env_var, raising=False)
    empty = tmp_path / "no_history"
    empty.mkdir()
    answer = snapshot_not_current(settings.model_copy(update={"dbsnp_history_cache": empty}))
    assert answer is not None and "dbsnp_history" in answer and "--lane dbsnp_history" in answer


    class _Held:  # a lane that resolves: nothing to refuse
        def resolve(self, _path: Path | None = None) -> Path:
            return empty

    real = enrich_service.cache_lanes()
    monkeypatch.setattr(enrich_service, "cache_lanes", lambda: {**real, "dbsnp_history": _Held()})
    assert snapshot_not_current(settings.model_copy(update={"dbsnp_history_cache": empty})) is None


def test_no_snapshot_at_all_refuses(settings: Settings, monkeypatch) -> None:
    monkeypatch.setattr(enrich_service, "available_references", lambda _s: {"ensembl": None})
    answer = snapshot_not_current(settings)
    assert answer is not None and "no Ensembl snapshot" in answer


# ── The sweep ────────────────────────────────────────────────────────────────────────────────────────


def _sweep(settings: Settings, monkeypatch, *args: str, exit_code: int = 0) -> str:
    monkeypatch.setenv("REGISTRY_DB_PATH", str(settings.db_path))
    monkeypatch.setenv("REGISTRY_LOCAL_STORAGE_DIR", str(settings.local_storage_dir))
    get_settings.cache_clear()
    try:
        result = CliRunner().invoke(cli.app, ["upgrade", *args])
    finally:
        get_settings.cache_clear()
    assert result.exit_code == exit_code, result.output
    return result.output


def _run_log(tmp_path: Path) -> str:
    (run,) = sorted((tmp_path / "runs").glob("*-upgrade"))
    return (run / "run.log").read_text()


def test_the_dry_run_states_how_each_module_re_derives(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    out = _sweep(settings, monkeypatch, "--dry-run")
    assert "re-derive: snapshot only" in out
    # One line for the module, its reasons as codes; the sentence is the detail (log, or --verbose).
    # 0.30.1: the reasons follow the route code, each with its row count.
    assert f"⇧ {_NS}/{_NAME}@1.0.0: would upgrade [" in out and "rederive_snapshot, no_source_release:" in out
    assert "re-derive 2 recorded subject(s) from the snapshot" not in out
    assert "1 version(s) would upgrade" in out
    # 0.37: a plan-only line says which gates it did not run, so "would upgrade" is not read as "publishes".
    assert "→ next PATCH · planned, not run: re-derive, strict compile" in out
    assert "planned only: no re-derivation and no strict compile ran" in out
    verbose = _sweep(settings, monkeypatch, "--dry-run", "--verbose")
    assert "    " in verbose and "re-derive 2 recorded subject(s) from the snapshot" in verbose


def test_a_stale_snapshot_holds_every_re_derivation_and_publishes_none(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: "pulled from the old release")
    out = _sweep(settings, monkeypatch, "--apply")
    assert "re-derive refused for every module that needs it" in out
    assert f"… held {_NS}/{_NAME}@1.0.0: {HELD_SNAPSHOT}\n" in out
    assert "0 version(s) upgraded" in out
    assert f"by type: snapshot 1 (held {HELD_SNAPSHOT} 1)" in out
    assert not app.state.repo.version_exists(_NS, _NAME, "1.0.1")


def test_one_refusal_does_not_end_the_sweep(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    _publish(client, api_key, name="coronary")
    _publish(client, api_key, name="coronary_two")
    attempted: list[str] = []

    def refuse(**kwargs):
        attempted.append(kwargs["name"])
        raise PublishError(
            "compile_failed", errors=["rs1: strict refused the row"], extra={"errors_summary": {"unresolved_positions": 1}}
        )

    monkeypatch.setattr(cli, "upgrade_version", refuse)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    out = _sweep(settings, monkeypatch, "--apply")
    assert sorted(attempted) == ["coronary", "coronary_two"]
    assert out.count("✗ just-dna-seq/") == 2
    assert "2 refused" in out
    assert "by type: validation 2 (refused compile_failed 2)" in out
    [kept] = run_root(settings).glob(f"*-upgrade/{SWEEP_FILE}")
    items = json.loads(kept.read_text())["items"]
    assert [i["errors_summary"] for i in items] == [{"unresolved_positions": 1}] * 2
    # A refusal costs its time too: what every handed-over module took is on its record.
    assert all(isinstance(i["seconds"], float) for i in items)


def test_the_terminal_gets_one_line_per_module_and_the_log_gets_the_rest(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    """0.28.2: per-module status and counts by type on the terminal; drift, digests and warnings in run.log.

    A refusal's drift list and an upstream warning logged mid-module were printed between the module
    lines through 0.28.1. Now each is one line, the warning is counted by its logger, and both are in
    the run's log whole.
    """
    _publish(client, api_key, name="coronary")
    _publish(client, api_key, name="coronary_two")
    real = cli.upgrade_version

    def upgrade_version(**kwargs):
        logging.getLogger("just_dna_enricher.enrich").warning("Re-derivation: 1 of 2 re-asked subject(s) moved")
        # RM403's retry line (0.8.1): its own logger, counted as network, not as the enricher's.
        logging.getLogger("just_dna_enricher.net").warning("_rest_rsid(rs1): attempt 1 of 3 failed; retrying")
        if kwargs["name"] == "coronary_two":
            raise PublishError("compile_failed", errors=["rs1 moved: the source names a different event"])
        return real(**kwargs)

    monkeypatch.setattr(cli, "upgrade_version", upgrade_version)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(tmp_path / "runs"))
    out = _sweep(settings, monkeypatch, "--apply", "--force")

    module_lines = [line for line in out.splitlines() if f" {_NS}/" in line]
    assert len(module_lines) == 2, out
    assert any(line.startswith(f"✓ {_NS}/coronary@1.0.0 → 1.0.1 [") for line in module_lines), out
    assert f"✗ {_NS}/coronary_two@1.0.0: compile_failed" in module_lines
    assert "rs1 moved" not in out and "digest sha256:" not in out
    assert "Re-derivation: 1 of 2" not in out
    assert "logged warnings: enrichment 2 (just_dna_enricher.enrich 2); network 2 (just_dna_enricher.net 2)" in out
    assert "1 version(s) upgraded and re-published, 1 refused (above)" in out

    body = _run_log(tmp_path)
    assert [line for line in out.splitlines() if line.strip() and line not in body] == []
    assert "    rs1 moved: the source names a different event" in body
    assert "    digest sha256:" in body
    assert body.count("Re-derivation: 1 of 2 re-asked subject(s) moved") == 2


def test_an_unexpected_failure_is_one_module_and_the_sweep_goes_on(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    _publish(client, api_key, name="coronary")
    _publish(client, api_key, name="coronary_two")
    attempted: list[str] = []

    def explode(**kwargs):
        attempted.append(kwargs["name"])
        raise TimeoutError("the snapshot volume stopped answering")

    monkeypatch.setattr(cli, "upgrade_version", explode)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(tmp_path / "runs"))
    out = _sweep(settings, monkeypatch, "--apply", "--force", exit_code=1)
    assert sorted(attempted) == ["coronary", "coronary_two"]
    assert out.count(": failed TimeoutError") == 2
    assert "2 failed" in out and "by type: timeout 2 (failed TimeoutError 2)" in out
    body = _run_log(tmp_path)
    assert "Traceback" in body and "the snapshot volume stopped answering" in body


def test_the_sweep_writes_its_own_log(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    """Everything the sweep printed is in its run's log, the held module included, without colour codes.

    Through 0.28.0 the sweep wrote only to the terminal, so the list of held modules (the output the
    operator acts on next) was as durable as a scroll-back buffer. A sweep that published nothing
    changed nothing, so its run keeps the log and drops the snapshot.
    """
    _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: "pulled from the old release")
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(tmp_path / "runs"))
    out = _sweep(settings, monkeypatch, "--apply")

    runs = sorted((tmp_path / "runs").glob("*-upgrade"))
    assert len(runs) == 1, runs
    body = (runs[0] / "run.log").read_text()
    printed = [line for line in out.splitlines() if line.strip()]
    assert len(printed) >= 4, out
    assert [line for line in printed if line not in body] == []
    assert f"… held {_NS}/{_NAME}@1.0.0: {HELD_SNAPSHOT}\n    pulled from the old release" in body
    assert "\x1b[" not in body
    assert body.splitlines()[0] == "# registry --mode prod upgrade --apply"
    assert body.rstrip().splitlines()[-1].startswith("# ok") and "nothing changed" in body
    assert not (runs[0] / SNAPSHOT_FILE).exists()
    assert json.loads((runs[0] / "run.json").read_text())["changed"] is False


_JOB_MODULES = {"coronary": "-0.8", "coronary_two": "-0.7", "coronary_three": "-0.6", "coronary_four": "-0.5"}


def _successors(db: Path, storage: Path) -> dict[str, tuple]:
    """Each module's PATCH as a sweep left it: its version, content identity, changelog and stored files.

    Not the digest: an enrich stamps `fetched_at` into `sources.csv`, so two compiles of one spec name
    different bytes whenever they straddle a second (see CLAUDE.md, *Manifest & integrity*)."""
    conn = connect(db)
    try:
        repo = Repository(conn)
        out = {}
        for name in _JOB_MODULES:
            row = repo.get_module_row(_NS, name)
            version = row["latest_version"]
            manifest = ModuleManifest.model_validate_json(
                (storage / version_key(_NS, name, version) / "manifest.json").read_text()
            )
            files = sorted(
                p.relative_to(storage / version_key(_NS, name, version)).as_posix()
                for p in (storage / version_key(_NS, name, version)).rglob("*") if p.is_file()
            )
            out[name] = (version, manifest.content_signature, repo.get_version_changelog(_NS, name, version), files)
        return out
    finally:
        conn.close()


def test_jobs_publish_what_one_worker_publishes_and_revert_to_the_byte(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    """`upgrade --apply --jobs 3` over four modules leaves the catalog `--jobs 1` leaves, and reverts.

    Two copies of one catalog, one per worker count: every module gets the same PATCH with the same
    content signature, changelog and stored files, and each run's journal names exactly the files it
    added. The parallel run is then reverted, and its catalog and storage read back to the byte. The
    first two re-publishes meet at a barrier, so the parallel run is shown to have overlapped rather
    than assumed to.
    """
    for name, weight in _JOB_MODULES.items():
        resp = client.post(
            f"/api/v1/modules/{_NS}/{name}/versions",
            data={"version": "1.0.0"},
            files=[
                ("files", ("module_spec.yaml", _YAML.replace("coronary", name).encode(), "text/yaml")),
                ("files", ("variants.csv", _VARIANTS.replace("-0.8", weight).encode(), "text/csv")),
                ("files", ("studies.csv", _STUDIES.encode(), "text/csv")),
            ],
            headers={"Authorization": f"Bearer {api_key}"},
        )
        assert resp.status_code == 201, resp.text
        _as_0_7_table(app, name=name)
    app.state.repo.conn.commit()
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)

    boxes = {}
    for jobs in (1, 3):
        box = tmp_path / f"jobs{jobs}"
        box.mkdir()
        shutil.copyfile(settings.db_path, box / "registry.db")
        shutil.copytree(settings.local_storage_dir, box / "artifacts")
        boxes[jobs] = box

    real = cli.upgrade_version
    meet = threading.Barrier(2, timeout=60)
    entered: list[str] = []

    def overlapping(**kwargs):
        entered.append(kwargs["name"])
        if len(entered) <= 2:
            meet.wait()  # both of the first two are inside at once, or this raises
        return real(**kwargs)

    outputs, journals = {}, {}
    for jobs, box in boxes.items():
        monkeypatch.setattr(cli, "upgrade_version", overlapping if jobs > 1 else real)
        monkeypatch.setenv("REGISTRY_DB_PATH", str(box / "registry.db"))
        monkeypatch.setenv("REGISTRY_LOCAL_STORAGE_DIR", str(box / "artifacts"))
        monkeypatch.setenv("REGISTRY_RUN_DIR", str(box / "runs"))
        get_settings.cache_clear()
        try:
            result = CliRunner().invoke(cli.app, ["upgrade", "--apply", "--jobs", str(jobs)])
        finally:
            get_settings.cache_clear()
        assert result.exit_code == 0, result.output
        outputs[jobs] = result.output
        (run,) = (box / "runs").glob("*-upgrade")
        journals[jobs] = run
    assert sorted(entered) == sorted(_JOB_MODULES)

    for jobs, out in outputs.items():
        assert f"{len(_JOB_MODULES)} version(s) upgraded and re-published" in out, out
        # One whole line per module on the terminal, however many workers wrote them.
        published = SweepLines.parse(out).published
        assert set(published) == {f"{_NS}/{name}@1.0.0" for name in _JOB_MODULES}, out
        assert all(
            len(block) == 1 and block[0].startswith(f"✓ {label} → 1.0.1 [") for label, block in published.items()
        ), out
        # And each module's detail is in the run's log as one block: its digest line straight under its head.
        log = (journals[jobs] / "run.log").read_text().splitlines()
        for label in published:
            at = [i for i, line in enumerate(log) if f"✓ {label} → 1.0.1 [" in line and " | " in line]
            assert len(at) == 1, (label, log)
            block = log[at[0] + 1:at[0] + 3]
            assert any(line.startswith("    digest sha256:") for line in block), (label, block)

    one, many = (_successors(boxes[j] / "registry.db", boxes[j] / "artifacts") for j in (1, 3))
    assert {name: s[0] for name, s in one.items()} == dict.fromkeys(_JOB_MODULES, "1.0.1")
    assert many == one

    for run in journals.values():
        journal = [json.loads(line) for line in (run / "journal.jsonl").read_text().splitlines()]
        assert {e["op"] for e in journal} == {"add"}
        assert {(e["key"], e["name"]) for e in journal} == {
            (version_key(_NS, name, "1.0.1"), file) for name, (_, _, _, files) in one.items() for file in files
        }

    # Revert the parallel run and read back the catalog and the storage tree it started from.
    box = boxes[3]
    seed_db, seed_tree = db_digest(settings.db_path), _tree_of(settings.local_storage_dir)
    monkeypatch.setenv("REGISTRY_DB_PATH", str(box / "registry.db"))
    monkeypatch.setenv("REGISTRY_LOCAL_STORAGE_DIR", str(box / "artifacts"))
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(box / "runs"))
    get_settings.cache_clear()
    try:
        result = CliRunner().invoke(cli.app, ["revert-run", journals[3].name, "--yes"])
    finally:
        get_settings.cache_clear()
    assert result.exit_code == 0, result.output
    assert db_digest(box / "registry.db") == seed_db
    assert _tree_of(box / "artifacts") == seed_tree


def _tree_of(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_a_sweep_that_publishes_kept_the_catalog_as_it_was_before(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    """The run's snapshot is the catalog before the first PATCH, and its journal names the successor's files."""
    _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(tmp_path / "runs"))
    before = db_digest(settings.db_path)
    _sweep(settings, monkeypatch, "--apply")

    (run,) = sorted((tmp_path / "runs").glob("*-upgrade"))
    record = json.loads((run / "run.json").read_text())
    assert record["changed"] is True and record["db_before"] == before
    assert db_digest(run / SNAPSHOT_FILE) == before != db_digest(settings.db_path)
    journal = [json.loads(line) for line in (run / "journal.jsonl").read_text().splitlines()]
    assert journal and {e["key"] for e in journal} == {f"{_NS}/{_NAME}/1.0.1"}
    assert {e["op"] for e in journal} == {"add"}


# ── 0.30.1: the discriminator, one arm at a time ─────────────────────────────────────────────────────

from just_dna_registry.services.upgrade import (  # noqa: E402 - grouped with the tests that use them
    REDERIVE_CANNOT_SAY,
    REDERIVE_DECLARED_CORRECTION,
    REDERIVE_DECLARED_DERIVATION,
    REDERIVE_NO_SOURCE_RELEASE,
    REDERIVE_OLDER_SNAPSHOT,
    declared_derivation_reason,
    rederive_reasons,
)

_HEAD = "variant_key,rsid,chrom,start,ref,alts,source,authority,source_release\n"
_ENS = "ensembl-variation-2026_07_13-vep116.0"
#: The snapshots this run was given (whale's suite passes its own copy), as in `test_lane_lookup`.
_CACHE = Path(os.environ.get("JUST_DNA_PIPELINES_CACHE_DIR") or "/just-dna-cache")
_INSTALLED = {"ensembl": _ENS, "clinvar": "clinvar_2026-11-01"}


def test_a_current_table_has_no_reason_and_an_authored_row_never_is_one() -> None:
    """Authored rows name no release by construction; counting them would re-derive a module forever."""
    table = _HEAD + f"rs1,rs1,1,10,G,A,cache,ensembl,{_ENS}\nrs9,rs9,1,90,C,T,authored,,\n"
    assert rederive_reasons(table, None, _INSTALLED) == {}


def test_a_pre_08_row_names_no_release() -> None:
    table = _HEAD + "rs1,rs1,1,10,G,A,cache,ensembl,\nrs2,rs2,1,11,G,A,cache,ensembl,\n"
    assert rederive_reasons(table, None, _INSTALLED) == {REDERIVE_NO_SOURCE_RELEASE: 2}
    # A 0.7 table has no such column at all.
    assert rederive_reasons("variant_key,chrom,start,ref,alts\nrs1,1,10,G,A\n", None, _INSTALLED) == {
        REDERIVE_NO_SOURCE_RELEASE: 1
    }


def test_a_link_with_no_release_to_name_is_not_stale_for_naming_none() -> None:
    """V47: gnomAD and live dbSNP rows are written blank by the installed enricher too, so blank says nothing about
    them; a retired link's row, and any row of a table with no such column, are still what a pre-0.8 run wrote."""
    from just_dna_enricher.enrich.releases import LINKS_WITHOUT_A_RELEASE

    assert {"gnomad", "dbsnp", "ensembl-graphql"} <= set(LINKS_WITHOUT_A_RELEASE)
    current = _HEAD + "rs1,rs1,1,10,G,A,gnomad,gnomad,\nrs2,rs2,1,11,G,A,dbsnp,dbsnp,\n"
    assert rederive_reasons(current, None, _INSTALLED) == {}
    retired = _HEAD + "rs1,rs1,1,10,G,A,ensembl-graphql,ensembl,\n"
    assert rederive_reasons(retired, None, _INSTALLED) == {REDERIVE_NO_SOURCE_RELEASE: 1}
    no_column = "variant_key,chrom,start,ref,alts,source\nrs1,1,10,G,A,gnomad\n"
    assert rederive_reasons(no_column, None, _INSTALLED) == {REDERIVE_NO_SOURCE_RELEASE: 1}


def test_a_placement_from_an_older_dbsnp_history_is_stale() -> None:
    """V47's other half: a withdrawn rsID placed from the history lane names that lane's release and authority."""
    row = "rs1,rs1,1,10,G,A,cache,dbsnp,{}\n"
    installed = {**_INSTALLED, "dbsnp": "dbsnp_157"}
    assert rederive_reasons(_HEAD + row.format("dbsnp_157"), None, installed) == {}
    assert rederive_reasons(_HEAD + row.format("dbsnp_156"), None, installed) == {REDERIVE_OLDER_SNAPSHOT: 1}


@pytest.mark.skipif(not (_CACHE / "dbsnp_history").is_dir(), reason="needs the dbsnp_history lane")
def test_the_history_lane_labels_itself_as_its_answers_do() -> None:
    """The comparison above rests on one spelling: what a lookup stamps on a row and what the lane calls itself. Two
    spellings would hold every such row stale for good."""
    from just_dna_enricher.caches import LANES_BY_NAME
    from just_dna_enricher.dbsnp_history import currency_history

    lane = _CACHE / "dbsnp_history"
    label = LANES_BY_NAME["dbsnp_history"].release_label(lane)
    answered = currency_history(["rs332"], lane)
    assert label and answered is not None and answered.release == label


def test_a_row_from_an_older_snapshot_is_the_half_0_28_did_not_see() -> None:
    """The case a plain dry run before this patch called current: every row names a release, an older one."""
    table = _HEAD + "rs1,rs1,1,10,G,A,cache,ensembl,ensembl-variation-2025_01_01-vep113.0\n"
    assert not resolution_needs_rederive(table)
    assert rederive_reasons(table, None, _INSTALLED) == {REDERIVE_OLDER_SNAPSHOT: 1}


def test_an_unreadable_installed_release_is_cannot_say_never_current() -> None:
    table = _HEAD + f"rs1,rs1,1,10,G,A,cache,ensembl,{_ENS}\n"
    assert rederive_reasons(table, None, {"ensembl": None}) == {REDERIVE_CANNOT_SAY: 1}


def test_rm438_a_backfilled_rsid_that_cannot_hold_the_authored_genotype() -> None:
    """S151's shape: a coordinate-keyed row back-filled with an rsID whose alleles cannot be the row's genotype."""
    key = "22:42130692:G:A"
    table = _HEAD + f"{key},rs1065852,22,42130692,G,GTTTTTTTTTTTTTTTT,cache,ensembl,{_ENS}\n"
    variants = "variant_key,chrom,start,ref,genotype\n" + f"{key},22,42130692,G,A/G\n"
    assert rederive_reasons(table, variants, _INSTALLED) == {REDERIVE_DECLARED_CORRECTION: 1}
    hosting = _HEAD + f"{key},rs1065852,22,42130692,G,A,cache,ensembl,{_ENS}\n"
    assert rederive_reasons(hosting, variants, _INSTALLED) == {}


def test_a_table_the_installed_enricher_wrote_has_converged() -> None:
    """A fresh 0.8.5 publish leaves `source_release` blank on rows it carries (measured 2026-11-13); acting on
    that would re-derive the module every sweep. The reasons act only for a table an older enricher wrote."""
    from just_dna_registry.services.upgrade import rederive_converged, table_written_by

    assert table_written_by(b'{"producer": "just-dna-enricher 0.7.0"}') == "0.7.0"
    assert table_written_by(None) is None and table_written_by(b"not json") is None
    assert rederive_converged("0.7.0", "0.8.5") is False
    assert rederive_converged("0.8.5", "0.8.5") is True
    assert rederive_converged(None, "0.8.5") is None


def test_a_table_converges_over_releases_whose_record_declares_no_change() -> None:
    """0.36 (upstream's `needs_rederive`, our S161): over releases whose derivation record declares nothing for
    `resolution.csv`, re-deriving writes the same table, so an enricher patch no longer reopens the module.
    Read off upstream's real records, never a stub; the three answers are each exercised first, so an emptied
    record cannot pass this as "nothing declared"."""
    answers = {
        ("0.8.9", "0.8.10"): declared_rederive("0.8.9", "0.8.10", RESOLUTION_CSV),
        ("0.8.4", "0.8.5"): declared_rederive("0.8.4", "0.8.5", RESOLUTION_CSV),
        ("0.8.7", "0.8.8"): declared_rederive("0.8.7", "0.8.8", RESOLUTION_CSV),
    }
    assert set(answers.values()) == {False, True, None}  # the floor: every arm of the record answered
    for (written, installed), declared in answers.items():
        expected = declared is False
        assert rederive_converged(written, installed) is expected, (written, installed, declared)
    # Backwards (a rewound deploy) and unparseable are "cannot say", never an all-clear.
    assert declared_rederive("0.10.0", "0.9.0", RESOLUTION_CSV) is None
    assert rederive_converged("0.10.0", "0.9.0") is True  # newer than installed: the version witness
    assert rederive_converged("not-a-version", "0.9.0") is None


def test_the_snapshot_arm_acts_on_the_version_witness_alone() -> None:
    """A snapshot that moved on this box is not in upstream's record, so a declared no-change over the
    enricher interval must not silence `older_snapshot_release`; it still acts for a table an older enricher
    wrote. The enricher's arms follow the record."""
    assert declared_rederive("0.8.9", "0.8.10", RESOLUTION_CSV) is False
    assert reasons_act({REDERIVE_OLDER_SNAPSHOT: 3}, "0.8.9", "0.8.10") is True
    assert reasons_act({REDERIVE_OLDER_SNAPSHOT: 3}, "0.8.10", "0.8.10") is False
    assert reasons_act({REDERIVE_NO_SOURCE_RELEASE: 3}, "0.8.9", "0.8.10") is False  # declared: no change
    assert reasons_act({REDERIVE_NO_SOURCE_RELEASE: 3}, "0.8.4", "0.8.5") is True  # declared: RM438
    assert reasons_act({REDERIVE_NO_SOURCE_RELEASE: 3}, "0.8.7", "0.8.8") is True  # cannot say: the old rule
    assert reasons_act({REDERIVE_CANNOT_SAY: 3}, "0.7.0", "0.10.0") is False


def test_the_plan_carries_a_declared_derivation_and_acts_on_it(
    client: TestClient, api_key: str, app, monkeypatch
) -> None:
    """The wiring: `prepare_version_upgrade` adds the arm for a table an older enricher wrote, and it alone
    makes the plan re-derive and act. The table is a current one (every answered row names its release), so
    no table-read arm fires; only the writer is moved back, to the start of a span upstream declares."""
    import just_dna_registry.services.upgrade as upgrade_service

    manifest = _publish(client, api_key)
    installed = installed_enricher()
    rows = _rows(app.state.storage.read_file(version_key(_NS, _NAME, "1.0.0"), RESOLUTION_CSV).decode())
    assert rows and all(r.get("source_release") for r in rows if r.get("source") != "authored")
    current = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest)
    assert current is not None and REDERIVE_DECLARED_DERIVATION not in current.rederive_reasons

    older = next(
        (v for v in ("0.10.0", "0.9.0", "0.8.4") if declared_rederive(v, installed, RESOLUTION_CSV) is True),
        None,
    )
    assert older is not None, f"no span up to {installed} declares a change to resolution.csv"
    monkeypatch.setattr(upgrade_service, "table_written_by", lambda _doc: older)
    prep = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest)
    assert prep is not None and prep.rederive_reasons.get(REDERIVE_DECLARED_DERIVATION)
    assert prep.rederive and prep.rederive_acts


def test_a_declared_change_to_how_a_table_is_derived_is_a_reason_and_converges() -> None:
    """0.38 (format 0.11, the liaison's C3): a table a 0.10 run wrote names its release on every answered row,
    so no table-read arm fires, and RM501/RM502 would reach it only at some later sweep. Upstream's record
    declares the change, so a declared `True` over `(written_by, installed]` is a reason that acts; `None` and
    `False` add nothing, and a table the installed enricher wrote never carries it. Read off upstream's real
    records: the three answers are found first, so an emptied record cannot pass this as "nothing declared"."""
    spans = [("0.8.4", "0.8.5"), ("0.8.9", "0.8.10"), ("0.8.7", "0.8.8"), ("0.10.0", "0.11.0"), ("0.9.0", "0.10.0")]
    answers = {span: declared_rederive(*span, RESOLUTION_CSV) for span in spans}
    assert {True, False, None} <= set(answers.values()), answers  # the floor
    current = _HEAD + f"rs1,rs1,1,10,G,A,cache,ensembl,{_ENS}\nrs2,rs2,1,11,G,A,live,ensembl,{_ENS}\n" + (
        "rs9,rs9,1,90,C,T,authored,,\n"
    )
    assert rederive_reasons(current, None, _INSTALLED) == {}  # nothing on the table says stale
    for (written, installed), declared in answers.items():
        got = declared_derivation_reason(current, written, installed)
        if declared is True:
            assert got == {REDERIVE_DECLARED_DERIVATION: 2}, (written, installed)  # authored rows excluded
            assert reasons_act(got, written, installed) is True
        else:
            assert got == {}, (written, installed, declared)
        # Converged: once the installed enricher wrote the table, the span is empty and nothing is added.
        assert declared_derivation_reason(current, installed, installed) == {}
    authored_only = _HEAD + "rs9,rs9,1,90,C,T,authored,,\n"
    declared_span = next(span for span, declared in answers.items() if declared is True)
    assert declared_derivation_reason(authored_only, *declared_span) == {}  # nothing to re-ask
    assert declared_derivation_reason(current, None, declared_span[1]) == {}  # writer unknown: cannot say


def _held_spec(tmp_path: Path, files: tuple[str, ...]) -> Path:
    spec = tmp_path / "spec"
    spec.mkdir()
    for name in files:
        (spec / name).write_text("x\n")
    return spec


def test_a_held_re_derivation_survives_an_enricher_move_that_declares_nothing_for_its_tables(
    tmp_path: Path, monkeypatch
) -> None:
    """Through 0.35 any enricher move made a held result stale: the 37 h ClinVar re-derivations would have
    been discarded over 0.8.10, a patch that declares no change to `resolution.csv` or `sources.csv`. Since
    0.36 the move counts per table the held spec carries (upstream's `needs_rederive`), and a `None` (an
    unexamined release, a backwards span) keeps the old rule. Read off upstream's real records."""
    settings = Settings(db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "a")
    spec = _held_spec(tmp_path, ("module_spec.yaml", "variants.csv", RESOLUTION_CSV, "sources.csv"))
    real = held.toolchain()
    common = {"drift": {}, "drift_to_read": [], "changelog": "", "offline": False, "run": None}

    def held_under(enricher: str, name: str, **extra: Any) -> held.HeldRederivation:
        monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-enricher": enricher})
        return held.hold(settings, _NS, name, "1.0.0", spec, **common, **extra)

    def now(enricher: str) -> None:
        monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-enricher": enricher})

    snapshots = {"ensembl": _ENS, "clinvar": "clinvar_2026-11-01"}
    drift = held_under("0.8.9", "drift_hold")
    failed = held_under("0.8.9", "failed_hold", reason=held.COMPILE_FAILED, snapshots=snapshots)
    assert {declared_rederive("0.8.9", "0.8.10", t) for t in (RESOLUTION_CSV, "sources.csv")} == {False}
    now("0.8.10")
    assert drift.stale_reason() is None
    assert failed.stale_reason(snapshots) is None

    assert declared_rederive("0.8.9", "0.9.0", "sources.csv") is True  # RM454
    now("0.9.0")
    assert "just-dna-enricher 0.8.9 → 0.9.0" in (drift.stale_reason() or "")
    assert "just-dna-enricher" in (failed.stale_reason(snapshots) or "")

    rewound = held_under("0.10.0", "rewound_hold")
    now("0.9.0")
    assert "just-dna-enricher" in (rewound.stale_reason() or "")  # backwards: cannot say, stale

    bare = tmp_path / "bare"
    bare.mkdir()
    (bare / "module_spec.yaml").write_text("x\n")
    monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-enricher": "0.8.9"})
    no_tables = held.hold(settings, _NS, "bare_hold", "1.0.0", bare, **common)
    now("0.8.10")
    assert "just-dna-enricher" in (no_tables.stale_reason() or "")  # nothing to ask about: the old rule


def test_a_published_re_derivation_counts_its_drift_on_the_line_and_lists_it_in_the_log(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path: Path
) -> None:
    """0.31.1: the module's line says how many subjects want reading; the log lists each; it published."""
    _publish(client, api_key, name="coronary")
    real = cli.upgrade_version
    line = "rs4244285 moved: 10:94781859 G>A -> 10:94781860 G>A"

    def upgrade_version(**kwargs):
        kwargs["drift_out"].append(line)
        return real(**kwargs)

    monkeypatch.setattr(cli, "upgrade_version", upgrade_version)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    monkeypatch.setenv("REGISTRY_RUN_DIR", str(tmp_path / "runs"))
    out = _sweep(settings, monkeypatch, "--apply", "--force")

    [head] = [row for row in out.splitlines() if f" {_NS}/coronary@" in row]
    assert head.startswith(f"✓ {_NS}/coronary@1.0.0 → 1.0.1 [") and head.endswith(" drift to read: 1"), head
    assert "1 re-derived module(s) published with drift worth reading (1 subject(s)" in out
    assert line not in out
    assert f"    drift: {line}" in _run_log(tmp_path)
    assert app.state.repo.version_exists(_NS, "coronary", "1.0.1")


# ── --withhold-rederive keeps the re-derivation; --accept-drift publishes it (0.31.1) ────────────────

_MOVED = SubjectDrift(
    variant_key="rs4244285", before="10:94781859 G>A", after="10:94781860 G>A", respelled=False, case="moved",
)


def test_withheld_drift_is_kept_and_accepting_publishes_it_without_re_deriving(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    """Through 0.31.0 the held re-derivation was dropped with its temporary directory, so accepting it
    re-derived the module again and spent every online request twice."""
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    _inject_drift(monkeypatch, _MOVED)
    enrich_calls.clear()
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest,
    }

    with pytest.raises(PublishError) as refused:
        upgrade_version(**args, withhold=True)
    assert refused.value.detail == "rederive_drift_needs_reading"
    assert refused.value.errors == [str(_MOVED)]
    assert not app.state.repo.version_exists(_NS, _NAME, "1.0.1")
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None and kept.stale_reason() is None
    assert kept.drift_to_read == [str(_MOVED)]
    kept_table = kept.files()[RESOLUTION_CSV]
    assert not resolution_needs_rederive(kept_table.decode())  # the 0.8 table, not the 0.7 one

    drift: list[str] = []
    result = upgrade_version(**args, from_held=kept, drift_out=drift)
    assert result is not None and result[0] == "1.0.1"
    # One re-derivation in all: the accepting publish only merges into the kept, complete table.
    assert [call["rederive"] for call in enrich_calls] == [True, False]
    assert drift == [str(_MOVED)]
    assert "1 moved" in _changelog(app, "1.0.1")
    stored = app.state.storage.read_file(version_key(_NS, _NAME, "1.0.1"), RESOLUTION_CSV)
    assert stored == kept_table
    assert held.find(settings, _NS, _NAME, "1.0.0") is None  # consumed


def test_a_kept_re_derivation_from_another_toolchain_is_never_published(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    _inject_drift(monkeypatch, _MOVED)
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest,
    }
    with pytest.raises(PublishError):
        upgrade_version(**args, withhold=True)
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None
    real = held.toolchain()
    monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-enricher": "0.0.1"})
    assert "just-dna-enricher" in (kept.stale_reason() or "")
    with pytest.raises(UpgradeHeld) as stale:
        upgrade_version(**args, from_held=kept)
    assert stale.value.code == HELD_STALE
    assert not app.state.repo.version_exists(_NS, _NAME, "1.0.1")


def test_the_sweep_withholds_then_accepts_with_one_re_derivation(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    _publish(client, api_key, name="coronary_two")
    _as_0_7_table(app)
    _inject_drift(monkeypatch, _MOVED)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    enrich_calls.clear()

    out = _sweep(settings, monkeypatch, "--apply", "--withhold-rederive", "-m", _NAME)
    assert f"✗ {_NS}/{_NAME}@1.0.0: rederive_drift_needs_reading" in out
    assert "--accept-drift" in out
    assert not app.state.repo.version_exists(_NS, _NAME, "1.0.1")
    # A second withholding sweep reports the kept result again and re-derives nothing.
    out = _sweep(settings, monkeypatch, "--apply", "--withold-rederive", "-m", _NAME)
    assert f"✗ {_NS}/{_NAME}@1.0.0: rederive_drift_needs_reading" in out
    assert [call["rederive"] for call in enrich_calls] == [True]

    out = _sweep(settings, monkeypatch, "--apply", "--accept-drift")
    published = [row for row in out.splitlines() if row.startswith(f"✓ {_NS}/{_NAME}@1.0.0 → 1.0.1")]
    assert len(published) == 1 and " kept" in published[0] and published[0].endswith("drift to read: 1"), out
    # coronary_two was never kept, so --accept-drift leaves it alone rather than re-deriving it.
    assert f"· {_NS}/coronary_two@1.0.0: unchanged not_kept" in out
    assert [call["rederive"] for call in enrich_calls] == [True, False]
    assert not app.state.repo.version_exists(_NS, "coronary_two", "1.0.1")


def test_withholding_and_accepting_at_once_is_refused(settings: Settings, monkeypatch) -> None:
    out = _sweep(settings, monkeypatch, "--apply", "--withhold-rederive", "--accept-drift", exit_code=2)
    assert "not both" in out


# ── A strict compile refusal keeps the re-derivation for the retry (0.33.1) ─────────────────────────────


def _failing_compile(monkeypatch) -> list[bool]:
    """Make the strict compile refuse until the returned switch is flipped, as upstream's S158 did on
    production; the re-derivation before it runs for real."""
    from just_dna_registry.services import publish as publish_service

    real = publish_service.compile_module
    broken = [True]

    def compile_module(spec_dir, out_dir, **kwargs):
        if broken[0]:
            return real(spec_dir, out_dir, **kwargs).model_copy(update={
                "success": False, "manifest": None,
                "errors": ["post-resolution: Duplicate (variant, genotype): (11:108256251:CT:C, C/CT)"],
            })
        return real(spec_dir, out_dir, **kwargs)

    monkeypatch.setattr(publish_service, "compile_module", compile_module)
    return broken


def test_a_compile_refusal_keeps_the_re_derivation_and_a_fixed_compiler_publishes_it(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    """Production, 2026-11-17: ~37 h of online re-derivation, then the compile refused, and the specs went with
    the temporary directory. The refusal now keeps the spec; the retry under a newer compiler compiles it
    with no second re-derivation."""
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    enrich_calls.clear()
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest,
    }

    with pytest.raises(PublishError) as refused:
        upgrade_version(**args)
    assert refused.value.detail == "compile_failed"
    assert refused.value.extra["held_reason"] == held.COMPILE_FAILED
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None and kept.reason == held.COMPILE_FAILED
    releases = installed_snapshot_releases(settings)
    assert kept.record["snapshots"] == releases
    assert not resolution_needs_rederive(kept.files()[RESOLUTION_CSV].decode())  # the re-derived table

    # Upstream ships the fix: the compiler moves, and that is exactly what this hold waits for.
    broken[0] = False
    real = held.toolchain()
    monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-compiler": "9.9.9"})
    assert kept.stale_reason(releases) is None
    result = upgrade_version(**args, from_held=kept)
    assert result is not None and result[0] == "1.0.1"
    assert [call["rederive"] for call in enrich_calls] == [True, False]  # one re-derivation in all
    assert "Resolutions re-derived" in _changelog(app, "1.0.1")
    assert held.find(settings, _NS, _NAME, "1.0.0") is None  # consumed


def test_a_compile_failed_hold_goes_stale_when_what_derived_it_moves(tmp_path: Path, monkeypatch) -> None:
    """The compiler may move under it; the enricher and the snapshot releases may not, and an unread release
    cannot be shown unchanged. A drift hold keeps 0.31.1's rule: the whole toolchain."""
    settings = Settings(db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "a")
    spec = tmp_path / "spec"
    spec.mkdir()
    (spec / "module_spec.yaml").write_text("x")
    snapshots = {"ensembl": _ENS, "clinvar": "clinvar_2026-11-01"}
    common = {"drift": {}, "drift_to_read": [], "changelog": "", "offline": False, "run": None}
    failed = held.hold(settings, _NS, _NAME, "1.0.0", spec, **common, reason=held.COMPILE_FAILED, snapshots=snapshots)
    drift = held.hold(settings, _NS, "other", "1.0.0", spec, **common)
    assert drift.reason == held.DRIFT

    real = held.toolchain()
    monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-compiler": "9.9.9"})
    assert failed.stale_reason(snapshots) is None
    assert "just-dna-compiler" in (drift.stale_reason(snapshots) or "")
    assert "not read" in (failed.stale_reason(None) or "")
    assert "clinvar" in (failed.stale_reason({**snapshots, "clinvar": "clinvar_2026-12-01"}) or "")
    assert "ensembl" in (failed.stale_reason({**snapshots, "ensembl": None}) or "")
    monkeypatch.setattr(held, "toolchain", lambda: {**real, "just-dna-enricher": "9.9.9"})
    assert "just-dna-enricher" in (failed.stale_reason(snapshots) or "")


def test_the_sweep_keeps_on_a_compile_refusal_and_the_next_one_compiles_what_it_kept(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    enrich_calls.clear()

    out = _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    assert f"✗ {_NS}/{_NAME}@1.0.0: compile_failed" in out
    assert "compiles it without re-deriving" in _run_log(settings.db_path.parent)
    assert held.find(settings, _NS, _NAME, "1.0.0") is not None

    broken[0] = False
    out = _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    assert f"✓ {_NS}/{_NAME}@1.0.0 → 1.0.1" in out and "kept" in out
    assert [call["rederive"] for call in enrich_calls] == [True, False]


def test_the_sweep_re_derives_a_compile_failed_hold_whose_snapshot_moved_and_says_why(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None
    record = json.loads((kept.path / held.RECORD).read_text())
    record["snapshots"] = {**record["snapshots"], "clinvar": "clinvar_2026-10-01"}  # derived under an older one
    (kept.path / held.RECORD).write_text(json.dumps(record))

    broken[0] = False
    enrich_calls.clear()
    _sweep(settings, monkeypatch, "-m", _NAME)
    assert held.find(settings, _NS, _NAME, "1.0.0") is not None  # a dry run removes nothing
    _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    assert [call["rederive"] for call in enrich_calls] == [True]  # re-derived, not the stale copy
    assert app.state.repo.version_exists(_NS, _NAME, "1.0.1")
    assert held.find(settings, _NS, _NAME, "1.0.0") is None


def test_a_bound_local_reference_lets_an_indel_module_re_derive_offline(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, tmp_path
) -> None:
    """0.36: offline 0.10 left-aligns an indel against a local FASTA (RM385), so a module that carries one
    needs the network only where this box holds no bound reference. The person: "full ofline mode"."""
    from just_dna_registry.services import reference as ref
    from just_dna_registry.services import upgrade as upgrade_service

    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(upgrade_service, "needs_online_rederive", lambda _files: True)
    held = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest, local_sequences=False)
    local = prepare_version_upgrade(app.state.storage, _NS, _NAME, "1.0.0", manifest, local_sequences=True)
    assert held is not None and held.rederive and held.needs_online
    assert local is not None and local.rederive and not local.needs_online

    # `reference_bound` is the warm-caches record's `bound`, and nothing short of it.
    target = tmp_path / "ref" / "x.fna"
    bound = settings.model_copy(update={"reference_fasta": target})
    assert not upgrade_service.reference_bound(bound)
    target.parent.mkdir()
    target.write_bytes(b">NC_012920.1 test\nGATCACAGGTCTATCACCCTATTAACCACTCACG\n")
    ref.index_reference(target)
    contigs = ref.bind_reference(target)
    assert not upgrade_service.reference_bound(bound)  # read, and nothing binds
    record = json.loads(ref._binding(target).read_text())
    record["contigs"] = dict.fromkeys(contigs, "bound")
    ref._binding(target).write_text(json.dumps(record))
    assert upgrade_service.reference_bound(bound)


def test_the_sweep_header_says_an_indel_is_held_only_where_it_is() -> None:
    """0.36.1: the header read "an indel is held (pass --online)" on a bound reference, the one sweep
    that holds nothing for it. It follows the two facts planning reads: `--online` and the binding."""
    held = cli.rederive_banner(online=False, bound=False)
    placed = cli.rederive_banner(online=False, bound=True)
    online = cli.rederive_banner(online=True, bound=False)
    assert "is held" in held and "warm-caches --apply" in held
    assert "is held" not in placed and "placed offline" in placed
    assert "online where a module carries an indel" in online
    # Bound and online (0.37): no indel goes online, only a kept re-derivation's snapshot misses.
    bound_online = cli.rederive_banner(online=True, bound=True)
    assert "indel" not in bound_online and "snapshot misses" in bound_online


# ── `--online` fills a kept offline re-derivation's snapshot misses (0.37) ─────────────────────────────
#
# The states: a `compile_failed` hold × `--online` × what the fill got. Without `--online` a kept spec is reused
# offline as before; with it, its `not_found` rows are named to the enricher (which never re-asks a recorded
# subject unless named, measured 2026-12-10), the rest carried. A fill the compile still refuses is kept again,
# its answered subjects in `filled` (never asked again) and its unanswered ones in `fill_retry` (asked again).
# A drift hold and a box with nothing missed ask nothing online.


def _miss_one(kept: held.HeldRederivation) -> str:
    """Rewrite one placed row of a kept table as the snapshot miss an offline pass records (`not_found`)."""
    return _miss_in(next((kept.path / held.SPEC).rglob(RESOLUTION_CSV)))


def _miss_in(table: Path) -> str:
    rows = _rows(table.read_text())
    key = rows[0]["variant_key"]
    missed = {
        **dict.fromkeys(rows[0], ""),
        "variant_key": key, "rsid": rows[0]["rsid"], "genome_build": rows[0]["genome_build"],
        "locus_index": "0", "source": "cache", "authority": "ensembl", "status": "not_found",
        "source_release": rows[0]["source_release"],
    }
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows([missed, *(row for row in rows if row["variant_key"] != key)])
    table.write_text(out.getvalue())
    return key


def test_fill_subjects_reads_not_found_rows_less_what_a_fill_answered(tmp_path: Path) -> None:
    settings = Settings(db_path=tmp_path / "r.db", local_storage_dir=tmp_path / "a")
    spec = tmp_path / "spec"
    spec.mkdir()
    head = "variant_key,rsid,chrom,start,status\n"
    (spec / RESOLUTION_CSV).write_text(
        head + "rs1,rs1,,,not_found\nrs2,rs2,,,not_found\nrs3,rs3,1,5,resolved\nrs4,rs4,,,ambiguous\n"
    )
    common = {"drift": {}, "drift_to_read": [], "changelog": "", "offline": True, "run": None}
    failed = held.hold(
        settings, _NS, _NAME, "1.0.0", spec, **common, reason=held.COMPILE_FAILED, snapshots={},
        filled=["rs2"], fill_retry=["rs9"],
    )
    assert failed.fill_subjects() == ["rs1", "rs9"]
    fresh = held.hold(settings, _NS, "fresh", "1.0.0", spec, **common, reason=held.COMPILE_FAILED, snapshots={})
    assert fresh.fill_subjects() == ["rs1", "rs2"]
    # A drift hold compiled nothing yet: it is published as it was read, never filled.
    assert held.hold(settings, _NS, "drift", "1.0.0", spec, **common).fill_subjects() == []


def test_online_fills_a_kept_compile_refusal_and_keeps_what_the_fill_asked(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    """Cardio on whale, 2026-12-07: rs869312410 is not in the snapshot, the strict compile refused, and with a
    bound reference `--online` had nothing to act on. Here the snapshot stands in for live Ensembl (the named
    subject is asked with `offline=True`, so nothing egresses), which is enough to show what is asked and kept."""
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest,
    }
    with pytest.raises(PublishError):
        upgrade_version(**args)
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None
    key = _miss_one(kept)
    assert kept.fill_subjects() == [key]
    before = kept.files()

    real = enricher.enrich
    enrich_calls: list[dict] = []  # as asked, before the stand-in turns the network off

    def live_is_the_snapshot(spec_dir, **kwargs):
        enrich_calls.append(kwargs)
        return real(spec_dir, **{**kwargs, "offline": True})

    monkeypatch.setattr(enricher, "enrich", live_is_the_snapshot)

    # Without --online the kept spec is reused offline, as before: nothing named, nothing online.
    with pytest.raises(PublishError):
        upgrade_version(**args, from_held=kept)
    assert [(c["offline"], c.get("rederive_subjects")) for c in enrich_calls] == [(True, None)]
    enrich_calls.clear()

    # --online: the one miss is named, online, with no re-derivation of anything else.
    with pytest.raises(PublishError) as refused:
        upgrade_version(**args, from_held=kept, online=True)
    assert refused.value.extra["held_reason"] == held.COMPILE_FAILED
    assert [(c["offline"], c["rederive"], c["rederive_subjects"]) for c in enrich_calls] == [(False, False, [key])]
    refilled = held.find(settings, _NS, _NAME, "1.0.0")
    assert refilled is not None and refilled.record["offline"] is False
    assert refilled.filled == [key] and refilled.fill_retry == [] and refilled.fill_subjects() == []
    assert "Snapshot misses asked again online: 1 subject(s)" in refilled.changelog
    assert refilled.changelog.startswith(kept.changelog)
    after = refilled.files()
    assert set(after) == set(before)
    changed = {name for name in before if before[name] != after[name]}
    assert RESOLUTION_CSV in changed
    placed = {row["variant_key"]: row for row in _rows(after[RESOLUTION_CSV].decode())}
    assert placed[key]["status"] == "resolved" and placed[key]["start"]
    carried = [row for row in _rows(before[RESOLUTION_CSV].decode()) if row["variant_key"] != key]
    assert carried and all(row in _rows(after[RESOLUTION_CSV].decode()) for row in carried)
    enrich_calls.clear()

    # A second --online run asks nothing live: the answered miss is never asked twice.
    with pytest.raises(PublishError):
        upgrade_version(**args, from_held=refilled, online=True)
    assert [(c["offline"], c.get("rederive_subjects")) for c in enrich_calls] == [(True, None)]

    # The compiler is fixed: the kept, filled spec publishes, its changelog saying both steps.
    broken[0] = False
    real_toolchain = held.toolchain()
    monkeypatch.setattr(held, "toolchain", lambda: {**real_toolchain, "just-dna-compiler": "9.9.9"})
    again = held.find(settings, _NS, _NAME, "1.0.0")
    assert again is not None
    result = upgrade_version(**args, from_held=again, online=True)
    assert result is not None and result[0] == "1.0.1"
    log = _changelog(app, "1.0.1")
    assert "Resolutions re-derived" in log and "Snapshot misses asked again online" in log
    assert held.find(settings, _NS, _NAME, "1.0.0") is None


def test_a_fill_that_gets_no_answer_is_asked_again(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    """An unreachable Ensembl leaves no row (upstream writes `not_found` only for an answer), so a fill that got
    none is asked again next time rather than being remembered as asked."""
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    _failing_compile(monkeypatch)
    args = {
        "repo": app.state.repo, "storage": app.state.storage, "settings": settings,
        "namespace": _NS, "name": _NAME, "version": "1.0.0", "manifest": manifest,
    }
    with pytest.raises(PublishError):
        upgrade_version(**args)
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None
    key = _miss_one(kept)
    real = enricher.enrich

    def unreachable(spec_dir, **kwargs):
        result = real(spec_dir, **{**kwargs, "offline": True})
        table = next(Path(spec_dir).rglob(RESOLUTION_CSV))
        rows = [row for row in _rows(table.read_text()) if row["variant_key"] != key]
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        table.write_text(out.getvalue())
        return result

    monkeypatch.setattr(enricher, "enrich", unreachable)
    with pytest.raises(PublishError):
        upgrade_version(**args, from_held=kept, online=True)
    refilled = held.find(settings, _NS, _NAME, "1.0.0")
    assert refilled is not None
    assert refilled.filled == [] and refilled.fill_retry == [key] and refilled.fill_subjects() == [key]


def test_the_dry_run_names_the_fill_and_the_gates_it_did_not_run(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    _failing_compile(monkeypatch)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None
    key = _miss_one(kept)

    offline = _sweep(settings, monkeypatch, "--dry-run", "-m", _NAME)
    assert "online_fill" not in offline
    online = _sweep(settings, monkeypatch, "--dry-run", "--online", "--verbose", "-m", _NAME)
    assert f"⇧ {_NS}/{_NAME}@1.0.0: would publish" in online and "kept online_fill" in online
    assert f"asks live Ensembl again about 1 subject(s) the snapshot left unplaced ({key})" in online
    assert "planned, not run: online fill, strict compile" in online


# ── `--dry-run --compile` predicts the publish and keeps what it derived (0.37) ─────────────────────────
#
# The pm's done-means: on a catalog with a module the strict compile refuses, the rehearsal reports it refused with
# the compiler's findings, and the `--apply` after it re-derives nothing for it. A rehearsal that passes is kept
# too, as `held.REHEARSED`, and the apply publishes that spec.


def _published_versions(app) -> set[str]:
    return {row["version"] for row in app.state.repo.list_all_versions(_NS) if row["name"] == _NAME}


def test_the_rehearsal_reports_a_compile_refusal_and_the_apply_re_derives_nothing(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    enrich_calls.clear()

    out = _sweep(settings, monkeypatch, "--dry-run", "--compile", "--verbose", "-m", _NAME)
    assert f"✗ {_NS}/{_NAME}@1.0.0: compile_failed" in out
    assert "Duplicate (variant, genotype)" in out  # the compiler's own finding, not a sentence of ours
    assert _published_versions(app) == {"1.0.0"}
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None and kept.reason == held.COMPILE_FAILED
    assert [call["rederive"] for call in enrich_calls] == [True]

    _sweep(settings, monkeypatch, "--apply", "-m", _NAME)  # still refused, from what was kept
    assert [call["rederive"] for call in enrich_calls] == [True, False]
    broken[0] = False
    out = _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    assert f"✓ {_NS}/{_NAME}@1.0.0 → 1.0.1" in out
    assert [call["rederive"] for call in enrich_calls] == [True, False, False]  # one re-derivation in all


def test_a_passing_rehearsal_stores_nothing_and_the_apply_publishes_what_it_kept(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch, enrich_calls: list[dict]
) -> None:
    _publish(client, api_key)
    _as_0_7_table(app)
    monkeypatch.setattr(cli, "snapshot_not_current", lambda _s: None)
    storage_before = _tree_of(settings.local_storage_dir)
    enrich_calls.clear()

    out = _sweep(settings, monkeypatch, "--dry-run", "--compile", "-m", _NAME)
    assert f"⇧ {_NS}/{_NAME}@1.0.0: would upgrade [" in out and "→ next PATCH · compiled, kept" in out
    assert "planned only" not in out
    assert _published_versions(app) == {"1.0.0"}
    assert _tree_of(settings.local_storage_dir) == storage_before
    kept = held.find(settings, _NS, _NAME, "1.0.0")
    assert kept is not None and kept.reason == held.REHEARSED
    assert kept.stale_reason(installed_snapshot_releases(settings)) is None

    out = _sweep(settings, monkeypatch, "--apply", "-m", _NAME)
    assert f"✓ {_NS}/{_NAME}@1.0.0 → 1.0.1" in out and "kept" in out
    assert [call["rederive"] for call in enrich_calls] == [True, False]
    assert "Resolutions re-derived" in _changelog(app, "1.0.1")
    assert held.find(settings, _NS, _NAME, "1.0.0") is None


def test_compile_is_a_dry_runs_flag(settings: Settings, monkeypatch) -> None:
    out = _sweep(settings, monkeypatch, "--apply", "--compile", exit_code=2)
    assert "--compile is a dry run's" in out


def test_one_online_run_re_derives_is_refused_fills_and_publishes(
    client: TestClient, api_key: str, app, settings: Settings, monkeypatch
) -> None:
    """Production has no kept cardio: its offline re-derivation was timed on 2026-12-07, never kept. So the run
    that re-derives and is refused over a snapshot miss is also the one that asks it live (0.37), from what it
    just kept, with nothing derived twice; before this the operator had to run `--online` twice."""
    manifest = _publish(client, api_key)
    _as_0_7_table(app)
    broken = _failing_compile(monkeypatch)
    real = enricher.enrich
    calls: list[tuple[bool, bool, Any]] = []
    missed: list[str] = []

    def snapshot_misses_one(spec_dir, **kwargs):
        calls.append((kwargs["offline"], kwargs["rederive"], kwargs.get("rederive_subjects")))
        result = real(spec_dir, **{**kwargs, "offline": True})
        if kwargs["rederive"]:
            missed.append(_miss_in(next(Path(spec_dir).rglob(RESOLUTION_CSV))))
        elif kwargs.get("rederive_subjects"):
            broken[0] = False  # what the fill placed is what the compile needed
        return result

    monkeypatch.setattr(enricher, "enrich", snapshot_misses_one)
    result = upgrade_version(
        repo=app.state.repo, storage=app.state.storage, settings=settings,
        namespace=_NS, name=_NAME, version="1.0.0", manifest=manifest, online=True,
    )
    assert result is not None and result[0] == "1.0.1"
    assert calls == [(True, True, None), (False, False, missed)]
    log = _changelog(app, "1.0.1")
    assert "Resolutions re-derived" in log and "Snapshot misses asked again online: 1 subject(s)" in log
    assert held.find(settings, _NS, _NAME, "1.0.0") is None


def test_a_module_enrich_declines_is_not_re_derived_at_every_sweep(
    client: TestClient, api_key: str, app, settings: Settings
) -> None:
    """`enrich()` writes nothing for another organism (upstream RM667), so its table never gains the release a
    re-derivation is for, nor a newer `producer`: the reason acted alone at every sweep, a PATCH each time."""
    dog = _YAML.replace("GRCh38", "ROS_Cfam_1.0\nspecies: 9615")
    resp = client.post(
        f"/api/v1/modules/{_NS}/{_NAME}/versions", data={"version": "1.0.0"},
        files=[("files", (name, text.encode(), "text/plain")) for name, text in (
            ("module_spec.yaml", dog), ("variants.csv", _VARIANTS), ("studies.csv", _STUDIES), (RESOLUTION_CSV, _OLD_TABLE),
        )],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text
    manifest, version, minted = ModuleManifest.model_validate(resp.json()), "1.0.0", []
    # The table an older enricher wrote, which is what lets a reason act by itself.
    attested = VerificationDoc(
        module_hash="sha256:" + "0" * 64, signature="sha256:" + "0" * 64, difficulty=1, nonce=0,
        producer="just-dna-enricher 0.8.4", records=[],
    )
    app.state.storage.store_module(
        version_key(_NS, _NAME, version), {"verification.json": attested.model_dump_json().encode()}
    )
    for _ in range(3):
        prep = prepare_version_upgrade(app.state.storage, _NS, _NAME, version, manifest)
        assert prep is not None and prep.rederive_declined and not prep.rederive and prep.rederive_reasons == {}
        if not prep.would_act(recompile=False):
            break
        done = upgrade_version(
            repo=app.state.repo, storage=app.state.storage, settings=settings,
            namespace=_NS, name=_NAME, version=version, manifest=manifest,
        )
        assert done is not None
        version, manifest = done
        minted.append(version)
    # One, for the 0.3 back-population this `variants.csv` is due; unpatched it was one at each of the three.
    assert minted == ["1.0.1"] and not prep.would_act(recompile=False)
