"""
HTTP client for the registry API — powers the `registry-client` CLI and live integration
tests. Depends only on `httpx` + the `just-dna-format` contract (for verify-then-install).
"""

import io
import logging
import tarfile
import time
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from just_dna_format.integrity import IntegrityError, sha256_bytes, verify_manifest
from just_dna_format.manifest import ModuleManifest, write_manifest

from just_dna_registry.errors import RegistryError, VersionMismatchError
from just_dna_registry.models.api import (
    CacheStatusReport,
    CheckReport,
    CitationHintReport,
    EqtlHintReport,
    GeneHintReport,
    ImportedManifest,
    LitvarGeneHintReport,
    OldAssemblyHintReport,
    PublishedManifest,
    TraitHintReport,
    UpgradeStatusReport,
    ValidationReport,
    VariantHintBatchResponse,
    VariantHintReport,
    VersionRef,
)
from just_dna_registry.specfiles import DERIVED_DIR, DERIVED_FILES, SPEC_YAML, plan_layout
from just_dna_registry.store import (
    CONNECT_SECONDS,
    HUB,
    STORE_SCHEME,
    FallbackTransport,
    StoreTransport,
    store_repo,
)
from just_dna_registry.version import VersionInfo, compatibility_error

API_PREFIX: str = "/api/v1"

#: Dropped into `DERIVED_DIR` by `download(layout="split")`, because a folder that appears in a
#: download and nowhere in the docs is a folder somebody deletes.
#:
#: Deliberately **not** named `README.md`: `plan_layout` hoists a recognized spec file out of any
#: subdirectory, so a readme written here would be lifted to the root on the next upload and would
#: either overwrite the module's own prose or collide with it.
_DERIVED_NOTE_FILE: str = "WHERE-THIS-CAME-FROM.md"
_DERIVED_NOTE: str = f"""\
# {DERIVED_DIR}/

The tables in here were written by `just-dna-enricher`, not by the module's author: rsID→coordinate
resolution, gnomAD frequencies, gene metrics, citations, and the source records merged in beside
whatever the author declared. The authored spec is the flat set beside this folder.

The split is this registry's presentation of the module and nothing else depends on it. The manifest
names every one of these files at the spec root, which is also where `just-dna-compiler` reads them,
so a re-upload is flattened back automatically and `content_signature` is unaffected either way.
"""

_log = logging.getLogger("registry.client")

# Spec inputs a publisher uploads; compiled outputs are produced server-side, never uploaded.
# `WHERE-THIS-CAME-FROM.md` is this client's own note to a reader, written by `download(layout=
# "split")` — uploading it back would publish our explanation as if the author had written it.
# `published.json` is just-module-creator's receipt of the last publish, kept beside the spec (S41):
# a record of a publish, never an input to one. This is a deny-list on purpose: an allow-list here
# would be this install's copy of the spec roster, and a newer server reading a table an older
# client left out would compile a different module than the author has. What is stored is decided
# on the server (`services/publish.kept_spec_names`).
_SKIP_UPLOAD_SUFFIXES: frozenset[str] = frozenset({".parquet"})
_SKIP_UPLOAD_NAMES: frozenset[str] = frozenset({"manifest.json", "WHERE-THIS-CAME-FROM.md", "published.json"})


_ARCHIVE_SUFFIXES: tuple[str, ...] = (".tar.gz", ".tgz", ".zip")


def is_archive(path: Path) -> bool:
    """Whether `path` names a spec archive rather than a spec directory."""
    name = Path(path).name.lower()
    return any(name.endswith(suffix) for suffix in _ARCHIVE_SUFFIXES)


def pack_spec(spec_dir: Path) -> bytes:
    """Tar+gzip a spec directory into the archive form the upload routes accept.

    For a spec whose raw parts exceed the server's transfer bound this is the only way through: the
    ClinVar panels are 34–180 MiB authored and 1.8–10.2 MB compressed. Deterministic (no mtimes,
    no owners) so the same spec packs to the same bytes.
    """
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.PAX_FORMAT) as tar:
        for rel, data in gather_spec_files(spec_dir):
            info = tarfile.TarInfo(rel)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def spec_upload(spec_dir: Path, *, pack: bool) -> list[tuple[str, tuple[str, bytes, str]]]:
    """Build the multipart payload for a spec: loose `files` parts, or one `archive` part.

    One place decides the wire form, so `validate`, `check` and any future pre-flight cannot
    disagree about it.
    """
    spec_dir = Path(spec_dir)
    if is_archive(spec_dir):
        return [("archive", (spec_dir.name, spec_dir.read_bytes(), "application/gzip"))]
    if pack:
        return [("archive", ("spec.tar.gz", pack_spec(spec_dir), "application/gzip"))]
    return [
        ("files", (rel, data, "application/octet-stream"))
        for rel, data in gather_spec_files(spec_dir)
    ]


def sent_input_hashes(spec_dir: Path) -> dict[str, str]:
    """`sha256` of every file an upload of `spec_dir` carries, under the name the server records it
    by: a subfoldered or legacy-named file is mapped through `specfiles.plan_layout`, the same plan
    the server applies. A directory is read as `gather_spec_files` sends it; an archive by its
    members. What `publish()` compares a landed version's `manifest.inputs` against when the
    response was lost."""
    spec_dir = Path(spec_dir)
    if not is_archive(spec_dir):
        files = gather_spec_files(spec_dir)
    elif zipfile.is_zipfile(spec_dir):
        with zipfile.ZipFile(spec_dir) as zf:
            files = [(i.filename, zf.read(i)) for i in zf.infolist() if not i.is_dir()]
    else:
        with tarfile.open(spec_dir, mode="r:*") as tar:
            files = [
                (m.name, tar.extractfile(m).read())  # type: ignore[union-attr]
                for m in tar.getmembers() if m.isfile()
            ]
    renames = plan_layout([name for name, _ in files]).renames
    return {renames.get(name, name): sha256_bytes(data) for name, data in files}


#: Transport failures that mean the request never fully left: nothing can have landed, so there is
#: nothing to recover and `publish()` re-raises at once rather than waiting out its deadline.
_NOTHING_SENT: tuple[type[Exception], ...] = (
    httpx.ConnectError, httpx.ConnectTimeout, httpx.WriteError, httpx.WriteTimeout,
)


