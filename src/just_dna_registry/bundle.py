"""Which files a published version is made of, and the one archive holding them. Read off the manifest and nothing else,
by the server that serves them and by the store reader (`store.py`) that has no server to ask."""

import io
import json
import tarfile
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath
from typing import Any

from just_dna_format.integrity import IntegrityError, sha256_bytes, verify_manifest
from just_dna_format.manifest import ModuleManifest

from just_dna_registry.stored_manifest import manifest_file

MANIFEST = "manifest.json"


def _entries(manifest: ModuleManifest) -> dict[str, str | None]:
    return {
        e.name: e.sha256
        for e in [
            *manifest.artifact.files, *manifest.logs, *manifest.inputs, *(manifest.derived or []),
            *([manifest.logo] if manifest.logo is not None else []),
            *([manifest.readme] if manifest.readme is not None else []),
        ]
    }


def attested_files(manifest: ModuleManifest) -> dict[str, str | None]:
    """Every file the manifest attests, with the hash it gives (`None` for a provenance pointer that carries none).
    What it does not name is not part of the version, and is neither served nor packed."""
    files = _entries(manifest)
    if manifest.provenance is not None and manifest.provenance.file:
        files.setdefault(manifest.provenance.file, manifest.provenance.sha256)
    return files


def pack_version(manifest: ModuleManifest, raw: str, read: Callable[[str], bytes | None]) -> bytes:
    """A `tar.gz` of the whole version: `manifest.json` as stored (`raw`), then every file it attests that `read` finds
    (`None` skips one: a log or an input may not have been kept). A file of the artifact that is gone is an
    `IntegrityError`: a version without it is not the version. The provenance document is not in it. No mtimes."""
    artifact = {f.name for f in manifest.artifact.files}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:

        def _add(name: str, data: bytes) -> None:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        _add(MANIFEST, manifest_file(raw))
        for name in _entries(manifest):
            data = read(name)
            if data is not None:
                _add(name, data)
            elif name in artifact:
                raise IntegrityError(f"{name}: the manifest names it and the store has none")
    return buf.getvalue()


def verify_archive(data: bytes, folder: Path) -> ModuleManifest:
    """Unpack an archive `pack_version` made into the empty `folder` and check every file in it, or `IntegrityError`.
    The whole artifact must be there; a log, an input or a derived table may be missing, as `pack_version` allows, and
    one that came must match. It is checked against the manifest inside it, so this finds a damaged or incomplete
    archive and a file changed in storage, not a sender who rewrote the manifest too."""
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            members = {m.name: tar.extractfile(m).read() if m.isfile() else None for m in tar}  # type: ignore[union-attr]
    except (tarfile.TarError, EOFError, OSError, zlib.error) as exc:
        raise IntegrityError(f"the archive cannot be read whole: {exc}") from exc
    raw = members.pop(MANIFEST, None)
    if raw is None:
        raise IntegrityError(f"the archive has no {MANIFEST}")
    try:
        manifest = ModuleManifest.model_validate_json(raw)
    except ValueError as exc:
        raise IntegrityError(f"the archive's {MANIFEST} cannot be read by this client's format: {exc}") from exc
    # A later format may attest a kind of file this client's model drops (0.6 added two): checked by its hash, not refused.
    declared = {**dict(_named_hashes(json.loads(raw))), **attested_files(manifest)}
    for name, content in members.items():
        if name not in declared or content is None or leaves_folder(name):
            raise IntegrityError(f"{name}: not a file this version's manifest names, or outside its folder")
        if declared[name] is not None and sha256_bytes(content) != declared[name]:
            raise IntegrityError(f"{name}: the archive's file is not the one its manifest names")
        out = folder / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(content)
    verify_manifest(folder, manifest)
    return manifest


def _named_hashes(node: Any) -> Iterator[tuple[str, str]]:
    """Every `name` beside a `sha256` in a manifest as stored, whatever field holds it."""
    if isinstance(node, dict):
        if isinstance(node.get("name"), str) and isinstance(node.get("sha256"), str):
            yield node["name"], node["sha256"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from _named_hashes(child)


def leaves_folder(name: str) -> bool:
    return PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts
