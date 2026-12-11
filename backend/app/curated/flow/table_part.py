"""The table block's drawing: a ruled newspaper table, measured as parts.

Every tunable is a `TableRules` style row (header rule weight, band caps,
numeric alignment, minimum size/column, wide strategy, row cap, chunk
height). The parts this module measures are the parts the page writes, so
the height the typesetter reports (`height_of`) is the drawn height.

Too wide, by the style's strategy:
- `step-down`: step the type down to `min_size_px`; if the widest word of
  every column still will not fit at `min_column_px`, stack.
- `stack`: stack rows into groups as soon as the natural width exceeds
  the measure.
- `fit`: shrink columns to the measure at the base size.
5 columns fit a phone measure at the minimum size; wider tables stack.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

from app.curated.contracts.blocks import BodyBlock
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import TextLine
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut, break_lines, widest_piece_px, width_px

from .block_layout import height_of
from .blocks import Part, _half_up
from .columns import Item

_NUMERIC = re.compile(r"^[^\w]*\d[\d\s.,%]*[^\w]*$")
_ROLES = {"cell": "table-cell", "header": "table-header", "band": "table-band"}


def _spec(style: Style, role: str, scale: TypeScale) -> tuple[str, float, int, float]:
    # A style need not name table roles: fall back to its body face, as the
    # code/list parts do, so older styles compose tables unchanged.
    base = style.types.get(role) or style.types["body"]
    spec = scale.spec(role, base)
    font = style.fonts[spec.cut]
    factor = scale.of(font.family)
    return (
        font.metrics_id,
        _half_up(spec.size_px * factor),
        int(_half_up(spec.line_px * factor)),
        spec.tracking_px or 0.0,
    )


def _is_numeric(column: Sequence[str]) -> bool:
    cells = [c for c in column if c.strip()]
    if not cells:
        return False
    hits = sum(1 for c in cells if _NUMERIC.match(c) and not re.search(r"[A-Za-z]", c))
    return hits * 2 > len(cells)


def _widths(
    style: Style, block: BodyBlock, cut: Cut, size: float, tracking: float, measure: int
) -> list[int] | None:
    """Column widths at `size`, or None when a widest word cannot fit."""
    rules = style.table_rules
    columns = max([len(block.header)] + [len(r.cells) for r in block.rows if not r.band] + [1])
    gaps = rules.column_gap_px * (columns - 1)
    room = measure - gaps
    if room <= 0:
        return None
    widest: list[float] = []
    desired: list[float] = []
    for col in range(columns):
        # Header cells draw capitals when the row says so: measure what draws.
        texts = (
            [block.header[col].upper() if rules.header_caps else block.header[col]]
            if col < len(block.header)
            else []
        )
        texts += [r.cells[col] for r in block.rows if not r.band and col < len(r.cells)]
        word = max((widest_piece_px(t, cut, size, tracking) for t in texts if t), default=0.0)
        # width_px takes no tracking pin; the reader adds it after each glyph.
        line = max((width_px(t, cut, size) + tracking * len(t) for t in texts if t), default=0.0)
        widest.append(word)
        desired.append(max(word, min(line, word * 2.2)))
    if sum(widest) > room:
        return None
    floor = [max(float(rules.min_column_px), w) for w in widest]
    if sum(desired) <= room:
        extra = room - sum(desired)
        widths = [d + extra * d / max(sum(desired), 1.0) for d in desired]
    else:
        widths = list(desired)
        overflow = sum(widths) - room
        while overflow > 1 and any(widths[i] > floor[i] for i in range(columns)):
            for i in range(columns):
                if widths[i] > floor[i] and overflow > 0:
                    cut_px = min(1.0, overflow, widths[i] - floor[i])
                    widths[i] -= cut_px
                    overflow -= cut_px
    if any(widths[i] < widest[i] - 0.5 for i in range(columns)):
        return None
    out = [max(int(w), math.ceil(widest[i] - 1e-9)) for i, w in enumerate(widths)]
    slack = max(range(columns), key=lambda i: out[i] - widest[i])
    out[slack] += room - sum(out)
    if out[slack] < widest[slack] - 0.5:
        return None
    return out


def _cell_part(
    text: str,
    *,
    role_name: str,
    cut_id: str,
    cut: Cut,
    size: float,
    line_px: int,
    tracking: float,
    x: int,
    y: int,
    w: int,
    align: str,
    tone: str,
    group: str,
    caps: bool = False,
) -> Part | None:
    words = text.upper() if caps else text
    if not words.strip():
        return None
    lines = break_lines(words, cut, size, w, tracking_px=tracking, findings=[])
    return Part(
        type="text",
        role="table",
        tone=tone,  # type: ignore[arg-type]
        cut=cut_id,
        size_px=size,
        line_px=line_px,
        w_px=w,
        height_px=len(lines) * line_px,
        caps=caps,
        tracking_px=tracking if tracking else None,
        group_id=group,
        x_px=x,
        y_px=y,
        align=align,  # type: ignore[arg-type]
        lines=tuple(TextLine(text=one.text, width_px=int(one.width_px + 0.5)) for one in lines),
    )


def _rule(y: int, w: int, height: int, group: str) -> Part | None:
    if height <= 0:
        return None
    return Part(
        type="rule",
        role="rule",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=w,
        height_px=height,
        group_id=group,
        y_px=y,
    )


def table_items(
    style: Style,
    block: BodyBlock,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """One measured item per chunk: header, ruled rows, bands, stacked if wide."""
    rules = style.table_rules
    scale = type_scale or TypeScale()
    group = f"body:{index}"
    cell_cut, base_size, cell_line, tracking = _spec(style, _ROLES["cell"], scale)
    head_cut, _head_size, head_line, head_tracking = _spec(style, _ROLES["header"], scale)
    band_cut, _band_size, band_line, band_tracking = _spec(style, _ROLES["band"], scale)
    header = list(block.header)
    body_rows = list(block.rows)
    capped = len([r for r in body_rows if not r.band]) > rules.max_rows
    if capped:
        kept: list = []
        seen = 0
        for row in body_rows:
            if not row.band:
                seen += 1
                if seen > rules.max_rows:
                    break
            kept.append(row)
        body_rows = kept

    size = base_size
    widths = _widths(style, block, cuts[cell_cut], size, tracking, measure_px)
    stacked = False
    if widths is None and rules.wide_strategy == "fit":
        size = base_size
        widths = _fit_widths(style, block, cuts[cell_cut], size, tracking, measure_px)
    if widths is None:
        ladder: list[float] = []
        step = size
        while step > rules.min_size_px:
            ladder.append(step - 1.0)
            step -= 1.0
        ladder.append(float(rules.min_size_px))
        for trial in ladder:
            widths = _widths(style, block, cuts[cell_cut], trial, tracking, measure_px)
            if widths is not None:
                size = trial
                break
        if widths is None:
            stacked = True
    if rules.wide_strategy == "stack" and widths is not None:
        natural = _widths(style, block, cuts[cell_cut], base_size, tracking, measure_px * 4)
        if natural is not None and sum(natural) > measure_px - rules.column_gap_px * (
            len(natural) - 1
        ):
            stacked = True
    if stacked and widths is None:
        # Stacked rows take the whole measure; equal thirds of it would leave
        # the label column narrower than the words it must hold.
        widths = _fit_widths(style, block, cuts[cell_cut], size, tracking, measure_px)
    numeric = [
        _is_numeric([r.cells[c] for r in body_rows if not r.band and c < len(r.cells)])
        for c in range(len(header) or (len(body_rows[0].cells) if body_rows else 1))
    ]

    chunks: list[list[Part]] = []
    current: list[Part] = []
    y = 0

    def flush_chunk() -> None:
        nonlocal current, y
        if current:
            chunks.append(current)
        current = []
        y = 0

    def header_parts(at_y: int) -> tuple[list[Part], int]:
        parts: list[Part] = []
        if stacked or not header:
            return parts, at_y
        xs = _offsets_gap(widths or [], rules.column_gap_px)
        for col, text in enumerate(header):
            part = _cell_part(
                text,
                role_name=_ROLES["header"],
                cut_id=head_cut,
                cut=cuts[head_cut],
                size=size,
                line_px=head_line,
                tracking=head_tracking,
                x=xs[col],
                y=at_y,
                w=(widths or [measure_px])[col],
                align="right"
                if rules.numeric_right and col < len(numeric) and numeric[col]
                else "left",
                tone="ink",
                group=group,
                caps=rules.header_caps,
            )
            if part is not None:
                parts.append(part)
        height = max((p.height_px for p in parts), default=head_line)
        rule = _rule(at_y + height, measure_px, rules.header_rule_px, group)
        if rule is not None:
            parts.append(rule)
            height += rule.height_px
        return parts, at_y + height

    parts, y = header_parts(y)
    current.extend(parts)
    if block.caption:
        part = _cell_part(
            block.caption,
            role_name=_ROLES["cell"],
            cut_id=cell_cut,
            cut=cuts[cell_cut],
            size=size,
            line_px=cell_line,
            tracking=tracking,
            x=0,
            y=y,
            w=measure_px,
            align="left",
            tone="ink",
            group=group,
        )
        if part is not None:
            current.append(part)
            y += part.height_px

    finding = (
        Reason(
            kind="limit",
            code="table.rows_capped",
            params={"shown": rules.max_rows, "total": len(block.rows)},
        )
        if capped
        else None
    )
    for row_number, row in enumerate(body_rows):
        row_height_parts, row_height = _row_parts(
            style,
            row,
            header,
            widths,
            stacked,
            numeric,
            size,
            y,
            cell_cut=cell_cut,
            cuts=cuts,
            cell_line=cell_line,
            tracking=tracking,
            head_cut=head_cut,
            head_line=head_line,
            head_tracking=head_tracking,
            band_cut=band_cut,
            band_line=band_line,
            band_tracking=band_tracking,
            group=group,
            zebra_index=row_number,
        )
        if current and y + row_height > rules.chunk_max_px and row_height_parts:
            flush_chunk()
            parts, y = header_parts(y)
            current.extend(parts)
            row_height_parts, row_height = _row_parts(
                style,
                row,
                header,
                widths,
                stacked,
                numeric,
                size,
                y,
                cell_cut=cell_cut,
                cuts=cuts,
                cell_line=cell_line,
                tracking=tracking,
                head_cut=head_cut,
                head_line=head_line,
                head_tracking=head_tracking,
                band_cut=band_cut,
                band_line=band_line,
                band_tracking=band_tracking,
                group=group,
                zebra_index=row_number,
            )
        current.extend(row_height_parts)
        y += row_height
        separator = _rule(y, measure_px, rules.hairline_px, group)
        if separator is not None and row_number < len(body_rows) - 1:
            current.append(separator)
            y += separator.height_px
    flush_chunk()
    chunks = [c for c in chunks if c]
    if not chunks:
        return []

    items: list[Item] = []
    for chunk in chunks:
        if finding is not None and chunk is chunks[0]:
            from dataclasses import replace as _replace

            chunk[0] = _replace(chunk[0], finding=finding)
        first = chunk[0]
        items.append(
            Item(
                kind="box",
                height_px=height_of(chunk),
                role="table",
                tone="ink",
                cut=first.cut,
                size_px=first.size_px,
                line_px=first.line_px,
                block_index=index,
                block_kind="table",
                parts=tuple(chunk),
                item_id=facts.item_id,
                group_id=group,
            )
        )
    return items


def _fit_widths(style, block, cut, size, tracking, measure) -> list[int] | None:
    columns = max([len(block.header)] + [len(r.cells) for r in block.rows if not r.band] + [1])
    gaps = style.table_rules.column_gap_px * (columns - 1)
    room = measure - gaps
    if room <= 0:
        return None
    base = room // columns
    out = [base] * columns
    out[-1] += room - sum(out)
    return out


def _row_parts(
    style,
    row,
    header,
    widths,
    stacked,
    numeric,
    size,
    y,
    *,
    cell_cut,
    cuts,
    cell_line,
    tracking,
    head_cut,
    head_line,
    head_tracking,
    band_cut,
    band_line,
    band_tracking,
    group,
    zebra_index,
) -> tuple[list[Part], int]:
    rules = style.table_rules
    parts: list[Part] = []
    if row.band:
        text = row.cells[0] if row.cells else ""
        part = _cell_part(
            text,
            role_name=_ROLES["band"],
            cut_id=band_cut,
            cut=cuts[band_cut],
            size=size,
            line_px=band_line,
            tracking=band_tracking,
            x=0,
            y=y,
            w=_row_width(widths, style, y),
            align="left",
            tone="ink",
            group=group,
            caps=rules.band_caps,
        )
        if part is not None:
            parts.append(part)
            return parts, part.height_px
        return parts, band_line
    tone = "soft" if rules.zebra and zebra_index % 2 == 1 else "ink"
    if stacked:
        cursor = y
        label = row.cells[0] if row.cells else ""
        part = _cell_part(
            label,
            role_name=_ROLES["header"],
            cut_id=head_cut,
            cut=cuts[head_cut],
            size=size,
            line_px=head_line,
            tracking=head_tracking,
            x=0,
            y=cursor,
            w=_row_width(widths, style, y),
            align="left",
            tone="ink",
            group=group,
        )
        if part is not None:
            parts.append(part)
            cursor += part.height_px
        for col, text in enumerate(row.cells[1:], start=1):
            if not text:
                continue
            label_text = header[col] if col < len(header) and header[col] else str(col)
            part = _cell_part(
                f"{label_text}: {text}",
                role_name=_ROLES["cell"],
                cut_id=cell_cut,
                cut=cuts[cell_cut],
                size=size,
                line_px=cell_line,
                tracking=tracking,
                x=0,
                y=cursor,
                w=_row_width(widths, style, y),
                align="left",
                tone=tone,
                group=group,
            )
            if part is not None:
                parts.append(part)
                cursor += part.height_px
        return parts, max(cursor - y, cell_line)
    xs = _offsets_gap(widths or [(row.cells and 0) or 0], rules.column_gap_px)
    height = 0
    for col, text in enumerate(row.cells):
        w = (widths or [0])[col] if col < len(widths or []) else 0
        part = _cell_part(
            text,
            role_name=_ROLES["cell"],
            cut_id=cell_cut,
            cut=cuts[cell_cut],
            size=size,
            line_px=cell_line,
            tracking=tracking,
            x=xs[col],
            y=y,
            w=w,
            align="right"
            if rules.numeric_right and col < len(numeric) and numeric[col]
            else "left",
            tone=tone,
            group=group,
        )
        if part is not None:
            parts.append(part)
            height = max(height, part.height_px)
    return parts, height or cell_line


def _row_width(widths, style, y) -> int:
    if widths:
        return sum(widths) + style.table_rules.column_gap_px * (len(widths) - 1)
    return 0


def _offsets_gap(widths: Sequence[int], gap: int) -> list[int]:
    out: list[int] = []
    x = 0
    for w in widths:
        out.append(x)
        x += w + gap
    return out
