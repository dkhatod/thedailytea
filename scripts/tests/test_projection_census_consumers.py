"""Process documentation is not a product record: a lane worklog moves no census byte.

`evidence/projection/census.py::consumers` counts a tracked file as a *record* only when it is
shipped evidence under `evidence/`. A lane worklog in `evidence/worklogs/` and the mutable
`STATE.md` are process metadata, so adding or editing one leaves `census.json` byte-identical --
and with it every projection quote and the sabotage wall's input digest. The pair is the guard:
the worklog moves nothing, and a real evidence record (and a doc, and a test) still counts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_fixtures import head_tree  # noqa: E402  # pyrefly: ignore[missing-import]


def _git(tree: Path, *args: str) -> None:
    sys.path.insert(0, str(ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run(["git", *args], cwd=tree, timeout=60)
    assert ran.code == 0, ran.stderr


def _add(tree: Path, rel: str, text: str) -> None:
    path = tree / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(tree, "add", "--", rel)


def _census(tree: Path) -> dict[str, Any]:
    """Re-derive census.json inside `tree` and return the document it wrote."""
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=tree, timeout=300)
    assert ran.code == 0, ran.stderr
    return json.loads((tree / "evidence" / "projection" / "census.json").read_text("utf-8"))


def test_a_lane_worklog_moves_no_census_byte(tmp_path: Path) -> None:
    with head_tree(tmp_path) as tree:
        before = (tree / "evidence" / "projection" / "census.json").read_bytes()
        _add(
            tree,
            "evidence/worklogs/lanes/zz-probe.md",
            "# zz-probe\n\nRan `make tip-audit --require-tip`, read scripts/tip_audit.py, "
            "`make explain --map`, `make selftest` and `make scorecard`.\n",
        )
        _census(tree)
        after = (tree / "evidence" / "projection" / "census.json").read_bytes()
        assert json.loads(after)["consumers"] == json.loads(before)["consumers"], (
            "a lane worklog moved the consumer counts: a worklog is process metadata, not a record"
        )
        assert after == before, "a lane worklog moved census.json — and with it a wall input digest"


def test_a_real_evidence_record_doc_and_test_still_count(tmp_path: Path) -> None:
    with head_tree(tmp_path) as tree:
        before = _census(tree)["consumers"]["tip-audit"]
        _add(tree, "evidence/probe_record.json", '{"probe": "make tip-audit reads tip_audit.py"}\n')
        _add(tree, "docs/probe-consumer-note.md", "A doc naming `make tip-audit`.\n")
        _add(tree, "scripts/tests/test_probe_record.py", '"""A test naming make tip-audit."""\n')
        after = _census(tree)["consumers"]["tip-audit"]
        assert after["records"] == before["records"] + 1, "a shipped evidence file is a record"
        assert after["docs"] == before["docs"] + 1, "a doc naming the tool is still a doc"
        assert after["tests"] == before["tests"] + 1, "a test naming the tool is still a test"
        assert after["total"] == before["total"] + 3
