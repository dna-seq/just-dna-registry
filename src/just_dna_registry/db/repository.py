"""
Data-access layer over the SQLite catalog. Raw SQL lives here; higher layers map rows to API
models. Everything is a projection of `manifest.json`, so ingest rebuilds rows from a manifest.
"""

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from just_dna_format.identity import latest as latest_version
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.db.counts import Counts
from just_dna_registry.db.facets import version_facets
from just_dna_registry.db.schema import connect
from just_dna_registry.permissions import higher_role
from just_dna_registry.version import HUMAN

_SORT_SQL: dict[str, str] = {
    "downloads": "m.downloads DESC, m.name ASC",
    "recent": "m.updated_at DESC, m.name ASC",
    "name": "m.name ASC",
    "stars": "m.stars DESC, m.name ASC",
    "popular": "(m.views + m.search_hits) DESC, m.name ASC",
}


class HandleReserved(ValueError):
    """A handle an account gave up by renaming (0.28). It stays that account's for good, so a door
    that would hand it to anyone else, or mint it afresh, refuses and names the current handle."""

    def __init__(self, name: str, current: str) -> None:
        super().__init__(f"{name!r} was renamed to {current!r}")
        self.name = name
        self.current = current


class NamespaceReserved(ValueError):
    """A namespace name that was renamed away from (0.29): it stays an alias of `current` for good."""

    def __init__(self, name: str, current: str) -> None:
        super().__init__(f"namespace {name!r} was renamed to {current!r}")
        self.name = name
        self.current = current


class NamespaceChanged(RuntimeError):
    """A version landed under a namespace while it was being renamed (0.29); nothing moved."""

    def __init__(self, namespace: str, versions: list[str]) -> None:
        what = f"gained {', '.join(versions)}" if versions else "was renamed or removed"
        super().__init__(f"{namespace} {what} during the rename")
        self.versions = versions


#: The `target` of an alias whose namespace was freed (deleted, purged, its account removed): the old
#: name stays reserved and resolves to nothing, so an old link 404s rather than reaching whoever claims
#: the freed name next (0.29).
_FREED = ""

#: The same guard for `namespaces.name` (0.29): every door that claims a namespace refuses a name
#: that is now an alias of another, in the statement that writes it.
_NOT_A_NAMESPACE_ALIAS = "NOT EXISTS (SELECT 1 FROM namespace_aliases WHERE name = ?)"

#: The guard every door that writes `accounts.name` puts on its own statement: no constraint spans
#: `accounts` and `account_aliases`, so the check and the write are one statement, never a read and
#: a later write another thread can slip between.
_NOT_AN_ALIAS = "NOT EXISTS (SELECT 1 FROM account_aliases WHERE name = ?)"


#: SQL over a `reviews r` row and its `modules m`: the reviewer holds no role on the module's namespace
#: (0.32, S33). The same reach `api.deps.effective_role` grants, read at query time: a per-namespace grant,
#: the owning account itself, membership of an owning **org** (the cascade), or site admin (owner on every
#: claimed namespace). The 0.8.0 rule, "curation must come from outside", enforced where `curated` is
#: counted; a test holds it equal to `effective_role` over every reviewer and namespace.
OUTSIDE_REVIEWER = (
    "NOT EXISTS (SELECT 1 FROM namespace_members nm WHERE nm.namespace = m.namespace AND nm.account_id = r.account_id) "
    "AND NOT EXISTS (SELECT 1 FROM namespaces ns WHERE ns.name = m.namespace AND ("
    "ns.account_id = r.account_id "
    "OR EXISTS (SELECT 1 FROM accounts o JOIN org_members om ON om.org_id = o.id "
    "WHERE o.id = ns.account_id AND o.type = 'org' AND om.account_id = r.account_id) "
    "OR EXISTS (SELECT 1 FROM accounts a WHERE a.id = r.account_id AND a.site_admin = 1)))"
)

#: SQL over a `reviews r` row and its `modules m`: a review that makes its module curated (0.32). The owner
#: highlighted it, its verdict is `verified`, and its reviewer is outside the namespace (`OUTSIDE_REVIEWER`).
#: A highlighted `concerns` or `rejected` review is the owner pinning a critique, and a rating with no verdict
#: asserts nothing was checked, so neither curates; both stay in the review list. The one definition the card,
#: `?group=curated` and `catalog_stats` all read.
CURATING_REVIEW = f"r.highlighted = 1 AND r.verdict = 'verified' AND {OUTSIDE_REVIEWER}"


_CLAIM_COLUMNS = (
    "version_id", "kind", "variant_key", "rsid", "genome_build", "genotype", "effect_allele", "direction",
    "direction_source", "weight", "trait_efo_id", "clin_sig", "stat_significance", "gene", "haplotype",
    "ref",
)


def _insert_rows(conn: sqlite3.Connection, table: str, columns: tuple[str, ...], rows: list[tuple]) -> None:
    """Insert `rows` as multi-row `VALUES` statements, each as many rows as SQLite's parameter limit allows.

    Not `executemany` (0.38.2): it steps the statement once per row, and the sqlite3 module gives up the GIL
    around every step, so beside a sweep's CPU-bound workers each row waits out a thread switch, and a large
    module's claims transaction holds the write lock for minutes, past the busy timeout of a writer in
    another process (the serving one). The values are still bound parameters, so each is stored with the
    type `executemany` gave it."""
    if not rows:
        return
    per = max(1, conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER) // len(columns))
    one = "(" + ",".join("?" * len(columns)) + ")"
    head = f"INSERT INTO {table}({', '.join(columns)}) VALUES "
    for start in range(0, len(rows), per):
        chunk = rows[start:start + per]
        conn.execute(head + ",".join([one] * len(chunk)), [v for row in chunk for v in row])


#: How long a request waits for another connection's write. The largest module's claims (618,633 rows, 2026-12-24) hold
#: the database for 13 s on whale, and the last 6 s of it, the commit, refuse readers too: `connect`'s 5 s is too short.
REQUEST_WAIT_MS = 30_000


#: Featured is the module's own flag (D13) or its namespace's; `m` and `n` are those two tables in the query.
_FEATURED = "MAX(m.module_featured, COALESCE(n.featured, 0))"


