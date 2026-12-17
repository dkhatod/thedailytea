"""The gate that stops a tooling page teaching a verb the tree does not have.

Each case is one way the gate could be wrong instead of strict: prose read as an instruction,
a stale prompt blocking a land, a `.PHONY`-only target called missing, or a renamed verb reported
without the word the reader actually needs. The last cases are the six false negatives a blind
review forged against the first version: a fenced command with no backtick, the `$(make x)`
substitution, an admission two lines above its claim, a removed *column* excusing a command, a
struck span that crossed a line, and a ratchet that re-implemented the predicate instead of
calling it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import vocab  # noqa: E402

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
    assert "1 claim(s) in 1 file(s) (1 page · 0 python)" in out, out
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


def test_the_repository_itself_has_no_dead_verb_in_an_enforced_page(capsys) -> None:
    """The ratchet: the pages a lane reads on every pre-flight name only verbs that exist.

    It calls the entry point, not a copy of the predicate: a gate that re-implements itself in its
    own test cannot see a change to the reds it prints or to the code it exits with.
    """
    code = vocab.main(["--root", str(vocab.ROOT)])
    out = capsys.readouterr().out
    assert "RED" not in out, out
    assert code == 0, out


def test_every_page_in_the_repository_root_is_read_by_the_sweep() -> None:
    """A page the sweep never opens is a phantom nobody can see, and the root is where doors live.

    Measured before this test: the sweep read `docs/**`, `briefs/**`, `README.md` and the
    `AGENTS.md` files, so `CONTRIBUTING.md` (`make pr-stack`) and `STATE.md` (`make ops`) were
    cited in the repository root and never compared with the Makefile. Both happened to resolve,
    which is why the hole was silent -- a renamed target on either page would have taught a verb
    that does not exist, on the page a newcomer's first minute lands on, with the gate green.

    The root is the rule, not a list of files: a list would miss the *next* door, and a door added
    outside the sweep is the one class of miss this gate exists to stop. Component READMEs and
    vendored skills are not doors -- they are reached by already knowing what you are doing -- so
    they are not required here, and `vocab.RECORDS` names the surfaces that are history.
    """
    listed = proc.run(["git", "ls-files", "*.md"], cwd=vocab.ROOT)
    doors = {
        name for name in listed.stdout.split() if "/" not in name and not vocab.is_record(name)
    }
    assert doors, "no markdown in the repository root: the git call, not the tree, is wrong"
    unread = sorted(doors - set(vocab._pages(vocab.ROOT)))
    assert not unread, (
        f"root page(s) the sweep never opens: {unread} -- add the glob in `vocab._PAGE_GLOBS`, "
        "never a target to an exemption list"
    )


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


def test_a_fenced_command_is_a_claim_even_without_backticks(tmp_path: Path, capsys) -> None:
    """The copyable form is a bare line in a fence, and it was invisible.

    A lane pastes the fence, not the backticked prose beside it. `make board --fast` inside the
    shell block is the strongest instruction a page carries, so a gate that only reads backticks
    watches the wrong sentence.
    """
    root = _root(tmp_path, **{"docs__harness__A.md": "```sh\nmake board --fast\n```\n"})
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "RED docs/harness/A.md:2 `make board`" in out, out


def test_a_commented_line_inside_a_fence_is_not_a_command(tmp_path: Path, capsys) -> None:
    """`# make board` is a note about a command nobody runs; a claim is a command."""
    root = _root(tmp_path, **{"docs__harness__A.md": "```sh\n# make board (planned)\n```\n"})
    assert vocab.main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "0 claim(s)" in out, out


def test_the_substitution_form_is_a_claim(tmp_path: Path, capsys) -> None:
    """`$(make board)` runs the target and inlines the answer: the verb is taught either way."""
    root = _root(tmp_path, **{"docs__harness__A.md": "the count is `$(make board)` today\n"})
    assert vocab.main(["--root", str(root)]) == 1
    assert "`make board`" in capsys.readouterr().out


def test_an_admission_two_lines_above_in_the_same_paragraph_admits(tmp_path: Path, capsys) -> None:
    """Markdown wraps a thought, so the window for "planned" is the paragraph, not one line."""
    page = (
        "## The board\n"
        "`make board` should print unlanded age,\n"
        "the age of every open patch,\n"
        "and it is planned and not built.\n"
    )
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 0
    assert "1 planned (admitted absent)" in capsys.readouterr().out


def test_an_admission_in_another_paragraph_does_not_excuse_a_command(
    tmp_path: Path, capsys
) -> None:
    """The boundary, pinned so it is a decision and not an accident: a plan is one paragraph."""
    page = "The board is planned and not built.\n\n`make board` should print unlanded age.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 1
    assert "`make board`" in capsys.readouterr().out


def test_a_removed_column_does_not_excuse_a_command_to_run_it(tmp_path: Path, capsys) -> None:
    """A removed *column* is not an admission that a target is gone: the sentence decides.

    `removed` about a *column* is not an admission that the target does not exist, and the sentence
    that gives the command ("run") is the one that turns a plan back into an instruction.
    """
    page = "The `board` column was removed in the rewrite.\nRun `make board` now.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "`make board`" in out and "0 planned" in out, out


def test_a_struck_span_cannot_cross_a_line(tmp_path: Path, capsys) -> None:
    """Two stray tildes in separate paragraphs used to swallow every claim between them."""
    page = "Marks look like ~~\n\nrun `make board` now\n\n~~ and again.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "RED docs/harness/A.md:3 `make board`" in out, out


def test_the_corrected_pages_name_the_command_that_does_the_job() -> None:
    """Three pages were renamed onto real verbs that do another job. Semantics is a reviewer's call.

    The gate proves a verb exists and cannot prove it does what the sentence says, so the commands
    the three corrections name are pinned here, and against the Makefile where a pin can be
    mechanical.
    """
    makefile = (vocab.ROOT / "Makefile").read_text(encoding="utf-8")
    opens = re.search(r"^lane-start:\n((?:\t.*\n)+)", makefile, re.M)
    assert opens is not None, "the lane-start recipe moved; this pin reads it"
    assert "CLAIM" not in opens.group(1), (
        "lane-start reads LANE only: it opens the log and records no claim, so a page that shows "
        "`make lane-start LANE=x CLAIM=y` teaches an argument the target ignores"
    )

    ritual = (vocab.ROOT / "docs" / "harness" / "LANE-RITUAL.md").read_text(encoding="utf-8")
    shown = [line for line in ritual.splitlines() if line.strip().startswith("make lane-start")]
    assert shown, "the ritual page must still show the open command"
    assert all("CLAIM=" not in line for line in shown), shown
    assert 'make lanes CLAIM="a b c" LANE=cover-register' in ritual, "the claim is its own command"

    incremental = (vocab.ROOT / "docs" / "harness" / "INCREMENTAL.md").read_text(encoding="utf-8")
    assert "make land-gate" not in incremental, (
        "land-gate re-runs the gate at a merge sha and selects no test; the cache page describes a "
        "gate that runs tests"
    )
    assert "make verify-fast" in incremental, "the gate that runs tests today"

    flakes = (vocab.ROOT / "docs" / "harness" / "FLAKES.md").read_text(encoding="utf-8")
    assert "in `make land-gate`" not in flakes, "no gate runs a flake lint; land-gate runs no lint"
    assert "`make flake-test`" in flakes and "`make flake-quarantine`" in flakes

    placement = (vocab.ROOT / "docs" / "harness" / "PLACEMENT.md").read_text(encoding="utf-8")
    assert "make land-gate`/`make impact` (planned)" not in placement, (
        "land-gate exists (scripts/land_gate.py), so a page calling it planned is the same lie in "
        "reverse; `impact` is the one that is planned"
    )
    assert "`make land-gate`" in placement, "it is the REPO tier's merge-sha gate"


# --- The python surface: a docstring is instruction to the next agent too -------------------
# The three shapes below are the whole rule, and the third was the one that cost a lane a turn:
# `scripts/impact.py` promised `make impact` in its docstring for weeks before any recipe ran it,
# and the page-shaped scan (backticks) never saw it because a docstring writes a command bare.


def test_a_docstring_promising_a_target_the_tree_lacks_is_a_red(tmp_path: Path, capsys) -> None:
    """The phantom this class exists for: the file says run it, and `make` says no rule."""
    module = (
        '"""The inverse question.\n'
        "\n"
        "uv run python scripts/x.py <path>   # or: make nowhere FILE=<path>\n"
        '"""\n'
    )
    root = _root(tmp_path, **{"scripts__x.py": module})
    assert vocab.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "RED scripts/x.py:3 `make nowhere`" in out, out


