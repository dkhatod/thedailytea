"""`make verify-changed` routes scoped reads through one public front door.

The strict default stays unchanged; --scope, --explain and --json are read-only and spend no
child. The tests inject the plan and observations so the route, output and exit codes are
exercised without a suite.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from scripts import verify_changed
from tools.test_visibility import obligations, reconcile

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script

FAST_FILE = "scripts/tests/test_reconcile_fixture.py"
POS = f"{FAST_FILE}::test_positive"
NEG = f"{FAST_FILE}::test_negative"


@pytest.fixture(autouse=True)
def _temp_visibility_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)
    monkeypatch.setattr(verify_changed.verdict_base, "resolve", _base)
    monkeypatch.setattr(verify_changed.base_refusal, "stale_guess", lambda _chosen: "")


def _base(_explicit: str | None) -> verdict_base.Base:
    return verdict_base.Base("a" * 40, "given by --base", "given")


class Recorder:
    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.calls: list[tuple[str, str]] = []

    def __call__(
        self, argv: tuple[str, ...], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append((argv[0], " ".join(argv[1:])))
        return subprocess.CompletedProcess(list(argv), self.codes.pop(0), stdout="", stderr="")


def _entry() -> obligations.Entry:
    return obligations.Entry(
        id="tenant-isolation",
        lane="fast",
        claim="Foreign resources stay 404 on the observed candidate.",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        checks=(),
        owner="scripts/check_tenant_scope.py",
        why="The foreign-404 negative case must be observed.",
        required_cases=(POS, POS.replace("test_positive", "test_negative")),
        severity="hard",
        approval="owner",
    )


def _plan(scope: str = "candidate") -> dict:
    return reconcile.plan(
        obligations.Manifest((_entry(),)),
        ("backend/app/api/editions.py",),
        scope,
        base="a" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
    )


def _obs(plan: dict, *, rows: tuple[reconcile.ObservedCase, ...] | None = None):
    ident = plan["identity"]
    cases = (
        rows
        if rows is not None
        else (
            reconcile.ObservedCase(nodeid=POS, file=FAST_FILE, outcome="passed"),
            reconcile.ObservedCase(nodeid=NEG, file=FAST_FILE, outcome="passed"),
        )
    )
    return reconcile.Observation(
        run_id="run-1",
        base=ident["base"],
        head=ident["head"],
        tree_sha=ident["tree_sha"],
        dirty=False,
        state="complete",
        selected_files=(FAST_FILE,),
        rows=cases,
        checks=(),
        problems=(),
        trust_source="lake",
        policy_sha256=ident["policy_sha256"],
        selector_revision=ident["selector_revision"],
        attempt=1,
    )


def _wire(
    monkeypatch: pytest.MonkeyPatch, plan: dict, observations: list[reconcile.Observation] | None
) -> None:
    monkeypatch.setattr(verify_changed.reconcile, "plan_root", lambda *_a, **_k: plan)
    monkeypatch.setattr(
        verify_changed.reconcile,
        "load_observations",
        lambda *_a, **_k: observations if observations is not None else [_obs(plan)],
    )


def test_scope_plan_is_read_only_and_spends_no_child(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _wire(monkeypatch, _plan("edit"), None)
    run = Recorder()
    code = verify_changed.main(["--base", "a" * 40, "--scope", "edit", "--plan"], run=run)
    assert code == 0, code
    assert run.calls == []
    out = capsys.readouterr().out
    assert "plan:" in out
    assert "tenant-isolation" in out
    assert "make tests FILES=" in out


def test_scope_json_is_the_same_facts_and_spends_no_child(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = _plan("candidate")
    _wire(monkeypatch, plan, None)
    run = Recorder()
    code = verify_changed.main(["--base", "a" * 40, "--scope", "candidate", "--json"], run=run)
    assert code == 0, code
    assert run.calls == []
    body = json.loads(capsys.readouterr().out)
    assert body["scope"] == "candidate"
    assert body["computed_approval"] is False
    claim = next(one for one in body["claims"] if one["id"] == "tenant-isolation")
    assert claim["disposition"] == "pass"
    assert body["decision"] == "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"


def test_scope_explain_filters_one_claim_and_holds_on_unknown(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = _plan("candidate")
    missing = reconcile.Observation(
        run_id="run-2",
        base=plan["identity"]["base"],
        head=plan["identity"]["head"],
        tree_sha=plan["identity"]["tree_sha"],
        selected_files=(FAST_FILE,),
        rows=(reconcile.ObservedCase(nodeid=POS, file=FAST_FILE, outcome="passed"),),
        policy_sha256=plan["identity"]["policy_sha256"],
        selector_revision=plan["identity"]["selector_revision"],
    )
    _wire(monkeypatch, plan, [missing])
    run = Recorder()
    code = verify_changed.main(
        ["--base", "a" * 40, "--scope", "candidate", "--explain", "tenant-isolation"], run=run
    )
    assert code == 2, code
    assert run.calls == []
    out = capsys.readouterr().out
    assert "tenant-isolation" in out
    assert "missing_case" in out
    assert "HOLD" in out
    assert "evidence-integrity" not in out
    assert "make tests FILES=" in out
    bad = verify_changed.main(
        ["--base", "a" * 40, "--scope", "candidate", "--explain", "not-a-claim"], run=run
    )
    assert bad == 2
    assert "not-a-claim" in capsys.readouterr().out


def test_scope_without_plan_executes_nothing_and_prints_the_decision(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _wire(monkeypatch, _plan("edit"), None)
    run = Recorder()
    code = verify_changed.main(["--base", "a" * 40, "--scope", "edit"], run=run)
    assert code == 0, code
    assert run.calls == []
    out = capsys.readouterr().out
    assert "EDIT ONLY — candidate not evaluated" in out
    assert "tenant-isolation" in out
    assert "no computed approval" in out.lower()


def test_explain_and_json_need_a_scope(capsys: pytest.CaptureFixture[str]) -> None:
    run = Recorder()
    for argv in (
        ["--base", "a" * 40, "--json"],
        ["--base", "a" * 40, "--explain", "tenant-isolation"],
    ):
        code = verify_changed.main(argv, run=run)
        assert code == 2, argv
    assert run.calls == []
    out = capsys.readouterr().out
    assert "--scope" in out


def test_strict_default_without_scope_still_runs_the_existing_gate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "a" * 40],
        run=run,
        select=lambda _root, _base: _selection(),
        select_fe=lambda _root, _base: _no_fe(),
    )
    assert code == 0, code
    assert run.calls[0] == ("make", "verify-static-changed BASE=" + "a" * 40)
    assert run.calls[-1][0] == "make"
    assert "verify-changed:" in capsys.readouterr().out


def _selection() -> Any:
    from scripts.impact import Selection

    return Selection(
        base="a" * 40,
        changed=("scripts/mod.py",),
        tests=(FAST_FILE,),
        universe=10,
        importers=1,
    )


def _no_fe() -> Any:
    from scripts.impact import Selection

    return Selection(base="a" * 40, changed=(), tests=(), universe=0, importers=0)


MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"


def test_recipe_keeps_wall_signal_for_strict_default_and_bypasses_it_for_scope() -> None:
    recipe = (
        MAKEFILE.read_text(encoding="utf-8").split("\nverify-changed:\n", 1)[1].split("\n\n", 1)[0]
    )
    assert "tip_stamps.py --signal" in recipe
    assert "*--scope*" in recipe
    assert "scripts/verify_changed.py" in recipe
