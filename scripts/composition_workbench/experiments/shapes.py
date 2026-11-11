"""The ``shapes`` experiment: a page declares its regions before it holds type.

The production page is a vertical run: every block starts at column 0, below the
block before it. That is why the paper reads as a list even when each block is
well set. A newspaper page instead has a **shape** — a band across the top, a
wide measure beside a narrower column, a continuation that is wider than the part
before it.

This experiment proves the shape is expressible and drawable *today*:

- it measures with the production measurer (`backend/app/composition/measure.py`),
  at the span each region actually prints at, so no estimate is involved;
- it hands the reader a `row`/`col`/`span` rect per segment, so two regions share
  a band instead of stacking;
- the reader draws it, and if it cannot, the sheet overflows where the region
  was declared too small.

It cannot decide whether a shape is *good*, whether the split is at the right
proportion, or whether the paper's contract should allow it. Those are the owner's
and the ADR's calls (TASK-DK0189, TASK-DK0190).
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, replace
from typing import Any

from app.composition.measure import ROLES, BlockItem, Measurer
from app.composition.page_bounds import MASTHEAD_ROWS, SECTION_BAND_ROWS  # noqa: F401
from app.composition.page_bounds import STRIP_ROWS as SOFT_BOTTOM
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec

from ..emit import charged_height
from ..model import Item, Scenario, SectionSpec
from ..results import COMPOSED, ExperimentResult, Omission, Page, Rect, Segment

NAME = "shapes"
LABEL = "Shapes: a band, a wide measure beside a margin column"
CAVEAT = (
    "A page-shape study, drawn by the production reader from declared regions. It "
    "measures with the production measurer at each region's span, so it shows what "
    "the reader draws and what it overflows. It cannot judge whether a shape is "
    "good, whether the proportion is right, or whether the paper's contract should "
    "allow regions at all."
)

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42c-c004fc964ff0")

SECTION_SPAN = 12


@dataclass(frozen=True, slots=True)
class Shape:
    """One page shape: the regions it offers and how much each may hold."""

    name: str
    label: str
    band_max: int
    """Briefs allowed in the top band. Zero means the page has no band."""

    main_span: int
    margin_span: int
    margin_max: int
    """Briefs the margin column may hold beside the main measure."""


SHAPES: dict[str, Shape] = {
    "eight-four": Shape(
        name="eight-four",
        label="a band, an eight-column measure, a four-column margin",
        band_max=1,
        main_span=8,
        margin_span=4,
        margin_max=2,
    ),
    "seven-five": Shape(
        name="seven-five",
        label="a band, a seven-column measure, a five-column margin",
        band_max=1,
        main_span=7,
        margin_span=5,
        margin_max=1,
    ),
}

WIDE = Shape(
    name="wide",
    label="one full-width measure",
    band_max=0,
    main_span=SECTION_SPAN,
    margin_span=0,
    margin_max=0,
)

SHAPE = SHAPES["eight-four"]
"""The split used for every second sheet, and for the opening."""


def _block_item(scenario: Scenario, item: Item, *, plate: bool = True) -> BlockItem:
    # The version id names the treatment: the measurer caches rows by it, so a
    # no-plate measurement sharing an id with the plate one would return the plate's
    # rows and the fallback would decide on a fiction.
    return BlockItem(
        item_version_id=uuid.uuid5(
            _NAMESPACE, f"{scenario.name}:{item.id}:{'plate' if plate else 'text'}"
        ),
        text="\n\n".join(str(block.get("text", "")) for block in item.body),
        blocks=tuple(dict(block) for block in item.body),
        title=item.title,
        summary=item.deck,
        byline=item.byline,
        source=item.source,
        image_url=item.image if plate else None,
    )


def _role(name: str) -> Any:
    return ROLES[name]


class _Pages:
    """Measure one item's blocks, and know how many rows each costs."""

    def __init__(self, scenario: Scenario, *, plate: bool = True) -> None:
        self.scenario = scenario
        self.geometry = PageGeometry()
        self.spec = TypeSpec()
        self.measurer = Measurer(self.geometry, self.spec)
        self.capacity = self.geometry.rows_per_page(self.spec.leading_px)
        #: Whether an opening is measured with its promoted plate. A plate is what
        #: a story's cover picture costs at the top of its first placement; when the
        #: plate is what makes the opening taller than a page, the composer retries
        #: without it and the picture prints at its own block instead.
        self.plate = plate
        #: Stories whose opening gave the plate up. The decision belongs to the
        #: story, not to the page: a story that opened without its plate prints
        #: without it on every later page too. Leaving the continuation plated
        #: charged its picture to a plate that no later part draws — the picture
        #: then appeared in neither the plate nor the runs, and it was lost.
        self.unplated: set[str] = set()
        self._rows: dict[tuple[str, int, str, bool], tuple[int, ...]] = {}

    def promotable(self, item: Item, span: int, role: str) -> bool:
        """Whether the page contract lets this cover print as a plate."""
        if not item.image:
            return False
        return self.measurer.plate(
            _block_item(self.scenario, item, plate=True), span, _role(role)
        )

    def plated(self, item: Item, span: int = SECTION_SPAN, role: str = "story") -> bool:
        """Which model measures this story: with its plate, or without it.

        Promotability belongs here, not only in the drawing decision. A cover the
        contract refuses to promote never draws a plate, so charging its rows
        reserved space no reader sees and scored shapes for a page nobody printed:
        a banner cover measured as a plate, drawn as nothing, and the page came
        out short by the plate's rows.
        """
        if not self.plate or item.id in self.unplated:
            return False
        return self.promotable(item, span, role)

    def with_unplated(self, item_id: str) -> _Pages:
        """This page model, with one more story measured without its plate.

        A fallback must be *trialled* under exactly the model that will be
        committed. Trialling with a globally unplated model and committing with a
        per-story one measures a page two ways whenever it also carries another
        story's continuation: the score then comes from a page nobody printed.
        Caches are shared because their keys name the item and the treatment.
        """
        clone = type(self).__new__(type(self))
        clone.scenario = self.scenario
        clone.geometry = self.geometry
        clone.spec = self.spec
        clone.measurer = self.measurer
        clone.capacity = self.capacity
        clone.plate = self.plate
        clone.unplated = set(self.unplated) | {item_id}
        clone._rows = self._rows
        return clone

    def plate_decision(self, item: Item, span: int, role: str) -> bool:
        """Whether this placement *draws* a promoted plate.

        This is the *story's* answer, not the placement's: the story prints a
        plate on its first part, and every part of it then suppresses the body's
        copy of that picture. A continuation that said `false` made the reader
        reprint the cover inside the text, so the same photograph appeared twice.

        The model says how the page was measured; this says what the reader
        draws, and the two differ for a cover the page contract refuses to
        promote — a 1100x100 banner is a divider, not a photograph. Emitting the
        model flag drew a 390 px plate in a 156 px placement and overflowed page
        C57 by 205 px, on a document whose plan and emission agreed perfectly.
        """
        if role in {"brief", "rail"}:
            return False
        return self.plated(item, span, role)

    def rows(self, item: Item, span: int, role: str) -> tuple[int, ...]:
        key = (item.id, span, role, self.plated(item, span, role))
        cached = self._rows.get(key)
        if cached is None:
            cached = self.measurer.rows(
                _block_item(self.scenario, item, plate=self.plated(item, span, role)),
                span,
                _role(role),
            )
            self._rows[key] = cached
        return cached

    def height(self, item: Item, span: int, role: str, start: int, end: int) -> int:
        """The rows this range costs, by the same rule the document charges."""
        return charged_height(
            tuple(dict(block) for block in item.body),
            self.rows(item, span, role),
            start,
            end,
            clearance=True,
        )

    def take(self, item: Item, span: int, role: str, start: int, room: int) -> int:
        """How many whole blocks fit in `room` rows, never cutting one in half."""
        used = 0
        taken = 0
        for row in self.rows(item, span, role)[start:]:
            if used + row > room:
                break
            used += row
            taken += 1
        return taken


