"""What `--changed` says when the change set it can name is empty.

Three answers, one question, and they point two ways: the working-tree form (`--changed`, default
`HEAD`) with nothing changed, no claim and no `--base` **refuses** (exit 2) because its diff can
never see committed growth, while a change that is out of scope, or a named base whose diff is
empty, is an honest zero -- a vacuous green that says what it measured. Split out of
`test_check_sizes.py`, which sat on its recorded budget; the fixture helpers are its own, as in the
other `test_check_sizes_*` modules.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

CEILING = 700  # backend/tests/*.py in check_sizes.SCOPES: a file with no budget gets this
NO_CLAIM = "no claim was made in this checkout"


def make_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, wired in as the script's root, with no recorded budgets."""
    repo = tmp_path / "repo"
    (repo / "backend" / "tests").mkdir(parents=True)
    (repo / "scripts").mkdir()  # --write records into it, as in the real tree
    git(repo, "init", "-q")
    git(repo, "commit", "--allow-empty", "-qm", "init")  # HEAD exists, so --changed can diff
    monkeypatch.setattr(check_sizes, "ROOT", repo)
    monkeypatch.setattr(check_sizes, "BUDGETS", repo / "scripts" / "size_budgets.json")
    # A fixture has no claim ledger, and this clone's live claims are not the fixture's lane.
    monkeypatch.setattr(check_sizes, "ledger_base", lambda: (None, NO_CLAIM))
    return repo


def git(repo: Path, *args: str) -> None:
    """A fixture's own git call: loud on failure, because a broken fixture measures nothing."""
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),
        cwd=repo,
    )
    assert done.ok, f"git {' '.join(args)} failed: {done.output}"


def commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def write(repo: Path, rel: str, count: int) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"x{index} = {index}\n" for index in range(count)))


def test_changed_with_an_empty_change_set_and_no_base_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Measured hole: a clean tree and no base exited 0 saying "green". A lane read that.

    `--changed` alone only ever sees the working tree, so a lane that had committed its growth
    was told nothing while its commits were never measured, and the exit code it read as its
    verdict was a green about nothing. `make check-sizes-changed` with no BASE is that form.
    The refusal names the remedy; the neighbour test below is the case that must stay green
    (ADR-0194: something changed and none of it is in scope is a complete answer, not a pass
    nobody made).
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/grown.py", CEILING + 1)
    commit(repo, "over budget, committed")

    assert check_sizes.main(["--changed"]) == 2
    out = capsys.readouterr().out

    assert "size: refused" in out, out
    assert "nothing was checked" in out, out
    assert "vacuous" not in out, out
    assert "changed file(s) checked" not in out, out


def test_changed_with_a_named_base_on_a_clean_tree_is_vacuous_not_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A base named on the command line is a change set: its empty diff is a complete zero.

    Measured on a clean checkout at origin/land/final5 (16 Dec): `make quick
    BASE=origin/land/final5` ran `check_sizes --changed origin/land/final5` and came back RED
    with `size: name a base to measure the branch: --base origin/main, or --changed origin/main`
    — a refusal that asked for the base it had just been given. The refusal above exists for the
    working-tree form (`--changed`, default HEAD), whose diff can never see committed growth; a
    caller that named its base has measured every file since it and found none.
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/grown.py", CEILING + 1)
    commit(repo, "over budget, committed")
    git(repo, "branch", "base-ref")  # a named ref at HEAD: nothing has changed since it

    assert check_sizes.main(["--changed", "base-ref"]) == 0
    out = capsys.readouterr().out
    assert "size: green (vacuous: nothing changed, so nothing was checked)" in out, out
    assert "refused" not in out, out

    # The working-tree form is unchanged, spelled bare or by name: it cannot see the committed
    # growth above, so it still refuses rather than print a green it did not earn.
    assert check_sizes.main(["--changed"]) == 2
    assert "size: refused" in capsys.readouterr().out
    assert check_sizes.main(["--changed", "HEAD"]) == 2
    assert "size: refused" in capsys.readouterr().out


def test_head_aliases_are_the_working_tree_form_not_a_named_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A literal `== "HEAD"` guard was bypassed by git's own other spellings of HEAD.

    Measured at 7f4e16a67 on a clean tree: `--changed @`, `HEAD~0`, `HEAD^0`, `@~0` and `@{0}` all
    printed `green (vacuous: nothing changed, so nothing was checked)` and exited 0, although they
    diff the tree against HEAD itself and can never see committed growth. They refuse like `HEAD`;
    a named ref at HEAD is still a named base and stays a vacuous green.
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "backend/tests/grown.py", CEILING + 1)
    commit(repo, "over budget, committed")

    for alias in ("@", "HEAD~0", "HEAD^0", "@~0", "@{0}"):
        assert check_sizes.main(["--changed", alias]) == 2, alias
        out = capsys.readouterr().out
        assert "size: refused" in out, (alias, out)
        assert "vacuous" not in out, (alias, out)


def test_changed_with_nothing_in_scope_is_green_and_says_vacuous(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Something changed and none of it is in scope: a complete answer, so still exit 0.

    ADR-0194 ruled this must not block: docs and config are the most frequent change class in
    this repository, and a gate that calls them unmeasurable is one every doc author routes
    around. It is the neighbour the refusal above must not swallow.
    """
    repo = make_repo(tmp_path, monkeypatch)
    write(repo, "docs/note.md", 2)

    assert check_sizes.main(["--changed"]) == 0
    out = capsys.readouterr().out

    assert "size: green (vacuous: nothing changed, so nothing was checked)" in out
    assert "changed file(s) checked" not in out
