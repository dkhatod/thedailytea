"""Falsifiers for the drawing vocabulary: what a page may say, and what it may not.

ADR-0122 widens the plan with marks, a transform, a clip, a tone treatment, a stated drawing
order, opacity, blend, outline type and the writing mode. Two properties matter more than the
fields: an old plan must keep validating and drawing unchanged, and a malformed mark must be
refused at the contract, never drawn soft.

The real consumer is the stored plan of a real night (`harness-local/.../baseline`, captured at
`f4f89c78`), so the old-plan proof runs on the paper, not on a fixture built to pass.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.block_language import Block
from app.curated.contracts.block_language import Primitive as Row
from app.curated.contracts.page_draw import (
    Clip,
    Filter,
    ShapeGeometry,
    ShapeSeries,
    Transform,
)
from app.curated.contracts.page_plan import PagePlan, Primitive, TextLine

#: The five real nights the repo's baseline uses (`evidence/invariants/BRIEF-IV1.md:31`).
NIGHTS = (
    "day-2026-11-28",
    "day-2026-11-29",
    "day-2026-11-30",
    "day-2026-12-01",
    "live-2026-11-16",
)

#: Where the byte oracle's plans live: one directory per night, both frames in `plan.json`.
BASELINE = Path(__file__).resolve().parents[2] / (
    "harness-local/agent-workflow/evidence/foundation/baseline"
)

#: The fields this decision adds: a stored plan from before them states none of them.
NEW_FIELDS = (
    "shape",
    "transform",
    "clip",
    "z",
    "opacity",
    "blend",
    "filter",
    "stroke_only",
    "stroke_px",
    "stroke_tone",
)


def _text(**extra: object) -> Primitive:
    return Primitive(
        type="text",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=24,
        role="title",
        cut="display",
        size_px=20,
        line_px=24,
        lines=(TextLine(text="A", width_px=12),),
        **extra,  # type: ignore[arg-type]
    )


def _circle(**extra: object) -> ShapeGeometry:
    return ShapeGeometry(kind="circle", cx=10, cy=10, r=5, fill="accent", **extra)  # type: ignore[arg-type]


def test_a_mark_states_one_geometry_kind() -> None:
    """A path states `d`, a circle its centre and radius, an arc its sweep, a polygon 3 points."""
    assert _circle().kind == "circle"
    assert ShapeGeometry(kind="path", d="M0 0 L10 10", stroke="ink", stroke_px=1).d
    arc = ShapeGeometry(kind="arc", cx=5, cy=5, r=4, start_deg=0, sweep_deg=90, fill="ink")
    assert arc.sweep_deg == 90
    assert ShapeGeometry(kind="polygon", points=((0, 0), (10, 0), (5, 8)), fill="ink").points
    refused = (
        {"kind": "path"},
        {"kind": "circle", "cx": 1, "cy": 1},
        {"kind": "arc", "cx": 1, "cy": 1, "r": 1, "start_deg": 0},
        {"kind": "polygon", "points": ((0, 0), (1, 1))},
        {"kind": "path", "d": "M0 0", "cx": 1, "points": ((0, 0), (1, 1), (2, 2))},
        {"kind": "circle", "cx": 1, "cy": 1, "r": 1},
        {"kind": "circle", "cx": 1, "cy": 1, "r": 1, "fill": "ink", "fill_hex": "#ffffff"},
        {"kind": "circle", "cx": 1, "cy": 1, "r": 1, "stroke": "ink"},
        {"kind": "circle", "cx": 1, "cy": 1, "r": 1, "stroke_px": 2},
    )
    for one in refused:
        with pytest.raises(ValidationError):
            ShapeGeometry.model_validate(one)


def test_a_shape_primitive_states_its_marks_and_another_type_states_none() -> None:
    """The plan's one rule: `shape` carries marks; every other type carries none."""
    drawn = Primitive(
        type="shape",
        x_px=10,
        y_px=10,
        w_px=100,
        h_px=100,
        role="ground",
        shape=(_circle(),),
    )
    assert drawn.shape[0].kind == "circle"
    with pytest.raises(ValidationError):
        Primitive(type="shape", x_px=0, y_px=0, w_px=1, h_px=1, role="ground")
    with pytest.raises(ValidationError):
        Primitive(
            type="picture", x_px=0, y_px=0, w_px=1, h_px=1, role="picture", shape=(_circle(),)
        )


def test_a_clip_states_what_cuts_it_and_the_hold_of_a_mask() -> None:
    """One cut: a shape, a mask with its model/columns/hold, or a cut-out with its model/hold."""
    assert Clip(shape=_circle()).by == "shape"
    mask = Clip(
        mask="iVBORw0KGgo=", mask_columns=32, mask_model="subject.mask.u2netp", holds_px=256
    )
    assert mask.by == "mask"
    cutout = Clip(cutout_src="https://art/cut.png", cutout_model="birefnet-portrait", holds_px=2040)
    assert cutout.by == "cutout"
    for one in (
        {},
        {"mask": "AAAA", "mask_columns": 32, "mask_model": "m"},
        {"mask": "AAAA", "holds_px": 256, "mask_model": "m"},
        {"cutout_src": "https://art/cut.png", "cutout_model": "m"},
        {"shape": _circle(), "holds_px": 256},
        {"shape": _circle(), "mask": "AAAA", "mask_columns": 1, "mask_model": "m", "holds_px": 1},
    ):
        with pytest.raises(ValidationError):
            Clip.model_validate(one)