def _placed(
    item: Item,
    start: int,
    end: int,
    role: str,
    span: int,
    rect: Rect,
    *,
    part: int = 1,
    parts: int = 1,
    plate: bool | None = None,
    plate_model: bool | None = None,
    summary: bool = False,
) -> Segment:
    return Segment(
        item_id=item.id,
        block_start=start,
        block_end=end,
        layout="support-brief" if role in {"brief", "rail"} else "solver-story",
        role=role,
        span=span,
        part=part,
        parts=parts,
        rect=rect,
        plate=plate,
        plate_model=plate_model,
        summary=summary,
    )


def _run_segments(
    pages: _Pages, item: Item, start: int, role: str, span: int = SECTION_SPAN
) -> list[tuple[int, int]]:
    """Split one item's remaining blocks across whole pages, never mid-block."""
    ranges: list[tuple[int, int]] = []
    cursor = start
    while cursor < len(item.body):
        taken = pages.take(item, span, role, cursor, pages.capacity)
        if taken == 0:
            # One block taller than a whole page: print it alone and say so.
            taken = 1
        ranges.append((cursor, cursor + taken - 1))
        cursor += taken
    return ranges


def _fill_region(
    pages: _Pages,
    span: int,
    col: int,
    row_start: int,
    capacity: int,
    stories: list[list[Any]],
    briefs: list[Item],
    role_of: dict[str, str],
    section_of: dict[str, str],
    page_section: list[str | None],
    *,
    brief_limit: int | None = None,
    only_section: str | None = None,
    summary_ids: frozenset[str] = frozenset(),
) -> list[Segment]:
    """Place whole units into one region until it is full.

    A story is a cursor into its own blocks, so it keeps its place across pages and
    a continuation prints before any new story starts. A brief is atomic and never
    splits. No block is ever cut, so a region may end short; the caller fills that
    slack from the other queue.

    A second section may begin in the same region, under the department label the
    page contract charges for it (ADR-0018). A unit from an *earlier* section is
    refused: reading order is the page's order.
    """
    segments: list[Segment] = []
    row = row_start
    while stories and row < capacity:
        item, cursor = stories[0]
        role = role_of[item.id]
        section = section_of[item.id]
        before = page_section[0]
        label = SECTION_BAND_ROWS if before is not None and before != section else 0
        taken = pages.take(item, span, role, cursor, capacity - row - label)
        if taken == 0:
            # The head unit's next block does not fit. Look ahead inside the same
            # section for one that does: a block boundary must not waste a sheet.
            swap = next(
                (
                    index
                    for index, (other, other_cursor) in enumerate(stories[1:], start=1)
                    if section_of[other.id] == section
                    and pages.take(other, span, role_of[other.id], other_cursor, capacity - row) > 0
                ),
                None,
            )
            if swap is None:
                break
            stories.insert(0, stories.pop(swap))
            continue
        end = cursor + taken - 1
        height = pages.height(item, span, role, cursor, end)
        if row + label + height > capacity:
            break
        row += label
        page_section[0] = section
        segments.append(
            _placed(
                item,
                cursor,
                end,
                role,
                span,
                Rect(row, col, span, height),
                plate=pages.plate_decision(item, span, role),
                plate_model=pages.plated(item, span, role),
            )
        )
        row += height
        if end + 1 >= len(item.body):
            stories.pop(0)
        else:
            stories[0] = [item, end + 1]

    placed_briefs = 0
    while briefs and row < capacity:
        if brief_limit is not None and placed_briefs >= brief_limit:
            break
        item = briefs[0]
        section = section_of[item.id]
        if only_section is not None and section != only_section:
            break
        before = page_section[0]
        label = SECTION_BAND_ROWS if before is not None and before != section else 0
        height = pages.height(item, span, "brief", 0, len(item.body) - 1)
        if row + label + height > capacity:
            break
        row += label
        page_section[0] = section
        segments.append(
            _placed(
                item,
                0,
                len(item.body) - 1,
                "brief",
                span,
                Rect(row, col, span, height),
                summary=item.id in summary_ids,
            )
        )
        row += height
        briefs.pop(0)
        placed_briefs += 1
    return segments


