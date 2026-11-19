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
from app.curated.contracts.facts import BodyBlock, Creator, Picture
from app.curated.flow import sections
from app.curated.flow.exhibit import suite_exhibit, suite_head
from app.curated.flow.pieces import src_key
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in STYLE.fonts.values()}


def _plan(name: str) -> EditorialPlan:
    return next(one for one in load_editions() if one.edition_id == EDITIONS[name])


def _picture(n: int) -> Picture:
    return Picture(url=f"https://example.com/exhibit-{n}.jpg", px_w=1200, px_h=800, aspect="3:2")


def _built(edition: str, facts) -> list[sections.Section]:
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
    assert (anchor.w_px, anchor.x_px) == (422, 0)
    assert anchor.height_px > top_detail.height_px
    assert (top_detail.w_px, top_detail.x_px) == (212, 434)
    assert bottom_detail.x_px == 434
    assert top_detail.y_px + top_detail.height_px + 12 == bottom_detail.y_px
    assert {part.group_id for part in drawn} == {"exhibit:story"}

    # One rectangle: two hairlines across the content measure, at the plate's own bounds.
    plate_parts = [part for part in lead_section.head if part.group_id == "exhibit:story"]
    rules = [part for part in plate_parts if part.type == "rule"]
    assert [(rule.x_px, rule.w_px) for rule in rules] == [(0, 646), (0, 646)]
    assert rules[0].y_px == anchor.y_px
    assert rules[1].y_px == anchor.y_px + anchor.height_px - 1

    # The numeral badges name the three frames in reading order.
    badges = [
        part.lines[0].text
        for part in lead_section.head
        if part.type == "text" and part.group_id == "exhibit:story"
    ]
    assert badges == ["1", "2", "3"]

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
