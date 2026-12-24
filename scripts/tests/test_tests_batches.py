"""Batching wide pytest selections without changing selection, counts, or one observed run."""

from __future__ import annotations

import json
import sys
import threading
import time
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import tests_batches  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import native  # noqa: E402  # pyrefly: ignore[missing-import]


def _files(root: Path, count: int) -> list[str]:
    made = []
    for index in range(count):
        path = root / f"test_case_{index}.py"
        path.write_text(f"def test_case_{index}():\n    assert True\n", encoding="utf-8")
        made.append(str(path))
    return made


def test_split_argv_lifts_junit_and_keeps_value_flags() -> None:
    files, flags, junit = tests_batches.split_argv(
        [
            "backend/tests/test_a.py",
            "-q",
            "-n",
            "3",
            "--dist",
            "loadfile",
            "-p",
            "no:randomly",
            "--junitxml=/run/native/pytest.xml",
            "--durations=20",
        ]
    )
    assert files == ["backend/tests/test_a.py"]
    assert flags == ["-q", "-n", "3", "--dist", "loadfile", "-p", "no:randomly", "--durations=20"]
    assert junit == "/run/native/pytest.xml"


def test_a_normal_selection_is_not_batched(tmp_path: Path) -> None:
    files = _files(tmp_path, 5)
    assert tests_batches.batches(files, ["-n", "3"]) == [files]


def test_a_wide_selection_is_partitioned_without_losing_files(tmp_path: Path) -> None:
    files = _files(tmp_path, 100)
    parts = tests_batches.batches(files, ["-n", "3"], peaks={})
    assert len(parts) > 1
    assert all(0 < len(part) <= tests_batches.MAX_BATCH_FILES for part in parts)
    assert [name for part in parts for name in part] == files


def test_a_recorded_heavy_peak_isolates_that_file(tmp_path: Path) -> None:
    files = _files(tmp_path, 70)
    peaks = {files[30]: 3500}
    parts = tests_batches.batches(files, ["-n", "3"], peaks=peaks)
    holder = next(part for part in parts if files[30] in part)
    assert holder == [files[30]]


def test_plan_partitions_an_eligible_wide_selection_and_lifts_junit(tmp_path: Path) -> None:
    files = _files(tmp_path, 100)
    planned = tests_batches.plan([*files, "-q", "-n", "3", "--junitxml=/run/out.xml"])
    assert planned is not None
    parts, flags, junit = planned
    assert len(parts) > 1
    assert flags == ["-q", "-n", "3"]
    assert junit == "/run/out.xml"
    assert [name for part in parts for name in part] == files


def test_exit_code_aggregation_keeps_real_failures_over_no_test_batches() -> None:
    assert tests_batches.exit_code([0, 0]) == 0
    assert tests_batches.exit_code([5, 5]) == 5
    assert tests_batches.exit_code([5, 1, 0]) == 1
    assert tests_batches.exit_code([0, 2, 1]) == 2


def test_plan_skips_nodeids_fail_fast_and_missing_files(tmp_path: Path) -> None:
    files = _files(tmp_path, 100)
    assert tests_batches.plan([files[0] + "::test_case_0", *files[1:], "-q"]) is None
    assert tests_batches.plan([*files, "-q", "-x"]) is None
    assert tests_batches.plan([*files[:-1], str(tmp_path / "missing.py"), "-q"]) is None
    assert tests_batches.plan([*files, "-q", "--collect-only"]) is None


def test_merge_counts_sums_buckets_and_keeps_exit_winner(tmp_path: Path) -> None:
    first = tmp_path / "one.json"
    second = tmp_path / "two.json"
    first.write_text(
        json.dumps(
            {"collected": 3, "passed": 2, "failed": 1, "deselect_flags": 1, "deselected": 0}
        ),
        encoding="utf-8",
    )
    second.write_text(
        json.dumps(
            {"collected": 4, "passed": 4, "failed": 0, "deselect_flags": 1, "deselected": 2}
        ),
        encoding="utf-8",
    )
    target = tmp_path / "all.json"
    tests_batches.merge_counts([first, second], target, [1, 0])
    merged = json.loads(target.read_text(encoding="utf-8"))
    assert merged["collected"] == 7
    assert merged["passed"] == 6
    assert merged["failed"] == 1
    assert merged["deselected"] == 2
    assert merged["deselect_flags"] == 1
    assert merged["exit"] == 1


