"""Read a registry's store with no registry running (D9).

A registry that keeps its artifacts in a HuggingFace dataset repo keeps `index.json` beside them (`catalog_index`), and
those two are enough to list the modules, find each one's latest version, download it and verify it. This is the reader,
in the base install: plain HTTPS to the repo's `resolve` URLs, no `huggingface_hub` and no account.

**It is a transport, not a second client.** `StoreTransport` answers the read routes of the API from the repo, so every
`RegistryClient` method above it keeps its name, its return type and its checks, and none of them has a second version to
drift. What only a running registry can answer raises `StoreCannotAnswer`, naming what was asked: anything that writes,
and a read the store holds no answer to. A filter the index cannot apply refuses too, because a wider list looks like a
working search. Counters come back `None`: unknown, which is not zero.

`FallbackTransport` puts one behind a registry: a read the registry does not answer is answered from the store, and says
so. A write is never sent on the strength of what the store said.

What the reader checks, and what it cannot. The index names the format its artifacts were written under, held to
`version.compatibility_error` before a version's own files are read, as a live server is. Each file is checked against
the hash its manifest gives, and the manifest's digest against the index. Whoever can write the repo can write all
three, so without a pinned signing key the trust is in who holds the repo.
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import httpx
from just_dna_format.integrity import IntegrityError, artifact_digest, sha256_bytes
from just_dna_format.manifest import ModuleManifest

from just_dna_registry import manifest_views
from just_dna_registry.bundle import attested_files, pack_version
from just_dna_registry.catalog_index import (
    DATA_PREFIX,
    EXCLUDED_CARD_FIELDS,
    INDEX_FILE,
    INDEX_SCHEMA,
    CatalogIndex,
    IndexedModule,
    IndexedVersion,
)
from just_dna_registry.errors import RegistryError, StoreCannotAnswer, VersionMismatchError
from just_dna_registry.models.api import ModuleCard, VersionSummary
from just_dna_registry.version import VersionInfo, compatibility_error

#: How a store is named where a registry's URL goes: `hf://datasets/{org}/{repo}`.
STORE_SCHEME = "hf://datasets/"

HUB = "https://huggingface.co"

#: How long one reading of the index is used. Every file read meanwhile comes from the commit that index was in.
INDEX_SECONDS = 300.0

#: How long a registry that did not answer is left alone before the next read asks it again.
RETRY_SECONDS = 60.0

#: How long to wait for a connection, where there is a second place to ask.
CONNECT_SECONDS = 10.0

#: What a proxy answers for a registry that is not there. No read the store can answer has one of these of its own.
_NOT_ANSWERING = frozenset({502, 503, 504})

#: The hub's header naming the commit a file was read at.
_COMMIT_HEADER = "x-repo-commit"

_MAX_PER_PAGE = 100

_log = logging.getLogger("registry.client")


def store_repo(name: str) -> str:
    """`org/repo` from either spelling of a store, `hf://datasets/org/repo` or `org/repo`."""
    repo = name.removeprefix(STORE_SCHEME).strip("/")
    org, slash, rest = repo.partition("/")
    if not (org and slash and rest) or "/" in rest or ":" in repo:
        raise ValueError(f"a store is named org/repo or {STORE_SCHEME}org/repo, not {name!r}")
    return repo


def _flag(value: str) -> bool:
    return value.lower() in ("true", "1")


#: The listing filters the index can apply: given the value asked for, whether a module is kept.
_FILTERS: dict[str, Callable[[IndexedModule, str], bool]] = {
    "q": lambda m, v: v.lower() in m.title.lower() or v.lower() in m.description.lower(),
    "namespace": lambda m, v: m.namespace == v,
    "owner": lambda m, v: m.owner == v,
    "license": lambda m, v: m.license == v,
    "genome_build": lambda m, v: m.genome_build == v,
    "species": lambda m, v: m.species.species is not None and str(m.species.species) == v,
    "category": lambda m, v: v in m.stats.categories,
    "clin_sig": lambda m, v: (m.stats.clin_sig_variant_counts or {}).get(v, 0) > 0,
    "featured": lambda m, v: m.featured or not _flag(v),  # as on the API, `false` does not filter
    "has_gene_validity": lambda m, v: m.facts.gene_validity is _flag(v),
    "has_clinical_assertions": lambda m, v: m.facts.clinical_assertions is _flag(v),
    "has_gwas_effects": lambda m, v: m.facts.gwas_effects is _flag(v),
    "has_frequencies": lambda m, v: m.facts.frequencies is _flag(v),
    "weighting_declared": lambda m, v: m.facts.weighting_declared is _flag(v),
    "has_heritability": lambda m, v: m.facts.heritability is _flag(v),
    "has_condition_facts": lambda m, v: m.facts.condition_facts is _flag(v),
    "has_ancestry_panel": lambda m, v: m.facts.ancestry_panel is _flag(v),
}

#: The listing groups the index can apply, as `groups.group_filters` defines them.
_GROUPS: dict[str, Callable[[IndexedModule], bool]] = {
    "all": lambda m: True,
    "new": lambda m: True,
    "featured": lambda m: m.featured,
    "curated": lambda m: m.curated,
}


class _Reading:
    """One reading of the index, and the commit it was read at."""

    def __init__(self, index: CatalogIndex, revision: str) -> None:
        self.index, self.revision, self.at = index, revision, time.monotonic()
        self.modules = {(m.namespace, m.name): m for m in index.modules}
        self.raw_manifests: dict[str, str] = {}  # as the store holds them (`stored_manifest`)
        self.manifests: dict[str, ModuleManifest] = {}  # by folder: a download asks for one version's many times


class StoreTransport(httpx.BaseTransport):
    """Answers the API's read routes from a store's repo."""

    def __init__(
        self,
        repo: str,
        *,
        transport: httpx.BaseTransport | None = None,
        check_version: bool = True,
        timeout: float = 600.0,
    ) -> None:
        self.repo = store_repo(repo)
        # A client of its own: the caller's `Authorization` is the registry's and never reaches the hub.
        self._hub = httpx.Client(
            transport=transport, follow_redirects=True,
            timeout=httpx.Timeout(timeout, connect=min(CONNECT_SECONDS, timeout)),
        )
        self._check_version = check_version
        self._lock = threading.Lock()
        self._reading: _Reading | None = None

    def close(self) -> None:
        self._hub.close()

    # ── The repo ──────────────────────────────────────────────────────────────

    def _url(self, revision: str, path: str) -> str:
        return f"{HUB}/datasets/{self.repo}/resolve/{revision}/{quote(path)}"

    def _get(self, revision: str, path: str) -> httpx.Response | None:
        """One file, or `None` where the repo has none by that name. The hub says 401 for a repo that is missing or
        private and cannot say which."""
        response = self._hub.get(self._url(revision, path))
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise RegistryError(
                response.status_code, f"the store {self.repo} did not give {path}", headers=response.headers
            )
        return response

    def _read(self) -> _Reading:
        with self._lock:
            if self._reading is None or time.monotonic() - self._reading.at > INDEX_SECONDS:
                self._reading = self._read_index()
            return self._reading

    def _read_index(self) -> _Reading:
        response = self._get("main", INDEX_FILE)
        if response is None:
            raise RegistryError(404, f"{self.repo} keeps no {INDEX_FILE}: it is not a registry's store")
        body = json.loads(response.content)
        # Before the models: a document of another shape would be refused by them for a reason that says nothing.
        if body.get("index_schema") != INDEX_SCHEMA:
            raise RegistryError(
                409, f"{self.repo} keeps an index of schema {body.get('index_schema')!r}, and this client reads "
                     f"{INDEX_SCHEMA}: upgrade just-dna-registry",
            )
        # The commit is on the hub's own answer, which may be a redirect to where the file is kept.
        commits = [r.headers[_COMMIT_HEADER] for r in (*response.history, response) if _COMMIT_HEADER in r.headers]
        return _Reading(CatalogIndex.model_validate(body), commits[0] if commits else "main")

    # ── What the index says ───────────────────────────────────────────────────

    def _module(self, reading: _Reading, namespace: str, name: str) -> IndexedModule:
        current = reading.index.namespace_aliases.get(namespace, namespace)
        module = reading.modules.get((current, name))
        if module is None:
            raise RegistryError(404, "module_not_found")
        return module

    def _version(self, reading: _Reading, namespace: str, name: str, version: str) -> tuple[str, IndexedVersion]:
        """The version's folder in the repo, and its entry."""
        current = reading.index.namespace_aliases.get(namespace, namespace)
        module = reading.modules.get((current, name))
        found = next((v for v in module.versions if v.version == version), None) if module is not None else None
        if found is None:
            raise RegistryError(404, "version_not_found")
        return f"{DATA_PREFIX}/{current}/{name}/{version}", found

    def _card(self, reading: _Reading, module: IndexedModule) -> dict[str, Any]:
        """The module's card with every field the API's has; what the index leaves out is `None`, unknown."""
        card = module.model_dump(mode="json", include=set(ModuleCard.model_fields))
        card |= dict.fromkeys(EXCLUDED_CARD_FIELDS)
        card["starred_by_me"] = False  # as for any anonymous reader
        if module.logo and module.latest_version:
            folder = f"{DATA_PREFIX}/{module.namespace}/{module.name}/{module.latest_version}"
            card["logo_url"] = self._url(reading.revision, f"{folder}/{module.logo}")
        return card

    def _summary(self, reading: _Reading, module: IndexedModule, version: IndexedVersion) -> dict[str, Any]:
        folder = f"{DATA_PREFIX}/{module.namespace}/{module.name}/{version.version}"
        return version.model_dump(mode="json", include=set(VersionSummary.model_fields)) | {
            "downloads": None, "manifest_url": self._url(reading.revision, f"{folder}/manifest.json"),
        }

    def _list(self, params: httpx.QueryParams) -> dict[str, Any]:
        asked = dict(params)
        page, per_page = self._page(asked)
        sort, group = asked.pop("sort", "name"), asked.pop("group", "all")
        if _flag(asked.pop("include_blacklisted", "false")):
            raise StoreCannotAnswer("list_modules(include_blacklisted=True)", "the store's index leaves them out")
        if group == "new":
            sort = "recent"
        for name, value, known in (("sort", sort, ("name", "recent")), ("group", group, _GROUPS)):
            if value not in known:
                raise StoreCannotAnswer(f"list_modules({name}={value!r})", "the store's index does not hold what it needs")
        for name in asked:
            if name not in _FILTERS:
                raise StoreCannotAnswer(f"list_modules({name}=…)", "the store's index cannot apply that filter")
        reading = self._read()
        if "namespace" in asked:
            asked["namespace"] = reading.index.namespace_aliases.get(asked["namespace"], asked["namespace"])
        found = [
            m for m in reading.index.modules
            # A namespace asked for by name shows its modules even where the default listing hides it.
            if m.latest_version is not None and (m.listed or "namespace" in asked)
            and _GROUPS[group](m) and all(_FILTERS[k](m, v) for k, v in asked.items())
        ]
        found.sort(key=lambda m: m.name)
        if sort == "recent":
            found.sort(key=lambda m: m.updated_at, reverse=True)
        found.sort(key=lambda m: not m.featured)
        window = found[(page - 1) * per_page : page * per_page]
        return {"items": [self._card(reading, m) for m in window], "total": len(found), "page": page, "per_page": per_page}

    @staticmethod
    def _page(asked: dict[str, str]) -> tuple[int, int]:
        page, per_page = int(asked.pop("page", 1)), int(asked.pop("per_page", 20))
        if page < 1 or not 1 <= per_page <= _MAX_PER_PAGE:
            raise RegistryError(422, f"page is 1 or more and per_page 1 to {_MAX_PER_PAGE}")
        return page, per_page

    # ── A version's own files ─────────────────────────────────────────────────

    def _manifest(self, reading: _Reading, folder: str, version: IndexedVersion) -> ModuleManifest:
        """The version's manifest. The one way to its files, so the format is asked about here."""
        if self._check_version:
            local = VersionInfo.local()
            message = compatibility_error(reading.index.server, local)
            if message is not None:
                raise VersionMismatchError(message, server=reading.index.server, client=local)
        if folder in reading.manifests:
            return reading.manifests[folder]
        response = self._get(reading.revision, f"{folder}/manifest.json")
        if response is None:
            raise RegistryError(404, f"the store {self.repo} holds no manifest.json for {folder}")
        manifest = ModuleManifest.model_validate_json(response.content)
        if not manifest.artifact.digest == version.artifact_digest == artifact_digest(manifest.artifact.files):
            raise IntegrityError(
                f"{folder}: the manifest's digest {manifest.artifact.digest} is not its files' or not the index's "
                f"({version.artifact_digest})"
            )
        reading.manifests[folder], reading.raw_manifests[folder] = manifest, response.text
        return manifest

    def _file(self, reading: _Reading, folder: str, manifest: ModuleManifest, name: str) -> bytes | None:
        """One file the manifest attests, checked against the hash it gives; `None` where the repo lacks it."""
        response = self._get(reading.revision, f"{folder}/{name}")
        if response is None:
            return None
        declared = attested_files(manifest)[name]
        if declared is not None and sha256_bytes(response.content) != declared:
            raise IntegrityError(f"{folder}/{name}: the store's file is not the one its manifest names")
        return response.content

    def _detail(self, namespace: str, name: str) -> dict[str, Any]:
        reading = self._read()
        module = self._module(reading, namespace, name)
        manifest, readme = None, ""
        if module.latest_version is not None:
            folder, version = self._version(reading, namespace, name, module.latest_version)
            manifest = self._manifest(reading, folder, version)
            if manifest.readme is not None:
                readme = (self._file(reading, folder, manifest, manifest.readme.name) or b"").decode("utf-8", "replace")
        card = self._card(reading, module)
        versions = [self._summary(reading, module, v) for v in module.versions]
        counted = dict.fromkeys(("downloads", "stars", "views", "review_count"), 0)
        detail = manifest_views.module_detail(
            ModuleCard.model_validate(card | counted), readme=readme, manifest=manifest,
            versions=[VersionSummary.model_validate(v | {"downloads": 0}) for v in versions],
        ).model_dump(mode="json")
        return detail | dict.fromkeys(counted) | {"versions": versions}

    def _tarball(self, reading: _Reading, folder: str, manifest: ModuleManifest) -> bytes:
        artifact = {f.name for f in manifest.artifact.files}

        def read(name: str) -> bytes | None:
            data = self._file(reading, folder, manifest, name)
            if data is None and name in artifact:
                raise IntegrityError(f"{folder}/{name}: the manifest names it and the store has none")
            return data

        return pack_version(manifest, reading.raw_manifests[folder], read)

    # ── Routes ────────────────────────────────────────────────────────────────

    @staticmethod
    def answers(method: str, path: str) -> bool:
        """Whether `path`, below the API's prefix, is a read this can answer."""
        parts = path.strip("/").split("/")
        if method != "GET":
            return False
        match parts:
            case ["version"] | ["modules"] | ["modules", _, _] | ["modules", _, _, "versions"]:
                return True
            case ["modules", _, _, "versions", _, "manifest" | "logs" | "download"]:
                return True
            case ["modules", _, _, "versions", _, "files", *rest]:
                return bool(rest)
        return False

    def _answer(self, path: str, params: httpx.QueryParams) -> Any:
        match path.strip("/").split("/"):
            case ["version"]:
                return self._read().index.server.model_dump(mode="json")
            case ["modules"]:
                return self._list(params)
            case ["modules", namespace, name]:
                return self._detail(namespace, name)
            case ["modules", namespace, name, "versions"]:
                page, per_page = self._page(dict(params))
                reading = self._read()
                module = self._module(reading, namespace, name)
                window = module.versions[(page - 1) * per_page : page * per_page]
                return {"items": [self._summary(reading, module, v) for v in window],
                        "total": len(module.versions), "page": page, "per_page": per_page}
            case ["modules", namespace, name, "versions", version, what, *rest]:
                reading = self._read()
                folder, entry = self._version(reading, namespace, name, version)
                manifest = self._manifest(reading, folder, entry)
                return self._version_answer(reading, folder, manifest, what, "/".join(rest), params)
        raise AssertionError(path)  # `answers` said yes to it

    def _version_answer(
        self, reading: _Reading, folder: str, manifest: ModuleManifest, what: str, rel: str, params: httpx.QueryParams
    ) -> Any:
        def entry(e: Any) -> dict[str, Any]:
            return {"name": e.name, "url": self._url(reading.revision, f"{folder}/{e.name}"),
                    "sha256": e.sha256, "size": e.size}

        if what == "manifest":
            return json.loads(reading.raw_manifests[folder])
        if what == "logs":
            return {"items": [entry(e) for e in manifest.logs]}
        if what == "download":
            if params.get("format") == "tarball":
                return self._tarball(reading, folder, manifest)
            return {"digest": manifest.artifact.digest, "files": [entry(f) for f in manifest.artifact.files]}
        data = self._file(reading, folder, manifest, rel) if rel in attested_files(manifest) else None
        if data is None:
            raise RegistryError(404, "file_not_found")
        return data

    def answer(self, method: str, path: str, params: httpx.QueryParams) -> httpx.Response:
        """The response the API would give `method path`, `path` being below its prefix."""
        if not self.answers(method, path):
            raise StoreCannotAnswer(
                f"{method} {path}",
                "a store is read-only" if method != "GET" else f"the store {self.repo} holds no answer to it",
            )
        body = self._answer(path, params)
        return httpx.Response(200, content=body) if isinstance(body, bytes) else httpx.Response(200, json=body)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self.answer(request.method, _below_api(request.url), request.url.params)


