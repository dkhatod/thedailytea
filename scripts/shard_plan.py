"""Collection-aware, duration-weighted LPT shard planning for the CI test matrix.

The plan is pure arithmetic over the selection's files and stored timings: no collection, no child,
no lake write. `plan_shards` turns selected test files plus stored per-file durations, heavy
max-case weights and measured collection cost into one JSON-ready plan for every matrix shard:

    {
      "shards": [{"index": 0, "files": [...], "weight_s": 42.0,
                  "needs_db": true, "needs_rg": false}],
      "predicted_work_s": ...,
      "predicted_collection_s": ...,
      "predicted_wall_s": ...,
      "slowest_shard_s": ...,
      "selection_count": ...,
      "max_case_s": ...
    }

The partition is greedy longest-processing-time (LPT): files sorted by descending work weight are
assigned to the least-loaded shard, so known weights balance the slowest shard. Every selected file
appears exactly once, shards are pairwise disjoint, and the union equals the selection; the planner
validates that before returning and `validate_plan` lets a falsifier check the same invariant on any
plan. Files with a max single-case weight above `max_case_cap_s` (or named in `heavy_files`) are
isolated in their own shard so one dominant case cannot drag another file's shard over the wall
budget, and a single case over 30 s gets its own shard even below the cap.

Stored timings accepted by `durations` and `load_durations` are either a flat mapping of file to
work seconds, or `{"files": {path: {...}}}` where each entry may carry `work_s` / `weight_s` /
`s`, `max_case_s`, `needs_db` and `needs_rg`. A file with no stored weight gets the average known
weight (pytest-split's unknown-file rule); an empty timing store uses 1 s. A file with no stored
max-case weight uses its work weight, a conservative bound.

Wall arithmetic follows the measured wave run 52261598234 model:
`base + collection_shard + slowest_shard`, where
`base = plan 23 s + plan-to-worker gap 6 s + average shard setup 32.75 s + last-blocking-to-
aggregate gap 7 s + aggregate 10 s = 78.75 s`, per-shard collection is fixed plus the linear
collection cost split across K, and
`slowest_shard = max(max_case, beta * max_shard_work / eta)` with the measured effective
throughput eta 1.76 and beta 1.25 for K >= 2 (1 for K == 1). The shard count K is the smallest
1..16 meeting the wall target (or the requested count clamped to 1..16); an unmeasured selection
or one whose measured work is below `SMALL_SELECTION_WORK_S` stays K=1, an unmeetable budget
chooses the max-case plateau when present, and otherwise stops adding shards once the next shard
buys less than `MIN_WALL_GAIN_S`. When the target is missed or the max case is over the case cap,
`within_budget` is false rather than reporting a green plan.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

ETA = 1.76
BETA = 1.25
PLAN_S = 23.0
PLAN_GAP_S = 6.0
SETUP_S = 32.75
TAIL_GAP_S = 7.0
AGGREGATE_S = 10.0
BASE_OVERHEAD_S = PLAN_S + PLAN_GAP_S + SETUP_S + TAIL_GAP_S + AGGREGATE_S
COLLECT_FIXED_S = 8.0
COLLECTION_PER_FILE_S = 0.13
TARGET_WALL_S = 120.0
MIN_WALL_GAIN_S = 7.0
SMALL_SELECTION_WORK_S = 2.0 * SETUP_S
MIN_SHARDS = 1
MAX_SHARDS = 16
MAX_CASE_CAP_S = 50.0
HEAVY_CASE_S = 30.0
DEFAULT_FILE_WEIGHT_S = 1.0
DEFAULT_DURATIONS_PATH = Path("backend/tests/test-durations.json")


class ShardPlanError(ValueError):
    """The shard plan or its stored timing input violates the partition contract."""


@dataclass(frozen=True)
class FileTiming:
    """One file's stored weight: work seconds, optional max case, optional infrastructure traits."""

    work_s: float
    max_case_s: float | None = None
    needs_db: bool | None = None
    needs_rg: bool | None = None


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ShardPlanError(f"{label} must be a number, got {value!r}")
    number = float(value)
    if number < 0:
        raise ShardPlanError(f"{label} must be non-negative, got {number}")
    return number


