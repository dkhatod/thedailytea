"""Spread rhythm: does a spread mix one big piece with a smaller cast?

The owner's rule (plan §8.0, 16 November): sections print as light departments; **every
spread has one dominant piece and a supporting cast in at least two sizes**; no three same
blocks in a row; no page that holds only one repeated kind of block (twelve watch tiles,
ten brief rows); and no divider page. This module is the outside judge of that rule: it
reads the flowed page plans and nothing else, so it can disagree with the composer, and a
change to the engine is judged by it rather than by the change's author.

**What a piece is.** A block is one item on one page, or one named group with no item
(a desk opener, an unnamed rundown list). Pictures, titles and credits that name no item
yet stand at the head of one are that item's head. A piece that runs over both pages of a
spread is one block, because the reader sees one piece. Furniture (masthead, folio, rule)
is not a piece.

**What a kind is.** `article` prints body prose (a block index); `tile` has a picture but
no prose; `row` is a title and its labels; `opener` is a desk's small opener; `other` is
anything else, such as an end panel. The kinds are the owner's, not the composer's.

**The hierarchy the eye reads.** A spread's *entry* is the piece the reader's eye enters by:
the piece carrying the spread's largest still, else its largest block. The eye reads a still as
one mass and prose as texture (`docs/curated-edition-design.md` §15, "Known limits"), so a
picture outranks a paragraph of twice its area — and the entry must own the spread's type
hierarchy. A second title within ``SAME_SCALE`` of the entry's is a second claim on the reader's
attention, and a second still at ``COMPETITOR`` of the entry's frame is a second mass at one
scale: either way the spread has two entry points and the eye darts (the owner, 18 November,
reading the live day: "my eyes are darting everywhere with no clear idea what I should see
first").

**The five checks**, one `RuleRow` per failure (`kind = limit`), against the spread's pages:

1. `rhythm.dominance`: the largest block's area is at least ``DOMINANCE`` times the next
   largest. A spread of one block passes: there is nothing to mix with. A block that alone
   fills a page's body box is dominant by construction — the squint sees a pageful against
   a hero as one mass whatever their ratio — so the check passes it too, and a block that
   stops short of its page's body box reports its ``body_fill`` share in the finding.
2. `rhythm.cast_sizes`: with two or more supporting blocks, they fall into at least two
   size bands relative to the dominant block (``SIZE_BANDS``). One supporting block passes:
   a thin cast is not a monotone cast.
3. `rhythm.run`: no ``MAX_RUN`` consecutive blocks of one kind, in reading order.
4. `rhythm.single_kind`: no page whose blocks are all one kind and number ``MIN_KIND_PAGE``
   or more. That is the twelve-tile grid and the ten-row briefing.
5. `rhythm.divider`: no measured page that names no item and prints no front matter.
6. `rhythm.underfill`: every column fills ``FILL_SHARE`` of the page's body box down to its
   foot, and no empty band inside the body box is taller than ``BAND_LINES`` body lines
   (the style frame's `line_px`). The plan has no frame, so this check needs the style's
   frame; a caller that passes none gets checks 1 to 5 and no fill numbers.
9. `rhythm.misaligned`: blocks side by side in one row (their tops within
   ``ROW_TOLERANCE_PX``) agree on their tops, their bottoms (a cell's foot rule is its
   bottom) and their bylines' y, each within ``ALIGN_PX``. No frame is needed: a row is
   read from the boxes the plan lays beside each other.
10. `rhythm.empty_cell`: a grid row that prints fewer cells than the page's columns, where
   the missing column's band prints nothing. A grid is a page with ``GRID_MIN_CELLS`` or
   more cell-width blocks; the column count is the style frame's, so this check needs a
   frame, like the fill check.
**The spread's entry** is stated per spread, not failed: `Spread.entry` names the piece the
eye enters by (the largest still, else the largest block) and `Spread.contested` says whether a
rival claims it — a lesser piece set larger than the entry's title, or a second still at
``COMPETITOR`` of the entry's frame. The entries are the ranking the arrangement search uses
(`critic.rhythm.score`'s second and third numbers), because no template makes every day clean
yet: see the measured rejections in `harness-local/agent-workflow/evidence/dk0416/handoff.md`.

**The grid** is the owner's other demand (plan §8.0, same night): a quarter-page cell
must look like a quarter. Blocks laid side by side in one row share one top, one bottom and
one byline height, within ``ALIGN_PX``; a grid row that prints fewer cells than the page's
columns, while the missing column's band prints nothing, leaves an empty cell.

**Fill** is how much of the body box each column reaches, and the deepest band that prints
nothing: the owner's "a page ends full" (plan §8.0, 16 November night). The cover, contents
and end panel print fill in the report and are never failed by it: their air is drawn.

**Spreads** pair as the reader's do: pages 1-2, 3-4, ... (`docs/reader-rebuild-design.md`,
"A five-page edition is A1 A2 / B1 C1 / D1"). A spread of cover, contents or end panel is
exempt and reported, not scored: the cover is designed, not paced.

**Pacing** is the weight of each spread in page order: the largest block's share of the
spread's printed block area, in ``[0, 1]``. ``flatness`` is the population standard
deviation of that series: `0.0` is a paper that never changes pace. It is deliberately not
a target; the loop's rule is that the plot must not be flat (`art-direction-loop.md`).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import pstdev

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame

from .geometry import Box, boxes_of, column_bottoms, column_spans, head_band, page_content
from .piece import Block, Kind, blocks_of, contested, entry_of  # noqa: F401 -- re-exported
from .rules.base import RuleRow

#: How many times larger the dominant block must be than the next one.
DOMINANCE = 1.8

#: The supporting cast's size bands, as a share of the dominant block's area. Two bands
#: could be 1/2 and 1/25; the bands exist so "two sizes" is a number and not a mood.
SIZE_BANDS = (0.5, 0.25, 0.1)

#: The longest run of one block kind a spread may print in reading order.
MAX_RUN = 3

#: How many blocks of one kind make a page monotonous even when nothing else prints on it.
MIN_KIND_PAGE = 3

#: The share of a page's body box a column must fill to count as full (`FILL_SHARE`), and
#: how many body lines the deepest empty band may be. The owner's numbers, 16 November: "a
#: page ends full (each column filled to its foot, within a line or two)".
FILL_SHARE = 0.92
BAND_LINES = 3

#: The grid's numbers (owner, 16 November, "a quarter-page cell must look like a quarter"):
#: cells in one row agree within a pixel, a row is read at a four-pixel tolerance, and a page
#: needs this many cell-width blocks before its rows are a grid at all.
ALIGN_PX = 1
ROW_TOLERANCE_PX = 4
GRID_MIN_CELLS = 3

#: Page roles that are designed rather than paced: the cover, the contents and the end panel.
FRONT_MATTER = ("cover", "contents", "back-cover")

#: The codes that say a spread's reader cannot get in: no dominant, no cast at two sizes, a run
#: of one kind, a page of one kind, and a spread with no printed piece at all (`rhythm.entry`).
#: A spread without one of these has its entry, whatever its fill; the search ranks a clear
#: entry above a full page (`flow.arrange`).
#:
#: `Spread.contested` is the finer reading and is **stated, never failed**: a rival piece on the
#: spread reaches the record as `arrangement.chosen`'s `clarity` (`flow.arrange`), because no
#: template makes every day uncontested yet and a failing code would trade a full page for it.
HIERARCHY_CODES = (
    "rhythm.dominance",
    "rhythm.cast_sizes",
    "rhythm.run",
    "rhythm.single_kind",
    "rhythm.entry",
)


@dataclass(frozen=True)
class Spread:
    """One spread's pieces, its failures, and what its weight means for the pacing chart."""

    pages: tuple[int, ...]
    blocks: tuple[Block, ...]
    failures: tuple[RuleRow, ...]
    fill: float = 1.0
    band_px: int = 0
    contested: bool = False
    """Whether a rival piece claims the spread's entry: a second still at `COMPETITOR` of the
    entry's frame, or a lesser piece set larger than the entry's title. A spread the eye cannot
    enter is the owner's defect (18 November); it is stated here and ranked (`flow.arrange`),
    not failed, because the composer cannot yet make every day satisfy it."""

    @property
    def passes(self) -> bool:
        """Whether the spread answers all five checks."""
        return not self.failures

    @property
    def dominant(self) -> Block | None:
        """The largest piece, or None for a spread with no printed piece at all."""
        if not self.blocks:
            return None
        return max(self.blocks, key=lambda one: one.area_px)

    @property
    def single(self) -> bool:
        """A spread of one piece: nothing to mix, so the dominance checks pass by default."""
        return len(self.blocks) == 1

    @property
    def entry(self) -> Block | None:
        """The piece the eye enters the spread by: the largest still, else the largest block.

        The squint reads a still as one mass and prose as texture, so the biggest picture
        decides where a reader starts even when a paragraph's box is larger.
        """
        return entry_of(self.blocks)

    @property
    def entered(self) -> bool:
        """Whether the spread gives the reader one place to start (`HIERARCHY_CODES`)."""
        return not any(one.code in HIERARCHY_CODES for one in self.failures)

    @property
    def weight(self) -> float:
        """The dominant piece's share of the spread's printed areas, in `[0, 1]`."""
        total = sum(one.area_px for one in self.blocks)
        dominant = self.dominant
        return dominant.area_px / total if dominant is not None and total else 0.0

    @property
    def filled(self) -> bool:
        """Whether every column of the spread reaches the foot, within the rule's share."""
        return self.fill >= FILL_SHARE

    @property
    def codes(self) -> tuple[str, ...]:
        """The failed checks' codes, in check order."""
        return tuple(one.code for one in self.failures)

    @property
    def reasons(self) -> tuple[Reason, ...]:
        """The failures as the contracts' structured reasons, for a caller that stores them."""
        return tuple(one.finding for one in self.failures)


