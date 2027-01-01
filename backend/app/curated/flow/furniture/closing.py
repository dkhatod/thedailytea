"""Where the end panel stands: on the last body page or on a back cover of its own.

The panel itself is `furniture/end.py`; this module owns only placement and the room the
pour holds back for it. It moved out of `book.py` so that module can own the edition and
this one can own the closing page (§7.6).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.sections import section_by_role
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .end import END_FOOT_AIR_PX, END_MARK, Panel, end_panel
from .head import inset, print_box

#: The role the back cover's content box is named by (page kit §7.7).
BACK_COVER = "back-cover"


def close(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    body: list[Page],
    *,
    goodbye: str = "",
) -> list[Page]:
    """The end panel: on the room the last page leaves, or on a stock page of its own (§7.6)."""
    if not body:
        return body
    last = body[-1]
    space = style.tokens.spacing_px[2]
    room = max(bottom(frame) - _deepest(last) - space, 0)
    panel = _panel_that_fits(style, plan, facts, cuts, frame, room, goodbye=goodbye)
    if panel is None:
        return _back_cover(style, plan, facts, cuts, frame, body, goodbye=goodbye)
    top = _deepest(last) + space - frame.margin_top_px
    body[-1] = last.model_copy(
        update={
            "primitives": [*last.primitives, *_shift(panel.primitives, top)],
            "slack_px": 0,
            "fit": [
                *last.fit,
                FitCode(
                    step=5,
                    code="fit.end_panel_closes_the_page",
                    params={"room_px": room, "form": panel.form, "panel_px": panel.height_px},
                ),
                *(
                    [FitCode(step=5, code="fit.end_field", params={"field_px": panel.field_px})]
                    if panel.field_px
                    else []
                ),
            ],
        }
    )
    return body


def panel_reserve(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> int:
    """The room the last section's pages hold back for the end panel (§7.6)."""
    end = style.pages.end
    heights = [
        end_panel(style, plan, facts, cuts, frame, room_px=room).height_px
        for form, room in (("band", end.min_band_px), ("stack", end.min_stack_px))
        if form in end.forms and room is not None
    ]
    least = min(heights) if heights else _least_room(style)
    return least + style.tokens.spacing_px[2]


def _panel_that_fits(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    room: int,
    *,
    goodbye: str = "",
) -> Panel | None:
    for ask in (room, _least_room(style)):
        panel = end_panel(style, plan, facts, cuts, frame, room_px=ask, goodbye=goodbye)
        if panel.height_px <= room - END_FOOT_AIR_PX:
            return panel
    return None


def _back_cover(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    body: list[Page],
    *,
    goodbye: str = "",
) -> list[Page]:
    box = inset(style, frame, BACK_COVER)
    panel = end_panel(style, plan, facts, cuts, frame, room_px=box.height_px, goodbye=goodbye)
    foot = print_box(style, frame, BACK_COVER)
    chunks = _back_chunks(panel, foot.bottom_px - foot.top_px, frame.margin_top_px)
    dy = box.top_px - frame.margin_top_px
    if len(chunks) > 1:
        _park_end(chunks[-1][0], frame, dy)
    end = section_by_role(style.sections, "end")
    section = end.section_id if end is not None else "end"
    pages = []
    for index, (primitives, field_px) in enumerate(chunks):
        if len(chunks) == 1:
            fit = [
                FitCode(
                    step=5,
                    code="fit.end_panel_takes_its_own_page",
                    params={
                        "room_px": box.height_px,
                        "form": panel.form,
                        "panel_px": panel.height_px,
                    },
                ),
                *(
                    [FitCode(step=5, code="fit.end_field", params={"field_px": panel.field_px})]
                    if panel.field_px
                    else []
                ),
            ]
        else:
            fit = [
                FitCode(
                    step=5,
                    code=(
                        "fit.end_panel_takes_its_own_page"
                        if index == 0
                        else "fit.end_panel_continues_on_next_page"
                    ),
                    params={
                        "room_px": box.height_px,
                        "field_px": field_px,
                        "form": panel.form,
                    },
                )
            ]
        pages.append(
            Page(
                n=body[-1].n + index + 1,
                role="back-cover",
                section=section,
                stock=True,
                air=True,
                slack_px=0,
                fit=fit,
                primitives=_shift(primitives, dy),
            )
        )
    return [*body, *pages]


