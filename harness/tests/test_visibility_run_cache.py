"""Lake-backed run cache: cached green nodeids at exact (sha, env fingerprint).

The unit tests write fixture run dirs through `selector_fixture.write_run`, which ingests through
production `lake.ingest_run`, and inject `head`, `env`, and collection. The end-to-end test
drives a real observed run in `selector_fixture.nested_repo`, its auto-ingest, and production
`head_state`, `current_env` and `collect_nodeids`.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
if str(REPO / "harness" / "bin") not in sys.path:
    sys.path.append(str(REPO / "harness" / "bin"))
if str(REPO / "harness" / "tests") not in sys.path:
    sys.path.insert(0, str(REPO / "harness" / "tests"))

import selector_fixture as fixtures  # noqa: E402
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
    fixtures.write_run(
        base,
        run_id,
        rows,
        sha=sha,
        env=ENV if env is None else env,
        verdict=verdict,
        dirty=dirty,
    )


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


def test_shared_run_fixture_writes_observe_format_and_ingests_through_production_lake(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ingested: list[Path] = []
    original = lake.ingest_run

    def ingest_spy(run_dir: Path) -> str | None:
        ingested.append(run_dir)
        return original(run_dir)

    monkeypatch.setattr(lake, "ingest_run", ingest_spy)
    run_dir = fixtures.write_run(store, "shared", [(N1, FILE, "passed")], sha=SHA, env=ENV)
    assert run_dir == store / "runs" / "shared"
    assert ingested == [run_dir]
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["run"] == "shared"
    assert (run_dir / "snapshot.json").is_file()
    assert (run_dir / "summary.json").is_file()
    events = [
        json.loads(line)
        for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert all({"local_sequence", "kind", "payload"} <= event.keys() for event in events)
    conn = lake.connect(read_only=True)
    try:
        assert conn.execute(
            "SELECT run_id, verdict FROM runs WHERE run_id = 'shared'"
        ).fetchall() == [("shared", "green")]
        assert conn.execute(
            "SELECT sha, dirty FROM git_snapshots WHERE run_id = 'shared'"
        ).fetchall() == [(SHA, False)]
        assert conn.execute(
            "SELECT nodeid, outcome FROM test_results WHERE run_id = 'shared'"
        ).fetchall() == [(N1, "passed")]
        env_row = conn.execute(
            "SELECT python_version, parameters FROM env_snapshots WHERE run_id = 'shared'"
        ).fetchone()
        assert env_row is not None and env_row[0] == ENV["python_version"]
        assert json.loads(env_row[1]) == ENV["parameters"]
    finally:
        conn.close()


def test_shared_run_fixture_refuses_missing_visibility_home(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ingested: list[Path] = []

    def ingest_spy(run_dir: Path) -> str:
        ingested.append(run_dir)
        return "r1"

    monkeypatch.setattr(lake, "ingest_run", ingest_spy)
    for value in (None, ""):
        if value is None:
            monkeypatch.delenv("VISIBILITY_HOME", raising=False)
        else:
            monkeypatch.setenv("VISIBILITY_HOME", value)
        with pytest.raises(RuntimeError, match=r"VISIBILITY_HOME.*monkeypatch\.setenv"):
            fixtures.write_run(store, "r1", [(N1, FILE, "passed")], sha=SHA, env=ENV)
        assert ingested == []
        assert not (store / "runs" / "r1").exists()


def test_shared_nested_repo_cleans_up_after_failure_in_controlled_cache(
    tmp_path: Path,
) -> None:
    cache_root = tmp_path / ".cache"
    held: list[Path] = []
    with (
        pytest.raises(RuntimeError, match="boom"),
        fixtures.nested_repo(
            {"tests/test_a.py": "def test_a():\n    assert True\n"}, cache_root=cache_root
        ) as repo,
    ):
        held.append(repo)
        assert repo.parent == cache_root
        assert repo.is_dir() and (repo / ".git").is_dir()
        assert (repo / "pytest.ini").is_file()
        assert (repo / ".gitignore").is_file()
        raise RuntimeError("boom")
    assert held and not held[0].exists()
    assert not cache_root.exists()


def test_shared_nested_repo_leaves_foreign_cache_entries(tmp_path: Path) -> None:
    cache_root = tmp_path / ".cache"
    cache_root.mkdir()
    sentinel = cache_root / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    with fixtures.nested_repo(
        {"tests/test_a.py": "def test_a():\n    assert True\n"}, cache_root=cache_root
    ) as repo:
        assert repo.is_dir()
        assert sentinel.is_file()
    assert not repo.exists()
    assert sentinel.is_file()


def test_shared_nested_repo_is_parallel_safe(tmp_path: Path) -> None:
    cache_root = tmp_path / ".cache"
    barrier = threading.Barrier(3)
    release = threading.Event()
    paths: list[Path] = []

    def open_repo(index: int) -> Path:
        with fixtures.nested_repo(
            {"tests/test_a.py": f"def test_{index}():\n    assert True\n"},
            cache_root=cache_root,
        ) as repo:
            paths.append(repo)
            barrier.wait(timeout=10)
            assert release.wait(timeout=10)
        return repo

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(open_repo, index) for index in range(2)]
        barrier.wait(timeout=10)
        assert len(paths) == 2
        assert len(set(paths)) == 2
        assert all(path.is_dir() and (path / ".git").is_dir() for path in paths)
        release.set()
        assert all(not future.result(timeout=10).exists() for future in futures)
    assert not cache_root.exists()


def test_cache_fixture_uses_shared_production_ingest(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared: list[tuple[Path, str]] = []
    ingested: list[Path] = []
    original_write = fixtures.write_run
    original_ingest = lake.ingest_run

    def write_spy(base: Path, run_id: str, rows: list[tuple[str, str, str]], **kwargs: Any) -> Path:
        shared.append((base, run_id))
        return original_write(base, run_id, rows, **kwargs)

    def ingest_spy(run_dir: Path) -> str | None:
        ingested.append(run_dir)
        return original_ingest(run_dir)

    monkeypatch.setattr(fixtures, "write_run", write_spy)
    monkeypatch.setattr(lake, "ingest_run", ingest_spy)
    _write_run(store, "r1", [(N1, FILE, "passed")])
    assert shared == [(store, "r1")]
    assert ingested == [store / "runs" / "r1"]


def test_observe_run_ingests_and_cache_hits_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    with fixtures.nested_repo({"tests/test_a.py": "def test_a():\n    assert True\n"}) as repo_dir:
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
