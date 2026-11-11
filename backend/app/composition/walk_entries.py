"""Contents entries: the pointer block that names stories other sections print.

An entry is two lines at most, with the page letter drawn inside the second
(`POINTER_MAX_LINES`), so the block cannot grow by a pointer. Its height is
reserved before the solve (ADR-0053), which is what lets its entries be re-read
from the finished paper without moving a story (ADR-0045 §3).
"""

from __future__ import annotations

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    CUT_UNPLACEABLE,
    Block,
    Section,
)
from app.composition.facets import Facets, frozen_facets
from app.composition.look_measure import (
    agenda_day_labels,
    entry_rows,
    pointer_entries,
)
from app.composition.sheet import Placement
from app.composition.walk_state import Walk, budget_of, open_page, within


def place_entries(
    walk: Walk,
    block: Block,
    *,
    section: Section,
    span: int,
    look: str,
) -> None:
    """Print a stacked list look: one atomic entry per item, down the block.

    `line`, `row`, `agenda` and `contents` differ only in what an entry draws
    and measures. They share this path so a stacked look costs a measurer, not
    another placement routine. An entry is never split: it moves whole to the
    next page, or it is cut with the reason the page can show.
    """
    items = list(block.items)
    if look == "agenda":
        # A calendar prints what is coming, then what has no date yet. Undated
        # entries go last, so a reader is never sent to "date to be announced"
        # in the middle of a week (design §5.6).
        items.sort(
            key=lambda item: (
                item.facets is None or item.facets.when is None,
                item.facets.when.isoformat() if item.facets and item.facets.when else "",
            )
        )
    facets = [item.facets or Facets(title=item.title or "") for item in items]
    if block.look == "contents":
        # A pointer prints one headline inside rows reserved at two lines (ADR-0045 §5,
        # ADR-0053), and the drawer trusts that charge, so the headline is clipped to it at the
        # width it was charged at. Keyed on the authored look, not the resolved one: the catalogue
        # draws a contents line with the `line` unit (`looks.py`), and the pointer is still a
        # pointer.
        facets = list(pointer_entries(facets, walk.geometry.span_px(span), walk.spec))
    labels = agenda_day_labels(facets, walk.timezone) if look == "agenda" else ()
    rows = entry_rows(look, facets, span, walk.geometry, walk.spec, timezone=walk.timezone)
    budget = budget_of(walk, block)
    spent = 0
    index = 0
    fresh = False
    while index < len(items):
        room = walk.paper.room(walk.geometry, walk.leading, label_rows=0)
        fits = 0
        used = 0
        while (
            index + fits < len(items)
            and used + rows[index + fits] <= room
            and within(budget, spent + used, rows[index + fits])
        ):
            used += rows[index + fits]
            fits += 1
        if fits == 0 and budget is not None and spent > 0:
            # The block is as tall as the reader asked; a new page would only
            # make it taller, so the rest is not drawn.
            break
        if fits == 0 and fresh:
            # A blank page still cannot hold this entry, so no page ever will.
            # Cut it and carry on: looping for a new page would never end.
            walk.cut(
                items[index],
                CUT_UNPLACEABLE,
                section=section.key,
                block=block.key,
                look=look,
            )
            index += 1
            fresh = False
            continue
        if fits == 0:
            if rows[index] > walk.max_rows:
                # Not a page's fault: no page can hold this entry whole, so it is
                # cut as unplaceable rather than carried from page to page.
                walk.cut(
                    items[index],
                    CUT_UNPLACEABLE,
                    section=section.key,
                    block=block.key,
                    look=look,
                )
                index += 1
                fresh = False
                continue
            opened, why = open_page(walk)
            if opened is None:
                for item in items[index:]:
                    walk.cut(
                        item,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason=why,
                    )
                return
            walk.paper = opened
            fresh = True
            continue
        fresh = False
        base = walk.paper.grid_row(0)
        offset_rows = 0
        for offset in range(fits):
            at = index + offset
            walk.placed.append(
                Placement(
                    item_version_id=items[at].item_version_id,
                    section_key=section.key,
                    block_key=block.key,
                    page=walk.paper.page.ref,
                    row=base + offset_rows,
                    col=walk.paper.page.col,
                    col_span=span,
                    row_span=rows[at],
                    lines=rows[at],
                    display={
                        "unit": look,
                        "look": look,
                        "facets": frozen_facets(facets[at]),
                        # The day header this entry opens, charged to its own
                        # rows (design §5.6). Absent on any other look.
                        **({"day": labels[at]} if labels and labels[at] is not None else {}),
                    },
                )
            )
            offset_rows += rows[at]
        walk.paper = walk.paper.advance(used)
        spent += used
        index += fits
        if budget is not None and spent >= budget:
            break
    for item in items[index:]:
        walk.cut(
            item,
            CUT_MOVED_FOR_SPACE,
            section=section.key,
            block=block.key,
            reason="height",
        )

    # A contents block reserves its rows whatever prints inside it (ADR-0053):
    # the pointer rows are a layout fact, so they cannot change the walk that
    # chose the stories they name. Pad only when every entry printed; a block
    # that ran out of paper is already full and keeps the cut it recorded.
    if block.reserved_rows is not None and index == len(items):
        spare = block.reserved_rows - spent
        if budget is not None:
            spare = min(spare, budget - spent)
        if spare > 0:
            walk.paper = walk.paper.advance(spare)
