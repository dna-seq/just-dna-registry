"""Every door that creates a namespace or a handle asks the `test-` rule on production (0.46, S51).

Through 0.45 the personal claim, the renames and `issue-key -n` asked it, and the organisation's claim, `POST /orgs`,
`/auth/register` and the CLI's two handle doors did not. The census below reads the callers off the source, so a new
door fails here until it is in `DOORS` or `CLI_DOORS` with a request that is refused.
"""

import ast
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sdk_transport import sdk_transport
from typer.testing import CliRunner

import just_dna_registry
from just_dna_registry import cli, client_cli
from just_dna_registry.api.app import create_app
from just_dna_registry.client import RegistryClient, RegistryError
from just_dna_registry.config import Settings
from just_dna_registry.installid import generate_install_id

_DIFF = 8
_AUTH = {"Authorization": "Bearer mk_live_testkey"}
_SRC = Path(just_dna_registry.__file__).parent
#: What puts a name into the catalog: the repository's writers, and the two services that rename.
_WRITERS = {
    "create_account", "create_account_with_install_id", "add_namespace", "rename_account", "rename_namespace",
}


def _client(tmp_path: Path, mode: str) -> TestClient:
    client = TestClient(create_app(Settings(
        mode=mode, db_path=tmp_path / "registry.db", local_storage_dir=tmp_path / "artifacts",
        install_id_difficulty=_DIFF,
    )))
    repo = client.app.state.repo
    account = repo.create_account("alice")
    repo.set_site_admin(account, True)
    repo.add_namespace("alice-mods", account)
    repo.add_api_key("mk_live_testkey", account)
    org = repo.create_account("acme")
    repo.set_account_type(org, "org")
    repo.add_org_member(org, account, "owner")
    return client


#: (file, function) → (path, the body that asks for a `test-` name, what the override answers).
DOORS: dict[tuple[str, str], tuple[str, Callable[[], dict], int]] = {
    ("namespaces.py", "claim"): ("/namespaces", lambda: {"namespace": "test-door"}, 201),
    ("namespaces.py", "rename"): (
        "/namespaces/alice-mods/rename", lambda: {"name": "test-door", "dry_run": False}, 200,
    ),
    ("orgs.py", "create_org"): ("/orgs", lambda: {"name": "test-door"}, 201),
    ("orgs.py", "create_org_namespace"): ("/orgs/acme/namespaces", lambda: {"namespace": "test-door"}, 201),
    ("auth.py", "register"): (
        "/auth/register", lambda: {"account": "test-door", "install_id": generate_install_id(_DIFF)}, 201,
    ),
    ("auth.py", "rename"): ("/auth/rename", lambda: {"name": "test-door"}, 200),
    ("admin.py", "rename"): (
        "/admin/accounts/acme/rename", lambda: {"name": "test-door", "apply": True}, 200,
    ),
}
#: The ops CLI's own doors. Its two rename commands pass through the services the routes use.
CLI_DOORS: dict[str, list[str]] = {
    "issue_key": ["issue-key", "test-door"],
    "create_org": ["create-org", "test-door"],
}
_CLI_RENAMES = {"rename_account_command", "rename_namespace_command"}


def _callers(path: Path) -> set[str]:
    found = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            called = {
                c.func.attr if isinstance(c.func, ast.Attribute) else getattr(c.func, "id", None)
                for c in ast.walk(node) if isinstance(c, ast.Call)
            }
            if called & _WRITERS:
                found.add(node.name)
    return found


def test_the_doors_listed_here_are_the_doors_the_source_has() -> None:
    routes = {(p.name, name) for p in (_SRC / "api" / "routers").glob("*.py") for name in _callers(p)}
    assert routes == set(DOORS)
    assert _callers(_SRC / "cli.py") - _CLI_RENAMES == set(CLI_DOORS)


def _holds(client: TestClient, name: str) -> bool:
    repo = client.app.state.repo
    return repo.handle_taken(name) is not None or repo.namespace_owner(name) is not None


