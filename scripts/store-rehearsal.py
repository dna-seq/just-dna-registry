#!/usr/bin/env python3
"""Rehearse a registry on a real HuggingFace store, and read every result back with no registry (D9, roadmap item 7).

    python scripts/store-rehearsal.py --store ORG/REPO --env-file PATH/.env [--port 8399]

Starts a registry of its own, in test mode, in a temporary folder: it publishes made-up modules on disk, moves them to the
store with `fill-store`, restarts on the store, and publishes, amends, yanks, renames and reverts there. After each step
the API and `RegistryClient("hf://datasets/ORG/REPO")` are asked the same questions and must agree. Prints a line per step
with how long the store took to show it, and exits 1 on the first disagreement.

It writes only to the repo named, which it creates, public, if there is none, and says on its page that it is a test. A
repo with a page that does not say so is refused, so a real store cannot be named by mistake. Nothing is deleted: the
modules of an earlier run stay under names of their own. `--env-file` is read for `HF_TOKEN` alone, and never printed.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values
from huggingface_hub import HfApi
from huggingface_hub.errors import EntryNotFoundError, RepositoryNotFoundError

from just_dna_registry.client import RegistryClient
from just_dna_registry.db.repository import Repository
from just_dna_registry.db.schema import connect, init_db
from just_dna_registry.store import HUB, STORE_SCHEME

PAGE_MARK = "registry store rehearsal"
PAGE = f"""# A test, not data ({PAGE_MARK})

Made-up modules, written by `scripts/store-rehearsal.py` of just-dna-registry to try its HuggingFace storage. Nothing here
describes a real variant's effect. Do not use it.
"""
SHOW_SECONDS = 120.0
KEY = "mk_live_rehearsal"
SPEC = """schema_version: "1.0"
module:
  name: {name}
  title: Made-up {name}
  description: A made-up module of a storage rehearsal
  report_title: Made-up