def test_a_transform_states_bounds_that_contain_its_box() -> None:
    """ADR-0122 item 2: the invariants keep measuring the transformed box."""
    turned = _text(transform=Transform(rotate_deg=3, bounds_px=(0, 0, 120, 30)))
    assert turned.transform is not None and turned.transform.bounds_px == (0, 0, 120, 30)
    with pytest.raises(ValidationError):  # bounds too small to hold the 100x24 box
        _text(transform=Transform(rotate_deg=3, bounds_px=(0, 0, 90, 30)))
    with pytest.raises(ValidationError):  # no angle stated
        Transform(bounds_px=(0, 0, 10, 10))
    assert Transform(rotate_deg=3, bounds_px=(0, 0, 10, 10)).origin == (0.5, 0.5)


def test_a_treatment_states_the_inks_it_maps() -> None:
    """Duotone two inks, one-colour one ink, screentone one ink and its screen."""
    assert Filter(kind="duotone", dark="ink", light="paper").kind == "duotone"
    assert Filter(kind="one_colour", ink="accent").ink == "accent"
    assert Filter(kind="screentone", ink="ink", pitch_px=2.5, angle_deg=45).pitch_px == 2.5
    for one in (
        {"kind": "duotone", "dark": "ink"},
        {"kind": "duotone", "dark": "ink", "light": "paper", "pitch_px": 2},
        {"kind": "one_colour"},
        {"kind": "screentone", "ink": "ink"},
        {"kind": "screentone", "ink": "ink", "pitch_px": 2, "dark": "ink"},
        {"kind": "one_colour", "ink": "ink", "ink_hex": "#000000"},
    ):
        with pytest.raises(ValidationError):
            Filter.model_validate(one)


def test_outline_type_and_a_writing_mode_belong_to_text() -> None:
    """The reader draws an outline as type and a spine as measured lines, never as art."""
    outlined = _text(stroke_only=True, stroke_px=1.5, stroke_tone="accent")
    assert outlined.stroke_only and outlined.stroke_px == 1.5
    spine = _text(writing_mode="vertical")
    assert spine.writing_mode == "vertical"
    with pytest.raises(ValidationError):
        _text(stroke_only=True)
    with pytest.raises(ValidationError):
        _text(stroke_px=1.5)
    with pytest.raises(ValidationError):
        Primitive(
            type="shape",
            x_px=0,
            y_px=0,
            w_px=1,
            h_px=1,
            role="ground",
            shape=(_circle(),),
            stroke_only=True,
            stroke_px=1,
        )
    with pytest.raises(ValidationError):
        Primitive(
            type="rule",
            x_px=0,
            y_px=0,
            w_px=1,
            h_px=1,
            role="rule",
            writing_mode="vertical",
        )


def test_a_style_shape_series_names_the_fact_it_draws() -> None:
    """The one new drawing procedure: a data list, style geometry, no number written for a page."""
    series = ShapeSeries(source="entries", code="duration", mark="ring", start_px=40, step_px=2)
    row = Row(type="shape", series=series)
    assert row.series is not None and row.series.code == "duration"
    metrics = Row(
        type="shape", series=ShapeSeries(source="metrics", code="pages", mark="bar", step_px=6)
    )
    assert metrics.series is not None and metrics.series.source == "metrics"
    with pytest.raises(ValidationError):
        ShapeSeries(mark="ring")  # no code: a series that draws nothing


def test_a_style_states_a_tone_never_a_hex() -> None:
    """A block that wrote a hex would be a colour with no lineage (art-direction §2)."""
    with pytest.raises(ValidationError):
        Block(primitives=[Row(type="shape", shape=(_circle(fill_hex="#e4a128"),))])
    with pytest.raises(ValidationError):
        Block(
            primitives=[
                Row(
                    type="picture",
                    filter=Filter(kind="one_colour", ink_hex="#112233"),
                )
            ]
        )
    Block(primitives=[Row(type="shape", shape=(_circle(),))])


def _stored_plans() -> list[tuple[str, dict[str, object]]]:
    """The baseline's plans, one bundle per night, or an empty list when it is absent."""
    found: list[tuple[str, dict[str, object]]] = []
    for night in NIGHTS:
        path = BASELINE / night / "plan.json"
        if path.is_file():
            found.append((night, json.loads(path.read_text())))
    return found


@pytest.mark.parametrize("night, bundle", _stored_plans(), ids=[one[0] for one in _stored_plans()])
def test_a_stored_plan_still_validates_and_states_no_new_field(
    night: str, bundle: dict[str, object]
) -> None:
    """An old plan draws as it did: it validates, and every drawing field is at its default."""
    frames = bundle["frames"]
    assert frames, night
    for frame in frames:  # type: ignore[union-attr]
        plan = PagePlan.model_validate(frame["plan"])
        for page in plan.pages:
            for primitive in page.primitives:
                assert primitive.type != "shape", (night, page.n)
                dumped = primitive.model_dump()
                for field in NEW_FIELDS:
                    default = Primitive.model_fields[field].default
                    assert dumped[field] == default, (night, page.n, field, dumped[field])
        # The dump is the reader's input: it must equal the stored bytes' meaning, and the
        # stored JSON must not have lost a field (a plan written before the fields existed).
        stored = frame["plan"]["pages"][0]["primitives"][0]
        assert set(stored) <= set(plan.pages[0].primitives[0].model_dump()), night
