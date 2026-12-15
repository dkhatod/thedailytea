"""Watchdog stack sampling for the fault drills (`scripts/run_drills.py`).

A hung check must leave evidence, not just a missing heartbeat: the runner arms
`faulthandler` in every child (`PYTHONFAULTHANDLER=1`) plus a SIGUSR1
self-dump `sitecustomize` shim on PYTHONPATH, and on timeout signals the
child's process group with SIGUSR1 so the interpreter dumps its stacks and
exits 124 itself — no SIGABRT, hence no macOS ReportCrash `Python-*.ips`.
These tests pin the extractor (both the bare SIGUSR1 dump and the legacy
fatal-signal fallback block), the shim env arming, and prove — against real
spinning subprocesses in every child shape drills use (direct python,
`uv run python -c`, `uv run pytest`) — that the dump is captured, bounded,
and the child is reliably dead afterwards. D5 in `make drills` is the same
proof run through the memguard-wrapped path.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from scripts import run_drills
from scripts.run_drills import (
    RESULTS,
    SHIM_DIR,
    SHIM_MARKER,
    clean_env,
    ensure_shim,
    run_check,
    stack_sample,
)


@pytest.fixture(autouse=True)
def _logs_under_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`run_drills.LOGDIR` is `/tmp/drills/logs`, which only `make drills` creates.

    Left alone, every `run_check` caller below passed on a machine that had run the drill and red
    on every fresh one with `FileNotFoundError: /tmp/drills/logs/*.log` -- a test reading the
    ambient machine, which LAW-QUEUE 56 names as a coin. The runner reads the module global at call
    time, so pointing it at the test's own directory is the whole fix and the drill script keeps its
    evidence path.
    """
    monkeypatch.setattr(run_drills, "LOGDIR", tmp_path)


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


def _bare_dump() -> str:
    # The SIGUSR1 self-dump shape: marker line, then dump_traceback's bare
    # thread blocks (no "Fatal Python error" banner), app frames first.
    lines = [SHIM_MARKER, "Current thread 0x00000001 (most recent call first):"]
    lines += [
        '  File "<string>", line 3 in spin_forever',
        '  File "/repo/backend/app/composition/page_bounds.py", line 42 in edition_pages_max',
    ]
    lines += [f'  File "/usr/lib/python3.13/threading.py", line {i} in worker' for i in range(100)]
    return "\n".join(lines)


def test_stack_sample_accepts_a_bare_sigusr1_dump() -> None:
    sample = stack_sample(_bare_dump())
    assert len(sample) <= 60
    assert sample[0] == SHIM_MARKER
    # App frames buried ahead of 100 stdlib frames surface first.
    assert any("spin_forever" in ln for ln in sample[:4])
    assert any("edition_pages_max" in ln for ln in sample[:4])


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


def test_clean_env_prepends_the_watchdog_shim(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PYTHONPATH", raising=False)
    env = clean_env({"PYTHONPATH": "/somewhere/backend"})
    # Shim first (prepended, caller's PYTHONPATH preserved behind it).
    assert env["PYTHONPATH"].split(os.pathsep) == [str(SHIM_DIR), "/somewhere/backend"]
    assert clean_env()["PYTHONPATH"] == str(SHIM_DIR)


def test_watchdog_shim_is_a_sigusr1_self_dump() -> None:
    src = (ensure_shim() / "sitecustomize.py").read_text()
    assert "SIGUSR1" in src
    assert "dump_traceback" in src
    assert "_exit(124)" in src
    assert SHIM_MARKER in src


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
    # The SIGUSR1 self-dump fired (not the SIGABRT fatal path): marker present,
    # no fatal banner — a fatal dump is what makes macOS write Python-*.ips.
    assert SHIM_MARKER in c["out"]
    assert "Fatal Python error" not in c["out"]
    assert any(ln.startswith(("Thread 0x", "Current thread 0x")) for ln in c["stack_sample"])
    with pytest.raises(ProcessLookupError):
        os.kill(c["pid"], 0)


_SPIN_CODE = (
    "print('DRILL_SPINNING', flush=True)\n"
    "def spin_forever():\n"
    "    while True:\n"
    "        pass\n"
    "spin_forever()\n"
)


def test_run_check_watchdog_samples_a_uv_run_python_child() -> None:
    c = run_check(
        "watchdog-uv-spin",
        ["uv", "run", "python", "-c", _SPIN_CODE],
        timeout_s=15,
        use_memguard=False,
        log_name="watchdog-uv-spin",
        expect_timeout=True,
    )
    assert c["timed_out"] is True
    assert c["rc"] == 124
    assert SHIM_MARKER in c["out"]
    assert "Fatal Python error" not in c["out"]
    assert any("spin_forever" in ln for ln in c["stack_sample"])


def test_run_check_watchdog_samples_a_pytest_child(tmp_path: Path) -> None:
    # D1-style invocation (no -s: pytest capture active). The shim dups the
    # real stderr at interpreter startup, before capture redirects fd 2, so
    # the dump reaches the runner's pipe even though the child _exits.
    target = tmp_path / "test_spin.py"
    target.write_text(
        "def spin_forever():\n"
        "    while True:\n"
        "        pass\n"
        "def test_spins():\n"
        "    spin_forever()\n"
    )
    c = run_check(
        "watchdog-pytest-spin",
        ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider", str(target)],
        timeout_s=25,
        use_memguard=False,
        log_name="watchdog-pytest-spin",
        expect_timeout=True,
    )
    assert c["timed_out"] is True
    assert c["rc"] == 124
    assert SHIM_MARKER in c["out"]
    assert "Fatal Python error" not in c["out"]
    assert any("spin_forever" in ln for ln in c["stack_sample"])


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
