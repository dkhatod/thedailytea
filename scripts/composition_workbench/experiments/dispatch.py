"""The ``dispatch`` experiment: an expressive page model that is not the solver.

This is the workbench's ambitious control. It does not ask the production grid
what it can spare; it starts from a committed editorial look and paginates its own
way:

- an **opening** where the headline and the picture share the page, or where type
  alone carries it when no usable picture exists;
- a **support band** of short entries under the opening;
- **continuations** that alternate a calm wide measure with a denser column page,
  so a long read changes pace instead of scrolling as one undifferentiated block.

Every decision is deterministic and stated in the result, and the experiment
declares what it cannot judge (whether the picture is *good*, whether the story
*deserves* the space). A picture's metadata is evidence of shape, not of value.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..metrics import Metrics, block_rows, fit, rows_for
from ..model import Item, Scenario, SectionSpec
from ..results import ExperimentResult, Omission, Page, Segment

NAME = "dispatch"
LABEL = "Dispatch: paired opening, supporting band, paced continuations"
CAVEAT = (
    "A page model of its own, paginated from a declared text metric and drawn by "
    "the workbench renderer. It is not the production composer, its page count is "
    "not comparable with the solver's, and it cannot judge picture quality."
)


@dataclass(frozen=True, slots=True)
class Treatment:
    """One page treatment: how much text one row holds and how many rows fit."""

    layout: str
    chars_per_line: int
    capacity: int


#: The vocabulary the renderer knows. Adding a treatment here without teaching
#: `render.py` to draw it is caught by the workbench checks.
TREATMENTS: dict[str, Treatment] = {
    # The opening band is furniture: the display headline, the deck and the plate
    # take the upper page, so the opening carries less body text than a full page.
    "feature-pair": Treatment("feature-pair", chars_per_line=54, capacity=15),
    "type-led": Treatment("type-led", chars_per_line=58, capacity=24),
    # A calm continuation at one wide measure.
    "quiet-measure": Treatment("quiet-measure", chars_per_line=104, capacity=26),
    # A denser continuation: four narrow columns.
    "dense-columns": Treatment("dense-columns", chars_per_line=128, capacity=24),
}

SUPPORT_PER_PAGE = 3
"""Most entries in one band: past three they stop reading as a band."""

LEAD_MIN_WORDS = 220
"""Below this a story opens as a support entry, not as the page's opening."""

BRIEF_MAX_WORDS = 180
"""Above this a story earns its own pages rather than a band entry."""

BRIEF_WORDS = 42
"""Words a bounded entry prints before it stops. Bounded, never clipped mid-line."""

ART_MIN_RATIO = 0.55
ART_MAX_RATIO = 2.4
ART_MIN_WIDTH = 700
"""The declared plate range. A banner (ratio ≥ 4) or a small logo is not a plate."""


def usable_art(item: Item) -> bool:
    """Whether the picture's *shape* is worth a plate. Not whether it is good."""
    ratio = item.aspect
    if item.image is None or ratio is None:
        return False
    return ART_MIN_RATIO <= ratio <= ART_MAX_RATIO and (item.image_width or 0) >= ART_MIN_WIDTH


def _words(item: Item) -> int:
    return sum(len(str(block.get("text", "")).split()) for block in item.body)


def choose_lead(items: list[Item]) -> Item:
    """The story that opens the section: art and length, in that order of proof."""
    with_art = [item for item in items if usable_art(item) and _words(item) >= LEAD_MIN_WORDS]
    if with_art:
        return max(with_art, key=_words)
    substantial = [item for item in items if _words(item) >= LEAD_MIN_WORDS]
    if substantial:
        return max(substantial, key=_words)
    return items[0]


def _continuation_layout(part: int) -> str:
    """Alternate calm and dense continuation pages so a long read has a pulse."""
    return "quiet-measure" if part % 2 == 1 else "dense-columns"


def paginate(
    item: Item,
    first_layout: str,
    metrics: Metrics,
) -> list[tuple[int, int, str]]:
    """Split one story into `(block_start, block_end, layout)` parts."""
    parts: list[tuple[int, int, str]] = []
    cursor = 0
    layout = first_layout
    while cursor < len(item.body):
        treatment = TREATMENTS[layout]
        measure = Metrics(
            rows_per_page=treatment.capacity,
            chars_per_line=treatment.chars_per_line,
            line_cost=metrics.line_cost,
            block_gap=metrics.block_gap,
            heading_rows=metrics.heading_rows,
            image_rows=metrics.image_rows,
        )
        taken, _used = fit(rows_for(item.body, measure), cursor, float(treatment.capacity))
        if taken == 0:
            # One block is taller than a whole page at this treatment. Print it
            # alone rather than clipping it: a story that cannot be cut between
            # blocks is still readable on its own page.
            taken = 1
        parts.append((cursor, cursor + taken - 1, layout))
        cursor += taken
        layout = _continuation_layout(len(parts))
    return parts


