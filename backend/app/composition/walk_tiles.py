"""Tiles: a grid of pictures with captions, and the largest set it can print.

A grid draws **one shared aspect and one shared caption height**, so the worst item
sets the height of every tile. A caption that no page could hold therefore cannot
be paid for by cutting the whole block: this module removes the fewest tiles that
let one row fit any page, re-measuring the shared geometry after each removal, and
tie-breaking to the earlier rank so the opener survives.

The arithmetic is `look_measure.grid_geometry`; the policy — which tiles to drop
and why — is here.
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
    grid_geometry,
)
from app.composition.measure import (
    BlockItem,
)
from app.composition.page_contract import (
    PANEL_FOOTER_ROWS,
    PANEL_HEADER_ROWS,
)
from app.composition.sheet import Placement
from app.composition.walk_state import Walk, budget_of, open_page


def largest_printable_grid(
    walk: Walk,
    items: list[BlockItem],
    span: int,
    *,
    media: str | None,
    section: Section,
    block: Block,
) -> list[BlockItem]:
    """Drop the fewest tiles needed for one grid row to fit any page.

    The owner chose the largest printable set, with earlier rank winning a tie
    (ADR-0052). Removing an item can shrink the shared aspect and the shared
    caption, so the set is re-measured after every removal. Each pass removes one
    item, so the loop is bounded by the block's own length, and a tie removes the
    lowest-ranked of the equal candidates, which keeps the opener.
    """
    while items:
        rows = grid_geometry(
            [item.facets or Facets(title=item.title or "") for item in items],
            span,
            walk.geometry,
            walk.spec,
            media=media,
        ).rows
        if rows <= walk.max_rows:
            break

        def rows_without(index: int) -> int:
            survivor = items[:index] + items[index + 1 :]
            if not survivor:
                return 0
            return grid_geometry(
                [item.facets or Facets(title=item.title or "") for item in survivor],
                span,
                walk.geometry,
                walk.spec,
                media=media,
            ).rows

        # Lowest index wins a tie, so the earlier rank keeps its place.
        dropper = min(range(len(items)), key=lambda index: (rows_without(index), index))
        walk.cut(
            items.pop(dropper),
            CUT_UNPLACEABLE,
            section=section.key,
            block=block.key,
            look="tile",
        )
    return items


def place_tile(
    walk: Walk,
    block: Block,
    *,
    section: Section,
    span: int,
    look: str = "tile",
) -> None:
    """Print a tile grid: one picture per item, one caption under each.

    This replaces the media panel (ADR-0017). A block picks **one** aspect, the
    most common among its art, and every picture is cropped to that box; an item
    without art keeps the same box and draws a plate, so the grid never has a
    ragged row and a page never reflows when one item has no cover. The tile
    continues whole on the next page: a tile is never cut in half.
    """
    items = largest_printable_grid(
        walk,
        list(block.items),
        span,
        media=block.media,
        section=section,
        block=block,
    )
    if not items:
        return
    facets = [item.facets or Facets(title=item.title or "") for item in items]
    grid = grid_geometry(facets, span, walk.geometry, walk.spec, media=block.media)
    tile_rows, tile_span, aspect = grid.rows, grid.tile_span, grid.aspect
    across = 3 if span >= 9 else 2

    budget = budget_of(walk, block)
    spent = 0
    index = 0
    while index < len(items):
        room = walk.paper.room(walk.geometry, walk.leading, label_rows=PANEL_HEADER_ROWS)
        fits = (room - PANEL_FOOTER_ROWS) // tile_rows
        if budget is not None:
            # The first tile row always prints, so a size can shrink a grid, not
            # empty it (ADR-0044 §3). It is a rule for an empty block, not a
            # licence to overrun: once a row has printed, the budget is a cap.
            first = 1 if spent == 0 else 0
            fits = min(fits, max(first, (budget - spent) // tile_rows))
        if fits < 1 and budget is not None and spent > 0:
            # The grid is as tall as the reader asked; the rest is not drawn.
            break
        if fits < 1:
            opened, why = open_page(walk)
            if opened is None:
                for tile in items[index:]:
                    walk.cut(
                        tile,
                        CUT_MOVED_FOR_SPACE,
                        section=section.key,
                        block=block.key,
                        reason=why,
                    )
                return
            walk.paper = opened
            continue
        take = min(len(items) - index, fits * across)
        base = walk.paper.grid_row(PANEL_HEADER_ROWS)
        for offset in range(take):
            grid_row, grid_col = divmod(offset, across)
            at = index + offset
            walk.placed.append(
                Placement(
                    item_version_id=items[at].item_version_id,
                    section_key=section.key,
                    block_key=block.key,
                    page=walk.paper.page.ref,
                    row=base + grid_row * tile_rows,
                    col=walk.paper.page.col + grid_col * tile_span,
                    col_span=tile_span,
                    row_span=tile_rows,
                    lines=tile_rows,
                    role="tile",
                    display={
                        "unit": "tile",
                        "look": look,
                        "facets": frozen_facets(facets[at]),
                        # The block's one aspect, so the page crops every
                        # picture to the box the composer reserved (design §5.5).
                        "aspect": [aspect[0], aspect[1]],
                    },
                )
            )
        rows_taken = (take + across - 1) // across
        footer = PANEL_FOOTER_ROWS if index + take >= len(items) else 0
        walk.paper = walk.paper.advance(PANEL_HEADER_ROWS + rows_taken * tile_rows + footer)
        spent += rows_taken * tile_rows
        index += take
        if budget is not None and spent >= budget:
            break
    for tile in items[index:]:
        walk.cut(
            tile,
            CUT_MOVED_FOR_SPACE,
            section=section.key,
            block=block.key,
            reason="height",
        )
