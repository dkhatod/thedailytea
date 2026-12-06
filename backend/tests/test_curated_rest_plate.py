"""A rest page's plate is negotiated with its page, not printed at one column's width.

The 2 December night, a4 p17: the rest's one picture drew 247 px wide in a 646 px measure and
left 480 px of the page empty. The plate now runs the measure and stops where it would take
more than `beat.rest_plate_share` of the page's content height:

- a square still fills the measure and a tall one narrows to its height (the layout asks);
- the share is a style row: change only it and the width changes (the knob test);
- the phone frame takes the same rule from its own measure and height (the second consumer).
"""

from __future__ import annotations

import pytest

from app.curated.flow.furniture import breather
from app.curated.flow.furniture.breather import plate_width
from app.curated.styles import load_style

STYLE = load_style()


@pytest.fixture(autouse=True)
def _aspect(monkeypatch):
    """The still states its own aspect: the rule under test is the width, not the measuring."""
    monkeypatch.setattr(breather, "picture_aspect", lambda item: item)


def _still(aspect: float) -> float:
    return aspect


def _with_share(share: float):
    return STYLE.model_copy(
        update={"beat": STYLE.beat.model_copy(update={"rest_plate_share": share})}
    )


A4 = (646, 971)
PHONE = (342, 724)


def test_a_square_still_runs_the_measure_and_a_tall_one_narrows() -> None:
    assert plate_width(STYLE, _still(1.0), 247, A4) == 646
    assert plate_width(STYLE, _still(0.5), 247, A4) < 400


def test_a_wide_still_never_passes_the_measure() -> None:
    assert plate_width(STYLE, _still(2.0), 247, A4) == 646


def test_the_share_is_a_style_row() -> None:
    narrow = plate_width(_with_share(0.4), _still(0.8), 247, A4)
    wide = plate_width(_with_share(0.9), _still(0.8), 247, A4)
    assert narrow < wide


def test_the_phone_frame_takes_the_same_rule_from_its_own_page() -> None:
    assert plate_width(STYLE, _still(1.0), 342, PHONE) == 342
    assert plate_width(STYLE, _still(0.4), 342, PHONE) <= 342


def test_a_frame_that_states_no_page_keeps_the_column() -> None:
    assert plate_width(STYLE, _still(1.0), 247, None) == 247


def _with_bleed(share: float):
    return STYLE.model_copy(
        update={"beat": STYLE.beat.model_copy(update={"rest_plate_bleed_share": share})}
    )


TRIM_A4 = (794, 74, 107)
TRIM_PHONE = (390, 22, 60)


def test_a_wide_still_runs_to_the_trim_and_a_tall_one_keeps_its_air() -> None:
    """The picture alone breaks the margin, and only when it still stops inside the share."""
    assert breather.bleeds(STYLE, _still(1.0), A4, TRIM_A4)
    assert breather.bleeds(STYLE, _still(1.6), A4, TRIM_A4)
    assert not breather.bleeds(STYLE, _still(0.6), A4, TRIM_A4)


def test_the_bleed_is_a_style_row() -> None:
    """Knob test: only the row changes; 0 is the old paper (the plate stops at the measure)."""
    assert not breather.bleeds(_with_bleed(0.0), _still(1.6), A4, TRIM_A4)
    assert breather.bleeds(_with_bleed(0.95), _still(1.0), A4, TRIM_A4)
    assert not breather.bleeds(_with_bleed(0.5), _still(1.0), A4, TRIM_A4)


def test_the_phone_frame_bleeds_by_its_own_trim() -> None:
    """Second consumer: the phone's trim and measure decide, no number is restated."""
    assert breather.bleeds(STYLE, _still(1.0), PHONE, TRIM_PHONE)
    assert not breather.bleeds(STYLE, _still(1.0), PHONE, None)
