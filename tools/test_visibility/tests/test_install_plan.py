"""The backend CI install plan: frontend tree/browsers only when verify-changed selects them.

The plan is a pure function of the two Selection objects the gate runs: python fallback
(`make verify-fast`), any frontend selection or fallback (`make tests-fe`), and a selected
python test that launches the frontend tree or a browser (edition_reel shots, real vitest).
A backend-only selection pays neither install, and a selected frontend/fallback case fails
closed in the witness when the install is missing.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402

from tools.test_visibility import install_plan  # noqa: E402


def _selection(
    *,
    tests: tuple[str, ...] = ("backend/tests/test_x.py",),
    fallback: str = "",
) -> Selection:
    return Selection(
        base="HEAD",
        changed=("backend/app/core/x.py",),
        tests=tests,
        universe=10,
        importers=1,
        rule="imports",
        fallback=fallback,
    )


def _no_fe() -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def test_a_backend_only_selection_does_not_pay_for_frontend_or_browser_installs() -> None:
    plan = install_plan.plan_for(_selection(), _no_fe(), route=verify_changed.route)
    assert plan.needs_frontend is False, plan
    assert "no frontend" in plan.reason


def test_a_forced_frontend_selection_or_fallback_installs_the_frontend_tree_and_browsers() -> None:
    py = _selection()
    selected_fe = Selection(
        base="HEAD",
        changed=("frontend/src/routes/home/home.svelte",),
        tests=("frontend/src/routes/home/covers.e2e.ts",),
        universe=10,
        importers=0,
        rule="colocated e2e",
        runner="frontend",
    )
    fallback_fe = Selection(
        base="HEAD",
        changed=("frontend/src/lib/x.ts",),
        tests=(),
        universe=10,
        importers=0,
        fallback="no frontend test reaches frontend/src/lib/x.ts",
        runner="frontend",
    )
    for fe in (selected_fe, fallback_fe):
        plan = install_plan.plan_for(py, fe, route=verify_changed.route)
        assert plan.needs_frontend is True, plan
        assert "frontend selection" in plan.reason, plan.reason


def test_a_python_fallback_or_frontend_dependent_selected_test_installs_both() -> None:
    py_fallback = _selection(tests=(), fallback="no importer: nothing static reaches scripts/x.py")
    assert install_plan.plan_for(py_fallback, _no_fe(), route=verify_changed.route).needs_frontend
    for test in (
        "scripts/edition_reel/tests/test_picture_fetch.py",
        "tools/test_visibility/tests/test_visibility_vitest_e2e.py",
    ):
        py = _selection(tests=(test,))
        plan = install_plan.plan_for(py, _no_fe(), route=verify_changed.route)
        assert plan.needs_frontend is True, (test, plan)
        assert "selected python tests" in plan.reason, plan.reason


def test_the_plan_cli_prints_one_github_output_line_and_a_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    code = verify_changed.main(
        ["--base", "HEAD", "--ci-plan"],
        select=lambda _root, _base: _selection(),
        select_fe=lambda _root, _base: _no_fe(),
    )
    assert code == 0
    captured = capsys.readouterr()
    output = dict(line.split("=", 1) for line in captured.out.splitlines())
    assert output["mode"] in ("selected", "fallback", "doc-only") and "shards" in output
    assert "selection install plan:" in captured.err, captured.err


def _fake_frontend_tree(root: Path, *, executable: bool = True) -> None:
    vitest = root / "frontend" / "node_modules" / ".bin" / "vitest"
    vitest.parent.mkdir(parents=True)
    vitest.write_text("#!/bin/sh\n", encoding="utf-8")
    vitest.chmod(0o755 if executable else 0o644)
    (root / "frontend" / "node_modules" / "playwright").mkdir(parents=True)


def _fake_browsers(root: Path) -> Path:
    browsers = root / "browsers"
    (browsers / "chromium-1234").mkdir(parents=True)
    (browsers / "webkit-1234").mkdir(parents=True)
    return browsers


def test_the_witness_fails_closed_when_selected_but_installs_are_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    browsers = _fake_browsers(tmp_path)
    assert install_plan.witness("true", root=tmp_path, browsers=browsers) == 1
    err = capsys.readouterr().err
    assert "missing" in err and "vitest" in err, err
    _fake_frontend_tree(tmp_path)
    (browsers / "webkit-1234").rmdir()
    assert install_plan.witness("true", root=tmp_path, browsers=browsers) == 1
    assert "webkit" in capsys.readouterr().err
    assert install_plan.witness("maybe", root=tmp_path, browsers=browsers) == 1
    assert "not true|false" in capsys.readouterr().err


def test_the_witness_passes_with_the_frontend_tree_and_browsers_or_records_a_skip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _fake_frontend_tree(tmp_path)
    browsers = _fake_browsers(tmp_path)
    assert install_plan.witness("true", root=tmp_path, browsers=browsers) == 0
    assert "present" in capsys.readouterr().out
    assert install_plan.witness("false", root=tmp_path, browsers=browsers) == 0
    assert "installs skipped" in capsys.readouterr().out
