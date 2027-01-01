"""
`registry-client` — a test/ops CLI for the registry API.

Points at a running server via `--url` (or `$REGISTRY_URL`) and authenticates publish/update
with `--token` (or `$REGISTRY_TOKEN`). `--help` lists the commands; the enumeration that used to sit
here went stale twice, and a partial list of commands reads as a complete one.
"""

import io
import json
import os
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import typer
from dotenv import dotenv_values, find_dotenv, load_dotenv, set_key
from just_dna_format.identity import parse_version
from just_dna_format.manifest import read_manifest, write_manifest

from just_dna_registry import columns
from just_dna_registry.client import RegistryClient, RegistryError, sent_input_hashes
from just_dna_registry.errors import StoreCannotAnswer
from just_dna_registry.installid import generate_install_id
from just_dna_registry.lane_tags import reader_tag
from just_dna_registry.models.api import RsidWarningEntry, StaleRsidEntry
from just_dna_registry.specfiles import DERIVED_NOTE_FILE, DERIVED_REPORT_FILE, DRAFT_REPORT_FILE
from just_dna_registry.store import STORE_SCHEME
from just_dna_registry.ui import standalone
from just_dna_registry.version import HUMAN, VersionInfo, compatibility_error

# Pick up REGISTRY_URL / REGISTRY_TOKEN from the `.env` where the command runs. `usecwd=True` is the
# whole point: a bare `load_dotenv()` walks up from *this file*, so through 0.27.0 it found the `.env`
# above the installed package (in a checkout, this repo's own, with the production URL and an owner
# token) and ignored the one in the caller's project (S27). The SDK never imports this module, so a
# library consumer's `os.environ` is untouched either way.
load_dotenv(find_dotenv(usecwd=True))

app = typer.Typer(help="Registry test client", no_args_is_help=True)

_URL_ENV = "REGISTRY_URL"
_TOKEN_ENV = "REGISTRY_TOKEN"
_STORE_ENV = "REGISTRY_STORE"
_SKIP_VERSION_ENV = "REGISTRY_SKIP_VERSION_CHECK"

#: The `/check` passes whose `unreachable` list `check` renders. Named here rather than written into
#: the loop so a test can pin it against `EnrichmentReport`'s own fields: the model side already
#: fails when a sixth pass ships without an `unreachable` list, and this is the other half of that
#: guard, because a field nothing prints is a field that does not reach the person running the check.
#: Some (`frequencies`, `literature`, `acmg`) print no summary line of their own, so for
#: them this loop is the only place an outage becomes visible at all.
_UNREACHABLE_PASSES: tuple[str, ...] = (
    "frequencies", "literature", "identifiers", "acmg", "pgx",
    "repeat_bands", "drug_labels", "variant_impact", "litvar",
)
#: The three legs that share `LaneAgreementCheck`, and how the terminal names each (0.40).
_AGREEMENT_LEGS: dict[str, str] = {
    "repeat_bands": "repeat bands (STRchive)", "drug_labels": "drug labels",
    "variant_impact": "variant impact (AlphaGenome AVI)",
}


class _CliClient(RegistryClient):
    """The CLI's client: a `429` that escapes any command is explained here, once, for all of them.

    Every command runs inside `with _client(...) as c:`, so this `__exit__` is the one place a
    refusal from any of them passes through. Through 0.25.2 a rate limit printed `HTTP 429:
    rate_limited` and nothing else — the bucket and the wait were on the wire and reached nobody
    (S23). This is the renderer half of that fix; the fields are on `RegistryError`.
    """

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        super().__exit__(exc_type, exc, tb)
        if isinstance(exc, RegistryError) and exc.status_code == 429:
            _explain_rate_limit(exc)
            raise typer.Exit(code=1) from exc
        if isinstance(exc, StoreCannotAnswer):
            typer.secho(f"✗ {exc.detail}.", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1) from exc
        detail = exc.detail if isinstance(exc, RegistryError) and isinstance(exc.detail, dict) else {}
        if isinstance(exc, RegistryError) and detail.get("error") == "spec_memory_busy":
            wait = f" (about {exc.retry_after}s)" if exc.retry_after is not None else ""
            typer.secho(
                f"✗ the server is reading other large specs and has no room for this one yet. Nothing is wrong with "
                f"the spec and nothing was charged; re-run this command shortly{wait}.",
                fg=typer.colors.YELLOW,
            )
            raise typer.Exit(code=1) from exc


_PACK_HELP: str = (
    "Compress the spec client-side and send one archive. Needed for a spec whose raw parts exceed "
    "the server's transfer bound (the ClinVar panels: 34-180 MiB raw, 2-10 MB packed)."
)


def _explain_rate_limit(exc: RegistryError) -> None:
    bucket = exc.bucket
    wait = exc.retry_after
    where = f" on the server's `{bucket}` bucket" if bucket else ""
    when = f"; it refills in about {wait}s" if wait is not None else ""
    typer.secho(f"✗ rate limited{where}{when}.", fg=typer.colors.RED)
    if bucket == "enrich":
        typer.secho(
            "  `check` draws on the bucket that prices the network tier, the tightest one the "
            "server has. For a batch, `validate` is the pre-flight: a separate, larger bucket and "
            "no enrichment. Then `check` one module at a time.",
            fg=typer.colors.YELLOW,
        )
    elif bucket == "publish":
        typer.secho(
            "  Nothing was published or lost; re-run this command after the wait. The bucket "
            "counts publishes per hour per account.",
            fg=typer.colors.YELLOW,
        )
    elif wait is None:
        typer.secho(
            "  The server sent no `Retry-After` (a registry older than 0.26?); wait a minute and "
            "re-run.",
            fg=typer.colors.YELLOW,
        )


def _client(url: str | None, token: str | None, *, need_token: bool = False) -> RegistryClient:
    base = url or os.getenv(_URL_ENV) or "http://127.0.0.1:8000"
    tok = token or os.getenv(_TOKEN_ENV)
    if need_token and not tok:
        raise typer.BadParameter(f"a token is required (pass --token or set ${_TOKEN_ENV})")
    timeout = float(os.getenv("REGISTRY_TIMEOUT", "600"))  # big modules recompile for minutes
    # Escape hatch: set REGISTRY_SKIP_VERSION_CHECK=1 to bypass the contract guard knowingly.
    check_version = os.getenv(_SKIP_VERSION_ENV, "").strip().lower() not in ("1", "true", "yes")
    # A store to read from while the registry does not answer; meaningless where `base` is a store itself.
    store = (os.getenv(_STORE_ENV) or None) if not base.startswith(STORE_SCHEME) else None
    return _CliClient(base, tok, timeout=timeout, check_version=check_version, store=store)


UrlOpt = typer.Option(
    None, "--url", help=f"Registry base URL, or a registry's store as {STORE_SCHEME}ORG/REPO, read-only (or ${_URL_ENV})"
)
TokenOpt = typer.Option(None, "--token", help=f"API key for publish (or ${_TOKEN_ENV})")


@app.command("version")
def show_versions(url: str | None = UrlOpt) -> None:
    """Show this client's and the server's versions, and whether they're contract-compatible."""
    with _client(url, None) as c:
        local = c.local_version
        server = c.server_version()
    typer.echo(
        f"client:  registry {local.registry}  format {local.format}  api {local.api}"
    )
    if server is None:
        typer.secho("server:  (pre-0.7.1 — does not report its version)", fg=typer.colors.YELLOW)
        raise typer.Exit(0)
    typer.echo(
        f"server:  registry {server.registry}  format {server.format}  "
        f"compiler {server.compiler}  api {server.api}"
    )
    message = compatibility_error(server, local)
    if message is not None:
        typer.secho(f"INCOMPATIBLE — {message}", fg=typer.colors.RED)
        raise typer.Exit(1)
    typer.secho("compatible ✓", fg=typer.colors.GREEN)


@app.command("caches")
def cache_status(
    url: str | None = UrlOpt,
    absent_only: bool = typer.Option(
        False, "--absent-only", help="Show only the lanes this deployment cannot read"
    ),
) -> None:
    """Which snapshot lanes the registry holds, and for an absent one the route and the reason.

    Anonymous. Ask it before deciding whether to lean on a registry for authoring work instead of
    provisioning the multi-gigabyte snapshots locally, and after a `check` reports that a source
    was skipped — the reason is usually here rather than in the spec.

    **The three states are not two.** `partial` is a directory holding something that is not a
    readable snapshot, and it is the one state provisioning declines to act on rather than
    overwriting — so it needs a different move from the operator than `absent` does. Printing it as a
    plain cross is how a renderer comes to say "run a pull" about a pull that is going to refuse.
    `unreadable` (0.39) is a fourth: the server may not read the lane at all, and the remedy is its
    permissions, never a pull.
    """
    with _client(url, None) as c:
        report = c.cache_status()

    if not report.enricher_available:
        typer.secho(
            "the network tier is not installed on that deployment, so it holds no lanes at all "
            "(the `server` extra is what carries just-dna-enricher)",
            fg=typer.colors.YELLOW,
        )
        raise typer.Exit(code=1)

    typer.echo(f"declared use: {report.declared_use}")
    # The proxy's operator-gated live legs (0.32): a closed one is a skip a caller would otherwise learn
    # of only after spending a run. Absent from an older server, which says nothing either way.
    for leg in report.proxy_live_legs or []:
        reaches = ", ".join([f"passes={p}" for p in leg.passes] + [f"hint {f}" for f in leg.hint_flags])
        if leg.open:
            typer.secho(f"live leg {leg.upstream}: open ({reaches})", fg=typer.colors.GREEN)
        else:
            typer.secho(
                f"live leg {leg.upstream}: closed: "
                f"{leg.closed_because or f'by the operator ({leg.setting})'}; {reaches} skip it",
                fg=typer.colors.YELLOW,
            )
    shown = 0
    for lane in report.lanes:
        if absent_only and lane.state == "present":
            continue
        shown += 1
        # `readers` is null from a server before 0.28.5, whose `group` covered the `/check` passes only.
        if lane.readers is not None:
            tag = reader_tag(lane.readers, where="there")
        else:
            tag = f"[{lane.group}]" if lane.group else "[not read there]"
        if lane.licence:  # 0.44; null from an older server
            named = (
                (f"{one['group']} group: " if one.get("group") else "") + str(one.get("license") or "licence not named")
                for one in lane.licence
            )
            tag += f" ({', '.join(named)})"
        if lane.state == "present":
            # The release is printed beside the state rather than instead of it, and an unreadable
            # `release.json` says so: present-and-unprovenanced is a real state, and it is not absent.
            label = lane.release or ("(unreadable release.json)" if lane.release_unreadable else "")
            typer.secho(f"  ✓ {lane.name:14} present  {tag} {label}", fg=typer.colors.GREEN)
            continue
        if lane.state == "stale":
            # 0.40: on disk, over parents that moved since it was built. Not a pull: a rebuild here.
            label = f" {lane.release}" if lane.release else ""
            typer.secho(
                f"  ⟳ {lane.name:14} stale    {tag}{label} — "
                f"{lane.stale_reason or 'its parents moved since it was built'}; "
                f"`registry warm-caches --lane {lane.name} --apply` rebuilds it",
                fg=typer.colors.YELLOW,
            )
            continue
        if lane.state == "partial":
            typer.secho(
                f"  ! {lane.name:14} partial  {tag} — holds no readable snapshot; provisioning "
                f"refuses rather than deleting, so move it aside first"
                + (f" ({lane.partial_reason})" if lane.partial_reason else ""),
                fg=typer.colors.RED,
            )
            continue
        if lane.state == "unreadable":
            # 0.39: a pull would meet the same directory, so this is never printed as a cross to pull.
            typer.secho(
                f"  ! {lane.name:14} unreadable  {tag} — "
                f"{lane.unreadable_reason or 'the server cannot inspect it'}",
                fg=typer.colors.RED,
            )
            continue
        how = {
            "pullable": "pull it",
            "buildable": f"build it: {lane.build_command or '(no command recorded)'}",
        }.get(lane.route, "no route in that tier")
        # What it costs (0.32.x, C15); absent from an older server, which says nothing either way.
        if lane.provision_lanes:
            size = f"~{lane.provision_mb} MB" if lane.provision_mb is not None else "size not stated"
            others = [n for n in lane.provision_lanes if n != lane.name]
            how += f" ({size}" + (f", with {', '.join(others)}" if others else "") + ")"
        typer.secho(f"  ✗ {lane.name:14} absent   {tag} — {how}", fg=typer.colors.YELLOW)
        if lane.route_reason:
            typer.echo(f"      {lane.route_reason}")
        # The half that makes "absent" actionable: a lane the deployment's declared use declines will
        # never arrive from a pull, however many times one is run.
        if lane.licence_skip:
            typer.secho(f"      licence: {lane.licence_skip}", fg=typer.colors.YELLOW)
        if lane.parents:
            typer.echo(f"      derived from: {', '.join(lane.parents)}")

    if absent_only and not shown:
        typer.secho("every lane is provisioned there", fg=typer.colors.GREEN)


