"""A published manifest is served, bundled and amended as the JSON that was stored, never as a dump of this server's model.

`ModuleManifest` names every field its own format release knows, so a dump of an older version gains each newer field as
`null`, and a reader of that older format refuses the document it once accepted (S49: 0.12.1 manifests served with 0.13's
`drafted_copies: null`). Parse one to read it; hand on what was stored."""

import json
from typing import Any

from pydantic import BaseModel


def amend_manifest(raw: str, changes: dict[str, Any]) -> str:
    """The stored manifest with the top-level keys in `changes` replaced and nothing else moved, as compact JSON.

    A model among the values is written as its own fields; a dict is merged into the object stored there, one level down."""
    document = json.loads(raw)
    for key, value in changes.items():
        if isinstance(value, BaseModel):
            document[key] = value.model_dump(mode="json")
        elif isinstance(value, dict):
            document[key] = {**document[key], **value}
        else:
            document[key] = value
    return json.dumps(document, ensure_ascii=False, separators=(",", ":"))


def manifest_file(raw: str) -> bytes:
    """`manifest.json` as a version's folder and its archive hold it: the stored document, indented."""
    return json.dumps(json.loads(raw), ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
