"""Red-first proofs for receipt refusal, precheck evidence and corpus-skip routing."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations as lo  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]


def _ledger() -> lo.Ledger:
    ledger = lo.load(ROOT)
    assert ledger is not None, "the tracked landing obligation ledger must exist"
    return ledger


def _git(root: Path, *args: str) -> None:
    land_check.git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", *args)


def _precheck_exits() -> dict[str, int]:
    return {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }


def _realistic_block(*, corpus: bool) -> dict[str, Any]:
    statuses = lo.evaluate(
        _ledger(), {"lander:land-suite": 0, **_precheck_exits()}, corpus_on_tree=corpus
    )
    return lo.receipt_block(statuses)


def _lake_repo(tmp_path: Path, *, corpus: bool) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    if corpus:
        (root / "harness-local" / "corpus").mkdir(parents=True)
        (root / "harness-local" / "corpus" / "day.json").write_text("{}\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
        _git(root, *args)
    return root


def _receipt_tree(tmp_path: Path, *, corpus: bool) -> Path:
    root = tmp_path / "receipt-tree"
    root.mkdir()
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "evidence").mkdir()
    if corpus:
        (root / "harness-local" / "corpus").mkdir(parents=True)
        (root / "harness-local" / "corpus" / "day.json").write_text("{}\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
        _git(root, *args)
    precheck = lo.receipt_block(lo.evaluate(_ledger(), _precheck_exits(), corpus_on_tree=corpus))
    land_rows.write_precheck(root, precheck)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "precheck evidence")
    return root


def test_receipt_refusal_refuses_unknown_blocking_false_for_required_rows(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    good = _realistic_block(corpus=True)
    assert good["statuses"]["ci-land-check"]["state"] == lo.UNKNOWN
    assert good["statuses"]["ci-land-check"]["blocking"] is False
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    for row_id in ("suite-whole-python", "skip-guard-suite", "corpus-gated-quality"):
        tampered = json.loads(json.dumps(good))
        tampered["statuses"][row_id] = {
            "state": lo.UNKNOWN,
            "why": "tampered",
            "blocking": False,
            "receipt_field": f"obligations.statuses.{row_id}",
        }
        said = lo.receipt_refusal({"obligations": tampered}, root)
        assert row_id in said and "lander:land-suite" in said, said
        assert "UNKNOWN or FAILED" in said
    for row_id in ("merge-audit", "static-changed", "doc-freshness"):
        tampered = json.loads(json.dumps(good))
        tampered["statuses"][row_id] = {
            "state": lo.UNKNOWN,
            "why": "tampered",
            "blocking": False,
            "receipt_field": f"obligations.statuses.{row_id}",
        }
        said = lo.receipt_refusal({"obligations": tampered}, root)
        assert row_id in said and "land-precheck:" in said, said


def test_receipt_refusal_refuses_a_zero_passed_receipt_and_summary_flags(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    zero = lo.receipt_block(lo.evaluate(_ledger(), {}))
    assert zero["summary"] == {
        "passed": 0,
        "failed": 0,
        "unknown": 23,
        "blocking": 0,
        "deferred": 23,
    }
    said = lo.receipt_refusal({"obligations": zero}, root)
    assert "suite-whole-python" in said and "UNKNOWN or FAILED" in said
    statusless = {"local_green": True, "summary": {"blocking": 0}, "statuses": zero["statuses"]}
    assert lo.receipt_refusal({"obligations": statusless}, root)


def test_receipt_refusal_refuses_missing_stale_or_hand_written_precheck_evidence(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(corpus=False)
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    path = root / land_rows.EVIDENCE
    saved = path.read_text(encoding="utf-8")
    path.unlink()
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "missing" in said and "merge-audit" in said, said
    path.write_text(saved, encoding="utf-8")
    (root / "a.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(root, "add", "a.py")
    _git(root, "commit", "-qm", "move tree")
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "stale" in said, said
    record = json.loads(saved)
    record["writer"] = "manual edit"
    path.write_text(json.dumps(record), encoding="utf-8")
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "not written by" in said, said


def test_run_precheck_writes_evidence_and_suite_report_consumes_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script
    from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

    root = _lake_repo(tmp_path, corpus=True)
    names = (
        "merge-audit",
        "static",
        "doc-freshness",
        "static-delta",
        "sizes",
        "owning-tests",
        "derived-pins",
    )
    monkeypatch.setattr(
        land_precheck,
        "stages",
        lambda base, root, run: [(name, lambda n=name: (0, f"{n} green")) for name in names],
    )
    code = land_precheck.run_precheck(
        "0" * 40, root=root, run=lambda *a, **k: Ran(0, "", "", tuple(str(x) for x in a))
    )
    capsys.readouterr()
    assert code == 0
    path = root / land_rows.EVIDENCE
    assert path.is_file()
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["writer"] == land_rows.EVIDENCE_WRITER
    assert record["digest"] == land_check.tree_digest(root)
    statuses = record["obligations"]["statuses"]
    for row_id in ("merge-audit", "static-changed", "doc-freshness"):
        assert statuses[row_id]["state"] == lo.PASSED, statuses[row_id]
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id: [])
    report = lo.suite_report(root, "run-1", "auto")
    assert report["obligations"]["statuses"]["merge-audit"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["static-changed"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["doc-freshness"]["state"] == lo.PASSED
    assert report["obligations"]["local_green"] is True
    assert lo.receipt_refusal(report, root) == ""


def test_corpus_skips_routes_through_skip_guard_with_ledger_marker_exclusions() -> None:
    rows = [
        {
            "outcome": "skipped",
            "reason_code": "skip",
            "skip_reason": "the private corpus is absent",
        },
        {
            "outcome": "skipped",
            "reason_code": "skip",
            "skip_reason": "the open corpus is not checked in",
        },
        {
            "outcome": "skipped",
            "reason_code": "xfail",
            "skip_reason": "the private corpus is absent",
        },
        {"outcome": "passed", "reason_code": "ok", "skip_reason": ""},
    ]
    assert lo.corpus_skips(_ledger(), rows) == 1


def test_precheck_partial_red_artifact_refuses_unrun_rows_naming_invoker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script
    from harness.core.ran import Ran  # pyrefly: ignore[missing-import]

    root = _lake_repo(tmp_path, corpus=True)
    codes = {"merge-audit": 0, "static": 1, "doc-freshness": 0}
    monkeypatch.setattr(
        land_precheck,
        "stages",
        lambda base, root, run: [
            (name, lambda n=name: (codes[n], f"{n} detail"))
            for name in ("merge-audit", "static", "doc-freshness")
        ],
    )
    code = land_precheck.run_precheck(
        "0" * 40, root=root, run=lambda *a, **k: Ran(0, "", "", tuple(str(x) for x in a))
    )
    capsys.readouterr()
    assert code == 1
    record = json.loads((root / land_rows.EVIDENCE).read_text(encoding="utf-8"))
    statuses = record["obligations"]["statuses"]
    assert statuses["merge-audit"]["state"] == lo.PASSED
    assert statuses["static-changed"]["state"] == lo.FAILED
    assert "doc-freshness" not in statuses
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id: [])
    report = lo.suite_report(root, "run-1", "auto")
    unrun = report["obligations"]["statuses"]["doc-freshness"]
    assert unrun["state"] == lo.UNKNOWN and unrun["blocking"] is True
    assert "land-precheck:doc-freshness" in unrun["why"]
    assert report["obligations"]["local_green"] is False
