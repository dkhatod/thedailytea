"""Run the real guard in a throwaway tree: the one way a test learns what a receipt row says.

`scripts/memguard.sh` is the writer, so every question about a row ("which lane?", "how long did
the queue hold it?") is answered by running it and reading the line it appended. Two modules split
at the size budget -- `test_memguard.py` (what a kill says) and `test_receipt_lane.py` (who the row
belongs to and what it cost) -- and a second copy of the invocation policy would drift from this
one: `MEMGUARD_RECEIPTS` must never point at the shared lake, and a test's environment must be
stated rather than inherited.

`cwd` is how a test asks the guard about *another* tree: the lane comes from the branch the guard
runs on, so a lane-shaped answer needs a repository that has a branch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]

GUARD = REPO / "scripts" / "memguard.sh"
PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


def run(
    guard_args: list[str],
    receipt: Path,
    timeout_env: dict[str, str] | None = None,
    rows: Path | None = None,
    cwd: Path | None = None,
) -> tuple[int, str]:
    env = {
        "MEMGUARD_RECEIPT": str(receipt),
        # The JSON run row is on by default, and a test run is not a lane's suite run: point it at
        # the test's own tmp dir so the shared lake never gains a `true` at 0 MB.
        "MEMGUARD_RECEIPTS": str(rows or receipt.with_suffix(".jsonl")),
        "PATH": PATH,
    }
    if timeout_env:
        env.update(timeout_env)
    done = proc.run(
        ["sh", str(GUARD), *guard_args],
        env=env,
        cwd=cwd,
        timeout=60,
    )
    written = receipt.read_text() if receipt.exists() else ""
    return done.code, written


def git(args: list[str], cwd: Path) -> str:
    """git in a test's own tree, with an identity that does not read the machine's config."""
    done = proc.run(
        ["git", *args],
        cwd=cwd,
        env={
            "PATH": PATH,
            "GIT_AUTHOR_NAME": "probe",
            "GIT_AUTHOR_EMAIL": "probe@example.invalid",
            "GIT_COMMITTER_NAME": "probe",
            "GIT_COMMITTER_EMAIL": "probe@example.invalid",
        },
        timeout=60,
    )
    assert done.code == 0, (args, done.stderr)
    return done.stdout.strip()


def git_repo(tmp_path: Path, branch: str) -> Path:
    """A throwaway repository on `branch`: the guard reads the lane from its own tree."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "one.txt").write_text("one\n", encoding="utf-8")
    for args in (["init", "-q", "-b", branch], ["add", "one.txt"], ["commit", "-qm", "one"]):
        git(args, repo)
    return repo


def row_of(receipt: Path) -> dict:
    rows = receipt.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()
    assert rows, "the guard wrote no run row"
    return json.loads(rows[-1])
