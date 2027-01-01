"""F4: a subject mask fact alone never exempts type; the drawn figure must be in front."""

from __future__ import annotations

from app.curated.contracts.page_draw import Clip
from tests.curated_critic_fixture import COLS, TOP, page, picture, text, world_of
from tests.test_curated_critic_art import _codes, _with_picture


def _mask_clip() -> Clip:
    return Clip(
        mask="mask",
        mask_columns=32,
        mask_model="subject.mask.u2netp",
        holds_px=256,
    )


def test_hidden_and_stills_are_silent_when_the_figure_is_drawn_in_front() -> None:
    """§8: "the art, the name and the figure" — only a clipped figure drawn above the type."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(
        update={"picture_item_id": "a1", "clip": _mask_clip(), "z": 2}
    )
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48).model_copy(update={"z": 0})
    masked = world_of(
        [page(1, [brake, run])], facts=_with_picture(subject=(0.3, 0.3, 0.6, 0.6), mask="mask")
    )
    assert "hidden.over_subject" not in _codes(masked, "hidden")
    assert "stills.subject_cut" not in _codes(masked, "stills")


def test_a_mask_fact_alone_does_not_exempt_type_over_the_subject() -> None:
    """The red-first witness: the u2netp pass always states a mask fact; the plan must draw it."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(update={"picture_item_id": "a1"})
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48)
    facts = _with_picture(subject=(0.3, 0.3, 0.6, 0.6), mask="mask")
    unmasked_in_plan = world_of([page(1, [brake, run])], facts=facts)
    assert "hidden.over_subject" in _codes(unmasked_in_plan, "hidden")


def test_a_clipped_figure_under_the_type_does_not_exempt_type_over_the_subject() -> None:
    """A clip at a lower z is still behind the words: the mask is not the exemption."""
    brake = picture(COLS[0], TOP, 646, 400).model_copy(
        update={"picture_item_id": "a1", "clip": _mask_clip(), "z": 1}
    )
    run = text(COLS[0], TOP + 100, w=300, role="title", size=48).model_copy(update={"z": 3})
    world = world_of(
        [page(1, [brake, run])], facts=_with_picture(subject=(0.3, 0.3, 0.6, 0.6), mask="mask")
    )
    assert "hidden.over_subject" in _codes(world, "hidden")
