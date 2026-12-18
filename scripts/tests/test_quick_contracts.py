"""`make quick`'s static stage and the import-contract row: base handoff and the 0-python arm.

Split from `test_quick.py` when the extra cases reached its 700-line budget.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import quick  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_static_stage_hands_its_base_to_the_contract_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The contract row attributes a break against a base, so the stage hands it its own."""
    seen: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        seen.append(argv)
        return 0, ""

    monkeypatch.setattr(quick, "sh", fake_sh)
    quick.stage_static(files=["scripts/quick.py"], base="abc1234")
    assert "BASE=abc1234" in seen[0], seen[0]


def test_the_static_stage_still_checks_contracts_with_no_python_changed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A pyproject.toml-only diff is 0 python files: the stage skips the linters, not the row."""
    seen: list[list[str]] = []

    def fake_sh(argv: list[str], *, timeout: float | None = None) -> tuple[int, str]:
        seen.append(argv)
        return 0, "import-contracts: skipped, not passed — no contracted module"

    monkeypatch.setattr(quick, "sh", fake_sh)
    stage = quick.stage_static(files=[], base="abc1234")
    assert seen == [["make", "--no-print-directory", "verify-contracts", "BASE=abc1234"]], seen
    assert stage.measured and not stage.reds, (stage.measured, stage.reds)
    assert any("contract row" in line for line in stage.skipped), stage.skipped


def test_a_contract_red_with_no_python_changed_reds_the_static_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The row exits 1: the stage is red, not skipped with its no-python message."""
    monkeypatch.setattr(
        quick,
        "sh",
        lambda *_a, **_kw: (1, "import-contracts: FAIL — this diff breaks 1 contract row"),
    )
    stage = quick.stage_static(files=[], base="HEAD")
    assert stage.measured and stage.reds, (stage.measured, stage.reds)
    assert "import-contracts: FAIL" in stage.reds[0], stage.reds