def _below_api(url: httpx.URL) -> str:
    """The path under `/api/v1`, wherever the registry is mounted."""
    return url.path.partition("/api/v1")[2]


class FallbackTransport(httpx.BaseTransport):
    """A registry, and the store its reads come from while it does not answer."""

    def __init__(self, base_url: str, registry: httpx.BaseTransport | None, store: StoreTransport) -> None:
        self._base = httpx.URL(base_url)
        # A client and not a bare transport, which would leave the environment's proxy settings unread.
        self._registry, self._store = httpx.Client(transport=registry), store
        self._ask_again_at = 0.0
        #: How many reads the store answered in the registry's place.
        self.answered = 0

    @property
    def on_store(self) -> bool:
        """Whether reads are being answered from the store now."""
        return time.monotonic() < self._ask_again_at

    def close(self) -> None:
        self._registry.close()
        self._store.close()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        ours = request.url.host == self._base.host and request.url.path.startswith(self._base.path)
        path = _below_api(request.url)
        if not ours or not self._store.answers(request.method, path):
            if ours and request.method != "GET" and self.on_store:
                # What this write rests on (the version check, the mode) may have been the store's answer and not the
                # registry's, and the registry may be back by now: another release, or another deployment.
                raise StoreCannotAnswer(
                    f"{request.method} {path}",
                    f"{self._base.host} did not answer a moment ago, its store is read-only, and nothing was sent",
                )
            return self._registry.send(request)
        if self.on_store:
            return self._from_store(request, path)
        response: httpx.Response | None = None
        failure: httpx.TransportError | None = None
        try:
            response = self._registry.send(request)  # the body too, so one lost halfway is a read not answered
        except httpx.TransportError as exc:
            failure = exc
        if failure is None and response is not None and response.status_code not in _NOT_ANSWERING:
            return response
        try:
            answer = self._from_store(request, path)
        except VersionMismatchError:
            raise
        except (httpx.TransportError, RegistryError) as exc:
            # The registry's failure is the one to report: the store only lacks what a registry would have.
            if failure is None and response is not None:
                return response
            assert failure is not None
            failure.add_note(f"its store {self._store.repo} did not answer either: {exc}")
            raise failure from exc
        why = type(failure).__name__ if failure is not None else f"HTTP {response.status_code if response else ''}"
        self._ask_again_at = time.monotonic() + RETRY_SECONDS
        _log.warning(
            "%s does not answer (%s); reading its store %s instead, which may be behind it and cannot be written to",
            self._base.host, why, self._store.repo,
        )
        return answer

    def _from_store(self, request: httpx.Request, path: str) -> httpx.Response:
        answer = self._store.answer(request.method, path, request.url.params)
        self.answered += 1
        return answer
