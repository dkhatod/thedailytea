"""The landing floor bites: the receipt digest is stable, the suite check reds, land-check refuses.

Every test states the red on the same input the green uses: the digest before/after committing the
receipt, the missing/stale receipt versus the matching one, the dirty-tree refusal, and the stale
pin that `rederive` rewrites.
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
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.bin.tdt_test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
    impact_numbers,
    lake,
)
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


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
    return root


def test_digest_excludes_the_receipt_so_committing_only_it_keeps_the_digest(tmp_path: Path) -> None:
    """The keystone: digest over `git ls-files -s` minus the receipt is identical before/after."""
    root = _repo(tmp_path)
    before = land_check.tree_digest(root)
    receipt = root / land_check.RECEIPT
    receipt.write_text('{"digest": "x"}\n', encoding="utf-8")
    assert land_check.tree_digest(root) == before, "an untracked receipt moved the digest"
    _git(root, "add", land_check.RECEIPT)
    _git(root, "commit", "-qm", "receipt only")
    assert land_check.tree_digest(root) == before, "committing only the receipt moved the digest"
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "a.py")
    assert land_check.tree_digest(root) != before, "a content change must move the digest"


def test_suite_check_reds_without_a_receipt_naming_make_land_suite(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "make land-suite" in audit.findings[0].why


def test_suite_check_reds_on_a_receipt_from_another_tree_then_greens_when_it_matches(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    receipt.write_text(json.dumps({"digest": "0" * 64, "sha": "abc123456789"}), encoding="utf-8")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED]
    assert "make land-suite" in audit.findings[0].why
    assert "abc123456789"[:12] in audit.findings[0].why
    receipt.write_text(
        json.dumps(
            {
                "digest": land_check.tree_digest(root),
                "sha": "abc123456789",
                "passed": 2,
                "failed": 0,
            }
        ),
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "receipt only")
    fresh = tip_audit.Audit()
    land_check.suite_green(fresh, root)
    assert [one.state for one in fresh.findings] == [tip_audit.OK]


def test_suite_check_reds_on_a_dirty_tree_and_on_a_receipt_with_a_failed_count(
    tmp_path: Path,
) -> None:
    """The index digest cannot see an unstaged edit, so `dirty` catches it; the digest catches a
    clean tree whose committed content moved; the receipt's own counts catch a hand-edited
    `failed`."""
    root = _repo(tmp_path)
    receipt = root / land_check.RECEIPT
    good = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "passed": 2,
        "failed": 0,
    }
    receipt.write_text(json.dumps(good), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "good receipt")

    # An unstaged edit leaves `git ls-files -s` (the index) unchanged: the digest still matches,
    # so only `dirty(root)` can red this tree.
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    assert land_check.tree_digest(root) == good["digest"], "unstaged edit must not move the digest"
    dirty_audit = tip_audit.Audit()
    land_check.suite_green(dirty_audit, root)
    assert [one.state for one in dirty_audit.findings] == [tip_audit.RED]
    assert (
        "dirty" in dirty_audit.findings[0].why and "make land-suite" in dirty_audit.findings[0].why
    )

    # Restored tree, same digest, but the receipt admits a failure: counts must red it.
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    failed_audit = tip_audit.Audit()
    land_check.suite_green(failed_audit, root)
    assert [one.state for one in failed_audit.findings] == [tip_audit.OK]
    for bad in ({"passed": 2, "failed": 1}, {"passed": 0, "failed": 0}):
        receipt.write_text(json.dumps({**good, **bad}), encoding="utf-8")
        _git(root, "commit", "-qam", "non-green counts")
        counts_audit = tip_audit.Audit()
        land_check.suite_green(counts_audit, root)
        assert [one.state for one in counts_audit.findings] == [tip_audit.RED]
        assert "not green" in counts_audit.findings[0].why
        assert "make land-suite" in counts_audit.findings[0].why

    # A clean tree whose committed content moved is caught by the digest instead.
    receipt.write_text(json.dumps(good), encoding="utf-8")
    _git(root, "commit", "-qam", "good receipt again")
    (root / "a.py").write_text("VALUE = 3\n", encoding="utf-8")
    _git(root, "commit", "-qam", "move")
    moved_audit = tip_audit.Audit()
    land_check.suite_green(moved_audit, root)
    assert [one.state for one in moved_audit.findings] == [tip_audit.RED]
    assert "stale" in moved_audit.findings[0].why


def test_run_checks_sequences_the_six_verbs_in_order_and_aggregates_the_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []
    red = {"sizes": 1}

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        joined = " ".join(argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if "verify_changed.py" in joined:
            name = "owner-tests"
        elif "test_static_argv_parity.py" in joined:
            name = "parity trio"
        elif "check_sizes.py" in joined:
            name = "sizes"
        elif "static_delta.py" in joined:
            name = "static delta"
        elif "rederive.py" in joined:
            name = "pins"
        elif argv[0] == "make" and "tip-audit" in argv:
            name = "tip-audit"
        else:  # pragma: no cover - a step this test did not expect
            raise AssertionError(argv)
        calls.append(name)
        return Ran(red.get(name, 0), "ok\n", "", argv)

    assert land_check.run_checks(sha, root=root, run=fake) == 1
    assert calls == [
        "owner-tests",
        "parity trio",
        "sizes",
        "static delta",
        "pins",
        "tip-audit",
    ]
    out = capsys.readouterr().out
    assert f"red — 1 of 6 step(s) red against {sha}" in out

    calls.clear()
    red.clear()
    assert land_check.run_checks(sha, root=root, run=fake) == 0
    assert calls == [
        "owner-tests",
        "parity trio",
        "sizes",
        "static delta",
        "pins",
        "tip-audit",
    ]
    assert f"green — 6 of 6 step(s) green against {sha}" in capsys.readouterr().out


def test_suite_mode_refuses_a_dirty_tree_with_exit_2_and_writes_no_receipt(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    assert land_check.run_suite(root=root) == 2
    assert not (root / land_check.RECEIPT).exists()


def _lake(path: Path):
    """Read-only connection to a temp lake the test built (duckdb is a project dependency)."""
    import duckdb

    return duckdb.connect(str(path), read_only=True)


def _fake_observed(code: int, run_id: str = "run-1"):
    """A fake `observe run land-suite`: writes its run id to the caller's file, returns pytest's."""

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        assert env is not None, "the observer run is handed the caller's run-id sink"
        Path(env[land_check.RUN_ID_OUT_ENV]).write_text(
            json.dumps({"schema": 1, "run": run_id}), encoding="utf-8"
        )
        return Ran(code, "1 passed\n" if code == 0 else "1 failed\n", "", argv)

    return fake


_GREEN_ROW = {
    "stage": "land-suite",
    "exit_code": 0,
    "verdict": "green",
    "passed": 2,
    "failed": 0,
    "skipped": 1,
    "xfail": 1,
}


def test_suite_mode_observes_the_truth_run_and_takes_its_counts_from_the_run_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    seen: list[tuple[tuple[str, ...], dict[str, str]]] = []
    asked: list[str | None] = []
    observed = _fake_observed(0)

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] != "git":
            seen.append((argv, dict(env or {})))
        return observed(argv, cwd=cwd, env=env, timeout=timeout)

    def fake_row(run_id):
        asked.append(run_id)
        return {**_GREEN_ROW, "sha": snapshot["sha"], "dirty": False}

    snapshot = {"sha": land_check.head_sha(root)}
    monkeypatch.setattr(land_check, "run_row", fake_row)
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    assert land_check.run_suite(root=root, run=fake, python="py") == 0
    argv, env = seen[-1]
    assert argv[:5] == (
        "py",
        str(land_check.OBSERVE),
        "run",
        "land-suite",
        "--",
    )
    pytest_argv = argv[5:]
    assert pytest_argv[:3] == ("py", "-m", "pytest")
    assert pytest_argv[pytest_argv.index("-n") + 1] == "auto"
    assert pytest_argv[pytest_argv.index("--dist") + 1] == "loadfile"
    assert pytest_argv[pytest_argv.index("-p") + 1] == "no:randomly"
    assert not any("--junitxml" in one for one in pytest_argv), (
        "the observer refuses a caller's --junitxml: the counts come from the run row"
    )
    assert land_check.RUN_ID_OUT_ENV in env, "the caller needs the run's own id"
    assert asked == ["run-1"], "the receipt's counts are that run row's, never a parsed log"
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (2, 0, 1)
    assert (receipt["xfail"], receipt["tests"]) == (1, 4)
    assert receipt["digest"] == land_check.tree_digest(root)
    assert receipt["sha"] == land_check.head_sha(root)
    assert receipt["run"] == "run-1"
    assert receipt["workers"] == "auto"
    assert set(receipt) == {
        "digest",
        "sha",
        "passed",
        "failed",
        "skipped",
        "xfail",
        "tests",
        "seconds",
        "workers",
        "run",
        "when",
    }

    capped = _repo(tmp_path / "cap")
    snapshot["sha"] = land_check.head_sha(capped)
    monkeypatch.setenv(land_check.WORKERS_ENV, "3")
    assert land_check.run_suite(root=capped, run=fake, python="py") == 0
    assert seen[-1][0][seen[-1][0].index("-n") + 1] == "3"
    assert json.loads((capped / land_check.RECEIPT).read_text())["workers"] == "3"

    refused = _repo(tmp_path / "refused")
    monkeypatch.setenv(land_check.WORKERS_ENV, "two")
    calls = len(seen)
    assert land_check.run_suite(root=refused, run=fake, python="py") == 2
    assert len(seen) == calls, "a bad worker knob must refuse before pytest starts"
    assert not (refused / land_check.RECEIPT).exists()

    red_root = _repo(tmp_path / "red")
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    assert land_check.run_suite(root=red_root, run=_fake_observed(1), python="py") == 1
    assert not (red_root / land_check.RECEIPT).exists(), "a failing suite must write no receipt"

    # Exit 0 from pytest is not enough: the run row is the truth, and a row that is missing,
    # not `land-suite`, not green, or whose git snapshot is not this clean tree refuses the
    # receipt instead of certifying it.
    for index in range(5):
        bad_root = _repo(tmp_path / f"bad-{index}")
        head = land_check.head_sha(bad_root)
        rows: list[dict[str, object] | None] = [
            None,
            {**_GREEN_ROW, "stage": "verify"},
            {**_GREEN_ROW, "failed": 1},
            {**_GREEN_ROW, "sha": "f" * 40, "dirty": False},
            {**_GREEN_ROW, "sha": head, "dirty": True},
        ]
        monkeypatch.setattr(land_check, "run_row", lambda _run_id, row=rows[index]: row)
        assert land_check.run_suite(root=bad_root, run=_fake_observed(0), python="py") == 2
        assert not (bad_root / land_check.RECEIPT).exists()


def test_the_observed_suite_lands_a_truth_run_and_keeps_the_receipt_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real observer, real temp lake: one `runs` row, its `test_results`, one git snapshot at the
    tree's sha, and a receipt whose digest survives committing only the receipt. The receipt
    keeps xfail apart from skipped and records their sum (`tests`), matching the run row."""
    root = _repo(tmp_path)
    (root / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "tests" / "test_ok.py").write_text(
        "import pytest\n\n"
        "def test_ok():\n    assert True\n\n"
        "def test_ok_two():\n    assert True\n\n"
        "@pytest.mark.skip(reason='probe')\n"
        "def test_skipped():\n    assert False\n\n"
        "@pytest.mark.xfail(reason='probe')\n"
        "def test_xfailed():\n    assert False\n",
        encoding="utf-8",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "suite")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)

    assert land_check.run_suite(root=root) == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    conn = _lake(tmp_path / "vis" / "visibility.duckdb")
    try:
        runs = conn.execute(
            "SELECT stage, exit_code, verdict, passed, failed, skipped, xfail"
            " FROM runs WHERE run_id = ?",
            [receipt["run"]],
        ).fetchall()
        results = conn.execute(
            "SELECT nodeid, outcome FROM test_results WHERE run_id = ?", [receipt["run"]]
        ).fetchall()
        snapshots = conn.execute(
            "SELECT sha, dirty FROM git_snapshots WHERE run_id = ?", [receipt["run"]]
        ).fetchall()
    finally:
        conn.close()
    assert runs == [("land-suite", 0, "green", 2, 0, 1, 1)], runs
    assert len(results) == 4, results
    assert sorted(nodeid for nodeid, _outcome in results) == [
        "scripts/tests/test_ok.py::test_ok",
        "scripts/tests/test_ok.py::test_ok_two",
        "scripts/tests/test_ok.py::test_skipped",
        "scripts/tests/test_ok.py::test_xfailed",
    ]
    assert snapshots == [(land_check.head_sha(root), False)], snapshots
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (2, 0, 1)
    assert (receipt["xfail"], receipt["tests"]) == (1, 4)
    before = land_check.tree_digest(root)
    assert receipt["digest"] == before
    _git(root, "add", land_check.RECEIPT)
    _git(root, "commit", "-qm", "receipt only")
    assert land_check.tree_digest(root) == before, "committing only the receipt keeps the digest"
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.OK]


