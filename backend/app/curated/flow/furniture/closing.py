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
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .end import END_FOOT_AIR_PX, Panel, end_panel
from .head import inset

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
    return [
        *body,
        Page(
            n=body[-1].n + 1,
            role="back-cover",
            section="end",
            stock=True,
            air=True,
            slack_px=0,
            fit=[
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
            ],
            primitives=_shift(panel.primitives, box.top_px - frame.margin_top_px),
        ),
    ]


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
