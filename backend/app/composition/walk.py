"""One paper being filled: the cursor, the placed units, and the cuts.

The walk is the mutable heart of the layout solve (`layout.py` documents the
whole design). It is kept in its own module because it carries the paper,
the measurement of every item, and the recording of what printed and what was
cut, and the plan assembly (`plan.py`) only ever reads its result.

A page is a value (`Paper`), so a placement that does not fit is a state
nobody keeps. The accumulator is per-walk; `fork` copies it so a candidate
can be laid out and thrown away without touching the winner.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import tzinfo

from app.composition.arrange import (
    CUT_MOVED_FOR_SPACE,
    CUT_UNPLACEABLE,
    Block,
    Cut,
    Section,
    height_rows,
)
from app.composition.facets import Facets, frozen_facets
from app.composition.look_measure import (
    agenda_day_labels,
    entry_rows,
    grid_geometry,
)
from app.composition.looks import Resolution, resolve_look
from app.composition.measure import (
    ROLES,
    BlockItem,
    Measurer,
    Role,
    role_name,
    role_of,
)
from app.composition.page_contract import (
    FURNITURE_ROWS_MAX,
    JUMP_ROWS,
    PANEL_FOOTER_ROWS,
    PANEL_HEADER_ROWS,
    SHARED_LABEL_ROWS,
    min_reading_span,
)
from app.composition.sheet import Note, PageGeometry, Paper, Part, Placement, letter_for
from app.composition.typography import TypeSpec
from app.composition.widths import AUTOMATIC, WidthResolution, resolve_width

# What a brief block opens with, above its first entry: the department name in
# the two rows the composer reserves there (docs/page-contract.md §6).
BLOCK_LABEL = "In Brief"

# The story path prints two looks. A role's name is its look, except a lead,
# which is a story, and a panel, which has been a tile since ADR-0017.
ROLE_LOOKS: dict[str, str] = {
    "lead": "story",
    "story": "story",
    "brief": "brief",
    "rail": "brief",
    "panel": "tile",
    "tile": "tile",
}


# --- Fitting ---------------------------------------------------------------


def _fit(rows: Sequence[int], start: int, room: int) -> tuple[int, int]:
    """How many whole blocks fit in `room` rows, and how many rows they take."""
    taken = used = 0
    for needed in rows[start:]:
        if used + needed > room:
            break
        taken += 1
        used += needed
    return taken, used


def _fit_part(rows: Sequence[int], start: int, room: int) -> tuple[int, int, int]:
    """Fit one part of a story, and say whether it prints a jump line.

    A jump line prints when a story continues onto another page: under the last
    block of a part, or above the first block of a continuation. The solver
    cannot know before it fits the part, so it fits once and, when the part
    splits, fits again with the line's rows held back. Charging the line on
    every story would cost a row on briefs that never split.
    """
    taken, used = _fit(rows, start, room)
    if taken == 0 or (start == 0 and taken == len(rows)):
        return taken, used, 0
    taken, used = _fit(rows, start, room - JUMP_ROWS)
    return taken, used, JUMP_ROWS


def _budget_of(walk: Walk, block: Block) -> int | None:
    """The rows a block may use, when it authored a height (ADR-0044)."""
    return height_rows(block.height, walk.geometry.rows_per_page(walk.leading))


def _within(budget: int | None, spent: int, want: int) -> bool:
    """Whether `want` more rows still fit the budget.

    The first entry of a block is always allowed through: a height may shrink a
    list, never empty it.
    """
    return budget is None or spent == 0 or spent + want <= budget


def _without_plate(item: BlockItem) -> BlockItem:
    """The item as it prints when its picture is dropped to save the page.

    The paper's first page is a shop window: it is better to print the lead's
    headline, deck and opening without its picture than to spend the whole front
    page on nothing because the picture's box pushed the opening unit one row
    past the nameplate (TASK-DK0072). The picture stays in the body, so the story
    still carries it inside.
    """
    if item.image_url is None:
        return item
    blocks = tuple(
        block
        for block in item.blocks
        if not (isinstance(block, Mapping) and block.get("url") == item.image_url)
    )
    return replace(item, image_url=None, blocks=blocks)


# --- The walk --------------------------------------------------------------


class Walk:
    """One paper being filled: the page cursor, what it holds, and what it cut."""

    __slots__ = (
        "cuts",
        "dropped",
        "geometry",
        "leading",
        "max_rows",
        "measurer",
        "notes",
        "overflow",
        "paper",
        "pending_quiet",
        "placed",
        "shed",
        "spec",
        "stopped",
        "timezone",
    )

    def __init__(
        self,
        *,
        paper: Paper,
        geometry: PageGeometry,
        spec: TypeSpec,
        measurer: Measurer,
        placed: list[Placement] | None = None,
        cuts: list[Cut] | None = None,
        dropped: list[uuid.UUID] | None = None,
        stopped: set[tuple[uuid.UUID, str]] | None = None,
        timezone: tzinfo | None = None,
        overflow: bool = False,
        shed: tuple[Section, ...] | None = None,
        notes: list[Note] | None = None,
        pending_quiet: list[str] | None = None,
    ) -> None:
        self.paper = paper
        self.geometry = geometry
        self.spec = spec
        self.leading = spec.leading_px
        self.max_rows = geometry.rows_per_page(self.leading)
        self.measurer = measurer
        self.placed = list(placed or ())
        self.cuts = list(cuts or ())
        self.dropped = list(dropped or ())
        self.stopped = set(stopped or ())
        # The owner's timezone, frozen with the edition: the agenda groups by
        # their day, and a past edition never re-groups after they move.
        self.timezone = timezone
        # `overflow` is the layout's `overflow: "continue"` (ADR-0047): a section
        # that runs past its allowance hands the rest to the back of the paper
        # instead of cutting it. `shed` collects those leftovers as fragments.
        self.overflow = overflow
        self.shed = list(shed or ())
        # `notes` is what a quiet section was charged, one row each, recorded so
        # a stored edition prints it where the section would have been.
        # `pending_quiet` holds the sections that found nothing yet: they are
        # written at the top of the next section that does print, which is where
        # they would have stood (ADR-0047).
        self.notes = list(notes or ())
        self.pending_quiet = list(pending_quiet or ())

    def fork(self) -> Walk:
        return Walk(
            paper=self.paper,
            geometry=self.geometry,
            spec=self.spec,
            measurer=self.measurer,
            placed=self.placed,
            cuts=self.cuts,
            dropped=self.dropped,
            stopped=self.stopped,
            timezone=self.timezone,
            overflow=self.overflow,
            shed=tuple(self.shed),
            notes=self.notes,
            pending_quiet=self.pending_quiet,
        )

    # --- recording ---------------------------------------------------------

    def note_quiet(self) -> Paper:
        """Write a line for every quiet section waiting, at the cursor.

        One row each, charged before the next section prints, so the paper says
        "Books — nothing new today" instead of silently skipping Books. The row
        is recorded, because the renderer draws it and measures nothing.
        """
        if not self.pending_quiet:
            return self.paper
        rows = len(self.pending_quiet)
        paper = self.paper
        page = paper.page
        row = page.grid_row()
        self.notes.extend(
            Note(section_key=section_key, page=page.ref, row=row + at)
            for at, section_key in enumerate(self.pending_quiet)
        )
        # The note sits above the band rather than inside it: `new_block` starts
        # every block at the band's own row, so a note charged there would be
        # overwritten by the section's first block. Moving the band's top down
        # keeps the note's rows, and the section below it (`docs/page-contract.md`).
        if not page.committed:
            page = replace(page, committed=True)
            paper = replace(
                paper,
                pages=(*paper.pages, page.ref),
                own_pages=paper.own_pages + 1,
                masthead=paper.masthead or page.ref,
            )
        page = replace(
            page,
            band_top=page.band_top + rows,
            band_height=max(page.band_height, rows),
        )
        self.paper = replace(paper, page=page)
        self.pending_quiet = []
        return self.paper

    def cut(self, item: BlockItem, code: str, *, partial: bool = False, **params: object) -> None:
        """Record why an item (or the rest of one) did not print."""
        reason: dict[str, object] = dict(params)
        if partial:
            reason["partial"] = True
        self.cuts.append(Cut(item_version_id=item.item_version_id, code=code, params=reason))
        if not partial and item.item_version_id not in self.dropped:
            self.dropped.append(item.item_version_id)

    def retract(self, item: BlockItem, block_key: str) -> None:
        """Give back every part this item already printed in this block."""
        self.placed = [
            placement
            for placement in self.placed
            if (placement.item_version_id, placement.block_key) != (item.item_version_id, block_key)
        ]
        self.stopped.discard((item.item_version_id, block_key))

    def presented(self, start: int, facts: Mapping[str, Mapping[str, object]]) -> None:
        """Freeze how each block was presented on the units it printed (T5).

        `start` is `len(self.placed)` before the section was placed, and the
        facts are keyed by block key. Stamping after the whole section, not per
        block, covers a story whose tail printed on later pages: the drain path
        adds units to the same block key. The facts are resolved here once, so a
        past edition still says what the composer decided then.
        """
        for index in range(start, len(self.placed)):
            placement = self.placed[index]
            block_facts = facts.get(placement.block_key)
            if block_facts is None:
                continue
            self.placed[index] = replace(
                placement, display={**placement.display, "presented_as": dict(block_facts)}
            )

    def print_unit(
        self,
        *,
        item: BlockItem,
        section: Section,
        block: Block,
        cursor: int,
        taken: int,
        used: int,
        jump: int,
        span: int,
        role: Role,
        label_rows: int,
        display: Mapping[str, object],
        look: str | None = None,
        facets: Facets | None = None,
    ) -> Placement:
        """Print one reading unit at the cursor, and advance the page."""
        frozen = facets or item.facets
        placement = Placement(
            item_version_id=item.item_version_id,
            section_key=section.key,
            block_key=block.key,
            page=self.paper.page.ref,
            row=self.paper.grid_row(label_rows),
            # A continuation starts at column 0 and takes the full width; the
            # contract refuses anything else.
            col=0 if cursor > 0 else self.paper.page.col,
            col_span=span,
            row_span=used + jump,
            lines=used + jump,
            block_start=cursor,
            block_end=cursor + taken - 1,
            # The reading unit travels in `display`: the `role` column is the
            # drawing role the schema allows (main, filler, pull_quote), not the
            # unit.
            display={
                **display,
                **({"label": BLOCK_LABEL} if label_rows else {}),
                "unit": role_name(role),
                "look": look or ROLE_LOOKS.get(role.name, "story"),
                **({"facets": frozen_facets(frozen)} if frozen is not None else {}),
                "plate": self.measurer.plate(item, span, role),
                "runs": self.measurer.runs(item, cursor, cursor + taken - 1, span, role),
            },
        )
        self.placed.append(placement)
        self.paper = self.paper.advance(used + jump, label_rows=label_rows)
        return placement


# --- The walk over a section -----------------------------------------------


def _drain_parts(walk: Walk, parts: Sequence[Part], *, section: Section) -> None:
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
            opened, why = _open_page(walk)
            if opened is None:
                walk.stopped.add((part.item.item_version_id, part.block_key))
                walk.cut(
                    part.item,
                    CUT_MOVED_FOR_SPACE,
                    section=part.section_key,
                    block=part.block_key,
                    partial=True,
                    **({} if why == "ceiling" else {"reason": why}),
                )
                break
            walk.paper = opened
            room = walk.paper.room(walk.geometry, walk.leading)
            taken, used, jump = _fit_part(part.rows, at, room)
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


def _largest_printable_grid(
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


def _place_tile(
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
    items = _largest_printable_grid(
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

    budget = _budget_of(walk, block)
    spent = 0
    index = 0
    while index < len(items):
        room = walk.paper.room(walk.geometry, walk.leading, label_rows=PANEL_HEADER_ROWS)
        fits = (room - PANEL_FOOTER_ROWS) // tile_rows
        if budget is not None:
            # One tile row always prints, so a size can shrink a grid, not empty it.
            fits = min(fits, max(1, (budget - spent) // tile_rows))
        if fits < 1 and budget is not None and spent > 0:
            # The grid is as tall as the reader asked; the rest is not drawn.
            break
        if fits < 1:
            opened, why = _open_page(walk)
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


def _place_entries(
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
    labels = agenda_day_labels(facets, walk.timezone) if look == "agenda" else ()
    rows = entry_rows(look, facets, span, walk.geometry, walk.spec, timezone=walk.timezone)
    budget = _budget_of(walk, block)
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
            and _within(budget, spent + used, rows[index + fits])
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
            opened, why = _open_page(walk)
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


def _place_story(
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
        waiting = [part for part in deferred if part.block_key == block.key]
        if waiting:
            # The previous item in this block ran onto another page. A block
            # beside it still shares the band: that tail waits for the section
            # drain.
            deferred = [part for part in deferred if part.block_key != block.key]
            _drain_parts(walk, waiting, section=section)
            opened, why = _open_page(walk)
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
            taken, used, jump = _fit_part(part_rows, cursor, room)
            if taken == 0:
                if (
                    not stripped
                    and not walk.paper.pages
                    and walk.measurer.plate(measured, span, item_role)
                ):
                    # The paper's first page keeps its nameplate: drop the
                    # picture rather than the front page (TASK-DK0072).
                    measured = _without_plate(measured)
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
                opened, why = _open_page(walk)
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


def _open_page(walk: Walk) -> tuple[Paper | None, str]:
    """The next page, and the reason to record when it cannot be used.

    Progress is the paper itself. A page that comes back equal to the one that
    asked for it cannot help, and asking again would reproduce the same state:
    that is the loop this guard closes. `None` from `new_page()` is the page
    ceiling, which is a different answer and keeps its own reason.
    """
    before = walk.paper
    opened = before.new_page()
    if opened is None:
        return None, "ceiling"
    if opened == before:
        return None, REASON_OPENING
    return opened, ""


def _walk_section(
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
        resolved = resolve_look(
            span,
            [item.item_type for item in block.items],
            look=block.look,
            style=style,
            media=block.media,
        )
        look = resolved.look
        # What the reader asked for and what the rules allowed, resolved once.
        # A role beat a width, or a look was too narrow, and `because` says
        # which, so "Why here?" can print it without re-deciding.
        width = resolve_width(block.width, look=look, style=style)
        presented[block.key] = _presented(resolved, width, span)
        if look in ("line", "row", "agenda", "contents"):
            _place_entries(walk, block, section=section, span=span, look=look)
        elif look == "tile":
            _place_tile(walk, block, section=section, span=span, look=look)
        else:
            role = role_of(style, span)
            deferred = _place_story(
                walk,
                block,
                section=section,
                span=span,
                role=role,
                deferred=deferred,
            )
        walk.paper = walk.paper.move_col(span)

    if deferred:
        _drain_parts(walk, deferred, section=section)
    if len(walk.placed) == started_at and len(walk.notes) == notes_at:
        # Everything in the section was cut, so its band would print an empty
        # page with a letter nobody can read. Restore the sheet: the next section
        # opens where this one would have. The cuts stand, so the edition still
        # says why.
        walk.paper = before_section
        return walk
    walk.presented(started_at, presented)
    return walk


def _presented(resolved: Resolution, width: WidthResolution, span: int) -> dict[str, object]:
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
    if width.because is not None:
        facts["width_because"] = width.because
    return facts


def _fit_section(
    walk: Walk, section: Section, pattern: Sequence[int], *, opens_paper: bool
) -> Walk:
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
        return _walk_section(walk, section, pattern, opens_paper=opens_paper)

    squeeze = _squeeze_order(section)
    shed: list[tuple[int, int]] = []
    start = len(walk.placed)
    while True:
        paper = _walk_section(walk, _without(section, shed), pattern, opens_paper=opens_paper)
        over = _over_budget(paper.placed[start:], budget)
        if over == 0 or not squeeze:
            break
        # Every item that could not start a page names one item to give up. They
        # come off in squeeze order, so the ones that did not fit are the ones
        # that go, and one walk usually settles it.
        take = min(over, len(squeeze))
        shed.extend(squeeze[:take])
        squeeze = squeeze[take:]

    if shed and paper.overflow:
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
