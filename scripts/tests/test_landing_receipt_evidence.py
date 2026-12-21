"""Red-first proofs for receipt refusal, precheck evidence and corpus-skip routing."""

from __future__ import annotations

import hashlib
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
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]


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


def _realistic_block(root: Path, *, corpus: bool) -> dict[str, Any]:
    statuses = lo.evaluate(
        _ledger(), {"verify:land-suite": 0, **_precheck_exits()}, corpus_on_tree=corpus
    )
    block = lo.receipt_block(statuses)
    block["precheck_sha256"] = hashlib.sha256((root / land_rows.EVIDENCE).read_bytes()).hexdigest()
    return block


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
    good = _realistic_block(root, corpus=True)
    assert good["statuses"]["ci-land-check"]["state"] == lo.UNKNOWN
    assert good["statuses"]["ci-land-check"]["blocking"] is False
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    for row_id in ("suite-whole-python", "skip-guard-suite", "corpus-gated-quality"):
        assert row_id not in good["statuses"], f"{row_id} must not be a landing obligation"
        tampered = json.loads(json.dumps(good))
        tampered["statuses"][row_id] = {
            "state": lo.UNKNOWN,
            "why": "tampered",
            "blocking": False,
            "receipt_field": f"obligations.statuses.{row_id}",
        }
        said = lo.receipt_refusal({"obligations": tampered}, root)
        assert row_id in said and "unknown obligation" in said, said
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
        "unknown": 19,
        "blocking": 0,
        "deferred": 19,
    }
    said = lo.receipt_refusal({"obligations": zero}, root)
    assert "merge-audit" in said and "UNKNOWN or FAILED" in said
    statusless = {"local_green": True, "summary": {"blocking": 0}, "statuses": zero["statuses"]}
    assert lo.receipt_refusal({"obligations": statusless}, root)


def test_receipt_refusal_refuses_missing_stale_or_hand_written_precheck_evidence(
    tmp_path: Path,
) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(root, corpus=False)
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
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id, strict=True: [])
    report = lo.suite_report(root, "run-1", "auto")
    assert report["obligations"]["precheck_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["obligations"]["statuses"]["merge-audit"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["static-changed"]["state"] == lo.PASSED
    assert report["obligations"]["statuses"]["doc-freshness"]["state"] == lo.PASSED
    assert report["obligations"]["local_green"] is True
    assert lo.receipt_refusal(report, root) == ""


def test_corpus_skips_routes_through_the_one_skip_guard_predicate() -> None:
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
            "reason_code": "skip",
            "skip_reason": "the model runtime is missing",
        },
        {
            "outcome": "skipped",
            "reason_code": "xfail",
            "skip_reason": "the private corpus is absent",
        },
        {"outcome": "passed", "reason_code": "ok", "skip_reason": ""},
    ]
    assert lo.corpus_skips(rows) == 2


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
    monkeypatch.setattr(land_rows, "skipped_rows", lambda run_id, strict=True: [])
    report = lo.suite_report(root, "run-1", "auto")
    unrun = report["obligations"]["statuses"]["doc-freshness"]
    assert unrun["state"] == lo.UNKNOWN and unrun["blocking"] is True
    assert "land-precheck:doc-freshness" in unrun["why"]
    assert report["obligations"]["local_green"] is False


