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
11. **The r9 eyes** (the owner, 19 November) are **stated, never failed**:
   `rhythm.cell_hole` names a cell whose last word or picture stands more than
   ``CELL_HOLE_PX`` above its own foot rule; `rhythm.checkerboard` names a page whose
   consecutive two-cell bands swap the stilled side; `rhythm.counterpoint` names a spread
   whose facing pages both carry a picture set. The failing reading was measured and
   rejected on the corpus — it collapsed fullstory 13 -> 11 pages and live 16 -> 12 — so
   `score` charges each share as its last keys and the pass share stays the composer's floor
   (`harness-local/agent-workflow/evidence/r10-lane4/handoff.md`).
**The spread's entry** is stated per spread, not failed: `Spread.entry` names the piece the
eye enters by (the largest still, else the largest block) and `Spread.contested` says whether a
rival claims it — a lesser piece set larger than the entry's title, or a second still at
``COMPETITOR`` of the entry's frame. The entries are the ranking the arrangement search uses
(`critic.rhythm.score`'s second and third numbers), because no template makes every day clean
yet: see the measured rejections in `harness-local/agent-workflow/evidence/dk0416/handoff.md`.

**A cast of equals** is the other way a spread loses its first step, and the one title and still
cannot see: a page whose pieces all stand at one size, with no block at ``DOMINANCE`` times the
next, gives the reader nothing to enter by (the owner, 19 November, reading the live day's News
grid: "the eye hops among several small, uneven blocks"). The judge **states** the band
(`rhythm.equal_cast`) and the owner's ruling makes it a floor the rank cannot trade away (capture
c6006dd9): a page with ``MIN_EQUALS`` or more equal-weight unranked pieces never prints. The
floor is enforced where a page is chosen: `flow.settle.arrange`'s crowned pass refuses it
and keeps the best trial that clears the named page — and the reading stays a reading, because
folding it into the pass share let the greedy search trade passing spreads for it (measured:
`harness-local/agent-workflow/evidence/dk0419/handoff.md`).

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
from app.curated.contracts.style import AxisSpec, Frame

from .fill import (  # noqa: F401
    BAND_LINES,
    CELL_HOLE_PX,
    COUNTER_CODE,
    FILL_SHARE,
    body_fill,
    cell_holes,
    checkerboards,
    counterpoint,
    fill_of,
    underfill,
)
from .grid import empty_cells, misaligned
from .piece import (  # noqa: F401 -- `contested` and `entry_of` are re-exported
    EQUAL_SHARE,
    Block,
    Kind,
    blocks_of,
    contested,
    entry_of,
    equals,
)
from .rules.rule_finding import RuleRow, _row

#: How many times larger the dominant block must be than the next one.
DOMINANCE = 1.8

#: The supporting cast's size bands, as a share of the dominant block's area. Two bands
#: could be 1/2 and 1/25; the bands exist so "two sizes" is a number and not a mood.
SIZE_BANDS = (0.5, 0.25, 0.1)

#: The longest run of one block kind a spread may print in reading order.
MAX_RUN = 3

#: How many pieces at one size an opener page prints before it is a cast of equals rather than
#: a pair of cells that happen to agree (`critic.piece.equals`).
MIN_EQUALS = 4

#: How many blocks of one kind make a page monotonous even when nothing else prints on it.
MIN_KIND_PAGE = 3

#: Page roles that are designed rather than paced: the cover, the contents, the end panel, and
#: the record. The colophon is the paper's own audit, not a reading page: a record that takes a
#: second page (its blocks are measured; the charts above them cost the first page's room) must
#: not become a second loud spread beside the back, or the paper refuses its own contour rule
#: (`sequence.bind`: two peaks that touch are never a paper — the 30 November record, 2 December).
FRONT_MATTER = ("cover", "contents", "back-cover", "colophon")

