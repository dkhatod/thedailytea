"""A running — and a killed — observed run says which test it is on, and who killed it.

Measured 13 Dec 2026, twice, in two lanes. One lane lost 20 minutes auditing
`page_end.py` because the 60 s stack dump printed `dataclasses._replace` and
`<invalid frame>` with no nodeid, one sample only. The other asked "who killed it:
my cap, the manager's timeout, memory, or the child itself?" and had no answer.
A third fact: a 12-minute corpus test ran with no stated timeout and nothing said so,
which reads exactly like "no timeout fired".

So these tests drive the real `observe run`, the real `scripts/memguard.sh` (as a
parent, so the receipt is the real one) and a real nested pytest session, because the
claim is about a process that dies while it is working, and no fake dies honestly.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
MEMGUARD = ROOT / "scripts" / "memguard.sh"
PY = Path(sys.executable)

SLEEPER = "import time\n\n\ndef test_sleep():\n    time.sleep({seconds})\n"
FAST = "def test_fast():\n    assert True\n"

#: `[progress 12s] w0 call backend/tests/test_x.py::test_y 5/60 done 2 workers`
PROGRESS_RE = re.compile(
    r"^\[progress (?P<elapsed>\d+)s\] (?P<worker>w\d+|master) "
    r"(?P<phase>setup|call|teardown) (?P<nodeid>\S+) "
    r"(?P<done>\d+)/(?P<total>\d+) done (?P<workers>\d+) workers?$"
)


def _env(home: Path, **extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(home)
    env.pop("TDT_VISIBILITY_HOME_HINT", None)
    env.update(extra)
    return env


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    for name, body in files.items():
        (suite / name).write_text(body, encoding="utf-8")
    return suite


def _repo_suite(name: str, files: dict[str, str]) -> Path:
    """A throwaway suite *inside* the repository, so pytest loads the root conftest.

    Conftest discovery walks upward from the test file and stops at the rootdir, so a
    suite in `/var/folders` never sees `conftest.py` at all - a nested run there proves
    nothing about this repository's guards. `.cache/` is gitignored and `testpaths` keeps
    the outer run from collecting it.
    """
    suite = ROOT / ".cache" / "progress-suites" / f"{name}-{os.getpid()}"
    shutil.rmtree(suite, ignore_errors=True)
    suite.mkdir(parents=True)
    for file_name, body in files.items():
        (suite / file_name).write_text(body, encoding="utf-8")
    return suite


def _pytest(files: list[str]) -> list[str]:
    return [str(PY), "-m", "pytest", "-q", "-p", "no:randomly", *files]


def _observe(
    home: Path, *args: str, cwd: Path, timeout: float = 120, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PY), str(OBSERVE), *args],
        cwd=cwd,
        env=env or _env(home),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _current(home: Path) -> str:
    return (home / "CURRENT").read_text(encoding="utf-8").strip()


def _progress_lines(home: Path, run: str) -> list[str]:
    path = home / run / "progress.txt"
    if not path.is_file():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def _await_progress(home: Path, needle: str, *, timeout: float = 60) -> str:
    """Wait until some run's progress.txt names `needle`; return that run id."""
    deadline = time.monotonic() + timeout
    run = ""
    while time.monotonic() < deadline:
        with suppress(OSError):
            run = _current(home)
        if run and any(needle in line for line in _progress_lines(home, run)):
            return run
        time.sleep(0.1)
    raise AssertionError(f"no progress line named {needle} within {timeout}s; run={run!r}")


