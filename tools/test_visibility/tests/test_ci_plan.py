"""CI plan: fail-open path gates, shard matrix, predictions and manifest output."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(REPO / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO / "scripts"))

from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402

from tools.test_visibility import ci_plan  # noqa: E402


def _selection(
    tests: tuple[str, ...] = ("backend/tests/test_x.py",),
    changed: tuple[str, ...] = ("backend/app/core/x.py",),
    *,
    fallback: str = "",
) -> Selection:
    return Selection(
        base="HEAD",
        changed=changed,
        tests=tests,
        universe=10,
        importers=1,
        rule="imports",
        fallback=fallback,
    )


def _no_fe() -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_docs_only_pr_skips_backend_frontend_e2e_docker_env_and_drills() -> None:
    gates = ci_plan.path_gates("pull_request", ["docs/tooling.md", "README.md"])
    assert gates["needs_backend"] is False
    assert gates["needs_frontend"] is False
    assert gates["needs_e2e"] is False
    assert gates["needs_docker_boot"] is False
    assert gates["needs_env_matrix"] is False
    assert gates["needs_drills"] is False
    assert gates["needs_static"] is True and gates["needs_security"] is True


def test_frontend_only_pr_runs_frontend_and_e2e_but_not_backend_or_docker() -> None:
    gates = ci_plan.path_gates("pull_request", ["frontend/src/lib/a.ts", "docs/tooling.md"])
    assert gates["needs_frontend"] is True and gates["needs_e2e"] is True
    assert gates["needs_backend"] is False
    assert gates["needs_docker_boot"] is False and gates["needs_env_matrix"] is False
    assert gates["needs_drills"] is False
    assert gates["needs_static"] is True and gates["needs_security"] is True


@pytest.mark.parametrize(
    "event,changed",
    [
        ("workflow_dispatch", ["docs/tooling.md"]),
        ("push", ["docs/tooling.md"]),
        ("pull_request", []),
        ("pull_request", None),
        ("pull_request", ["backend/app/core/x.py", "docs/tooling.md"]),
        ("pull_request", ["pyproject.toml"]),
        ("pull_request", ["frontend/src/a.ts", "backend/app/x.py"]),
        ("pull_request", ["unknown/path.txt"]),
    ],
)
def test_fail_open_event_empty_unknown_mixed_and_config_diffs_keep_all_gates_true(
    event: str, changed: list[str] | None
) -> None:
    gates = ci_plan.path_gates(event, changed)
    assert all(gates.values()) is True, gates


def test_selection_invariant_only_turns_booleans_on() -> None:
    doc_plan = ci_plan.build_plan(
        _selection(tests=(), changed=()),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["docs/tooling.md"],
    )
    assert doc_plan["mode"] == "doc-only"
    assert doc_plan["needs"]["needs_backend"] is False
    selected = ci_plan.build_plan(
        _selection(),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["docs/tooling.md"],
    )
    assert selected["needs"]["needs_backend"] is True
    assert selected["mode"] == "selected"


def test_selected_route_emits_compact_shards_and_predictions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    durations = tmp_path / "durations.json"
    files = [f"backend/tests/test_{i}.py" for i in range(4)]
    payload = {"files": {path: {"work_s": 10.0, "max_case_s": 2.0} for path in files}}
    durations.write_text(json.dumps(payload), encoding="utf-8")
    found = _selection(tests=tuple(files))
    plan = ci_plan.build_plan(
        found,
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["backend/app/core/x.py"],
        ci_shards=2,
        durations_path=durations,
    )
    assert plan["mode"] == "selected"
    assert len(plan["shards"]) == 2
    assert {p for s in plan["shards"] for p in s["files"]} == set(files)
    assert plan["prediction"]["shard_count"] == 2
    assert plan["shard_plan"] is not None
    lines = ci_plan.output_lines(plan)
    output = dict(line.split("=", 1) for line in lines)
    assert output["mode"] == "selected" and output["needs_backend"] == "true"
    compact = json.loads(output["shards"])
    assert [s["index"] for s in compact] == [0, 1]
    assert all(
        set(s) == {"index", "files", "weight_s", "needs_db", "needs_rg", "needs_frontend"}
        for s in compact
    )
    assert all("\n" not in line for line in lines)


def test_fallback_and_doc_only_emit_a_parseable_placeholder_shard() -> None:
    fallback = ci_plan.build_plan(
        _selection(tests=(), fallback="no importer"),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["backend/app/core/x.py"],
    )
    assert fallback["mode"] == "fallback"
    assert (
        json.loads(dict(line.split("=", 1) for line in ci_plan.output_lines(fallback))["shards"])[
            0
        ]["fallback"]
        is True
    )
    doc = ci_plan.build_plan(
        _selection(tests=(), changed=()),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["docs/tooling.md"],
    )
    assert doc["mode"] == "doc-only"
    assert (
        json.loads(dict(line.split("=", 1) for line in ci_plan.output_lines(doc))["shards"])[0][
            "noop"
        ]
        is True
    )


def test_planner_error_falls_back_instead_of_an_empty_matrix(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    plan = ci_plan.build_plan(
        _selection(),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["backend/app/core/x.py"],
        durations_path=bad,
    )
    assert plan["mode"] == "fallback"
    assert plan["plan_error"]
    assert (
        json.loads(dict(line.split("=", 1) for line in ci_plan.output_lines(plan))["shards"])[0][
            "fallback"
        ]
        is True
    )


def test_run_ci_plan_writes_manifest_and_output_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    out = tmp_path / "plan" / "plan.json"
    code = verify_changed.main(
        ["--base", "HEAD", "--ci-plan", "--plan-out", str(out)],
        select=lambda _root, _base: _selection(),
        select_fe=lambda _root, _base: _no_fe(),
    )
    assert code == 0
    assert out.is_file()
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["event"] == "workflow_dispatch"
    assert all(manifest["needs"].values()) is True
    captured = capsys.readouterr()
    assert "ci plan: mode=selected" in captured.err
    output = dict(line.split("=", 1) for line in captured.out.splitlines())
    assert output["mode"] == "selected" and "shards" in output


def _gha_equal(left: object, right: object) -> bool:
    """GitHub Actions loose equality: boolean true is 1 and string 'true' is NaN."""
    if not (isinstance(left, bool) or isinstance(right, bool)):
        return left == right

    def number(value: object) -> float | None:
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except ValueError:
                return None
        return None

    a, b = number(left), number(right)
    return a is not None and b is not None and a == b


def _gha_truth(expression: str, shard: dict[str, object], outputs: dict[str, str]) -> bool:
    expr = expression.strip()
    if expr.startswith("$" + "{{") and expr.endswith("}}"):
        expr = expr[3:-3].strip()
    for key, value in (
        (r"matrix\.shard\.needs_frontend", shard.get("needs_frontend", False)),
        (r"matrix\.shard\.needs_db", shard.get("needs_db", False)),
        (r"matrix\.shard\.needs_rg", shard.get("needs_rg", False)),
        (r"needs\.plan\.outputs\.needs_frontend", outputs.get("needs_frontend")),
    ):
        match = re.fullmatch(rf"{key}(?:\s*==\s*(\S+))?", expr)
        if match is None:
            continue
        literal = match.group(1)
        return bool(value) if literal is None else _gha_equal(value, yaml.safe_load(literal))
    raise AssertionError(f"unsupported workflow expression: {expression!r}")


def test_frontend_selected_shard_matches_workflow_boolean_condition(tmp_path: Path) -> None:
    frontend_test = "tools/test_visibility/tests/test_visibility_vitest_e2e.py"
    durations = tmp_path / "durations.json"
    durations.write_text(
        json.dumps({"files": {frontend_test: {"work_s": 10.0, "max_case_s": 2.0}}}),
        encoding="utf-8",
    )
    plan = ci_plan.build_plan(
        _selection(tests=(frontend_test,)),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["backend/app/core/x.py"],
        ci_shards=1,
        durations_path=durations,
    )
    assert plan["mode"] == "selected"
    output = dict(line.split("=", 1) for line in ci_plan.output_lines(plan))
    shards = json.loads(output["shards"])
    assert len(shards) == 1 and shards[0]["needs_frontend"] is True
    workflow = yaml.safe_load((REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["backend-test"]["steps"]
    conditional = [
        step for step in steps if "matrix.shard.needs_frontend" in str(step.get("if", ""))
    ]
    assert len(conditional) == 4, [step.get("name") or step.get("uses") for step in conditional]
    for step in conditional:
        expression = str(step["if"])
        assert _gha_truth(expression, shards[0], output) is True, (step.get("name"), expression)
        assert _gha_truth(expression, {"needs_frontend": False}, output) is False, expression

    def at(prefix: str) -> int:
        return next(
            index
            for index, step in enumerate(steps)
            if prefix in str(step.get("name") or step.get("uses") or "")
        )

    assert (
        at("actions/setup-node@")
        < at("Install frontend tree")
        < at("Install Chromium and WebKit")
        < at("Verify verify-changed selection install witness")
        < at("Run shard (observed)")
    )
    fallback_steps = workflow["jobs"]["backend-fallback"]["steps"]
    fallback_if = next(
        str(step.get("if"))
        for step in fallback_steps
        if "needs.plan.outputs.needs_frontend" in str(step.get("if", ""))
    )
    assert _gha_truth(fallback_if, shards[0], output) is True


def test_selected_shard_db_and_rg_setup_conditions_match_workflow(tmp_path: Path) -> None:
    db_file = "backend/tests/test_db.py"
    rg_file = "scripts/tests/test_need_rg.py"
    durations = tmp_path / "durations.json"
    durations.write_text(
        json.dumps(
            {
                "files": {
                    db_file: {
                        "work_s": 5.0,
                        "max_case_s": 1.0,
                        "needs_db": True,
                        "needs_rg": False,
                    },
                    rg_file: {
                        "work_s": 5.0,
                        "max_case_s": 1.0,
                        "needs_db": False,
                        "needs_rg": True,
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    plan = ci_plan.build_plan(
        _selection(tests=(db_file, rg_file)),
        _no_fe(),
        verify_changed.route,
        event_name="pull_request",
        changed=["backend/app/core/x.py"],
        ci_shards=2,
        durations_path=durations,
    )
    assert plan["mode"] == "selected"
    output = dict(line.split("=", 1) for line in ci_plan.output_lines(plan))
    shards = json.loads(output["shards"])
    db_shard = next(s for s in shards if db_file in s["files"])
    rg_shard = next(s for s in shards if rg_file in s["files"])
    assert db_shard["needs_db"] is True and db_shard["needs_rg"] is False
    assert rg_shard["needs_db"] is False and rg_shard["needs_rg"] is True
    workflow = yaml.safe_load((REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["backend-test"]["steps"]
    db_steps = [s for s in steps if "matrix.shard.needs_db" in str(s.get("if", ""))]
    rg_steps = [s for s in steps if "matrix.shard.needs_rg" in str(s.get("if", ""))]
    assert {s.get("name") for s in db_steps} == {
        "Start Postgres (DB shards)",
        "Create disposable test database",
        "Apply migrations to the disposable test database",
    }
    assert {s.get("name") for s in rg_steps} == {"Install ripgrep"}
    for step in db_steps:
        expression = str(step["if"])
        assert _gha_truth(expression, db_shard, output) is True, expression
        assert _gha_truth(expression, rg_shard, output) is False, expression
    for step in rg_steps:
        expression = str(step["if"])
        assert _gha_truth(expression, rg_shard, output) is True, expression
        assert _gha_truth(expression, db_shard, output) is False, expression