def test_merge_counts_writes_nothing_when_a_child_count_is_missing(tmp_path: Path) -> None:
    target = tmp_path / "all.json"
    tests_batches.merge_counts([tmp_path / "missing.json"], target, [0])
    assert not target.exists()


def test_merge_junit_keeps_every_case_and_the_totals_valid(tmp_path: Path) -> None:
    first = tmp_path / "one.xml"
    second = tmp_path / "two.xml"
    first.write_text(
        '<testsuites><testsuite name="pytest" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="a" name="test_a" time="0.1"/></testsuite></testsuites>',
        encoding="utf-8",
    )
    second.write_text(
        '<testsuites><testsuite name="pytest" tests="1" failures="1" errors="0" skipped="0">'
        '<testcase classname="b" name="test_b" time="0.2">'
        '<failure message="boom"/></testcase></testsuite></testsuites>',
        encoding="utf-8",
    )
    target = tmp_path / "native" / "pytest.xml"
    tests_batches.merge_junit([first, second], target)
    report = native.parse_junit(target)
    assert report.valid
    assert (report.tests, report.failures, report.passed) == (2, 1, 1)
    assert {case.key for case in report.cases} == {"a::test_a", "b::test_b"}


def test_merge_junit_refuses_a_missing_child_report(tmp_path: Path) -> None:
    target = tmp_path / "merged.xml"
    tests_batches.merge_junit([tmp_path / "missing.xml"], target)
    assert not target.exists()


def test_batched_run_collects_counts_junit_and_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path, 4)
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    monkeypatch.setattr(tests_batches, "MAX_BATCH_FILES", 2)
    counts = tmp_path / "counts.json"
    junit = tmp_path / "pytest.xml"
    monkeypatch.setenv("TDTOBS_PYTEST_COUNTS", str(counts))
    monkeypatch.delenv(tests_batches.BATCH_ENV, raising=False)
    argv = [*files, "-q", f"--junitxml={junit}"]
    assert tests_batches.run(argv, object) == 0
    result = json.loads(counts.read_text(encoding="utf-8"))
    assert (result["collected"], result["passed"], result["failed"]) == (4, 4, 0)
    report = native.parse_junit(junit)
    assert report.valid and report.tests == 4


def test_recorded_duration_isolates_a_heavy_file_and_schedules_it_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    files = _files(tmp_path, 6)
    durations = dict.fromkeys(files, 5.0)
    durations[files[3]] = 90.0
    parts = tests_batches.batches(files, ["-n", "3"], peaks={}, durations=durations)
    holder = next(part for part in parts if files[3] in part)
    assert holder == [files[3]]
    ordered = tests_batches.schedule(parts, durations)
    assert ordered[0] == [files[3]]
    assert sorted(name for part in ordered for name in part) == sorted(files)


def test_plan_uses_recorded_durations_to_isolate_heavy_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path, 70)
    monkeypatch.setattr(tests_batches, "_recorded_peaks", lambda: {})
    monkeypatch.setattr(tests_batches, "_recorded_durations", lambda: {files[10]: 120.0})
    planned = tests_batches.plan([*files, "-q", "-n", "3"])
    assert planned is not None
    parts, _, _ = planned
    holder = next(part for part in parts if files[10] in part)
    assert holder == [files[10]]
    assert sorted(name for part in parts for name in part) == sorted(files)


