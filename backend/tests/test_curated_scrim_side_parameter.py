"""The scrim's stated side is data: one row moves the burn, and a second host takes it too.

`top` is a new stated side of the scrim (art call D245: the masthead's ground is a burn across the
top band, not a patch box). `land.sh` asks a new form capability for a parameter and a second consumer,
and both are small fast units here, on the real sampler and the real judge:

- **parameter**: change only `scrim_side` on the row (`left` -> `top`) and the ground the legibility
  sampler reads under the same run moves — the burn's densest part now sits under the letters.
- **second consumer**: a *second host* — a YouTube feature's title on its still — states
  `scrim_side: "top"` in data only, and its run clears 4.5:1 on the composited ground where the
  same run without the burn would not.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.common import Box as Paper
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.type_ground import samples_under
from tests.test_curated_critic_art import _codes, _with_picture
from tests.test_curated_critic_fixture import COLS, TOP, page, picture, text, world_of

#: The run the two sides are measured under: a title lying across a still's top band.
RUN = (COLS[0], TOP + 40, 300, 60)
#: The picture's box: the still the title stands on.
BOX = (COLS[0], TOP, 646, 400)


def _picture() -> Any:
    """The probe's measured picture (a dark still with quiet cells and a night tone)."""
    pool = _with_picture(dark=True)
    return pool["a1"].picture


def test_parameter_the_scrim_side_row_moves_the_burn() -> None:
    """One row (`left` -> `top`) moves where the ground is densest under the same run."""
    art = _picture()
    facts = of(art)
    night = facts.palette.night if facts.palette is not None else "#0b0d12"
    band = Paper(BOX[0], BOX[1], BOX[2], BOX[3])
    left = samples_under(art, band, RUN, scrim_px=260, core_px=200, side="left", night=night)
    burn = samples_under(art, band, RUN, scrim_px=260, core_px=200, side="top", night=night)
    assert left and burn, "the sampler reads the measured cells"
    assert left != burn, "the stated side moves the burn across the same run"

    # And the row is the only change: the same side twice is the same ground.
    again = samples_under(art, band, RUN, scrim_px=260, core_px=200, side="top", night=night)
    assert burn == again


def _still_and_title(**marks: Any) -> tuple[Primitive, Primitive]:
    still = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    title = text(COLS[0], TOP + 40, w=300, h=60, role="title", size=48).model_copy(
        update={
            "form": FormMarks(route_id="feature", form="feature", ink="#f4f1e8", **marks),
        }
    )
    return still, title


def test_second_consumer_a_title_on_a_still_takes_the_top_burn() -> None:
    """A second host (a YouTube feature's title on its still) states the burn in data only.

    The same page without the row's burn is the negative control: the title is on a pale patch of
    the still and fails; with `scrim_side: "top"` stated the composited ground clears 4.5:1.
    """
    pale = _with_picture(dark=False)

    still, title = _still_and_title()
    without = world_of([page(1, [still, title])], facts=pale)
    assert "legible.below_floor" in _codes(without, "legible"), (
        "the control: without a burn the title stands on the still's pale patch"
    )

    burned_still, burned_title = _still_and_title(scrim_px=260, scrim_core_px=200, scrim_side="top")
    with_burn = world_of([page(1, [burned_still, burned_title])], facts=pale)
    assert "legible.below_floor" not in _codes(with_burn, "legible"), (
        "the burn is the row's own statement: the title clears its floor"
    )
