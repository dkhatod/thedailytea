"""The drift guard over `docs/harness/`: one home per page, and no copy left standing.

The move this tests is a *move*, not a redirect: the standard is canonical in tracked
`docs/harness/`, and the path it came from under `harness-local/agent-workflow/` is **empty**.
The pointer files were the shim - three-line redirects whose only job was to keep a stale
reference resolving - and they are deleted (owner ruling 14 Dec, `docs/harness/MANAGER.md` sec
"Break-first"). So every failure below is one failure in a different dress: something still
believes the page lives in two places.

The guard itself is `scripts/harness_docs.py`; `make harness-docs` runs it and `verify-docs` calls
that target, because the drift arrives with a doc edit, not with a code change.

Nothing here spells an old path as a literal. The guard scans `scripts/`, so a test that wrote the
path out would be indistinguishable from a page that forgot to move - the finding it tests for.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_guard() -> Any:
    """`scripts/harness_docs.py` is a script, not a package module: load it by path."""
    spec = importlib.util.spec_from_file_location(
        "harness_docs_under_test", ROOT / "scripts" / "harness_docs.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # Registered before the body runs: the module resolves its own `Finding` annotation at import.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def guard() -> Any:
    return load_guard()


@pytest.fixture
def tree(tmp_path: Path, guard: Any, monkeypatch: pytest.MonkeyPatch) -> Path:
    """One promoted page in its one home, and an empty private tree: the shape tests then break.

    The promoted set is narrowed to one name on purpose. The real set is 18 pages of law, and a
    test that rebuilt all 18 would answer the same question 18 times while hiding which one broke.
    The private directory is created even though it holds nothing: `check_absence` cannot measure
    a deletion on a tree where the directory itself is absent, and that silence is a separate test.
    """
    monkeypatch.setattr(guard, "PROMOTED", {"HEAD": "briefs"})
    (tmp_path / "docs" / "harness").mkdir(parents=True)
    (tmp_path / guard.PRIVATE).mkdir(parents=True)
    (tmp_path / "docs" / "harness" / "HEAD.md").write_text("# The standard\n\nStay alive.\n")
    return tmp_path


def old_rel(guard: Any) -> str:
    """The path the page came from, built from the guard's own constant."""
    return str(guard.PRIVATE / "briefs" / "HEAD.md")


def short_form() -> str:
    """The form a page actually writes, assembled so this file never spells it out.

    the short form is what the standard, the briefs and the `Makefile` said for a day, and it
    resolved to the private copy until the sweep. A literal here would trip the guard on its own
    test file - the same trap `old_rel` avoids.
    """
    return f"{'briefs'}/{'HEAD'}.md"


def test_a_clean_tree_is_green(guard: Any, tree: Path) -> None:
    """The baseline the other tests are a deviation from: no findings, and the count is stated."""
    findings, summary = guard.check(tree, tracked=[])
    assert findings == [], [str(one) for one in findings]
    assert "1 old paths stay deleted" in summary, summary


def test_a_copy_that_comes_back_at_the_old_path_is_a_finding(guard: Any, tree: Path) -> None:
    """The rule this whole guard exists for: deleting the shim is what makes the copy visible."""
    back = tree / old_rel(guard)
    back.parent.mkdir(parents=True, exist_ok=True)
    back.write_text("# The standard\n\nStay alive, and cap every loop.\n")
    findings, summary = guard.check(tree, tracked=[])
    copied = [one for one in findings if "a copy of HEAD is back" in one.message]
    assert copied, [str(one) for one in findings]
    assert copied[0].path == old_rel(guard), str(copied[0])
    assert "1 old paths stay deleted" in summary, summary


def test_a_missing_canonical_page_is_a_finding_not_an_absence_question(
    guard: Any, tree: Path
) -> None:
    """Deleting the copy is only half a move: a page with one home and no page is not a move."""
    (tree / "docs" / "harness" / "HEAD.md").unlink()
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "canonical page for HEAD is missing" in one.message], [
        str(one) for one in findings
    ]


def test_a_shipping_file_citing_the_long_old_path_is_a_finding_with_its_line(
    guard: Any, tree: Path
) -> None:
    """A tracked page that ships may not hand a reader a path that resolves to nothing."""
    (tree / "docs" / "onboarding.md").write_text(
        f"# Onboarding\n\nThe standard:\n`{old_rel(guard)}`\n"
    )
    findings, _summary = guard.check(tree, tracked=["docs/onboarding.md"])
    stale = [one for one in findings if "live reference" in one.message]
    assert stale, [str(one) for one in findings]
    assert stale[0].path == "docs/onboarding.md" and stale[0].line == 4, str(stale[0])


def test_a_shipping_file_citing_the_short_old_path_is_a_finding_too(guard: Any, tree: Path) -> None:
    """The short form is what pages wrote, so leaving it out would pass the sweep's real target.

    Measured before this check existed: 111 of the 148 stale references in the private tree were
    that short form, and the long-form-only check found none of them.
    """
    (tree / "docs" / "onboarding.md").write_text(f"# Onboarding\n\nRead `{short_form()}` first.\n")
    findings, _summary = guard.check(tree, tracked=["docs/onboarding.md"])
    stale = [one for one in findings if "live reference" in one.message]
    assert stale, [str(one) for one in findings]
    assert stale[0].line == 3, str(stale[0])


