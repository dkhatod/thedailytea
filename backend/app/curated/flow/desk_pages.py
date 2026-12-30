"""The pages a desk's stated forms print: its feature page and its wall, as sections.

A desk row states `feature` and `wall` (`contracts/desk_records.py`); these two procedures turn
one into a section the pour can place, from the primitives the page procedure drew. They live
beside `flow/desk_forms.py`, which owns the other half of the same idea — how many pages a desk's
budget pays for and which page each form takes.

Nothing here names a desk: the spec is the row's, and a second desk that states a wall reaches
the same lines.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import RoomSpec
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
    from .pages.part_adapter import items_of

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


def wall_section(state: Built, desk: DeskPlan, ids: list[str], spec: object) -> list[str]:
    """The wall returns the screens it actually drew, so later forms cannot repeat them."""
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
        return []
    from .pages.part_adapter import items_of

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
    printed = {part.item_id for part in drawn.primitives if part.type == "picture" and part.item_id}
    return [item_id for item_id in ids if item_id in printed]


def form_section(
    state: Built,
    desk: DeskPlan,
    ids: list[str],
    spec: object,
    *,
    form: str,
    ledger_total: int | None = None,
) -> list[str]:
    """The sheet a page form reserves in the pour, drawn by the form's own procedure (GAP-50).

    A form registers once, in `desk_forms.PROCEDURES`: the pour draws the same function in page
    space, shifts it into the content box and places it as one unbreakable page. The page states
    its own reasons (GAP-51), so this section states none. Forms with a custom seat (the feature
    takes one story, the wall none) keep their adapter in `SECTION_PROCEDURES`.
    """
    from .desk_forms import PROCEDURES, Slot, _PlateAsk, content_box
    from .pages.part_adapter import items_of

    frame = next(one for one in state.style.frames if one.content_px == state.frame_width)
    slot = Slot(first=0, count=1, name=form, form=form, spec=spec)  # type: ignore[arg-type]
    drawn = PROCEDURES[form](
        slot,
        desk=desk.model_copy(update={"item_ids": list(ids)}),
        facts=state.facts,
        style=state.style,
        frame=frame,
        cuts=state.cuts,
        plate=_PlateAsk(
            seated=tuple(one for one in desk.item_ids if one not in ids),
            ledger_total=ledger_total,
        ),
    )
    if not drawn.primitives:
        return []
    state.sections.append(
        replace(
            make_section(
                state,
                name=desk.format,
                items=items_of(
                    drawn.primitives,
                    group_id=f"{form}:{desk.desk_id}",
                    desk=desk.desk_id,
                    origin_x=frame.margin_left_px,
                    origin_y=content_box(frame)[1],
                ),
                width_px=state.frame_width,
                **{
                    **_character(state, desk),
                    **({"stock": False} if getattr(spec, "ink", "look") == "paper" else {}),
                },
            ),
            starts_page=True,
        )
    )
    return list(drawn.placed or ([drawn.chosen] if drawn.chosen else []))


def unknown_form_section(state: Built, desk: DeskPlan, form: str) -> None:
    """A composition whose procedure has no section adapter: the paper states it, once.

    A page procedure draws in page space and the pour places *sections*, so every procedure needs
    a section adapter (`SECTION_PROCEDURES`). A composition whose form has none is not an error in
    the data — it is a procedure this pipeline cannot place yet — and the paper says which one it
    could not print instead of dropping the desk silently.
    """
    state.sections.append(
        make_section(
            state,
            name=desk.format,
            items=(),
            width_px=state.frame_width,
            **_character(state, desk),
            finding=Reason(
                kind="layout",
                code="desk.form_unknown",
                params={"desk": desk.desk_id, "form": form, "pipeline": "pour"},
            ),
        )
    )


#: The section adapter for each page procedure, by the composition row's `form`. A procedure
#: that draws in page space joins this table to print through the pour; no line names a form.
SECTION_PROCEDURES: dict[str, Callable[[Built, DeskPlan, list[str], object], str | list[str]]] = {
    "feature": feature_section,
    "wall": wall_section,
}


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


def form_capacity(
    state: Built, desk: DeskPlan, ids: list[str], spec: RoomSpec, *, form: str
) -> int:
    """How many of ids one page of this form seats, without placing it."""
    from .desk_forms import PROCEDURES, Slot, _PlateAsk

    procedure = PROCEDURES.get(form)
    if procedure is None:
        return 0
    frame = next(one for one in state.style.frames if one.content_px == state.frame_width)
    slot = Slot(first=0, count=1, name=form, form=form, spec=spec)
    drawn = procedure(
        slot,
        desk=desk.model_copy(update={"item_ids": list(ids)}),
        facts=state.facts,
        style=state.style,
        frame=frame,
        cuts=state.cuts,
        plate=_PlateAsk(seated=()),
    )
    return len(drawn.placed or ([drawn.chosen] if drawn.chosen else []))
