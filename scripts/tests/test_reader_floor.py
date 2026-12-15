"""The floor shape, and the spelling changes it is there to catch.

A reader that finds nothing and a reader that is blind print the same sentence, so this file holds
three kinds of case: the refusal itself (it names the reader, the population, the count and the
floor), one witness per reader whose floor could otherwise be argued away -- the *real* reader, on
a tree where the citation, the suppression or the test is spelled the way that used to blind it --
and the 15 Dec review's cancellation experiment, once per floor: blind one population by the
spelling its own comment names, buy the same number back as noise in another population, and check
the per-population floors still refuse where a single total reads exactly what it read before.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import pytest
from scripts import (
    check_doc_citations,
    reader_floor,
    sabotage_discovery,
    toolbelt_card,
    vocab,
)
from scripts.tests.test_static_argv_parity import (
    FLOOR_SUPPRESSIONS,
    _suppression_populations,
    _suppressions,
)

REPO = Path(__file__).resolve().parents[2]
BIN = REPO / "harness" / "bin"
for _path in (str(BIN), str(REPO / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import scrub  # noqa: E402 - after the path insert  # pyrefly: ignore[missing-import]
import scrub_floor  # noqa: E402 - after the path insert  # pyrefly: ignore[missing-import]


def test_a_reader_below_its_floor_names_the_reader_the_count_and_the_floor() -> None:
    """A refusal a lane can act on: which reader, which population, what it read, what it holds."""
    problem = reader_floor.blind("sweep", {"docs/": 3}, {"docs/": 11}, "`x` spelled `y`")
    assert problem, "a reader three below its floor of eleven was called green"
    for part in ("sweep", "docs/", "3", "11", "`x` spelled `y`", reader_floor.POLICY):
        assert part in problem, f"{part!r} is missing from the refusal: {problem}"


def test_a_reader_at_its_floor_is_quiet() -> None:
    """The floor is a minimum, not a coincidence: exactly the count passes."""
    assert reader_floor.blind("sweep", {"docs/": 11}, {"docs/": 11}, "`x`") is None


def test_a_population_the_reader_did_not_report_at_all_read_zero() -> None:
    """Blindness often means the walk never reached the population, not that it read few."""
    problem = reader_floor.blind("sweep", {"docs/": 11}, {"docs/": 11, "scripts/": 1}, "`x`")
    assert problem and "scripts/ population read 0" in problem, problem


@pytest.mark.parametrize(
    "name, floors, blinded, noisy, spelling",
    (
        (
            "doc-citation sweep",
            check_doc_citations.FLOOR_CITATIONS,
            "docs/",
            "scripts/",
            "a page renamed `.mdx`",
        ),
        (
            "vocabulary sweep",
            vocab.FLOOR_CLAIMS,
            "markdown",
            "python",
            "a page renamed out of `_pages`' suffix",
        ),
        (
            "sabotage discovery",
            sabotage_discovery.FLOOR_GUARDS,
            "pytest",
            "Makefile",
            "a `def test_` moved into a `class`",
        ),
        (
            "suppression walk",
            FLOOR_SUPPRESSIONS,
            "scripts/",
            "harness/",
            "the anchored-at-`#` spelling",
        ),
        (
            "scrub sweep",
            scrub.FLOOR_FILES,
            "read",
            "tracked",
            "a tracked path `is_file()` refuses",
        ),
    ),
)
def test_growth_in_one_population_cannot_buy_blindness_in_another(
    name: str,
    floors: dict[str, int],
    blinded: str,
    noisy: str,
    spelling: str,
) -> None:
    """The 15 Dec review's experiment on the shape of every floor: one sum cancels, floors do not.

    `floors` are this tree's real numbers; `seen` is what a reader sees when one population goes
    blind by its own documented spelling and the other grows by the same amount as noise. The total
    is exactly the floor's total, so a single total-shaped floor prints green and every population
    floor still refuses.
    """
    seen = dict(floors)
    drop = max(1, floors[blinded] // 10)  # a tenth of the population: a page, not a typo
    seen[blinded] -= drop
    seen[noisy] = seen.get(noisy, 0) + drop
    assert sum(seen.values()) == sum(floors.values()), (
        f"{name}: the noise does not buy back the blindness, so the case proves nothing"
    )
    assert reader_floor.blind(name, seen, floors, spelling), (
        f"{name}: the {blinded} population fell by {drop} and the total did not, and the floor "
        "called the reader green"
    )


def test_the_review_experiment_on_real_citation_counts(tmp_path: Path) -> None:
    """The exact blinder: two citations on one page, three citation-shaped comments elsewhere.

    Run through the sweep's own `populations`, not through a dict this test wrote, so the case
    fails if the sweep ever reads the two populations as one number again.
    """
    source = tmp_path / "reads.py"
    source.write_text("def forget() -> None: ...\ndef compose() -> None: ...\n", encoding="utf-8")
    page = tmp_path / "docs" / "page.md"
    page.parent.mkdir()
    page.write_text("`reads.py::forget` and `reads.py::compose`\n", encoding="utf-8")
    noise = tmp_path / "scripts" / "vocab.py"
    noise.parent.mkdir()
    noise.write_text("# nothing yet\n", encoding="utf-8")
    before = check_doc_citations.populations(tmp_path)
    assert before == {"root": 0, "docs/": 2, "scripts/": 0}, before

    # Blindness: the page left the sweep, so its two citations are gone. Noise: three
    # citation-shaped comments land in the other population, one more than it lost.
    page.rename(tmp_path / "docs" / "page.mdx")
    noise.write_text(
        "# `reads.py::forget`\n# `reads.py::compose`\n# `reads.py::forget`\n", encoding="utf-8"
    )
    after = check_doc_citations.populations(tmp_path)
    assert sum(after.values()) > sum(before.values()), (
        f"a total-shaped floor reads {sum(after.values())} against {sum(before.values())}: this "
        "is the review's cancellation, and the case needs it to hold"
    )
    assert reader_floor.blind(
        "doc-citation sweep", after, before, "`reads.py :: forget`, or a doc renamed `.mdx`"
    ), "a page went blind and the per-population floor called the sweep green"


def test_a_citation_spelled_with_a_space_leaves_the_sweep(tmp_path: Path) -> None:
    """One space (`reads.py :: forget`) and the citation is neither read nor reported as a finding.

    This is the half that makes `FLOOR_CITATIONS` able to fail: the sweep's own `_walk` skips a
    citation with no `::` symbol and no line, so the count is what notices, not a refusal.
    """
    (tmp_path / "reads.py").write_text("def forget() -> None: ...\n", encoding="utf-8")
    page = tmp_path / "docs" / "page.md"
    page.parent.mkdir()
    page.write_text("`reads.py::forget` and `reads.py :: forget`\n", encoding="utf-8")
    read = check_doc_citations.populations(tmp_path)
    assert read["docs/"] == 1, f"the sweep read {read}: the spaced one is a finding it owes"
    assert reader_floor.blind("doc-citation sweep", read, {"docs/": 2}, "`reads.py :: forget`"), (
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


def test_one_suppression_tree_going_blind_is_not_masked_by_the_other() -> None:
    """The anchored mistake read 11 house sites; the other tree's 70 kept a total looking full."""
    read = _suppression_populations(_suppressions(REPO))
    assert read["scripts/"] > 400 and read["harness/"] > 0, read
    blinded = {"scripts/": 11, "harness/": read["scripts/"] + read["harness/"] - 11}
    assert reader_floor.blind(
        "suppression walk",
        blinded,
        FLOOR_SUPPRESSIONS,
        "`# noqa: E402  # pyrefly: ignore[...]` read only when anchored at the `#`",
    ), "11 of 440 house sites and the total unchanged: the floor called it green"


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
    assert reader_floor.blind(
        "sabotage discovery", {"pytest": len(found)}, {"pytest": 2}, "a test moved into a class"
    ), "two guards in one file and discovery saw one, which is the class its floor watches"


