"""The exhibit: a story's pictures staged as one plate, and a suite's keyed register.

These tests read a build, not a composed page, so they run on the fixtures and prove the two
things the plate must never lose: its geometry (one rectangle at the content measure, a 422 px
anchor beside two 212 px details, the numeral badges and the keyed index) and the edition's
drawn registry (a file the plate prints is never printed a second time by the story's body).
"""

from __future__ import annotations

from functools import cache

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts, Picture
from app.curated.flow import sections
from app.curated.flow.book import compose
from app.curated.flow.exhibit import suite_exhibit, suite_head
from app.curated.flow.pieces import src_key
from app.curated.flow.section_types import Section
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_editor_fixtures import legacy_picture
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in STYLE.fonts.values()}


def _plan(name: str) -> EditorialPlan:
    return next(one for one in load_editions() if one.edition_id == EDITIONS[name])


def _picture(n: int) -> Picture:
    return legacy_picture(
        url=f"https://example.com/exhibit-{n}.jpg", px_w=1200, px_h=800, aspect="3:2"
    )


def _built(edition: str, facts) -> list[Section]:
    return sections.build(
        STYLE,
        _plan(edition),
        facts,
        cuts(),
        frame_width=FRAME.content_px,
        column_width=FRAME.columns_px[0],
        gutter_px=FRAME.gutter_px,
    )


def test_a_three_picture_lead_prints_one_plate_and_draws_each_file_once() -> None:
    """The red first: the live day split its pictures down pp3-5; the story now prints a plate.

    The lead's own picture belongs to the cover, so its three body images are what a reader
    has not seen. They stand once, in one rectangle: a 422 px anchor at the plate's full
    height, two 212 px details stacked right 12 px apart, and a numeral badge in each corner.
    """
    plan = _plan("reading")
    assert plan.lead is not None
    facts = dict(load_facts())
    cover, pictures = _picture(0), [_picture(n) for n in (1, 2, 3)]
    lead = facts[plan.lead]
    facts[plan.lead] = lead.model_copy(
        update={
            "picture": cover,
            "body": [
                BodyBlock(kind="paragraph", text=lead.title),
                *(BodyBlock(kind="image", picture=one) for one in pictures),
            ],
        }
    )

    built = _built("reading", facts)
    lead_section = built[0]
    drawn = [part for part in lead_section.head if part.type == "picture"]
    assert [src_key(part.src) for part in drawn] == [src_key(one.url) for one in pictures]
    anchor, top_detail, bottom_detail = drawn
    # The page's room shrank the plate to 81% of its widths, and every frame kept its own
    # aspect (DK0471: a picture is drawn smaller, never cropped deeper), so the 422 px anchor
    # is 342 px and the 212 px details are 172 px.
    assert (anchor.w_px, anchor.x_px) == (338, 0)
    assert anchor.height_px > top_detail.height_px
    assert (top_detail.w_px, top_detail.x_px) == (170, 350)
    assert bottom_detail.x_px == 350
    assert top_detail.y_px + top_detail.height_px + 12 == bottom_detail.y_px
    assert {part.group_id for part in drawn} == {"exhibit:story"}

    # One rectangle: two hairlines at the plate's own bounds, then the key's own register.
    plate_parts = [part for part in lead_section.head if part.group_id == "exhibit:story"]
    # The plate's own hairlines are ink; a mat under a whole picture is a soft-tone box.
    rules = [part for part in plate_parts if part.type == "rule" and part.tone == "ink"]
    assert [(rule.x_px, rule.w_px) for rule in rules] == [(0, 646), (0, 646), (0, 646)]
    assert rules[0].y_px == anchor.y_px
    # Each frame takes its picture's own aspect (DK0471), so the plate's foot is the deeper
    # of the two columns, not the anchor's own bottom.
    plate_h = max(anchor.height_px, top_detail.height_px * 2 + 12)
    assert rules[1].y_px == anchor.y_px + plate_h - 1
    assert rules[2].y_px > rules[1].y_px

    # The numeral badges name the three frames in reading order.
    badges = [
        part.lines[0].text
        for part in lead_section.head
        if part.type == "text" and part.group_id == "exhibit:story"
    ]
    assert badges[:3] == ["1", "2", "3"]
    assert badges[3].startswith("[1-3] ")

    # The drawn registry: the body never prints a file the plate already drew.
    body_pictures = [
        part for item in lead_section.items for part in item.parts if part.type == "picture"
    ]
    assert body_pictures == []
    assert lead_section.finding is not None
    assert lead_section.finding.code == "exhibit.staged"
    assert lead_section.finding.params == {"trigger": "story", "images": 3}


def test_a_creator_suite_prints_a_plate_and_a_keyed_index() -> None:
    """Trigger B: three pictured items of one creator, and the register that names them.

    No text stands between the frames: the titles and lengths print in the register under
    the plate, one line each, with the badge number that matches the picture.
    """
    facts = dict(load_facts())
    ids = [feature.item_id for feature in _plan("reading").features[:3]]
    for number, item_id in enumerate(ids, start=1):
        facts[item_id] = facts[item_id].model_copy(
            update={
                "picture": _picture(number),
                "creator": Creator(creator_id="one-maker", name="One Maker"),
            }
        )
    exhibit = suite_exhibit(ids, facts)
    assert exhibit is not None
    assert exhibit.trigger == "creator"
    assert exhibit.item_ids == tuple(ids)

    head = suite_head(STYLE, cuts(), exhibit, facts, FRAME.content_px)
    pictures = [part for part in head if part.type == "picture"]
    assert [part.w_px for part in pictures] == [422, 212, 212]
    bottom = max(part.y_px for part in head if part.type == "rule")
    between = [part.lines[0].text for part in head if part.type == "text" and part.y_px < bottom]
    assert between == ["1", "2", "3"]
    index = [
        part.lines[0].text for part in head if part.type == "text" and part.item_id in set(ids)
    ]
    assert len(index) == 3
    assert index[0].startswith("[1] ")
    assert index[1].startswith("[2] ")
    assert index[2].startswith("[3] ")
    assert all(part.group_id for part in pictures)


