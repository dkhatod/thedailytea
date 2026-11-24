"""The lead opener's style data: the picture by its shape, and the rail beside it (§5, §5a).

`flow.js`'s `leadHead` prints the lead's words and then a row under them: the picture on the
left and the margin notes in a rail on the right. The numbers are the style's, not the
composer's — the picture starts at 352 px when wide, 290 when square and 230 when tall, and
moves a quarter of itself each edition scale step; the row sits 24 px under the deck; a note
in a rail is 12 px above its rule, and the first note of a rail prints no rule at all
(`edition.html` `.lead-row`, `.rail`).

Placing the rail is `sections`'s (page kit §7.2). This file pins the data it reads, so a
number that moves in `blocks.json` fails here and not on a page.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.facts import ItemFacts
from app.curated.dev.review import build_real_bundles, real_day_plans
from app.curated.flow.block_layout import render
from app.curated.flow.blocks import BlockContext, Part
from app.curated.flow.book import RUNNING_HEAD_GROUP
from app.curated.flow.pieces import item_words
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import load_facts

#: The block that draws the lead's head for a picture of each shape, and its drawn width.
#: `flow.js`: `base = r > 1 ? 230 : r === 1 ? 290 : 352`, where `r` is height over width.
SHAPES = {
    "lead-head": (352, "3:2"),
    "lead-head-square": (290, "1:1"),
    "lead-head-tall": (230, "2:3"),
}


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(a_frame for a_frame in style().frames if a_frame.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def _item(aspect: str) -> ItemFacts:
    """A real item with a picture of `aspect`, so the block draws a picture."""
    return next(
        item
        for item in load_facts().values()
        if item.picture is not None and item.picture.aspect == aspect
    )


def _head(block: str, aspect: str, scale: float = 0.0, *, deck: str | None = None) -> list[Part]:
    item = _item(aspect)
    if deck is not None:
        item = item.model_copy(update={"deck": deck})
    return render(
        style(),
        block,
        BlockContext(values=item_words(style(), item), item=item, scale=scale),
        frame().content_px,
        cuts(),
    )


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_starts_at_the_width_its_shape_gives_it(
    block: str, shape: tuple[int, str]
) -> None:
    """§5a: 352 px when wide, 290 when square, 230 when tall, and 24 px under the deck."""
    base, aspect = shape
    parts = _head(block, aspect)
    picture = next(part for part in parts if part.type == "picture")
    assert picture.w_px == base
    words = max(
        (part for part in parts if part.type == "text"), key=lambda part: part.y_px + part.height_px
    )
    assert picture.y_px - (words.y_px + words.height_px) == 24, "`.lead-row{margin-top:24px}`"


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_a_present_deck_is_twenty_four_px_above_the_picture(
    block: str, shape: tuple[int, str]
) -> None:
    parts = _head(block, shape[1], deck="A factual deck.")
    deck = next(part for part in parts if part.role == "deck")
    picture = next(part for part in parts if part.type == "picture")
    assert picture.y_px - deck.y_px - deck.height_px == 24


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_moves_a_quarter_each_scale_step(
    block: str, shape: tuple[int, str]
) -> None:
    """§7.5 step 3 in the lead's own head: `base * (1 + 0.25 * g)`, inside the 430 px cap."""
    base, aspect = shape

    def width(scale: float) -> int:
        return next(part.w_px for part in _head(block, aspect, scale) if part.type == "picture")

    assert width(0.5) == round(base * 1.125)
    assert width(-0.5) == round(base * 0.875)
    assert width(1) == min(round(base * 1.25), 430)
    assert width(-1) == round(base * 0.75), "a quarter narrower, and no narrower (§5a)"


def _rail(opened: bool) -> list[Part]:
    return render(
        style(),
        "lead-rail",
        BlockContext(
            values={
                "note.n": "1",
                "note.sentence": "It runs long.",
                "note.control": "Set by: length",
            },
            open=opened,
        ),
        frame().columns_px[0],
        cuts(),
    )


def test_a_rail_is_a_note_twelve_px_above_its_rule() -> None:
    """`.rail{gap:12px}`: the note after the first is 12 px above its own rule."""
    parts = _rail(opened=False)
    rule = next(part for part in parts if part.type == "rule")
    assert rule.y_px == 12
    assert rule.w_px == frame().columns_px[0], "the rule spans the rail"


