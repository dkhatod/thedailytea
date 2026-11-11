"""What an experiment returns, and the checks any result must pass.

Every experiment, whether it calls the production solver or a page model of its
own, returns the same shape. That is what lets the gallery compare them and what
lets the checks stay experiment-agnostic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from .model import Scenario


@dataclass(frozen=True, slots=True)
class Rect:
    """Where a segment sits on its page, when the experiment lays out regions.

    A page with rects is a *shape*: a band across the top, a main run beside a
    side column. A page without them is a vertical run, which is what every
    page model could express before. The grid is the production one (12 columns,
    one row per line of type), so a rect an experiment declares is the same
    language `PlacementRow` stores.
    """

    row: int
    col: int
    span: int
    rows: int

    def overlaps(self, other: Rect) -> bool:
        rows = self.row < other.row + other.rows and other.row < self.row + self.rows
        cols = self.col < other.col + other.span and other.col < self.col + self.span
        return rows and cols


@dataclass(frozen=True, slots=True)
class Segment:
    """One story or brief printed on one page.

    `block_start` and `block_end` are inclusive indices into the item's
    **original** body, never into a modified copy. `layout` names the visual
    treatment the renderer draws; an experiment may only use a layout the
    renderer knows. `rect` is present only when the experiment placed this
    segment in a region instead of stacking it in the page's run.
    """

    item_id: str
    block_start: int
    block_end: int
    layout: str
    role: str = "story"
    span: int = 12
    part: int = 1
    parts: int = 1
    note: str | None = None
    rect: Rect | None = None
    summary: bool = False
    """A pointer, not the story's printing (ADR draft, `summary` placements).

    A teaser prints an item's headline and a clipped opening so a reader can see
    what is coming; the story itself still prints in full, in source order. Source
    coverage excludes summary segments, because counting them would report the
    opening as printed twice.
    """
    pointer: str | None = None
    """For a summary placement: the page where the story itself starts.

    Filled once the whole edition is composed, because the story prints later than
    the pointer. `None` on a summary means it could not be resolved, which the
    composer treats as a defect rather than printing a pointer to nowhere.
    """
    plate_model: bool | None = None
    """How *this placement* was measured: with the story's plate charged, or not.

    Distinct from `plate`, which is the story's drawing decision. One page can hold
    an unplated continuation and a plated opening; measuring both with one model
    moved a row (27 planned, 26 emitted) and could overflow the page.
    """
    plate: bool | None = None
    """Whether this story prints its picture as a promoted plate. `None` means
    the experiment did not decide (the emitter recomputes it); `False` is a
    decision, and the emitter must honour it — a page measured without a plate is
    a page the reader must draw without one, or it overflows by the plate's rows."""
    display: dict[str, Any] | None = None
    """The experiment's own drawing plan, when it has one.

    The production control reads a placement the solver already measured and
    planned: rows, plate decision and runs. Re-deriving them in the emitter gave
    that placement 46 rows on a 39-row page (the solver charged 28) and painted
    past the foot of the sheet — the emitter was drawing a page production never
    drew. When this is set, the emitter publishes it instead of computing a second
    opinion."""


@dataclass(frozen=True, slots=True)
class Page:
    number: int
    segments: tuple[Segment, ...]
    section: str = ""
    note: str | None = None
    shape: str = ""
    """The page shape this page declares, when it has one. A label, because
    nothing outside an experiment reads it yet (TASK-DK0189)."""
    plate: bool | None = None
    """Which model measured this page: with the promoted plate, or without it.

    The *measure* question, and it applies to every placement on the page,
    continuations included — their rows were charged by the same model. `None`
    means the experiment did not decide, and the emitter measures the way the
    composer always has. The *draw* question lives on the segment."""


@dataclass(frozen=True, slots=True)
class Omission:
    """A story, or part of one, the experiment did not print, and the coded reason.

    A bounded treatment (a brief) prints the opening of a story and stops. That is
    a legitimate editorial decision, not a silent loss, so it is recorded here
    with the exact block range it left out. `block_start`/`block_end` of `None`
    mean the whole story.
    """

    item_id: str
    code: str
    detail: str = ""
    block_start: int | None = None
    block_end: int | None = None

    def indices(self, body_length: int) -> list[int]:
        start = 0 if self.block_start is None else self.block_start
        end = body_length - 1 if self.block_end is None else self.block_end
        return list(range(start, end + 1))


@dataclass(frozen=True, slots=True)
class ExperimentResult:
    name: str
    label: str
    """What this experiment is, in the owner's terms."""
    caveat: str
    """What the result does *not* prove. Never empty."""
    pages: tuple[Page, ...]
    omissions: tuple[Omission, ...] = ()
    decisions: tuple[str, ...] = ()
    """Source-grounded reasons, shown next to the pages."""
    warnings: tuple[str, ...] = ()
    metrics: dict[str, Any] = field(default_factory=dict)
    status: str = "composed"
    """`composed`, or `refused` when the approach declined the material outright."""


def page_ref(number: int) -> str:
    """A stable page label. The reader groups pages by this string."""
    letter = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    index = max(0, number - 1)
    return f"{letter[index // 26 % 26]}{index + 1}"


COMPOSED = "composed"
REFUSED = "refused"
"""A refusal is a result: the solver's own page limit is evidence, not a crash."""


class Experiment(Protocol):
    name: str
    label: str
    caveat: str

    def compose(self, scenario: Scenario) -> ExperimentResult: ...


