"""verify-changed reuses only an exact lake green (sha + env fingerprint + nodeids).

The unit tests ingest fixture run dirs through the production `lake.ingest_run`; the gate
wiring tests inject the selection and the lake check result or wiring. Production observation,
`current_env` and `collect_nodeids` end to end are covered by
`harness/tests/test_visibility_run_cache.py::test_observe_run_ingests_and_cache_hits_end_to_end`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from scripts import verify_changed
from scripts.impact import Selection

REPO = Path(__file__).resolve().parents[2]
for entry in (str(REPO), str(REPO / "scripts"), str(REPO / "harness" / "bin")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from tdt_test_visibility import lake, run_cache, selector  # noqa: E402

FILE = "scripts/tests/test_mod.py"
OTHER = "scripts/tests/test_other.py"
NODEID = f"{FILE}::test_one"
SHA = "c" * 40
ENV: dict[str, Any] = {
    "python_version": "3.13.1",
    "pillow_version": "11.0.0",
    "platform": "macOS-test",
    "corpus_present": False,
    "model_files_present": False,
    "parameters": {"TDT_FOO": "1"},
}


def _no_fe(_root: Path, _base: str) -> Selection:
    return Selection(base="HEAD", changed=(), tests=(), universe=0, importers=0)


def _selection(files: tuple[str, ...] = (FILE,)) -> Selection:
    return Selection(
        base="HEAD",
        changed=("scripts/mod.py",),
        tests=files,
        universe=700,
        importers=1,
        rule="imports",
    )


class Recorder:
    def __init__(self, *codes: int) -> None:
        self.codes = list(codes)
        self.calls: list[tuple[str, str]] = []

    def __call__(
        self, argv: tuple[str, ...], **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append((argv[0], " ".join(argv[1:])))
        return subprocess.CompletedProcess(list(argv), self.codes.pop(0), stdout="", stderr="")


def _record(
    base: Path,
    *,
    run_id: str = "r1",
    rows: list[tuple[str, str, str]] | None = None,
    sha: str = SHA,
    env: dict[str, Any] | None = None,
    verdict: str = "green",
    dirty: bool = False,
) -> None:
    use = ENV if env is None else env
    actual = [(NODEID, FILE, "passed")] if rows is None else rows
    run_dir = base / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    stamp = "2026-01-01T10:00:00.000000Z"
    code = 0 if verdict == "green" else 1
    manifest = {
        "schema": 1,
        "run": run_id,
        "stage": "verify-changed",
        "attempt": 1,
        "git_sha": sha,
        "runner": "pytest",
        "is_pytest": True,
        "started_utc": stamp,
        "runner_versions": {},
    }
    snapshot = {
        "env": {
            "python_version": use["python_version"],
            "pillow_version": use["pillow_version"],
            "platform": use["platform"],
            "corpus_present": use["corpus_present"],
            "model_files_present": use["model_files_present"],
            "parameters": use["parameters"],
            "extra": {"hostname": "test-host", "cwd": str(run_dir)},
        },
        "git": {
            "sha": sha,
            "branch": "test",
            "dirty": dirty,
            "subject": "test",
            "committed_at": None,
        },
    }

    def event(sequence: int, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "ts_utc": stamp,
            "mono_ms": sequence,
            "local_sequence": sequence,
            "kind": kind,
            "run": run_id,
            "stage": "verify-changed",
            "attempt": 1,
            "pid": 1,
            "payload": payload,
        }

    events = [event(1, "run.begin", {"command_shape": "pytest"}), event(2, "stage.begin", {})]
    for index, (nodeid, file_name, outcome) in enumerate(actual, start=3):
        events.append(
            event(
                index,
                "outcome",
                {
                    "nodeid": nodeid,
                    "file": file_name,
                    "outcome": outcome,
                    "reason_code": outcome,
                },
            )
        )
    next_sequence = len(events) + 1
    events.extend(
        [
            event(next_sequence, "stage.end", {"exit": code, "wall_ms": 1}),
            event(
                next_sequence + 1,
                "run.exit",
                {"exit": code, "termination": None, "wall_ms": 1},
            ),
            event(next_sequence + 2, "run.end", {"exit": code}),
        ]
    )
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run_dir / "snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps({"verdict": verdict, "exit": code}), encoding="utf-8"
    )
    assert lake.ingest_run(run_dir) == run_id


def _collected(files: Sequence[str], nodeids: set[str] | None = None) -> dict[str, set[str]]:
    chosen: dict[str, set[str]] = {}
    for file_name in files:
        if file_name == FILE and nodeids is not None:
            chosen[file_name] = set(nodeids)
        elif file_name == FILE:
            chosen[file_name] = {NODEID}
        else:
            chosen[file_name] = {f"{file_name}::test_one"}
    return chosen


def _cache(
    *,
    sha: str = SHA,
    env: dict[str, Any] | None = None,
    nodeids: set[str] | None = None,
    dirty: bool = False,
):
    def check(_root: Path, files: tuple[str, ...]) -> run_cache.Plan:
        return run_cache.check(
            REPO,
            files,
            head=lambda _r: (sha, not dirty),
            env=ENV if env is None else env,
            collect=lambda _r, selected: _collected(selected, nodeids),
        )

    return check


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector,
        "select_tests",
        lambda *_a, **_k: selector.Selection(
            mode="coverage", base="HEAD", head=SHA, changed_files=["scripts/mod.py"]
        ),
    )
    return tmp_path


def test_a_cached_green_selection_skips_the_pytest_child(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(store)
    run = Recorder(0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(),
    )
    assert code == 0, run.calls
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    out = capsys.readouterr().out
    assert "cached" in out, out
    assert "measured" in out, out
    assert "not re-run" in out, out
    # why: reuse must not drop the escape loop's shadow row · ADR-0199
    rows = (
        lake.connect(read_only=True)
        .execute("SELECT mode FROM selection_runs WHERE mode IN ('coverage','fallback','all')")
        .fetchall()
    )
    assert rows == [("coverage",)], rows


def test_a_changed_env_still_runs_the_child(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(store)
    other = {**ENV, "parameters": {"TDT_FOO": "2"}}
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(env=other),
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    out = capsys.readouterr().out
    assert "cache miss" in out, out
    assert "env fingerprint mismatch" in out, out


def test_a_red_result_still_runs_the_child(store: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _record(store, rows=[(NODEID, FILE, "failed")], verdict="red")
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(),
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    out = capsys.readouterr().out
    assert "cache miss" in out, out
    assert "red" in out, out


def test_a_cache_error_never_changes_the_gate_exit(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(_root: Path, _files: tuple[str, ...]) -> run_cache.Plan:
        raise RuntimeError("lake gone")

    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=broken,
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    out = capsys.readouterr().out
    assert "cache skipped" in out, out
    assert "lake gone" in out, out


def test_opt_out_returns_none_without_touching_cache(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(verify_changed.CACHE_ENV, "0")
    calls: list[Any] = []

    def cache(_root: Path, files: tuple[str, ...]) -> run_cache.Plan:
        calls.append(files)
        return run_cache.Plan(True, (FILE,), 1, SHA, "f" * 64, "")

    assert verify_changed._cache_hit(_selection(), verify_changed.SELECTED, cache) is None
    assert calls == []
    out = capsys.readouterr().out
    assert verify_changed.CACHE_ENV in out, out
    assert "opt-out" in out, out


def test_opt_out_main_runs_the_child(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(store)
    monkeypatch.setenv(verify_changed.CACHE_ENV, "0")
    calls: list[Any] = []

    def cache(_root: Path, files: tuple[str, ...]) -> run_cache.Plan:
        calls.append(files)
        raise AssertionError("opt-out must not consult the lake")

    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=cache,
    )
    assert code == 0, run.calls
    assert calls == []
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    assert "opt-out" in capsys.readouterr().out


def test_a_dirty_miss_prints_reason_and_preserves_child_exit(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(store)
    run = Recorder(0, 2)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(dirty=True),
    )
    assert code == 2, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    out = capsys.readouterr().out
    assert "cache miss" in out, out
    assert "dirty" in out, out


def test_a_partial_cache_runs_every_selected_file(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(store)
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection((FILE, OTHER)),
        cache=_cache(),
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE} {OTHER}"), run.calls
    out = capsys.readouterr().out
    assert "cache miss" in out, out
    assert OTHER in out, out


@pytest.mark.parametrize(
    ("scenario", "needle"),
    [
        ("dirty", "dirty"),
        ("missing_lake", "lake missing"),
        ("collection_error", "pytest collection failed"),
        ("red", "red"),
        ("skip", "red or skipped"),
        ("new_nodeid", "new or uncached nodeid"),
        ("sha_mismatch", "no clean run at sha"),
        ("env_mismatch", "env fingerprint mismatch"),
    ],
)
def test_every_miss_prints_its_exact_reason(
    store: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    scenario: str,
    needle: str,
) -> None:
    def head_clean(_root: Path) -> tuple[str, bool]:
        return (SHA, True)

    def head_dirty(_root: Path) -> tuple[str, bool]:
        return (SHA, False)

    def head_other(_root: Path) -> tuple[str, bool]:
        return ("d" * 40, True)

    def collect_default(_root: Path, files: Sequence[str]) -> dict[str, set[str]] | None:
        return _collected(files)

    def collect_none(_root: Path, _files: Sequence[str]) -> dict[str, set[str]] | None:
        return None

    def collect_new(_root: Path, _files: Sequence[str]) -> dict[str, set[str]] | None:
        return {FILE: {NODEID, f"{FILE}::test_two"}}

    head = head_clean
    env = ENV
    collect = collect_default
    if scenario == "missing_lake":
        monkeypatch.setenv("VISIBILITY_HOME", str(store / "absent"))
    elif scenario == "dirty":
        head = head_dirty
    elif scenario == "collection_error":
        _record(store)
        collect = collect_none
    elif scenario == "red":
        _record(store, rows=[(NODEID, FILE, "failed")], verdict="red")
    elif scenario == "skip":
        _record(store, rows=[(NODEID, FILE, "skipped")])
    elif scenario == "new_nodeid":
        _record(store)
        collect = collect_new
    elif scenario == "sha_mismatch":
        _record(store)
        head = head_other
    elif scenario == "env_mismatch":
        _record(store)
        env = {**ENV, "parameters": {"TDT_FOO": "2"}}
    plan = run_cache.check(REPO, (FILE,), head=head, env=env, collect=collect)
    assert plan.hit is False, plan
    assert needle in plan.reason, plan.reason
    result = verify_changed._cache_hit(_selection(), verify_changed.SELECTED, lambda _r, _f: plan)
    assert result is None
    out = capsys.readouterr().out
    assert plan.reason in out, out
