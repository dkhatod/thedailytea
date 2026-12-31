"""The CI plan contract: fail-open path gates, one selection, shard matrix and predictions.

The plan job in verify.yml runs verify-changed once with --ci-plan. This module turns the two
selections and the changed-path diff into validated booleans for the path-gated jobs, the shard
matrix for backend-test, and one JSON manifest for the telemetry merge step. Only a
pull_request diff is classified; every other event, an empty/unknown/mixed diff, or a classifier
error keeps every gate on (fail-open), and the selection invariant can only turn a boolean on,
never off.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import shard_plan  # noqa: E402  # pyrefly: ignore[missing-import]

from tools.test_visibility import install_plan  # noqa: E402  # pyrefly: ignore[missing-import]

DOC_ONLY = "doc-only"
SELECTED = "selected"
FALLBACK = "fallback"
MODES = (SELECTED, FALLBACK, DOC_ONLY)
BOOLEANS = (
    "needs_backend",
    "needs_frontend",
    "needs_e2e",
    "needs_docker_boot",
    "needs_env_matrix",
    "needs_static",
    "needs_security",
    "needs_drills",
)
PREDICTIONS = (
    "shard_count",
    "predicted_work_s",
    "predicted_collection_s",
    "predicted_wall_s",
    "slowest_shard_s",
    "max_case_s",
    "within_budget",
    "within_max_case_cap",
    "selection_count",
)
SELECTION_ENV = "VERIFY_SELECTION"
DIFF_SELECTION = "diff"
PROFILE_SELECTION = "profile"


class SelectionError(ValueError):
    """The requested CI selection input is invalid or forbidden for this event."""


def _requested_selection(raw: str, event_name: str) -> str:
    """Whitelist the dispatch-only selection input; empty keeps the diff selection."""
    if raw == "":
        return DIFF_SELECTION
    if raw != PROFILE_SELECTION:
        raise SelectionError(f"invalid selection input {raw!r}; allowed values are '' or 'profile'")
    if event_name != "workflow_dispatch":
        raise SelectionError(
            f"selection={raw!r} is only allowed on workflow_dispatch (event={event_name!r})"
        )
    return PROFILE_SELECTION


def profile_selection(root: Path = ROOT) -> tuple[str, ...]:
    """The tracked durations profile's exact test-file selection, validated on this tree."""
    try:
        files = shard_plan.load_durations(root=root)
    except shard_plan.ShardPlanError as exc:
        raise SelectionError(f"profile selection unavailable: {exc}") from exc
    if not files:
        raise SelectionError("profile selection unavailable: stored durations profile is empty")
    paths = tuple(str(path) for path in files)
    for path in paths:
        candidate = Path(path)
        if not path or candidate.is_absolute() or ".." in candidate.parts:
            raise SelectionError(f"profile selection has an invalid test path: {path!r}")
        if not (root / candidate).is_file():
            raise SelectionError(f"profile selection test file is missing: {path}")
    return paths


def profile_found(base: str | None, *, root: Path = ROOT) -> Any:
    """The profile dispatch's found selection without spending the impact diff."""
    from tools.test_visibility.selection import Selection

    tests = profile_selection(root)
    return Selection(
        base=base or "",
        changed=(),
        tests=tests,
        universe=len(tests),
        importers=0,
        rule="profile",
    )


def empty_found(base: str | None) -> Any:
    """An empty found selection for a profile dispatch whose path gates fail open."""
    from tools.test_visibility.selection import Selection

    return Selection(base=base or "", changed=(), tests=(), universe=0, importers=0)


def _bool_word(value: bool) -> str:
    return "true" if value else "false"


def _is_doc(path: str) -> bool:
    if path.startswith("docs/") or path.endswith(".md"):
        return True
    return "/" not in path and (path.startswith("README") or path.startswith("LICENSE"))