@dataclass(frozen=True)
class Rhythm:
    """One edition's measured spreads, its exempt spreads, and the numbers made of them."""

    edition_id: str
    spreads: tuple[Spread, ...]
    front: tuple[Spread, ...] = ()

    @property
    def exempt(self) -> tuple[tuple[int, ...], ...]:
        """The front-matter spreads' pages: they report fill and are never scored."""
        return tuple(one.pages for one in self.front)

    @property
    def passing(self) -> tuple[Spread, ...]:
        """The spreads that answer every check."""
        return tuple(one for one in self.spreads if one.passes)

    @property
    def score(self) -> float:
        """The share of measured spreads that pass; `1.0` when there is nothing to measure."""
        return len(self.passing) / len(self.spreads) if self.spreads else 1.0

    @property
    def entered(self) -> tuple[Spread, ...]:
        """The spreads that give the reader one place to start, in page order."""
        return tuple(one for one in self.spreads if one.entered)

    @property
    def entry_score(self) -> float:
        """The share of measured spreads with one entry; `1.0` when nothing is measured."""
        return len(self.entered) / len(self.spreads) if self.spreads else 1.0

    @property
    def contested(self) -> tuple[Spread, ...]:
        """The spreads a rival piece also claims, in page order."""
        return tuple(one for one in self.spreads if one.contested)

    @property
    def clarity(self) -> float:
        """The share of measured spreads whose entry no rival claims; `1.0` when none are."""
        return 1.0 - len(self.contested) / len(self.spreads) if self.spreads else 1.0

    @property
    def failing(self) -> tuple[Spread, ...]:
        """The spreads that fail, in page order."""
        return tuple(one for one in self.spreads if not one.passes)

    @property
    def fills(self) -> tuple[float, ...]:
        """The lowest column fill of each measured spread, in page order."""
        return tuple(one.fill for one in self.spreads)

    @property
    def pacing(self) -> tuple[float, ...]:
        """One weight per measured spread, in page order."""
        return tuple(round(one.weight, 4) for one in self.spreads)

    @property
    def flatness(self) -> float:
        """The pacing series' spread: `0.0` is perfectly flat, a lone spread counts as flat."""
        return round(pstdev(self.pacing), 4) if len(self.spreads) > 1 else 0.0


