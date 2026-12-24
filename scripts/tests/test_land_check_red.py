"""`land_check`'s red-run output: a failed step names the tests it failed on.

Split from `test_land_check.py` when the legacy-composer cutover's budget sweep found the file
over its 700-line ceiling.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    lake,
)


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    ledger = land_obligations.load()
    assert ledger is not None
    exits = {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, exits, corpus_on_tree=False)
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    return root


def test_a_red_step_prints_the_failing_nodeids_the_one_line_summary_hid(
    tmp_path: Path,
) -> None:
    """CI showed `exit 1` and one line; pytest's `FAILED ...` summary was captured and lost."""

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(
            1,
            "F\n\nFAILED scripts/tests/test_view.py::test_x - AssertionError: 412 == 413\n"
            "FAILED scripts/tests/test_view.py::test_y - boom\n1 failed, 2 passed in 1.0s\n",
            "",
            tuple(str(a) for a in argv),
        )

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert "red: scripts/tests/test_view.py::test_x" in detail, detail
    assert "red: scripts/tests/test_view.py::test_y" in detail, detail

    def green(argv, *, cwd=None, timeout=None):
        return Ran(0, "ok\n", "", tuple(str(a) for a in argv))

    _, green_detail = land_check._step("owner-tests", ("py", "x"), tmp_path, green)
    assert "red:" not in green_detail, green_detail


def test_a_red_step_prints_bounded_assertion_lines_beside_its_nodeids(tmp_path: Path) -> None:
    """The CI log named only nodeids; a red row now also carries the failing assertion text."""
    lines = "\n".join(f"E   AssertionError: case {index} != {index + 1}" for index in range(12))

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(
            1,
            f"{lines}\nFAILED backend/tests/test_http_telemetry.py::test_x - "
            "AssertionError: 41 != 15\n1 failed, 0 passed in 0.4s\n",
            "",
            tuple(str(a) for a in argv),
        )

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert "red: backend/tests/test_http_telemetry.py::test_x" in detail
    assert detail.count("assertion:") == land_rows.ASSERT_TAIL, detail
    assert "assertion: AssertionError: case 0 != 1" in detail, detail
    assert len([line for line in detail.splitlines() if len(line) > 220]) == 0, detail

    def long_line(argv, *, cwd=None, env=None, timeout=None):
        return Ran(1, "E   AssertionError: " + "x" * 400 + "\n", "", tuple(str(a) for a in argv))

    _, capped = land_check._step("owner-tests", ("py", "x"), tmp_path, long_line)
    assert f"assertion: AssertionError: {'x' * (land_rows.ASSERT_WIDTH - 17)}" in capped, capped


