"""frozen-edition-coverage must not report PASS on an empty corpus."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "frontend/scripts/frozen-edition-coverage.py"


def _load():
    spec = importlib.util.spec_from_file_location("frozen_edition_coverage", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_empty_plans_dir_is_not_measured_not_pass(tmp_path, capsys) -> None:
    code = _load().main(["--plans-dir", str(tmp_path)])
    report = json.loads(capsys.readouterr().out)
    assert code == 2
    assert report["receipt_status"] == "PARTIAL"
    assert any("not measured" in gap for gap in report["gaps"])


def test_empty_database_report_is_not_measured_not_pass() -> None:
    report = {
        "coverage": {
            "editions": {"total": 0, "with_any_plan": 0, "missing_any_plan": 0},
            "frames": {},
            "plans": {"rows": 0, "pages": 0, "schema_versions": {}},
            "wire": {"status": "UNMEASURED", "reason": "no retained editions"},
        },
        "structural": {},
        "sample": {"requested": 6, "checked": 0, "errors": []},
    }
    gaps = _load()._database_gaps(report)
    assert any("not measured" in gap for gap in gaps)


def test_committed_fixture_corpus_still_passes(capsys) -> None:
    code = _load().main(["--plans-dir", str(ROOT / "frontend/src/lib/curated/fixtures")])
    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert report["receipt_status"] == "PASS"
    assert report["coverage"]["plans"]["pages"] > 0
