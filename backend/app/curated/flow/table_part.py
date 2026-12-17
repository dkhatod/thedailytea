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
from app.curated.contracts.frame import A4_SCALE
from app.curated.contracts.page_plan import TextLine
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut, Line, break_lines, widest_piece_px, width_px

from .block_layout import height_of
from .block_text import _half_up
from .blocks import Part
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


def _is_orphan_last(lines: Sequence[Line], column_px: float, share_pct: int) -> bool:
    """A lone short token stranded on the last line (a widow), by the style's share row."""
    if len(lines) <= 1:
        return False
    last = lines[-1]
    return len(last.text.split()) == 1 and last.width_px * 100 < share_pct * column_px


def _balanced_lines(
    text: str, cut: Cut, size: float, measure_px: float, tracking: float, share_pct: int
) -> list[Line] | None:
    """Wrap `text` to `measure_px` balancing raggedness, never stranding an orphan.

    Dynamic programming over words: every non-last line pays its slack squared,
    and a last line that is an orphan (see `_is_orphan_last`) pays a whole
    column's slack squared, so whenever a non-orphan wrap fits this measure it
    wins. Returns None when a single word exceeds the measure (the greedy
    breaker then char-breaks it, as before) or the text is one word.
    """
    words = text.split()
    if len(words) <= 1:
        return None

    def line_px(i: int, j: int) -> float:
        joined = " ".join(words[i:j])
        return width_px(joined, cut, size) + tracking * len(joined)

    if any(line_px(i, i + 1) > measure_px + 1e-9 for i in range(len(words))):
        return None
    count = len(words)
    best: list[tuple[float, int]] = [(0.0, count)] * (count + 1)
    for i in range(count - 1, -1, -1):
        chosen: tuple[float, int] | None = None
        for j in range(i + 1, count + 1):
            width = line_px(i, j)
            if width > measure_px + 1e-9:
                break
            if j == count:
                cost = (
                    measure_px * measure_px
                    if (j - i == 1 and width * 100 < share_pct * measure_px)
                    else 0.0
                )
            else:
                cost = (measure_px - width) ** 2 + best[j][0]
            if chosen is None or cost <= chosen[0]:
                chosen = (cost, j)
        best[i] = chosen or (0.0, i + 1)
    lines: list[Line] = []
    i = 0
    while i < count:
        j = best[i][1]
        lines.append(Line(text=" ".join(words[i:j]), width_px=line_px(i, j)))
        i = j
    return lines


def _min_width_for_lines(
    text: str, cut: Cut, size: float, tracking: float, max_lines: int
) -> float:
    """The narrowest measure where the greedy breaker sets `text` in `max_lines`."""
    lo = math.ceil(widest_piece_px(text, cut, size, tracking) - 1e-9)
    hi = math.ceil(width_px(text, cut, size) + tracking * len(text) - 1e-9)
    hi = max(hi, lo)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(break_lines(text, cut, size, mid, tracking_px=tracking, findings=[])) <= max_lines:
            hi = mid
        else:
            lo = mid + 1
    return float(lo)


def _header_floor(text: str, cut: Cut, size: float, tracking: float, share_pct: int) -> float:
    """The narrowest column whose balanced header wrap strands no orphan."""
    if len(text.split()) <= 1:
        return widest_piece_px(text, cut, size, tracking)
    lo = math.ceil(widest_piece_px(text, cut, size, tracking) - 1e-9)
    hi = math.ceil(width_px(text, cut, size) + tracking * len(text) - 1e-9)
    for width in range(lo, max(hi, lo) + 1):
        lines = _balanced_lines(text, cut, size, float(width), tracking, share_pct)
        if lines is not None and not _is_orphan_last(lines, float(width), share_pct):
            return float(width)
    return float(hi)


