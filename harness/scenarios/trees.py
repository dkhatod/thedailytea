"""The temp trees every case is a mutation of: write files, init a repo, stage, done.

One builder for all three instruments, because the shapes differ only in what the baseline declares:
a git repo for `impact` (the changed set is a question about a base commit), a staged repo for the
doc sweeps (`scrub` reads the index), and a directory with one file for the spawn counter.

The child here is `harness/core/proc.run`, not `subprocess.run`: the tree-shape fence
(`test_no_directory_outside_scripts_gained_a_raw_runner`) pins how many raw runners exist under
`harness/`, and a corpus that added its own would be the first thing it caught.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT so `harness` imports as a package

#: A fixed identity, so a temp commit cannot read the lane's git config -- and a case cannot pass
#: or fail on whether the host has one.
_GIT_ID = ("-c", "user.email=scenarios@example.invalid", "-c", "user.name=scenarios")
GIT_BUDGET_S = 30


def _git(root: Path, *args: str) -> proc.Ran:
    done = proc.run(("git", *_GIT_ID, *args), cwd=root, timeout=GIT_BUDGET_S)
    if not done.ok:
        raise SystemExit(
            f"scenarios: `git {' '.join(args)}` failed in {root} (exit {done.code}): "
            f"{str(done.stderr).strip()}"
        )
    return done


def write(root: Path, rel: str, text: str = "") -> None:
    """Write one file, creating its parents; the tree has no other author."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root: Path, files: dict[str, str]) -> None:
    """Write a whole tree from a path -> text map (the known-good baseline, or one mutation)."""
    for rel, text in files.items():
        write(root, rel, text)


def init(root: Path, *, commit: bool) -> None:
    """`git init` the tree; `commit` makes the baseline a base a change can be measured against.

    The doc sweeps need the index (a file is public once staged) but not a commit; `impact` needs a
    commit as `--base`, because "what did this branch change" is a question about a revision.
    """
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    if commit:
        _git(root, "commit", "-qm", "known good")


def stage(root: Path) -> None:
    """Stage the mutation, so a sweep that reads the index sees the tree as it will be committed."""
    _git(root, "add", "-A")
