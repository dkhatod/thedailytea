"""The suite row: three stories, one hierarchy, each picture inside its own block.

The story whose own pixels are widest takes the large frame and the display headline. The
shares, blocks, kicker words and brief ceilings are style data, so a designer can flip the
row to equal cells without touching this module. A picture with no stated pixels draws no
frame: its story still prints as words.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.curated.contracts.editorial import Ledger
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .block_layout import height_of
from .blocks import Part
from .columns import Item
from .exhibit import WIDE_MIN_PX, Exhibit
from .fits import fit_words
from .pieces import block_item, item_words


def _frame_of(style: Style, width_px: int) -> Frame | None:
    """The frame the style states at this content width, when there is one."""
    return next((one for one in style.frames if one.content_px == width_px), None)


def _cells(
    style: Style,
    width_px: int,
    lead_index: int,
    count: int,
    *,
    narrow: bool,
    gutter: int,
    over: bool = False,
) -> tuple[int, list[int]]:
    """How many stories the plate prints, and the measure of each cell.

    The shares are the designer's intent (`suite.lead.share`, `suite.sub.share`); the floor is
    what a cell's words need (`suite.sub.min_px`). A sub cell is never drawn below its floor and
    the lead is never drawn below its own, so a three-story suite in a 646 px measure prints two
    cells instead of squeezing three into 129 px. `kept` is the number of cells in reading
    order, lead first; the stories it does not take stay in the desk's own sections.
    """
    suffix = ".phone" if narrow else ""
    lead_share = float(style.labels[f"suite.lead.share{suffix}"])
    sub_share = float(style.labels[f"suite.sub.share{suffix}"])
    sub_min = int(style.labels.get("suite.sub.min_px", "0") or 0)
    lead_min = int(style.labels.get("suite.lead.min_px", "0") or 0)
    if narrow:
        # A phone stacks its plate: each story takes the frame's whole measure, one under the
        # next. There is no side-by-side cell to negotiate, and a 163 px cell would be the same
        # squeeze at a smaller size.
        return count, [width_px] * count
    subs = max(count - 1, 0)
    if over:
        # The lead takes the measure and the others stand in one row under it, each an even
        # share of the measure: a cell is still never drawn below its words' floor.
        while subs > 0 and (width_px - (subs - 1) * gutter) // subs < sub_min:
            subs -= 1
        if subs <= 0:
            return 1, [width_px]
        return 1 + subs, [width_px, *[(width_px - (subs - 1) * gutter) // subs] * subs]
    room = width_px - gutter
    while subs > 0:
        sub_px = max(round(room * sub_share), sub_min)
        lead_px = width_px - subs * (sub_px + gutter)
        if lead_px >= lead_min:
            break
        subs -= 1
    if subs <= 0:
        return 1, [width_px]
    sub_px = max(round(room * sub_share), sub_min)
    lead_px = max(width_px - subs * (sub_px + gutter), round(width_px * lead_share))
    return 1 + subs, [lead_px, *[sub_px] * subs]


def _page_room(style: Style, width_px: int) -> int | None:
    """The frame's body-box height at this content width, when the style states one."""
    frame = _frame_of(style, width_px)
    return frame.height_px - frame.margin_top_px - frame.margin_bottom_px if frame else None


def suite_printed_ids(
    style: Style,
    cuts: Mapping[str, Cut],
    exhibit: Exhibit,
    facts: Mapping[str, ItemFacts],
    width_px: int,
) -> tuple[str, ...]:
    """The stories the plate prints at this measure: the ones its cells can hold.

    The arrangement is chosen by the room the plate measures (`suite.arrangement`), so the one
    honest answer is the plate itself: the stories whose parts it draws, in reading order.
    """
    printed: list[str] = []
    for part in suite_head(style, cuts, exhibit, facts, width_px):
        if part.item_id and part.item_id not in printed:
            printed.append(part.item_id)
    return tuple(printed)


