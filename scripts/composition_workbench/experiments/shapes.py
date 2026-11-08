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

import uuid
from dataclasses import dataclass, replace
from typing import Any

from app.composition.measure import ROLES, BlockItem, Measurer
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec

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

SHAPE = SHAPES["eight-four"]
"""The one shape this experiment composes. A second shape is a second constant."""


def _block_item(scenario: Scenario, item: Item) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid5(_NAMESPACE, f"{scenario.name}:{item.id}"),
        text="\n\n".join(str(block.get("text", "")) for block in item.body),
        blocks=tuple(dict(block) for block in item.body),
        title=item.title,
        summary=item.deck,
        byline=item.byline,
        source=item.source,
        image_url=item.image,
    )


def _role(name: str) -> Any:
    return ROLES[name]


class _Pages:
    """Measure one item's blocks, and know how many rows each costs."""

    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.geometry = PageGeometry()
        self.spec = TypeSpec()
        self.measurer = Measurer(self.geometry, self.spec)
        self.capacity = self.geometry.rows_per_page(self.spec.leading_px)
        self._rows: dict[tuple[str, int, str], tuple[int, ...]] = {}

    def rows(self, item: Item, span: int, role: str) -> tuple[int, ...]:
        key = (item.id, span, role)
        cached = self._rows.get(key)
        if cached is None:
            cached = self.measurer.rows(_block_item(self.scenario, item), span, _role(role))
            self._rows[key] = cached
        return cached

    def height(self, item: Item, span: int, role: str, start: int, end: int) -> int:
        return max(1, sum(self.rows(item, span, role)[start : end + 1]))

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


def _opening(
    pages: _Pages, shape: Shape, lead: Item, briefs: list[Item]
) -> tuple[list[Segment], int, list[Item]]:
    """The shaped page, the blocks of the lead it prints, and the briefs it left."""
    segments: list[Segment] = []
    row = 0
    band = briefs[: shape.band_max]
    for item in band:
        height = pages.height(item, SECTION_SPAN, "brief", 0, len(item.body) - 1)
        if row + height > pages.capacity:
            break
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
        row += height
    band_used = len(segments)

    margin_row = row
    margin: list[Segment] = []
    for item in briefs[band_used:]:
        if len(margin) >= shape.margin_max:
            break
        height = pages.height(item, shape.margin_span, "brief", 0, len(item.body) - 1)
        if margin_row + height > pages.capacity:
            break
        margin.append(
            _placed(
                item,
                0,
                len(item.body) - 1,
                "brief",
                shape.margin_span,
                Rect(margin_row, shape.main_span, shape.margin_span, height),
            )
        )
        margin_row += height

    room = pages.capacity - row
    taken = max(1, pages.take(lead, shape.main_span, "lead", 0, room))
    end = taken - 1
    height = pages.height(lead, shape.main_span, "lead", 0, end)
    segments.append(
        _placed(lead, 0, end, "lead", shape.main_span, Rect(row, 0, shape.main_span, height))
    )
    segments.extend(margin)
    used = {segment.item_id for segment in segments}
    return segments, taken, [item for item in briefs if item.id not in used]


def compose(scenario: Scenario) -> ExperimentResult:
    pages: list[Page] = []
    omissions: list[Omission] = []
    decisions: list[str] = [
        f"the opening prints as {SHAPE.label}",
        "every page is measured by the production measurer at the span it prints at",
    ]
    pages_of = _Pages(scenario)

    number = 0
    for section in scenario.sections:
        lead_items, brief_items, story_items = _split(section, scenario)
        if number == 0 and lead_items:
            lead = lead_items[0]
            number += 1
            segments, taken, leftover = _opening(pages_of, SHAPE, lead, brief_items)
            pages.append(
                Page(number=number, segments=tuple(segments), section=section.key, shape=SHAPE.name)
            )
            rest = _run_segments(pages_of, lead, taken, "lead")
            parts = 1 + len(rest)
            pages[0] = Page(
                number=pages[0].number,
                segments=tuple(
                    replace(segment, part=1, parts=parts) for segment in pages[0].segments
                ),
                section=pages[0].section,
                shape=SHAPE.name,
            )
            for index, (start, end) in enumerate(rest, start=2):
                number += 1
                height = pages_of.height(lead, SECTION_SPAN, "lead", start, end)
                pages.append(
                    Page(
                        number=number,
                        segments=(
                            _placed(
                                lead,
                                start,
                                end,
                                "lead",
                                SECTION_SPAN,
                                Rect(0, 0, SECTION_SPAN, height),
                                part=index,
                                parts=parts,
                            ),
                        ),
                        section=section.key,
                        shape="continuation",
                    )
                )
            brief_items = leftover
            lead_items = lead_items[1:]

        for item in [*lead_items, *story_items]:
            # The block authored the role; `docs/paper-page-design.md` says an
            # authored style wins. A word count must never overrule it: the
            # reader derives the type from the block, so a story printed as a
            # brief is measured in one face and drawn in another.
            role = _role_of(section, item)
            ranges = _run_segments(pages_of, item, 0, role)
            for index, (start, end) in enumerate(ranges, start=1):
                number += 1
                height = pages_of.height(item, SECTION_SPAN, role, start, end)
                pages.append(
                    Page(
                        number=number,
                        segments=(
                            _placed(
                                item,
                                start,
                                end,
                                role,
                                SECTION_SPAN,
                                Rect(0, 0, SECTION_SPAN, height),
                                part=index,
                                parts=len(ranges),
                            ),
                        ),
                        section=section.key,
                        shape="run",
                    )
                )

        for item in brief_items:
            height = pages_of.height(item, SECTION_SPAN, "brief", 0, len(item.body) - 1)
            if height > pages_of.capacity:
                omissions.append(
                    Omission(
                        item_id=item.id,
                        code="taller-than-a-page",
                        detail=(
                            f"{height} rows at the full measure; the page holds {pages_of.capacity}"
                        ),
                    )
                )
                continue
            number += 1
            pages.append(
                Page(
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
                    section=section.key,
                    shape="run",
                )
            )

    return ExperimentResult(
        name=NAME,
        label=LABEL,
        caveat=CAVEAT,
        pages=tuple(pages),
        omissions=tuple(omissions),
        decisions=tuple(decisions),
        status=COMPOSED,
    )


def _role_of(section: SectionSpec, item: Item) -> str:
    """The role the section's own block gives this item."""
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


__all__ = ["CAVEAT", "LABEL", "NAME", "SHAPE", "SHAPES", "compose"]
