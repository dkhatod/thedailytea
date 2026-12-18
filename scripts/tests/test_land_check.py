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


def _fake_pytest(code: int, junit: bool = True):
    def fake(argv, *, cwd=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        if junit and code == 0:
            target = Path(cwd or ".") / land_check.JUNIT
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                '<testsuite tests="3" failures="0" errors="0" skipped="1"></testsuite>\n',
                encoding="utf-8",
            )
        return Ran(
            code, "1 passed\n" if code == 0 else "1 failed\n", "", tuple(str(a) for a in argv)
        )

    return fake


def test_suite_mode_writes_a_green_receipt_and_a_red_suite_writes_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    seen: list[tuple[str, ...]] = []

    def fake(argv, *, cwd=None, timeout=None):
        argv = tuple(str(a) for a in argv)
        if argv[0] != "git":
            seen.append(argv)
        return _fake_pytest(0)(argv, cwd=cwd, timeout=timeout)

    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    assert land_check.run_suite(root=root, run=fake, python="py") == 0
    argv = seen[-1]
    assert argv[:3] == ("py", "-m", "pytest")
    assert argv[argv.index("-n") + 1] == "auto"
    assert argv[argv.index("--dist") + 1] == "loadfile"
    assert argv[argv.index("-p") + 1] == "no:randomly"
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert (receipt["passed"], receipt["failed"], receipt["skipped"]) == (2, 0, 1)
    assert receipt["digest"] == land_check.tree_digest(root)
    assert receipt["sha"] == land_check.head_sha(root)
    assert receipt["junit"] == land_check.JUNIT
    assert receipt["workers"] == "auto"
    assert set(receipt) == {
        "digest",
        "sha",
        "passed",
        "failed",
        "skipped",
        "seconds",
        "workers",
        "junit",
        "when",
    }

    capped = _repo(tmp_path / "cap")
    monkeypatch.setenv(land_check.WORKERS_ENV, "3")
    assert land_check.run_suite(root=capped, run=fake, python="py") == 0
    assert seen[-1][seen[-1].index("-n") + 1] == "3"
    assert json.loads((capped / land_check.RECEIPT).read_text())["workers"] == "3"

    refused = _repo(tmp_path / "refused")
    monkeypatch.setenv(land_check.WORKERS_ENV, "two")
    calls = len(seen)
    assert land_check.run_suite(root=refused, run=fake, python="py") == 2
    assert len(seen) == calls, "a bad worker knob must refuse before pytest starts"
    assert not (refused / land_check.RECEIPT).exists()

    red_root = _repo(tmp_path / "red")
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    assert land_check.run_suite(root=red_root, run=_fake_pytest(1, junit=False), python="py") == 1
    assert not (red_root / land_check.RECEIPT).exists(), "a failing suite must write no receipt"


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

    def red_out(argv, *, cwd=None, timeout=None):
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

    def red_junit(argv, *, cwd=None, timeout=None):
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

    def refused(argv, *, cwd=None, timeout=None):
        return Ran(2, output, "", tuple(str(a) for a in argv))

    ran, detail = land_check._step("owner-tests", ("py", "x"), tmp_path, refused)
    assert ran.code == 2
    assert detail.startswith("verify-changed: exit 2 — NOT MEASURED"), detail
    assert "missing required environment" in detail, detail


def _fake_pytest_junit(body: str):
    def fake(argv, *, cwd=None, timeout=None):
        if argv[0] == "git":
            return proc.run(argv, cwd=cwd, timeout=timeout)
        target = Path(cwd or ".") / land_check.JUNIT
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        return Ran(0, "1 passed\n", "", tuple(str(a) for a in argv))

    return fake


def test_land_suite_refuses_a_junit_skip_that_names_a_missing_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same false-green shape at the land floor: 19 DB tests skipped is not a green receipt."""
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    body = (
        '<testsuite tests="20" failures="0" errors="0" skipped="19">'
        '<testcase classname="backend.tests.test_edition_api"'
        ' file="backend/tests/test_edition_api.py" name="test_a">'
        '<skipped type="pytest.skip" message="no TEST_DATABASE_URL (set it to a disposable'
        ' Postgres)">skipped</skipped></testcase></testsuite>\n'
    )
    root = _repo(tmp_path)
    assert land_check.run_suite(root=root, run=_fake_pytest_junit(body), python="py") == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "TEST_DATABASE_URL" in out, out
    assert "test_edition_api" in out, out
    assert not (root / land_check.RECEIPT).exists()


def test_land_suite_keeps_a_private_material_skip_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(land_check.WORKERS_ENV, raising=False)
    body = (
        '<testsuite tests="2" failures="0" errors="0" skipped="1">'
        '<testcase classname="backend.tests.test_x" name="test_a">'
        '<skipped type="pytest.skip" message="the private corpus is absent">skipped</skipped>'
        "</testcase></testsuite>\n"
    )
    root = _repo(tmp_path)
    assert land_check.run_suite(root=root, run=_fake_pytest_junit(body), python="py") == 0
    receipt = json.loads((root / land_check.RECEIPT).read_text(encoding="utf-8"))
    assert receipt["skipped"] == 1