def test_a_null_count_in_the_truth_run_row_reads_as_zero_never_as_a_dropped_term(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`runs.skipped`/`xfail` are nullable: a NULL in the truth run's row reads as 0 (the same
    fail-soft rule `xfail` already had), so the receipt writes an integer and its `tests` sum
    still counts all four terms — never `skipped: null` beside a sum that silently drops it."""
    root = _repo(tmp_path)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES ('run-null', 'land-suite', 0, 'green', 2, 0, NULL, NULL)"
    )
    writer.execute(
        "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('run-null', ?, false)",
        [land_check.head_sha(root)],
    )
    writer.close()
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-null"), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (2, 0, 0)
    assert receipt["tests"] == sum(
        receipt[key] for key in ("passed", "failed", "skipped", "xfail")
    ), receipt


def test_the_landing_records_its_shadow_selection_at_the_head_sha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`BASE=<tip>` records one `selection_runs` row at the tree's head sha before the suite:
    `escape_report` can then join the truth run to a selection with no federation."""
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "head")
    head = land_check.head_sha(root)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))

    code, detail = land_check.record_selection(base, root)
    assert code == 0, detail
    assert head[:12] in detail and "mode=" in detail, detail
    conn = _lake(tmp_path / "vis" / "visibility.duckdb")
    try:
        rows = conn.execute("SELECT pr, head_sha, mode FROM selection_runs").fetchall()
    finally:
        conn.close()
    assert len(rows) == 1, rows
    pr, head_sha, mode = rows[0]
    assert pr == head and head_sha == head
    assert mode in ("coverage", "fallback", "all"), mode
    capsys.readouterr()


