"""The edition-wide scale: pictures a step larger or smaller, previews a paragraph (page kit §7.5).

`flow.js`'s step 3 tries five settings of one number `g` and keeps the edition with the least
empty space, the smallest change winning a tie. The number moves what a picture may grow by
(the lead's picture, a notice's) and how many paragraphs a preview prints. This file pins the
two halves: the number reaching a picture, and the book choosing the setting.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.flow import compose
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.column_items import item_words
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.curated_picture_fixtures import drawn_picture


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(f for f in style().frames if f.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


@cache
def facts() -> Any:
    return load_facts()


def lead_picture_width(scale: float) -> int:
    """The lead's picture width at one edition scale, off the rendered head."""
    item = facts()[next(e for e in load_editions() if e.edition_id == EDITIONS["morning"]).lead]
    parts = render(
        style(),
        "lead-head",
        BlockContext(values=item_words(style(), item), item=item, scale=scale),
        frame().content_px,
        cuts(),
    )
    picture = next(part for part in parts if part.type == "picture")
    return picture.w_px


def test_a_picture_grows_a_step_with_the_edition_scale() -> None:
    """§7.5 step 3: the lead's picture is its ideal width at 0, a step larger at +1, smaller at -1.

    flow.js: `make(round(base * (1 + 0.25 * g)))` on the lead's picture, so one step of the
    scale moves it by a quarter, and the block's own slot limits still hold.
    """
    assert lead_picture_width(0) == 352
    assert lead_picture_width(1) == 440 - 10, "a quarter wider, inside the slot's 430 px limit"
    assert lead_picture_width(-1) == 264


def test_the_composed_lead_head_prints_its_picture_at_the_edition_scale() -> None:
    """The scale a block is rendered at is the one the edition kept, on every head.

    A picture scales only when the scale reaches the block that draws it. The book chose a
    setting and the preview honoured it while the lead's head did not: `_context` rendered
    every head at 0, so the picture stayed 352 px at +1 where the browser drew it 430. At +1
    the picture is already past what its kind may grow to, so no other move can hide the
    difference: what the plan prints is what the scale drew, or the scale never arrived.

    The opener prints a picture only when the spread has one for it (the cover shows the
    lead's own, §8.0), so this composes the lead with a second picture in its body and asks
    the scale of that one.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow import book

    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS["morning"])
    lead = facts()[plan_ed.lead]
    with_second = lead.model_copy(
        update={
            "body": [
                *lead.body,
                BodyBlock(
                    kind="image",
                    picture=drawn_picture(url="https://example.test/second.jpg", aspect="3:2"),
                ),
            ]
        }
    )
    made = {**facts(), lead.item_id: with_second}
    plan = book._compose_at(style(), plan_ed, made, book.cuts_for(style()), frame(), 1.0)
    page = next(page for page in plan.pages if page.role == "body")
    picture = next(
        p
        for p in page.primitives
        if p.type == "picture" and p.x_px == frame().margin_left_px and p.y_px < 400
    )
    assert picture.src == "https://example.test/second.jpg", "the opener takes the second picture"
    assert picture.w_px == lead_picture_width(1.0) == 430


def test_a_column_picture_does_not_move_with_the_scale() -> None:
    """A picture the size of its column is the column's width, whatever the scale.

    flow.js draws an article's column picture at `COL` and a card's at the card's width; only
    a picture in a head (or a card's side picture) takes the scale, so a column picture that
    grew would be wider than the column it stands in.
    """
    item = facts()[
        next(e for e in load_editions() if e.edition_id == EDITIONS["reading"]).features[2].item_id
    ]
    widths = {
        scale: next(
            part.w_px
            for part in render(
                style(),
                "column-picture",
                BlockContext(values=item_words(style(), item), item=item, scale=scale),
                frame().columns_px[0],
                cuts(),
            )
            if part.type == "picture"
        )
        for scale in (-1, 0, 1)
    }
    assert set(widths.values()) == {frame().columns_px[0]}, widths


def composed(edition: str) -> PagePlan:
    plan = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    return compose(style=style(), plan=plan, facts=facts(), frame_id="a4")


def costs(edition: str) -> dict[float, tuple[float, int]]:
    """What each scale step costs this edition, and how many pages it prints."""
    from app.curated.flow import book

    plan = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    tables = book.cuts_for(style())
    out: dict[float, tuple[float, int]] = {}
    for step in style().fit.scale_steps:
        composed_at = book._compose_at(style(), plan, facts(), tables, frame(), step)
        out[step] = (book._cost(composed_at, step, style(), frame()), len(composed_at.pages))
    return out


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_the_book_keeps_the_cheapest_scale(edition: str) -> None:
    """§7.5 step 3: five settings are tried and the cheapest is kept, and the plan says which.

    The record is what the reader's "show fit" panel prints, so a plan that does not say its
    scale cannot explain its own pages. Falsifier: a step whose cost is lower than the kept
    one's, for any edition.
    """
    plan = composed(edition)
    cheap = costs(edition)
    assert plan.scale_step in cheap, plan.scale_step
    kept = cheap[plan.scale_step][0]
    dearer = {step: cost for step, (cost, _pages) in cheap.items() if cost < kept}
    assert not dearer, f"{edition}: kept {plan.scale_step} at {kept}, cheaper {dearer}"


def test_a_cheaper_setting_is_kept_even_when_it_prints_the_same_pages() -> None:
    """§7.5 step 3: the setting is the least empty edition, not the page count.

    A step does not have to remove a page to be the one kept: an edition that prints the same
    pages at every setting is still composed at the setting that leaves the least white
    space. The search is what turns "the pages are empty at the drawn size" into a setting,
    so a book that always kept 0 would be ignoring the move it exists for.
    """
    same: dict[str, dict[float, tuple[float, int]]] = {}
    for edition in sorted(EDITIONS):
        cheap = costs(edition)
        if len({count for _cost, count in cheap.values()}) == 1:
            same[edition] = cheap
    assert same, "at least one edition keeps its page count at every setting"
    for edition, cheap in same.items():
        assert composed(edition).scale_step == min(cheap, key=lambda step: cheap[step][0]), cheap
    # And the search can pick a setting other than the drawn size. After the owner's
    # once-per-spread decision no edition keeps its page count *and* moves its scale, so this
    # asks any edition at all: morning's previews and heavier art win at -1.
    assert any(composed(edition).scale_step != 0.0 for edition in sorted(EDITIONS)), (
        "the drawn size is the least empty edition everywhere"
    )
