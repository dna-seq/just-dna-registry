"""CPIC advice keyed on two genes is never drafted as one gene's (upstream RM754, enricher 0.15.1).

CPIC keys phenytoin and fosphenytoin on CYP2C9 *and* HLA-B. Through enricher 0.15.0 a draft wrote "No adjustments needed" under
CYP2C9 alone and dropped "do not use" for carriers of HLA-B*15:02, from the published snapshot too. Through the route here, on the
real snapshot, whichever build of it this box holds.
"""

import csv
import io
import tarfile
from pathlib import Path

import pytest
from test_draft_api import _real_snapshot
from test_preflight_api import (  # noqa: F401 — the two autouse fixtures register for this module
    _AUTH,
    _app,
    no_network,
    pinned_environment,
)
from test_v05 import _files

_CPIC = _real_snapshot("cpic")


def _drafted(tmp_path: Path, drug: str) -> tuple[list[dict[str, str]], str]:
    """The diplotype rows, and everything else the archive says as one text."""
    yaml = [f for f in _files() if f[1][0] == "module_spec.yaml"]
    answer = _app(tmp_path, cpic_cache=_CPIC, declared_use="non_commercial").post(
        "/api/v1/drafts", params={"source": "cpic", "gene": "CYP2C9", "drug": drug}, files=yaml, headers=_AUTH
    )
    assert answer.status_code == 200, answer.text
    with tarfile.open(fileobj=io.BytesIO(answer.content), mode="r:gz") as tar:
        held = {m.name: tar.extractfile(m).read().decode() for m in tar.getmembers() if m.isfile()}  # type: ignore[union-attr]
    [table] = [name for name in held if name.endswith("diplotypes.csv")]
    rows = list(csv.DictReader(io.StringIO(held.pop(table))))
    assert rows, "a draft of CYP2C9 with no diplotype at all proves nothing about its drugs"
    return rows, "\n".join(held.values())


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
@pytest.mark.parametrize("drug", ["phenytoin", "fosphenytoin"])
def test_advice_that_depends_on_hla_b_is_not_drafted_as_cyp2c9s(tmp_path: Path, drug: str) -> None:
    rows, said = _drafted(tmp_path, drug)
    assert not [r for r in rows if r.get("drug")]
    # A snapshot built since the fix names the partner gene; an older one lost it, and its two answers read as a conflict.
    assert "HLA-B" in said or "conflicting CPIC advice" in said, said[-1500:]


@pytest.mark.skipif(_CPIC is None, reason="this box has no CPIC snapshot")
def test_a_drug_cpic_keys_on_cyp2c9_alone_is_still_drafted(tmp_path: Path) -> None:
    """The floor under the test above: an empty draft would pass it for every drug."""
    rows, _ = _drafted(tmp_path, "celecoxib")
    advised = [r for r in rows if r.get("drug")]
    assert {r["drug"] for r in advised} == {"celecoxib"} and {r["gene"] for r in advised} == {"CYP2C9"}