def _landing_repo(tmp: Path, tests_source: str) -> tuple[Path, str]:
    """A temp repo whose base commit holds `tests_source`; HEAD changes `a.py` only."""
    root = tmp / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
    (root / "scripts" / "tests").mkdir(parents=True)
    (root / "scripts" / "tests" / "test_probe.py").write_text(tests_source, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "head")
    return root, base


@pytest.mark.parametrize(
    ("tests_source", "expected_code", "judged", "pairs", "escaped"),
    [
        ("def test_ok():\n    assert True\n", 0, 1, 0, 0),
        ("def test_blind():\n    assert False\n", 1, 1, 1, 1),
    ],
)
def test_run_suite_with_base_records_the_selection_and_escape_report_scores_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tests_source: str,
    expected_code: int,
    judged: int,
    pairs: int,
    escaped: int,
) -> None:
    """End to end through the real observer: `run_suite(root, base=base)` records one
    `selection_runs` row at the head sha and prints the selection line; `escape_report` then
    joins the landing's truth run to that selection — a green truth run judges zero pairs, a
    red truth run whose failing test the selection missed scores one escaped pair."""
    root, base = _landing_repo(tmp_path, tests_source)
    head = land_check.head_sha(root)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)

    assert land_check.run_suite(root=root, base=base) == expected_code
    out = capsys.readouterr().out
    assert "land-suite: selection · exit 0 · recorded mode=" in out, out
    assert f"nodeid(s) at {head[:12]}" in out, out
    if expected_code == 0:
        assert (root / land_check.RECEIPT).is_file()
    else:
        assert not (root / land_check.RECEIPT).exists()

    conn = _lake(tmp_path / "vis" / "visibility.duckdb")
    try:
        selections = conn.execute("SELECT pr, head_sha FROM selection_runs").fetchall()
        report = impact_numbers.escape_report(conn)
    finally:
        conn.close()
    assert selections == [(head, head)], selections
    assert (report["selections"], report["judged"], report["pairs"], report["escaped"]) == (
        1,
        judged,
        pairs,
        escaped,
    ), report


