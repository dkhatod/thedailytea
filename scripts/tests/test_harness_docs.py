"""The drift guard over `docs/harness/`: a pointer must stay a pointer, and one home per page.

The move this tests is a *move*: the standard is canonical in tracked `docs/harness/`, and the old
`harness-local/agent-workflow/` path is a redirect. Every failure below is the same failure in a
different dress - two homes for one rule - so each test builds the smallest tree that has two.

The guard itself is `scripts/harness_docs.py`; `make harness-docs` runs it and `verify-docs` calls
that target, because the drift arrives with a doc edit, not with a code change.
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
    """One promoted page, canonical and pointed at: the shape the other tests then break.

    The promoted set is narrowed to one name on purpose. The real set is 18 pages of law, and a
    test that rebuilt all 18 would answer the same question 18 times while hiding which one broke.
    """
    monkeypatch.setattr(guard, "PROMOTED", {"HEAD": "briefs"})
    (tmp_path / "docs" / "harness").mkdir(parents=True)
    (tmp_path / guard.PRIVATE / "briefs").mkdir(parents=True)
    (tmp_path / "docs" / "harness" / "HEAD.md").write_text("# The standard\n\nStay alive.\n")
    (tmp_path / guard.PRIVATE / "briefs" / "HEAD.md").write_text(
        "<!-- pointer -->\nMoved to `docs/harness/HEAD.md` so old paths keep working.\n"
    )
    return tmp_path


def pointer_rel(guard: Any) -> str:
    """The pointer path, built from the guard's own constant.

    A literal here would be the finding this file tests for: `check_live_references` scans
    `scripts/`, and a test that spells the old path out is indistinguishable from a page that
    forgot to move.
    """
    return str(guard.PRIVATE / "briefs" / "HEAD.md")


def test_a_clean_tree_is_green(guard: Any, tree: Path) -> None:
    """The baseline the other tests are a deviation from: no findings, and the count is stated."""
    findings, summary = guard.check(tree, tracked=[])
    assert findings == [], [str(one) for one in findings]
    assert "1 pointers resolve" in summary, summary


def test_a_pointer_that_grows_into_a_copy_is_a_finding_on_the_line(guard: Any, tree: Path) -> None:
    """The rule this whole guard exists for. Five lines redirect; the sixth is the fork."""
    pointer = tree / pointer_rel(guard)
    body = pointer.read_text().splitlines()
    grown = [*body, "The rule itself: never run an unbounded command."]
    pointer.write_text("\n".join(grown) + "\n")
    for extra in (
        "and cap every loop",
        "and chunk long scans",
        "and commit each chunk",
        "and stop at the budget",
    ):
        with pointer.open("a") as handle:
            handle.write(extra + "\n")
    findings, _summary = guard.check(tree, tracked=[])
    fork = [
        one
        for one in findings
        if one.path == pointer_rel(guard) and "not a redirect" in one.message
    ]
    assert fork, [str(one) for one in findings]
    assert fork[0].line == 7, f"the first line past the cut is 7, not {fork[0].line}"


def test_a_pointer_naming_no_page_is_a_finding(guard: Any, tree: Path) -> None:
    """A redirect with no destination is the worst green: the reader follows it and stops."""
    (tree / pointer_rel(guard)).write_text("<!-- pointer -->\nMoved somewhere else.\n")
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "never names docs/harness/HEAD.md" in one.message], [
        str(one) for one in findings
    ]


def test_a_missing_canonical_page_is_a_finding_not_a_pointer_question(
    guard: Any, tree: Path
) -> None:
    """The pointer is only half of a move; a redirect to nothing must not pass the pointer check."""
    (tree / "docs" / "harness" / "HEAD.md").unlink()
    findings, _summary = guard.check(tree, tracked=[])
    assert [one for one in findings if "canonical page for HEAD is missing" in one.message], [
        str(one) for one in findings
    ]


def test_a_canonical_page_citing_its_own_old_path_is_a_finding(guard: Any, tree: Path) -> None:
    """How a copied page announces itself: it still believes it lives in the private tree."""
    page = tree / "docs" / "harness" / "HEAD.md"
    page.write_text(f"# The standard\n\nSee `{pointer_rel(guard)}` for the longer version.\n")
    findings, _summary = guard.check(tree, tracked=[])
    cited = [one for one in findings if "copied, not moved" in one.message]
    assert cited, [str(one) for one in findings]
    assert cited[0].path == "docs/harness/HEAD.md" and cited[0].line == 3, str(cited[0])


def test_a_shipping_file_citing_the_old_path_is_a_finding_with_its_line(
    guard: Any, tree: Path
) -> None:
    """A tracked page that ships may not hand a reader a path that only redirects."""
    (tree / "docs").mkdir(exist_ok=True)
    (tree / "docs" / "onboarding.md").write_text(
        f"# Onboarding\n\nThe standard:\n`{pointer_rel(guard)}`\n"
    )
    findings, _summary = guard.check(tree, tracked=["docs/onboarding.md"])
    stale = [one for one in findings if "live reference" in one.message]
    assert stale, [str(one) for one in findings]
    assert stale[0].path == "docs/onboarding.md" and stale[0].line == 4, str(stale[0])


def test_the_pointer_itself_is_not_a_live_reference(guard: Any, tree: Path) -> None:
    """A pointer names the page; it does not name its own old path, so it is not a finding."""
    findings, _summary = guard.check(tree, tracked=[pointer_rel(guard)])
    assert [one for one in findings if "live reference" in one.message] == []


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


def test_a_tldr_past_five_lines_is_a_signpost_that_became_a_summary(guard: Any, tree: Path) -> None:
    """Five lines is the anti-fork cut applied to the TL;DR: a longer one is the page again."""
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


def test_the_summary_never_claims_the_pointer_half_was_measured_without_it(
    guard: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clone has no private tree. Say so on the line that a reader quotes as the green."""
    monkeypatch.setattr(guard, "PROMOTED", {"HEAD": "briefs"})
    (tmp_path / "docs" / "harness").mkdir(parents=True)
    (tmp_path / "docs" / "harness" / "HEAD.md").write_text("# The standard\n\nStay alive.\n")
    findings, summary = guard.check(tmp_path, tracked=[])
    assert findings == [], [str(one) for one in findings]
    assert "0 pointers: no harness-local/agent-workflow/" in summary, summary
