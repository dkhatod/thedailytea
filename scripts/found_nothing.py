"""The one sentence a reader prints when its search found nothing: one owner, one wording.

A tool that prints nothing and exits 0 cannot be told from a tool that did not run, and on
14 December 2026 that cost three commands to learn about a scratch probe (`recon/traps.md`).
So an empty result is a sentence -- `found nothing (searched <what>, at <sha8>)` -- and the
exit code stays 0, because a miss is an answer and not a failure.

The second copy of this sentence is how "green and empty" grows back, so readers call this one.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core.proc` is the repo's one proc primitive

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def head_sha(root: Path = ROOT) -> str:
    """The sha the search ran at, short, because it rides inside a sentence."""
    head = proc.run(["git", "rev-parse", "--short", "HEAD"], cwd=root)
    return head.stdout.strip() or "no sha"


def found_nothing(what: str, *, sha: str | None = None) -> str:
    """What was searched and the tree it was searched at: the reader's evidence that it ran."""
    return f"found nothing (searched {what}, at {sha or head_sha()})"
