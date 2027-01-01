"""RegistryClient SDK (0.8.1) — real, in-process coverage of the full REST surface it now wraps
(identity/profile, members, yank, stars, reviews, groups, aggregate stats).

The SDK is synchronous (the CLI depends on that), and a sync httpx client can't drive an async
ASGI transport — so each call is bridged onto a worker thread with `asyncio.to_thread` while the
FastAPI app is driven in-process through Starlette's ASGI transport. Real routers, DB, and auth —
no stubbed HTTP layer."""

import ast
import asyncio
import inspect
import io
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import typer
from fastapi.testclient import TestClient
from sdk_transport import sdk_transport
from test_import import _bare_parquet_zip

from just_dna_registry import client_cli
from just_dna_registry.client import (
    ModeMismatchError,
    RegistryClient,
    RegistryError,
    gather_spec_files,
    pack_spec,
    split_derived,
)
from just_dna_registry.specfiles import DERIVED_DIR, DERIVED_FILES, plan_layout

_NS, _NAME, _VER = "just-dna-seq", "coronary", "1.0.0"


@pytest.fixture
def sdk(app, api_key):
    """A real RegistryClient bound to the in-process app; token = the namespace-owner account."""
    tc = TestClient(app)
    client = RegistryClient(
        "http://testserver", token=api_key, transport=sdk_transport(tc), check_version=False
    )
    try:
        yield client
    finally:
        client.close()


def _seed_module(seed, name: str = _NAME, genes=("LPA",), created_at="2025-01-01T00:00:00Z"):
    return seed(_NS, name, _VER, genes=list(genes), categories=["cardio"], created_at=created_at)


async def test_download_latest_resolves(sdk, seed) -> None:
    _seed_module(seed)  # publishes _NAME @ _VER; latest_version == _VER
    assert await asyncio.to_thread(lambda: sdk.resolve_version(_NS, _NAME, "latest")) == _VER
    assert await asyncio.to_thread(lambda: sdk.resolve_version(_NS, _NAME, "9.9.9")) == "9.9.9"


async def test_whoami_and_profile(sdk) -> None:
    who = await asyncio.to_thread(sdk.whoami)
    assert who["account"] == "antonkulaga" and who["type"] == "user"
    updated = await asyncio.to_thread(
        lambda: sdk.update_profile(display_name="Anton", avatar_url="https://x/a.png")
    )
    assert updated["display_name"] == "Anton" and updated["avatar_url"] == "https://x/a.png"
    assert (await asyncio.to_thread(sdk.whoami))["display_name"] == "Anton"


async def test_members_roundtrip(sdk, app) -> None:
    app.state.repo.create_account("bob")
    roster = await asyncio.to_thread(lambda: sdk.add_member(_NS, "bob", "member"))
    assert {m["account"] for m in roster["members"]} >= {"antonkulaga", "bob"}
    listed = await asyncio.to_thread(lambda: sdk.members(_NS))
    assert any(m["account"] == "bob" for m in listed)
    after = await asyncio.to_thread(lambda: sdk.remove_member(_NS, "bob"))
    assert all(m["account"] != "bob" for m in after["members"])


async def test_stars(sdk, seed) -> None:
    _seed_module(seed)
    starred = await asyncio.to_thread(lambda: sdk.star(_NS, _NAME))
    assert starred["stars"] == 1 and starred["starred_by_me"] is True
    unstarred = await asyncio.to_thread(lambda: sdk.unstar(_NS, _NAME))
    assert unstarred["stars"] == 0


async def test_reviews_highlight_and_curated_stat(sdk, seed, app, repo) -> None:
    _seed_module(seed)
    # Curation comes from outside the namespace (0.32, S33): the review is an outsider's, the highlight the owner's.
    account_id = repo.create_account("outsider")
    repo.add_api_key("mk_live_outsider", account_id)
    outsider = RegistryClient(
        "http://testserver", token="mk_live_outsider", transport=sdk_transport(TestClient(app)), check_version=False
    )
    try:
        posted = await asyncio.to_thread(
            lambda: outsider.review(_NS, _NAME, _VER, rating=5, verdict="verified")
        )
        assert posted[0]["rating"] == 5 and posted[0]["highlighted"] is False
        highlighted = await asyncio.to_thread(
            lambda: sdk.highlight_review(_NS, _NAME, _VER, "outsider")
        )
        assert highlighted[0]["highlighted"] is True
        # The highlight is what the `curated` group/stat keys on.
        curated = await asyncio.to_thread(lambda: sdk.catalog_stats(group="curated"))
        assert curated["curated"] == 1
        assert await asyncio.to_thread(lambda: outsider.delete_review(_NS, _NAME, _VER)) == []
    finally:
        outsider.close()


async def test_yank_unyank(sdk, seed) -> None:
    _seed_module(seed)
    assert (await asyncio.to_thread(lambda: sdk.yank(_NS, _NAME, _VER)))["yanked"] is True
    assert (await asyncio.to_thread(lambda: sdk.unyank(_NS, _NAME, _VER)))["yanked"] is False


async def test_groups_and_catalog_stats(sdk, seed) -> None:
    _seed_module(seed)
    _seed_module(seed, name="cardio2", genes=("APOB", "PCSK9"), created_at="2025-02-01T00:00:00Z")
    keys = [g["key"] for g in await asyncio.to_thread(sdk.groups)]
    assert keys[0] == "all" and "curated" in keys
    stats = await asyncio.to_thread(sdk.catalog_stats)
    assert stats["modules"] >= 2 and stats["genes"] >= 3 and stats["namespaces"] == 1


# ── 0.11: pre-flight, and the two gaps that were open until now ───────────────


def _write_spec(tmp_path, name: str = _NAME):
    spec = tmp_path / "spec"
    spec.mkdir(exist_ok=True)
    (spec / "module_spec.yaml").write_text(
        f'schema_version: "1.0"\nmodule:\n  name: {name}\n  title: T\n'
        f"  description: d\n  report_title: R\ngenome_build: GRCh38\n"
    )
    (spec / "variants.csv").write_text(
        "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
        "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
    )
    (spec / "studies.csv").write_text(
        "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,1,T,0.05,E,U\n"
    )
    return spec


async def test_content_signature_is_computed_locally(sdk, tmp_path) -> None:
    """No HTTP at all — that is the point. A publisher can dedup before uploading anything."""
    spec = _write_spec(tmp_path)
    signature = await asyncio.to_thread(lambda: sdk.content_signature(spec))
    assert signature.startswith("sha256:")


async def test_is_published_reports_free_then_taken(sdk, tmp_path, app) -> None:
    spec = _write_spec(tmp_path)
    assert await asyncio.to_thread(lambda: sdk.is_published(spec)) == []

    published = await asyncio.to_thread(lambda: sdk.publish(_NS, _NAME, _VER, spec))
    taken = await asyncio.to_thread(lambda: sdk.is_published(spec))
    assert [(v.name, v.version) for v in taken] == [(_NAME, _VER)]
    assert published.content_signature == await asyncio.to_thread(
        lambda: sdk.content_signature(spec)
    )


async def test_is_published_answers_the_named_question_too(sdk, tmp_path) -> None:
    """S10's client half: the unfiltered call cannot tell "taken" from "mine".

    `is_published` is name-independent by design — the right shape for classifying a local corpus,
    the wrong one for a verdict, since publish allows a later version of the *same* module built from
    unchanged data. Naming the module you intend to publish under restores "empty list = free to
    publish", which is what the docstring had been claiming unconditionally.
    """
    spec = _write_spec(tmp_path)
    await asyncio.to_thread(lambda: sdk.publish(_NS, _NAME, _VER, spec))

    assert [v.name for v in await asyncio.to_thread(lambda: sdk.is_published(spec))] == [_NAME]
    assert await asyncio.to_thread(
        lambda: sdk.is_published(spec, namespace=_NS, name=_NAME)
    ) == []
    assert [
        v.name
        for v in await asyncio.to_thread(
            lambda: sdk.is_published(spec, namespace=_NS, name="rebranded")
        )
    ] == [_NAME]

    # Half a module name matches nothing, so it would silently answer the unfiltered question.
    with pytest.raises(ValueError):
        await asyncio.to_thread(lambda: sdk.is_published(spec, namespace=_NS))


