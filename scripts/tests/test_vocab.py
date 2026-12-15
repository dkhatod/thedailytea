"""The gate that stops a tooling page teaching a verb the tree does not have.

Each case is one way the gate could be wrong instead of strict: prose read as an instruction,
a stale prompt blocking a land, a `.PHONY`-only target called missing, or a renamed verb reported
without the word the reader actually needs.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from scripts import vocab

MAKEFILE = """\
.PHONY: alpha selftest

alpha:
\t@echo alpha

selftest:
\t@echo selftest

test-visible:
\t@echo visible

NAME := not-a-target
"""


def _root(tmp_path: Path, **pages: str) -> Path:
    root = tmp_path / "repo"
    (root / "docs" / "harness").mkdir(parents=True)
    (root / "briefs").mkdir()
    (root / "Makefile").write_text(MAKEFILE, encoding="utf-8")
    for name, text in pages.items():
        path = root / name.replace("__", "/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def test_prose_is_not_an_instruction_and_a_backticked_verb_is(tmp_path: Path, capsys) -> None:
    """`make the page valid` is English; `` `make alpha` `` is a claim. Backticks decide it."""
    root = _root(tmp_path, **{"docs__harness__A.md": "Make the page valid, then `make alpha`.\n"})
    assert vocab.main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "1 claim(s) in 1 page(s)" in out, out
    assert "RED" not in out


def test_a_dead_verb_in_a_tooling_page_is_a_red_and_names_the_nearest_real_one(
    tmp_path: Path, capsys
) -> None:
    """The page says `make test`; the tree has `test-visible`. The reader needs that word."""
    root = _root(tmp_path, **{"docs__harness__A.md": "Run `make test` before landing.\n"})
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "RED docs/harness/A.md:1 `make test`" in out, out
    assert "`make test-visible`" in out, (
        "a red without the nearest real verb is a search, not a fix"
    )


def test_a_stale_brief_is_counted_and_never_blocks(tmp_path: Path, capsys) -> None:
    """A prompt for a finished lane is history: print it, do not refuse the next land."""
    root = _root(tmp_path, **{"briefs__old.md": "then `make board` and `make unknown-thing`\n"})
    assert vocab.main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "0 red(s)" in out and "2 report-only" in out, out


def test_the_tracked_standard_is_enforced_and_an_untracked_brief_is_not(
    tmp_path: Path, capsys
) -> None:
    """What a lane reads now is `docs/harness/`; the lane briefs are untracked history.

    The split is `AGENTS.md`'s own: the standard is tracked and routed, its old harness-local
    paths are pointers. A gate that enforced an untracked copy could be satisfied by editing a
    file no clone has.
    """
    root = _root(
        tmp_path,
        **{
            "docs__harness__HEAD.md": "`make board`\n",
            "briefs__lane-xyz.md": "`make board`\n",
        },
    )
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "docs/harness/HEAD.md" in out and "lane-xyz" not in out, out


def test_a_phony_only_target_exists_and_an_assignment_does_not(tmp_path: Path, capsys) -> None:
    """`.PHONY: alpha selftest` names real verbs; `NAME := x` is a variable, not a target."""
    root = _root(
        tmp_path,
        **{"docs__harness__A.md": "`make alpha` `make selftest` `make NAME`\n"},
    )
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "`make NAME`" in out and "`make alpha`" not in out, out


def test_an_unreadable_side_is_two_not_zero(tmp_path: Path) -> None:
    """No Makefile is NOT MEASURED, never a green: a gate that cannot read both sides says so."""
    root = tmp_path / "empty"
    root.mkdir()
    with pytest.raises(SystemExit) as caught:
        vocab.main(["--root", str(root)])
    assert caught.value.code == 2


def test_the_repository_itself_has_no_dead_verb_in_an_enforced_page() -> None:
    """The ratchet: the pages a lane reads on every pre-flight name only verbs that exist."""
    real, found = vocab.read(vocab.ROOT)
    reds = [
        c
        for c in found
        if c.target not in real and not c.planned and vocab.classify(c.page) == "enforced"
    ]
    assert not reds, "\n".join(f"{c.page}:{c.line} `make {c.target}`" for c in reds)


def test_a_planned_target_is_counted_and_never_red(tmp_path: Path, capsys) -> None:
    """A page may name a verb that does not exist if it admits that in the same breath.

    Without this the honest fix would be to delete a planned target from a plan -- which loses the
    plan. Markdown wraps, so the admission may sit on the line above or below the claim.
    """
    page = (
        "## The board\n`make board` (planned, not built) should print unlanded age in one screen.\n"
    )
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "1 planned (admitted absent)" in out, out
    assert "RED" not in out


def test_an_unhedged_dead_verb_next_to_a_planned_one_is_still_red(tmp_path: Path, capsys) -> None:
    """One admitted-absent claim does not excuse its neighbour: the marker is per claim."""
    root = _root(
        tmp_path,
        **{"docs__harness__A.md": "`make board` is planned\n\nRun `make gate` first.\n"},
    )
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "`make gate`" in out and "`make board`" not in out, out


def test_a_struck_verb_is_a_removal_and_not_an_instruction(tmp_path: Path, capsys) -> None:
    """`~~`make who`~~ was retired` asserts a removal. Reading it as a claim is a false red.

    The law page carries struck names by design (a rule keeps its heading so citations resolve), and
    the first ratchet run redded the law page for every verb it had already retired.
    """
    page = "`make board` should print; `~~`make value`~~` is not an instruction.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    vocabulary = vocab.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert "`make value`" not in out, out
    assert vocabulary == 1 and "`make board`" in out, "the live one is still a red"


def test_json_names_the_page_the_line_and_the_nearest(tmp_path: Path, capsys) -> None:
    """Another tool reads this: the nearest verb is a list, not a sentence to parse."""
    root = _root(tmp_path, **{"docs__harness__A.md": "`make test`\n"})
    assert vocab.main(["--root", str(root), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["enforced_reds"][0]["target"] == "test"
    assert payload["enforced_reds"][0]["nearest"] == ["test-visible"]
