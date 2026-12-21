"""The fixture repo `harness scrub` tests run against: a copy of the harness on its tree."""

import os
import shutil
import sys
from pathlib import Path

import pytest

from harness.core.proc import Ran  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # pyrefly: ignore[missing-import]

REAL_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
REAL_BIN = Path(__file__).resolve().parent.parent / "bin"

CLEAN_FILE = "# Note\n\nDatabase at localhost:5432, user `dailytea`.\n"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@" + "e.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@" + "e.com",
    "PATH": os.environ["PATH"],
}


def git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> Ran:
    """A git command that must succeed, through the one seam that runs children in this repo."""
    ran = proc_run(("git", *args), cwd=cwd, env=env)
    assert ran.code == 0, ran.stderr
    return ran


def run(cwd: Path, *args: str) -> Ran:
    """`harness` itself, in the fixture repo: the child's own code and its two streams."""
    return proc_run((sys.executable, "harness/bin/harness.py", *args), cwd=cwd)


@pytest.fixture(scope="module")
def git_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A git repo containing a copy of the harness on its own tree."""
    repo = tmp_path_factory.mktemp("scrub")
    git(repo, "init", "-b", "main")
    bin_dir = repo / "harness" / "bin"
    bin_dir.mkdir(parents=True)
    shutil.copytree(
        REAL_BIN,
        bin_dir,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    # `scrub.py` imports `reader_floor` from `scripts/`, so the rig copies that module too: a
    # fixture that copies half a dependency chain fails with an import error that looks like the
    # scanner's fault (measured 15 Dec, and it made two test files unpassable for four hours).
    (repo / "scripts").mkdir()
    shutil.copy2(REAL_SCRIPTS / "reader_floor.py", repo / "scripts" / "reader_floor.py")
    (repo / "docs").mkdir()
    (repo / "docs" / "clean.md").write_text(CLEAN_FILE)
    for args in (["add", "."], ["commit", "-m", "base"]):
        git(repo, *args, env=GIT_ENV)
    # ROOT comes from the harness's own location: prove it is this repo, and
    # not the checkout the copy came from, by scanning clean here.
    assert run(repo, "scrub").code == 0
    return repo
