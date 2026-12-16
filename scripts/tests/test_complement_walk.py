"""The complement walk reads what git tracks inside an ignored dir, and never a deleted file.

Two pass-4 gaps in `suppression_ratchet.out_of_scope_type_ignores`: a nested `_UNREAD_DIRS` part
(`backend/build/x.py`) was skipped unconditionally, so `git add -f` of a file carrying a live
`# type: ignore[...]` stayed green; and a tracked file deleted from disk but not yet `git rm`'d
raised `FileNotFoundError` from `read_text`, a false red. Git's own file list decides: a path in
`git ls-files --cached` is read wherever it sits; a path that is gone is skipped, not read.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the shared walker, not a package

import suppression_ratchet  # pyrefly: ignore[missing-import]

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # `harness.core.proc`, the one runner

from harness.core import proc  # pyrefly: ignore[missing-import] - after ROOT

LIVE_IGNORE = "value = 1  # type: ignore[arg-type]\n"


def _git(repo: Path, *args: str) -> None:
    """One git command through the repo's runner: a raw `subprocess` here reds its own gate."""
    done = proc.run(["git", *args], cwd=repo)
    assert done.code == 0, done.stderr


def _repo(tmp_path: Path) -> Path:
    """A real git repo: the walk takes git's file list only at a repo top."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    return repo


def test_a_forced_added_file_in_a_nested_ignored_dir_is_counted(tmp_path: Path) -> None:
    """`git add -f backend/build/x.py` commits a file in an ignored dir; no skip may hide it."""
    repo = _repo(tmp_path)
    (repo / ".gitignore").write_text("build/\n", encoding="utf-8")
    forced = repo / "backend" / "build" / "x.py"
    forced.parent.mkdir(parents=True)
    forced.write_text(LIVE_IGNORE, encoding="utf-8")
    assert suppression_ratchet.out_of_scope_type_ignores(repo) == {}, (
        "an untracked file in an ignored dir is out of scope by the repository's own ignore list"
    )
    _git(repo, "add", "-f", "backend/build/x.py")
    seen = suppression_ratchet.out_of_scope_type_ignores(repo)
    assert seen == {"backend": 1}, (
        "a forced-added file with a live `# type: ignore[...]` in a nested `_UNREAD_DIRS` part "
        f"(`build`) was still skipped while it sits in a commit: {seen}"
    )


def test_a_tracked_file_deleted_from_disk_is_skipped_not_a_traceback(tmp_path: Path) -> None:
    """`rm backend/gone.pyi` without `git rm` lists the path and cannot read it; count the rest."""
    repo = _repo(tmp_path)
    live = repo / "backend" / "live.py"
    gone = repo / "backend" / "gone.pyi"
    live.parent.mkdir(parents=True)
    live.write_text(LIVE_IGNORE, encoding="utf-8")
    gone.write_text(LIVE_IGNORE, encoding="utf-8")
    _git(repo, "add", "backend/live.py", "backend/gone.pyi")
    gone.unlink()
    seen = suppression_ratchet.out_of_scope_type_ignores(repo)
    assert seen == {"backend": 1}, (
        "a tracked file deleted from the working tree (not `git rm`'d) raised FileNotFoundError "
        f"from read_text instead of an honest skip, and a `.pyi` is still counted: {seen}"
    )
