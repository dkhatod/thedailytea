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

**The five checks**, one `RuleRow` per failure (`kind = limit`), against the spread's pages:

1. `rhythm.dominance`: the largest block's area is at least ``DOMINANCE`` times the next
   largest. A spread of one block passes: there is nothing to mix with.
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
from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame

from .geometry import boxes_of, column_bottoms, page_content
from .rules.base import RuleRow

#: The kinds of piece a spread can carry. The measure's own vocabulary, not a contract's.
Kind = Literal["article", "tile", "row", "opener", "other"]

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

#: Page roles that are designed rather than paced: the cover, the contents and the end panel.
FRONT_MATTER = ("cover", "contents", "back-cover")

#: Roles that are furniture: they carry no piece and are not measured.
FURNITURE = ("masthead", "folio", "rule")


@dataclass(frozen=True)
class Block:
    """One piece printed on a spread, with the page and the box a screenshot can compare."""

    kind: Kind
    page_n: int
    area_px: int
    x_px: int
    y_px: int
    w_px: int
    h_px: int
    item_id: str | None = None


@dataclass(frozen=True)
class Spread:
    """One spread's pieces, its failures, and what its weight means for the pacing chart."""

    pages: tuple[int, ...]
    blocks: tuple[Block, ...]
    failures: tuple[RuleRow, ...]
    fill: float = 1.0
    band_px: int = 0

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


def blocks_of(page: Page) -> tuple[Block, ...]:
    """The pieces one page prints, in reading order."""
    buckets: dict[tuple[str, str], list[Primitive]] = {}
    pending: list[Primitive] = []
    for primitive in page.primitives:
        if _furniture(primitive):
            continue
        key = _key(primitive)
        if key is None:
            pending.append(primitive)
            continue
        bucket = buckets.setdefault(key, [])
        bucket.extend(pending)
        pending = []
        bucket.append(primitive)
    if pending:
        if buckets:
            next(iter(reversed(list(buckets.values())))).extend(pending)
        else:
            buckets[("loose", page.section or "page")] = pending
    return tuple(_block(page.n, key, primitives) for key, primitives in buckets.items())


# --- one page at a time ----------------------------------------------------------------


def _furniture(primitive: Primitive) -> bool:
    """A masthead, a folio or a rule carries no piece of the edition."""
    return (
        primitive.item_id is None
        and primitive.picture_item_id is None
        and primitive.group_id is None
        and primitive.role in FURNITURE
    )


def _key(primitive: Primitive) -> tuple[str, str] | None:
    """What a primitive belongs to: an item first, then a named group, else nothing yet."""
    item = primitive.item_id or primitive.picture_item_id
    if item is not None:
        return ("item", item)
    if primitive.group_id is not None:
        return ("group", primitive.group_id.split(":", 1)[0])
    return None


def _block(page_n: int, key: tuple[str, str], primitives: Sequence[Primitive]) -> Block:
    """One piece: its kind, its box and its area."""
    left = min(one.x_px for one in primitives)
    top = min(one.y_px for one in primitives)
    right = max(one.x_px + one.w_px for one in primitives)
    bottom = max(one.y_px + one.h_px for one in primitives)
    return Block(
        kind=_kind(key, primitives),
        page_n=page_n,
        area_px=(right - left) * (bottom - top),
        x_px=left,
        y_px=top,
        w_px=right - left,
        h_px=bottom - top,
        item_id=key[1] if key[0] == "item" else None,
    )


def _kind(key: tuple[str, str], primitives: Sequence[Primitive]) -> Kind:
    """Which of the measure's five kinds this piece is."""
    if any(one.block_index is not None for one in primitives):
        return "article"
    if key[0] == "group":
        if key[1] == "desk":
            return "opener"
        return "row" if key[1] == "rundown" else "other"
    if any(one.type == "picture" for one in primitives):
        return "tile"
    return "row"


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
    """One piece printed on one or both pages of the spread: the first one's box, the area sum."""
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
    )


def _checks(
    pages: Sequence[Page], blocks: Sequence[Block], frame: Frame | None
) -> tuple[RuleRow, ...]:
    """The six checks of plan §8.0, as the failures they produced."""
    first_n = pages[0].n
    failures: list[RuleRow] = []
    ranked = sorted(blocks, key=lambda one: one.area_px, reverse=True)
    if len(ranked) >= 2 and ranked[0].area_px < DOMINANCE * ranked[1].area_px:
        failures.append(
            _fail(
                "rhythm.dominance",
                first_n,
                largest=ranked[0].area_px,
                next_largest=ranked[1].area_px,
                wanted=DOMINANCE,
            )
        )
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
    if frame is not None:
        failures += _underfill(pages, frame)
    return tuple(failures)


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


def _fail(code: str, page_n: int, **params: str | int | float | bool) -> RuleRow:
    """One failure, as the critic's own finding shape: a structured reason and its page."""
    return RuleRow(Reason(kind="limit", code=code, params=dict(params)), page_n)
