"""What `tree_source` measures, and what it tells a caller it is leaving out.

The defect these cover (14 Dec): `make concepts ARGS=--write` renders the ledger from `HEAD`, so a
lane's new module was invisible to it in a detached worktree; the lane committed the ledger, and the
red arrived only after the commit, from the tree that now had the module. Twice in one night.

The default stays `HEAD` — `test_a_neighbours_staged_file_is_not_this_revisions_ledger` pins that a
neighbour's uncommitted file must not enter a committed ledger — so what lands here is the second
half: a run that measures `HEAD` names the files it could not see.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[2] / "harness" / "bin"))

import env  # pyrefly: ignore[missing-import] - after the path
import gitutil  # pyrefly: ignore[missing-import] - the second caller, below
import tree_source  # pyrefly: ignore[missing-import]
from harness.core import proc  # pyrefly: ignore[missing-import] - after the path


def git(repo: Path, *args: str) -> None:
    """A fixture's own git call: loud on failure, because a broken fixture measures nothing."""
    done = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert done.ok, f"git {' '.join(args)} failed: {done.output}"


def repo(tmp_path: Path, files: dict[str, str]) -> Path:
    """A real repository with `files` committed, and no `WORKING_INDEX` global in the way."""
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "seed")
    return tmp_path


SEED = {".gitignore": "scratch/\n", "backend/app/core/big.py": '"""The seed."""\n'}


def test_an_untracked_module_is_named_and_an_ignored_one_is_not(tmp_path, monkeypatch) -> None:
    """The list is what a render from HEAD leaves out: untracked and not ignored, of a read kind."""
    monkeypatch.setattr(tree_source, "WORKING_INDEX", False)  # `concepts.main` leaves it set
    root = repo(tmp_path, SEED)
    (root / "backend/app/core/new.py").write_text('"""New."""\n', encoding="utf-8")
    (root / "notes.txt").write_text("a note the index never reads\n", encoding="utf-8")
    (root / "scratch").mkdir()
    (root / "scratch/ignored.py").write_text('"""Never committed."""\n', encoding="utf-8")

    assert tree_source.unmeasured(root, (".py",)) == ["backend/app/core/new.py"], (
        "untracked and read; not the ignored one, not the suffix no reader reads"
    )


def test_a_file_added_to_the_index_is_still_not_in_head(tmp_path, monkeypatch) -> None:
    """`git add` moves a file into the index, not into HEAD, so the ledger is still short of it."""
    monkeypatch.setattr(tree_source, "WORKING_INDEX", False)  # `concepts.main` leaves it set
    root = repo(tmp_path, SEED)
    (root / "backend/app/core/new.py").write_text('"""New."""\n', encoding="utf-8")
    git(root, "add", "backend/app/core/new.py")

    assert tree_source.unmeasured(root, (".py",)) == ["backend/app/core/new.py"]


def test_a_working_index_run_leaves_nothing_out(tmp_path, monkeypatch) -> None:
    """A run that measures the index already sees the staged file, so it names nothing."""
    root = repo(tmp_path, SEED)
    (root / "backend/app/core/new.py").write_text('"""New."""\n', encoding="utf-8")
    git(root, "add", "-A")
    monkeypatch.setattr(tree_source, "WORKING_INDEX", True)

    assert tree_source.unmeasured(root, (".py",)) == [], "nothing is left out of an index render"


def test_a_tree_with_no_commit_names_nothing(tmp_path, monkeypatch) -> None:
    """A directory that is not a repository is measured from disk, so nothing is missing."""
    monkeypatch.setattr(tree_source, "WORKING_INDEX", False)  # `concepts.main` leaves it set
    (tmp_path / "loose.py").write_text('"""Loose."""\n', encoding="utf-8")

    assert tree_source.unmeasured(tmp_path, (".py",)) == []


def test_the_gate_scan_and_the_ledger_name_the_same_files(tmp_path, monkeypatch) -> None:
    """One owner for "which files": `tree_source.files` asks `gitutil.files`, it does not re-ask.

    Measured before the fold on this fixture (a staged new module): the pre-public scan said 3
    paths and the ledger 2, and the extra one was exactly the file about to be committed. The
    mode is that difference, so it is an argument on both sides and this pins both.
    """
    monkeypatch.setattr(tree_source, "WORKING_INDEX", False)  # `concepts.main` leaves it set
    root = repo(tmp_path, SEED)
    (root / "backend/app/core/new.py").write_text('"""New."""\n', encoding="utf-8")
    git(root, "add", "backend/app/core/new.py")
    monkeypatch.setattr(env, "ROOT", root)

    assert gitutil.tracked_files() == tree_source.files(root, mode="index"), (
        "the pre-public scan and the ledger answer from one query; 3 vs 2 was the split"
    )
    assert tree_source.files(root) == sorted(SEED), "and HEAD cannot see the staged file"


def test_the_which_files_query_lives_in_one_module() -> None:
    """A second spelling of `ls-files`/`ls-tree` is how the two answers started disagreeing.

    Counted by syntax, not by text: both modules name the commands when explaining the mode, and
    a docstring is not a query. `unmeasured`'s `--others` listing is a different question and
    stays `tree_source`'s.
    """
    text = (Path(__file__).resolve().parents[1] / "tree_source.py").read_text(encoding="utf-8")
    asked = {
        tuple(el.value for el in node.elts if isinstance(el, ast.Constant))
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Tuple) and node.elts
    }
    assert gitutil.QUERIES["index"] not in asked, "the index query is `gitutil.QUERIES['index']`"
    assert "ls-tree" not in {word for argv in asked for word in argv}, (
        "the HEAD query is `gitutil.QUERIES['head']`; tree_source asks `gitutil.files`"
    )
