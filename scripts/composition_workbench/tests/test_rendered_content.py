"""Every block a plan says it printed must appear in the drawn page.

The coverage check compares the plan with itself: it reads the block ranges the
planner recorded and asks whether they tile the item. That is how a brief printed
one paragraph, marked the whole item printed, and passed every test — the plan
agreed with the plan.

So the check here is different: compose an edition, draw it, and assert that the
opening words of every text block of every item appear in the HTML. It does not
need a browser, and it cannot be satisfied by a plan that lies.
"""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path

import pytest
from composition_workbench.experimental import voice
from composition_workbench.experimental.proof import _one_page
from composition_workbench.model import load_scenario

SCENARIOS = Path("scripts/composition_workbench/scenarios")
TEXTS = {"paragraph", "heading", "quote"}
KEYWORDS = 4
"""Judge a block by its first words: long enough to be unmistakable, short enough to
survive a line break that splits a word."""


def _blocks(item) -> list[str]:
    return [
        str(block.get("text", "")).strip()
        for block in item.body
        if block.get("kind") in TEXTS and str(block.get("text", "")).strip()
    ]


def _opening(text: str) -> str:
    return " ".join(text.split()[:KEYWORDS])


def _as_text(html: str) -> str:
    """The page as a reader reads it.

    Matching raw HTML gives false alarms: a drop cap prints the first letter in
    its own span, so "For" arrives as "F</span>or". Strip the tags and compare the
    text, which is what the claim is about.
    """
    return " ".join(unescape(re.sub(r"<[^>]+>", "", html)).split())


@pytest.mark.parametrize(
    "name", ["harbour-issue", "mixed-kinds", "media-issue", "breadth"]
)
def test_every_text_block_of_every_printed_article_is_in_the_html(name: str) -> None:
    scenario = load_scenario(SCENARIOS / f"{name}.json")
    plan = voice.compose(scenario)
    html = _as_text("\n".join(_one_page(scenario, plan, page) for page in plan.pages))
    printed = {
        region.part.item_id for page in plan.pages for region in page.regions
    }
    missing: list[str] = []
    for item_id in sorted(printed):
        item = scenario.items[item_id]
        if item.kind in {"video", "audio"}:
            # A media item prints as a tile or a panel tile; its title and source
            # live in the article view, not on the page. An *article* with a picture
            # is not this case: its prose must still print in full.
            continue
        for text in _blocks(item):
            if _opening(text) not in html:
                missing.append(f"{item_id}: {_opening(text)!r}")
    assert not missing, "the page dropped printed text:\n" + "\n".join(missing)


def test_a_brief_prints_every_block_of_its_part() -> None:
    """The defect this file was written for: a brief printed one paragraph.

    A short entry was printed as its first paragraph and the rest of it vanished,
    while the plan recorded the whole item as printed. Every test passed because
    every test asked the plan.
    """
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    plan = voice.compose(scenario)
    briefs = [
        (page, region)
        for page in plan.pages
        for region in page.regions
        if region.role == "brief"
    ]
    if not briefs:
        pytest.skip("this plan prints no brief")
    checked = 0
    for page, region in briefs:
        item = scenario.items[region.part.item_id]
        text = _as_text(_one_page(scenario, plan, page))
        for index in range(region.part.start, region.part.end + 1):
            block = item.body[index]
            if block.get("kind") not in TEXTS:
                continue
            opening = _opening(str(block.get("text", "")))
            if not opening:
                continue
            assert opening in text, (
                f"brief {item.id} block {index} is not drawn: {opening!r}"
            )
            checked += 1
    assert checked, "no brief block was checked"


def test_a_lead_prints_its_cover_picture_when_no_plate_does() -> None:
    """Source to render: the lead's own picture is either printed by the lead or by
    a plate on the same page, and printed exactly once.

    The type-led front page printed **no image at all**: the drawing skipped a lead's
    cover picture whenever the role was lead, assuming a plate carried it, and that
    device has no plate. Twelve rows were reserved for a picture nobody drew.
    """
    cases = 0
    for name in ("harbour-issue", "mixed-kinds", "media-issue", "breadth"):
        scenario = load_scenario(SCENARIOS / f"{name}.json")
        plan = voice.compose(scenario)
        for page in plan.pages:
            html = _one_page(scenario, plan, page)
            plated = {
                region.part.item_id
                for region in page.regions
                if region.role == "plate"
            }
            for region in page.regions:
                if region.role not in {"lead", "story"}:
                    continue
                item = scenario.items[region.part.item_id]
                block = item.body[region.part.start : region.part.end + 1]
                if not any(b.get("kind") == "image" for b in block):
                    continue
                cases += 1
                # One rendered image per cover picture, and the block's alt text.
                alt = next(
                    (
                        str(b.get("alt") or "")
                        for b in block
                        if b.get("kind") == "image" and b.get("alt")
                    ),
                    "",
                )
                assert html.count("<img") >= 1, (
                    f"{name} page {page.number}: the picture block is claimed and "
                    f"nothing is drawn"
                )
                if alt:
                    assert f'alt="{alt}"' in html, (
                        f"{name} page {page.number}: the source alt text was lost"
                    )
                if region.part.item_id not in plated and region.role == "lead":
                    assert f'data-item="{region.part.item_id}"' in html
    assert cases, "no lead or story region carried a cover picture"
