"""The fixture repo `harness scrub` tests run against: a copy of the harness on its tree."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REAL_BIN = Path(__file__).resolve().parent.parent / "bin"

CLEAN_FILE = "# Note\n\nDatabase at localhost:5432, user `dailytea`.\n"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@" + "e.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@" + "e.com",
    "PATH": os.environ["PATH"],
}


def run(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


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
    # ROOT comes from the harness's own location: prove it is this repo, and
    # not the checkout the copy came from, by scanning clean here.
    assert run(repo, "scrub").returncode == 0
    return repo
