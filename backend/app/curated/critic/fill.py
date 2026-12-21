"""The fill measure: how full a page's body box is (design §12.4, plan §8.0).

One responsibility, extracted from `rhythm.py` verbatim: the numbers that say a page ends
full — each column filled to its foot within `FILL_SHARE`, and no empty band inside the
body box taller than `BAND_LINES` body lines. `rhythm.py` keeps the checks that read these
numbers; this module owns only their measurement.

The owner's r9 eye added three readings of the same pages (19 November): a cell whose last
word stands far above its own foot rule is **dead air inside a cell**, two bands in a row
whose still swaps sides are a **checkerboard**, and two facing pages that each carry a picture
set are a **counterpoint**. All three are measured here from the plan's own primitives — the
cells a group shares, and each page's stills — because that is the unit the band drew them in.
`rhythm.py` keeps the checks and the ranking; this module owns the measurement.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.style import Frame

from .geometry import (
    Box,
    boxes_of,
    column_bottoms,
    deepest_ink,
    head_band,
    is_mark,
    page_content,
)
from .piece import Block
from .rules.rule_finding import Context, RuleRow, _row

#: The share of a page's body box a column must fill to count as full (`FILL_SHARE`), and
#: how many body lines the deepest empty band may be. The owner's numbers, 16 November: "a
#: page ends full (each column filled to its foot, within a line or two)".
FILL_SHARE = 0.92
BAND_LINES = 3

#: The most dead air a cell may hold between its last word or picture and its own foot rule:
#: two body lines (the owner's r9 read, 19 November — "a cell with a hole in it"). A shorter
#: cell of a two-cell band gets the band's own foot rule (`flow.compose_page`), and this is the
#: measure that sees the air it leaves.
CELL_HOLE_PX = 48

#: A two-cell band and how many stills each cell prints, for the checkerboard reading.
CELLS_ACROSS = 2

#: How many stills on each page of a spread make the pair a counterpoint: the owner's r9 read
#: (pp. 7-8 and 9-10) — two facing pages both carrying a picture set, so neither page is light.
COUNTER_MIN_PER_PAGE = 2
COUNTER_MIN_TOTAL = 4

#: The code that names a facing pair both heavy with stills.
COUNTER_CODE = "rhythm.counterpoint"


@dataclass(frozen=True)
class Cell:
    """One cell of a band: its group, its box, its foot rule, and what it prints."""

    group: str
    x: int
    right: int
    top: int
    """The highest word or picture the cell prints; rules are not ink."""
    foot: int
    """The deepest rule the cell prints: the band's own foot when it is shorter than its row."""
    ink_bottom: int
    """The deepest word or picture the cell prints; rules are not ink."""
    stills: int
    credit_y: int | None = None
    """Where the cell prints its byline, when it prints one."""

    @property
    def hole_px(self) -> int:
        """The dead air between the cell's last ink and its foot rule, never negative."""
        return max(self.foot - self.ink_bottom, 0)


def cells_of(page: Page) -> list[Cell]:
    """A page's cells, in reading order: the primitives a group shares, with its foot rule.

    A cell is what the band draws as one box: its words and pictures, and the rule under it.
    A group with no rule (a feature's prose, a head) is not a cell, and a group with no ink
    (a rule alone) is not one either.
    """
    buckets: dict[str, list[Primitive]] = {}
    for primitive in page.primitives:
        if primitive.group_id is not None:
            buckets.setdefault(primitive.group_id, []).append(primitive)
    cells: list[Cell] = []
    for group, primitives in buckets.items():
        rules = [one for one in primitives if one.type == "rule"]
        ink = [one for one in primitives if one.type != "rule" and one.role != "folio"]
        if not rules or not ink:
            continue
        ink_bottom = deepest_ink(ink)
        cells.append(
            Cell(
                group=group,
                x=min(one.x_px for one in ink),
                right=max(one.x_px + one.w_px for one in ink),
                top=min(one.y_px for one in ink),
                foot=max((one.y_px + one.h_px for one in rules), default=ink_bottom),
                ink_bottom=ink_bottom,
                stills=sum(1 for one in ink if one.type == "picture"),
                credit_y=next((one.y_px for one in primitives if one.role == "credit"), None),
            )
        )
    return sorted(cells, key=lambda one: (one.foot, one.x))


