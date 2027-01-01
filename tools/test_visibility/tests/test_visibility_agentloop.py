"""Agent-loop routes over a seeded DuckDB lake, plus verify.yml wiring checks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[3]
TOOL_DIR = ROOT / "tools"
sys.path.insert(0, str(ROOT))

from tools.test_visibility import (  # noqa: E402
    agentloop,
    agentloop_sections,
)

# why: pytest importlib mode omits this directory from sys.path; load seedutil by path · tools/test_visibility
# why: see test_schemathesis_app.py for the same loader pattern · tools/test_visibility
# why: lake.ensure_schema owns schema DDL, never hand-copied here · tools/test_visibility
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

A = "backend/tests/test_a.py"
FLAKY = f"{A}::test_flaky"
SLOW = f"{A}::test_slow"
NEW = f"{A}::test_new"
GONE = f"{A}::test_gone"


@pytest.fixture()
def conn():
    c = seed_conn()
    runs = [
        ("r1", "2026-01-01T00:00:00", "ci-backend", "red", 9, 1),
        ("r2", "2026-01-02T00:00:00", "ci-backend", "red", 8, 2),
        ("r3", "2026-01-03T00:00:00", "ci-backend", "green", 10, 1),
    ]
    for run_id, started, stage, verdict, passed, failed in runs:
        insert_run(
            c,
            run_id=run_id,
            started_at=started,
            finished_at=started,
            stage=stage,
            exit_code=0,
            verdict=verdict,
            passed=passed,
            failed=failed,
            skipped=0,
            xfail=0,
            host="ci",
        )
    results = [
        # why: tuple columns run/nodeid/outcome/signature/total_ms · tools/test_visibility
        ("r1", FLAKY, "passed", None, 100),
        ("r1", SLOW, "passed", None, 12000),
        ("r1", NEW, "passed", None, 50),
        ("r1", GONE, "failed", "sig-gone", 60),
        ("r2", FLAKY, "failed", "sig-flaky", 110),
        ("r2", SLOW, "passed", None, 14000),
        ("r2", NEW, "passed", None, 55),
        ("r2", GONE, "failed", "sig-gone", 65),
        ("r3", FLAKY, "failed", "sig-flaky", 100),
        ("r3", SLOW, "passed", None, 19000),
        ("r3", NEW, "failed", "sig-new", 70),
        ("r3", GONE, "passed", None, 60),
    ]
    for run_id, nodeid, outcome, sig, total in results:
        insert_result(
            c,
            run_id=run_id,
            nodeid=nodeid,
            file=A,
            line=1,
            outcome=outcome,
            reason_code="assertion" if outcome == "failed" else "ok",
            signature=sig,
            setup_ms=1,
            call_ms=total - 2,
            teardown_ms=1,
            total_ms=total,
            attempt=1,
        )
    for signature, normalized, sample, first_run, last_run, seen_count in (
        (
            "sig-new",
            "assert in test_a.py",
            "AssertionError backend/tests/test_a.py:42 boom",
            "r1",
            "r3",
            5,
        ),
        (
            "sig-flaky",
            "flaky in test_a.py",
            "Timeout backend/tests/test_a.py flaky-token",
            "r1",
            "r3",
            2,
        ),
        ("sig-other", "other", "Error harness/tests/test_b.py unrelated-token", "r1", "r1", 1),
    ):
        insert_row(
            c,
            "signatures",
            signature=signature,
            normalized=normalized,
            sample=sample,
            first_run=first_run,
            last_run=last_run,
            seen_count=seen_count,
        )
    for run_id, corpus_present, parameters in (
        ("r2", True, '{"x": 1}'),
        ("r3", False, '{"x": 2}'),
    ):
        insert_row(
            c,
            "env_snapshots",
            run_id=run_id,
            python_version="3.13",
            pillow_version="11.0" if run_id == "r2" else "12.0",
            platform="linux",
            corpus_present=corpus_present,
            model_files_present=True,
            parameters=parameters,
            extra=None,
        )
    yield c
    c.close()


def test_brief_matches_files(conn):
    body = agentloop.brief(files=["test_a.py"], conn=conn)
    assert "sig-new" in body
    assert "sig-other" not in body
    assert "unrelated-token" not in body
    assert FLAKY in body
    assert "ci-backend" in body
    assert SLOW in body


def test_brief_empty_sections_say_none_recorded(conn):
    body = agentloop.brief(files=["no-such-file-xyz"], conn=conn)
    assert "none recorded" in body


def test_file_friction_dry_run_files_nothing(conn, capsys):
    assert agentloop.file_friction(conn=conn, dry_run=True) == ["sig-new"]
    out = capsys.readouterr().out
    assert "would file:" in out and "sig-new" in out
    assert conn.execute("SELECT COUNT(*) FROM friction_filed").fetchone()[0] == 0


def test_file_friction_delegates_to_writer_seam(conn, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(
        agentloop,
        "file_friction_entry",
        lambda text, dry_run=False: sent.append(text) or True,
    )
    assert agentloop.file_friction(conn=conn) == ["sig-new"]
    assert len(sent) == 1
    assert len(sent[0].encode()) <= 280
    assert "investigate" in sent[0] and NEW in sent[0]
    rows = conn.execute("SELECT signature FROM friction_filed").fetchall()
    assert rows == [("sig-new",)]


def test_friction_writer_is_frozen_and_caps_bytes(capsys):
    assert agentloop.file_friction_entry("word " * 200) is False
    assert "not configured" in capsys.readouterr().err
    assert agentloop.file_friction_entry("hello", dry_run=True) is True
    assert "would file: hello" in capsys.readouterr().out


D1 = "2026-12-29T00:00:00"
D2 = "2026-12-30T00:00:00"
D3 = "2026-12-31T00:00:00"
N1 = "backend/tests/test_a.py::test_one"
N2 = "backend/tests/test_a.py::test_two"
CHANGED = ["backend/app/a.py", "backend/app/b.py"]
CB = "ci-backend"
CBS = "ci-backend-slow"


def _run(c, rid, day, passed=2, failed=0, stage="verify-shard"):
    c.execute(
        "INSERT INTO runs (run_id, started_at, finished_at, stage, verdict, passed, failed)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        [rid, day, day, stage, "green" if not failed else "red", passed, failed],
    )


def _res(c, rid, node, outcome="passed", sig=None, reason="assertion", ms=100):
    c.execute(
        "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code,"
        " signature, setup_ms, call_ms, teardown_ms, total_ms, attempt)"
        " VALUES (?, ?, ?, 1, ?, ?, ?, 1, ?, 1, ?, 1)",
        [rid, node, node.split("::")[0], outcome, reason, sig, ms - 2, ms],
    )


def _git(c, rid, sha, dirty=False):
    c.execute(
        "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?, ?, 'feature', ?)",
        [rid, sha, dirty],
    )


def _env(c, rid, py="3.13.15", pil="13.0.0", plat="Linux-x86_64", extra=None):
    c.execute(
        "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
        " corpus_present, model_files_present, parameters, extra) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [rid, py, pil, plat, True, True, "{}", extra],
    )


def _sel(c, rid, base, head, selected, changed, mode="verify-changed:selected"):
    c.execute(
        "INSERT INTO selection_runs (run_id, pr, base_sha, head_sha, selected_nodeids,"
        " reasons, changed_files, mode) VALUES (?, '445', ?, ?, ?, ?, ?, ?)",
        [rid, base, head, selected, ["imports"] * len(selected), changed, mode],
    )


def _green():
    c = seed_conn()
    for rid, day, sha in (("r1", D1, "1" * 40), ("r2", D2, "2" * 40)):
        _run(c, rid, day)
        _res(c, rid, N1)
        _res(c, rid, N2)
        _git(c, rid, sha)
        _env(c, rid)
    _sel(c, "r2", "1" * 40, "2" * 40, ["backend/tests/test_a.py"], CHANGED)
    return c


def test_pr_comment_green_scope_selection_links_and_receipts(monkeypatch):
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    c = _green()
    body = agentloop.pr_comment_body(conn=c)
    assert body == (
        f"{agentloop.START_MARKER}\n## Test visibility\n\n"
        "**Scope:** 2 tests across 1 file in `verify-shard` · impact-selected: 1 test file"
        " from 2 changed paths · base `111111111111` → head `222222222222`\n\n"
        "No notable changes.\n\n"
        f"{agentloop.END_MARKER}\n"
    )
    assert len(body.splitlines()) <= 10
    c.execute("UPDATE selection_runs SET mode='verify-changed:fallback', selected_nodeids=[]")
    assert "full suite (selection fell back; 2 changed paths)" in agentloop.pr_comment_body(conn=c)
    c.execute("DELETE FROM selection_runs")
    assert "selection not recorded for this run" in agentloop.pr_comment_body(conn=c)
    _sel(c, "sel-1", "1" * 40, "2" * 40, [N1, N2], ["a.py"], "coverage")
    assert "impact-selected: 2 tests from 1 changed path" in agentloop.pr_comment_body(conn=c)
    _run(c, "receipt-newest", D3, stage="receipt")
    assert "receipt" not in agentloop.pr_comment_body(conn=c)
    monkeypatch.setenv("GITHUB_REPOSITORY", "dkhatod/thedailytea")
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    c.execute("UPDATE git_snapshots SET dirty=true WHERE run_id='r2'")
    linked = agentloop.pr_comment_body(conn=c)
    assert "[workflow run](https://github.com/dkhatod/thedailytea/actions/runs/999)" in linked
    assert f"/commit/{'2' * 40}" in linked and "uncommitted worktree snapshot" in linked
    c.close()
    empty = seed_conn()
    assert "No test runs recorded" in agentloop.pr_comment_body(conn=empty)
    empty.close()


def test_pr_comment_failures_fixed_and_same_stage_pairing():
    c = seed_conn()
    _run(c, "r1", D1, passed=0, failed=3)
    _run(c, "r2", D2, passed=2, failed=2)
    _res(c, "r1", "backend/tests/test_a.py::test_fixed", "failed", "sig-fixed")
    _res(c, "r1", "backend/tests/test_a.py::test_gone", "failed", "sig-gone", "timeout")
    _res(c, "r1", "backend/tests/test_a.py::test_same", "failed", "sig-same")
    _res(c, "r2", "backend/tests/test_a.py::test_new", "failed", "sig-new")
    _res(c, "r2", "backend/tests/test_a.py::test_same", "failed", "sig-same")
    _res(c, "r2", "backend/tests/test_a.py::test_fixed")
    _res(c, "r2", "backend/tests/test_a.py::test_gone")
    body = agentloop.pr_comment_body(conn=c)
    assert "### Failures" in body and "No notable changes." not in body
    assert "- `test_a.py::test_new` — assertion (new)" in body
    assert "- `test_a.py::test_same` — assertion" in body
    assert "test_same` — assertion (new)" not in body
    assert "Fixed since the previous same-stage run:" in body
    assert "`test_a.py::test_fixed`, `test_a.py::test_gone`" in body
    c.execute("UPDATE test_results SET outcome='passed' WHERE run_id='r2' AND outcome='failed'")
    fixed_body = agentloop.pr_comment_body(conn=c)
    c.close()
    assert "### Fixed" in fixed_body and "- `test_a.py::test_fixed` — now passing" in fixed_body
    paired = seed_conn()
    for rid, day, stage in (("r1", D1, CB), ("r2", D2, CBS), ("r3", D3, CB)):
        _run(paired, rid, day, stage=stage)
    _res(paired, "r1", "backend/tests/test_a.py::test_same", "failed", "sig-same")
    _res(paired, "r2", "backend/tests/test_a.py::test_other", "failed", "sig-other")
    _res(paired, "r3", "backend/tests/test_a.py::test_same", "failed", "sig-same")
    paired_body = agentloop.pr_comment_body(conn=paired)
    paired.close()
    assert "in `ci-backend`" in paired_body and "ci-backend-slow" not in paired_body
    assert "(new)" not in paired_body and "Fixed since" not in paired_body
    cross = seed_conn()
    _run(cross, "r1", D1, stage=CB)
    _run(cross, "r2", D2, stage=CBS)
    cross_body = agentloop.pr_comment_body(conn=cross)
    cross.close()
    assert "run `ci-backend-slow`" in cross_body
    assert "No earlier same-stage run found, so there is no baseline to compare." in cross_body
    assert "compared across stages" not in cross_body


def test_pr_comment_baseline_failure_needs_passing_result_for_fixed():
    cases = (
        ("absent", None, None, "not in latest run"),
        ("skipped", "skipped", "skip", "skipped in latest run"),
        ("xfail", "xfail", "xfail", "xfail in latest run"),
    )
    for label, outcome, reason, expected in cases:
        c = seed_conn()
        _run(c, "r1", D1, passed=0, failed=1)
        _run(c, "r2", D2, passed=1)
        _res(c, "r1", "backend/tests/test_a.py::test_gone", "failed", "sig-gone")
        _res(c, "r2", "backend/tests/test_a.py::test_other")
        if outcome is not None:
            _res(c, "r2", "backend/tests/test_a.py::test_gone", outcome, None, reason)
        body = agentloop.pr_comment_body(conn=c)
        c.close()
        assert "### Fixed" not in body, label
        assert "now passing" not in body, label
        assert "test_gone" in body and expected in body, label


def test_pr_comment_xfail_is_not_a_failure():
    for outcome in ("xfail", "xfailed"):
        c = seed_conn()
        _run(c, "r1", D1, passed=1)
        _res(c, "r1", "backend/tests/test_a.py::test_expected", outcome, None, "xfail")
        body = agentloop.pr_comment_body(conn=c)
        c.close()
        assert "### Failures" not in body and "test_expected" not in body, outcome
        assert "No notable changes." in body, outcome


def test_pr_comment_cross_stage_fallback_is_not_same_stage_baseline():
    c = seed_conn()
    _run(c, "r1", D1, passed=9, failed=1, stage=CB)
    _res(c, "r1", "backend/tests/test_a.py::test_one", "failed", "sig-one")
    _run(c, "r2", D2, passed=1, failed=1, stage=CBS)
    _res(c, "r2", "backend/tests/test_a.py::test_two", "failed", "sig-two")
    body = agentloop.pr_comment_body(conn=c)
    c.close()
    assert "### Failures" in body and "test_two" in body
    assert "No earlier same-stage run found, so there is no baseline to compare." in body
    assert "previous same-stage run" not in body and "Fixed since" not in body
    assert " (new)" not in body


def test_pr_comment_regressions_are_scoped_to_latest_run():
    c = seed_conn()
    for i in range(1, 7):
        rid = f"r{i}"
        _run(c, rid, f"2026-12-{20 + i:02d}T00:00:00", passed=1)
        _res(c, rid, "backend/tests/test_a.py::test_slow", ms=60000 if i == 6 else 1000)
    _run(c, "r7", "2026-12-27T00:00:00", passed=1)
    _res(c, "r7", "backend/tests/test_a.py::test_fast")
    out_of_run = agentloop.pr_comment_body(conn=c)
    assert "Slow regressions" not in out_of_run and "test_slow" not in out_of_run
    _res(c, "r7", "backend/tests/test_a.py::test_slow", ms=60000)
    in_run = agentloop.pr_comment_body(conn=c)
    c.close()
    assert "### Slow regressions" in in_run
    assert "- `test_a.py::test_slow` — 60s vs 1s (+59s, +5900%)" in in_run


def test_pr_comment_head_fallback_selection_is_labeled_pr_selection():
    c = _green()
    c.execute("DELETE FROM selection_runs")
    _sel(c, "sel-other-run", "1" * 40, "2" * 40, [], ["a.py"], mode="all")
    body = agentloop.pr_comment_body(conn=c)
    assert "PR selection: full suite" in body
    assert "2 tests across 1 file in `verify-shard`" in body
    c.execute("UPDATE selection_runs SET mode='verify-changed:fallback'")
    fallback = agentloop.pr_comment_body(conn=c)
    c.close()
    assert "PR selection: full suite (selection fell back; 1 changed path)" in fallback


def test_pr_comment_first_run_env_changes_and_regressions():
    first = seed_conn()
    _run(first, "r1", D1, passed=1)
    _res(first, "r1", N1)
    _env(first, "r1", "3.13.18", extra='{"cwd": "/x", "hostname": "h"}')
    first_body = agentloop.pr_comment_body(conn=first)
    first.close()
    assert "First recorded run for this stage, so there is no baseline to compare." in first_body
    assert (
        "selection not recorded for this run" in first_body and "commit not recorded" in first_body
    )
    assert "No notable changes." in first_body and "Environment" not in first_body
    for banned in ("previous `none`", "None", "cwd", "hostname"):
        assert banned not in first_body
    changed = seed_conn()
    _run(changed, "r1", D1, passed=1)
    _run(changed, "r2", D2, passed=1)
    _env(changed, "r1", "3.13.15", "13.0.0", "Linux-x86_64")
    _env(changed, "r2", "3.13.18", "12.0.0", "Linux-7.0.0-azure", '{"cwd": "/x", "hostname": "h"}')
    env_body = agentloop.pr_comment_body(conn=changed)
    changed.close()
    assert "### Environment changes" in env_body
    assert "- Python: `3.13.15` → `3.13.18`" in env_body
    assert "- Pillow: `13.0.0` → `12.0.0`" in env_body
    assert "Linux-7.0.0-azure" in env_body and "hostname" not in env_body and "cwd" not in env_body
    assert "corpus" not in env_body and "model_files" not in env_body
    reg = seed_conn()
    for i in range(1, 8):
        _run(reg, f"r{i}", f"2026-12-{20 + i:02d}T00:00:00", passed=1)
        _res(reg, f"r{i}", "backend/tests/test_a.py::test_slow", ms=60000 if i == 7 else 1000)
    reg_body = agentloop.pr_comment_body(conn=reg)
    assert "### Slow regressions" in reg_body
    assert "- `test_a.py::test_slow` — 60s vs 1s (+59s, +5900%)" in reg_body
    for banned in ("# Regressions", "Takeaway", "At most 200 rows", "caller-supplied"):
        assert banned not in reg_body
    reg.close()


def test_pr_comment_has_no_raw_report_headings_or_internal_noise():
    green = _green()
    failing = _green()
    _res(failing, "r2", "backend/tests/test_a.py::test_bad", "failed", "sig-bad")
    bodies = [agentloop.pr_comment_body(conn=c) for c in (green, failing)]
    for c in (green, failing):
        c.close()
    for body in bodies:
        assert "\n\n\n" not in body and body.count("## Test visibility") == 1
        assert not any(line.startswith("# ") for line in body.splitlines())
        assert "# Regressions" not in body and "Takeaway" not in body
        assert "At most 200 rows" not in body and "caller-supplied" not in body
        assert "hostname" not in body and "cwd" not in body
        assert "previous `none`" not in body and "run diff" not in body
        assert "### Counts" not in body and "None →" not in body
        assert "Touched seams" not in body


def test_pr_comment_builder_registry_and_truncation(capsys):
    names = [builder.__name__ for builder in agentloop_sections.SECTION_BUILDERS]
    assert names == ["_section_failures", "_section_regressions", "_section_environment"]
    marked = agentloop.START_MARKER + "\n## Test visibility\n\n" + "x" * 70000
    marked += f"\n{agentloop.END_MARKER}\n"
    assert agentloop.upsert_pr_comment(7, marked, dry_run=True) == 0
    out = capsys.readouterr().out
    assert len(out) <= 60001 and out.count(agentloop.START_MARKER) == 1
    assert out.count(agentloop.END_MARKER) == 1 and out.rstrip().endswith(agentloop.END_MARKER)
    assert "truncated" in out


def test_post_pr_comment_dry_run_prints_body_rc0(conn, monkeypatch, capsys):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert agentloop.post_pr_comment(dry_run=True, conn=conn) == 0
    assert agentloop.START_MARKER in capsys.readouterr().out


def test_quarantine_header_and_candidate(conn):
    body = agentloop.quarantine_candidates(conn=conn)
    assert "candidates only — no test is skipped by this" in body
    assert FLAKY in body
    assert SLOW not in body


def test_routes_registry_and_generic_dispatch(conn, capsys):
    assert set(agentloop.ROUTES) == {
        "brief",
        "pr-comment",
        "friction",
        "quarantine",
        "run-health",
        "digest",
    }
    assert {name: spec.write_mode for name, spec in agentloop.ROUTES.items()} == {
        "brief": "read",
        "pr-comment": "write",
        "friction": "write",
        "quarantine": "read",
        "run-health": "read",
        "digest": "read",
    }
    with pytest.raises(ValueError):
        agentloop.RouteSpec("bad", lambda: None, "sideways")
    assert "sig-new" in agentloop.ROUTES["brief"].handler(conn=conn, files=["test_a.py"])
    assert agentloop.ROUTES["friction"].handler(conn=conn, dry_run=True) == ["sig-new"]
    capsys.readouterr()
    assert "ci-backend" in agentloop.ROUTES["run-health"].handler(conn=conn)


def test_run_health(conn):
    assert "ci-backend" in agentloop.run_health(conn=conn)


def test_verify_workflow_wiring():
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    assert "make land-check BASE=" in text and "make land-suite" in text
    assert "observe run ci-backend" not in text
    assert "CI_BACKEND_FAST_RC" not in text and "CI_BACKEND_SLOW_RC" not in text
    assert (
        "actions/upload-artifact@" in text
        and "retention-days: 14" in text
        and text.count("if: always()") >= 3
    )
    assert "observe ingest" in text and "observe pr-comment --post" in text
    assert "github.event_name == 'pull_request'" in text and "continue-on-error: true" in text
    head, _, tail = text.partition("\njobs:")
    top_permissions = head.split("\npermissions:", 1)[1].split("\nenv:", 1)[0]
    assert "pull-requests:" not in top_permissions
    backend = tail.split("\n  frontend:", 1)[0]
    assert "Test gate verdict (observed rc)" not in backend and "pull-requests:" not in backend
    telemetry = tail.split("\n  telemetry:", 1)[1].split("\n  land-suite:", 1)[0]
    assert "pull-requests: write" in telemetry and tail.count("pull-requests: write") == 1
    assert "pull-requests:" not in tail.split("\n  frontend:", 1)[1].split("pull-requests: read")[0]
    assert "npm run test:e2e:smoke" in text and "pytest backend/tests harness/tests" not in backend


def test_verify_workflow_error_budget_warn_only_step():
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    _, _, tail = text.partition("\njobs:")
    telemetry = tail.split("\n  telemetry:", 1)[1].split("\n  land-suite:", 1)[0]
    assert telemetry.count("- name: Error budget (warn-only)") == 1
    assert text.count("- name: Error budget (warn-only)") == 1
    eb_start = telemetry.index("- name: Error budget (warn-only)")
    eb_block = telemetry[eb_start:].split("\n      - ", 1)[0]
    assert "if: always()" in eb_block and "continue-on-error: true" in eb_block
    assert (
        "run: uv run python tools/observe report error-budget --strict --runs-window 20" in eb_block
    )
    assert (
        "GITHUB_ENV" not in eb_block
        and "CI_BACKEND_FAST_RC" not in eb_block
        and "CI_BACKEND_SLOW_RC" not in eb_block
    )
    assert (
        telemetry.index("observe ingest") < eb_start < telemetry.index("observe pr-comment --post")
    )
    assert "Test gate verdict (observed rc)" not in telemetry


def test_digest_route_clusters_failures_by_signature(conn):
    body = agentloop.digest(conn=conn)
    assert "Failure digest" in body
    assert body.index("sig-gone") < body.index("sig-new")
    assert GONE in body and FLAKY in body
    assert agentloop.ROUTES["digest"].write_mode == "read"


def test_digest_names_truncated_clusters(conn):
    for i in range(55):
        sig = f"sig-x{i:02d}"
        sql = (
            "INSERT INTO test_results (run_id,nodeid,file,line,outcome,reason_code,"
            "signature,setup_ms,call_ms,teardown_ms,total_ms,attempt)"
            " VALUES ('r3',?, ?, 1, 'failed', 'assertion', ?, 1, 1, 1, 3, 1)"
        )
        conn.execute(sql, [f"{A}::test_x{i}", A, sig])
    body = agentloop.digest(conn=conn)
    shown = [ln for ln in body.splitlines() if ln.startswith("- `sig-")]
    assert len(shown) == 50 and "more signature" in body


def _stage_conn(run_rows):
    c = seed_conn()
    for run_id, started, stage, passed, failed, skipped in run_rows:
        insert_run(
            c,
            run_id=run_id,
            started_at=started,
            finished_at=started,
            stage=stage,
            exit_code=0,
            verdict="green",
            passed=passed,
            failed=failed,
            skipped=skipped,
            xfail=0,
            host="ci",
        )
    return c
