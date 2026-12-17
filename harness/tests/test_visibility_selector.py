"""Shadow-mode coverage selector (phase 4 step 2): spike probes A-E, adapted.

Seeded in-memory lake plus a real mini git repo, so selection runs the actual
``git diff base..head`` path. Selection is only logged in this mode: nothing
here is enforced or skipped by any runner.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)

sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, selector  # noqa: E402

# Shared lake seeding, loaded by path: pytest's importlib mode never puts
# this directory on sys.path (see test_schemathesis_app.py).
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn
from tdt_test_visibility.coverage_collect import compress_lines, expand_lines  # noqa: E402

WALK = "backend/tests/test_composition_pipeline.py::test_walk_fills_sections"
CONTRACT = "backend/tests/test_composition_pipeline.py::test_contract_shape"
STATE = "backend/tests/test_composition_state.py::test_state_advances"
PLUG = "backend/tests/test_plugins_blocks.py::test_inline_code"
API = "backend/tests/test_api_users.py::test_list_users"
NEW = "backend/tests/test_new_thing.py::test_new_thing_works"

FILES = {
    WALK: "backend/tests/test_composition_pipeline.py",
    CONTRACT: "backend/tests/test_composition_pipeline.py",
    STATE: "backend/tests/test_composition_state.py",
    PLUG: "backend/tests/test_plugins_blocks.py",
    API: "backend/tests/test_api_users.py",
}

COVERAGE: dict[str, dict[str, set[int]]] = {
    WALK: {"backend/app/composition/walk.py": set(range(51, 181))},
    CONTRACT: {"backend/app/composition/walk.py": set(range(200, 241))},
    STATE: {"backend/app/composition/walk_state.py": set(range(10, 91))},
    PLUG: {"backend/app/plugins/blocks.py": set(range(44, 102))},
    API: {"backend/app/api/users.py": set(range(1, 81))},
}


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=30, check=True
    )
    return proc.stdout.strip()


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _numbered(path: Path, lines: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"line_{n} = {n}\n" for n in range(1, lines + 1)), encoding="utf-8")


def _rewrite_lines(path: Path, lo: int, hi: int) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for n in range(lo, hi + 1):
        lines[n - 1] = f"changed_{n} = {n}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _repo(tmp_path: Path) -> tuple[Path, str]:
    """Mini repo with a base commit; scenarios add their own head commit."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "selector@" + "test.invalid")
    _git(root, "config", "user.name", "Selector Test")
    _numbered(root / "backend/app/composition/walk.py", 320)
    _numbered(root / "backend/app/composition/walk_state.py", 120)
    _numbered(root / "backend/app/plugins/blocks.py", 120)
    _numbered(root / "backend/app/api/users.py", 120)
    (root / "docs").mkdir()
    (root / "docs/decisions.md").write_text("# Decisions\n\nline one\n", encoding="utf-8")
    (root / "harness").mkdir()
    # A checkout declares where its python lives (`[visibility]`); the library holds no product
    # directory in a constant, so the rig says what `harness/harness.toml` says.
    (root / "harness/harness.toml").write_text(
        '[visibility]\npath_roots = ["backend/", ""]\nscan_roots = ["backend"]\n\n'
        "[seam_checks]\n"
        f'"backend/app/composition/" = ["uv run pytest {CONTRACT} -q --durations=10"]\n',
        encoding="utf-8",
    )
    for rel in set(FILES.values()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("def placeholder():\n    pass\n", encoding="utf-8")
    return root, _commit(root, "base")


def _head(root: Path, mutate: Any) -> str:
    mutate(root)
    return _commit(root, "head")


def _conn() -> Any:
    return seed_conn()


def _seed_run(conn: Any, run_id: str, started: datetime, *, verdict: str = "green") -> None:
    insert_run(
        conn,
        run_id=run_id,
        started_at=started,
        finished_at=started,
        stage="verify",
        exit_code=0 if verdict == "green" else 1,
        verdict=verdict,
        passed=1,
        failed=0 if verdict == "green" else 1,
        skipped=0,
        xfail=0,
        host="test-host",
    )


def _seed_result(
    conn: Any,
    run_id: str,
    nodeid: str,
    outcome: str,
    signature: str | None = None,
) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=nodeid,
        file=FILES[nodeid],
        line=1,
        outcome=outcome,
        reason_code=None,
        signature=signature,
        setup_ms=1,
        call_ms=1,
        teardown_ms=1,
        total_ms=3,
        attempt=1,
        skip_reason=None,
    )


