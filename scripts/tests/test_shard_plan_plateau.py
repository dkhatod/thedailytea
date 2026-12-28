"""Unmeetable shard budgets cap at the plateau instead of fanning out to 16."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import shard_plan  # noqa: E402  # pyrefly: ignore[missing-import]


def test_unmeetable_budget_chooses_the_plateau_k_and_keeps_the_honest_flag() -> None:
    files = [f"tests/test_{i:02d}.py" for i in range(40)]
    durations = dict.fromkeys(files, 25.0)
    plan = shard_plan.plan_shards(
        files,
        durations=durations,
        max_cases={"tests/test_00.py": 60.0},
        max_case_cap_s=None,
        collection_s=20.0,
    )
    assert plan["shard_count"] == 14, plan["shard_count"]
    assert plan["within_budget"] is False
    assert plan["within_max_case_cap"] is True
    assert plan["predicted_wall_s"] > 120.0
    assert plan["slowest_shard_s"] == 60.0
    assert [shard["index"] for shard in plan["shards"]] == list(range(14))
    shard_plan.validate_plan(plan, files)


def test_requested_shards_are_still_respected_when_budget_is_unmeetable() -> None:
    files = [f"tests/test_{i:02d}.py" for i in range(40)]
    plan = shard_plan.plan_shards(
        files,
        durations=dict.fromkeys(files, 25.0),
        max_cases={"tests/test_00.py": 60.0},
        max_case_cap_s=None,
        requested_shards=3,
    )
    assert plan["shard_count"] == 3
    assert plan["within_budget"] is False
