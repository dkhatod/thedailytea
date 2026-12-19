"""Every placed picture states its scale, and the critic refuses a dishonest one.

The frozen round-7 renderer writes `data-scale` from the source pixels and the drawn box.
This file pins that fact on the plan: a detail picture past 1.0 is a limit, a ground
picture past 1.0 without a named treatment is a different limit, and a treated ground may
take more room. The last test reads a real day through compose, not a hand-built helper.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.curated.contracts.picture_scale import PictureScale
from app.curated.critic import RULES
from tests.test_curated_critic_fixture import PLENTY, page, picture, world_of


def _scale(
    *,
    native: tuple[int, int],
    factor: float,
    fit: str = "cover",
    role: str = "detail",
    treatment: str = "none",
    basis: str = "css_px",
) -> PictureScale:
    """One stated scale fact, as flow writes it on a plan."""
    return PictureScale(
        native_px=native,
        factor=factor,
        fit=fit,  # type: ignore[arg-type]
        role=role,  # type: ignore[arg-type]
        treatment=treatment,  # type: ignore[arg-type]
        basis=basis,  # type: ignore[arg-type]
    )


def _with_src(primitive: Any) -> Any:
    """A placed picture states an address; a box with no picture is not judged."""
    return primitive.model_copy(update={"src": "https://images.example.com/still.jpg"})


def _world(primitive: Any) -> Any:
    return world_of([page(1, [_with_src(primitive)]), *PLENTY[1:]])


def test_the_critic_registers_a_picture_scale_rule() -> None:
    """A rule that is never run cannot refuse a plate."""
    assert "picture_scale" in RULES


def test_a_detail_picture_drawn_beyond_its_pixels_is_a_limit() -> None:
    """A 320x180 still drawn at 646x363 earns a structured limit finding."""
    bad = picture(0, 0, 646, 363).model_copy(
        update={
            "picture_scale": _scale(
                native=(320, 180), factor=2.019, basis="css_px", fit="cover", role="detail"
            )
        }
    )
    rows = _world(bad).rows("picture_scale")
    assert [row.code for row in rows] == ["fit.picture_upscale"]
    params = rows[0].params
    assert abs(params["factor"] - 2.019) < 0.01 and params["limit"] == 1.0
    assert params["basis"] == "css_px" and params["fit"] == "cover"
    assert "2x" in params["device_note"]

    good = picture(0, 0, 320, 180).model_copy(
        update={"picture_scale": _scale(native=(320, 180), factor=1.0)}
    )
    assert _world(good).rows("picture_scale") == []


def test_a_forged_factor_is_refused_even_on_a_legal_box() -> None:
    """The plan must not be believed over the box and the pixels it claims to describe."""
    forged = picture(0, 0, 320, 180).model_copy(
        update={"picture_scale": _scale(native=(320, 180), factor=1.2)}
    )
    assert [row.code for row in _world(forged).rows("picture_scale")] == ["fit.picture_upscale"]


def test_a_treated_ground_may_exceed_native_and_an_untreated_one_may_not() -> None:
    """The treatment is the permission; without one a ground is as honest as a detail."""
    treated = picture(0, 0, 416, 234).model_copy(
        update={
            "picture_scale": _scale(
                native=(320, 180), factor=1.3, role="ground", treatment="plane_art"
            )
        }
    )
    assert _world(treated).rows("picture_scale") == []

    untreated = picture(0, 0, 416, 234).model_copy(
        update={"picture_scale": _scale(native=(320, 180), factor=1.3, role="ground")}
    )
    rows = _world(untreated).rows("picture_scale")
    assert [row.code for row in rows] == ["fit.picture_ground_untreated"]
    assert rows[0].params["limit"] == 1.0


def test_the_frozen_round7_boxes_pass_unchanged() -> None:
    """Banner sky, native poster and native numeral patch keep their study factors."""
    boxes = [
        (794, 400, (1900, 400), 1.0, "height", "detail", "none"),
        (794, 560, (1900, 400), 0.418, "width", "ground", "plane_art"),
        (460, 652, (460, 652), 1.0, "cover", "detail", "none"),
        (160, 130, (160, 130), 1.0, "cover", "ground", "plane_art"),
    ]
    primitives = [
        _with_src(
            picture(0, 0, w, h).model_copy(
                update={
                    "picture_scale": _scale(
                        native=native,
                        factor=factor,
                        fit=fit,
                        role=role,
                        treatment=treatment,
                    )
                }
            )
        )
        for w, h, native, factor, fit, role, treatment in boxes
    ]
    world = world_of([page(1, primitives), *PLENTY[1:]])
    assert world.rows("picture_scale") == []


def test_a_real_watching_day_states_every_picture_scale_and_passes() -> None:
    """The composed consumer, not only a hand-built fact, carries the truth."""
    from app.curated.critic import check
    from app.curated.critic.rhythm import score
    from app.curated.flow.book import compose, cuts_for
    from app.curated.probes.review import CORPUS, real_day_plans
    from app.curated.styles import load_style

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent; harness-local/ is untracked")

    style = load_style()
    name, editorial, pool = next(
        (n, p, items) for n, p, items in real_day_plans() if n == "watching-2026-11-15"
    )
    facts = {item.item_id: item for item in pool}
    composed = compose(
        style=style,
        plan=editorial,
        facts=facts,
        cuts=cuts_for(style),
        frame_id="a4",
        judge=score,
        goodbye="",
    )
    pictures = [
        primitive
        for page_plan in composed.pages
        for primitive in page_plan.primitives
        # A chart the engine draws (the colophon's colour bar and press sheet) is a data address,
        # not a photograph: a picture scale is a fact about a photograph's pixels.
        if primitive.type == "picture" and primitive.src and not primitive.src.startswith("data:")
    ]
    assert pictures, f"{name} prints a still"
    assert all(getattr(one, "picture_scale", None) is not None for one in pictures)
    assert [
        row.code
        for row in check(composed, editorial, facts, style)
        if row.code.startswith("fit.picture")
    ] == []


def test_a_whole_fit_states_the_factor_that_fits_inside_the_box() -> None:
    """`whole` is SC1's fit-whole outcome (BRIEF-SC1, ADR-0116's `wide`): the picture is fitted
    inside the box and the paper bands are not picture, so the factor is the smaller of the two."""
    from app.curated.contracts.picture_scale import scale_of

    assert scale_of((400, 200), (800, 800), "cover") == 0.5
    assert scale_of((400, 200), (800, 800), "whole") == 0.25
    assert scale_of((400, 400), (800, 400), "whole") == 0.5