def _seed_lake(
    conn: Any,
    *,
    coverage: bool = True,
    collected_at: datetime | None = None,
) -> None:
    """Prior history: API fails twice (one signature), STATE is flaky (3f/3p)."""
    base = datetime(2026, 1, 1)
    seq = 0

    def history(nodeid: str, outcome: str, signature: str | None = None) -> None:
        nonlocal seq
        seq += 1
        run_id = f"hist-{seq:03d}"
        _seed_run(conn, run_id, base + timedelta(days=seq))
        _seed_result(conn, run_id, nodeid, outcome, signature)

    for nid in FILES:
        history(nid, "passed")
    history(API, "failed", "sigA")
    history(API, "failed", "sigA")
    for sig in ("sigX", "sigY", "sigX"):
        history(STATE, "failed", sig)
        history(STATE, "passed")
    for sig in ("sigP1", "sigP2"):
        history(PLUG, "failed", sig)
        history(PLUG, "passed")
    if coverage:
        run_id = "cov-nightly"
        _seed_run(conn, run_id, base + timedelta(days=90))
        insert_row(
            conn,
            "coverage_runs",
            run_id=run_id,
            ok=True,
            collected_at=collected_at or datetime.now(UTC).replace(tzinfo=None),
        )
        for nid, per_file in COVERAGE.items():
            for src, lines in per_file.items():
                assert expand_lines(compress_lines(lines)) == lines
                insert_row(
                    conn,
                    "test_coverage",
                    run_id=run_id,
                    nodeid=nid,
                    source_file=src,
                    line_ranges=compress_lines(lines),
                    sha="sha-" + src,
                )


def _select(conn: Any, root: Path, base: str, head: str) -> selector.Selection:
    return selector.select_tests(conn, base, head_sha=head, root=root)


# A: docs-only -> always-core only (seam_checks nodeid), nothing else.
def test_docs_only_selects_core_only(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: (r / "docs/decisions.md").write_text(
            "# Decisions\n\nline one changed\n", encoding="utf-8"
        ),
    )
    sel = _select(conn, root, base, head)
    assert sel.mode == "coverage"
    assert sel.nodeids() == [CONTRACT]
    assert sel.selected[CONTRACT] == [sel.selected[CONTRACT][0]]
    assert sel.selected[CONTRACT][0].startswith("core:")
    assert sel.uncovered_changed == []


# B: walk.py 100-120 -> direct + same-file + same-desk neighbours, not other desks.
def test_source_change_selects_direct_and_neighbours(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    got = set(sel.nodeids())
    assert WALK in got  # direct coverage hit
    assert CONTRACT in got  # same test file neighbour (+ core)
    assert STATE in got  # same-desk neighbour via coverage of walk_state.py
    assert PLUG not in got and API not in got
    assert any(r.startswith("direct:") for r in sel.selected[WALK])


# B2: changed lines no test covers -> core only + uncovered range reported.
def test_uncovered_changed_lines_reported(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 300, 320),
    )
    sel = _select(conn, root, base, head)
    assert sel.nodeids() == [CONTRACT]
    assert sel.uncovered_changed == [
        {"file": "backend/app/composition/walk.py", "ranges": [[300, 320]]}
    ]


# C: new test file -> itself selected (discovered without running pytest).
def test_new_test_file_always_selected(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)

    def mutate(r: Path) -> None:
        _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120)
        (r / "backend/tests/test_new_thing.py").write_text(
            "def test_new_thing_works():\n    assert True\n", encoding="utf-8"
        )

    head = _head(root, mutate)
    sel = _select(conn, root, base, head)
    assert NEW in sel.nodeids()
    assert any(r.startswith("new-test:") for r in sel.selected[NEW])


