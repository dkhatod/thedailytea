"""Type in depth, judged: a figure may cross a title, never swallow it; alpha is measured drawn.

Two owner rules from D217, each with a falsifier on a hand-built page:

* the cut-out above a title may cover at most `art.title_cover_share` of the title's box
  (`depth.title_covered`), so the masthead stays readable under the figure (cover A);
* a run's contrast is measured on the ink the reader **draws** — an alpha or an overprint
  changes it, and a judge that measured the stated hex would pass a run nobody can read.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_draw import Clip, Filter, ShapeGeometry
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.type_ground import printed_ink
from tests.test_curated_critic_art import _codes, _with_picture
from tests.test_curated_critic_fixture import COLS, TOP, page, picture, text, world_of

#: A title big enough to read and small enough to cover: 300 x 60 px.
TITLE = (COLS[0], TOP, 300, 60)


def _title(**extra: Any) -> Primitive:
    return text(
        TITLE[0], TITLE[1], w=TITLE[2], h=TITLE[3], role="title", size=48, words="Jensen is back"
    ).model_copy(update=extra)


def _cutout(x: int, y: int, w: int, h: int, *, z: int) -> Primitive:
    """A picture clipped by its matte, drawn at `z`: the cover's break-out."""
    return picture(x, y, w, h).model_copy(
        update={
            "clip": Clip(
                cutout_src="https://derived/cutouts/jensen.webp",
                cutout_model="birefnet-portrait",
                holds_px=2040,
            ),
            "z": z,
        }
    )


def test_a_figure_that_swallows_a_title_is_named() -> None:
    """40 % of the title's box under the figure: a texture, not a title."""
    world = world_of([page(1, [_title(), _cutout(COLS[0] + 120, TOP, 646, 400, z=2)])])
    assert "depth.title_covered" in _codes(world, "depth")


def test_a_figure_over_a_title_within_the_share_is_silent() -> None:
    """A head that leaves the frame and clips the title's last letters is the look, not a fault."""
    world = world_of([page(1, [_title(), _cutout(COLS[0] + 270, TOP + 30, 120, 400, z=2)])])
    assert _codes(world, "depth") == []


def test_a_figure_drawn_under_a_title_covers_nothing() -> None:
    """The stack is stated: a cut-out at z1 under a title at z3 never hides a word."""
    world = world_of([page(1, [_title(z=3), _cutout(COLS[0] + 120, TOP, 646, 400, z=1)])])
    assert _codes(world, "depth") == []


def test_an_alpha_run_is_judged_at_its_composited_ink() -> None:
    """The same run passes at full ink and fails at 35 % alpha: the reader draws the alpha."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48).model_copy(
        update={
            "form": FormMarks(
                route_id="poster", form="poster", ink="#f4f1e8", scrim_px=260, scrim_core_px=200
            )
        }
    )
    opaque = world_of([page(1, [brake, run])], facts=_with_picture(dark=True))
    faded = world_of(
        [page(1, [brake, run.model_copy(update={"opacity": 0.35})])], facts=_with_picture(dark=True)
    )
    assert "legible.below_floor" not in _codes(opaque, "legible")
    assert "legible.below_floor" in _codes(faded, "legible")


def test_the_composited_ink_is_the_product_of_two_inks_on_an_overprint() -> None:
    """`multiply` is an overprint: the printed colour is the product, not the top ink."""
    ink, ground = "#f4f1e8", "#808080"
    printed = printed_ink(ink, ground, blend_mode="multiply")
    assert printed != ink
    assert contrast_ratio(printed, ground) < contrast_ratio(ink, ground)
    assert printed_ink(ink, ground) == ink
    assert printed_ink("#ffffff", "#000000", opacity=0.5) == "#808080"


def test_a_shape_clip_and_a_filter_are_stated_on_the_plan() -> None:
    """The vocabulary the judge reads is the vocabulary the reader draws."""
    mark = ShapeGeometry(kind="circle", cx=10, cy=10, r=9, stroke="ink", stroke_px=1)
    drawn = Primitive(
        type="shape",
        x_px=10,
        y_px=10,
        w_px=100,
        h_px=100,
        role="ground",
        shape=(mark,),
        filter=Filter(kind="one_colour", ink_hex="#c9a227"),
        z=1,
    )
    clipped = _cutout(0, 0, 100, 100, z=2)
    assert drawn.shape[0].kind == "circle"
    assert drawn.filter is not None and drawn.filter.ink_hex == "#c9a227"
    assert clipped.clip is not None and clipped.clip.by == "cutout"
