"""Every tracked script is committed executable (desk #728).

The clones here live on an NTFS disk with ``core.fileMode false``, so git records a new script as ``100644``
whatever the disk says, and ``./script.py`` then fails on a fresh clone or in CI. The mode is read from the index,
the only place that knows it: on the disk every file looks executable.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXECUTABLE = "100755"
SYMLINK = "120000"


def tracked_scripts(root: Path) -> dict[str, str]:
    """``path -> index mode`` of every tracked file that starts with ``#!``."""
    listing = subprocess.run(
        ["git", "ls-files", "--stage", "-z"], cwd=root, check=True, capture_output=True, text=True
    ).stdout
    scripts = {}
    for entry in filter(None, listing.split("\0")):
        stage, _, name = entry.partition("\t")
        mode = stage.split()[0]
        path = root / name
        if mode == SYMLINK or not path.is_file():
            continue
        with path.open("rb") as handle:
            if handle.read(2) == b"#!":
                scripts[name] = mode
    return scripts


def not_executable(scripts: dict[str, str]) -> list[str]:
    return sorted(name for name, mode in scripts.items() if mode != EXECUTABLE)


@pytest.mark.skipif(
    shutil.which("git") is None or not (ROOT / ".git").exists(), reason="not a git checkout: no index to read"
)
def test_every_tracked_script_is_committed_executable() -> None:
    scripts = tracked_scripts(ROOT)
    # Floor: a listing that stopped matching would leave nothing to check, and the assertion below would pass.
    assert len(scripts) >= 3, f"only {sorted(scripts)} read as scripts: has the listing changed shape?"
    wrong = not_executable(scripts)
    assert not wrong, f"committed without the executable bit: git update-index --chmod=+x {' '.join(wrong)}"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_the_check_refuses_a_script_added_without_the_bit(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "core.fileMode", "false")
    for name in ("plain.py", "fixed.py"):
        (tmp_path / name).write_text("#!/usr/bin/env python3\n", encoding="utf-8")
    (tmp_path / "module.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "plain.py", "module.py")
    git("add", "--chmod=+x", "fixed.py")

    scripts = tracked_scripts(tmp_path)
    assert set(scripts) == {"plain.py", "fixed.py"}
    assert not_executable(scripts) == ["plain.py"]