@pytest.mark.parametrize("edition", ["quiet", "nopix"])
def test_a_picture_poor_day_stages_no_exhibit(edition: str) -> None:
    """The refusal control: the Exhibit declines cleanly and the fallback forms print."""
    built = _built(edition, dict(load_facts()))
    assert not [
        section for section in built if section.finding and section.finding.code == "exhibit.staged"
    ]


def _story_facts() -> dict[str, ItemFacts]:
    """A lead whose three undrawn stills earn one plate, with facts the key can repeat."""
    plan = _plan("reading")
    assert plan.lead is not None
    facts = dict(load_facts())
    cover = _picture(0)
    pictures = [_picture(n) for n in (1, 2, 3)]
    lead = facts[plan.lead]
    facts[plan.lead] = lead.model_copy(
        update={
            "picture": cover,
            # The heavy day's phone head runs tall: shorten nothing, let the plate pay.
            "deck": (lead.deck or "") * 4,
            "body": [
                *(BodyBlock(kind="image", picture=one) for one in pictures),
            ],
        }
    )
    return facts


def test_a_phone_story_plate_stays_inside_the_page() -> None:
    """A consumer-level red: the heavy day's phone p3 printed ink past the folio.

    The section head may be tall, but every primitive the plate emits must end inside the
    body box, above the folio. The phone's linearized frames must be cut to the room the
    head leaves, not to each picture's own aspect alone.
    """
    phone = next(one for one in STYLE.frames if one.frame_id == "phone")
    plan = compose(
        style=STYLE, plan=_plan("reading"), facts=_story_facts(), cuts=cuts(), frame_id="phone"
    )
    staged_pages = [
        page
        for page in plan.pages
        if any((part.group_id or "").startswith("exhibit:") for part in page.primitives)
    ]
    assert staged_pages, "the story earned no plate, so the geometry cannot be judged"
    bottom = phone.height_px - phone.margin_bottom_px
    over = [
        (page.n, part.type, part.y_px + part.h_px)
        for page in staged_pages
        for part in page.primitives
        if part.role != "folio" and part.y_px + part.h_px > bottom
    ]
    assert over == [], f"plate ink past the phone's body box ({bottom}): {over}"


def test_a_story_plate_keys_each_still_from_stated_facts() -> None:
    """One story's three badges need one keyed row, not invented per-frame captions.

    The row stands after the last frame. Its words are the story's own title, byline and
    length, keyed to badges 1-3; no prose stands between the pictures.
    """
    facts = _story_facts()
    built = _built("reading", facts)
    head = built[0].head
    pictures = [part for part in head if part.type == "picture"]
    assert len(pictures) == 3
    plate_bottom = max(part.y_px + part.height_px for part in head if part.type == "picture")
    staged_text = [
        part
        for part in head
        if part.type == "text" and part.group_id == "exhibit:story" and part.lines
    ]
    before = [part.lines[0].text for part in staged_text if part.y_px < plate_bottom]
    assert before == ["1", "2", "3"], "text fragments the visual field"
    after = [part for part in staged_text if part.y_px >= plate_bottom]
    assert len(after) == 1, f"expected one keyed row, got {len(after)}"
    keys = [line.text for part in after for line in part.lines]
    lead_id = _plan("reading").lead
    assert lead_id is not None
    lead = facts[lead_id]
    assert keys == [f"[1-3] {lead.title} · {lead.creator.name} · 16 min read"], (
        f"the key rail does not state the story's own facts: {keys}"
    )


def test_the_phone_linearizes_the_plate_in_reading_order() -> None:
    """390 px: the anchor at the column's width, then the two details side by side, then keys."""
    facts = dict(load_facts())
    ids = [feature.item_id for feature in _plan("reading").features[:3]]
    for number, item_id in enumerate(ids, start=1):
        facts[item_id] = facts[item_id].model_copy(
            update={
                "picture": _picture(number),
                "creator": Creator(creator_id="one-maker", name="One Maker"),
            }
        )
    exhibit = suite_exhibit(ids, facts)
    assert exhibit is not None
    phone = next(one for one in STYLE.frames if one.frame_id == "phone")

    head = suite_head(STYLE, cuts(), exhibit, facts, phone.content_px)
    pictures = [part for part in head if part.type == "picture"]
    anchor, left, right = pictures
    assert (anchor.x_px, anchor.w_px) == (0, phone.content_px)
    assert left.y_px == anchor.y_px + anchor.height_px + 12
    assert (left.x_px, right.x_px) == (0, left.w_px + 12)
    assert left.y_px == right.y_px
    plate_bottom = anchor.y_px + anchor.height_px + 12 + left.height_px
    index = [part for part in head if part.type == "text" and part.item_id in set(ids)]
    assert index and all(part.y_px > plate_bottom for part in index)