async def test_validate_returns_a_typed_report(sdk, tmp_path) -> None:
    report = await asyncio.to_thread(lambda: sdk.validate(_NS, _NAME, _write_spec(tmp_path)))
    assert report.valid is True and report.strict is True
    assert report.stats.variant_count == 1
    assert report.content_signature is not None
    # The ceiling-free branchable field (S1). Typed through the SDK, not just present on the wire.
    assert report.would_publish_module_level is True


async def test_check_returns_a_typed_report(sdk, tmp_path) -> None:
    report = await asyncio.to_thread(
        lambda: sdk.check(_NS, _NAME, _write_spec(tmp_path), offline=True)
    )
    assert report.would_publish is True
    assert report.enrichment is not None and report.enrichment.offline is True


async def test_the_cli_prints_what_0_40_adds_to_the_check(capsys, monkeypatch) -> None:
    """A field only the JSON carries reaches nobody at a terminal: one line for each thing 0.40 reports."""
    from just_dna_registry import client_cli
    from just_dna_registry.models.api import (
        AnswerUsageEntry,
        CheckReport,
        DoiCitationEntry,
        EnrichmentReport,
        HlaAssignmentSummary,
        LaneAgreementCheck,
        LiteratureCheck,
        LitvarCheck,
        LitvarLocus,
        StaleRsidEntry,
        ValidationReport,
    )

    report = CheckReport(
        validation=ValidationReport(valid=True, strict=False, would_publish_module_level=True),
        enrichment=EnrichmentReport(
            stale_rsids=[StaleRsidEntry(rsid="rs1", state="merged", current="rs2", live_asked=False)],
            hla_assignment=HlaAssignmentSummary(subjects=2, skipped="no_reference", detail="no local snapshot"),
            answer_usage=[AnswerUsageEntry(source="ensembl", release="116", stored=3, live=1)],
            literature=LiteratureCheck(
                quotes_authored=4, quotes_found=1, quotes_checked=2, quotes_unchecked=2, quotes_unexamined=1,
                fulltext_misses=["31427789"], quotes_not_found=["27928499"], citations_without_pmid=1,
                unread_supplements={"31427789": {"size cap": ["table_s1.xlsx"]}},
                doi_citations=[DoiCitationEntry(doi="10.1/x", exists=False, asked=True)],
            ),
            repeat_bands=LaneAgreementCheck(release="v1", compared=1, findings=["HTT: moved"], withheld_count=7),
            litvar=LitvarCheck(
                loci=[LitvarLocus(rsid="rs1", asked_tier="allele", tier="position", reason="x", detail="rs1: position")],
                without_rsid=["1:5"], unreachable=["clingen"],
            ),
        ),
        would_publish=True, elapsed_seconds=0.1,
    )
    monkeypatch.setattr(client_cli, "_client", lambda *a, **k: _StubCheck(report))
    client_cli.check(
        _NS, _NAME, Path("."), strict=False, offline=False, frequencies=False, literature=True,
        identifiers=False, acmg=False, pgx=False, use=None, pack=False, url=None, token=None,
    )
    printed = capsys.readouterr().out
    for said in (
        "live dbSNP did not answer", "HLA allele names were not checked (no_reference)", "3 answered from this",
        "1 of 2 checked quotes found", "1 of them never read", "not all searched: PMID 31427789", "lack the quote: 27928499", "knows 10.1/x",
        "not read, so a quote not found there is unchecked: 31427789 (size cap)",
        "repeat bands (STRchive): 1 compared with v1, 1 difference(s), 7 not comparable", "HTT: moved",
        "litvar: 1 position; 1 without an rsID", "rs1: position", "clingen", "✓ would publish",
    ):
        assert said in printed, (said, printed)


async def test_the_cli_prints_a_pass_that_reached_nothing(capsys, monkeypatch) -> None:
    """An outage must reach the screen, not just the JSON.

    The frequency, literature and ACMG passes print no summary line of their own, so a pass that
    reached nothing renders as an entirely clean check — the same empty-list trap one layer up. This
    is the only place `unreachable` becomes visible for three of the five, which is why it prints
    before any findings rather than beside them.
    """
    from just_dna_registry import client_cli
    from just_dna_registry.models.api import (
        CheckReport,
        EnrichmentReport,
        FrequencyCheck,
        ValidationReport,
    )

    report = CheckReport(
        validation=ValidationReport(valid=True, strict=False, would_publish_module_level=True),
        enrichment=EnrichmentReport(
            frequencies=FrequencyCheck(unreachable=["gnomad"], warnings=["gnomAD 503"]),
        ),
        would_publish=True,
        elapsed_seconds=0.1,
    )
    monkeypatch.setattr(client_cli, "_client", lambda *a, **k: _StubCheck(report))
    # Returns rather than exiting: `would_publish` is true, and an upstream outage is not a failed
    # check. Only `✗ would NOT publish` raises `typer.Exit(1)`.
    client_cli.check(
        _NS, _NAME, Path("."), strict=False, offline=False, frequencies=True, literature=False,
        identifiers=False, acmg=False, pgx=False, use=None, pack=False, url=None, token=None,
    )

    printed = capsys.readouterr().out
    assert "gnomad" in printed
    assert "unchecked, not clean" in printed
    assert "✓ would publish" in printed


async def test_the_cli_prints_a_quote_that_is_the_articles_own_title(capsys, monkeypatch) -> None:
    """The three quote counters can all agree and still establish nothing (enricher 0.6.6 / RM118).

    A `provenance_quote` that is the cited article's own title appears in that article's fulltext by
    construction, so the grounding check *cannot* fail on it: `quotes_authored`, `quotes_found` and
    `quotes_unchecked` come back 1/1/0 while no claim has been evidenced. The counters are the
    literature pass's only summary, so without a line of its own the finding reaches nobody — the
    same half-a-fix this file's outage test exists for.

    Yellow, and `would_publish` stays true: it is a defect in the evidence an author can fix, not a
    reason for this server to refuse the module.
    """
    from just_dna_registry import client_cli
    from just_dna_registry.models.api import (
        CheckReport,
        EnrichmentReport,
        LiteratureCheck,
        ValidationReport,
    )

    report = CheckReport(
        validation=ValidationReport(valid=True, strict=False, would_publish_module_level=True),
        enrichment=EnrichmentReport(
            literature=LiteratureCheck(
                quotes_authored=1, quotes_found=1, quotes_unchecked=0,
                titles_as_quotes=["31427789"],
            ),
        ),
        would_publish=True,
        elapsed_seconds=0.1,
    )
    monkeypatch.setattr(client_cli, "_client", lambda *a, **k: _StubCheck(report))
    client_cli.check(
        _NS, _NAME, Path("."), strict=False, offline=False, frequencies=False, literature=True,
        identifiers=False, acmg=False, pgx=False, use=None, pack=False, url=None, token=None,
    )

    printed = capsys.readouterr().out
    assert "31427789" in printed
    assert "ground nothing" in printed
    assert "literature.csv" in printed  # replacing the quote alone keeps the title's result (upstream RM809)
    assert "✓ would publish" in printed


class _StubCheck:
    """Returns one prepared report. The renderer is what is under test, not the transport."""

    def __init__(self, report) -> None:
        self._report = report

    def check(self, *_a, **_k):
        return self._report

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        pass


