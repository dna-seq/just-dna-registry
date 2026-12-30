"""
SQLite catalog schema and connection helper.

The DB is a *projection* of each version's `manifest.json` (the source of truth). Rows exist per
`(namespace, name, version)`, with denormalized module-level fields for the card grid and side
tables (`version_genes`, `version_categories`) for facet filters. SPEC §9.
"""

import json
import logging
import sqlite3
from pathlib import Path

from just_dna_format.manifest import ModuleManifest

from just_dna_registry.db.facets import UNJOINABLE_PHRASE, is_trusted, version_facets
from just_dna_registry.manifest_views import authored_tables, species

logger = logging.getLogger("registry.db")

SCHEMA: str = """
CREATE TABLE IF NOT EXISTS accounts (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE
);

-- A handle's history (0.28): every name an account gave up by renaming. A name is taken while it
-- is in `accounts.name` **or** here, and nothing frees it short of deleting the account, so an old
-- link, an old `owner` string and a stale session can never come to mean somebody else. No
-- constraint spans the two tables; the doors check both in one guarded statement.
CREATE TABLE IF NOT EXISTS account_aliases (
    name       TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    retired_at TEXT NOT NULL
);

-- A namespace's history (0.29): every name a namespace gave up by renaming, and the name it carries
-- now. Requests addressed to an alias land on `target`, and nothing frees an alias, so an install's
-- `registry://old/name@version`, a pinned URL or a CI publish can never come to mean somebody else's
-- namespace. A later rename re-points every alias of the old target, so a lookup is one hop.
CREATE TABLE IF NOT EXISTS namespace_aliases (
    name       TEXT PRIMARY KEY,
    target     TEXT NOT NULL,
    retired_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_keys (
    key        TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS namespaces (
    name        TEXT PRIMARY KEY,
    account_id  INTEGER NOT NULL REFERENCES accounts(id),
    featured    INTEGER NOT NULL DEFAULT 0,
    blacklisted INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS modules (
    id             INTEGER PRIMARY KEY,
    namespace      TEXT NOT NULL,
    name           TEXT NOT NULL,
    title          TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    -- The registry-held card subtitle (0.24, format 0.7 RM133). NULL means the module has no
    -- override and the card shows the authored `description`; '' is a deliberate blank one.
    short_description TEXT,
    icon           TEXT NOT NULL DEFAULT 'database',
    color          TEXT NOT NULL DEFAULT '#6435c9',
    genome_build   TEXT NOT NULL DEFAULT 'GRCh38',
    license        TEXT,
    owner          TEXT,
    readme         TEXT NOT NULL DEFAULT '',
    latest_version TEXT,
    downloads      INTEGER NOT NULL DEFAULT 0,
    stars          INTEGER NOT NULL DEFAULT 0,
    views          INTEGER NOT NULL DEFAULT 0,
    search_hits    INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL DEFAULT '',
    updated_at     TEXT NOT NULL DEFAULT '',
    -- This module's own featured flag (D13). Not named `featured`: a listing answers that name for "this or its
    -- namespace's", and sqlite3.Row gives the first column of a name.
    module_featured INTEGER NOT NULL DEFAULT 0,
    UNIQUE(namespace, name)
);

CREATE TABLE IF NOT EXISTS versions (
    id              INTEGER PRIMARY KEY,
    module_id       INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    version         TEXT NOT NULL,
    digest          TEXT NOT NULL,
    content_hash    TEXT NOT NULL DEFAULT '',   -- name-independent data-input signature (dedup)
    manifest_json   TEXT NOT NULL,
    compile_success INTEGER NOT NULL DEFAULT 0,
    yanked          INTEGER NOT NULL DEFAULT 0,
    needs_upgrade   INTEGER NOT NULL DEFAULT 0,
    downloads       INTEGER NOT NULL DEFAULT 0,
    changelog       TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL DEFAULT '',
    published_by    INTEGER REFERENCES accounts(id),   -- authoring account (RBAC own-scoping + funding)
    store_commit    TEXT,   -- a commit of an `hf` store that holds this version's files as catalogued; NULL: none recorded
    own_checks      TEXT,   -- `manifest_views.OwnChecks`: the check records our own runs wrote; NULL: published before 0.42
    drafted_from    TEXT,   -- `manifest_views.DraftedFrom`: what the authored tables were drafted from; NULL: not read yet
    UNIQUE(module_id, version)
);

CREATE TABLE IF NOT EXISTS version_genes (
    version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    gene       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS version_categories (
    version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    category   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS module_stars (
    module_id  INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    PRIMARY KEY (module_id, account_id)
);

CREATE TABLE IF NOT EXISTS namespace_members (
    namespace  TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    role       TEXT NOT NULL DEFAULT 'member',   -- owner|admin|member (0.9.0; was owner|contributor)
    PRIMARY KEY (namespace, account_id)
);

-- Org membership (0.9.0): a user's role in an org account (type='org'). Cascades to every namespace
-- the org owns. Effective namespace role = highest of {this cascade, an explicit namespace_members
-- grant}. `org_id` must be a type='org' account (app-enforced, matching the codebase's no-CHECK style).
CREATE TABLE IF NOT EXISTS org_members (
    org_id     INTEGER NOT NULL REFERENCES accounts(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    role       TEXT NOT NULL DEFAULT 'member',   -- owner|admin|member
    PRIMARY KEY (org_id, account_id)
);

-- Reviews/audits (0.8.0): registry-layer social data ABOUT a published version — never part of
-- the module manifest (that stays immutable/content-addressed). Anyone authenticated posts one per
-- (version, account); a namespace owner may `highlighted` the good ones (SO accepted-answer style),
-- which is what the `curated` listing group keys on. `verdict` is the optional audit tier.
CREATE TABLE IF NOT EXISTS reviews (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id    INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    version      TEXT NOT NULL,
    account_id   INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    rating       INTEGER NOT NULL,
    verdict      TEXT,
    notes        TEXT,
    highlighted  INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT '',
    updated_at   TEXT NOT NULL DEFAULT '',
    UNIQUE (module_id, version, account_id)
);

-- Format 0.8's ClinVar tiers per version (0.28, RM300): distinct variants per `clin_sig` tier, every
-- tier upstream counts, zeros included. A version with **no rows here** was compiled before 0.8 and is
-- *not counted*, which is not the same as zero of each; the `?clin_sig=` facet never matches it.
-- Over authored `variants.csv` only.
CREATE TABLE IF NOT EXISTS version_clin_sig (
    version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    tier       TEXT NOT NULL,
    variants   INTEGER NOT NULL,
    PRIMARY KEY (version_id, tier)
);

-- The variant-level catalog (0.31): what each module's latest version says about each variant, read
-- from its stored parquets (`services/claims.py`). A projection, rebuildable from storage; in this DB,
-- not beside it, so a revert, a cascade and an id reuse all keep it consistent (the critic's item 7).
CREATE TABLE IF NOT EXISTS version_claims (
    version_id        INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    kind              TEXT NOT NULL,     -- weight | pharm | heteroplasmy | haplotype
    variant_key       TEXT NOT NULL,
    rsid              TEXT,
    genome_build      TEXT,
    genotype          TEXT,              -- normalised `A/G`, alleles sorted; NULL where the table has none
    effect_allele     TEXT,
    direction         TEXT,              -- risk | protective | neutral, or NULL: not comparable
    direction_source  TEXT,              -- direction | state | NULL
    weight            REAL,
    trait_efo_id      TEXT,
    clin_sig          TEXT,
    stat_significance TEXT,
    gene              TEXT,              -- authored, never assigned by position
    haplotype         TEXT,              -- a haplotype row's name (`*4`, `e4`), 0.32
    ref               TEXT               -- the row's reference allele; NULL: the row has no position (0.44)
);
CREATE TABLE IF NOT EXISTS claim_aliases (
    version_id   INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    alias        TEXT NOT NULL,          -- an rsID, a VRS id, or `chrom:start:ref:alt`
    variant_key  TEXT NOT NULL,
    genome_build TEXT
);
CREATE TABLE IF NOT EXISTS version_pgs (
    version_id   INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    pgs_id       TEXT NOT NULL,
    trait_efo_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_versions_module ON versions(module_id);
CREATE INDEX IF NOT EXISTS idx_version_claims_key ON version_claims(variant_key);
CREATE INDEX IF NOT EXISTS idx_version_claims_version ON version_claims(version_id);
CREATE INDEX IF NOT EXISTS idx_version_claims_gene ON version_claims(gene);
CREATE INDEX IF NOT EXISTS idx_claim_aliases_alias ON claim_aliases(alias);
CREATE INDEX IF NOT EXISTS idx_claim_aliases_version ON claim_aliases(version_id);
CREATE INDEX IF NOT EXISTS idx_version_pgs ON version_pgs(pgs_id);
CREATE INDEX IF NOT EXISTS idx_version_genes ON version_genes(gene);
CREATE INDEX IF NOT EXISTS idx_version_categories ON version_categories(category);
CREATE INDEX IF NOT EXISTS idx_namespace_members_account ON namespace_members(account_id);
CREATE INDEX IF NOT EXISTS idx_org_members_account ON org_members(account_id);
CREATE INDEX IF NOT EXISTS idx_reviews_module ON reviews(module_id);
CREATE INDEX IF NOT EXISTS idx_account_aliases_account ON account_aliases(account_id);
CREATE INDEX IF NOT EXISTS idx_namespace_aliases_target ON namespace_aliases(target);
"""