def bands_of(page: Page) -> list[list[Cell]]:
    """The page's bands: the cells that share one foot and stand side by side.

    A band is read from the foot its cells end on, which is how a make-up desk draws a row:
    two cells with one rule under them. A full-width piece is a band of one cell.
    """
    cells = cells_of(page)
    bands: list[list[Cell]] = []
    for cell in cells:
        for band in bands:
            if band[0].foot == cell.foot and all(band_cell.right <= cell.x for band_cell in band):
                band.append(cell)
                break
        else:
            bands.append([cell])
    return [sorted(band, key=lambda one: one.x) for band in bands]


def cell_holes(pages: Sequence[Page]) -> list[RuleRow]:
    """Cells with more than `CELL_HOLE_PX` of dead air above their own foot rule.

    One row per page, with the worst cell named by the numbers the eye saw: how many cells
    hold the hole, the deepest one, and the allowance. A page whose short cell ends high is
    the r9 checkerboard's other half — a rule drawn where the longest cell ends, over air.
    """
    failures: list[RuleRow] = []
    for page in pages:
        holes = [cell.hole_px for cell in cells_of(page) if cell.hole_px > CELL_HOLE_PX]
        if holes:
            failures.append(
                _row(
                    "rhythm.cell_hole",
                    page.n,
                    cells=len(holes),
                    gap_px=max(holes),
                    allowed_px=CELL_HOLE_PX,
                )
            )
    return failures


def checkerboards(pages: Sequence[Page]) -> list[RuleRow]:
    """Pages whose consecutive two-cell bands alternate which side carries the still.

    `(tile, row)` followed by `(row, tile)` is a zig-zag: the eye traces a diagonal down the
    page and the two bands read as one wavy shape, not as two rows. A band with no still, or
    two stills, does not alternate, and a full-width band between two rows breaks the run.
    """
    failures: list[RuleRow] = []
    for page in pages:
        rows = [band for band in bands_of(page) if len(band) == CELLS_ACROSS]
        pairs = 0
        for first, second in pairwise(rows):
            if _zigzag(first, second):
                pairs += 1
        if pairs:
            failures.append(_row("rhythm.checkerboard", page.n, pairs=pairs, bands=len(rows)))
    return failures


def _sides(band: Sequence[Cell]) -> tuple[bool, bool]:
    """Whether each cell of a band prints a still, left then right."""
    left, right = band
    return left.stills > 0, right.stills > 0


def _zigzag(first: Sequence[Cell], second: Sequence[Cell]) -> bool:
    """Whether two bands swap the stilled side: `(tile, row)` then `(row, tile)`."""
    left, right = _sides(first)
    return left != right and _sides(second) == (right, left)


def body_fill(block: Block, pages: Sequence[Page], frame: Frame) -> float:
    """How much of its page's body box one block covers, in `[0, 1]`."""
    page = next((one for one in pages if one.n == block.page_n), None)
    if page is None:
        return 0.0
    body = _body_box(frame, page)
    width = min(block.x_px + block.w_px, body.right) - max(block.x_px, body.x)
    height = min(block.y_px + block.h_px, body.bottom) - max(block.y_px, body.y)
    if width <= 0 or height <= 0:
        return 0.0
    return (width * height) / (body.w * body.h)


def fill_of(pages: Sequence[Page], frame: Frame | None) -> tuple[float, int]:
    """The spread's lowest column fill and its tallest empty band, in page pixels."""
    if frame is None or not pages:
        return 1.0, 0
    fills = [_column_fills(page, frame)[0] for page in pages]
    bands = [_tallest_band(page, frame) for page in pages]
    return round(min(fills), 4), max(bands)


def underfill(pages: Sequence[Page], frame: Frame) -> list[RuleRow]:
    """The sixth check: a page ends full, and an empty band is a defect (plan §8.0)."""
    allowed = BAND_LINES * frame.line_px
    failures: list[RuleRow] = []
    for page in pages:
        lowest, fills = _column_fills(page, frame)
        band = _tallest_band(page, frame)
        if lowest < FILL_SHARE or band > allowed:
            failures.append(
                _row(
                    "rhythm.underfill",
                    page.n,
                    fill=round(lowest, 3),
                    columns=len(fills),
                    band_px=band,
                    allowed_px=allowed,
                )
            )
    return failures


