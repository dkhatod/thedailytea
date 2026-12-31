"""A type-led feature page may print its still trim to trim: the cinema card (DK0556).

`FeatureSpec.card_trim_bleed` is a desk row. On: the card runs the sheet's width at its own
shape and the title takes the room left down to its floor. Off: the framed card the page always
printed. The refusal is stated when the title cannot hold its phrase in the room left.
"""

from __future__ import annotations

from typing import Any

from tests.test_curated_screen_print import (
    FORM_DESK,
    _feature_page,
    _laddered,
    _paper,
    walled_style,
)


def _card(paper) -> Any:
    return next(
        one
        for one in _feature_page(paper).primitives
        if one.type == "picture" and str(one.group_id or "").startswith("feature:")
    )


def _frame_of(*desks):
    return next(one for one in walled_style(*desks).frames if one.frame_id == "a4")


def test_parameter_a_desk_row_sends_the_type_led_card_trim_to_trim() -> None:
    tape = _laddered(6)
    framed = _card(_paper(tape, desks=(FORM_DESK,)))
    row = {**FORM_DESK, "feature": {**FORM_DESK["feature"], "card_trim_bleed": True}}
    cinema_paper = _paper(tape, desks=(row,))
    cinema = _card(cinema_paper)
    frame = _frame_of(row)
    assert (cinema.x_px, cinema.y_px, cinema.w_px) == (0, 0, frame.width_px)
    assert cinema.w_px * cinema.h_px > 1.4 * framed.w_px * framed.h_px, (
        "the row did not give the picture the sheet"
    )
    assert not [one for one in cinema_paper.findings if one.code == "feature.card_bleed_refused"], (
        "the title held its phrase in the room left"
    )
    # Off is the old paper, byte for byte: the same card, the same place.
    again = _card(_paper(tape, desks=(FORM_DESK,)))
    assert (again.x_px, again.y_px, again.w_px, again.h_px) == (
        framed.x_px,
        framed.y_px,
        framed.w_px,
        framed.h_px,
    )


def test_the_refusal_states_why_and_keeps_the_framed_card() -> None:
    """A title too long to hold its phrase beside a trim-wide card is refused it, and says why."""
    long = " ".join(f"word{n}" for n in range(60))
    tape = [one.model_copy(update={"title": long}) for one in _laddered(6)]
    feature = {**FORM_DESK["feature"], "card_trim_bleed": True, "title_floor_px": 70}
    row = {**FORM_DESK, "feature": feature}
    paper = _paper(tape, desks=(row,))
    refused = [
        one for one in _feature_page(paper).reasons if one.code == "feature.card_bleed_refused"
    ]
    assert refused, "a card that left the title no room must say so"
    assert {"card_h_px", "room_px", "floor_px"} <= set(refused[0].params)
    frame = _frame_of(row)
    assert _card(paper).w_px < frame.width_px, "the refused card is the framed one"


def test_a_long_title_and_standfirst_never_cross_on_the_phone_feature() -> None:
    """The title box uses the drawn line height, and the whole standfirst clears it."""
    from app.curated.flow.book import cuts_for
    from app.curated.flow.feature_page import feature_page

    style = walled_style(FORM_DESK)
    frame = next(one for one in style.frames if one.frame_id == "phone")
    tape = _laddered(4)
    title = "Inside the Life of a Creative Who Downsized to a Compact Melbourne Apartment"
    brief = (
        "After a lifetime of living in houses, Melbourne photographer, writer and creative "
        "Eryca Green discovered an unexpected sense of freedom in downsizing apartments."
    )
    tape[0] = tape[0].model_copy(update={"title": title, "brief": brief, "deck": brief})
    record = style.desk_row("clips")
    assert record is not None and record.feature is not None
    drawn = feature_page(
        style,
        {one.item_id: one for one in tape},
        [one.item_id for one in tape],
        frame=frame,
        spec=record.feature,
        cuts=cuts_for(style),
        desk_id="clips",
    )
    title_part = next(one for one in drawn.primitives if one.role == "title")
    deck_part = next(one for one in drawn.primitives if one.role == "deck")
    assert title_part.line_px is not None and deck_part.line_px is not None
    title_bottom = title_part.y_px + round(title_part.line_px * len(title_part.lines))
    assert title_part.h_px >= round(title_part.line_px * len(title_part.lines))
    assert deck_part.y_px >= title_bottom
    assert " ".join(line.text for line in deck_part.lines) == " ".join(brief.split())
    assert deck_part.y_px + round(deck_part.line_px * len(deck_part.lines)) <= (
        frame.height_px - frame.margin_bottom_px
    )
