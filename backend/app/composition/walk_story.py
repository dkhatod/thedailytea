"""Stories: one reading unit, split across pages when it must be.

A story longer than the room left is split at block boundaries, numbered, and
continued on the next page with a jump line. A unit taller than a whole page is
`cut_unplaceable`; one whose earlier parts printed is retracted whole (ADR-0016),
because half a story is worse than none.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    CUT_UNPLACEABLE,
    Block,
    Section,
)
from app.composition.measure import (
    ROLES,
    Role,
    role_name,
)
from app.composition.page_contract import (
    FURNITURE_ROWS_MAX,
    SHARED_LABEL_ROWS,
)
from app.composition.sheet import Part
from app.composition.walk_state import Walk, fit_part, open_page, without_plate


def drain_parts(walk: Walk, parts: Sequence[Part], *, section: Section) -> None:
    """Print each deferred part on the pages it needs (ADR-0019).

    A story finishes inside the paper: the tail takes the next page of its
    section, at the full width, and keeps taking pages until the text ends. A
    tail never shares a band: it prints from column 0 at full width, so it starts
    on a page of its own. The only bound is the paper's ceiling; there the part
    stops, and the page it printed on is marked truncated so the reader is told
    rather than the text simply ending.
    """
    for part in parts:
        at = part.cursor
        while at < len(part.rows):
            opened, why = open_page(walk)
            if opened is None:
                walk.stopped.add((part.item.item_version_id, part.block_key))
                walk.cut(
                    part.item,
                    CUT_MOVED_FOR_SPACE,
                    section=part.section_key,
                    block=part.block_key,
                    partial=True,
                    # The reason travels whether or not the page ceiling caused
                    # it: a tail stopped by the paper's last page is not the same
                    # fact as one that ran out of space, and the Left out page
                    # must be able to say which (Q105 §2).
                    reason=why,
                )
                break
            walk.paper = opened
            room = walk.paper.room(walk.geometry, walk.leading)
            taken, used, jump = fit_part(part.rows, at, room)
            if taken == 0:
                if part.rows[at] > walk.max_rows:
                    # Not a page's fault: no page could hold this block, so the
                    # story is retracted whole (ADR-0016) rather than printed in
                    # part.
                    walk.retract(part.item, part.block_key)
                    walk.cut(
                        part.item,
                        CUT_UNPLACEABLE,
                        section=part.section_key,
                        block=part.block_key,
                        look=part.role.name,
                    )
                    break
                # The page opened but has no room for this part. The next turn
                # asks for another page; if that one cannot advance either, the
                # guard above stops the loop and records why.
                continue
            walk.print_unit(
                item=part.item,
                section=section,
                block=Block(key=part.block_key),
                cursor=at,
                taken=taken,
                used=used,
                jump=jump,
                span=part.span,
                role=part.role,
                label_rows=0,
                display=part.display,
            )
            at += taken


def drain_block_tail(
    walk: Walk, deferred: Sequence[Part], *, block_key: str, section: Section
) -> tuple[list[Part], bool]:
    """Finish the parts one block deferred, before the next of its items starts.

    Reading order inside a block is the block's own rule: a story that ran onto
    another page finishes before its neighbour in the same block begins, or the
    neighbour's headline interrupts it. A block *beside* it still shares the band
    while that tail runs — which block owns a row is the sheet's business, not
    the block's. One author for the rule, whether the next item prints as a story
    or as a narrower entry (`walk.fit_section`'s runs).
    """
    waiting = [part for part in deferred if part.block_key == block_key]
    if not waiting:
        return list(deferred), False
    drain_parts(walk, waiting, section=section)
    return [part for part in deferred if part.block_key != block_key], True


def place_story(
    walk: Walk,
    block: Block,
    *,
    section: Section,
    span: int,
    role: Role,
    deferred: list[Part],
) -> list[Part]:
    """Print a text block's items, one reading unit at a time.

    A brief and a pointer are atomic: one block, one part. A story may print one
    page and one jump; the rest is appended to `deferred` for the section drain,
    and a preceding item's tail is drained before the next item starts, so a
    newspaper never interleaves two stories page by page (ADR-0019).
    """
    # A continuation takes the full page width, from the first column: the page
    # it lands on is the story's alone, and a wider column is the measure a
    # floated cut needs beside it to read.
    cont_span = max(span, walk.geometry.columns)

    for index, item in enumerate(block.items):
        # The lead is one item: the one that opens the paper. Its siblings in
        # the same block print as ordinary stories.
        item_role = role if not (role.name == ROLES["lead"].name and index > 0) else ROLES["story"]
        deferred, drained = drain_block_tail(
            walk, deferred, block_key=block.key, section=section
        )
        if drained:
            opened, why = open_page(walk)
            if opened is None:
                # The previous item's tail took the paper's ceiling (or the page
                # it would open is the one we are on): no page is left for this
                # item. It is cut, not printed.
                walk.cut(
                    item,
                    CUT_MOVED_FOR_SPACE,
                    section=section.key,
                    block=block.key,
                    reason=why,
                )
                continue
            walk.paper = opened

        measured, display = walk.measurer.unit(item, item_role, span)
        rows = walk.measurer.rows(measured, span, item_role)
        cont_rows = (
            rows if cont_span == span else walk.measurer.rows(measured, cont_span, item_role)
        )
        cursor = 0
        stripped = False
        while cursor < len(rows):
            # Name the brief group where it opens a band — but not if that
            # label would push the page's first placement past the furniture
            # budget, which is what happens when a section band is already the
            # page's head (page-contract §7, TASK-DK0072).
            page = walk.paper.page
            group_starts = cursor == 0 and (index == 0 or page.band_row == 0)
            label_fits = page.committed or (page.band_top + SHARED_LABEL_ROWS <= FURNITURE_ROWS_MAX)
            label_rows = (
                SHARED_LABEL_ROWS
                if group_starts
                and label_fits
                and not page.section_label
                and item_role.name in (ROLES["brief"].name, ROLES["rail"].name)
                else 0
            )
            part_span, part_rows = (span, rows) if cursor == 0 else (cont_span, cont_rows)
            room = walk.paper.room(walk.geometry, walk.leading, label_rows=label_rows)
            taken, used, jump = fit_part(part_rows, cursor, room)
            if taken == 0:
                if (
                    not stripped
                    and not walk.paper.pages
                    and walk.measurer.plate(measured, span, item_role)
                ):
                    # The paper's first page keeps its nameplate: drop the
                    # picture rather than the front page (TASK-DK0072).
                    measured = without_plate(measured)
                    display = walk.measurer.display(measured, item_role, span)
                    rows = walk.measurer.rows(measured, span, item_role)
                    cont_rows = (
                        rows
                        if cont_span == span
                        else walk.measurer.rows(measured, cont_span, item_role)
                    )
                    stripped = True
                    continue
                if not walk.paper.pages:
                    # The paper's first page is the paper: it is not abandoned.
                    # An opening unit that cannot start there is cut for space,
                    # and the next block takes the front page (TASK-DK0072).
                    walk.cut(
                        item,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason="front_page",
                    )
                    break
                if part_rows[cursor] > walk.max_rows:
                    # No page could hold this block at this measure. A story whose
                    # earlier parts printed is retracted whole (ADR-0016). This
                    # stays after the front-page check on purpose: a narrow
                    # arrangement can exceed a page while the full-width measure
                    # would fit, and that is not a size verdict.
                    if cursor > 0:
                        walk.retract(item, block.key)
                    walk.cut(
                        item,
                        CUT_UNPLACEABLE,
                        section=section.key,
                        block=block.key,
                        look=role_name(item_role),
                    )
                    break
                opened, why = open_page(walk)
                if opened is None:
                    walk.cut(
                        item,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason=why,
                    )
                    break
                walk.paper = opened
                continue

            walk.print_unit(
                item=measured,
                section=section,
                block=block,
                cursor=cursor,
                taken=taken,
                used=used,
                jump=jump,
                span=part_span,
                role=item_role,
                label_rows=label_rows,
                display=display,
            )
            cursor += taken
            if cursor < len(rows):
                # The rest of this story needs pages of its own. It runs before
                # the next item that needs a fresh page (see the top of the item
                # loop), so one story finishes before the next one starts.
                deferred.append(
                    Part(
                        item=measured,
                        section_key=section.key,
                        block_key=block.key,
                        span=cont_span,
                        rows=tuple(cont_rows),
                        cursor=cursor,
                        role=item_role,
                        display=dict(display),
                    )
                )
                break
    return deferred


# The reason a unit records when another page cannot change the paper: the same
# state would ask for it again forever. It is not `cut_unplaceable`, because the
# unit's size is not the problem (ADR-0052).
REASON_OPENING = "opening"