@app.command("upgrade-status")
def upgrade_status(
    url: str | None = UrlOpt,
    show_all: bool = typer.Option(False, "--all", help="List current modules too, not only the rest"),
) -> None:
    """Which current versions `registry upgrade` has not brought up to date, and why (0.32). Anonymous.

    The counts come first and always print in full, `current` included, beside how much the recorded sweeps
    covered: "0 held" means nothing unless the sweeps saw the module. A sweep before 0.28.3 kept no record,
    so what it held shows as `behind` (built under an older compiler), never as current.
    """
    with _client(url, None) as c:
        first = c.upgrade_status()
        items = list(first.items)
        page = 1
        while len(items) < first.total:
            page += 1
            items += c.upgrade_status(page=page).items

    counts = "  ".join(f"{state} {n}" for state, n in first.counts.items())
    typer.echo(f"{counts}   (server compiler {first.compiler or 'unknown'})")
    since = f", oldest {first.sweeps_since}" if first.sweeps_since else ""
    typer.echo(
        f"recorded sweeps: {first.sweeps_on_record}{since}; {first.swept} of {first.total} current versions "
        f"have a sweep verdict"
    )
    if first.swept < first.total:
        typer.echo("  current without a sweep verdict is read off the compiler stamp only: nothing found yet; "
                   "`registry upgrade --dry-run` checks the stored files")
    colour = {"held": typer.colors.RED, "would_upgrade": typer.colors.YELLOW,
              "behind": typer.colors.YELLOW, "unknown": typer.colors.YELLOW}
    for item in items:
        if item.state == "current" and not show_all:
            continue
        line = f"  {item.state:13} {item.namespace}/{item.name}@{item.version}"
        if item.last_sweep is not None:
            sweep = item.last_sweep
            run = "apply" if sweep.applied else "dry run"
            drift = f", {sweep.drift_to_read} drift to read" if sweep.drift_to_read else ""
            line += f"  — {sweep.status}: {sweep.code} ({run} {sweep.started or ''}{drift})"
        elif item.gap in ("contract", "unknown"):
            line += f"  — no sweep on record; built under {item.compiled_under or 'an unidentified compiler'}"
        if item.kept:
            line += "; re-derivation kept for --accept-drift"
            if item.kept_stale:
                line += f" (stale: {item.kept_stale})"
        typer.secho(line, fg=colour.get(item.state))