def brief_end(item: Item) -> int:
    """The last block a bounded entry prints: the opening text, then it stops."""
    budget = 0
    for index, block in enumerate(item.body):
        text = str(block.get("text") or "")
        cost = len(text.split())
        if cost and budget and budget + cost > BRIEF_WORDS:
            return index - 1
        if cost:
            budget += cost
        if budget >= BRIEF_WORDS:
            return index
    return len(item.body) - 1


def _bounded(item: Item) -> tuple[int, list[Omission]]:
    end = brief_end(item)
    if end >= len(item.body) - 1:
        return end, []
    return end, [
        Omission(
            item_id=item.id,
            code="brief-bounded",
            detail=f"bounded entry prints blocks 0..{end} of {len(item.body)}",
            block_start=end + 1,
            block_end=len(item.body) - 1,
        )
    ]


def compose(scenario: Scenario) -> ExperimentResult:
    metrics = Metrics()
    pages: list[Page] = []
    omissions: list[Omission] = []
    decisions: list[str] = []
    warnings: list[str] = []

    for section in scenario.sections:
        _compose_section(
            scenario,
            section,
            metrics,
            pages,
            omissions,
            decisions,
            warnings,
        )

    return ExperimentResult(
        name=NAME,
        label=LABEL,
        caveat=CAVEAT,
        pages=_number_parts(pages),
        omissions=tuple(omissions),
        decisions=tuple(decisions),
        warnings=tuple(warnings),
        metrics={"page_count": len(pages), "treatments": sorted(TREATMENTS)},
    )


def _compose_section(
    scenario: Scenario,
    section: SectionSpec,
    metrics: Metrics,
    pages: list[Page],
    omissions: list[Omission],
    decisions: list[str],
    warnings: list[str],
) -> None:
    items = [scenario.item(item_id) for item_id in dict.fromkeys(section.item_ids)]
    lead = choose_lead(items)
    first_layout = "feature-pair" if usable_art(lead) else "type-led"
    decisions.append(_opening_decision(section, lead, first_layout))
    for item in items:
        if item.image and not usable_art(item):
            decisions.append(_art_refusal(section, item))

    lead_parts = paginate(lead, first_layout, metrics)
    total = len(lead_parts)
    for index, (start, end, layout) in enumerate(lead_parts, start=1):
        segments = [
            Segment(
                item_id=lead.id,
                block_start=start,
                block_end=end,
                layout=layout,
                role="opening" if index == 1 else "continuation",
                span=12,
                part=index,
                parts=total,
            )
        ]
        if index == 1:
            band, band_decisions, band_omissions = _support_band(scenario, section, items, lead)
            segments.extend(band)
            decisions.extend(band_decisions)
            omissions.extend(band_omissions)
        pages.append(Page(number=len(pages) + 1, segments=tuple(segments), section=section.title))

    rest = [item for item in items if item.id != lead.id]
    long_items: list[Item] = []
    for item in rest:
        if _placed(pages, item.id):
            continue
        if _words(item) <= BRIEF_MAX_WORDS:
            end, omitted = _bounded(item)
            pages.append(
                Page(
                    number=len(pages) + 1,
                    segments=(
                        Segment(
                            item_id=item.id,
                            block_start=0,
                            block_end=end,
                            layout="support-brief",
                            role="support",
                            span=4,
                        ),
                    ),
                    section=section.title,
                )
            )
            omissions.extend(omitted)
            decisions.append(f"{section.key}: {item.id} printed as a single support entry")
            continue
        long_items.append(item)

    if long_items:
        _flow_stories(section, long_items, metrics, pages, decisions)

    if section.style == "brief" and any(_words(item) > BRIEF_MAX_WORDS for item in items):
        warnings.append(f"{section.key}: a brief section carried a long story")