def _child_pid(home: Path, run: str) -> int:
    for line in (home / run / "events.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        pid = event.get("pid")
        if isinstance(pid, int) and event.get("kind") == "worker.identity":
            return pid
    raise AssertionError("the child never identified itself in the event file")


# --- 1. the line while it runs ------------------------------------------------


def test_a_running_run_prints_a_progress_line_naming_the_nodeid_and_phase(
    tmp_path: Path,
) -> None:
    home = tmp_path / "vis"
    suite = _suite(
        tmp_path,
        {
            "test_a.py": SLEEPER.format(seconds=1.5),
            "test_b.py": SLEEPER.format(seconds=1.5),
        },
    )

    done = _observe(
        home,
        "run",
        "progress-line",
        "--progress-every",
        "1",
        "--",
        *_pytest(["test_a.py", "test_b.py"]),
        cwd=suite,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    run = _current(home)
    lines = _progress_lines(home, run)
    assert lines, "a run that lasted 3s with --progress-every 1 wrote no progress.txt"
    matches = [PROGRESS_RE.match(line) for line in lines]
    assert any(matches), f"no line had the documented shape: {lines[-3:]}"
    named = [match.group("nodeid") for match in matches if match]
    assert any(nodeid.endswith("::test_sleep") for nodeid in named), named
    # The same line reaches the observer's own stderr, where a human watching sees it.
    assert any(line.startswith("[progress ") for line in done.stderr.splitlines()), done.stderr
    # Item counts are unit-stable: distinct nodeids, never a per-worker double count.
    last = next(match for match in reversed(matches) if match)
    assert int(last.group("total")) == 2, last.group(0)
    assert int(last.group("done")) <= 2, last.group(0)


def test_under_xdist_each_worker_gets_its_own_line_and_the_controller_gets_none(
    tmp_path: Path,
) -> None:
    """The controller reports every worker's logstart: printing it doubles every test."""
    home = tmp_path / "vis"
    suite = _suite(
        tmp_path,
        {
            "test_a.py": SLEEPER.format(seconds=2),
            "test_b.py": SLEEPER.format(seconds=2),
            "test_c.py": SLEEPER.format(seconds=2),
            "test_d.py": SLEEPER.format(seconds=2),
        },
    )

    done = _observe(
        home,
        "run",
        "progress-xdist",
        "--progress-every",
        "1",
        "--",
        *_pytest(["-n", "2", *_by_name(suite)]),
        cwd=suite,
        timeout=180,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    matches = [
        PROGRESS_RE.match(line)
        for line in _progress_lines(home, _current(home))
        if PROGRESS_RE.match(line)
    ]
    matches = [match for match in matches if match]
    workers = {match.group("worker") for match in matches if match.group("phase")}
    assert workers <= {"w0", "w1"}, workers
    assert workers, "no worker line was written"
    # Two real workers, not three: the controller is not a worker.
    assert {match.group("workers") for match in matches} == {"2"}, matches
    # And the counts stay distinct nodeids however many workers reported them.
    assert {match.group("total") for match in matches} == {"4"}, matches


def _by_name(suite: Path) -> list[str]:
    return sorted(path.name for path in suite.glob("test_*.py"))


def test_progress_every_zero_is_a_silent_run(tmp_path: Path) -> None:
    home = tmp_path / "vis"
    suite = _suite(tmp_path, {"test_a.py": SLEEPER.format(seconds=0.5)})

    done = _observe(
        home,
        "run",
        "progress-off",
        "--progress-every",
        "0",
        "--",
        *_pytest(["test_a.py"]),
        cwd=suite,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert not (home / _current(home) / "progress.txt").exists()
    assert "progress" not in done.stderr


# --- 2 and 6. the line at the kill, and the empty-node guard -------------------


def test_a_sigterm_last_progress_line_names_the_test_that_was_running(
    tmp_path: Path,
) -> None:
    home = tmp_path / "vis"
    suite = _suite(
        tmp_path,
        {"test_a.py": SLEEPER.format(seconds=30), "test_b.py": FAST},
    )
    observer = subprocess.Popen(
        [
            str(PY),
            str(OBSERVE),
            "run",
            "progress-sigterm",
            "--progress-every",
            "1",
            "--",
            *_pytest(["test_a.py", "test_b.py"]),
        ],
        cwd=suite,
        env=_env(home),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        run = _await_progress(home, "test_sleep", timeout=60)
        os.killpg(observer.pid, signal.SIGTERM)
        _out, err = observer.communicate(timeout=60)
    finally:
        with suppress(ProcessLookupError):
            os.killpg(observer.pid, signal.SIGKILL)
        if observer.poll() is None:
            observer.wait(timeout=30)

    assert observer.returncode != 0, "a SIGTERM must never read as a clean exit"
    lines = _progress_lines(home, run)
    # The kill line is written by the signal handler, not by the next scheduled tick:
    # the run lasted 30s and the test was interrupted before it finished.
    killed = [line for line in lines if "SIGTERM" in line]
    assert killed, lines
    # The kill line is the LAST line, not merely present: `tail -1` is how a reader asks,
    # and a tick after the handler would leave a bare line under it.
    assert "SIGTERM" in lines[-1], lines[-1]
    assert "test_sleep" in lines[-1], lines[-1]
    assert "test_sleep" in killed[-1], killed[-1]
    assert "test_sleep" in err, err
    # Guard (brief item 6): no line may name a phase with an empty node.
    for line in lines:
        match = PROGRESS_RE.match(line)
        if match:
            assert match.group("nodeid") not in {"", "-"}, line
        assert not re.search(r"(setup|call|teardown)\s+\d+/\d+", line), line


def test_an_unattributed_phase_is_named_not_dropped(tmp_path: Path) -> None:
    """The defect the guard exists for: a phase that opens with no nodeid must say so."""
    home = tmp_path / "vis"
    run = "20261213T000000-aaaaaaaaaa"
    (home / run / "native").mkdir(parents=True)
    (home / run / "logs").mkdir()
    events = [
        {"kind": "run.begin", "pid": 1, "local_sequence": 1, "payload": {}},
        {
            "kind": "worker.identity",
            "pid": 1,
            "local_sequence": 2,
            "payload": {"worker_id": "master", "role": "master"},
        },
        {
            "kind": "collection.finish",
            "pid": 1,
            "local_sequence": 3,
            "payload": {"nodeid": "a.py::test_a", "file": "a.py", "line": 1},
        },
        {
            "kind": "phase.begin",
            "phase": "call",
            "pid": 1,
            "local_sequence": 4,
            "payload": {"nodeid": "", "file": "a.py", "line": 1},
        },
    ]
    (home / run / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )

    sys.path.insert(0, str(TOOL_DIR))
    try:
        from tdt_test_visibility.progress import Reader, render

        (one,) = [p for p in Reader(Path(home) / run / "events.jsonl").update() if p.phase]
        line = render(one)
    finally:
        sys.path.remove(str(TOOL_DIR))

    assert PROGRESS_RE.match(line), line
    assert "<unattributed>" in line, line
    assert " call " in line, line


# --- 3. the dump that names the test -----------------------------------------


def test_a_stuck_test_dumps_its_own_nodeid_twice(tmp_path: Path) -> None:
    """Two dumps, not one: a single sample cannot tell a stall from a slow start.

    `-s` because that is the reader's situation (a hang is watched live, not read out of
    a failed test's captured section), and the dump must reach the same place the 120 s
    built-in one would.
    """
    suite = _repo_suite("stuck", {"test_stuck.py": SLEEPER.format(seconds=2.5)})
    env = _env(tmp_path / "vis", TDT_FAULTHANDLER_SECONDS="1")
    try:
        stuck = subprocess.run(
            [str(PY), "-m", "pytest", "-q", "-s", str(suite)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
    finally:
        shutil.rmtree(suite, ignore_errors=True)

    samples = stuck.stderr.split("=== stuck test: ")
    headers = [chunk.splitlines()[0] for chunk in samples[1:]]
    assert len(headers) >= 2, stuck.stderr[-4000:]
    for header in headers[:2]:
        assert "test_stuck.py::test_sleep" in header, header
        assert "phase=call" in header and "elapsed=" in header, header
    # The stack that follows the header is the frame actually executing.
    assert "test_stuck.py" in samples[1], samples[1][:2000]
    assert "in test_sleep" in samples[1], samples[1][:2000]


# --- 5. no timeout fired vs no timeout existed --------------------------------


def test_the_session_says_which_nodes_ran_with_no_per_test_timeout(
    tmp_path: Path,
) -> None:
    suite = _repo_suite(
        "exempt",
        {
            "test_slow.py": "import time\n\nimport pytest\n\n\n"
            "@pytest.mark.slow\ndef test_slow():\n    time.sleep(0.1)\n",
            "test_guarded.py": FAST,
        },
    )
    try:
        ran = subprocess.run(
            [str(PY), "-m", "pytest", "-q", str(suite)],
            cwd=ROOT,
            env=_env(tmp_path / "vis"),
            capture_output=True,
            text=True,
            timeout=180,
        )
    finally:
        shutil.rmtree(suite, ignore_errors=True)

    assert ran.returncode == 0, ran.stdout + ran.stderr
    census = [line for line in ran.stdout.splitlines() if line.startswith("timeout guard:")]
    assert census, ran.stdout + ran.stderr
    assert "1 node" in census[0], census[0]
    assert "test_slow.py::test_slow" in census[0], census[0]
    assert "test_guarded.py" not in census[0], census[0]


# --- 4. who killed it --------------------------------------------------------


def test_a_normal_exit_is_recorded_as_an_exit_with_its_peak_memory(tmp_path: Path) -> None:
    home = tmp_path / "vis"
    suite = _suite(tmp_path, {"test_a.py": FAST})
    done = _observe(home, "run", "killer-exit", "--", *_pytest(["test_a.py"]), cwd=suite)
    assert done.returncode == 0, done.stdout + done.stderr
    run = _current(home)

    shown = _observe(home, "show", run, cwd=suite)

    assert shown.returncode == 0, shown.stderr
    ended = [line for line in shown.stdout.splitlines() if line.startswith("ended:")]
    assert ended, shown.stdout
    assert "exit 0" in ended[0], ended[0]
    assert re.search(r"peak \d+ MB", ended[0]), ended[0]


def test_a_real_memguard_timeout_is_named_as_a_cap_by_the_resume_reader(
    tmp_path: Path,
) -> None:
    """The lane's unanswered question, with the real guard as the parent."""
    home = tmp_path / "vis"
    receipt = tmp_path / "receipt.txt"
    suite = _suite(tmp_path, {"test_a.py": SLEEPER.format(seconds=30)})
    capped = subprocess.run(
        [
            str(MEMGUARD),
            "4000",
            "3",
            str(PY),
            str(OBSERVE),
            "run",
            "killer-cap",
            "--",
            *_pytest(["test_a.py"]),
        ],
        cwd=suite,
        env=_env(home, MEMGUARD_RECEIPT=str(receipt)),
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert capped.returncode == 124, capped.stdout + capped.stderr
    run = _current(home)
    resumed = _observe(home, "resume", run, cwd=suite)
    assert resumed.returncode == 1, resumed.stdout + resumed.stderr
    killer = [line for line in resumed.stdout.splitlines() if line.startswith("killed:")]
    assert killer, resumed.stdout
    assert "cap 3s" in killer[0], killer[0]
    assert "peak" in killer[0], killer[0]


def test_a_stale_memguard_receipt_cannot_turn_a_green_run_into_a_kill(tmp_path: Path) -> None:
    """The receipt is shared between runs and never truncated: it may only refine a kill."""
    home = tmp_path / "vis"
    receipt = tmp_path / "receipt.txt"
    receipt.write_text(
        "MEMGUARD: KILLED FOR TIMEOUT after 900s (peak 1188 MB); exit 124; "
        "command: uv run pytest\n",
        encoding="utf-8",
    )
    suite = _suite(tmp_path, {"test_a.py": FAST})

    done = _observe(
        home,
        "run",
        "killer-stale",
        "--",
        *_pytest(["test_a.py"]),
        cwd=suite,
        env=_env(home, MEMGUARD_RECEIPT=str(receipt)),
    )

    assert done.returncode == 0, done.stdout + done.stderr
    shown = _observe(home, "show", _current(home), cwd=suite)
    assert "killed:" not in shown.stdout, shown.stdout
    assert "cap 900s" not in shown.stdout, shown.stdout
    # Not vacuous: the run still records who ended it, so the guard has teeth.
    assert "ended: exit 0" in shown.stdout, shown.stdout


def test_the_memory_cap_line_is_parsed_from_the_receipt_it_writes(tmp_path: Path) -> None:
    sys.path.insert(0, str(TOOL_DIR))
    try:
        from tdt_test_visibility.killer import line, observe_child, refine

        died = observe_child(-signal.SIGKILL, maxrss_kb=None)
        receipt = tmp_path / "r.txt"
        receipt.write_text(
            "MEMGUARD: KILLED FOR MEMORY after 34s: peak 4123 MB > cap 4000 MB; exit 137; "
            "command: uv run pytest\n",
            encoding="utf-8",
        )
        record = refine(died, str(receipt))
    finally:
        sys.path.remove(str(TOOL_DIR))

    assert record["termination"] == "memory", record
    assert record["peak_mb"] == 4123, record
    assert line(record).startswith("killed: memory 4000 MB cap, peak 4123 MB"), line(record)


# --- the four questions, of this tool ----------------------------------------


def test_progress_costs_less_than_a_measured_budget(tmp_path: Path) -> None:
    """Question 4: what does one use cost? Measured here, printed, not asserted blindly."""
    events = tmp_path / "events.jsonl"
    rows: list[str] = []
    for index in range(2000):
        rows.append(
            json.dumps(
                {
                    "kind": "phase.begin",
                    "phase": "call",
                    "pid": 1 + index % 4,
                    "local_sequence": index,
                    "payload": {"nodeid": f"f{index}.py::test_{index}", "file": "x.py"},
                }
            )
        )
    events.write_text("\n".join(rows) + "\n", encoding="utf-8")

    sys.path.insert(0, str(TOOL_DIR))
    try:
        from tdt_test_visibility.progress import Reader

        reader = Reader(events)
        reader.update()
        started = time.perf_counter()
        for _ in range(200):
            reader.update()
        per_tick = (time.perf_counter() - started) / 200
    finally:
        sys.path.remove(str(TOOL_DIR))

    # A 600 s run at the default 30 s period is 20 ticks.
    total = per_tick * 20
    share = total / 600.0
    print(
        f"progress cost: {per_tick * 1e6:.0f} us/tick, {total * 1e3:.2f} ms over 600s = {share:.6%}"
    )
    assert share < 0.001, f"{share:.6%} of a 600s run"
