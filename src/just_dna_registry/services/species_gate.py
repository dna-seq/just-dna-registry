"""A human-only pass asked of a module about another organism is refused before anything is spent (0.44 item 4).

Upstream's passes refuse it themselves (`SpeciesMismatch`, their RM667), but only once they run: here that is after a live
leg was charged and the enrichment permit taken. So `/check`, `/derived` and `/drafts` ask upstream's own gate first, over
the uploaded `module_spec.yaml` alone. Which pass covers which taxa is upstream's table (`PASS_SPECIES`), never restated here;
what is ours is only which of its passes each of our options runs, and `tests/test_species_gate.py` holds that to it.

`enrich` is not asked about: it declines its human sources itself and reports it (`EnrichmentResult.declined`), so a publish
is never refused over the species and `/check` with no optional pass still answers.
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


def _declined(module_spec: bytes, functions: Iterable[str]) -> dict[str, Any]:
    """Upstream's `SpeciesMismatch` for each of `functions` that cannot answer for this `module_spec.yaml`, by name.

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


def enrich_declines(module_spec: bytes) -> bool:
    """Whether `enrich()` would ask none of its sources about this module, and so leave its tables as they are."""
    return bool(_declined(module_spec, ("enrich",)))


def refuse_other_species(uploads: Mapping[str, bytes], asked: Mapping[str, tuple[str, ...]]) -> None:
    """Raise `PublishError("species_mismatch")` naming every pass in `asked` that cannot answer for this module's organism."""
    refused = _declined(uploads[SPEC_YAML], [function for functions in asked.values() for function in functions])
    if refused:
        raise PublishError(
            "species_mismatch",
            errors=[
                f"{option}: {refused[function]}"
                for option, functions in asked.items() for function in functions if function in refused
            ],
            extra={
                "passes": [option for option, functions in asked.items() if refused.keys() & set(functions)],
                "species": next(exc.declined.species for exc in refused.values()),
            },
        )
