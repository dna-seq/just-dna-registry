#!/usr/bin/env python3
"""Which latest versions on a live catalog carry X (desk #613).

    uv run --no-sync python scripts/catalog-census.py --url https://module-polygon.just-dna.life --has-file resolution.csv
    uv run --no-sync python scripts/catalog-census.py --url URL --gene CYP2 --manifest-path compilation.compiler_version

Reads public routes only (the listing, then each module's latest manifest through `RegistryClient`), makes no
endpoint, needs no token. Several criteria are joined with AND. Prints the counts first, then the modules that
match, so a census that read nothing says so in its first line.

Three rules it keeps, each the failure of one of the throwaway scripts it replaces:
- A `--manifest-path` naming no field of `ModuleManifest` is refused before anything is read: a typo would
  otherwise count every module as "absent" and read as a finding.
- A manifest that cannot be read is counted and named, never skipped: an empty match list then cannot mean
  "nothing was read".
- `--gene` compares case-folded prefixes over `stats.genes`, which is over every authored gene-bearing table
  since compiler 0.6.6 (RM121); a module compiled earlier may list fewer.
"""

import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, get_args, get_origin

import typer
from just_dna_format.manifest import ModuleManifest
from pydantic import BaseModel

from just_dna_registry.client import RegistryClient, RegistryError

app = typer.Typer(add_completion=False)
PER_PAGE = 100


@dataclass
class Census:
    cards: int = 0
    read: int = 0
    unreadable: list[tuple[str, str]] = field(default_factory=list)
    matched: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    values: Counter = field(default_factory=Counter)


def _model_of(annotation: Any) -> type[BaseModel] | None:
    """The pydantic model a field holds, through Optional/Union; None for a scalar, list or dict."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    if get_origin(annotation) in (list, dict, tuple, set):
        return None
    for arg in get_args(annotation):
        model = _model_of(arg)
        if model is not None:
            return model
    return None


def check_path(path: str) -> list[str]:
    """Split a dotted manifest path, refusing any segment that is not a field where it is named."""
    parts = path.split(".")
    model: type[BaseModel] | None = ModuleManifest
    for depth, part in enumerate(parts):
        if model is None:
            where = ".".join(parts[:depth])
            raise typer.BadParameter(f"{where} is not an object, so {path} cannot be read", param_hint="--manifest-path")
        if part not in model.model_fields:
            known = ", ".join(sorted(model.model_fields))
            raise typer.BadParameter(f"{part!r} is no field of {model.__name__}; known: {known}", param_hint="--manifest-path")
        model = _model_of(model.model_fields[part].annotation)
    return parts


def read_path(manifest: ModuleManifest, parts: list[str]) -> Any:
    value: Any = manifest
    for part in parts:
        if value is None:
            return None
        value = getattr(value, part)
    return value


def present(value: Any) -> bool:
    """Set and not empty: None, an empty list and an empty map are all "not carried"."""
    if value is None:
        return False
    if isinstance(value, (list, dict, tuple, set, str)):
        return len(value) > 0
    return True


def tally_key(value: Any) -> str | None:
    if isinstance(value, (str, int, float, bool)):
        return json.dumps(value)
    return None


def file_names(manifest: ModuleManifest) -> dict[str, list[str]]:
    places = {
        "inputs": [f.name for f in manifest.inputs],
        "derived": [f.name for f in manifest.derived],
        "artifact": [f.name for f in manifest.artifact.files] if manifest.artifact else [],
    }
    return places


def latest_cards(client: RegistryClient, include_blacklisted: bool) -> list[dict]:
    cards: list[dict] = []
    page = 1
    while True:
        body = client.list_modules(group="all", include_blacklisted=include_blacklisted, page=page, per_page=PER_PAGE)
        cards.extend(body["items"])
        if page * PER_PAGE >= body["total"] or not body["items"]:
            return cards
        page += 1


@app.command()
def main(
    url: str = typer.Option(..., help="The registry's base URL, e.g. https://module-registry.just-dna.life"),
    has_file: str | None = typer.Option(None, help="A file name in inputs, derived or artifact files (exact or basename)"),
    gene: str | None = typer.Option(None, help="A gene symbol prefix, case-folded, over stats.genes"),
    manifest_path: str | None = typer.Option(None, help="A dotted ModuleManifest path, e.g. compilation.compiler_version; set and non-empty matches"),
    include_blacklisted: bool = typer.Option(False, help="Count blacklisted modules too"),
    as_json: bool = typer.Option(False, "--json", help="Print one JSON object instead of text"),
) -> None:
    """Census the latest version of every module on one catalog."""
    if not (has_file or gene or manifest_path):
        raise typer.BadParameter("name at least one of --has-file, --gene, --manifest-path")
    parts = check_path(manifest_path) if manifest_path else None
    client = RegistryClient(url)
    census = Census()
    cards = latest_cards(client, include_blacklisted)
    census.cards = len(cards)
    for card in cards:
        ident = f"{card['namespace']}/{card['name']}@{card.get('latest_version')}"
        if not card.get("latest_version"):
            census.unreadable.append((ident, "no live version"))
            continue
        try:
            manifest = client.manifest(card["namespace"], card["name"], card["latest_version"])
        except (RegistryError, ValueError) as exc:  # ValueError: pydantic's ValidationError subclasses it
            census.unreadable.append((ident, f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}"))
            continue
        census.read += 1
        found: dict[str, Any] = {}
        if parts is not None:  # tallied over every manifest read, before any criterion drops it
            value = read_path(manifest, parts)
            key = tally_key(value)
            census.values[key if key is not None else ("<set>" if present(value) else "<absent>")] += 1
        if has_file:
            hits = [
                f"{place}:{name}"
                for place, names in file_names(manifest).items()
                for name in names
                if name == has_file or name.rsplit("/", 1)[-1] == has_file
            ]
            if not hits:
                continue
            found["files"] = hits
        if gene:
            prefix = gene.casefold()
            genes = sorted(g for g in (manifest.stats.genes if manifest.stats else []) if g.casefold().startswith(prefix))
            if not genes:
                continue
            found["genes"] = genes
        if parts is not None:
            if not present(value):
                continue
            found[".".join(parts)] = value if key is not None else f"<{type(value).__name__}>"
        census.matched.append((ident, found))
    report(census, url, as_json)
    if census.read == 0:
        raise typer.Exit(3)


def report(census: Census, url: str, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps({
            "url": url, "cards": census.cards, "read": census.read, "matched": len(census.matched),
            "unreadable": [{"module": m, "why": w} for m, w in census.unreadable],
            "values": dict(census.values), "modules": [{"module": m, **f} for m, f in census.matched],
        }, default=str, indent=2))
        return
    typer.echo(f"{url}: {census.cards} modules listed, {census.read} latest manifests read, "
               f"{len(census.unreadable)} unreadable, {len(census.matched)} match")
    for module, why in census.unreadable:
        typer.echo(f"  unreadable {module}: {why}")
    if census.values:
        typer.echo("  values at the path (over every manifest read, before the other criteria):")
        for value, n in census.values.most_common(20):
            typer.echo(f"    {n:4d}  {value}")
    for module, found in census.matched:
        detail = "; ".join(f"{k}={', '.join(v) if isinstance(v, list) else v}" for k, v in found.items())
        typer.echo(f"  {module}  {detail}")


if __name__ == "__main__":
    app()