def test_receipt_refusal_verifies_the_precheck_artifact_sha256_anchor(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(root, corpus=False)
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    path = root / land_rows.EVIDENCE
    saved = path.read_text(encoding="utf-8")
    record = json.loads(saved)
    record["when"] = "hand edit"
    path.write_text(json.dumps(record), encoding="utf-8")
    said = lo.receipt_refusal({"obligations": good}, root)
    assert "land-precheck:" in said and "merge-audit" in said, said
    assert "not the artifact the receipt names" in said, said
    path.write_text(saved, encoding="utf-8")
    wrong = json.loads(json.dumps(good))
    wrong["precheck_sha256"] = "0" * 64
    said = lo.receipt_refusal({"obligations": wrong}, root)
    assert "land-precheck:" in said and "not the artifact the receipt names" in said, said
    missing = json.loads(json.dumps(good))
    del missing["precheck_sha256"]
    said = lo.receipt_refusal({"obligations": missing}, root)
    assert "land-precheck:" in said and "not the artifact the receipt names" in said, said


def test_read_precheck_refuses_duplicate_json_keys_in_the_artifact(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    path = root / land_rows.EVIDENCE
    raw = path.read_text(encoding="utf-8")
    needle = '"writer": "scripts/land_precheck.py",'
    assert needle in raw
    path.write_text(raw.replace(needle, f"{needle}\n  {needle}", 1), encoding="utf-8")
    found, why = land_rows.read_precheck(root)
    assert found == {} and "duplicate" in why, (found, why)


def test_receipt_refusal_refuses_self_contradicting_flags_and_summary(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=True)
    good = _realistic_block(root, corpus=True)
    assert lo.receipt_refusal({"obligations": good}, root) == ""
    cases: list[tuple[str, Any]] = [
        ("flag", lambda block: block.__setitem__("local_green", False)),
        ("failed", lambda block: block["summary"].__setitem__("failed", 1)),
        ("blocking", lambda block: block["summary"].__setitem__("blocking", 1)),
        ("passed", lambda block: block["summary"].__setitem__("passed", 0)),
    ]
    for name, mutate in cases:
        bad = json.loads(json.dumps(good))
        mutate(bad)
        said = lo.receipt_refusal({"obligations": bad}, root)
        assert said and ("contradict" in said or "local_green" in said), (name, said)
    both = json.loads(json.dumps(good))
    both["local_green"] = False
    both["summary"]["failed"] = 1
    both["summary"]["blocking"] = 1
    said = lo.receipt_refusal({"obligations": both}, root)
    assert "contradict" in said, said


def test_receipt_refusal_refuses_unknown_duplicate_and_missing_ids(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    good = _realistic_block(root, corpus=False)
    extra = json.loads(json.dumps(good))
    extra["statuses"]["ghost-obligation"] = {
        "state": lo.PASSED,
        "why": "invented",
        "blocking": False,
        "receipt_field": "obligations.statuses.ghost-obligation",
    }
    extra["summary"]["passed"] += 1
    said = lo.receipt_refusal({"obligations": extra}, root)
    assert "ghost-obligation" in said and "unknown obligation" in said, said
    missing = json.loads(json.dumps(good))
    del missing["statuses"]["wall-signal"]
    said = lo.receipt_refusal({"obligations": missing}, root)
    assert "wall-signal" in said and "omits status" in said, said
    dup = json.loads(json.dumps(good))
    dup["deferred"].append(dup["deferred"][0])
    said = lo.receipt_refusal({"obligations": dup}, root)
    assert "deferred" in said and "repeats" in said, said
    odd = json.loads(json.dumps(good))
    odd["statuses"]["wall-signal"]["state"] = "GREEN"
    said = lo.receipt_refusal({"obligations": odd}, root)
    assert "wall-signal" in said and "PASSED/FAILED/UNKNOWN" in said, said


def test_deferred_always_lander_rows_are_named_outside_the_receipt(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    block = _realistic_block(root, corpus=False)
    for row_id in ("comment-pins-whole-tree", "walls-refresh-at-tip"):
        row = next(row for row in _ledger().obligations if row.id == row_id)
        assert row.required_when == "always" and row.invoker.startswith("lander:")
        assert block["statuses"][row_id]["state"] == lo.UNKNOWN
        assert block["statuses"][row_id]["blocking"] is False
        assert row_id in block["deferred"]
    assert lo.receipt_refusal({"obligations": block}, root) == ""
    doc = (ROOT / "docs/harness/LANDING.md").read_text(encoding="utf-8")
    for needle in (
        "comment-pins-whole-tree",
        "walls-refresh-at-tip",
        "check_comments.py",
        "tip_audit",
        "outside the receipt",
    ):
        assert needle in doc, needle


def test_suite_green_refuses_a_receipt_with_duplicate_json_keys(tmp_path: Path) -> None:
    root = _receipt_tree(tmp_path, corpus=False)
    block = _realistic_block(root, corpus=False)
    receipt = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "obligations": block,
    }
    raw = json.dumps(receipt).replace('"passed": 2', '"passed": 2, "passed": 2', 1)
    path = root / land_check.RECEIPT
    path.write_text(raw, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "duplicate key receipt")
    audit = tip_audit.Audit()
    land_check.suite_green(audit, root)
    assert [one.state for one in audit.findings] == [tip_audit.RED], audit.findings
    assert "unreadable" in audit.findings[0].why and "duplicate" in audit.findings[0].why
