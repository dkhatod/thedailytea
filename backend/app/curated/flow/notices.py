"""The notices of an edition: arranged into runs, then drawn as a wide head or a pair.

Page kit §7.4 is one procedure: a run of notices that follow each other in the reading order
and share a picture shape is arranged before it is placed — an odd run opens with one notice
across both columns (the page's statement), the rest stand side by side in pairs with level
tops, and an album always stands alone.

`flow.js` draws the first as `wideHead` (the picture large in the left, the words, the tracks
and the notes in the right) and a pair as `rowHead` (two `card`s, one a column). This module is
that drawing: it chooses the block for a head and for a cell, keeps the run, and hands the
sections back to the builder. It decides no size: the picture's base, the gutter and the notes'
rule all come from the style's blocks and the frame.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.editorial import Feature, Ledger
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from .block_parts import BlockContext, Part, Slots
from .column_items import block_item, item_words, length_label, src_key
from .columns import Item
from .desk_format import has_still
from .furniture.page_words import previously_words
from .furniture.rows import Row, wrap_row
from .leadhead import Note, note_item, rail_beside
from .measure.block_layout import render
from .picture_width import aspect_of
from .placement_errors import FlowError

#: The section a wide notice opens, and the one an album opens (page kit §7.2).
SECTION_NOTICES = "notices"
SECTION_ALBUM = "album"

#: One feature and the notice it prints: what a run holds until it is placed.
Entry = tuple[Feature, ItemFacts, list[Note]]


@dataclass(frozen=True)
class NoticeSection:
    """A section a run draws: a wide notice's head, or a pair's cells as items.

    It states the section the builder makes, because the notice module draws and the builder
    places; neither imports the other.
    """

    name: str
    section_id: str
    items: tuple[Item, ...]
    head: tuple[Part, ...] = ()
    features: tuple[str, ...] = ()
    label: str = ""


@dataclass
class Notices:
    """The notices of one edition, run by run (§7.4), drawn as heads and pairs.

    `pairing` is the builder's: a feature's pairing line is the section's business (it also
    marks the paired item so the rundown leaves it out), so the run asks for it by feature.
    """

    style: Style
    cuts: Mapping[str, Cut]
    frame_width: int
    column_width: int
    gutter_px: int
    scale: float
    pairing: Callable[[Feature], list[Item]]
    ledger: Ledger | None = None
    run: list[Entry] = field(default_factory=list)
    drawn: set[str] = field(default_factory=set)
    """The picture addresses the edition has already drawn (`pieces.src_key`), shared with the
    builder: a notice never prints a still a page already carries, and the still it prints is
    noted here so no later page draws one file twice (the owner's rule, 17 November)."""

    # --- the arrangement (§7.4) ------------------------------------------------------
    def add(self, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> list[NoticeSection]:
        """One notice or album: an album flushes the run first and stands alone."""
        sections: list[NoticeSection] = []
        if _is_album(item):
            sections.extend(self.flush())
            sections.append(self._alone((feature, item, list(notes)), album=True))
            return sections
        if self.run and _shape(self.style, self.run[-1][1]) != _shape(self.style, item):
            sections.extend(self.flush())
        self.run.append((feature, item, list(notes)))
        return sections

    def flush(self) -> list[NoticeSection]:
        """Odd run: the first notice is the feature notice; the rest go in pairs (§7.4)."""
        run, self.run = self.run, []
        out: list[NoticeSection] = []
        index = 0
        if len(run) % 2:
            out.append(self._alone(run[0], album=False))
            index = 1
        while index < len(run):
            out.append(self._pair(run[index : index + 2]))
            index += 2
        return out

    # --- the two drawings ------------------------------------------------------------
    def _alone(self, entry: Entry, *, album: bool):
        """One notice across both columns: its picture large in the left, its words right.

        `flow.js`'s `wideHead`: this is the section's **head**, not a column item, so the page
        prints it across the content width and the pour may grow its picture into the room the
        page leaves (§7.5 step 2). Its notes stand in the head's right column and its pairing
        line follows as a column item.
        """
        feature, item, notes = entry
        tracks = _tracks(item)
        parts = render(
            self.style,
            _block(self.style, item),
            self._context(item, feature, tracks),
            self.frame_width,
            self.cuts,
        )
        # A track wider than the words column the block left wraps where the words allow
        # (§15 rule 9); the box the rows part states is the truth, not a guessed column.
        fitted = self._fitted_rows(tracks, parts)
        if fitted != tracks:
            parts = render(
                self.style,
                _block(self.style, item),
                self._context(item, feature, fitted),
                self.frame_width,
                self.cuts,
            )
        if not parts:
            raise FlowError(f"the notice for `{item.item_id}` rendered nothing")
        self._record_drawn(parts)
        group_id = f"notice:{item.item_id}"
        named = tuple(replace(part, item_id=item.item_id, group_id=group_id) for part in parts)
        placed, railed = rail_beside(
            self.style,
            self.cuts,
            named,
            notes,
            width_px=self.frame_width,
            gutter_px=self.gutter_px,
        )
        columns = (
            []
            if railed
            else [note_item(self.style, self.cuts, self.column_width, one) for one in notes]
        )
        items = (*columns, *self.pairing(feature))
        return NoticeSection(
            name=SECTION_ALBUM if album else SECTION_NOTICES,
            section_id=SECTION_ALBUM if album else SECTION_NOTICES,
            items=tuple(items),
            head=tuple(placed),
            features=(item.item_id,),
            label=str(length_label(self.style, item, self.ledger)),
        )

    def _pair(self, pair: Sequence[Entry]) -> NoticeSection:
        """Two notices of one shape side by side, tops level (§7.2, §7.4)."""
        items: list[Item] = []
        for feature, item, notes in pair:
            tracks = _tracks(item)
            head = block_item(
                self.style,
                _cell_block(self.style, item),
                self._values(item, feature),
                self.column_width,
                self.cuts,
                item=item,
                item_id=item.item_id,
                group_id=f"notice:{item.item_id}",
                rows=tracks,
                scale=self.scale,
            )
            # A track wider than the cell's column wraps where the words allow (§15 rule 9:
            # a headline is never cut; the cover's row wrap does the same at the measure).
            fitted = self._fitted_rows(tracks, head.parts)
            if fitted != tracks:
                head = block_item(
                    self.style,
                    _cell_block(self.style, item),
                    self._values(item, feature),
                    self.column_width,
                    self.cuts,
                    item=item,
                    item_id=item.item_id,
                    group_id=f"notice:{item.item_id}",
                    rows=fitted,
                    scale=self.scale,
                )
            self._record_drawn(head.parts)
            columns = [note_item(self.style, self.cuts, self.column_width, one) for one in notes]
            items.extend([head, *columns, *self.pairing(feature)])
        return NoticeSection(
            name=SECTION_NOTICES,
            section_id=SECTION_NOTICES,
            items=tuple(items),
            features=tuple(entry[1].item_id for entry in pair),
        )

    def _fitted_rows(self, rows: Sequence[str], parts: Sequence[Part]) -> list[str]:
        """Rows wider than the box the block gave them as the lines they print.

        The rendered rows part states its own box and every line's drawn width, so the wrap
        measures at the cut and size the block actually set (the cover's `row_groups` reads
        the same truth). Every row stays: a tracklist is the item's own material, and no row
        is cut (§15 rule 9).
        """
        part = next((one for one in parts if one.type == "rows" and one.lines), None)
        cut = self.cuts.get(part.cut or "") if part is not None else None
        if part is None or cut is None:
            return list(rows)
        out: list[str] = []
        for row in rows:
            # A wrapped row's lines are plain words: `_tracks` states no number of its own.
            out.extend(str(one) for one in wrap_row(Row(row, ""), cut, part.size_px, part.w_px))
        return out

    def _values(self, item: ItemFacts, feature: Feature) -> Slots:
        """The slots a notice names: its own words and its place in its series."""
        return {
            **item_words(self.style, item),
            **previously_words(self.style, item, feature.reasons),
        }

    def _context(self, item: ItemFacts, feature: Feature, rows: Sequence[str]) -> BlockContext:
        """What a notice's block may print: its words, its notes' rows, and its picture."""
        picture, stated = self._picture(item)
        return BlockContext(
            values=self._values(item, feature),
            item=item,
            rows=tuple(rows),
            scale=self.scale,
            picture=picture,
            picture_stated=stated,
        )

    def _picture(self, item: ItemFacts) -> tuple[Picture | None, bool]:
        """The picture this notice may draw, and whether that answer is the whole truth.

        Two questions, and the first is the picture desk's, not this module's: `desks.has_still`
        says whether the item states a still that will paint something (an address, not
        missing, not a beacon, not a flat file, not a headshot), so a notice never leaves a
        frame the file cannot fill. The second is the edition's: a still it already draws is not
        drawn again, and the block is told there is none, so it lays its words out as a notice
        without a picture instead of leaving a hole where the frame would be (§15 rule 8, the
        owner's rule of 17 November).

        `stated` is true in both refusals: the answer must be authoritative, or the block's
        `_context_picture` falls back to the item's own picture and draws the very frame this
        refused.
        """
        picture = item.picture
        if not has_still(item):
            # A stated still that may not print is an authoritative "none"; an item with no
            # picture at all says so the way it always did.
            return None, picture is not None
        if picture is not None and picture.url and src_key(picture.url) in self.drawn:
            return None, True
        return picture, True

    def _record_drawn(self, parts: Sequence[Part]) -> None:
        """Note the pictures a notice prints, so no page draws one file twice."""
        for part in parts:
            if part.type == "picture" and part.src:
                self.drawn.add(src_key(part.src))


def _shape(style: Style, item: ItemFacts) -> str:
    """A notice's picture shape, which is how a run of notices is arranged (§7.4).

    The shape is the one the page draws: what the facts state, else the style's row for the
    picture's kind, else its row for an unstated kind. A notice with no picture at all is
    `none`, and the run pairs it with the next notice that has none.
    """
    if item.picture is None:
        return "none"
    aspect = aspect_of(style, item.picture)
    across, down = (int(side) for side in aspect.split(":"))
    return "wide" if down / across < 0.8 else "tall"


def _is_album(item: ItemFacts) -> bool:
    return bool(item.tracks)


def _tracks(item: ItemFacts) -> list[str]:
    """An album's tracks as the paper prints them: numbered, one to a row (§5)."""
    return [f"{number:02d} {track}" for number, track in enumerate(item.tracks, start=1)]


def _block(style: Style, item: ItemFacts) -> str:
    """The style block that prints a notice of this kind (a section's head_blocks, §7.2)."""
    section = style.sections.get(SECTION_ALBUM if _is_album(item) else SECTION_NOTICES)
    if section is None:
        raise FlowError("the style has no section that prints notices")
    # A kind the style names no notice for prints the plain notice: a title, a credit line
    # and its notes (page kit §5, "a notice with no picture prints the same parts without
    # one"). The style's notice blocks per kind are the furniture lane's data.
    name = section.head_blocks.get(item.kind) or section.head_block
    return name or "notice-video"


def _cell_block(style: Style, item: ItemFacts) -> str:
    """The block a pair cell prints: the kind's own cell when the style has one.

    A feature notice spans the content width and draws its picture beside its words
    (`flow.js`'s `wideHead`); a pair cell is half that width, where the same row would leave
    the words too narrow and the picture too wide. `flow.js`'s `card` draws a cell: wide art
    above the title, tall art beside it. The style names the cell block `<head>-cell`; a
    style written before cells existed falls back to the head block.
    """
    head = _block(style, item)
    cell = f"{head}-cell"
    return cell if cell in style.blocks else head
