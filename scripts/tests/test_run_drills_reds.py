"""The nightly fault drills' deterministic blockers: D3's live target and D5's child-only sample."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts import run_drills
from scripts.run_drills import RESULTS, run_check


def test_d3_targets_the_live_ceiling_probe_and_passes(tmp_path: Path) -> None:
    source = (Path(__file__).resolve().parents[1] / "run_drills.py").read_text(encoding="utf-8")
    assert "backend/tests/test_ceiling_env_parameter.py" in source
    assert "test_layout_pages.py" not in source
    RESULTS.clear()
    try:
        run_drills.d3(use_memguard=False)
        assert RESULTS[-1]["drill"] == "D3"
        assert RESULTS[-1]["verdict"] == "PASS_WITH_FINDING", RESULTS[-1]
    finally:
        RESULTS.clear()


def test_watchdog_samples_only_the_spinning_child_through_memguard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MEMGUARD_RECEIPTS", str(tmp_path / "receipts.jsonl"))
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    code = (
        "print('DRILL_SPINNING', flush=True)\n"
        "def spin_forever():\n"
        "    while True:\n"
        "        pass\n"
        "spin_forever()\n"
    )
    c = run_check(
        "watchdog-memguard-spin",
        ["uv", "run", "python", "-c", code],
        timeout_s=3,
        use_memguard=True,
        log_name="watchdog-memguard-spin",
        expect_timeout=True,
    )
    assert c["timed_out"] is True
    assert c["rc"] == 124
    assert any("spin_forever" in ln for ln in c["stack_sample"])
    assert not any("capacity_guard" in ln for ln in c["stack_sample"])
