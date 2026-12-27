"""`scripts/preview-follow.py` (desk #1375): what tells a preview from the release it is numbered as, and what is refused
before anything is installed. The build, the install and the suite are run by following a preview, not here.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("preview_follow", ROOT / "scripts" / "preview-follow.py")
follow = importlib.util.module_from_spec(_spec)
sys.modules["preview_follow"] = follow
_spec.loader.exec_module(follow)


def _installed(site: Path, package: str, url: str | None) -> None:
    info = site / f"{package}-1.0.dist-info"
    info.mkdir(parents=True)
    if url:
        (info / "direct_url.json").write_text(json.dumps({"url": url, "archive_info": {}}), encoding="utf-8")


def test_the_commit_is_read_from_where_every_package_came_from(tmp_path: Path) -> None:
    for package in follow.PACKAGES:
        _installed(tmp_path / "all", package, f"file:///x/wheels-abc12345/{package}-1.0-py3-none-any.whl")
    assert follow.commit_of(follow.installed_from(tmp_path / "all")) == "abc12345"
    # A `uv sync` that put one of PyPI's back: no preview, whatever the other two say.
    for package in follow.PACKAGES:
        url = None if package == "just_dna_compiler" else f"file:///x/wheels-abc12345/{package}.whl"
        _installed(tmp_path / "mixed", package, url)
    assert follow.commit_of(follow.installed_from(tmp_path / "mixed")) is None
    assert follow.commit_of(follow.installed_from(tmp_path / "empty")) is None


def test_two_commits_mixed_are_no_preview() -> None:
    wheels = dict.fromkeys(follow.PACKAGES, "/x/wheels-aaaaaaaa/w.whl")
    assert follow.commit_of(wheels) == "aaaaaaaa"
    assert follow.commit_of({**wheels, "just_dna_format": "/x/wheels-bbbbbbbb/w.whl"}) is None


def test_a_folder_is_whole_with_one_wheel_of_each(tmp_path: Path) -> None:
    for package in follow.PACKAGES[:2]:
        (tmp_path / f"{package}-1.0-py3-none-any.whl").touch()
    assert follow.missing_wheels(tmp_path) == ["just_dna_enricher"]
    (tmp_path / "just_dna_enricher-1.0-py3-none-any.whl").touch()
    assert follow.missing_wheels(tmp_path) == []
    (tmp_path / "just_dna_enricher-1.1-py3-none-any.whl").touch()
    assert follow.missing_wheels(tmp_path) == ["just_dna_enricher"]


def test_an_environment_two_worktrees_use_is_seen(tmp_path: Path) -> None:
    venv = tmp_path / "venv"
    venv.mkdir()
    trees = [tmp_path / n for n in ("a", "b", "c")]
    for tree in trees:
        tree.mkdir()
    for tree in trees[:2]:
        (tree / ".venv").symlink_to(venv)
    assert follow.sharing(trees[0] / ".venv", trees, trees[0]) == [trees[1]]
    (trees[2] / ".venv").mkdir()
    assert follow.sharing(trees[2] / ".venv", trees, trees[2]) == []


def test_the_release_is_the_locks_own() -> None:
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    assert follow.locked_release(lock).startswith("v0.")


@pytest.fixture
def upstream(tmp_path: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path, check=True, capture_output=True)

    source = tmp_path / "schema" / "src" / "just_dna_format" / "resolution.py"
    source.parent.mkdir(parents=True)
    git("init", "-q")
    source.write_text("def old(): ...\n", encoding="utf-8")
    git("add", "schema")
    git("commit", "-qm", "release")
    git("tag", "v1")
    source.write_text("def old(): ...\ndef new_key(): ...\n", encoding="utf-8")
    git("commit", "-qam", "preview")
    return tmp_path


def test_a_probe_must_tell_the_preview_from_the_release(upstream: Path) -> None:
    def trouble(probe: str) -> str | None:
        return follow.probe_trouble(upstream, "HEAD", "v1", probe)

    assert trouble("just_dna_format.resolution:new_key") is None
    assert "already" in trouble("just_dna_format.resolution:old")
    assert "holds no" in trouble("just_dna_format.resolution:new")  # a whole word, not a part of one
    assert "is not MODULE:NAME" in trouble("just_dna_format.resolution")
    assert "is not MODULE:NAME" in trouble("os:path")


def test_a_release_the_clone_does_not_know_is_refused_not_passed(upstream: Path) -> None:
    with pytest.raises(follow.Refused):
        follow.probe_trouble(upstream, "HEAD", "v2", "just_dna_format.resolution:new_key")