def test_a_red_step_prints_the_failing_nodeids_the_one_line_summary_hid(
    tmp_path: Path,
) -> None:
    """CI showed `exit 1` and one line; pytest's `FAILED ...` summary was captured and lost."""

    def red(argv, *, cwd=None, timeout=None):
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


def test_missing_or_non_sha_base_is_exit_2_not_measured(capsys: pytest.CaptureFixture[str]) -> None:
    assert land_check.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out
    assert land_check.main(["--base", "origin/main"]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_pins_refuses_a_dirty_tree_and_reds_naming_a_rewritten_stale_pin(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "pin.json").write_text("{}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "pin")
    (root / "dirty.txt").write_text("x\n", encoding="utf-8")
    code, why = land_check.pins(root)
    assert code == 1 and "dirty" in why, why

    (root / "dirty.txt").unlink()

    def fake(argv, *, cwd=None, timeout=None):
        if argv[0] == "git":
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "scripts/reachable_pins.json\n", "", tuple(argv))
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(
            0, "rederive: done — every pin matches this tree\n", "", tuple(str(a) for a in argv)
        )

    code, why = land_check.pins(root, run=fake)
    assert code == 1, why
    assert "scripts/reachable_pins.json" in why and "commit the re-derivation" in why


def _verdict(root: Path, stem: str, **changes: object) -> Path:
    """A verdict file under the reviews dir the floor reads: base shape plus overrides."""
    path = root / land_check.REVIEWS / f"{stem}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {
        "lane": f"lane/{stem}",
        "sha": "abc123456",
        "verdict": "trustworthy",
        "blockers": [],
        "followups": [],
        "could_not_check": [],
    }
    data.update(changes)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_review_gate_owes_no_verdict_for_a_docs_only_diff(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "README.md").write_text("docs\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "docs only")
    assert land_check.review_gate(base, "lane/x", root) == (
        0,
        "no code path in the diff — no verdict owed",
    )


def test_review_gate_refuses_a_code_diff_until_a_landable_verdict_exists(tmp_path: Path) -> None:
    """Absent is 2 NOT MEASURED, a blocker or a non-landable verdict is 1, a landable one is 0."""
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "code")
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 2 and "NOT MEASURED" in why and "example.json" in why, why

    blocker = {"claim": "a claim", "command": "pytest -q", "exit": 1}
    _verdict(
        root,
        "example",
        verdict="trustworthy with the stated gap",
        blockers=[blocker],
        could_not_check=["the gap"],
    )
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 1 and "BLOCKED" in why, why

    _verdict(root, "example", verdict="not yet worth reading")
    code, why = land_check.review_gate(base, "lane/example", root)
    assert code == 1 and "NOT LANDABLE" in why, why

    _verdict(root, "example")
    code, why = land_check.review_gate(base, "example", root)
    assert code == 0 and why.startswith("OK: lane/example"), why


