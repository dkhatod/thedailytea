"""The printed plate's crop centre: the subject when the crop law trusts it, else the detail.

`flow/pick_and_crop` is the path a reader actually sees (the type column covers its box from the
window `visible_share` names, at `Crop.focal`). SC1 makes that centre obey the same trust the crop
law states (`facts.picture_crop.subject_trust`): a game frame's HUD, a screenshot's text line or a
logotype's glyph is not a figure, so the reader's crop is not zoomed onto it.
"""

from __future__ import annotations

from app.curated.facts.pictures import sized
from app.curated.flow.pick_and_crop import _focal, whole_fit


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
    fit = whole_fit(card, (100, 200, 400, 500))
    assert fit is not None
    x, y, w, h = fit.box
    assert x == 100 and w == 400
    assert h == round(400 / (1024 / 576)), "the picture keeps its own proportion inside the slot"
    assert 200 < y < 200 + (500 - h), "hung high in the slot: the spare pools at its foot"
    assert fit.air.code == "art.picture.whole_fit"
    assert fit.air.params["axis"] == "height"
    assert fit.air.params["spare_px"] == 500 - h
    assert fit.air.params["why"] == "word_cut", "the plate cuts a word: the sharper of the two why values"


def test_a_picture_that_may_be_cropped_has_no_whole_fit() -> None:
    assert whole_fit(picture(subject=[0.2, 0.2, 0.4, 0.6], focus=None), (0, 0, 400, 400)) is None


def test_a_whole_fit_picture_that_states_no_pixels_keeps_the_slot() -> None:
    """Nobody invents a proportion for a file that states none."""
    card = picture(subject=None, focus=None, size=(None, None))
    assert whole_fit(card, (0, 0, 400, 400)) is None
