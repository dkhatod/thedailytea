"""The pages a desk's stated forms print: its feature page and its wall, as sections.

A desk row states `feature` and `wall` (`contracts/desk_records.py`); these two procedures turn
one into a section the pour can place, from the primitives the page procedure drew. They live
beside `flow/desk_forms.py`, which owns the other half of the same idea — how many pages a desk's
budget pays for and which page each form takes.

Nothing here names a desk: the spec is the row's, and a second desk that states a wall reaches
the same lines.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan

from .deskflow import Built, _character, make_section


def feature_section(state: Built, desk: DeskPlan, ids: list[str], spec: object) -> str:
    """The desk's page as a feature presentation, and the rest of its tape after it."""
    from .feature_page import feature_page

    page = feature_page(
        state.style,
        state.facts,
        ids,
        frame=next(one for one in state.style.frames if one.content_px == state.frame_width),
        spec=spec,  # type: ignore[arg-type]
        cuts=state.cuts,
        desk_id=desk.desk_id,
    )
    if not page.primitives:
        return ""
    from .page_parts import items_of

    state.sections.append(
        replace(
            make_section(
                state,
                name=desk.format,
                items=items_of(
                    page.primitives,
                    group_id=f"feature:{desk.desk_id}",
                    desk=desk.desk_id,
                    origin_x=next(
                        one for one in state.style.frames if one.content_px == state.frame_width
                    ).margin_left_px,
                ),
                width_px=state.frame_width,
                **_character(state, desk),
                finding=page.reasons[0] if page.reasons else None,
            ),
            starts_page=True,
        )
    )
    state.sections.extend(_reason_sections(state, desk, page.reasons[1:]))
    return page.chosen


def _frame_of(state: Built) -> object:
    """The frame this desk is built on: the one whose content box is the build's measure."""
    return next(one for one in state.style.frames if one.content_px == state.frame_width)


def wall_section(state: Built, desk: DeskPlan, ids: list[str], spec: object) -> None:
    """The desk's pages as a wall of screens sized by one fact."""
    from .wall import wall as draw_wall

    frame = next(one for one in state.style.frames if one.content_px == state.frame_width)
    box = (0, 0, frame.width_px, frame.height_px - frame.margin_top_px - frame.margin_bottom_px)
    drawn = draw_wall(
        state.style,
        state.facts,
        ids,
        box=box,
        spec=spec,  # type: ignore[arg-type]
        frame=frame,
        cuts=state.cuts,
        desk_id=desk.desk_id,
    )
    if not drawn.primitives:
        return
    from .page_parts import items_of

    state.sections.append(
        replace(
            make_section(
                state,
                name=desk.format,
                items=items_of(
                    drawn.primitives,
                    group_id=f"wall:{desk.desk_id}",
                    desk=desk.desk_id,
                    origin_x=next(
                        one for one in state.style.frames if one.content_px == state.frame_width
                    ).margin_left_px,
                ),
                width_px=state.frame_width,
                **_character(state, desk),
                finding=drawn.reasons[-1] if drawn.reasons else None,
            ),
            starts_page=True,
        )
    )


def _reason_sections(state: Built, desk: DeskPlan, reasons: list[Reason]) -> list:
    """The reasons a feature page's strip states, carried by the desk's own section."""
    if not reasons:
        return []
    return [
        make_section(
            state,
            name=desk.format,
            items=(),
            width_px=state.frame_width,
            **_character(state, desk),
            finding=reasons[0],
        )
    ]