# D: cold start (no coverage) -> fallback same-desk via test_results.file.
def test_cold_start_fallback_same_desk(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn, coverage=False)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    assert sel.mode == "fallback"
    got = set(sel.nodeids())
    assert STATE in got and WALK in got
    assert PLUG not in got and API not in got


# D2: stale coverage (>7d old by collected_at) -> fallback, like no coverage.
def test_stale_coverage_falls_back(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    stale = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=30)
    _seed_lake(conn, collected_at=stale)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    assert sel.mode == "fallback"
    assert sel.stats["stale_coverage"] is True
    assert STATE in sel.nodeids()


# Safety valve: selection over 60% of the universe selects everything.
def test_safety_valve_selects_all(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn, coverage=False)

    # Touching every desk in fallback mode selects the whole 5-nodeid
    # universe (100% > 60%), so the safety valve must trip to mode="all".
    def mutate(r: Path) -> None:
        _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120)
        _rewrite_lines(r / "backend/app/plugins/blocks.py", 10, 20)
        _rewrite_lines(r / "backend/app/api/users.py", 10, 20)

    head = _head(root, mutate)
    sel = _select(conn, root, base, head)
    assert sel.mode == "all"
    assert set(sel.nodeids()) == set(FILES)
    assert sel.stats["safety_valve"] is True


# E: escapes — truth-run failures not selected, excluding pre-existing / flaky / seen signatures.
def _snapshot_at(conn: Any, run_id: str, sha: str, *, dirty: bool = False) -> None:
    insert_row(conn, "git_snapshots", run_id=run_id, sha=sha, branch="main", dirty=dirty)


def test_record_and_compute_escapes(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "42")

    row = conn.execute(
        "SELECT pr, mode, selected_nodeids, reasons, changed_files"
        " FROM selection_runs WHERE run_id = ?",
        [run_id],
    ).fetchone()
    assert row[0] == "42" and row[1] == "coverage"
    assert row[2] == sel.nodeids()
    assert len(row[3]) == len(row[2])  # reasons align with selected_nodeids
    assert "backend/app/composition/walk.py" in row[4]

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "later-1", later, verdict="red")
    _snapshot_at(conn, "later-1", head)
    _seed_result(conn, "later-1", PLUG, "failed", "sigP1")  # flaky + seen -> excused
    _seed_result(conn, "later-1", API, "failed", "sigNEW")  # new sig -> escape
    _seed_result(conn, "later-1", WALK, "failed", "sigZ")  # selected -> not escape

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True
    assert result["escaped_nodeids"] == [API]
    assert result["escaped_signatures"] == ["sigNEW"]
    assert result["escaped"] == 1 and result["excused"] == 1
    assert result["failures"] == 2  # not-selected failure pairs considered
    assert result["rate"] == 0.5
    # Over-selection: only WALK of the selected nodeids was in the truth run, and
    # it failed -- so one selected test ran and none passed.
    assert result["selected_in_run"] == 1 and result["selected_passed"] == 0
    persisted = conn.execute(
        "SELECT escaped_nodeids, escaped_signatures FROM selection_runs WHERE run_id = ?",
        [run_id],
    ).fetchone()
    assert persisted == ([API], ["sigNEW"])


def test_compute_escapes_unknown_run_raises(tmp_path: Path) -> None:
    conn = _conn()
    with pytest.raises(ValueError, match="unknown selection run"):
        selector.compute_escapes(conn, "sel-missing")


