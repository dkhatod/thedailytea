"""The critic reads a finished plan the way a person does.

These are the instrument's own checks. A fault must cite the pages it blames, a
praise must be earned by the page and not by the absence of a fault, and two
critiques of the same material must be comparable on the same sentences. A
critic that lies about a page is worse than no critic, so each test reads the
plan's own regions back and holds the sentence to them.
"""

from pathlib import Path

import pytest
from composition_workbench.experimental import critique, designers, look, roles, studio
from composition_workbench.experimental.measure import Measure
from composition_workbench.experimental.plan import (
    EditionPlan,
    PagePlan,
    Part,
    Region,
)
from composition_workbench.model import load_scenario

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
LOOKS = Path(__file__).resolve().parents[1] / "looks"


@pytest.fixture(scope="module")
def harbour():
    return load_scenario(SCENARIOS / "harbour-issue.json")


@pytest.fixture(scope="module")
def edition(harbour):
    """One complete edition of the harbour issue, composed the usual way."""
    cell = studio.compose_cell(
        harbour,
        look.load(LOOKS / "book-quiet.toml"),
        designers.of("daily"),
    )
    assert cell.plan is not None, cell.error
    return harbour, cell.plan


def story(
    item: str,
    row: int,
    span: int,
    start: int = 0,
    end: int = 4,
    role: str = "story",
) -> Region:
    return Region(
        slot="lead" if role == "lead" else "story",
        role=role,
        layout="measure",
        span=span,
        row=row,
        rows=end - start + 1,
        part=Part(item_id=item, start=start, end=end),
    )


def page(number: int, regions: tuple[Region, ...], role: str = "quiet") -> PagePlan:
    return PagePlan(number=number, section="Paper", device="text-led", regions=regions, role=role)


def plan(*pages: PagePlan) -> EditionPlan:
    return EditionPlan(
        name="test",
        label="Test",
        caveat="",
        tokens=_measure_of(pages).tokens(),
        pages=pages,
    )


def test_a_fault_always_cites_a_page() -> None:
    pages = _two_pages().pages
    result = critique.critique(_measure_of(pages), plan(*pages))
    for verdict in result.verdicts:
        assert verdict.pages, verdict
        assert all(isinstance(number, int) and number > 0 for number in verdict.pages)


def test_a_narrow_story_beside_the_lead_is_not_a_fault() -> None:
    """Two stories may share the top band; the lead only has to be the wider one."""
    pages = (
        page(1, (story("a", row=2, span=8, role="lead"), story("b", row=2, span=4)), "arrival"),
        page(2, (story("c", row=2, span=12),), "close"),
    )
    result = critique.critique(_measure_of(pages), plan(*pages))
    assert "unled" not in {verdict.code for verdict in result.faults}


def test_a_wide_story_below_a_narrow_one_has_no_lead() -> None:
    pages = (
        page(1, (story("a", row=2, span=6), story("b", row=30, span=12)), "arrival"),
        page(2, (story("c", row=2, span=12),), "close"),
    )
    result = critique.critique(_measure_of(pages), plan(*pages))
    unled = next(verdict for verdict in result.faults if verdict.code == "unled")
    assert unled.pages == (1,)
    assert "nothing leads" in unled.sentence


def test_a_run_of_quiet_pages_over_one_story_is_a_measure_kept() -> None:
    """Three pages of one long read is immersion, not monotony."""
    pages = (
        page(1, (story("a", row=2, span=12, role="lead", end=8),), "arrival"),
        page(2, (story("a", row=2, span=12, start=9, end=20),), "quiet"),
        page(3, (story("a", row=2, span=12, start=21, end=30),), "quiet"),
        page(4, (story("b", row=2, span=12), ), "close"),
    )
    result = critique.critique(_measure_of(pages), plan(*pages))
    assert "monotone" not in {verdict.code for verdict in result.faults}


def test_a_run_of_quiet_pages_over_two_stories_is_monotony() -> None:
    pages = (
        page(1, (story("a", row=2, span=12, role="lead"),), "arrival"),
        page(2, (story("b", row=2, span=12),), "quiet"),
        page(3, (story("c", row=2, span=12),), "quiet"),
        page(4, (story("d", row=2, span=12),), "close"),
    )
    result = critique.critique(_measure_of(pages), plan(*pages))
    monotone = next(verdict for verdict in result.faults if verdict.code == "monotone")
    assert monotone.pages == (2, 3)
    assert "no change of pace" in monotone.sentence


def test_a_story_that_ends_in_one_block_is_an_orphan() -> None:
    pages = (
        page(1, (story("a", row=2, span=12, role="lead", end=10),), "arrival"),
        page(2, (story("a", row=2, span=12, start=11, end=11),), "quiet"),
        page(3, (story("b", row=2, span=12),), "close"),
    )
    result = critique.critique(_measure_of(pages), plan(*pages))
    orphan = next(verdict for verdict in result.faults if verdict.code == "orphaned")
    assert orphan.pages == (2,)


def test_two_gesture_pages_in_a_row_shout() -> None:
    pages = (
        page(1, (story("a", row=2, span=12, role="lead"),), "arrival"),
        page(2, (story("b", row=2, span=12),), "second-moment"),
        page(3, (story("c", row=2, span=12),), "quiet"),
        page(4, (story("d", row=2, span=12),), "close"),
    )
    visual = (
        pages[0],
        PagePlan(2, "Paper", "picture-panel", pages[1].regions, role="second-moment"),
        PagePlan(3, "Paper", "photo-band", pages[2].regions, role="quiet"),
        pages[3],
    )
    assert visual[1].device in roles.VISUAL_DEVICES
    result = critique.critique(_measure_of(visual), plan(*visual))
    assert "shouted" in {verdict.code for verdict in result.faults}


def test_a_real_edition_is_criticised_without_a_traceback(harbour, edition) -> None:
    scenario, composed = edition
    result = critique.critique(Measure(scenario), composed, name="book-quiet/daily")
    assert result.pages == len(composed.pages)
    assert result.report().startswith("book-quiet/daily:")
    assert result.strengths, "a paper that composes should have earned something"
    assert "unled" in {verdict.code for verdict in result.faults}


def test_two_critiques_compare_on_sentences(harbour, edition) -> None:
    scenario, composed = edition
    other = critique.Critique("other", len(composed.pages), ())
    mine = critique.critique(Measure(scenario), composed, name="mine")
    lines = critique.compare(mine, other)
    assert any("mine leads by" in line for line in lines)
    assert critique.rank((mine, other))[0].name == "mine"


def _two_pages() -> EditionPlan:
    pages = (
        page(1, (story("a", row=2, span=12, role="lead"),), "arrival"),
        page(2, (story("b", row=2, span=12),), "close"),
    )
    return plan(*pages)


def _measure_of(pages: tuple[PagePlan, ...]) -> Measure:
    """The real paper's measure, so a hand-built page is charged like a composed one."""
    return Measure(load_scenario(SCENARIOS / "harbour-issue.json"))