def test_timeout_budget_derives_from_selected_work_and_worker_width(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    monkeypatch.setattr(tests_batches, "MAX_BATCH_FILES", 24)
    files = _files(tmp_path, 5)
    durations = {files[0]: 90.0, files[1]: 10.0, files[2]: 10.0, files[3]: 10.0, files[4]: 10.0}
    parts = tests_batches.batches(files, ["-n", "2"], peaks={}, durations=durations)
    assert tests_batches.estimate_seconds(parts, durations, width=2) == 90.0
    assert tests_batches.estimate_seconds(parts, durations, width=1) == 130.0
    line = tests_batches.budget_line(parts, durations, width=2, timeout=600)
    assert "2 worker(s)" in line and "90 s" in line and "600 s" in line


def test_strip_xdist_keeps_the_pool_width_out_of_each_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path, 2)
    flags = ["-q", "-n", "3", "--dist", "loadfile", "-p", "no:randomly", "--durations=20"]
    parts = tests_batches.batches(files, flags, peaks={}, durations=dict.fromkeys(files, 1.0))
    calls: list[tuple[list[str], dict[str, str]]] = []
    lock = threading.Lock()
    active = 0
    peak = 0

    def fake_run(argv, *, env=None, to_log=None, cwd=None, timeout=None, text=True, input=None):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            calls.append((list(argv), dict(env or {})))
        time.sleep(0.1)
        counts = Path(str((env or {}).get("TDTOBS_PYTEST_COUNTS", "")))
        counts.write_text(
            json.dumps(
                {
                    "collected": 1,
                    "passed": 1,
                    "failed": 0,
                    "error": 0,
                    "skipped": 0,
                    "xfail": 0,
                    "deselected": 0,
                    "deselect_flags": 0,
                }
            ),
            encoding="utf-8",
        )
        for word in argv:
            if str(word).startswith("--junitxml="):
                Path(str(word).split("=", 1)[1]).write_text(
                    '<testsuite name="pytest" tests="1" failures="0" errors="0" skipped="0">'
                    '<testcase classname="a" name="t" time="0.01"/></testsuite>',
                    encoding="utf-8",
                )
        with lock:
            active -= 1
        return types.SimpleNamespace(code=0)

    monkeypatch.setattr(tests_batches.proc, "run", fake_run)
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    monkeypatch.setattr(tests_batches, "MAX_BATCH_FILES", 1)
    monkeypatch.setattr(tests_batches, "HEAVY_SECONDS", 9999.0)
    monkeypatch.setattr(tests_batches, "_recorded_peaks", lambda: {})
    monkeypatch.setattr(tests_batches, "_recorded_durations", lambda: {})
    counts_target = tmp_path / "counts.json"
    junit = tmp_path / "junit.xml"
    monkeypatch.setenv("TDTOBS_PYTEST_COUNTS", str(counts_target))
    monkeypatch.delenv(tests_batches.BATCH_ENV, raising=False)
    monkeypatch.delenv("PYTEST_XDIST_TESTRUNUID", raising=False)
    argv = [
        *files,
        "-q",
        "-n",
        "3",
        "--dist",
        "loadfile",
        "-p",
        "no:randomly",
        f"--junitxml={junit}",
    ]
    code = tests_batches.run(argv, object)
    assert code == 0
    assert len(calls) == 2
    assert peak == 2
    assert tests_batches.estimate_seconds(parts, dict.fromkeys(files, 1.0), width=2) == 2.0
    workers = set()
    uids = set()
    for argv_one, env in calls:
        assert "-n" not in argv_one and "--dist" not in argv_one and "loadfile" not in argv_one
        assert "-p" in argv_one and "no:randomly" in argv_one
        workers.add(env.get("PYTEST_XDIST_WORKER"))
        uids.add(env.get("PYTEST_XDIST_TESTRUNUID"))
    assert workers <= {"gw0", "gw1"}
    assert len(workers) == 2
    assert len(uids) == 1 and next(iter(uids))
    assert len({env["TDTOBS_PYTEST_COUNTS"] for _, env in calls}) == 2
    result = json.loads(counts_target.read_text(encoding="utf-8"))
    assert (result["collected"], result["passed"]) == (2, 2)
    report = native.parse_junit(junit)
    assert report.valid and report.tests == 2


