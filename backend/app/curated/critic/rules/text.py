"""The rules about the words: how they are set, and what they are not allowed to say.

`check.mjs`'s text rows. Nothing a reader reads is under the style's floor, no stray value
or raw markup is printed, no name is repeated, a heading keeps the lines after it, and the
cover prints the lead once — as the lead, never again in its list.
"""

from __future__ import annotations

import re

from app.curated.contracts.common import Reason

from ..geometry import TOLERANCE_PX
from ..reading import LIST_GROUPS, group_of, words_of
from .base import Context, RuleRow, _row

#: A heading keeps the lines after it, and the plan draws them within this many pixels
#: (page kit §7.3: two lines of 24).
HEADING_KEEP_PX = 120

#: What a stray value looks like in printed text (`check.mjs`'s `junk`).
JUNK = re.compile(r"null|undefined|NaN|\[object|<[a-zA-Z]|data-")

#: A name printed twice in a row: `check.mjs`'s `dup`.
REPEAT = re.compile(r"([A-Z][^,.;:()\n]{2,40}), \1")


def type_(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `type`: nothing a reader reads is under the style's floor (§9)."""
    floor = ctx.style.tokens.floor_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.texts(page):
            size = box.primitive.size_px if box.primitive is not None else None
            if size is not None and size < floor:
                rows.append(_row("type.below_floor", page.n, size_px=size, floor_px=floor))
    return rows


def junk(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `junk`: `null`, `undefined`, raw markup or an attribute printed as text.

    A `code` block is a sample the source wrote: its angle brackets are what the reader is
    meant to see, not markup that leaked, so the rule skips it (`Primitive.kind`).
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None or box.primitive.kind == "code":
                continue
            found = JUNK.findall(words_of(box.primitive))
            if found:
                rows.append(
                    _row(
                        "junk.stray_value",
                        page.n,
                        count=len(found),
                        kinds=",".join(sorted(set(found))),
                    )
                )
    return rows


def dup(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `dup`: a name printed twice in a row (page kit §9)."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        words = "\n".join(
            words_of(box.primitive) for box in ctx.texts(page) if box.primitive is not None
        )
        found = REPEAT.findall(words)
        if found:
            rows.append(_row("dup.repeat", page.n, count=len(found)))
    return rows


def orphan(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `orphan`: a heading may not end its column (page kit §7.3)."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.role in LIST_GROUPS:
            continue
        boxes = ctx.texts(page)
        for box in boxes:
            primitive = box.primitive
            if primitive is None or primitive.role != "heading":
                continue
            kept = any(
                other.y >= box.bottom - TOLERANCE_PX
                and other.y <= box.bottom + HEADING_KEEP_PX
                and min(other.right, box.right) - max(other.x, box.x) > min(box.w, other.w) * 0.5
                for other in boxes
                if other is not box
            )
            if not kept:
                rows.append(_row("orphan.heading", page.n, y=box.y))
    return rows


def leadrepeat(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `leadrepeat`: the cover prints the lead once, and not in its list (§5).

    A rundown edition has no lead to print (the owner's decision of 16 November): nothing to
    repeat, so nothing to report.
    """
    cover = next((page for page in ctx.plan.pages if page.role == "cover"), None)
    if cover is None:
        return [_row("leadrepeat.no_cover")]
    lead = ctx.editorial.lead
    if lead is None:
        return []
    rows: list[RuleRow] = []
    marked = any(
        box.primitive is not None
        and box.primitive.item_id == lead
        and group_of(box.primitive) in ("cover", "contents", "")
        for box in ctx.boxes(cover)
    )
    if not marked:
        rows.append(_row("leadrepeat.not_marked", cover.n, lead=lead))
    if lead in cover.refs:
        rows.append(_row("leadrepeat.listed", cover.n, lead=lead))
    return rows


def title(ctx: Context) -> list[RuleRow]:
    """A block's picture may be above or to the right of its title, never left."""
    findings: list[RuleRow] = []
    for page in ctx.plan.pages:
        titles = [p for p in page.primitives if p.role == "title" and p.item_id and p.group_id]
        for picture in page.primitives:
            if picture.type != "picture" or not picture.item_id or not picture.group_id:
                continue
            for heading in titles:
                if (
                    picture.item_id == heading.item_id
                    and picture.group_id == heading.group_id
                    and picture.x_px + picture.w_px <= heading.x_px
                    and picture.y_px < heading.y_px + heading.h_px
                    and heading.y_px < picture.y_px + picture.h_px
                ):
                    findings.append(_row("title.picture_left", page.n, item_id=picture.item_id))
    return findings


def measure_off(ctx: Context) -> list[RuleRow]:
    """A body column whose measure (characters per line) leaves the style's readable range.

    **Stated, never charged** (the editorial-quality scout's Adopt-now list): this reading
    is not in `RULES`, so it never enters `badness` and never enters the walk. It reads the
    lines the composer already broke (`Primitive.lines`) on a story's own body primitive;
    one finding per page and column width, carrying the widest line's character count, the
    style's range, and the column's drawn width.
    """
    floor = ctx.style.tokens.measure_floor_chars
    ceil = ctx.style.tokens.measure_ceil_chars
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        seen: set[tuple[int, int]] = set()
        for box in ctx.texts(page):
            primitive = box.primitive
            if primitive is None or primitive.role != "body" or primitive.item_id is None:
                continue
            if len(primitive.lines) < 2:
                continue
            measure = max(len(line.text.strip()) for line in primitive.lines)
            if floor <= measure <= ceil:
                continue
            column = (page.n, primitive.w_px)
            if column in seen:
                continue
            seen.add(column)
            rows.append(
                RuleRow(
                    Reason(
                        kind="critic",
                        code="critic.measure_off",
                        params={
                            "cpl": measure,
                            "floor": floor,
                            "ceil": ceil,
                            "column_px": primitive.w_px,
                        },
                    ),
                    page.n,
                )
            )
    return rows
