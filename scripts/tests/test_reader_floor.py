"""The floor shape, and the spelling changes it is there to catch.

A reader that finds nothing and a reader that is blind print the same sentence, so this file holds
two kinds of case: the refusal itself (it names the reader, the count and the floor), and
one witness per reader whose floor could otherwise be argued away — the *real* reader, on a tree
where the citation, the suppression or the test is spelled the way that used to blind it.
"""

from __future__ import annotations

from pathlib import Path

from scripts import check_doc_citations, reader_floor, sabotage_discovery
from scripts.tests.test_static_argv_parity import _suppressions


def test_a_reader_below_its_floor_names_the_reader_the_count_and_the_floor() -> None:
    """A refusal a lane can act on: which reader, what it read, what the tree holds."""
    problem = reader_floor.blind("sweep", 3, 11, "`x` spelled `y`")
    assert problem, "a reader three below its floor of eleven was called green"
    for part in ("sweep", "3", "11", "`x` spelled `y`"):
        assert part in problem, f"{part!r} is missing from the refusal: {problem}"


def test_a_reader_at_its_floor_is_quiet() -> None:
    """The floor is a minimum, not a coincidence: exactly the count passes."""
    assert reader_floor.blind("sweep", 11, 11, "`x`") is None


def test_a_citation_spelled_with_a_space_leaves_the_sweep(tmp_path: Path) -> None:
    """One space (`reads.py :: forget`) and the citation is neither read nor reported as a finding.

    This is the half that makes `FLOOR_CITATIONS` able to fail: the sweep's own `_walk` skips a
    citation with no `::` symbol and no line, so the count is what notices, not a refusal.
    """
    (tmp_path / "reads.py").write_text("def forget() -> None: ...\n", encoding="utf-8")
    page = tmp_path / "docs" / "page.md"
    page.parent.mkdir()
    page.write_text("`reads.py::forget` and `reads.py :: forget`\n", encoding="utf-8")
    read = check_doc_citations.seen(tmp_path)
    assert read == 1, f"the sweep read {read} of 2 citations: the spaced one is a finding it owes"
    assert reader_floor.blind("doc-citation sweep", read, 2, "`reads.py :: forget`"), (
        "two citations spelled with one space between them, and the sweep was called green"
    )


def test_a_noqa_prefixed_suppression_is_counted(tmp_path: Path) -> None:
    """The measurable half of the 466-site blindness: the `noqa` prefix must not hide a site."""
    module = tmp_path / "scripts" / "runner.py"
    module.parent.mkdir(parents=True)
    module.write_text(
        "import ops  # noqa: E402  # pyrefly: ignore[missing-import]\n"
        "value = 1  # pyrefly: ignore[bad-argument-type]\n",
        encoding="utf-8",
    )
    rows = _suppressions(tmp_path)
    assert sorted(row.kind for row in rows) == ["bad-argument-type", "missing-import"], (
        f"the `noqa`-prefixed house spelling was not read, which is the blindness this floor "
        f"exists for — {rows}"
    )


def test_a_test_moved_into_a_class_leaves_discovery(tmp_path: Path) -> None:
    """`_tests_in` reads module-level `def test_`: a class-nested test is no one's guard."""
    guard = tmp_path / "tests" / "test_guard.py"
    guard.parent.mkdir(parents=True)
    guard.write_text(
        "def test_flat() -> None: ...\n\n\nclass TestNested:\n"
        "    def test_inside(self) -> None: ...\n",
        encoding="utf-8",
    )
    found = sabotage_discovery.discover(tmp_path, ("tests/test_guard.py",))
    assert found == ["tests/test_guard.py::test_flat"], found
    assert reader_floor.blind("sabotage discovery", len(found), 2, "a test moved into a class"), (
        "two guards in one file and discovery saw one, which is the class its floor watches"
    )
