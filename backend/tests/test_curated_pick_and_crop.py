"""The printed plate's crop centre: the subject when the crop law trusts it, else the detail.

`flow/pick_and_crop` is the path a reader actually sees (the type column covers its box from the
window `visible_share` names, at `Crop.focal`). SC1 makes that centre obey the same trust the crop
law states (`facts.picture_crop.subject_trust`): a game frame's HUD, a screenshot's text line or a
logotype's glyph is not a figure, so the reader's crop is not zoomed onto it.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Box
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.type_ground import visible_share
from app.curated.facts.pictures import sized
from app.curated.flow.pick_and_crop import _focal, whole_fit, whole_fit_scale


def picture(*, subject: list[float] | None, focus: tuple[float, float] | None, size=(1200, 800)):
    one = sized(
        url="https://example.test/frame.jpg",
        width=size[0],
        height=size[1],
        focus_x=focus[0] if focus else None,
        focus_y=focus[1] if focus else None,
        subject=None
        if subject is None
        else {
            "box": subject,
            "coverage": 0.2,
            "source": "subject.mask.u2netp",
            "figures": [{"box": subject, "coverage": 0.2}],
            "count": 1,
        },
    )
    assert one is not None
    return one


def test_a_trusted_subject_is_the_crop_centre() -> None:
    x, y = _focal(picture(subject=[0.2, 0.2, 0.4, 0.6], focus=(0.9, 0.1)))
    assert round(x, 6) == 0.3
    assert round(y, 6) == 0.4


def test_an_untrusted_speck_is_not_the_crop_centre() -> None:
    """A 0.002 sign in the corner is not a figure: the crop centres on the measured focus."""
    speck = picture(subject=[0.48, 0.48, 0.52, 0.52], focus=(0.8, 0.2))
    assert _focal(speck) == (0.8, 0.2)


def test_a_picture_with_no_facts_centres() -> None:
    assert _focal(picture(subject=None, focus=None, size=(None, None))) == (0.5, 0.5)


def test_a_whole_fit_picture_takes_its_own_rectangle_inside_the_slot() -> None:
    """A card whose two headline lines no 4:5 crop keeps prints at its own proportion (1024x576
    inside a 400x500 slot), hung high, and the spare paper is stated, not hidden."""
    card = sized(
        url="https://example.test/card.png",
        width=1024,
        height=576,
        subject={"box": [0.0, 0.24, 0.95, 0.67], "coverage": 0.3, "source": "subject.mask.u2netp"},
        baked_text=[[0.05, 0.27, 0.62, 0.38], [0.05, 0.40, 0.6, 0.5]],
    )
    assert card is not None
    fit = whole_fit(card, Box(100, 200, 400, 500))
    assert fit is not None
    x, y, w, h = fit.box
    assert x == 100 and w == 400
    assert h == round(400 / (1024 / 576)), "the picture keeps its own proportion inside the slot"
    assert 200 < y < 200 + (500 - h), "hung high in the slot: the spare pools at its foot"
    assert fit.air.code == "art.picture.whole_fit"
    assert fit.air.params["axis"] == "height"
    assert fit.air.params["spare_px"] == 500 - h
    assert fit.air.params["why"] == "word_cut", "the plate cuts a word: the sharper why"


def test_a_picture_that_may_be_cropped_has_no_whole_fit() -> None:
    assert whole_fit(picture(subject=[0.2, 0.2, 0.4, 0.6], focus=None), Box(0, 0, 400, 400)) is None


def test_a_whole_fit_picture_that_states_no_pixels_keeps_the_slot() -> None:
    """Nobody invents a proportion for a file that states none."""
    card = picture(subject=None, focus=None, size=(None, None))
    assert whole_fit(card, Box(0, 0, 400, 400)) is None


# --- the known answer: a synthetic plate, hand-placed words, both conventions (D142) ---------
#
# `visible_share` and the SC1b falsifier disagreed about what a slot's four numbers mean for a
# release, and no test asked a picture whose answer was known by hand. This is that test: the
# picture states its own pixels (1200x800) and its lettering at shares anyone can check, and the
# window a `cover` crop shows is arithmetic.

#: Two words a wide crop keeps and a tall one does not, placed by hand in the frame.
INSIDE = [0.30, 0.05, 0.70, 0.35]
OUTSIDE = [0.02, 0.55, 0.20, 0.95]


def _lettered() -> Picture:
    """A 1200x800 card with one word the tall slot keeps and one it cuts."""
    card = sized(
        url="https://example.test/lettered.jpg",
        width=1200,
        height=800,
        subject={"box": [0.30, 0.05, 0.70, 0.35], "coverage": 0.1, "source": "subject.mask.u2netp"},
        baked_text=[INSIDE, OUTSIDE],
    )
    assert card is not None
    return card


def test_the_reader_s_window_is_the_one_handed_arithmetic_states() -> None:
    """400x500 at 1200x800: `cover` scales by 500/800 = 0.625, so it shows 640x800 of the frame.

    640/1200 = 0.5333 of the width, all of the height, centred: x from 0.2333 to 0.7667.
    """
    window = visible_share(_lettered(), Box(100, 200, 400, 500))
    assert window == pytest.approx((0.2333, 0.0, 0.7667, 1.0), abs=1e-4)


def test_a_slots_origin_does_not_move_the_window_only_its_size() -> None:
    """`(left, top, WIDTH, HEIGHT)` (`type_ground.py:87`): the two origins give one window.

    The falsifier passed `(left, top, RIGHT, BOTTOM)` for a release, which read a 400x500 slot as
    500x700 and called 13 of 14 plates red. This is the lock on the convention.
    """
    card = _lettered()
    same = visible_share(card, Box(100, 200, 400, 500))
    assert visible_share(card, Box(900, 700, 400, 500)) == same
    wrong = visible_share(card, Box(100, 200, 500, 700))
    assert wrong != same, "right/bottom is a different box, and it is not the convention"


def test_a_tall_slot_cuts_the_word_and_a_wide_slot_keeps_it() -> None:
    """One slot that cuts (whole fit, `why="word_cut"`), one that does not (the page may crop)."""
    card = _lettered()
    tall = whole_fit(card, Box(100, 200, 400, 500))
    assert tall is not None, "the tall window shows x 0.2333..0.7667 and the word starts at 0.02"
    assert tall.air.params["why"] == "word_cut"
    assert whole_fit(card, Box(100, 200, 600, 400)) is None, "600x400 shows the whole frame"


def test_the_whole_fit_callers_all_ask_the_same_question() -> None:
    """One helper, three builders: a form-built plate and a body plate answer alike (SC1b/4)."""
    card = _lettered()
    before = stated((1200, 800), (400, 500))
    box, scale = whole_fit_scale(card, Box(100, 200, 400, 500), before)
    drawn_h = round(400 / 1.5)
    # The optical centre is a share of the spare, not the slot's top edge: 45 % of 500 - drawn_h.
    assert box == Box(100, 200 + round((500 - drawn_h) * 0.45), 400, drawn_h)
    assert scale.fit == "whole"
    whole = whole_fit(card, Box(100, 200, 400, 500))
    assert whole is not None, "the tall slot is the whole-fit case under test"
    assert scale.reasons == (*before.reasons, whole.air)
    kept, same = whole_fit_scale(card, Box(100, 200, 600, 400), before)
    assert kept == Box(100, 200, 600, 400) and same is before