def rhythm(plan: PagePlan, *, frame: Frame | None = None) -> Rhythm:
    """Measure every spread of one edition.

    `frame` is the style's page the plan was composed in. Without it checks 1 to 5 still
    run; the fill check (6) needs the body box and the body line height, which a page plan
    does not carry.
    """
    measured, front = _split(plan)
    return Rhythm(
        edition_id=plan.edition_id,
        spreads=tuple(_spread(pages, frame) for pages in measured),
        front=tuple(_spread(pages, frame, score=False) for pages in front),
    )


def spreads_of(plan: PagePlan, *, frame: Frame | None = None) -> tuple[Spread, ...]:
    """The measured spreads, in page order."""
    return rhythm(plan, frame=frame).spreads


def checks_of(spread: Spread) -> tuple[RuleRow, ...]:
    """The five checks, as the failures they produced."""
    return spread.failures


def pacing_of(measured: Rhythm) -> tuple[float, ...]:
    """The pacing series: the dominant block's area share, one number per spread."""
    return measured.pacing


def flatness(measured: Rhythm) -> float:
    """The pacing series' spread, the number the pacing chart must not leave at zero."""
    return measured.flatness


# --- one spread at a time --------------------------------------------------------------


def _split(plan: PagePlan) -> tuple[list[tuple[Page, ...]], list[tuple[Page, ...]]]:
    """The measured spreads, and the front-matter spreads left out of the score."""
    measured: list[tuple[Page, ...]] = []
    front: list[tuple[Page, ...]] = []
    ordered = sorted(plan.pages, key=lambda page: page.n)
    for index in range(0, len(ordered), 2):
        pair = tuple(ordered[index : index + 2])
        content = tuple(one for one in pair if one.role not in FRONT_MATTER)
        if content:
            measured.append(content)
        else:
            front.append(pair)
    return measured, front