def test_a_docstring_or_comment_naming_a_real_target_is_green(tmp_path: Path, capsys) -> None:
    """The positive control: the same shapes, resolving. A scanner that finds nothing passes."""
    module = (
        '"""The gate.\n\n    make selftest          # the head of the line\n"""\n'
        "\n"
        "# or: make alpha FILE=<path>\n"
        "VALUE = 1\n"
    )
    root = _root(tmp_path, **{"scripts__x.py": module})
    assert vocab.main(["--root", str(root)]) == 0
    assert "2 claim(s)" in capsys.readouterr().out


def test_english_in_a_docstring_is_not_a_claim(tmp_path: Path, capsys) -> None:
    """`make an exit 2 honest` is a sentence and `make who` is English: neither starts a command.

    The first unfiltered census counted 133 of these, which is why the shape (a line's head, or an
    argument after the target) decides and no word list does.
    """
    module = (
        '"""Counts that make an exit 2 honest, and a section on make who owns a fact.\n'
        "\n"
        "    make it not a promise, and make the page valid.\n"
        '"""\n'
    )
    root = _root(tmp_path, **{"scripts__x.py": module})
    assert vocab.main(["--root", str(root)]) == 0
    assert "0 claim(s)" in capsys.readouterr().out


def test_a_backticked_name_in_a_docstring_is_prose_not_a_command(tmp_path: Path, capsys) -> None:
    """A docstring quotes a verb to discuss it; a page quotes it to hand it over."""
    module = '"""The gate reads `make nowhere` and reports it, which is its subject."""\n'
    root = _root(tmp_path, **{"scripts__x.py": module})
    assert vocab.main(["--root", str(root)]) == 0
    assert "0 claim(s)" in capsys.readouterr().out


