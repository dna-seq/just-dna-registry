"""The stamped version's changelog heading carries its date (desk #611).

0.35.0's tag and sdist shipped with ``## [0.35.0] — unreleased``: the version in ``pyproject.toml`` was stamped
and the heading under it was not, and a tag is immutable, so it took a fix-forward commit. Between releases the
stamp lags behind ``[Unreleased]`` and this passes on the previous release's dated heading; it bites only from
the stamp to the cut, which is when it matters.
"""

import re
import tomllib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADING = re.compile(r"^## \[(?P<version>[^\]]+)\](?P<rest>.*)$", re.MULTILINE)
DATED = re.compile(r"^\s*[—–-]\s*(?P<date>\d{4}-\d{2}-\d{2})\s*$")


def stamped_version() -> str:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def headings(changelog: str) -> dict[str, str]:
    return {m["version"]: m["rest"] for m in HEADING.finditer(changelog)}


def heading_date(rest: str) -> date | None:
    m = DATED.match(rest)
    return date.fromisoformat(m["date"]) if m else None


def test_the_reader_finds_the_changelogs_release_headings() -> None:
    # Floor: a heading format that moved would leave nothing to check, and every assertion below would pass.
    found = headings((ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8"))
    dated = [v for v, rest in found.items() if heading_date(rest)]
    assert len(dated) >= 10, f"only {len(dated)} dated release headings read: has the heading format moved?"


def test_the_stamped_version_has_a_dated_heading() -> None:
    version = stamped_version()
    found = headings((ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert version in found, f"pyproject.toml is stamped {version} and docs/CHANGELOG.md has no ## [{version}] heading"
    assert heading_date(found[version]) is not None, (
        f"## [{version}]{found[version]} is not dated: stamp the release date before the cut (0.35.0 shipped unreleased)"
    )


def test_the_check_refuses_the_undated_shapes() -> None:
    # The shape that shipped in 0.35.0, and the other ways a heading can be left undated.
    for rest in (" — unreleased", " — Unreleased", "", " — 2026-12", " — TBD"):
        assert heading_date(rest) is None, rest
    assert heading_date(" — 2026-12-07") == date(2026, 12, 7)