def _spread(pages: tuple[Page, ...], frame: Frame | None, *, score: bool = True) -> Spread:
    """One spread: its pieces, merged across the fold, and the checks they fail."""
    merged: dict[tuple[str, str], list[Block]] = {}
    for page in pages:
        for block in blocks_of(page):
            key = _block_key(page, block)
            merged.setdefault(key, []).append(block)
    blocks = tuple(_merge(ones) for ones in merged.values())
    fill, band = _fill(pages, frame)
    return Spread(
        pages=tuple(page.n for page in pages),
        blocks=blocks,
        failures=_checks(pages, blocks, frame) if score else (),
        fill=fill,
        band_px=band,
        contested=contested(blocks) if score else False,
    )


def _block_key(page: Page, block: Block) -> tuple[str, str]:
    """A key stable across the fold, so the lead is one piece on both pages.

    A block built from an item is keyed by the item. A block built from a group stem is
    keyed by the stem and the page's section, so two different desks never merge.
    """
    if block.item_id is not None:
        return ("item", block.item_id)
    return ("group", f"{block.kind}:{page.section}")


def _merge(blocks: Sequence[Block]) -> Block:
    """One piece printed on one or both pages of the spread: the first one's box, the area sum.

    The title and the still are each the piece's largest, because a piece that prints its
    title on one page and its picture on the other is one entry point either way.
    """
    first = blocks[0]
    return Block(
        kind=first.kind,
        page_n=first.page_n,
        area_px=sum(one.area_px for one in blocks),
        x_px=first.x_px,
        y_px=first.y_px,
        w_px=first.w_px,
        h_px=first.h_px,
        item_id=first.item_id,
        credit_y=first.credit_y,
        title_px=max(one.title_px for one in blocks),
        picture_px=max(one.picture_px for one in blocks),
    )


def _checks(
    pages: Sequence[Page], blocks: Sequence[Block], frame: Frame | None
) -> tuple[RuleRow, ...]:
    """The six checks of plan §8.0, as the failures they produced."""
    first_n = pages[0].n
    failures: list[RuleRow] = []
    ranked = sorted(blocks, key=lambda one: one.area_px, reverse=True)
    if (
        len(ranked) >= 2
        and ranked[0].area_px < DOMINANCE * ranked[1].area_px
        and not _pageful(ranked, pages, frame)
    ):
        finding: dict[str, int | float] = {
            "largest": ranked[0].area_px,
            "next_largest": ranked[1].area_px,
            "wanted": DOMINANCE,
        }
        if frame is not None:
            finding["body_fill"] = round(_body_fill(ranked[0], pages, frame), 2)
        failures.append(_fail("rhythm.dominance", first_n, **finding))
    cast = ranked[1:]
    if len(cast) >= 2 and len({_band(one.area_px / ranked[0].area_px) for one in cast}) < 2:
        failures.append(_fail("rhythm.cast_sizes", first_n, cast=len(cast), sizes=1, wanted=2))
    run = _longest_run(blocks)
    if run[1] >= MAX_RUN:
        failures.append(
            _fail("rhythm.run", first_n, kind=run[0], count=run[1], allowed=MAX_RUN - 1)
        )
    for page in pages:
        kinds = Counter(one.kind for one in blocks if one.page_n == page.n)
        if len(kinds) == 1:
            kind, count = next(iter(kinds.items()))
            if count >= MIN_KIND_PAGE:
                failures.append(_fail("rhythm.single_kind", page.n, kind=kind, count=count))
    for page in pages:
        if not _names_an_item(page):
            failures.append(_fail("rhythm.divider", page.n))
    if entry_of(blocks) is None:
        # A spread that prints no piece at all has nothing the eye can enter by, and it passed
        # every other check (dominance needs two blocks, the cast needs two, a run needs one).
        failures.append(_fail("rhythm.entry", first_n, pieces=len(blocks)))
    if frame is not None:
        failures += _underfill(pages, frame)
    failures += _misaligned(pages)
    if frame is not None:
        failures += _empty_cells(pages, frame)
    return tuple(failures)


