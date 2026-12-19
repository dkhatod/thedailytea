"""Which checkouts of this clone hold an unclaimed change to a path: the ledger's blind spot.

`make lanes ARGS='--check <path>'` answers "who claimed this", and a claim is a promise somebody
chose to write. A worktree's uncommitted edit is the same collision with nobody's name on it: a
six-hour-idle worktree held a rewrite of a file the ledger showed free, twice in one night, and
the lane that read `free:` wrote over it.

The join is `git worktree list --porcelain` for each checkout's `HEAD`, one
`git cat-file --batch-check` for the blob id that commit names, and one read of the file to hash
the bytes it actually has. Measured on this clone (96 worktrees, 5 paths), 2026-12-14: **47-76 ms**
for the whole answer, where one `git status --porcelain` per worktree cost 26 ms each (2.5 s
serially, 0.26 s through a pool of 16). It agreed with `git status` on all 96 x 5 pairs checked.

What it cannot see, and never claims: a file **deleted** in a worktree, an ignored file, and a
clean/smudge filter -- the id compared is of the bytes on disk, not of a converted stream.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The same strip `lanes.GIT_ENV` makes: no claim is answered by another repository.
GIT_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


def git(root: Path, *args: str, input: str = "") -> str | None:
    """What one git command says in `root`, or None when it says nothing this tool can read."""
    env = {key: value for key, value in os.environ.items() if key not in GIT_ENV}
    result = proc.run(["git", "-C", str(root), *args], env=env, input=input)
    return result.stdout if result.code == 0 else None


def heads(root: Path) -> dict[Path, str]:
    """Each worktree of this clone that still exists, and the commit it has checked out.

    The common dir may live outside every checkout and `--show-toplevel` names only the one you
    stand in, so `git worktree list` is the only thing that knows the set.
    """
    found = git(root, "worktree", "list", "--porcelain")
    if found is None:
        return {}
    known: dict[Path, str] = {}
    checkout: Path | None = None
    for line in found.splitlines():
        if line.startswith("worktree "):
            where = Path(line.removeprefix("worktree "))
            checkout = where if where.is_dir() else None  # a prunable entry holds nothing
        elif line.startswith("HEAD ") and checkout is not None:
            known[checkout] = line.removeprefix("HEAD ")
    return known


def blob_ids(root: Path, specs: list[str]) -> list[str | None] | None:
    """The blob each `<rev>:<path>` names, one per spec in order, None where it names nothing.

    One child for every spec: answers come back in the order asked and an unresolvable spec says
    `missing`. `--batch-check` echoes the resolved id, not the spec, so the pairing is positional.
    """
    found = git(root, "cat-file", "--batch-check", input="".join(f"{spec}\n" for spec in specs))
    if found is None:
        return None
    lines = found.splitlines()
    if len(lines) != len(specs):
        return None
    return [None if line.endswith(" missing") else line.split()[0] for line in lines]


def blob_oid(path: Path) -> str | None:
    """The oid git would give the bytes of `path`, or None when there are no bytes to read."""
    try:
        data = path.read_bytes()
    except OSError:  # absent here: a deletion, or a worktree that predates the file
        return None
    # SHA-1 because that is the id git names this blob by, not a security choice.
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324


def changes(root: Path, paths: list[str]) -> list[tuple[Path, str, float | None]] | None:
    """Every (worktree, path, minutes since written) whose copy differs from its own `HEAD`.

    None means the question could not be put to git at all, which is not the same as "clean":
    the caller must say so rather than print an empty answer.
    """
    known = heads(root)
    if not known:
        return None
    pairs = [(checkout, name) for checkout in known for name in paths]
    wanted = blob_ids(root, [f"{known[checkout]}:{name}" for checkout, name in pairs])
    if wanted is None:
        return None
    found: list[tuple[Path, str, float | None]] = []
    for (checkout, name), oid in zip(pairs, wanted, strict=True):
        copy = checkout / name
        here = blob_oid(copy)
        if here is None or here == oid:
            continue
        try:
            minutes: float | None = (time.time() - copy.stat().st_mtime) / 60
        except OSError:  # gone between the read and the stat
            minutes = None
        found.append((checkout, name, minutes))
    return found