def test_a_page_renamed_out_of_the_globs_leaves_the_vocabulary(tmp_path: Path) -> None:
    """The two surfaces are read by two walks: a page leaving `_pages` must move `markdown` only."""
    (tmp_path / "Makefile").write_text(".PHONY: verify-fast\nverify-fast:\n\t@true\n", "utf-8")
    page = tmp_path / "docs" / "harness" / "HOWTO.md"
    page.parent.mkdir(parents=True)
    page.write_text("Run `make verify-fast`.\n", encoding="utf-8")
    script = tmp_path / "scripts" / "tool.py"
    script.parent.mkdir(parents=True)
    source = "# make verify-fast\n# make verify-static-changed\n"
    script.write_text(source, "utf-8")
    _real, found = vocab.read(tmp_path)
    before = vocab.populations(found)
    assert before["markdown"] == 1 and before["python"] == 2, before

    page.rename(page.with_suffix(".mdx"))  # the spelling: out of `_pages`' `.md` glob
    script.write_text(source + "# make verify-docs\n", "utf-8")
    _real, found = vocab.read(tmp_path)
    after = vocab.populations(found)
    assert sum(after.values()) == sum(before.values()), (before, after)
    assert reader_floor.blind("vocabulary sweep", after, before, "a page renamed `.mdx`"), (
        "the page left `_pages` and the python surface grew: the total held, and so must the "
        "markdown floor have refused"
    )


def test_a_card_row_whose_question_emptied_reds_the_rows_floor() -> None:
    """One population, and the near miss is a row leaving it: 11 rows met the old floor of 11."""
    table = toolbelt_card.explain_targets.PROVENANCE
    carded = [index for index, row in enumerate(table) if row.question]
    emptied = set(carded[:2])
    cut = tuple(
        dataclasses.replace(row, question="") if index in emptied else row
        for index, row in enumerate(table)
    )
    read = {"rows": len(toolbelt_card.rows(cut))}
    assert read["rows"] == toolbelt_card.FLOOR_ROWS["rows"] - 2, read
    assert reader_floor.blind(
        "toolbelt card", read, toolbelt_card.FLOOR_ROWS, "a row whose `question` went empty"
    ), "two card rows emptied and the floor called the card current"


@pytest.mark.parametrize("population", ["tracked", "read"])
def test_a_scrub_half_that_reads_nothing_reds_its_own_floor(
    population: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scrub keeps two halves apart: an index that lists nothing and a walk that opens nothing.

    `scrub_floor.refused` is the real refusal (the project marker makes it this checkout's), so the
    case runs the gate's own function, not a dict this test wrote.
    """
    monkeypatch.setattr(scrub_floor.env, "ROOT", REPO)
    seen = dict(scrub.FLOOR_FILES)
    seen[population] = 0  # this half went blind
    other = "read" if population == "tracked" else "tracked"
    seen[other] = max(seen[other], 50)  # the other half is healthy: one sum would look full
    assert scrub_floor.refused(seen, scrub.FLOOR_FILES, REPO) == reader_floor.NOT_MEASURED, (
        f"the {population} half read nothing and the scrub called its reading clean"
    )
    healthy = {"tracked": 3231, "read": 3119}
    assert scrub_floor.refused(healthy, scrub.FLOOR_FILES, REPO) is None