async def test_health_is_wrapped(sdk) -> None:
    """Mounted outside `/api/v1`, which is why it went unwrapped until 0.11."""
    health = await asyncio.to_thread(sdk.health)
    assert health["status"] == "ok"
    assert health["mode"] == "prod", "the test app builds default Settings, which are production"
    # S4's ops fields ride through untyped on purpose — `/health` is a dict, not a contract model.
    assert set(health["catalog"]) == {"modules", "versions", "yanked", "namespaces"}
    assert set(health["enrichment"]) == {"active", "queued", "limit"}


async def test_expect_mode_refuses_the_wrong_deployment(app, api_key, tmp_path) -> None:
    """S3: the guard that makes a rehearsal target verifiable rather than merely declared.

    The failure it exists for is the one the service cannot undo — a publish aimed at the polygon
    that lands on production spends a version number and claims the data's `content_hash` globally,
    and there is no delete verb there to take it back. So it has to raise before the first request
    that could spend anything, not after.
    """
    tc = TestClient(app)  # default Settings — a production instance
    spec = _write_spec(tmp_path)

    aiming_at_the_polygon = RegistryClient(
        "http://testserver", token=api_key, transport=sdk_transport(tc), expect_mode="test"
    )
    # Up front, and again on a call that would have spent something — the guard is worth nothing if
    # it only answers when asked directly.
    with pytest.raises(ModeMismatchError) as caught:
        await asyncio.to_thread(aiming_at_the_polygon.assert_compatible)
    assert caught.value.expected == "test" and caught.value.actual == "prod"
    with pytest.raises(ModeMismatchError):
        await asyncio.to_thread(lambda: aiming_at_the_polygon.validate(_NS, _NAME, spec))
    aiming_at_the_polygon.close()

    correct = RegistryClient(
        "http://testserver", token=api_key, transport=sdk_transport(tc), expect_mode="prod"
    )
    assert (await asyncio.to_thread(lambda: correct.validate(_NS, _NAME, spec))).valid is True
    correct.close()


async def test_expect_mode_survives_check_version_being_off(app, api_key) -> None:
    """The two guards answer different questions, so silencing one must not silence the other.

    A caller who turned off the contract check has not thereby agreed to publish on an instance
    whose identity nobody established. An older server that cannot report a mode fails the same way,
    for the same reason: asking for verification and getting silence is not a pass.
    """
    tc = TestClient(app)
    client = RegistryClient(
        "http://testserver",
        token=api_key,
        transport=sdk_transport(tc),
        check_version=False,
        expect_mode="test",
    )
    with pytest.raises(ModeMismatchError):
        await asyncio.to_thread(client.assert_compatible)
    client.close()


async def test_issue_jwt_token_is_wrapped(sdk, api_key) -> None:
    """501 when the server has no `jwt_secret` — which is the default, so that is the wired path."""
    from just_dna_registry.client import RegistryError

    with pytest.raises(RegistryError) as caught:
        await asyncio.to_thread(lambda: sdk.issue_jwt_token(api_key))
    assert caught.value.status_code == 501


async def test_a_429_reaches_the_sdk_with_its_bucket_and_wait(tmp_path) -> None:
    """S23: the server sent `Retry-After` on every `429` and `RegistryError` dropped it, so from
    Python the refusal was the word `rate_limited` and nothing else. Driven through a real `429`
    rather than a constructed error, so the header names are the ones the server actually sends."""
    from just_dna_registry.api.app import create_app
    from just_dna_registry.client import RegistryError
    from just_dna_registry.config import Settings

    settings = Settings(
        db_path=tmp_path / "m.db", local_storage_dir=tmp_path / "a", rate_search_per_min=1
    )
    tc = TestClient(create_app(settings))
    client = RegistryClient("http://testserver", transport=sdk_transport(tc), check_version=False)
    try:
        await asyncio.to_thread(client.list_modules)
        with pytest.raises(RegistryError) as caught:
            await asyncio.to_thread(client.list_modules)
    finally:
        client.close()
    err = caught.value
    assert err.status_code == 429 and err.detail == "rate_limited"
    assert err.bucket == "search"
    assert err.retry_after == math.ceil(60 / settings.rate_search_per_min)
    assert "search bucket" in str(err) and f"{err.retry_after}s" in str(err)
    # An error with no such headers answers None rather than raising — every other status.
    bare = RegistryError(404, "module_not_found")
    assert bare.retry_after is None and bare.bucket is None and bare.headers == {}


async def test_the_cli_client_explains_a_429_on_the_way_out(tmp_path, capsys) -> None:
    """The renderer half: `registry-client` explains a `429` from `_CliClient.__exit__`, once, for
    every command — so a `typer.Exit(1)` replaces the `RegistryError` while it is propagating, and
    what reaches the terminal names the bucket and the wait rather than `HTTP 429: rate_limited`."""
    from just_dna_registry.api.app import create_app
    from just_dna_registry.config import Settings

    settings = Settings(
        db_path=tmp_path / "m.db", local_storage_dir=tmp_path / "a", rate_search_per_min=1
    )
    tc = TestClient(create_app(settings))

    def run() -> None:
        with client_cli._CliClient(
            "http://testserver", None, transport=sdk_transport(tc), check_version=False
        ) as c:
            c.list_modules()
            c.list_modules()

    with pytest.raises(typer.Exit) as caught:
        await asyncio.to_thread(run)
    assert caught.value.exit_code == 1
    assert isinstance(caught.value.__cause__, RegistryError)
    out = capsys.readouterr().out
    assert "rate limited" in out and "`search` bucket" in out
    assert f"{math.ceil(60 / settings.rate_search_per_min)}s" in out


async def test_check_threads_pgx_and_declared_use(sdk, tmp_path) -> None:
    """The two axes must reach the server, or the SDK quietly answers a different question."""
    report = await asyncio.to_thread(
        lambda: sdk.check(
            _NS, _NAME, _write_spec(tmp_path),
            offline=True, pgx=True, declared_use="non_commercial",
        )
    )
    assert report.enrichment is not None
    assert report.enrichment.pgx is not None
    assert report.enrichment.pgx.declared_use == "non_commercial"


async def test_versions_is_pageable(sdk, seed) -> None:
    """The listing is paged server-side, so an unpageable wrapper can only ever see the first page —
    which for a module with a long history is not the page you want."""
    for minor in range(3):
        seed(_NS, _NAME, f"1.{minor}.0", genes=["LPA"], categories=["cardio"],
             created_at=f"2025-0{minor + 1}-01T00:00:00Z")
    first = await asyncio.to_thread(lambda: sdk.versions(_NS, _NAME, page=1, per_page=2))
    second = await asyncio.to_thread(lambda: sdk.versions(_NS, _NAME, page=2, per_page=2))
    assert first["total"] == 3 and (first["page"], first["per_page"]) == (1, 2)
    assert len(first["items"]) == 2 and len(second["items"]) == 1
    listed = {v["version"] for v in first["items"] + second["items"]}
    assert listed == {"1.0.0", "1.1.0", "1.2.0"}


async def test_the_version_list_reaches_the_client_with_both_identities(sdk, tmp_path) -> None:
    """SDK parity for S14's two fields, driven through a real publish rather than a seed.

    `versions()` returns the decoded body rather than a typed model, so the fields arrive without the
    wrapper being touched — which is exactly why it needs a test: nothing in the client would fail if
    the server stopped sending them. Asserted against the manifest the same publish produced, so the
    check is that the list agrees with the document rather than that a key is present.
    """
    spec = _write_spec(tmp_path, name="identities")
    published = await asyncio.to_thread(lambda: sdk.publish(_NS, "identities", _VER, spec))

    listed = await asyncio.to_thread(lambda: sdk.versions(_NS, "identities"))
    row = next(v for v in listed["items"] if v["version"] == _VER)

    assert row["content_signature"] == published.content_signature
    assert row["artifact_digest"] == published.artifact.digest
    assert row["resolution"]["signature"] == published.compilation.resolution_signature
    assert row["resolution"]["sources"] == list(published.compilation.resolution_sources)


