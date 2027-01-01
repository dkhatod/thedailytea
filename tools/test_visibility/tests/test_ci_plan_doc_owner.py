"""A doc diff whose owner tests are selected runs them in the CI shards, not doc-only."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import verify_changed  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts.impact import Selection  # noqa: E402  # pyrefly: ignore[missing-import]

from tools.test_visibility import ci_plan  # noqa: E402  # pyrefly: ignore[missing-import]


def _no_fe() -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_a_doc_selection_runs_its_owner_tests_in_selected_shards(tmp_path: Path) -> None:
    durations = tmp_path / "durations.json"
    owner = "backend/tests/test_reader_plan.py"
    durations.write_text(
        json.dumps({"files": {owner: {"work_s": 2.0, "max_case_s": 1.0}}}), encoding="utf-8"
    )
    found = Selection(
        base="HEAD",
        changed=(),
        tests=(owner,),
        universe=10,
        importers=0,
        rule="declared",
    )
    plan = ci_plan.build_plan(
        found,
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["docs/composition-engine.md"],
        durations_path=durations,
    )
    assert plan["mode"] == "selected"
    assert plan["needs"]["needs_backend"] is True
    assert {path for shard in plan["shards"] for path in shard["files"]} == {owner}
