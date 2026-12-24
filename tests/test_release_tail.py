"""`scripts/release-tail.py`'s pure steps (desk #793): what `cut` writes, what the lock check lets through, what the
suite gate reads. The ssh, PyPI and box legs are exercised by a release, not here.
"""

import importlib.util
import re
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("release_tail", ROOT / "scripts" / "release-tail.py")
release_tail = importlib.util.module_from_spec(_spec)
sys.modules["release_tail"] = release_tail
_spec.loader.exec_module(release_tail)

NAME = "just-dna-registry"


def test_next_patch_counts_past_nine() -> None:
    assert release_tail.next_patch("0.38.9") == "0.38.10"
    assert release_tail.next_patch("1.0.0") == "1.0.1"


def test_stamp_moves_the_project_version_only() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    current = tomllib.loads(text)["project"]["version"]
    stamped = release_tail.stamp_pyproject(text, current, "9.9.9")
    assert tomllib.loads(stamped)["project"]["version"] == "9.9.9"
    assert stamped.replace('version = "9.9.9"', f'version = "{current}"', 1) == text
    with pytest.raises(ValueError):
        release_tail.stamp_pyproject(text, "0.0.0-not-this", "9.9.9")


def test_date_heading_dates_unreleased_and_leaves_a_dated_one() -> None:
    text = "# Changelog\n\n## [0.2.1] — unreleased\n\n- a\n\n## [0.2.0] — 2026-01-02\n"
    dated = release_tail.date_heading(text, "0.2.1", "2026-12-19")
    assert "## [0.2.1] — 2026-12-19\n" in dated
    assert dated.replace("2026-12-19", "unreleased", 1) == text
    assert release_tail.date_heading(text, "0.2.0", "2026-12-19") == text
    with pytest.raises(ValueError):
        release_tail.date_heading(text, "0.3.0", "2026-12-19")
    with pytest.raises(ValueError):
        release_tail.date_heading("## [0.2.1] — someday\n", "0.2.1", "2026-12-19")


def test_the_real_changelog_carries_the_stamped_version_heading() -> None:
    # Floor for the two above: the heading shape they parse is the one the changelog uses.
    text = (ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert re.search(rf"^## \[{re.escape(version)}\] — ", text, re.MULTILINE)


def test_the_lock_check_passes_only_this_packages_version() -> None:
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    current = release_tail.lock_version(lock, NAME)
    assert current is not None, "the reader found no just-dna-registry entry in uv.lock"
    moved = lock.replace(f'name = "{NAME}"\nversion = "{current}"', f'name = "{NAME}"\nversion = "9.9.9"', 1)
    assert moved != lock
    assert release_tail.lock_moves_only_self(lock, moved, NAME, "9.9.9")
    # A dependency that floats with it: refused.
    other = re.search(
        r'^\[\[package\]\]\nname = "(?!just-dna-registry")[^"]+"\nversion = "([^"]+)"$', lock, re.MULTILINE
    )
    assert other is not None
    floated = moved.replace(other[0], other[0].replace(other[1], other[1] + ".post9"), 1)
    assert not release_tail.lock_moves_only_self(lock, floated, NAME, "9.9.9")
    # The wrong version, or none moved: refused.
    assert not release_tail.lock_moves_only_self(lock, moved, NAME, "9.9.8")
    assert not release_tail.lock_moves_only_self("no packages\n", moved, NAME, "9.9.9")


def test_the_suite_gate_wants_green_on_the_same_trees() -> None:
    trees = "aaa bbb ccc ddd"
    assert release_tail.suite_verdict(f"green {trees} \n", trees) == (True, "green")
    ok, why = release_tail.suite_verdict(f"green {trees}\nflaky tests/test_x.py::t\n", trees)
    assert ok and "flaky tests/test_x.py::t" in why
    assert release_tail.suite_verdict(f"red {trees}\n", trees)[0] is False
    assert release_tail.suite_verdict("green aaa bbb ccc eee\n", trees)[0] is False
    assert release_tail.suite_verdict("", trees)[0] is False


def test_the_suite_trees_are_read_from_a_commit() -> None:
    trees = release_tail.trees_of("HEAD").split()
    assert len(trees) == len(release_tail.SUITE_TREES)
    assert all(re.fullmatch(r"[0-9a-f]{40}", t) for t in trees)


def test_the_boxes_deploy_polygon_first() -> None:
    assert list(release_tail.BOXES) == ["polygon", "production"]


def test_a_worktree_on_another_checkouts_environment_is_named(tmp_path: Path) -> None:
    main, mine, other = tmp_path, tmp_path / ".worktrees" / "mine", tmp_path / ".worktrees" / "other"
    checkouts = [main, mine, other]
    for venv in (main / ".venv", other / ".venv", mine / "env", tmp_path.parent / "venvs" / tmp_path.name):
        venv.mkdir(parents=True)
    link = mine / ".venv"
    assert release_tail.borrowed_venv(mine, checkouts) is None  # none at all
    for target, owner in (
        (main / ".venv", main), (other / ".venv", other), (mine / "env", None),
        (tmp_path.parent / "venvs" / tmp_path.name, None),
    ):
        link.symlink_to(target)
        assert release_tail.borrowed_venv(mine, checkouts) == owner, target
        link.unlink()
    link.mkdir()
    assert release_tail.borrowed_venv(mine, checkouts) is None
