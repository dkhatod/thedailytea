"""The floor a changed file is measured from: its size at a base ref, not its budget.

Also owns the other ref question `check_sizes.py` asks: whether a `--changed` ref is a git
spelling of HEAD (the working-tree form) rather than a named base.

Split out of `check_sizes.py` when the `evidence` scope row did not fit under its recorded 476-line
budget: this is the one chore in that file that spawns a throwaway worktree, and the rules (what a
scope is, how lines are counted) stay in `check_sizes.py` and are read from it at call time, never
restated here. `check_sizes.ROOT` is read live so a test that points the gate at a scratch repo
also points this at the same repo.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402 - after the repo root is on sys.path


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
        add = proc.run(["git", "worktree", "add", "--detach", str(worktree), ref], cwd=root)
        if add.code != 0:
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
        proc.run(["git", "worktree", "remove", "--force", str(worktree)], cwd=root)
        shutil.rmtree(worktree, ignore_errors=True)


#: A ref that spells this checkout's HEAD itself: `HEAD`, `@`, `HEAD~0`, `@{0}`, `HEAD^0`.
HEAD_EXPR = re.compile(r"^(?:HEAD|@)(?:$|[~^@:{])")


def is_head_spelling(ref: str) -> bool:
    """Whether `ref` is a git spelling of this checkout's HEAD, i.e. the working-tree form.

    A literal `== "HEAD"` guard was bypassed by `@`, `HEAD~0` and `@{0}`: git resolves all three
    to HEAD, so `--changed` diffed the tree against itself, saw no change and printed a vacuous
    green instead of the refusal. A named ref that happens to point at HEAD (a branch, a sha) is
    a named change set and stays a vacuous green, so the spelling is checked as well as the sha.
    """
    if not HEAD_EXPR.match(ref):
        return False

    def commit(spec: str) -> str | None:
        done = subprocess.run(  # noqa: S603 - fixed git argv, no shell
            ("git", "rev-parse", "--verify", "-q", spec),  # noqa: S607 - git is on PATH
            cwd=check_sizes.ROOT,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip() if done.returncode == 0 else None

    head = commit("HEAD^{commit}")
    return head is not None and commit(f"{ref}^{{commit}}") == head
