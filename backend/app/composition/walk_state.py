"""One paper being filled: the cursor, the placed units, and the cuts.

The walk is the mutable heart of the layout solve (`layout.py` documents the whole
design), and this module is the state it carries: the paper, the measurement of
every item, and the record of what printed and what was cut. The strategies live
beside it — `walk_tiles`, `walk_entries`, `walk_story` — and none of them knows
what runs next; `walk.py` decides that.

A page is a value (`Paper`), so a placement that does not fit is a state nobody
keeps. The accumulator is per-walk; `fork` copies it so a candidate can be laid
out and thrown away without touching the winner.

The seam contract, so the next strategy has an obvious home: a strategy takes the
walk and one block, appends placements, and returns the cursors it advanced. It
never decides what runs next, and it never reads another strategy's state —
everything shared is here.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import tzinfo

from app.composition.arrange import (
    Block,
    Cut,
    Section,
    height_rows,
)
from app.composition.facets import Facets, frozen_facets
from app.composition.measure import (
    BlockItem,
    Measurer,
    Role,
    role_name,
)
from app.composition.page_contract import (
    JUMP_ROWS,
)
from app.composition.sheet import Note, PageGeometry, Paper, Placement
from app.composition.typography import TypeSpec


def fit(rows: Sequence[int], start: int, room: int) -> tuple[int, int]:
    """How many whole blocks fit in `room` rows, and how many rows they take."""
    taken = used = 0
    for needed in rows[start:]:
        if used + needed > room:
            break
        taken += 1
        used += needed
    return taken, used


def fit_part(rows: Sequence[int], start: int, room: int) -> tuple[int, int, int]:
    """Fit one part of a story, and say whether it prints a jump line.

    A jump line prints when a story continues onto another page: under the last
    block of a part, or above the first block of a continuation. The solver
    cannot know before it fits the part, so it fits once and, when the part
    splits, fits again with the line's rows held back. Charging the line on
    every story would cost a row on briefs that never split.
    """
    taken, used = fit(rows, start, room)
    if taken == 0 or (start == 0 and taken == len(rows)):
        return taken, used, 0
    taken, used = fit(rows, start, room - JUMP_ROWS)
    return taken, used, JUMP_ROWS


def budget_of(walk: Walk, block: Block) -> int | None:
    """The rows a block may use, when it authored a height (ADR-0044)."""
    return height_rows(block.height, walk.geometry.rows_per_page(walk.leading))


def within(budget: int | None, spent: int, want: int) -> bool:
    """Whether `want` more rows still fit the budget.

    The first entry of a block is always allowed through: a height may shrink a
    list, never empty it.
    """
    return budget is None or spent == 0 or spent + want <= budget


def without_plate(item: BlockItem) -> BlockItem:
    """The item as it prints when its picture is dropped to save the page.

    The paper's first page is a shop window: it is better to print the lead's
    headline, deck and opening without its picture than to spend the whole front
    page on nothing because the picture's box pushed the opening unit one row
    past the nameplate (TASK-DK0072). The picture stays in the body, so the story
    still carries it inside.
    """
    if item.image_url is None:
        return item
    # Placement ranges index the original body. Removing the image block here
    # would shift every subsequent index when the reader draws the story.
    return replace(item, image_url=None)


# --- The walk --------------------------------------------------------------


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

# Why a page did not open: the paper did not change, so no page can help
# (`walk.open_page`). The strategies record it as a space cut.
REASON_OPENING = "opening"


class Walk:
    """One paper being filled: the page cursor, what it holds, and what it cut."""

    __slots__ = (
        "cuts",
        "dropped",
        "geometry",
        "leading",
        "max_rows",
        "measurer",
        "no_continue",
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
        no_continue: frozenset[str] = frozenset(),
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
        # The sections that may not hand leftovers to the back. A preview of one
        # section asks what that section looks like at its allowance, so its
        # excess is cut where a compose would continue it (TASK-DK0181).
        self.no_continue = frozenset(no_continue)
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
            no_continue=self.no_continue,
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

    def presented(
        self,
        start: int,
        facts: Mapping[str, Mapping[str, object]],
        *,
        by_item: Mapping[uuid.UUID, Mapping[str, object]] | None = None,
    ) -> None:
        """Freeze how each block was presented on the units it printed (T5).

        `start` is `len(self.placed)` before the section was placed, and the
        facts are keyed by block key. Stamping after the whole section, not per
        block, covers a story whose tail printed on later pages: the drain path
        adds units to the same block key. The facts are resolved here once, so a
        past edition still says what the composer decided then.

        `by_item` is the same fact for the items of a block that printed in more
        than one look (`arrange.resolve_block`): a bodyless item in a block of
        stories narrows and says so, and the block's own answer would attribute
        the block's look to a unit that does not print it (class 6, the fact
        attributed to the neighbour).
        """
        for index in range(start, len(self.placed)):
            placement = self.placed[index]
            own = (by_item or {}).get(placement.item_version_id)
            block_facts = own if own is not None else facts.get(placement.block_key)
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


def open_page(walk: Walk) -> tuple[Paper | None, str]:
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
