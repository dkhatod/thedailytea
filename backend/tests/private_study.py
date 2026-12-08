"""The owner's private eye study, and the one reason a test skips without it.

`harness-local/` is the owner's scratch: 38 GB of corpus, renders and the eye study the art
rules were measured on. It is gitignored and `.worktreeinclude` lists neither it nor any part
of it, so a worktree made with `git coworktree` does not carry it — and cannot, at that size.

Three modules state their rule on the study's own bytes, because the owner has looked at those
pictures (ADR-0113 §2). A test that needs them says **one** reason and skips, the way a corpus
test does (`if not CORPUS.is_dir(): pytest.skip(...)`), so a machine without the owner's scratch
reports "not measured here" rather than a red no lane can fix.
"""

from __future__ import annotations

from pathlib import Path

import pytest

#: The study's leads, at 100 % in `harness-local/review/eye-2026-12-01/`.
STUDY = (
    Path(__file__).resolve().parents[2]
    / "harness-local/agent-workflow/evidence/news-study/study/img"
)

#: The one stated reason. Every test that skips for the study says exactly this.
REASON = "the owner's private eye study is absent; harness-local is not carried by a worktree"


def bytes_of(name: str) -> bytes:
    """One study picture's saved bytes, or a skip that states why they are not here."""
    path = STUDY / name
    if not path.is_file():
        pytest.skip(REASON)
    return path.read_bytes()