genome_build: GRCh38
"""
VARIANTS = """rsid,chrom,start,ref,alts,genotype,weight,state,conclusion,gene,category
rs4244285,10,94781859,G,A,A/G,{weight},risk,made up,CYP2C19,made_up
"""
STUDIES = "rsid,pmid,population,p_value,conclusion,study_design\nrs4244285,29165669,none,0.05,made up,none\n"
COUNTERS = ("downloads", "stars", "views", "review_count", "avg_rating", "logo_url", "manifest_url")


class Box:
    """The rehearsal's own registry: its folder, its settings, and its server while one runs."""

    def __init__(self, root: Path, store: str, token: str, port: int) -> None:
        self.root, self.store, self.port = root, store, port
        self.url = f"http://127.0.0.1:{port}"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("REGISTRY_")} | {
            "REGISTRY_MODE": "test", "REGISTRY_DB_PATH": str(root / "registry.db"), "REGISTRY_STORAGE_BACKEND": "local",
            "REGISTRY_LOCAL_STORAGE_DIR": str(root / "artifacts"), "REGISTRY_ENRICH_ENABLED": "false", "HF_TOKEN": token,
        }
        self.server: subprocess.Popen[bytes] | None = None

    def _argv(self, *args: str) -> list[str]:
        return [sys.executable, "-c", "from just_dna_registry.cli import app; app()", *args]

    def command(self, *args: str) -> str:
        done = subprocess.run(self._argv(*args), cwd=self.root, env=self.env, capture_output=True, text=True, timeout=600)
        if done.returncode:
            raise SystemExit(f"registry {' '.join(args)} exited {done.returncode}:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
        return done.stdout

    def start(self) -> None:
        log = (self.root / "server.log").open("ab")
        self.server = subprocess.Popen(self._argv("serve", "--port", str(self.port)), cwd=self.root, env=self.env,
                                       stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            if self.server.poll() is not None:
                break
            try:
                if httpx.get(f"{self.url}/health", timeout=2).status_code == 200:
                    return
            except httpx.TransportError:
                time.sleep(0.5)
        raise SystemExit("the server did not start:\n" + (self.root / "server.log").read_text()[-3000:])

    def stop(self) -> None:
        if self.server is not None:
            self.server.terminate()
            self.server.wait(60)
            self.server = None

    def client(self) -> RegistryClient:
        return RegistryClient(self.url, token=KEY)


def _plain(entry: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in entry.items() if k not in COUNTERS}


def _said(client: RegistryClient) -> dict[str, Any]:
    """What a reader is told: every card, every version, every manifest."""
    cards = client.list_modules(per_page=100)["items"]
    said: dict[str, Any] = {}
    for card in cards:
        namespace, name = card["namespace"], card["name"]
        versions = client.versions(namespace, name, per_page=100)["items"]
        said[f"{namespace}/{name}"] = {
            "card": _plain(card), "versions": [_plain(v) for v in versions],
            "manifests": {v["version"]: client.manifest(namespace, name, v["version"]).model_dump(mode="json") for v in versions},
        }
    return said


def _differences(a: Any, b: Any, at: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(a.keys() | b.keys()) for d in _differences(a.get(k), b.get(k), f"{at}/{k}")]
    return [] if a == b else [f"{at}: the API says {str(a)[:120]!r}, the store {str(b)[:120]!r}"]


def check(box: Box, step: str) -> None:
    """The store says what the API says, in full, and gives the files; then each version's pinned commit holds it."""
    began = time.monotonic()
    with box.client() as api:
        wanted = _said(api)
    found: list[str] = ["nothing read"]
    while found and time.monotonic() - began < SHOW_SECONDS:
        with RegistryClient(f"{STORE_SCHEME}{box.store}") as reader:  # a new one each time: a reader keeps its index
            found = _differences(wanted, _said(reader))
        if found:
            time.sleep(2)
    shown = time.monotonic() - began
    if found:
        raise SystemExit(f"✗ {step}: after {shown:.0f} s the store still differs:\n  " + "\n  ".join(found[:20]))
    with RegistryClient(f"{STORE_SCHEME}{box.store}") as reader, tempfile.TemporaryDirectory() as into:
        for module, said in wanted.items():
            namespace, name = module.split("/")
            for version in said["manifests"]:
                reader.download(namespace, name, version, Path(into) / namespace / name / version, include_inputs=True)
    index = httpx.get(f"{HUB}/datasets/{box.store}/resolve/main/index.json", follow_redirects=True).json()
    pinned = 0
    for module in index["modules"]:
        for version in module["versions"]:
            folder = f"data/{module['namespace']}/{module['name']}/{version['version']}"
            at = httpx.get(f"{HUB}/datasets/{box.store}/resolve/{version['commit']}/{folder}/manifest.json", follow_redirects=True)
            if at.status_code != 200 or at.json()["artifact"]["digest"] != version["artifact_digest"]:
                raise SystemExit(f"✗ {step}: {folder} is not at its commit {version['commit']} (HTTP {at.status_code})")
            pinned += 1
    print(f"✓ {step}: shown after {shown:.0f} s; {len(wanted)} modules, {pinned} versions downloaded, verified and pinned", flush=True)


def _page(store: str, token: str) -> None:
    api = HfApi(token=token)
    try:
        page = Path(api.hf_hub_download(store, "README.md", repo_type="dataset", local_dir=tempfile.mkdtemp())).read_text()
        if PAGE_MARK not in page:
            raise SystemExit(f"{store} has a page that does not say it is a rehearsal's: not touched")
        return
    except RepositoryNotFoundError:
        api.create_repo(store, repo_type="dataset", private=False)
    except EntryNotFoundError:
        if any(f != ".gitattributes" for f in api.list_repo_files(store, repo_type="dataset")):
            raise SystemExit(f"{store} holds files and no page saying it is a rehearsal's: not touched") from None
    api.upload_file(path_or_fileobj=PAGE.encode(), path_in_repo="README.md", repo_id=store, repo_type="dataset",
                    commit_message="a test, not data")


def rehearse(box: Box, space: str) -> None:
    conn = connect(Path(box.env["REGISTRY_DB_PATH"]))
    init_db(conn)
    repo = Repository(conn)
    account = repo.create_account("test-rehearsal")
    repo.add_namespace(space, account)
    repo.add_api_key(KEY, account)
    conn.close()

    def publish(name: str, version: str, weight: float) -> None:
        folder = box.root / "specs" / name / version
        folder.mkdir(parents=True)
        (folder / "module_spec.yaml").write_text(SPEC.format(name=name))
        (folder / "variants.csv").write_text(VARIANTS.format(weight=weight))
        (folder / "studies.csv").write_text(STUDIES)
        (folder / "README.md").write_text(f"# {name} {version}\n\nMade up.\n")
        with box.client() as api:
            api.publish(space, name, version, folder)

    def ask(what: Callable[[RegistryClient], Any]) -> None:
        with box.client() as api:
            what(api)

    box.start()
    publish("test_alpha", "1.0.0", -0.8)
    publish("test_alpha", "1.1.0", -0.7)
    publish("test_beta", "1.0.0", 0.3)
    box.stop()
    print(box.command("fill-store", "--store", box.store, "--apply").strip(), flush=True)
    again = box.command("fill-store", "--store", box.store, "--apply")
    if " 0 to send" not in again or "already says this" not in again:
        raise SystemExit(f"✗ a second fill-store found something to do:\n{again}")
    print("✓ a second fill-store sends nothing", flush=True)

    box.env |= {"REGISTRY_STORAGE_BACKEND": "hf", "REGISTRY_HF_REPO_ID": box.store}
    box.start()
    check(box, "moved from disk")
    publish("test_gamma", "1.0.0", 0.9)
    check(box, "published on the store")
    publish("test_alpha", "1.2.0", -0.6)
    check(box, "a new version")
    ask(lambda api: api.amend_readme(space, "test_alpha", "1.2.0", "# amended\n"))
    check(box, "a readme amended")
    ask(lambda api: api.yank(space, "test_alpha", "1.2.0"))
    check(box, "yanked")
    ask(lambda api: api.unyank(space, "test_alpha", "1.2.0"))
    check(box, "un-yanked")
    ask(lambda api: api.rename_namespace(space, f"{space}-new", dry_run=False))
    check(box, "the namespace renamed")
    done = box.command("--mode", "test", "remove-version", f"{space}-new", "test_alpha", "1.0.0", "--yes")
    check(box, "a version removed by a registry run")
    run = re.search(r"\d{8}T\d{6}\.\d+Z-remove-version", done) or re.search(
        r"\d{8}T\d{6}\.\d+Z-remove-version", box.command("list-runs"))
    if run is None:
        raise SystemExit(f"✗ no run to revert:\n{done}")
    # Forced: the reads of the check above moved the view counters, which a revert rightly calls a change made since.
    box.command("revert-run", run.group(), "--yes", "--force")
    check(box, "that run reverted")
    health = httpx.get(f"{box.url}/health").json()
    print(f"health: storage {health['storage']}, index {health['index']}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--store", required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8399)
    asked = parser.parse_args()
    values = dotenv_values(asked.env_file)
    token = values.get("REGISTRY_HF_TOKEN") or values.get("HF_TOKEN")
    if not token:
        print(f"{asked.env_file} names no HF_TOKEN", file=sys.stderr)
        return 2
    _page(asked.store, token)
    root = Path(tempfile.mkdtemp(prefix="store-rehearsal-"))
    print(f"the rehearsal's registry: {root}", flush=True)
    box = Box(root, asked.store, token, asked.port)
    try:
        rehearse(box, f"test-rehearsal-{time.strftime('%m%d%H%M', time.gmtime())}")
    finally:
        box.stop()
    print("rehearsed: the store said what the registry said after every step")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
