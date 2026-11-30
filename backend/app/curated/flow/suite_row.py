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

from .blocks import Part
from .columns import Item
from .exhibit import WIDE_MIN_PX, Exhibit
from .fits import fit_words
from .pieces import block_item, item_words


def _frame_of(style: Style, width_px: int) -> Frame | None:
    """The frame the style states at this content width, when there is one."""
    return next((one for one in style.frames if one.content_px == width_px), None)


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
    suffix = ".phone" if narrow else ""
    lead_share = float(style.labels[f"suite.lead.share{suffix}"])
    sub_share = float(style.labels[f"suite.sub.share{suffix}"])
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
    lead_width = round(width_px * lead_share)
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
    if narrow:
        widths = [round(width_px * lead_share)] + [
            round((width_px - gutter) * sub_share) for _ in ids[1:]
        ]
    else:
        widths = [round(width_px * lead_share)] + [round(width_px * sub_share) for _ in ids[1:]]
        spare = width_px - sum(widths) - gutter * (len(ids) - 1)
        widths[0] += spare

    out: list[Part] = []
    x, y = 0, top_px
    for position, index in enumerate(order):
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
                lines = int(style.labels[brief_key])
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
        if narrow and position == 0:
            x, y = 0, y + unit.height_px + gutter
        elif narrow:
            x += width + gutter
        else:
            x += width + gutter
    return out
