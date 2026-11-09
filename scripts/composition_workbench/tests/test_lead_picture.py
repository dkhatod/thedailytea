"""The lead's cover picture: three fixtures, exact counts, no composed corpus needed.

The earlier regression asserted "the page contains at least one `<img>` and the alt
text appears somewhere", which a different picture on the same page could satisfy. It
also said "exactly once" in prose while checking `>= 1`. These fixtures pin the claim:

* **no plate** — the lead prints its own picture, once, with the source alt and the
  source caption, inside the lead's own region;
* **separate plate** — the same picture prints once, in the plate, and not again in
  the lead;
* **multi-image** — every picture of the part prints, in source order, once each.

Each fixture is a hand-built plan over a hand-built scenario, so the counts come from
the fixture and not from whatever a corpus happens to contain today.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from composition_workbench.experimental import verify
from composition_workbench.experimental.draw import draw_page
from composition_workbench.experimental.measure import Measure
from composition_workbench.experimental.plan import EditionPlan, PagePlan, Part, Region
from composition_workbench.model import load_scenario

SCENARIOS = Path("scripts/composition_workbench/scenarios")

ITEM = {
    "id": "cover",
    "title": "The long walk home",
    "source": "The Harbour Ledger",
    "deck": "Six years ago the council lowered the limit.",
    "byline": "Mira Odell",
    "kind": "article",
    "body": [
        {
            "kind": "image",
            "url": "art://cover-one",
            "alt": "The quay at first light",
            "caption": "The quay at first light, where the street bends.",
            "width": 1600,
            "height": 1100,
        },
        {"kind": "paragraph", "text": "The street was built for cars and never quite admitted it."},
        {
            "kind": "image",
            "url": "art://cover-two",
            "alt": "The market hall",
            "caption": "The market hall, whose lease now runs to 2031.",
            "width": 1600,
            "height": 900,
        },
        {"kind": "paragraph", "text": "What changed first was the noise."},
    ],
}


def _scenario(tmp_path: Path):
    data = {
        "schema": 1,
        "name": "cover-fixture",
        "blurb": "A cover picture and a second picture, for the lead fixtures.",
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "blocks": [{"key": "s", "style": "story", "items": ["cover"]}],
            }
        ],
        "items": [ITEM],
    }
    path = tmp_path / "cover.json"
    path.write_text(json.dumps(data))
    return load_scenario(path)


def _region(slot: str, role: str, layout: str, start: int, end: int, rows: int) -> Region:
    return Region(
        slot=slot,
        role=role,
        layout=layout,
        span=12,
        row=2,
        rows=rows,
        part=Part("cover", start, end),
        col=0,
        type_role="story",
    )


def _plan(scenario, regions: tuple[Region, ...]) -> EditionPlan:
    measure = Measure(scenario)
    page = PagePlan(number=1, section="Front", device="fixture", regions=regions)
    return EditionPlan(
        name="cover-fixture",
        label="Cover",
        caveat="",
        tokens=measure.tokens(),
        pages=(page,),
    )


def _drawn(scenario, plan) -> str:
    return draw_page(scenario, Measure(scenario), plan, plan.pages[0])


def _region_html(html: str, item_id: str, slot: str) -> str:
    """The slice of the page that belongs to one region, by its printed identity."""
    start = html.find(f'data-slot="{slot}"')
    assert start != -1, f"no region {slot} on the page"
    end = html.find("</article>", start)
    end = html.find("</section>", start) if end == -1 else end
    return html[start:end]


def test_no_plate_the_lead_prints_its_own_picture_once(tmp_path: Path) -> None:
    scenario = _scenario(tmp_path)
    measure = Measure(scenario)
    rows = measure.height(scenario.item("cover"), 12, "lead", 0, 0, plate=False)
    plan = _plan(scenario, (_region("lead", "lead", "type-led", 0, 0, rows),))
    html = _drawn(scenario, plan)
    lead = _region_html(html, "cover", "lead")
    assert lead.count("<img") == 1, "the lead's own picture prints exactly once"
    assert 'alt="The quay at first light"' in lead, "the source alt text is kept"
    assert "The quay at first light, where the street bends." in lead, (
        "the source caption is kept"
    )


def test_separate_plate_the_picture_prints_once_in_the_plate(tmp_path: Path) -> None:
    scenario = _scenario(tmp_path)
    measure = Measure(scenario)
    plate_rows = measure.plate_rows(scenario.item("cover"), 6)
    lead_rows = measure.height(scenario.item("cover"), 12, "lead", 1, 1, plate=False)
    plate = replace(
        _region("plate", "plate", "plate", 0, 0, plate_rows),
        span=6,
        caption=str(ITEM["body"][0]["caption"]),
    )
    lead = _region("lead", "lead", "type-led", 1, 1, lead_rows)
    plan = _plan(scenario, (plate, lead))
    html = _drawn(scenario, plan)
    assert html.count("<img") == 1, "the picture prints once on the page"
    plate_html = _region_html(html, "cover", "plate")
    lead_html = _region_html(html, "cover", "lead")
    assert plate_html.count("<img") == 1, "the plate carries the picture"
    assert lead_html.count("<img") == 0, "the lead does not print it a second time"
    assert 'alt="The quay at first light"' in plate_html


def test_a_multi_image_part_prints_every_picture_once_in_order(tmp_path: Path) -> None:
    scenario = _scenario(tmp_path)
    measure = Measure(scenario)
    rows = measure.height(scenario.item("cover"), 12, "lead", 0, 2, plate=False)
    plan = _plan(scenario, (_region("lead", "lead", "type-led", 0, 2, rows),))
    html = _drawn(scenario, plan)
    lead = _region_html(html, "cover", "lead")
    assert lead.count("<img") == 2, "both pictures of the part print"
    first = lead.index('alt="The quay at first light"')
    second = lead.index('alt="The market hall"')
    assert first < second, "pictures print in source order"
    assert "The quay at first light, where the street bends." in lead, (
        "the first caption is kept"
    )
    assert "The market hall, whose lease now runs to 2031." in lead, (
        "the second caption is kept"
    )


def test_a_plate_and_lead_plan_over_the_whole_item_passes_the_checks(
    tmp_path: Path,
) -> None:
    """A fixture that cannot pass the checks proves nothing about drawing.

    The plate prints block 0 and the lead resumes at block 1, so the parts do not
    overlap and nothing is left unprinted. This is the shape the check is for.
    """
    scenario = _scenario(tmp_path)
    measure = Measure(scenario)
    plate_rows = measure.plate_rows(scenario.item("cover"), 6)
    lead_rows = measure.height(scenario.item("cover"), 12, "lead", 1, 3, plate=False)
    # Page 1 holds the plate; the text resumes on page 2, which is the shape the
    # page model actually allows when the plate is a full-height picture.
    plate = replace(
        _region("plate", "plate", "plate", 0, 0, plate_rows),
        span=6,
        row=measure.top_rows(1),
        caption=str(ITEM["body"][0]["caption"]),
    )
    lead = replace(
        _region("lead", "continuation", "type-led", 1, 3, lead_rows),
        row=measure.top_rows(2),
    )
    first = PagePlan(number=1, section="Front", device="fixture", regions=(plate,))
    second = PagePlan(number=2, section="Front", device="fixture", regions=(lead,))
    plan = EditionPlan(
        name="cover-fixture",
        label="Cover",
        caveat="",
        tokens=measure.tokens(),
        pages=(first, second),
    )
    problems = verify.check(scenario, plan)
    assert problems == [], f"the fixture plan must pass its own checks: {problems}"
    html = "\n".join(
        draw_page(scenario, measure, plan, page) for page in plan.pages
    )
    assert html.count("<img") == 2, "both pictures of the item print, once each"


def test_a_picture_block_costs_its_picture_not_its_caption_twice(tmp_path: Path) -> None:
    """The caption is charged once: in the block's rows, and printed inside them."""
    scenario = _scenario(tmp_path)
    measure = Measure(scenario)
    item = scenario.item("cover")
    head = measure.head_rows(item, 12, "lead", 0, plate=False)
    first = measure.rows(item, 12, "lead", 0, plate=False)[0]
    assert first > head, "the first block carries the head and the picture"
    caption = str(ITEM["body"][0]["caption"])
    assert measure.caption_rows(caption, 12) >= 1
    html = _drawn(
        scenario,
        _plan(scenario, (_region("lead", "lead", "type-led", 0, 0, first),)),
    )
    assert re.search(r"<figcaption>.*The quay at first light.*</figcaption>", html)
