"""The landing obligation ledger bites: green is impossible with a required UNKNOWN, orphans red.

Red-first on the same input each green uses: a ledger row whose invoker names no landing path is
UNKNOWN and blocking; a skipped required corpus obligation makes the receipt not green; a fake
orphan gate in the catalogue or in the CI workflows is named by the meta-gate; a receipt with no
obligations block or a blocking UNKNOWN is refused by `suite_green` and by `land_check`.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations as lo  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]


def _ledger() -> lo.Ledger:
    ledger = lo.load(ROOT)
    assert ledger is not None, "the tracked landing obligation ledger must exist"
    return ledger


def _with_row(ledger: lo.Ledger, row_id: str, **changes: str) -> lo.Ledger:
    rows = tuple(
        dataclasses.replace(row, **changes) if row.id == row_id else row
        for row in ledger.obligations
    )
    return dataclasses.replace(ledger, obligations=rows)


def _land_check_exits(**overrides: int) -> dict[str, int]:
    exits = {f"land-check:{stage}": 0 for stage in land_check.CHECK_STAGES}
    for stage, code in overrides.items():
        exits[f"land-check:{stage}"] = code
    return exits


def test_the_tracked_ledger_loads_with_landing_truths_and_no_meta_gate_problem() -> None:
    ledger = _ledger()
    ids = {row.id for row in ledger.obligations}
    for expected in (
        "static-delta",
        "sizes-changed",
        "tip-audit",
        "merge-audit",
        "doc-freshness",
        "suite-whole-python",
        "corpus-gated-quality",
        "comment-pins-whole-tree",
        "ci-land-check",
    ):
        assert expected in ids, f"seed row {expected} is missing from {lo.LEDGER}"
    assert "land-suite" in ledger.lander_steps
    assert ledger.hermeticity, "the ledger must name its ambient inputs"
    assert lo.meta_gate_problems(ledger) == []


def test_meta_gate_reds_a_fake_orphan_catalogue_gate() -> None:
    ledger = _ledger()
    fake = SimpleNamespace(
        id="fake-orphan",
        when="at land time in verify.yml",
        reproduce="make fake-orphan-gate",
    )
    import explain_gates  # pyrefly: ignore[missing-import] - a sibling script

    problems = lo.meta_gate_problems(ledger, catalogue=(*explain_gates.GATES, fake))
    assert any("orphan gate 'fake-orphan'" in one for one in problems), problems


def test_meta_gate_reds_a_fake_workflow_gate_script_and_accepts_a_covered_one() -> None:
    ledger = _ledger()
    fake = {"scripts/fake_orphan_gate.py": ("verify:backend",)}
    problems = lo.meta_gate_problems(ledger, workflow_scripts=fake)
    assert any("orphan gate script 'scripts/fake_orphan_gate.py'" in one for one in problems), (
        problems
    )
    covered = {"scripts/tip_audit.py": ("verify:backend",)}
    assert not any(
        "tip_audit" in one for one in lo.meta_gate_problems(ledger, workflow_scripts=covered)
    )


def test_meta_gate_reds_an_obligation_whose_invoker_names_no_landing_path() -> None:
    ledger = _with_row(_ledger(), "wall-signal", invoker="land-check:ghost")
    problems = lo.meta_gate_problems(ledger)
    assert any("'wall-signal'" in one and "names no landing path" in one for one in problems), (
        problems
    )
    statuses = {one.id: one for one in lo.evaluate(ledger, _land_check_exits())}
    assert statuses["wall-signal"].state == lo.UNKNOWN
    assert statuses["wall-signal"].blocking is True
    assert "orphan obligation" in statuses["wall-signal"].why


def test_meta_gate_reds_a_gate_command_that_does_not_resolve_on_the_tree() -> None:
    ledger = _with_row(_ledger(), "wall-signal", gate="make no-such-target-ever")
    problems = lo.meta_gate_problems(ledger)
    assert any("'wall-signal'" in one and "no-such-target-ever" in one for one in problems), (
        problems
    )


def test_meta_gate_reds_a_row_with_no_receipt_field_reason_or_owner() -> None:
    ledger = _with_row(_ledger(), "wall-signal", receipt_field="", owner="")
    problems = lo.meta_gate_problems(ledger)
    assert any("wall-signal" in one and "owner" in one for one in problems), problems
    assert any("wall-signal" in one and "receipt_field" in one for one in problems), problems


def test_land_check_report_is_passed_failed_unknown_by_invoker(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ledger = _ledger()
    clean = lo.evaluate(ledger, _land_check_exits())
    by_id = {one.id: one for one in clean}
    assert by_id["wall-signal"].state == lo.PASSED
    assert by_id["ci-land-check"].state == lo.UNKNOWN
    assert (
        by_id["ci-land-check"].why == "not measured here — must be run on <tree> by verify:backend"
    )
    assert by_id["ci-land-check"].blocking is False, (
        "another landing path owns it: deferred, not green"
    )
    green = lo.receipt_block(clean)
    assert green["green"] is True and green["summary"]["blocking"] == 0
    assert lo.receipt_refusal({"obligations": green}) == ""

    red = lo.evaluate(ledger, _land_check_exits(sizes=1))
    red_by_id = {one.id: one for one in red}
    assert red_by_id["sizes-changed"].state == lo.FAILED
    assert red_by_id["sizes-changed"].blocking is True
    assert lo.receipt_block(red)["green"] is False

    blocking = lo.report(_land_check_exits(sizes=1), ROOT)
    out = capsys.readouterr().out
    assert blocking == 1
    assert "land-check: obligation sizes-changed · FAILED · land-check:sizes exited 1" in out
    assert "land-check: obligation wall-signal · PASSED" in out
    assert "land-check: obligations red — blocking: sizes-changed (FAILED:" in out


def test_a_report_with_no_ledger_is_red_not_silently_green(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    empty = tmp_path / "no-ledger"
    empty.mkdir()
    real_root = lo.ROOT
    try:
        lo.ROOT = empty
        import land_check as module

        monkeypatch = pytest.MonkeyPatch()
        monkeypatch.setattr(module, "ROOT", empty)
        assert lo.report(_land_check_exits(), empty) == 1
        assert "no obligation ledger" in capsys.readouterr().out
        monkeypatch.undo()
    finally:
        lo.ROOT = real_root


def test_corpus_absent_is_unknown_not_measured_here_and_green_still_allowed() -> None:
    ledger = _ledger()
    statuses = {
        one.id: one
        for one in lo.evaluate(
            ledger, {"lander:land-suite": 0}, corpus_on_tree=False, corpus_skipped=279
        )
    }
    corpus = statuses["corpus-gated-quality"]
    assert corpus.state == lo.UNKNOWN
    assert corpus.blocking is False
    assert "not measured here — must be run on <tree>" in corpus.why
    assert "279 corpus-gated test(s) skipped here" in corpus.why
    assert statuses["suite-whole-python"].state == lo.PASSED
    block = lo.receipt_block(list(statuses.values()))
    assert block["green"] is True
    assert lo.receipt_refusal({"obligations": block}) == ""


def test_a_skipped_required_corpus_obligation_makes_the_receipt_not_green() -> None:
    ledger = _ledger()
    block = lo.receipt_block(
        lo.evaluate(ledger, {"lander:land-suite": 0}, corpus_on_tree=True, corpus_skipped=3)
    )
    assert block["green"] is False
    corpus = block["statuses"]["corpus-gated-quality"]
    assert corpus["state"] == lo.UNKNOWN and corpus["blocking"] is True
    assert "3 corpus-gated test(s) skipped" in corpus["why"]
    refusal = lo.receipt_refusal({"obligations": block})
    assert "corpus-gated-quality" in refusal
    assert "UNKNOWN or FAILED" in refusal


def test_suite_report_records_a_corpus_skip_as_blocking_and_hermeticity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lo, "corpus_present", lambda ledger, root: True)
    monkeypatch.setattr(land_rows, "skipped_reasons", lambda run_id: ["private corpus is absent"])
    report = lo.suite_report(ROOT, "run-1", "auto", environ={"HOME": "/home/t"})
    assert report["obligations"]["green"] is False
    assert report["obligations"]["statuses"]["corpus-gated-quality"]["blocking"] is True
    assert "corpus-gated-quality" in lo.receipt_refusal(report)
    hermeticity = report["hermeticity"]
    assert hermeticity["declared"] == list(_ledger().hermeticity)
    assert "env:HOME" in hermeticity["present"]
    assert "env:TEST_DATABASE_URL" in hermeticity["missing"]
    assert "workers" in hermeticity["present"]


def test_suite_report_without_a_corpus_records_not_measured_here_and_missing_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lo, "corpus_present", lambda ledger, root: False)
    monkeypatch.setattr(
        land_rows, "skipped_reasons", lambda run_id: ["private corpus is absent"] * 279
    )
    report = lo.suite_report(ROOT, "run-1", "auto", environ={"TEST_DATABASE_URL": "postgres://s"})
    assert report["obligations"]["green"] is True
    corpus = report["obligations"]["statuses"]["corpus-gated-quality"]
    assert corpus["state"] == lo.UNKNOWN and corpus["blocking"] is False
    assert "not measured here — must be run on <tree>" in corpus["why"]
    assert "279 corpus-gated test(s) skipped here" in corpus["why"]
    assert "corpus" in report["hermeticity"]["missing"]
    assert "postgres://s" not in json.dumps(report), "a secret value must never be recorded"


def test_hermeticity_names_present_and_missing_and_never_records_an_env_value() -> None:
    ledger = _ledger()
    record = lo.hermeticity(
        ledger,
        ROOT,
        environ={"HOME": "/home/t", "TEST_DATABASE_URL": "postgres://secret"},
        workers="auto",
    )
    assert record["declared"] == [
        "git-ref",
        "env:TEST_DATABASE_URL",
        "env:HOME",
        "corpus",
        "workers",
    ]
    assert "env:TEST_DATABASE_URL" in record["present"]
    assert "git-ref" in record["present"]
    assert record["values"]["env:TEST_DATABASE_URL"] == "set"
    assert "secret" not in json.dumps(record)
    missing = lo.hermeticity(ledger, ROOT, environ={}, workers="")
    assert "env:HOME" in missing["missing"] and "workers" in missing["missing"]


def test_a_ledger_hermeticity_input_must_be_a_known_probe(tmp_path: Path) -> None:
    ledger = dataclasses.replace(_ledger(), hermeticity=("git-ref", "mystery-input"))
    problems = lo.meta_gate_problems(ledger)
    assert any("mystery-input" in one and "known probe" in one for one in problems), problems


def test_receipt_refusal_refuses_a_receipt_with_no_obligations_block_or_blocking_unknown() -> None:
    assert "no obligations block" in lo.receipt_refusal({"digest": "x", "passed": 2})
    blocked = {
        "obligations": {
            "green": False,
            "summary": {"passed": 1, "failed": 0, "unknown": 1, "blocking": 1},
            "statuses": {
                "corpus-gated-quality": {
                    "state": lo.UNKNOWN,
                    "why": "3 corpus-gated test(s) skipped",
                    "blocking": True,
                    "receipt_field": "obligations.statuses.corpus-gated-quality",
                }
            },
        }
    }
    said = lo.receipt_refusal(blocked)
    assert "corpus-gated-quality" in said and "UNKNOWN or FAILED" in said
    assert lo.receipt_refusal({"obligations": {"green": False, "summary": {"blocking": 1}}}) != ""


def test_suite_green_reds_a_receipt_whose_obligations_are_blocking(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    for args in (
        ("init", "-q"),
        ("add", "-A"),
        ("commit", "-qm", "base"),
    ):
        land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", *args)
    receipt = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "obligations": {
            "green": False,
            "summary": {"passed": 0, "failed": 0, "unknown": 1, "blocking": 1},
            "statuses": {
                "corpus-gated-quality": {
                    "state": lo.UNKNOWN,
                    "why": "3 corpus-gated test(s) skipped",
                    "blocking": True,
                    "receipt_field": "obligations.statuses.corpus-gated-quality",
                }
            },
        },
    }
    path = root / land_check.RECEIPT
    path.write_text(json.dumps(receipt), encoding="utf-8")
    land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "-A")
    land_check.git(
        root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "r"
    )
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "corpus-gated-quality" in audit.findings[0].why
    assert "UNKNOWN or FAILED" in audit.findings[0].why


def test_run_suite_refuses_to_write_a_receipt_when_an_obligation_blocks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
        land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", *args)
    blocked = {
        "obligations": {
            "green": False,
            "summary": {"passed": 0, "failed": 0, "unknown": 1, "blocking": 1},
            "statuses": {
                "corpus-gated-quality": {
                    "state": lo.UNKNOWN,
                    "why": "3 corpus-gated test(s) skipped",
                    "blocking": True,
                    "receipt_field": "obligations.statuses.corpus-gated-quality",
                }
            },
        },
        "hermeticity": {"declared": [], "present": [], "missing": [], "values": {}},
    }
    monkeypatch.setattr(
        land_check,
        "run_row",
        lambda run_id: {
            "stage": "land-suite",
            "exit_code": 0,
            "verdict": "green",
            "passed": 3,
            "failed": 0,
            "skipped": 0,
            "xfail": 0,
            "sha": land_check.head_sha(root),
            "dirty": False,
        },
    )
    monkeypatch.setattr(land_check, "skip_refusal", lambda run_id: "")
    monkeypatch.setattr(lo, "suite_report", lambda root, run_id, workers: blocked)

    def fake(argv, *, cwd=None, env=None, timeout=None):
        from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

        if str(argv[0]) == "git":
            sha = land_check.head_sha(root) if "rev-parse" in argv else ""
            return Ran(0, f"{sha}\n" if sha else "", "", tuple(str(one) for one in argv))
        out = (env or {}).get(land_check.RUN_ID_OUT_ENV)
        if out:
            Path(out).write_text(json.dumps({"run": "run-1"}), encoding="utf-8")
        return Ran(0, "3 passed", "", tuple(str(one) for one in argv))

    assert land_check.run_suite(root=root, run=fake, python="py") == land_check.NOT_MEASURED
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out and "corpus-gated-quality" in out
    assert not (root / land_check.RECEIPT).exists(), "a blocking obligation writes no receipt"
