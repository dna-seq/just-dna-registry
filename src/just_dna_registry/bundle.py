"""Which files a published version is made of, and the one archive holding them. Read off the manifest and nothing else,
by the server that serves them and by the store reader (`store.py`) that has no server to ask."""

import io
import tarfile
from collections.abc import Callable

from just_dna_format.manifest import ModuleManifest

from just_dna_registry.stored_manifest import manifest_file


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
    (`None` skips one: a log or an input may not have been kept). The provenance document is not in it. No mtimes."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:

        def _add(name: str, data: bytes) -> None:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        _add("manifest.json", manifest_file(raw))
        for name in _entries(manifest):
            data = read(name)
            if data is not None:
                _add(name, data)
    return buf.getvalue()
