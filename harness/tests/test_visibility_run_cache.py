"""Lake-backed run cache: cached green nodeids at exact (sha, env fingerprint).

The cache is a reuse of recorded evidence, never a new oracle: a selected file may skip its
pytest child only when every nodeid pytest currently collects for it has a *green* result in the
lake at the clean HEAD sha and the same environment fingerprint, and no run at that exact
(sha, env) ever failed or skipped the nodeid. A red, a skip, a missing nodeid, a dirty tree, a
different sha or a changed env fingerprint all rerun.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
for entry in (str(REPO / "harness" / "bin"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from tdt_test_visibility import lake, run_cache  # noqa: E402

FILE = "scripts/tests/test_mod.py"
N1 = f"{FILE}::test_one"
N2 = f"{FILE}::test_two"
SHA = "a" * 40
ENV: dict[str, Any] = {
    "python_version": "3.13.1",
    "pillow_version": "11.0.0",
    "platform": "macOS-test",
    "corpus_present": False,
    "model_files_present": False,
    "parameters": {"TDT_FOO": "1"},
}


def _seed(
    conn: Any,
    run_id: str,
    rows: list[tuple[str, str, str]],
    *,
    sha: str = SHA,
    env: dict[str, Any] | None = None,
    verdict: str = "green",
    dirty: bool = False,
) -> None:
    use = ENV if env is None else env
    conn.execute(
        "INSERT INTO runs (run_id, stage, verdict, exit_code) VALUES (?, 'verify-changed', ?, 0)",
        [run_id, verdict],
    )
    conn.execute(
        "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES (?, ?, ?)",
        [run_id, sha, dirty],
    )
    conn.execute(
        "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
        " corpus_present, model_files_present, parameters, extra) VALUES (?,?,?,?,?,?,?,'{}')",
        [
            run_id,
            use["python_version"],
            use["pillow_version"],
            use["platform"],
            use["corpus_present"],
            use["model_files_present"],
            run_cache.canonical(use["parameters"]),
        ],
    )
    for nodeid, file_name, outcome in rows:
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES (?,?,?,?)",
            [run_id, nodeid, file_name, outcome],
        )


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Path]:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    conn = lake.connect()
    return conn, tmp_path


def _check(conn: Any, files: tuple[str, ...], collected: dict[str, set[str]], **over: Any) -> Any:
    kwargs: dict[str, Any] = {
        "head": lambda _root: (SHA, True),
        "env": ENV,
        "conn": conn,
        "collect": lambda _root, _files: collected,
    }
    kwargs.update(over)
    return run_cache.check(REPO, files, **kwargs)


def test_same_sha_and_env_is_cached(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed"), (N2, FILE, "passed")])
    plan = _check(conn, (FILE,), {FILE: {N1, N2}})
    assert plan.hit is True, plan
    assert plan.nodeids == 2
    assert plan.sha == SHA


def test_different_env_reruns_without_collecting(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    calls: list[Any] = []
    other = {**ENV, "parameters": {"TDT_FOO": "2"}}
    plan = _check(
        conn,
        (FILE,),
        {FILE: {N1}},
        env=other,
        collect=lambda _root, files: calls.append(files) or {FILE: {N1}},
    )
    assert plan.hit is False, plan
    assert "no cached green" in plan.reason
    assert calls == [], "a changed env fingerprint must not even pay for collection"


def test_different_sha_reruns(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    plan = _check(conn, (FILE,), {FILE: {N1}}, head=lambda _root: ("b" * 40, True))
    assert plan.hit is False, plan


def test_dirty_tree_never_cached(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    plan = _check(conn, (FILE,), {FILE: {N1}}, head=lambda _root: (SHA, False))
    assert plan.hit is False, plan
    assert "dirty" in plan.reason


def test_red_never_cached(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "failed")], verdict="red")
    plan = _check(conn, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan


def test_a_later_red_poisons_a_prior_green(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    _seed(conn, "r2", [(N1, FILE, "failed")], verdict="red")
    plan = _check(conn, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan


def test_a_skipped_nodeid_is_not_green(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "skipped")])
    plan = _check(conn, (FILE,), {FILE: {N1}})
    assert plan.hit is False, plan


def test_a_new_or_uncached_nodeid_reruns(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    plan = _check(conn, (FILE,), {FILE: {N1, N2}})
    assert plan.hit is False, plan


def test_missing_lake_falls_back_to_measuring(
    store: tuple[Any, Path], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    conn, _ = store
    conn.close()
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "never-created"))
    calls: list[Any] = []
    plan = run_cache.check(
        REPO,
        (FILE,),
        head=lambda _root: (SHA, True),
        env=ENV,
        collect=lambda _root, files: calls.append(files) or {FILE: {N1}},
    )
    assert plan.hit is False, plan
    assert calls == []


def test_collect_failure_falls_back(store: tuple[Any, Path]) -> None:
    conn, _ = store
    _seed(conn, "r1", [(N1, FILE, "passed")])
    plan = _check(conn, (FILE,), {}, collect=lambda _root, _files: None)
    assert plan.hit is False, plan
