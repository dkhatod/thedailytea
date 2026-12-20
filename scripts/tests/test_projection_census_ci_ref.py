"""The census header test reads `origin/land/final5`: CI has no local `land/final5` branch.

`test_projection_doc_header.py` passes on every developer machine because the local branch
exists; this stubs `_git` to refuse the bare local ref (a detached clone has only `origin/*`) and
runs the same test, so a regression to `land/final5` reddens here instead of only on CI.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tests import test_projection_doc_header as header_test  # noqa: E402


def test_the_header_test_reads_only_the_origin_remote_tracking_ref(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = header_test._git
    calls: list[tuple[str, ...]] = []

    def no_local_branch(*args: str) -> str:
        calls.append(args)
        if "land/final5" in args:
            raise AssertionError(f"CI has no local land/final5; ran git {' '.join(args)}")
        return real(*args)

    monkeypatch.setattr(header_test, "_git", no_local_branch)
    header_test.test_the_header_names_the_sha_the_numbers_were_measured_at()
    assert calls, "the header test made no git calls"
    assert any("origin/land/final5" in call for call in calls), calls
