"""`make verify-changed` records what it selected, joined to the test-bearing run it performed.

`selection_runs` was 0 while every lane ran `verify-changed`: only `observe affected --record`
wrote the table, and the gate that picks a selection never wrote one. The row is only useful if
it joins: `selection_runs.run_id` is the `runs.run_id` of the **observed pytest run** the gate
performed (`observe run verify-changed -- uv run python scripts/pytest_counts.py …`, enabled by
`TDTOBS_TESTS_OBSERVE`), which folds per-test rows into the lake. A guard receipt row carries no
`test_results` on purpose and is never the join target.

A selection whose observed run never started (a fake runner, or the frontend floor, which has no
observer) is recorded under a `sel-…` selection id: no `runs` row carries it, so
`report selection-cost` shows it as *not measured* rather than inventing a join.

These tests drive the real chain: a real pytest through `scripts/tests_cmd.py` (the gate's
selected path) and a real `observe run verify-fast` (the fallback path), each writing per-test
rows into a temp `VISIBILITY_HOME` lake.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from harness.core.proc import run as proc_run  # pyrefly: ignore[missing-import]

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "harness" / "bin"
for entry in (str(TOOL_DIR), str(REPO / "scripts"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from scripts import verify_changed  # noqa: E402
from scripts.impact import Selection  # noqa: E402
from tdt_test_visibility import (  # noqa: E402
    lake,
    reports,
    selector,
    verify_selection,
)


@pytest.fixture(autouse=True)
def _owner_tests_cap_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """land-check's cap is transport into the gate, never ambient input to these tests."""
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def _selection(
    *,
    tests: tuple[str, ...] = ("scripts/tests/test_mod.py",),
    fallback: str = "",
) -> Selection:
    return Selection(
        base="HEAD",
        changed=("scripts/mod.py",),
        tests=tests,
        universe=700,
        importers=1,
        rule="imports",
        fallback=fallback,
    )


def _repo_probe() -> tuple[str, Path]:
    """A tiny test file at a repo-relative path: the shape `impact` selects."""
    folder = REPO / ".cache" / f"selc-probe-{uuid.uuid4().hex}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "test_probe.py"
    path.write_text("def test_ok():\n    assert True\n")
    return path.relative_to(REPO).as_posix(), folder


def _rows(sql: str, params: list[Any] | None = None) -> list[tuple[Any, ...]]:
    conn = lake.connect(read_only=True)
    try:
        return conn.execute(sql, params or []).fetchall()
    finally:
        conn.close()


def _report_md(tmp_path: Path) -> str:
    conn = lake.connect(read_only=True)
    try:
        return reports.run_report("selection-cost", conn=conn)
    finally:
        conn.close()


def _report_row(md: str, run_id: str) -> dict[str, str]:
    head = next(ln for ln in md.splitlines() if ln.startswith("| run_id |"))
    header = [c.strip() for c in head.strip("|").split("|")]
    lines = [ln for ln in md.splitlines() if ln.startswith(f"| {run_id} |")]
    assert len(lines) == 1, f"expected one row for {run_id}, got {lines}\n{md}"
    cells = [c.strip() for c in lines[0].strip("|").split("|")]
    return dict(zip(header, cells, strict=True))


class RealSelectedRun:
    """Emulates `make tests FILES=...` with the real `tests_cmd` chain under the given env."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "tests", argv
        import tests_cmd  # pyrefly: ignore[missing-import] - scripts/ on sys.path above

        files = " ".join(argv[2:]).removeprefix("FILES=").split()
        old = dict(os.environ)
        try:
            os.environ.clear()
            os.environ.update(kwargs.get("env") or old)
            code = tests_cmd.main(["--files", " ".join(files), "--mem", "1500", "--timeout", "120"])
        finally:
            os.environ.clear()
            os.environ.update(old)
        return subprocess.CompletedProcess(list(argv), code, stdout="", stderr="")


class RealFallbackRun:
    """Emulates `make verify-fast`: the suite stage is `observe run verify-fast -- pytest …`."""

    def __init__(self, probe: Path) -> None:
        self.probe = probe
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        if argv[1] == "verify-static-changed":
            return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")
        assert argv[1] == "verify-fast", argv
        done = proc_run(
            [
                "uv",
                "run",
                "python",
                "harness/bin/observe",
                "run",
                "verify-fast",
                "--",
                "uv",
                "run",
                "python",
                "scripts/pytest_counts.py",
                str(self.probe),
                "-q",
            ],
            cwd=REPO,
            env=kwargs.get("env") or dict(os.environ),
            timeout=120,
        )
        return subprocess.CompletedProcess(list(argv), done.code, stdout="", stderr="")


class FakeRunner:
    """A runner that performs nothing: the observed run never starts, so no run id exists."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(tuple(argv))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")


