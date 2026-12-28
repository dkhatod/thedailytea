"""Escape-rate gate policy: file-level verify-changed rows are scored against truth nodeids."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
TOOL_DIR = ROOT / "harness" / "bin"
sys.path[:0] = [str(ROOT), str(SCRIPTS), str(SCRIPTS / "tests"), str(TOOL_DIR)]

from test_escape_rate import (  # noqa: E402  # pyrefly: ignore[missing-import]
    ESCAPED,
    _lake_path,
    _run,
    _Seeded,
)


def test_escape_rate_scores_a_verify_changed_file_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A `verify-changed:*` gate row is scored by joining selected files to truth nodeids."""
    path = _lake_path(tmp_path, monkeypatch)
    seeded = _Seeded(path)
    try:
        seeded.selection(
            run_id="sel-files",
            mode="verify-changed:selected",
            nodeids=["scripts/tests/test_selected.py"],
        )
        seeded.truth(
            run_id="landing-red",
            verdict="red",
            results=[(ESCAPED, "failed", "sig-blind")],
        )
    finally:
        seeded.close()
    code, out = _run(capsys)
    assert code == 0
    assert "sel-files" in out and "policy=file" in out
    assert "escapes: 1/1 not-selected failure pairs (100.0 %)" in out, out
    data = json.loads(_run(capsys, "--json")[1])
    assert data["report"]["by_policy"]["file"]["escaped"] == 1
