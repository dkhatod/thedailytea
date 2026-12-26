from __future__ import annotations

import subprocess

import pytest
from land_suite_config import CORPUS_QUALITY_FILES  # pyrefly: ignore[missing-import]
from scripts import selection_bounds, verify_changed
from scripts.impact import Selection

CORPUS_FILE = CORPUS_QUALITY_FILES[0]


@pytest.fixture(autouse=True)
def _vis(tmp_path, monkeypatch):
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    monkeypatch.delenv(verify_changed.OWNER_TESTS_CAP_ENV, raising=False)
    monkeypatch.delenv("LAND_SUITE_WORKERS", raising=False)


def _fe(_root, _base):
    return Selection(base="origin/main", changed=(), tests=(), universe=0, importers=0)


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, argv, **kwargs):
        self.calls.append((argv, kwargs.get("env")))
        return subprocess.CompletedProcess(list(argv), 0, stdout="", stderr="")


def _select(tests):
    return lambda _root, _base: Selection(
        base="origin/main",
        changed=("backend/app/curated/x.py",),
        tests=tests,
        universe=10,
        importers=1,
    )


def test_bounds_are_worker_timeout_and_receipted(capsys):
    run = Recorder()
    code = verify_changed.main(
        ["--base", "HEAD"],
        run=run,
        select=_select((CORPUS_FILE, "scripts/tests/test_other.py")),
        select_fe=_fe,
    )
    assert code == 0
    argv, env = run.calls[-1]
    assert env["LAND_SUITE_WORKERS"] == "2"
    assert argv[-1] == "TIMEOUT=1800"
    assert "bounded corpus selection: 1" in capsys.readouterr().out


def test_plain_selection_stays_unbounded_by_corpus_rule():
    run = Recorder()
    verify_changed.main(
        ["--base", "HEAD"], run=run, select=_select(("scripts/tests/test_other.py",)), select_fe=_fe
    )
    argv, env = run.calls[-1]
    assert "LAND_SUITE_WORKERS" not in env
    assert not any(part.startswith("TIMEOUT=") for part in argv)


def test_owner_cap_is_kept_and_capped_by_corpus_budget():
    assert selection_bounds.bounds_for((CORPUS_FILE,), "1137").timeout == "1137"
    assert selection_bounds.bounds_for((CORPUS_FILE,), "2400").timeout == "1800"