def test_batched_run_keeps_a_failing_chunk_red_and_counts_honest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = _files(tmp_path, 3)
    Path(files[1]).write_text("def test_case_1():\n    assert False\n", encoding="utf-8")
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    monkeypatch.setattr(tests_batches, "MAX_BATCH_FILES", 1)
    monkeypatch.setattr(tests_batches, "HEAVY_SECONDS", 9999.0)
    monkeypatch.setattr(tests_batches, "_recorded_peaks", lambda: {})
    monkeypatch.setattr(tests_batches, "_recorded_durations", lambda: {})
    counts = tmp_path / "counts.json"
    junit = tmp_path / "pytest.xml"
    monkeypatch.setenv("TDTOBS_PYTEST_COUNTS", str(counts))
    monkeypatch.delenv(tests_batches.BATCH_ENV, raising=False)
    code = tests_batches.run(
        [*files, "-q", "-n", "2", "--dist", "loadfile", "-p", "no:randomly", f"--junitxml={junit}"],
        object,
    )
    assert code == 1
    result = json.loads(counts.read_text(encoding="utf-8"))
    assert (result["collected"], result["passed"], result["failed"]) == (3, 2, 1)
    report = native.parse_junit(junit)
    assert report.valid and (report.tests, report.failures) == (3, 1)


def test_real_batched_run_recycles_processes_with_shared_uid_and_slot_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = []
    probe_dir = tmp_path / "probe"
    probe_dir.mkdir()
    for index in range(4):
        path = tmp_path / f"test_case_{index}.py"
        path.write_text(
            "import os\n"
            "from pathlib import Path\n"
            f"def test_case_{index}():\n"
            "    info = os.environ['PROBE_DIR']\n"
            f"    (Path(info) / '{index}.txt').write_text(\n"
            "        '|'.join([\n"
            "            str(os.getpid()),\n"
            "            os.environ.get('PYTEST_XDIST_WORKER', ''),\n"
            "            os.environ.get('PYTEST_XDIST_TESTRUNUID', ''),\n"
            "        ])\n"
            "    )\n",
            encoding="utf-8",
        )
        files.append(str(path))
    monkeypatch.setenv("PROBE_DIR", str(probe_dir))
    monkeypatch.setattr(tests_batches, "WIDE_FROM_FILES", 1)
    monkeypatch.setattr(tests_batches, "MAX_BATCH_FILES", 1)
    monkeypatch.setattr(tests_batches, "HEAVY_SECONDS", 9999.0)
    monkeypatch.setattr(tests_batches, "_recorded_peaks", lambda: {})
    monkeypatch.setattr(tests_batches, "_recorded_durations", lambda: {})
    counts = tmp_path / "counts.json"
    monkeypatch.setenv("TDTOBS_PYTEST_COUNTS", str(counts))
    monkeypatch.delenv(tests_batches.BATCH_ENV, raising=False)
    monkeypatch.delenv("PYTEST_XDIST_TESTRUNUID", raising=False)
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    code = tests_batches.run(
        [*files, "-q", "-n", "2", "--dist", "loadfile", "-p", "no:randomly"], object
    )
    assert code == 0
    seen = [line.split("|") for line in (p.read_text() for p in sorted(probe_dir.iterdir()))]
    pids = {row[0] for row in seen}
    workers = {row[1] for row in seen}
    uids = {row[2] for row in seen}
    assert len(pids) == 4
    assert workers <= {"gw0", "gw1"}
    assert len(uids) == 1 and next(iter(uids))
    result = json.loads(counts.read_text(encoding="utf-8"))
    assert (result["collected"], result["passed"]) == (4, 4)


def test_budget_line_uses_the_guard_timeout_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    name = str(tmp_path / "test_one.py")
    (tmp_path / "test_one.py").write_text("def test_one():\n    assert True\n", encoding="utf-8")
    monkeypatch.setattr(tests_batches, "_recorded_durations", lambda: {name: 30.0})
    monkeypatch.setenv("TDTOBS_TESTS_TIMEOUT", "600")
    monkeypatch.delenv("TDTOBS_BATCH_TIMEOUT", raising=False)
    monkeypatch.delenv("TDTOBS_PYTEST_COUNTS", raising=False)
    monkeypatch.setattr(
        tests_batches.proc, "run", lambda *args, **kwargs: types.SimpleNamespace(code=0)
    )
    assert tests_batches._run_batches([[name]], ["-n", "2"], None) == 0
    assert "estimated 30 s of 600 s" in capsys.readouterr().err