def _pageful(ranked: Sequence[Block], pages: Sequence[Page], frame: Frame | None) -> bool:
    """Whether the largest block alone fills a page's body box: the squint's own dominant.

    `alone` is the second clause: a spread that prints two pagefuls is a tie, and a tie is
    not a dominant, so the area rule decides that spread. Without the frame the body box is
    unknown, and the check falls back to the ratio.
    """
    if frame is None or len(ranked) < 2:
        return False
    shares = [_body_fill(one, pages, frame) for one in ranked]
    return shares[0] >= FILL_SHARE and all(share < FILL_SHARE for share in shares[1:])


def _body_fill(block: Block, pages: Sequence[Page], frame: Frame) -> float:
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


def _band(share: float) -> int:
    """Which size band a supporting block falls in, 1 the largest: two bands is two sizes."""
    largest_first = enumerate(SIZE_BANDS, 1)
    return next((index for index, edge in largest_first if share >= edge), len(SIZE_BANDS) + 1)


def _longest_run(blocks: Sequence[Block]) -> tuple[str, int]:
    """The longest run of one kind in reading order, and which kind."""
    runs: list[tuple[str, int]] = []
    for block in blocks:
        if runs and runs[-1][0] == block.kind:
            runs[-1] = (block.kind, runs[-1][1] + 1)
        else:
            runs.append((block.kind, 1))
    return max(runs, key=lambda run: run[1], default=("", 0))


def _names_an_item(page: Page) -> bool:
    """Whether the page points at any item, which every page but a divider does."""
    if page.feats or page.rids:
        return True
    return any(
        one.item_id is not None or one.picture_item_id is not None for one in page.primitives
    )


def _fill(pages: Sequence[Page], frame: Frame | None) -> tuple[float, int]:
    """The spread's lowest column fill and its tallest empty band, in page pixels."""
    if frame is None or not pages:
        return 1.0, 0
    fills = [_column_fills(page, frame)[0] for page in pages]
    bands = [_tallest_band(page, frame) for page in pages]
    return round(min(fills), 4), max(bands)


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


def _underfill(pages: Sequence[Page], frame: Frame) -> list[RuleRow]:
    """The sixth check: a page ends full, and an empty band is a defect (plan §8.0)."""
    allowed = BAND_LINES * frame.line_px
    failures: list[RuleRow] = []
    for page in pages:
        lowest, fills = _column_fills(page, frame)
        band = _tallest_band(page, frame)
        if lowest < FILL_SHARE or band > allowed:
            failures.append(
                _fail(
                    "rhythm.underfill",
                    page.n,
                    fill=round(lowest, 3),
                    columns=len(fills),
                    band_px=band,
                    allowed_px=allowed,
                )
            )
    return failures


def _rows(blocks: Sequence[Block], *, minimum: int = 2) -> list[list[Block]]:
    """Blocks grouped into rows: same top within the tolerance, and side by side."""
    rows: list[list[Block]] = []
    for block in sorted(blocks, key=lambda one: (one.y_px, one.x_px)):
        for row in rows:
            if abs(row[0].y_px - block.y_px) <= ROW_TOLERANCE_PX and all(
                _apart(one, block) for one in row
            ):
                row.append(block)
                break
        else:
            rows.append([block])
    return [row for row in rows if len(row) >= minimum]