def path_gates(event_name: str, changed: Sequence[str] | None) -> dict[str, bool]:
    """Path -> job booleans, fail-open on non-PR events, empty/unknown diffs and errors."""
    keys = BOOLEANS
    if event_name != "pull_request":
        return dict.fromkeys(keys, True)
    if not changed:
        return dict.fromkeys(keys, True)
    paths = [str(path) for path in changed]
    if all(_is_doc(path) for path in paths):
        return {
            "needs_backend": False,
            "needs_frontend": False,
            "needs_e2e": False,
            "needs_docker_boot": False,
            "needs_env_matrix": False,
            "needs_static": True,
            "needs_security": True,
            "needs_drills": False,
        }
    non_doc = [path for path in paths if not _is_doc(path)]
    if non_doc and all(path.startswith("frontend/") for path in non_doc):
        return {
            "needs_backend": False,
            "needs_frontend": True,
            "needs_e2e": True,
            "needs_docker_boot": False,
            "needs_env_matrix": False,
            "needs_static": True,
            "needs_security": True,
            "needs_drills": False,
        }
    return dict.fromkeys(keys, True)


def _shard_needs_frontend(files: Sequence[str]) -> bool:
    return any(
        test in install_plan.FRONTEND_TEST_FILES
        or test.startswith(install_plan.FRONTEND_TEST_PREFIXES)
        for test in files
    )


def _compact_shards(full_plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "index": shard["index"],
            "files": list(shard["files"]),
            "weight_s": shard["weight_s"],
            "needs_db": shard["needs_db"],
            "needs_rg": shard["needs_rg"],
            "needs_frontend": _shard_needs_frontend(shard["files"]),
        }
        for shard in full_plan["shards"]
    ]


def _placeholder(index: int, key: str, needs_frontend: bool = False) -> dict[str, Any]:
    return {
        "index": index,
        "files": [],
        "weight_s": 0.0,
        "needs_db": False,
        "needs_rg": False,
        "needs_frontend": needs_frontend,
        key: True,
    }


def _prediction(full_plan: dict[str, Any] | None) -> dict[str, Any]:
    if full_plan is None:
        return {
            "shard_count": 1,
            "predicted_work_s": 0.0,
            "predicted_collection_s": 0.0,
            "predicted_wall_s": 0.0,
            "slowest_shard_s": 0.0,
            "max_case_s": 0.0,
            "within_budget": False,
            "within_max_case_cap": False,
            "selection_count": 0,
        }
    return {key: full_plan.get(key) for key in PREDICTIONS}


def build_plan(
    found_python: Any,
    found_frontend: Any,
    route: Callable[[Any], str],
    *,
    event_name: str = "pull_request",
    changed: Sequence[str] | None = None,
    base: str | None = None,
    ci_shards: int | None = None,
    durations_path: Path | str | None = None,
    root: Path = ROOT,
    selection: str = "",
) -> dict[str, Any]:
    """One plan manifest: path gates overridden only upward, shards and predictions."""
    requested_selection = _requested_selection(selection, event_name)
    if requested_selection == PROFILE_SELECTION:
        found_python = replace(
            found_python,
            tests=profile_selection(root),
            fallback="",
            rule="profile",
        )
    needs = path_gates(event_name, changed)
    py_kind = route(found_python)
    fe_kind = route(found_frontend)
    install = install_plan.plan_for(found_python, found_frontend, route)
    if py_kind != "doc-only":
        needs["needs_backend"] = True
    if fe_kind != "doc-only" or install.needs_frontend:
        needs["needs_frontend"] = True
    mode = (SELECTED if py_kind == "selected" else FALLBACK) if needs["needs_backend"] else DOC_ONLY
    full_plan: dict[str, Any] | None = None
    shards: list[dict[str, Any]]
    error = ""
    if mode == SELECTED:
        try:
            full_plan = shard_plan.plan_from_file(
                found_python.tests,
                durations_path=durations_path,
                root=root,
                requested_shards=ci_shards,
            )
            shards = _compact_shards(full_plan)
        except Exception as exc:  # why: planner failure falls back to whole suite · ci-shard-wiring
            error = f"{type(exc).__name__}: {exc}"
            mode = FALLBACK
            shards = [_placeholder(0, "fallback", install.needs_frontend)]
    elif mode == FALLBACK:
        shards = [_placeholder(0, "fallback", install.needs_frontend)]
    else:
        shards = [_placeholder(0, "noop", install.needs_frontend)]
    return {
        "schema": 1,
        "base": base,
        "event": event_name,
        "selection": requested_selection,
        "mode": mode,
        "needs": {key: bool(needs[key]) for key in BOOLEANS},
        "needs_webkit": bool(install.needs_webkit),
        "shards": shards,
        "shard_plan": full_plan,
        "prediction": _prediction(full_plan),
        "install_reason": install.reason,
        "plan_error": error,
    }