def test_compute_escapes_counts_only_a_clean_run_at_the_selection_sha(tmp_path: Path) -> None:
    """A run at another sha, or a dirty tree, is not a truth run: it never counts,
    and an unjudged selection stays unscored (NULL), not zero escapes."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "43")

    later = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "other-sha", later, verdict="red")
    _snapshot_at(conn, "other-sha", "f" * 40)
    _seed_result(conn, "other-sha", API, "failed", "sigNEW")
    _seed_run(conn, "dirty-tree", later, verdict="red")
    _snapshot_at(conn, "dirty-tree", head, dirty=True)
    _seed_result(conn, "dirty-tree", API, "failed", "sigNEW")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is False
    assert result["failures"] == 0 and result["escaped"] == 0
    assert result["escaped_nodeids"] == []
    persisted = conn.execute(
        "SELECT escaped_nodeids FROM selection_runs WHERE run_id = ?", [run_id]
    ).fetchone()[0]
    assert persisted is None


def test_compute_escapes_a_repeat_signature_moves_to_excused(tmp_path: Path) -> None:
    """A failure whose signature was seen before the selection is excused, not escaped."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "44")

    truth = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "truth-1", truth, verdict="red")
    _snapshot_at(conn, "truth-1", head)
    _seed_result(conn, "truth-1", API, "failed", "sigA")  # sigA seen twice in history
    _seed_result(conn, "truth-1", WALK, "passed")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True
    assert result["failures"] == 1  # the not-selected pair stays in the denominator
    assert result["excused"] == 1 and result["escaped"] == 0
    assert result["escaped_nodeids"] == []
    assert result["selected_in_run"] == 1 and result["selected_passed"] == 1


def test_compute_escapes_a_base_sha_failure_is_pre_existing(tmp_path: Path) -> None:
    """A not-selected test already failing at the selection's base_sha is
    pre-existing, not an escape; the denominator still carries the pair."""
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )
    sel = _select(conn, root, base, head)
    run_id = selector.record_selection(conn, sel, "45")

    earlier = datetime(2026, 6, 1)
    insert_run(
        conn,
        run_id="base-1",
        started_at=earlier,
        finished_at=earlier,
        stage="verify",
        exit_code=1,
        verdict="red",
        passed=0,
        failed=1,
        skipped=0,
        xfail=0,
        host="test-host",
    )
    _snapshot_at(conn, "base-1", base)
    _seed_result(conn, "base-1", API, "failed", "sigBASE")
    truth = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    _seed_run(conn, "truth-1", truth, verdict="red")
    _snapshot_at(conn, "truth-1", head)
    _seed_result(conn, "truth-1", API, "failed", "sigNEW")

    result = selector.compute_escapes(conn, run_id)
    assert result["judged"] is True
    assert result["failures"] == 1 and result["pre_existing"] == 1
    assert result["escaped"] == 0 and result["excused"] == 0


def test_bad_base_ref_fails_soft_to_core_only(tmp_path: Path) -> None:
    root, _base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    sel = selector.select_tests(conn, "no-such-ref-xyz", root=root)
    assert sel.changed_files == []
    assert sel.nodeids() == [CONTRACT]


# CLI smoke: pipeable nodeids, --json contract shape, --record persists.
def test_cli_affected_pipeable_json_and_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    vis_home = tmp_path / "vis"
    monkeypatch.setenv("VISIBILITY_HOME", str(vis_home))
    env = dict(os.environ)
    conn = lake.connect()
    try:
        _seed_lake(conn)
    finally:
        conn.close()
    head = _head(
        root,
        lambda r: _rewrite_lines(r / "backend/app/composition/walk.py", 100, 120),
    )

    def run_cli(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(PY), str(OBSERVE), "affected", "--base", base, *extra],
            capture_output=True,
            text=True,
            env=env,
            cwd=root,
            timeout=120,
        )

    plain = run_cli()
    assert plain.returncode == 0, plain.stderr
    lines = [ln for ln in plain.stdout.splitlines() if ln.strip()]
    assert WALK in lines and STATE in lines and PLUG not in lines

    as_json = run_cli("--json")
    assert as_json.returncode == 0, as_json.stderr
    payload = json.loads(as_json.stdout)
    assert payload["mode"] == "coverage"
    assert payload["base"] == base and payload["head"] == head
    assert payload["changed_files"] == ["backend/app/composition/walk.py"]
    assert {row["nodeid"] for row in payload["selected"]} == set(lines)
    assert all(row["reasons"] for row in payload["selected"])
    assert payload["uncovered_changed"] == []
    assert payload["stats"]["selected"] == len(lines)

    recorded = run_cli("--record", "--pr", "7")
    assert recorded.returncode == 0, recorded.stderr
    check = lake.connect(read_only=True)
    try:
        rows = check.execute(
            "SELECT selected_nodeids FROM selection_runs WHERE pr = '7'"
        ).fetchall()
    finally:
        check.close()
    assert len(rows) == 1 and WALK in rows[0][0]


