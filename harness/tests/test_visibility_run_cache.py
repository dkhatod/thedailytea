"""Lake-backed run cache: cached green nodeids at exact (sha, env fingerprint).

The unit tests ingest fixture run dirs through the production `lake.ingest_run` and inject
`head`, `env`, and collection. The end-to-end test drives a real observed run, its auto-ingest,
and production `head_state`, `current_env` and `collect_nodeids`.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(REPO / "harness" / "bin") not in sys.path:
    sys.path.append(str(REPO / "harness" / "bin"))

from tdt_test_visibility import lake, run_cache  # noqa: E402

from harness.core import proc  # noqa: E402

FILE = "scripts/tests/test_mod.py"
FILE2 = "scripts/tests/test_other.py"
N1 = f"{FILE}::test_one"
N2 = f"{FILE}::test_two"
M1 = f"{FILE2}::test_more"
SHA = "a" * 40
ENV: dict[str, Any] = {
    "python_version": "3.13.1",
    "pillow_version": "11.0.0",
    "platform": "macOS-test",
    "corpus_present": False,
    "model_files_present": False,
    "parameters": {"TDT_FOO": "1"},
}


def _write_run(
    base: Path,
    run_id: str,
    rows: list[tuple[str, str, str]],
    *,
    sha: str = SHA,
    env: dict[str, Any] | None = None,
    verdict: str = "green",
    dirty: bool = False,
) -> None:
    use = ENV if env is None else env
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
    for index, (nodeid, file_name, outcome) in enumerate(rows, start=3):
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


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    return tmp_path


def _check(
    store: Path,
    files: tuple[str, ...],
    collected: dict[str, set[str]],
    **over: Any,
) -> Any:
    kwargs: dict[str, Any] = {
        "head": lambda _root: (SHA, True),
        "env": ENV,
        "collect": lambda _root, _files: collected,
    }
    kwargs.update(over)
    return run_cache.check(REPO, files, **kwargs)


def test_same_sha_and_env_is_cached(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed"), (N2, FILE, "passed")])
    plan = _check(store, (FILE,), {FILE: {N1, N2}})
    assert plan.hit is True, plan
    assert plan.nodeids == 2
    assert plan.sha == SHA


def test_different_env_reruns_without_collecting(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    calls: list[Any] = []
    other = {**ENV, "parameters": {"TDT_FOO": "2"}}
    plan = _check(
        store,
        (FILE,),
        {FILE: {N1}},
        env=other,
        collect=lambda _root, files: calls.append(files) or {FILE: {N1}},
    )
    assert plan.hit is False, plan
    assert "env fingerprint mismatch" in plan.reason
    assert calls == []


def test_different_sha_reruns(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    plan = _check(store, (FILE,), {FILE: {N1}}, head=lambda _root: ("b" * 40, True))
    assert plan.hit is False, plan
    assert "no clean run at sha" in plan.reason


def test_dirty_tree_never_cached(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    plan = _check(store, (FILE,), {FILE: {N1}}, head=lambda _root: (SHA, False))
    assert plan.hit is False, plan
    assert "dirty" in plan.reason


def test_red_never_cached(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "failed")], verdict="red")
    plan = _check(store, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan
    assert "red" in plan.reason


def test_a_later_red_poisons_a_prior_green(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    _write_run(store, "r2", [(N1, FILE, "failed")], verdict="red")
    plan = _check(store, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan
    assert "red or skipped" in plan.reason


def test_a_skipped_nodeid_is_not_green(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "skipped")])
    plan = _check(store, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan
    assert "red or skipped" in plan.reason


def test_a_skip_in_a_green_run_is_not_reused(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed"), (N2, FILE, "skipped")])
    both = _check(store, (FILE,), {FILE: {N1, N2}})
    assert both.hit is False, both
    assert "red or skipped" in both.reason
    skipped = _check(store, (FILE,), {FILE: {N2}})
    assert skipped.hit is False, skipped
    assert "red or skipped" in skipped.reason


def test_a_new_or_uncached_nodeid_reruns(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    plan = _check(store, (FILE,), {FILE: {N1, N2}})
    assert plan.hit is False, plan
    assert "new or uncached nodeid" in plan.reason
    assert N2 in plan.reason


def test_all_or_nothing_partial_miss_does_not_collect(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    calls: list[Any] = []
    plan = _check(
        store,
        (FILE, FILE2),
        {FILE: {N1}, FILE2: {M1}},
        collect=lambda _root, files: calls.append(files) or {FILE: {N1}, FILE2: {M1}},
    )
    assert plan.hit is False, plan
    assert plan.nodeids == 0
    assert FILE2 in plan.reason
    assert calls == []


def test_all_or_nothing_new_nodeid_returns_no_partial_plan(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed"), (M1, FILE2, "passed")])
    extra = f"{FILE2}::test_new"
    plan = _check(store, (FILE, FILE2), {FILE: {N1}, FILE2: {M1, extra}})
    assert plan.hit is False, plan
    assert plan.nodeids == 0
    assert "new or uncached nodeid" in plan.reason
    assert extra in plan.reason


def test_missing_lake_falls_back_to_measuring(store: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(store / "never-created"))
    calls: list[Any] = []
    plan = run_cache.check(
        REPO,
        (FILE,),
        head=lambda _root: (SHA, True),
        env=ENV,
        collect=lambda _root, files: calls.append(files) or {FILE: {N1}},
    )
    assert plan.hit is False, plan
    assert "lake missing" in plan.reason
    assert calls == []


def test_collect_failure_falls_back(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    plan = _check(store, (FILE,), {}, collect=lambda _root, _files: None)
    assert plan.hit is False, plan
    assert "pytest collection failed" in plan.reason


def test_collect_error_falls_back(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])

    def boom(_root: Path, _files: tuple[str, ...]) -> dict[str, set[str]] | None:
        raise OSError("collect exploded")

    plan = _check(store, (FILE,), {FILE: {N1}}, collect=boom)
    assert plan.hit is False, plan
    assert "pytest collection error" in plan.reason
    assert "collect exploded" in plan.reason


def test_collect_returning_no_nodeids_falls_back(store: Path) -> None:
    _write_run(store, "r1", [(N1, FILE, "passed")])
    plan = _check(store, (FILE,), {}, collect=lambda _root, _files: {})
    assert plan.hit is False, plan
    assert "returned no nodeids" in plan.reason


def test_observe_run_ingests_and_cache_hits_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    cache_parent = REPO / ".cache"
    cache_parent.mkdir(exist_ok=True)
    repo_dir = Path(tempfile.mkdtemp(prefix="run-cache-it-", dir=cache_parent))
    try:
        assert proc.run(["git", "init", "-q"], cwd=repo_dir, timeout=30).ok
        (repo_dir / ".gitignore").write_text(".pytest_cache/\n__pycache__/\n", encoding="utf-8")
        (repo_dir / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (repo_dir / "tests").mkdir()
        (repo_dir / "tests" / "test_a.py").write_text(
            "def test_a():\n    assert True\n", encoding="utf-8"
        )
        assert proc.run(["git", "add", "-A"], cwd=repo_dir, timeout=30).ok
        commit = proc.run(
            [
                "git",
                "-c",
                "user.email=pilot@example.invalid",
                "-c",
                "user.name=Pilot",
                "commit",
                "-qm",
                "base",
            ],
            cwd=repo_dir,
            timeout=30,
        )
        assert commit.ok, commit.stderr
        env = {
            **os.environ,
            "VISIBILITY_HOME": str(tmp_path / "runs"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        observed = proc.run(
            [
                sys.executable,
                str(REPO / "harness" / "bin" / "observe"),
                "run",
                "it",
                "--",
                sys.executable,
                "-m",
                "pytest",
                "tests/test_a.py",
                "-q",
                "-p",
                "no:randomly",
            ],
            cwd=repo_dir,
            env=env,
            timeout=120,
        )
        assert observed.ok, observed.stderr
        plan = run_cache.check(repo_dir, ("tests/test_a.py",))
        assert plan.hit is True, plan
        assert plan.nodeids == 1
        (repo_dir / "tests" / "test_a.py").write_text(
            "def test_a():\n    assert True\n\ndef test_b():\n    assert True\n",
            encoding="utf-8",
        )
        dirty = run_cache.check(repo_dir, ("tests/test_a.py",))
        assert dirty.hit is False, dirty
        assert "dirty" in dirty.reason
    finally:
        shutil.rmtree(repo_dir, ignore_errors=True)
        with suppress(OSError):
            cache_parent.rmdir()
