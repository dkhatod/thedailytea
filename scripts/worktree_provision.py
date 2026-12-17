"""One owner for opening a temp worktree with the ignored files `.worktreeinclude` lists.

`git coworktree add` (the house wrapper) shares APFS blocks and copies those entries
(`.env`, `frontend/node_modules/`, `harness-local/...`); a plain `git worktree add` - the
fallback where the wrapper is absent, and what `land_train.py` ran everywhere - leaves them out:
a frontend lane's `verify_changed` picks `make tests-fe` and dies `ERR_MODULE_NOT_FOUND`, and
corpus tests skip or go red (6 red in `test_check_search_truth.py`, land-train-69). The fallback
copies them and the caller checks: a tree still missing an entry is refused, never measured.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.core import proc  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

INCLUDE = ".worktreeinclude"
TREE_TIMEOUT_S = 300.0
Runner = Callable[..., Ran]


def entries(source: Path) -> tuple[str, ...]:
    """The `.worktreeinclude` paths that exist in `source` (comments and `!` lines skipped)."""
    page = source / INCLUDE
    if not page.is_file():
        return ()
    found: list[str] = []
    for line in page.read_text(encoding="utf-8").splitlines():
        name = line.strip().rstrip("/")
        if not name or name.startswith(("#", "!")):
            continue
        if (source / name).exists() and name not in found:
            found.append(name)
    return tuple(found)


def missing(tree: Path, source: Path) -> tuple[str, ...]:
    """The include entries `source` has that `tree` lacks."""
    return tuple(name for name in entries(source) if not (tree / name).exists())


def copy_entries(tree: Path, source: Path) -> tuple[str, ...]:
    """Place the entries `tree` lacks from `source`; return what was placed."""
    placed: list[str] = []
    for name in missing(tree, source):
        src, dst = source / name, tree / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
        placed.append(name)
    return tuple(placed)


def add_tree(path: Path, sha: str, *, root: Path, run: Runner = proc.run) -> Ran:
    """A detached worktree at `sha`, its `.worktreeinclude` entries provisioned; the last `Ran`.

    `git coworktree add` when the wrapper is installed, else `git worktree add --detach` plus a
    copy of the entries. Either way the result is checked: a tree still missing an entry returns
    a non-zero `Ran` naming it, so a caller refuses instead of measuring a half tree.
    """
    helper = "coworktree" if shutil.which("git-coworktree") else "worktree"
    ran = run(("git", helper, "add", "--detach", str(path), sha), cwd=root, timeout=TREE_TIMEOUT_S)
    if ran.code != 0:
        return ran
    copy_entries(path, root)
    left = missing(path, root)
    if left:
        return Ran(
            code=1,
            stdout="",
            stderr=f"missing {INCLUDE} entries in {path}: {', '.join(left)}",
            argv=ran.argv,
        )
    return ran


def open_tree(
    sha: str, *, root: Path, parent: Path | None = None, run: Runner = proc.run
) -> tuple[Path | None, Ran]:
    """A fresh `land-train-` holder with its provisioned `tree` at `sha`, or the failing `Ran`."""
    holder = Path(tempfile.mkdtemp(prefix="land-train-", dir=str(parent) if parent else None))
    tree = holder / "tree"
    ran = add_tree(tree, sha, root=root, run=run)
    return (tree, ran) if ran.code == 0 else (None, ran)