def gather_spec_files(spec_dir: Path) -> list[tuple[str, bytes]]:
    """Collect uploadable spec files (yaml/csv/md/logo + any logs), as (relative-name, bytes).

    Excludes compiled parquets and manifest.json (the server recompiles), this client's own
    `WHERE-THIS-CAME-FROM.md` and a publish receipt (`published.json`). Preserves the `logs/`
    subtree so per-role logs keep their paths. Any other file is sent: the server compiles beside it
    and stores only what a rebuild or the manifest names.
    """
    spec_dir = Path(spec_dir)
    out: list[tuple[str, bytes]] = []
    for path in sorted(spec_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix in _SKIP_UPLOAD_SUFFIXES or path.name in _SKIP_UPLOAD_NAMES:
            continue
        out.append((path.relative_to(spec_dir).as_posix(), path.read_bytes()))
    return out


def split_derived(module_dir: Path) -> list[str]:
    """Move a downloaded module's machine-written tables into `DERIVED_DIR`. Returns what moved.

    Presentation only, and it runs **after** `verify_manifest`: the manifest names these files at the
    root, so a tree split before verification is a tree that fails to verify. Re-uploading the split
    tree is safe in the other direction — the server flattens it back, and none of these files is in
    `SIGNATURE_INPUTS`, so the module's content identity does not move either way.

    What lands here is `DERIVED_FILES`, and a downloader does receive them: `manifest.derived`
    attests each one, so `download(include_inputs=True)` fetches them and `check_derived=True`
    re-hashes them before this runs. Through 0.16 none of that was true — the manifest had no field
    for these tables — and the paragraph saying so outlived its own fix by a release (upstream `S26`,
    answered by RM49 in format 0.6; ours is `S13`). The folder is still created only when something
    actually lands in it: `file_entries` skips what is absent, so a module carrying no sidecars gets
    no `derived/` rather than an empty one.

    Names are matched at the root because everything this registry publishes was flattened there by
    `normalize_spec` before the compile. Upstream a `FileEntry.name` may carry `derived/…` for a tree
    compiled elsewhere; such a module downloads straight into the folder and this is a no-op, which
    is the right answer and not a gap.
    """
    module_dir = Path(module_dir)
    derived_dir = module_dir / DERIVED_DIR
    moved: list[str] = []
    for name in DERIVED_FILES:
        source = module_dir / name
        if not source.is_file():
            continue
        derived_dir.mkdir(exist_ok=True)
        source.replace(derived_dir / name)
        moved.append(name)
    if moved:
        (derived_dir / _DERIVED_NOTE_FILE).write_text(_DERIVED_NOTE, encoding="utf-8")
    return moved


class _Http(httpx.Client):
    """`httpx.Client` that leaves an unset query parameter out rather than sending it empty.

    httpx encodes a `None` query value as `key=`, so `hint_variant(rsid=…)` sent `start=` and the
    route's `int | None` refused it with `422 int_parsing` (S39). Dropping `None` here, below every
    method, keeps a method written later from bringing it back by building its `params` the obvious
    way. A list of pairs is filtered the same way; any other shape passes through untouched.
    """

    def request(self, method: str, url: httpx.URL | str, *, params: Any = None, **kwargs: Any) -> httpx.Response:
        if isinstance(params, Mapping):
            params = {k: v for k, v in params.items() if v is not None}
        elif isinstance(params, list):
            params = [(k, v) for k, v in params if v is not None]
        return super().request(method, url, params=params, **kwargs)


class ModeMismatchError(RegistryError):
    """The server is not the deployment the caller said they were aiming at.

    Raised before the first request that could spend anything, because this is the one mistake the
    service cannot undo: a publish that lands on production burns a version number and claims the
    data's `content_hash` globally, and `yank` releases neither. The delete verb that would repair it
    exists only on the polygon — which is the same fact from the other side.
    """

    def __init__(self, *, expected: str, actual: str | None, base_url: str) -> None:
        seen = actual or "nothing (a server older than 0.13 does not report its mode)"
        super().__init__(
            409,
            f"{base_url} reports mode {seen}, but this client was told to expect {expected!r}. "
            f"Refusing before anything is spent.",
        )
        self.expected = expected
        self.actual = actual


class RegistryClient:
    """Thin sync client over the registry REST API, or over a registry's store with no registry running (0.41).

    `RegistryClient("hf://datasets/org/repo")` reads the store: listings, versions, manifests and downloads, with the
    same return types and checks. Anything else raises `StoreCannotAnswer`, and a counter comes back `None`.

    `RegistryClient(url, store="org/repo")` asks the registry, and answers a read from the store when the registry does
    not. It logs a warning when it does, and `answered_by_store` counts them. Nothing is written on that footing.
    """

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        timeout: float = 600.0,  # publishes recompile server-side; large modules take minutes
        transport: httpx.BaseTransport | None = None,
        check_version: bool = True,
        expect_mode: str | None = None,
        store: str | StoreTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        api = self.base_url + API_PREFIX
        self._fallback: FallbackTransport | None = None
        waits: float | httpx.Timeout = timeout
        if self.base_url.startswith(STORE_SCHEME):
            if store is not None:
                raise ValueError(f"{self.base_url} is a store already: it falls back to no other")
            # A name for the requests to carry; `StoreTransport` reads the path and asks the hub itself.
            api = f"{HUB}/datasets/{store_repo(self.base_url)}{API_PREFIX}"
            transport = StoreTransport(
                self.base_url, transport=transport, check_version=check_version, timeout=timeout
            )
            token = None
        elif store is not None:
            if isinstance(store, str):
                store = StoreTransport(store, check_version=check_version, timeout=timeout)
            self._fallback = FallbackTransport(api, transport, store)
            transport = self._fallback
            waits = httpx.Timeout(timeout, connect=min(CONNECT_SECONDS, timeout))
        self.local_version = VersionInfo.local()
        headers = {
            # Advertise the client's versions so the server can log/guard the exchange too.
            "X-Registry-Client-Version": self.local_version.registry,
            "X-Format-Version": self.local_version.format or "",
            "X-API-Version": self.local_version.api,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        # `transport` lets tests drive the ASGI app in-process (httpx.ASGITransport).
        self._http = _Http(
            base_url=api,
            headers=headers,
            timeout=waits,
            transport=transport,
        )
        self._check_version = check_version
        self._compat_checked = False  # guard runs once per client, lazily
        # `prod` | `test` | None. Asserted lazily beside the version guard rather than in `__init__`,
        # so constructing a client still costs no request — and checked against what the *server*
        # says, never against the hostname, which is the second source of truth this exists to avoid.
        #
        # It therefore fires on the same calls `assert_compatible` already guards: publish, import,
        # download, validate, check, is_published. That is the set that exchanges artifacts or spends
        # a version number, which is the set worth refusing. Cheap reads (`whoami`, listings) are not
        # guarded and do not need to be — landing one on the wrong instance costs nothing and undoes
        # itself. Call `assert_compatible()` directly to settle the question up front.
        self._expect_mode = expect_mode

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "RegistryClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def answered_by_store(self) -> int:
        """How many of this client's reads its `store` answered because the registry did not. `0` without one."""
        return self._fallback.answered if self._fallback is not None else 0

    # ── Version guard ───────────────────────────────────────────────────────────

    def server_version(self) -> VersionInfo | None:
        """The server's advertised versions, or None if it's too old to report them (pre-0.7.1:
        `GET /version` 404s). Never raises for a plain missing endpoint."""
        resp = self._http.get("/version")
        if resp.status_code == 404:
            return None
        return VersionInfo.model_validate(self._json(resp))

    def assert_compatible(self) -> None:
        """Fail fast if the server is not one this client should be talking to. Runs once per client.

        Two guards over one `/version` fetch. The contract check is a no-op when
        `check_version=False`, and a server too old to report its version cannot be checked, so it
        only warns. The **mode** check runs whenever `expect_mode` was given, independently of
        `check_version` — the two answer different questions, and someone who turned off the version
        guard has not thereby consented to publishing on an unidentified instance.

        An unreported mode is a failure rather than a pass: a caller who asked for the deployment to
        be verified is worse off believing it was than knowing it could not be. That direction is
        also the cheap one, since the remedy is upgrading the server, while the other direction's
        failure mode is an irreversible publish.
        """
        if self._compat_checked or (not self._check_version and self._expect_mode is None):
            return
        server = self.server_version()
        if self._expect_mode is not None and (server is None or server.mode != self._expect_mode):
            raise ModeMismatchError(
                expected=self._expect_mode,
                actual=server.mode if server else None,
                base_url=self.base_url,
            )
        if not self._check_version:
            self._compat_checked = self._fallback is None or not self._fallback.on_store
            return
        if server is None:
            _log.warning(
                "server does not report its version (pre-0.7.1); skipping the compatibility guard"
            )
            self._compat_checked = True
            return
        message = compatibility_error(server, self.local_version)
        if message is not None:
            raise VersionMismatchError(message, server=server, client=self.local_version)
        # Only a clean pass is cached, so a mismatch re-raises on retry, and only the registry's own: what its store
        # said is not what the registry will say when it is back.
        self._compat_checked = self._fallback is None or not self._fallback.on_store

    def _json(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise RegistryError(resp.status_code, detail, headers=resp.headers)
        return resp.json()

    def _raise_for_status(self, resp: httpx.Response) -> None:
        """`_json`'s error handling for a route that returns no body.

        A `204` has nothing to parse, so calling `_json` on one would raise on the *success* path. Shares
        the error extraction rather than duplicating it, so a failure from a bodiless endpoint reads the
        same as any other (`RegistryError(status, detail)`).
        """
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise RegistryError(resp.status_code, detail, headers=resp.headers)

    # ── Reads ─────────────────────────────────────────────────────────────────

    def list_modules(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        gene: str | None = None,
        genome_build: str | None = None,
        species: int | None = None,
        owner: str | None = None,
        license: str | None = None,
        namespace: str | None = None,
        featured: bool | None = None,
        include_blacklisted: bool = False,
        has_gene_validity: bool | None = None,
        has_clinical_assertions: bool | None = None,
        has_gwas_effects: bool | None = None,
        has_frequencies: bool | None = None,
        weighting_declared: bool | None = None,
        has_heritability: bool | None = None,
        has_condition_facts: bool | None = None,
        has_ancestry_panel: bool | None = None,
        clin_sig: str | None = None,
        pgs_id: str | None = None,
        group: str | None = None,
        sort: str = "name",
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """A page of catalog cards: `{items, total, page, per_page}` (`per_page` max 100).

        Every filter is named rather than swept up from `**kwargs`, because the server ignores a
        query param it does not know: a misspelled facet used to come back as a *wider* result set
        that looks like a working search. `group` ∈ `all|featured|curated|popular|new|test`,
        `sort` ∈ `downloads|recent|name|stars|popular` — the server 422s on anything else.
        `None` filters are dropped rather than sent empty.

        The five fact-table filters (0.17) select on what a module's **current** version carries, and
        are tri-state: omitted is "do not filter", which is not `False`. `weighting_declared=False`
        is the useful negative — it finds modules that have not said what their `weight` column
        means, which is the population you must not aggregate across. `has_heritability`, `has_condition_facts` and
        `has_ancestry_panel` (0.46) join them for format 0.16's tables; an older server ignores all three.

        `clin_sig` (0.28) keeps modules whose current version has variants in that ClinVar tier,
        counted over `variants.csv` by a format-0.8 compile; a module compiled earlier was not counted
        and never matches. An unknown tier is `422 invalid_clin_sig`, naming the tiers.

        `species` (0.44) keeps modules about one organism, by NCBI taxon id. One whose organism cannot be said matches
        no taxon, human included. Each card's `species` says which it is and where that was read.
        """
        params: dict[str, Any] = {
            "q": q, "category": category, "gene": gene, "genome_build": genome_build,
            "species": species, "owner": owner, "license": license, "namespace": namespace, "featured": featured,
            "include_blacklisted": include_blacklisted, "group": group,
            "has_gene_validity": has_gene_validity,
            "has_clinical_assertions": has_clinical_assertions,
            "has_gwas_effects": has_gwas_effects,
            "has_frequencies": has_frequencies,
            "weighting_declared": weighting_declared,
            "has_heritability": has_heritability,
            "has_condition_facts": has_condition_facts,
            "has_ancestry_panel": has_ancestry_panel,
            "clin_sig": clin_sig,
            "pgs_id": pgs_id,
            "sort": sort, "page": page, "per_page": per_page,
        }
        clean = {k: v for k, v in params.items() if v is not None}
        return self._json(self._http.get("/modules", params=clean))

    def get_module(self, namespace: str, name: str) -> dict:
        return self._json(self._http.get(f"/modules/{namespace}/{name}"))

    def resolve_version(self, namespace: str, name: str, version: str) -> str:
        """Map the sentinel `"latest"` to the module's current latest (non-yanked) version; any other
        value passes through unchanged. Raises `RegistryError` if the module has no live version."""
        if version != "latest":
            return version
        latest = self.get_module(namespace, name).get("latest_version")
        if not latest:
            raise RegistryError(404, f"{namespace}/{name} has no published version")
        return latest

    def versions(self, namespace: str, name: str, *, page: int = 1, per_page: int = 20) -> dict:
        """A page of the module's versions: `{items, total, page, per_page}` (`per_page` max 100).
        The listing is paged server-side, so a module with a long history needs the second page."""
        return self._json(
            self._http.get(
                f"/modules/{namespace}/{name}/versions",
                params={"page": page, "per_page": per_page},
            )
        )

    def manifest(self, namespace: str, name: str, version: str) -> ModuleManifest:
        data = self._json(self._http.get(f"/modules/{namespace}/{name}/versions/{version}/manifest"))
        return ModuleManifest.model_validate(data)

    def logs(self, namespace: str, name: str, version: str) -> list[dict]:
        return self._json(
            self._http.get(f"/modules/{namespace}/{name}/versions/{version}/logs")
        )["items"]

    def lookup_by_digest(self, digest: str) -> list[dict]:
        return self._json(self._http.get("/modules/lookup", params={"digest": digest}))["matches"]

    def lookup_by_digests(self, digests: list[str]) -> dict[str, list[dict]]:
        """Batch digest lookup → `{digest: matches}`. Classify many local modules in one request."""
        results = self._json(self._http.post("/modules/lookup", json={"digests": digests}))["results"]
        return {r["digest"]: r["matches"] for r in results}

    # ── Onboarding (community self-service) ──────────────────────────────────

    def register(self, install_id: str, account: str, *, allow_test_data: bool = False) -> dict:
        """Register an install-id → `{token, account, namespaces, member_of, orgs}` (the last two since
        0.32, as on `whoami`). No auth (mints the token).

        `allow_test_data=True` registers a `test-` handle on a production instance, refused by default with
        `422 test_data_on_prod` since 0.46; `warnings` then says so, as on `claim_namespace`."""
        return self._json(
            self._http.post(
                "/auth/register",
                json={"install_id": install_id, "account": account, "allow_test_data": allow_test_data},
            )
        )

    def namespace_available(self, namespace: str) -> dict:
        return self._json(self._http.get(f"/namespaces/{namespace}"))

    def claim_namespace(self, namespace: str, *, allow_test_data: bool = False) -> dict:
        """Claim an available namespace for the token's account (bearer).

        `allow_test_data=True` claims a `test-`prefixed name on a production instance, which is
        refused by default with `422 test_data_on_prod`. The response then carries a `warnings`
        entry saying so — production is holding test-prefixed data, and `registry purge-test-data`
        selects on exactly that prefix.

        `namespace_available()` predicts this: its `requires_allow_test_data` is the machine-readable
        form of the same rule, so a caller can settle it before spending the claim.
        """
        return self._json(
            self._http.post(
                "/namespaces",
                json={"namespace": namespace, "allow_test_data": allow_test_data},
            )
        )

    def _fetch_file(self, namespace: str, name: str, version: str, rel: str) -> bytes:
        # A server whose store is a hub answers a redirect to it; httpx follows none by default, and drops the
        # `Authorization` header when it follows one to another host.
        resp = self._http.get(
            f"/modules/{namespace}/{name}/versions/{version}/files/{rel}", follow_redirects=True
        )
        if resp.status_code >= 400:
            raise RegistryError(resp.status_code, resp.text, headers=resp.headers)
        return resp.content

    def pubkey(self) -> str | None:
        """The server's Ed25519 public key (base64) for pinning, or None if it doesn't sign."""
        resp = self._http.get("/pubkey")
        if resp.status_code == 404:
            return None
        return self._json(resp)["public_key"]

    def download(
        self,
        namespace: str,
        name: str,
        version: str,
        dest: Path,
        *,
        include_logs: bool = True,
        include_inputs: bool = False,
        public_key: str | None = None,
        layout: str = "flat",
    ) -> ModuleManifest:
        """Download a version's artifact (+ logs/logo/provenance) into `dest` and verify it.

        `version` may be `"latest"`. When `public_key` (base64 raw, pinned out-of-band) is given, the
        manifest's Ed25519 signature over `artifact.digest` is enforced. Returns the verified manifest.

        `include_inputs=True` also fetches the **authored** spec — `module_spec.yaml`, `variants.csv`
        and the table CSVs — and hash-checks each against `manifest.inputs`. Off by default because
        an installer wants the parquets and nothing else; on, this is the difference between a
        downloaded artifact and a downloaded *module*, and it is what makes `layout` mean anything.

        **Since 0.17 it also fetches the machine-written sidecars**, which is what makes a downloaded
        module recompile where it lands. Through 0.16 it could not: `resolution.csv` and the fact
        tables are in neither `artifact.files` nor `manifest.inputs`, so nothing attested them and a
        client had no name to ask for — filed upstream as S26 and answered by format 0.6's
        `manifest.derived`. `verify_manifest(check_derived=True)` re-hashes them like everything else.

        `layout="split"` moves those tables into `derived/` afterwards, so a reader can tell the
        author's files from the enricher's. **Afterwards is the whole of the design:** the manifest
        attests the names as stored, so verification runs on the tree as attested and the split is
        applied to one already proven. Default `"flat"` — nothing existing changes.

        The readme travels too, and is re-hashed (`check_readme`). Before 0.6 it was prose the server
        served and no client could check; `manifest.readme` (S5) is what lets it come along as part
        of the module rather than as a page on a website."""
        if layout not in {"flat", "split"}:
            raise ValueError(f"layout must be 'flat' or 'split', got {layout!r}")
        self.assert_compatible()  # a format mismatch shows up as a digest failure — catch it first
        version = self.resolve_version(namespace, name, version)
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        listing = self._json(
            self._http.get(f"/modules/{namespace}/{name}/versions/{version}/download")
        )
        manifest = self.manifest(namespace, name, version)
        names = [f["name"] for f in listing["files"]]
        if include_logs:
            names += [e["name"] for e in self.logs(namespace, name, version)]
        if include_inputs:
            # `/download` lists `artifact.files` only, so the authored spec is reachable but never
            # arrives unasked. Taken off the manifest rather than a second listing endpoint: these
            # are the entries `check_inputs` verifies against, so one source decides both.
            names += [e.name for e in manifest.inputs]
            # And the derived half, on the same reasoning and from the same place. An authored spec
            # without `resolution.csv` does not recompile to the same artifact — the compiler never
            # fetches, so the coordinates have to arrive with it.
            names += [e.name for e in manifest.derived or []]
        if manifest.logo is not None:
            names.append(manifest.logo.name)
        if manifest.readme is not None:
            names.append(manifest.readme.name)
        if manifest.provenance is not None and manifest.provenance.file:
            names.append(manifest.provenance.file)
        for rel in names:
            if Path(rel).is_absolute() or ".." in Path(rel).parts:
                raise IntegrityError(f"{namespace}/{name}@{version}: the manifest names a file outside it: {rel}")
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(self._fetch_file(namespace, name, version, rel))
        write_manifest(manifest, dest / "manifest.json")
        verify_manifest(
            dest,
            manifest,
            check_logs=include_logs,
            check_inputs=include_inputs,
            check_derived=include_inputs and bool(manifest.derived),
            check_logo=manifest.logo is not None,
            check_readme=manifest.readme is not None,
            check_provenance=manifest.provenance is not None,
            public_key=public_key,
        )
        if layout == "split":
            split_derived(dest)
        return manifest

    # ── Pre-flight: predict a publish before spending one ──────────────────────

    def content_signature(self, spec_dir: Path) -> str:
        """The canonical content signature of a *local* spec. Computed here — no HTTP, no recompile.

        `just_dna_compiler.compiler.content_signature` reads the authored CSVs as parsed rows, with
        no Ensembl resolution and no parquet build, so a publisher can ask "is this already
        published?" before uploading anything. That is the whole point: the registry gates
        `409 duplicate_content` on this value, and until 0.11 a client had no way to compute it.

        Needs the compiler tier, which is not in the base install: `pip install
        just-dna-registry[compiler]` (the `server` extra includes it).
        """
        try:
            from just_dna_compiler.compiler import content_signature
        except ImportError as exc:
            # Chained deliberately: the missing name may be a *transitive* dependency of the
            # compiler rather than the compiler itself, and the hint above would then be misleading
            # on its own.
            raise RegistryError(
                0,
                "computing a content signature needs just-dna-compiler — install "
                "`just-dna-registry[compiler]`",
            ) from exc
        return content_signature(Path(spec_dir))

    def lookup_by_signature(self, signature: str) -> list[VersionRef]:
        """Published versions built from identical authored data, under any name.

        Unlike `lookup_by_digest`, this ignores the module name and the reference the module was
        compiled against — so it catches the rename/rebrand a digest cannot.
        """
        resp = self._http.get("/modules/lookup", params={"signature": signature})
        return [VersionRef.model_validate(m) for m in self._json(resp)["matches"]]

    def lookup_by_signatures(self, signatures: list[str]) -> dict[str, list[VersionRef]]:
        """Batch `lookup_by_signature` — classify a whole local corpus in one request."""
        resp = self._http.post("/modules/lookup", json={"signatures": signatures})
        return {
            r["signature"]: [VersionRef.model_validate(m) for m in r["matches"]]
            for r in self._json(resp)["results"]
        }

    def is_published(
        self, spec_dir: Path, *, namespace: str | None = None, name: str | None = None
    ) -> list[VersionRef]:
        """Where this spec's data is already published, under any name.

        The pre-publish dedup check, in one call. Calls `assert_compatible` first because the
        signature it sends was computed by *this* client's compiler, and a signature computed under a
        different format minor answers about a different algorithm.

        **Pass `namespace=`/`name=` when you are asking "may I publish *this module*", and then an
        empty list means free to publish.** Without them the answer is name-independent, and a hit
        may well be your own earlier version — publish allows a later version of the same module with
        unchanged data (a review pass), and refuses only a re-list under a different name. The
        unfiltered call is still the right one for classifying a local corpus; it is the wrong one
        for a verdict, and reading it as one is what the server-side `published_as` field did until
        0.16 (S10).
        """
        if (namespace is None) != (name is None):
            raise ValueError("pass both namespace and name, or neither — a half-named module "
                             "matches nothing and would silently answer the unfiltered question")
        self.assert_compatible()
        matches = self.lookup_by_signature(self.content_signature(spec_dir))
        if namespace is None:
            return matches
        return [m for m in matches if (m.namespace, m.name) != (namespace, name)]

    def validate(
        self, namespace: str, name: str, spec_dir: Path, *, strict: bool = True, pack: bool = False
    ) -> ValidationReport:
        """Validate a spec server-side without publishing it. Writes nothing.

        The module need not exist; `name` is the name you intend to publish under. A spec that would
        be rejected still returns normally, with `valid=False` and the reasons — findings are data,
        not exceptions.

        `spec_dir` may be a directory or a `.tar.gz`/`.zip` archive. `pack=True` compresses a
        directory client-side, which is what a spec larger than the server's transfer bound needs —
        the raw parts are refused `413` at that size while the archive sails through.

        `report.would_publish_module_level` is the one field to branch on when you want a verdict
        without paying for the network tier: the publish gates that do not scale with the variant
        count, composed server-side so a caller never reimplements them. It has no ceiling and costs
        no egress. It is **not** `would_publish` — `true` means nothing module-level blocks a
        publish, not that one would succeed, since only `check()` runs the tier that can still
        refuse on a reference mismatch or a withdrawn rsID.

        Since 0.16 the dedup half of that verdict quantifies over `report.published_elsewhere` — data
        published under a *different* `(namespace, name)` — rather than over `published_as`, which
        also lists earlier versions of this same module. Republishing your own unchanged data as a
        new version is legal, and the verdict used to say otherwise (S10).
        """
        self.assert_compatible()
        resp = self._http.post(
            f"/modules/{namespace}/{name}/validate",
            params={"strict": strict},
            files=spec_upload(spec_dir, pack=pack),
        )
        return ValidationReport.model_validate(self._json(resp))

    # ── Authoring hints: ask a registry that holds the snapshots ───────────────

    def hint_variant(
        self,
        *,
        rsid: str | None = None,
        chrom: str | None = None,
        start: int | None = None,
        ref: str | None = None,
        alts: str | None = None,
        frequencies: bool = False,
        offline: bool = True,
    ) -> VariantHintReport:
        """What a registry knows about one variant — coordinates, alleles, clinical calls.

        **`offline=True` is the default and costs nothing**: it reads the deployment's snapshots,
        which is the reason to ask a registry instead of provisioning your own. It needs
        no token. Going online spends that server's standing with upstreams that rate-limit by IP, so
        it needs one, and `frequencies=True` additionally needs the deployment to proxy gnomAD.

        Nothing you get back is written anywhere, and nothing is decided for you: a one-to-many rsID
        returns every locus, a position matching several rsIDs returns every candidate, and each
        entry in `alterations` carries `applied=False` with a `refusal` saying why the value is yours
        to type. That is not fastidiousness — a value filled from the same oracle a later check
        consults turns that check into a tautology.

        Read `cost.charged`: an empty map means the answer was free.
        """
        return VariantHintReport.model_validate(self._json(self._http.get("/hint/variant", params={
            "rsid": rsid, "chrom": chrom, "start": start, "ref": ref, "alts": alts,
            "frequencies": frequencies, "offline": offline,
        })))

    def hint_variants(
        self,
        keys: Sequence[dict],
        *,
        frequencies: bool = False,
        offline: bool = True,
    ) -> VariantHintBatchResponse:
        """Resolve many variants in one call — snapshot first, live only for what missed.

        **Use this, not a loop over `hint_variant`.** An online single lookup egresses
        unconditionally (dbSNP merge status has no snapshot, so that leg runs whatever the cache
        said), while a batch runs the offline pass over every key at no cost and goes online only for
        the misses. On a provisioned deployment a whole module's worth of keys comes back charging
        nothing, which is the number that makes this worth calling.

        **The online pass for the misses runs only with `offline=False`, which needs a token.** The
        default is `offline=True`, the offline pass alone: a key no snapshot holds comes back with no
        locus and the enricher's note that it ran offline, not as an absence. Anonymous callers get
        `401 online_hint_needs_a_token` for `offline=False`. Even online, a key a snapshot answered
        gets no rsID-currency answer, since merge status has no snapshot here.

        Each key is `{"rsid": …}` or `{"chrom": …, "start": …}` (optionally `ref`/`alts`).
        """
        body = {"keys": list(keys)}
        return VariantHintBatchResponse.model_validate(self._json(self._http.post(
            "/hint/variants", params={"frequencies": frequencies, "offline": offline}, json=body,
        )))

    def hint_citation(
        self,
        *,
        pmid: str | None = None,
        doi: str | None = None,
        pmcid: str | None = None,
        offline: bool = False,
    ) -> CitationHintReport:
        """Does this citation exist, and what is its other identifier?

        **Existence is not identity, which is why the answer names the paper.** PMIDs are densely
        allocated, so a recalled or invented number is very likely to be a real record for a
        *different* paper — `pmid_exists` alone cannot catch a fabricated citation. Compare `title`,
        `journal`, `year` and `first_author` against the paper you meant.

        No snapshot exists for this family, so `offline=True` reports that nothing was asked rather
        than that nothing was found.
        """
        return CitationHintReport.model_validate(self._json(self._http.get("/hint/citation", params={
            "pmid": pmid, "doi": doi, "pmcid": pmcid, "offline": offline,
        })))

    def hint_gene(self, *, symbol: str) -> GeneHintReport:
        """Is this gene symbol approved or retired? HGNC's exact endpoints, never a fuzzy search.

        Online only — HGNC publishes no snapshot — so this needs a token.
        """
        return GeneHintReport.model_validate(
            self._json(self._http.get("/hint/gene", params={"symbol": symbol}))
        )

    def hint_litvar(self, *, gene: str, limit: int = 100) -> LitvarGeneHintReport:
        """Which nodes LitVar holds under a gene, by tier (0.40). Online only, needs a token."""
        return LitvarGeneHintReport.model_validate(
            self._json(self._http.get("/hint/litvar", params={"gene": gene, "limit": limit}))
        )

    def hint_eqtl(
        self, *, chrom: str, start: int, ref: str, alt: str, gene_id: str | None = None, tissue: str | None = None
    ) -> EqtlHintReport:
        """What GTEx v8 says of one placed GRCh38 allele (0.45): `state` is `significant`, `tested_null` or `untested`.

        Free and anonymous, from the server's snapshot. Slopes are on `effect_allele`, which is your `ref` where GTEx spells
        the substitution the other way round. A server without the lane is `RegistryError(503, snapshot_unavailable)`,
        never `untested`."""
        asked = {"chrom": chrom, "start": start, "ref": ref, "alt": alt, "gene_id": gene_id, "tissue": tissue}
        return EqtlHintReport.model_validate(self._json(
            self._http.get("/hint/eqtl", params={k: v for k, v in asked.items() if v is not None})
        ))

    def hint_trait(self, *, curie: str) -> TraitHintReport:
        """Is this trait CURIE current, obsolete or unknown? OLS4, online only, needs a token."""
        return TraitHintReport.model_validate(
            self._json(self._http.get("/hint/trait", params={"curie": curie}))
        )

    def hint_old_assembly(
        self,
        *,
        chrom: str,
        start: int,
        ref: str | None = None,
        alts: str | None = None,
        offline: bool = False,
    ) -> OldAssemblyHintReport:
        """I have an hg19 coordinate — what is its rs-number?

        **Recovery, not liftover.** An rs-number authored into `variants.csv` resolves through the
        ordinary chain into a coordinate a later check can cross-examine; a lifted-over position
        becomes the row's only identity with nothing to check it against. So candidates come back as
        advisories you type yourself, and several are reported rather than picked — `ref` and `alts`
        narrow them.
        """
        return OldAssemblyHintReport.model_validate(self._json(
            self._http.get("/hint/old-assembly", params={
                "chrom": chrom, "start": start, "ref": ref, "alts": alts, "offline": offline,
            })
        ))

    def draft(
        self,
        spec_dir: Path,
        *,
        source: str,
        gene: Sequence[str] = (),
        drug: Sequence[str] = (),
        allele: Sequence[str] = (),
        population: str | None = None,
        definitions: bool | None = None,
        clin_sig: Sequence[str] = (),
        min_review_stars: int | None = None,
        max_citations: int | None = None,
        min_confidence: int | None = None,
        min_evidence_level: str | None = None,
        trait: str | None = None,
        include_flank: bool = False,
        max_p: float | None = None,
        max_variants: int | None = None,
        declared_use: str | None = None,
        dry_run: bool = False,
        pack: bool = False,
        dest: Path | None = None,
    ) -> bytes:
        """Draft spec rows from a source the registry holds a snapshot for. Returns a `.tar.gz`.

        `source` is one of `clinvar`, `pubmind`, `civic`, `mitomap-miss`, `clinpgx`, `cpic`,
        `strchive`, `gwas`. Ask `cache_status()` which of those this deployment can actually serve — a lane it
        does not hold comes back `503 snapshot_unavailable` naming the lane.

        `source="gwas"` (0.44) starts a module from exactly one `gene` or one `trait` (`EFO_0004611`): an rsID per row
        of `variants.csv`, and the published effects in `gwas_effects.csv`. `include_flank` adds variants beside the
        gene, `max_p` leaves weaker associations out, and over `max_variants` (200) nothing is written.

        `source="cpic"` writes the star-allele definitions with `declared_use="non_commercial"` only. `definitions=False`
        (format 0.16) leaves them out under that declaration too, and `definitions=True` refuses the draft rather than write
        without them. An older server ignores it.

        **What comes back will not validate yet, by design.** Drafted rows carry a placeholder wherever
        only a curator can decide the value, so the tree needs exactly the judgement a machine must not
        supply. `draft-report.json` at the archive root carries `next_step`, what was appended, what
        was already there, and what *differs* from the source and was therefore left alone.

        **Draft into a fresh spec directory.** Drafting is append-only, so drafting twice into the
        same tree puts corrected rows beside the ones they supersede — the `already_present` and
        `differs` counts are how that shows up. `dry_run=True` reports and writes nothing.

        Parameters are per source and a stray one is refused rather than ignored: `min_evidence_level`
        with `source="clinvar"` is a `422`, because a silently dropped filter produces a draft
        answering a different question from the one asked.
        """
        self.assert_compatible()
        params: dict[str, Any] = {"source": source, "dry_run": dry_run}
        for name, value in (
            ("gene", list(gene)), ("drug", list(drug)), ("allele", list(allele)),
            ("clin_sig", list(clin_sig)), ("population", population), ("definitions", definitions),
            ("min_review_stars", min_review_stars), ("max_citations", max_citations),
            ("min_confidence", min_confidence), ("min_evidence_level", min_evidence_level),
            ("trait", trait), ("include_flank", include_flank or None), ("max_p", max_p),
            ("max_variants", max_variants), ("declared_use", declared_use),
        ):
            if value not in (None, []):
                params[name] = value
        resp = self._http.post("/drafts", params=params, files=spec_upload(spec_dir, pack=pack))
        self._raise_for_status(resp)
        if dest is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
        return resp.content

    def derived(
        self,
        namespace: str,
        name: str,
        spec_dir: Path,
        *,
        pack: bool = False,
        dest: Path | None = None,
        passes: list[str] | None = None,
        offline: bool = True,
        gene: str | None = None,
        chrom: str | None = None,
        start: int | None = None,
        end: int | None = None,
        plan_only: bool = False,
        study: Sequence[str] = (),
    ) -> bytes:
        """Enrich a spec on the server and get its `derived/` tables back as a `.tar.gz`.

        **The call for a client that holds no snapshot caches.** The compiler never fetches, so
        `resolution.csv` is what places rsID-authored rows onto coordinates, and producing it needs
        the Ensembl and ClinVar snapshots — tens of gigabytes this registry has and your machine
        probably does not. Ask `cache_status()` first if you want to know which lanes the deployment
        actually holds.

        Unpack it over your spec directory and the module compiles locally. `check.json` at the
        archive root carries the validation report and a SHA-256 per member; `WHERE-THIS-CAME-FROM.md`
        carries the one caveat that bites, which is that `derived/licensing.csv` and an existing
        `sources.csv` are two spellings of one table and the next upload refuses rather than choosing.

        By default it runs what a publish runs, not what `check()` runs. **`passes` (0.30)** adds upstream's
        other derived-table passes by their command names (`gwas`, `opentargets enrich`, `assertions`,
        `frequencies`, `gene-metrics`, `dosage`, `gene-validity`, `strchive-validity` (0.36), `ld-pairs`,
        `literature`, `alphagenome expression`, `gwas-summary-stats` (0.44)); `check.json`'s `passes` says what each did. `offline=True` answers from
        the server's snapshots only (free); `offline=False` lets a pass's live leg run, charged to you per
        upstream. `alphagenome expression` scores one gene interval (`gene`, `chrom`, `start`, `end`) and
        only where the operator turned it on; `plan_only=True` (0.42) says what it would cost and asks nothing.
        `gwas-summary-stats` reads the GWAS Catalog studies named in `study` (`GCST90448601`), live only.
        For a module about an animal, `offline=False` also places its rsIDs through Ensembl's own species (0.44); copy the
        positions from `resolution.csv` into `variants.csv`, since the compiler does not apply them.

        `spec_dir` may be a directory or a `.tar.gz`/`.zip`; `pack=True` compresses a directory
        client-side. With `dest`, the archive is written there as well as returned.
        """
        self.assert_compatible()
        params: list[tuple[str, str | int]] = [("passes", p) for p in passes or []]
        params.append(("offline", "true" if offline else "false"))
        for key, value in (("gene", gene), ("chrom", chrom), ("start", start), ("end", end)):
            if value is not None:
                params.append((key, value))
        if plan_only:  # sent only when asked, so an older server is not handed a word it ignores
            params.append(("plan_only", "true"))
        params += [("study", s) for s in study]
        resp = self._http.post(
            f"/modules/{namespace}/{name}/derived",
            files=spec_upload(spec_dir, pack=pack),
            params=params,
        )
        self._raise_for_status(resp)
        if dest is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
        return resp.content

    def check(
        self,
        namespace: str,
        name: str,
        spec_dir: Path,
        *,
        strict: bool = True,
        offline: bool = False,
        frequencies: bool = False,
        literature: bool = False,
        identifiers: bool = False,
        acmg: bool = False,
        pgx: bool = False,
        declared_use: str | None = None,
        pack: bool = False,
        repeat_bands: bool = False,
        drug_labels: bool = False,
        variant_impact: bool = False,
        impact_threshold: float | None = None,
        litvar: bool = False,
    ) -> CheckReport:
        """The full publish dry run: validation plus what the server's network tier finds.

        `spec_dir` may be a directory or a `.tar.gz`/`.zip` archive; `pack=True` compresses a
        directory client-side. Use it for a spec too large to send raw — see `validate`.

        Blocks for as long as the server takes — minutes with `frequencies=True`, which is paced at
        roughly six seconds per twenty variants. The client's 600s default timeout covers the
        server's own 300s cap.

        `identifiers=True` adds trait-CURIE (OLS4) and gene-symbol (HGNC) currency. Online only —
        neither publishes a snapshot — so with `offline=True` it reports that nothing was asked
        rather than that nothing was found, and it never moves `would_publish`, since a publish does
        not run it.

        `pgx=True` adds the PharmVar / CPIC / ClinPGx / ClinGen cross-checks. They are gated by
        `declared_use` (`unstated` | `non_commercial` | `commercial`): PharmVar and ClinPGx forbid a
        sale, so on the server's default each is skipped with a reason rather than queried. CPIC's own
        curation and ClinGen are CC0 and run without one (upstream RM721). Pass `non_commercial` to
        run all four; `commercial` is refused whole where PharmVar or ClinPGx would be asked.

        Four more legs since 0.40, each reported beside the module's claims and none moving `would_publish`:
        `repeat_bands` (STRchive), `drug_labels` (five regulators; `declared_use` as for `pgx`), `variant_impact`
        (AlphaGenome's AVI scores, with an optional PHRED `impact_threshold`) and `litvar` (papers per locus, online).

        The server's variant ceiling applies to **online** runs only, since it bounds paced outbound
        requests and an `offline=True` run makes none — so a panel too large to check online is
        still checkable against the server's snapshots. Over the ceiling you get
        `RegistryError(422, {"error": "too_many_variants", ...})`, whose detail carries the
        `validation` report and `would_publish_module_level` the server had already computed, so a
        refusal still answers the module-level half without a second upload.

        Raises `RegistryError(503, {"error": "enrichment_unavailable", ...})` when the server's
        network tier cannot run at all (`just-dna-enricher` is not installed there) — retrying is
        pointless until an operator changes the deployment. A server that merely holds no snapshot
        answers `200`: the shortfall arrives as a note on `enrichment.notes`, since an online run
        resolves through live Ensembl without one.
        """
        self.assert_compatible()
        resp = self._http.post(
            f"/modules/{namespace}/{name}/check",
            params={
                "strict": strict, "offline": offline, "frequencies": frequencies,
                "literature": literature, "identifiers": identifiers, "acmg": acmg, "pgx": pgx,
                "repeat_bands": repeat_bands, "drug_labels": drug_labels, "variant_impact": variant_impact,
                "litvar": litvar,
                **({"impact_threshold": impact_threshold} if impact_threshold is not None else {}),
                **({"declared_use": declared_use} if declared_use else {}),
            },
            files=spec_upload(spec_dir, pack=pack),
        )
        return CheckReport.model_validate(self._json(resp))

    # ── Publish ────────────────────────────────────────────────────────────────

    def publish(
        self,
        namespace: str,
        name: str,
        version: str,
        spec_dir: Path,
        changelog: str = "",
        *,
        allow_test_data: bool = False,
        pack: bool = False,
        recover_within: float = 600.0,
    ) -> PublishedManifest:
        """Upload a spec directory and publish it as a new version (server-side recompile).

        The answer is the published manifest with `publish_notes` beside it (0.45): what the server rewrote, found and
        could not check, or `None` where that is not known. It is never dumped, so writing the answer to disk as
        `manifest.json` stays the module's own manifest.

        A `README.md` in `spec_dir` becomes the module's card prose; `amend_readme()` fixes it later
        without a version bump. A `logo.png` / `logo.jpg` beside it becomes the card's logo.

        `spec_dir` may be a directory or a `.tar.gz`/`.zip` archive, and `pack=True` compresses a
        directory client-side (0.27). Either way every file travels, logo and logs included, so the
        two forms publish the same module. A spec over the server's transfer bound needs one of them:
        the raw parts are refused `413 upload_too_large` at that size.

        `allow_test_data=True` publishes a `test-`prefixed namespace or `test_`prefixed module name
        onto production, which is refused by default. Deliberate rather than convenient: what it
        buys past the refusal is a version number and a global `content_hash` claim that only a
        purge releases — and `registry purge-test-data` matches that prefix, so data kept here on
        purpose is data a routine cleanup would remove.

        **A lost response is recovered (0.28).** A large publish holds one connection across the
        whole enrich and compile, and a proxy may close it before the server, which finishes anyway,
        answers. When the connection fails after the upload was sent, this polls the version's
        manifest for up to `recover_within` seconds (`0` turns it off) and returns it when it
        appears with the inputs this call sent: every authored table byte-identical
        (`manifest.inputs[].sha256` is over the raw bytes). `module_spec.yaml` is compared but not
        required, because the server rewrites registry-owned keys in its `module:` block. It
        cannot tell *still compiling* from *never arrived*, so at the deadline it re-raises the
        original transport error with a note saying which it gave up on; a version that landed with
        other inputs re-raises it with a note naming the file. A connection that failed before the
        upload left (connect or write errors) re-raises at once.
        """
        self.assert_compatible()
        sent = sent_input_hashes(spec_dir) if recover_within > 0 else {}
        try:
            resp = self._http.post(
                f"/modules/{namespace}/{name}/versions",
                data={
                    "version": version, "changelog": changelog,
                    "allow_test_data": str(allow_test_data).lower(),
                },
                files=spec_upload(spec_dir, pack=pack),
            )
        except _NOTHING_SENT:
            raise
        except httpx.TransportError as exc:
            if recover_within <= 0:
                raise
            return self._recover_publish(namespace, name, version, sent, exc, recover_within)
        return PublishedManifest.model_validate(self._json(resp))

    #: Seconds between polls while recovering a lost publish response.
    recover_poll_seconds: float = 15.0

    def _recover_publish(
        self,
        namespace: str,
        name: str,
        version: str,
        sent: dict[str, str],
        exc: httpx.TransportError,
        within: float,
    ) -> PublishedManifest:
        where = f"{namespace}/{name}@{version}"
        _log.warning("publish %s: connection lost (%s); waiting up to %gs for it to land",
                       where, type(exc).__name__, within)
        deadline = time.monotonic() + within
        while (remaining := deadline - time.monotonic()) > 0:
            time.sleep(min(self.recover_poll_seconds, remaining))
            try:
                stored = self.manifest(namespace, name, version)
            except (RegistryError, httpx.TransportError):  # not there yet, or the server restarting
                continue
            compared = [i for i in stored.inputs if i.name in sent]
            differ = [i.name for i in compared if i.sha256 != sent[i.name] and i.name != SPEC_YAML]
            tables = [i.name for i in compared if i.sha256 == sent[i.name] and i.name != SPEC_YAML]
            if differ or not tables:
                why = (f"its {', '.join(differ)} differ from what this call sent" if differ
                       else "none of its authored tables is one this call sent")
                exc.add_note(f"publish: {where} exists, but {why}; it is not this upload. "
                             f"A retry is `409 version_exists`.")
                raise exc
            _log.warning("publish %s: the response was lost and the version landed; recovered", where)
            return PublishedManifest.model_validate(stored.model_dump())  # its `publish_notes` were lost: `None`
        exc.add_note(
            f"publish: gave up after {within:g}s: {where} had not appeared. The server may still be "
            f"compiling it, or the upload never arrived. Check with `manifest()` or `is_published` "
            f"before retrying; a retry of a version that landed is `409 version_exists`."
        )
        raise exc

    def import_module(
        self,
        namespace: str,
        name: str,
        version: str,
        archive_path: Path,
        *,
        changelog: str = "",
        display: dict | None = None,
    ) -> ImportedManifest:
        """Publish from a zip/tar.gz archive (spec archive or legacy parquet-only + `display`).

        `display` carries the reverse-engineering metadata for a parquet-only archive: `title`,
        `description`, `report_title`, `icon`, `color` — and `genome_build`, which is not display
        metadata at all. The build decides the identity key (`variant_key` is minted against the
        assembly's refget accession), so reversing a GRCh37 archive as the format's GRCh38 default
        mints ids naming a base the module never carried. Pass it for a bare parquet archive that
        carries no `manifest.json` and is not GRCh38; an explicit value always wins.

        The answer is the published manifest with `import_notes` beside it (0.40): what the import dropped.
        """
        self.assert_compatible()
        archive_path = Path(archive_path)
        data = {"version": version, "changelog": changelog}
        for key in ("title", "description", "report_title", "icon", "color", "genome_build"):
            if display and display.get(key) is not None:
                data[key] = display[key]
        resp = self._http.post(
            f"/modules/{namespace}/{name}/versions/import",
            data=data,
            files={"archive": (archive_path.name, archive_path.read_bytes(), "application/octet-stream")},
        )
        return ImportedManifest.model_validate(self._json(resp))

    def amend_changelog(
        self, namespace: str, name: str, version: str, changelog: str, *, append: bool = False
    ) -> dict:
        """Amend a published version's changelog (metadata only; owner token). Returns the new state."""
        resp = self._http.patch(
            f"/modules/{namespace}/{name}/versions/{version}",
            json={"changelog": changelog, "append": append},
        )
        return self._json(resp)

    def amend_logo(
        self, namespace: str, name: str, version: str, logo_path: Path
    ) -> dict:
        """Replace a published version's logo (owner token; out-of-digest, no version bump)."""
        logo_path = Path(logo_path)
        resp = self._http.post(
            f"/modules/{namespace}/{name}/versions/{version}/logo",
            files={"logo": (logo_path.name, logo_path.read_bytes(), "application/octet-stream")},
        )
        return self._json(resp)

    def amend_readme(
        self, namespace: str, name: str, version: str, readme: "Path | str"
    ) -> dict:
        """Replace a published version's readme — the prose on the module's card.

        Owner token; out-of-digest, no version bump, exactly like `amend_logo`. Takes a path to a
        markdown file or the text itself, since both are natural here: a tool usually has the file,
        a human fixing one sentence usually has the string.

        The readme is the field where a module says what it is *not* — that its findings are
        candidates, that an association was not significant. `description` is one sentence and
        cannot carry that, which is why this is amendable at all on an otherwise immutable registry.
        """
        text = readme if isinstance(readme, str) else Path(readme).read_text(encoding="utf-8")
        resp = self._http.post(
            f"/modules/{namespace}/{name}/versions/{version}/readme",
            files={"readme": ("README.md", text.encode("utf-8"), "text/markdown")},
        )
        return self._json(resp)

    def set_short_description(
        self, namespace: str, name: str, short_description: str | None
    ) -> dict:
        """Set or clear the registry-held subtitle a listing shows for this module (format 0.7).

        Publish rights on the namespace. **Module-level, not per version**, and out of the module's
        identity entirely: `module.description` stays the authored subtitle, this overrides what a
        card renders, and amending it leaves `module_spec.yaml`'s bytes — and therefore
        `manifest.inputs`, `content_signature` and the global duplicate-content claim — untouched. So
        rewording a subtitle costs no version number, which on an otherwise immutable registry is the
        only reason the field exists.

        Pass `None` to **clear** the override and fall back to the authored subtitle; pass `""` for a
        deliberately blank one. They are two different requests and the server keeps them two. At
        most 240 characters (`services.publish.SHORT_DESCRIPTION_MAX_CHARS`) and one line, refused rather than truncated: silently cutting a
        publisher's sentence mid-word is a worse answer than naming the limit.
        """
        resp = self._http.patch(
            f"/modules/{namespace}/{name}/short-description",
            json={"short_description": short_description},
        )
        return self._json(resp)

    def get_tarball(self, namespace: str, name: str, version: str, dest: Path) -> Path:
        """Download a version as a single streamable `tar.gz` to `dest`. `version` may be `"latest"`.
        Returns the path."""
        version = self.resolve_version(namespace, name, version)
        resp = self._http.get(
            f"/modules/{namespace}/{name}/versions/{version}/download", params={"format": "tarball"}
        )
        if resp.status_code >= 400:
            raise RegistryError(resp.status_code, resp.text, headers=resp.headers)
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return dest

    # ── Identity & profile ──────────────────────────────────────────────────────

    def whoami(self) -> dict:
        """The caller's identity + profile (`account`, `namespaces`, `type`, `display_name`,
        `avatar_url`, `email`, `site_admin`). `email` is only ever returned to the account itself.

        `namespaces` is the ones the caller owns. Since 0.32 `member_of` lists every other namespace
        it may act in, `{namespace, role, via}` with `via` `member` (an explicit grant) or `org:<name>`
        (an org it belongs to owns it; one row per route, the higher role being the one that applies),
        and `orgs` its orgs, `{org, role}`. A site admin's reach is the `site_admin` flag, not listed.
        Both keys are absent from an older server."""
        return self._json(self._http.get("/auth/whoami"))

    def update_profile(
        self,
        *,
        email: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        funding_url: str | None = None,
    ) -> dict:
        """Edit the caller's own profile. Only the fields passed are sent; pass `""` to clear one.
        `type` is not self-editable. Returns the updated identity."""
        body = {
            k: v
            for k, v in (
                ("email", email), ("display_name", display_name),
                ("avatar_url", avatar_url), ("funding_url", funding_url),
            )
            if v is not None
        }
        return self._json(self._http.patch("/auth/whoami", json=body))

    # ── Namespace membership (admin+ mutations; role grants are owner-gated) ─────

    def members(self, namespace: str) -> list[dict]:
        """List a namespace's members `[{account, role}]` (any member may read)."""
        return self._json(self._http.get(f"/namespaces/{namespace}/members"))["members"]

    def add_member(self, namespace: str, account: str, role: str = "member") -> dict:
        """Add or re-role a member. `role` = `owner` | `admin` | `member`. Adding a member needs
        admin+; granting admin/owner needs owner."""
        return self._json(
            self._http.post(f"/namespaces/{namespace}/members", json={"account": account, "role": role})
        )

    def remove_member(self, namespace: str, account: str) -> dict:
        """Revoke a member's namespace access (admin+; removing an owner needs owner)."""
        return self._json(self._http.delete(f"/namespaces/{namespace}/members/{account}"))

    def merge_accounts(self, source: str, into: str, *, apply: bool = False) -> dict:
        """**Site admins only.** Fold `source` into `into`: namespaces, roles, authored versions,
        stars and reviews move, and `source`'s API keys are revoked. For a person who lost the key
        to `source` and carried on as `into`. Reports what it would do unless `apply=True`."""
        return self._json(
            self._http.post(f"/admin/accounts/{source}/merge", json={"into": into, "apply": apply})
        )

    def rotate_key(self, *, revoke_others: bool = False) -> dict:
        """Trade this client's API key for a new one (0.34.1): `{token, account, revoked}`. The old key is
        dead once this returns, so the client switches to the new one itself; keep `token`, since the
        server shows it this once. `revoke_others=True` also revokes every other key of the account, for a
        key that leaked."""
        rotated = self._json(self._http.post("/auth/rotate", json={"revoke_others": revoke_others}))
        self._http.headers["Authorization"] = f"Bearer {rotated['token']}"
        return rotated

    def rename_account(
        self, name: str, *, dry_run: bool = False, allow_test_data: bool = False
    ) -> dict:
        """Rename the caller's own handle to `name` (0.28; an org asks a site admin). The old handle
        stays reserved to the account, and `owner` is amended on every manifest naming it; nothing
        published changes identity. Returns the `AccountRename` report; `dry_run` changes nothing.
        Running the same rename again finishes any version listed under `failed`.

        Since 0.29 the namespace spelled like the old handle, when this account owns it, renames with
        it (`namespaces_renamed`; see `rename_namespace`); any other namespace is renamed on its own."""
        return self._json(
            self._http.post(
                "/auth/rename",
                json={"name": name, "dry_run": dry_run, "allow_test_data": allow_test_data},
            )
        )

    def variant_claims(self, key: str) -> dict:
        """What every visible module's latest version says about one variant (0.31), by rsID, VRS id or
        `chrom:start:ref:alt`: the claims, the modules, the conflict marker (two modules giving one allele
        opposite directions for the same genotype and trait) with the pairs not compared by reason, and
        `not_projected` (modules whose silence is not agreement). Since 0.32 the key is folded onto the
        stored spellings (`spellings`), and `matched` says whether any is stored at all."""
        return self._json(self._http.get("/variants", params={"key": key}))

    def gene_claims(self, symbol: str) -> dict:
        """What every visible module's latest version says about the variants it names under `symbol` (0.31;
        authored genes only, never assigned by position)."""
        return self._json(self._http.get(f"/genes/{quote(symbol, safe='')}/claims"))

    def lane_tables(self, lane: str) -> dict:
        """What one snapshot lane holds (0.30): its tables and the key columns each answers by, and
        `served_from` (`local`, or `remote:<repo>` when this server reads the lane's published repo).
        Since 0.32 also the lane's `terms` and `unpublished`, since 0.44 its `licence` and `licence_reason`, and since 0.33 `release`, `release_unreadable`
        and `revision`, as on `lane_rows`."""
        return self._json(self._http.get(f"/lanes/{lane}"))

    def seqrepo_ping(self) -> dict:
        """Whether the server answers reference-sequence reads (0.37): `{status, assembly, sequences}`, or
        `RegistryError(503, {"error": "reference_unavailable", ...})` when it holds no bound GRCh38 FASTA.

        The three `seqrepo_*` methods are this client's spelling of a surface whose real clients are
        seqrepo's own: vrs-python's `SeqRepoRESTDataProxy` and the enricher's `SequenceProxy` take
        `seqrepo+https://<host>/api/v1/seqrepo` as their URI."""
        return self._json(self._http.get("/seqrepo/1/ping"))

    def seqrepo_metadata(self, identifier: str) -> dict:
        """One GRCh38 primary sequence's `{length, aliases}` (0.37). `identifier` is any of its aliases:
        `ga4gh:SQ.…`, `refseq:NC_…`, `GRCh38:1`, `GRCh38:chr1`. `RegistryError(404)` for any other name."""
        return self._json(self._http.get(f"/seqrepo/1/metadata/{quote(identifier, safe=':')}"))

    def seqrepo_sequence(self, identifier: str, start: int | None = None, end: int | None = None) -> str:
        """Uppercase reference bases over the interbase interval `[start, end)` (0.37), read from the
        server's bound FASTA. At most 20,000 bases per call (`RegistryError(422, window_too_large)`);
        an omitted bound is the sequence's end."""
        params = {k: v for k, v in (("start", start), ("end", end)) if v is not None}
        resp = self._http.get(f"/seqrepo/1/sequence/{quote(identifier, safe=':')}", params=params)
        self._raise_for_status(resp)
        return resp.text

    def lane_rows(self, lane: str, table: str, keys: dict[str, list]) -> dict:
        """The rows of one lane table matching identifier keys (0.30), e.g. `{"gene": ["LPA"]}` or
        `{"chrom": ["22"], "start": [17000001]}`. Keyed and bounded per request; `truncated` says more
        matched than the server returns. Read from the server's snapshot, or remotely from the lane's
        published repo when the server does not hold it. Since 0.32 the answer carries the lane source's
        `terms` (upstream's declared-use gate in licence fields; `null` = no gate, never "unrestricted") and `unpublished`
        (upstream's reason no snapshot is published, e.g. `refused: ...`); absent from an older server. Since
        0.44 `licence` lists each source's own terms (or `licence_reason` says why none is stated). Since
        0.33 it says which release it read: `release` (the lane's label, as `caches` reads it; it names a
        release, never the bytes), `release_unreadable`, and `revision`, the hub commit a remote read was read
        at in full (`null` for the server's own copy)."""
        return self._json(self._http.post(f"/lanes/{lane}/{table}", json={"keys": keys}))

    def lane_range(
        self, lane: str, table: str, chrom: str, start: int, end: int, *, limit: int | None = None
    ) -> dict:
        """The Ensembl lane's variants in one GRCh38 window, 1-based and inclusive (0.39), e.g.
        `lane_range("ensembl", "homo_sapiens", "10", 94762000, 94855547)`. One row per nucleotide ALT, in
        upstream's order (`order`), at most `limit` (default and maximum the server's cap), with `truncated`
        when more follow. The server's own copy only; every other lane answers `range_not_offered`."""
        body = {"chrom": chrom, "start": start, "end": end, "limit": limit}
        return self._json(self._http.post(f"/lanes/{lane}/{table}/range", json=body))

    def rename_namespace(
        self, namespace: str, name: str, *, dry_run: bool = True, allow_test_data: bool = False
    ) -> dict:
        """Rename `namespace` to `name` (0.29; its owner, or a site admin). Every version moves: files
        copied to the new storage path, `identity.namespace` and `canonical_id` amended (outside the
        digest, `content_signature` and the signature), and the old name stays an alias, so
        `old/module` keeps resolving and nobody else may claim it. Returns the `NamespaceRename`
        report; `dry_run` (the default) changes nothing. Running the same rename again finishes one
        a storage error interrupted."""
        return self._json(
            self._http.post(
                f"/namespaces/{namespace}/rename",
                json={"name": name, "dry_run": dry_run, "allow_test_data": allow_test_data},
            )
        )

    def admin_rename_account(
        self, account: str, name: str, *, apply: bool = False, allow_test_data: bool = False
    ) -> dict:
        """**Site admins only.** Rename any account's handle (an org's too) to `name`; `account`
        may be a retired handle. Reports what it would do unless `apply=True`. Not capped by the
        server's `max_handle_aliases`."""
        return self._json(
            self._http.post(
                f"/admin/accounts/{account}/rename",
                json={"name": name, "apply": apply, "allow_test_data": allow_test_data},
            )
        )

    def runs(self, *, command: str | None = None, page: int = 1, per_page: int = 50) -> dict:
        """**Site admins only.** The enricher-facing maintenance runs on the server (`upgrade`,
        `replay-upgrade`, `revalidate`, `warm-caches`), newest first: `{items, total, page, per_page}`."""
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if command is not None:
            params["command"] = command
        return self._json(self._http.get("/admin/runs", params=params))

    def run(self, run_id: str) -> dict:
        """**Site admins only.** One run's record (`run`) and its structured sweep (`sweep`: counts, the
        summary lines, and per module its status, code, detail and warning counts), or `sweep: None`."""
        return self._json(self._http.get(f"/admin/runs/{run_id}"))

    def run_log(self, run_id: str, *, tail: int | None = None) -> str:
        """**Site admins only.** The run's log as text, paths replaced by labels; `tail` keeps the last
        N lines."""
        resp = self._http.get(f"/admin/runs/{run_id}/log", params={"tail": tail} if tail else None)
        self._raise_for_status(resp)
        return resp.text

    def deploy_status(self) -> dict:
        """**Site admins only.** What the box runs (`running`, `current`), what it ran before (`previous`), a
        waiting move (`pending`), the last one and the history, whether a supervisor is there (`supervised`)
        and whether the box takes moves at all (`enabled`) (0.34)."""
        return self._json(self._http.get("/admin/deploy"))

    def deploy(self, version: str) -> dict:
        """**Site admins only.** Ask the box's supervisor to move the server to `version`: a release `X.Y.Z`
        or `"previous"` (0.34). Returns the request's record at once; the move runs after it, and
        `deploy_status()["last"]` says how it ended (`deployed`, `refused`, `rolled_back`, `failed`)."""
        return self._json(self._http.post("/admin/deploy", json={"version": version}))

    # ── Orgs (0.9.0) ────────────────────────────────────────────────────────────

    def create_org(self, name: str, *, allow_test_data: bool = False) -> dict:
        """Create an org account; the caller becomes its owner. A `test-` handle on a production instance is
        `422 test_data_on_prod` without `allow_test_data=True` (0.46)."""
        return self._json(
            self._http.post("/orgs", json={"name": name, "allow_test_data": allow_test_data})
        )

    def org_members(self, org: str) -> list[dict]:
        """List an org's members `[{account, role}]` (any org member may read)."""
        return self._json(self._http.get(f"/orgs/{org}/members"))["members"]

    def add_org_member(self, org: str, account: str, role: str = "member") -> dict:
        """Add or re-role an org member (admin+; granting admin/owner needs owner)."""
        return self._json(
            self._http.post(f"/orgs/{org}/members", json={"account": account, "role": role})
        )

    def set_org_role(self, org: str, member: str, role: str) -> dict:
        """Change an org member's role (owner-only)."""
        return self._json(self._http.put(f"/orgs/{org}/members/{member}/role", json={"role": role}))

    def remove_org_member(self, org: str, member: str) -> dict:
        """Remove an org member (admin+; removing an owner needs owner)."""
        return self._json(self._http.delete(f"/orgs/{org}/members/{member}"))

    def update_org_settings(self, org: str, **fields: str | None) -> dict:
        """Edit an org's profile (owner-only): `funding_url`, `display_name`, `avatar_url`, `email`."""
        body = {k: v for k, v in fields.items() if v is not None}
        return self._json(self._http.patch(f"/orgs/{org}/settings", json=body))

    def create_org_namespace(self, org: str, namespace: str, *, allow_test_data: bool = False) -> dict:
        """Claim a namespace owned by the org (admin+; access flows via the org-role cascade).
        `allow_test_data` is `claim_namespace`'s, and applies here since 0.46."""
        return self._json(
            self._http.post(
                f"/orgs/{org}/namespaces",
                json={"namespace": namespace, "allow_test_data": allow_test_data},
            )
        )

    # ── Yank / un-yank (owner-gated) ────────────────────────────────────────────

    def yank(self, namespace: str, name: str, version: str) -> dict:
        """Yank a version — drop it from default listings + `latest`, keep it fetchable."""
        return self._json(
            self._http.post(
                f"/modules/{namespace}/{name}/versions/{version}/yank", json={"yanked": True}
            )
        )

    def unyank(self, namespace: str, name: str, version: str) -> dict:
        """Reverse a yank."""
        return self._json(
            self._http.post(
                f"/modules/{namespace}/{name}/versions/{version}/yank", json={"yanked": False}
            )
        )

    def delete_version(self, namespace: str, name: str, version: str) -> None:
        """**Test instances only.** Hard-delete a version: rows, artifacts, and its content claim.

        Not `yank`, and not a substitute for it. Yank is what production offers: the version stops being
        listed but stays fetchable, so anyone who already installed it keeps verifying. This removes it,
        which is only defensible where nothing downstream is entitled to keep working.

        It exists so a rehearsal on the polygon (`REGISTRY_MODE=test`) is repeatable: a published version
        is immutable and its authored data is claimed by a name-independent `content_hash` that yank does
        **not** release, so without this every test publish permanently burns both a version number and
        the right to publish that data under any other name.

        Against a production registry the verb is not mounted at all, so this raises `405`. That is the
        intended answer rather than a rough edge — a client cannot delete production data by pointing at
        the wrong host.
        """
        self._raise_for_status(
            self._http.delete(f"/modules/{namespace}/{name}/versions/{version}")
        )

    def delete_module(self, namespace: str, name: str) -> None:
        """**Test instances only.** Hard-delete every version of a module, its artifacts and its claims.

        The whole-module form because a rehearsal usually leaves several versions behind, and deleting
        them one at a time is how a cleanup job half-finishes. See `delete_version` for why this exists
        and why production answers `405`; on production, `yank` each version instead.
        """
        self._raise_for_status(self._http.delete(f"/modules/{namespace}/{name}"))

    # ── Social: stars & reviews ─────────────────────────────────────────────────

    def star(self, namespace: str, name: str) -> dict:
        """Star a module (idempotent). Returns `{namespace, name, stars, starred_by_me}`."""
        return self._json(self._http.put(f"/modules/{namespace}/{name}/star"))

    def unstar(self, namespace: str, name: str) -> dict:
        """Remove the caller's star (idempotent)."""
        return self._json(self._http.delete(f"/modules/{namespace}/{name}/star"))

    def reviews(self, namespace: str, name: str, version: str | None = None) -> list[dict]:
        """Reviews/audits for a module, or one version — highlighted first. Anonymous."""
        path = f"/modules/{namespace}/{name}"
        path += f"/versions/{version}/reviews" if version is not None else "/reviews"
        return self._json(self._http.get(path))

    def review(
        self,
        namespace: str,
        name: str,
        version: str,
        *,
        rating: int,
        verdict: str | None = None,
        notes: str | None = None,
    ) -> list[dict]:
        """Post/update the caller's review of a version (one per account per version). Returns the
        version's current review list."""
        body: dict[str, Any] = {"rating": rating}
        if verdict is not None:
            body["verdict"] = verdict
        if notes is not None:
            body["notes"] = notes
        return self._json(
            self._http.put(f"/modules/{namespace}/{name}/versions/{version}/reviews", json=body)
        )

    def delete_review(self, namespace: str, name: str, version: str) -> list[dict]:
        """Remove the caller's own review of a version."""
        return self._json(
            self._http.delete(f"/modules/{namespace}/{name}/versions/{version}/reviews")
        )

    def highlight_review(
        self, namespace: str, name: str, version: str, reviewer: str, *, highlighted: bool = True
    ) -> list[dict]:
        """Owner action: highlight (or un-highlight) a reviewer's review — the `curated` signal."""
        path = f"/modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight"
        resp = self._http.put(path) if highlighted else self._http.delete(path)
        return self._json(resp)

    # ── Discovery & aggregate stats ─────────────────────────────────────────────

    def groups(self) -> list[dict]:
        """The listing groups (tabs) the catalog defines: `[{key, label, description}]`."""
        return self._json(self._http.get("/modules/groups"))

    def catalog_stats(self, namespace: str | None = None, *, group: str | None = None) -> dict:
        """Catalog totals (`modules`, `namespaces`, `downloads`, `stars`, `views`, `reviews`,
        `curated`, `variants`, `studies`, `genes`) over the modules the listing shows for the same
        `namespace` / `group`. One request to `GET /stats` since 0.28; against an older server that
        has no such route it falls back to paging the listing, as every release before did.

        **It inherits whatever the default listing shows, which is a server-side policy** — until
        registry 0.21.1 that meant every total came back zero against the polygon, whose namespaces
        are all test/sandbox ones the listing excluded (S17). Pass `group="test"` when talking to an
        older test instance.
        """
        resp = self._http.get(
            "/stats",
            params={k: v for k, v in {"namespace": namespace, "group": group}.items() if v},
        )
        if resp.status_code != 404:
            return self._json(resp)
        return self._paged_catalog_stats(namespace, group=group)

    def _paged_catalog_stats(self, namespace: str | None, *, group: str | None) -> dict:
        """The pre-0.28 roll-up over the card fields, for a server with no `/stats`. It charges each
        listed module a search hit, which the route does not."""
        agg = {
            "modules": 0, "namespaces": 0, "downloads": 0, "stars": 0, "views": 0,
            "reviews": 0, "curated": 0, "variants": 0, "studies": 0, "genes": 0,
        }
        seen_namespaces: set[str] = set()
        page = 1
        while True:
            body = self.list_modules(page=page, per_page=100, namespace=namespace, group=group)
            items = body.get("items", [])
            for card in items:
                stats = card.get("stats") or {}
                agg["modules"] += 1
                seen_namespaces.add(card["namespace"])
                agg["downloads"] += card.get("downloads", 0)
                agg["stars"] += card.get("stars", 0)
                agg["views"] += card.get("views", 0)
                agg["reviews"] += card.get("review_count", 0)
                agg["curated"] += 1 if card.get("curated") else 0
                agg["variants"] += stats.get("variant_count", 0)
                agg["studies"] += stats.get("study_count", 0)
                agg["genes"] += stats.get("gene_count", 0)
            if not items or page * 100 >= body.get("total", 0):
                break
            page += 1
        agg["namespaces"] = len(seen_namespaces)
        return agg

    # ── Ops ────────────────────────────────────────────────────────────────────

    def cache_status(self) -> CacheStatusReport:
        """Which snapshot lanes this deployment holds, and for an absent one the route and the reason.

        Anonymous — no bearer needed. The question a thin client asks before deciding whether to lean
        on this registry for authoring work rather than downloading the multi-gigabyte snapshots
        of its own, and the question a publisher asks after a `/check` reported a source skipped.

        Reports only: nothing here provisions anything. That is `registry warm-caches`, an operator
        command on the box that holds the caches. No filesystem paths come back — see
        `CacheLaneStatus`.
        """
        return CacheStatusReport.model_validate(self._json(self._http.get("/caches")))

    def upgrade_status(
        self, *, state: str | None = None, page: int = 1, per_page: int = 100
    ) -> UpgradeStatusReport:
        """Which current versions `registry upgrade` has not brought up to date (0.32). Anonymous.

        Per module: `state` (`held`, `would_upgrade`, `behind`, `unknown`, `current`), the newest recorded
        sweep's verdict on that exact version (`last_sweep`: status and code), and the compiler comparison
        (`gap`). `counts` covers the whole catalog whatever `state` filters; read `swept` and
        `sweeps_on_record` beside it, since a sweep before 0.28.3 left no record and its holds show as
        `behind`, not `held`. `VersionInfo.needs_upgrade` is a different flag (`revalidate`'s).
        """
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if state is not None:
            params["state"] = state
        return UpgradeStatusReport.model_validate(
            self._json(self._http.get("/upgrade/status", params=params))
        )

    def health(self) -> dict:
        """Server liveness: `{status, version, storage}`.

        Note the absolute URL. `/health` is mounted *outside* `/api/v1` (it answers whether the
        process is up, which is not an API-versioned question) while this client bakes the prefix
        into its base URL — that mismatch is why the endpoint went unwrapped until 0.11.
        """
        resp = self._http.get(f"{self.base_url}/health")
        return self._json(resp)

    def issue_jwt_token(self, api_key: str) -> dict:
        """Exchange a static API key for a short-lived JWT session: `{token, expires_in}`.

        Raises `RegistryError(501, "jwt_disabled")` when the server has no `jwt_secret` configured —
        static keys keep working either way, so this is an optional upgrade rather than a
        prerequisite.
        """
        resp = self._http.post("/auth/tokens", json={"api_key": api_key})
        return self._json(resp)
