"""CI plan: fail-open path gates, shard matrix, predictions and manifest output."""

from __future__ import annotations

import io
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

from tools.test_visibility import ci_plan, proc  # noqa: E402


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
    assert len(conditional) == 5, [step.get("name") or step.get("uses") for step in conditional]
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
        < at("Cache Playwright Chromium")
        < at("Install Chromium (verify-changed shard")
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
        "Pull Postgres image (DB shards)",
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


def _run_ci_plan(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    event: str,
    selection: str | None,
    found: Selection | None = None,
) -> tuple[int, Path, str]:
    monkeypatch.setenv("EVENT_NAME", event)
    if selection is None:
        monkeypatch.delenv("VERIFY_SELECTION", raising=False)
    else:
        monkeypatch.setenv("VERIFY_SELECTION", selection)
    out = tmp_path / "plan.json"
    stream = io.StringIO()
    code = ci_plan.run_ci_plan(
        found or _selection(),
        _no_fe(),
        verify_changed.route,
        base=None,
        plan_out=out,
        out=stream,
    )
    return code, out, stream.getvalue()


@pytest.mark.parametrize("selection", [None, ""])
def test_default_workflow_dispatch_keeps_the_diff_based_plan(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, selection: str | None
) -> None:
    code, out, stdout = _run_ci_plan(
        monkeypatch, tmp_path, event="workflow_dispatch", selection=selection
    )
    assert code == 0
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["selection"] == "diff"
    assert manifest["event"] == "workflow_dispatch"
    assert manifest["mode"] == "selected"
    assert manifest["prediction"]["selection_count"] == 1
    assert [shard["files"] for shard in manifest["shards"]] == [["backend/tests/test_x.py"]]
    assert "mode=selected" in stdout and "selection_count=1" in stdout


def test_pull_request_plan_is_unchanged_and_cannot_force_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, stdout = _run_ci_plan(monkeypatch, tmp_path, event="pull_request", selection=None)
    assert code == 0
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["selection"] == "diff"
    assert manifest["event"] == "pull_request"
    assert manifest["mode"] == "selected"
    assert manifest["prediction"]["selection_count"] == 1
    assert "mode=selected" in stdout
    capsys.readouterr()
    forced = tmp_path / "forced.json"
    monkeypatch.setenv("EVENT_NAME", "pull_request")
    monkeypatch.setenv("VERIFY_SELECTION", "profile")
    stream = io.StringIO()
    forced_code = ci_plan.run_ci_plan(
        _selection(),
        _no_fe(),
        verify_changed.route,
        base=None,
        plan_out=forced,
        out=stream,
    )
    assert forced_code == 2
    assert not forced.exists()
    assert stream.getvalue() == ""
    assert "workflow_dispatch" in capsys.readouterr().err


@pytest.mark.parametrize(
    "value",
    [
        "full",
        "PROFILE",
        " profile",
        "profile ",
        "diff",
        "1",
        "true",
        "profile; echo pwned",
        "$(touch pwned)",
        "profile\n",
    ],
)
def test_invalid_selection_value_is_rejected_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    value: str,
) -> None:
    code, out, stdout = _run_ci_plan(
        monkeypatch, tmp_path, event="workflow_dispatch", selection=value
    )
    assert code == 2
    assert not out.exists()
    assert stdout == ""
    assert "selection" in capsys.readouterr().err
    assert not (Path.cwd() / "pwned").exists()


def test_profile_selection_plans_the_tracked_full_profile_without_the_diff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code, out, stdout = _run_ci_plan(
        monkeypatch,
        tmp_path,
        event="workflow_dispatch",
        selection="profile",
        found=_selection(tests=("backend/tests/test_diff_only.py",)),
    )
    assert code == 0
    manifest = json.loads(out.read_text(encoding="utf-8"))
    profile = json.loads((REPO / "backend/tests/test-durations.json").read_text(encoding="utf-8"))[
        "files"
    ]
    assert manifest["selection"] == "profile"
    assert manifest["mode"] == "selected"
    assert manifest["event"] == "workflow_dispatch"
    assert all(manifest["needs"].values()) is True
    prediction = manifest["prediction"]
    assert prediction["selection_count"] == 142
    assert prediction["shard_count"] == 14
    assert prediction["predicted_work_s"] == pytest.approx(652.239, abs=0.001)
    assert prediction["predicted_wall_s"] == pytest.approx(124.945, abs=0.001)
    assert prediction["slowest_shard_s"] == pytest.approx(36.876, abs=0.001)
    assert prediction["max_case_s"] == pytest.approx(36.876, abs=0.001)
    assert prediction["within_budget"] is False
    assert prediction["within_max_case_cap"] is True
    assert len(manifest["shards"]) == 14
    shard_files = [path for shard in manifest["shards"] for path in shard["files"]]
    assert len(shard_files) == 142 and len(set(shard_files)) == 142
    assert set(shard_files) == set(profile)
    assert "backend/tests/test_diff_only.py" not in shard_files
    assert all(shard["needs_db"] is False for shard in manifest["shards"])
    output = dict(line.split("=", 1) for line in stdout.splitlines())
    assert output["mode"] == "selected"
    assert output["selection_count"] == "142"
    assert output["shard_count"] == "14"
    assert len(json.loads(output["shards"])) == 14


def test_profile_selection_refuses_a_missing_profile_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="profile selection"):
        ci_plan.build_plan(
            _selection(),
            _no_fe(),
            verify_changed.route,
            event_name="workflow_dispatch",
            selection="profile",
            root=tmp_path,
        )


