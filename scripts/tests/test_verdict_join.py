"""The lake join: content, not sha (ADR-0192), and the gap it produces per module.

These run real git against a real repository, because the claim is about blob ids and a fake
git would only test the fake. The falsifier is the pair: a run ten commits back must still be
named for the module that stood still, and must still be refused for the module that moved.
Both directions use the same repository and the same run.

The join lives in `scripts/verdict_lake.py`; the rules that read its answer are in
`scripts/tests/test_verdict.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import verdict_lake as join  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources as sources  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - the one runner
from verdict_answer import Gap  # noqa: E402  # pyrefly: ignore[missing-import]

# --- the join: content, not sha (ADR-0192) ---------------------------------------------
# These run real git against a real repository, because the claim is about blob ids and a
# fake git would only test the fake. The falsifier is the pair: a run ten commits behind must
# still be named for the module that stood still, and must still be refused for the module
# that moved. Both directions use the same repository and the same run.


def _git(repo: Path, *args: str) -> str:
    """A fixture's own git call, loud on failure with git's words rather than a bare raise."""
    done = proc.run(("git", *args), cwd=repo)
    assert done.code == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


def a_branch(tmp_path: Path, *, commits: int = 10) -> tuple[Path, str]:
    """A repository where `app.py` stood still for `commits` commits and `notes.md` moved.

    Returns the repo and the sha the run was made at; HEAD is the tip, `commits` later.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    for line in (
        ("init", "-q", "-b", "main"),
        ("config", "user.email", "lane@example.com"),
        ("config", "user.name", "lane"),
    ):
        _git(repo, *line)
    (repo / "app.py").write_text("VALUE = 1\n")
    (repo / "other.py").write_text("OTHER = 1\n")
    (repo / "notes.md").write_text("start\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "the change the run measured")
    measured = _git(repo, "rev-parse", "HEAD")
    for index in range(commits):
        (repo / "notes.md").write_text(f"start\n{index}\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", f"doc {index}")
    return repo, measured


def blobs(repo: Path, sha: str, paths: tuple[str, ...]) -> dict[str, str | None]:
    """`path -> blob id` at one sha, through the same call the gate makes."""
    found = join.blob_ids([(sha, path) for path in paths], root=repo)
    return {path: found[(sha, path)] for path in paths}


def test_a_run_ten_commits_back_still_proves_the_module_that_stood_still(tmp_path: Path) -> None:
    """Evidence joins by content: ten commits later `app.py` is the same file, so it counts."""
    repo, measured = a_branch(tmp_path)
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    run = sources.RunRows("r1", measured, False, files=("tests/test_app.py",))

    proved = join.measured_paths(
        run, blobs(repo, head, changed), blobs(repo, measured, changed), changed
    )

    owners = {"app.py": ("tests/test_app.py",)}
    assert proved == frozenset({"app.py"}), (
        "the sha moved ten times; the blob did not, and the blob is the identity"
    )
    assert join.gaps_for(owners, join.evidence_by_module(owners, [run], {"r1": proved})) == ()


def test_one_module_that_moved_after_the_run_is_refused_and_the_other_is_kept(
    tmp_path: Path,
) -> None:
    """One stale blob must not discard the evidence for everything else -- nor count for itself."""
    repo, measured = a_branch(tmp_path)
    (repo / "other.py").write_text("OTHER = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "a later edit to one module")
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py", "other.py")
    run = sources.RunRows("r1", measured, False, files=("tests/test_app.py", "tests/test_other.py"))

    proved = join.measured_paths(
        run, blobs(repo, head, changed), blobs(repo, measured, changed), changed
    )
    owners = {"app.py": ("tests/test_app.py",), "other.py": ("tests/test_other.py",)}
    gaps = join.gaps_for(owners, join.evidence_by_module(owners, [run], {"r1": proved}))

    assert proved == frozenset({"app.py"})
    assert gaps == (Gap("other.py", ("tests/test_other.py",), (), run_recorded=False),), (
        "no run measured other.py's new content, so the gap is an absence, not a hole"
    )


def test_a_dirty_run_proves_the_content_it_recorded(tmp_path: Path) -> None:
    """A run over an uncommitted tree measured *that* content; its blob set is the identity."""
    repo, measured = a_branch(tmp_path)
    (repo / "app.py").write_text("VALUE = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "the edit the run measured but never committed")
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    at_measured = blobs(repo, measured, changed)
    at_head = blobs(repo, head, changed)
    assert at_measured != at_head, "the premise: the commit and the tip disagree about app.py"

    honest = sources.RunRows("r1", measured, True, ("tests/test_app.py",), (), dict(at_head))
    stale = sources.RunRows("r2", measured, True, ("tests/test_app.py",), (), dict(at_measured))

    assert join.measured_paths(honest, at_head, at_measured, changed) == frozenset({"app.py"}), (
        "the worktree held exactly the content the tip holds, so the run did measure it"
    )
    assert join.measured_paths(stale, at_head, at_measured, changed) == frozenset(), (
        "a recorded overlay that differs from the tip is a different file, however equal the sha"
    )


def test_a_dirty_run_that_recorded_no_content_proves_nothing(tmp_path: Path) -> None:
    """A row from before the blob set existed is `unknown`, never a guess -- both ways."""
    repo, measured = a_branch(tmp_path)
    head = _git(repo, "rev-parse", "HEAD")
    changed = ("app.py",)
    at_measured = blobs(repo, measured, changed)
    at_head = blobs(repo, head, changed)
    legacy = sources.RunRows("r1", measured, True, ("tests/test_app.py",), (), None)

    assert join.measured_paths(legacy, at_head, at_measured, changed) == frozenset(), (
        "any changed path might be the one it had edited, so it proves none of them"
    )
    clean = sources.RunRows("r2", measured, False, ("tests/test_app.py",), (), None)
    assert join.measured_paths(clean, at_head, at_measured, changed) == frozenset({"app.py"}), (
        "a clean row needs no overlay: blobs at its sha are what it measured"
    )


def test_the_newest_matching_run_decides_a_tests_outcome() -> None:
    """Two runs at one sha: the later one's row wins, as the lake's own rule says."""
    row = sources.TestRow
    newest = sources.RunRows("r2", "bbbb", False, (), (row("t::a", "t.py", "passed"),))
    oldest = sources.RunRows("r1", "bbbb", False, (), (row("t::a", "t.py", "failed"),))

    kept = join.newest_rows((newest, oldest), ("r1", "r2"))

    assert [one.outcome for one in kept] == ["passed"]
    assert join.newest_rows((newest, oldest), ("zzz",)) == (), "a run nobody admits is no row"