class Repository:
    """Thin repository around a SQLite connection, used by one thread at a time (see `open_repository`)."""

    def __init__(self, conn: sqlite3.Connection, counts: Counts | None = None) -> None:
        self.conn = conn
        self._counts = counts

    # ── Accounts / namespaces / keys ────────────────────────────────────────

    def create_account(self, name: str) -> int:
        """The account named `name`, created if no account holds it. An existing name returns its
        id (that is how `issue-key` mints a second key); a retired one raises `HandleReserved`."""
        cur = self.conn.execute(
            f"INSERT OR IGNORE INTO accounts(name) SELECT ? WHERE {_NOT_AN_ALIAS}", (name, name)
        )
        self.conn.commit()
        if cur.rowcount:
            return int(cur.lastrowid)
        row = self.conn.execute("SELECT id FROM accounts WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise self._reserved(name)
        return int(row["id"])

    def create_account_with_install_id(self, name: str, install_id: str) -> int:
        cur = self.conn.execute(
            f"INSERT INTO accounts(name, install_id) SELECT ?, ? WHERE {_NOT_AN_ALIAS}",
            (name, install_id, name),
        )
        self.conn.commit()
        if not cur.rowcount:
            raise self._reserved(name)
        return int(cur.lastrowid)

    def _reserved(self, name: str) -> HandleReserved:
        row = self.conn.execute(
            "SELECT a.name FROM account_aliases x JOIN accounts a ON a.id = x.account_id "
            "WHERE x.name = ?",
            (name,),
        ).fetchone()
        return HandleReserved(name, row["name"] if row else "?")

    def handle_taken(self, name: str) -> int | None:
        """The account holding `name`, as its current handle or as one it renamed away from."""
        row = self.conn.execute(
            "SELECT id FROM accounts WHERE name = ? "
            "UNION ALL SELECT account_id FROM account_aliases WHERE name = ? LIMIT 1",
            (name, name),
        ).fetchone()
        return int(row[0]) if row else None

    def resolve_handle(self, name: str) -> sqlite3.Row | None:
        """`account_by_name`, following a retired handle to the account that holds it now. For the
        places a handle is *looked up* (an old link, `?owner=`, an admin route), never for a door
        that creates one."""
        row = self.account_by_name(name)
        if row is not None:
            return row
        return self.conn.execute(
            "SELECT a.id, a.name, a.install_id FROM account_aliases x "
            "JOIN accounts a ON a.id = x.account_id WHERE x.name = ?",
            (name,),
        ).fetchone()

    def aliases_of(self, account_id: int) -> list[str]:
        """The handles this account renamed away from, oldest first."""
        return [
            r["name"] for r in self.conn.execute(
                "SELECT name FROM account_aliases WHERE account_id = ? ORDER BY rowid",
                (account_id,),
            ).fetchall()
        ]

    def current_handle(self, name: str) -> str:
        """`name` if it is nobody's retired handle, else the current handle of the account that
        retired it. What `_finalize` stamps as `manifest.owner`, so neither a request that read the
        handle before a rename landed nor `registry upgrade` carrying a predecessor's `owner` can
        mint a retired name onto a new version."""
        row = self.conn.execute(
            "SELECT a.name FROM account_aliases x JOIN accounts a ON a.id = x.account_id "
            "WHERE x.name = ?",
            (name,),
        ).fetchone()
        return row["name"] if row else name

    def rename_handle(self, account_id: int, new: str, *, retired_at: str) -> str:
        """Give account `account_id` the handle `new` and keep the old one as its alias; returns the
        old handle. One transaction, so run it on a connection of its own (as `merge_accounts` is).

        Renaming back to one of the account's own aliases reclaims it (the alias row goes, the name
        it held becomes an alias in its place). Another account's alias raises `HandleReserved`;
        another account's current handle raises `sqlite3.IntegrityError` from `accounts.name UNIQUE`.
        """
        c = self.conn
        c.commit()
        row = c.execute("SELECT name FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if row is None:
            raise LookupError(account_id)
        old = row["name"]
        try:
            c.execute(
                "DELETE FROM account_aliases WHERE name = ? AND account_id = ?", (new, account_id)
            )
            cur = c.execute(
                f"UPDATE accounts SET name = ? WHERE id = ? AND {_NOT_AN_ALIAS}",
                (new, account_id, new),
            )
            if not cur.rowcount:
                raise self._reserved(new)
            c.execute(
                "INSERT INTO account_aliases(name, account_id, retired_at) VALUES (?, ?, ?)",
                (old, account_id, retired_at),
            )
        except (sqlite3.IntegrityError, HandleReserved):
            c.rollback()
            raise
        c.commit()
        return old

    def versions_owned_as(self, names: list[str]) -> list[dict[str, Any]]:
        """Every version whose stored manifest's `owner` is one of `names`, with `published_by`
        beside it. Read from `manifest_json`, which is the only place `owner` lives per version.

        Keyed on the manifest and not on `published_by` because `registry upgrade` publishes with
        no `published_by`: every successor a sweep mints has it `NULL`, and after a recompile that
        is the latest version of nearly every module."""
        wanted = set(names)
        out: list[dict[str, Any]] = []
        for r in self.conn.execute(
            "SELECT m.namespace, m.name, v.version, v.published_by, v.manifest_json "
            "FROM versions v JOIN modules m ON m.id = v.module_id "
            "ORDER BY m.namespace, m.name, v.version"
        ):
            owner = json.loads(r["manifest_json"]).get("owner")
            if owner in wanted:
                out.append({
                    "namespace": r["namespace"], "name": r["name"], "version": r["version"],
                    "published_by": r["published_by"], "owner": owner,
                })
        return out

    def modules_owned_as(self, names: list[str]) -> list[str]:
        """`ns/name` of every module whose `modules.owner` projection is one of `names`."""
        marks = ",".join("?" * len(names))
        return [
            f"{r['namespace']}/{r['name']}" for r in self.conn.execute(
                f"SELECT namespace, name FROM modules WHERE owner IN ({marks}) "
                "ORDER BY namespace, name",
                names,
            ).fetchall()
        ]

    def refresh_module_owner(self, namespace: str, name: str) -> None:
        """Re-read `modules.owner` from the module's latest manifest. Direct rather than a re-ingest:
        `upsert_module` would also move `updated_at`, which an owner amendment is not."""
        row = self.get_module_row(namespace, name)
        if row is None or not row["latest_version"]:
            return
        raw = self.get_manifest_json(namespace, name, row["latest_version"])
        if raw is None:
            return
        self.conn.execute(
            "UPDATE modules SET owner = ? WHERE id = ?", (json.loads(raw).get("owner"), row["id"])
        )
        self.conn.commit()

    def account_by_install_id(self, install_id: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT id, name, install_id FROM accounts WHERE install_id = ?", (install_id,)
        ).fetchone()

    def account_by_name(self, name: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT id, name, install_id FROM accounts WHERE name = ?", (name,)
        ).fetchone()

    def namespace_owner(self, namespace: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT account_id FROM namespaces WHERE name = ?", (namespace,)
        ).fetchone()

    def resolve_namespace(self, name: str) -> str:
        """`name`, or the namespace it was renamed to (0.29). For the places a namespace is *looked
        up* (a path, a query filter, a batch lookup, an ops command), never for a door that claims one."""
        row = self.conn.execute(
            "SELECT target FROM namespace_aliases WHERE name = ?", (name,)
        ).fetchone()
        return row["target"] if row and row["target"] != _FREED else name

    def namespace_aliases_of(self, namespace: str) -> list[str]:
        """The names `namespace` renamed away from, oldest first."""
        return [
            r["name"] for r in self.conn.execute(
                "SELECT name FROM namespace_aliases WHERE target = ? ORDER BY rowid", (namespace,)
            ).fetchall()
        ]

    def storage_namespaces(self, namespace: str) -> list[str]:
        """Every storage prefix holding files of `namespace`'s versions: its own name and each name it
        renamed away from, whose copies a rename keeps (0.29). A hard delete removes under all."""
        return [namespace, *self.namespace_aliases_of(namespace)]

    def live_namespace_aliases(self) -> dict[str, str]:
        """Every retired name that still stands for a namespace an anonymous reader sees, and which. A freed name
        resolves to nothing, and an alias of a blacklisted namespace would name what the listing hides."""
        return {
            r["name"]: r["target"] for r in self.conn.execute(
                "SELECT a.name, a.target FROM namespace_aliases a LEFT JOIN namespaces n ON n.name = a.target "
                "WHERE a.target != ? AND COALESCE(n.blacklisted, 0) = 0 ORDER BY a.name", (_FREED,)
            ).fetchall()
        }

    def public_modules(self) -> list[sqlite3.Row]:
        """Every module outside a blacklisted namespace, live or not, for the store's index (D9)."""
        return self.conn.execute(
            f"SELECT m.*, {_FEATURED} AS featured FROM modules m "
            "LEFT JOIN namespaces n ON n.name = m.namespace "
            "WHERE COALESCE(n.blacklisted, 0) = 0 ORDER BY m.namespace, m.name"
        ).fetchall()

    def namespace_name_taken(self, name: str) -> str | None:
        """What holds `name` in the namespace name space: `"namespace"`, `"alias"` (with the
        namespace it points to readable through `resolve_namespace`), or `None`."""
        if self.namespace_owner(name) is not None:
            return "namespace"
        row = self.conn.execute("SELECT 1 FROM namespace_aliases WHERE name = ?", (name,)).fetchone()
        return "alias" if row else None

    def namespace_versions(self, namespace: str) -> list[dict[str, Any]]:
        """Every version stored under `namespace`, with its manifest, oldest module first."""
        return [
            dict(r) for r in self.conn.execute(
                "SELECT m.name AS name, v.version AS version, v.manifest_json AS manifest_json "
                "FROM versions v JOIN modules m ON m.id = v.module_id WHERE m.namespace = ? "
                "ORDER BY m.name, v.id",
                (namespace,),
            ).fetchall()
        ]

    def rename_namespace_rows(
        self, old: str, new: str, manifests: dict[tuple[str, str], str], *, retired_at: str,
        commits: Mapping[tuple[str, str], str | None] | None = None,
    ) -> None:
        """Move namespace `old` to `new` in one transaction, keeping `old` as an alias of it (0.29).

        The three tables that carry the name (`namespaces`, `modules`, `namespace_members`), every
        `versions.manifest_json` (`manifests`, keyed by `(module name, version)`, already amended by the
        caller), the alias row, and every older alias re-pointed from `old` to `new`. Renaming back to
        one of its own aliases reclaims it. Run it on a connection of its own; raises
        `NamespaceReserved` when `new` became somebody else's alias, `sqlite3.IntegrityError` when it
        became a namespace, and `NamespaceChanged` when the versions under `old` are not exactly the
        ones `manifests` names (a publish landed meanwhile), each after rolling back. `commits` is what each version's copy returned:
        the commit recorded under the old name holds no folder of the new one."""
        c = self.conn
        c.commit()
        try:
            # Renamed or removed by a concurrent request since the caller listed it: say that, rather
            # than let the guarded UPDATE below miss and read as "`new` is taken".
            if c.execute("SELECT 1 FROM namespaces WHERE name = ?", (old,)).fetchone() is None:
                raise NamespaceChanged(old, [])
            c.execute("DELETE FROM namespace_aliases WHERE name = ? AND target = ?", (new, old))
            cur = c.execute(
                f"UPDATE namespaces SET name = ? WHERE name = ? AND {_NOT_A_NAMESPACE_ALIAS}",
                (new, old, new),
            )
            if not cur.rowcount:
                raise NamespaceReserved(new, self.resolve_namespace(new))
            # A version published under `old` while its files were being copied has no copy and no
            # amended manifest: moving its row would point it at files that are not there.
            under = {
                (r["name"], r["version"]) for r in c.execute(
                    "SELECT m.name AS name, v.version AS version FROM versions v "
                    "JOIN modules m ON m.id = v.module_id WHERE m.namespace = ?",
                    (old,),
                ).fetchall()
            }
            if under != set(manifests):
                raise NamespaceChanged(old, sorted(f"{n}@{v}" for n, v in under ^ set(manifests)))
            c.execute("UPDATE modules SET namespace = ? WHERE namespace = ?", (new, old))
            c.execute("UPDATE namespace_members SET namespace = ? WHERE namespace = ?", (new, old))
            for (name, version), body in manifests.items():
                c.execute(
                    "UPDATE versions SET manifest_json = ?, store_commit = ? WHERE version = ? AND module_id = "
                    "(SELECT id FROM modules WHERE namespace = ? AND name = ?)",
                    (body, (commits or {}).get((name, version)), version, new, name),
                )
            c.execute("UPDATE namespace_aliases SET target = ? WHERE target = ?", (new, old))
            c.execute(
                "INSERT INTO namespace_aliases(name, target, retired_at) VALUES (?, ?, ?)",
                (old, new, retired_at),
            )
        except (sqlite3.IntegrityError, NamespaceReserved, NamespaceChanged):
            c.rollback()
            raise
        c.commit()

    def namespace_flags(self, namespace: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT featured, blacklisted FROM namespaces WHERE name = ?", (namespace,)
        ).fetchone()

    def count_namespaces_for_account(self, account_id: int) -> int:
        row = self.conn.execute(
            "SELECT count(*) AS n FROM namespaces WHERE account_id = ?", (account_id,)
        ).fetchone()
        return int(row["n"])

    def add_api_key(self, key: str, account_id: int) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO api_keys(key, account_id) VALUES (?, ?)",
            (key, account_id),
        )
        self.conn.commit()

    def add_namespace(self, name: str, account_id: int, *, seed_owner: bool = True) -> None:
        """Claim a namespace for an account (`account_id` = owning account, user or org).

        With `seed_owner` (personal namespaces) also seed an `owner` `namespace_members` row so the
        user has a direct grant. For org-owned namespaces pass `seed_owner=False`: the org account
        isn't a person, and access flows through the org-role cascade instead.

        A name another namespace renamed away from raises `NamespaceReserved` (0.29)."""
        cur = self.conn.execute(
            "INSERT OR REPLACE INTO namespaces(name, account_id) "
            f"SELECT ?, ? WHERE {_NOT_A_NAMESPACE_ALIAS}",
            (name, account_id, name),
        )
        if not cur.rowcount:
            self.conn.rollback()
            raise NamespaceReserved(name, self.resolve_namespace(name))
        if seed_owner:
            self.conn.execute(
                "INSERT OR IGNORE INTO namespace_members(namespace, account_id, role) "
                "VALUES (?, ?, 'owner')",
                (name, account_id),
            )
        self.conn.commit()

    def account_for_key(self, key: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT a.id, a.name FROM api_keys k JOIN accounts a ON a.id = k.account_id "
            "WHERE k.key = ?",
            (key,),
        ).fetchone()

    def get_account(self, account_id: int) -> sqlite3.Row | None:
        """Full account row incl. the profile fields (email/display_name/avatar_url/funding_url/type)."""
        return self.conn.execute(
            "SELECT id, name, email, display_name, avatar_url, funding_url, type "
            "FROM accounts WHERE id = ?",
            (account_id,),
        ).fetchone()

    def is_site_admin(self, account_id: int) -> bool:
        """Whether the account holds the registry-wide admin flag. Read per request, never from a
        JWT claim, so a revocation takes effect on sessions minted before it."""
        row = self.conn.execute(
            "SELECT site_admin FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        return bool(row and row["site_admin"])

    def set_site_admin(self, account_id: int, value: bool) -> None:
        self.conn.execute(
            "UPDATE accounts SET site_admin = ? WHERE id = ?", (int(value), account_id)
        )
        self.conn.commit()

    def account_type(self, account_id: int) -> str | None:
        """The account's `user`/`org` discriminator (drives the org-role cascade)."""
        row = self.conn.execute(
            "SELECT type FROM accounts WHERE id = ?", (account_id,)
        ).fetchone()
        return row["type"] if row else None

    def set_account_profile(
        self,
        account_id: int,
        *,
        email: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        funding_url: str | None = None,
    ) -> None:
        """Self-service profile update. Only the fields passed are changed; an empty string clears a
        field to NULL (so a user can remove an email/name/userpic/funding link)."""
        sets: list[str] = []
        params: list[Any] = []
        for column, value in (
            ("email", email),
            ("display_name", display_name),
            ("avatar_url", avatar_url),
            ("funding_url", funding_url),
        ):
            if value is not None:
                sets.append(f"{column} = ?")
                params.append(value or None)  # "" clears to NULL
        if not sets:
            return
        params.append(account_id)
        self.conn.execute(f"UPDATE accounts SET {', '.join(sets)} WHERE id = ?", params)
        self.conn.commit()

    def set_account_type(self, account_id: int, account_type: str) -> None:
        """Set the account's `user`/`org` discriminator (admin/creation-time, not self-service)."""
        self.conn.execute(
            "UPDATE accounts SET type = ? WHERE id = ?", (account_type, account_id)
        )
        self.conn.commit()

    def account_owns_namespace(self, account_id: int, namespace: str) -> bool:
        """Whether the account is an owner of the namespace (membership-aware)."""
        return self.namespace_role(namespace, account_id) == "owner"

    # ── Namespace membership (0.6.0) ─────────────────────────────────────────

    def namespace_role(self, namespace: str, account_id: int) -> str | None:
        """The account's explicit role in the namespace (`owner`/`admin`/`member`), or None. This is
        the per-namespace grant only; the effective role also folds in org cascade (see deps)."""
        row = self.conn.execute(
            "SELECT role FROM namespace_members WHERE namespace = ? AND account_id = ?",
            (namespace, account_id),
        ).fetchone()
        return row["role"] if row else None

    def add_member(self, namespace: str, account_id: int, role: str) -> None:
        """Add or promote an account in a namespace (upsert the role)."""
        self.conn.execute(
            "INSERT INTO namespace_members(namespace, account_id, role) VALUES (?, ?, ?) "
            "ON CONFLICT(namespace, account_id) DO UPDATE SET role = excluded.role",
            (namespace, account_id, role),
        )
        self.conn.commit()

    def remove_member(self, namespace: str, account_id: int) -> bool:
        """Revoke an account's membership in a namespace. Returns True if a row was removed."""
        cur = self.conn.execute(
            "DELETE FROM namespace_members WHERE namespace = ? AND account_id = ?",
            (namespace, account_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def list_members(self, namespace: str) -> list[sqlite3.Row]:
        """All members of a namespace as `(account, role)`, owners first then by name."""
        return self.conn.execute(
            "SELECT a.name AS account, m.role AS role FROM namespace_members m "
            "JOIN accounts a ON a.id = m.account_id WHERE m.namespace = ? "
            "ORDER BY (m.role = 'owner') DESC, a.name",
            (namespace,),
        ).fetchall()

    def count_namespace_owners(self, namespace: str) -> int:
        """How many owners a namespace has (guards against removing the last one)."""
        row = self.conn.execute(
            "SELECT count(*) AS n FROM namespace_members WHERE namespace = ? AND role = 'owner'",
            (namespace,),
        ).fetchone()
        return int(row["n"])

    # ── Org membership (0.9.0) ───────────────────────────────────────────────

    def org_role(self, org_id: int, account_id: int) -> str | None:
        """The account's role in the org (`owner`/`admin`/`member`), or None if not a member."""
        row = self.conn.execute(
            "SELECT role FROM org_members WHERE org_id = ? AND account_id = ?",
            (org_id, account_id),
        ).fetchone()
        return row["role"] if row else None

    def add_org_member(self, org_id: int, account_id: int, role: str) -> None:
        """Add or re-role a member of an org (upsert)."""
        self.conn.execute(
            "INSERT INTO org_members(org_id, account_id, role) VALUES (?, ?, ?) "
            "ON CONFLICT(org_id, account_id) DO UPDATE SET role = excluded.role",
            (org_id, account_id, role),
        )
        self.conn.commit()

    def remove_org_member(self, org_id: int, account_id: int) -> bool:
        """Remove an org member. Returns True if a row was removed."""
        cur = self.conn.execute(
            "DELETE FROM org_members WHERE org_id = ? AND account_id = ?", (org_id, account_id)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def list_org_members(self, org_id: int) -> list[sqlite3.Row]:
        """All members of an org as `(account, role)`, owners first then by name."""
        return self.conn.execute(
            "SELECT a.name AS account, m.role AS role FROM org_members m "
            "JOIN accounts a ON a.id = m.account_id WHERE m.org_id = ? "
            "ORDER BY (m.role = 'owner') DESC, (m.role = 'admin') DESC, a.name",
            (org_id,),
        ).fetchall()

    def count_org_owners(self, org_id: int) -> int:
        """How many owners an org has (guards against removing/demoting the last one)."""
        row = self.conn.execute(
            "SELECT count(*) AS n FROM org_members WHERE org_id = ? AND role = 'owner'", (org_id,)
        ).fetchone()
        return int(row["n"])

    def version_author(self, namespace: str, name: str, version: str) -> int | None:
        """The account id that published a version (`published_by`), or None (unattributed/legacy)."""
        row = self.conn.execute(
            "SELECT v.published_by FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?",
            (namespace, name, version),
        ).fetchone()
        return int(row["published_by"]) if row and row["published_by"] is not None else None

    def funding_for_module(self, namespace: str, name: str) -> dict[str, str | None]:
        """The two funding links a module surfaces: the owning **org**'s (when the namespace is
        org-owned) and the **author** of the latest non-yanked version. Either may be None."""
        org = self.conn.execute(
            "SELECT a.funding_url AS url FROM namespaces n JOIN accounts a ON a.id = n.account_id "
            "WHERE n.name = ? AND a.type = 'org'",
            (namespace,),
        ).fetchone()
        author = self.conn.execute(
            "SELECT a.funding_url AS url FROM modules m "
            "JOIN versions v ON v.module_id = m.id AND v.version = m.latest_version "
            "JOIN accounts a ON a.id = v.published_by "
            "WHERE m.namespace = ? AND m.name = ?",
            (namespace, name),
        ).fetchone()
        return {
            "org_funding_url": org["url"] if org else None,
            "author_funding_url": author["url"] if author else None,
        }

    # ── Lookups ─────────────────────────────────────────────────────────────

    def get_module_row(self, namespace: str, name: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM modules WHERE namespace = ? AND name = ?", (namespace, name)
        ).fetchone()

    def version_exists(self, namespace: str, name: str, version: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?",
            (namespace, name, version),
        ).fetchone()
        return row is not None

    def get_versions(self, module_id: int, *, include_yanked: bool = True) -> list[sqlite3.Row]:
        sql = "SELECT * FROM versions WHERE module_id = ?"
        if not include_yanked:
            sql += " AND yanked = 0"
        return self.conn.execute(sql, (module_id,)).fetchall()

    def modules_in_namespace(self, namespace: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT id, name FROM modules WHERE namespace = ? ORDER BY name", (namespace,)
        ).fetchall()

    # ── Ops: auth export/import + catalog reset ─────────────────────────────────

    def export_auth(self) -> dict[str, list[dict]]:
        """Serialize the auth graph — accounts (+ profile), API keys, namespaces, memberships — for
        backup or preprod→prod migration. Account ids are preserved so the FKs line up on import.
        NB: `api_keys.key` values are the live plaintext tokens — treat the export as a secret."""
        def rows(sql: str) -> list[dict]:
            return [dict(r) for r in self.conn.execute(sql).fetchall()]

        return {
            "accounts": rows(
                "SELECT id, name, email, display_name, avatar_url, funding_url, type, install_id, "
                "site_admin FROM accounts"
            ),
            "api_keys": rows("SELECT key, account_id FROM api_keys"),
            "namespaces": rows("SELECT name, account_id, featured, blacklisted FROM namespaces"),
            "members": rows("SELECT namespace, account_id, role FROM namespace_members"),
            "org_members": rows("SELECT org_id, account_id, role FROM org_members"),
            # 0.28: a restore that dropped these would free every retired handle for the taking.
            "aliases": rows("SELECT name, account_id, retired_at FROM account_aliases"),
            # 0.29: likewise every name a namespace renamed away from.
            "namespace_aliases": rows("SELECT name, target, retired_at FROM namespace_aliases"),
        }

    def import_auth(self, data: dict[str, list[dict]]) -> dict[str, int]:
        """Restore an `export_auth()` payload (idempotent upsert; preserves account ids). Returns
        per-table counts. Existing rows with the same id/key are overwritten (accounts/namespaces)
        or ignored (keys/members/aliases).

        Refuses, before writing anything, an account whose name the target holds as **another**
        account's retired handle (`HandleReserved`), and a namespace whose name it holds as an alias
        (`NamespaceReserved`, 0.29): importing either would hand the name to somebody new, which is the
        one thing an alias exists to prevent."""
        for a in data.get("accounts", []):
            held = self.conn.execute(
                "SELECT account_id FROM account_aliases WHERE name = ?", (a["name"],)
            ).fetchone()
            if held is not None and int(held["account_id"]) != int(a["id"]):
                raise self._reserved(a["name"])
        # 0.29: likewise a namespace whose name the target holds as an alias of another namespace,
        # and an alias whose name is a live namespace here (it would start redirecting somebody's).
        for n in data.get("namespaces", []):
            if self.namespace_name_taken(n["name"]) == "alias":
                raise NamespaceReserved(n["name"], self.resolve_namespace(n["name"]))
        for na in data.get("namespace_aliases", []):
            if self.namespace_owner(na["name"]) is not None:
                raise NamespaceReserved(na["name"], na["target"])
        for a in data.get("accounts", []):
            self.conn.execute(
                "INSERT OR REPLACE INTO accounts(id, name, email, display_name, avatar_url, "
                "funding_url, type, install_id, site_admin) VALUES (:id, :name, :email, "
                ":display_name, :avatar_url, :funding_url, :type, :install_id, :site_admin)",
                # tolerate exports made before funding_url / site_admin existed
                {"funding_url": None, "site_admin": 0, **a},
            )
        for k in data.get("api_keys", []):
            self.conn.execute(
                "INSERT OR IGNORE INTO api_keys(key, account_id) VALUES (:key, :account_id)", k
            )
        for n in data.get("namespaces", []):
            self.conn.execute(
                "INSERT OR REPLACE INTO namespaces(name, account_id, featured, blacklisted) "
                "VALUES (:name, :account_id, :featured, :blacklisted)",
                n,
            )
        for m in data.get("members", []):
            self.conn.execute(
                "INSERT OR IGNORE INTO namespace_members(namespace, account_id, role) "
                "VALUES (:namespace, :account_id, :role)",
                m,
            )
        for om in data.get("org_members", []):
            self.conn.execute(
                "INSERT OR IGNORE INTO org_members(org_id, account_id, role) "
                "VALUES (:org_id, :account_id, :role)",
                om,
            )
        for na in data.get("namespace_aliases", []):
            self.conn.execute(
                "INSERT OR IGNORE INTO namespace_aliases(name, target, retired_at) "
                "VALUES (:name, :target, :retired_at)",
                na,
            )
        for al in data.get("aliases", []):  # after accounts: the FK names them
            self.conn.execute(
                "INSERT OR IGNORE INTO account_aliases(name, account_id, retired_at) "
                "VALUES (:name, :account_id, :retired_at)",
                al,
            )
        self.conn.commit()
        return {
            key: len(data.get(key, []))
            for key in ("accounts", "api_keys", "namespaces", "members", "org_members", "aliases",
                        "namespace_aliases")
        }

    def reset_catalog(self, *, keep_auth: bool = True) -> None:
        """Wipe the catalog projection (modules/versions/facets/stars/reviews). The auth graph
        (accounts/api_keys/namespaces/members) is kept unless `keep_auth=False`. Does NOT touch
        artifact storage — clear the bucket/HF repo separately if a full reset is wanted."""
        catalog = ("reviews", "module_stars", "version_genes", "version_categories", "version_clin_sig",
                   "version_claims", "claim_aliases", "version_pgs",
                   "versions", "modules")  # child → parent (FK-safe)
        for table in catalog:
            self.conn.execute(f"DELETE FROM {table}")
        if not keep_auth:
            for table in ("org_members", "namespace_members", "api_keys", "namespaces",
                          "namespace_aliases", "account_aliases", "accounts"):
                self.conn.execute(f"DELETE FROM {table}")
        self.conn.commit()

    def distinct_module_namespaces(self) -> list[str]:
        """Every namespace that has at least one published module. The source for classifying which
        namespaces are 'test/sandbox' when scoping the listing groups (works even for a namespace
        with no `namespaces` registry row, e.g. a seeded import)."""
        return [
            r["namespace"]
            for r in self.conn.execute(
                "SELECT DISTINCT namespace FROM modules ORDER BY namespace"
            ).fetchall()
        ]

    def delete_module(self, namespace: str, name: str) -> list[str]:
        """Hard-delete a module and cascade its versions + facet rows. Returns the versions removed
        (for storage cleanup), or [] if the module didn't exist. Ops-only — not the public API."""
        row = self.get_module_row(namespace, name)
        if row is None:
            return []
        versions = [r["version"] for r in self.get_versions(row["id"])]
        self.conn.execute("DELETE FROM modules WHERE id = ?", (row["id"],))
        self.conn.commit()
        return versions

    def delete_version(self, namespace: str, name: str, version: str) -> bool:
        """Hard-delete a single version (cascades its facet rows) and recompute the module's
        latest. Returns False if the module/version didn't exist. Ops-only — not the public API."""
        module = self.get_module_row(namespace, name)
        if module is None:
            return False
        cur = self.conn.execute(
            "DELETE FROM versions WHERE module_id = ? AND version = ?", (module["id"], version)
        )
        self.conn.commit()
        if cur.rowcount == 0:
            return False
        self.recompute_latest(int(module["id"]))
        return True

    def delete_namespace_grant(self, namespace: str) -> None:
        """Free a namespace's ownership + all memberships so a new key can claim it.

        Its old names stay reserved and stop resolving (0.29): pointing them at the freed name would
        hand every old link to whoever claims it next, and deleting them would hand the old names
        themselves out. Either is the one thing an alias exists to prevent."""
        self.conn.execute(
            f"UPDATE namespace_aliases SET target = '{_FREED}' WHERE target = ?", (namespace,)
        )
        self.conn.execute("DELETE FROM namespaces WHERE name = ?", (namespace,))
        self.conn.execute("DELETE FROM namespace_members WHERE namespace = ?", (namespace,))
        self.conn.commit()

    def namespaces_for_account(self, account_id: int) -> list[str]:
        """Namespaces this account *owns* (the `namespaces.account_id` grant, not a membership).

        **There were two of these until 0.18.2**, this one and a 0.9.0 predecessor reading
        `namespace_members`; Python kept whichever came last in the file, which since 0.12.0 has
        been this one. The duplicate is gone rather than renamed because the query
        it ran was the wrong half regardless: claiming a namespace writes a `namespaces` row and
        **no** `namespace_members` row, so a plain owner is absent from that table and the 0.9.0
        version would have answered `[]` for them. The rest of what the account reaches is
        `memberships` (0.32), which `whoami` and `register` report beside this as `member_of`.
        Authorization does not read either: `effective_role()` reconciles the grant and the
        membership itself.
        """
        return [
            r["name"] for r in self.conn.execute(
                "SELECT name FROM namespaces WHERE account_id = ? ORDER BY name", (account_id,)
            ).fetchall()
        ]

    def memberships(self, account_id: int) -> list[sqlite3.Row]:
        """Every namespace this account reaches without owning it (0.32, S31): `namespace`, `role`, `via`.

        Two routes, each a row: an explicit `namespace_members` grant (`via = 'member'`) and the org
        cascade, one row per namespace an org the account belongs to owns (`via = 'org:<org>'`, the org's
        current handle). A namespace reached both ways is two rows; `effective_role()` is the higher of
        them. Joined to `namespaces` so a name that was freed or renamed away never appears, and the
        account's own namespaces are left to `namespaces_for_account`. A site admin's reach (owner on
        every namespace) is the `site_admin` flag, never enumerated here.
        """
        return self.conn.execute(
            """
            SELECT nm.namespace AS namespace, nm.role AS role, 'member' AS via
              FROM namespace_members nm JOIN namespaces n ON n.name = nm.namespace
             WHERE nm.account_id = ? AND n.account_id != ?
            UNION ALL
            SELECT n.name AS namespace, om.role AS role, 'org:' || a.name AS via
              FROM org_members om
              JOIN accounts a ON a.id = om.org_id AND a.type = 'org'
              JOIN namespaces n ON n.account_id = om.org_id
             WHERE om.account_id = ?
             ORDER BY namespace, via
            """,
            (account_id, account_id, account_id),
        ).fetchall()

    def orgs_of(self, account_id: int) -> list[sqlite3.Row]:
        """The orgs this account belongs to (0.32, S31): `org` (its current handle) and `role`."""
        return self.conn.execute(
            """
            SELECT a.name AS org, om.role AS role
              FROM org_members om JOIN accounts a ON a.id = om.org_id AND a.type = 'org'
             WHERE om.account_id = ? ORDER BY a.name
            """,
            (account_id,),
        ).fetchall()

    def versions_published_by(self, account_id: int) -> list[sqlite3.Row]:
        """Every published version this account authored, wherever it lives.

        The join back to `modules` is the point: an account's own namespaces are easy to find, but a
        member of somebody else's namespace publishes *there*, and those rows are what make a naive
        account deletion either fail on a foreign key or orphan `versions.published_by`.
        """
        return self.conn.execute(
            "SELECT m.namespace, m.name, v.version FROM versions v "
            "JOIN modules m ON m.id = v.module_id WHERE v.published_by = ? "
            "ORDER BY m.namespace, m.name, v.version",
            (account_id,),
        ).fetchall()

    def delete_account(self, account_id: int, *, disown_versions: bool = False) -> None:
        """Hard-delete an account and every row that references it. Ops-only.

        **The order is the whole function.** `connect()` sets `PRAGMA foreign_keys = ON` and six tables
        reference `accounts(id)`, of which only `reviews` declares `ON DELETE CASCADE` — so deleting the
        row first does not cascade, it *raises*, and the tempting fix (turning the pragma off for the
        duration) trades a loud failure for a catalog full of dangling ids.

        `versions.published_by` is the one that cannot simply be deleted alongside: the version may live
        in a namespace this account does not own, and destroying somebody else's published module to
        remove an account would be catastrophically wrong. It is nullable, so `disown_versions=True`
        sets it to `NULL` — the version survives, having lost only the authorship pointer. Left `False`
        the caller must delete or reassign those versions first, and this raises rather than guessing:
        the choice belongs to whoever knows why the account is going.

        Not exposed over HTTP, and not going to be. Account deletion is a maintenance-window act with a
        snapshot behind it, which is exactly what the CLI wraps and a request handler cannot promise.
        """
        published = self.versions_published_by(account_id)
        if published and not disown_versions:
            where = ", ".join(f"{r['namespace']}/{r['name']}@{r['version']}" for r in published[:5])
            more = f" (+{len(published) - 5} more)" if len(published) > 5 else ""
            raise ValueError(
                f"account {account_id} still has {len(published)} published version(s): {where}{more}. "
                f"Delete or reassign them first, or pass disown_versions=True to keep the modules and "
                f"drop only the authorship pointer."
            )
        if published:
            self.conn.execute(
                "UPDATE versions SET published_by = NULL WHERE published_by = ?", (account_id,)
            )
        # Memberships and grants before the account itself. `namespaces` is an ownership grant, so
        # removing it frees the name for re-claiming rather than deleting anything under it — a caller
        # who wants the modules gone calls `delete_module` first (the CLI purge does).
        self.conn.execute("DELETE FROM namespace_members WHERE account_id = ?", (account_id,))
        self.conn.execute("DELETE FROM org_members WHERE account_id = ? OR org_id = ?",
                          (account_id, account_id))
        self.conn.execute("DELETE FROM module_stars WHERE account_id = ?", (account_id,))
        self.conn.execute(  # freed names keep their aliases reserved (0.29, `_retire_aliases`)
            f"UPDATE namespace_aliases SET target = '{_FREED}' "
            "WHERE target IN (SELECT name FROM namespaces WHERE account_id = ?)",
            (account_id,),
        )
        self.conn.execute("DELETE FROM namespaces WHERE account_id = ?", (account_id,))
        self.conn.execute("DELETE FROM api_keys WHERE account_id = ?", (account_id,))
        self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        self.conn.commit()

    def accounts_with_prefix(self, prefix: str) -> list[sqlite3.Row]:
        """Accounts whose handle starts with `prefix`. Empty prefix returns nothing, never everything."""
        if not prefix:
            return []
        return self.conn.execute(
            "SELECT id, name, type FROM accounts WHERE name LIKE ? || '%' ORDER BY name", (prefix,)
        ).fetchall()

    def namespaces_with_prefix(self, prefix: str) -> list[str]:
        """Namespaces whose name starts with `prefix`. Empty prefix returns nothing."""
        if not prefix:
            return []
        return [
            r["name"] for r in self.conn.execute(
                "SELECT name FROM namespaces WHERE name LIKE ? || '%' ORDER BY name", (prefix,)
            ).fetchall()
        ]

    def modules_with_prefix(self, prefix: str) -> list[sqlite3.Row]:
        """Modules whose *own name* starts with `prefix`, in any namespace. Empty prefix returns nothing.

        Separate from `namespaces_with_prefix` because the two catch different things: `test-panel` in a
        production namespace is found here and nowhere else, and it is precisely the row a purge must
        not remove without being told to.
        """
        if not prefix:
            return []
        return self.conn.execute(
            "SELECT namespace, name FROM modules WHERE name LIKE ? || '%' ORDER BY namespace, name",
            (prefix,),
        ).fetchall()

    def find_versions_by_digest(self, digest: str) -> list[sqlite3.Row]:
        """Every published version whose artifact matches `digest` (the *byte* identity — the
        content identity is `find_versions_by_content`)."""
        return self.conn.execute(
            "SELECT m.namespace, m.name, v.version, v.yanked FROM versions v "
            "JOIN modules m ON m.id = v.module_id WHERE v.digest = ? "
            "ORDER BY m.namespace, m.name, v.version",
            (digest,),
        ).fetchall()

    def find_versions_by_content(self, content_hash: str) -> list[sqlite3.Row]:
        """Every published version sharing this content signature — used on publish to reject the
        same module republished under a different name, and by the client-facing signature lookup so
        a publisher can pre-check before uploading.

        Unlike `find_versions_by_digest`, this ignores the module name (and the reference the module
        was compiled against), so it catches renamed or rebranded copies of identical data.

        An empty `content_hash` is never a match, on either side. Rows predating 0.5 carry `''` until
        `registry rederive-signatures` fills them in, and without this guard every one of them would
        collide with every other during the migration window — turning a partially-derived corpus
        into a service that 409s every publish.
        """
        if not content_hash:
            return []
        # `published_by` rides along for the polygon's within-account dedup scope (0.12), which
        # `refusing_duplicates` filters on: that keeps the decision out of SQL and in one Python place.
        return self.conn.execute(
            "SELECT m.namespace, m.name, v.version, v.yanked, v.published_by FROM versions v "
            "JOIN modules m ON m.id = v.module_id WHERE v.content_hash = ? AND v.content_hash != '' "
            "ORDER BY m.namespace, m.name, v.version",
            (content_hash,),
        ).fetchall()

    def refusing_duplicates(
        self, content_hash: str, namespace: str, name: str, *, scope_account: int | None
    ) -> list[sqlite3.Row]:
        """The versions a publish of this data to `(namespace, name)` is refused over, `409 duplicate_content`.

        One rule for the gate and for the dry runs that predict it (S10, S42). A later version of the same
        module with unchanged data is allowed, and `scope_account` narrows the rest to one publisher where
        the instance does (`testdata.duplicate_scope_account`)."""
        return [
            r for r in self.find_versions_by_content(content_hash)
            if (r["namespace"], r["name"]) != (namespace, name)
            and (scope_account is None or r["published_by"] == scope_account)
        ]

    def species_of(self, namespace: str, name: str, version: str | None = None) -> tuple[bool, int | None]:
        """`(found, taxon)` for one version, or for the module's latest where none is named (its newest by row when
        every version is yanked)."""
        row = self.conn.execute(
            "SELECT v.species FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND (? IS NULL OR v.version = ?) "
            "ORDER BY (v.version = m.latest_version) DESC, v.id DESC LIMIT 1",
            (namespace, name, version, version),
        ).fetchone()
        return (row is not None, row["species"] if row else None)

    def get_manifest_json(
        self, namespace: str, name: str, version: str
    ) -> str | None:
        row = self.conn.execute(
            "SELECT v.manifest_json FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?",
            (namespace, name, version),
        ).fetchone()
        return row["manifest_json"] if row else None

    # ── Ingest (manifest -> projection) ──────────────────────────────────────

    def upsert_module(
        self, manifest: ModuleManifest, updated_at: str, readme: str | None = None
    ) -> int:
        """Insert or update the module-level row from a manifest. Returns module id.

        `readme` is passed in rather than read off the manifest because the manifest has no field
        for it — the logo does (`manifest.logo`), a readme does not, which is the upstream half of
        S5. Until it gains one, the prose reaches the projection through this argument.

        **`None` means "leave whatever is there", not "clear it".** That is the difference between a
        re-ingest preserving a module's readme and silently blanking every card, and it matters
        because the caller that would pass `None` is the one that does not know about readmes — a
        future reindex walking manifests. `""` still clears, so clearing stays possible on purpose.
        """
        ident = manifest.identity
        disp = manifest.display
        existing = self.get_module_row(ident.namespace, ident.name)
        if existing is None:
            # First publish: created_at and updated_at both take the stamp. Republishes advance
            # only updated_at (below), so created_at preserves the module's first-seen time.
            # Never under a name a namespace renamed away from (0.29): a publish from another
            # process that resolved the old name before the rename would otherwise recreate it.
            cur = self.conn.execute(
                "INSERT INTO modules(namespace, name, title, description, icon, color, "
                "genome_build, license, owner, readme, created_at, updated_at) "
                f"SELECT ?,?,?,?,?,?,?,?,?,?,?,? WHERE {_NOT_A_NAMESPACE_ALIAS}",
                (
                    ident.namespace, ident.name, disp.title, disp.description, disp.icon,
                    disp.color, manifest.genome_build, manifest.license, manifest.owner,
                    readme or "", updated_at, updated_at, ident.namespace,
                ),
            )
            if not cur.rowcount:
                self.conn.rollback()
                raise NamespaceReserved(ident.namespace, self.resolve_namespace(ident.namespace))
            self.conn.commit()
            return int(cur.lastrowid)
        readme_sql, readme_params = ("", []) if readme is None else ("readme=?, ", [readme])
        self.conn.execute(
            "UPDATE modules SET title=?, description=?, icon=?, color=?, genome_build=?, "
            f"license=?, owner=?, {readme_sql}updated_at=? WHERE id=?",
            (
                disp.title, disp.description, disp.icon, disp.color, manifest.genome_build,
                manifest.license, manifest.owner, *readme_params, updated_at, existing["id"],
            ),
        )
        self.conn.commit()
        return int(existing["id"])

    def set_module_readme(self, namespace: str, name: str, readme: str) -> bool:
        """Replace a module's readme prose. False when the module does not exist.

        Module-level rather than per-version, matching the column and the card it feeds: the readme
        answers "what is this module and what is it not", which is not a question each version
        re-answers. A republish carries the latest spec's readme forward, exactly as `title` does.
        """
        cur = self.conn.execute(
            "UPDATE modules SET readme=? WHERE namespace=? AND name=?", (readme, namespace, name)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_module_short_description(
        self, namespace: str, name: str, short_description: str | None
    ) -> bool:
        """Set or clear a module's registry-held card subtitle. False when the module does not exist.

        `None` **clears** the override, which is why the parameter is nullable where
        `set_module_readme`'s is not: this column has three states a reader must tell apart — no
        override (show the authored `description`), an override, and an override that is deliberately
        blank. A `set_module_readme`-shaped signature could express only two of them.

        Module-level, matching the column and the card it feeds. The whole point of the field is that
        amending it touches nothing the module's identity is computed from (format 0.7, RM133): the
        authored subtitle stays in `module_spec.yaml`, so `manifest.inputs` and `content_signature`
        do not move and no version is spent on a rewording.
        """
        cur = self.conn.execute(
            "UPDATE modules SET short_description=? WHERE namespace=? AND name=?",
            (short_description, namespace, name),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def insert_version(
        self,
        module_id: int,
        manifest: ModuleManifest,
        changelog: str,
        created_at: str,
        published_by: int | None = None,
        store_commit: str | None = None,
        own_checks: str | None = None,
        drafted_from: str | None = None,
    ) -> int:
        """Insert a version row + facet rows from a manifest. Returns version id. `published_by` is
        the authoring account (drives RBAC own-scoping + author funding); None for legacy imports."""
        # The 0.5 manifest facets (trust, VRS coverage, licensing) are projected here so listings can
        # filter on them in SQL; `db.facets.version_facets` is the single derivation, shared with the
        # backfill migration and the amend path.
        facets = version_facets(manifest)
        cur = self.conn.execute(
            "INSERT INTO versions(module_id, version, digest, content_hash, manifest_json, "
            "compile_success, yanked, changelog, created_at, published_by, store_commit, own_checks, drafted_from, "
            + ", ".join(facets)
            + ") VALUES (?,?,?,?,?,?,0,?,?,?,?,?,?"
            + ",?" * len(facets)
            + ")",
            (
                # `content_signature` is stamped by the compiler onto the manifest at compile time,
                # so the projection just reads it — no second, possibly-divergent derivation here.
                # Empty for a manifest that predates it; `registry rederive-signatures` fills those.
                module_id, manifest.identity.version, manifest.artifact.digest,
                manifest.content_signature or "", manifest.model_dump_json(),
                int(manifest.compilation.compile_success), changelog, created_at, published_by, store_commit, own_checks,
                drafted_from,
                *facets.values(),
            ),
        )
        version_id = int(cur.lastrowid)
        _insert_rows(self.conn, "version_genes", ("version_id", "gene"),
                     [(version_id, g) for g in manifest.stats.genes])
        _insert_rows(self.conn, "version_categories", ("version_id", "category"),
                     [(version_id, c) for c in manifest.stats.categories])
        _insert_rows(
            self.conn, "version_clin_sig", ("version_id", "tier", "variants"),
            [(version_id, tier, n) for tier, n in sorted(manifest.stats.clin_sig_variant_counts.items())],
        )
        self.conn.commit()
        return version_id

    def own_checks(self, namespace: str, name: str, version: str) -> str | None:
        """The stored `manifest_views.OwnChecks` JSON of one version; `None` when none was recorded (before 0.42)."""
        row = self.conn.execute(
            "SELECT v.own_checks FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?", (namespace, name, version),
        ).fetchone()
        return row["own_checks"] if row is not None else None

    def drafted_from(self, namespace: str, name: str, version: str) -> str | None:
        """The stored `manifest_views.DraftedFrom` JSON of one version; `None` when none was projected (before 0.43)."""
        row = self.conn.execute(
            "SELECT v.drafted_from FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?", (namespace, name, version),
        ).fetchone()
        return row["drafted_from"] if row is not None else None

    def drafted_from_rows(self, namespace: str | None = None) -> list[sqlite3.Row]:
        """Every version with what is projected of it, yanked ones too: a yank taken back shows that version again."""
        return self.conn.execute(
            "SELECT v.id, m.namespace, m.name, v.version, v.drafted_from FROM versions v "
            "JOIN modules m ON m.id = v.module_id WHERE (? IS NULL OR m.namespace = ?) "
            "ORDER BY m.namespace, m.name, v.id", (namespace, namespace),
        ).fetchall()

    def store_drafted_from(self, version_id: int, drafted_from: str) -> None:
        self.conn.execute("UPDATE versions SET drafted_from = ? WHERE id = ?", (drafted_from, version_id))
        self.conn.commit()

    def store_claims(self, version_id: int, projection: Any, projector: str) -> None:
        """Write one version's variant claims (0.31, `services/claims.py`) and keep only the module's latest
        non-yanked version projected: a sweep mints near-identical PATCHes, and history is asked for on demand.
        One transaction."""
        c = self.conn
        c.commit()
        try:
            c.execute("DELETE FROM version_claims WHERE version_id = ?", (version_id,))
            c.execute("DELETE FROM claim_aliases WHERE version_id = ?", (version_id,))
            c.execute("DELETE FROM version_pgs WHERE version_id = ?", (version_id,))
            _insert_rows(
                c, "version_claims", _CLAIM_COLUMNS,
                [
                    (version_id, x.kind, x.variant_key, x.rsid, x.genome_build, x.genotype, x.effect_allele,
                     x.direction, x.direction_source, x.weight, x.trait_efo_id, x.clin_sig,
                     x.stat_significance, x.gene, x.haplotype, x.ref)
                    for x in projection.claims
                ],
            )
            _insert_rows(
                c, "claim_aliases", ("version_id", "alias", "variant_key", "genome_build"),
                [(version_id, *a) for a in projection.aliases],
            )
            _insert_rows(
                c, "version_pgs", ("version_id", "pgs_id", "trait_efo_id"),
                [(version_id, *p) for p in projection.pgs],
            )
            c.execute("UPDATE versions SET claims_projector = ? WHERE id = ?", (projector, version_id))
            self._drop_claims_of_superseded(version_id)
        except sqlite3.Error:
            c.rollback()
            raise
        c.commit()

    def _drop_claims_of_superseded(self, version_id: int) -> None:
        """Clear the projection of every version of this module that is not its latest non-yanked one."""
        row = self.conn.execute(
            "SELECT v.module_id, m.latest_version FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE v.id = ?", (version_id,),
        ).fetchone()
        if row is None:
            return
        stale = [
            r["id"] for r in self.conn.execute(
                "SELECT id FROM versions WHERE module_id = ? AND (version IS NOT ? OR yanked = 1)",
                (row["module_id"], row["latest_version"]),
            ).fetchall()
        ]
        for stale_id in stale:
            for table in ("version_claims", "claim_aliases", "version_pgs"):
                self.conn.execute(f"DELETE FROM {table} WHERE version_id = ?", (stale_id,))
            self.conn.execute("UPDATE versions SET claims_projector = NULL WHERE id = ?", (stale_id,))

    def recompute_latest(self, module_id: int) -> None:
        """Set `modules.latest_version` to the highest non-yanked SemVer, or NULL if none."""
        rows = self.get_versions(module_id, include_yanked=False)
        value = latest_version([r["version"] for r in rows]) if rows else None
        self.conn.execute(
            "UPDATE modules SET latest_version = ? WHERE id = ?", (value, module_id)
        )
        self.conn.commit()

    def set_yanked(self, namespace: str, name: str, version: str, yanked: bool) -> bool:
        """Set the yanked flag on a version. Returns True if a row was affected."""
        module = self.get_module_row(namespace, name)
        if module is None:
            return False
        cur = self.conn.execute(
            "UPDATE versions SET yanked = ? WHERE module_id = ? AND version = ?",
            (int(yanked), module["id"], version),
        )
        self.conn.commit()
        if cur.rowcount == 0:
            return False
        self.recompute_latest(int(module["id"]))
        return True

    def get_version_changelog(self, namespace: str, name: str, version: str) -> str | None:
        """The version's changelog, or None if the version doesn't exist ('' is a valid value)."""
        row = self.conn.execute(
            "SELECT v.changelog FROM versions v JOIN modules m ON m.id = v.module_id "
            "WHERE m.namespace = ? AND m.name = ? AND v.version = ?",
            (namespace, name, version),
        ).fetchone()
        return row["changelog"] if row else None

    def set_version_changelog(
        self, namespace: str, name: str, version: str, changelog: str
    ) -> bool:
        """Amend a version's changelog (metadata only — never touches the artifact/digest)."""
        module = self.get_module_row(namespace, name)
        if module is None:
            return False
        cur = self.conn.execute(
            "UPDATE versions SET changelog = ? WHERE module_id = ? AND version = ?",
            (changelog, module["id"], version),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def current_versions_for_status(self) -> list[sqlite3.Row]:
        """Every listed module's current version with the two manifest fields the contract gap reads
        (0.32, `GET /upgrade/status`). The listing's own scope: a current latest, no blacklisted namespace,
        so the status names no module `GET /modules` hides. `json_extract`, so no manifest is parsed."""
        return self.conn.execute(
            "SELECT m.namespace, m.name, m.latest_version AS version, "
            "json_extract(v.manifest_json, '$.compilation.compiler_version') AS compiler_stamp, "
            "json_extract(v.manifest_json, '$.content_signature') IS NOT NULL AS has_signature "
            "FROM modules m JOIN versions v ON v.module_id = m.id AND v.version = m.latest_version "
            "LEFT JOIN namespaces n ON n.name = m.namespace "
            "WHERE m.latest_version IS NOT NULL AND COALESCE(n.blacklisted, 0) = 0 "
            "ORDER BY m.namespace, m.name"
        ).fetchall()

    def list_all_versions(self, namespace: str | None = None) -> list[sqlite3.Row]:
        """Every published version with its `(namespace, name, version)` — for ops-wide audits."""
        sql = (
            "SELECT m.namespace, m.name, v.version, v.manifest_json, v.needs_upgrade, v.store_commit "
            "FROM versions v JOIN modules m ON m.id = v.module_id"
        )
        params: tuple[str, ...] = ()
        if namespace is not None:
            sql += " WHERE m.namespace = ?"
            params = (namespace,)
        sql += " ORDER BY m.namespace, m.name, v.version"
        return self.conn.execute(sql, params).fetchall()

    def set_needs_upgrade(
        self, namespace: str, name: str, version: str, needs_upgrade: bool
    ) -> bool:
        """Flag/unflag a version as failing the current contract (set by the `revalidate` audit).
        Non-destructive: the artifact/digest are untouched and the version stays fetchable."""
        module = self.get_module_row(namespace, name)
        if module is None:
            return False
        cur = self.conn.execute(
            "UPDATE versions SET needs_upgrade = ? WHERE module_id = ? AND version = ?",
            (int(needs_upgrade), module["id"], version),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def all_versions_for_signature(
        self, namespace: str | None = None
    ) -> list[sqlite3.Row]:
        """Every version's `(id, namespace, name, version, content_hash, manifest_json)`.

        The sweep `registry rederive-signatures` walks. Ordered so a long run's output is stable and
        diffable between a dry run and the apply that follows it.
        """
        sql = (
            "SELECT v.id, m.namespace, m.name, v.version, v.content_hash, v.manifest_json "
            "FROM versions v JOIN modules m ON m.id = v.module_id "
        )
        params: tuple = ()
        if namespace is not None:
            sql += "WHERE m.namespace = ? "
            params = (namespace,)
        return self.conn.execute(sql + "ORDER BY m.namespace, m.name, v.version", params).fetchall()

    def set_version_content_hash(self, version_id: int, content_hash: str) -> None:
        """Overwrite one version's content signature. Used only by the 0.11 re-derivation sweep;
        publish stamps it from the manifest at insert time. Does not commit — the sweep commits once."""
        self.conn.execute(
            "UPDATE versions SET content_hash = ? WHERE id = ?", (content_hash, version_id)
        )

    def set_version_manifest(
        self, namespace: str, name: str, version: str, manifest_json: str, *,
        store_commit: str | None = None,
    ) -> bool:
        """Replace a version's stored manifest_json projection. Used by out-of-digest amendments
        (e.g. logo replacement) that keep `artifact.digest` — the byte identity — unchanged. `store_commit` is
        what storing the amended files returned: the older commit does not hold them."""
        module = self.get_module_row(namespace, name)
        if module is None:
            return False
        cur = self.conn.execute(
            "UPDATE versions SET manifest_json = ?, store_commit = ? WHERE module_id = ? AND version = ?",
            (manifest_json, store_commit, module["id"], version),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_store_commit(self, namespace: str, name: str, version: str, commit: str | None) -> None:
        """Record a commit of the store that holds this version's files (`registry fill-store`)."""
        self.conn.execute(
            "UPDATE versions SET store_commit = ? WHERE version = ? AND module_id = "
            "(SELECT id FROM modules WHERE namespace = ? AND name = ?)",
            (commit, version, namespace, name),
        )
        self.conn.commit()

    def _count(self, sql: str, params: tuple[Any, ...]) -> None:
        """Add one to a popularity counter; `sql` takes the amount first. These run inside reads (a search, a detail
        view, a download), so a request's repository only tallies it (`db/counts.py`). One with no tally writes it."""
        if self._counts is not None:
            self._counts.add(sql, params)
            return
        self.conn.execute(sql, (1, *params))
        self.conn.commit()

    def increment_downloads(self, namespace: str, name: str) -> None:
        self._count(
            "UPDATE modules SET downloads = downloads + ? WHERE namespace = ? AND name = ?",
            (namespace, name),
        )

    def increment_version_downloads(self, namespace: str, name: str, version: str) -> None:
        self._count(
            "UPDATE versions SET downloads = downloads + ? WHERE version = ? AND module_id = "
            "(SELECT id FROM modules WHERE namespace = ? AND name = ?)",
            (version, namespace, name),
        )

    def increment_views(self, namespace: str, name: str) -> None:
        self._count(
            "UPDATE modules SET views = views + ? WHERE namespace = ? AND name = ?",
            (namespace, name),
        )

    def increment_search_hits(self, module_ids: list[int]) -> None:
        """Bump `search_hits` for every module that appeared in a search result page."""
        for module_id in module_ids:
            self._count("UPDATE modules SET search_hits = search_hits + ? WHERE id = ?", (module_id,))

    # ── Stars (GitHub-style favourites; `module_stars` is truth, `modules.stars` a cache) ─────

    def star_module(self, module_id: int, account_id: int) -> bool:
        """Star a module for an account (idempotent). Returns True if this added a new star."""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO module_stars(module_id, account_id) VALUES (?, ?)",
            (module_id, account_id),
        )
        if cur.rowcount:
            self.conn.execute(
                "UPDATE modules SET stars = stars + 1 WHERE id = ?", (module_id,)
            )
        self.conn.commit()
        return cur.rowcount > 0

    def unstar_module(self, module_id: int, account_id: int) -> bool:
        """Remove an account's star (idempotent). Returns True if a star was removed."""
        cur = self.conn.execute(
            "DELETE FROM module_stars WHERE module_id = ? AND account_id = ?",
            (module_id, account_id),
        )
        if cur.rowcount:
            self.conn.execute(
                "UPDATE modules SET stars = stars - 1 WHERE id = ?", (module_id,)
            )
        self.conn.commit()
        return cur.rowcount > 0

    def is_starred(self, module_id: int, account_id: int) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM module_stars WHERE module_id = ? AND account_id = ?",
            (module_id, account_id),
        ).fetchone()
        return row is not None

    # ── Reviews / audits (0.8.0) ────────────────────────────────────────────────

    def upsert_review(
        self,
        module_id: int,
        version: str,
        account_id: int,
        *,
        rating: int,
        verdict: str | None,
        notes: str | None,
        now: str,
    ) -> None:
        """Create or replace the caller's review of a specific version (one per account per version).

        **A changed verdict clears the owner's `highlighted` flag** (0.33, S35); a rating- or notes-only
        edit keeps it. The pin is the owner's statement about the review they read, and since 0.32 the
        verdict is what `curated` counts, so an outside reviewer re-posting a pinned `concerns` as
        `verified` would otherwise raise `curated` with no act by the owner. Clearing on every edit
        would make the pin worthless over a typo. `IS` compares with NULL as a value (no verdict to a
        verdict is a change), and SQLite evaluates every `SET` against the old row, so the `CASE` reads
        the stored verdict whatever order the assignments are written in. Done in the upsert, so stored
        rows need no migration."""
        self.conn.execute(
            "INSERT INTO reviews(module_id, version, account_id, rating, verdict, notes, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(module_id, version, account_id) DO UPDATE SET "
            "highlighted = CASE WHEN reviews.verdict IS excluded.verdict "
            "THEN reviews.highlighted ELSE 0 END, "
            "rating = excluded.rating, verdict = excluded.verdict, notes = excluded.notes, "
            "updated_at = excluded.updated_at",
            (module_id, version, account_id, rating, verdict, notes, now, now),
        )
        self.conn.commit()

    def delete_review(self, module_id: int, version: str, account_id: int) -> bool:
        cur = self.conn.execute(
            "DELETE FROM reviews WHERE module_id = ? AND version = ? AND account_id = ?",
            (module_id, version, account_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_review_highlight(
        self, module_id: int, version: str, account_id: int, highlighted: bool
    ) -> bool:
        """Owner action: highlight/unhighlight one reviewer's review (SO accepted-answer style).
        Returns False if there is no such review."""
        cur = self.conn.execute(
            "UPDATE reviews SET highlighted = ? WHERE module_id = ? AND version = ? "
            "AND account_id = ?",
            (int(highlighted), module_id, version, account_id),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def list_reviews(self, module_id: int, version: str | None = None) -> list[sqlite3.Row]:
        """Reviews for a module (optionally one version), highlighted first, then newest. Joins the
        reviewer's account name."""
        where = "r.module_id = ?"
        params: list[Any] = [module_id]
        if version is not None:
            where += " AND r.version = ?"
            params.append(version)
        return self.conn.execute(
            f"SELECT r.*, a.name AS reviewer FROM reviews r JOIN accounts a ON a.id = r.account_id "
            f"WHERE {where} ORDER BY r.highlighted DESC, r.updated_at DESC",
            params,
        ).fetchall()

    def review_summary(self, module_id: int) -> dict[str, Any]:
        """Module-level aggregate for the card: review count, average rating, how many reviews the owner
        has highlighted, and how many of those curate (`CURATING_REVIEW`; `curated` when > 0, 0.32)."""
        row = self.conn.execute(
            "SELECT COUNT(*) AS n, AVG(r.rating) AS avg_rating, SUM(r.highlighted) AS highlighted, "
            f"SUM(CASE WHEN {CURATING_REVIEW} THEN 1 ELSE 0 END) AS outside "
            "FROM reviews r JOIN modules m ON m.id = r.module_id WHERE r.module_id = ?",
            (module_id,),
        ).fetchone()
        count = int(row["n"])
        return {
            "review_count": count,
            "avg_rating": round(float(row["avg_rating"]), 2) if count else None,
            "highlighted_count": int(row["highlighted"] or 0),
            "curated_count": int(row["outside"] or 0),
        }

    # ── Search / list ─────────────────────────────────────────────────────────

    def search_modules(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        gene: str | None = None,
        genome_build: str | None = None,
        species: int | None = None,
        human_only: bool = False,
        owner: str | None = None,
        license: str | None = None,
        namespace: str | None = None,
        featured: bool | None = None,
        include_blacklisted: bool = False,
        exclude_namespaces: list[str] | None = None,
        only_namespaces: list[str] | None = None,
        curated_only: bool = False,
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
        sort: str = "name",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[sqlite3.Row], int]:
        """Return (rows, total). Only modules with a current (non-yanked) latest are listed.

        Blacklisted namespaces are hidden unless `include_blacklisted` or a specific `namespace`
        filter is given. `featured` modules float to the top of every sort; `featured=True`
        restricts to them. `exclude_namespaces` / `only_namespaces` scope the result to a set of
        namespaces (used by the listing groups to hide or isolate test/sandbox spaces). Each row
        carries `featured`/`blacklisted` (from the namespaces table).

        The fact-table filters (0.17, three more in 0.46) are tri-state as parameters and match against the module's
        **current** version, the same scoping `gene` and `category` use: a module is what its latest
        version is, and a `gwas_effects.csv` dropped two releases ago should not keep answering the
        filter. `None` means "do not filter", which is not the same as `False`.
        """
        where: list[str] = ["m.latest_version IS NOT NULL"]
        params: list[Any] = []
        if not include_blacklisted and namespace is None:
            where.append("COALESCE(n.blacklisted, 0) = 0")
        if namespace:
            where.append("m.namespace = ?")
            params.append(namespace)
        if only_namespaces is not None:
            # An empty set means "nothing qualifies" (e.g. group=test with no test spaces) → no rows.
            if not only_namespaces:
                return [], 0
            where.append(f"m.namespace IN ({','.join('?' * len(only_namespaces))})")
            params.extend(only_namespaces)
        if exclude_namespaces:
            where.append(f"m.namespace NOT IN ({','.join('?' * len(exclude_namespaces))})")
            params.extend(exclude_namespaces)
        if curated_only:
            # Curated = at least one curating review (`CURATING_REVIEW`, 0.32).
            where.append(f"EXISTS (SELECT 1 FROM reviews r WHERE r.module_id = m.id AND {CURATING_REVIEW})")
        if featured:
            where.append(f"{_FEATURED} = 1")
        if q:
            where.append("(m.title LIKE ? OR m.description LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        if genome_build:
            where.append("m.genome_build = ?")
            params.append(genome_build)
        # The current version's organism. A NULL is *cannot say* and equals nothing, human included. `human_only` is
        # what a reader older than format 0.14 is shown (`version.reads_species`); both may apply at once.
        for taxon in ([species] if species is not None else []) + ([HUMAN] if human_only else []):
            where.append(
                "EXISTS (SELECT 1 FROM versions v WHERE v.module_id = m.id "
                "AND v.version = m.latest_version AND v.species = ?)"
            )
            params.append(taxon)
        if owner:
            where.append("m.owner = ?")
            params.append(owner)
        if license:
            where.append("m.license = ?")
            params.append(license)
        # The current version only (0.28.1), as the docstring has always said: through 0.28.0 these
        # matched any non-yanked version, so a gene dropped two releases ago kept the module listed.
        if gene:
            where.append(
                "EXISTS (SELECT 1 FROM versions v JOIN version_genes g ON g.version_id = v.id "
                "WHERE v.module_id = m.id AND v.version = m.latest_version AND g.gene = ?)"
            )
            params.append(gene)
        if category:
            where.append(
                "EXISTS (SELECT 1 FROM versions v JOIN version_categories c ON c.version_id = v.id "
                "WHERE v.module_id = m.id AND v.version = m.latest_version AND c.category = ?)"
            )
            params.append(category)
        if clin_sig:
            # The current version's variants in that ClinVar tier (format 0.8). A version compiled
            # before 0.8 has no `version_clin_sig` rows and never matches: not counted, not zero.
            where.append(
                "EXISTS (SELECT 1 FROM versions v JOIN version_clin_sig cs ON cs.version_id = v.id "
                "WHERE v.module_id = m.id AND v.version = m.latest_version "
                "AND cs.tier = ? AND cs.variants > 0)"
            )
            params.append(clin_sig)
        if pgs_id:
            # The current version names this PGS Catalog score (0.31, `version_pgs` from its `pgs.parquet`).
            # A version not yet projected has no rows and never matches: absent is not "does not carry it".
            where.append(
                "EXISTS (SELECT 1 FROM versions v JOIN version_pgs p ON p.version_id = v.id "
                "WHERE v.module_id = m.id AND v.version = m.latest_version AND p.pgs_id = ?)"
            )
            params.append(pgs_id.strip().upper())
        for column, wanted in (
            ("has_gene_validity", has_gene_validity),
            ("has_clinical_assertions", has_clinical_assertions),
            ("has_gwas_effects", has_gwas_effects),
            ("has_frequencies", has_frequencies),
            ("weighting_declared", weighting_declared),
            ("has_heritability", has_heritability),
            ("has_condition_facts", has_condition_facts),
            ("has_ancestry_panel", has_ancestry_panel),
        ):
            if wanted is None:
                continue
            # Scoped to the module's current version by joining on `m.latest_version`, so the answer
            # tracks what a downloader would actually get. Written as a correlated EXISTS rather than
            # a join on `versions` so it composes with the other predicates without multiplying rows.
            where.append(
                f"EXISTS (SELECT 1 FROM versions v WHERE v.module_id = m.id "
                f"AND v.version = m.latest_version AND COALESCE(v.{column}, 0) = ?)"
            )
            params.append(int(bool(wanted)))

        clause = " AND ".join(where)
        order = _SORT_SQL.get(sort, _SORT_SQL["name"])
        join = "LEFT JOIN namespaces n ON n.name = m.namespace"
        total = int(
            self.conn.execute(
                f"SELECT COUNT(*) AS n FROM modules m {join} WHERE {clause}", params
            ).fetchone()["n"]
        )
        rows = self.conn.execute(
            f"SELECT m.*, {_FEATURED} AS featured, "
            f"COALESCE(n.blacklisted, 0) AS blacklisted FROM modules m {join} "
            f"WHERE {clause} ORDER BY {_FEATURED} DESC, {order} LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return rows, total

    def catalog_counts(self) -> dict[str, int]:
        """What the catalog holds, for `/health` (S4). Four `COUNT(*)`s, no join and no scan of rows.

        Deliberately only facts a reader could already enumerate through `GET /modules` and the
        namespace routes — `/health` is unauthenticated, so it is not the place to start publishing
        numbers that were previously private. Account and key counts are absent for that reason and
        should stay absent. `versions` counts every version including yanked ones, with `yanked`
        beside it rather than subtracted out, because "how many are hidden" is its own question.

        **That premise was false on the polygon until 0.21.1**, and the counts stayed publishable on
        the strength of an argument that did not hold there: the listing excluded every test/sandbox
        namespace on both instances, so on a box holding nothing else this was the *only* route
        saying the catalog was non-empty, unauthenticated (S17). The repair was to the listing rather
        than to this endpoint — the numbers were right, and they were what told an author their
        rehearsal had landed. Re-check the enumerability claim whenever a listing filter becomes
        instance-dependent again; it is what licenses these four counts.
        """
        def one(sql: str) -> int:
            return int(self.conn.execute(sql).fetchone()["n"])

        return {
            "modules": one("SELECT COUNT(*) AS n FROM modules"),
            "versions": one("SELECT COUNT(*) AS n FROM versions"),
            "yanked": one("SELECT COUNT(*) AS n FROM versions WHERE yanked = 1"),
            "namespaces": one("SELECT COUNT(*) AS n FROM namespaces"),
        }

    # ── Moderation & key ops ────────────────────────────────────────────────

    def set_namespace_flags(
        self, namespace: str, *, featured: bool | None = None, blacklisted: bool | None = None
    ) -> bool:
        """Set featured/blacklisted on a namespace. Returns False if the namespace doesn't exist."""
        sets, params = [], []
        if featured is not None:
            sets.append("featured = ?")
            params.append(int(featured))
        if blacklisted is not None:
            sets.append("blacklisted = ?")
            params.append(int(blacklisted))
        if not sets:
            return self.namespace_owner(namespace) is not None
        params.append(namespace)
        cur = self.conn.execute(
            f"UPDATE namespaces SET {', '.join(sets)} WHERE name = ?", params
        )
        self.conn.commit()
        return cur.rowcount > 0

    def set_modules_featured(self, namespace: str, names: list[str], featured: bool) -> list[str]:
        """Set these modules' own featured flag, all in one transaction. Returns the names the namespace does not
        hold; with any of those, nothing is set."""
        absent = [name for name in names if self.get_module_row(namespace, name) is None]
        if not absent:
            self.conn.executemany(
                "UPDATE modules SET module_featured = ? WHERE namespace = ? AND name = ?",
                [(int(featured), namespace, name) for name in names],
            )
            self.conn.commit()
        return absent

    def rotate_api_key(self, old_key: str, new_key: str, *, revoke_others: bool) -> int | None:
        """Replace `old_key` with `new_key` for the same account, in one transaction (0.34.1).

        `None` when `old_key` is not a live key. Otherwise the number of keys revoked: `old_key` itself,
        plus every other key of the account with `revoke_others` (the leaked-key case, where the holder
        cannot tell which copies are out). The new key is inserted before anything is deleted, inside
        the same transaction, so a failure leaves the account exactly as it was."""
        with self.conn:
            row = self.conn.execute("SELECT account_id FROM api_keys WHERE key = ?", (old_key,)).fetchone()
            if row is None:
                return None
            account_id = int(row[0])
            self.conn.execute("INSERT INTO api_keys(key, account_id) VALUES (?, ?)", (new_key, account_id))
            if revoke_others:
                cur = self.conn.execute(
                    "DELETE FROM api_keys WHERE account_id = ? AND key != ?", (account_id, new_key)
                )
            else:
                cur = self.conn.execute("DELETE FROM api_keys WHERE key = ?", (old_key,))
            return cur.rowcount

    def revoke_api_key(self, key: str) -> bool:
        cur = self.conn.execute("DELETE FROM api_keys WHERE key = ?", (key,))
        self.conn.commit()
        return cur.rowcount > 0

    def merge_accounts(self, source_id: int, into_id: int, *, apply: bool) -> dict[str, Any]:
        """Fold everything `source` holds into `into`, for a person who lost the key to `source` and
        carried on as `into`. With `apply=False` the same statements run and are rolled back, so a
        dry run reports exactly what the apply would do rather than a second derivation of it.

        Moves, never deletes, with one exception. Namespace ownership, namespace and org roles (the
        higher of the two where both hold one), `published_by`, stars and reviews move to `into`. A
        star both accounts gave collapses to one. A review both wrote on the same version stays on
        `source`, which is kept as a row, so neither review is lost. The exception is `source`'s API
        keys, which are revoked: the premise is a key nobody controls any more, which is exactly the
        key that should stop working. `site_admin` does not travel, so a merge cannot escalate, and the
`source` row loses its install id and admin flag.

Run it on a connection of its own: the dry run rolls back the whole connection's transaction.
        """
        self.conn.commit()  # a dry run rolls back to here, so start from a clean transaction
        report: dict[str, Any] = {}
        c = self.conn

        report["namespaces"] = [
            r["name"] for r in c.execute(
                "SELECT name FROM namespaces WHERE account_id = ? ORDER BY name", (source_id,)
            ).fetchall()
        ]
        c.execute("UPDATE namespaces SET account_id = ? WHERE account_id = ?", (into_id, source_id))

        def fold_roles(table: str, scope: str) -> int:
            rows = c.execute(
                f"SELECT {scope}, role FROM {table} WHERE account_id = ?", (source_id,)
            ).fetchall()
            for row in rows:
                held = c.execute(
                    f"SELECT role FROM {table} WHERE {scope} = ? AND account_id = ?",
                    (row[scope], into_id),
                ).fetchone()
                role = higher_role(row["role"], held["role"] if held else None)
                c.execute(
                    f"INSERT OR REPLACE INTO {table}({scope}, account_id, role) VALUES (?, ?, ?)",
                    (row[scope], into_id, role),
                )
            c.execute(f"DELETE FROM {table} WHERE account_id = ?", (source_id,))
            return len(rows)

        report["namespace_memberships"] = fold_roles("namespace_members", "namespace")
        report["org_memberships"] = fold_roles("org_members", "org_id")

        report["versions"] = c.execute(
            "UPDATE versions SET published_by = ? WHERE published_by = ?", (into_id, source_id)
        ).rowcount

        shared = [
            r["module_id"] for r in c.execute(
                "SELECT module_id FROM module_stars WHERE account_id = ? AND module_id IN "
                "(SELECT module_id FROM module_stars WHERE account_id = ?)",
                (source_id, into_id),
            ).fetchall()
        ]
        for module_id in shared:
            c.execute(
                "DELETE FROM module_stars WHERE module_id = ? AND account_id = ?",
                (module_id, source_id),
            )
            c.execute("UPDATE modules SET stars = stars - 1 WHERE id = ?", (module_id,))
        report["stars_collapsed"] = len(shared)
        report["stars_moved"] = c.execute(
            "UPDATE module_stars SET account_id = ? WHERE account_id = ?", (into_id, source_id)
        ).rowcount

        report["reviews_moved"] = c.execute(
            "UPDATE reviews SET account_id = ? WHERE account_id = ? AND NOT EXISTS ("
            "SELECT 1 FROM reviews r2 WHERE r2.account_id = ? "
            "AND r2.module_id = reviews.module_id AND r2.version = reviews.version)",
            (into_id, source_id, into_id),
        ).rowcount
        report["reviews_kept_on_source"] = c.execute(
            "SELECT COUNT(*) FROM reviews WHERE account_id = ?", (source_id,)
        ).fetchone()[0]

        report["keys_revoked"] = c.execute(
            "DELETE FROM api_keys WHERE account_id = ?", (source_id,)
        ).rowcount
        # The husk keeps its name (the reviews that could not move are still signed with it) and
        # nothing else: no install id, so `/auth/register` from the old install cannot mint a key
        # for an empty account, and no admin flag, so a merged-away admin is not one any more.
        c.execute(
            "UPDATE accounts SET install_id = NULL, site_admin = 0 WHERE id = ?", (source_id,)
        )

        if apply:
            c.commit()
        else:
            c.rollback()
        return report

    def api_keys_for_account(self, account_id: int) -> list[str]:
        """Every live key of one account, as stored (plaintext), for `registry show-keys`."""
        return [r[0] for r in self.conn.execute(
            "SELECT key FROM api_keys WHERE account_id = ? ORDER BY rowid", (account_id,)
        ).fetchall()]

    def revoke_api_keys_for_account(self, name: str) -> int:
        row = self.account_by_name(name)
        if row is None:
            return 0
        cur = self.conn.execute("DELETE FROM api_keys WHERE account_id = ?", (row["id"],))
        self.conn.commit()
        return cur.rowcount


@contextmanager
def open_repository(db_path: Path, counts: Counts | None = None) -> Iterator[Repository]:
    """A repository on a connection of its own, closed at the end; whatever it left uncommitted is rolled back.

    **Never share one between threads (0.43.1).** Through 0.43.0 every request ran on one connection. SQLite
    serializes the calls and not the statements, and Python hands one cached statement to every thread that runs the
    same SQL, so two lookups running together could answer with each other's row and raise nothing: a key read as
    another account's, a manifest as another module's. A connection is also one transaction, so any thread's commit
    landed another's half-done write.
    """
    with closing(connect(db_path)) as conn:
        conn.execute(f"PRAGMA busy_timeout = {REQUEST_WAIT_MS}")
        yield Repository(conn, counts)
