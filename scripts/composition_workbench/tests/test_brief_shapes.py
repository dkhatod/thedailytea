"""The brief shape: what it prints, what it charges, and what it must not drop.

Three claims live here, and they are deliberately separate:

* a brief prints every node of its part — including a list, whose entries live in
  `items` rather than `text`, and including a picture, whose alt text must be the
  source's and not the headline;
* the rows a brief charges are the rows it prints, so a list costs its entries;
* the story-orphan check and the brief checks are different claims, and a failure
  must say which one broke.
"""

from __future__ import annotations

from html import unescape
from pathlib import Path

import pytest
from composition_workbench.experimental import spec, verify
from composition_workbench.experimental.draw import draw_page
from composition_workbench.experimental.measure import Measure
from composition_workbench.experimental.plan import EditionPlan, PagePlan, Part, Region
from composition_workbench.model import load_scenario

SCENARIOS = Path("scripts/composition_workbench/scenarios")


def _one_page(scenario, plan: EditionPlan, page: PagePlan) -> str:
    return draw_page(scenario, Measure(scenario), plan, page)


def _plan_for(scenario, item_id: str, start: int, end: int, span: int = 6) -> EditionPlan:
    measure = Measure(scenario)
    rows = measure.brief_height(scenario.item(item_id), span, start, end)
    page = PagePlan(
        number=1,
        section="Brief",
        device="brief",
        regions=(
            Region(
                slot="bar",
                role="brief",
                layout="brief",
                span=span,
                row=2,
                rows=rows,
                part=Part(item_id, start, end),
                col=0,
                type_role="brief",
            ),
        ),
    )
    return EditionPlan(
        name="brief-shape",
        label="Brief",
        caveat="One brief.",
        tokens=measure.tokens(),
        pages=(page,),
    )


def _text(html: str) -> str:
    import re

    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


@pytest.mark.parametrize(
    ("corpus", "item_id", "start", "end"),
    [
        ("mixed-kinds", "whats-on", 0, 1),
        ("breadth", "crane-log", 0, 0),
        ("breadth", "notice-board", 0, 0),
    ],
)
def test_a_brief_prints_its_list_entries(
    corpus: str, item_id: str, start: int, end: int
) -> None:
    """A list block stores its entries in `items`. A brief that read only `text`
    dropped the whole list and still passed: the plan agreed with itself."""
    scenario = load_scenario(SCENARIOS / f"{corpus}.json")
    item = scenario.item(item_id)
    entries = [
        str(entry)
        for index in range(start, end + 1)
        for entry in (item.body[index].get("items") or ())
    ]
    assert entries, "this item must carry a list"
    plan = _plan_for(scenario, item_id, start, end)
    html = _one_page(scenario, plan, plan.pages[0])
    assert "<ul>" in html, "the list prints as a list"
    printed = _text(html)
    for entry in entries:
        assert " ".join(entry.split()) in printed, f"list entry dropped: {entry!r}"


def test_a_list_costs_rows_in_the_brief_it_prints_in() -> None:
    """The charge is the print: a list costs its entries, not nothing."""
    scenario = load_scenario(SCENARIOS / "breadth.json")
    measure = Measure(scenario)
    item = scenario.item("notice-board")
    with_list = measure.brief_height(item, 6, 0, 0)
    title_rows = max(1, round(len(item.title.split()) / 40) or 1)
    assert with_list >= title_rows + 2, (
        "a brief of a two-entry list costs more than its headline"
    )
    # The cost is not a constant: a wider box sets fewer lines and costs fewer rows.
    assert measure.brief_height(item, 12, 0, 0) <= measure.brief_height(item, 6, 0, 0)


def test_a_brief_picture_keeps_the_source_alt_text() -> None:
    """A screen reader hears the publisher's description, not the headline."""
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    item = scenario.item("tide-study")
    nodes = spec.brief_nodes(item, 0, 0)
    pictures = [node for node in nodes if node.kind == "picture"]
    assert pictures, "tide-study opens with a picture"
    alt = str(item.body[0].get("alt") or "")
    assert pictures[0].alt == (alt or item.title)
    if alt:
        assert pictures[0].alt == alt, "the block's own alt text wins over the title"
    html = _one_page(scenario, _plan_for(scenario, "tide-study", 0, 0), _plan_for(
        scenario, "tide-study", 0, 0
    ).pages[0])
    assert f'alt="{alt or item.title}"' in html


def test_an_orphan_story_and_an_empty_brief_are_different_claims() -> None:
    """Three checks, three messages: a failure must name the claim that broke."""
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    measure = Measure(scenario)
    # A story box too short to hold its copy.
    story = PagePlan(
        number=1,
        section="Story",
        device="quiet-measure",
        regions=(
            Region(
                slot="primary",
                role="story",
                layout="quiet-measure",
                span=6,
                row=2,
                rows=2,
                part=Part("tide-study", 0, 1),
                col=0,
                type_role="story",
            ),
        ),
    )
    plan = EditionPlan(
        name="claims",
        label="Claims",
        caveat="",
        tokens=measure.tokens(),
        pages=(story,),
    )
    problems = verify.check(scenario, plan)
    assert any("orphaned story headline" in problem for problem in problems), problems
    assert not any("brief" in problem for problem in problems), (
        "a story box must not be reported by the brief checks"
    )