async def test_import_module_threads_genome_build(sdk, tmp_path) -> None:
    """`genome_build` is the one importable form field that is *inside* `artifact.digest`, and the
    SDK dropped it — so an SDK import of a GRCh37 archive silently produced GRCh38 identity keys.
    The assertion is on the bytes, because a relabel would pass a metadata check: declaring the
    build has to reproduce the digest the module was compiled to.

    (`tests/test_import.py` proves the same over raw HTTP; this is the wrapper, which is the half
    the webui and the CLI actually call.)
    """
    archive, original_digest = _bare_parquet_zip(tmp_path, "GRCh37")
    zip_path = tmp_path / "legacy.zip"
    zip_path.write_bytes(archive)

    guessed = await asyncio.to_thread(
        lambda: sdk.import_module(_NS, "hfe_build", "1.0.0", zip_path)
    )
    assert guessed.artifact.digest != original_digest, "no manifest in the archive → GRCh38 default"

    declared = await asyncio.to_thread(
        lambda: sdk.import_module(
            _NS, "hfe_build", "1.0.1", zip_path, display={"genome_build": "GRCh37"}
        )
    )
    assert declared.artifact.digest == original_digest


# ── The parity guard: a route with no client method is an unfinished route ─────
#
# SDK↔API drift is what blocked webui publishing in 0.8.1, so the coverage is asserted structurally
# rather than trusted to review. The table is the contract: adding a route without wrapping it fails
# here with the route named, and so does renaming a client method out from under one.

_CLIENT_MODULES: tuple[str, ...] = (
    "client.py", "client_cli.py", "store.py", "errors.py", "bundle.py", "manifest_views.py", "catalog_index.py",
)

#: What a base `pip install just-dna-registry` does **not** get. The compiler is the `compiler`
#: extra, the enricher and FastAPI are the `server` extra, and `just_dna_registry.services.*` imports
#: the compiler at module level — so a single import of one of those from the client path turns
#: `registry-client` into an ImportError on every install that did not ask for a server.
_SERVER_ONLY_PREFIXES: tuple[str, ...] = (
    "just_dna_compiler", "just_dna_enricher", "just_dna_registry.services",
    "fastapi", "starlette", "uvicorn",
)


def _module_level_imports(path: Path) -> set[str]:
    """Imports at the top level of a module — deliberately not `ast.walk`.

    A guarded `try/except ImportError` **inside a function** is the documented exception and is how
    `RegistryClient.content_signature` reaches the compiler tier without requiring it. Walking the
    whole tree would flag that and make the guard unusable, which is how a real boundary test gets
    deleted for crying wolf.
    """
    names: set[str] = set()
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_the_client_path_imports_nothing_the_base_install_lacks() -> None:
    """`registry-client` has to work on `pip install just-dna-registry`, with no extra.

    Caught in the act: `registry-client derived` wanted the name of the note file the server puts in
    its archive, and importing `services.derived` to get it would have pulled `just_dna_compiler`
    through `services.publish` into every client install. The constant moved to `specfiles`, which
    both sides already share; this test is what makes the next one fail loudly instead of at a user's
    terminal.
    """
    root = Path(__file__).resolve().parents[1] / "src" / "just_dna_registry"
    for filename in _CLIENT_MODULES:
        for imported in _module_level_imports(root / filename):
            assert not imported.startswith(_SERVER_ONLY_PREFIXES), (
                f"{filename} imports `{imported}` at module level, which a base install does not "
                f"have — move the shared name to `specfiles`, or guard the import inside the "
                f"function that needs it"
            )


_WRAPPED_ROUTES: dict[tuple[str, str], tuple[str, ...]] = {
    ("GET", "/health"): ("health",),
    ("GET", "/api/v1/version"): ("server_version",),
    ("GET", "/api/v1/pubkey"): ("pubkey",),
    ("GET", "/api/v1/caches"): ("cache_status",),
    ("GET", "/api/v1/upgrade/status"): ("upgrade_status",),
    ("POST", "/api/v1/drafts"): ("draft",),
    ("GET", "/api/v1/hint/variant"): ("hint_variant",),
    ("POST", "/api/v1/hint/variants"): ("hint_variants",),
    ("GET", "/api/v1/hint/citation"): ("hint_citation",),
    ("GET", "/api/v1/hint/gene"): ("hint_gene",),
    ("GET", "/api/v1/hint/trait"): ("hint_trait",),
    ("GET", "/api/v1/hint/litvar"): ("hint_litvar",),
    ("GET", "/api/v1/hint/eqtl"): ("hint_eqtl",),
    ("GET", "/api/v1/hint/old-assembly"): ("hint_old_assembly",),
    ("POST", "/api/v1/modules/{namespace}/{name}/derived"): ("derived",),
    ("POST", "/api/v1/auth/register"): ("register",),
    ("POST", "/api/v1/auth/tokens"): ("issue_jwt_token",),
    ("GET", "/api/v1/auth/whoami"): ("whoami",),
    ("PATCH", "/api/v1/auth/whoami"): ("update_profile",),
    ("POST", "/api/v1/admin/accounts/{account}/merge"): ("merge_accounts",),
    ("POST", "/api/v1/auth/rename"): ("rename_account",),
    ("POST", "/api/v1/namespaces/{namespace}/rename"): ("rename_namespace",),
    ("GET", "/api/v1/lanes/{lane}"): ("lane_tables",),
    ("GET", "/api/v1/variants"): ("variant_claims",),
    ("GET", "/api/v1/genes/{symbol}/claims"): ("gene_claims",),
    ("POST", "/api/v1/lanes/{lane}/{table}"): ("lane_rows",),
    ("POST", "/api/v1/lanes/{lane}/{table}/range"): ("lane_range",),
    ("GET", "/api/v1/seqrepo/1/ping"): ("seqrepo_ping",),
    ("GET", "/api/v1/seqrepo/1/metadata/{identifier}"): ("seqrepo_metadata",),
    ("GET", "/api/v1/seqrepo/1/sequence/{identifier}"): ("seqrepo_sequence",),
    ("POST", "/api/v1/admin/accounts/{account}/rename"): ("admin_rename_account",),
    ("GET", "/api/v1/admin/runs"): ("runs",),
    ("GET", "/api/v1/admin/runs/{run_id}"): ("run",),
    ("GET", "/api/v1/admin/runs/{run_id}/log"): ("run_log",),
    ("POST", "/api/v1/auth/rotate"): ("rotate_key",),
    ("GET", "/api/v1/admin/deploy"): ("deploy_status",),
    ("POST", "/api/v1/admin/deploy"): ("deploy",),
    # `list_modules` alone — `catalog_stats` paged it before 0.28 (and still does against an older
    # server), and listing a roll-up here would let its own `namespace=`/`group=` arguments stand in
    # for filters the real wrapper had dropped. It has its own route now, below.
    ("GET", "/api/v1/modules"): ("list_modules",),
    ("GET", "/api/v1/modules/groups"): ("groups",),
    ("GET", "/api/v1/stats"): ("catalog_stats",),
    ("GET", "/api/v1/modules/lookup"): ("lookup_by_digest", "lookup_by_signature"),
    ("POST", "/api/v1/modules/lookup"): ("lookup_by_digests", "lookup_by_signatures"),
    ("GET", "/api/v1/modules/{namespace}/{name}"): ("get_module", "resolve_version"),
    ("POST", "/api/v1/modules/{namespace}/{name}/validate"): ("validate",),
    ("POST", "/api/v1/modules/{namespace}/{name}/check"): ("check",),
    ("PUT", "/api/v1/modules/{namespace}/{name}/star"): ("star",),
    ("DELETE", "/api/v1/modules/{namespace}/{name}/star"): ("unstar",),
    ("GET", "/api/v1/modules/{namespace}/{name}/reviews"): ("reviews",),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions"): ("versions",),
    ("POST", "/api/v1/modules/{namespace}/{name}/versions"): ("publish",),
    ("POST", "/api/v1/modules/{namespace}/{name}/versions/import"): ("import_module",),
    ("PATCH", "/api/v1/modules/{namespace}/{name}/versions/{version}"): ("amend_changelog",),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/manifest"): ("manifest",),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/logs"): ("logs",),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/download"): (
        "download", "get_tarball",
    ),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/files/{file_path}"): (
        "_fetch_file",
    ),
    ("POST", "/api/v1/modules/{namespace}/{name}/versions/{version}/logo"): ("amend_logo",),
    ("POST", "/api/v1/modules/{namespace}/{name}/versions/{version}/readme"): ("amend_readme",),
    # Module-level, unlike the readme and logo beside it: those describe an artifact, this describes
    # the module a search finds, and a subtitle that differed by version would be a card whose text
    # changed when a patch was published.
    ("PATCH", "/api/v1/modules/{namespace}/{name}/short-description"): ("set_short_description",),
    ("POST", "/api/v1/modules/{namespace}/{name}/versions/{version}/yank"): ("yank", "unyank"),
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/reviews"): ("reviews",),
    ("PUT", "/api/v1/modules/{namespace}/{name}/versions/{version}/reviews"): ("review",),
    ("DELETE", "/api/v1/modules/{namespace}/{name}/versions/{version}/reviews"): (
        "delete_review",
    ),
    ("PUT", "/api/v1/modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight"): (
        "highlight_review",
    ),
    (
        "DELETE",
        "/api/v1/modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight",
    ): ("highlight_review",),
    ("POST", "/api/v1/namespaces"): ("claim_namespace",),
    ("GET", "/api/v1/namespaces/{namespace}"): ("namespace_available",),
    ("GET", "/api/v1/namespaces/{namespace}/members"): ("members",),
    ("POST", "/api/v1/namespaces/{namespace}/members"): ("add_member",),
    ("DELETE", "/api/v1/namespaces/{namespace}/members/{member}"): ("remove_member",),
    ("POST", "/api/v1/orgs"): ("create_org",),
    ("GET", "/api/v1/orgs/{org}/members"): ("org_members",),
    ("POST", "/api/v1/orgs/{org}/members"): ("add_org_member",),
    ("DELETE", "/api/v1/orgs/{org}/members/{member}"): ("remove_org_member",),
    ("PUT", "/api/v1/orgs/{org}/members/{member}/role"): ("set_org_role",),
    ("POST", "/api/v1/orgs/{org}/namespaces"): ("create_org_namespace",),
    ("PATCH", "/api/v1/orgs/{org}/settings"): ("update_org_settings",),
    # Mounted only on a test instance (`REGISTRY_MODE=test`), and covered here anyway — see
    # `test_every_route_is_wrapped_by_a_client_method` for why the guard enumerates both modes.
    ("DELETE", "/api/v1/modules/{namespace}/{name}/versions/{version}"): ("delete_version",),
    ("DELETE", "/api/v1/modules/{namespace}/{name}"): ("delete_module",),
}