def test_review_gate_refuses_a_lane_name_that_escapes_the_reviews_dir(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    code, why = land_check.review_gate(base, "../outside", root)
    assert code == 2 and "not a lane name" in why, why


def test_a_workflow_change_is_code_and_owes_a_verdict(tmp_path: Path) -> None:
    """A workflow YAML is the gate, not a config file: changing it alters what CI checks, so it
    owes the same review verdict as a script. Contract files stay config."""
    assert land_check.is_code(".github/workflows/verify.yml")
    assert land_check.is_code(".github/workflows/nightly.yaml")
    for config in ("pyproject.toml", "harness/harness.toml", "openapi.json", "README.md"):
        assert not land_check.is_code(config), config
    root = _repo(tmp_path)
    base = land_check.head_sha(root)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "verify.yml").write_text("name: v\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "the gate moved")
    code, why = land_check.review_gate(base, "lane/workflow", root)
    assert code == 2 and "NOT MEASURED" in why and "workflow.json" in why, why


def test_run_checks_with_lane_prepends_the_review_stage_and_counts_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        return Ran(0, "ok\n", "", argv)

    def fake_review(*_args, **_kwargs) -> tuple[int, str]:
        calls.append("review")
        return 0, "OK: lane/x @ abc123456: trustworthy"

    monkeypatch.setattr(land_check, "review_gate", fake_review)
    assert land_check.run_checks(sha, root=root, run=fake, lane="lane/x") == 0
    assert calls == ["review"]
    out = capsys.readouterr().out
    assert "land-check: review" in out, out
    assert f"green — 6 of 6 step(s) green against {sha}" in out, out

    # A refused verdict answers before the six stages, so a blocked lane pays one git call.
    calls.clear()
    monkeypatch.setattr(land_check, "review_gate", lambda *a, **k: (1, "example.json: BLOCKED"))
    assert land_check.run_checks(sha, root=root, run=fake, lane="lane/x") == 1
    out = capsys.readouterr().out
    assert "review refused" in out and "did not run" in out, out
    assert calls == []


# --- one owner for the worker flags and the profile clamp -----------------------------------------
#
# The selected path (`tests_cmd.child`) and the full suite (`suite_argv`) both run pytest in
# parallel through these two functions: `worker_flags` is the one spelling of `-n <width> --dist
# loadfile -p no:randomly`, and `clamped_workers` resolves the width against the capacity profile
# (`2` laptop-shared, `4` laptop-solo, the knob as asked on `ci`, which names no width).


def test_worker_flags_is_the_one_spelling_of_the_parallel_flags() -> None:
    assert land_check.worker_flags("2") == ("-n", "2", "--dist", "loadfile", "-p", "no:randomly")


def test_the_clamp_picks_two_four_or_none_from_the_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    assert land_check.clamped_workers() == "2"
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert land_check.clamped_workers() == "4"
    # `ci` names no width: the knob stays as asked, so xdist's own one-per-core stands.
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    assert land_check.clamped_workers() == "auto"


def test_the_worker_knob_is_honoured_and_clamped_by_the_rung(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(land_check.WORKERS_ENV, "3")
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-shared")
    assert land_check.clamped_workers() == "2", "an explicit 3 on a 2-worker rung is clamped"
    monkeypatch.setenv("TDTOBS_PROFILE", "laptop-solo")
    assert land_check.clamped_workers() == "3"
    monkeypatch.setenv("TDTOBS_PROFILE", "ci")
    assert land_check.clamped_workers() == "3"
    monkeypatch.setenv(land_check.WORKERS_ENV, "two")
    with pytest.raises(land_check.SuiteConfigError, match=land_check.WORKERS_ENV):
        land_check.clamped_workers()


def test_the_owner_tests_summary_shows_the_counts_line_a_red_run_printed(
    tmp_path: Path,
) -> None:
    """`_summary` picked `selected 20 of 827` and then `cap 4000 MB guessed … 21 of 21`."""
    output = (
        "verify-changed: selected 20 of 827 test file(s); 807 not selected, none of them reached\n"
        "tests: 245 passed, 2 failed, 0 error, 0 deselected, 1 skipped · 76 s · peak 700 MB"
        " · exit 1\n"
        "   FAILED scripts.tests.test_x::test_y — assert False\n"
        "   cap 4000 MB guessed: no recorded peak for 21 of 21 file(s); make cost CMD=… prices it\n"
        "   lake: 1 receipt(s) folded in\n"
    )

    def red(argv, *, cwd=None, timeout=None):
        return Ran(1, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, red)
    assert ran.code == 1
    assert detail.startswith("tests: 245 passed, 2 failed"), detail
    assert "red: scripts.tests.test_x::test_y" in detail, detail