def test_the_short_form_is_not_a_finding_for_a_name_that_never_lived_in_briefs(
    guard: Any, tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`briefs/CAPACITY.md` is a lane's commission; the promoted CAPACITY page lived at the root.

    A check that matched it would tell a lane to delete its own brief, which is the false positive
    the per-name subdirectory in `PROMOTED` exists to prevent.
    """
    monkeypatch.setattr(guard, "PROMOTED", {"CAPACITY": ""})
    page = tree / "docs" / "harness" / "CAPACITY.md"
    page.write_text("# Capacity\n\nThe ruling.\n")
    (tree / "docs" / "onboarding.md").write_text(
        f"# Onboarding\n\nRead `{'briefs'}/{'CAPACITY'}.md` first.\n"
    )
    findings, _summary = guard.check(tree, tracked=["docs/onboarding.md"])
    assert [one for one in findings if "live reference" in one.message] == [], [
        str(one) for one in findings
    ]


def test_a_long_page_without_a_tldr_is_a_finding(guard: Any, tree: Path) -> None:
    """The only mechanical length: over the read cut, five lines of signpost come first."""
    page = tree / "docs" / "harness" / "HEAD.md"
    page.write_text(
        "# The standard\n\n"
        + ("Filler that says a rule once and means it.\n" * 300)
        + "## Later\n\nMore.\n"
    )
    findings, summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "read cut" in one.message], [str(one) for one in findings]
    assert "1 over it with a TL;DR" in summary, summary

    page.write_text(
        "# The standard\n\n**TL;DR:** stay alive, cap every loop, commit inside ten minutes.\n\n"
        + ("Filler that says a rule once and means it.\n" * 300)
        + "## Later\n\nMore.\n"
    )
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "read cut" in one.message] == [], [
        str(one) for one in findings
    ]


def test_prose_that_names_the_rule_is_not_the_signpost(guard: Any, tree: Path) -> None:
    """Both halves measured on `docs/harness/HEAD.md`, which states this rule in its own text.

    A page describing the cut ("a page that needs more opens with a five-line `**TL;DR:**`") must
    not *pass* the mark check by naming it, and must not *fail* the check on the sentence that
    explains the rule. The marker has to open the line.
    """
    page = tree / "docs" / "harness" / "HEAD.md"
    prose = "A page over the cut opens with a **5-line TL;DR** at the top, and sections after it.\n"
    page.write_text(
        "# The standard\n\n"
        + prose
        + "\n"
        + ("Filler that says a rule once and means it.\n" * 300)
        + "## Later\n"
    )
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "no `**TL;DR:**` opens the page" in one.message], [
        str(one) for one in findings
    ]


def test_a_tldr_past_five_lines_is_a_signpost_that_became_a_summary(guard: Any, tree: Path) -> None:
    """Five lines is the signpost cut applied to the TL;DR: a longer one is the page again."""
    page = tree / "docs" / "harness" / "HEAD.md"
    page.write_text(
        "# The standard\n\n**TL;DR:**\n"
        + "".join(f"line {number} of a summary nobody finishes\n" for number in range(1, 8))
        + "\n"
        + ("Filler that says a rule once and means it.\n" * 300)
        + "## Later\n\nMore.\n"
    )
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "the TL;DR is" in one.message], [
        str(one) for one in findings
    ]


def test_the_summary_never_claims_the_deletion_half_was_measured_without_it(
    guard: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clone has no private tree. Say so on the line that a reader quotes as the green."""
    monkeypatch.setattr(guard, "PROMOTED", {"HEAD": "briefs"})
    (tmp_path / "docs" / "harness").mkdir(parents=True)
    (tmp_path / "docs" / "harness" / "HEAD.md").write_text("# The standard\n\nStay alive.\n")
    findings, summary = guard.check(tmp_path, tracked=[])
    assert findings == [], [str(one) for one in findings]
    assert "0 old paths readable: no harness-local/agent-workflow/" in summary, summary


def test_every_promoted_page_still_exists(guard: Any) -> None:
    """The ratchet: a page deleted by a decision takes its `PROMOTED` row with it.

    The prune on 15 Dec removed three pages and left their rows, so `check_absence` reported
    "canonical page for GAMEPLAN is missing" on every tree that has `harness-local/` -- the owner's
    deletion read as drift. This test reads the real map against the real tree, where the fixtures
    above cannot: they monkeypatch it down to one page.
    """
    missing = [
        name for name in guard.PROMOTED if not (ROOT / guard.CANONICAL / f"{name}.md").is_file()
    ]
    assert not missing, (
        f"PROMOTED names page(s) this tree does not have: {missing} -- delete the row with the page"
    )


def test_readme_handoff_pointer_names_the_shared_checkout() -> None:
    """The handoff snapshot is deliberately not carried into lane worktrees: say where it lives."""
    readme = (ROOT / "docs" / "harness" / "README.md").read_text(encoding="utf-8")
    assert "HANDOFF-CURRENT.md" in readme, "README no longer routes to the handoff snapshot"
    paragraph = readme.split("Where does the loop stand today?", 1)[1].split("\n- ", 1)[0]
    assert "shared" in paragraph and "lane worktree" in paragraph, (
        "a fresh lane worktree does not carry HANDOFF-CURRENT.md; "
        "the pointer must say where it lives: " + paragraph
    )


def test_map_page_exists_and_is_routed() -> None:
    """`rm docs/harness/MAP.md` left every doc check green; the README router still named it.

    `check_examples.extract` sweeps a missing live page silently (`HEAD.md` is gitignored), so the
    router's only target with no gate of its own is held here: the page is on disk and the router
    still sends a reader to it.
    """
    assert (ROOT / "docs/harness/MAP.md").is_file(), "docs/harness/MAP.md is gone from the tree"
    assert "`MAP.md`" in (ROOT / "docs/harness/README.md").read_text(encoding="utf-8"), (
        "docs/harness/README.md no longer routes a reader to MAP.md"
    )