@pytest.mark.parametrize("door", DOORS, ids=lambda d: f"{d[0]}:{d[1]}")
def test_production_refuses_a_test_name_at_every_door_and_the_override_says_so(
    tmp_path: Path, door: tuple[str, str]
) -> None:
    path, body, accepted = DOORS[door]
    prod = _client(tmp_path / "p", "prod")
    refused = prod.post(f"/api/v1{path}", json=body(), headers=_AUTH)
    assert refused.status_code == 422, refused.text
    assert refused.json()["detail"]["error"] == "test_data_on_prod"
    assert "allow_test_data=true" in " ".join(refused.json()["detail"]["errors"])
    assert not _holds(prod, "test-door")

    meant = prod.post(f"/api/v1{path}", json={**body(), "allow_test_data": True}, headers=_AUTH)
    assert meant.status_code == accepted, meant.text
    assert any("purge-test-data" in w for w in meant.json()["warnings"])
    assert _holds(prod, "test-door")

    polygon = _client(tmp_path / "t", "test")
    plain = polygon.post(f"/api/v1{path}", json=body(), headers=_AUTH)
    assert plain.status_code == accepted, plain.text
    # Nothing is refused there. A rename moves what already exists under the purge's prefix, so it says so (S52).
    warned = ["purge-test-data" in w and "allow_test_data" not in w for w in plain.json()["warnings"]]
    assert warned == ([True] if door[1] == "rename" else [])


def test_an_admitted_test_handle_still_gets_a_fresh_key(tmp_path: Path) -> None:
    """The rule is about a name arriving. Refusing the second key would lock the account's owner out."""
    prod = _client(tmp_path, "prod")
    body = {"account": "test-kept", "install_id": generate_install_id(_DIFF)}
    first = prod.post("/api/v1/auth/register", json={**body, "allow_test_data": True})
    again = prod.post("/api/v1/auth/register", json=body)
    assert (first.status_code, again.status_code) == (201, 201)
    assert again.json()["account"] == "test-kept" and again.json()["warnings"] == []
    assert again.json()["token"] != first.json()["token"]


@pytest.mark.parametrize("command", CLI_DOORS.values(), ids=lambda c: c[0])
def test_the_ops_cli_asks_it_for_a_new_handle_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: list[str]
) -> None:
    prod = _client(tmp_path, "prod")
    settings = prod.app.state.settings
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    runner = CliRunner()
    refused = runner.invoke(cli.app, command)
    assert refused.exit_code != 0 and "--allow-test-data" in refused.output
    assert not _holds(prod, "test-door")
    meant = runner.invoke(cli.app, [*command, "--allow-test-data"])
    assert meant.exit_code == 0, meant.output
    assert _holds(prod, "test-door")
    if command[0] == "issue-key":  # another key for an account that is here already
        assert runner.invoke(cli.app, command).exit_code == 0


def test_the_client_and_its_command_line_carry_the_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prod = _client(tmp_path, "prod")

    def sdk() -> RegistryClient:
        return RegistryClient("http://testserver", token="mk_live_testkey", transport=sdk_transport(prod))

    calls = {
        "create_org": lambda c, **k: c.create_org("test-org", **k),
        "create_org_namespace": lambda c, **k: c.create_org_namespace("acme", "test-team", **k),
        "register": lambda c, **k: c.register(generate_install_id(_DIFF), "test-person", **k),
    }
    with sdk() as client:
        for name, call in calls.items():
            with pytest.raises(RegistryError) as refused:
                call(client)
            assert "test_data_on_prod" in json.dumps(refused.value.detail), name
            assert call(client, allow_test_data=True)["warnings"], name

    monkeypatch.setattr(client_cli, "_client", lambda *_a, **_k: sdk())
    runner = CliRunner()
    for command in (
        ["claim-namespace", "test-solo"],
        ["register", "test-other", "--install-id", generate_install_id(_DIFF)],
    ):
        refused = runner.invoke(client_cli.app, command)
        assert refused.exit_code != 0, refused.output
        meant = runner.invoke(client_cli.app, [*command, "--allow-test-data"])
        assert meant.exit_code == 0 and "purge-test-data" in meant.output, meant.output
