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
from app.curated.contracts.page_plan import PrimitiveRole
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.title_key import display_title
from app.curated.contracts.type_scale import TypeScale
from app.curated.typeset import Cut
from app.curated.typeset.lines import balance_lines, fits_unbroken

from .block_parts import ROLE_BY_TYPE, UNKNOWN_ROLE, Part
from .column_items import block_item, item_words
from .columns import Item
from .exhibit import WIDE_MIN_PX, Exhibit
from .measure.block_layout import height_of, leaves
from .measure.fits import fit_words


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

    def kicker_for(count: int) -> str:
        if not voice:
            return ""
        return (
            style.labels.get(kicker_key, "")
            .replace("{n}", str(count))
            .replace("{" + ("creator" if exhibit.trigger == "creator" else "series") + "}", voice)
        )

    kicker = kicker_for(len(ids))

    # The lead prints first: the row's reading order follows its visual hierarchy.
    order = [lead_index, *[index for index in range(len(ids)) if index != lead_index]]

    # **A cell is as wide as its words need** (ADR-0121, from the head to the cell). The
    # shares are the designer's intent; the floor is what the words require. Where a share
    # cannot give a sub cell `suite.sub.min_px`, the plate prints fewer stories rather than
    # squeezing them into 129 px — the shed stories stay in the desk's own sections, where
    # they print at a readable measure.
    def build(
        index: int, block: str, width: int, lines: int | None, box_h: int = 0
    ) -> tuple[Item, str]:
        """One story in one block at one measure: its brief closes to `lines` when it is given."""
        item_id, picture = ids[index], exhibit.pictures[index]
        item = facts[item_id]
        title_scale = scale
        if index != lead_index:
            spec = (
                scale.spec("band-lead-title", style.types["band-lead-title"])
                if scale
                else style.types["band-lead-title"]
            )
            title = display_title(item.title)
            font = style.fonts[spec.cut]
            cut = cuts[font.metrics_id]
            floor_px = int(style.labels.get("suite.sub.title_floor_px", "20"))
            line_cap = int(style.labels.get("suite.sub.title_lines", "5"))
            size_px = round(spec.size_px)
            chosen_px = floor_px
            while size_px >= floor_px:
                title_lines = balance_lines(title, cut, size_px, width)
                if (
                    fits_unbroken(title, cut, size_px, width)
                    and len(title_lines) <= line_cap
                    and not any(len(one.text.split()) == 1 for one in title_lines)
                ):
                    chosen_px = size_px
                    break
                size_px -= 2
            if chosen_px < spec.size_px:
                narrow_spec = spec.model_copy(
                    update={
                        "size_px": chosen_px,
                        "line_px": round(chosen_px * spec.line_px / spec.size_px),
                    }
                )
                base_scale = scale or TypeScale()
                title_scale = base_scale.model_copy(
                    update={"roles": {**base_scale.roles, "band-lead-title": narrow_spec}}
                )
        # No measured pixels, no frame. The story keeps its headline and minutes.
        printable = item if capacity(picture) else item.model_copy(update={"picture": None})
        values = {
            **item_words(style, printable, ledger),
            "suite.voice": kicker if index == lead_index else "",
        }
        group = f"rundown:desk:{desk_id}:{item_id}" if desk_id else f"exhibit:{exhibit.trigger}"

        def render(written: str) -> Item:
            return block_item(
                style,
                block,
                {**values, "item.brief": written},
                width,
                cuts,
                item=printable,
                item_id=item_id,
                group_id=group,
                type_scale=title_scale,
                box_h_px=box_h,
            )

        if not str(values["item.brief"]):
            return render(""), group
        if lines is None:
            return render(str(values["item.brief"])), group
        # A cell is a fixed shape: its brief closes with an ellipsis instead of running into
        # the folio. The line counts are style data, by frame.
        return (
            fit_words(
                render,
                str(values["item.brief"]),
                lambda candidate: (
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
            ),
            group,
        )

    def stated_title_role(block_name: str) -> PrimitiveRole:
        """The reader role a block's own headline treatment states, before any promotion.

        The renderer promotes every real item's title slot to `title` (a headline is a
        headline), but a suite's hierarchy is the caller's to state: the lead's treatment
        states `title`, the desktop sub's (`band-lead-title`, no row in `ROLE_BY_TYPE`)
        states `body`, and the phone sub's (`cell-title`) states `title`. A subordinate
        cell therefore sets its headline at the role its treatment states, and only the
        lead carries the `title` role on the wide row.
        """
        block = style.blocks.get(block_name)
        if block is None:
            return UNKNOWN_ROLE
        for primitive in leaves(block.primitives):
            if primitive.text == "{item.title}":
                return ROLE_BY_TYPE.get(primitive.style or "body", UNKNOWN_ROLE)
        return UNKNOWN_ROLE

    def put(
        unit: Item,
        index: int,
        group: str,
        x: int,
        y: int,
        *,
        title_role: PrimitiveRole | None = None,
    ) -> list[Part]:
        return [
            replace(
                part,
                x_px=x + part.x_px,
                y_px=y + part.y_px,
                item_id=ids[index],
                group_id=group,
                role=title_role if title_role is not None and part.role == "title" else part.role,
            )
            for part in unit.parts
        ]

    def lay(over: bool) -> list[Part]:
        """The row in one arrangement: the lead beside the others, or the others under it.

        Across columns stand on a balanced vertical centre: a short cast column is centred
        against the tall lead instead of being top-heavy with its air below (blind F-007).
        """
        nonlocal kicker
        kept, widths = _cells(
            style, width_px, lead_index, len(ids), narrow=narrow, gutter=gutter, over=over
        )
        kicker = kicker_for(kept)
        cells: list[tuple[list[Part], int, int]] = []
        x, y = 0, top_px
        for position, index in enumerate(order[:kept]):
            if position == 0:
                lines = int(style.labels[lead_brief_key]) if lead_brief_key else None
            else:
                lines = int(style.labels[f"{brief_key}.over" if over else brief_key])
            block_name = lead_block if position == 0 else sub_block
            unit, group = build(index, block_name, widths[position], lines)
            parts = put(
                unit,
                index,
                group,
                x,
                y,
                title_role=stated_title_role(block_name) if position else None,
            )
            cells.append((parts, unit.height_px, position))
            if narrow or (over and position == 0):
                x, y = 0, y + unit.height_px + gutter
            else:
                x += widths[position] + gutter
        if narrow or over:
            return [part for parts, _height, _position in cells for part in parts]
        tallest = max((height for _parts, height, _position in cells), default=0)
        out: list[Part] = []
        for parts, height, _position in cells:
            shift = (tallest - height) // 2
            out.extend(
                replace(part, y_px=part.y_px + shift) if shift else part for part in parts
            )
        return out

    def poster() -> list[Part] | None:
        """The lead's own portrait, hung off the foot and the right edge; the type stands above.

        The material offers a portrait (a pillarboxed short measures 9:16 inside its 16:9 file).
        The headline runs across the measure at display size, the plate hangs under it at the
        video's own proportion and bleeds off two trim edges, and the cast stands in the column
        the plate leaves. Every number is a style row (`suite.poster.*`). It stands only when
        the headline clears the plate and the cast fits its column.
        """
        nonlocal kicker
        frame = _frame_of(style, width_px)
        room = _page_room(style, width_px)
        if narrow or frame is None or room is None:
            return None
        if style.labels.get("suite.poster", "off") != "on":
            return None
        wide, tall = content_size(of(exhibit.pictures[lead_index]).capacity)
        if not wide or not tall or tall / wide < float(style.labels["suite.poster.min_aspect"]):
            return None
        plate_px = round(width_px * float(style.labels["suite.poster.share"]))
        # The plate runs to the trim, so its drawn box is the measured one plus the margins it
        # claims. It is as tall as the type above it leaves, down to the video's own proportion:
        # a taller plate crops the sides, and it keeps at least `suite.poster.crop_keep` of the
        # content's width (a stated floor, so no subject is cut at the edge).
        drawn_w = plate_px + frame.margin_right_px
        natural_h = round(drawn_w * tall / wide)
        keep = float(style.labels["suite.poster.crop_keep"])
        words_px = width_px - plate_px - gutter
        poster_sub_block = style.labels["suite.poster.sub.block"]
        sub_block_title_role = stated_title_role(poster_sub_block)
        # why: poster kicker counts printed stories like lay when a sub sheds · ADR-0121
        subs = [
            (
                index,
                *build(
                    index,
                    poster_sub_block,
                    words_px,
                    int(style.labels["suite.poster.sub.brief_lines"]),
                ),
            )
            for index in order[1:]
        ]
        foot = top_px + room
        printed = len(ids)
        while True:
            kicker = kicker_for(printed)
            lead, group = build(lead_index, style.labels["suite.poster.block"], width_px, None)
            free_h = top_px + room + frame.margin_bottom_px - (top_px + lead.height_px + gutter)
            drawn_h = min(round(natural_h / keep), free_h)
            if drawn_h < natural_h:
                return None
            plate_h = drawn_h - frame.margin_bottom_px
            plate_y = top_px + room - plate_h
            y, kept = plate_y, 0
            for _index, sub, _sub_group in subs:
                if y + sub.height_px > foot:
                    break
                kept += 1
                y += sub.height_px + gutter
            if kept >= printed - 1:
                break
            printed = kept + 1
        if printed <= 1:
            return None
        out = put(lead, lead_index, group, 0, top_px)
        y = plate_y
        for index, sub, sub_group in subs[: printed - 1]:
            out.extend(put(sub, index, sub_group, 0, y, title_role=sub_block_title_role))
            y += sub.height_px + gutter
        plate, plate_group = build(
            lead_index, style.labels["suite.poster.plate"], drawn_w, None, drawn_h
        )
        out.extend(
            replace(part, height_px=plate_h, bleed=("foot", "right"), grow_to_px=None)
            for part in put(plate, lead_index, plate_group, width_px - plate_px, plate_y)
            if part.type == "picture"
        )
        return out

    framed = poster()
    if framed is not None:
        return framed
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
