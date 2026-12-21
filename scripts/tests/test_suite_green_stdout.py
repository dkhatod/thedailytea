"""A green suite receipt that names corpus skips must not print outside the suite run.

The receipt certifies this tree; tip-audit and view grade it as data. A line the receipt check
prints to stdout would precede the audit page and the walls JSONL, so readers that parse the
first line see a corpus notice where they expect the verdict. The fixture commits a current
receipt with corpus_skipped > 0 and drives the real audit and view paths.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import]
import land_rows  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import view  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402


def _git(root: Path, *args: str) -> None:
    ran = proc.run(
        ("git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args),
        cwd=root,
        timeout=60,
    )
    assert ran.code == 0, (args, ran.stderr)


def _precheck_exits() -> dict[str, int]:
    return {
        "land-precheck:merge-audit": 0,
        "land-precheck:static": 0,
        "land-precheck:doc-freshness": 0,
    }


def _current_receipt_tree(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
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
    statuses = land_obligations.evaluate(
        ledger, {"lander:land-suite": 0, **_precheck_exits()}, corpus_on_tree=False
    )
    block = land_obligations.receipt_block(statuses)
    block["precheck_sha256"] = land_rows.precheck_anchor(root)
    receipt = {
        "digest": land_check.tree_digest(root),
        "sha": land_check.head_sha(root),
        "scope": list(land_check.SUITE_PATHS),
        "passed": 2,
        "failed": 0,
        "corpus_skipped": 251,
        "obligations": block,
    }
    path = root / land_check.RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "current receipt")
    assert land_check.tree_digest(root) == receipt["digest"]

    def fixture_checks(root: Path = tip_audit.ROOT) -> tip_audit.Audit:
        audit = tip_audit.Audit()
        land_check.suite_green(audit, root)
        return audit

    def fixture_certs(audit: tip_audit.Audit, root: Path = tip_audit.ROOT) -> None:
        audit.staleness_checked = True
        audit.walls = [
            ("sabotage", "guards that bit", "faf788cd3", tip_audit.OK, "green"),
        ]

    monkeypatch.setattr(tip_audit, "run_checks", lambda: fixture_checks(root))
    monkeypatch.setattr(tip_audit, "certs", fixture_certs)
    monkeypatch.setattr(tip_audit, "git", lambda *args, root=root: "")
    return root


def test_tip_audit_first_line_is_its_verdict_when_a_green_receipt_names_corpus_skips(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _current_receipt_tree(tmp_path, monkeypatch)
    assert tip_audit.main([]) == 0
    page = capsys.readouterr().out
    assert page.splitlines()[0].startswith("tip-audit: "), page.splitlines()[:2]


def test_view_walls_json_is_clean_jsonl_when_a_green_receipt_names_corpus_skips(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _current_receipt_tree(tmp_path, monkeypatch)
    assert view.main(["walls", "--json"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines, "view walls --json printed no rows"
    rows = [json.loads(line) for line in lines]
    assert all(set(row) >= {"wall", "number", "sha", "state"} for row in rows)