def _apart(first: Block, second: Block) -> bool:
    """Whether two blocks stand beside each other rather than over each other."""
    return (
        min(first.x_px + first.w_px, second.x_px + second.w_px) - max(first.x_px, second.x_px) <= 0
    )


def _misaligned(pages: Sequence[Page]) -> list[RuleRow]:
    """The seventh check: cells in one row share a top, a foot and a byline height."""
    failures: list[RuleRow] = []
    for page in pages:
        for row in _rows(blocks_of(page)):
            tops = [one.y_px for one in row]
            bottoms = [one.y_px + one.h_px for one in row]
            credits = [one.credit_y for one in row if one.credit_y is not None]
            top = max(tops) - min(tops)
            bottom = max(bottoms) - min(bottoms)
            byline = max(credits) - min(credits) if len(credits) > 1 else 0
            if max(top, bottom, byline) > ALIGN_PX:
                failures.append(
                    _fail(
                        "rhythm.misaligned",
                        page.n,
                        blocks=len(row),
                        top_px=top,
                        bottom_px=bottom,
                        byline_px=byline,
                        allowed_px=ALIGN_PX,
                    )
                )
    return failures


def _empty_cells(pages: Sequence[Page], frame: Frame) -> list[RuleRow]:
    """The eighth check: a grid row prints as many cells as the page has columns."""
    columns = len(frame.columns_px)
    spans = column_spans(frame)
    failures: list[RuleRow] = []
    for page in pages:
        blocks = blocks_of(page)
        cells = [one for one in blocks if _is_cell(one, frame)]
        if len(cells) < GRID_MIN_CELLS:
            continue
        for row in _rows(cells, minimum=1):
            filled = {_column_of(one, spans) for one in row}
            missing = [index for index in range(columns) if index not in filled]
            band_top = min(one.y_px for one in row)
            band_bottom = max(one.y_px + one.h_px for one in row)
            empty = [
                index
                for index in missing
                if not _occupied(spans[index], band_top, band_bottom, blocks)
            ]
            if empty:
                failures.append(
                    _fail(
                        "rhythm.empty_cell",
                        page.n,
                        cells=len(row),
                        columns=columns,
                        row_top_px=band_top,
                    )
                )
    return failures


def _is_cell(block: Block, frame: Frame) -> bool:
    """Whether a block is the width of one of the frame's columns, within a pixel."""
    return any(abs(block.w_px - width) <= ALIGN_PX for width in frame.columns_px)


def _column_of(block: Block, spans: Sequence[tuple[int, int]]) -> int:
    """Which column a block stands in: the one it overlaps most."""
    return max(
        range(len(spans)),
        key=lambda index: (
            min(block.x_px + block.w_px, spans[index][0] + spans[index][1])
            - max(block.x_px, spans[index][0])
        ),
    )


def _occupied(span: tuple[int, int], top: int, bottom: int, blocks: Sequence[Block]) -> bool:
    """Whether anything prints in a column's band, so the cell is not empty."""
    left, width = span
    return any(
        min(one.x_px + one.w_px, left + width) - max(one.x_px, left) > 0
        and min(one.y_px + one.h_px, bottom) - max(one.y_px, top) > 0
        for one in blocks
    )


def _fail(code: str, page_n: int, **params: str | int | float | bool) -> RuleRow:
    """One failure, as the critic's own finding shape: a structured reason and its page."""
    return RuleRow(Reason(kind="limit", code=code, params=dict(params)), page_n)


def score(plan: PagePlan, frame: Frame) -> tuple[float, float, float]:
    """The judge `flow.compose` is handed, widened to two numbers about the whole edition.

    The numbers, most important first: the share of spreads that pass every check; the share
    that give the reader one place to start (`Spread.entered`, which a spread that fails only
    the fill check still has); and the share whose entry no rival claims (`Spread.contested`).
    The last two are finer readings of the same pages, so they never contradict the first —
    they decide between two papers the first cannot separate, which is the tie-break the
    arrangement search needed (`flow.arrange`, and the parked equal-grid note).
    """
    measured = rhythm(plan, frame=frame)
    return measured.score, measured.entry_score, measured.clarity