def output_lines(plan: dict[str, Any]) -> list[str]:
    """The exact GITHUB_OUTPUT lines; compact shards JSON on one line for fromJSON."""
    lines = [f"mode={plan['mode']}"]
    lines += [f"{key}={_bool_word(plan['needs'][key])}" for key in BOOLEANS]
    lines.append(f"needs_webkit={_bool_word(plan['needs_webkit'])}")
    lines.append("shards=" + json.dumps(plan["shards"], separators=(",", ":"), sort_keys=True))
    for key in PREDICTIONS:
        value = plan["prediction"].get(key)
        lines.append(f"{key}={_bool_word(value) if isinstance(value, bool) else value}")
    return lines


def _env_shards() -> int | None:
    raw = os.environ.get("CI_SHARDS", "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        print(f"ci plan: ignoring non-integer CI_SHARDS={raw!r}", file=sys.stderr)
        return None


def run_ci_plan(
    found_python: Any,
    found_frontend: Any,
    route: Callable[[Any], str],
    *,
    base: str | None = None,
    plan_out: str | Path | None = None,
    root: Path = ROOT,
    out: Any = None,
) -> int:
    """Print the GitHub output lines, optionally write the manifest, and return 0."""
    out = out or sys.stdout
    event_name = os.environ.get("EVENT_NAME", "pull_request") or "pull_request"
    changed: Sequence[str] | None = None
    if base and event_name == "pull_request":
        try:
            from tools.test_visibility import obligations

            changed = obligations.changed_paths(root, base)
        except Exception as exc:
            print(
                f"ci plan: diff unavailable ({type(exc).__name__}: {exc}); gates stay true",
                file=sys.stderr,
            )
            changed = None
    try:
        plan = build_plan(
            found_python,
            found_frontend,
            route,
            event_name=event_name,
            changed=changed,
            base=base,
            ci_shards=_env_shards(),
            root=root,
            selection=os.environ.get(SELECTION_ENV, ""),
        )
    except SelectionError as exc:
        print(f"ci plan: {exc}", file=sys.stderr)
        return 2
    print(f"selection install plan: {plan['install_reason']}", file=sys.stderr)
    print(
        f"ci plan: mode={plan['mode']} selection={plan['selection']} event={event_name} booleans="
        + ",".join(f"{key}={_bool_word(plan['needs'][key])}" for key in BOOLEANS),
        file=sys.stderr,
    )
    if plan["plan_error"]:
        print(
            f"ci plan: planner error, falling back to whole suite: {plan['plan_error']}",
            file=sys.stderr,
        )
    if plan_out is not None:
        path = Path(plan_out)
        if not path.is_absolute():
            path = root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(plan, indent=1, sort_keys=True), encoding="utf-8")
    for line in output_lines(plan):
        print(line, file=out)
    return 0


def path_gate_cli(
    argv: Sequence[str] | None = None,
    *,
    root: Path = ROOT,
    out: Any = None,
) -> int:
    """Print one path-gate boolean for a job that must start before the plan finishes."""
    parser = argparse.ArgumentParser(description="Print one CI path-gate boolean")
    parser.add_argument("--gate", required=True, choices=BOOLEANS)
    parser.add_argument("--event", required=True)
    parser.add_argument("--base", default="")
    args = parser.parse_args(argv)
    changed: Sequence[str] | None = None
    if args.event == "pull_request" and args.base:
        try:
            from tools.test_visibility import obligations

            changed = obligations.changed_paths(root, args.base)
        except Exception as exc:
            print(
                f"ci path-gate: diff unavailable ({type(exc).__name__}: {exc}); gate stays true",
                file=sys.stderr,
            )
            changed = None
    print(_bool_word(path_gates(args.event, changed)[args.gate]), file=out or sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(path_gate_cli())