#: The codes that say a spread's reader cannot get in: no dominant, no cast at two sizes, a run
#: of one kind, a page of one kind, and a spread with no printed piece at all (`rhythm.entry`).
#: A spread without one of these has its entry, whatever its fill; the search ranks a clear
#: entry above a full page (`flow.settle.arrange`).
#:
#: `Spread.contested` is the finer reading and is **stated, never failed**: a rival piece on the
#: spread reaches the record as `arrangement.chosen`'s `clarity` (`flow.settle.arrange`), because no
#: template makes every day uncontested yet and a failing code would trade a full page for it.
HIERARCHY_CODES = (
    "rhythm.dominance",
    "rhythm.cast_sizes",
    "rhythm.run",
    "rhythm.single_kind",
    "rhythm.entry",
)

#: The codes the judge **states** about a spread and never fails. `rhythm.equal_cast` is the owner's
#: crowd floor (19 November, capture c6006dd9): a page with `MIN_EQUALS` equal-weight unranked
#: pieces never prints. It is stated here rather than failed because the rank's first key is one
#: number for every failure the composition can have, and a floor folded into it is a cost the
#: greedy search pays with passing spreads (measured: dk0419). The floor is enforced where the page
#: is chosen: `flow.settle.arrange`'s crowned pass refuses the incumbent that carries it.
STATED_CODES = ("rhythm.equal_cast",)

#: The code that names the crowd floor, for the callers that read it apart from the other rows.
CAST_CODE = STATED_CODES[0]


@dataclass(frozen=True)
class Spread:
    """One spread's pieces, its failures, and what its weight means for the pacing chart."""

    pages: tuple[int, ...]
    blocks: tuple[Block, ...]
    failures: tuple[RuleRow, ...]
    fill: float = 1.0
    band_px: int = 0
    stated: tuple[RuleRow, ...] = ()
    """The readings the judge states about this spread and never fails (`STATED_CODES`):
    today the opener page's cast of equals, the crowd floor. `Spread.readings` is failures and
    readings."""
    contested: bool = False
    """Whether a rival piece claims the spread's entry: a second still at `COMPETITOR` of the
    entry's frame, or a lesser piece set larger than the entry's title. A spread the eye cannot
    enter is the owner's defect (18 November); it is stated here and ranked (`flow.settle.arrange`),
    not failed, because the composer cannot yet make every day satisfy it."""
    geometry: tuple[RuleRow, ...] = ()
    """The cells' own readings the spread states: dead air inside a cell and a checkerboard of
    stills (`fill.cell_holes`, `fill.checkerboards`). They are stated, not failed, because the
    greedy search pays a failing row with passing spreads (measured on the corpus, r10): the
    search keeps its pass share and charges these shapes through `score`'s last keys."""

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
    def cast(self) -> bool:
        """Whether the opener page is a cast of equals: pieces at one size, none crowning."""
        return any(one.code == CAST_CODE for one in self.stated)

    @property
    def readings(self) -> tuple[RuleRow, ...]:
        """Every structured reading of the spread: the failures, then the stated ones."""
        return (*self.failures, *self.stated, *self.geometry)

    @property
    def counterpoint(self) -> bool:
        """Whether both pages of the spread carry a picture set (`COUNTER_CODE`)."""
        return any(one.code == COUNTER_CODE for one in self.stated)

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
    def casts(self) -> tuple[Spread, ...]:
        """The spreads whose opener page is a cast of equals, in page order."""
        return tuple(one for one in self.spreads if one.cast)

    @property
    def cast_penalty(self) -> float:
        """The share of measured spreads that open on a cast of equals, in `[0, 1]`."""
        return len(self.casts) / len(self.spreads) if self.spreads else 0.0

    @property
    def counterpoints(self) -> tuple[Spread, ...]:
        """The spreads whose facing pages both carry a picture set, in page order."""
        return tuple(one for one in self.spreads if one.counterpoint)

    @property
    def counter_penalty(self) -> float:
        """The share of measured spreads that face a still-heavy page with another, in `[0, 1]`."""
        return len(self.counterpoints) / len(self.spreads) if self.spreads else 0.0

    @property
    def holes(self) -> tuple[Spread, ...]:
        """The spreads with at least one cell holding more than `CELL_HOLE_PX` of air."""
        return tuple(one for one in self.spreads if _coded(one, "rhythm.cell_hole"))

    @property
    def hole_penalty(self) -> float:
        """The share of measured spreads with a hole in a cell, in `[0, 1]`."""
        return len(self.holes) / len(self.spreads) if self.spreads else 0.0

    @property
    def zigzags(self) -> tuple[Spread, ...]:
        """The spreads with at least one checkerboard of stills, in page order."""
        return tuple(one for one in self.spreads if _coded(one, "rhythm.checkerboard"))

    @property
    def zigzag_penalty(self) -> float:
        """The share of measured spreads carrying a checkerboard, in `[0, 1]`."""
        return len(self.zigzags) / len(self.spreads) if self.spreads else 0.0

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
    fill, band = fill_of(pages, frame)
    reading = _equal_cast(pages[0]) if score and pages else None
    stated = [reading] if reading is not None else []
    if score and len(pages) > 1:
        counter = counterpoint(pages)
        if counter is not None:
            stated.append(counter)
    return Spread(
        pages=tuple(page.n for page in pages),
        blocks=blocks,
        failures=_checks(pages, blocks, frame) if score else (),
        fill=fill,
        band_px=band,
        stated=tuple(stated),
        contested=contested(blocks) if score else False,
        geometry=(tuple(_cells(pages)) if score else ()),
    )


