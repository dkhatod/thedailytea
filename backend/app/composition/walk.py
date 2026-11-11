"""Which strategy walks which block, and how a section is fitted to its pages.

The walk itself is `walk_state`; the strategies are `walk_tiles`, `walk_entries`
and `walk_story`. This module is the only place that decides *what runs next*: a
block's look names its strategy, and a section that does not fit tries the next
candidate arrangement. Nothing here draws a page.

`layout.py` documents the design; `plan.py` reads the finished walk.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    Section,
    resolve_block,
)
from app.composition.capability import fields_of
from app.composition.looks import Resolution, resolve_look
from app.composition.measure import (
    ROLES,
    role_of,
)
from app.composition.page_contract import (
    min_reading_span,
)
from app.composition.sheet import Part, Placement, letter_for
from app.composition.walk_entries import place_entries
from app.composition.walk_state import (
    BLOCK_LABEL,
    REASON_OPENING,
    Walk,
)
from app.composition.walk_story import drain_block_tail, drain_parts, place_story
from app.composition.walk_tiles import place_tile
from app.composition.widths import AUTOMATIC, WidthResolution, resolve_width

__all__ = [
    "BLOCK_LABEL",
    "REASON_OPENING",
    "Walk",
    "fit_section",
    "walk_section",
]


def walk_section(
    walk: Walk, section: Section, pattern: Sequence[int], *, opens_paper: bool
) -> Walk:
    """Place one section on the paper, in its authored block order.

    The walk works on a fork, so the caller gets the section's paper back and
    never loses the one it had: a section that does not fit its budget is laid
    out again without the caller unwinding anything.
    """
    walk = walk.fork()
    # Where the sheet stood before this section opened its band. A section that
    # ends up printing nothing gives the sheet back, so it cannot leave a page
    # that opens nothing (page-contract §3, ADR-0052).
    before_section = walk.paper
    notes_at = len(walk.notes)
    if not any(block.items for block in section.blocks):
        # Nothing to print: leave the sheet where it is for the next section
        # rather than charging it for a band nobody sees. The section stands in
        # line for its one-line note, which prints where it would have been.
        if section.key not in walk.pending_quiet:
            walk.pending_quiet.append(section.key)
        return walk

    started = walk.paper.start_section(letter_for(walk.paper.printed))
    if started is None:
        for block in section.blocks:
            for item in block.items:
                walk.cut(
                    item,
                    CUT_MOVED_FOR_SPACE,
                    section=section.key,
                    block=block.key,
                    reason="ceiling",
                )
        return walk
    walk.paper = started
    # The quiet sections that came before this one take their rows here, at the
    # top of the band: the place they would have printed (ADR-0047).
    walk.note_quiet()

    narrowest = min_reading_span(
        walk.spec,
        content_width_px=walk.geometry.content_width_px,
        columns=walk.geometry.columns,
        gutter_px=walk.geometry.gutter_px,
    )
    started_at = len(walk.placed)
    presented: dict[str, Mapping[str, object]] = {}
    print_facts: dict[uuid.UUID, Mapping[str, object]] = {}
    deferred: list[Part] = []
    for block_index, (block, authored_span) in enumerate(zip(section.blocks, pattern, strict=True)):
        if not block.items:
            continue
        span = max(authored_span, narrowest)
        if walk.paper.page.col + span > walk.geometry.columns:
            walk.paper = walk.paper.next_band()
        walk.paper = walk.paper.new_block()
        # A media panel is never the paper's lead: it groups pictures, and the
        # implicit lead belongs to the opening block of text (ADR-0017).
        style = block.style or (
            "lead" if opens_paper and block_index == 0 and block.media is None else None
        )
        # What the block's items can carry: a look the material cannot fill is
        # refused here, whatever span the page gave the block. A grid look needs
        # every item; a stacked look lets an item that cannot carry it narrow by
        # its own fields, so a page of stories is not turned into headlines by
        # one bodyless item.
        resolved, runs = resolve_block(block, span, style=style)
        look = resolved.look
        # What the reader asked for and what the rules allowed, resolved once.
        # A role beat a width, a look was too narrow, or the material refused it,
        # and `because` says which, so "Why here?" can print it without
        # re-deciding.
        width = resolve_width(block.width, look=look, style=style)
        presented[block.key] = presented_display(resolved, width, span)
        for index, run in enumerate(runs):
            if index:
                # The run before this one may have deferred a continuation. It
                # finishes first, and this run then takes the room it left: the
                # same block reads in source order, whatever looks its items
                # print in (`walk_story.drain_block_tail`). No page is opened
                # here — the placement path opens one only when something does
                # not fit, which is the rule Q104 decided.
                deferred, _drained = drain_block_tail(
                    walk, deferred, block_key=block.key, section=section
                )
            part = block if len(runs) == 1 else replace(block, items=run.items, look=run.look)
            if run.look in ("line", "row", "agenda", "contents"):
                place_entries(walk, part, section=section, span=span, look=run.look)
            elif run.look == "tile":
                place_tile(walk, part, section=section, span=span, look=run.look)
            else:
                role = role_of(style, span) if run.look == look else ROLES[run.look]
                if index > 0 and role.name == ROLES["lead"].name:
                    # The lead is one item: the one that opens the paper.
                    role = ROLES["story"]
                deferred = place_story(
                    walk,
                    part,
                    section=section,
                    span=span,
                    role=role,
                    deferred=deferred,
                )
            if len(runs) > 1:
                for item in run.items:
                    own = resolve_look(
                        span,
                        [item.item_type],
                        look=look,
                        style=style,
                        media=block.media,
                        fields=fields_of(item),
                    )
                    print_facts[item.item_version_id] = presented_display(
                        replace(own, chosen_by=resolved.chosen_by), width, span
                    )
        walk.paper = walk.paper.move_col(span)

    if deferred:
        drain_parts(walk, deferred, section=section)
    if len(walk.placed) == started_at and len(walk.notes) == notes_at:
        # Everything in the section was cut, so its band would print an empty
        # page with a letter nobody can read. Restore the sheet: the next section
        # opens where this one would have. The cuts stand, so the edition still
        # says why.
        walk.paper = before_section
        return walk
    walk.presented(started_at, presented, by_item=print_facts)
    return walk


def presented_display(resolved: Resolution, width: WidthResolution, span: int) -> dict[str, object]:
    """The frozen facts about how one block is presented (ADR-0040).

    Two keys are always present: the look and the span the block printed at.
    The rest appear only when a rule moved something, so a plain block stores
    nothing it does not need.
    """
    facts: dict[str, object] = {
        "look": resolved.look,
        "width": width.width or AUTOMATIC,
        "span": span,
    }
    if resolved.adjusted_from is not None:
        facts["look_adjusted_from"] = resolved.adjusted_from
    if resolved.because is not None:
        facts["look_because"] = resolved.because
    refused = resolved.refusal
    if refused is not None:
        # The refusal itself, so the reader's "why" can print *wanted a story;
        # lacking a body; had a title and a picture* without re-deciding it.
        facts["look_refused"] = refused
    if width.because is not None:
        facts["width_because"] = width.because
    return facts


def fit_section(walk: Walk, section: Section, pattern: Sequence[int], *, opens_paper: bool) -> Walk:
    """Lay one section out inside the pages it was given §9.

    `Section.pages` is a budget, not a label: a section may start new reading
    units on that many pages, and the rest of it is cut for space. A story's
    continuation pages do not count against that budget (ADR-0019): a long
    lead finishes in its section, and the briefs beside it still print.

    What gives way is the weakest item, and the layout says which that is: order
    is the only priority lever, so the last block sheds before the first, and
    the last item in a block before the first. The item that opens the section
    is never shed.
    """
    budget = section.pages
    if budget is None or not any(block.items for block in section.blocks):
        return walk_section(walk, section, pattern, opens_paper=opens_paper)

    squeeze = _squeeze_order(section)
    shed: list[tuple[int, int]] = []
    start = len(walk.placed)
    while True:
        paper = walk_section(walk, _without(section, shed), pattern, opens_paper=opens_paper)
        over = _over_budget(paper.placed[start:], budget)
        if over == 0 or not squeeze:
            break
        # Every item that could not start a page names one item to give up. They
        # come off in squeeze order, so the ones that did not fit are the ones
        # that go, and one walk usually settles it.
        take = min(over, len(squeeze))
        shed.extend(squeeze[:take])
        squeeze = squeeze[take:]

    if shed and paper.overflow and section.key not in paper.no_continue:
        # `overflow: "continue"` (ADR-0047): the items past the allowance are not
        # cut, they print at the back of the paper as a continuation. The fragment
        # keeps the section's key, so every row still belongs to the section that
        # selected it; only the place it prints changes.
        dropped = {(block_index, item_index) for block_index, item_index in shed}
        fragments = tuple(
            replace(
                block,
                items=tuple(item for at, item in enumerate(block.items) if (index, at) in dropped),
            )
            for index, block in enumerate(section.blocks)
            if any((index, at) in dropped for at in range(len(block.items)))
        )
        paper.shed.append(replace(section, pages=None, blocks=fragments))
        return paper

    # Either the reader asked to cut, or this is a preview of one section: its
    # allowance is the answer to the question, so what does not fit is cut and
    # counted rather than continued into a tail nobody asked about (TASK-DK0181).
    for block_index, item_index in shed:
        block = section.blocks[block_index]
        paper.cut(
            block.items[item_index],
            CUT_MOVED_FOR_SPACE,
            section=section.key,
            block=block.key,
            reason="budget",
        )
    return paper


def _over_budget(placements: Sequence[Placement], budget: int) -> int:
    """How many reading units start on a page past the section's budget.

    A section spends a page by starting something on it: a story's first part, a
    brief, a panel tile. A story's continuation has a body-block cursor above
    zero, so its page is the story's own and is not counted (ADR-0019); a page
    the section only shares with the one above costs nothing either, because
    sharing it starts nothing new (ADR-0018).
    """
    spent: list[str] = []
    for placement in placements:
        if placement.block_start in (0, None) and placement.page not in spent:
            spent.append(placement.page)
    allowed = set(spent[:budget])
    return sum(
        1
        for placement in placements
        if placement.block_start in (0, None) and placement.page not in allowed
    )


def _squeeze_order(section: Section) -> list[tuple[int, int]]:
    """The section's items, weakest first: never the one that opens it."""
    head = next(
        ((index, 0) for index, block in enumerate(section.blocks) if block.items),
        None,
    )
    order: list[tuple[int, int]] = []
    for block_index in range(len(section.blocks) - 1, -1, -1):
        for item_index in range(len(section.blocks[block_index].items) - 1, -1, -1):
            if (block_index, item_index) != head:
                order.append((block_index, item_index))
    return order


def _without(section: Section, shed: Sequence[tuple[int, int]]) -> Section:
    """The section minus the shed items; its blocks and spans stay in place."""
    if not shed:
        return section
    drop = set(shed)
    return replace(
        section,
        blocks=tuple(
            replace(
                block,
                items=tuple(
                    item
                    for item_index, item in enumerate(block.items)
                    if (block_index, item_index) not in drop
                ),
            )
            for block_index, block in enumerate(section.blocks)
        ),
    )