def _normalize(value: Any, label: str) -> FileTiming:
    if isinstance(value, FileTiming):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return FileTiming(work_s=_number(value, label))
    if isinstance(value, Mapping):
        raw_work = value.get("work_s", value.get("weight_s", value.get("s")))
        if raw_work is None:
            raise ShardPlanError(f"{label} has no work_s/weight_s/s weight")
        raw_case = value.get("max_case_s")
        raw_db = value.get("needs_db")
        raw_rg = value.get("needs_rg")
        if raw_db is not None and not isinstance(raw_db, bool):
            raise ShardPlanError(f"{label}.needs_db must be boolean")
        if raw_rg is not None and not isinstance(raw_rg, bool):
            raise ShardPlanError(f"{label}.needs_rg must be boolean")
        return FileTiming(
            work_s=_number(raw_work, f"{label}.work_s"),
            max_case_s=None if raw_case is None else _number(raw_case, f"{label}.max_case_s"),
            needs_db=raw_db,
            needs_rg=raw_rg,
        )
    raise ShardPlanError(f"{label} must be seconds or a timing object, got {value!r}")


def load_durations(
    path: Path | str | None = None,
    *,
    root: Path = ROOT,
) -> dict[str, float | Mapping[str, Any]]:
    """Read stored per-file timings from JSON; a missing default file is an empty store."""
    candidate = Path(path) if path is not None else root / DEFAULT_DURATIONS_PATH
    if path is not None and not candidate.is_absolute():
        candidate = root / candidate
    if not candidate.is_file():
        return {}
    try:
        data = json.loads(candidate.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ShardPlanError(f"cannot read durations {candidate}: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ShardPlanError(f"durations {candidate} must be a JSON object")
    raw_files = data.get("files", data)
    if not isinstance(raw_files, Mapping):
        raise ShardPlanError(f"durations {candidate} files must be a JSON object")
    return dict(raw_files)


def validate_plan(plan: Mapping[str, Any], selection: Sequence[str]) -> None:
    """Refuse a plan whose shards do not cover the selection exactly once, pairwise disjointly."""
    expected = tuple(dict.fromkeys(selection))
    shards = plan.get("shards")
    if not isinstance(shards, list):
        raise ShardPlanError("plan shards must be a list")
    seen: set[str] = set()
    listed = 0
    for position, shard in enumerate(shards):
        if not isinstance(shard, Mapping) or shard.get("index") != position:
            raise ShardPlanError(f"shard index must be contiguous from 0 at position {position}")
        shard_files = shard.get("files")
        if not isinstance(shard_files, list) or not all(isinstance(f, str) for f in shard_files):
            raise ShardPlanError(f"shard {position} files must be a list of paths")
        for path in shard_files:
            if path in seen:
                raise ShardPlanError(
                    f"duplicate file in shard plan (each file exactly once): {path}"
                )
            seen.add(path)
            listed += 1
    wanted = set(expected)
    missing = sorted(wanted - seen)
    extra = sorted(seen - wanted)
    if missing or extra:
        raise ShardPlanError(
            f"shard union differs from selection: missing {missing or []}, extra {extra or []}"
        )
    if listed != len(expected) or plan.get("selection_count") != len(expected):
        raise ShardPlanError(
            f"selection count {plan.get('selection_count')} does not match "
            f"{len(expected)} expected file(s)"
        )


def _flags_for(
    path: str,
    timing: FileTiming,
    *,
    db_files: set[str] | None,
    rg_files: set[str] | None,
) -> tuple[bool, bool]:
    needs_db = (
        path in db_files
        if db_files is not None
        else (timing.needs_db if timing.needs_db is not None else True)
    )
    needs_rg = (
        path in rg_files
        if rg_files is not None
        else (timing.needs_rg if timing.needs_rg is not None else True)
    )
    return needs_db, needs_rg


def _empty_plan(target_wall_s: float, max_case_cap_s: float | None) -> dict[str, Any]:
    return {
        "shards": [],
        "shard_count": 0,
        "predicted_work_s": 0.0,
        "predicted_collection_s": 0.0,
        "predicted_wall_s": 0.0,
        "slowest_shard_s": 0.0,
        "selection_count": 0,
        "max_case_s": 0.0,
        "max_case_cap_s": max_case_cap_s,
        "within_max_case_cap": True,
        "target_wall_s": float(target_wall_s),
        "within_budget": True,
    }


def _partition(
    selection: tuple[str, ...],
    weights: Mapping[str, float],
    flags: Mapping[str, tuple[bool, bool]],
    isolated: tuple[str, ...],
    k: int,
) -> list[dict[str, Any]]:
    heavy_shards = min(len(isolated), k)
    shard_files: list[list[str]] = [[] for _ in range(k)]
    for position in range(heavy_shards):
        shard_files[position].append(isolated[position])
    heavy_set = set(isolated[:heavy_shards])
    remaining = [path for path in selection if path not in heavy_set]
    available = list(range(heavy_shards, k)) or list(range(k))

    def projected(index: int, extra: str) -> tuple[float, float, int]:
        candidate = (*shard_files[index], extra)
        work = sum(weights[item] for item in candidate)
        floor = max(weights[item] for item in candidate)
        return max(floor, BETA * work / ETA), work, index

    ordered = sorted(remaining, key=lambda path: (-weights[path], path))
    for path in ordered:
        shard_files[min(available, key=lambda index: projected(index, path))].append(path)
    return [
        {
            "index": index,
            "files": sorted(shard_files[index]),
            "weight_s": round(sum(weights[path] for path in shard_files[index]), 3),
            "needs_db": any(flags[path][0] for path in shard_files[index]),
            "needs_rg": any(flags[path][1] for path in shard_files[index]),
        }
        for index in range(k)
    ]


def _wall_for(
    shards: Sequence[Mapping[str, Any]],
    *,
    weights: Mapping[str, float],
    max_case_s: float,
    collection_total_s: float,
    k: int,
) -> tuple[float, float, float]:
    collection_shard = COLLECT_FIXED_S + max(collection_total_s - COLLECT_FIXED_S, 0.0) / k
    beta = 1.0 if k == 1 else BETA
    max_shard_work = max(
        (sum(weights[path] for path in shard["files"]) for shard in shards),
        default=0.0,
    )
    slowest = max(max_case_s, beta * max_shard_work / ETA)
    wall = BASE_OVERHEAD_S + collection_shard + slowest
    return round(collection_shard, 3), round(slowest, 3), round(wall, 3)


def plan_shards(
    files: Sequence[str],
    *,
    durations: Mapping[str, float | Mapping[str, Any]] | None = None,
    max_cases: Mapping[str, float] | None = None,
    heavy_files: Sequence[str] = (),
    db_files: Sequence[str] | None = None,
    rg_files: Sequence[str] | None = None,
    collection_s: float | None = None,
    requested_shards: int | None = None,
    target_wall_s: float = TARGET_WALL_S,
    max_case_cap_s: float | None = MAX_CASE_CAP_S,
) -> dict[str, Any]:
    """Plan shard files, work weights, flags and the collection-aware wall for a selection."""
    selection = tuple(dict.fromkeys(files))
    target = _number(target_wall_s, "target_wall_s")
    cap = None if max_case_cap_s is None else _number(max_case_cap_s, "max_case_cap_s")
    if not selection:
        return _empty_plan(target, cap)
    raw = durations or {}
    timings: dict[str, FileTiming] = {}
    all_weights: list[float] = []
    for path, value in raw.items():
        timing = _normalize(value, f"durations[{path!r}]")
        timings[str(path)] = timing
        all_weights.append(timing.work_s)
    known_selected = [timings[path].work_s for path in selection if path in timings]
    if known_selected:
        unknown_weight = sum(known_selected) / len(known_selected)
    elif all_weights:
        unknown_weight = sum(all_weights) / len(all_weights)
    else:
        unknown_weight = DEFAULT_FILE_WEIGHT_S
    weights: dict[str, float] = {}
    cases: dict[str, float] = {}
    flags: dict[str, tuple[bool, bool]] = {}
    db_set = None if db_files is None else {str(path) for path in db_files}
    rg_set = None if rg_files is None else {str(path) for path in rg_files}
    explicit_cases = (
        None
        if max_cases is None
        else {
            str(path): _number(value, f"max_cases[{path!r}]") for path, value in max_cases.items()
        }
    )
    for path in selection:
        timing = timings.get(path)
        weight = timing.work_s if timing is not None else unknown_weight
        weights[path] = weight
        if explicit_cases is not None and path in explicit_cases:
            case = explicit_cases[path]
        elif timing is not None and timing.max_case_s is not None:
            case = timing.max_case_s
        else:
            case = weight
        cases[path] = case
        flags[path] = _flags_for(
            path,
            timing or FileTiming(weight),
            db_files=db_set,
            rg_files=rg_set,
        )
    max_case_s = max(cases.values())
    explicit_heavy = {str(path) for path in heavy_files} & set(selection)
    heavy = [
        path
        for path in selection
        if path in explicit_heavy
        or (cap is not None and cases[path] > cap)
        or cases[path] > HEAVY_CASE_S
    ]
    heavy_sorted = tuple(sorted(heavy, key=lambda path: (-cases[path], -weights[path], path)))
    if len(heavy_sorted) >= MAX_SHARDS:
        isolated_pool = heavy_sorted[: MAX_SHARDS - 1]
    else:
        isolated_pool = heavy_sorted
    isolated_set = set(isolated_pool)
    remaining_after_heavy = [path for path in selection if path not in isolated_set]
    isolation_min = len(isolated_pool) + (1 if remaining_after_heavy else 0)
    isolation_min = max(MIN_SHARDS, min(MAX_SHARDS, isolation_min))
    collection_total = (
        _number(collection_s, "collection_s")
        if collection_s is not None
        else COLLECT_FIXED_S + COLLECTION_PER_FILE_S * len(selection)
    )
    measured = any(path in timings for path in selection)
    total_work = sum(weights.values())
    if requested_shards is not None:
        if isinstance(requested_shards, bool) or not isinstance(requested_shards, int):
            raise ShardPlanError(f"requested_shards must be an integer, got {requested_shards!r}")
        k = max(MIN_SHARDS, min(MAX_SHARDS, requested_shards))
        if isolated_pool and k < isolation_min:
            k = isolation_min
        candidates = [k]
    elif not measured or (total_work <= SMALL_SELECTION_WORK_S and not isolated_pool):
        candidates = [MIN_SHARDS]
    else:
        upper = min(MAX_SHARDS, max(MIN_SHARDS, len(selection)))
        upper = max(upper, isolation_min)
        candidates = list(range(isolation_min, upper + 1))
        if not candidates:
            candidates = [min(MAX_SHARDS, max(MIN_SHARDS, len(selection)))]
    plans: list[dict[str, Any]] = []
    plateau_candidate: dict[str, Any] | None = None
    for k in candidates:
        shards = _partition(selection, weights, flags, isolated_pool, k)
        collect_shard, slowest, wall = _wall_for(
            shards,
            weights=weights,
            max_case_s=max_case_s,
            collection_total_s=collection_total,
            k=k,
        )
        within_cap = cap is None or max_case_s <= cap
        beta = 1.0 if k == 1 else BETA
        max_shard_work = max(
            (sum(weights[path] for path in shard["files"]) for shard in shards), default=0.0
        )
        at_plateau = beta * max_shard_work / ETA <= max_case_s
        plan = {
            "shards": shards,
            "shard_count": k,
            "predicted_work_s": round(sum(weights.values()), 3),
            "predicted_collection_s": collect_shard,
            "predicted_wall_s": wall,
            "slowest_shard_s": slowest,
            "selection_count": len(selection),
            "max_case_s": round(max_case_s, 3),
            "max_case_cap_s": cap,
            "within_max_case_cap": within_cap,
            "target_wall_s": target,
            "within_budget": wall <= target and within_cap,
        }
        validate_plan(plan, selection)
        plans.append(plan)
        if at_plateau and plateau_candidate is None:
            plateau_candidate = plan
    if not plans:
        raise ShardPlanError("no shard plan could be built")
    if requested_shards is not None:
        return plans[0]
    for plan in plans:
        if plan["within_budget"]:
            return plan
    if plateau_candidate is not None:
        return plateau_candidate
    for current, following in pairwise(plans):
        if current["predicted_wall_s"] - following["predicted_wall_s"] < MIN_WALL_GAIN_S:
            return current
    return plans[-1]


def plan_from_file(
    files: Sequence[str],
    *,
    durations_path: Path | str | None = None,
    root: Path = ROOT,
    requested_shards: int | None = None,
    collection_s: float | None = None,
    target_wall_s: float = TARGET_WALL_S,
    max_case_cap_s: float | None = MAX_CASE_CAP_S,
) -> dict[str, Any]:
    """Plan one selection from the stored timings file (missing default file means no timings)."""
    return plan_shards(
        files,
        durations=load_durations(durations_path, root=root),
        requested_shards=requested_shards,
        collection_s=collection_s,
        target_wall_s=target_wall_s,
        max_case_cap_s=max_case_cap_s,
    )


def plan_json(plan: Mapping[str, Any]) -> str:
    """The one JSON rendering the CLI prints; sorted keys keep the output diffable."""
    return json.dumps(plan, indent=1, sort_keys=True)
