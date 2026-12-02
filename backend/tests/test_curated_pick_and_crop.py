"""The printed plate's crop centre: the subject when the crop law trusts it, else the detail.

`flow/pick_and_crop` is the path a reader actually sees (the type column covers its box from the
window `visible_share` names, at `Crop.focal`). SC1 makes that centre obey the same trust the crop
law states (`facts.picture_crop.subject_trust`): a game frame's HUD, a screenshot's text line or a
logotype's glyph is not a figure, so the reader's crop is not zoomed onto it.
"""

from __future__ import annotations

from app.curated.facts.pictures import sized
from app.curated.flow.pick_and_crop import _focal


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
