"""Shadow-pilot controls: native runner events versus terminal, JSON and PR decisions.

These controls use public synthetic fixtures only. The native pytest control records its own
JUnit events in a scratch directory and compares them with the read-only reconciliation output;
the tenant/frozen controls bind exact cases already owned by existing tests.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import obligations, proc, reconcile  # noqa: E402

TENANT_FILE = "harness/tests/test_tenant_scope.py"
DB_FILE = "backend/tests/test_manifest_reopen_db.py"
BACKUP_FILE = "backend/tests/test_db_backup_pg.py"
SCHEMA_FILE = "backend/tests/test_schema_invariants.py"
POS = "scripts/tests/test_reconcile_fixture.py::test_positive"
NEG = "scripts/tests/test_reconcile_fixture.py::test_negative"


def _entry(
    ident: str,
    *,
    lane: str,
    applies: tuple[str, ...],
    tests: tuple[str, ...],
    cases: tuple[str, ...],
):
    return obligations.Entry(
        id=ident,
        lane=lane,
        claim=f"The {ident} required witnesses hold.",
        applies_to=applies,
        tests=tests,
        checks=(),
        owner=tests[0],
        why="Public synthetic control.",
        required_cases=cases,
        severity="hard",
        approval="owner",
    )


def _plan(entry: obligations.Entry, changed: tuple[str, ...], scope: str = "edit") -> dict:
    return reconcile.plan(
        obligations.Manifest((entry,)),
        changed,
        scope,
        base="b" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
    )


def _obs(plan: dict, rows: list[reconcile.ObservedCase], *, run_id: str = "run-1", **kw):
    ident = plan["identity"]
    data = {
        "run_id": run_id,
        "base": ident["base"],
        "head": ident["head"],
        "tree_sha": ident["tree_sha"],
        "dirty": ident["dirty"],
        "state": "complete",
        "selected_files": (rows[0].file,) if rows else (),
        "rows": tuple(rows),
        "checks": (),
        "problems": (),
        "trust_source": "lake",
        "policy_sha256": ident["policy_sha256"],
        "selector_revision": ident["selector_revision"],
        "attempt": 1,
    }
    data.update(kw)
    return reconcile.Observation(**data)


def _native_pytest(tmp_path: Path, *, skip_negative: bool) -> list[reconcile.ObservedCase]:
    test_file = tmp_path / "test_control_fixture.py"
    test_file.write_text(
        "import os\n"
        "import pytest\n\n"
        "def test_positive():\n"
        "    assert True\n\n"
        "@pytest.mark.skipif(os.environ.get('SKIP_NEG') == '1', reason='planted omission')\n"
        "def test_negative():\n"
        "    assert True\n",
        encoding="utf-8",
    )
    xml = tmp_path / f"native-{'skip' if skip_negative else 'all'}.xml"
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp_path)}
    if skip_negative:
        env["SKIP_NEG"] = "1"
    ran = proc.run(
        (
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--junitxml={xml}",
            str(test_file),
        ),
        cwd=tmp_path,
        env=env,
        timeout=60,
    )
    assert ran.code == 0, ran.output
    rows: list[reconcile.ObservedCase] = []
    for case in ET.parse(xml).iter("testcase"):  # noqa: S314
        name = case.get("name") or ""
        outcome = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        nodeid = f"native/{test_file.name}::{name}"
        skipped = case.find("skipped")
        rows.append(
            reconcile.ObservedCase(
                nodeid=nodeid,
                file=nodeid.split("::", 1)[0],
                outcome=outcome,
                skip_reason=skipped.get("message", "") if skipped is not None else "",
            )
        )
    return rows


def test_native_runner_events_match_terminal_json_and_pr(tmp_path: Path) -> None:
    file = "native/test_control_fixture.py"
    entry = _entry(
        "native-control",
        lane="fast",
        applies=("backend/app/api/**",),
        tests=(file,),
        cases=(f"{file}::test_positive", f"{file}::test_negative"),
    )
    plan = _plan(entry, ("backend/app/api/x.py",), scope="edit")
    omitted_rows = _native_pytest(tmp_path, skip_negative=True)
    omitted = _obs(plan, omitted_rows, selected_files=(file,))
    held = reconcile.reconcile(plan, [omitted])
    claim = next(one for one in held["claims"] if one["id"] == "native-control")
    assert claim["disposition"] == "unknown"
    assert claim["reason_code"] == "skipped"
    assert claim["hold"] is True
    assert held["decision"] == "HOLD"
    surfaces = (
        reconcile.render_terminal(held),
        reconcile.render_json(held),
        reconcile.render_pr(held),
    )
    for text in surfaces:
        assert "native-control" in text
        assert "HOLD" in text
        assert "skipped" in text
    assert json.loads(surfaces[1]) == held

    full_rows = _native_pytest(tmp_path, skip_negative=False)
    complete = _obs(plan, full_rows, selected_files=(file,))
    passed = reconcile.reconcile(plan, [complete])
    good = next(one for one in passed["claims"] if one["id"] == "native-control")
    assert good["disposition"] == "pass"
    assert good["hold"] is False
    assert passed["decision"] == "EDIT ONLY — candidate not evaluated"
    for text in (
        reconcile.render_terminal(passed),
        reconcile.render_json(passed),
        reconcile.render_pr(passed),
    ):
        assert "native-control" in text
        assert "EDIT ONLY — candidate not evaluated" in text


def test_native_parametrized_nodeids_match_required_case_family(tmp_path: Path) -> None:
    test_file = tmp_path / "test_param_fixture.py"
    test_file.write_text(
        "import os\n"
        "import pytest\n\n"
        "@pytest.mark.skipif(os.environ.get('SKIP_B') == '1',"
        " reason='planted parameter omission')\n"
        "@pytest.mark.parametrize('value', ['alpha', 'beta'])\n"
        "def test_param(value):\n"
        "    assert value\n",
        encoding="utf-8",
    )
    xml = tmp_path / "native-param.xml"
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp_path)}
    ran = proc.run(
        (
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--junitxml={xml}",
            str(test_file),
        ),
        cwd=tmp_path,
        env=env,
        timeout=60,
    )
    assert ran.code == 0, ran.output
    rows: list[reconcile.ObservedCase] = []
    for case in ET.parse(xml).iter("testcase"):  # noqa: S314
        name = case.get("name") or ""
        outcome = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        nodeid = f"native/{test_file.name}::{name}"
        rows.append(
            reconcile.ObservedCase(
                nodeid=nodeid,
                file=nodeid.split("::", 1)[0],
                outcome=outcome,
            )
        )
    assert len(rows) == 2
    assert all(name.count("[") == 1 for name in (row.nodeid for row in rows))
    file = "native/test_param_fixture.py"
    entry = _entry(
        "native-param",
        lane="fast",
        applies=("backend/app/api/**",),
        tests=(file,),
        cases=(f"{file}::test_param",),
    )
    plan = _plan(entry, ("backend/app/api/x.py",), scope="candidate")
    passed = reconcile.reconcile(plan, [_obs(plan, rows, selected_files=(file,))])
    claim = next(one for one in passed["claims"] if one["id"] == "native-param")
    assert claim["disposition"] == "pass"
    assert claim["hold"] is False
    assert passed["decision"] == "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"
    env_skip = {**env, "SKIP_B": "1"}
    xml2 = tmp_path / "native-param-skip.xml"
    ran2 = proc.run(
        (
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--junitxml={xml2}",
            str(test_file),
        ),
        cwd=tmp_path,
        env=env_skip,
        timeout=60,
    )
    assert ran2.code == 0, ran2.output
    skipped_rows = []
    for case in ET.parse(xml2).iter("testcase"):  # noqa: S314
        name = case.get("name") or ""
        nodeid = f"native/{test_file.name}::{name}"
        skipped_rows.append(
            reconcile.ObservedCase(
                nodeid=nodeid,
                file=nodeid.split("::", 1)[0],
                outcome="skipped" if case.find("skipped") is not None else "passed",
            )
        )
    held_result = reconcile.reconcile(
        plan, [_obs(plan, skipped_rows, selected_files=(file,), run_id="run-2")]
    )
    held = next(one for one in held_result["claims"] if one["id"] == "native-param")
    assert held["disposition"] == "unknown"
    assert held["reason_code"] == "skipped"
    assert held["hold"] is True


def test_stale_corrupt_interrupted_and_real_non_match_controls() -> None:
    entry = _entry(
        "control-claim",
        lane="db",
        applies=("backend/app/api/**",),
        tests=("backend/tests/test_manifest_reopen_db.py",),
        cases=(
            "backend/tests/test_manifest_reopen_db.py::test_owned_missing_wire_is_503_foreign_is_404",
        ),
    )
    plan = _plan(entry, ("backend/app/api/x.py",), scope="candidate")
    row = reconcile.ObservedCase(
        nodeid="backend/tests/test_manifest_reopen_db.py::test_owned_missing_wire_is_503_foreign_is_404",
        file="backend/tests/test_manifest_reopen_db.py",
        outcome="passed",
    )
    good = _obs(plan, [row])
    assert (
        next(c for c in reconcile.reconcile(plan, [good])["claims"] if c["id"] == "control-claim")[
            "disposition"
        ]
        == "pass"
    )
    stale = _obs(plan, [row], head="x" * 40, tree_sha="x" * 40)
    corrupt = _obs(plan, [row], problems=("unparseable_row",))
    interrupted = _obs(plan, [row], state="interrupted")
    for bad, reason in (
        (stale, "stale_tree"),
        (corrupt, "unparseable_row"),
        (interrupted, "interrupted"),
    ):
        result = reconcile.reconcile(plan, [bad])
        claim = next(c for c in result["claims"] if c["id"] == "control-claim")
        assert claim["disposition"] == "unknown"
        assert claim["reason_code"] == reason
        assert claim["hold"] is True
        assert result["computed_approval"] is False
    nonmatch = _plan(entry, ("docs/readme.md",), scope="candidate")
    clean = _obs(nonmatch, [], selected_files=())
    result = reconcile.reconcile(nonmatch, [clean])
    claim = next(c for c in result["claims"] if c["id"] == "control-claim")
    assert claim["disposition"] == "not applicable"
    assert claim["hold"] is False
    assert result["exit_code"] == 0


def test_existing_tenant_and_frozen_entries_bind_edition_controls() -> None:
    manifest = obligations.load(ROOT)
    by_id = {entry.id: entry for entry in manifest.entries}
    assert "tenant-isolation" in by_id
    assert "frozen-edition" in by_id
    tenant = by_id["tenant-isolation"]
    frozen = by_id["frozen-edition"]
    assert f"{TENANT_FILE}::test_postgres_scope_witness" in tenant.required_cases
    assert (
        f"{TENANT_FILE}::test_wrong_paper_publication_receipt_is_refused" in tenant.required_cases
    )
    assert f"{DB_FILE}::test_owned_missing_wire_is_503_foreign_is_404" in tenant.required_cases
    assert f"{DB_FILE}::test_owned_missing_wire_is_503_foreign_is_404" in frozen.required_cases
    assert (
        f"{BACKUP_FILE}::test_real_pg_restore_reopens_owned_edition_offline_after_tamper_refusal"
        in frozen.required_cases
    )
    assert (
        f"{SCHEMA_FILE}::test_append_only_guards_deny_update_bulk_and_upsert"
        in frozen.required_cases
    )
    assert tenant.approval == "owner"
    assert frozen.approval == "owner"
    plan = reconcile.plan(
        obligations.Manifest((tenant, frozen)),
        ("backend/app/api/editions.py", "backend/app/services/edition_artifacts.py"),
        "candidate",
        base="b" * 40,
        head="h" * 40,
        tree_sha="h" * 40,
    )
    rows = [
        reconcile.ObservedCase(
            nodeid=nodeid,
            file=nodeid.split("::", 1)[0],
            outcome="passed",
        )
        for nodeid in (*tenant.required_cases, *frozen.required_cases)
    ]
    obs = reconcile.Observation(
        run_id="run-1",
        base=plan["identity"]["base"],
        head=plan["identity"]["head"],
        tree_sha=plan["identity"]["tree_sha"],
        selected_files=tuple(sorted({one.file for one in rows})),
        rows=tuple(rows),
        policy_sha256=plan["identity"]["policy_sha256"],
        selector_revision=plan["identity"]["selector_revision"],
    )
    passed = reconcile.reconcile(plan, [obs])
    for ident in ("tenant-isolation", "frozen-edition"):
        claim = next(c for c in passed["claims"] if c["id"] == ident)
        assert claim["disposition"] == "pass"
        assert claim["approval"] == "owner"
    assert passed["computed_approval"] is False
    omitted_negative = [
        row
        for row in rows
        if not row.nodeid.endswith("test_owned_missing_wire_is_503_foreign_is_404")
    ]
    missing = reconcile.Observation(
        run_id="run-2",
        base=obs.base,
        head=obs.head,
        tree_sha=obs.tree_sha,
        selected_files=obs.selected_files,
        rows=tuple(omitted_negative),
        policy_sha256=obs.policy_sha256,
        selector_revision=obs.selector_revision,
    )
    held = reconcile.reconcile(plan, [missing])
    for ident in ("tenant-isolation", "frozen-edition"):
        claim = next(c for c in held["claims"] if c["id"] == ident)
        assert claim["disposition"] == "unknown"
        assert claim["reason_code"] == "missing_case"
        assert claim["hold"] is True
    wrong_edition = [
        reconcile.ObservedCase(nodeid=row.nodeid, file=row.file, outcome=row.outcome)
        for row in rows
    ]
    wrong_edition[0] = reconcile.ObservedCase(
        nodeid=wrong_edition[0].nodeid,
        file=wrong_edition[0].file,
        outcome="failed",
        reason_code="edition_mismatch",
    )
    broken = reconcile.Observation(
        run_id="run-3",
        base=obs.base,
        head=obs.head,
        tree_sha=obs.tree_sha,
        selected_files=obs.selected_files,
        rows=tuple(wrong_edition),
        policy_sha256=obs.policy_sha256,
        selector_revision=obs.selector_revision,
    )
    failed = reconcile.reconcile(plan, [broken])
    assert failed["decision"] == "FAIL"
    assert failed["exit_code"] == 1
