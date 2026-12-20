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
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.bin.tdt_test_visibility import (  # noqa: E402  # pyrefly: ignore[missing-import]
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
    ledger = land_obligations.load()
    assert ledger is not None
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, _precheck_exits(), corpus_on_tree=False)
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    return root


def _precheck_exits() -> dict[str, int]:
    return {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }


def _obligations_block(root: Path) -> dict[str, object]:
    ledger = land_obligations.load()
    assert ledger is not None
    precheck = land_obligations.receipt_block(
        land_obligations.evaluate(ledger, _precheck_exits(), corpus_on_tree=False)
    )
    land_rows.write_precheck(root, precheck)
    statuses = land_obligations.evaluate(
        ledger, {"lander:land-suite": 0, **_precheck_exits()}, corpus_on_tree=False
    )
    block = land_obligations.receipt_block(statuses)
    block["precheck_sha256"] = land_rows.precheck_anchor(root)
    return block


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
                "scope": list(land_check.SUITE_PATHS),
                "passed": 2,
                "failed": 0,
                "corpus_skipped": 0,
                "obligations": _obligations_block(root),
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
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "corpus_skipped": 0,
        "obligations": _obligations_block(root),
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


def test_run_checks_sequences_the_nine_steps_in_order_and_aggregates_the_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []
    red = {"sizes": 1}

    def fake(argv, *, cwd=None, env=None, timeout=None):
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
        if "tip_stamps.py" in joined:
            name = "wall-signal"
        elif "verify_changed.py" in joined:
            name = "owner-tests"
        elif "test_static_argv_parity.py" in joined:
            name = "parity trio"
        elif "check_sizes.py" in joined:
            name = "sizes"
        elif "static_delta.py" in joined:
            name = "static delta"
        elif "check_comments.py" in joined:
            name = "comments"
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
        "wall-signal",
        "owner-tests",
        "parity trio",
        "sizes",
        "static delta",
        "comments",
        "pins",
        "tip-audit",
    ]
    out = capsys.readouterr().out
    assert f"red — 1 of 9 step(s) red against {sha}" in out
    assert "land-check: corpus-quality" in out
    assert "NOT MEASURED — private corpus is not in this tree" in out

    calls.clear()
    red.clear()
    assert land_check.run_checks(sha, root=root, run=fake) == 0
    assert calls == [
        "wall-signal",
        "owner-tests",
        "parity trio",
        "sizes",
        "static delta",
        "comments",
        "pins",
        "tip-audit",
    ]
    green_out = capsys.readouterr().out
    assert f"green — 9 of 9 step(s) green against {sha}" in green_out


