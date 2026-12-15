"""The plan a solved walk produces: numbering, pointers, contract, `place`, `solve`.

The walk (`walk_state.py`, dispatched by `walk.py`) fills the paper; this module
reads what it printed and
turns it into a `LayoutPlan`: a story's parts are numbered, jump pointers are
hung, a cut tail is marked, and the winner is refused if it breaks the page
contract. `place` lays one explicit column-span assignment out; `solve` scores
the candidate set and keeps the best (docs/composer-design.md §5).
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import replace
from datetime import tzinfo

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    LayoutPlan,
    Section,
    candidates,
    honours_roles,
    score,
    spans_with_widths,
)
from app.composition.errors import EditionPageLimitError
from app.composition.measure import Measurer
from app.composition.page_contract import (
    INSIDE_ROWS,
    MASTHEAD_ROWS,
    PageContractError,
    PageSnapshot,
    PlacementRow,
    check,
)
from app.composition.sheet import (
    Cursor,
    PageGeometry,
    Paper,
    Placement,
)
from app.composition.typography import TypeSpec
from app.composition.walk import Walk, fit_section, walk_section

__all__ = ["place", "solve"]

# `A1`, `AA3`: the label the page CHECK allows (the letter is 1-2 characters).
_PAGE_LABEL = re.compile(r"^([A-Z]+)(\d+)$")


def _page_order(label: str) -> tuple[int, int] | None:
    """A page label as (letters, number), or None for one nobody can have written.

    Labels are `letter + number` (`A1`, `AA3`). Comparing them as text puts
    `A10` before `A2`, so the pointer guard compares the two parts.
    """
    match = _PAGE_LABEL.match(label)
    if match is None:
        return None
    letters = 0
    for char in match.group(1):
        letters = letters * 26 + (ord(char) - 64)
    return letters, int(match.group(2))


def _is_later_page(target: str, page: str) -> bool:
    """True only when `target` is a page the reader has not turned to yet.

    A pointer may name neither its own page (redundant) nor an earlier one: a
    story the reader has passed is behind them, not ahead (ADR-0045 \u00a72).
    """
    ahead, here = _page_order(target), _page_order(page)
    return ahead is not None and here is not None and ahead > here


def _number_parts(
    placements: Sequence[Placement],
    stopped: set[tuple[uuid.UUID, str]],
) -> tuple[Placement, ...]:
    """Number a story's parts, hang the jump pointers, and mark a cut tail.

    Done once, after the whole paper is solved, because the number of parts is
    only known then. Parts are numbered per *placement*, not per item: a brief on
    the front page and the full story it points at are two units of the same
    item, and neither continues the other.
    """

    def unit_key(placement: Placement) -> tuple[uuid.UUID, str]:
        return (placement.item_version_id, placement.block_key)

    totals: dict[tuple[uuid.UUID, str], int] = {}
    for placement in placements:
        totals[unit_key(placement)] = totals.get(unit_key(placement), 0) + 1
    seen: dict[tuple[uuid.UUID, str], int] = {}
    numbered: list[Placement] = []
    for placement in placements:
        key = unit_key(placement)
        position = seen.get(key, 0) + 1
        seen[key] = position
        numbered.append(replace(placement, part=position, parts=totals[key]))

    # Parts of one unit link by unit sequence, not adjacency: a block tail
    # drained at section end continues after a neighbouring block has
    # printed, and the jump pointer must still name the unit's next page.
    next_page: dict[int, str | None] = {}
    ahead: dict[tuple[uuid.UUID, str], str] = {}
    for index in range(len(numbered) - 1, -1, -1):
        next_page[index] = ahead.get(unit_key(numbered[index]))
        ahead[unit_key(numbered[index])] = numbered[index].page
    behind: dict[tuple[uuid.UUID, str], str] = {}
    linked: list[Placement] = []
    for index, placement in enumerate(numbered):
        key = unit_key(placement)
        continued = behind.get(key)
        behind[key] = placement.page
        linked.append(
            replace(
                placement,
                continues_on_page=next_page[index],
                continued_from_page=continued,
            )
        )

    # A unit whose tail stopped at the ceiling says so on its last part, so the
    # page prints the cut rather than the story simply ending (page-contract §4).
    last_of_unit: dict[tuple[uuid.UUID, str], int] = {}
    for index, placement in enumerate(linked):
        last_of_unit[unit_key(placement)] = index
    marked = [
        replace(placement, display={**placement.display, "truncated": True})
        if unit_key(placement) in stopped and last_of_unit[unit_key(placement)] == index
        else placement
        for index, placement in enumerate(linked)
    ]

    # A brief on the front page is a pointer: the same item prints in full
    # later in the paper, so the teaser names that page (docs/page-contract.md
    # §3). The pointer is not a continuation; the brief is still one part.
    first_full_page: dict[uuid.UUID, str] = {}
    for placement in marked:
        unit = placement.display.get("unit")
        if unit in ("lead", "story") and placement.item_version_id not in first_full_page:
            first_full_page[placement.item_version_id] = placement.page
    pointed: list[Placement] = []
    for placement in marked:
        target = first_full_page.get(placement.item_version_id)
        if (
            placement.display.get("unit") in ("brief", "rail")
            and placement.continues_on_page is None
            and target is not None
            and target != placement.page
        ):
            placement = replace(placement, continues_on_page=target)
        pointed.append(placement)

    # A contents line names the page where its story prints in full (ADR-0045).
    # The letter is stored, so the renderer never recomputes it. A pointer whose
    # story printed nowhere has no page to name: it is not drawn, and it writes
    # no cut row, because the item's own section already said why it was left
    # out. The rows it reserved stay spare.
    contents: list[Placement] = []
    for placement in pointed:
        if placement.display.get("look") != "contents":
            contents.append(placement)
            continue
        target = first_full_page.get(placement.item_version_id)
        if target is None:
            continue
        # A pointer names a page the reader has not turned to yet (ADR-0045
        # §2). Naming its own page is a lie by redundancy — the reader is
        # looking at the story — so that line is not drawn at all. Naming an
        # earlier page is a lie outright, but the entry itself is true: the line
        # prints and keeps its row, without a page to send the reader back to.
        if target == placement.page:
            continue
        if not _is_later_page(target, placement.page):
            contents.append(placement)
            continue
        contents.append(replace(placement, display={**placement.display, "pointer": target}))
    return tuple(contents)


def _plan(walk: Walk) -> LayoutPlan:
    return LayoutPlan(
        placements=_number_parts(walk.placed, walk.stopped),
        page_count=walk.paper.page_count,
        dropped=tuple(walk.dropped),
        cuts=tuple(walk.cuts),
        notes=tuple(walk.notes),
    )


def _enforce_contract(
    plan: LayoutPlan,
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> None:
    """Refuse a plan that breaks the page contract (docs/page-contract.md).

    The composer does not hope a page is legal: it builds the same snapshot the
    conformance check reads and raises if any bound is broken. A violation here
    is a composer bug, not a reader's problem.
    """
    rows = [
        PlacementRow(
            item=str(placement.item_version_id),
            section=placement.section_key,
            block=placement.block_key,
            page=placement.page,
            row=placement.row,
            col=placement.col,
            span=placement.col_span,
            rows=placement.row_span,
            part=placement.part,
            parts=placement.parts,
            role=(
                "tile"
                if placement.role == "tile"
                # A contents line is bounded as a line: its two headline lines
                # are a measurer fact, and the pointer's own bound counts rows,
                # not the entry gap the listing charges (ADR-0045 §5).
                else "line"
                if placement.display.get("look") == "contents"
                else str(placement.display.get("unit", "story"))
            ),
        )
        for placement in plan.placements
    ]
    snapshot = PageSnapshot(
        rows=tuple(rows),
        page_count=plan.page_count,
        rows_per_page=geometry.rows_per_page(type_spec.leading_px),
        section_pages={section.key: section.pages for section in sections},
        columns=geometry.columns,
        content_width_px=geometry.content_width_px,
        gutter_px=geometry.gutter_px,
        notes=tuple((note.page, note.row) for note in plan.notes),
    )
    errors = tuple(v for v in check(snapshot, type_spec=type_spec) if v.severity == "error")
    if errors:
        raise PageContractError(errors)


def _first_paper(*, masthead: bool, inside_rows: int = 0) -> Paper:
    """The paper's opening sheet.

    `inside_rows` is the index line the first page reserves under the nameplate.
    The composer charges it before solving, because a row taken afterwards would
    shift every page below it and make the map it prints wrong on the day it
    prints.
    """
    rows = MASTHEAD_ROWS + inside_rows if masthead else 0
    return Paper(
        page=Cursor(letter="A", number=1, content_top=rows),
        masthead_rows=rows,
    )


def _new_walk(
    *,
    masthead: bool,
    inside_rows: int = 0,
    geometry: PageGeometry,
    type_spec: TypeSpec,
    measurer: Measurer,
    timezone: tzinfo | None = None,
    overflow: bool = False,
    no_continue: frozenset[str] = frozenset(),
) -> Walk:
    return Walk(
        paper=_first_paper(masthead=masthead, inside_rows=inside_rows),
        geometry=geometry,
        spec=type_spec,
        measurer=measurer,
        timezone=timezone,
        overflow=overflow,
        no_continue=no_continue,
    )


def _print_quiet(walk: Walk) -> Walk:
    """Write the notes of the sections that never found a section after them.

    A quiet section normally prints its line at the top of the next section that
    does print. When the last sections are the quiet ones there is no such
    section, so the notes close the paper instead of being dropped.
    """
    walk.note_quiet()
    return walk


def _print_overflow(walk: Walk) -> Walk:
    """Print the sections' leftovers at the back of the paper (ADR-0047).

    A section that ran past its allowance handed its extra items here instead of
    cutting them, because the reader asked for `overflow: "continue"`. The rows
    keep their own section key, and the fragment has no allowance, so it prints
    until the paper's ceiling. The public plan rejects a winning walk if any
    content was lost at that ceiling (ADR-0051).
    """
    columns = walk.geometry.columns
    for fragment in walk.shed:
        walk = walk_section(
            walk,
            fragment,
            [columns] * len(fragment.blocks),
            opens_paper=False,
        )
    return _print_quiet(walk)


def _require_complete(plan: LayoutPlan, *, allow_ceiling_loss: bool = False) -> LayoutPlan:
    """Reject ceiling losses only after the final candidate has been chosen.

    A paper that would print refuses, because a reader must never receive an
    edition that quietly lost stories at the ceiling (ADR-0051). A *sketch* is
    not that paper: it writes nothing, and the case it exists for is a shape
    whose allowance is larger than any paper can hold. Refusing there refused the
    reader the only view that answers their question, so a caller that draws a
    shape may allow the loss and report it instead.
    """
    if allow_ceiling_loss:
        return plan
    if any(
        cut.code == CUT_MOVED_FOR_SPACE
        and (cut.params.get("reason") == "ceiling" or cut.params.get("partial") is True)
        for cut in plan.cuts
    ):
        raise EditionPageLimitError()
    return plan


def place(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    spans: Sequence[Sequence[int]],
    masthead: bool = True,
    timezone: tzinfo | None = None,
    overflow: bool = False,
    allow_ceiling_loss: bool = False,
    no_continue: frozenset[str] = frozenset(),
) -> LayoutPlan:
    """Lay a paper out for one explicit column-span assignment.

    Kept separate from `solve` so the grid mechanics can be tested directly,
    without depending on which arrangement the objective happens to prefer.
    The index rule is the same as `solve`'s: furniture yields to the news.
    """
    if len(spans) != len(sections):
        raise ValueError("one span pattern per section is required")
    for section, pattern in zip(sections, spans, strict=True):
        if len(pattern) != len(section.blocks):
            raise ValueError(f"section {section.key!r}: one span per block is required")

    inside_rows = INSIDE_ROWS if len(sections) > 1 else 0
    plan = _place_once(
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
        spans=spans,
        masthead=masthead,
        timezone=timezone,
        overflow=overflow,
        inside_rows=inside_rows,
        no_continue=no_continue,
    )
    if not inside_rows or not _front_page_yielded(plan):
        return _require_complete(plan, allow_ceiling_loss=allow_ceiling_loss)
    roomy = _place_once(
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
        spans=spans,
        masthead=masthead,
        timezone=timezone,
        overflow=overflow,
        inside_rows=0,
    )
    return _require_complete(
        roomy if len(roomy.placements) > len(plan.placements) else plan,
        allow_ceiling_loss=allow_ceiling_loss,
    )


def _place_once(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    spans: Sequence[Sequence[int]],
    masthead: bool,
    timezone: tzinfo | None,
    overflow: bool,
    inside_rows: int,
    no_continue: frozenset[str] = frozenset(),
) -> LayoutPlan:
    walk = _new_walk(
        masthead=masthead,
        inside_rows=inside_rows,
        geometry=geometry,
        type_spec=type_spec,
        measurer=Measurer(geometry, type_spec),
        timezone=timezone,
        overflow=overflow,
        no_continue=no_continue,
    )
    for index, (section, pattern) in enumerate(zip(sections, spans, strict=True)):
        walk = fit_section(walk, section, pattern, opens_paper=index == 0)
    walk = _print_overflow(walk)
    plan = _plan(walk)
    _enforce_contract(plan, sections=sections, geometry=geometry, type_spec=type_spec)
    return plan


def solve(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    masthead: bool = True,
    timezone: tzinfo | None = None,
    overflow: bool = False,
    allow_ceiling_loss: bool = False,
    no_continue: frozenset[str] = frozenset(),
) -> LayoutPlan:
    """The best arrangement of the candidate set (docs/composer-design.md §5).

    The index line under the nameplate is furniture, and furniture yields to the
    news: a front page that cannot start its lead in the rows the index leaves is
    asked again without the index, and the wider paper wins. The reader loses a
    map on those days; on the alternative they would lose the lead. The renderer
    draws the index from the rows the composer reserved, so it prints exactly
    when the map was affordable (ADR-0047).
    """
    inside_rows = INSIDE_ROWS if len(sections) > 1 else 0
    plan = _solve_once(
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
        masthead=masthead,
        timezone=timezone,
        overflow=overflow,
        inside_rows=inside_rows,
        no_continue=no_continue,
    )
    if not inside_rows or not _front_page_yielded(plan):
        return _require_complete(plan, allow_ceiling_loss=allow_ceiling_loss)
    roomy = _solve_once(
        sections=sections,
        geometry=geometry,
        type_spec=type_spec,
        masthead=masthead,
        timezone=timezone,
        overflow=overflow,
        inside_rows=0,
    )
    return _require_complete(
        roomy if len(roomy.placements) > len(plan.placements) else plan,
        allow_ceiling_loss=allow_ceiling_loss,
    )


def _front_page_yielded(plan: LayoutPlan) -> bool:
    """True when an opening unit was cut because the first page had no room.

    That cut is the signal that the page is one row short of its own lead, which
    is the only cost the index line can impose that a reader would notice.
    """
    return any(
        cut.code == CUT_MOVED_FOR_SPACE and cut.params.get("reason") == "front_page"
        for cut in plan.cuts
    )


def _solve_once(
    *,
    sections: Sequence[Section],
    geometry: PageGeometry,
    type_spec: TypeSpec,
    masthead: bool,
    timezone: tzinfo | None,
    overflow: bool,
    inside_rows: int,
    no_continue: frozenset[str] = frozenset(),
) -> LayoutPlan:
    """One whole-paper solve at a fixed furniture budget.

    Each section is walked once per candidate, on the sheet the previous
    section's winner left. A section's score therefore sees the state its choice
    really produces, the sheet is carried forward instead of the paper being
    rebuilt, and every item is measured once for the whole solve (TASK-DK0072).
    A candidate the contract would refuse cannot be built, not raised: the gate
    runs once, on the winner.

    Keeping content outranks a prettier page: a candidate that drops items only
    wins when every candidate drops some. A section sheds to its budget either
    way (§9), so the term now compares like with like: fewer sheds, better page.
    """
    measurer = Measurer(geometry, type_spec)
    names: list[str] = []
    walk = _new_walk(
        masthead=masthead,
        inside_rows=inside_rows,
        geometry=geometry,
        type_spec=type_spec,
        measurer=measurer,
        timezone=timezone,
        overflow=overflow,
        no_continue=no_continue,
    )
    for index, section in enumerate(sections):
        if not any(block.items for block in section.blocks):
            names.append("stack")
            continue
        best: tuple[int, int, int] | None = None
        best_walk: Walk | None = None
        best_name = "stack"
        for candidate_index, (name, recipe) in enumerate(candidates(len(section.blocks))):
            # The reader's width replaces the recipe's span for the blocks it
            # pins; everything else about the candidate is unchanged.
            pattern = spans_with_widths(section, recipe)
            if not honours_roles(section, pattern):
                # A block authored as a brief or a rail keeps a narrow column: a
                # rail is something beside a story, not a full-width band.
                continue
            trial = fit_section(walk, section, pattern, opens_paper=index == 0)
            key = (
                len(trial.dropped),
                score(
                    trial.placed[len(walk.placed) :],
                    geometry=geometry,
                    type_spec=type_spec,
                ),
                candidate_index,
            )
            if best is None or key < best:
                best = key
                best_walk = trial
                best_name = name
        if best_walk is not None:
            walk = best_walk
        names.append(best_name)

    walk = _print_overflow(walk)
    plan = replace(_plan(walk), candidate=",".join(names))
    _enforce_contract(plan, sections=sections, geometry=geometry, type_spec=type_spec)
    return plan