@app.command("rotate-key")
def rotate_key_command(
    env_file: Path | None = typer.Option(
        None, "--env-file", help="Read the key from this .env and write the new one back in place, never printing it"
    ),
    env_var: str = typer.Option(_TOKEN_ENV, "--env-var", help="The variable holding the key in --env-file"),
    revoke_others: bool = typer.Option(
        False, "--revoke-others", help="Also revoke every other key of the account (for a key that leaked)"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Trade an API key for a new one; the old key stops working at once (0.34.1).

    With `--env-file`, the key is read from that file's `--env-var` and the new key written back to the same
    line, so neither ever reaches the terminal. Without it, the key is `--token` (or the environment) and the
    new one is printed, once.
    """
    if env_file is not None:
        if not env_file.is_file() or not os.access(env_file, os.W_OK):
            raise typer.BadParameter(f"{env_file} is not a writable file", param_hint="--env-file")
        token = dotenv_values(env_file).get(env_var)
        if not token:
            raise typer.BadParameter(f"{env_var} is not set in {env_file}", param_hint="--env-var")
    with _client(url, token, need_token=True) as c:
        rotated = c.rotate_key(revoke_others=revoke_others)
    if env_file is None:
        typer.echo(rotated["token"])
        typer.echo(f"account {rotated['account']}: {rotated['revoked']} key(s) revoked", err=True)
        return
    try:
        set_key(env_file, env_var, rotated["token"], quote_mode="never")
    except OSError:
        # The old key is already dead: printing the new one is the only way it is not lost.
        typer.secho(f"could not write {env_file}; the new key, which replaces the old one:", fg=typer.colors.RED, err=True)
        typer.echo(rotated["token"])
        raise typer.Exit(1) from None
    typer.echo(f"{env_var} in {env_file} rotated for account {rotated['account']}; {rotated['revoked']} key(s) revoked")


def _deploy_line(record: dict) -> str:
    outcome = record.get("outcome") or f"running ({record.get('phase')})"
    line = f"{record.get('version')} from {record.get('from_version') or '?'}: {outcome}"
    if record.get("detail"):
        line += f" — {record['detail']}"
    return line


# What a reverse proxy answers while the server behind it restarts; `deploy --wait` waits through them.
PROXY_DOWN_STATUSES = frozenset({502, 503, 504})


@app.command("deploy")
def deploy_command(
    version: str | None = typer.Argument(
        None, help="A release X.Y.Z, or `previous`; omit to show what the box runs"
    ),
    wait: bool = typer.Option(False, "--wait", help="Poll until the move ends, and exit 1 unless it deployed"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Move a supervised box to another release, or show what it runs (0.34). Site admins only.

    The box must run `registry supervise` with `REGISTRY_DEPLOY` set. A move that does not come up is rolled
    back by the supervisor; `--wait` follows it to its end.
    """
    with _client(url, token, need_token=True) as c:
        if version is None:
            state = c.deploy_status()
            typer.echo(
                f"running {state['running']} ({state.get('source') or 'source unknown'}); "
                f"enabled {state['enabled']}, supervised {state['supervised']}, floor {state['floor']}"
            )
            if state.get("previous"):
                typer.echo(f"previous: {state['previous'].get('version')}")
            if state.get("busy"):
                typer.secho(f"maintenance runs going: {', '.join(state['busy'])}", fg=typer.colors.YELLOW)
            for record in ([state["pending"]] if state.get("pending") else []) + state.get("history", [])[:5]:
                typer.echo(f"  {record.get('requested_at')}  {_deploy_line(record)}")
            return
        try:
            record = c.deploy(version)
        except RegistryError as exc:
            detail = exc.detail if isinstance(exc.detail, dict) else {}
            if exc.status_code not in (409, 422) or "error" not in detail:
                raise
            reasons = "; ".join(detail.get("errors") or [])
            typer.secho(f"✗ refused ({detail['error']}): {reasons}", fg=typer.colors.RED)
            raise typer.Exit(1) from exc
        typer.echo(f"asked: {_deploy_line(record)}")
        if not wait:
            return
        deadline = time.monotonic() + 3600
        last: dict | None = None
        while time.monotonic() < deadline:
            time.sleep(5)
            try:
                state = c.deploy_status()
            except httpx.TransportError:
                continue  # the server is down while it moves
            except RegistryError as exc:
                # Behind a proxy the down server is the proxy's 502/503/504, not a refused connection
                # (0.38.5: production's 0.38.4 move crashed here while the move itself succeeded).
                if exc.status_code in PROXY_DOWN_STATUSES:
                    continue
                raise
            last = state.get("last")
            if last and last.get("id") == record["id"] and last.get("outcome"):
                break
        if last is None or last.get("id") != record["id"] or not last.get("outcome"):
            typer.secho("the move has not ended after an hour; `registry-client deploy` shows it", fg=typer.colors.RED)
            raise typer.Exit(1)
        typer.secho(_deploy_line(last), fg=typer.colors.GREEN if last["outcome"] == "deployed" else typer.colors.RED)
        if last["outcome"] != "deployed":
            raise typer.Exit(1)


def _species_note(species: dict[str, Any] | None) -> str:
    """Nothing for a human module; otherwise which organism, so a listing never passes a dog module off as human. A
    server older than 0.44 says nothing, and every module it holds is human."""
    if species is None or species["species"] == HUMAN:
        return ""
    if species["species"] is None:
        return "  [species unknown]"
    return f"  [{species['name'] or 'species'}, taxon {species['species']}]"


@app.command("list")
def list_modules(
    q: str | None = typer.Option(None, help="Full-text query"),
    gene: str | None = typer.Option(None),
    category: str | None = typer.Option(None),
    clin_sig: str | None = typer.Option(
        None, "--clin-sig", help="ClinVar tier, e.g. pathogenic (modules compiled on format 0.8)"
    ),
    genome_build: str | None = typer.Option(None, "--genome-build"),
    species: int | None = typer.Option(None, help="NCBI taxon id: 9606 human, 9615 dog"),
    namespace: str | None = typer.Option(None),
    owner: str | None = typer.Option(None),
    license: str | None = typer.Option(None),
    featured: bool | None = typer.Option(None, "--featured/--not-featured"),
    group: str | None = typer.Option(None, help="Tab: all|featured|curated|popular|new|test"),
    sort: str = typer.Option("name", help="downloads|recent|name|stars|popular"),
    page: int = typer.Option(1, help="1-based page number"),
    per_page: int = typer.Option(20, "--per-page", help="Page size (max 100)"),
    url: str | None = UrlOpt,
) -> None:
    """List / search catalog modules."""
    with _client(url, None) as c:
        body = c.list_modules(
            q=q, gene=gene, category=category, clin_sig=clin_sig, genome_build=genome_build,
            species=species, namespace=namespace,
            owner=owner, license=license, featured=featured, group=group, sort=sort,
            page=page, per_page=per_page,
        )
    typer.echo(f"{body['total']} module(s), page {body['page']} of {body['per_page']}-sized pages:")
    for item in body["items"]:
        typer.echo(
            f"  {item['namespace']}/{item['name']}@{item['latest_version']}"
            f"  [{item['stats']['variant_count']} variants, {item['stats']['gene_count']} genes]"
            f"  ↓{'?' if item['downloads'] is None else item['downloads']}  — {item['title']}"
            f"{_species_note(item.get('species'))}"
        )


@app.command()
def download(
    namespace: str,
    name: str,
    version: str = typer.Argument(..., help="A version, or 'latest' for the current latest"),
    dest: Path = typer.Argument(..., help="Directory to extract into, or the .tar.gz path with --tarball"),
    tarball: bool = typer.Option(False, "--tarball", help="Fetch a single streamable tar.gz instead"),
    with_inputs: bool = typer.Option(
        False, "--with-inputs", help="Also fetch and hash-check the authored spec (CSVs + yaml)"
    ),
    layout: str = typer.Option(
        "flat", "--layout",
        help="flat (as the manifest names them) | split (machine-written tables under derived/)",
    ),
    url: str | None = UrlOpt,
) -> None:
    """Download a version's artifact (+ logs): verify-then-install, or a single tar.gz.
    `version` accepts `latest`.

    `--with-inputs` adds the authored spec, which a bare download leaves behind — the listing is the
    compiled parquets. `--layout split` then sorts the enricher's tables into `derived/`, once
    verification has passed, so a reader can tell them from the author's. Re-uploading either layout
    publishes the same module."""
    with _client(url, None) as c:
        if tarball:
            path = c.get_tarball(namespace, name, version, dest)
            typer.echo(f"✓ downloaded {namespace}/{name}@{version} → {path}")
            return
        manifest = c.download(
            namespace, name, version, dest, include_inputs=with_inputs, layout=layout
        )
    typer.echo(f"✓ downloaded + verified {namespace}/{name}@{version} → {dest}")
    typer.echo(f"  digest {manifest.artifact.digest}")
    if manifest.logs:
        typer.echo(f"  logs: {', '.join(e.name for e in manifest.logs)}")


def _echo_publish_notes(notes: list[str] | None) -> None:
    """What the publish found and still passed, one line each; that it is unknown is said, never left as silence."""
    if notes is None:
        typer.echo("  notes: not known (an older server, or its answer was lost)")
    for note in notes or []:
        typer.secho(f"  ! {note}", fg=typer.colors.YELLOW)


@app.command("import-module")
def import_module(
    namespace: str,
    name: str,
    version: str,
    archive: Path = typer.Argument(..., help="A zip/tar.gz spec archive (or legacy parquet-only)"),
    changelog: str = typer.Option("", "--changelog"),
    title: str | None = typer.Option(None, help="Display metadata for legacy parquet-only imports"),
    description: str | None = typer.Option(None),
    report_title: str | None = typer.Option(None),
    icon: str | None = typer.Option(None),
    color: str | None = typer.Option(None),
    genome_build: str | None = typer.Option(
        None,
        "--genome-build",
        help="Assembly of a bare parquet archive that carries no manifest.json (default GRCh38). "
        "Not display metadata: the build decides the variant_key identity.",
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Publish a module from a zip/tar.gz archive (in-house packaging / legacy import)."""
    display = {
        "title": title, "description": description, "report_title": report_title,
        "icon": icon, "color": color, "genome_build": genome_build,
    }
    with _client(url, token, need_token=True) as c:
        manifest = c.import_module(namespace, name, version, archive, changelog=changelog, display=display)
    typer.echo(f"✓ imported {manifest.identity.canonical_id}  digest {manifest.artifact.digest}")
    for note in manifest.import_notes:
        typer.secho(f"  ! {note}", fg=typer.colors.YELLOW)
    _echo_publish_notes(manifest.publish_notes)


@app.command()
def publish(
    namespace: str,
    name: str,
    version: str,
    spec_dir: Path = typer.Argument(
        ..., help="Spec directory (module_spec.yaml + CSVs [+ logo, logs]) or a .tar.gz/.zip of one"
    ),
    changelog: str = typer.Option("", "--changelog"),
    pack: bool = typer.Option(False, "--pack", help=_PACK_HELP),
    recover_within: float = typer.Option(
        600.0, "--recover-within",
        help="On a lost connection, wait this many seconds for the version to land (0: off)",
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Publish a spec as a new module version (server-side recompile).

    Every file in the directory travels, packed or not, so the logo reaches the card either way.
    """
    with _client(url, token, need_token=True) as c:
        try:
            manifest = c.publish(
                namespace, name, version, spec_dir, changelog, pack=pack,
                recover_within=recover_within,
            )
        except httpx.TransportError as exc:
            typer.secho(f"✗ connection lost: {type(exc).__name__}: {exc}", fg=typer.colors.RED)
            for note in getattr(exc, "__notes__", []):
                typer.secho(f"  {note}", fg=typer.colors.YELLOW)
            raise typer.Exit(code=1) from exc
    typer.echo(f"✓ published {manifest.identity.canonical_id}")
    typer.echo(f"  digest {manifest.artifact.digest}  compile_success={manifest.compilation.compile_success}")
    _echo_publish_notes(manifest.publish_notes)
    if spec_dir.is_dir():
        # Stamp the published identity into the local spec dir so it's discernible as "published-by-me".
        write_manifest(manifest, spec_dir / "manifest.json")
        typer.echo(f"  stamped {spec_dir}/manifest.json (identity + published_at)")


@app.command()
def register(
    account: str,
    install_id: str | None = typer.Option(
        None, "--install-id", help="Existing install-id; omit to grind a fresh one"
    ),
    difficulty: int = typer.Option(20, help="Proof-of-work bits when generating an install-id"),
    allow_test_data: bool = typer.Option(
        False, "--allow-test-data", help="Register a test- handle on production anyway"
    ),
    url: str | None = UrlOpt,
) -> None:
    """Self-register an account from an install-id (proof-of-work) and print an API key."""
    if not install_id:
        typer.echo(f"grinding install-id (difficulty {difficulty})…")
        install_id = generate_install_id(difficulty)
    with _client(url, None) as c:
        result = c.register(install_id, account, allow_test_data=allow_test_data)
    typer.echo(f"✓ registered account={result['account']} namespaces={result['namespaces']}")
    typer.echo(f"install-id: {install_id}")
    typer.echo(f"API key: {result['token']}")
    for warning in result.get("warnings", []):
        typer.secho(f"! {warning}", fg=typer.colors.YELLOW)


@app.command("namespace-available")
def namespace_available(namespace: str, url: str | None = UrlOpt) -> None:
    """Check whether a namespace is free to claim."""
    with _client(url, None) as c:
        info = c.namespace_available(namespace)
    state = "available" if info["available"] else "taken"
    valid = "" if info["valid"] else " (invalid name)"
    typer.echo(f"{namespace}: {state}{valid}")


@app.command("claim-namespace")
def claim_namespace(
    namespace: str,
    allow_test_data: bool = typer.Option(
        False, "--allow-test-data", help="Claim a test- name on production anyway"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Claim an available namespace for your account (token)."""
    with _client(url, token, need_token=True) as c:
        result = c.claim_namespace(namespace, allow_test_data=allow_test_data)
    note = " (already yours)" if result.get("already_owned") else ""
    typer.echo(f"✓ {result['namespace']} → owner {result['owner']}{note}")
    for warning in result.get("warnings", []):
        typer.secho(f"! {warning}", fg=typer.colors.YELLOW)


#: What each refusal of `merge_accounts` means to the person at the terminal. Keyed on the server's
#: `detail` code, which is the API, never on its wording.
_MERGE_REFUSALS: dict[str, str] = {
    "site_admin_required": "this token is not a site admin (`registry site-admin <acct> --grant` on the server)",
    "account_not_found": "one of the two accounts does not exist",
    "same_account": "the two names are the same account",
    "not_a_user_account": "org accounts do not merge; move their members instead",
}


def _echo_merge(report: dict) -> None:
    for field, value in report.items():
        if field not in ("source", "into", "applied", "snapshot"):
            typer.echo(f"  {field:<24} {value}")


@app.command("merge-accounts")
def merge_accounts(
    source: str = typer.Argument(..., help="The account whose key was lost"),
    into: str = typer.Argument(..., help="The account its owner carried on with"),
    apply: bool = typer.Option(False, "--apply", help="Act; without it, report only"),
    yes: bool = typer.Option(False, "--yes", "-y"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Fold SOURCE into INTO: namespaces, roles, authored versions, stars and reviews move, and
    SOURCE's API keys are revoked (site-admin token). Reports only unless --apply."""
    with _client(url, token, need_token=True) as c:
        try:
            plan = c.merge_accounts(source, into)
        except RegistryError as exc:
            reason = _MERGE_REFUSALS.get(exc.detail) if isinstance(exc.detail, str) else None
            if reason is None:
                raise
            typer.secho(f"✗ cannot merge {source} into {into}: {reason}", fg=typer.colors.RED)
            raise typer.Exit(code=1) from exc
        _echo_merge(plan)
        if not apply:
            typer.echo("dry run: nothing changed (pass --apply to act)")
            return
        if not yes:
            typer.confirm(f"Merge {source} into {into} and revoke {source}'s keys?", abort=True)
        done = c.merge_accounts(source, into, apply=True)
    if done.get("snapshot"):
        typer.echo(f"server snapshot: {done['snapshot']}")
    else:
        typer.secho("! the server took no snapshot (auto-backup disabled there)", fg=typer.colors.YELLOW)
    typer.echo(f"✓ merged {source} into {into}")


#: What each refusal of a rename means at the terminal, keyed on the server's `error` code.
_RENAME_REFUSALS: dict[str, str] = {
    "site_admin_required": "renaming another account needs a site-admin token",
    "account_not_found": "no account answers to that handle",
    "org_rename_is_admin_only": "an org is renamed by a site admin; ask one (--account ORG)",
    "account_taken": "that handle is taken, now or as somebody's retired handle",
    "invalid_account": "that is not a valid handle (lowercase letters, digits and hyphens)",
    "alias_limit_reached": "this account already holds the most retired handles self-service allows",
    "test_data_on_prod": "production refuses a test- handle; pass --allow-test-data if you mean it",
    "invalid_namespace": "not a valid namespace (lowercase letters, digits and hyphens)",
    "namespace_taken": "another namespace holds that name, or answers to it",
    "namespace_changed": "a version was published while it moved; nothing moved, run it again",
}


def _rename_error(exc: RegistryError) -> str | None:
    detail = exc.detail
    code = detail.get("error") if isinstance(detail, dict) else detail
    reason = _RENAME_REFUSALS.get(code) if isinstance(code, str) else None
    if reason is not None and isinstance(detail, dict) and detail.get("errors"):
        reason += f" ({detail['errors'][0]})"
    return reason


def _echo_rename(report: dict) -> None:
    typer.echo(f"  {report['account']} → {report['name']}")
    for field in ("aliases", "versions", "versions_unattributed", "conflicts", "modules",
                  "namespaces_renamed", "namespaces_kept", "failed", "warnings"):
        value = report.get(field) or []
        if value:
            typer.echo(f"  {field:<22} {len(value)}: {', '.join(value[:8])}"
                       + (f" (+{len(value) - 8} more)" if len(value) > 8 else ""))


@app.command("rename-account")
def rename_account(
    name: str = typer.Argument(..., help="The new handle"),
    account: str | None = typer.Option(
        None, "--account", help="Rename this account instead of your own (site-admin token)"
    ),
    apply: bool = typer.Option(False, "--apply", help="Act; without it, report only"),
    allow_test_data: bool = typer.Option(False, "--allow-test-data"),
    yes: bool = typer.Option(False, "--yes", "-y"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Rename your handle (or, with --account and a site-admin token, any account's) to NAME. The
    old handle stays reserved to the account, and every manifest naming it is amended. Reports only
    unless --apply; running it again finishes any version a storage error left behind. The namespace
    spelled like the old handle, when the account owns it, renames with it (0.29); any other
    namespace is renamed with `rename-namespace`."""

    def call(c: RegistryClient, act: bool) -> dict:
        if account is None:
            return c.rename_account(name, dry_run=not act, allow_test_data=allow_test_data)
        return c.admin_rename_account(account, name, apply=act, allow_test_data=allow_test_data)

    with _client(url, token, need_token=True) as c:
        try:
            plan = call(c, False)
        except RegistryError as exc:
            reason = _rename_error(exc)
            if reason is None:
                raise
            typer.secho(f"✗ cannot rename to {name}: {reason}", fg=typer.colors.RED)
            raise typer.Exit(code=1) from exc
        _echo_rename(plan)
        if not apply:
            typer.echo("dry run: nothing changed (pass --apply to act)")
            return
        if not yes:
            typer.confirm(
                f"Rename {plan['account']} to {name}? {plan['account']} stays reserved to the "
                f"account and cannot be given to anyone else.",
                abort=True,
            )
        done = call(c, True)
    _echo_rename(done)
    if done.get("failed"):
        typer.secho(f"! {len(done['failed'])} version(s) not amended; run the same command again",
                    fg=typer.colors.YELLOW)
    typer.echo(f"✓ {done['account']} is now {done['name']} ({done['amended']} manifest(s) amended)")


@app.command("rename-namespace")
def rename_namespace(
    namespace: str = typer.Argument(..., help="The namespace to rename"),
    name: str = typer.Argument(..., help="Its new name"),
    apply: bool = typer.Option(False, "--apply", help="Act; without it, report only"),
    allow_test_data: bool = typer.Option(False, "--allow-test-data"),
    yes: bool = typer.Option(False, "--yes", "-y"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Rename NAMESPACE to NAME (its owner, or a site admin). Every version moves with its files and
    its manifest's namespace amended; the old name stays an alias, so links, installs and publishes
    addressed to it keep working, and nobody else can claim it. Reports only unless --apply."""
    with _client(url, token, need_token=True) as c:
        try:
            plan = c.rename_namespace(namespace, name, dry_run=True, allow_test_data=allow_test_data)
        except RegistryError as exc:
            reason = _rename_error(exc)
            if reason is None:
                raise
            typer.secho(f"✗ cannot rename {namespace} to {name}: {reason}", fg=typer.colors.RED)
            raise typer.Exit(code=1) from exc
        _echo_namespace_rename(plan)
        if not apply:
            typer.echo("dry run: nothing changed (pass --apply to act)")
            return
        if not yes:
            typer.confirm(
                f"Rename {plan['namespace']} to {name}? {plan['namespace']} stays an alias of it and "
                f"cannot be given to anyone else.",
                abort=True,
            )
        done = c.rename_namespace(namespace, name, dry_run=False, allow_test_data=allow_test_data)
    _echo_namespace_rename(done)
    typer.echo(f"✓ {done['namespace']} is now {done['name']} ({done['copied']} version(s) moved)")


def _echo_namespace_rename(report: dict) -> None:
    typer.echo(f"  {report['namespace']} → {report['name']}")
    moves = [f"{v['version']} ({v['files']} files)" for v in report.get("versions") or []]
    for field, value in (("aliases", report.get("aliases") or []), ("modules", report.get("modules") or []),
                         ("versions", moves), ("warnings", report.get("warnings") or [])):
        if value:
            typer.echo(f"  {field:<10} {len(value)}: {', '.join(value[:8])}"
                       + (f" (+{len(value) - 8} more)" if len(value) > 8 else ""))


@app.command("variant")
def variant(
    key: str = typer.Argument(..., help="An rsID, a VRS id, or chrom:start:ref:alt"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """What every visible module's latest version says about one variant (0.31), with the modules that
    disagree about one allele (same genotype and trait) and the pairs not compared, by reason."""
    with _client(url, token) as c:
        found = c.variant_claims(key)
    for claim in found["claims"]:
        typer.echo(
            f"  {claim['module']:<40} {claim['kind']:<12} {claim.get('genotype') or '-':<8} "
            f"{claim.get('direction') or '-':<11} {claim.get('trait_efo_id') or '-':<14} {claim.get('gene') or ''}"
            + (f" {claim['haplotype']}" if claim.get("haplotype") else "")
            + (f" ref {claim['ref']}" if len(claim.get("ref") or "") > 1 else "")
        )
    conflicts = found["conflicts"]
    for pair in conflicts["pairs"]:
        typer.secho(
            f"  ≠ {' vs '.join(pair['modules'])}: {pair['effect_allele']} {pair['genotype']} "
            f"{pair['trait_efo_id']} ({' / '.join(pair['directions'])})", fg=typer.colors.YELLOW,
        )
    # 0.32 (S32): an empty answer says which of its two histories it has. Absent from an older server.
    if found.get("matched") is False:
        typer.secho(
            f"no visible module spells this variant as any of: {', '.join(found.get('spellings') or [key])}",
            fg=typer.colors.YELLOW,
        )
    elif found.get("matched") and not found["claims"]:
        typer.echo("visible modules name this variant but make no claim about it")
    skipped = ", ".join(f"{k} {v}" for k, v in sorted(conflicts["incomparable"].items())) or "none"
    typer.echo(
        f"{len(found['modules'])} module(s); {conflicts['compared']} pair(s) compared, not compared: {skipped}; "
        f"{found['not_projected']} module(s) not yet projected"
    )


@app.command("gene")
def gene(
    symbol: str = typer.Argument(...),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """What every visible module's latest version says about the variants it names under SYMBOL (0.31;
    authored genes only)."""
    with _client(url, token) as c:
        found = c.gene_claims(symbol)
    for claim in found["claims"]:
        typer.echo(
            f"  {claim['variant_key']:<24} {claim['module']:<40} {claim['kind']:<12} "
            f"{claim.get('genotype') or '-':<8} {claim.get('direction') or '-'}"
        )
    typer.echo(
        f"{found['variants']} variant(s) in {len(found['modules'])} module(s); "
        f"{found['not_projected']} module(s) not yet projected"
    )


@app.command("lanes")
def lanes(
    lane: str = typer.Argument(..., help="A snapshot lane, e.g. clinvar, opentargets, alphagenome_avi"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """What one lane holds on the registry (0.30): its tables and the keys each answers by, and whether
    the registry reads it locally or from the lane's published repo."""
    with _client(url, token) as c:
        found = c.lane_tables(lane)
    typer.echo(f"{found['lane']} ({found['served_from']})")
    if (said := _lane_release_line(found)) is not None:
        typer.echo(said)
    for table in found["tables"]:
        typer.echo(f"  {table['table']:<28} keys: {', '.join(table['keys']) or '-'}  ({table['files']} file(s))")
    for line in _lane_terms_lines(found):
        typer.echo(line)


def _lane_release_line(found: dict) -> str | None:
    """Which release a lane answer read (0.33); `None` from an older server, which does not say."""
    if "release" not in found:
        return None
    label = found["release"] or ("unknown (unreadable release.json)" if found.get("release_unreadable")
                                 else "not stated")
    at = f" at commit {found['revision'][:12]}" if found.get("revision") else ""
    return f"release: {label}{at}"


def _lane_terms_lines(found: dict) -> list[str]:
    """The lane's terms (0.32) as the lines both lane commands print; nothing from an older server."""
    if "terms" not in found:
        return []
    terms = found["terms"]
    if terms is None:
        lines = [
            "terms: no declared-use gate in the lane registry ("
            + ("" if found.get("licence") is not None else "its licence is not shown here; ")
            + "not a statement that the lane is unrestricted)"
        ]
    else:
        axes = ", ".join(
            f"{axis.replace('_', ' ')}: {'yes' if terms.get(axis) else 'no'}"
            for axis in ("commercial_use", "share_alike", "redistribution") if axis in terms
        )
        lines = [f"terms: {terms.get('license') or 'unnamed licence'} ({axes})"]
        if terms.get("notice"):
            lines.append(f"  {terms['notice']}")
    # 0.44: the licence of each source read, gate or no gate. The attribution is a duty, so it is printed.
    for source in found.get("licence") or []:
        lines.append(f"licence of {source['source']}: {source.get('license') or 'not named'}")
        if source.get("attribution"):
            lines.append(f"  attribution: {source['attribution']}")
    if found.get("licence_reason"):
        lines.append(f"licence: none stated: {found['licence_reason']}")
    if found.get("unpublished"):
        lines.append(f"snapshot not published: {found['unpublished']}")
    return lines


@app.command("lane-rows")
def lane_rows(
    lane: str = typer.Argument(...),
    table: str = typer.Argument(...),
    key: list[str] = typer.Option(
        [], "--key", help="column=value, repeatable (rsid=rs4244285, gene=LPA, chrom=22, start=17000001)"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """The rows of one lane table matching identifier keys, as JSON lines (0.30). Keyed and bounded."""
    keys: dict[str, list[str]] = {}
    for pair in key:
        column, _, value = pair.partition("=")
        if not value:
            raise typer.BadParameter(f"--key takes column=value, got {pair!r}")
        keys.setdefault(column, []).append(value)
    with _client(url, token) as c:
        found = c.lane_rows(lane, table, keys)
    for row in found["rows"]:
        typer.echo(json.dumps(row, sort_keys=True))
    note = " (truncated: more matched than one request returns)" if found["truncated"] else ""
    typer.secho(f"{len(found['rows'])} row(s) from {found['served_from']}{note}", fg=typer.colors.GREEN, err=True)
    if (said := _lane_release_line(found)) is not None:
        typer.secho(said, fg=typer.colors.GREEN, err=True)
    for column, how in (found.get("compares") or {}).items():
        typer.secho(f"{column}: compared {how}", fg=typer.colors.GREEN, err=True)
    for line in _lane_terms_lines(found):
        typer.secho(line, fg=typer.colors.YELLOW, err=True)


@app.command("find-by-hash")
def find_by_hash(
    digest: str | None = typer.Argument(None, help="sha256:… artifact digest"),
    manifest_path: Path | None = typer.Option(
        None, "--manifest", help="Read the digest from a local manifest.json instead"
    ),
    url: str | None = UrlOpt,
) -> None:
    """Check whether an artifact digest is already published (dedup / provenance check)."""
    if manifest_path is not None:
        digest = read_manifest(manifest_path).artifact.digest
    if not digest:
        raise typer.BadParameter("provide a DIGEST or --manifest")
    with _client(url, None) as c:
        matches = c.lookup_by_digest(digest)
    if not matches:
        typer.echo(f"not published: {digest}")
        raise typer.Exit(code=1)
    typer.echo(f"{len(matches)} match(es) for {digest}:")
    for m in matches:
        flag = " (yanked)" if m["yanked"] else ""
        typer.echo(f"  {m['namespace']}/{m['name']}@{m['version']}{flag}")


@app.command("amend-changelog")
def amend_changelog(
    namespace: str,
    name: str,
    version: str,
    changelog: str,
    append: bool = typer.Option(False, "--append", help="Append to the existing changelog"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Amend a published version's changelog (metadata only; the artifact stays immutable)."""
    with _client(url, token, need_token=True) as c:
        result = c.amend_changelog(namespace, name, version, changelog, append=append)
    typer.echo(f"✓ {namespace}/{name}@{version} changelog updated:\n{result['changelog']}")


@app.command("amend-logo")
def amend_logo(
    namespace: str,
    name: str,
    version: str,
    logo: Path = typer.Argument(..., help="Logo image (png/jpg/jpeg)"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Replace a published version's logo (metadata only; out of the digest, so no version bump)."""
    with _client(url, token, need_token=True) as c:
        result = c.amend_logo(namespace, name, version, logo)
    logo_entry = result.get("logo") or {}
    typer.echo(f"✓ {namespace}/{name}@{version} logo updated → {logo_entry.get('name')}")


@app.command("set-short-description")
def set_short_description(
    namespace: str,
    name: str,
    text: str | None = typer.Argument(None, help="The subtitle, at most 240 characters, one line"),
    clear: bool = typer.Option(
        False, "--clear", help="Remove the override so the card falls back to `module.description`"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Set the registry-held subtitle a listing shows for this module (format 0.7).

    Module-level, not per version, and out of the module's identity: the authored subtitle stays in
    `module_spec.yaml` and this overrides only what a card renders, so rewording it spends no version
    number and moves no `content_signature`.

    `--clear` and an empty string are **two different requests**, which is why `--clear` is a flag
    rather than a spelling of `""`: clearing falls back to the authored `module.description`, while
    `""` is a subtitle deliberately blanked. A card cannot show both, and neither can a CLI that
    collapsed them.
    """
    if clear and text is not None:
        typer.secho("pass either TEXT or --clear, not both", fg=typer.colors.RED)
        raise typer.Exit(code=2)
    if not clear and text is None:
        typer.secho("pass TEXT, or --clear to remove the override", fg=typer.colors.RED)
        raise typer.Exit(code=2)
    with _client(url, token, need_token=True) as c:
        result = c.set_short_description(namespace, name, None if clear else text)
    now = result.get("short_description")
    if now is None:
        typer.echo(f"✓ {namespace}/{name} override cleared — the card shows module.description")
    else:
        typer.echo(f"✓ {namespace}/{name} card subtitle → {now!r}")


@app.command("amend-readme")
def amend_readme(
    namespace: str,
    name: str,
    version: str,
    readme: Path | None = typer.Argument(
        None, help="Markdown file with the card prose, or `-` to read it from stdin"
    ),
    clear: bool = typer.Option(
        False, "--clear", help="Blank the card instead of setting prose (no PATH)"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Replace a published version's readme — the prose on its card (out of the digest, no bump).

    The one amend that had no command until 0.15 (S9), which left an author with a published module,
    a blank card and no Python with nothing to run. It is the amend that matters most: the readme is
    where a module says what it is *not*.

    `RegistryClient.amend_readme` takes a path *or* the text, and a shell has both too, so `PATH` is
    a file and `-` is stdin (`… amend-readme ns name 1.0.0 - <<'EOF'`). Not a `--text` flag: prose is
    multi-line and the shell already has a way to hand a command multi-line input.

    An empty file is refused rather than obeyed. Blanking a published card is a real operation — the
    API takes `""` — but it is indistinguishable from a typo'd path or an editor that saved nothing,
    and a silently blank card is the exact failure `amend_readme` exists to repair, so it needs
    `--clear` said out loud.
    """
    if clear and readme is not None:
        raise typer.BadParameter("pass either a PATH or --clear, not both")
    if not clear and readme is None:
        raise typer.BadParameter("provide a PATH (or `-` for stdin), or --clear to blank the card")
    text = ""
    if readme is not None:
        text = sys.stdin.read() if str(readme) == "-" else readme.read_text(encoding="utf-8")
        if not text.strip():
            raise typer.BadParameter(
                f"{readme} is empty — pass --clear if blanking the card is what you meant"
            )
    with _client(url, token, need_token=True) as c:
        result = c.amend_readme(namespace, name, version, text)
    prose = result.get("readme") or ""
    shape = f"{len(prose)} chars" if prose else "cleared"
    typer.echo(f"✓ {namespace}/{name}@{version} readme updated ({shape})")


@app.command("update-module-version")
def update_module_version(
    namespace: str,
    name: str,
    version: str,
    spec_dir: Path = typer.Argument(..., help="Updated spec directory"),
    changelog: str = typer.Option("", "--changelog"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Publish a higher version of an existing module (checks it supersedes the current latest)."""
    with _client(url, token, need_token=True) as c:
        try:
            detail = c.get_module(namespace, name)
        except RegistryError as exc:
            if exc.status_code == 404:
                raise typer.BadParameter(
                    f"{namespace}/{name} does not exist yet — use `publish` for the first version"
                ) from exc
            raise
        latest = detail.get("latest_version")
        if latest and parse_version(version) <= parse_version(latest):
            raise typer.BadParameter(f"version {version} must be greater than current latest {latest}")
        manifest = c.publish(namespace, name, version, spec_dir, changelog)
    typer.echo(f"✓ updated {namespace}/{name}: {latest} → {manifest.identity.version}")


@app.command()
def ui(
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
    host: str = typer.Option("127.0.0.1", help="Interface to listen on"),
    port: int = typer.Option(8765, help="Port to listen on (0 picks a free one)"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open the console in a browser"),
    expose_token: bool = typer.Option(
        False, "--expose-token",
        help="Allow --token together with a non-loopback --host (anyone reaching the port acts as you)",
    ),
) -> None:
    """Open the registry console in a browser, against the registry at --url.

    The page is the same one a server mounts at `/ui/`; this serves it locally and proxies `/api`,
    `/health` and `/docs` to the upstream, because the API sets no CORS policy and a page on one
    origin cannot call another. Reads work with no token. With `--token` (or `$REGISTRY_TOKEN`) the
    proxy adds the bearer to every request that carries none, so the key never enters the browser.

    That also means the listening socket is worth exactly what the key is worth: it binds to
    loopback, and combining a token with any other host needs `--expose-token` said out loud.
    """
    upstream = url or os.getenv(_URL_ENV) or "http://127.0.0.1:8000"
    if upstream.startswith(STORE_SCHEME):
        raise typer.BadParameter(f"the console needs a running registry, and {upstream} is a store")
    tok = token or os.getenv(_TOKEN_ENV)
    if tok and host not in ("127.0.0.1", "localhost", "::1") and not expose_token:
        raise typer.BadParameter(
            f"--token with --host {host} lets anyone who reaches the port act as that key; "
            "pass --expose-token if that is what you mean"
        )
    suffix = "  (bearer injected by the proxy)" if tok else ""
    standalone.serve(
        upstream=upstream, host=host, port=port, token=tok, open_browser=open_browser,
        announce=lambda origin: typer.echo(f"console on {origin} → {upstream}{suffix}"),
    )


if __name__ == "__main__":
    app()


# ── Pre-flight (0.11) ─────────────────────────────────────────────────────────


def _echo_columns_added(report, spec_dir: Path) -> None:
    """Under the advisory, the columns the caller's tables could carry that the instance's format does
    not know yet (C3): computed here, from the schema and the two versions, never from a finding."""
    client_format = VersionInfo.local().format
    if not columns.available():
        typer.secho(
            "    (install the compiler extra to list the columns added between the two formats)",
            fg=typer.colors.BRIGHT_BLACK,
        )
        return
    added = columns.columns_added_between(
        report.format_version, client_format,
        [n for n in sent_input_hashes(spec_dir) if n.endswith(".csv")],
    )
    if not added:
        typer.secho(
            f"    none of your tables has a column added after {report.format_version}: "
            f"a refused column is not explained by the skew",
            fg=typer.colors.BRIGHT_BLACK,
        )
        return
    typer.secho(f"    columns this instance ({report.format_version}) does not know yet:",
                fg=typer.colors.YELLOW)
    for csv, fields in added.items():
        listed = ", ".join(f"{field} ({release})" for field, release in fields.items())
        typer.secho(f"      {csv}: {listed}", fg=typer.colors.YELLOW)


def _echo_findings(report, spec_dir: Path | None = None) -> None:
    # A finding the author cannot clear is marked, not hidden. `carried` (format 0.7) is the subset
    # no edit to the spec directory removes — a limit of the tier, or a fact of a source — and a
    # publisher shown twelve yellow lines with no way to tell which four are theirs goes looking for
    # a mistake that is not there. Membership, never a substring test: a code survives a rewording.
    carried = set(getattr(report, "carried", ()) or ())
    for line in report.errors:
        typer.secho(f"  ✗ {line}", fg=typer.colors.RED)
    # Absent from a server older than 0.44, so read as the renderer reads `carried`.
    if codes := getattr(report, "errors_summary", None):
        typer.secho(
            f"    error codes: {', '.join(f'{code} {n}' for code, n in sorted(codes.items()))}",
            fg=typer.colors.BRIGHT_BLACK,
        )
    for line in report.warnings:
        if line in carried:
            typer.secho(f"  · {line}", fg=typer.colors.BRIGHT_BLACK)
        else:
            typer.secho(f"  ! {line}", fg=typer.colors.YELLOW)
    if carried:
        typer.secho(
            f"  ({len(carried)} of {len(report.warnings)} warning(s) marked · are carried: no edit "
            f"to the spec clears them)",
            fg=typer.colors.BRIGHT_BLACK,
        )
    for line in report.info:
        typer.echo(f"  · {line}")
    # Printed above the verdict and in yellow, because it is the context that decides whether an
    # error above is a typo or a version skew — and a field that reaches only the JSON is how this
    # project already rendered an outage as `✓ would publish` once. Shared by `validate` and
    # `check`, which is the whole reason the two call one renderer.
    if report.format_advisory:
        typer.secho(f"  ! {report.format_advisory}", fg=typer.colors.YELLOW)
        if spec_dir is not None:
            _echo_columns_added(report, spec_dir)


@app.command()
def validate(
    namespace: str,
    name: str,
    spec_dir: Path,
    strict: bool = typer.Option(
        True, "--strict/--no-strict", help="Grade findings under the mode publish compiles in"
    ),
    pack: bool = typer.Option(False, "--pack", help=_PACK_HELP),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Validate a spec directory server-side, without publishing. Exits 1 when it would be rejected.

    `spec_dir` may also be a `.tar.gz`/`.zip` archive, in which case it is sent as-is.
    """
    with _client(url, token, need_token=True) as c:
        report = c.validate(namespace, name, spec_dir, strict=strict, pack=pack)
    _echo_findings(report, spec_dir)
    typer.echo(
        f"  {report.stats.variant_count} variant(s), {report.stats.gene_count} gene(s)"
        f"  signature={(report.content_signature or 'n/a')[:23]}…"
    )
    if not report.name_matches_path:
        typer.secho(
            f"  ✗ the spec's module.name is not {name!r} — publish would refuse", fg=typer.colors.RED
        )
    # Two lists, two colours: only `published_elsewhere` is a refusal. A hit under this same module
    # is a later version of your own unchanged data, which publish allows — printing it red is how a
    # publisher concludes a legal review pass is blocked.
    if report.published_elsewhere:
        where = ", ".join(f"{v.namespace}/{v.name}@{v.version}" for v in report.published_elsewhere)
        typer.secho(f"  ✗ identical data already published as: {where}", fg=typer.colors.RED)
    allowed = [v for v in report.published_as if v not in report.published_elsewhere]
    same_module = [v for v in allowed if (v.namespace, v.name) == (namespace, name)]
    if same_module:
        where = ", ".join(f"{v.namespace}/{v.name}@{v.version}" for v in same_module)
        typer.secho(f"  · identical data already in this module: {where}", fg=typer.colors.YELLOW)
    # A test instance refuses over your own account's versions only (S42), so another's is no refusal here.
    others = [v for v in allowed if v not in same_module]
    if others:
        where = ", ".join(f"{v.namespace}/{v.name}@{v.version}" for v in others)
        typer.secho(
            f"  · identical data under another name, allowed on this instance and refused on production: {where}",
            fg=typer.colors.YELLOW,
        )
    # The server's own verdict, not a fourth local copy of the three gates it composes: this exit
    # code is a claim about what publish will do, so it has to come from the side that decides.
    if report.would_publish_module_level:
        typer.secho(
            "✓ valid — nothing module-level blocks a publish (the network tier is `check`)",
            fg=typer.colors.GREEN,
        )
        return
    raise typer.Exit(code=1)


hint_app = typer.Typer(
    help=(
        "Ask a registry that holds the snapshots. `offline` reads its caches and costs nothing; "
        "going online spends that server's standing with rate-limited upstreams and needs a token."
    ),
    no_args_is_help=True,
)
app.add_typer(hint_app, name="hint")


def _echo_cost(cost) -> None:  # noqa: ANN001 — a HintCost, kept loose so the CLI never imports a model
    """Render what the answer cost, including the case where it cost nothing.

    **Printed even when the charge is empty**, because that is the fact this surface exists to teach:
    an offline answer is free. A renderer that showed the charge only when there was one would make
    its own absence ambiguous, which is the rule the check renderer learned the hard way.
    """
    charged = {k: v for k, v in (cost.charged or {}).items() if v}
    if charged:
        typer.secho(
            "  cost: " + ", ".join(f"{k} x{v}" for k, v in sorted(charged.items())),
            fg=typer.colors.YELLOW,
        )
    else:
        typer.secho("  cost: nothing — answered from the registry's snapshots", fg=typer.colors.GREEN)
    if cost.served_from:
        typer.echo(f"  served from: {', '.join(cost.served_from)}")
    if cost.limit:
        typer.secho(f"  limited by: {cost.limit} (waited {cost.waited_seconds:.1f}s)", fg=typer.colors.YELLOW)
    if cost.remedy:
        typer.secho(f"  {cost.remedy}", fg=typer.colors.CYAN)


def _echo_advisories(rows: list) -> None:
    """Every advisory, with the refusal that says why the value is the author's to type.

    The refusal is the point rather than a footnote: a value filled from the same oracle a later
    check consults turns that check into a tautology, so printing the suggestion without the reason
    would invite exactly the edit the refusal exists to prevent.
    """
    for row in rows or []:
        typer.echo(f"  {row.get('column')}: {row.get('value')}  [{row.get('source')}]")
        if row.get("refusal"):
            typer.secho(f"      not written for you — {row['refusal']}", fg=typer.colors.YELLOW)
        if row.get("note"):
            typer.echo(f"      {row['note']}")


@hint_app.command("variant")
def hint_variant(
    rsid: str | None = typer.Option(None, "--rsid"),
    chrom: str | None = typer.Option(None, "--chrom"),
    start: int | None = typer.Option(None, "--start"),
    ref: str | None = typer.Option(None, "--ref"),
    alts: str | None = typer.Option(None, "--alts"),
    frequencies: bool = typer.Option(False, "--frequencies", help="gnomAD; needs the server to allow it"),
    online: bool = typer.Option(False, "--online", help="Let the server reach live sources (needs a token)"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """What a registry knows about one variant, from its snapshots."""
    with _client(url, token) as c:
        report = c.hint_variant(
            rsid=rsid, chrom=chrom, start=start, ref=ref, alts=alts,
            frequencies=frequencies, offline=not online,
        )
    typer.secho(f"{report.rsid or '(position)'}", bold=True)
    if report.rsid_state and report.rsid_state != "live":
        typer.secho(f"  rsID is {report.rsid_state}" +
                    (f" — current is {report.rsid_current}" if report.rsid_current else ""),
                    fg=typer.colors.YELLOW)
    if report.rsid_live_asked is False:
        # 0.39: the live batch failed and the history lane answered; the state may be older than dbSNP's.
        typer.secho("  rsID state from the dbSNP history lane: the live dbSNP batch did not answer",
                    fg=typer.colors.YELLOW)
    elif report.rsid_replayed:
        typer.echo("  rsID state from an answer the server stored earlier, for the dbSNP build in force")
    if report.rsid_warning:
        typer.secho(f"  ! {report.rsid_warning}", fg=typer.colors.YELLOW)
    if len(report.rsid_history_targets) > 1:
        typer.secho(f"  merged into several rsIDs: {', '.join(report.rsid_history_targets)}", fg=typer.colors.YELLOW)
    for locus in report.loci:
        typer.echo(f"  {locus.get('chrom')}:{locus.get('start')} {locus.get('ref')}>{locus.get('alts')}")
    if report.ambiguous:
        typer.secho("  ambiguous — reported, never picked; you choose", fg=typer.colors.YELLOW)
    for candidate in report.rsid_candidates:
        typer.echo(f"  candidate rsID: {candidate}")
    for row in report.clin_sig:
        typer.echo(f"  clin_sig: {row}")
    for pop in report.populations:
        typer.echo(f"  frequency: {pop}")
    _echo_advisories(report.alterations)
    for finding in report.findings:
        typer.echo(f"  [{finding.get('level')}] {finding.get('message')}")
    _echo_cost(report.cost)


@hint_app.command("citation")
def hint_citation(
    pmid: str | None = typer.Option(None, "--pmid"),
    doi: str | None = typer.Option(None, "--doi"),
    pmcid: str | None = typer.Option(None, "--pmcid"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Does this citation exist, and what is its other identifier?

    Existence is not identity: check the title against the paper you meant.
    """
    with _client(url, token) as c:
        report = c.hint_citation(pmid=pmid, doi=doi, pmcid=pmcid)
    typer.secho(f"pmid={report.pmid} doi={report.doi} pmcid={report.pmcid}", bold=True)
    typer.echo(f"  pmid exists: {report.pmid_exists}   doi exists: {report.doi_exists}")
    if report.title:
        typer.secho(
            f"  {report.title} — {report.first_author or '?'}, {report.journal or '?'} "
            f"{report.year or '?'}",
            fg=typer.colors.CYAN,
        )
        typer.echo("  ^ compare this against the paper you meant: a real record is not the right one")
    _echo_advisories(report.alterations)
    for finding in report.findings:
        typer.echo(f"  [{finding.get('level')}] {finding.get('message')}")
    _echo_cost(report.cost)


@hint_app.command("gene")
def hint_gene(
    symbol: str, url: str | None = UrlOpt, token: str | None = TokenOpt
) -> None:
    """Is this gene symbol approved or retired? (HGNC exact; online, so it needs a token.)"""
    with _client(url, token, need_token=True) as c:
        report = c.hint_gene(symbol=symbol)
    typer.secho(f"{report.symbol}: {report.state}", bold=True)
    if report.current and report.current != report.symbol:
        typer.secho(f"  current symbol is {report.current}", fg=typer.colors.YELLOW)
    typer.echo(f"  hgnc: {report.hgnc_id}   locus: {report.location}")
    _echo_cost(report.cost)


@hint_app.command("litvar")
def hint_litvar(
    gene: str,
    limit: int = typer.Option(20, "--limit", min=1, max=1000),
    url: str | None = UrlOpt, token: str | None = TokenOpt,
) -> None:
    """Which nodes NCBI's LitVar holds under a gene, by tier. (Online, so it needs a token.)"""
    with _client(url, token, need_token=True) as c:
        report = c.hint_litvar(gene=gene, limit=limit)
    typer.secho(f"{report.gene}: {report.total} node(s)", bold=True)
    typer.echo("  " + ", ".join(f"{count} {tier}" for tier, count in report.tiers.items()))
    for node in report.nodes:
        named = node.rsid or node.clingen_id or node.name or node.node_id
        typer.echo(f"  {node.tier:8} {named}  {'?' if node.pmid_count is None else node.pmid_count} paper(s)")
    typer.echo("  a `mention` is mined text: it names no allele, so never join on one")
    _echo_cost(report.cost)


@hint_app.command("eqtl")
def hint_eqtl(
    chrom: str = typer.Option(..., "--chrom", help="GRCh38"),
    start: int = typer.Option(..., "--start", help="1-based, as in a VCF"),
    ref: str = typer.Option(..., "--ref"),
    alt: str = typer.Option(..., "--alt"),
    gene_id: str | None = typer.Option(None, "--gene-id", help="An Ensembl gene id, never a symbol"),
    tissue: str | None = typer.Option(None, "--tissue", help="One GTEx v8 tissue, e.g. Liver"),
    url: str | None = UrlOpt, token: str | None = TokenOpt,
) -> None:
    """Is this variant an eQTL in GTEx v8: significant, tested with none, or never tested?"""
    with _client(url, token) as c:
        report = c.hint_eqtl(chrom=chrom, start=start, ref=ref, alt=alt, gene_id=gene_id, tissue=tissue)
    typer.secho(f"{report.chrom}:{report.start} {report.ref}>{report.alt}: {report.state}", bold=True)
    typer.echo(f"  {report.tested_pairs} (gene, tissue) pair(s) tested, {len(report.significant)} significant ({report.release})")
    if report.significant:
        typer.echo(f"  slopes are per copy of {report.effect_allele}")
        if report.effect_allele == report.ref:
            typer.secho("  GTEx's ALT is your REF: turn the sign round before you use it for your ALT", fg=typer.colors.YELLOW)
    for pair in report.significant:
        typer.echo(f"  {pair.gene_symbol} ({pair.gene_id})  {pair.tissue}  slope {pair.slope:+.3g}  p {pair.pval_nominal:.2g}")
    _echo_cost(report.cost)


@hint_app.command("trait")
def hint_trait(
    curie: str, url: str | None = UrlOpt, token: str | None = TokenOpt
) -> None:
    """Is this trait CURIE current, obsolete or unknown? (OLS4; online, so it needs a token.)"""
    with _client(url, token, need_token=True) as c:
        report = c.hint_trait(curie=curie)
    typer.secho(f"{report.curie}: {report.state}", bold=True)
    if report.label:
        typer.echo(f"  {report.label}")
    if report.replaced_by:
        typer.secho(f"  replaced by {report.replaced_by}", fg=typer.colors.YELLOW)
    elif report.consider:
        typer.secho(f"  no replacement recorded; consider {', '.join(report.consider)} (candidates, not a successor)",
                    fg=typer.colors.YELLOW)
    _echo_cost(report.cost)


@hint_app.command("old-assembly")
def hint_old_assembly(
    chrom: str = typer.Option(..., "--chrom"),
    start: int = typer.Option(..., "--start"),
    ref: str | None = typer.Option(None, "--ref"),
    alts: str | None = typer.Option(None, "--alts"),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """An hg19 coordinate to an rs-number. Recovery, not liftover — type the rsID yourself."""
    with _client(url, token, need_token=True) as c:
        report = c.hint_old_assembly(chrom=chrom, start=start, ref=ref, alts=alts)
    typer.secho(f"{report.chrom}:{report.start} — {report.outcome}", bold=True)
    if report.note:
        typer.echo(f"  {report.note}")
    for candidate in report.candidates:
        typer.echo(f"  candidate: {candidate}")
    _echo_advisories(report.alterations)
    _echo_cost(report.cost)


@app.command()
def draft(
    spec_dir: Path,
    source: str = typer.Option(
        ..., "--source",
        help="clinvar | pubmind | civic | mitomap-miss | clinpgx | cpic | strchive | gwas",
    ),
    gene: list[str] = typer.Option([], "--gene", "-g", help="Repeatable. cpic takes exactly one, gwas one or --trait"),
    drug: list[str] = typer.Option([], "--drug", help="Repeatable (clinpgx, cpic)"),
    allele: list[str] = typer.Option([], "--allele", help="Repeatable (cpic)"),
    population: str | None = typer.Option(None, "--population", help="cpic only"),
    definitions: bool | None = typer.Option(
        None, "--definitions/--no-definitions",
        help="cpic only: the star-allele definitions, which need --use non_commercial. Left out, --use decides",
    ),
    clin_sig: list[str] = typer.Option([], "--clin-sig", help="Repeatable (clinvar, pubmind)"),
    min_review_stars: int | None = typer.Option(None, "--min-review-stars", help="clinvar only"),
    max_citations: int | None = typer.Option(None, "--max-citations", help="clinvar only"),
    min_confidence: int | None = typer.Option(None, "--min-confidence", help="pubmind only"),
    min_evidence_level: str | None = typer.Option(None, "--min-evidence-level", help="clinpgx only"),
    trait: str | None = typer.Option(None, "--trait", help="gwas only: one ontology id, e.g. EFO_0004611"),
    include_flank: bool = typer.Option(
        False, "--include-flank", help="gwas only: also variants between genes whose closest gene is this one"
    ),
    max_p: float | None = typer.Option(None, "--max-p", help="gwas only: leave out associations above this p-value"),
    max_variants: int | None = typer.Option(
        None, "--max-variants", help="gwas only: over this many variants nothing is written (default 200)"
    ),
    use: str | None = typer.Option(
        None, "--use", help="Declared use: unstated | non_commercial | commercial"
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Report what would be appended, write nothing"),
    out: Path = typer.Option(None, "--out", help="Write the archive here instead of unpacking"),
    pack: bool = typer.Option(False, "--pack", help=_PACK_HELP),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Draft spec rows from a source the registry holds a snapshot for.

    For authoring on a machine that does not carry the snapshots — which is most of them, since the
    Ensembl lane alone is about 14 GB. Run `registry-client caches` first to see which sources a
    deployment can actually serve.

    **Draft into a fresh spec directory.** Drafting appends, so drafting twice into the same tree puts
    corrected rows beside the ones they supersede. The report's `already_present` and `differs` counts
    are how that shows up; `--dry-run` reports without writing anything.

    **What comes back will not validate yet, and that is the design** — drafted rows carry a
    placeholder wherever only a curator can decide the value. Fill those cells, then `check`, then
    `publish`.
    """
    with _client(url, token, need_token=True) as c:
        blob = c.draft(
            spec_dir, source=source, gene=gene, drug=drug, allele=allele, population=population,
            definitions=definitions, clin_sig=clin_sig, min_review_stars=min_review_stars, max_citations=max_citations,
            min_confidence=min_confidence, min_evidence_level=min_evidence_level,
            trait=trait, include_flank=include_flank, max_p=max_p, max_variants=max_variants,
            declared_use=use, dry_run=dry_run, pack=pack,
        )

    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        typer.secho(f"wrote {out} ({len(blob)} bytes)", fg=typer.colors.GREEN)
        return

    report: dict = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for member in tar.getmembers():
            target = (spec_dir / member.name).resolve()
            if not member.isfile() or not str(target).startswith(str(spec_dir.resolve())):
                continue
            handle = tar.extractfile(member)
            if handle is None:
                continue
            data = handle.read()
            if member.name == DRAFT_REPORT_FILE:
                report = json.loads(data)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    _echo_draft(report, dry_run=dry_run)


def _echo_draft(report: dict, *, dry_run: bool) -> None:
    """Render a draft report, including the fields that say a pass did not actually do anything.

    The renderer's half of the standing rule. `added: 0` has two opposite histories — the source held
    nothing for these genes, or the whole draft was skipped over a licence — and a renderer that shows
    only the counts presents the second as the first.
    """
    if not report:
        typer.secho("the server returned no draft report", fg=typer.colors.RED)
        raise typer.Exit(code=1)

    if report.get("skipped"):
        typer.secho(
            "SKIPPED — nothing was drafted. This is not 'the source had nothing':",
            fg=typer.colors.YELLOW,
        )
    typer.echo(f"source: {report.get('source')}   declared use: {report.get('declared_use')}")
    typer.echo(f"read snapshots: {', '.join(report.get('lanes_read') or []) or '(none)'}")

    for table in report.get("tables", []):
        bits = [f"{table.get('added', 0)} added"]
        for key, label in (("already_present", "already present"),
                           ("repeated_in_batch", "repeated within this draft"), ("differs", "differ"),
                           ("appended_unkeyed", "appended unkeyed"), ("invalid", "invalid")):
            if table.get(key):
                bits.append(f"{table[key]} {label}")
        bits += [f"{count} {status}" for status, count in sorted((table.get("other") or {}).items())]
        colour = typer.colors.GREEN if table.get("added") else typer.colors.YELLOW
        typer.secho(f"  {table.get('csv')}: {', '.join(bits)}", fg=colour)
        for entry in table.get("differences", []):
            for name, pair in (entry.get("fields") or {}).items():
                typer.echo(
                    f"      differs on {name}: authored {pair.get('authored')!r} vs source "
                    f"{pair.get('source')!r} (left unchanged)"
                )
    effects = report.get("gwas_effects")
    if effects is not None:
        if effects.get("error"):
            typer.secho(f"  gwas_effects.csv: not written: {effects['error']}", fg=typer.colors.RED)
        elif effects.get("rows") is None:
            typer.echo("  gwas_effects.csv: not asked for")
        else:
            typer.secho(f"  gwas_effects.csv: {effects['rows']} row(s) in the table, with {effects.get('dataset')}", fg=typer.colors.GREEN)
    for key, label in (("withheld", "held back"), ("withheld_brackets", "rated in a bracket the drafter does not map")):
        for reason, count in sorted((report.get(key) or {}).items()):
            if count is None:
                # ClinVar's account since format 0.12: a reason this build could not measure, never a zero.
                typer.secho(f"  {label}: {reason} could not be measured", fg=typer.colors.YELLOW)
            elif count:
                typer.secho(f"  {label}: {count} {reason}", fg=typer.colors.YELLOW)
    if report.get("unjudged_links"):
        typer.secho(
            f"  kept: {report['unjudged_links']} citation link(s) ClinVar does not say the role of", fg=typer.colors.YELLOW
        )
    for key, table in (("folded_variants", "variants.csv"), ("folded_studies", "studies.csv")):
        if report.get(key):
            typer.echo(f"  folded: {report[key]} evidence item(s) share a row of {table} with another")
    for warning in report.get("warnings", []):
        typer.secho(f"  ! {warning}", fg=typer.colors.YELLOW)

    if dry_run or report.get("dry_run"):
        typer.secho("dry run — nothing was written", fg=typer.colors.YELLOW)
    typer.secho(report.get("next_step", ""), fg=typer.colors.CYAN)


@app.command()
def derived(
    namespace: str,
    name: str,
    spec_dir: Path,
    out: Path = typer.Option(
        None, "--out", help="Write the archive here instead of unpacking into the spec directory"
    ),
    pack: bool = typer.Option(False, "--pack", help=_PACK_HELP),
    passes: list[str] = typer.Option(
        [], "--pass",
        help="Also run an upstream pass by its command name (gwas, opentargets enrich, assertions, "
             "frequencies, gene-metrics, dosage, gene-validity, strchive-validity, ld-pairs, literature, "
             "alphagenome expression, gwas-summary-stats); repeatable",
    ),
    online: bool = typer.Option(
        False, "--online", help="Let a pass's live leg run, and place an animal module's rsIDs through Ensembl; charged to you per upstream "
        "(default: snapshots only)"
    ),
    gene: str | None = typer.Option(None, "--gene", help="alphagenome expression: the gene"),
    chrom: str | None = typer.Option(None, "--chrom", help="alphagenome expression: the chromosome"),
    start: int | None = typer.Option(None, "--start", help="alphagenome expression: interval start"),
    end: int | None = typer.Option(None, "--end", help="alphagenome expression: interval end"),
    plan_only: bool = typer.Option(
        False, "--plan-only", help="alphagenome expression: say what the interval would cost, ask the Atlas nothing"
    ),
    study: list[str] = typer.Option(
        [], "--study", help="gwas-summary-stats: a GWAS Catalog study to read, e.g. GCST90448601; repeatable, needs --online"
    ),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Get a spec's derived tables from a registry that holds the snapshot caches.

    **The call to make when you do not have the snapshots on disk.** `resolution.csv` is what
    places rsID-authored rows onto coordinates, the compiler never fetches, so without it an
    rsID-authored module does not compile anywhere but on a provisioned box. This asks a registry
    that *is* provisioned to derive the tables and hand them back.

    By default the archive is unpacked over `SPEC_DIR`, which is the point: the module then compiles
    where it sits. `--out` writes the `.tar.gz` instead, for inspecting it first.

    Run `registry-client caches --url ...` first if you want to know which lanes that deployment
    actually holds — a lane it does not have is a pass that will report it was skipped rather than
    one that silently found nothing.
    """
    with _client(url, token, need_token=True) as c:
        blob = c.derived(
            namespace, name, spec_dir, pack=pack, passes=passes, offline=not online,
            gene=gene, chrom=chrom, start=start, end=end, plan_only=plan_only, study=study,
        )

    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        typer.secho(f"wrote {out} ({len(blob)} bytes)", fg=typer.colors.GREEN)
        return

    written: list[str] = []
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for member in tar.getmembers():
            # The server builds these names, but an archive is an archive: a member that escapes the
            # destination is refused rather than trusted, because the one time it matters is the one
            # time the archive did not come from where the caller thought.
            target = (spec_dir / member.name).resolve()
            if not member.isfile() or not str(target).startswith(str(spec_dir.resolve())):
                continue
            source = tar.extractfile(member)
            if source is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read())
            written.append(member.name)

    for entry in written:
        typer.secho(f"  {entry}", fg=typer.colors.GREEN)
    # A table missing from the archive is nothing to say or a pass that could not ask; only the report tells (0.40).
    if DERIVED_REPORT_FILE in written:
        report = json.loads((spec_dir / DERIVED_REPORT_FILE).read_text(encoding="utf-8"))
        # What was asked of an animal module's species, and why a table is short of what its author expected (0.44).
        for note in (report.get("enrichment") or {}).get("notes") or []:
            typer.secho(f"  · {note}", fg=typer.colors.YELLOW)
        for outcome in report.get("passes") or []:
            # Every pass, a `ran` one too: its detail is where a partly answered run says what it could not learn (0.44).
            typer.secho(
                f"  · {outcome.get('command')}: {outcome.get('status')} — {outcome.get('detail')}",
                fg=None if outcome.get("status") == "ran" else typer.colors.YELLOW,
            )
    typer.echo(
        f"{len(written)} file(s) into {spec_dir}. Read {DERIVED_NOTE_FILE} before the next "
        f"upload — a derived licensing.csv beside an authored sources.csv is refused, not merged."
    )


#: dbSNP was out and the history lane gave the state (0.40, V12).
_HISTORY_SPOKE = " (from the dbSNP history: live dbSNP did not answer)"
_STORED_ANSWER = " (an answer the server stored earlier, for the dbSNP build in force)"


def _answered_by(entry: StaleRsidEntry | RsidWarningEntry) -> str:
    """Where an rsID's state came from, when it was not a live answer of this run; empty otherwise."""
    if entry.live_asked is False:
        return _HISTORY_SPOKE
    return _STORED_ANSWER if entry.replayed else ""


@app.command()
def check(
    namespace: str,
    name: str,
    spec_dir: Path,
    strict: bool = typer.Option(True, "--strict/--no-strict"),
    offline: bool = typer.Option(False, "--offline", help="Clamp to the server's local caches"),
    frequencies: bool = typer.Option(
        False, "--frequencies", help="gnomAD allele frequencies (slow: ~6s per 20 variants)"
    ),
    literature: bool = typer.Option(False, "--literature", help="Citation existence + DOI agreement"),
    identifiers: bool = typer.Option(
        False, "--identifiers", help="trait_efo_id vs OLS4 and gene vs HGNC (online: no snapshot)"
    ),
    acmg: bool = typer.Option(False, "--acmg", help="acmg_sf flags vs the ACMG SF list"),
    pgx: bool = typer.Option(
        False, "--pgx", help="function_status vs PharmVar/CPIC/ClinPGx/ClinGen (needs --use)"
    ),
    repeat_bands: bool = typer.Option(False, "--repeat-bands", help="repeat_alleles.csv bands vs STRchive"),
    drug_labels: bool = typer.Option(
        False, "--drug-labels", help="PGx claims vs five regulators' drug labels (needs --use)"
    ),
    variant_impact: bool = typer.Option(False, "--variant-impact", help="variants vs AlphaGenome's AVI scores"),
    impact_threshold: float | None = typer.Option(None, "--impact-threshold", help="PHRED cut for --variant-impact"),
    litvar: bool = typer.Option(False, "--litvar", help="papers per locus in NCBI's LitVar, by tier (online)"),
    use: str | None = typer.Option(
        None,
        "--use",
        help="unstated | non-commercial | commercial. PharmVar and ClinPGx forbid a sale, so without a "
             "declaration each is skipped rather than queried.",
    ),
    pack: bool = typer.Option(False, "--pack", help=_PACK_HELP),
    url: str | None = UrlOpt,
    token: str | None = TokenOpt,
) -> None:
    """Full publish dry run: validation plus the network-tier checks. Exits 1 unless it would publish.

    Slow by design. It spends the server's standing with rate-limited public APIs (gnomAD throttles
    by IP and offers no key), so the server limits it hard. Start with `--offline` and add passes as
    you need them.
    """
    with _client(url, token, need_token=True) as c:
        try:
            report = c.check(
                namespace, name, spec_dir, strict=strict, offline=offline,
                frequencies=frequencies, literature=literature, identifiers=identifiers,
                acmg=acmg, pgx=pgx, pack=pack, repeat_bands=repeat_bands, drug_labels=drug_labels,
                variant_impact=variant_impact, impact_threshold=impact_threshold, litvar=litvar,
                # The CLI spells it with a hyphen (matching `just-dna-enricher --use`); the column
                # vocabulary uses an underscore. Normalize here so a hand-typed flag cannot 422.
                declared_use=use.replace("-", "_") if use else None,
            )
        except RegistryError as exc:
            detail = exc.detail if isinstance(exc.detail, dict) else {}
            if detail.get("error") == "too_many_variants":
                # The refusal carries the module-level verdict the server computed before stopping,
                # so print it rather than a bare "HTTP 422: {...}". Same reasoning as the 503 below:
                # a dead end an author cannot navigate becomes a support ticket.
                verdict = detail.get("would_publish_module_level")
                typer.secho(
                    f"✗ too large for an ONLINE check: {detail.get('subject_count')} enrichment "
                    f"subject(s), limit {detail.get('limit')}.",
                    fg=typer.colors.RED,
                )
                if verdict is not None:
                    mark, colour = (
                        ("✓", typer.colors.GREEN) if verdict else ("✗", typer.colors.RED)
                    )
                    typer.secho(
                        f"  {mark} module-level checks (validity, name, dedup): "
                        f"{'nothing blocks a publish' if verdict else 'a publish would be refused'}"
                        f" — the network tier was not run, so this is not a `would publish`.",
                        fg=colour,
                    )
                for line in detail.get("validation", {}).get("errors", []):
                    typer.secho(f"  ✗ {line}", fg=typer.colors.RED)
                typer.secho(
                    "  Re-run with --offline for everything the server's snapshots can answer "
                    "(no ceiling), or ask the operator to raise REGISTRY_ENRICH_MAX_VARIANTS.",
                    fg=typer.colors.YELLOW,
                )
                raise typer.Exit(code=1) from None
            if detail.get("error") != "enrichment_unavailable":
                raise
            # A bare "HTTP 503: {...}" here becomes a support ticket. Name the fix instead, for both
            # of the people who could apply one.
            missing = ", ".join(detail.get("missing", []))
            typer.secho(
                f"✗ the server has no reference snapshot provisioned ({missing}).\n"
                f"  Ask the operator to run `registry warm-caches --apply`, or re-run with "
                f"--offline for the checks that need no reference.",
                fg=typer.colors.RED,
            )
            raise typer.Exit(code=1) from None

    _echo_findings(report.validation, spec_dir)
    if report.skipped_reason:
        typer.secho(f"  enrichment skipped: {report.skipped_reason}", fg=typer.colors.YELLOW)
    e = report.enrichment
    if e is not None:
        # First, because it decides how every line after it reads: nothing was asked, so silence below is not clean.
        if e.declined is not None:
            typer.secho(
                f"  ! not checked: the module states species {e.declined.species}, and {e.declined.source} cover human only",
                fg=typer.colors.YELLOW,
            )
        if e.species_link is not None:
            link = e.species_link
            typer.secho(
                f"  · Ensembl {link.species}, for this module's {link.genome_build}: {link.outcome}"
                + (f" (it serves {link.served})" if link.served else ""),
                fg=None if link.outcome == "asked" else typer.colors.YELLOW,
            )
        if e.subjects == 0:
            typer.echo("  · no variant here needed a position, so none is unresolved")
        if e.unresolved:
            typer.secho(
                f"  ! {len(e.unresolved)} variant(s) unresolved: {', '.join(e.unresolved[:5])}",
                fg=typer.colors.YELLOW,
            )
        # Printed directly under the unresolved line, because it is what decides the response to it: an
        # unanswered request is a re-run, not an authoring fix (S20).
        if e.unreachable_rsids and e.offline:
            # Offline nothing was asked live: these are rsIDs the server's snapshots could not place, the
            # operator's lane repair and never a re-run (integration ledger V1).
            typer.secho(
                f"  · the server's snapshots could not place {len(e.unreachable_rsids)} rsID(s) "
                f"({', '.join(e.unreachable_rsids[:5])}) — unchecked, not absent. Offline, a re-run answers the "
                f"same: the server's operator repairs the lane (see notes).",
                fg=typer.colors.YELLOW,
            )
        elif e.unreachable_rsids:
            typer.secho(
                f"  · live Ensembl could not be asked about {len(e.unreachable_rsids)} rsID(s) "
                f"({', '.join(e.unreachable_rsids[:5])}) — unchecked, not absent. Re-run before "
                f"authoring coordinates for them.",
                fg=typer.colors.YELLOW,
            )
        for m in e.allele_mismatches:
            flip = " (fits on the other strand: write it on the reference's)" if m.strand_flip else ""
            typer.secho(
                f"  ! {m.rsid}: the source offers {', '.join(m.offered) or 'no allele'}, not {m.genotype}{flip}.",
                fg=typer.colors.YELLOW,
            )
        # Format 0.8: the sources answered and the answer was withheld. Only the first is transient.
        for keys, why in (
            (e.unanchored_rsids, "the anchor base was not read, so no locus was written. Re-run"),
            (e.non_nucleotide_rsids, "no allele is a base: dbSNP records no variation there"),
            (e.reference_rejected_loci, "the reference shows a different event of the same size"),
        ):
            if keys:
                typer.secho(
                    f"  · {len(keys)} withheld ({', '.join(keys[:5])}{'…' if len(keys) > 5 else ''}): {why}.",
                    fg=typer.colors.YELLOW,
                )
        if e.placement is not None:
            p = e.placement
            if p.withheld:
                typer.secho(
                    f"  ✗ {len(p.withheld)} rsID(s) two authorities place as different events, so no "
                    f"placement was written ({', '.join(p.withheld[:5])}). Author chrom/start for the "
                    f"event you mean; a re-run asks the same sources.",
                    fg=typer.colors.RED,
                )
            if p.not_checked:
                typer.echo(f"  · indel placement was not compared with a second authority: {p.not_checked}")
            else:
                typer.echo(
                    f"  placement: {p.compared} of {p.placed} compared with "
                    f"{', '.join(p.witnesses) or 'no second authority'}"
                )
            for line in p.notes:
                typer.echo(f"  · {line}")
        if e.spelling is not None:
            for line in e.spelling.findings:
                typer.secho(f"  ! {line}", fg=typer.colors.YELLOW)
        for d in e.spellable_deletions:
            typer.secho(
                f"  ! {d.chrom}:{d.start} {d.token} is {d.ref}>{d.alt} in plain alleles, which a VCF states; "
                "check the position is the anchor base",
                fg=typer.colors.YELLOW,
            )
        if e.spellable_deletions_not_checked:
            typer.secho(
                f"  ! symbolic deletions: not all could be checked ({e.spellable_deletions_not_checked}), so the "
                "ones listed are not the whole answer",
                fg=typer.colors.YELLOW,
            )
        for m in e.ref_mismatches:
            shift = f" — likely a wrong `start`, off by {m.shift:+d}" if m.shift else ""
            typer.secho(
                f"  ✗ ref mismatch {m.variant_key} at {m.chrom}:{m.start}: "
                f"authored {m.claimed!r}, genome has {m.actual!r}{shift}",
                fg=typer.colors.RED,
            )
        for conflict in e.clin_sig_conflicts:
            typer.secho(
                f"  ! clin_sig {conflict.variant_key}: you say {conflict.authored!r}, "
                f"ClinVar says {conflict.clinvar!r} ({conflict.confidence})",
                fg=typer.colors.YELLOW,
            )
        # 0.40. A check that ran can have compared nothing; absent from an older server.
        compared = getattr(e, "clin_sig_comparison", None)
        if compared is not None and (compared.compared or compared.no_record or compared.not_asked):
            reasons = ", ".join(f"{count} {reason}" for reason, count in compared.not_asked_reasons.items())
            typer.secho(
                f"  clin_sig: {compared.compared} compared with ClinVar, {compared.no_record} with no record there, "
                f"{compared.not_asked} never asked" + (f" ({reasons})" if reasons else ""),
                fg=typer.colors.YELLOW if compared.not_asked else None,
            )
        for stale in e.stale_rsids:
            colour = typer.colors.RED if stale.fatal else typer.colors.YELLOW
            by = _answered_by(stale)
            typer.secho(f"  {'✗' if stale.fatal else '!'} rsID {stale.rsid} is {stale.state}{by}", fg=colour)
        # 0.39 (format 0.12): served or still placed, with a warning that does not refuse. Absent from an older server.
        for warned in getattr(e, "rsid_warnings", None) or []:
            by = _answered_by(warned)
            typer.secho(f"  ! rsID {warned.rsid} ({warned.state}): {warned.warning}{by}", fg=typer.colors.YELLOW)
        # 0.40 (V9): asked of every module that names an HLA allele. Not compared is not clean.
        if (hla := getattr(e, "hla_assignment", None)) is not None:
            if hla.findings is None:
                typer.secho(
                    f"  · HLA allele names were not checked ({hla.skipped}): {hla.detail}", fg=typer.colors.YELLOW
                )
            elif hla.findings:
                typer.secho(
                    f"  ! {hla.findings} of {hla.subjects} HLA allele name(s) are not assigned: {hla.detail}",
                    fg=typer.colors.YELLOW,
                )
            else:
                typer.echo(f"  HLA: all {hla.subjects} allele name(s) are assigned in {hla.release}")
        # 0.40 (V10): how old the live sources' answers may be.
        for used in getattr(e, "answer_usage", None) or []:
            if used.stored:
                typer.echo(
                    f"  · {used.source} ({used.release or 'release not stated'}): {used.stored} answered from this "
                    f"registry's stored answers, {used.live} asked live"
                )
        # 0.40 (V4): neither served nor absent, and in no other line.
        if e.frequencies is not None and (unanswered := getattr(e.frequencies, "unanswered", None)):
            typer.secho(
                f"  · frequencies: gnomAD answered {len(unanswered)} allele(s) with an error, so nothing is known of "
                f"them: {', '.join(unanswered[:5])}. Re-run.", fg=typer.colors.YELLOW,
            )
        # Before any pass's findings, because it decides how to read them. A pass that reached
        # nothing reports nothing, which is indistinguishable on screen from a pass that found
        # nothing — and unlike `unreachable_rsids` above, this one is not visible in any other line:
        # the frequency, literature and ACMG passes print no summary at all, so without this a gnomAD
        # outage would show as a clean check. Yellow, never red: an upstream being down is not a
        # finding about the module and `would_publish` does not move for it.
        for pass_name in _UNREACHABLE_PASSES:
            result = getattr(e, pass_name)
            if result is not None and result.unreachable:
                typer.secho(
                    f"  · {pass_name}: no answer from {', '.join(result.unreachable)} — that part "
                    f"of the check is unchecked, not clean. Re-run.",
                    fg=typer.colors.YELLOW,
                )
            # Format 0.8 (RM361): a 410. Not an outage, so not "Re-run": the server's enricher is too old.
            if result is not None and result.retired:
                typer.secho(
                    f"  · {pass_name}: {', '.join(result.retired)} retired the endpoint — that part of "
                    f"the check is unchecked. The server's enricher needs an upgrade; re-running will not help.",
                    fg=typer.colors.YELLOW,
                )
        # The literature pass has no summary line, so a finding that lives only in a list has to be
        # printed here or it reaches nobody (the 0.17 lesson: a new report field is only half a fix).
        # Yellow: a quote that is its own article's title grounds nothing, but it is a defect in the
        # *evidence*, not a reason to refuse the module, and `would_publish` does not move for it.
        # 0.40 (V8): a quote nobody read is not a quote that was not found.
        if e.literature is not None and e.literature.quotes_authored:
            lit = e.literature
            unread = f", {lit.quotes_unexamined} of them never read by any run" if lit.quotes_unexamined else ""
            typer.echo(
                f"  literature: {lit.quotes_found} of {lit.quotes_checked} checked quotes found; "
                f"{lit.quotes_unchecked} of {lit.quotes_authored} authored could not be checked{unread}"
            )
        if e.literature is not None and (absent := getattr(e.literature, "quotes_not_found", None)):
            typer.secho(
                f"  ! the article and its supplementary files were read and lack the quote: {', '.join(absent[:5])}"
                f"{'…' if len(absent) > 5 else ''}", fg=typer.colors.YELLOW,
            )
        if e.literature is not None and e.literature.fulltext_misses:
            typer.secho(
                f"  ! the article's text lacks the quote, and its supplementary files were not all searched: PMID {', '.join(e.literature.fulltext_misses[:5])}"
                f"{'…' if len(e.literature.fulltext_misses) > 5 else ''}", fg=typer.colors.YELLOW,
            )
        # 0.44: the files nobody read are why a quote stays unchecked, so they are said beside the count.
        if e.literature is not None and e.literature.unread_supplements:
            left = [
                f"{cite} ({', '.join(sorted(why))})" for cite, why in sorted(e.literature.unread_supplements.items())
            ]
            typer.secho(
                f"  ! supplementary files not read, so a quote not found there is unchecked: {'; '.join(left[:5])}"
                f"{'; …' if len(left) > 5 else ''}", fg=typer.colors.YELLOW,
            )
        if e.literature is not None and e.literature.citations_without_pmid:
            absent = [c.doi for c in e.literature.doi_citations if c.exists is False]
            typer.secho(
                f"  · {e.literature.citations_without_pmid} citation(s) by DOI alone, "
                f"{e.literature.quotes_without_pmid} with a quote PubMed cannot reach"
                + (f"; no agency knows {', '.join(absent[:5])}" if absent else ""),
                fg=typer.colors.YELLOW if absent else None,
            )
        if e.literature is not None and e.literature.titles_as_quotes:
            pmids = e.literature.titles_as_quotes
            typer.secho(
                f"  ! {len(pmids)} quote(s) are the cited article's own title "
                f"(PMID {', '.join(pmids[:5])}{'…' if len(pmids) > 5 else ''}) — counted as found, "
                f"but a title cannot fail a fulltext check, so they ground nothing. Quote the "
                f"sentence that states the claim, and if the spec has a literature.csv delete that article's row "
                f"before the next run: a replaced quote keeps the old one's result otherwise.",
                fg=typer.colors.YELLOW,
            )
        for leg, label in _AGREEMENT_LEGS.items():
            if (said := getattr(e, leg, None)) is None:
                continue
            why = f" ({said.not_checked})" if said.not_checked else ""
            typer.echo(
                f"  {label}: {said.compared} compared{f' with {said.release}' if said.release else ''}{why}, "
                f"{len(said.findings)} difference(s), {said.withheld_count} not comparable"
            )
            if counts := getattr(said, "side_counts", None):  # 0.44: only with a threshold
                typer.echo("    threshold: " + ", ".join(f"{count} {side}" for side, count in counts.items()))
                for s in said.sides:
                    if s.tier == "atlas":
                        typer.echo(f"    {s.variant}: {s.side}, PHRED {s.phred} (asked live)")
            for line in said.findings:
                typer.secho(f"  ! {line}", fg=typer.colors.YELLOW)
            for line in said.warnings:
                typer.echo(f"  · {line}")
        if (covered := getattr(e, "litvar", None)) is not None:
            tiers = Counter(locus.tier for locus in covered.loci)
            typer.echo(
                "  litvar: " + (", ".join(f"{count} {tier}" for tier, count in tiers.items()) or "no locus with an rsID")
                + (f"; {len(covered.without_rsid)} without an rsID, not asked" if covered.without_rsid else "")
            )
            for locus in covered.loci:
                if locus.asked_tier == "allele" and locus.tier != "allele":
                    typer.echo(f"  · {locus.detail}")
            for line in covered.warnings:
                typer.echo(f"  · {line}")
        if e.identifiers is not None:
            for line in e.identifiers.stale_traits + e.identifiers.stale_genes + e.identifiers.stale_pgs:
                typer.secho(f"  ! {line}", fg=typer.colors.YELLOW)
            # A gene naming a chromosome its own variant is not on (S24). Red where a stale symbol is
            # yellow: a retired name still describes the right locus, while this says one of the two
            # identifiers on the row is about something else entirely.
            for line in e.identifiers.gene_loci:
                typer.secho(f"  ✗ {line}", fg=typer.colors.RED)
            # Never asked is not answered-clean, so the two print differently on purpose.
            if e.identifiers.gene_loci_not_checked:
                typer.echo(
                    f"  · gene/variant chromosome agreement was not checked: "
                    f"{e.identifiers.gene_loci_not_checked}"
                )
            for line in e.identifiers.unchecked:
                typer.echo(f"  · {line}")
            for line in e.identifiers.warnings:
                typer.echo(f"  · {line}")
        if e.pgx is not None:
            for conflict in e.pgx.conflicts:
                typer.secho(
                    f"  ! {conflict.source} {conflict.gene}*{conflict.allele}: you say "
                    f"{conflict.authored!r}, {conflict.source} reports {conflict.reported!r}",
                    fg=typer.colors.YELLOW,
                )
            for line in e.pgx.skipped:
                typer.echo(f"  · {line}")
            # C17: a leg that ran under the module's recorded declaration says so, instead of
            # printing `unstated` beside a CPIC leg that plainly ran (upstream's own S105 symptom).
            recorded = ", ".join(f"{src}={use}" for src, use in sorted(e.pgx.recorded_use.items()))
            use = e.pgx.declared_use + (f" (recorded in the module: {recorded})" if recorded else "")
            typer.echo(
                f"  PGx: declared_use={use}"
                f"  pharmvar_key={'yes' if e.pgx.pharmvar_enabled else 'no'}"
                f"  consulted: {', '.join(e.pgx.sources) or 'nothing'}"
            )
        typer.echo(
            f"  VRS identity: {e.vrs.identified}/{e.vrs.alleles} allele(s)"
            f"   sources: {', '.join(e.sources) or 'none'}   [{report.elapsed_seconds}s]"
        )

    if report.would_publish:
        typer.secho("✓ would publish", fg=typer.colors.GREEN)
        return
    typer.secho("✗ would NOT publish", fg=typer.colors.RED)
    raise typer.Exit(code=1)


@app.command()
def signature(
    spec_dir: Path,
    lookup: bool = typer.Option(
        False, "--lookup", help="Also ask the registry whether this data is already published"
    ),
    url: str | None = UrlOpt,
) -> None:
    """Print a spec's content signature, computed locally — no upload, no recompile.

    NOTE the exit code with `--lookup` is the **inverse** of `find-by-hash`'s. That one asks "is this
    artifact published?" and fails when it is not. This one is a pre-publish dedup gate, so a match
    is the failure: exit 1 means the registry already has this data under some name. Exit 2 means there
    is no signature to look up: the spec cannot be read.
    """
    with _client(url, None) as c:
        try:
            sig = c.content_signature(spec_dir)
        except ValueError as exc:  # since format 0.15 an unreadable module_spec.yaml too, never a hash without it
            typer.secho(f"✗ no signature: {exc}", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=2) from exc
        typer.echo(sig)
        if not lookup:
            return
        matches = c.lookup_by_signature(sig)
    if not matches:
        typer.secho("✓ not published — free to publish", fg=typer.colors.GREEN)
        return
    where = ", ".join(f"{v.namespace}/{v.name}@{v.version}" for v in matches)
    typer.secho(f"✗ identical data already published as: {where}", fg=typer.colors.RED)
    raise typer.Exit(code=1)
