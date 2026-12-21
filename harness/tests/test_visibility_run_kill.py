"""A killed observed run and a guard receipt persist who killed it and what it cost.

Drives the real observer, the real memory/timeout guard and the production
ingest path into a lake, then asks run-health which runs were killed and how many
seconds died with them.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
MEMGUARD = ROOT / "scripts" / "memguard.sh"
PY = Path(sys.executable)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TOOL_DIR))
from harness.core import proc  # noqa: E402
from harness.core.ran import Ran  # noqa: E402

SLEEPER = "import time\n\n\ndef test_sleep():\n    time.sleep({seconds})\n"
FAST = "def test_fast():\n    assert True\n"
HOG = (
    "import time\n\n\ndef test_hog():\n"
    "    blob = []\n"
    "    for _ in range(40):\n"
    "        blob.append(bytearray(40 * 1024 * 1024))\n"
    "        time.sleep(0.05)\n"
)


#: Guard and observer settings a parent `make tests` run exports; a test owns its own.
_INHERITED_GUARD_ENV = (
    "MEMGUARD_RECEIPT",
    "MEMGUARD_RECEIPTS",
    "TDTOBS_RUN_ID_OUT",
    "TDTOBS_TESTS_OBSERVE",
    "TDTOBS_PYTEST_COUNTS",
    "TDTOBS_RUN_DIR",
    "TDTOBS_RUN_ID",
    "TDTOBS_BINDING_ID",
    "TDTOBS_STAGE",
    "TDTOBS_ATTEMPT",
)


def _env(home: Path, **extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(home)
    env.pop("VISIBILITY_HOME_HINT", None)
    for key in _INHERITED_GUARD_ENV:
        env.pop(key, None)
    env.update(extra)
    return env


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    for name, body in files.items():
        (suite / name).write_text(body, encoding="utf-8")
    return suite


def _pytest(files: list[str]) -> list[str]:
    return [str(PY), "-m", "pytest", "-q", "-p", "no:randomly", *files]


def _current(home: Path) -> str:
    return (home / "CURRENT").read_text(encoding="utf-8").strip()


def _guarded(
    home: Path,
    suite: Path,
    tmp_path: Path,
    stage: str,
    test_file: str,
    *,
    cap_mb: int,
    timeout: int,
    receipt: Path | None,
) -> tuple[Ran, Path]:
    rows = tmp_path / "receipts.jsonl"
    extra = {
        "MEMGUARD_RECEIPTS": str(rows),
        "MEMGUARD_CAPACITY": "0",
        "MEMGUARD_QUIET": "1",
    }
    if receipt is not None:
        extra["MEMGUARD_RECEIPT"] = str(receipt)
    done = proc.run(
        [
            str(MEMGUARD),
            str(cap_mb),
            str(timeout),
            str(PY),
            str(OBSERVE),
            "run",
            stage,
            "--",
            *_pytest([test_file]),
        ],
        cwd=suite,
        env=_env(home, **extra),
        timeout=180,
    )
    return done, rows


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _report_row(markdown: str, run_id: str) -> dict[str, str]:
    lines = markdown.splitlines()
    header = next(line for line in lines if line.startswith("| run_id |"))
    names = _cells(header)
    row = next(line for line in lines if line.startswith(f"| {run_id} |"))
    return dict(zip(names, _cells(row), strict=True))


def _ingest(home: Path, run_id: str, rows: Path | None = None) -> None:
    from tdt_test_visibility import lake, lake_receipts

    run_dir = home / run_id
    if run_id and run_dir.is_dir():
        assert lake.ingest_run(run_dir) == run_id
    conn = lake.connect()
    try:
        if rows is not None:
            lake_receipts.ingest_receipts(conn, path=rows)
    finally:
        conn.close()


def _columns(home: Path, sql: str, params: list[object]) -> dict[str, object]:
    from tdt_test_visibility import lake

    conn = lake.connect(read_only=True)
    try:
        cursor = conn.execute(sql, params)
        names = [item[0] for item in cursor.description]
        row = cursor.fetchone()
    finally:
        conn.close()
    return dict(zip(names, row, strict=True))


def _positive(value: object) -> float:
    assert isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0
    return float(value)


def _at_least_one(value: object) -> int:
    assert isinstance(value, int) and not isinstance(value, bool) and value >= 1
    return value


def _health(home: Path) -> str:
    from tdt_test_visibility import lake, reports

    conn = lake.connect(read_only=True)
    try:
        return reports.run_report("run-health", conn=conn)
    finally:
        conn.close()


def test_a_real_timeout_under_memguard_persists_cap_and_killed_seconds_into_run_health(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tdt_test_visibility import summary

    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    suite = _suite(tmp_path, {"test_sleep.py": SLEEPER.format(seconds=30)})
    receipt = tmp_path / "guard.receipt"
    done, rows = _guarded(
        home,
        suite,
        tmp_path,
        "kill-cap",
        "test_sleep.py",
        cap_mb=4000,
        timeout=2,
        receipt=receipt,
    )
    assert done.code == 124, done.stdout + done.stderr
    run_id = _current(home)

    built = summary.build_summary(home / run_id, cwd=suite, require_published=False)
    assert built["verdict"] == "killed", built
    assert built["killer"]["termination"] == "cap", built["killer"]
    assert built["killer"]["cap_s"] == 2, built["killer"]
    assert built["killer"]["elapsed_s"] > 0, built["killer"]
    assert built["counts"]["killed"] >= 1, built["counts"]

    _ingest(home, run_id, rows)
    observed = _columns(home, "SELECT * FROM runs WHERE run_id = ?", [run_id])
    assert observed["verdict"] == "killed"
    assert observed["killer"] == "cap"
    assert observed["killer_cap_s"] == 2
    assert isinstance(observed["killer_peak_mb"], int)
    _positive(observed["killed_s"])
    _at_least_one(observed["killed_count"])

    receipt_row = json.loads(rows.read_text(encoding="utf-8").splitlines()[-1])
    receipt_run = _columns(
        home, "SELECT * FROM runs WHERE stage = 'receipt' AND exit_code = ?", [124]
    )
    assert receipt_run["killer"] == "cap"
    assert receipt_run["killer_cap_s"] == 2
    assert receipt_run["killed_s"] == receipt_row["seconds"]
    assert receipt_run["killed_count"] == 1

    markdown = _health(home)
    row = _report_row(markdown, run_id)
    assert "killed: cap 2s" in row["issues"]
    assert float(row["killed_s"]) > 0
    assert "killed: cap 2s" in markdown


def test_a_real_memory_cap_persists_memory_cap_and_peak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    suite = _suite(tmp_path, {"test_hog.py": HOG})
    receipt = tmp_path / "guard.receipt"
    done, rows = _guarded(
        home,
        suite,
        tmp_path,
        "kill-memory",
        "test_hog.py",
        cap_mb=256,
        timeout=60,
        receipt=receipt,
    )
    assert done.code == 137, done.stdout + done.stderr
    run_id = _current(home)
    _ingest(home, run_id, rows)

    observed = _columns(home, "SELECT * FROM runs WHERE run_id = ?", [run_id])
    assert observed["verdict"] == "killed"
    assert observed["killer"] == "memory"
    assert observed["killer_cap_mb"] == 256
    peak = observed["killer_peak_mb"]
    assert isinstance(peak, int) and peak >= 256
    _positive(observed["killed_s"])
    _at_least_one(observed["killed_count"])

    row = _report_row(_health(home), run_id)
    assert "killed: memory 256 MB cap" in row["issues"]


def test_a_real_sigterm_termination_is_named_signal_not_cap_or_memory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    suite = _suite(tmp_path, {"test_sleep.py": SLEEPER.format(seconds=30)})
    observer = subprocess.Popen(
        [
            str(PY),
            str(OBSERVE),
            "run",
            "kill-term",
            "--progress-every",
            "1",
            "--",
            *_pytest(["test_sleep.py"]),
        ],
        cwd=suite,
        env=_env(home),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 60
        run_id = ""
        while time.monotonic() < deadline:
            with suppress(OSError):
                run_id = _current(home)
            progress = home / run_id / "progress.txt"
            if progress.is_file() and "test_sleep" in progress.read_text(encoding="utf-8"):
                break
            time.sleep(0.1)
        else:
            raise AssertionError("slow test never reached progress")
        os.killpg(observer.pid, signal.SIGTERM)
        observer.communicate(timeout=60)
    finally:
        with suppress(ProcessLookupError):
            os.killpg(observer.pid, signal.SIGKILL)
        if observer.poll() is None:
            observer.wait(timeout=30)

    assert observer.returncode != 0
    _ingest(home, run_id)
    observed = _columns(home, "SELECT * FROM runs WHERE run_id = ?", [run_id])
    assert observed["verdict"] == "killed"
    assert observed["killer"] == "signal:15"
    assert observed["killer_reason"] == "SIGTERM"
    _positive(observed["killed_s"])
    _at_least_one(observed["killed_count"])

    row = _report_row(_health(home), run_id)
    assert "killed: signal:15 (SIGTERM)" in row["issues"]


def test_a_hard_killed_run_without_a_receipt_is_unreported_not_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    suite = _suite(tmp_path, {"test_sleep.py": SLEEPER.format(seconds=30)})
    done, rows = _guarded(
        home,
        suite,
        tmp_path,
        "kill-unreported",
        "test_sleep.py",
        cap_mb=4000,
        timeout=2,
        receipt=None,
    )
    assert done.code == 124, done.stdout + done.stderr
    run_id = _current(home)
    _ingest(home, run_id, rows)

    observed = _columns(home, "SELECT * FROM runs WHERE run_id = ?", [run_id])
    assert observed["verdict"] == "killed"
    assert observed["killer"] == "unreported"
    assert observed["killer_cap_s"] is None
    assert observed["killer_cap_mb"] is None
    _positive(observed["killed_s"])
    _at_least_one(observed["killed_count"])

    row = _report_row(_health(home), run_id)
    assert "killed: unreported" in row["issues"]


def test_a_clean_exit_keeps_killer_exit_and_stays_out_of_run_health(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    suite = _suite(tmp_path, {"test_fast.py": FAST})
    stale = tmp_path / "stale.receipt"
    stale.write_text(
        "MEMGUARD: KILLED FOR TIMEOUT after 900s (peak 1188 MB); exit 124; command: x\n",
        encoding="utf-8",
    )
    done = proc.run(
        [str(PY), str(OBSERVE), "run", "kill-clean", "--", *_pytest(["test_fast.py"])],
        cwd=suite,
        env=_env(home, MEMGUARD_RECEIPT=str(stale)),
        timeout=120,
    )
    assert done.code == 0, done.stdout + done.stderr
    run_id = _current(home)
    _ingest(home, run_id)

    observed = _columns(home, "SELECT * FROM runs WHERE run_id = ?", [run_id])
    assert observed["verdict"] == "green"
    assert observed["killer"] == "exit"
    assert observed["killed_s"] is None
    assert observed["killed_count"] == 0
    assert observed["killer_cap_s"] is None
    markdown = _health(home)
    assert run_id not in markdown
    assert "killed:" not in markdown


def test_a_clean_guard_receipt_is_not_flagged_as_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    rows = tmp_path / "receipts.jsonl"
    receipt = tmp_path / "guard.receipt"
    done = proc.run(
        ["sh", str(MEMGUARD), "256", "30", "true"],
        cwd=tmp_path,
        env=_env(
            home,
            MEMGUARD_RECEIPT=str(receipt),
            MEMGUARD_RECEIPTS=str(rows),
            MEMGUARD_CAPACITY="0",
            MEMGUARD_QUIET="1",
        ),
        timeout=60,
    )
    assert done.code == 0, done.stderr
    _ingest(home, "", rows)

    receipt_run = _columns(home, "SELECT * FROM runs WHERE stage = 'receipt' AND exit_code = 0", [])
    assert receipt_run["killer"] == "exit"
    assert receipt_run["killed_s"] is None
    assert receipt_run["killed_count"] == 0
    assert "killed:" not in _health(home)