def coverage_problems(result: ExperimentResult, scenario: Scenario) -> list[str]:
    """Every original body block prints exactly once, or is explicitly omitted.

    This is the fidelity check the preview experiment lacked: a placement range
    that quietly stops early looks like a clean run. Here it is a reported
    problem.
    """
    problems: list[str] = []
    seen: dict[str, list[int]] = {}
    for page in result.pages:
        for segment in page.segments:
            if segment.summary:
                # A pointer does not print the story; the story still must.
                continue
            seen.setdefault(segment.item_id, []).extend(
                range(segment.block_start, segment.block_end + 1)
            )
    dropped: dict[str, list[int]] = {}
    for omission in result.omissions:
        if omission.item_id not in scenario.items:
            problems.append(f"{omission.item_id}: omitted but not in the scenario")
            continue
        dropped.setdefault(omission.item_id, []).extend(
            omission.indices(len(scenario.item(omission.item_id).body))
        )
    for item_id in scenario.all_item_ids():
        printed = seen.get(item_id, [])
        body_length = len(scenario.item(item_id).body)
        accounted = printed + dropped.get(item_id, [])
        if not printed and not accounted:
            problems.append(f"{item_id}: not printed and not omitted")
            continue
        expected = list(range(body_length))
        if sorted(accounted) != expected:
            missing = sorted(set(expected) - set(accounted))
            twice = sorted({index for index in accounted if accounted.count(index) > 1})
            extra = sorted(set(accounted) - set(expected))
            problems.append(
                f"{item_id}: printed plus omitted does not cover 0..{body_length - 1} "
                f"(missing {missing[:5]}, repeated {twice[:5]}, outside {extra[:5]})"
            )
    return problems


def grid_problems(result: ExperimentResult, columns: int = 12) -> list[str]:
    """A page's regions are inside the grid and never print over each other.

    Without this, a shape experiment that overlaps two regions draws the
    overlap as clipped text and looks like a styling bug rather than a layout
    mistake. Mixing a stacked page with a shaped one is refused too: a page is
    either a run or regions, never half of each.
    """
    problems: list[str] = []
    for page in result.pages:
        rects: list[tuple[str, Rect]] = []
        stacked = 0
        for segment in page.segments:
            rect = segment.rect
            if rect is None:
                stacked += 1
                continue
            label = f"page {page.number}, {segment.item_id}"
            if rect.span < 1 or rect.rows < 1 or rect.row < 0 or rect.col < 0:
                problems.append(f"{label}: rect {rect} is not a positive region")
            if rect.col + rect.span > columns:
                problems.append(f"{label}: rect {rect} leaves the {columns}-column grid")
            for other_label, other in rects:
                if rect.overlaps(other):
                    problems.append(f"{label}: rect {rect} overlaps {other_label} {other}")
            rects.append((label, rect))
        if rects and stacked:
            problems.append(
                f"page {page.number}: mixes {len(rects)} placed regions with {stacked} "
                "stacked segments"
            )
    return problems


BRIEF_ROLES = frozenset({"brief", "rail", "support"})
BRIEF_STYLES = frozenset({"brief", "rail", "compact"})
"""The roles that print short, and the authored block styles that mean one."""


def block_role(style: str) -> str:
    """The role a section block's authored style gives its items."""
    if style == "lead":
        return "lead"
    return "brief" if style in BRIEF_STYLES else "story"


def role_problems(result: ExperimentResult, scenario: Scenario) -> list[str]:
    """A segment prints at the role its own block authored.

    The reader types a block from its layout, so a story labelled a brief is
    measured as six rows and drawn as a 22 px headline with a deck and byline —
    one hidden line per placement, and no check could see it (TASK-DK0189). An
    explicit brief layout (`support-brief`) may narrow a story on purpose; that
    is a decision, not a mismatch.

    The other direction — a brief block whose item prints as a story — is not
    checked: a treatment may widen a brief deliberately, and the workbench cannot
    yet tell that from a mistake.
    """
    style_of = {
        item_id: block.style
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }
    problems: list[str] = []
    for page in result.pages:
        for segment in page.segments:
            style = style_of.get(segment.item_id)
            if style is None or block_role(style) == "brief":
                continue
            if segment.role in BRIEF_ROLES and segment.layout not in {"support-brief"}:
                problems.append(
                    f"{segment.item_id} on page {page.number}: prints as {segment.role!r} "
                    f"inside a {style!r} block, so it is measured short and drawn long"
                )
    return problems


def reading_order_problems(result: ExperimentResult) -> list[str]:
    """Pages are numbered once each, in ascending order, starting at one."""
    numbers = [page.number for page in result.pages]
    if numbers != list(range(1, len(numbers) + 1)):
        return [f"page numbers are {numbers}, expected 1..{len(numbers)}"]
    return []


def empty_result_problems(result: ExperimentResult) -> list[str]:
    problems: list[str] = []
    if not result.pages:
        problems.append("the experiment printed no pages")
    if not result.caveat.strip():
        problems.append("the experiment states no caveat")
    for page in result.pages:
        if not page.segments:
            problems.append(f"page {page.number} is empty")
    for page in result.pages:
        for segment in page.segments:
            if segment.block_end < segment.block_start:
                problems.append(f"{segment.item_id} on page {page.number}: empty block range")
    return problems


def check(result: ExperimentResult, scenario: Scenario) -> list[str]:
    """Every invariant the workbench can prove without a browser."""
    if result.status == REFUSED:
        problems = [] if result.warnings else ["refused without saying why"]
        if result.pages:
            problems.append("refused but still printed pages")
        return [*problems, *empty_caveat_problems(result)]
    return [
        *empty_result_problems(result),
        *reading_order_problems(result),
        *coverage_problems(result, scenario),
        *grid_problems(result),
        *role_problems(result, scenario),
    ]


def empty_caveat_problems(result: ExperimentResult) -> list[str]:
    return [] if result.caveat.strip() else ["the experiment states no caveat"]