# F: desk agreement — desk_of (source) and _test_file_desk (test) must agree
# per tree, or fallback selection pairs a desk with no tests (visibility bug).
VIS_LAKE = "harness/tests/test_visibility_lake.py::test_lake_roundtrip"
VIS_SEL = "harness/tests/test_visibility_selector.py::test_cold_start_fallback_same_desk"

_DESK_PAIRS = [
    # (source, test file, expected desk)
    (
        "harness/bin/tdt_test_visibility/lake.py",
        "harness/tests/test_visibility_lake.py",
        "visibility",
    ),
    (
        "harness/bin/tdt_test_visibility/reports_sql/core.py",
        "harness/tests/test_visibility_reports.py",
        "visibility",
    ),
    (
        "harness/bin/tdt_test_visibility/selector.py",
        "harness/tests/test_visibility_selector.py",
        "visibility",
    ),
    ("harness/bin/scrub.py", "harness/tests/test_scrub.py", "harness"),
    (
        "backend/app/composition/walk.py",
        "backend/tests/test_composition_pipeline.py",
        "composition",
    ),
]


def test_desk_agreement_source_and_test() -> None:
    for source, test_file, expected in _DESK_PAIRS:
        assert selector.desk_of(source) == expected, source
        assert selector._test_file_desk(test_file) == expected, test_file


def _seed_harness_result(conn: Any, run_id: str, day: int, nodeid: str, file: str) -> None:
    started = datetime(2026, 1, 1) + timedelta(days=day)
    _seed_run(conn, run_id, started)
    insert_result(
        conn,
        run_id=run_id,
        nodeid=nodeid,
        file=file,
        line=1,
        outcome="passed",
        reason_code=None,
        signature=None,
        setup_ms=1,
        call_ms=1,
        teardown_ms=1,
        total_ms=3,
        attempt=1,
        skip_reason=None,
    )


# F2: cold-start fallback for a harness visibility change selects its tests.
def test_harness_visibility_change_fallback_selects_visibility_tests(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn, coverage=False)
    _seed_harness_result(conn, "hist-vis-1", 40, VIS_LAKE, "harness/tests/test_visibility_lake.py")
    _seed_harness_result(
        conn, "hist-vis-2", 41, VIS_SEL, "harness/tests/test_visibility_selector.py"
    )

    def mutate(r: Path) -> None:
        target = r / "harness/bin/tdt_test_visibility/lake.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        _numbered(target, 50)

    head = _head(root, mutate)
    sel = _select(conn, root, base, head)
    assert sel.mode == "fallback"
    got = set(sel.nodeids())
    assert VIS_LAKE in got and VIS_SEL in got
    assert "fallback:same-desk:visibility" in sel.selected[VIS_LAKE]
    assert PLUG not in got and API not in got


# G: runner-aware coverage lookup. Vitest rows carry test-*file* nodeids, so the pytest
# selector must never take a vitest run as its latest ok coverage — that would mix
# granularities. The lookup restricts to pytest runs; NULL runner reads as legacy pytest.
VITEST_FILE = "frontend/src/lib/composition/walk.test.ts"
_WALK_PY = "backend/app/composition/walk.py"


def _seed_vitest_coverage(conn: Any, run_id: str, collected_at: datetime) -> None:
    """One ok vitest coverage run: file-level nodeid covering walk.py 100-120."""
    insert_row(
        conn,
        "coverage_runs",
        run_id=run_id,
        ok=True,
        collected_at=collected_at,
        runner="vitest",
    )
    insert_row(
        conn,
        "test_coverage",
        run_id=run_id,
        nodeid=VITEST_FILE,
        source_file=_WALK_PY,
        line_ranges=compress_lines(set(range(100, 121))),
        sha="sha-vitest",
        runner="vitest",
    )


