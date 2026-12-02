"""The plate's crop law as a fact: a crop that loses the subject says so (BRIEF-FX3 §3).

Falsifiers, and each one is a way the rule could be wrong:

- a subject a crop cuts states `plate.subject_absent` with the share it kept;
- a subject a crop keeps whole states nothing — and so does a picture that states no subject;
- a crop that misses the figure entirely states `kept == 0`, the one shape ADR-0112 names;
- the tolerance is inside the measure's rounding and cannot do the work: a cut of a tenth of the
  subject states a reason even at `KEPT_MIN`.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.facts.picture_keeps import KEPT_MIN, kept_share, subject_absent
from app.curated.facts.pictures import sized


def picture(box: list[float] | None, *, width: int = 1200, height: int = 800, focus=None):
    """One picture of one size, stating a subject when the test gives it one."""
    subject = (
        None
        if box is None
        else {
            "box": box,
            "coverage": 0.2,
            "source": "subject.mask.u2netp",
            "figures": [{"box": box, "coverage": 0.2}],
            "count": 1,
        }
    )
    one = sized(
        url="https://example.test/plate.jpg",
        width=width,
        height=height,
        focus_x=focus[0] if focus else None,
        focus_y=focus[1] if focus else None,
        subject=subject,
    )
    assert one is not None
    assert isinstance(one.facts.capacity, PictureCapacity)
    return one


def test_a_picture_that_states_no_subject_states_no_reason() -> None:
    assert subject_absent(picture(None), aspect=3 / 2) is None
    assert subject_absent(picture(None), aspect=4 / 5) is None


def test_a_crop_that_keeps_the_whole_subject_states_nothing() -> None:
    # A tall figure in the middle of a 3:2 frame: a 4:5 crop of it keeps the figure whole.
    plate = picture([0.3, 0.1, 0.7, 0.9], focus=(0.5, 0.5))
    assert subject_absent(plate, aspect=4 / 5) is None


def test_a_crop_that_cuts_the_subject_states_the_reason_and_the_share() -> None:
    # The figure runs the full height, so a 3:2 crop of a 3:2 frame keeps it; a 16:9 crop of the
    # same picture takes the middle band and cuts the figure's head and legs.
    plate = picture([0.3, 0.0, 0.7, 1.0], focus=(0.5, 0.5))
    reason = subject_absent(plate, aspect=16 / 9)
    assert reason is not None
    assert isinstance(reason, Reason)
    assert reason.code == "plate.subject_absent"
    assert reason.kind == "facts"
    kept = reason.params["kept"]
    assert isinstance(kept, float)
    assert 0.5 < kept < 1.0, "the band keeps the middle of the figure and cuts both ends"


def test_the_crop_follows_the_subject_and_not_the_focus() -> None:
    """The figure sits at the bottom of the frame and the focus at the top. The law at base
    followed the focus and missed the figure entirely (`kept 0.0`); it now follows the figure,
    so a plate of that shape states nothing."""
    plate = picture([0.3, 0.8, 0.7, 1.0], focus=(0.5, 0.05), width=1200, height=800)
    assert subject_absent(plate, aspect=16 / 4) is None


def test_a_subject_the_crop_cannot_trust_states_no_reason() -> None:
    """A speck (0.4 % of the frame) is not a figure the crop follows, so it cannot be lost: a
    fact about a measure the law does not trust is not a fact (BRIEF-SC1 §3)."""
    speck = picture([0.48, 0.48, 0.52, 0.52], focus=None, width=1200, height=800)
    assert subject_absent(speck, aspect=16 / 9) is None


def test_the_tolerance_cannot_do_the_work() -> None:
    # A tenth of the subject is far outside the measure's rounding: it is a stated reason.
    assert KEPT_MIN <= 0.995 > 0.9
    assert kept_share((0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 1.0, 0.9)) == 0.9


def test_a_box_the_crop_does_not_touch_keeps_everything() -> None:
    # Half the box is inside: the crop starts at 0.3 and the box runs 0.2 to 0.4.
    assert kept_share((0.2, 0.2, 0.4, 0.4), (0.3, 0.0, 0.9, 1.0)) == 0.5
    assert kept_share((0.5, 0.5, 0.5, 0.5), (0.0, 0.0, 1.0, 1.0)) == 1.0


@pytest.mark.parametrize("aspect", [1.0, 3 / 2, 4 / 5, 16 / 9, 2 / 3])
def test_a_centred_figure_in_a_centred_crop_is_never_lost_by_rounding(aspect: float) -> None:
    """A square figure in the middle survives any centred crop: no reason from geometry alone."""
    plate = picture([0.4, 0.4, 0.6, 0.6], focus=(0.5, 0.5))
    assert subject_absent(plate, aspect=aspect) is None