def _body_box(frame: Frame, page: Page) -> Box:
    """The box the flow pours into: the page's content below its running head.

    `geometry.page_content` starts at the page's inset, which a page that prints a running
    head spends on the head: a block that fills its page reaches the foot below the head, so
    the body box ends where the head does.
    """
    content = page_content(frame, page)
    head = head_band(frame, page)
    if head is None:
        return content
    return Box(content.x, head.bottom, content.w, content.bottom - head.bottom)


def _column_fills(page: Page, frame: Frame) -> tuple[float, list[float]]:
    """Each column's reach down its body box, as a share of the box's height."""
    content = page_content(frame, page)
    height = content.bottom - content.y
    if height <= 0:
        return 1.0, []
    fills = [
        min(1.0, max(0.0, (bottom - content.y) / height)) for bottom in column_bottoms(frame, page)
    ]
    return (min(fills) if fills else 1.0), fills


def _tallest_band(page: Page, frame: Frame) -> int:
    """The tallest stretch of the body box that prints nothing, in page pixels."""
    content = page_content(frame, page)
    spans: list[tuple[int, int]] = []
    for box in boxes_of(page):
        if box.primitive is not None and box.primitive.role == "folio":
            continue
        top, bottom = max(box.y, content.y), min(box.bottom, content.bottom)
        if bottom > top:
            spans.append((top, bottom))
    spans.sort()
    tallest = 0
    at = content.y
    for top, bottom in spans:
        tallest = max(tallest, top - at)
        at = max(at, bottom)
    return max(tallest, content.bottom - at)


#: The close's own height: a line or two of goodbye and the mark's breathing room above
#: the last row (§7.6's 36 px), so ink within this band above the mark belongs to the
#: close, and the field is the air above the band, not the goodbye itself.
CLOSE_BAND_PX = 72


def closing_fields(ctx: Context) -> list[RuleRow]:
    """Owner decision 13: a page whose closing field passes a limit is a fault.

    The closing field (§12.4) is the deliberate air between the page's last row and the
    close — the goodbye and the printer's mark that end the edition. The pour states it
    on the pages it composes (`fit.end_field`), but a stated number no rule reads is not
    a judgement, so this measures it from the page's own ink: the close is the ink within
    `CLOSE_BAND_PX` of the mark, and the field is the gap between it and the deepest other
    ink. The limit is the style's own one-sixth law (`fit.slack_max_px`, §8) — the same law
    the foot obeys, so a closing page ends as full as any other. A page that breathes —
    the back cover the end panel may take (§7.6) — is the designed exception, exactly as
    the `air` rule grants it.
    """
    limit = ctx.style.fit.slack_max_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.air:
            continue
        marks = [one for one in page.primitives if is_mark(one)]
        if not marks:
            continue
        mark_y = min(one.y_px for one in marks)
        ink = [
            one
            for one in page.primitives
            if one.type in ("text", "rows", "picture") and one.role != "folio"
        ]
        close = [one for one in ink if one.y_px + one.h_px > mark_y - CLOSE_BAND_PX]
        if not close:
            continue
        close_top = min(one.y_px for one in close)
        body = [one for one in ink if one.y_px + one.h_px <= close_top]
        if not body:
            continue
        field = close_top - max(one.y_px + one.h_px for one in body)
        if field > limit:
            rows.append(_row("fill.field_over_limit", page.n, field_px=field, limit_px=limit))
    return rows


def counterpoint(pages: Sequence[Page]) -> RuleRow | None:
    """The facing pages' still count, when both carry a picture set (`COUNTER_CODE`).

    The reader turns the sheet and the eye meets two pages of pictures: neither page is light,
    so the spread has no quiet side to turn to. The measure is per page, because the two pages
    are one spread; `rhythm.score` ranks it as a cost so the search can flip a facing page light.
    """
    counts = [
        sum(1 for primitive in page.primitives if primitive.type == "picture") for page in pages[:2]
    ]
    if len(counts) < 2:
        return None
    if min(counts) < COUNTER_MIN_PER_PAGE or sum(counts) < COUNTER_MIN_TOTAL:
        return None
    return _row(
        COUNTER_CODE,
        pages[0].n,
        stills=sum(counts),
        least=min(counts),
        most=max(counts),
        wanted=COUNTER_MIN_PER_PAGE,
    )
