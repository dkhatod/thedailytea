"""The floor a changed file is measured from: its size at a base ref, not its budget.

Split out of `check_sizes.py` when the `evidence` scope row did not fit under its recorded 476-line
budget: this is the one chore in that file that spawns a throwaway worktree, and the rules (what a
scope is, how lines are counted) stay in `check_sizes.py` and are read from it at call time, never
restated here. `check_sizes.ROOT` is read live so a test that points the gate at a scratch repo
also points this at the same repo.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script


def lines_at_ref(ref: str) -> dict[str, int]:
    """Per-path line counts at `ref`, through one throwaway worktree.

    The gate's own words are "no growth". A recorded budget remembers the last
    accepted size, but a file that was already over it before this branch has
    debt nobody in this branch caused; without this floor every lane inherits
    that debt as its own failure and the gate stops being about the change.
    """
    root = check_sizes.ROOT
    worktree = Path(tempfile.mkdtemp(prefix="size-base-"))
    try:
        add = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "add", "--detach", str(worktree), ref],  # noqa: S607 - git is on PATH
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if add.returncode != 0:
            raise SystemExit(f"size: git worktree add {ref} failed: {add.stderr.strip()}")
        counts: dict[str, int] = {}
        for rel, _size, _ceiling in check_sizes.tracked_files(root=worktree):
            path = worktree / rel
            try:
                counts[rel] = len(path.read_text(encoding="utf-8").splitlines())
            except (OSError, UnicodeDecodeError):
                continue
        return counts
    finally:
        subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "remove", "--force", str(worktree)],  # noqa: S607 - git is on PATH
            cwd=root,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(worktree, ignore_errors=True)