def suite_head(
    style: Style,
    cuts: Mapping[str, Cut],
    exhibit: Exhibit,
    facts: Mapping[str, ItemFacts],
    width_px: int,
    *,
    top_px: int = 0,
    desk_id: str = "",
    ledger: Ledger | None = None,
) -> list[Part]:
    """One row of stories: each picture bound to its own headline, with a real lead.

    The editor's highest-ranked story takes the large frame when its own pixels hold that
    size; pixel area only chooses a different lead when that picture cannot. The others
    are smaller units with their own headline, deck and minutes. Shares and blocks come
    from style, so a designer can flip the hierarchy to equal cells. A picture with no
    stated pixels draws no frame: its story still prints as words.
    """
    ids = exhibit.item_ids
    narrow = width_px < WIDE_MIN_PX
    lead_block = style.labels["suite.lead.block"]
    sub_block = style.labels["suite.sub.block.phone" if narrow else "suite.sub.block"]
    brief_key = "suite.sub.brief_lines.phone" if narrow else "suite.sub.brief_lines"
    lead_brief_key = "suite.lead.brief_lines.phone" if narrow else ""
    gutter = style.tokens.spacing_px[1]
    frame = _frame_of(style, width_px)
    scale = frame.type_scale if frame is not None else None

    def capacity(picture: Picture) -> int:
        size = of(picture).capacity
        return size.px_w * size.px_h if size.px_w and size.px_h else 0

    # `suite_exhibit` walks the desk's plan order, so item_ids[0] is the editor's
    # highest-ranked story. A picture honest at the lead's width keeps that rank.
    sizes = [capacity(picture) for picture in exhibit.pictures]
    lead_width = _cells(style, width_px, 0, len(ids), narrow=narrow, gutter=gutter)[1][0]
    honest = [
        index
        for index, picture in enumerate(exhibit.pictures)
        if (of(picture).capacity.px_w or 0) >= lead_width and (of(picture).capacity.px_h or 0) > 0
    ]
    if honest:
        lead_index = honest[0]
    elif any(sizes):
        # No picture can hold the lead cell honestly: the largest one loses least by
        # being drawn smaller, and pixels break the tie the editor's order cannot.
        lead_index = max(range(len(ids)), key=lambda index: sizes[index])
    else:
        lead_index = 0

    first = facts[ids[0]]
    voice = (
        first.creator.name
        if exhibit.trigger == "creator"
        else first.series or first.series_id or ""
    )
    kicker_key = "suite.kicker.creator" if exhibit.trigger == "creator" else "suite.kicker.series"
    kicker = ""
    if voice:
        kicker = (
            style.labels.get(kicker_key, "")
            .replace("{n}", str(len(ids)))
            .replace("{" + ("creator" if exhibit.trigger == "creator" else "series") + "}", voice)
        )

    # The lead prints first: the row's reading order follows its visual hierarchy.
    order = [lead_index, *[index for index in range(len(ids)) if index != lead_index]]

    # **A cell is as wide as its words need** (ADR-0121, from the head to the cell). The
    # shares are the designer's intent; the floor is what the words require. Where a share
    # cannot give a sub cell `suite.sub.min_px`, the plate prints fewer stories rather than
    # squeezing them into 129 px — the shed stories stay in the desk's own sections, where
    # they print at a readable measure.
    def lay(over: bool) -> list[Part]:
        """The row in one arrangement: the lead beside the others, or the others under it."""
        kept, widths = _cells(
            style, width_px, lead_index, len(ids), narrow=narrow, gutter=gutter, over=over
        )
        placed = order[:kept]

        out: list[Part] = []
        x, y = 0, top_px
        for position, index in enumerate(placed):
            item_id, picture, width = ids[index], exhibit.pictures[index], widths[position]
            item = facts[item_id]
            # No measured pixels, no frame. The story keeps its headline and minutes.
            printable = item if capacity(picture) else item.model_copy(update={"picture": None})
            values = {
                **item_words(style, printable, ledger),
                "suite.voice": kicker if index == lead_index else "",
            }
            group = f"rundown:desk:{desk_id}:{item_id}" if desk_id else f"exhibit:{exhibit.trigger}"

            def render(
                written: str,
                block: str = lead_block if position == 0 else sub_block,
                *,
                values=values,
                width=width,
                printable=printable,
                item_id=item_id,
                group=group,
            ) -> Item:
                return block_item(
                    style,
                    block,
                    {**values, "item.brief": written},
                    width,
                    cuts,
                    item=printable,
                    item_id=item_id,
                    group_id=group,
                    type_scale=scale,
                )

            if not str(values["item.brief"]):
                unit = render("")
            else:
                # A cell is a fixed shape: its brief closes with an ellipsis instead of
                # running into the folio. The line counts are style data, by frame.
                if position == 0:
                    lines = (
                        int(style.labels[lead_brief_key])
                        if lead_brief_key
                        else len(str(values["item.brief"]).split())
                    )
                else:
                    lines = int(style.labels[f"{brief_key}.over" if over else brief_key])
                unit = fit_words(
                    lambda written: render(written),
                    str(values["item.brief"]),
                    lambda candidate, lines=lines: (
                        max(
                            (
                                len(part.lines)
                                for part in candidate.parts
                                if part.type == "text" and part.role == "body"
                            ),
                            default=0,
                        )
                        <= lines
                    ),
                )
            out.extend(
                replace(
                    part,
                    x_px=x + part.x_px,
                    y_px=y + part.y_px,
                    item_id=item_id,
                    group_id=group,
                )
                for part in unit.parts
            )
            if narrow or (over and position == 0):
                x, y = 0, y + unit.height_px + gutter
            else:
                x += width + gutter
        return out

    across = lay(False)
    if narrow or style.labels.get("suite.arrangement", "across") != "over":
        return across
    # **The page negotiates the arrangement** (ADR-0121): the lead over its cast is offered
    # first, and it stands only when it fits the share of the page the style allows
    # (`suite.room_share`); a page it would overflow keeps the row across.
    over = lay(True)
    room = _page_room(style, width_px)
    share = float(style.labels.get("suite.room_share", "0.85"))
    if room is not None and top_px + height_of(over) > room * share:
        return across
    return over
