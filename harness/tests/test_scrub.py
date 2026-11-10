"""Tests for `harness scrub` — the default pre-public-branch gate.

The harness resolves ROOT from its own file path, so each fixture repo runs
a copy of the harness inside it (same idiom as test_gate.py).
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REAL_BIN = Path(__file__).resolve().parent.parent / "bin"

CLEAN_FILE = "# Note\n\nDatabase at localhost:5432, user `dailytea`.\n"
# `+` concatenation: implicit joins get re-merged by ruff format, re-creating
# the self-flag. No piece may match scrub's own patterns.
DIRTY_FILE = (
    "Old checkout was at /Users/"
    + "realname"
    + "/Documents/cs/proj.\n"
    + "Contact: dhruv@"
    + "example-real"
    + ".org\n"
)

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@" + "e.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@" + "e.com",
    "PATH": os.environ["PATH"],
}


@pytest.fixture(scope="module")
def git_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A git repo containing a copy of the harness on its own tree."""
    repo = tmp_path_factory.mktemp("scrub")
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    bin_dir = repo / "harness" / "bin"
    bin_dir.mkdir(parents=True)
    shutil.copytree(
        REAL_BIN,
        bin_dir,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (repo / "docs").mkdir()
    (repo / "docs" / "clean.md").write_text(CLEAN_FILE)
    for args in (["add", "."], ["commit", "-m", "base"]):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=GIT_ENV)
    # ROOT comes from the harness's own location: prove it is this repo, which has
    # no task files, and not the checkout the copy came from.
    assert _run(repo, "task", "list").stdout == ""
    return repo


def _run(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_clean_repo_passes(git_repo: Path) -> None:
    r = _run(git_repo, "scrub")
    assert r.returncode == 0, r.stdout + r.stderr


def test_home_path_and_email_fail(git_repo: Path) -> None:
    (git_repo / "notes" / "dirty.md").parent.mkdir(parents=True)
    (git_repo / "notes" / "dirty.md").write_text(DIRTY_FILE)
    subprocess.run(["git", "add", "notes/dirty.md"], cwd=git_repo, check=True, capture_output=True)
    r = _run(git_repo, "scrub")
    assert r.returncode == 1
    assert "home path" in r.stdout
    assert "email" in r.stdout


def test_a_binary_artifact_is_not_prose(git_repo: Path) -> None:
    """A tracked screenshot can contain bytes that look like an address."""
    if (git_repo / "notes" / "dirty.md").exists():
        subprocess.run(
            ["git", "rm", "-q", "-f", "notes/dirty.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
    shot = git_repo / "docs" / "shot.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00" + DIRTY_FILE.encode() + b"\x00")
    subprocess.run(["git", "add", "docs/shot.png"], cwd=git_repo, check=True, capture_output=True)
    r = _run(git_repo, "scrub")
    assert r.returncode == 0, r.stdout + r.stderr