def _block_key(page: Page, block: Block) -> tuple[str, str]:
    """A key stable across the fold, so the lead is one piece on both pages.

    A compound container is keyed by its own name across pages, so a plate split over the fold
    is one mass. A block built from an item is keyed by the item. A block built from a group stem
    is keyed by the stem and the page's section, so two different desks never merge.
    """
    if block.group_id is not None:
        return ("compound", block.group_id)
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
        group_id=first.group_id,
    )


def _coded(spread: Spread, code: str) -> bool:
    """Whether one of the spread's stated readings carries a code."""
    return any(one.code == code for one in spread.readings)


def _cells(pages: Sequence[Page]) -> list[RuleRow]:
    """The cells' own readings: dead air inside a cell, and a checkerboard of stills."""
    return [*cell_holes(pages), *checkerboards(pages)]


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
            finding["body_fill"] = round(body_fill(ranked[0], pages, frame), 2)
        failures.append(_row("rhythm.dominance", first_n, **finding))
    cast = ranked[1:]
    if len(cast) >= 2 and len({_band(one.area_px / ranked[0].area_px) for one in cast}) < 2:
        failures.append(_row("rhythm.cast_sizes", first_n, cast=len(cast), sizes=1, wanted=2))
    run = _longest_run(blocks)
    if run[1] >= MAX_RUN:
        failures.append(_row("rhythm.run", first_n, kind=run[0], count=run[1], allowed=MAX_RUN - 1))
    for page in pages:
        kinds = Counter(one.kind for one in blocks if one.page_n == page.n)
        if len(kinds) == 1:
            kind, count = next(iter(kinds.items()))
            if count >= MIN_KIND_PAGE:
                failures.append(_row("rhythm.single_kind", page.n, kind=kind, count=count))
    for page in pages:
        if not _names_an_item(page):
            failures.append(_row("rhythm.divider", page.n))
    if entry_of(blocks) is None:
        # A spread that prints no piece at all has nothing the eye can enter by, and it passed
        # every other check (dominance needs two blocks, the cast needs two, a run needs one).
        failures.append(_row("rhythm.entry", first_n, pieces=len(blocks)))
    if frame is not None:
        failures += underfill(pages, frame)
    failures += misaligned(pages)
    if frame is not None:
        failures += empty_cells(pages, frame)
    return tuple(failures)