def _paginate(
    pages: _Pages,
    shape: Shape,
    stories: list[list[Any]],
    briefs: list[Item],
    role_of: dict[str, str],
    section_of: dict[str, str],
    *,
    first: bool,
    reserve_brief: bool = False,
    top_rows: int = 0,
    teasers: list[Item] | None = None,
) -> tuple[Page, int]:
    """One sheet: fill every region the shape offers, then report what it used."""
    # The page's measurement model is the one its opening story is measured by,
    # captured before the regions consume the queue: the emitter must measure every
    # placement on the page the same way, or the drawn page costs different rows
    # than the plan reserved.
    opening = stories[0][0] if stories else None
    page_plate = (
        pages.plated(opening, shape.main_span, role_of[opening.id])
        if opening is not None and opening.id in role_of
        else False
    )

    page_section: list[str | None] = [None]
    segments: list[Segment] = []
    # A sheet that opens a section prints its label inside the first placement
    # (the reader prepends it), so those rows are charged before anything else.
    row = top_rows

    # The band first: full-width entries across the top of the page.
    band = briefs[: shape.band_max]
    for item in band:
        section = section_of[item.id]
        if page_section[0] is not None and section != page_section[0]:
            break
        height = pages.height(item, SECTION_SPAN, "brief", 0, len(item.body) - 1)
        if row + height > pages.capacity:
            break
        page_section[0] = section
        segments.append(
            _placed(
                item,
                0,
                len(item.body) - 1,
                "brief",
                SECTION_SPAN,
                Rect(row, 0, SECTION_SPAN, height),
            )
        )
        briefs.pop(0)
        row += height

    # The margin beside the measure holds briefs, and — when the experiment
    # offers them — a teaser: an unstarted story printed as a pointer, so the
    # reader can see what comes next. The teaser is not consumed: the story still
    # prints in full, in source order, on a later sheet.
    margin_used = row
    teaser_ids = frozenset(item.id for item in teasers or ())
    if shape.margin_span:
        # Without teasers this is the *same list* the main region reads, so a brief
        # the margin takes is gone from the queue. Copying it here printed `market`
        # on page 2 and again on page 5: both regions saw the same brief.
        column = briefs if not teasers else [*briefs, *teasers]
        margin = _fill_region(
            pages,
            shape.margin_span,
            shape.main_span,
            row,
            pages.capacity,
            [],
            column,
            role_of,
            section_of,
            page_section,
            brief_limit=1 if teasers else shape.margin_max,
            only_section=page_section[0],
            summary_ids=teaser_ids,
        )
        segments.extend(margin)
        if teasers:
            left = {id(item) for item in column}
            briefs[:] = [item for item in briefs if id(item) in left]
        margin_used = max((segment.rect.row + segment.rect.rows for segment in margin), default=row)

    # The measure holds stories, then whatever briefs are left over.
    # A brief held back is a page that will not end with air in it: while stories
    # remain, keep one in reserve for the sheet that would otherwise end short.
    limit = max(0, len(briefs) - 1) if (reserve_brief and stories) else None
    main = _fill_region(
        pages,
        shape.main_span,
        0,
        row,
        pages.capacity,
        stories,
        briefs,
        role_of,
        section_of,
        page_section,
        brief_limit=limit,
    )
    segments.extend(main)
    used = max(
        margin_used,
        max((segment.rect.row + segment.rect.rows for segment in main), default=row),
    )

    # A teaser is a *later-story* pointer. The margin is filled before the main
    # region, so the page it teases can still start on this same page — page C56
    # carried a summary and a full opening of the same story. The full opening
    # already does the teaser's job, so the pointer is dropped and the margin is
    # left as air (never filled for its own sake).
    started_here = {segment.item_id for segment in segments if not segment.summary}
    segments = [
        segment
        for segment in segments
        if not (segment.summary and segment.item_id in started_here)
    ]

    shape_name = "opening" if first else shape.name
    return (
        Page(number=0, segments=tuple(segments), shape=shape_name, plate=page_plate),
        used,
    )


