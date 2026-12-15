"""The two plain helpers both `quick` test modules read their lake through: not a test.

`test_quick.py` split at the 700-line budget: the four stages and the words each absence gets live
there, and the `affected` row -- the cut, the order, the clock -- lives in `test_quick_row.py`.
Each needs a real lake, so the *fixtures* (`seeded`, `known_reds`) are in this directory's
`conftest.py`, and the functions a test body calls are here. Not collected as a test (the name does
not start with `test_`); the precedent is `lanes_harness.py`, which does the same for the lanes.

Only the *git* side is stubbed in both, because the question is the join and the sort, not git.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import quick_affected as qa  # noqa: E402  # pyrefly: ignore[missing-import]


def drive(monkeypatch: pytest.MonkeyPatch, *, now: str, start: str, seen: str) -> qa.Read:
    """`select` over the seeded lake, with the git side answering the three blobs."""
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["backend/app/x.py"])
    monkeypatch.setattr(qa, "merge_base", lambda *_a, **_kw: "basesha")
    monkeypatch.setattr(qa, "current_blob", lambda *_a, **_kw: now)
    monkeypatch.setattr(
        qa,
        "blobs_at",
        lambda _root, sha, paths: (
            dict.fromkeys(paths, seen) if sha == "runsha" else dict.fromkeys(paths, start)
        ),
    )
    return qa.select(REPO, base="basesha")


def ordered_read(monkeypatch: pytest.MonkeyPatch, **kwargs: object) -> qa.Read:
    """`select` over the known-reds lake, with the git side answering the same blob everywhere."""
    monkeypatch.setattr(qa, "changed_files", lambda *_a, **_kw: ["backend/app/x.py"])
    monkeypatch.setattr(qa, "merge_base", lambda *_a, **_kw: "basesha")
    monkeypatch.setattr(qa, "current_blob", lambda *_a, **_kw: "now")
    monkeypatch.setattr(qa, "blobs_at", lambda _root, _sha, paths: dict.fromkeys(paths, "now"))
    return qa.select(REPO, base="basesha", **kwargs)