@pytest.mark.parametrize(
    "bad",
    ["../escape.py", "/etc/passwd", "backend/tests/missing.py", ""],
)
def test_profile_selection_refuses_invalid_or_missing_paths(tmp_path: Path, bad: str) -> None:
    profile = tmp_path / "backend/tests/test-durations.json"
    profile.parent.mkdir(parents=True)
    profile.write_text(json.dumps({"files": {bad: {"work_s": 1.0}}}), encoding="utf-8")
    with pytest.raises(ValueError, match="profile selection"):
        ci_plan.profile_selection(root=tmp_path)


def test_path_gate_cli_reuses_the_plan_path_gates_for_a_frontend_only_pr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[Path, str]] = []

    def changed(root: Path, base: str) -> tuple[str, ...]:
        calls.append((root, base))
        return ("frontend/src/lib/a.ts",)

    monkeypatch.setattr("tools.test_visibility.obligations.changed_paths", changed)
    stream = io.StringIO()
    code = ci_plan.path_gate_cli(
        ["--gate", "needs_docker_boot", "--event", "pull_request", "--base", "abc123"],
        root=tmp_path,
        out=stream,
    )
    assert code == 0
    assert stream.getvalue().strip() == "false"
    assert calls == [(tmp_path, "abc123")]


def test_path_gate_cli_fails_open_true_on_diff_error_or_non_pr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(root: Path, base: str) -> tuple[str, ...]:
        raise RuntimeError("cannot diff")

    monkeypatch.setattr("tools.test_visibility.obligations.changed_paths", broken)
    stream = io.StringIO()
    code = ci_plan.path_gate_cli(
        ["--gate", "needs_docker_boot", "--event", "pull_request", "--base", "abc123"],
        root=tmp_path,
        out=stream,
    )
    assert code == 0 and stream.getvalue().strip() == "true"
    assert "diff unavailable" in capsys.readouterr().err
    monkeypatch.setattr(
        "tools.test_visibility.obligations.changed_paths",
        lambda root, base: pytest.fail("non-PR events must not read a diff"),
    )
    stream = io.StringIO()
    code = ci_plan.path_gate_cli(
        ["--gate", "needs_docker_boot", "--event", "workflow_dispatch", "--base", ""],
        root=tmp_path,
        out=stream,
    )
    assert code == 0 and stream.getvalue().strip() == "true"


def test_path_gate_cli_reads_a_real_docs_only_pr_diff(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        done = proc.run(("git", *args), cwd=tmp_path, timeout=30)
        assert done.code == 0, done.stderr
        return str(done.stdout).strip()

    git("init", "-q", "-b", "main")
    git(
        "-c",
        "user.email=ci@example.invalid",
        "-c",
        "user.name=ci",
        "commit",
        "--allow-empty",
        "-q",
        "-m",
        "base",
    )
    base = git("rev-parse", "HEAD")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "tooling.md").write_text("# docs\n", encoding="utf-8")
    stream = io.StringIO()
    code = ci_plan.path_gate_cli(
        ["--gate", "needs_docker_boot", "--event", "pull_request", "--base", base],
        root=tmp_path,
        out=stream,
    )
    assert code == 0 and stream.getvalue().strip() == "false"
    (tmp_path / "backend" / "app").mkdir(parents=True)
    (tmp_path / "backend" / "app" / "x.py").write_text("x = 1\n", encoding="utf-8")
    stream = io.StringIO()
    code = ci_plan.path_gate_cli(
        ["--gate", "needs_docker_boot", "--event", "pull_request", "--base", base],
        root=tmp_path,
        out=stream,
    )
    assert code == 0 and stream.getvalue().strip() == "true"


def test_module_cli_prints_the_gate_for_a_non_pr_event() -> None:
    ran = proc.run(
        (
            sys.executable,
            "-m",
            "tools.test_visibility.ci_plan",
            "--gate",
            "needs_docker_boot",
            "--event",
            "workflow_dispatch",
            "--base",
            "",
        ),
        cwd=REPO,
        timeout=60,
    )
    assert ran.code == 0, ran.stderr
    assert str(ran.stdout).strip() == "true"


def test_workflow_dispatch_selection_input_is_optional_and_event_guarded() -> None:
    workflow = yaml.safe_load((REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True))
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"base", "selection"}
    spec = inputs["selection"]
    assert spec["required"] is False
    assert spec["default"] == ""
    assert "profile" in spec["description"]
    plan_step = next(
        step for step in workflow["jobs"]["plan"]["steps"] if step.get("id") == "ci_plan"
    )
    assert (plan_step.get("env") or {}).get("VERIFY_SELECTION") == (
        "${{ github.event_name == 'workflow_dispatch' && github.event.inputs.selection || '' }}"
    )
    text = (REPO / ".github/workflows/verify.yml").read_text(encoding="utf-8")
    assert text.count("github.event.inputs.selection") == 2
    setup = next(
        step
        for step in workflow["jobs"]["plan"]["steps"]
        if str(step.get("run") or "").strip() == "bash scripts/install_uv_ci.sh"
    )
    assert setup.get("if") == (
        "github.event_name != 'workflow_dispatch' || github.event.inputs.selection != 'profile'"
    )
    for job in workflow["jobs"].values():
        for step in job.get("steps") or []:
            assert "github.event.inputs.selection" not in str(step.get("run") or "")


def test_profile_dispatch_plan_skips_impact_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("VERIFY_SELECTION", "profile")
    out = tmp_path / "plan.json"

    def _boom(_root: Path, _base: str) -> Selection:
        raise AssertionError("profile dispatch must not run impact selection")

    code = verify_changed.main(
        ["--base", "HEAD", "--ci-plan", "--plan-out", str(out)],
        select=_boom,
        select_fe=_boom,
    )
    assert code == 0
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["selection"] == "profile"
    assert manifest["mode"] == "selected"
    assert len(manifest["shards"]) > 1
