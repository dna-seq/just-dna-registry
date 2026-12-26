"""A human-only pass asked of a module about another organism is refused before anything is spent (0.44 item 4).

Upstream's passes refuse it themselves (`SpeciesMismatch`, their RM667), but only once they run: here that is after a live
leg was charged and the enrichment permit taken. So `/check`, `/derived` and `/drafts` ask upstream's own gate first, over
the uploaded `module_spec.yaml` alone. Which pass covers which taxa is upstream's table (`PASS_SPECIES`), never restated here;
what is ours is only which of its passes each of our options runs, and `tests/test_species_gate.py` holds that to it.

A species the module *states* never refuses `enrich`: it declines its human sources itself and reports it
(`EnrichmentResult.declined`), so such a module publishes and `/check` with no optional pass still answers. An animal's
assembly with *no* species stated is the other cause (format 0.15, their RM706): nothing human-only runs, `enrich` included,
so the whole request is refused with the line to add.
"""

import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

from just_dna_registry.services.publish import PublishError, normalize_module_block
from just_dna_registry.specfiles import SPEC_YAML

#: The upstream functions each optional `/check` pass runs, by the option's name.
CHECK_PASSES: dict[str, tuple[str, ...]] = {
    "frequencies": ("enrich_frequencies",),
    "literature": ("enrich_literature",),
    "identifiers": ("check_identifiers",),
    "acmg": ("verify_acmg_sf",),
    "pgx": ("enrich_pgx", "enrich_clinpgx", "enrich_dosage_sensitivity"),
    "repeat_bands": ("check_repeat_bands",),
    "drug_labels": ("check_drug_labels",),
    "variant_impact": ("check_variant_impact",),
    "litvar": ("check_literature_coverage",),
}

#: The drafter each `/drafts` source runs.
DRAFTERS: dict[str, tuple[str, ...]] = {
    "clinvar": ("draft_gene_panel",),
    "pubmind": ("draft_gene_panel_from_pubmind",),
    "civic": ("draft_panel_from_civic",),
    "mitomap-miss": ("draft_panel_from_mitomap_miss",),
    "clinpgx": ("draft_pharm_variants",),
    "cpic": ("draft_gene",),
    "strchive": ("draft_repeat_loci",),
    "gwas": ("draft_from_gwas",),
}


def derived_passes(commands: Iterable[str]) -> dict[str, tuple[str, ...]]:
    """The upstream function behind each `passes=` command, read off upstream's table."""
    from just_dna_enricher.pass_species import PASS_SPECIES

    return {
        command: tuple(name for name, covers in PASS_SPECIES.items() if covers.command == command)
        for command in commands
    }


def _refusals(module_spec: bytes, functions: Iterable[str]) -> dict[str, Any]:
    """Upstream's `SpeciesMismatch` for each of `functions` that refuses this `module_spec.yaml`, by name.

    Empty where the species cannot be read: that refusal is the validation's or the drafter's, in its own words. The file goes
    through the same `module:` normalization as the run, or a key we drop there would hide the species here."""
    from just_dna_enricher.pass_species import SpeciesDeclarationError, SpeciesMismatch, require_species

    refused: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp:
        spec_dir = Path(tmp)
        (spec_dir / SPEC_YAML).write_bytes(module_spec)
        try:
            normalize_module_block(spec_dir)
        except (yaml.YAMLError, UnicodeDecodeError):
            return {}
        for function in functions:
            try:
                require_species(spec_dir, pass_name=function)
            except SpeciesDeclarationError:
                return {}
            except SpeciesMismatch as exc:
                refused[function] = exc
    return refused


def _declines(mismatch: Any) -> bool:
    """Whether `enrich()` carries on past this refusal, declining its human sources: upstream's own test, by member."""
    return mismatch.cause == "taxon_outside_coverage" and mismatch.declined is not None


def enrich_declines(module_spec: bytes) -> bool:
    """Whether `enrich()` would ask none of its sources about this module, and so leave its tables as they are.

    Not true of a module it refuses outright: that one has no enrichment to size, charge for or skip."""
    return any(_declines(exc) for exc in _refusals(module_spec, ("enrich",)).values())


def whole_run_refusal(mismatch: Any, module_spec: bytes) -> PublishError:
    """The `422` for a mismatch `enrich()` raises rather than declines.

    Worded here and never from upstream's sentence, which names the file by its path in our temporary folder."""
    from just_dna_format.spelling import ASSEMBLIES

    if mismatch.cause != "species_unstated":
        return PublishError("species_mismatch", errors=[f"enrich cannot answer for this module's organism ({mismatch.cause})"])
    build = yaml.safe_load(module_spec)["genome_build"]
    taxon = ASSEMBLIES[build].taxon
    return PublishError(
        "species_unstated",
        errors=[
            f"{SPEC_YAML} states no species, and its genome_build {build} is an assembly of NCBI taxon {taxon}. "
            f"The sources here answer for humans only, so none was asked. Add `species: {taxon}` to {SPEC_YAML}"
        ],
        extra={"genome_build": build, "species_to_state": taxon},
    )


def refuse_other_species(uploads: Mapping[str, bytes], asked: Mapping[str, tuple[str, ...]]) -> None:
    """Raise `PublishError("species_unstated")` where nothing here can run on this module, whatever was asked; else
    `PublishError("species_mismatch")` naming every pass in `asked` that cannot answer for the organism it states."""
    module_spec = uploads[SPEC_YAML]
    refused = _refusals(module_spec, ["enrich", *(function for functions in asked.values() for function in functions)])
    for exc in refused.values():
        if not _declines(exc):
            raise whole_run_refusal(exc, module_spec)
    named = {function for functions in asked.values() for function in functions} & refused.keys()
    if named:
        raise PublishError(
            "species_mismatch",
            errors=[
                f"{option}: {refused[function]}"
                for option, functions in asked.items() for function in functions if function in named
            ],
            extra={
                "passes": [option for option, functions in asked.items() if named & set(functions)],
                "species": next(refused[function].declined.species for function in named),
            },
        )