class Connection(sqlite3.Connection):
    """A connection whose failed commit leaves nothing behind (0.38.4).

    SQLite keeps a transaction open when its COMMIT meets a reader past `busy_timeout`, and goes on holding
    PENDING, which refuses every read and write on every *other* connection until this one commits again. On the
    serving process that was whenever the next counted request came, and that commit also landed the write its
    own caller had been told failed.
    """

    def commit(self) -> None:
        try:
            super().commit()
        except sqlite3.OperationalError:
            self.rollback()
            raise


def connect(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with row access by name and foreign keys enabled."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, factory=Connection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")  # wait out brief write contention (threadpool publishes)
    # Never spill a transaction's pages to the file before it commits (0.38.1). In rollback-journal mode a
    # writer holding RESERVED leaves readers alone, but one whose dirty pages outgrow the cache (2 MB by
    # default) spills them and holds EXCLUSIVE until commit: a large module's claims (~50k rows) then shut out
    # every read on another connection for the rest of a write that a busy sweep stretches past the timeout
    # (0.38.0's production sweep). Unspilled, readers wait only for the commit itself; the cost is memory.
    conn.execute("PRAGMA cache_spill = OFF")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create tables if they do not exist, then run lightweight column migrations."""
    conn.executescript(SCHEMA)
    _migrate(conn)
    # Cards a release before 0.45.3 left describing another version than their latest (S53).
    corrected = describe_latest(conn)
    if corrected:
        logger.warning("%d module card(s) described another version than their latest one; corrected", corrected)
    conn.commit()


def _migrate(conn: sqlite3.Connection) -> None:
    """Idempotent, additive migrations for existing DBs (the live catalog has data)."""
    acct_cols = {row["name"] for row in conn.execute("PRAGMA table_info(accounts)").fetchall()}
    if "install_id" not in acct_cols:
        conn.execute("ALTER TABLE accounts ADD COLUMN install_id TEXT")
    # Account profile (0.8.0): `email` (private contact/identity, not yet an auth factor),
    # `display_name` (human name, distinct from the `name` handle), and a GitHub-style `type`
    # discriminator (`user`|`org`) so a single identity primitive can be a person or an organization.
    if "email" not in acct_cols:
        conn.execute("ALTER TABLE accounts ADD COLUMN email TEXT")
    if "display_name" not in acct_cols:
        conn.execute("ALTER TABLE accounts ADD COLUMN display_name TEXT")
    if "avatar_url" not in acct_cols:
        conn.execute("ALTER TABLE accounts ADD COLUMN avatar_url TEXT")  # userpic (public, http(s))
    if "type" not in acct_cols:
        conn.execute("ALTER TABLE accounts ADD COLUMN type TEXT NOT NULL DEFAULT 'user'")
    if "funding_url" not in acct_cols:
        # Donation/funding link (0.9.0), public http(s). Used for both an author's and an org's
        # link (same column, different account rows). Surfaced on module cards.
        conn.execute("ALTER TABLE accounts ADD COLUMN funding_url TEXT")
    if "site_admin" not in acct_cols:
        # Registry-wide admin (0.28): acts as `owner` on every *existing* namespace and org, so an
        # operator can yank, amend, publish and grant members over HTTP without the owner's key —
        # the lost-key case. Hard delete is not in it: that stays the ops CLI on production.
        conn.execute("ALTER TABLE accounts ADD COLUMN site_admin INTEGER NOT NULL DEFAULT 0")
    # One account per install-id / per email (NULLs are exempt — admin-made or profile-less accounts).
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_accounts_install_id "
        "ON accounts(install_id) WHERE install_id IS NOT NULL"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_accounts_email "
        "ON accounts(email) WHERE email IS NOT NULL"
    )

    version_cols = {row["name"] for row in conn.execute("PRAGMA table_info(versions)").fetchall()}
    if "claims_projector" not in version_cols:
        # The variant-level catalog (0.31): which projector wrote this version's claims, NULL when none
        # has (not projected is not "no claims"); compared by version on a backfill, as `upgrade` does.
        conn.execute("ALTER TABLE versions ADD COLUMN claims_projector TEXT")
    claim_cols = {row["name"] for row in conn.execute("PRAGMA table_info(version_claims)").fetchall()}
    if "haplotype" not in claim_cols:
        # 0.32 (S32): a haplotype claim names its haplotype. Rows a projector 1 wrote keep NULL until
        # `registry project-claims` re-projects them (PROJECTOR_VERSION 2).
        conn.execute("ALTER TABLE version_claims ADD COLUMN haplotype TEXT")
    if "ref" not in claim_cols:
        # 0.44 (RM533): NULL on what an older projector wrote until `registry project-claims` (PROJECTOR_VERSION 3).
        conn.execute("ALTER TABLE version_claims ADD COLUMN ref TEXT")

    ns_cols = {row["name"] for row in conn.execute("PRAGMA table_info(namespaces)").fetchall()}
    if "featured" not in ns_cols:
        conn.execute("ALTER TABLE namespaces ADD COLUMN featured INTEGER NOT NULL DEFAULT 0")
    if "blacklisted" not in ns_cols:
        conn.execute("ALTER TABLE namespaces ADD COLUMN blacklisted INTEGER NOT NULL DEFAULT 0")

    mod_cols = {row["name"] for row in conn.execute("PRAGMA table_info(modules)").fetchall()}
    # 0.6.0 community/discovery counters (all mirror the existing `downloads` column pattern).
    if "stars" not in mod_cols:
        conn.execute("ALTER TABLE modules ADD COLUMN stars INTEGER NOT NULL DEFAULT 0")
    if "views" not in mod_cols:
        conn.execute("ALTER TABLE modules ADD COLUMN views INTEGER NOT NULL DEFAULT 0")
    if "search_hits" not in mod_cols:
        conn.execute("ALTER TABLE modules ADD COLUMN search_hits INTEGER NOT NULL DEFAULT 0")
    if "created_at" not in mod_cols:
        # First-publish stamp, distinct from `updated_at` (which advances on every republish).
        conn.execute("ALTER TABLE modules ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")

    if "short_description" not in mod_cols:
        # 0.24: the registry-held override of the card subtitle (format 0.7, RM133). Nullable rather
        # than `NOT NULL DEFAULT ''`, because *no override* and *an override that is blank* are two
        # states a reader has to tell apart — the first shows `description`, the second shows nothing.
        conn.execute("ALTER TABLE modules ADD COLUMN short_description TEXT")
    if "module_featured" not in mod_cols:
        conn.execute("ALTER TABLE modules ADD COLUMN module_featured INTEGER NOT NULL DEFAULT 0")

    ver_cols = {row["name"] for row in conn.execute("PRAGMA table_info(versions)").fetchall()}
    if "needs_upgrade" not in ver_cols:
        # Set by the `revalidate` audit when a version no longer satisfies the current contract.
        conn.execute("ALTER TABLE versions ADD COLUMN needs_upgrade INTEGER NOT NULL DEFAULT 0")
    if "downloads" not in ver_cols:  # 0.6.0 per-version download counter
        conn.execute("ALTER TABLE versions ADD COLUMN downloads INTEGER NOT NULL DEFAULT 0")
    if "published_by" not in ver_cols:  # 0.9.0 authoring account (RBAC own-scoping + author funding)
        conn.execute("ALTER TABLE versions ADD COLUMN published_by INTEGER REFERENCES accounts(id)")
    if "store_commit" not in ver_cols:  # 0.41 (D9): which commit of an `hf` store holds the version's files
        conn.execute("ALTER TABLE versions ADD COLUMN store_commit TEXT")
    if "own_checks" not in ver_cols:  # 0.42 (RM613): which check records this registry's own runs wrote
        conn.execute("ALTER TABLE versions ADD COLUMN own_checks TEXT")
    if "drafted_from" not in ver_cols:  # 0.43 (S24): `registry project-drafted` fills it for what is already published
        conn.execute("ALTER TABLE versions ADD COLUMN drafted_from TEXT")
    if "content_hash" not in ver_cols:
        # Name-independent content signature (0.9.1): gates cross-name republish dedup on publish.
        conn.execute("ALTER TABLE versions ADD COLUMN content_hash TEXT NOT NULL DEFAULT ''")
    # Backfill anything still empty from the manifest, on every startup rather than only on the
    # column's first appearance — the 0.9.1 one-shot block above has already run on any migrated DB,
    # so a guarded backfill there would never fire again.
    #
    # 0.11 replaced the registry's own manifest-inputs Merkle root with the compiler's canonical
    # row-level `content_signature`, which the compiler now stamps onto the manifest itself. Rows
    # compiled under 0.5 carry it and are free to backfill from here. Rows that predate it cannot be:
    # the new algorithm reads the authored CSVs, which live in storage, and this function holds only
    # a connection. They keep `''` — the sentinel `find_versions_by_content` filters out — until an
    # operator runs `registry rederive-signatures --apply`, which has the storage backend, can report
    # a per-row failure, and is a deliberate act rather than a side effect of starting the server.
    for row in conn.execute(
        "SELECT id, manifest_json FROM versions WHERE content_hash = ''"
    ).fetchall():
        signature = ModuleManifest.model_validate_json(row["manifest_json"]).content_signature
        if signature:
            conn.execute(
                "UPDATE versions SET content_hash = ? WHERE id = ?", (signature, row["id"])
            )
    # Indexed here (not in SCHEMA) so it is created only after the column exists on migrated DBs.
    conn.execute("CREATE INDEX IF NOT EXISTS idx_versions_content ON versions(content_hash)")

    _migrate_0_11_facets(conn, ver_cols)
    _migrate_0_11_3_trust(conn)
    _migrate_0_17_fact_tables(conn, ver_cols)
    _migrate_0_28_clin_sig(conn)
    _migrate_0_44_species(conn, ver_cols)
    _migrate_0_46_authored_tables(conn, ver_cols)

    # 0.6.0 namespace membership: seed each existing single-owner namespace as an `owner` member,
    # so the new membership check (which supersedes single-owner) sees no disruption. Idempotent.
    conn.execute(
        "INSERT OR IGNORE INTO namespace_members(namespace, account_id, role) "
        "SELECT name, account_id, 'owner' FROM namespaces"
    )
    # 0.9.0 RBAC role rename: contributor → member. Old contributors could amend/yank ANY version;
    # `member` is own-only. Re-grant `admin` to preserve broad rights. Idempotent. See docs/UPGRADE.md.
    conn.execute("UPDATE namespace_members SET role = 'member' WHERE role = 'contributor'")


#: 0.11 per-version facets, projected out of `manifest.json` so listings can filter on them in SQL.
#: Everything else the 0.5 manifest gained — `resolution_signature`, `resolution_sources`, the full
#: `sources` licence lists, the `frequency`/`gene_metrics`/`literature` blocks — stays in
#: `manifest_json` and surfaces through the detail endpoint's inline manifest, the way `authorship`
#: and `panel` already do. A column is for something you filter or sort by; the rest is payload.
_V011_COLUMNS: tuple[tuple[str, str], ...] = (
    ("resolution_mode", "TEXT"),                          # 'strict' | 'best_effort' | NULL
    ("fully_resolved", "INTEGER NOT NULL DEFAULT 0"),
    ("trusted", "INTEGER"),                               # NULLABLE — see below
    ("vrs_alleles", "INTEGER NOT NULL DEFAULT 0"),
    ("vrs_identified", "INTEGER NOT NULL DEFAULT 0"),
    ("commercial_use", "INTEGER"),                        # tri-state 1/0/NULL
    ("redistribution", "INTEGER"),                        # tri-state 1/0/NULL
    ("share_alike", "INTEGER NOT NULL DEFAULT 0"),
)

#: 0.17 (format 0.6) per-version facets: which derived fact tables a version carries, and whether it
#: declared what its weights mean. Same rule as `_V011_COLUMNS` above — a column is for something you
#: filter by, and the counts and lists that make each table *interpretable* stay in `manifest_json`
#: and surface on the detail endpoint.
#:
#: **Plain booleans rather than tri-state, and that is correct here for once.** The licence columns
#: beside them are `NULL`-able because "this source's terms could not be established" is a real third
#: state. Presence of a fact table is not like that: either the compile had the table or it did not,
#: and a manifest that predates the block is a manifest whose module carried no such table — the
#: block did not exist to be omitted. So `0` is honest for a legacy row in a way it would not be for
#: `commercial_use`, and in a way `positional_rows` deliberately is not (see `db/facets.py`).
#:
#: The five RM44/S31/S33 counters are stored **nullable with no default**, which is the opposite
#: choice from the booleans above and is the whole point. `NOT NULL DEFAULT 0` would stamp "this
#: module has no positional rows" across every version compiled before 0.6 — a false statement about
#: a 1,482-row PGx artifact, and precisely the vacuous-`fully_resolved` defect these fields exist to
#: close. `NULL` means *not measured*, exactly as it does in the manifest.
_V017_COLUMNS: tuple[tuple[str, str], ...] = (
    ("has_gene_validity", "INTEGER NOT NULL DEFAULT 0"),
    ("has_clinical_assertions", "INTEGER NOT NULL DEFAULT 0"),
    ("has_gwas_effects", "INTEGER NOT NULL DEFAULT 0"),
    ("has_frequencies", "INTEGER NOT NULL DEFAULT 0"),
    ("weighting_declared", "INTEGER NOT NULL DEFAULT 0"),
    ("resolution_subjects", "INTEGER"),
    ("positional_rows", "INTEGER"),
    ("positional_rows_placed", "INTEGER"),
    ("expanded_keys", "INTEGER"),
    ("expanded_rows", "INTEGER"),
)


def _migrate_0_11_facets(conn: sqlite3.Connection, ver_cols: set[str]) -> None:
    """Add and backfill the 0.5-manifest facets.

    Unlike the content-signature re-derivation, this backfill reads `manifest_json` and nothing else
    — no storage, no network — which is exactly why it can live in a migration while that one cannot.

    `trusted` is deliberately nullable. A pre-0.5 manifest has `resolution_mode=None` and
    `fully_resolved=False`, so `NOT NULL DEFAULT 0` would stamp "untrusted" across the entire existing
    catalog on the day this ships. `NULL` means *predates the contract*, which the API renders as "—"
    rather than as a judgement.
    """
    added = [name for name, decl in _V011_COLUMNS if name not in ver_cols]
    for name, decl in _V011_COLUMNS:
        if name not in ver_cols:
            conn.execute(f"ALTER TABLE versions ADD COLUMN {name} {decl}")
    if added:
        for row in conn.execute("SELECT id, manifest_json FROM versions").fetchall():
            facets = version_facets(ModuleManifest.model_validate_json(row["manifest_json"]))
            # Its own columns only: a later release's are added, and filled, by that release's migration below.
            facets = {k: v for k, v in facets.items() if k in {name for name, _ in _V011_COLUMNS}}
            conn.execute(
                "UPDATE versions SET " + ", ".join(f"{k} = ?" for k in facets) + " WHERE id = ?",
                (*facets.values(), row["id"]),
            )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_versions_trusted ON versions(trusted)")


def _migrate_0_17_fact_tables(conn: sqlite3.Connection, ver_cols: set[str]) -> None:
    """Add and backfill the format-0.6 fact-table facets.

    Reads `manifest_json` only — no storage, no network — which is what makes it a migration rather
    than an ops command, and it is idempotent: the backfill runs on the columns' first appearance and
    the values are a pure function of a manifest that never changes.

    **Nothing here re-judges anything**, unlike `_migrate_0_11_3_trust`. Every existing row backfills
    to `0` because a pre-0.6 manifest carries none of these blocks, and that is not a downgrade: the
    modules genuinely have no `gwas_effects.csv`, since the table did not exist when they were
    compiled. The columns become non-zero as versions are published or recompiled onto 0.6.
    """
    added = [name for name, decl in _V017_COLUMNS if name not in ver_cols]
    for name, decl in _V017_COLUMNS:
        if name not in ver_cols:
            conn.execute(f"ALTER TABLE versions ADD COLUMN {name} {decl}")
    if added:
        for row in conn.execute("SELECT id, manifest_json FROM versions").fetchall():
            facets = version_facets(ModuleManifest.model_validate_json(row["manifest_json"]))
            columns = {k: v for k, v in facets.items() if k in {n for n, _ in _V017_COLUMNS}}
            conn.execute(
                "UPDATE versions SET " + ", ".join(f"{k} = ?" for k in columns) + " WHERE id = ?",
                (*columns.values(), row["id"]),
            )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_versions_gwas_effects ON versions(has_gwas_effects)"
    )


def clin_sig_rows(manifest_json: str) -> list[tuple[str, int]]:
    """`(tier, variants)` from a stored manifest's `stats.clin_sig_variant_counts`; empty when it was
    compiled before 0.8 (not counted). Read field by field, so an unrelated defect elsewhere in an old
    manifest cannot withhold it."""
    stats = json.loads(manifest_json).get("stats") or {}
    counts = stats.get("clin_sig_variant_counts") or {}
    return [(tier, int(n)) for tier, n in sorted(counts.items())]


def _migrate_0_28_clin_sig(conn: sqlite3.Connection) -> None:
    """Fill `version_clin_sig` for any version that has none. Idempotent and storage-free: a version
    compiled before 0.8 yields no rows and is read again at the next start, which costs one JSON parse
    each until `registry upgrade` recompiles it onto 0.8."""
    for row in conn.execute(
        "SELECT id, manifest_json FROM versions "
        "WHERE id NOT IN (SELECT DISTINCT version_id FROM version_clin_sig)"
    ).fetchall():
        conn.executemany(
            "INSERT INTO version_clin_sig(version_id, tier, variants) VALUES (?, ?, ?)",
            [(row["id"], tier, n) for tier, n in clin_sig_rows(row["manifest_json"])],
        )


def describe_latest(conn: sqlite3.Connection, module_id: int | None = None) -> int:
    """Write each module card's manifest fields from the manifest of its `latest_version`; returns the cards changed.

    The one place they are written after a module's first publish (S53): a card taken from whichever version was
    published last showed a patch to an older line, its licence included, beside the current version's number. The
    readme is not here, because its text is in no manifest. A module with no version left to describe keeps its card.
    """
    display = "json_extract(v.manifest_json, '$.display.{0}')"
    fields = {
        "title": f"COALESCE({display.format('title')}, modules.title)",
        "description": f"COALESCE({display.format('description')}, '')",
        "icon": f"COALESCE({display.format('icon')}, modules.icon)",
        "color": f"COALESCE({display.format('color')}, modules.color)",
        "genome_build": "COALESCE(json_extract(v.manifest_json, '$.genome_build'), modules.genome_build)",
        "license": "json_extract(v.manifest_json, '$.license')",
        "owner": "json_extract(v.manifest_json, '$.owner')",
    }
    columns = ", ".join(fields)
    latest = (f"(SELECT {', '.join(fields.values())} FROM versions v "
              "WHERE v.module_id = modules.id AND v.version = modules.latest_version)")
    return conn.execute(
        f"UPDATE modules SET ({columns}) = {latest} "
        "WHERE EXISTS (SELECT 1 FROM versions v WHERE v.module_id = modules.id AND v.version = modules.latest_version) "
        f"AND (?1 IS NULL OR id = ?1) AND ({columns}) IS NOT {latest}",
        (module_id,),
    ).rowcount


def _migrate_0_44_species(conn: sqlite3.Connection, ver_cols: set[str]) -> None:
    """Add `versions.species`, the NCBI taxon `?species=` filters on, and fill it from the manifests.

    Nullable with no default: NULL is *cannot say* and matches nothing, where a default of 9606 would make a module
    of an unknown organism match human. A NULL is read again at every start, because upstream's table of assemblies
    grows: a build it learns later names a taxon then."""
    if "species" not in ver_cols:
        conn.execute("ALTER TABLE versions ADD COLUMN species INTEGER")
    for row in conn.execute("SELECT id, manifest_json FROM versions WHERE species IS NULL").fetchall():
        taxon = species(ModuleManifest.model_validate_json(row["manifest_json"])).species
        if taxon is not None:
            conn.execute("UPDATE versions SET species = ? WHERE id = ?", (taxon, row["id"]))


def _migrate_0_46_authored_tables(conn: sqlite3.Connection, ver_cols: set[str]) -> None:
    """Add the flags for format 0.16's cited facts and ancestry panels, filled from the manifests on first appearance.

    `0` is honest for an older version, as for the 0.17 flags: the tables did not exist to be omitted."""
    columns = [f"has_{table}" for table in authored_tables(None)]
    if set(columns) <= ver_cols:
        return
    for name in columns:
        if name not in ver_cols:
            conn.execute(f"ALTER TABLE versions ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0")
    for row in conn.execute("SELECT id, manifest_json FROM versions").fetchall():
        held = authored_tables(ModuleManifest.model_validate_json(row["manifest_json"]))
        if any(held.values()):
            conn.execute("UPDATE versions SET " + ", ".join(f"{name} = ?" for name in columns) + " WHERE id = ?",
                         (*map(int, held.values()), row["id"]))


def _migrate_0_11_3_trust(conn: sqlite3.Connection) -> None:
    """Re-project `trusted` where 0.11.3 changed the rule out from under a stored value.

    A migration is required and a re-publish is not: the manifests are correct and immutable, only
    our *reading* of them moved. `_migrate_0_11_facets` cannot do it — it backfills solely on the
    columns' first appearance, so on any DB that has already migrated it will never fire again.

    Two populations, and the predicates are written so each row stops matching once fixed, which is
    what makes this idempotent without a marker table:

    * `trusted = 1` with no `resolution_mode` — trust granted by `fully_resolved` being `all()` over a
      `variants.csv` that does not exist. Becomes `False` (the compiler warned) or `NULL` (it did not).
    * any row carrying the positional-joinability warning and not already `0`. The `LIKE` is a cheap
      prefilter over `manifest_json`, not the decision: `is_trusted` re-derives from the parsed
      manifest, so this stays the single derivation and cannot drift from the publish path. It is
      bound from `UNJOINABLE_PHRASE` rather than spelled again here, so the prefilter cannot go
      looking for one string while the verdict keys off another.

    Deliberately narrow rather than a whole-catalog re-projection. Rows this release did not affect
    are not rewritten, so the migration cannot quietly repair — or quietly damage — anything else.
    """
    rows = conn.execute(
        """
        SELECT id, manifest_json FROM versions
         WHERE (trusted = 1 AND resolution_mode IS NULL)
            OR (manifest_json LIKE ? AND (trusted IS NULL OR trusted != 0))
        """,
        (f"%{UNJOINABLE_PHRASE}%",),
    ).fetchall()
    if not rows:
        return
    for row in rows:
        verdict = is_trusted(ModuleManifest.model_validate_json(row["manifest_json"]))
        conn.execute(
            "UPDATE versions SET trusted = ? WHERE id = ?",
            (None if verdict is None else int(verdict), row["id"]),
        )
    logger.info("0.11.3: re-projected `trusted` for %d version(s).", len(rows))
