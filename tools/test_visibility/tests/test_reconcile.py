"""Read-only shadow reconciliation semantics: plan, dispositions and shared facts.

The pilot joins existing obligations entries and observed run rows without a second runner.
Every test states a synthetic manifest, change set and observation; no lake, network or private
corpus is needed to plan or to decide a disposition.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import (  # noqa: E402
    config,
    obligations,
    proc,
    reconcile,
)

DB_FILE = "backend/tests/test_manifest_reopen_db.py"
TENANT_FILE = "harness/tests/test_tenant_scope.py"
FAST_FILE = "scripts/tests/test_reconcile_fixture.py"
NEG = f"{DB_FILE}::test_owned_missing_wire_is_503_foreign_is_404"
SLOW = f"{DB_FILE}::test_font_byte_flip_and_manifest_tamper_fail_closed"
POS = f"{FAST_FILE}::test_positive"
NEG2 = f"{FAST_FILE}::test_negative"


def _entry(
    ident: str = "tenant-isolation",
    *,
    lane: str = "db",
    applies_to: tuple[str, ...] = ("backend/app/api/**",),
    tests: tuple[str, ...] = (DB_FILE,),
    cases: tuple[str, ...] = (NEG, SLOW),
    checks: tuple[str, ...] = (),
    owner: str = "scripts/check_tenant_scope.py",
    severity: str = "hard",
    approval: str = "owner",
) -> obligations.Entry:
    return obligations.Entry(
        id=ident,
        lane=lane,
        claim=f"The {ident} claim holds on the observed candidate.",
        applies_to=applies_to,
        tests=tests,
        checks=checks,
        owner=owner,
        why="A file-level pass does not prove the required negative witness ran.",
        required_cases=cases,
        severity=severity,
        approval=approval,
    )


def _manifest(*entries: obligations.Entry) -> obligations.Manifest:
    return obligations.Manifest(tuple(entries))


def _plan(
    *entries: obligations.Entry,
    changed: tuple[str, ...] = ("backend/app/api/editions.py",),
    scope: str = "domain",
    dirty: bool = False,
) -> dict:
    return reconcile.plan(
        _manifest(*(entries or (_entry(),))),
        tuple(changed),
        scope,
        base="b" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
        dirty=dirty,
    )


def _case(nodeid: str, outcome: str = "passed", *, reason: str = "", skip: str = ""):
    return reconcile.ObservedCase(
        nodeid=nodeid,
        file=nodeid.split("::", 1)[0],
        outcome=outcome,
        reason_code=reason,
        skip_reason=skip,
    )


def _obs(plan: dict, *, run_id: str = "run-1", rows=(), selected=None, checks=(), **kw):
    ident = plan["identity"]
    data = {
        "run_id": run_id,
        "base": ident["base"],
        "head": ident["head"],
        "tree_sha": ident["tree_sha"],
        "dirty": ident["dirty"],
        "state": "complete",
        "selected_files": tuple(selected if selected is not None else (DB_FILE,)),
        "rows": tuple(rows),
        "checks": tuple(checks),
        "problems": (),
        "trust_source": "lake",
        "policy_sha256": ident["policy_sha256"],
        "selector_revision": ident["selector_revision"],
        "attempt": 1,
    }
    data.update(kw)
    return reconcile.Observation(**data)


def _claim(result: dict, ident: str) -> dict:
    return next(claim for claim in result["claims"] if claim["id"] == ident)


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(root: Path, *args: str) -> None:
    done = proc.run(("git", *args), cwd=root, timeout=30)
    assert done.ok, done.stderr


def test_entry_parses_required_cases_severity_and_approval(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "backend/tests/test_edge.py",
        "def test_ok():\n    pass\n\nasync def test_foreign_404():\n    pass\n",
    )
    _write(
        tmp_path,
        "pyproject.toml",
        "[tool.tdt.obligations]\nversion = 1\n\n"
        "[[tool.tdt.obligations.entry]]\n"
        'id = "tenant-isolation"\n'
        'lane = "db"\n'
        'claim = "Foreign resources are 404."\n'
        'applies_to = ["backend/**"]\n'
        'tests = ["backend/tests/test_edge.py"]\n'
        'required_cases = ["backend/tests/test_edge.py::test_foreign_404"]\n'
        'severity = "hard"\n'
        'approval = "owner"\n'
        'owner = "scripts/check_tenant_scope.py"\n'
        'why = "The negative case must be observed."\n',
    )
    manifest = obligations.load(tmp_path)
    entry = manifest.entries[0]
    assert entry.required_cases == ("backend/tests/test_edge.py::test_foreign_404",)
    assert entry.severity == "hard"
    assert entry.approval == "owner"


@pytest.mark.parametrize(
    ("extra", "match"),
    [
        ('required_cases = ["backend/tests/test_edge.py::test_missing"]\n', "required case"),
        ('required_cases = ["backend/tests/other.py::test_ok"]\n', "required case"),
        ('severity = "vibes"\n', "severity"),
        ('approval = "implied"\n', "approval"),
    ],
)
def test_entry_refuses_ambiguous_case_or_policy_bindings(
    tmp_path: Path, extra: str, match: str
) -> None:
    _write(tmp_path, "backend/tests/test_edge.py", "def test_ok():\n    pass\n")
    _write(
        tmp_path,
        "pyproject.toml",
        "[tool.tdt.obligations]\nversion = 1\n\n"
        "[[tool.tdt.obligations.entry]]\n"
        'id = "tenant-isolation"\n'
        'lane = "db"\n'
        'claim = "Foreign resources are 404."\n'
        'applies_to = ["backend/**"]\n'
        'tests = ["backend/tests/test_edge.py"]\n'
        f"{extra}"
        'owner = "scripts/check_tenant_scope.py"\n'
        'why = "The negative case must be observed."\n',
    )
    with pytest.raises(config.ConfigError, match=match):
        obligations.load(tmp_path)


def test_changed_paths_unions_rename_delete_and_untracked(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    _write(root, ".gitignore", "ignored.txt\n")
    _write(root, "old.py", "VALUE = 1\n")
    _write(root, "gone.py", "VALUE = 1\n")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "reconcile@test.invalid")
    _git(root, "config", "user.name", "Reconcile Test")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    base = str(proc.run(("git", "rev-parse", "HEAD"), cwd=root, timeout=30).stdout).strip()
    _git(root, "mv", "old.py", "new.py")
    _git(root, "rm", "-q", "gone.py")
    _write(root, "untracked.py", "VALUE = 2\n")
    _write(root, "ignored.txt", "never evidence\n")
    found = obligations.changed_paths(root, base)
    assert {"old.py", "new.py", "gone.py", "untracked.py"} <= set(found)
    assert "ignored.txt" not in found
    moved = _entry(
        ident="moved-paths",
        lane="fast",
        applies_to=("old.py", "gone.py"),
        tests=(FAST_FILE,),
        cases=(POS,),
        approval="computed",
    )
    plan = reconcile.plan(
        _manifest(moved),
        found,
        "edit",
        base=base,
        head=base,
        tree_sha=base,
    )
    claim = _claim(plan, "moved-paths")
    assert claim["applicability"] == "applicable"
    assert set(claim["matched_paths"]) == {"old.py", "gone.py"}


def test_unreviewed_check_identifier_is_never_executed(tmp_path: Path) -> None:
    marker = tmp_path / "pwned"
    entry = _entry(
        ident="injected-check",
        lane="docs-static",
        applies_to=("docs/**",),
        tests=(FAST_FILE,),
        cases=(POS,),
        checks=(f"touch {marker}", "make verify-docs"),
    )
    plan = reconcile.plan(
        _manifest(entry),
        ("docs/guide.md",),
        "candidate",
        base="b" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
    )
    claim = _claim(plan, "injected-check")
    raw = next(
        req for req in claim["requirements"] if req["kind"] == "check" and not req["reviewed"]
    )
    known = next(req for req in claim["requirements"] if req["kind"] == "check" and req["reviewed"])
    assert raw["command"] == ""
    assert known["command"] == "make verify-docs"
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))])
    assert not marker.exists()
    disposition = _claim(result, "injected-check")
    assert disposition["disposition"] == "unknown"
    assert disposition["reason_code"] == "unreviewed_check"
    assert disposition["hold"] is True
    assert f"touch {marker}" not in disposition["next_action"]


def test_known_check_resolves_to_a_reviewed_owner_call() -> None:
    call = reconcile.resolve_check("make verify-docs")
    assert call is not None
    assert call.command == "make verify-docs"
    assert reconcile.resolve_check("make verify-docs && echo injected") is None
    seam = reconcile.resolve_check("uv run harness/bin/harness.py check --fail-on-seam")
    assert seam is not None
    assert seam.owner == "harness/bin/harness.py"


def test_real_non_match_is_not_applicable_and_never_holds() -> None:
    plan = _plan(changed=("docs/notes.md",), scope="candidate")
    claim = _claim(plan, "tenant-isolation")
    assert claim["applicability"] == "not applicable"
    assert "no changed path matches" in claim["applicability_reason"]
    result = reconcile.reconcile(plan, [_obs(plan, rows=[], selected=())])
    resolved = _claim(result, "tenant-isolation")
    assert resolved["disposition"] == "not applicable"
    assert resolved["hold"] is False
    assert _claim(result, "evidence-integrity")["disposition"] == "pass"
    assert result["decision"] == "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"
    assert result["computed_approval"] is False
    assert result["exit_code"] == 0


def test_edit_scope_is_partial_and_defers_wider_lanes() -> None:
    fast = _entry(
        ident="fast-one",
        lane="fast",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        cases=(POS,),
        approval="computed",
    )
    slow = _entry(ident="db-one", lane="db", applies_to=("backend/app/api/**",))
    plan = _plan(fast, slow, scope="edit")
    assert _claim(plan, "fast-one")["deferred_to"] == ""
    assert _claim(plan, "db-one")["deferred_to"] == "domain"
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))])
    assert result["partial_banner"] == "EDIT ONLY — candidate not evaluated"
    assert _claim(result, "fast-one")["disposition"] == "pass"
    deferred = _claim(result, "db-one")
    assert deferred["disposition"] == "deferred"
    assert deferred["deferred_to"] == "domain"
    assert deferred["hold"] is False
    assert result["decision"].startswith("EDIT ONLY")
    assert result["computed_approval"] is False
    assert result["owner_review_required"] is True
    assert result["exit_code"] == 0


def test_planted_omission_skipping_the_negative_holds_while_file_passes() -> None:
    entry = _entry(
        ident="evidence-pair",
        lane="fast",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        cases=(POS, NEG2),
    )
    plan = _plan(entry, scope="edit")
    omitted = _obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))
    result = reconcile.reconcile(plan, [omitted])
    claim = _claim(result, "evidence-pair")
    assert claim["disposition"] == "unknown"
    assert claim["hold"] is True
    assert claim["reason_code"] == "missing_case"
    assert "test_negative" in claim["reason"]
    assert "make tests FILES=" in claim["next_action"]
    assert result["decision"] == "HOLD"
    assert result["exit_code"] == 2
    skipped = _obs(
        plan,
        rows=[_case(POS), _case(NEG2, "skipped", skip="PostgreSQL unavailable: TEST_DATABASE_URL")],
        selected=(FAST_FILE,),
    )
    held = _claim(reconcile.reconcile(plan, [skipped]), "evidence-pair")
    assert held["disposition"] == "unknown"
    assert held["reason_code"] == "skipped"
    assert "PostgreSQL unavailable" in held["reason"]
    assert "TEST_DATABASE_URL" in held["next_action"]
    assert "make tests FILES=" in held["next_action"]


@pytest.mark.parametrize(
    ("overrides", "reason_code"),
    [
        ({"rows": [_case(NEG, "xfail")]}, "unexpected_xfail"),
        ({"rows": [_case(NEG, "xpass")]}, "unexpected_xfail"),
        ({"state": "timeout"}, "timeout"),
        ({"state": "cancelled"}, "cancelled"),
        ({"state": "interrupted"}, "interrupted"),
        ({"problems": ("unparseable_row",)}, "unparseable_row"),
        ({"problems": ("corrupt_row",)}, "corrupt_row"),
        ({"rows": [_case(NEG, "mystery")]}, "unparseable_row"),
    ],
)
def test_unknown_observations_hold_without_false_approval(
    overrides: dict, reason_code: str
) -> None:
    plan = _plan(scope="domain")
    rows = overrides.get("rows", [_case(NEG, "passed"), _case(SLOW, "passed")])
    obs = _obs(
        plan,
        rows=rows,
        state=str(overrides.get("state", "complete")),
        problems=tuple(overrides.get("problems", ())),
    )
    result = reconcile.reconcile(plan, [obs])
    claim = _claim(result, "tenant-isolation")
    assert claim["disposition"] == "unknown"
    assert claim["hold"] is True
    assert claim["reason_code"] == reason_code
    assert claim["reason"] != ""
    assert claim["next_action"] != ""
    assert result["decision"] == "HOLD"
    assert result["exit_code"] == 2
    assert result["computed_approval"] is False


def test_stale_tree_policy_and_base_bindings_hold() -> None:
    plan = _plan(scope="domain")
    good = _obs(plan, rows=[_case(NEG), _case(SLOW)])
    stale_head = _obs(plan, head="x" * 40, tree_sha="x" * 40, rows=[_case(NEG), _case(SLOW)])
    stale_policy = _obs(plan, policy_sha256="z" * 64, rows=[_case(NEG), _case(SLOW)])
    stale_base = _obs(plan, base="c" * 40, rows=[_case(NEG), _case(SLOW)])
    dirty_candidate = _obs(plan, dirty=True, rows=[_case(NEG), _case(SLOW)])
    for bad in (stale_head, stale_policy, stale_base, dirty_candidate):
        result = reconcile.reconcile(plan, [bad])
        claim = _claim(result, "tenant-isolation")
        assert claim["disposition"] == "unknown", bad
        assert claim["hold"] is True
        assert claim["reason_code"] == "stale_tree"
        assert _claim(result, "evidence-integrity")["disposition"] == "unknown"
        assert result["exit_code"] == 2
    fresh = reconcile.reconcile(plan, [good])
    assert _claim(fresh, "tenant-isolation")["disposition"] == "pass"
    assert _claim(fresh, "evidence-integrity")["disposition"] == "pass"


def test_failure_is_hard_and_a_pre_existing_breach_stays_a_breach() -> None:
    plan = _plan(scope="domain")
    failed = _obs(plan, rows=[_case(NEG, "failed"), _case(SLOW)])
    result = reconcile.reconcile(plan, [failed])
    claim = _claim(result, "tenant-isolation")
    assert claim["disposition"] == "fail"
    assert claim["reason_code"] == "failed"
    assert "test_owned_missing_wire" in claim["reason"]
    assert result["decision"] == "FAIL"
    assert result["exit_code"] == 1
    other_red = _obs(
        plan,
        rows=[
            _case(NEG),
            _case(SLOW),
            _case(f"{DB_FILE}::test_pre_existing_red", "failed"),
        ],
    )
    still = _claim(reconcile.reconcile(plan, [other_red]), "tenant-isolation")
    assert still["disposition"] == "fail"
    assert still["reason_code"] == "failed"
    assert reconcile.reconcile(plan, [other_red])["exit_code"] == 1


def test_missing_observation_or_case_is_named_with_a_next_action() -> None:
    plan = _plan(scope="domain")
    none = reconcile.reconcile(plan, [])
    claim = _claim(none, "tenant-isolation")
    assert claim["disposition"] == "unknown"
    assert claim["reason_code"] == "no_required_case"
    assert claim["hold"] is True
    assert "make tests FILES=" in claim["next_action"]
    assert _claim(none, "evidence-integrity")["disposition"] == "unknown"
    absent = _obs(plan, rows=[], selected=(DB_FILE,))
    missing = reconcile.reconcile(plan, [absent])
    assert _claim(missing, "tenant-isolation")["reason_code"] == "missing_case"
    assert missing["exit_code"] == 2


def test_conflicting_observations_and_failure_outranks_unknown() -> None:
    plan = _plan(scope="domain")
    passed = _obs(plan, run_id="a", rows=[_case(NEG), _case(SLOW)])
    failed = _obs(plan, run_id="b", rows=[_case(NEG, "failed"), _case(SLOW)])
    result = reconcile.reconcile(plan, [passed, failed])
    assert _claim(result, "tenant-isolation")["disposition"] == "fail"
    assert result["exit_code"] == 1
    skipped = _obs(plan, run_id="c", rows=[_case(NEG, "skipped"), _case(SLOW)])
    conflict = reconcile.reconcile(plan, [passed, skipped])
    claim = _claim(conflict, "tenant-isolation")
    assert claim["disposition"] == "unknown"
    assert claim["reason_code"] == "conflict"
    assert claim["hold"] is True


def test_evidence_integrity_is_always_present_and_owner_approval_is_never_computed() -> None:
    plan = _plan(scope="candidate")
    assert any(claim["id"] == "evidence-integrity" for claim in plan["claims"])
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(NEG), _case(SLOW)])])
    assert result["computed_approval"] is False
    assert result["owner_review_required"] is True
    assert "APPROVED" not in result["decision"].upper()
    assert "SAFE TO MERGE" not in result["decision"].upper()
    claim = _claim(result, "tenant-isolation")
    assert claim["approval"] == "owner"
    assert claim["disposition"] == "pass"
    assert result["decision"] == "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"


def test_witness_identity_changes_when_required_cases_change() -> None:
    a = _plan(_entry(cases=(NEG,)), scope="domain")["identity"]
    b = _plan(_entry(cases=(NEG, SLOW)), scope="domain")["identity"]
    assert a["witness_sha256"] != b["witness_sha256"]
    same = _plan(_entry(cases=(NEG,)), scope="domain")["identity"]
    assert a["witness_sha256"] == same["witness_sha256"]
    assert a["policy_sha256"] == same["policy_sha256"]
    assert len(a["policy_sha256"]) == 64


def test_audit_scope_evaluates_every_lane_without_deferred() -> None:
    entry = _entry(
        ident="browser-one",
        lane="browser",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        cases=(POS,),
    )
    plan = _plan(entry, scope="audit")
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))])
    claim = _claim(result, "browser-one")
    assert claim["disposition"] == "pass"
    assert claim["deferred_to"] == ""


def test_terminal_json_and_pr_share_the_same_facts() -> None:
    pass_claim = _entry(
        ident="owner-claim",
        lane="fast",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        cases=(POS,),
        approval="owner",
    )
    hold_claim = _entry(
        ident="hold-claim",
        lane="fast",
        applies_to=("backend/app/api/**",),
        tests=(FAST_FILE,),
        cases=(POS, NEG2),
        approval="computed",
    )
    plan = _plan(pass_claim, hold_claim, scope="edit")
    result = reconcile.reconcile(plan, [_obs(plan, rows=[_case(POS)], selected=(FAST_FILE,))])
    terminal = reconcile.render_terminal(result)
    pr = reconcile.render_pr(result)
    parsed = json.loads(reconcile.render_json(result))
    assert parsed == result
    assert result["partial_banner"] in terminal and result["partial_banner"] in pr
    assert result["decision"] in terminal and result["decision"] in pr
    assert result["identity"]["head"] in terminal and result["identity"]["head"] in pr
    for ident in ("owner-claim", "hold-claim", "evidence-integrity"):
        claim = _claim(result, ident)
        assert ident in terminal and ident in pr
        assert ident in json.dumps(result)
        assert claim["disposition"] in terminal
    hold = _claim(result, "hold-claim")
    assert hold["next_action"] in terminal
    assert hold["next_action"] in pr
    assert "no computed approval" in terminal.lower()
    assert "no computed approval" in pr.lower()
    assert result["computed_approval"] is False
    explained = reconcile.explain(result, "hold-claim")
    assert explained is not None
    assert [one["id"] for one in explained["claims"]] == ["hold-claim"]
    assert _claim(explained, "hold-claim") == hold


def test_load_observations_joins_lake_rows_and_holds_on_stale_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    base = "a" * 40
    head = "h" * 40
    entry = _entry(
        ident="tenant-isolation",
        lane="db",
        applies_to=("backend/app/api/**",),
        tests=(DB_FILE,),
        cases=(NEG,),
    )
    plan = reconcile.plan(
        _manifest(entry),
        ("backend/app/api/editions.py",),
        "candidate",
        base=base,
        head=head,
        tree_sha=head,
    )
    from tools.test_visibility import lake

    conn = lake.connect()
    try:
        conn.execute(
            "INSERT INTO runs (run_id, stage, exit_code, verdict, passed, failed, skipped, xfail)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ["run-1", "verify-changed", 0, "passed", 1, 0, 0, 0],
        )
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?, ?, ?, ?)",
            ["run-1", head, "lane/self-eval-reconcile-pilot-1", False],
        )
        conn.execute(
            "INSERT INTO selection_runs (run_id, pr, base_sha, head_sha, selected_nodeids,"
            " reasons, changed_files, mode, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                "run-1",
                "local",
                base,
                head,
                [DB_FILE],
                ["obligation:tenant-isolation"],
                ["backend/app/api/editions.py"],
                "verify-changed:selected",
                None,
            ],
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES (?, ?, ?, ?)",
            ["run-1", NEG, DB_FILE, "passed"],
        )
    finally:
        conn.close()
    loaded = reconcile.load_observations(tmp_path, plan)
    assert [obs.run_id for obs in loaded] == ["run-1"]
    assert loaded[0].selected_files == (DB_FILE,)
    result = reconcile.reconcile(plan, loaded)
    assert _claim(result, "tenant-isolation")["disposition"] == "pass"
    assert result["computed_approval"] is False
    receipt = tmp_path / ".cache" / "land" / "suite_green.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({"digest": "stale", "sha": head, "failed": 0}), encoding="utf-8")
    stale = reconcile.reconcile(plan, reconcile.load_observations(tmp_path, plan))
    assert _claim(stale, "evidence-integrity")["disposition"] == "unknown"
    assert _claim(stale, "evidence-integrity")["reason_code"] == "stale_tree"
    assert stale["decision"] == "HOLD"
    receipt.unlink()
    conn = lake.connect()
    try:
        conn.execute("UPDATE test_results SET outcome = 'mystery' WHERE run_id = 'run-1'")
    finally:
        conn.close()
    corrupt = reconcile.reconcile(plan, reconcile.load_observations(tmp_path, plan))
    assert _claim(corrupt, "tenant-isolation")["disposition"] == "unknown"
    assert _claim(corrupt, "tenant-isolation")["reason_code"] == "unparseable_row"
    assert corrupt["exit_code"] == 2


def test_reconcile_modules_stay_read_only_and_never_import_the_orchestrator() -> None:
    package = Path(reconcile.__file__).parent
    names = (
        "reconcile.py",
        "reconcile_evidence.py",
        "reconcile_reduce.py",
        "reconcile_render.py",
        "reconcile_cli.py",
    )
    for name in names:
        source = (package / name).read_text(encoding="utf-8")
        assert "verify_changed" not in source, name
        assert "land_check.run" not in source, name
        assert "subprocess" not in source, name
        assert "os.system" not in source, name
    evidence = (package / "reconcile_evidence.py").read_text(encoding="utf-8")
    assert "lake.connect(read_only=True)" in evidence