def _flow_stories(
    section: SectionSpec,
    items: list[Item],
    metrics: Metrics,
    pages: list[Page],
    decisions: list[str],
) -> None:
    """Flow the remaining stories into full pages, two stories sharing one.

    A story was given its own page in the first draft of this experiment, and the
    page was two-thirds empty: the treatments are generous, so a 2,400-character
    story is eighteen rows of a fifty-row page. Filling the page means the
    continuation rhythm comes from *how* the page is set, not from stretching one
    story over several pages.
    """
    stream: list[tuple[Item, int]] = [
        (item, index) for item in items for index in range(len(item.body))
    ]
    cursor = 0
    page_index = 0
    while cursor < len(stream):
        layout = "dense-columns" if page_index % 2 == 0 else "quiet-measure"
        treatment = TREATMENTS[layout]
        measure = Metrics(
            rows_per_page=treatment.capacity,
            chars_per_line=treatment.chars_per_line,
            line_cost=metrics.line_cost,
            block_gap=metrics.block_gap,
            heading_rows=metrics.heading_rows,
            image_rows=metrics.image_rows,
        )
        rows = [
            block_rows(stream[index][0].body[stream[index][1]], measure)
            for index in range(cursor, len(stream))
        ]
        taken, _used = fit(rows, 0, float(treatment.capacity))
        if taken == 0:
            taken = 1
        chunk = stream[cursor : cursor + taken]
        cursor += taken

        segments: list[Segment] = []
        for item, block_index in chunk:
            if segments and segments[-1].item_id == item.id:
                previous = segments[-1]
                segments[-1] = replace(previous, block_end=block_index)
                continue
            segments.append(
                Segment(
                    item_id=item.id,
                    block_start=block_index,
                    block_end=block_index,
                    layout=layout,
                    role="story",
                    span=12,
                )
            )
        pages.append(Page(number=len(pages) + 1, segments=tuple(segments), section=section.title))
        page_index += 1

    decisions.append(
        f"{section.key}: {len(items)} longer stories share "
        f"{page_index} page(s), alternating a dense page and a calm one"
    )


def _art_refusal(section: SectionSpec, item: Item) -> str:
    if item.aspect and item.image_width:
        return (
            f"{section.key}: {item.id} not promoted — picture ratio {item.aspect:.2f} "
            f"at {item.image_width}px is outside the plate range"
        )
    return f"{section.key}: {item.id} not promoted — picture size is unknown"


def _support_band(
    scenario: Scenario,
    section: SectionSpec,
    items: list[Item],
    lead: Item,
) -> tuple[list[Segment], list[str], list[Omission]]:
    """The band under the opening: the next short stories, in reading order."""
    band: list[Segment] = []
    decisions: list[str] = []
    omissions: list[Omission] = []
    for item in items:
        if item.id == lead.id or _words(item) > BRIEF_MAX_WORDS:
            continue
        if len(band) >= SUPPORT_PER_PAGE:
            break
        end, omitted = _bounded(item)
        band.append(
            Segment(
                item_id=item.id,
                block_start=0,
                block_end=end,
                layout="support-brief",
                role="support",
                span=4,
            )
        )
        omissions.extend(omitted)
        decisions.append(f"{section.key}: {item.id} in the support band beside the opening")
    return band, decisions, omissions


def _placed(pages: list[Page], item_id: str) -> bool:
    return any(segment.item_id == item_id for page in pages for segment in page.segments)


def _number_parts(pages: list[Page]) -> tuple[Page, ...]:
    """Stamp part numbers once the page count per story is known."""
    counts: dict[str, int] = {}
    for page in pages:
        for segment in page.segments:
            counts[segment.item_id] = counts.get(segment.item_id, 0) + 1
    seen: dict[str, int] = {}
    numbered: list[Page] = []
    for page in pages:
        segments: list[Segment] = []
        for segment in page.segments:
            seen[segment.item_id] = seen.get(segment.item_id, 0) + 1
            segments.append(
                replace(
                    segment,
                    part=seen[segment.item_id],
                    parts=counts[segment.item_id],
                )
            )
        numbered.append(replace(page, segments=tuple(segments)))
    return tuple(numbered)


def _opening_decision(section: SectionSpec, lead: Item, layout: str) -> str:
    if layout == "feature-pair":
        ratio = lead.aspect or 0.0
        return (
            f"{section.key}: {lead.id} opens the section — picture ratio {ratio:.2f} "
            f"at {lead.image_width}px is inside the plate range, so headline and "
            f"plate share the page"
        )
    return (
        f"{section.key}: {lead.id} opens the section with type alone — "
        f"no usable plate, so the headline carries the page"
    )