def test_wall_signal_stage_reds_land_check_and_runs_before_owner_tests(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Followup 2: a stale stamp at HEAD reds land-check's new wall-signal stage, first.

    `land_check.py` calls `verify_changed.py` directly, so the Makefile recipe's signal line does
    not run inside the floor; this stage is that check before the expensive owner-tests step, and
    its red one-line detail names the stale wall.
    """
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        joined = " ".join(argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if "tip_stamps.py" in joined:
            calls.append("wall-signal")
            assert "--signal" in argv, argv
            return Ran(
                1,
                "wall-signal: RED at abc123456 — 1 wall(s) need a fresh certificate\n"
                "wall-signal: sabotage: HEAD's stamp is stale — 1 of 40 input(s) have changed "
                "since (scripts/tip_stamps.py); run `uv run python scripts/rederive.py` "
                "(`make walls-refresh`), then commit scripts/tip_stamps.json\n",
                "",
                argv,
            )
        calls.append("other")
        return Ran(0, "ok\n", "", argv)

    assert land_check.run_checks(sha, root=root, run=fake) == 1
    out = capsys.readouterr().out
    assert calls[0] == "wall-signal", f"the cheap signal runs before owner-tests: {calls}"
    assert "land-check: wall-signal" in out and "exit 1" in out, out
    assert "sabotage" in out, out
    assert f"red — 1 of 9 step(s) red against {sha}" in out, out


def test_comments_stage_is_the_whole_tree_pin_gate(tmp_path: Path) -> None:
    """The comments stage runs `scripts/check_comments.py` with no flag: the pins, not a lane's diff.

    Reverting the stage reds the order test above; switching it to `--changed`/`--area` (which
    would pass a lane that left the tree over a pin) reds this one.
    """
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, env=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] == "git":
            if argv[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", argv)
            if argv[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", argv)
            if argv[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", argv)
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if "check_comments.py" in " ".join(argv):
            seen.append(argv)
        return Ran(0, "ok\n", "", argv)

    assert land_check.run_checks(sha, root=root, run=fake) == 0
    assert [one[1:] for one in seen] == [("scripts/check_comments.py",)], seen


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
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id: [])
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
    assert tuple(pytest_argv[3 : 3 + len(land_check.SUITE_PATHS)]) == land_check.SUITE_PATHS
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
    assert receipt["corpus_skipped"] == 0
    assert receipt["digest"] == land_check.tree_digest(root)
    assert receipt["sha"] == land_check.head_sha(root)
    assert receipt["run"] == "run-1"
    assert receipt["workers"] == "auto"
    assert receipt["scope"] == list(land_check.SUITE_PATHS)
    assert set(receipt) == {
        "digest",
        "sha",
        "scope",
        "passed",
        "failed",
        "skipped",
        "xfail",
        "corpus_skipped",
        "tests",
        "seconds",
        "workers",
        "run",
        "obligations",
        "hermeticity",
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
    for area, name in (("backend", "test_backend_ok"), ("harness", "test_harness_ok")):
        (root / area / "tests").mkdir(parents=True)
        (root / area / "tests" / f"{name}.py").write_text(
            f"def {name}():\n    assert True\n", encoding="utf-8"
        )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "suite")
    ledger = land_obligations.load()
    assert ledger is not None
    land_rows.write_precheck(
        root,
        land_obligations.receipt_block(
            land_obligations.evaluate(ledger, _precheck_exits(), corpus_on_tree=False)
        ),
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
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
    assert runs == [("land-suite", 0, "green", 4, 0, 1, 1)], runs
    assert len(results) == 6, results
    assert sorted(nodeid for nodeid, _outcome in results) == [
        "backend/tests/test_backend_ok.py::test_backend_ok",
        "harness/tests/test_harness_ok.py::test_harness_ok",
        "scripts/tests/test_ok.py::test_ok",
        "scripts/tests/test_ok.py::test_ok_two",
        "scripts/tests/test_ok.py::test_skipped",
        "scripts/tests/test_ok.py::test_xfailed",
    ]
    assert snapshots == [(land_check.head_sha(root), False)], snapshots
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (4, 0, 1)
    assert (receipt["xfail"], receipt["tests"]) == (1, 6)
    assert receipt["scope"] == list(land_check.SUITE_PATHS)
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


def test_pins_refuses_a_dirty_tree_and_reds_naming_a_rewritten_stale_pin(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "pin.json").write_text("{}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "pin")
    (root / "dirty.txt").write_text("x\n", encoding="utf-8")
    code, why = land_check.pins(root)
    assert code == 1 and "dirty" in why, why

    (root / "dirty.txt").unlink()

    def fake(argv, *, cwd=None, env=None, timeout=None):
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


def test_the_owner_tests_summary_names_the_skip_refusal_not_a_green_line(
    tmp_path: Path,
) -> None:
    """Rot #9 in land-check's summary: a verify-changed exit 2 NOT MEASURED is the line shown."""
    output = (
        "tests: 10 passed, 0 failed, 0 error, 0 deselected, 19 skipped · 5 s · peak 240 MB"
        " · exit 0\n"
        "verify-changed: NOT MEASURED (skips) · 10 passed, 0 failed, 19 skipped · static 0.0 s\n"
        "verify-changed: exit 2 — NOT MEASURED: skipped tests name a missing required environment:"
        ' backend/tests/test_edition_api.py — "no TEST_DATABASE_URL (set it to a disposable'
        ' Postgres)" — set TEST_DATABASE_URL\n'
    )

    def refused(argv, *, cwd=None, env=None, timeout=None):
        return Ran(2, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, refused)
    assert ran.code == 2
    assert detail.startswith("verify-changed: exit 2 — NOT MEASURED"), detail
    assert "missing required environment" in detail, detail


def _observed_skip_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    rows: list[tuple[str, str, str]],
    passed: int,
):
    """A temp repo and lake holding one green truth run with the given skipped rows."""
    root = _repo(tmp_path)
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis" / "runs"))
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    writer = lake.connect()
    writer.execute(
        "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
        " VALUES ('run-skip', 'land-suite', 0, 'green', ?, 0, ?, 0)",
        [passed, len(rows)],
    )
    writer.execute(
        "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('run-skip', ?, false)",
        [land_check.head_sha(root)],
    )
    for index, (file_name, reason, reason_code) in enumerate(rows):
        writer.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome, reason_code, skip_reason)"
            " VALUES ('run-skip', ?, ?, 'skipped', ?, ?)",
            [f"{file_name}::test_{index}", file_name, reason_code, reason],
        )
    writer.close()
    return root


def test_land_suite_refuses_an_observed_skip_that_names_a_missing_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same false-green shape at the land floor: 19 DB tests skipped is not a green receipt."""
    rows = [
        (
            "backend/tests/test_edition_api.py",
            "no TEST_DATABASE_URL (set it to a disposable Postgres)",
            "env",
        )
    ] * 19
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "TEST_DATABASE_URL" in out, out
    assert "test_edition_api" in out, out
    assert not (root / land_check.RECEIPT).exists()


def test_land_suite_counts_and_prints_corpus_guarded_skips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The receipt names how many skipped tests were corpus guards, and the run prints it."""
    rows = [
        (
            "backend/tests/test_curated_form.py",
            "the private corpus is not here",
            "private",
        ),
        ("backend/tests/test_other.py", "the reel is not here", "private"),
    ]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 2
    assert receipt["corpus_skipped"] == 1
    out = capsys.readouterr().out
    assert (
        "land-suite: 1 corpus-guarded test(s) skipped (private corpus absent)"
        " — curation table not measured here"
    ) in out


def test_land_rows_owns_one_skipped_row_reader_for_corpus_reasons_and_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        ("backend/tests/test_curated_form.py", "the private corpus is not here", "private"),
        ("backend/tests/test_curated_x.py", "the private corpus is absent", "private"),
        ("backend/tests/test_other.py", "the reel is not here", "private"),
    ]
    _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_rows.corpus_skipped("run-skip") == 2
    assert sorted(land_rows.skipped_reasons("run-skip")) == sorted(one[1] for one in rows)


def test_land_suite_refuses_corpus_skips_when_the_private_corpus_is_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [("backend/tests/test_curated_form.py", "the private corpus is not here", "private")]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    (root / land_check.CORPUS_DIR).mkdir(parents=True)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "corpus" in out and "present" in out, out
    assert "make land-corpus" in out, out
    assert not (root / land_check.RECEIPT).exists()


def test_land_suite_keeps_a_private_material_skip_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [("backend/tests/test_x.py", "the private corpus is absent", "private")]
    root = _observed_skip_repo(tmp_path, monkeypatch, rows=rows, passed=1)
    assert land_check.run_suite(root=root, run=_fake_observed(0, "run-skip"), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 1