def test_a_selected_run_joins_its_test_bearing_run_and_the_report_measures_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    rel, folder = _repo_probe()
    try:
        run = RealSelectedRun()
        selection = _selection(tests=(rel,))
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base: selection,
        )
        assert code == 0, run.calls
        out = capsys.readouterr().out
        joined = _rows(
            "SELECT s.run_id, s.mode, s.selected_nodeids, s.reasons, s.changed_files,"
            " r.stage, (SELECT count(*) FROM test_results tr WHERE tr.run_id = s.run_id)"
            " FROM selection_runs s JOIN runs r USING (run_id)"
        )
        assert len(joined) == 1, joined
        run_id, mode, nodeids, reasons, changed_files, stage, results = joined[0]
        assert not run_id.startswith("receipt-"), run_id
        assert stage == "verify-changed"
        assert results >= 1
        assert mode == "verify-changed:selected"
        assert nodeids == [rel]
        assert reasons == ["imports"] and len(reasons) == len(nodeids)
        assert changed_files == ["scripts/mod.py"]
        assert f"selection recorded · run {run_id}" in out, out

        md = _report_md(tmp_path)
        assert "0 rows matched" not in md, md
        row = _report_row(md, run_id)
        assert row["pr"] == "local"
        assert row["mode"] == "verify-changed:selected"
        assert row["selected_files"] == "1"
        assert row["selected_tests"] == "1"
        assert row["results"] == "1"
        assert row["status"] == "measured"
        assert row["share_pct"] == "100"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_fallback_run_joins_the_inner_verify_fast_test_bearing_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    probe = tmp_path / "test_probe.py"
    probe.write_text("def test_ok():\n    assert True\n")
    run = RealFallbackRun(probe)
    selection = _selection(tests=(), fallback="no importer: scripts/mod.py")
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: selection,
    )
    assert code == 0, run.calls
    joined = _rows(
        "SELECT s.run_id, s.mode, s.selected_nodeids, s.changed_files, r.stage,"
        " (SELECT count(*) FROM test_results tr WHERE tr.run_id = s.run_id)"
        " FROM selection_runs s JOIN runs r USING (run_id)"
    )
    assert len(joined) == 1, joined
    run_id, mode, nodeids, changed_files, stage, results = joined[0]
    assert not run_id.startswith("receipt-"), run_id
    assert stage == "verify-fast"
    assert results >= 1, "fallback joins the inner test-bearing verify-fast run"
    assert mode == "verify-changed:fallback"
    assert nodeids == []
    assert changed_files == ["scripts/mod.py"]
    row = _report_row(_report_md(tmp_path), run_id)
    assert row["status"] == "measured"
    assert row["suite_ms"] != ""


def test_a_selection_without_an_observed_run_records_a_selection_id_not_a_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    run = FakeRunner()
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _root, _base: _selection(),
    )
    assert code == 0, run.calls
    recorded = _rows("SELECT run_id, mode FROM selection_runs WHERE mode LIKE 'verify-changed:%'")
    assert len(recorded) == 1, recorded
    run_id, mode = recorded[0]
    assert run_id.startswith("sel-"), run_id
    assert mode == "verify-changed:selected"
    assert _rows("SELECT 1 FROM runs WHERE run_id = ?", [run_id]) == [], "no fabricated run"
    # The shadow row is recorded too, under its own selection id: no observed run, no fake join.
    shadow = _shadow_rows()
    assert len(shadow) == 1 and shadow[0][0].startswith("sel-"), shadow
    md = _report_md(tmp_path)
    row = _report_row(md, run_id)
    assert row["status"] == "not measured"
    assert row["selected_ms"] == "" and row["suite_ms"] == ""