def test_a_red_suite_prints_its_failing_nodeids_from_the_output_or_the_junit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The land-suite red named no test: a failed run must show which ones in the CI log."""
    root = _repo(tmp_path / "out")

    def red_out(argv, *, cwd=None, env=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(
            1,
            "FAILED scripts/tests/test_view.py::test_x - 412 == 413\n1 failed in 1.0s\n",
            "",
            tuple(str(a) for a in argv),
        )

    assert land_check.run_suite(root=root, run=red_out, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts/tests/test_view.py::test_x" in said, said

    junit_root = _repo(tmp_path / "junit")

    def red_junit(argv, *, cwd=None, env=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        target = junit_root / land_check.JUNIT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            '<testsuites><testsuite tests="1" failures="1">'
            '<testcase classname="scripts.tests.test_escapes" name="test_y" time="0.1">'
            '<failure message="boom">trace</failure></testcase></testsuite></testsuites>\n',
            encoding="utf-8",
        )
        return Ran(1, "1 failed\n", "", tuple(str(a) for a in argv))

    assert land_check.run_suite(root=junit_root, run=red_junit, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts.tests.test_escapes::test_y" in said, said


def test_failed_nodeids_reads_failed_and_error_rows_from_the_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The observer captures pytest's FAILED lines: the lake rows own the red nodeids."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    conn = lake.connect()
    try:
        for run_id, nodeid, outcome in (
            ("run-1", "b/tests/test_b.py::test_b", "failed"),
            ("run-1", "a/tests/test_a.py::test_a", "error"),
            ("run-1", "c/tests/test_c.py::test_c", "passed"),
            ("run-1", "d/tests/test_d.py::test_d", "skipped"),
            ("run-2", "z/tests/test_z.py::test_z", "failed"),
        ):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, outcome) VALUES (?, ?, ?)",
                [run_id, nodeid, outcome],
            )
    finally:
        conn.close()
    assert land_rows.failed_nodeids("run-1") == [
        "a/tests/test_a.py::test_a",
        "b/tests/test_b.py::test_b",
    ]
    assert land_rows.failed_nodeids("run-1", limit=1) == ["a/tests/test_a.py::test_a"]
    assert land_rows.failed_nodeids("missing-run") == []
    assert land_rows.failed_nodeids(None) == []
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "empty" / "runs"))
    assert land_rows.failed_nodeids("run-1") == [], "no lake reads as no nodeids, never a crash"


def test_a_red_observed_suite_prints_the_lakes_nodeids_and_not_the_ingest_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CI printed the observer's ingest line as the summary and named no failing test."""
    root = _repo(tmp_path / "out")
    run_id = "20261218T000000-abcdefabcd"
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    conn = lake.connect()
    try:
        for nodeid in (
            "scripts/tests/test_red.py::test_one",
            "scripts/tests/test_red.py::test_two",
        ):
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, outcome) VALUES (?, ?, ?)",
                [run_id, nodeid, "failed"],
            )
    finally:
        conn.close()

    def red_observer(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None, "the observer run is handed the caller's run-id sink"
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(
            1,
            f"{run_id} failed 4200ms blobs: 0 recorded (clean tree)\n",
            "observer: 2 receipt(s) folded into the lake\n",
            argv,
        )

    assert land_check.run_suite(root=root, run=red_observer, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts/tests/test_red.py::test_one" in said, said
    assert "red: scripts/tests/test_red.py::test_two" in said, said
    assert "receipt(s) folded into the lake" not in said, said


def test_a_red_observed_suite_falls_back_to_the_observers_native_pytest_junit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """When the lake has no rows for the run, the observer's own junit still names the red."""
    root = _repo(tmp_path / "out")
    run_id = "20261218T000001-abcdefabcd"
    home = tmp_path / "vis" / "runs"
    monkeypatch.setenv("VISIBILITY_HOME", str(home))
    junit = home / run_id / "native" / "pytest.xml"
    junit.parent.mkdir(parents=True)
    junit.write_text(
        '<testsuites><testsuite tests="1" failures="1">'
        '<testcase classname="scripts.tests.test_red" name="test_lake_down" time="0.1">'
        '<failure message="boom">trace</failure></testcase></testsuite></testsuites>\n',
        encoding="utf-8",
    )

    def red_observer(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None, "the observer run is handed the caller's run-id sink"
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(
            1,
            f"{run_id} failed 4200ms blobs: 0 recorded (clean tree)\n",
            "observer: 2 receipt(s) folded into the lake\n",
            argv,
        )

    assert land_check.run_suite(root=root, run=red_observer, python="py") == 1
    said = capsys.readouterr().out
    assert "red: scripts.tests.test_red::test_lake_down" in said, said
    assert "receipt(s) folded into the lake" not in said, said


def test_a_green_observed_suite_still_writes_its_receipt_without_red_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The summary filter must not disturb the observed green receipt path."""
    root = _repo(tmp_path / "out")
    run_id = "20261218T000002-abcdefabcd"
    head = land_check.head_sha(root)

    def green_observer(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None, "the observer run is handed the caller's run-id sink"
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(
            0,
            f"{run_id} green 4200ms blobs: 0 recorded (clean tree)\n",
            "observer: 2 receipt(s) folded into the lake\n",
            argv,
        )

    row = {
        "stage": "land-suite",
        "exit_code": 0,
        "verdict": "green",
        "passed": 3,
        "failed": 0,
        "skipped": 0,
        "xfail": 0,
        "sha": head,
        "dirty": False,
    }
    monkeypatch.setattr(land_check, "run_row", lambda _run_id: row)
    monkeypatch.setattr(land_check, "skip_refusal", lambda _run_id: "")
    monkeypatch.setattr(land_rows, "skipped_rows", lambda _run_id, strict=True: [])
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    assert land_check.run_suite(root=root, run=green_observer, python="py") == 0
    said = capsys.readouterr().out
    assert "red:" not in said, said
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert (receipt["passed"], receipt["failed"]) == (3, 0)


def test_a_pr_run_owner_tests_step_surfaces_its_local_junit_nodeids_bounded(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "runs" / "20261223T000000-abcdefabcd"
    junit = run_dir / "native" / "pytest.xml"
    junit.parent.mkdir(parents=True)
    junit.write_text(
        '<testsuites><testsuite tests="2" failures="1">'
        '<testcase classname="scripts.tests.test_tip_audit"'
        ' name="test_the_flag_and_the_default_are_one_gate" time="0.1">'
        '<failure message="secret-body">trace secret</failure></testcase>'
        '<testcase classname="scripts.tests.test_other" name="test_pass" time="0.1"/>'
        "</testsuite></testsuites>\n",
        encoding="utf-8",
    )
    output = (
        "verify-changed: base 7e6fecb9d - resolved\n"
        "verdict=red stage=verify-fast run=20261223T000000-abcdefabcd"
        ' counts={"failed":1}\n'
        'failure={"file":"scripts/tests/test_tip_audit.py","line":350,'
        '"reason":{"code":"assertion","kind":"test"},"fingerprint":"abc"}\n'
        f"summary={run_dir}/summary.json\n"
        "verify-changed: whole suite red, exit 2 · 21 passed, 1 failed, 0 skipped"
        " · static 1.0 s + suite 20.0 s = 21.0 s · floor make verify-fast\n"
        "verify-changed: selected 8 of 236 test file(s); 228 not selected, none of them"
        " reached from the change by colocated e2e (7 in 1 route dir(s)) + vitest related"
        " (4 file(s) from vitest list --changed)\n"
    )

    def red(argv, *, cwd=None, env=None, timeout=None):
        return Ran(2, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 2
    first = detail.splitlines()[0]
    assert first.startswith("verify-changed: whole suite red"), detail
    assert len(first) <= 180, detail
    assert "red: scripts.tests.test_tip_audit::test_the_flag_and_the_default_are_one_gate" in (
        detail
    ), detail
    assert "secret-body" not in detail and "trace secret" not in detail, detail
    assert "selected 8 of 236" not in detail, detail


def test_red_nodeids_reads_referenced_junit_and_is_fail_soft_on_empty_or_malformed(
    tmp_path: Path,
) -> None:
    run_dir = tmp_path / "good"
    junit = run_dir / "native" / "pytest.xml"
    junit.parent.mkdir(parents=True)
    junit.write_text(
        '<testsuites><testsuite tests="2" failures="1" errors="1">'
        '<testcase classname="a.test_one" name="test_one">'
        '<failure message="boom">trace</failure></testcase>'
        '<testcase classname="b.test_two" name="test_two"><error/></testcase>'
        '<testcase classname="c.test_three" name="test_three"/>'
        "</testsuite></testsuites>\n",
        encoding="utf-8",
    )
    assert land_rows.red_nodeids(f"summary={run_dir}/summary.json\n") == [
        "a.test_one::test_one",
        "b.test_two::test_two",
    ]
    assert land_rows.red_nodeids(
        f"FAILED direct.test::test_direct\nsummary={run_dir}/summary.json\n", limit=2
    ) == ["direct.test::test_direct", "a.test_one::test_one"]
    bad_dir = tmp_path / "bad"
    (bad_dir / "native").mkdir(parents=True)
    (bad_dir / "native" / "pytest.xml").write_text("<broken", encoding="utf-8")
    assert land_rows.red_nodeids(f"summary={bad_dir}/summary.json\n") == []
    assert land_rows.red_nodeids(f"summary={tmp_path / 'missing'}/summary.json\n") == []
    assert land_rows.red_nodeids("green: 2 passed in 0.1s\n") == []