def _park_end(primitives: list[Primitive], frame: Frame, dy: int) -> None:
    """Put the closing mark at the foot of a back section's last, short page.

    The air under a short section is its close only when the mark names it. The mark's
    own words stay beside it, so a goodbye keeps the gap the panel gave it.
    """
    mark = next((part for part in primitives if part.alt == END_MARK), None)
    if mark is None:
        return
    foot_y = frame.height_px - frame.margin_bottom_px - END_FOOT_AIR_PX - dy
    delta = foot_y - mark.y_px
    first = panel_mark_index(primitives)
    for index in range(first, len(primitives)):
        part = primitives[index]
        primitives[index] = part.model_copy(update={"y_px": part.y_px + delta})


def panel_mark_index(primitives: Sequence[Primitive]) -> int:
    """Where the closing mark and its sentence begin on the printed page."""
    return next(
        index
        for index, part in enumerate(primitives)
        if part.alt == END_MARK
        or any(
            line.text.startswith("See you ") or "The desks open at" in line.text
            for line in part.lines
        )
    )


def _back_chunks(
    panel: Panel, capacity_px: int, margin_top_px: int
) -> list[tuple[list[Primitive], int]]:
    """The back panel as one page, or one block per page when it will not fit.

    `end.py` names the blocks; this only pours them. A block carries its heading and
    first row together, so a page never opens on a heading whose content stayed behind.
    The closing mark and sentence travel with the last block; `move_close` may later
    carry them to More, the paper's one ending.
    """
    if not panel.groups:
        return [(list(panel.primitives), 0)]
    groups: list[tuple[list[Primitive], int]] = []
    for start, stop in panel.groups:
        block = list(panel.primitives[start:stop])
        top = min(part.y_px for part in block)
        height = max(part.y_px + part.h_px for part in block) - top
        groups.append((block, height))
    if sum(height for _, height in groups) <= capacity_px:
        return [(list(panel.primitives), 0)]
    chunks: list[tuple[list[Primitive], int]] = []
    pending = list(groups)
    while pending:
        taken: list[tuple[list[Primitive], int]] = []
        used = 0
        for group in pending:
            if taken and used + group[1] > capacity_px:
                break
            taken.append(group)
            used += group[1]
        if not taken:  # one block larger than the page: keep it whole rather than cut it
            taken, used = [pending[0]], pending[0][1]
        pending = pending[len(taken) :]
        primitives: list[Primitive] = []
        y = margin_top_px
        for block, _ in taken:
            top = min(part.y_px for part in block)
            primitives.extend(
                part.model_copy(update={"y_px": part.y_px - top + y}) for part in block
            )
            y += max(part.y_px + part.h_px for part in block) - top
        if not pending:
            primitives.extend(panel.primitives[panel.close_start :])
        chunks.append((primitives, capacity_px - used))
    return chunks


def _least_room(style: Style) -> int:
    return style.pages.end.min_band_px or 0


def _shift(primitives: Sequence[Primitive], dy: int) -> list[Primitive]:
    """The same primitives, moved down the page."""
    return [primitive.model_copy(update={"y_px": primitive.y_px + dy}) for primitive in primitives]


def _deepest(page: Page) -> int:
    return max((primitive.y_px + primitive.h_px for primitive in page.primitives), default=0)


def bottom(frame: Frame) -> int:
    """The foot of the flow, where a page's content may end."""
    return frame.height_px - frame.margin_bottom_px