def _head_sha() -> str:
    """The commit `git rev-parse HEAD` names here: what a shadow row's `head_sha` must be."""
    done = proc_run(("git", "rev-parse", "HEAD"), cwd=REPO, timeout=10)
    return (done.stdout.decode() if isinstance(done.stdout, bytes) else done.stdout).strip()


def _shadow(
    *,
    mode: str = "coverage",
    nodeids: tuple[str, ...] = ("scripts/tests/test_mod.py::test_ok",),
) -> selector.Selection:
    """One shadow-selector answer: its nodeids and post-fallback mode, as `select_tests` gives."""
    found = selector.Selection(
        mode=mode, base="HEAD", head=_head_sha(), changed_files=["scripts/mod.py"]
    )
    for nodeid in nodeids:
        found.add(nodeid, "direct:scripts/mod.py:1-2")
    return found


def _shadow_rows() -> list[tuple[Any, ...]]:
    return _rows(
        "SELECT run_id, pr, mode, selected_nodeids, reasons, changed_files, head_sha"
        " FROM selection_runs WHERE mode IN ('coverage', 'fallback', 'all')"
    )


def test_a_selected_run_records_the_nodeid_level_shadow_selection_at_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Default on: every `verify-changed` selection run logs the shadow selector's nodeids at HEAD.

    The escape loop's denominator is a nodeid-level row at `head_sha` (a file-level
    `verify-changed:*` row must not score). `observe affected --record` writes one at the landing;
    this proves the gate writes one on every run with no flag.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    rel, folder = _repo_probe()
    try:
        run = RealSelectedRun()
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base: _selection(tests=(rel,)),
        )
        assert code == 0, run.calls
        rows = _shadow_rows()
        assert len(rows) == 1, rows
        run_id, pr, mode, nodeids, reasons, changed_files, head_sha = rows[0]
        assert run_id.startswith("sel-"), run_id
        assert pr == "local"
        assert mode == "coverage"
        assert nodeids == ["scripts/tests/test_mod.py::test_ok"]
        assert reasons == ["direct:scripts/mod.py:1-2"]
        assert changed_files == ["scripts/mod.py"]
        assert head_sha == _head_sha()
        out = capsys.readouterr().out
        assert "shadow selection recorded" in out, out
        assert "1 nodeid(s)" in out or "1 nodeids" in out, out
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_fallback_run_records_shadow_mode_fallback_and_the_post_fallback_nodeids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a fallback the shadow row carries the selector's own post-fallback mode and nodeids."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector,
        "select_tests",
        lambda *_a, **_k: _shadow(mode="fallback", nodeids=("scripts/tests/test_mod.py::test_fb",)),
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(tests=(), fallback="no importer: scripts/mod.py"),
    )
    assert code == 0
    rows = _shadow_rows()
    assert len(rows) == 1, rows
    _run_id, _pr, mode, nodeids, _reasons, _changed, _head = rows[0]
    assert mode == "fallback"
    assert nodeids == ["scripts/tests/test_mod.py::test_fb"]


def test_a_fallback_row_never_stores_the_pre_fallback_candidate_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 4: a fallback runs the whole suite; `selected_nodeids` must not name a subset."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector, "select_tests", lambda *_a, **_k: _shadow(mode="fallback", nodeids=())
    )
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(
            tests=("scripts/tests/test_mod.py",), fallback="no importer: scripts/mod.py"
        ),
    )
    assert code == 0
    rows = _rows(
        "SELECT mode, selected_nodeids FROM selection_runs WHERE mode LIKE 'verify-changed:%'"
    )
    assert rows == [("verify-changed:fallback", [])], rows


