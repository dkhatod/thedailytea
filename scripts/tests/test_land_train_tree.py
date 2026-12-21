"""The train tree is provisioned like every other worktree: `git coworktree add` first, a plain
`git worktree add --detach` plus the `.worktreeinclude` entries when the wrapper is absent, and a
tree still missing one is refused before any merge.

The measured failure this guards (land-train-69 worklog, `## Train validation`): `land_train.py`
opened the tree with plain `git worktree add`, so `frontend/node_modules` and `harness-local/`
were absent - a frontend lane's per-branch `verify_changed` picked `make tests-fe` and died
`ERR_MODULE_NOT_FOUND`, and a clean 2-lane train's tip `land-suite` ran 6 red in
`test_check_search_truth.py`. The runner is injected and records argv; no test runs the real
suite, a real train, or touches a database.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


def _provisioned_repo(tmp_path: Path) -> Path:
    """`lt._repo` plus a tracked `.worktreeinclude` and the ignored entries it names."""
    root = lt._repo(tmp_path)
    (root / ".gitignore").write_text(".cache/\nharness-local/\n.env\n", encoding="utf-8")
    (root / ".worktreeinclude").write_text("harness-local/corpus\n.env\n", encoding="utf-8")
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", "the include list")
    lt._git(root, "push", "-q", "origin", f"{lt.TRUNK}:refs/heads/{lt.TRUNK}")
    (root / "harness-local/corpus").mkdir(parents=True)
    (root / "harness-local/corpus/fact.txt").write_text("fact\n", encoding="utf-8")
    (root / ".env").write_text("SECRET=not-a-real-one\n", encoding="utf-8")
    return root


def _recording(calls: list[tuple[str, ...]]) -> Any:
    """A Runner that records every argv the train issues, then really runs it."""
    return _rewritten(calls, lambda words: words)


def _rewritten(calls: list[tuple[str, ...]], rewrite: Any) -> Any:
    def runner(argv: Any, **kwargs: Any) -> Ran:
        words = tuple(argv)
        calls.append(words)
        return proc.run(rewrite(words), **kwargs)

    return runner


def _wrapper_stand_in(calls: list[tuple[str, ...]]) -> Any:
    """Records argv and stands in for `git coworktree add` with `git worktree add` (no copy)."""

    def rewrite(words: tuple[str, ...]) -> tuple[str, ...]:
        if len(words) > 1 and words[1] == "coworktree":
            return ("git", "worktree", *words[2:])
        return words

    return _rewritten(calls, rewrite)


def _only_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """A host without the wrapper: `git-coworktree` is not on PATH."""
    real_which = shutil.which
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: None if name == "git-coworktree" else real_which(name),
    )


def test_the_train_asks_coworktree_first_and_records_the_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _provisioned_repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    real_which = shutil.which
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: "/fake/git-coworktree" if name == "git-coworktree" else real_which(name),
    )
    calls: list[tuple[str, ...]] = []
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a"], rec, tmp_path, run_proc=_wrapper_stand_in(calls)) == 0, (
        capsys.readouterr().out
    )
    adds = [argv for argv in calls if "add" in argv and "--detach" in argv]
    assert adds and adds[0][:2] == ("git", "coworktree"), (
        f"the train must open its tree with coworktree when the wrapper exists: {adds}"
    )
    assert not [argv for argv in calls if argv[:3] == ("git", "worktree", "add")], (
        "plain `git worktree add` is never the first choice while the wrapper is installed"
    )
    tree = rec.tree
    assert tree is not None
    assert (tree / ".env").read_text() == "SECRET=not-a-real-one\n"
    assert (tree / "harness-local/corpus/fact.txt").read_text() == "fact\n"


def test_the_fallback_without_the_wrapper_copies_the_worktreeinclude_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _provisioned_repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    _only_fallback(monkeypatch)
    calls: list[tuple[str, ...]] = []
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a"], rec, tmp_path, run_proc=_recording(calls)) == 0, (
        capsys.readouterr().out
    )
    assert [argv for argv in calls if argv[:3] == ("git", "worktree", "add")], (
        "the fallback is plain `git worktree add --detach`"
    )
    assert not [argv for argv in calls if "coworktree" in argv]
    tree = rec.tree
    assert tree is not None
    assert (tree / ".env").read_text() == "SECRET=not-a-real-one\n", (
        "a tree without .worktreeinclude entries is not a train tree"
    )
    assert (tree / "harness-local/corpus/fact.txt").read_text() == "fact\n"


def test_a_tree_still_missing_an_include_entry_is_refused_before_a_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import worktree_provision  # pyrefly: ignore[missing-import]

    root = _provisioned_repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    _only_fallback(monkeypatch)
    monkeypatch.setattr(worktree_provision, "copy_entries", lambda tree, source: ())
    calls: list[tuple[str, ...]] = []
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a"], rec, tmp_path, run_proc=_recording(calls)) == 2
    out = capsys.readouterr().out
    assert "could not open the train worktree" in out
    assert ".worktreeinclude" in out and "harness-local/corpus" in out
    assert not [argv for argv in calls if "merge" in argv], "a half tree never gets a merge"
    assert rec.suite_calls == 0 and rec.tree is None
    assert lt._remote(root) == floor, "nothing is pushed when the tree cannot be provisioned"


def test_the_include_entries_round_trip_and_skip_lines_that_name_nothing(
    tmp_path: Path,
) -> None:
    import worktree_provision  # pyrefly: ignore[missing-import]

    source = tmp_path / "source"
    (source / "harness-local/corpus").mkdir(parents=True)
    (source / "harness-local/corpus/fact.txt").write_text("fact\n", encoding="utf-8")
    (source / ".env").write_text("X=1\n", encoding="utf-8")
    (source / ".worktreeinclude").write_text(
        "# comment\n\n.env\n!never\nharness-local/corpus\nabsent/\n", encoding="utf-8"
    )
    tree = tmp_path / "tree"
    tree.mkdir()
    assert worktree_provision.entries(source) == (".env", "harness-local/corpus")
    assert worktree_provision.missing(tree, source) == (".env", "harness-local/corpus")
    assert worktree_provision.copy_entries(tree, source) == (".env", "harness-local/corpus")
    assert worktree_provision.missing(tree, source) == ()
    assert (tree / "harness-local/corpus/fact.txt").read_text() == "fact\n"


def test_verify_commit_prepares_its_tree_with_the_same_provisioner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import verify_commit  # pyrefly: ignore[missing-import]

    repo = tmp_path / "repo"
    repo.mkdir()
    lt._git(repo, "init", "-q")
    (repo / ".gitignore").write_text(".env\nharness-local/\n", encoding="utf-8")
    (repo / ".worktreeinclude").write_text(".env\nharness-local/corpus\n", encoding="utf-8")
    (repo / "a.py").write_text("one\n", encoding="utf-8")
    lt._git(repo, "add", "-A")
    lt._git(repo, "commit", "-qm", "first")
    (repo / ".env").write_text("X=1\n", encoding="utf-8")
    (repo / "harness-local/corpus").mkdir(parents=True)
    (repo / "harness-local/corpus/fact.txt").write_text("fact\n", encoding="utf-8")
    sha = lt._git(repo, "rev-parse", "HEAD").strip()
    _only_fallback(monkeypatch)
    made = verify_commit.prepare_tree(sha, run=proc.run, root=repo)
    try:
        assert (made.path / ".env").read_text() == "X=1\n"
        assert (made.path / "harness-local/corpus/fact.txt").read_text() == "fact\n"
    finally:
        verify_commit.drop_tree(made, root=repo)