def _server_routes(app) -> set[tuple[str, str]]:
    return {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }


def test_every_route_is_wrapped_by_a_client_method(app, tmp_path) -> None:
    """Every served route has a client method — **in both deployment modes**.

    The `app` fixture is a production instance, and 0.12 added routes that only exist on the polygon
    (`DELETE` on a module/version). Enumerating one mode would have let those ship unwrapped: the guard
    would have passed while the SDK had no method for a live endpoint, which is exactly the drift that
    blocked webui publishing in 0.8.1. So the union of both modes' routes is compared against the table,
    and a mode-gated route is as much a route as any other.
    """
    from just_dna_registry.api.app import create_app
    from just_dna_registry.config import Settings

    polygon = create_app(Settings(
        mode="test",
        db_path=tmp_path / "polygon.db",
        local_storage_dir=tmp_path / "polygon-artifacts",
    ))
    served = _server_routes(app) | _server_routes(polygon)
    assert served == set(_WRAPPED_ROUTES), (
        "unwrapped routes: "
        f"{sorted(served - set(_WRAPPED_ROUTES))}; routes that no longer exist: "
        f"{sorted(set(_WRAPPED_ROUTES) - served)}"
    )
    # The polygon adds routes and never removes any: a mode must not be able to hide an endpoint.
    assert _server_routes(app) < _server_routes(polygon)


_ROUTES_DOC = Path(__file__).parent.parent / "docs" / "ROUTES.md"
_REGENERATE = "REGENERATE_ROUTES=1 uv run pytest tests/test_client_sdk.py -k routes_document"


def _render_routes(both: set[tuple[str, str]], polygon_only: set[tuple[str, str]]) -> str:
    """`docs/ROUTES.md`, whole: every route with its client method, from `_WRAPPED_ROUTES` (S2)."""
    methods = {name for names in _WRAPPED_ROUTES.values() for name in names if not name.startswith("_")}
    lines = [
        "# Routes and their client methods",
        "",
        "Every route the registry's API serves, with the `RegistryClient` method that calls it. **Generated, never",
        "edited**: a test compares this file with the running app in both deployment modes, so it is current for the",
        f"commit it is read at. Regenerate it with `{_REGENERATE}`.",
        "",
        "What each route takes and answers is in [API-REFERENCE.md](API-REFERENCE.md), and what each method takes in",
        "[CLIENT.md](CLIENT.md). Which release added a route is in the first paragraph of the API reference. This list",
        "has no version of its own: it is the package's, read with the release it ships in.",
        "",
        f"{len(both | polygon_only)} routes, {len(polygon_only)} of them served only by a test instance",
        f"(`REGISTRY_MODE=test`), reached through {len(methods)} public methods.",
        "",
        "| Route | Client method | Served by |",
        "|---|---|---|",
    ]
    for method, path in sorted(both | polygon_only, key=lambda route: (route[1], route[0])):
        names = " · ".join(
            f"inside `download` (`{name}`, internal)" if name.startswith("_") else f"`{name}`"
            for name in _WRAPPED_ROUTES[method, path]
        )
        where = "test instance only" if (method, path) in polygon_only else "every instance"
        lines.append(f"| `{method} {path}` | {names} | {where} |")
    return "\n".join(lines) + "\n"


def test_the_routes_document_is_the_parity_table(app, tmp_path) -> None:
    """The enumeration a consumer reads (S2) says what the app serves, in both modes, today."""
    from just_dna_registry.api.app import create_app
    from just_dna_registry.config import Settings

    polygon = _server_routes(create_app(Settings(
        mode="test",
        db_path=tmp_path / "polygon.db",
        local_storage_dir=tmp_path / "polygon-artifacts",
    )))
    production = _server_routes(app)
    # Floors: an app that served nothing would render an empty table that agrees with itself.
    assert len(production) >= 60
    assert polygon - production
    rendered = _render_routes(production, polygon - production)
    if os.environ.get("REGENERATE_ROUTES"):
        _ROUTES_DOC.write_text(rendered, encoding="utf-8")
    assert _ROUTES_DOC.read_text(encoding="utf-8") == rendered, f"docs/ROUTES.md is stale; run `{_REGENERATE}`"