def _equal_cast(page: Page) -> RuleRow | None:
    """The opener page's cast of equals, as the reading it states, or `None`.

    A page a reader can enter by crowns one block: its largest is ``DOMINANCE`` times the next.
    A page whose pieces all stand at one size has no such block, and the eye hops among them
    (the owner, 19 November, on the live day's News grid). The reading is stated for the count
    `MIN_EQUALS` and up, from the band `critic.piece.equals` names, so the numbers in the record
    are the ones the eye saw. The owner's ruling makes it a floor, not a preference (capture
    c6006dd9); `flow.settle.arrange` enforces it by refusing a paper that still prints it.
    """
    blocks = blocks_of(page)
    if len(blocks) < MIN_EQUALS:
        return None
    ranked = sorted(blocks, key=lambda one: one.area_px, reverse=True)
    if ranked[0].area_px >= DOMINANCE * ranked[1].area_px:
        return None
    band = equals(blocks)
    if len(band) < MIN_EQUALS:
        return None
    return _row(
        CAST_CODE,
        page.n,
        pieces=len(band),
        size_px=band[0].area_px,
        largest=ranked[0].area_px,
        next_largest=ranked[1].area_px,
        share=EQUAL_SHARE,
    )


def _pageful(ranked: Sequence[Block], pages: Sequence[Page], frame: Frame | None) -> bool:
    """Whether the largest block alone fills a page's body box: the squint's own dominant.

    `alone` is the second clause: a spread that prints two pagefuls is a tie, and a tie is
    not a dominant, so the area rule decides that spread. Without the frame the body box is
    unknown, and the check falls back to the ratio.
    """
    if frame is None or len(ranked) < 2:
        return False
    shares = [body_fill(one, pages, frame) for one in ranked]
    return shares[0] >= FILL_SHARE and all(share < FILL_SHARE for share in shares[1:])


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


def score(plan: PagePlan, frame: Frame, *, extra: tuple[AxisSpec, ...] = ()) -> tuple[float, ...]:
    """The judge `flow.compose` is handed: seven numbers about the whole edition, then the
    form and cover shares and minus the sequence cost (design §4.1).

    The numbers, most important first: the share of spreads that pass every check; the share
    that give the reader one place to start (`Spread.entered`, which a spread that fails only
    the fill check still has); the share whose entry no rival claims (`Spread.contested`);
    **minus the share whose opener page is a cast of equals** (`Rhythm.cast_penalty`), the crowd
    floor's share (c6006dd9); and then the r9 eyes (19 November) as costs — **minus the share of
    spreads with a hole in a cell** (`Rhythm.hole_penalty`), **minus the share carrying a
    checkerboard** (`Rhythm.zigzag_penalty`), and **minus the share whose facing pages both
    carry a picture set** (`Rhythm.counter_penalty`). The last five are finer readings of the
    same pages, so they never contradict the first — they decide between two papers the first
    cannot separate. The floors are not left to this number: `flow.settle.arrange` refuses a paper
    still prints the cast (c6006dd9) and ranks the geometry last, so a hole, a zig-zag or a
    still-heavy pair costs a tie and never a passing spread (the failing reading was measured
    and rejected: it collapsed the corpus, `evidence/r10-lane4/handoff.md`).
    """
    from . import checks, cover_reading, form_reading, sequence

    score_of = checks.score
    measured = rhythm(plan, frame=frame)
    return (
        measured.score,
        measured.entry_score,
        measured.clarity,
        -measured.cast_penalty,
        -measured.hole_penalty,
        -measured.zigzag_penalty,
        -measured.counter_penalty,
        form_reading.score(plan),
        cover_reading.score(plan, frame),
        -sequence.cost(plan),
        *(
            score_of(plan, axis.checks)
            for axis in extra
            if axis.reader == "checks" and axis.slot >= 11
        ),
    )


def cast_pages(plan: PagePlan, frame: Frame | None = None) -> tuple[int, ...]:
    """The opener page of every spread this judge names a cast of equals, in page order.

    The reading `score` charges for, named page by page: a caller above the flow (which may not
    import the critic) asks this to crown exactly the spreads the penalty is about, so the
    composer's trigger and the judge's charge can never disagree about which spread it is.
    """
    return tuple(spread.pages[0] for spread in rhythm(plan, frame=frame).casts)


#: `score` carries the pages its cast penalty is about: `flow.settle.arrange` reads this attribute
#: off the judge it is handed (it never imports the critic), and crowns only those opener pages.
score.cast_pages = cast_pages  # type: ignore[attr-defined]  # a judge carries its own reading
