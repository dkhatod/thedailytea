"""The lake fixtures `test_quick.py` and `test_quick_row.py` both read: one home, no copy.

The two modules split at the 700-line budget and each needs a real lake. A fixture imported from a
helper module reads as an unused import (`F811`) because it is only ever a test parameter, so the
fixtures live here -- pytest shares a directory's `conftest.py` with every module in it -- and the
plain helpers (`drive`, `ordered_read`) stay in `quick_lake.py`, where they are imported and called.

Only the *git* side is stubbed in both: the question is the join and the sort, not git.
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from scripts import run_drills

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))


@pytest.fixture()
def seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real lake, with one run that executed `backend/app/x.py` and one test that owns it.

    The owning test file the fixture names is a **real path** (`scripts/tests/test_quick.py`),
    because the join now drops a node whose file is gone from the tree: a fixture that named a
    file that never existed would have to stub that check, and the stub would be the thing under
    test.

    The lake is genuine (`lake.connect` creates the schema) and only the *git* side is stubbed,
    because the question here is the join and the three words, not git: `blobs_at`, `merge_base`
    and `current_blob` are the three seams that would otherwise need a repository with history.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    (tmp_path / "runs").mkdir()
    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

    conn = lake.connect()
    conn.execute("INSERT INTO git_snapshots (run_id, sha, dirty) VALUES ('r1', 'runsha', false)")
    conn.execute(
        "INSERT INTO test_coverage (run_id, nodeid, source_file, runner) "
        "VALUES ('r1', 'scripts/tests/test_quick.py::one', 'backend/app/x.py', 'pytest')"
    )
    conn.execute(
        "INSERT INTO test_results (run_id, nodeid, file) "
        "VALUES ('r1', 'scripts/tests/test_quick.py::one', 'scripts/tests/test_quick.py')"
    )
    return tmp_path


@pytest.fixture()
def known_reds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real lake with a *known* failure order: `r1` oldest, `r2` middle, `r3` latest.

    The alphabet contradicts the answer on purpose: `test_check_sizes.py::test_other_file` sorts
    before every `test_quick.py::…` node and has never failed, so an alphabetical selector puts it
    **first** and an honest one puts `test_failed_last` first. Two nodes never fail themselves and
    inherit their *owning file's* latest red, which is the second key.
    """
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    (tmp_path / "runs").mkdir()
    sys.path.insert(0, str(REPO / "harness" / "bin"))
    from tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

    mine = "scripts/tests/test_quick.py"
    other = "scripts/tests/test_check_sizes.py"
    nodes = (
        f"{mine}::test_failed_first",
        f"{mine}::test_failed_before",
        f"{mine}::test_failed_last",
        f"{mine}::test_never_itself",
        f"{other}::test_other_file",
    )
    conn = lake.connect()
    for run, when in (
        ("r1", "2026-12-13 10:00:00"),
        ("r2", "2026-12-14 09:00:00"),
        ("r3", "2026-12-14 18:00:00"),
    ):
        conn.execute("INSERT INTO runs (run_id, started_at) VALUES (?, ?)", (run, when))
        conn.execute(
            "INSERT INTO git_snapshots (run_id, sha, dirty) VALUES (?, ?, false)",
            (run, run + "sha"),
        )
    for node in nodes:
        conn.execute(
            "INSERT INTO test_coverage (run_id, nodeid, source_file, runner) "
            "VALUES ('r1', ?, 'backend/app/x.py', 'pytest')",
            (node,),
        )
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) "
            "VALUES ('r1', ?, ?, 'passed')",
            (node, node.split("::", 1)[0]),
        )
    # The three known reds, one per run, `r1` oldest. The `r1` node already has its row above, so
    # the oldest red is the outcome moving on that row and the two newer ones are new rows -- a
    # `test_results` row is keyed `(run_id, nodeid)`.
    conn.execute(
        "UPDATE test_results SET outcome = 'failed' WHERE run_id = 'r1' AND nodeid = ?",
        (f"{mine}::test_failed_first",),
    )
    for run, node in (
        ("r2", f"{mine}::test_failed_before"),
        ("r3", f"{mine}::test_failed_last"),
    ):
        conn.execute(
            "INSERT INTO test_results (run_id, nodeid, file, outcome) VALUES (?, ?, ?, 'failed')",
            (run, node, node.split("::", 1)[0]),
        )
    return tmp_path


@pytest.fixture()
def head_tree(tmp_path: Path) -> Iterator[Path]:
    """A worktree of HEAD, so a writer test does not dirty this tree for its neighbours."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    path = tmp_path / "head"
    added = proc.run(("git", "worktree", "add", "--detach", str(path), "HEAD"), cwd=REPO)
    assert added.code == 0, added.stderr
    try:
        yield path
    finally:
        proc.run(("git", "worktree", "remove", "--force", str(path)), cwd=REPO)
        shutil.rmtree(path, ignore_errors=True)


@pytest.fixture(autouse=True)
def _drill_logs_under_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`run_drills.run_check` writes its log into `/tmp/drills/logs`, created by `make drills`.

    Four tests in `test_run_drills_watchdog.py` drive `run_check` directly, so without this they
    passed on a machine that had run the drill and red on every fresh one with
    `FileNotFoundError: /tmp/drills/logs/watchdog-*.log` -- a test reading the ambient machine,
    which LAW-QUEUE 56 names as a coin. The runner reads `LOGDIR` at call time, so pointing it at
    the test's own directory is the whole fix and the drill keeps its real evidence path. It lives
    here, not in that file, because that file sits on its size budget exactly and the budget is not
    the thing to raise.
    """
    monkeypatch.setattr(run_drills, "LOGDIR", tmp_path)