# The one query param the SDK deliberately spells as two methods rather than an argument: `format`
# selects between a file listing to walk and a single tarball, and the two return different types
# (`ModuleManifest` after verification vs a `Path`), so one method with a mode switch would have a
# return type that depends on a string.
_NOT_AN_ARGUMENT: dict[tuple[str, str], set[str]] = {
    ("GET", "/api/v1/modules/{namespace}/{name}/versions/{version}/download"): {"format"},
}


def test_every_query_param_is_spellable_from_the_sdk(app) -> None:
    """A server ignores a query param it does not know, so an unsendable filter is not an error —
    it is a *wider* result set that looks like a working search, or a check that silently never ran.
    Union across the wrappers, since some routes are split into several methods."""
    unreachable: dict[tuple[str, str], list[str]] = {}
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            route = (method.upper(), path)
            wanted = {
                parameter["name"]
                for parameter in operation.get("parameters", [])
                if parameter["in"] == "query"
            } - _NOT_AN_ARGUMENT.get(route, set())
            sendable: set[str] = set()
            for wrapper in _WRAPPED_ROUTES.get(route, ()):
                sendable |= set(inspect.signature(getattr(RegistryClient, wrapper)).parameters)
            if wanted - sendable:
                unreachable[route] = sorted(wanted - sendable)
    assert unreachable == {}


def test_the_wrapper_names_still_resolve() -> None:
    """The table is only worth having if a rename breaks it rather than the caller."""
    missing = [
        name
        for names in _WRAPPED_ROUTES.values()
        for name in names
        if not callable(getattr(RegistryClient, name, None))
    ]
    assert missing == []


@pytest.mark.parametrize(
    ("path", "sdk_method", "cli_command"),
    [
        ("/api/v1/modules/{namespace}/{name}/check", "check", "check"),
        ("/api/v1/modules/{namespace}/{name}/validate", "validate", "validate"),
    ],
)
def test_preflight_query_flags_reach_the_cli_too(
    app, path: str, sdk_method: str, cli_command: str
) -> None:
    """The pre-flight endpoints are held to the stricter bar: the CLI must expose every flag as well,
    not just the SDK. This is the drift that recurs — each new enrichment pass adds a flag, and one
    the CLI cannot pass reads as a clean report on a question nobody asked."""
    operation = app.openapi()["paths"][path]["post"]
    query_flags = {
        parameter["name"]
        for parameter in operation.get("parameters", [])
        if parameter["in"] == "query"
    }
    sdk_params = set(inspect.signature(getattr(RegistryClient, sdk_method)).parameters)
    assert query_flags <= sdk_params, f"SDK cannot send {sorted(query_flags - sdk_params)}"

    command = next(
        info.callback
        for info in client_cli.app.registered_commands
        if (info.name or info.callback.__name__.replace("_", "-")) == cli_command
    )
    cli_params = set(inspect.signature(command).parameters)
    # The CLI spells `declared_use` as `--use`, matching `just-dna-enricher`; everything else is 1:1.
    assert query_flags - {"declared_use"} <= cli_params, (
        f"CLI cannot send {sorted(query_flags - {'declared_use'} - cli_params)}"
    )


# ── The post-publish repair verbs must all be reachable without Python (S9) ───


def _cli_commands() -> set[str]:
    return {
        info.name or info.callback.__name__.replace("_", "-")
        for info in client_cli.app.registered_commands
    }


def test_every_amend_is_reachable_from_the_cli() -> None:
    """The amends are the only way to repair a published version, so a Python-less author needs all
    of them. `amend_readme` shipped in 0.14.0 with no command while `amend-changelog` and
    `amend-logo` both had one, which left exactly one repair — the card prose, the field a module
    uses to say what it is *not* — unreachable from a shell (S9).

    Discovered off `RegistryClient` rather than listed, so a fourth amend fails this on the day it is
    added instead of on the day a consumer reports it."""
    amends = {name for name in dir(RegistryClient) if name.startswith("amend_")}
    assert amends >= {"amend_changelog", "amend_logo", "amend_readme"}  # discovery still works
    commands = _cli_commands()
    missing = sorted(m for m in amends if m.replace("_", "-") not in commands)
    assert missing == [], f"no `registry-client` command for {missing}"


def _cli_bound_to(app, api_key: str, monkeypatch) -> None:
    """Point `registry-client`'s client factory at an in-process app, ignoring --url/--token."""
    transport = sdk_transport(TestClient(app))
    monkeypatch.setattr(
        client_cli,
        "_client",
        lambda url, token, need_token=False: RegistryClient(
            "http://testserver", token=api_key, transport=transport, check_version=False
        ),
    )


async def test_cli_amend_readme_sets_the_card_from_a_file(app, api_key, seed, tmp_path, monkeypatch):
    """The command driven end to end against the real routes — the reproduction for S9."""
    _seed_module(seed)
    _cli_bound_to(app, api_key, monkeypatch)
    prose = "# Coronary\n\nCandidate findings only; not a diagnosis.\n"
    readme = tmp_path / "README.md"
    readme.write_text(prose)

    await asyncio.to_thread(
        client_cli.amend_readme, _NS, _NAME, _VER, readme, clear=False, url=None, token=None
    )

    tc = TestClient(app)
    assert tc.get(f"/api/v1/modules/{_NS}/{_NAME}").json()["readme"] == prose


async def test_cli_amend_readme_reads_stdin_and_refuses_an_empty_file(
    app, api_key, seed, tmp_path, monkeypatch
):
    """`-` is how the CLI answers the client method's path-*or*-string shape; an empty file is
    refused because a blank card is the failure the amend exists to repair, not a plausible edit."""
    _seed_module(seed)
    _cli_bound_to(app, api_key, monkeypatch)
    piped = "Candidates only. The PMID 29165669 association was NOT significant.\n"
    monkeypatch.setattr(client_cli.sys, "stdin", io.StringIO(piped))

    await asyncio.to_thread(
        client_cli.amend_readme, _NS, _NAME, _VER, Path("-"), clear=False, url=None, token=None
    )
    tc = TestClient(app)
    assert tc.get(f"/api/v1/modules/{_NS}/{_NAME}").json()["readme"] == piped

    blank = tmp_path / "README.md"
    blank.write_text("   \n")
    with pytest.raises(typer.BadParameter):
        await asyncio.to_thread(
            client_cli.amend_readme, _NS, _NAME, _VER, blank, clear=False, url=None, token=None
        )
    # …and the prose that was there is still there.
    assert tc.get(f"/api/v1/modules/{_NS}/{_NAME}").json()["readme"] == piped

    await asyncio.to_thread(
        client_cli.amend_readme, _NS, _NAME, _VER, None, clear=True, url=None, token=None
    )
    assert tc.get(f"/api/v1/modules/{_NS}/{_NAME}").json()["readme"] == ""


# ── The delete verb: always on the client, only served by a polygon ────────────


def test_the_client_always_offers_delete_and_names_the_limitation() -> None:
    """The SDK is mode-free by design: the methods exist unconditionally.

    A client cannot know what mode a host runs in until it asks, and gating the methods on a guess would
    mean a `RegistryClient` that silently lacks a verb depending on where it was pointed. So both methods
    are always present and the *docstring* carries the limitation — which this asserts, because an
    undocumented `405` from a method that looks universal is the worst version of this.
    """
    for method in (RegistryClient.delete_version, RegistryClient.delete_module):
        doc = method.__doc__ or ""
        assert "Test instances only" in doc
        assert "405" in doc          # what production actually answers
        assert "yank" in doc.lower() # and what to use there instead


