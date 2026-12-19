"""A throwaway worktree of HEAD: what a writer test needs to stay off this tree.

`test_projection_census.py` runs the census writer and `test_view.py` corrupts a certificate;
both used to rewrite tracked files in this tree, which under `-n auto --dist loadfile` another
xdist worker could read mid-write (`git status` dirty, a truncated `census.json`, a bad stamp).
A clean checkout of HEAD gives the test the real file, on disk, without touching the floor tree.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


@contextmanager
def head_tree(tmp_path: Path) -> Iterator[Path]:
    """A clean worktree of HEAD under `tmp_path`, removed on exit even when the test fails."""
    path = tmp_path / "head"
    added = proc.run(("git", "worktree", "add", "--detach", str(path), "HEAD"), cwd=REPO)
    assert added.code == 0, added.stderr
    try:
        yield path
    finally:
        proc.run(("git", "worktree", "remove", "--force", str(path)), cwd=REPO)