def test_latest_vitest_coverage_skipped_for_older_pytest_run(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    # Ok pytest coverage run "cov-nightly" (runner NULL = legacy pytest).
    _seed_lake(conn)
    _seed_vitest_coverage(
        conn, "vitest-nightly", datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)
    )
    head = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    sel = _select(conn, root, base, head)
    assert sel.mode == "coverage"
    assert sel.stats["coverage_run_id"] == "cov-nightly"
    assert WALK in sel.selected  # pytest-only nodeid via a direct coverage hit
    assert any(r.startswith("direct:") for r in sel.selected[WALK])
    assert VITEST_FILE not in sel.selected


def test_vitest_only_coverage_falls_back(tmp_path: Path) -> None:
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn, coverage=False)
    _seed_vitest_coverage(conn, "vitest-nightly", datetime.now(UTC).replace(tzinfo=None))
    head = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    sel = _select(conn, root, base, head)
    assert sel.mode == "fallback"
    assert sel.stats["coverage_run_id"] is None
    assert sel.stats["coverage_usable"] is False
    got = set(sel.nodeids())
    assert WALK in got  # cold-start fallback via the test_results.file desk heuristic
    assert VITEST_FILE not in got


def test_pre_runner_lake_without_runner_column_still_uses_coverage(tmp_path: Path) -> None:
    # A lake predating the runner column, opened read-only so ensure_schema
    # never ran: the runner-aware query fails on the missing column and the
    # retry reads every run as legacy pytest (coverage_completeness pattern).
    root, base = _repo(tmp_path)
    conn = _conn()
    _seed_lake(conn)
    conn.execute("DROP INDEX IF EXISTS test_coverage_run_idx")
    conn.execute("DROP INDEX IF EXISTS test_coverage_source_idx")
    conn.execute("ALTER TABLE coverage_runs DROP COLUMN runner")
    conn.execute("ALTER TABLE test_coverage DROP COLUMN runner")
    head = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    sel = _select(conn, root, base, head)
    assert sel.mode == "coverage"
    assert sel.stats["coverage_run_id"] == "cov-nightly"
    assert any(r.startswith("direct:") for r in sel.selected[WALK])


# H: import channel — the proven blind-trial escape. test_walk_progress.py
# imports app.composition.walk.REASON_OPENING, but its filename desk token
# is "walk" while walk.py's desk is "composition", so fallback same-desk
# selection missed it entirely. AST imports, not filename tokens, must catch it.
WALK_PROGRESS = "backend/tests/test_walk_progress.py::test_walk_progress_reports_opening"

_EXTRA_NODEIDS = [
    "backend/tests/test_api_extra.py::test_extra_a",
    "backend/tests/test_api_extra.py::test_extra_b",
    "backend/tests/test_plugins_extra.py::test_extra_a",
    "backend/tests/test_plugins_extra.py::test_extra_b",
    "backend/tests/test_other_extra.py::test_extra_a",
]


def _add_walk_progress_test(root: Path) -> str:
    """Commit test_walk_progress.py into the base (so new-test cannot mask it)."""
    target = root / "backend/tests/test_walk_progress.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "from app.composition.walk import REASON_OPENING\n"
        "\n"
        "def test_walk_progress_reports_opening():\n"
        "    assert REASON_OPENING\n",
        encoding="utf-8",
    )
    return _commit(root, "add walk progress test")


def _seed_walk_progress(conn: Any, *, coverage: bool) -> None:
    _seed_lake(conn, coverage=coverage)
    _seed_harness_result(
        conn, "hist-walk-progress", 40, WALK_PROGRESS, "backend/tests/test_walk_progress.py"
    )
    # Dilute the universe so the expected selection stays under the 60%
    # safety valve (5 seeded + walk_progress + 5 extras = 11 nodeids).
    for i, nid in enumerate(_EXTRA_NODEIDS):
        _seed_harness_result(conn, f"hist-extra-{i}", 50 + i, nid, nid.split("::")[0])