def test_a_stale_module_does_not_crash_the_scan(tmp_path: Path, capsys) -> None:
    """A file that will not parse still has comments worth reading: report it, do not die."""
    root = _root(
        tmp_path, **{"scripts__x.py": "def broken(:\n    # or: make nowhere FILE=<path>\n"}
    )
    assert vocab.main(["--root", str(root)]) == 1
    assert "RED scripts/x.py:2 `make nowhere`" in capsys.readouterr().out


def test_a_page_that_names_a_target_as_absent_in_the_same_sentence_is_exempt(
    tmp_path: Path, capsys
) -> None:
    """ "There is deliberately no `make board` alias" is the honest way to name a phantom."""
    page = "There is deliberately no `make board` alias, because it collapses two answers.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 0
    assert "1 planned (admitted absent)" in capsys.readouterr().out


def test_a_page_that_names_a_target_as_never_built_in_the_same_paragraph_is_exempt(
    tmp_path: Path, capsys
) -> None:
    """The `harness/README.md` shape: explaining a phantom is how the reader learns the rule."""
    page = "`make board` proves why the layer runs first: it names a target that never existed.\n"
    root = _root(tmp_path, **{"docs__harness__A.md": page})
    assert vocab.main(["--root", str(root)]) == 0
    assert "1 planned (admitted absent)" in capsys.readouterr().out


def test_the_agent_facing_readmes_and_docstrings_are_both_scanned() -> None:
    """The live tree: the surface is not hypothetical, and both halves reach an agent.

    68 pages and 26 python files carry a claim today. On `HEAD` before this lane the python half
    was 0 files, so `scripts/impact.py` promised `make impact` with nothing to contradict it.
    """
    read = set(vocab._pages(vocab.ROOT)) | set(vocab._python_pages(vocab.ROOT))
    for page in ("harness/README.md", "backend/AGENTS.md", "frontend/AGENTS.md", "AGENTS.md"):
        assert page in read, f"{page} routes an agent's work and is not read"
    _, found = vocab.read(vocab.ROOT)
    python = {claim.page for claim in found if claim.page.endswith(".py")}
    assert "scripts/impact.py" in python, "the docstring half must reach the file that lied"
    assert len(python) >= 20, f"the python surface shrank to {len(python)} files"


def test_a_target_the_gate_calls_defined_is_one_make_resolves() -> None:
    """`defined()` and `make -n` must agree, or the gate proves a name and not a command.

    Both directions cost a lane a turn: a name with no rule (the phantom) and a rule make cannot
    expand. `make -n` prints the recipe without running it, so the expansion is the fact under test.
    """
    makefile = (vocab.ROOT / "Makefile").read_text(encoding="utf-8")
    real = vocab.defined(makefile)
    for target in ("impact", "impact-base", "vocabulary", "selftest"):
        assert target in real, f"`make {target}` is named by a docstring or a page and not defined"
        dry = proc.run(
            ["make", "-n", target, "FILE=harness/bin/tdt_test_visibility/impact_numbers.py"],
            cwd=vocab.ROOT,
        )
        assert dry.code == 0 and "No rule to make target" not in dry.stderr, (
            f"`make -n {target}` does not resolve: {dry.stderr.strip()}"
        )


def test_a_page_does_not_call_a_built_target_planned() -> None:
    """The same lie in reverse, and it is the one the gate cannot see.

    `vocab` compares a claim against the Makefile in one direction only: a target a page names
    must exist. A page that calls a *built* target planned is the other direction, and it costs the
    same turn -- the reader skips the command that works. Measured while wiring `make impact`: the
    word `(planned)` stood beside it in `docs/harness/PLACEMENT.md` for as long as the target had
    existed, so drift is not hypothetical. Pinned here because a paragraph-wide absence word
    (`retired`, `no longer`) is ordinary prose, and a gate over that window was 78 false reds.
    """
    placement = (vocab.ROOT / "docs" / "harness" / "PLACEMENT.md").read_text(encoding="utf-8")
    real = vocab.defined((vocab.ROOT / "Makefile").read_text(encoding="utf-8"))
    assert "impact" in real and "impact-base" in real
    assert "`make impact` (planned)" not in placement, (
        "impact is built and has a recipe: a page calling it planned sends the reader past it"
    )
