"""The catalog as one file: what a client reads when no registry answers (`docs/DECISIONS.md` D9).

A registry whose artifacts live in a HuggingFace dataset repo keeps `index.json` at the root of that repo. With it, and
nothing else running, a client lists the modules, finds each one's latest version and downloads and verifies it.

This module is the **contract**, so it lives in the base install and imports nothing from `services/`: the server writes
these models (`services/index_build.py`) and `registry-client` reads them. Public facts only, the ones an anonymous
reader of the API already gets. Counters (downloads, stars, views, reviews) are left out: they move on every read, and a
copy of one is a number that was true once. `EXCLUDED_CARD_FIELDS` and `EXCLUDED_VERSION_FIELDS` name every field left
out of the API's card and version entry, and a test holds the models to those, so a field either gains has to be placed.

**The index may be behind the catalog, and never ahead of the files.** It is written after them, in a commit of its own:
a publish stores its files, then its catalog row, and only then can an index be regenerated from the catalog. So a
version it names is there to download, and one published a moment ago may not be named yet. A hard delete is the exception:
its files go before the index follows.
"""

import hashlib
import json

from pydantic import BaseModel, Field

from just_dna_registry.models.api import CardStats, FactTablesInfo, LicensingInfo, ResolutionInfo, SpeciesInfo
from just_dna_registry.version import VersionInfo

#: Where the index sits in the repo, beside `data/` and outside every version's folder.
INDEX_FILE = "index.json"

#: The folder the versions are under: `data/{namespace}/{name}/{version}/`.
DATA_PREFIX = "data"

#: The shape of this document. It moves when a reader of the old shape would misread the new one, never for an added field.
INDEX_SCHEMA = 1

#: `ModuleCard` fields the index does not carry, and why.
EXCLUDED_CARD_FIELDS: dict[str, str] = {
    "downloads": "a counter",
    "stars": "a counter",
    "views": "a counter",
    "review_count": "a counter",
    "avg_rating": "a counter's mean",
    "starred_by_me": "about the caller, and the index has none",
    "logo_url": "a path on the API; `logo` names the file instead",
}


#: `VersionSummary` fields a version's entry does not carry, and why.
EXCLUDED_VERSION_FIELDS: dict[str, str] = {
    "downloads": "a counter",
    "manifest_url": "a path on the API; the manifest is `manifest.json` in the version's folder",
}


class IndexedVersion(BaseModel):
    """One published version. Its files are under `data/{namespace}/{name}/{version}/`, `manifest.json` among them."""

    version: str
    yanked: bool = Field(description="Withdrawn from listings and from `latest`; still downloadable, as on the API")
    artifact_digest: str
    content_signature: str | None = None
    published_at: str | None = None
    compiler_version: str | None = None
    commit: str | None = Field(
        default=None,
        description="A commit of the repo that holds this version's files as they are listed here, to pin it by; null "
                    "where none was recorded",
    )
    created_at: str = Field(description="When the registry first catalogued it, as on the API's version list")
    changelog: str
    genome_build: str | None = None
    species: SpeciesInfo = Field(default_factory=SpeciesInfo)
    compile_success: bool
    signed: bool = Field(description="Its manifest carries a signature over `artifact.digest`")
    needs_upgrade: bool
    resolution: ResolutionInfo
    toolchain: dict[str, str] | None = None
    digest_moved_by_toolchain: bool | None = None


class IndexedModule(BaseModel):
    """One module: its card as an anonymous reader sees it, without the counters, and every version."""

    namespace: str
    name: str
    title: str
    description: str
    short_description: str | None = None
    icon: str
    icon_set: str
    color: str
    logo: str | None = Field(default=None, description="The latest version's logo, as a file name in its folder")
    latest_version: str | None = Field(description="The newest version not yanked, or null when every one is")
    genome_build: str
    species: SpeciesInfo = Field(default_factory=SpeciesInfo, description="`unknown` in an index written before 0.44")
    license: str | None
    owner: str | None
    stats: CardStats
    created_at: str
    updated_at: str
    featured: bool
    curated: bool
    author_funding_url: str | None = None
    org_funding_url: str | None = None
    resolution: ResolutionInfo
    licensing: LicensingInfo
    facts: FactTablesInfo
    listed: bool = Field(
        description=(
            "Whether the registry's default listing shows it. False for a module with no live version, and on "
            "production for one in a test namespace: reachable by name, as on the API, and in no list"
        )
    )
    versions: list[IndexedVersion]


class CatalogIndex(BaseModel):
    """The whole catalog, regenerated from the registry's database and never patched."""

    index_schema: int = INDEX_SCHEMA
    generated_at: str
    server: VersionInfo = Field(
        description="What wrote it: `format` is what a reader's own just-dna-format must be compatible with"
    )
    namespace_aliases: dict[str, str] = Field(
        default_factory=dict, description="Every retired namespace name, and the current one it stands for"
    )
    modules: list[IndexedModule]

    def content_key(self) -> str:
        """A hash of what the index says, leaving out when it was said: two indexes of one catalog are equal here."""
        body = self.model_dump(mode="json", exclude={"generated_at"})
        return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def to_bytes(self) -> bytes:
        return self.model_dump_json(indent=1).encode("utf-8") + b"\n"
