"""Agent-loop routes over a seeded DuckDB lake, plus verify.yml wiring checks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import (  # noqa: E402
    agentloop,
    agentloop_sections,
)

# Shared lake seeding, loaded by path: pytest's importlib mode never puts
# this directory on sys.path (see test_schemathesis_app.py). The schema
# comes from lake.ensure_schema — never a hand-copied DDL here.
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
        # run, nodeid, outcome, signature, total_ms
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
            reason_code="x",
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
    assert FLAKY in body  # flaky section
    assert "ci-backend" in body  # last verdict per stage
    assert SLOW in body  # near-timeout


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


def test_friction_writer_uses_harness_cli_and_caps_bytes(monkeypatch, capsys):
    calls: list[list[str]] = []

    class Proc:
        returncode = 0

    def fake_run(args, **_kw):
        calls.append(args)
        return Proc()

    monkeypatch.setattr(agentloop.subprocess, "run", fake_run)
    assert agentloop.file_friction_entry("word " * 200) is True
    assert calls[0][1].endswith("harness.py")
    assert calls[0][2] == "friction"
    assert len(calls[0][3].encode()) <= 280
    assert agentloop.file_friction_entry("hello", dry_run=True) is True
    assert "would file: hello" in capsys.readouterr().out
    assert len(calls) == 1  # dry-run invoked no subprocess


def test_pr_comment_body_marker_delta_env_and_regression(conn):
    body = agentloop.pr_comment_body(conn=conn)
    assert body.startswith(agentloop.START_MARKER)
    assert agentloop.END_MARKER in body
    assert "sig-new" in body  # new failure signature
    assert "sig-gone" in body  # removed failure signature
    assert "pillow" in body and "12.0" in body  # env delta
    # Top regression names the slow nodeid (inline: +5000ms; reports.py,
    # when present: a median-delta table row) -- it appears nowhere else.
    assert SLOW in body


def test_post_pr_comment_dry_run_prints_body_rc0(conn, monkeypatch, capsys):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert agentloop.post_pr_comment(dry_run=True, conn=conn) == 0
    assert agentloop.START_MARKER in capsys.readouterr().out


def test_upsert_writer_dry_run_prints_and_caps(capsys):
    assert agentloop.upsert_pr_comment(7, "x" * 70000, dry_run=True) == 0
    assert len(capsys.readouterr().out) <= 60001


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
    modes = {name: spec.write_mode for name, spec in agentloop.ROUTES.items()}
    assert modes == {
        "brief": "read",
        "pr-comment": "write",
        "friction": "write",
        "quarantine": "read",
        "run-health": "read",
        "digest": "read",
    }
    with pytest.raises(ValueError):
        agentloop.RouteSpec("bad", lambda: None, "sideways")
    brief_body = agentloop.ROUTES["brief"].handler(conn=conn, files=["test_a.py"])
    assert "sig-new" in brief_body
    assert agentloop.ROUTES["friction"].handler(conn=conn, dry_run=True) == ["sig-new"]
    capsys.readouterr()
    assert "ci-backend" in agentloop.ROUTES["run-health"].handler(conn=conn)


def test_section_builders_are_composable():
    assert [
        agentloop_sections._section_counts,
        agentloop_sections._section_signatures,
        agentloop_sections._section_regressions,
        agentloop_sections._section_env_delta,
        agentloop_sections._section_seams,
    ] == agentloop.SECTION_BUILDERS


def test_run_health(conn):
    assert "ci-backend" in agentloop.run_health(conn=conn)


def test_verify_workflow_wiring():
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    # RP0: both real pytest gate runs are observed, rc captured for the final gate.
    assert (
        "observe run ci-backend -- uv run pytest backend/tests harness/tests"
        ' -x -q -m "not slow"' in text
    )
    slow_wrap = (
        "observe run ci-backend-slow -- uv run pytest backend/tests harness/tests -q -m slow"
    )
    assert slow_wrap in text
    assert "CI_BACKEND_FAST_RC" in text and "CI_BACKEND_SLOW_RC" in text
    assert 'exit "$gate_rc"' in text
    # Artifact upload runs even on failure, with retention.
    assert "actions/upload-artifact@" in text
    assert "retention-days: 14" in text
    assert text.count("if: always()") >= 3
    # Ingest + PR comment are non-masking; comment only on PR events.
    assert "observe ingest" in text
    assert "observe pr-comment --post" in text
    assert "github.event_name == 'pull_request'" in text
    assert "continue-on-error: true" in text
    # write permission scoped to backend job only (top level stays read-only).
    head, _, tail = text.partition("\njobs:")
    top_permissions = head.split("\npermissions:", 1)[1].split("\nenv:", 1)[0]
    assert "pull-requests:" not in top_permissions  # top level stays read-only
    backend = tail.split("\n  frontend:", 1)[0]
    assert "pull-requests: write" in backend
    assert "pull-requests:" not in tail.split("\n  frontend:", 1)[1].split("pull-requests: read")[0]
    # Other jobs' gate commands untouched.
    assert "npm run test:e2e:smoke" in text
    assert "uv run pytest backend/tests harness/tests -q -m slow\n" not in text.replace(
        "observe run ci-backend-slow -- uv run pytest backend/tests harness/tests -q -m slow", ""
    )


def test_verify_workflow_error_budget_warn_only_step():
    text = (ROOT / ".github/workflows/verify.yml").read_text()
    _, _, tail = text.partition("\njobs:")
    backend = tail.split("\n  frontend:", 1)[0]
    # Exactly one warn-only error-budget strict step, inside the backend job.
    assert backend.count("- name: Error budget (warn-only)") == 1
    assert text.count("- name: Error budget (warn-only)") == 1
    eb_start = backend.index("- name: Error budget (warn-only)")
    eb_block = backend[eb_start:].split("\n      - ", 1)[0]
    assert "if: always()" in eb_block
    assert "continue-on-error: true" in eb_block
    assert (
        "run: uv run python harness/bin/observe report error-budget "
        "--strict --runs-window 20" in eb_block
    )
    # Gate safety: the step records no rc into $GITHUB_ENV (the only channel
    # the final gate reads), so its --strict exit 1 cannot fail the job.
    assert "GITHUB_ENV" not in eb_block
    assert "CI_BACKEND_FAST_RC" not in eb_block
    assert "CI_BACKEND_SLOW_RC" not in eb_block
    # Placement: after the explicit ingest (fresh lake), before the
    # PR-comment step; the final gate still comes last.
    assert backend.index("observe ingest") < eb_start
    assert eb_start < backend.index("observe pr-comment --post")
    gate_start = backend.index("- name: Test gate verdict (observed rc)")
    assert eb_start < gate_start
    # The final gate reads only the two recorded test/observer rcs and
    # never references the error-budget strict result.
    gate_block = backend[gate_start:]
    # Since 13 Dec the gate reads each rc with `printenv` and refuses a MISSING one, so the
    # `${VAR:-0}` form this test used to demand is exactly what was removed: `:-0` made a skipped
    # or renamed step indistinguishable from green. The property is unchanged -- both rcs are
    # read, nothing else is.
    assert "CI_BACKEND_FAST_RC" in gate_block and "CI_BACKEND_SLOW_RC" in gate_block
    assert ":-0}" not in gate_block, "a missing rc must fail the gate, not default to success"
    for leak in ("error-budget", "error_budget", "ERROR_BUDGET", "--strict"):
        assert leak not in gate_block


def test_digest_route_clusters_failures_by_signature(conn):
    """The owner-facing digest: clusters, not dumps (first = fix first)."""
    body = agentloop.digest(conn=conn)
    assert "Failure digest" in body
    # sig-gone and sig-flaky each failed 2 results; sig-new failed 1.
    assert body.index("sig-gone") < body.index("sig-new")
    assert GONE in body and FLAKY in body
    assert agentloop.ROUTES["digest"].write_mode == "read"


def test_digest_names_truncated_clusters(conn):
    """D5: a capped digest must say how many signatures it did not show."""
    for i in range(55):
        sig = f"sig-x{i:02d}"
        conn.execute(
            "INSERT INTO test_results (run_id,nodeid,file,line,outcome,reason_code,"
            "signature,setup_ms,call_ms,teardown_ms,total_ms,attempt)"
            " VALUES ('r3',?, ?, 1, 'failed', 'assertion', ?, 1, 1, 1, 3, 1)",
            [f"{A}::test_x{i}", A, sig],
        )
    body = agentloop.digest(conn=conn)
    shown = [ln for ln in body.splitlines() if ln.startswith("- `sig-")]
    assert len(shown) == 50
    assert "more signature" in body


def _seam_ctx(conn):
    latest = ("r2", None, None, "ci-backend", 0, "red", 8, 2, 0, 0, "ci")
    previous = ("r1", None, None, "ci-backend", 0, "red", 9, 1, 0, 0, "ci")
    return agentloop_sections._DiffContext(conn=conn, latest=latest, previous=previous, history=[])


def test_section_seams_renders_touch_and_candidates(conn, monkeypatch):
    import seams

    seen: dict = {}

    def fake_touched(paths, root=None):
        seen["paths"] = list(paths)
        seen["root"] = root
        return [
            SimpleNamespace(
                path="backend/app/services/x.py",
                domain="services",
                tier="spec",
                tiers=("gated", "spec"),
                seam_warn=True,
                checks=[
                    "uv run pytest backend/tests/test_x.py -q",
                    "uv run ruff check backend/app/services/x.py",
                ],
            ),
            SimpleNamespace(
                path="notes/plain.txt",
                domain=None,
                tier=None,
                tiers=(),
                seam_warn=False,
                checks=[],
            ),
        ]

    monkeypatch.setattr(seams, "touched_seams", fake_touched)
    monkeypatch.setattr(
        agentloop_sections,
        "_changed_files",
        lambda ctx: ["backend/app/services/x.py", "notes/plain.txt"],
    )
    monkeypatch.setattr(
        agentloop_sections,
        "_candidate_tests",
        lambda paths: {"backend/app/services/x.py": ["backend/tests/test_x.py"]},
    )
    out = agentloop_sections._section_seams(_seam_ctx(conn))
    assert "### Touched seams" in out
    assert "backend/app/services/x.py" in out
    assert "services" in out and "gated/spec" in out
    assert "uv run pytest backend/tests/test_x.py -q" in out
    assert "+1 more" in out  # second configured check counted, not dumped
    assert "backend/tests/test_x.py" in out  # candidate consuming test
    assert "notes/plain.txt" not in out  # no seam_warn and no tiers: filtered
    assert seen["root"] is not None and Path(seen["root"]) == ROOT


def test_section_seams_empty_diff_returns_empty(conn, monkeypatch):
    def explode(paths, root=None):  # pragma: no cover - must not be reached
        raise AssertionError("touched_seams called on empty diff")

    monkeypatch.setattr(agentloop_sections, "_changed_files", lambda ctx: [])
    monkeypatch.setattr(agentloop_sections, "_touched_seams", explode, raising=False)
    assert agentloop_sections._section_seams(_seam_ctx(conn)) == ""


def test_changed_files_git_diff_argv_and_failsoft(conn, monkeypatch):
    conn.execute("INSERT INTO git_snapshots VALUES ('r1', 'aaa111', 'br', false, 's', NULL)")
    conn.execute("INSERT INTO git_snapshots VALUES ('r2', 'bbb222', 'br', false, 's', NULL)")
    calls: list[tuple] = []
    proc = SimpleNamespace(
        returncode=0, stdout="backend/app/x.py\n\nbackend/tests/test_x.py\n", stderr=""
    )

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return proc

    monkeypatch.setattr(agentloop_sections.subprocess, "run", fake_run)
    ctx = _seam_ctx(conn)
    assert agentloop_sections._changed_files(ctx) == [
        "backend/app/x.py",
        "backend/tests/test_x.py",
    ]
    args, kwargs = calls[0]
    assert args == ["git", "diff", "--name-only", "aaa111", "bbb222"]
    assert kwargs["cwd"] == ROOT
    assert kwargs["timeout"] == 10
    proc.returncode = 128  # unresolvable sha / git failure: fail-soft
    assert agentloop_sections._changed_files(ctx) == []
    # Missing snapshot rows: no git call at all.
    calls.clear()
    ghost = agentloop_sections._DiffContext(conn=conn, latest=("rX",), previous=("rY",), history=[])
    assert agentloop_sections._changed_files(ghost) == []
    assert calls == []


def test_section_seams_registered_last():
    assert agentloop.SECTION_BUILDERS[-1] is agentloop_sections._section_seams


def test_pr_comment_body_omits_empty_seams_section(conn):
    # Fixture has no git_snapshots rows, so the seams builder returns ""
    # and pr_comment_body must skip it without leaving blank-line runs.
    body = agentloop.pr_comment_body(conn=conn)
    assert "Touched seams" not in body
    assert "\n\n\n" not in body


def _stage_conn(run_rows):
    """In-memory lake with (run_id, started, stage, passed, failed, skipped) runs."""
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


def _header_line(body: str) -> str:
    return next(line for line in body.splitlines() if line.startswith("Latest `"))


def test_pr_comment_pairs_same_stage_not_interleaved_run():
    # ci-backend r1, ci-backend-slow r2, ci-backend r3 (latest): the diff
    # must pair r3 with r1, not with the interleaved slow run r2.
    c = _stage_conn(
        [
            ("r1", "2026-01-01T00:00:00", "ci-backend", 9, 1, 1),
            ("r2", "2026-01-02T00:00:00", "ci-backend-slow", 50, 0, 40),
            ("r3", "2026-01-03T00:00:00", "ci-backend", 12, 1, 2),
        ]
    )
    body = agentloop.pr_comment_body(conn=c)
    c.close()
    header = _header_line(body)
    assert "`r3`" in header and "`r1`" in header and "`r2`" not in header
    assert "(ci-backend: green)" in header
    assert "- passed: 12 (+3)" in body  # vs r1's 9, not r2's 50
    assert "no prior same-stage run" not in body


def test_pr_comment_cross_stage_fallback_is_labeled():
    # Latest is the first ci-backend-slow run in the lake: no same-stage
    # predecessor exists, so the diff falls back to the ci-backend run --
    # and must say so instead of presenting stage composition as change.
    c = _stage_conn(
        [
            ("r1", "2026-01-01T00:00:00", "ci-backend", 9, 1, 1),
            ("r2", "2026-01-02T00:00:00", "ci-backend-slow", 50, 0, 40),
        ]
    )
    body = agentloop.pr_comment_body(conn=c)
    c.close()
    header = _header_line(body)
    assert "`r2`" in header and "`r1`" in header
    assert "(ci-backend-slow: green)" in header and "(ci-backend: green)" in header
    assert "no prior same-stage run; compared across stages" in header
    assert "- passed: 50 (+41)" in body  # fallback delta still renders


def test_pr_comment_single_run_has_no_previous_or_fallback_label():
    c = _stage_conn([("r1", "2026-01-01T00:00:00", "ci-backend", 9, 1, 1)])
    body = agentloop.pr_comment_body(conn=c)
    c.close()
    header = _header_line(body)
    assert "previous `none`" in header
    assert "no prior same-stage run" not in body
    assert "- passed: 9" in body