def test_fallback_import_channel_selects_walk_progress_escape(tmp_path: Path) -> None:
    root, _base = _repo(tmp_path)
    base = _add_walk_progress_test(root)
    conn = _conn()
    _seed_walk_progress(conn, coverage=False)
    head = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    sel = _select(conn, root, base, head)
    assert sel.mode == "fallback"
    got = set(sel.nodeids())
    assert WALK_PROGRESS in got  # the escape: desk token walk != composition
    assert "import:app.composition.walk (depth 1)" in sel.selected[WALK_PROGRESS]
    assert WALK in got and STATE in got  # same-desk fallback still fires
    assert PLUG not in got and API not in got


def test_coverage_import_channel_selects_importer_of_changed_module(
    tmp_path: Path,
) -> None:
    # Same escape shape under usable coverage: walk_progress has no coverage
    # row (changed lines are not its direct hits, its desk is not a neighbour
    # desk), but it binds app.composition.walk at import time.
    root, _base = _repo(tmp_path)
    base = _add_walk_progress_test(root)
    conn = _conn()
    _seed_walk_progress(conn, coverage=True)
    head = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    sel = _select(conn, root, base, head)
    assert sel.mode == "coverage"
    assert WALK_PROGRESS in sel.selected
    assert "import:app.composition.walk (depth 1)" in sel.selected[WALK_PROGRESS]


def _cli_affected_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Fresh visibility home whose lake is seeded cold (fallback mode)."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    live = lake.connect()
    try:
        _seed_lake(live, coverage=False)
    finally:
        live.close()
    return dict(os.environ)


def test_cli_affected_head_flag_threads_to_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    env = _cli_affected_env(tmp_path, monkeypatch)
    head1 = _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))
    head2 = _head(root, lambda r: _rewrite_lines(r / "backend/app/plugins/blocks.py", 10, 20))

    def run_cli(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(PY), str(OBSERVE), "affected", "--base", base, *extra],
            capture_output=True,
            text=True,
            env=env,
            cwd=root,
            timeout=120,
        )

    at_head1 = run_cli("--head", head1, "--json")
    assert at_head1.returncode == 0, at_head1.stderr
    payload = json.loads(at_head1.stdout)
    assert payload["head"] == head1  # threaded, not the default HEAD (head2)
    assert payload["changed_files"] == ["backend/app/composition/walk.py"]
    selected1 = {row["nodeid"] for row in payload["selected"]}
    assert WALK in selected1 and PLUG not in selected1

    default_head = run_cli("--json")
    assert default_head.returncode == 0, default_head.stderr
    assert json.loads(default_head.stdout)["head"] == head2

    missing = run_cli("--head")
    assert missing.returncode == 2
    assert missing.stdout == ""
    assert "usage: observe" in missing.stderr


def test_cli_affected_plain_mode_reports_mode_on_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, base = _repo(tmp_path)
    # Coverage-seeded lake (not the fallback helper above).
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    env = dict(os.environ)
    live = lake.connect()
    try:
        _seed_lake(live)
    finally:
        live.close()
    _head(root, lambda r: _rewrite_lines(r / _WALK_PY, 100, 120))

    def run_cli(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(PY), str(OBSERVE), "affected", "--base", base, *extra],
            capture_output=True,
            text=True,
            env=env,
            cwd=root,
            timeout=120,
        )

    plain = run_cli()
    assert plain.returncode == 0, plain.stderr
    lines = [ln for ln in plain.stdout.splitlines() if ln.strip()]
    assert WALK in lines and STATE in lines and PLUG not in lines
    assert all("::" in ln for ln in lines)  # stdout stays pipeable nodeids only
    assert "mode=coverage" in plain.stderr
    assert "stale=false" in plain.stderr
    assert "coverage_usable=true" in plain.stderr
    assert "mode=" not in plain.stdout

    as_json = run_cli("--json")
    assert as_json.returncode == 0, as_json.stderr
    assert json.loads(as_json.stdout)["mode"] == "coverage"
    assert "mode=" not in as_json.stderr  # JSON mode unchanged