def test_a_published_run_id_must_exist_in_the_lake_to_be_joined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """followup 2: a run id published but never ingested is not a join — record a sel-… id."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    pointer = tmp_path / "run.json"
    pointer.write_text(json.dumps({"schema": 1, "run": "ghost-run"}), encoding="utf-8")
    conn = lake.connect()  # schema only: no `runs` row carries ghost-run
    conn.close()
    run_id = verify_selection.record(
        _selection(tests=()), pointer, mode="verify-changed:selected", root=REPO
    )
    assert run_id.startswith("sel-"), run_id
    assert _rows("SELECT 1 FROM runs WHERE run_id = ?", [run_id]) == []


def _fe_selection() -> Selection:
    """A frontend selection with one attributable test: the second stage of a both-stage run."""
    return Selection(
        base="HEAD",
        changed=("frontend/src/lib/thing.ts",),
        tests=("frontend/tests/thing.test.ts",),
        universe=20,
        importers=1,
        rule="imports",
        runner="frontend",
    )


def test_a_both_stage_run_records_exactly_one_shadow_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The shadow selection is per tree/diff, not per stage: two active stages, one row.

    A branch changing python and frontend runs both stages; before the fix each stage called
    `_record_shadow`, writing two twin rows (different `sel-` ids, same `head_sha`/nodeids) that
    `escape_report` double-counted as two selections for one run.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(selector, "select_tests", lambda *_a, **_k: _shadow())
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=FakeRunner(),
        select=lambda _r, _b: _selection(tests=("scripts/tests/test_mod.py",)),
        select_fe=lambda _r, _b: _fe_selection(),
    )
    assert code == 0
    out = capsys.readouterr().out
    shadow = _shadow_rows()
    assert len(shadow) == 1, shadow
    assert out.count("shadow selection recorded") == 1, out
    # One cost row per stage is still right: each stage performed its own run.
    cost = _rows("SELECT mode FROM selection_runs WHERE mode LIKE 'verify-changed:%'")
    assert sorted(mode for (mode,) in cost) == [
        "verify-changed:selected",
        "verify-changed:selected",
    ], cost


def _skip_probe(source: str) -> tuple[str, Path]:
    """A tiny probe test file with chosen source at a repo-relative path."""
    folder = REPO / ".cache" / f"selc-probe-{uuid.uuid4().hex}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "test_probe.py"
    path.write_text(source, encoding="utf-8")
    return path.relative_to(REPO).as_posix(), folder


DB_SKIP_PROBE = (
    "import os\nimport pytest\n"
    "pytestmark = pytest.mark.skipif(not os.environ.get('TEST_DATABASE_URL'),"
    " reason='no TEST_DATABASE_URL (set it to a disposable Postgres)')\n"
    "def test_one():\n    assert True\n"
)
PRIVATE_PROBE = (
    "import pytest\n"
    "pytestmark = pytest.mark.skipif(True,"
    " reason='the private material is not here (harness-local/corpus/measured)')\n"
    "def test_one():\n    assert True\n"
)
DEPENDENCY_PROBE = (
    "import pytest\n"
    "pytestmark = pytest.mark.skipif(True,"
    " reason='the subject model or its runtime is not installed')\n"
    "def test_one():\n    assert True\n"
)
PASS_PROBE = "def test_one():\n    assert True\n"


@pytest.mark.parametrize(
    ("source", "expected_code", "named", "counts"),
    [
        (DB_SKIP_PROBE, 2, ("NOT MEASURED", "TEST_DATABASE_URL"), "1 passed, 0 failed, 1 skipped"),
        (DEPENDENCY_PROBE, 2, ("NOT MEASURED", "subject model"), "1 passed, 0 failed, 1 skipped"),
        (PRIVATE_PROBE, 0, ("green",), "1 passed, 0 failed, 1 skipped"),
        (PASS_PROBE, 0, ("green",), "1 passed, 0 failed, 0 skipped"),
    ],
    ids=("db-skip", "dependency-skip", "private-material", "pass"),
)
def test_a_skipped_selected_file_is_in_the_receipt_and_missing_env_is_not_green(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    source: str,
    expected_code: int,
    named: tuple[str, ...],
    counts: str,
) -> None:
    """Red-first for rot #9: a selected file whose tests all skipped for missing TEST_DATABASE_URL
    exited 0 green beside a passing selected test; after the fix it is exit 2 NOT MEASURED naming
    the file, reason and env. The private-material guard (fresh-clone-corpus-red-1 reasons) stays
    green-allowed, and a real pass reports its counts and stays green."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    rel, folder = _skip_probe(source)
    ok_rel, ok_folder = ("", folder)
    if source != PASS_PROBE:
        # The real finding was 44 passed / 20 skipped: a selected DB file's tests all skipped while
        # other selected tests passed, so the run itself was green. Select one passing probe beside
        # the guarded file so today's gate is green (the observer calls an all-skipped run
        # indeterminate on its own).
        ok_rel, ok_folder = _repo_probe()
    tests = (rel,) if source == PASS_PROBE else (rel, ok_rel)
    try:
        run = RealSelectedRun()
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base, s=tests: _selection(tests=s),
        )
        out = capsys.readouterr().out
        assert code == expected_code, (code, out, run.calls)
        for text in named:
            assert text in out, (text, out)
        assert counts in out, (counts, out)
        if expected_code == 2:
            assert rel in out, out
            assert "green" not in out, out
            assert "verify-changed: exit 2 — NOT MEASURED:" in out, out
        else:
            assert "verify-changed: green" in out, out
            assert "NOT MEASURED" not in out, out
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        if ok_folder != folder:
            shutil.rmtree(ok_folder, ignore_errors=True)