def _widths(
    style: Style, block: BodyBlock, cut: Cut, size: float, tracking: float, measure: int
) -> list[int] | None:
    """Column widths at `size`, or None when the floors cannot fit the measure.

    Floors, hardest first: a widest word (never broken), then a column's own
    content floor — a numeric column's widest figure (figures are one short
    token; the wide minimum column only starves its neighbours), a text
    column's `min_column_px`, a header's orphan-free width, and the first
    column's width for `label_max_lines`. Overflow is taken from slack above
    the floors, proportionally, so a column sitting on its floor does not
    give up width it does not have. When the floors themselves exceed the
    room the caller negotiates (step the type down, or stack): the layout
    changes, never the material by force.
    """
    rules = style.table_rules
    columns = max([len(block.header)] + [len(r.cells) for r in block.rows if not r.band] + [1])
    gaps = rules.column_gap_px * (columns - 1)
    room = measure - gaps
    if room <= 0:
        return None
    body = [r.cells for r in block.rows if not r.band]
    numeric = [
        _is_numeric([cells[col] for cells in body if col < len(cells)]) for col in range(columns)
    ]
    widest: list[float] = []
    desired: list[float] = []
    floor: list[float] = []
    for col in range(columns):
        # Header cells draw capitals when the row says so: measure what draws.
        head_text = ""
        texts: list[str] = []
        if col < len(block.header) and block.header[col]:
            head_text = block.header[col].upper() if rules.header_caps else block.header[col]
            texts.append(head_text)
        texts += [cells[col] for cells in body if col < len(cells)]
        body_texts = texts[1:] if head_text else texts
        word = max((widest_piece_px(t, cut, size, tracking) for t in texts if t), default=0.0)
        # width_px takes no tracking pin; the reader adds it after each glyph.
        line = max((width_px(t, cut, size) + tracking * len(t) for t in texts if t), default=0.0)
        want = max(word, min(line, word * 2.2))
        low = word if numeric[col] else max(float(rules.min_column_px), word)
        if len(head_text.split()) > 1:
            head_floor = _header_floor(
                head_text, cut, size, tracking, rules.header_orphan_share_pct
            )
            low = max(low, head_floor)
            want = max(want, head_floor)
        if col == 0 and columns > 1:
            label_floor = max(
                (
                    _min_width_for_lines(t, cut, size, tracking, rules.label_max_lines)
                    for t in body_texts
                    if t.strip()
                ),
                default=word,
            )
            low = max(low, label_floor)
            want = max(want, label_floor)
        widest.append(word)
        desired.append(want)
        floor.append(low)
    if sum(floor) > room:
        # At the style's minimum size the label floor yields before the table
        # stacks: the hard floors (widest words, header orphans, figures) keep
        # their width and the first column takes what is left. Only above the
        # minimum does an unmet label floor step the type down (see ladder).
        if columns > 1 and size <= float(rules.min_size_px) + 1e-9:
            floor[0] = room - (sum(floor) - floor[0])
            if floor[0] < widest[0] - 0.5:
                return None
            desired[0] = floor[0]
            soft_label = True
        else:
            return None
    else:
        soft_label = False
    if sum(desired) <= room:
        extra = room - sum(desired)
        widths = [d + extra * d / max(sum(desired), 1.0) for d in desired]
    else:
        slack = [d - f for d, f in zip(desired, floor, strict=True)]
        room_above = room - sum(floor)
        if sum(slack) <= 0:
            widths = list(floor)
        else:
            widths = [f + s * room_above / sum(slack) for f, s in zip(floor, slack, strict=True)]
    if any(widths[i] < widest[i] - 0.5 for i in range(columns)):
        return None
    # Whole pixels by largest remainder, never below a widest word and never
    # below a hard floor (the softened label floor yields its fraction first).
    word_min = [math.ceil(w - 1e-9) for w in widest]
    hard = [
        word_min[0] if soft_label and i == 0 else math.ceil(f - 1e-9) for i, f in enumerate(floor)
    ]
    out = [max(int(w), word_min[i]) for i, w in enumerate(widths)]
    while sum(out) < room:
        i = max(range(columns), key=lambda i: widths[i] - out[i])
        out[i] += 1
    while sum(out) > room:
        i = max(range(columns), key=lambda i: out[i] - hard[i])
        if out[i] <= hard[i]:
            return None
        out[i] -= 1
    if any(out[i] < widest[i] - 0.5 for i in range(columns)):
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
    balance: bool = False,
    orphan_share_pct: int = 25,
) -> Part | None:
    words = text.upper() if caps else text
    if not words.strip():
        return None
    lines: list[Line] | None = (
        _balanced_lines(words, cut, size, float(w), tracking, orphan_share_pct) if balance else None
    )
    if lines is None:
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
    scale = type_scale or A4_SCALE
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
        step = float(size)
        floor_size = float(rules.min_size_px)
        while step > floor_size:
            step = max(floor_size, step - 1.0)
            ladder.append(step)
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
                balance=True,
                orphan_share_pct=rules.header_orphan_share_pct,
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
