"""Real-shape reconciliation witnesses: parametrized nodeids, reported checks, real manifest.

These tests drive the reduction with shapes produced by pytest/JUnit and the lake loader rather
than only hand-made rows: a required case declared by base function name must match its collected
parametrized instances, and manifest checks must resolve to reported owner calls without making
candidate completion unreachable on the real manifest.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import obligations, reconcile  # noqa: E402

FAST_FILE = "scripts/tests/test_reconcile_fixture.py"
POS = f"{FAST_FILE}::test_positive"


def _entry(
    ident: str,
    *,
    lane: str = "db",
    applies_to: tuple[str, ...] = ("backend/app/api/**",),
    tests: tuple[str, ...] = (FAST_FILE,),
    cases: tuple[str, ...] = (f"{FAST_FILE}::test_negative",),
    checks: tuple[str, ...] = (),
) -> obligations.Entry:
    return obligations.Entry(
        id=ident,
        lane=lane,
        claim=f"The {ident} claim holds on the observed candidate.",
        applies_to=applies_to,
        tests=tests,
        checks=checks,
        owner="scripts/check_tenant_scope.py",
        why="A file-level pass does not prove the required negative witness ran.",
        required_cases=cases,
        severity="hard",
        approval="owner",
    )


def _plan(
    *entries: obligations.Entry,
    changed: tuple[str, ...] = ("backend/app/api/editions.py",),
    scope: str = "candidate",
) -> dict:
    return reconcile.plan(
        obligations.Manifest(tuple(entries)),
        changed,
        scope,
        base="b" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
    )


def _case(nodeid: str, outcome: str = "passed") -> reconcile.ObservedCase:
    return reconcile.ObservedCase(
        nodeid=nodeid,
        file=nodeid.split("::", 1)[0],
        outcome=outcome,
    )


def _obs(plan: dict, *, run_id: str = "run-1", rows=(), selected=None):
    ident = plan["identity"]
    return reconcile.Observation(
        run_id=run_id,
        base=ident["base"],
        head=ident["head"],
        tree_sha=ident["tree_sha"],
        dirty=ident["dirty"],
        state="complete",
        selected_files=tuple(selected if selected is not None else (FAST_FILE,)),
        rows=tuple(rows),
        checks=(),
        problems=(),
        trust_source="lake",
        policy_sha256=ident["policy_sha256"],
        selector_revision=ident["selector_revision"],
        attempt=1,
    )


def _claim(result: dict, ident: str) -> dict:
    return next(claim for claim in result["claims"] if claim["id"] == ident)


def test_parametrized_required_case_matches_real_observed_nodeid_instances() -> None:
    entry = _entry("param-claim", cases=(f"{FAST_FILE}::test_negative",))
    plan = _plan(entry)
    passed_rows = [
        _case(f"{FAST_FILE}::test_negative[left]"),
        _case(f"{FAST_FILE}::test_negative[right]"),
    ]
    passed = reconcile.reconcile(plan, [_obs(plan, rows=passed_rows, selected=(FAST_FILE,))])
    claim = _claim(passed, "param-claim")
    assert claim["disposition"] == "pass"
    assert claim["hold"] is False
    failed_rows = [passed_rows[0], _case(f"{FAST_FILE}::test_negative[right]", "failed")]
    failed = reconcile.reconcile(
        plan, [_obs(plan, run_id="run-2", rows=failed_rows, selected=(FAST_FILE,))]
    )
    bad = _claim(failed, "param-claim")
    assert bad["disposition"] == "fail"
    assert failed["exit_code"] == 1
    skipped_rows = [passed_rows[0], _case(f"{FAST_FILE}::test_negative[right]", "skipped")]
    skipped = reconcile.reconcile(
        plan, [_obs(plan, run_id="run-3", rows=skipped_rows, selected=(FAST_FILE,))]
    )
    held = _claim(skipped, "param-claim")
    assert held["disposition"] == "unknown"
    assert held["reason_code"] == "skipped"
    assert held["hold"] is True


def test_reviewed_manifest_checks_are_reported_not_required() -> None:
    entry = _entry(
        "doc-claim",
        lane="docs-static",
        applies_to=("docs/**",),
        cases=(POS,),
        checks=("make verify-docs",),
    )
    plan = _plan(entry, changed=("docs/guide.md",))
    check_req = next(
        req for req in _claim(plan, "doc-claim")["requirements"] if req["kind"] == "check"
    )
    assert check_req["reviewed"] is True
    assert check_req["reported"] is True
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))])
    resolved = _claim(result, "doc-claim")
    assert resolved["disposition"] == "pass"
    assert resolved["hold"] is False
    assert result["exit_code"] == 0


def test_checks_only_claim_defers_to_reviewed_owner_calls() -> None:
    entry = _entry(
        "derived-checks-like",
        lane="derived",
        applies_to=("**",),
        tests=(),
        cases=(),
        checks=("make walls-refresh",),
    )
    plan = _plan(entry, changed=("docs/guide.md",))
    req = next(
        req for req in _claim(plan, "derived-checks-like")["requirements"] if req["kind"] == "check"
    )
    assert req["reviewed"] is True
    assert req["reported"] is True
    result = reconcile.reconcile(plan, [_obs(plan, rows=[], selected=())])
    resolved = _claim(result, "derived-checks-like")
    assert resolved["disposition"] == "deferred"
    assert resolved["hold"] is False
    assert "make walls-refresh" in resolved["next_action"]
    assert result["exit_code"] == 0


def test_real_manifest_real_nodeid_and_check_evidence_reaches_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    base = "a" * 40
    head = "h" * 40
    manifest = obligations.load(ROOT)
    tenant = next(entry for entry in manifest.entries if entry.id == "tenant-isolation")
    changed = ("backend/app/api/editions.py",)
    plan = reconcile.plan(manifest, changed, "candidate", base=base, head=head, tree_sha=head)
    parametrized = {
        "harness/tests/test_tenant_scope.py::test_static_guard_witness_cases": (
            "harness/tests/test_tenant_scope.py::test_static_guard_witness_cases[known_unscoped]"
        ),
        "backend/tests/test_edition_api.py::test_other_users_profile_is_404": (
            "backend/tests/test_edition_api.py::test_other_users_profile_is_404[POST-/editions]"
        ),
    }
    rows = [
        (parametrized.get(nodeid, nodeid), nodeid.split("::", 1)[0], "passed")
        for nodeid in tenant.required_cases
    ]
    from tools.test_visibility import lake

    conn = lake.connect()
    try:
        conn.execute(
            "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ["run-real", "verify-changed", 0, "passed", len(rows), 0, 0, 0],
        )
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?, ?, ?, ?)",
            ["run-real", head, "lane/self-eval-reconcile-pilot-1", False],
        )
        conn.execute(
            "INSERT INTO selection_runs (run_id, pr, base_sha, head_sha, selected_nodeids,"
            " reasons, changed_files, mode, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                "run-real",
                "local",
                base,
                head,
                sorted(tenant.tests),
                ["obligation:tenant-isolation"],
                list(changed),
                "verify-changed:selected",
                None,
            ],
        )
        for nodeid, file, outcome in rows:
            conn.execute(
                "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES (?, ?, ?, ?)",
                ["run-real", nodeid, file, outcome],
            )
    finally:
        conn.close()
    loaded = reconcile.load_observations(tmp_path, plan)
    result = reconcile.reconcile(plan, loaded)
    tenant_claim = _claim(result, "tenant-isolation")
    assert tenant_claim["disposition"] == "pass"
    assert tenant_claim["hold"] is False
    derived = _claim(result, "derived-checks")
    assert derived["disposition"] == "deferred"
    assert derived["hold"] is False
    assert result["decision"] == "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"
    assert result["exit_code"] == 0
