"""Where `just-dna-format` is checked out: `JUST_DNA_FORMAT_CHECKOUT`, else beside this repo on the workstation.

`scripts/whale-suite.sh` sets it to a clone at the locked format release, so the tests that read upstream's examples run
on the release box too (V51). Without a checkout they skip, by name."""

import os
from pathlib import Path

FORMAT_CHECKOUT = Path(os.environ.get("JUST_DNA_FORMAT_CHECKOUT") or "/data/sources/just-dna-format")