def test_the_first_note_of_a_rail_prints_no_rule() -> None:
    """`.lead-row .rail .note:first-child{border-top:0;padding-top:0}` — the opener's own note."""
    parts = _rail(opened=True)
    assert not [part for part in parts if part.type == "rule"]
    assert min(part.y_px for part in parts) == 0, "it starts at the rail's top, not 12 down"


def _ink_past_the_foot(frame: dict, page: dict) -> list[tuple[str, int]]:
    """The page's ink past its content foot, with margin furniture excluded.

    The folio and the running head are the frame's furniture: they stand in the margins by
    design. A cover is a furniture page, not the flow this invariant governs.
    """
    if page.get("role") != "body":
        return []
    bottom = frame["height_px"] - frame["margin_bottom_px"]
    return [
        (part["role"], part["y_px"] + part["h_px"] - bottom)
        for part in page["primitives"]
        if part.get("role") != "folio"
        and part.get("group_id") != RUNNING_HEAD_GROUP
        and part["y_px"] + part["h_px"] > bottom
    ]


@pytest.mark.parametrize("frame_id", ["phone", "a4"])
def test_no_desk_page_prints_ink_past_the_content_foot(frame_id: str) -> None:
    """Every desk page's body ink ends above the folio's margin (A1's own boundary)."""
    bundles = build_real_bundles()
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    over: list[tuple[str, int, int]] = []
    for name, bundle in bundles.items():
        if not name.endswith("-desks"):
            continue
        for drawn in bundle["frames"]:
            if drawn["frame"]["frame_id"] != frame_id or drawn["plan"] is None:
                continue
            for page in drawn["plan"]["pages"]:
                past = _ink_past_the_foot(drawn["frame"], page)
                if past:
                    over.append((name, page["n"], max(deep for _, deep in past)))
    assert over == [], f"{frame_id} desk pages print past the content foot: {over}"


def test_the_phone_lead_body_stays_above_the_folio() -> None:
    """The live lead's first preview never prints across the running folio.

    Fair made the lead long, so its preview moved off the phone's front grid onto the lead's
    own opener (§5a: preview to an honest break, then jump to the back). The invariant is the
    line's place, not the page it landed on: find the lead by the item the cover prints and
    read the first page that previews it. A missing preview or a line in the folio fails here.
    """
    bundle = build_real_bundles().get("live-2026-11-16-desks")
    if bundle is None:
        pytest.skip("the captured corpus is not in this checkout")
    drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == "phone")
    plan = drawn["plan"]
    cover = next(one for one in plan["pages"] if one["n"] == 1)
    lead_id = next(one["item_id"] for one in cover["primitives"] if one.get("item_id"))
    openers = [
        one
        for one in plan["pages"]
        if any(
            part.get("role") == "body" and part.get("item_id") == lead_id
            for part in one["primitives"]
        )
    ]
    assert openers, "the lead's first preview line is missing"
    page = openers[0]
    lines = [
        one
        for one in page["primitives"]
        if one.get("role") == "body" and one.get("item_id") == lead_id
    ]
    bottom = drawn["frame"]["height_px"] - drawn["frame"]["margin_bottom_px"]
    deepest = max(one["y_px"] + one["h_px"] for one in lines)
    assert deepest <= bottom, (
        f"the lead body line ends at {deepest}, past the content foot {bottom}"
    )
    source = next(
        item
        for name, _plan, pool in real_day_plans()
        if name == "live-2026-11-16-desks"
        for item in pool
        if item.item_id == lead_id
    )

    # Stories7's story grouping gives the lead its own front page and starts its body on the
    # next one, so the head is no longer on the page that previews the body (live phone: title
    # on p10, body on p11). The law is the words, not the page: the page that prints the lead's
    # title must print the whole title and deck.
    def _head_text(part):
        return " ".join(line["text"] for line in part.get("lines", []))

    head = next(
        one
        for one in plan["pages"]
        if any(
            part.get("role") == "title" and _head_text(part).replace("- ", "-") == source.title
            for part in one["primitives"]
        )
        and any(
            part.get("role") == "deck" and _head_text(part).strip() for part in one["primitives"]
        )
    )
    printed = {
        role: " ".join(_head_text(part) for part in head["primitives"] if part.get("role") == role)
        for role in ("title", "deck")
    }
    # A line break after a hyphen adds a space the source did not state.
    words = {role: text.replace("- ", "-") for role, text in printed.items()}
    assert words["title"] == source.title, "the head must keep its own title"
    assert words["deck"] == (source.deck or ""), "the head must keep every word of its own deck"
