"""The dead-name sweep's empty table: a green run must say it looked.

Measured on 14 December 2026 before this file existed: `uv run python scripts/check_dead_names.py`
printed 0 lines, exited 0, and took 7 s. A lane cannot tell "no dead names" from "the sweep did not
run", which is the class `shortp.py` cost three commands to learn.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_dead_names as script  # noqa: E402  # pyrefly: ignore[missing-import]


def test_an_empty_triage_table_says_what_it_searched(monkeypatch, capsys) -> None:
    """No dead name and no stale register row is an answer, so the sweep says so once."""
    monkeypatch.setattr(script, "sweep", lambda *a, **k: [])
    monkeypatch.setattr(script, "REGISTER", {})

    code = script.main([])

    out = capsys.readouterr().out
    assert "found nothing (searched dead names in backend/app/composition, at " in out, out
    assert code == 0, "a clean sweep is not a failure: the exit code stays 0"


def test_a_dead_name_still_prints_its_row(monkeypatch, capsys) -> None:
    """The sentence is for the empty table only: a finding keeps the table it always printed."""
    dead = script.Defined(
        path=script.TREE / "x.py",
        name="unused",
        line=3,
        end_line=5,
        exported=False,
        used_at={},
        tree=script.TREE,
    )
    monkeypatch.setattr(script, "sweep", lambda *a, **k: [dead])
    monkeypatch.setattr(script, "REGISTER", {})

    code = script.main([])

    out = capsys.readouterr().out
    assert "unused" in out, out
    assert "found nothing" not in out, "a row is not silence"
    assert code == 1, "a dead name with no register row is still the gate's red"
