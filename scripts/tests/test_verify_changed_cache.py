"""verify-changed reuses only an exact lake green (sha + env fingerprint + nodeids).

The two behaviours that matter are a real skip (no pytest child when cached) and a clear,
honest miss (the child still runs and the receipt is measured). The cache is best-effort: a
cache failure prints why and never changes the gate's exit code.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from scripts import verify_changed
from scripts.impact import Selection

REPO = Path(__file__).resolve().parents[2]
for entry in (str(REPO / "harness" / "bin"), str(REPO / "scripts"), str(REPO)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from tdt_test_visibility import lake, run_cache, selector  # noqa: E402

FILE = "scripts/tests/test_mod.py"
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


def _selection() -> Selection:
    return Selection(
        base="HEAD",
        changed=("scripts/mod.py",),
        tests=(FILE,),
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


def _seed(conn: Any, *, outcome: str = "passed", env: dict[str, Any] | None = None) -> None:
    use = ENV if env is None else env
    conn.execute(
        "INSERT INTO runs (run_id, stage, verdict, exit_code)"
        " VALUES ('r1','verify-changed','green',0)"
    )
    conn.execute("INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('r1', ?, false)", [SHA])
    conn.execute(
        "INSERT INTO env_snapshots (run_id, python_version, pillow_version, platform,"
        " corpus_present, model_files_present, parameters, extra) VALUES (?,?,?,?,?,?,?,'{}')",
        [
            "r1",
            use["python_version"],
            use["pillow_version"],
            use["platform"],
            use["corpus_present"],
            use["model_files_present"],
            run_cache.canonical(use["parameters"]),
        ],
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES ('r1', ?, ?, ?)",
        [NODEID, FILE, outcome],
    )


def _cache(
    conn: Any, *, sha: str = SHA, env: dict[str, Any] | None = None, nodeids: set[str] | None = None
):
    def check(_root: Path, files: tuple[str, ...]) -> run_cache.Plan:
        return run_cache.check(
            REPO,
            files,
            head=lambda _r: (sha, True),
            env=ENV if env is None else env,
            conn=conn,
            collect=lambda _r, _f: {FILE: {NODEID} if nodeids is None else nodeids},
        )

    return check


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.setattr(
        selector,
        "select_tests",
        lambda *_a, **_k: selector.Selection(
            mode="coverage", base="HEAD", head=SHA, changed_files=["scripts/mod.py"]
        ),
    )
    return lake.connect()


def test_a_cached_green_selection_skips_the_pytest_child(
    store: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(store)
    run = Recorder(0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(store),
    )
    assert code == 0, run.calls
    assert run.calls == [("make", "verify-static-changed BASE=HEAD")], run.calls
    out = capsys.readouterr().out
    assert "cached" in out, out
    assert "measured" in out, out
    assert "not re-run" in out, out
    # why: reuse must not drop the escape loop's shadow row · test_verify_changed_cache.py
    rows = store.execute(
        "SELECT mode FROM selection_runs WHERE mode IN ('coverage','fallback','all')"
    ).fetchall()
    assert rows == [("coverage",)], rows


def test_a_changed_env_still_runs_the_child(store: Any, capsys: pytest.CaptureFixture[str]) -> None:
    _seed(store)
    other = {**ENV, "parameters": {"TDT_FOO": "2"}}
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(store, env=other),
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls
    out = capsys.readouterr().out
    assert "cached" not in out, out


def test_a_red_result_still_runs_the_child(store: Any, capsys: pytest.CaptureFixture[str]) -> None:
    _seed(store, outcome="failed")
    run = Recorder(0, 0)
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select_fe=_no_fe,
        select=lambda _r, _b: _selection(),
        cache=_cache(store),
    )
    assert code == 0, run.calls
    assert run.calls[-1] == ("make", f"tests FILES={FILE}"), run.calls


def test_a_cache_error_never_changes_the_gate_exit(
    store: Any, capsys: pytest.CaptureFixture[str]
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
    assert "cache skipped" in capsys.readouterr().out