def test_delete_round_trips_against_a_polygon(tmp_path) -> None:
    """Driven through the real client against a real test-mode app, including the reason it exists:
    after a delete the same *data* is publishable again, not merely the same version number."""
    from just_dna_registry.api.app import create_app
    from just_dna_registry.config import Settings

    polygon = create_app(Settings(
        mode="test",
        db_path=tmp_path / "polygon.db",
        local_storage_dir=tmp_path / "artifacts",
        ensembl_cache=tmp_path / "empty",
        clinvar_cache=tmp_path / "empty",
        constraint_cache=tmp_path / "empty",
    ))
    repo = polygon.state.repo
    account = repo.create_account("antonkulaga")
    repo.add_namespace("test-sandbox", account)
    repo.add_api_key("mk_live_testkey", account)

    tc = TestClient(polygon)
    with RegistryClient(
        "http://testserver", token="mk_live_testkey", transport=sdk_transport(tc), check_version=False
    ) as sdk:
        def _spec(module_name: str) -> Path:
            """A spec dir whose module name differs but whose authored rows are byte-identical.

            `content_signature` is name-independent by design, so these two specs share a content claim —
            which is what makes the last assertion in this test mean something."""
            d = tmp_path / f"spec-{module_name}"
            d.mkdir()
            (d / "module_spec.yaml").write_text(
                f"schema_version: \"1.0\"\nmodule:\n  name: {module_name}\n  title: B\n"
                f"  report_title: B\n  description: A burner module for the delete round trip.\n"
                f"genome_build: GRCh38\n"
            )
            (d / "variants.csv").write_text(
                "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
                "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
            )
            (d / "studies.csv").write_text(
                "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,1,T,0.05,E,U\n"
            )
            return d

        spec = _spec("burner")
        sdk.publish("test-sandbox", "burner", "1.0.0", spec)
        assert [v["version"] for v in sdk.versions("test-sandbox", "burner")["items"]] == ["1.0.0"]

        assert sdk.delete_version("test-sandbox", "burner", "1.0.0") is None
        # The version number is free again, and so is the content claim under a new name.
        sdk.publish("test-sandbox", "burner", "1.0.0", spec)
        sdk.delete_module("test-sandbox", "burner")
        assert repo.get_module_row("test-sandbox", "burner") is None
        sdk.publish("test-sandbox", "reused", "1.0.0", _spec("reused"))  # same data, no 409


# ── Spec layout: `derived/` in, `derived/` out, one module either way ──────────


async def test_a_derived_subfolder_publishes_as_the_flat_spec(sdk, tmp_path) -> None:
    """The uploader flattens, so a legible tree and a compiler-shaped one are the same module.

    `content_signature` is the assertion that matters: it is what `409 duplicate_content` gates on,
    and none of the files that may sit in `derived/` is in `SIGNATURE_INPUTS` — which is exactly why
    the folder is safe to offer at all.
    """
    (tmp_path / "flat").mkdir()
    flat = _write_spec(tmp_path / "flat", name="layout")
    (flat / "sources.csv").write_text("source,layer\nensembl,resolution\n")

    (tmp_path / "split").mkdir()
    split = _write_spec(tmp_path / "split", name="layout")
    (split / "derived").mkdir()
    (split / "derived" / "sources.csv").write_text("source,layer\nensembl,resolution\n")

    flat_signature = await asyncio.to_thread(lambda: sdk.content_signature(flat))
    published = await asyncio.to_thread(lambda: sdk.publish(_NS, "layout", _VER, split))
    assert published.content_signature == flat_signature
    assert {e.name for e in published.inputs} == {
        "module_spec.yaml", "variants.csv", "studies.csv"
    }, "the hoisted table has to reach the root the manifest names"



