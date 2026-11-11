"""The art-directed target, written as a plan.

A target is a decision about proportion: how tall the plate is, how narrow the
lead's measure, where the rail ends, which page changes rhythm. Those decisions
are hand-made here. The rows are measured, because a hand-guessed row is a claim
the drawing would have to fake.

Because the target is a plan, it is checked like a generated edition and drawn
by the same code. Its ambition is therefore a specification the planner can be
compared against, not a picture beside it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..model import Scenario
from . import events
from .devices import (
    PageState,
    Pending,
    catch_up,
    primary_rail,
    quiet_close,
    stacked_bands,
)
from .fitting import fit_part
from .measure import Measure
from .plan import EditionPlan, PagePlan, Part, Region


@dataclass(frozen=True, slots=True)
class Step:
    """One region a person has decided to print, and how much room it gets."""

    slot: str
    item_id: str
    role: str
    layout: str
    col: int
    span: int
    row: int
    room: int
    start: int | None = None
    """Where to resume. `None` continues from what the target has printed."""

    blocks: int | None = None
    """Take exactly this many blocks, when the decision is a count, not a fit."""

    step: str | None = None
    """The ladder step this placement prints at. Hierarchy is authored."""


def _page(
    m: Measure, number: int, section: str, device: str, steps: list[Step], cursor: dict[str, int]
) -> PagePlan:
    regions: list[Region] = []
    capacity = m.capacity_for(number)
    for step in steps:
        item = m.scenario.item(step.item_id)
        start = cursor.get(step.item_id, 0) if step.start is None else step.start
        if start >= len(item.body):
            raise ValueError(f"{step.item_id} has no block {start} left for {step.slot}")
        limit = min(step.room, capacity) if step.room else capacity
        plate_here = any(other.role == "plate" and other.item_id == step.item_id for other in steps)
        if step.role == "plate":
            index = m.plate_index(item)
            if index is None:
                raise ValueError(f"{step.item_id} has no picture to print as a plate")
            if step.row + m.plate_rows(item, step.span) > capacity:
                raise ValueError(f"plate {step.slot} runs past the foot of page {number}")
            regions.append(
                Region(
                    slot=step.slot,
                    role="plate",
                    layout="plate",
                    span=step.span,
                    row=step.row,
                    rows=m.plate_rows(item, step.span),
                    part=Part(item.id, index, index),
                    col=step.col,
                    caption=str(item.body[index].get("caption") or "") or None,
                )
            )
            cursor[item.id] = max(cursor.get(item.id, 0), index + 1)
            continue
        if step.role == "brief":
            height = m.brief_height(item, step.span)
            if not m.brief_complete(item, step.span):
                raise ValueError(f"brief {item.id} would clip at span {step.span}")
            if step.row + height > capacity:
                raise ValueError(f"brief {step.slot} runs past the foot of page {number}")
            regions.append(
                Region(
                    slot=step.slot,
                    role="brief",
                    layout="brief",
                    span=step.span,
                    row=step.row,
                    rows=height,
                    part=Part(item.id, 0, len(item.body) - 1),
                    col=step.col,
                    type_role="brief",
                )
            )
            cursor[item.id] = len(item.body)
            continue
        remaining = len(item.body) - start
        wanted = remaining if step.blocks is None else min(step.blocks, remaining)
        fitted = fit_part(
            m,
            item,
            start,
            span=step.span,
            role=step.role,
            room=limit - step.row,
            plate=not plate_here,
            step=step.step,
            minimum=1,
            allow_quote=True,
            first=start == 0,
            wanted=wanted,
            allowed_events=m.enabled_events,
        )
        if fitted is None:
            raise ValueError(f"{step.slot} cannot place a block of {item.id}")
        end = fitted.end
        region = Region(
            slot=step.slot,
            role=step.role,
            layout=step.layout,
            span=step.span,
            row=step.row,
            rows=fitted.rows,
            part=Part(item.id, start, end),
            col=step.col,
            type_role=step.step or step.role,
        )
        regions.append(events.apply(region, fitted.chosen))
        cursor[item.id] = end + 1
    # A plate shares the edge of the text it opens, so the picture is a panel
    # and not a stamp with a hole under it.
    for index, region in enumerate(regions):
        if region.role != "plate":
            continue
        partner = next(
            (
                other
                for other in regions[index + 1 :]
                if other.type_role != "plate" and other.part.item_id == region.part.item_id
            ),
            None,
        )
        if partner is not None and partner.rows > region.rows:
            regions[index] = replace(region, rows=partner.rows)
    return PagePlan(number=number, section=section, device=device, regions=tuple(regions))


def _complete(
    m: Measure,
    pages: list[PagePlan],
    cursor: dict[str, int],
    scenario: Scenario,
    brief_ids: list[str],
) -> None:
    """Print what the hand-made pages left, with the planner's own devices.

    The first pages state the proportion. These pages finish the paper, so the
    target is a complete edition that can be checked and compared, not a cover
    with nothing behind it.
    """
    stories = [
        Pending(item_id, cursor.get(item_id, 0))
        for item_id in scenario.all_item_ids()
        if cursor.get(item_id, 0) < len(scenario.item(item_id).body) and item_id not in brief_ids
    ]
    briefs = [scenario.item(item_id) for item_id in brief_ids if cursor.get(item_id, 0) == 0]
    while stories or briefs:
        number = len(pages) + 1
        state = PageState(number, "Continued", tuple(stories), tuple(briefs), False)
        # The hand target obeys the same rules as the planner: a continuation
        # takes the measure, and a page of continuations is a catch-up page.
        draft = (
            stacked_bands(m, state)
            or primary_rail(m, state)
            or catch_up(m, state)
            or quiet_close(m, state)
        )
        if draft is None:
            raise ValueError(f"the target cannot complete its material on page {number}")
        pages.append(
            PagePlan(number=number, section="Continued", device=draft.device, regions=draft.regions)
        )
        stories = list(draft.stories)
        briefs = list(draft.briefs)


def compose(scenario: Scenario) -> EditionPlan:
    """The hand-made edition: four pages, each with one idea."""
    m = Measure(scenario)
    scenario = m.scenario
    top1 = m.top_rows(1)
    cap1 = m.capacity_for(1)
    top = m.top_rows(2)
    cap = m.capacity_for(2)
    cursor: dict[str, int] = {}

    pages = [
        # The opening ranks its headline by fit: the plate takes half the
        # measure and the title takes the largest step that still fits beside it.
        _page(
            m,
            1,
            "Front Page",
            "opening-pair",
            [
                Step("plate", "front-lead", "plate", "plate", col=0, span=6, row=top1, room=0),
                Step(
                    "lead",
                    "front-lead",
                    "lead",
                    "feature-pair",
                    col=6,
                    span=6,
                    row=top1,
                    room=cap1,
                    step=m.headline_step(
                        scenario.item("front-lead"),
                        6,
                        start=1,
                        plate=False,
                        room=cap1 - top1,
                    ),
                ),
            ],
            cursor,
        ),
        # The second page keeps the lead at the wider step and sets the arriving
        # story a rank lower, so the page has one entry point, not two.
        _page(
            m,
            2,
            "Front Page",
            "primary-rail",
            [
                Step(
                    "primary",
                    "front-lead",
                    "continuation",
                    "quiet-measure",
                    col=0,
                    span=6,
                    row=top,
                    room=cap - 10,
                    step="feature",
                ),
                Step(
                    "rail",
                    "city-hall",
                    "story",
                    "quiet-measure",
                    col=6,
                    span=6,
                    row=top,
                    room=cap - 10,
                    step="story",
                ),
                Step("brief", "ferry", "brief", "brief", col=0, span=6, row=cap - 9, room=9),
                Step("brief", "market", "brief", "brief", col=6, span=6, row=cap - 9, room=9),
            ],
            cursor,
        ),
        # The rhythm changes: a full band, then two equal columns, then briefs.
        _page(
            m,
            3,
            "Front Page",
            "stacked-bands",
            [
                Step(
                    "band",
                    "city-hall",
                    "continuation",
                    "dense-columns",
                    col=0,
                    span=12,
                    row=top,
                    room=top + 12,
                    step="feature",
                ),
                Step(
                    "left",
                    "tide-study",
                    "story",
                    "quiet-measure",
                    col=0,
                    span=6,
                    row=top + 12,
                    room=cap - 8,
                    step="story",
                ),
                Step(
                    "right",
                    "gallery",
                    "story",
                    "quiet-measure",
                    col=6,
                    span=6,
                    row=top + 12,
                    room=cap - 8,
                    step="story",
                ),
                Step("brief", "notice", "brief", "brief", col=0, span=6, row=cap - 9, room=9),
                Step("brief", "winner", "brief", "brief", col=6, span=6, row=cap - 9, room=9),
            ],
            cursor,
        ),
        # The close is allowed to breathe, and its headings step down again.
        _page(
            m,
            4,
            "Culture",
            "quiet-close",
            [
                Step(
                    "primary",
                    "tide-study",
                    "continuation",
                    "quiet-measure",
                    col=0,
                    span=6,
                    row=top,
                    room=cap - 8,
                    step="feature",
                ),
                Step(
                    "rail",
                    "gallery",
                    "continuation",
                    "quiet-measure",
                    col=6,
                    span=6,
                    row=top,
                    room=top + 20,
                    step="story",
                ),
                Step(
                    "foot",
                    "theatre",
                    "story",
                    "quiet-measure",
                    col=6,
                    span=6,
                    row=top + 21,
                    room=cap,
                    step="story",
                ),
            ],
            cursor,
        ),
    ]
    _complete(m, pages, cursor, scenario, ["ferry", "market", "notice", "winner", "weather"])
    return EditionPlan(
        name="target",
        label="Art-directed target",
        caveat=(
            "A hand-made arrangement of the same fictional sources, measured by "
            "the production measurer and drawn by the experimental drawing. It "
            "states the intended proportion; it is not evidence that the planner "
            "can reach it, and it is not the production reader."
        ),
        tokens=m.tokens(),
        pages=tuple(pages),
        decisions=(
            "Page 1: a tall plate beside a narrow measure; briefs answer at the foot.",
            "Page 2: the lead keeps the wide measure, a new story enters beside it.",
            "Page 3: rhythm changes — a band, two narrower stories, briefs below.",
            "Page 4: the close breathes; a continuation, a short, a list.",
        ),
        notes=("Hand-authored placement; rows measured.",),
    )


__all__ = ["Step", "compose"]
