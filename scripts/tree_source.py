"""Which tree a reading tool measures: the revision (`HEAD`) or the working index.

`git ls-files` lists **staged-but-uncommitted** files. Nine lanes share one checkout, so a reader
built on it measures a neighbour's staging as if it were this tree's content: the concept ledger
read five foreign names as its own rows, and `--write` was about to commit them. Twelve readers
here ask "what does the tree contain", and each of them would have to remember the distinction, so
the distinction lives in one place and they ask it instead.

Two questions, because both have to follow the same answer:

* **which files** -- `files(root, mode)`;
* **their bytes** -- `texts(root, paths)`. A neighbour's uncommitted edit to a *tracked* file
  moves an import graph, a purpose line and a row's line count just as surely as a staged new file
  does, so content at `HEAD` cannot come from disk.

The git query behind **which files** is `harness/bin/gitutil.py::files`, not a second `ls-files`
here: `gitutil.tracked_files` (the pre-public scan, `harness/bin/scrub.py`) asks the same question
with the index as its mode, and two spellings of it disagreed by exactly one staged file on a
fixture (3 paths against 2, measured 15 Dec). This module still owns *which tree* a reading tool
measures -- `working_index` is the run-wide rule and `mode` is the explicit answer a caller that
already decided passes.

`WORKTREE` is the explicit opt-in: an editor that is about to commit files it has staged itself
wants the index (`--worktree`), and a search answering *what is in front of me right now* wants it
too. A tree with no `HEAD` -- a scratch directory handed to a test, a repository before its first
commit -- has no revision to measure, so it measures what is on disk without being asked.

Cost, measured on an idle machine: 2196 blobs arrive in one `git cat-file --batch` in 0.29 s
against 0.25 s for the same files read from disk, and a clean tree costs three git children
(one `ls-tree`, one `cat-file`, one `rev-parse`). Wall clock is not quotable under load -- two
paired runs on this tree measured 5.6 s and 6.8 s for the same command forty seconds apart.

What this cannot see, and never claims: staged-but-uncommitted files while measuring `HEAD`, a
submodule's contents, and files whose bytes differ only in mode. `unmeasured` is the exception that
names the first of those instead of hiding it: a render from `HEAD` says what it left out.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
# Appended, never inserted: `harness/bin/harness.py` is a module named `harness`, so putting that
# directory first would shadow the package with it and `from harness.core import proc` would fail
# (`No module named 'harness.core'; 'harness' is not a package`, measured 15 Dec).
sys.path.append(str(_ROOT / "harness" / "bin"))

import gitutil  # noqa: E402  # the one spelling of "which files"
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: Set by `--worktree` (and by a search, which answers about the checkout in front of it).
WORKING_INDEX = False


def head(root: Path) -> str | None:
    """The commit `HEAD` names under `root`, or None where there is no commit to measure.

    Asked per call and deliberately not remembered: a test commits between two questions, and a
    cached sha would answer the old tree with a green that belongs to another revision.
    """
    ran = proc.run(("git", "rev-parse", "--verify", "--quiet", "HEAD"), cwd=root)
    found = ran.stdout.strip() if ran.code == 0 else ""
    return found or None


def working_index(root: Path) -> bool:
    """Whether this run measures the working index rather than `HEAD`'s tree.

    The `.git` test comes first because it answers without a child process, and this is asked
    once per source question rather than once per file.
    """
    if WORKING_INDEX:
        return True
    if not (root / ".git").exists():
        return True
    return head(root) is None


def files(root: Path, mode: str | None = None) -> list[str]:
    """Every path this run measures, repo-relative and sorted: `HEAD`'s tree by default.

    `mode` is `"head"` or `"index"` for a caller that has already decided; None asks
    `working_index(root)`, the run-wide rule. The query is `gitutil.files` -- one site derives the
    path list, so the gate scan and the ledger cannot answer differently.
    """
    chosen = mode or ("index" if working_index(root) else "head")
    try:
        return gitutil.files(root, mode=chosen)
    except ValueError as err:
        raise SystemExit(f"tree_source: {err}"[:400]) from err


def texts(root: Path, paths: list[str]) -> dict[str, str]:
    """The bytes of `paths`, from the tree this run measures; a path that tree lacks is absent."""
    if not paths or working_index(root):
        return {path: (root / path).read_text(encoding="utf-8", errors="replace") for path in paths}
    done = proc.run(
        ("git", "cat-file", "--batch"),
        cwd=root,
        input="".join(f"HEAD:{path}\n" for path in paths).encode(),
        text=False,
    )
    if done.code != 0:
        raise SystemExit(f"tree_source: git cat-file failed ({done.code}): {done.stderr!r}"[:400])
    raw = done.stdout if isinstance(done.stdout, bytes) else b""
    read: dict[str, str] = {}
    at = 0
    for path in paths:
        end = raw.index(b"\n", at)
        header, at = raw[at:end], end + 1
        if b" blob " not in header:  # `<spec> missing`: HEAD has no such path, so neither do we
            continue
        size = int(header.rsplit(b" ", 1)[1])
        read[path] = raw[at : at + size].decode("utf-8", "replace")
        at += size + 1  # the newline git puts after each object
    return read


def one(root: Path, rel: str) -> str | None:
    """One file's bytes, or None when the measured tree does not carry it."""
    return texts(root, [rel]).get(rel)


def unmeasured(root: Path, suffixes: tuple[str, ...]) -> list[str]:
    """Paths a render from `HEAD` leaves out: untracked, ignored excluded, added to the index.

    The failure this names, measured on 14 Dec: a lane rendered the concept ledger from `HEAD` in a
    detached worktree while its own patch was untracked, committed the stale render, and met the red
    only after the commit -- twice in one night. Measuring the index instead would put a
    neighbour's half-written file into a committed ledger, so the default stays `HEAD` and the run
    says what it could not see. A run that measures the index sees those paths already, so it names
    nothing; `git add` alone is not enough, because the index is not `HEAD` either.
    """
    if working_index(root):
        return []
    found: set[str] = set()
    for asked in (
        ("git", "ls-files", "-z", "--others", "--exclude-standard"),
        ("git", "diff", "--cached", "--diff-filter=A", "--name-only", "-z"),
    ):
        ran = proc.run(asked, cwd=root)
        if ran.code != 0:
            continue  # `files` is where a tree git cannot answer is loud; this only names
        found.update(one for one in ran.stdout.split("\0") if one)
    return sorted(path for path in found if path.endswith(suffixes))


def unmeasured_note(root: Path, suffixes: tuple[str, ...], shown: int = 3) -> str:
    """One line naming the files a render from `HEAD` leaves out, or "" when it leaves none out.

    Named here rather than in each caller: the sentence is about the tree this module chose, and a
    caller that measures `HEAD` should not have to remember that it is rendering blind.
    """
    left_out = unmeasured(root, suffixes)
    if not left_out:
        return ""
    more = f" +{len(left_out) - shown}" if len(left_out) > shown else ""
    listed = ", ".join(left_out[:shown]) + more
    return (
        f"{len(left_out)} file(s) HEAD does not have ({listed}) — omitted from this render; "
        "`git add` them, then measure the index (`--worktree`) or commit"
    )
