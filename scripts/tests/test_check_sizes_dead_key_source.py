"""Source mode defers a dead derived budget row; integration still refuses it."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]


def _repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, budgets: dict[str, int]) -> Path:
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir(parents=True)
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, "no claim was made"))
    monkeypatch.setattr(check_sizes, "changed_files", lambda base: ["backend/tests/mine.py"])
    check_sizes.BUDGETS.write_text(json.dumps(budgets), encoding="utf-8")
    return repo


def test_source_mode_defers_dead_key_without_hiding_a_real_breach(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _repo(tmp_path, monkeypatch, {"backend/tests/dead.py": 60, "backend/tests/mine.py": 60})
    (repo / "backend" / "tests" / "mine.py").write_text("x = 0\n" * 61, encoding="utf-8")
    monkeypatch.setenv("DERIVED_GATE_MODE", "source")
    assert check_sizes.main(["--changed", "HEAD"]) == 1
    captured = capsys.readouterr()
    assert "backend/tests/dead.py" in captured.err and "deferred to integration" in captured.err
    assert "backend/tests/mine.py: 61 lines" in captured.out


def test_integration_mode_still_refuses_dead_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _repo(tmp_path, monkeypatch, {"backend/tests/dead.py": 60})
    monkeypatch.delenv("DERIVED_GATE_MODE", raising=False)
    with pytest.raises(SystemExit) as stopped:
        check_sizes.main(["--changed", "HEAD"])
    assert stopped.value.code != 0
    assert "recorded budget 60 has no file" in capsys.readouterr().err
