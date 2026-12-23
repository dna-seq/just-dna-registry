"""What a version's authored tables were drafted from, projected into the catalog (0.43, S24).

The licensing ledger names each source once per layer of the module, with the release it came from. The legs on the
drafted layer are the ones an author's tables stand on; every other layer is a derived table's, looked up by a server.
Kept in the catalog so that a module page never reads storage, and shown as recorded: no verdict on whether a release is
current (docs/ROADMAP.md, "Measured 2026-12-23", says why).
"""

import csv
import io
from collections.abc import Callable

from just_dna_format.layout import sidecar_relative_names

from just_dna_registry.db.repository import Repository
from just_dna_registry.manifest_views import DraftedFrom
from just_dna_registry.models.api import DraftedSource
from just_dna_registry.services.claims import BackfillReport
from just_dna_registry.storage.base import StorageBackend, version_key

#: Bumped whenever what a projection holds changes, so a backfill re-projects what an older one wrote.
PROJECTOR_VERSION = "1"

#: The layers an author's own tables are on. Upstream's `licensing.DRAFTED_LAYERS`, which is in the enricher, and the
#: catalog must not need that tier to read a ledger; a test holds the two equal.
DRAFTED_LAYERS: frozenset[str] = frozenset({"annotation"})


def project(read: Callable[[str], bytes | None]) -> DraftedFrom:
    """Read the ledger under whichever name this version stores it. Columns by presence, cells as recorded."""
    raw = next((data for name in sidecar_relative_names("sources.csv") if (data := read(name)) is not None), None)
    if raw is None:
        return DraftedFrom(projector=PROJECTOR_VERSION, sources=None)
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    legs = {
        (source, (row.get("dataset") or "").strip() or None)
        for row in rows
        if (row.get("layer") or "").strip() in DRAFTED_LAYERS and (source := (row.get("source") or "").strip())
    }
    return DraftedFrom(
        projector=PROJECTOR_VERSION,
        sources=[DraftedSource(source=s, dataset=d) for s, d in sorted(legs, key=lambda leg: (leg[0], leg[1] or ""))],
    )


def backfill(
    repo: Repository, storage: StorageBackend, *, every: bool = False, namespace: str | None = None
) -> BackfillReport:
    """Project each version that has no projection, or one an older projector wrote (`every`: all of them).

    Every version and not the latest alone, unlike the claims: it is one small file each, and a yank makes an older
    version the one the page shows. Each is stored on its own, so a failure leaves that one and the rest are done.
    """
    report = BackfillReport()
    for row in repo.drafted_from_rows(namespace):
        label = f"{row['namespace']}/{row['name']}@{row['version']}"
        stored = DraftedFrom.model_validate_json(row["drafted_from"]) if row["drafted_from"] else None
        if not every and stored is not None and stored.projector == PROJECTOR_VERSION:
            report.current += 1
            continue
        key = version_key(row["namespace"], row["name"], row["version"])

        def read(name: str, key: str = key) -> bytes | None:
            return storage.read_file(key, name) if storage.exists(key, name) else None

        try:
            repo.store_drafted_from(int(row["id"]), project(read).model_dump_json())
        except Exception as exc:  # noqa: BLE001 - one version's failure is reported, the rest go on
            report.failed.append(f"{label}: {type(exc).__name__}: {exc}")
            continue
        report.projected.append(label)
    return report