def best_shape(
    pages: _Pages,
    primary: Shape,
    stories: list[list[Any]],
    briefs: list[Item],
    role_of: dict[str, str],
    section_of: dict[str, str],
    *,
    teasers: list[Item] | None = None,
) -> Shape:
    """The fuller of the two measures, with the rhythm breaking a tie.

    A sheet's shape is a decision about the material it has to place, not a fixed
    alternation: the rhythm says what the paper would like next, and a trial fill
    says what the material can actually make full (TASK-DK0191).
    """
    candidates = [
        primary,
        *(shape for shape in (WIDE, SHAPES["eight-four"]) if shape is not primary),
    ]
    best: tuple[Shape, int] | None = None
    for candidate in candidates:
        _, used = _paginate(
            pages,
            candidate,
            copy.deepcopy(stories),
            list(briefs),
            role_of,
            section_of,
            first=False,
            teasers=teasers,
        )
        if best is None or used > best[1]:
            best = (candidate, used)
    return best[0] if best else primary


def _rhythm(index: int) -> Shape:
    """The page shapes after the opening, alternating a wide measure and a split.

    A rhythm, not a slot: a wide page fills easily and rests the eye after a split,
    and the pair repeats only as long as the material asks for it.
    """
    return WIDE if index % 2 == 0 else SHAPES["eight-four"]


