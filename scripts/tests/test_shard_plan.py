"""Collection-aware duration-weighted LPT shard planning for the CI test matrix.

The planner is pure: stored timings and heavy-file weights in, a JSON-ready plan out. These
tests pin the partition invariants (union equals selection, pairwise disjoint, every selected file
exactly once), the greedy LPT balance, heavy max-case isolation and cap reporting, the 1..16 shard
clamp, collection-aware wall arithmetic, and the CLI JSON mode.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import shard_plan  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402


@pytest.fixture(autouse=True)
def _temp_visibility_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))


def _selection(
    tests: tuple[str, ...],
    *,
    changed: tuple[str, ...] = ("scripts/mod.py",),
) -> Selection:
    return Selection(
        base="HEAD",
        changed=changed,
        tests=tests,
        universe=700,
        importers=1,
    )


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def _all_shard_files(plan: dict[str, Any]) -> list[str]:
    return [path for shard in plan["shards"] for path in shard["files"]]


def test_partition_union_is_disjoint_exact_once_and_count_sum_baseline() -> None:
    files = [f"scripts/tests/test_{i:02d}.py" for i in range(13)]
    durations = {path: float((index % 5) + 1) for index, path in enumerate(files)}
    for requested in (None, 1, 3, 7, 16):
        plan = shard_plan.plan_shards(
            files,
            durations=durations,
            collection_s=30.0,
            requested_shards=requested,
        )
        shards = plan["shards"]
        flat = _all_shard_files(plan)
        assert plan["selection_count"] == len(files)
        assert len(flat) == len(files) == len(set(flat)) == plan["selection_count"]
        assert set(flat) == set(files)
        assert sum(len(shard["files"]) for shard in shards) == len(files)
        seen: set[str] = set()
        for shard in shards:
            overlap = seen & set(shard["files"])
            assert not overlap, overlap
            seen |= set(shard["files"])
        assert [shard["index"] for shard in shards] == list(range(len(shards)))


def test_validator_refuses_a_duplicate_or_missing_file() -> None:
    files = ("scripts/tests/test_a.py", "scripts/tests/test_b.py")
    good = shard_plan.plan_shards(files, durations=dict.fromkeys(files, 1.0))
    shard_plan.validate_plan(good, files)
    dup = {
        **good,
        "shards": [
            {"index": 0, "files": [files[0], files[0]], "needs_db": False, "needs_rg": False},
            {"index": 1, "files": [], "needs_db": False, "needs_rg": False},
        ],
    }
    with pytest.raises(shard_plan.ShardPlanError, match=r"once|duplicate"):
        shard_plan.validate_plan(dup, files)
    missing = {
        **good,
        "shards": [
            {"index": 0, "files": [files[0]], "needs_db": False, "needs_rg": False},
            {"index": 1, "files": [], "needs_db": False, "needs_rg": False},
        ],
    }
    with pytest.raises(shard_plan.ShardPlanError, match=r"missing|union"):
        shard_plan.validate_plan(missing, files)


def test_slowest_shard_is_balanced_when_weights_are_known() -> None:
    files = [f"scripts/tests/test_w{i}.py" for i in range(8)]
    durations = dict.fromkeys(files, 10.0)
    plan = shard_plan.plan_shards(
        files,
        durations=durations,
        requested_shards=4,
        collection_s=40.0,
    )
    weights = [shard["weight_s"] for shard in plan["shards"]]
    assert weights == pytest.approx([20.0, 20.0, 20.0, 20.0])
    assert max(weights) <= shard_plan.BETA * (plan["predicted_work_s"] / 4)
    assert plan["predicted_work_s"] == pytest.approx(80.0)
    varied = {
        "h": 14.0,
        "a": 8.0,
        "b": 7.0,
        "c": 6.0,
        "d": 5.0,
        "e": 4.0,
    }
    mixed = shard_plan.plan_shards(list(varied), durations=varied, requested_shards=2)
    loads = [shard["weight_s"] for shard in mixed["shards"]]
    mean = sum(varied.values()) / 2
    assert max(loads) <= shard_plan.BETA * mean, loads
    assert abs(loads[0] - loads[1]) <= 4.0, loads


def test_heavy_max_case_file_is_isolated_and_cap_is_reported() -> None:
    files = ["heavy.py", "a.py", "b.py", "c.py"]
    durations = {"heavy.py": 300.0, "a.py": 2.0, "b.py": 2.0, "c.py": 2.0}
    plan = shard_plan.plan_shards(
        files,
        durations=durations,
        max_cases={"heavy.py": 120.6},
        collection_s=20.0,
    )
    heavy = [shard for shard in plan["shards"] if "heavy.py" in shard["files"]]
    assert len(heavy) == 1
    assert heavy[0]["files"] == ["heavy.py"]
    assert plan["max_case_s"] == pytest.approx(120.6)
    assert plan["within_max_case_cap"] is False
    assert plan["within_budget"] is False
    assert plan["predicted_wall_s"] > 120.0
    explicit = shard_plan.plan_shards(
        files,
        durations=durations,
        heavy_files=["a.py"],
        max_cases={"a.py": 4.0},
        max_case_cap_s=500.0,
    )
    a_shard = next(shard for shard in explicit["shards"] if "a.py" in shard["files"])
    assert a_shard["files"] == ["a.py"]
    assert explicit["within_max_case_cap"] is True


def test_k_is_clamped_between_one_and_sixteen() -> None:
    files = [f"tests/test_{i:02d}.py" for i in range(40)]
    durations = dict.fromkeys(files, 1.0)
    low = shard_plan.plan_shards(files, durations=durations, requested_shards=0)
    assert len(low["shards"]) == 1
    high = shard_plan.plan_shards(files, durations=durations, requested_shards=99)
    assert len(high["shards"]) == 16
    assert all(len(shard["files"]) > 0 for shard in high["shards"])


def test_cap_aware_k_is_the_smallest_meeting_target_and_misses_are_honest() -> None:
    files = [f"tests/test_{i:02d}.py" for i in range(8)]
    durations = dict.fromkeys(files, 10.0)
    target = 116.0
    auto = shard_plan.plan_shards(
        files,
        durations=durations,
        collection_s=40.0,
        target_wall_s=target,
        max_case_cap_s=50.0,
    )
    assert len(auto["shards"]) == 4
    assert auto["within_budget"] is True
    assert auto["predicted_wall_s"] <= target
    two = shard_plan.plan_shards(
        files,
        durations=durations,
        collection_s=40.0,
        requested_shards=2,
        target_wall_s=target,
        max_case_cap_s=50.0,
    )
    assert two["predicted_wall_s"] > target
    miss = shard_plan.plan_shards(files, durations=durations, target_wall_s=10.0)
    assert miss["within_budget"] is False
    assert miss["predicted_wall_s"] > 10.0


def test_collection_aware_wall_math_scales_with_shards() -> None:
    files = [f"tests/test_{i}.py" for i in range(4)]
    durations = dict.fromkeys(files, 4.0)
    one = shard_plan.plan_shards(
        files,
        durations=durations,
        collection_s=40.0,
        requested_shards=1,
        max_case_cap_s=50.0,
    )
    four = shard_plan.plan_shards(
        files,
        durations=durations,
        collection_s=40.0,
        requested_shards=4,
        max_case_cap_s=50.0,
    )
    assert one["predicted_collection_s"] == pytest.approx(40.0)
    assert four["predicted_collection_s"] == pytest.approx(8.0 + (40.0 - 8.0) / 4)
    expected_four = (
        shard_plan.BASE_OVERHEAD_S + four["predicted_collection_s"] + four["slowest_shard_s"]
    )
    base_overhead = shard_plan.BASE_OVERHEAD_S
    assert base_overhead == pytest.approx(
        shard_plan.PLAN_S
        + shard_plan.PLAN_GAP_S
        + shard_plan.SETUP_S
        + shard_plan.TAIL_GAP_S
        + shard_plan.AGGREGATE_S
    )
    assert base_overhead == pytest.approx(78.75)
    assert four["predicted_wall_s"] == pytest.approx(expected_four)
    assert four["predicted_wall_s"] < one["predicted_wall_s"]


def test_empty_selection_is_safe() -> None:
    plan = shard_plan.plan_shards([], durations={"a.py": 5.0}, collection_s=100.0)
    assert plan["shards"] == []
    assert plan["selection_count"] == 0
    assert plan["predicted_work_s"] == 0
    assert plan["max_case_s"] == 0
    assert plan["within_budget"] is True
    shard_plan.validate_plan(plan, ())


def test_unknown_files_get_the_average_known_weight() -> None:
    files = ["a.py", "b.py", "c.py"]
    plan = shard_plan.plan_shards(
        files,
        durations={"a.py": 10.0, "b.py": 20.0},
        requested_shards=1,
    )
    assert plan["predicted_work_s"] == pytest.approx(45.0)


def test_unknown_file_traits_fail_closed_and_stored_false_is_honored() -> None:
    unknown = shard_plan.plan_shards(["scripts/tests/test_new.py"], requested_shards=1)
    assert unknown["shards"][0]["needs_db"] is True
    assert unknown["shards"][0]["needs_rg"] is True
    stored = shard_plan.plan_shards(
        ["scripts/tests/test_plain.py"],
        durations={
            "scripts/tests/test_plain.py": {
                "work_s": 1.0,
                "max_case_s": 1.0,
                "needs_db": False,
                "needs_rg": False,
            }
        },
        requested_shards=1,
    )
    assert stored["shards"][0]["needs_db"] is False
    assert stored["shards"][0]["needs_rg"] is False


def test_small_selection_stays_one_shard_unless_explicitly_requested() -> None:
    files = [f"tests/test_{i:02d}.py" for i in range(11)]
    durations = dict.fromkeys(files, 5.5)
    auto = shard_plan.plan_shards(files, durations=durations)
    assert auto["shard_count"] == 1
    assert auto["within_budget"] is False
    explicit = shard_plan.plan_shards(files, durations=durations, requested_shards=2)
    assert explicit["shard_count"] == 2
    assert explicit["predicted_wall_s"] < auto["predicted_wall_s"]


def test_needs_db_and_needs_rg_are_reported_per_shard() -> None:
    files = [
        "backend/tests/test_db.py",
        "scripts/tests/test_plain.py",
        "scripts/tests/test_rg.py",
    ]
    plan = shard_plan.plan_shards(
        files,
        durations=dict.fromkeys(files, 1.0),
        db_files=["backend/tests/test_db.py"],
        rg_files=["scripts/tests/test_rg.py"],
        requested_shards=3,
    )
    by_file = {path: shard for shard in plan["shards"] for path in shard["files"]}
    assert by_file["backend/tests/test_db.py"]["needs_db"] is True
    assert by_file["backend/tests/test_db.py"]["needs_rg"] is False
    assert by_file["scripts/tests/test_plain.py"]["needs_db"] is False
    assert by_file["scripts/tests/test_plain.py"]["needs_rg"] is False
    assert by_file["scripts/tests/test_rg.py"]["needs_db"] is False
    assert by_file["scripts/tests/test_rg.py"]["needs_rg"] is True
    default = shard_plan.plan_shards(
        files,
        durations=dict.fromkeys(files, 1.0),
        requested_shards=3,
    )
    default_by_file = {path: shard for shard in default["shards"] for path in shard["files"]}
    assert default_by_file["backend/tests/test_db.py"]["needs_db"] is True


def test_cli_prints_plan_json_for_the_same_selection_and_runs_no_child(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    durations_path = tmp_path / "durations.json"
    durations_path.write_text(
        json.dumps(
            {
                "files": {
                    "scripts/tests/test_a.py": {
                        "work_s": 12.0,
                        "max_case_s": 3.0,
                        "needs_db": False,
                        "needs_rg": True,
                    },
                    "scripts/tests/test_b.py": {"work_s": 4.0},
                }
            }
        ),
        encoding="utf-8",
    )
    selection = _selection(("scripts/tests/test_a.py", "scripts/tests/test_b.py"))

    def fail_run(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError("--shard-plan must not spend a child")

    code = verify_changed.main(
        [
            "--shard-plan",
            "--base",
            "HEAD",
            "--durations",
            str(durations_path),
            "--shards",
            "2",
        ],
        run=fail_run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    out = capsys.readouterr().out
    data = json.loads(out)
    assert code == 0
    assert {
        "shards",
        "predicted_work_s",
        "predicted_wall_s",
        "selection_count",
        "max_case_s",
    } <= set(data)
    assert data["selection_count"] == 2
    assert set(_all_shard_files(data)) == set(selection.tests)
    for shard in data["shards"]:
        assert {"index", "files", "needs_db", "needs_rg"} <= set(shard)


def test_cli_empty_selection_is_safe(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    selection = _selection((), changed=("docs/readme.md",))

    def fail_run(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError("--shard-plan must not spend a child")

    code = verify_changed.main(
        ["--shard-plan", "--base", "HEAD"],
        run=fail_run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["selection_count"] == 0
    assert data["shards"] == []


def test_checked_in_profile_has_provenance_schema_and_deterministic_rounding() -> None:
    profile_path = ROOT / shard_plan.DEFAULT_DURATIONS_PATH
    assert profile_path.is_file()
    raw = json.loads(profile_path.read_text(encoding="utf-8"))
    assert raw["schema"] == 1
    provenance = raw["provenance"]
    assert provenance["aggregation"] == "single run per-file sums and max case"
    runs = provenance["runs"]
    assert len(runs) == 1
    assert runs[0]["run_id"] == "52291736111"
    assert runs[0]["git_sha"] == "e8ff4f84a2943b4901058d9ec95448eb7592b35c"
    assert runs[0]["shard_count"] == 12
    assert runs[0]["work_s_total"] == 652.239
    assert runs[0]["max_case_s"] == 36.876
    selection = provenance["selection"]
    assert selection["files"] == 142
    assert selection["nodeids"] == 1530
    assert selection["digest"] == "a2bf6caee73b1bcbc8e0481278ba9350b9b438bf40ec404d85c0c6f68fa8fad5"
    assert selection["counts"]["passed"] == 1530
    assert selection["counts"]["not_run"] == 0
    assert "generated_at" not in raw and "generated_at" not in provenance
    files = raw["files"]
    assert len(files) == 142
    for path, entry in files.items():
        assert path.endswith(".py")
        assert set(entry) == {"work_s", "max_case_s", "needs_db", "needs_rg"}
        for key in ("work_s", "max_case_s"):
            value = entry[key]
            assert isinstance(value, (int, float)) and not isinstance(value, bool)
            assert value > 0
            assert value == round(value, 3)
        assert entry["work_s"] >= entry["max_case_s"]
        assert isinstance(entry["needs_db"], bool)
        assert isinstance(entry["needs_rg"], bool)
    assert sum(float(entry["work_s"]) for entry in files.values()) == pytest.approx(652.239)
    assert max(float(entry["max_case_s"]) for entry in files.values()) == pytest.approx(36.876)


def test_default_durations_is_cwd_independent_and_deterministic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loaded = shard_plan.load_durations()
    assert len(loaded) == 142
    monkeypatch.chdir(tmp_path)
    again = shard_plan.load_durations()
    assert again == loaded
    files = sorted(loaded)
    explicit = shard_plan.plan_from_file(files, durations_path=shard_plan.DEFAULT_DURATIONS_PATH)
    default = shard_plan.plan_from_file(files)
    assert default == explicit
    assert shard_plan.plan_json(default) == shard_plan.plan_json(explicit)


def test_checked_in_profile_plans_measured_wave_selection_with_bounded_fanout() -> None:
    loaded = shard_plan.load_durations()
    files = sorted(loaded)
    plan = shard_plan.plan_from_file(files)
    shard_plan.validate_plan(plan, files)
    uniform = shard_plan.plan_shards(files)
    assert uniform["shard_count"] == 1
    assert plan["shard_count"] == 14
    assert plan["selection_count"] == len(files) == 142
    assert sum(len(shard["files"]) for shard in plan["shards"]) == plan["selection_count"]
    assert sorted(_all_shard_files(plan)) == sorted(files)
    assert plan["predicted_work_s"] == pytest.approx(
        sum(entry["work_s"] for entry in loaded.values())
    )
    assert plan["predicted_work_s"] > uniform["predicted_work_s"]
    assert plan["predicted_wall_s"] < uniform["predicted_wall_s"]
    assert plan["max_case_s"] == pytest.approx(36.876, abs=0.001)
    assert plan["slowest_shard_s"] == pytest.approx(36.876, abs=0.001)
    assert plan["predicted_wall_s"] == pytest.approx(124.945, abs=0.001)
    assert plan["max_case_s"] <= shard_plan.MAX_CASE_CAP_S
    assert plan["within_max_case_cap"] is True
    assert plan["within_budget"] is False
    isolated = next(
        shard
        for shard in plan["shards"]
        if "scripts/tests/test_land_precheck_clean.py" in shard["files"]
    )
    assert isolated["files"] == ["scripts/tests/test_land_precheck_clean.py"]
    eleven = shard_plan.plan_from_file(files, requested_shards=11)
    assert eleven["predicted_wall_s"] > plan["predicted_wall_s"]
    requested = shard_plan.plan_from_file(files, requested_shards=7)
    assert requested["shard_count"] == 7
    assert requested["predicted_wall_s"] > shard_plan.TARGET_WALL_S
    assert shard_plan.plan_json(requested) == shard_plan.plan_json(
        shard_plan.plan_from_file(files, requested_shards=7)
    )


def test_checked_in_profile_shards_need_no_postgres() -> None:
    loaded = shard_plan.load_durations()
    files = sorted(loaded)
    plan = shard_plan.plan_from_file(files)
    assert all(not shard["needs_db"] for shard in plan["shards"])


def test_a_single_case_over_thirty_seconds_is_isolated_within_the_case_cap() -> None:
    files = ["slow.py", "a.py", "b.py"]
    durations = {"slow.py": 31.0, "a.py": 5.0, "b.py": 5.0}
    plan = shard_plan.plan_shards(
        files,
        durations=durations,
        max_cases={"slow.py": 31.0},
        max_case_cap_s=50.0,
    )
    slow = next(shard for shard in plan["shards"] if "slow.py" in shard["files"])
    assert slow["files"] == ["slow.py"]
    assert plan["max_case_s"] == pytest.approx(31.0)
    assert plan["within_max_case_cap"] is True


def test_loadfile_floor_keeps_heavy_file_work_off_extra_serial_load() -> None:
    files = ["heavy.py", *(f"f{index}.py" for index in range(30))]
    durations = {"heavy.py": 40.0}
    durations.update({f"f{index}.py": 5.0 for index in range(30)})
    plan = shard_plan.plan_shards(files, durations=durations, requested_shards=4)
    heavy = next(shard for shard in plan["shards"] if "heavy.py" in shard["files"])
    assert heavy["files"] == ["heavy.py"], heavy
    assert all(shard["files"] for shard in plan["shards"])


def test_cli_default_durations_uses_checked_in_profile(
    capsys: pytest.CaptureFixture[str],
) -> None:
    loaded = shard_plan.load_durations()
    chosen = sorted(loaded, key=lambda path: (-float(loaded[path]["work_s"]), path))[:5]
    selection = _selection(tuple(chosen))

    def fail_run(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError("--shard-plan must not spend a child")

    code = verify_changed.main(
        ["--shard-plan", "--base", "HEAD"],
        run=fail_run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    data = json.loads(capsys.readouterr().out)
    expected = shard_plan.plan_from_file(chosen)
    assert code == 0
    assert data == expected
    assert data["predicted_work_s"] == pytest.approx(
        sum(float(loaded[path]["work_s"]) for path in chosen)
    )
    assert data["predicted_work_s"] > len(chosen)