async def test_publish_packed_or_from_an_archive_is_the_module_the_loose_form_publishes(
    sdk, tmp_path
) -> None:
    """`pack=True` and an archive path reach `/versions`' archive form (0.27, S25) with every file.

    Three versions of one module from one directory: loose, packed by the client, and from a
    `.tar.gz` the caller made. The logo is the file a spec-only packer would lose, which is how the
    reporter's three panels published without one; `content_signature` is the identity check.
    """
    spec = _write_spec(tmp_path)
    (spec / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n sdk logo")
    archive = tmp_path / "spec.tar.gz"
    archive.write_bytes(pack_spec(spec))

    loose = await asyncio.to_thread(lambda: sdk.publish(_NS, _NAME, "1.0.0", spec))
    packed = await asyncio.to_thread(lambda: sdk.publish(_NS, _NAME, "1.0.1", spec, pack=True))
    from_file = await asyncio.to_thread(lambda: sdk.publish(_NS, _NAME, "1.0.2", archive))

    assert loose.logo is not None
    for other in (packed, from_file):
        assert other.logo == loose.logo
        assert other.content_signature == loose.content_signature
        assert [e.name for e in other.inputs] == [e.name for e in loose.inputs]

async def test_download_split_separates_the_machine_written_tables(sdk, tmp_path) -> None:
    """`layout="split"` is applied after verification, never before.

    The manifest attests flat names, so a tree split first is a tree that fails to verify — and
    `download` verifies unconditionally. Asserted by the fact that this call returns at all.
    """
    spec = _write_spec(tmp_path, name="split_dl")
    await asyncio.to_thread(lambda: sdk.publish(_NS, "split_dl", _VER, spec))

    dest = tmp_path / "dl"
    manifest = await asyncio.to_thread(
        lambda: sdk.download(_NS, "split_dl", _VER, dest, include_inputs=True, layout="split")
    )
    # A bare download is the compiled parquets and nothing else — `/download` lists `artifact.files`
    # only — so `include_inputs` is what puts an authored set on disk for the split to be about.
    assert (dest / "module_spec.yaml").is_file() and (dest / "variants.csv").is_file()
    assert (dest / "weights.parquet").is_file()
    assert (dest / "manifest.json").is_file()

    # And the derived half, which is the whole reason `layout="split"` has somewhere to put anything.
    # Asserted against `manifest.derived` rather than a literal list: the server enriches before it
    # compiles, so what it writes is the enricher's business and only the *correspondence* is ours.
    # Nothing checked this until 0.18.3 — which is how two docstrings went on saying a downloader
    # receives no sidecar for a release after that stopped being true (S13).
    attested = {e.name for e in manifest.derived or []}
    assert attested, "a server-side compile writes resolution.csv, so the block cannot be empty"
    landed = {p.name for p in (dest / DERIVED_DIR).iterdir()} - {"WHERE-THIS-CAME-FROM.md"}
    assert landed == attested
    assert not [n for n in attested if (dest / n).exists()], "split moves, it does not copy"

    bare = tmp_path / "bare"
    await asyncio.to_thread(lambda: sdk.download(_NS, "split_dl", _VER, bare))
    assert not (bare / "variants.csv").exists(), "unchanged default: artifact only"

    with pytest.raises(ValueError, match="layout must be"):
        await asyncio.to_thread(
            lambda: sdk.download(_NS, "split_dl", _VER, dest, layout="derived")
        )


def test_an_upstream_filing_is_cited_by_id_not_by_the_inbox_it_sits_in() -> None:
    """A comment pointing at `docs/CONSUMER_SUGGESTIONS.md` cannot become false-looking when the item
    is answered, because that file is *emptied* on reply by design — the answered section moves to the
    history file. So the citation survives its own subject and reads as a live limitation forever.

    That is not hypothetical: it is how `split_derived` spent a release telling readers the manifest
    attests no derived file, months after upstream `S26` shipped `manifest.derived`. The reporting
    consumer (S13) noticed the docstring disagreed with `download` forty lines below it, and offered
    the rule: cite the `S<n>`, which is greppable across both of their files, rather than the inbox,
    which is greppable across neither once answered.

    Deliberately not a ban on naming the inbox — filing an item that is still open is a legitimate
    thing to write down, and it has no history entry to point at yet. The id is what makes either
    state checkable by hand, so the id is what is required.
    """
    offenders: list[str] = []
    src = Path(__file__).resolve().parent.parent / "src"  # not cwd — pytest may run from anywhere
    for path in sorted(src.rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if "CONSUMER_SUGGESTIONS" not in line:
                continue
            # A window, not the line: prose wraps, and an id on the next line is still a citation by
            # id. Three either side is the paragraph a reader would take the two sentences from.
            window = "\n".join(lines[max(0, number - 4) : number + 3])
            if not re.search(r"\bS\d+\b", window):
                offenders.append(f"{path}:{number}: {line.strip()}")
    assert offenders == [], "cite the item id, not the inbox it is filed in:\n" + "\n".join(offenders)


def test_split_and_flatten_are_inverses(tmp_path) -> None:
    """The round-trip, over every name in `DERIVED_FILES` rather than the ones a publish happens to
    write.

    A downloader does receive these (`manifest.derived`, since 0.17) and
    `test_download_split_separates_the_machine_written_tables` proves it on a real one — but a real publish only produces the sidecars its own enrichment produced, so this
    drives `split_derived` over a hand-built tree carrying *all* of them and checks that the
    uploader's own planner puts every one back exactly where it came from. If the two ever disagree,
    a downloaded module stops being republishable.
    """
    module_dir = tmp_path / "module"
    module_dir.mkdir()
    for name in ("module_spec.yaml", "variants.csv", "studies.csv", *DERIVED_FILES):
        (module_dir / name).write_text("x\n")
    (module_dir / "logs").mkdir()
    (module_dir / "logs" / "reviewer.log").write_text("reviewed\n")

    assert set(split_derived(module_dir)) == set(DERIVED_FILES)
    assert not (module_dir / "resolution.csv").exists()
    assert (module_dir / DERIVED_DIR / "resolution.csv").is_file()

    uploaded = dict(gather_spec_files(module_dir))
    assert "derived/WHERE-THIS-CAME-FROM.md" not in uploaded, "our note is not the author's file"

    plan = plan_layout(uploaded)
    assert plan.conflicts == []
    assert dict(plan.renames.items()) == {
        f"{DERIVED_DIR}/{name}": name for name in DERIVED_FILES
    }
    assert "logs/reviewer.log" not in plan.renames, "the one subtree the manifest attests by path"


async def test_the_fact_table_filters_are_reachable_from_the_sdk(sdk, client, api_key) -> None:
    """SDK↔API parity for the 0.17 filters, which the route table cannot catch.

    `_WRAPPED_ROUTES` pairs every *route* with a client method, and it stays green here because
    `/modules` gained no new route — only five new query parameters. That is the drift this test
    exists for: `list_modules` names every filter explicitly rather than sweeping `**kwargs`,
    precisely because the server ignores a parameter it does not know, so a filter the client
    forgot to forward comes back as a *wider* result set that looks like a working search.

    Driven through the real client against the real app, so a typo in either spelling fails.
    """
    yaml = (
        'schema_version: "1.0"\n'
        "module:\n  name: weighted\n  title: W\n  description: d\n  report_title: R\n"
        "genome_build: GRCh38\n"
        'weighting:\n  scale: "0-1, curator-set"\n'
    )
    variants = (
        "rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category\n"
        "rs4244285,10,94781859,G,A,A/G,-0.8,risk,het,CYP2C19,cyp2c19\n"
    )
    studies = (
        "rsid,pmid,population,p_value,conclusion,study_design\n"
        "rs4244285,[PMID: 29165669],T,0.05,E,U\n"
    )
    resp = client.post(
        f"/api/v1/modules/{_NS}/weighted/versions",
        data={"version": _VER},
        files=[
            ("files", ("module_spec.yaml", yaml.encode(), "text/yaml")),
            ("files", ("variants.csv", variants.encode(), "text/csv")),
            ("files", ("studies.csv", studies.encode(), "text/csv")),
        ],
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert resp.status_code == 201, resp.text

    async def names(**filters) -> set[str]:
        page = await asyncio.to_thread(lambda: sdk.list_modules(**filters))
        return {item["name"] for item in page["items"]}

    assert "weighted" in await names()
    assert await names(weighting_declared=True) == {"weighted"}
    assert "weighted" not in await names(weighting_declared=False)
    # A module with no GWAS sidecar must not answer the positive filter — the failure mode of a
    # dropped parameter is the filter silently matching everything.
    assert await names(has_gwas_effects=True) == set()
    assert "weighted" in await names(has_gwas_effects=False)

    detail = await asyncio.to_thread(lambda: sdk.get_module(_NS, "weighted"))
    assert detail["weighting"]["scale"] == "0-1, curator-set"
    assert detail["facts"]["weighting_declared"] is True
    assert detail["verification"] is not None and detail["verification"]["closed"] is False


def test_the_cli_reads_the_working_directorys_env_not_the_one_beside_its_install(tmp_path) -> None:
    """`registry-client` loads `.env` from where it is run (S27's adjacent finding, 0.27.1).

    Through 0.27.0 the module called a bare `load_dotenv()`, which walks up from the file that calls
    it, so it found whatever `.env` sat above the *installed package*. In this checkout that is the
    repo's own `.env`, with the production URL and an owner token. A `.env` in the directory the
    command ran from was ignored, so pointing a project at the polygon there published to production.

    Driven as a script file in a subprocess, never `python -c`: python-dotenv treats a `-c` run as
    interactive and uses the working directory anyway, so a `-c` probe passes on the broken code.
    """
    (tmp_path / ".env").write_text("REGISTRY_URL=http://from-the-working-directory.invalid\n")
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import os\n"
        "import just_dna_registry.client_cli\n"
        "print(os.environ.get('REGISTRY_URL'))\n"
        "print(bool(os.environ.get('REGISTRY_TOKEN')))\n"
    )
    env = {k: v for k, v in os.environ.items() if k not in ("REGISTRY_URL", "REGISTRY_TOKEN")}
    out = subprocess.run(
        [sys.executable, str(probe)], cwd=tmp_path, env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    assert out == ["http://from-the-working-directory.invalid", "False"]



@pytest.mark.parametrize(
    ("call", "given", "unset"),
    [
        (lambda c: c.hint_variant(rsid="rs1065852", frequencies=True, offline=False),
         {"rsid"}, {"chrom", "start", "ref", "alts"}),
        (lambda c: c.hint_variant(chrom="22", start=42130692),
         {"chrom", "start"}, {"rsid", "ref", "alts"}),
        (lambda c: c.hint_citation(pmid="12345"), {"pmid"}, {"doi", "pmcid"}),
        (lambda c: c.hint_old_assembly(chrom="1", start=1000), {"chrom", "start"}, {"ref", "alts"}),
    ],
)
def test_an_unset_optional_argument_is_absent_from_the_query_not_empty(call, given, unset) -> None:
    """A `None` keyword never reaches the server as `key=` (S39, from just-module-creator).

    httpx encodes a `None` query value as an empty string, so `hint_variant(rsid=…)` sent `start=`
    and the route's `int | None` refused it with `422 int_parsing`: every rsID-only single lookup
    failed. The client drops `None` values once, below every method, so a method added later cannot
    bring it back by building its `params` dict the obvious way.
    """
    sent: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(418, json={"detail": "captured"})

    sdk = RegistryClient("http://testserver", transport=httpx.MockTransport(capture), check_version=False)
    with pytest.raises(RegistryError):
        call(sdk)
    assert len(sent) == 1
    query = dict(sent[0].url.params.multi_items())
    assert given <= query.keys()
    assert not (unset & query.keys()), f"sent {sorted(unset & query.keys())} empty: {sent[0].url}"