def test_a_single_all_skipped_db_file_surfaces_the_named_not_measured_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The observer exits 2 on a one-file selection whose only test skipped; the gate still owes
    the reader the named NOT MEASURED sentence (file, reason, env), not just make's exit 2."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    rel, folder = _skip_probe(DB_SKIP_PROBE)
    try:
        run = RealSelectedRun()
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=run,
            select_fe=_no_fe,
            select=lambda _root, _base: _selection(tests=(rel,)),
        )
        out = capsys.readouterr().out
        assert code == 2, (code, out, run.calls)
        assert rel in out, out
        assert "no TEST_DATABASE_URL (set it to a disposable Postgres)" in out, out
        assert "TEST_DATABASE_URL" in out, out
        assert "verify-changed: exit 2 — NOT MEASURED:" in out, out
        assert "green" not in out, out
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_partial_env_skip_with_a_passing_test_is_still_not_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    rel, folder = _skip_probe(
        "import os\nimport pytest\n"
        "def test_runs():\n    assert True\n"
        "@pytest.mark.skipif(not os.environ.get('TEST_DATABASE_URL'),"
        " reason='no TEST_DATABASE_URL in .env or the environment')\n"
        "def test_needs_db():\n    assert True\n"
    )
    try:
        code = verify_changed.main(
            ["--base", "HEAD"],
            run=RealSelectedRun(),
            select_fe=_no_fe,
            select=lambda _root, _base: _selection(tests=(rel,)),
        )
        out = capsys.readouterr().out
        assert code == 2, out
        assert "1 passed, 0 failed, 1 skipped" in out, out
        assert "TEST_DATABASE_URL" in out, out
        assert "green" not in out, out
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@pytest.mark.parametrize(
    ("reason", "expected_code", "named"),
    [
        ("No module named fitz", 2, ("NOT MEASURED", "backend/tests/b.py", "No module named fitz")),
        ("the private corpus is not here", 0, ("whole suite green",)),
    ],
    ids=("runtime-dependency", "private-material"),
)
def test_the_whole_suite_fallback_applies_the_whole_file_rule(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reason: str,
    expected_code: int,
    named: tuple[str, ...],
) -> None:
    """WHOLE_SUITE rows once passed `expected=()`, so a whole-file non-private skip was counted
    and green. A file whose tests all skipped for a runtime reason must refuse on fallback too."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    rows = {
        "backend/tests/a.py": [{"outcome": "passed", "reason_code": "ok", "skip_reason": None}],
        "backend/tests/b.py": [
            {"outcome": "skipped", "reason_code": "skip", "skip_reason": reason},
            {"outcome": "skipped", "reason_code": "skip", "skip_reason": reason},
        ],
    }
    monkeypatch.setattr(verify_changed, "_run_rows", lambda _run_file: rows)
    run = FakeRunner()
    fallback = _selection(tests=(), fallback="no importer: nothing static reaches scripts/mod.py")
    code = verify_changed.main(
        ["--base", "HEAD"], run=run, select_fe=_no_fe, select=lambda _root, _base: fallback
    )
    out = capsys.readouterr().out
    assert code == expected_code, (code, out, run.calls)
    for text in named:
        assert text in out, (text, out)