def compose(scenario: Scenario) -> ExperimentResult:
    pages_of = _Pages(scenario)
    pages: list[Page] = []
    omissions: list[Omission] = []
    role_of: dict[str, str] = {}
    short: list[str] = []

    stories: list[list[Any]] = []
    briefs: list[Item] = []
    sections_of: dict[str, str] = {}
    role_of = {
        item_id: _role_of(section, scenario.item(item_id))
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }
    for section in scenario.sections:
        for block in section.blocks:
            for item_id in block.item_ids:
                sections_of[item_id] = section.key
        lead, section_briefs, section_stories = _split(section, scenario)
        stories.extend([[item, 0] for item in [*lead, *section_stories]])
        briefs.extend(section_briefs)

    # One queue, one paper: a section's material may not be interleaved, so the
    # queue is section-ordered and the filler never reorders it.
    decisions: list[str] = []
    number = 0
    while stories or briefs:
        number += 1
        # The sheet chooses its shape from what it has to place. The rhythm says
        # what the paper would like next; a trial fill says what the material can
        # actually make full, and the fuller one wins. A tie keeps the rhythm.
        primary = SHAPES["eight-four"] if number == 1 else _rhythm(number)
        candidates = [
            primary,
            *(shapes for shapes in (WIDE, SHAPES["eight-four"]) if shapes is not primary),
        ]
        if number == 1:
            candidates = [primary]
        best: tuple[Shape, int] | None = None
        for candidate in candidates:
            _, trial_used = _paginate(
                pages_of,
                candidate,
                copy.deepcopy(stories),
                list(briefs),
                role_of,
                sections_of,
                first=number == 1,
            )
            if best is None or trial_used > best[1]:
                best = (candidate, trial_used)
        shape = best[0] if best else primary
        page, used = _paginate(
            pages_of,
            shape,
            stories,
            briefs,
            role_of,
            sections_of,
            first=number == 1,
        )
        chosen_measure = (
            f"page {number} uses the {shape.name} measure: the rhythm wanted {primary.name}"
            if shape.name != primary.name
            else ""
        )
        if not page.segments:
            if stories:
                # A single block taller than a page: print it alone and say so.
                item, cursor = stories.pop(0)
                role = role_of[item.id]
                height = pages_of.capacity
                page = Page(
                    number=number,
                    segments=(
                        _placed(
                            item,
                            cursor,
                            len(item.body) - 1,
                            role,
                            SECTION_SPAN,
                            Rect(0, 0, SECTION_SPAN, height),
                        ),
                    ),
                    shape="oversize",
                    plate=pages_of.plate,
                )
                omissions.append(
                    Omission(
                        item_id=item.id,
                        code="taller-than-a-page",
                        detail="one block does not fit a page; printed alone at full width",
                        block_start=cursor,
                        block_end=len(item.body) - 1,
                    )
                )
            else:
                # Briefs left that no region would take: print them stacked.
                item = briefs.pop(0)
                height = pages_of.height(item, SECTION_SPAN, "brief", 0, len(item.body) - 1)
                page = Page(
                    number=number,
                    segments=(
                        _placed(
                            item,
                            0,
                            len(item.body) - 1,
                            "brief",
                            SECTION_SPAN,
                            Rect(0, 0, SECTION_SPAN, height),
                        ),
                    ),
                    shape="brief",
                    plate=False,
                )
                used = height
        page = replace(page, number=number)
        pages.append(page)
        if chosen_measure:
            decisions.append(chosen_measure)
        if used < pages_of.capacity - SOFT_BOTTOM and (stories or briefs):
            blocked = stories[0][0].id if stories else briefs[0].id
            short.append(
                f"page {number} ends at row {used} of {pages_of.capacity}: "
                f"the next unit ({blocked}) has no whole block that fits"
            )

    # Every item that prints in more than one part says so, so the reader draws a
    # continuation and not a fresh story.
    by_item: dict[str, list[Segment]] = {}
    for page in pages:
        for segment in page.segments:
            by_item.setdefault(segment.item_id, []).append(segment)
    fixed: list[Page] = []
    for page in pages:
        segments = []
        for segment in page.segments:
            parts = len(by_item[segment.item_id])
            index = by_item[segment.item_id].index(segment) + 1
            segments.append(replace(segment, part=index, parts=parts))
        fixed.append(replace(page, segments=tuple(segments)))

    decisions = [
        "the opening prints as a band, an eight-column measure and a four-column margin",
        "after the opening, each sheet is filled before the next starts, and the "
        "fuller of the two measures wins",
        "a brief is atomic and shares the margin or the band; a story keeps its "
        "cursor across pages",
        "every region is measured by the production measurer at the span it prints at",
        *([f"a sheet ended short: {item}" for item in short] if short else []),
    ]
    return ExperimentResult(
        name=NAME,
        label=LABEL,
        caveat=CAVEAT,
        pages=tuple(fixed),
        omissions=tuple(omissions),
        decisions=tuple(decisions),
        warnings=tuple(short),
        status=COMPOSED,
    )


def _role_of(section: SectionSpec, item: Item) -> str:
    """The role the section's own block gives this item.

    The reader types a block from its layout, so the experiment may not invent a
    role: a story printed as a brief is measured short and drawn long
    (TASK-DK0189, `results.role_problems`).
    """
    for block in section.blocks:
        if item.id in block.item_ids:
            if block.style == "lead":
                return "lead"
            if block.style in {"brief", "rail", "compact"}:
                return "brief"
            return "story"
    return "story"


def _split(section: SectionSpec, scenario: Scenario) -> tuple[list[Item], list[Item], list[Item]]:
    """The section's items, in the roles its blocks authored."""
    lead: list[Item] = []
    briefs: list[Item] = []
    stories: list[Item] = []
    for block in section.blocks:
        bucket = briefs if block.style in {"brief", "rail", "compact"} else stories
        if block.style == "lead":
            bucket = lead
        for item_id in block.item_ids:
            bucket.append(scenario.item(item_id))
    return lead, briefs, stories


__all__ = ["CAVEAT", "LABEL", "NAME", "SHAPE", "SHAPES", "WIDE", "compose"]
