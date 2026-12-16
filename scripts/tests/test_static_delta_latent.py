"""The two numbers on the page: `new` fails, `pre-existing` is stated and never fatal.

A scoped static run cannot see a latent error, so its green means "the files you touched are green".
`Cannot find module 'parameter_inputs'` sat in `scripts/parameter_inputs_pages.py:45` for four hours
and
through a land (16 Dec) while every lane that ran a linter read its own scope as the tree. The
reviewer of that incident had to diff a full tree by hand to learn the number this file pins:
**how many failures we looked at and did not cause.**

Split from `scripts/tests/test_static_delta.py`, which sits exactly on its size budget (249 lines).
That file asks whether each *parser* reads the output its tool prints; this one asks what the
*page* says once the parsing is done, driving `main()` with a fake check and a fake checkout so no
tool and no git run.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import static_delta  # noqa: E402  # pyrefly: ignore[missing-import]


def _attribute(monkeypatch: pytest.MonkeyPatch, current: set[str], base: set[str]) -> None:
    """Drive `main --base` with a fake check and a fake checkout: no tool and no git run.

    The tail is the product here, so the two sides must be the tree's two *different* sets. The
    current probe is handed `ROOT` and the base probe a temp dir, and that is the only thing that
    separates them, so the fixture keys on it.
    """

    def check(cwd: Path, _base_ref: str | None) -> tuple[set[str], int | None]:
        return (set(base) if cwd != static_delta.ROOT else set(current)), 1

    def fake_git(*_args: object, **_kwargs: object) -> object:
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(static_delta, "CHECKS", {"fake": ("fake tool", check)})
    monkeypatch.setattr(static_delta.subprocess, "run", fake_git)


def test_the_page_states_the_preexisting_number_and_fails_only_on_new(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The incident's number, printed: `new: 0` beside `pre-existing: 2` is not the same green.

    A scoped run on a branch that touched none of these files printed `0 failing`. The reviewer of
    `Cannot find module 'parameter_inputs'` had to diff the whole tree by hand to learn how many
    errors
    nobody had looked at; this gate is green here and says that number out loud.
    """
    both = {"a.py|E501", "b.py|E501"}
    _attribute(monkeypatch, current=both, base=both)
    assert static_delta.main(["--base", "origin/main"]) == 0
    out = capsys.readouterr().out
    assert "new: 0 " in out, out
    assert "pre-existing: 2 " in out, out


def test_one_new_failure_moves_new_and_leaves_preexisting_alone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The parameter: add one error to the working tree only, and exactly one number moves.

    A pair of numbers that cannot move independently is one number wearing two labels, and the
    whole point of printing both is that `pre-existing` stays put while `new` refuses the tree.
    """
    both = {"a.py|E501", "b.py|E501"}
    _attribute(monkeypatch, current=both | {"c.py|E501"}, base=both)
    assert static_delta.main(["--base", "origin/main"]) == 1
    out = capsys.readouterr().out
    assert "new: 1 " in out, out
    assert "pre-existing: 2 " in out, out
    assert "c.py|E501" in out  # named, not just counted


def test_without_a_base_the_page_says_both_numbers_are_unmeasured(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No base is not a clean tree: `new` and `pre-existing` must not read as answers."""
    monkeypatch.setattr(
        static_delta, "CHECKS", {"fake": ("fake tool", lambda _cwd, _base: ({"a.py|E501"}, 1))}
    )
    assert static_delta.main([]) == 0
    out = capsys.readouterr().out
    assert "new: " not in out, out
    assert "pre-existing: " not in out, out
    assert "unmeasured" in out, out
