"""A killed observed run says what it finished and the exact command that finishes it.

Measured 13 Dec 2026: five shards of the backend suite each died at their cap and the
only evidence was `KILLED FOR TIMEOUT after 900s` plus a line of dots. The events were
on disk the whole time (`EventWriter.emit` is one unbuffered `os.write` per event), but
nothing read them: `observe show` needs the published summary, and a killed run never
reaches the finalize path that writes it. So the whole set was run again.

These tests drive the real `observe run` against a real pytest process, including one
that SIGKILLs the observer and the pytest child together. The measurement, not the
summary, is what must survive.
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
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)

# a: passes; d: fails and completes; b: kills pytest mid-test; c: never starts.
KILLING_SUITE = {
    "test_a.py": "def test_a():\n    assert True\n",
    "test_d.py": "def test_d():\n    assert 1 == 2, 'one is not two'\n",
    "test_b.py": (
        "import os, signal\n\n\ndef test_b():\n    os.kill(os.getpid(), signal.SIGKILL)\n"
    ),
    "test_c.py": "def test_c():\n    assert True\n",
}
ORDER = ["test_a.py", "test_d.py", "test_b.py", "test_c.py"]


def _env(home: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(home)
    env.pop("TDT_VISIBILITY_HOME_HINT", None)
    return env


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    for name, body in files.items():
        (suite / name).write_text(body, encoding="utf-8")
    return suite


def _pytest(files: list[str]) -> list[str]:
    return [str(PY), "-m", "pytest", "-q", "-p", "no:randomly", *files]


def _observe(
    home: Path, *args: str, cwd: Path, timeout: float = 120
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PY), str(OBSERVE), *args],
        cwd=cwd,
        env=_env(home),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _current(home: Path) -> str:
    return (home / "CURRENT").read_text(encoding="utf-8").strip()


def _events(home: Path, run: str) -> list[dict[str, Any]]:
    path = home / run / "events.jsonl"
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def test_resume_of_a_run_killed_mid_test_names_the_files_it_did_not_finish(
    tmp_path: Path,
) -> None:
    home = tmp_path / "vis"
    suite = _suite(tmp_path, KILLING_SUITE)
    killed = _observe(home, "run", "resume-partial", "--", *_pytest(ORDER), cwd=suite, timeout=120)
    assert killed.returncode != 0, killed.stdout + killed.stderr
    run = _current(home)

    resumed = _observe(home, "resume", run, cwd=suite)

    assert resumed.returncode == 1, resumed.stdout + resumed.stderr
    out = resumed.stdout
    # The three buckets the incident needed, keyed on FILE, not nodeid.
    assert "done-pass: 1 files" in out
    assert "done-fail: 1 files (test_d.py)" in out
    assert "not-started: 1 files (test_c.py)" in out
    # A file interrupted mid-test is neither done nor unstarted: it must be named.
    assert "done-partial: 1 files (test_b.py)" in out
    # The ready-to-paste command carries exactly the files still owed, and keeps
    # the flags the shard was launched with.
    command = out.split("resume command:", 1)[1].strip().splitlines()[0]
    assert "-q" in command.split()
    tail = [token for token in command.split() if token.endswith(".py")]
    assert tail == ["test_b.py", "test_c.py", "test_d.py"]


def test_resume_writes_the_file_list_and_prints_only_the_command(tmp_path: Path) -> None:
    home = tmp_path / "vis"
    suite = _suite(tmp_path, KILLING_SUITE)
    _observe(home, "run", "resume-write", "--", *_pytest(ORDER), cwd=suite, timeout=120)
    run = _current(home)

    listed = tmp_path / "rest.txt"
    wrote = _observe(home, "resume", run, "--write", str(listed), cwd=suite)
    assert wrote.returncode == 1, wrote.stderr
    assert listed.read_text(encoding="utf-8").split() == [
        "test_b.py",
        "test_c.py",
        "test_d.py",
    ]

    printed = _observe(home, "resume", run, "--print-command", cwd=suite)
    assert printed.returncode == 1
    lines = printed.stdout.strip().splitlines()
    assert len(lines) == 1, printed.stdout
    assert "pytest" in lines[0]
    assert "test_a.py" not in lines[0]


def test_a_finished_run_says_nothing_to_resume_and_exits_zero(tmp_path: Path) -> None:
    home = tmp_path / "vis"
    suite = _suite(tmp_path, {"test_p.py": "def test_p():\n    assert True\n"})
    green = _observe(home, "run", "resume-green", "--", *_pytest(["test_p.py"]), cwd=suite)
    assert green.returncode == 0, green.stderr
    run = _current(home)

    resumed = _observe(home, "resume", run, cwd=suite)

    assert resumed.returncode == 0, resumed.stdout + resumed.stderr
    assert "done-pass: 1 files" in resumed.stdout
    assert "not-started: 0 files" in resumed.stdout
    assert "nothing to resume" in resumed.stdout

    printed = _observe(home, "resume", run, "--print-command", cwd=suite)
    assert (printed.returncode, printed.stdout.strip()) == (0, "")


def test_an_unknown_run_exits_two(tmp_path: Path) -> None:
    home = tmp_path / "vis"
    home.mkdir()
    unknown = _observe(home, "resume", "20261213T000000-deadbeef00", cwd=tmp_path)
    assert unknown.returncode == 2
    assert "unknown run" in unknown.stderr


def test_an_empty_measurement_is_never_a_pass(tmp_path: Path) -> None:
    """Events but no collection: nothing was measured, so this cannot be `all done`."""
    home = tmp_path / "vis"
    run = "20261213T000000-feedface00"
    (home / run / "native").mkdir(parents=True)
    (home / run / "logs").mkdir()
    (home / run / "events.jsonl").write_text(
        json.dumps(
            {
                "ts_utc": "2026-12-13T00:00:00.000000Z",
                "kind": "run.begin",
                "pid": 1,
                "local_sequence": 1,
                "payload": {},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    empty = _observe(home, "resume", run, cwd=tmp_path)

    assert empty.returncode == 2, empty.stdout + empty.stderr
    assert "measured no files" in empty.stderr


def test_a_truncated_last_line_does_not_lose_the_measurement(tmp_path: Path) -> None:
    """A SIGKILL can cut the line being written; the lines before it still count."""
    home = tmp_path / "vis"
    run = "20261213T000000-abcdef1234"
    (home / run / "native").mkdir(parents=True)
    (home / run / "logs").mkdir()
    lines = [
        {"ts_utc": "2026-12-13T00:00:00.000000Z", "kind": "run.begin", "payload": {}},
        {
            "ts_utc": "2026-12-13T00:00:01.000000Z",
            "kind": "collection.finish",
            "payload": {"nodeid": "test_x.py::test_one", "file": "test_x.py"},
        },
        {
            "ts_utc": "2026-12-13T00:00:01.500000Z",
            "kind": "collection.finish",
            "payload": {"nodeid": "test_y.py::test_two", "file": "test_y.py"},
        },
        {
            "ts_utc": "2026-12-13T00:00:02.000000Z",
            "kind": "test.end",
            "payload": {"nodeid": "test_x.py::test_one", "file": "test_x.py"},
        },
    ]
    text = "".join(json.dumps(line) + "\n" for line in lines)
    (home / run / "events.jsonl").write_text(
        text + '{"ts_utc": "2026-12-13T00:00', encoding="utf-8"
    )

    resumed = _observe(home, "resume", run, cwd=tmp_path)

    assert resumed.returncode == 1, resumed.stdout + resumed.stderr
    assert "done-pass: 1 files" in resumed.stdout
    assert "not-started: 1 files (test_y.py)" in resumed.stdout


def test_resume_survives_the_observer_being_sigkilled(tmp_path: Path) -> None:
    """The incident's kill: no summary is ever written, only the events remain."""
    home = tmp_path / "vis"
    suite = _suite(
        tmp_path,
        {
            "test_a.py": "import time\n\n\ndef test_a():\n    time.sleep(0.8)\n",
            "test_b.py": "import time\n\n\ndef test_b():\n    time.sleep(0.8)\n",
            "test_c.py": "import time\n\n\ndef test_c():\n    time.sleep(0.8)\n",
        },
    )
    observer = subprocess.Popen(
        [str(PY), str(OBSERVE), "run", "resume-sigkill", "--", *_pytest(list(_by_name(suite)))],
        cwd=suite,
        env=_env(home),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        run = _await(home, "test_a.py", timeout=60)
        # The pytest child owns its own session (run_core starts it that way), so
        # the kill that models a hard timeout must reach both.
        child = _child_pid(home, run)
        os.killpg(observer.pid, signal.SIGKILL)
        with suppress(ProcessLookupError):
            os.killpg(child, signal.SIGKILL)
        observer.wait(timeout=30)
    finally:
        with suppress(ProcessLookupError):
            os.killpg(observer.pid, signal.SIGKILL)

    assert not (home / run / "summary.json").exists(), "a SIGKILL cannot publish a summary"
    assert _events(home, run), "events must have been flushed before the kill"

    resumed = _observe(home, "resume", run, cwd=suite)

    assert resumed.returncode == 1, resumed.stdout + resumed.stderr
    out = resumed.stdout
    assert "done-pass: 1 files" in out
    assert "not-started: 1 files (test_c.py)" in out
    command = out.split("resume command:", 1)[1].strip().splitlines()[0]
    assert "test_a.py" not in command


def _by_name(suite: Path) -> list[str]:
    return sorted(path.name for path in suite.glob("test_*.py"))


def _await(home: Path, finished: str, *, timeout: float) -> str:
    """Wait until a run exists and `finished` has a test.end, then return its id."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        current = home / "CURRENT"
        if current.is_file():
            run = current.read_text(encoding="utf-8").strip()
            for event in _events(home, run):
                payload = event.get("payload") or {}
                if event.get("kind") == "test.end" and payload.get("file") == finished:
                    return run
        time.sleep(0.02)
    raise AssertionError(f"{finished} never finished within {timeout}s")


def _child_pid(home: Path, run: str) -> int:
    for event in _events(home, run):
        if event.get("source") == "pytest-plugin":
            return int(event["pid"])
    raise AssertionError("the pytest plugin never identified its process")
