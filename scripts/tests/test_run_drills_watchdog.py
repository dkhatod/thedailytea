"""Watchdog stack sampling for the fault drills (`scripts/run_drills.py`).

A hung check must leave evidence, not just a missing heartbeat: the runner arms
`faulthandler` in every child (`PYTHONFAULTHANDLER=1`), and on timeout sends
SIGABRT to the child's process group so the interpreter dumps its stacks to the
log before dying. These tests pin the extractor bounds/priorities and prove —
against a real spinning subprocess — that the dump is captured, bounded, and
the child is reliably dead afterwards. D5 in `make drills` is the same proof
run through the memguard-wrapped path.
"""

from __future__ import annotations

import os
import sys

import pytest
from scripts.run_drills import RESULTS, clean_env, run_check, stack_sample


def _big_dump() -> str:
    lines = ["Fatal Python error: Aborted", "", "Current thread 0x1 (most recent call first):"]
    lines += [f'  File "/usr/lib/python3.13/threading.py", line {i} in worker' for i in range(100)]
    lines += [
        '  File "/repo/backend/app/composition/page_bounds.py", line 42 in edition_pages_max',
        '  File "<string>", line 3 in spin_forever',
    ]
    return "\n".join(lines)


def test_stack_sample_is_bounded_and_prioritizes_app_frames() -> None:
    sample = stack_sample(_big_dump())
    assert len(sample) <= 60
    assert sample[0].startswith("Fatal Python error")
    # App frames buried at the end of a 100-frame dump surface first.
    assert any("edition_pages_max" in ln for ln in sample[:4])
    assert any("spin_forever" in ln for ln in sample[:4])


def test_stack_sample_without_a_dump_is_a_bounded_tail() -> None:
    out = "\n".join(f"line {i}" for i in range(200))
    sample = stack_sample(out)
    assert len(sample) <= 60
    assert sample[-1] == "line 199"


def test_clean_env_always_arms_faulthandler(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTHONFAULTHANDLER", "0")
    monkeypatch.setenv("EDITION_PAGES_MAX", "7")
    env = clean_env()
    assert env["PYTHONFAULTHANDLER"] == "1"
    assert "EDITION_PAGES_MAX" not in env  # drill-knob stripping unchanged


def test_run_check_normal_completion_is_unchanged() -> None:
    c = run_check(
        "watchdog-normal",
        [sys.executable, "-c", "print('DRILL_OK')"],
        timeout_s=30,
        use_memguard=False,
        log_name="watchdog-normal",
    )
    assert c["rc"] == 0
    assert c["timed_out"] is False
    assert c["stack_sample"] == []
    assert "DRILL_OK" in c["out"]


def test_run_check_watchdog_captures_stack_of_a_spinning_child() -> None:
    code = (
        "print('DRILL_SPINNING', flush=True)\n"
        "def spin_forever():\n"
        "    while True:\n"
        "        pass\n"
        "spin_forever()\n"
    )
    c = run_check(
        "watchdog-spin",
        [sys.executable, "-c", code],
        timeout_s=2,
        use_memguard=False,
        log_name="watchdog-spin",
        expect_timeout=True,
    )
    assert c["timed_out"] is True
    assert c["rc"] == 124
    assert 1.9 <= c["wall_s"] < 20
    assert "DRILL_SPINNING" in c["out"]
    assert any("spin_forever" in ln for ln in c["stack_sample"])
    with pytest.raises(ProcessLookupError):
        os.kill(c["pid"], 0)


def test_record_fails_an_unexpected_timeout_with_stack_sample() -> None:
    RESULTS.clear()
    check = {
        "check": "X",
        "rc": 124,
        "wall_s": 3.0,
        "log": "x.log",
        "tail": [],
        "timed_out": True,
        "stack_sample": ["Fatal Python error: Aborted"],
    }
    record_note = "timeout + stack sample"
    # record() is exercised through its summary shape: verdict forced to FAIL.
    from scripts.run_drills import record

    record("DX", "synthetic", "PASS", 3.0, [check], {"looked fine": True}, [])
    assert RESULTS[-1]["verdict"] == "FAIL"
    assert record_note in " ".join(RESULTS[-1]["notes"])
    assert RESULTS[-1]["checks"][0]["stack_sample"] == ["Fatal Python error: Aborted"]
    RESULTS.clear()
