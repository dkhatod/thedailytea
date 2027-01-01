"""The spine measure: two columns filled on their own, standing on one bottom datum (§15, r10).

A band pairs one cell left with one cell right, and when the cells measure differently it pads
the short one with dead air: a 196 px tile beside a 60 px brief is a band with a 136 px hole
under the brief, which is the defect the r9 eye read as the other half of a checkerboard. A
spine fills each column independently instead: the tall column sets the datum and the short
column takes further whole rows of its own last zone's kind, each copyfitted to the room it has,
until it stands within `SPINE_HOLE_PX` of the datum. One tile faces two or three briefs, not one
brief and a hole.

This module owns that measurement and nothing else. The page (`compose_page`) owns the plan, the
foot and the copyfit; a spine owns two columns and one datum. It asks the page it stands on
through `SpineHost`, the narrow set of questions a column actually asks, so the treatment of one
zone (a still, or the brief row a refused still prints instead) stays one rule in the page and
the two shapes cannot drift.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from .block_parts import Part, copy_part
from .makeup_row import MAX_BRIEF_LINES
from .measure.block_layout import height_of
from .page_templates import BRIEF_BLOCK, Spine, Zone

#: The air a spine's short column may leave under its own foot before the band is a hole
#: (§15 rule 14a). A horizontal band padded its short cell with a rule at the band's foot and
#: called it a grid; the reader saw the air. A spine fills the short column, and this is the
#: most it may leave.
SPINE_HOLE_PX = 48

#: The most rows a spine's fill may add to one column: a band of ten briefs is a column, not a
#: page, and the item that does not fit is the next band's lead.
MAX_FILL_ROWS = 12

#: The height of the rule a cell or a column stands on (§15 rule 14a), and the space above it.
FOOT_RULE_PX = 1

#: The block a brief column's closing row prints (`blocks.json`): a title and a meta one
#: size smaller than a brief row's, on the same rule. A brief row's own floor is 57 px (a
#: one-line title, an empty brief), so a gap between the hole allowance and that floor had
#: nowhere to go but air — the r10 bar's two cell holes. The closing row stands there.
CLOSE_BLOCK = "close-row"


@dataclass(frozen=True)
class Column:
    """One spine column: its parts, the items it took, its height, and where it stands."""

    parts: tuple[Part, ...]
    taken: tuple[str, ...]
    height_px: int
    x_px: int
    width_px: int


@dataclass(frozen=True)
class Measured:
    """One band's parts, the items it takes, how tall it stands, and its cells' own heights.

    `cells` is what the band's foot rule hides: each cell's content height, in reading order.
    A band whose cells measure apart leaves the air this records (the r10 rule: a band's cells
    fill to one datum, and no cell stands over more than `SPINE_HOLE_PX` of air).
    """

    parts: tuple[Part, ...]
    taken: tuple[str, ...]
    height_px: int
    cells: tuple[int, ...] = ()


class SpineHost(Protocol):
    """What a spine asks the page it stands on: one zone's treatment, and the page's geometry.

    The page answers with the treatment it would print anyway (`measure_zone`), so a spine never
    renders a block itself: a still it cannot draw becomes the brief row the page takes for it,
    and the copyfit that cuts a brief to whole sentences is the page's own (`block_parts`).
    """

    content_px: int
    column_px: int
    gutter_px: int
    band_gap_px: int

    fill_lines: dict[str, int]
    """The line count each fill row was copyfitted to, by item: the page records it for the
    edition, so the plan can state which item printed fewer lines than its block would take."""

    def measure_zone(
        self, zone: Zone, seen: Sequence[str], *, falls_back: bool, note: bool = True
    ) -> tuple[list[Part], str, int] | None:
        """One zone's rendered parts, the item it took and the width it drew at, or None."""

    def pick(self, zone: Zone, taken: Sequence[str]) -> str | None:
        """The next item of the plan's reading order that the zone can print."""

    def width_of(self, zone: Zone) -> int:
        """A zone's width: one column, or the content width when it spans both."""

    def resolve_zone(self, zone: Zone) -> Zone:
        """Bind a zone's declared width and slot to the style and desk format."""

    def group_of(self, item_id: str) -> str:
        """The group a page prints a cell under: the desk's row group, once."""

    def block_parts(
        self, zone: Zone, item_id: str, width: int, *, lines: int | None = None
    ) -> list[Part] | None:
        """One zone's parts at `width`, without noting them drawn."""

    def note_drawn(self, parts: Sequence[Part]) -> None:
        """Note the pictures the cell draws, so no later cell draws one again."""


def measure(
    page: SpineHost, spine: Spine, seen: Sequence[str], *, falls_back: bool = True
) -> Measured | None:
    """One spine: each column filled on its own, both standing on one bottom datum.

    The tall column sets the datum. The short column then takes further rows of its own last
    zone's kind, each copyfitted to the room it has, until it stands within `SPINE_HOLE_PX` of
    the datum: the air a band used to leave under a short cell is now printed words. A column
    whose zones all ask for material the day does not own is empty, and a spine with one column
    prints that column alone (a one-cell band leaves no hole) rather than asking for a picture it
    cannot draw.

    `falls_back` is off when the caller asks whether the day has the material a spine asks for,
    not whether the page can be printed anyway (the page's own reading of a missing still is a
    brief row, and that would answer yes to every question).
    """
    if page.content_px <= page.column_px:
        return _linear(page, spine, seen, falls_back=falls_back)
    right_x = page.column_px + page.gutter_px
    left = replace(
        _stack(page, spine.left, seen, falls_back=falls_back), x_px=0, width_px=page.column_px
    )
    right = replace(
        _stack(page, spine.right, (*seen, *left.taken), falls_back=falls_back),
        x_px=right_x,
        width_px=page.content_px - right_x,
    )
    if not left.taken and not right.taken:
        return None
    if not falls_back and (not left.taken or not right.taken):
        # Whether the day has the material a spine asks for: a column with nothing to print is
        # a band the page should not choose (the still it wanted is absent).
        return None
    if not left.taken or not right.taken:
        only = left if left.taken else right
        parts = without_tail_rule(only.parts)
        parts.append(
            foot_rule(
                only.x_px,
                only.height_px,
                only.width_px,
                only.taken[-1],
                page.group_of(only.taken[-1]),
            )
        )
        return Measured(
            tuple(parts), tuple(only.taken), only.height_px + FOOT_RULE_PX, (only.height_px,)
        )
    datum = max(left.height_px, right.height_px)
    blocked = [*seen, *left.taken, *right.taken]
    for column, zones in ((left, spine.left), (right, spine.right)):
        if not zones or hole_px(column.parts, datum) <= SPINE_HOLE_PX:
            continue
        parts, taken, height = _fill(page, column, datum, zones[-1], blocked)
        blocked = [*blocked, *taken]
        replaced = replace(column, parts=tuple(parts), taken=tuple(taken), height_px=height)
        if column is left:
            left = replaced
        else:
            right = replaced
    # A row that took its gutter from the spare stands the band up to one gap taller, so the
    # foot rules close where the ink ends. The fill's own budget still reads the datum it was
    # measured against, so a taller band never turns an allowed hole into a dropped column.
    foot = max(datum, left.height_px, right.height_px)
    if max(hole_px(one.parts, datum) for one in (left, right)) > SPINE_HOLE_PX:
        # The day ran out before the short column reached the datum (the department's last
        # band): a lone cell leaves no band hole, so print the tall column alone and let the
        # other's items close the page's foot. This is the last band's case only.
        tall = left if left.height_px >= right.height_px else right
        parts = [
            *shift_x(without_tail_rule(tall.parts), tall.x_px),
            foot_rule(
                tall.x_px,
                tall.height_px,
                tall.width_px,
                tall.taken[-1],
                page.group_of(tall.taken[-1]),
            ),
        ]
        page.note_drawn(parts)
        return Measured(tuple(parts), tall.taken, tall.height_px + FOOT_RULE_PX, (tall.height_px,))
    left = replace(left, parts=tuple(shift_x(without_tail_rule(left.parts), left.x_px)))
    right = replace(right, parts=tuple(shift_x(without_tail_rule(right.parts), right.x_px)))
    parts = [*left.parts, *right.parts]
    for column in (left, right):
        if column.taken:
            parts.append(
                foot_rule(
                    column.x_px,
                    foot,
                    column.width_px,
                    column.taken[-1],
                    page.group_of(column.taken[-1]),
                )
            )
    page.note_drawn(parts)
    return Measured(
        tuple(parts),
        (*left.taken, *right.taken),
        foot + FOOT_RULE_PX,
        (left.height_px, right.height_px),
    )


def _linear(
    page: SpineHost, spine: Spine, seen: Sequence[str], *, falls_back: bool
) -> Measured | None:
    """The one-column frame: no gutter to stand a second cell beside, so the spine linearizes.

    The left column's stack prints, then the right's, at the page measure, and one rule under
    the whole band: nothing is dropped and nothing oversets.
    """
    parts: list[Part] = []
    taken: list[str] = []
    y = 0
    for zones in (spine.left, spine.right):
        for zone in zones:
            got = page.measure_zone(zone, (*seen, *taken), falls_back=falls_back)
            if got is None:
                continue
            rendered, item_id, _width = got
            lead = page.band_gap_px if parts else 0
            parts.extend(moved(rendered, 0, y + lead, item_id, page.group_of(item_id)))
            taken.append(item_id)
            y += lead + height_of(rendered)
    if not taken:
        return None
    parts = without_tail_rule(parts)
    parts.append(foot_rule(0, y, page.content_px, taken[-1], page.group_of(taken[-1])))
    return Measured(tuple(parts), tuple(taken), y + FOOT_RULE_PX, (y,))


def _stack(
    page: SpineHost, zones: Sequence[Zone], seen: Sequence[str], *, falls_back: bool
) -> Column:
    """One spine column's opening zones, stacked top to bottom at the column's measure.

    The parts are not noted as drawn here: the spine may still fall back to one column, and a
    picture must not be registered unless the band prints it. `measure` notes what it keeps.

    `falls_back` is the caller's question, not this column's: when the page asks whether the day
    has the material a spine asks for (a still, a deck), a picture zone that prints its brief row
    instead would answer yes to every question, and a still-less day would "open" on every still
    template there is (`compose_page.PageFiller.opening_px`).
    """
    parts: list[Part] = []
    taken: list[str] = []
    height = 0
    for zone in zones:
        got = page.measure_zone(zone, (*seen, *taken), falls_back=falls_back, note=False)
        if got is None:
            continue
        rendered, item_id, _width = got
        lead = page.band_gap_px if parts else 0
        parts.extend(moved(rendered, 0, height + lead, item_id, page.group_of(item_id)))
        taken.append(item_id)
        height += lead + height_of(rendered)
    return Column(tuple(parts), tuple(taken), height, 0, 0)


def _fill(
    page: SpineHost, column: Column, datum: int, zone: Zone, blocked: Sequence[str]
) -> tuple[list[Part], list[str], int]:
    """Fill one spine column to its datum with rows of its own kind.

    The zone is the column's last declared cell: a brief column takes more briefs, a picture
    column more pictures, and a digest column more digests, so a column never changes kind to
    reach the datum (the Law of Modular Purity, r10). Each row is copyfitted to the room left
    when its block states a brief, so the last row stops on the datum's own line instead of
    ending a band-sized hole above it.
    A column is closed when its last ink stands within `SPINE_HOLE_PX` of the foot rule —
    the reader's own measure, not the row box's: a row's trailing rule and its glue are air
    the eye counts, so the budget runs to the last word (`hole_px`, one law with
    `critic.fill`).
    """
    out = list(column.parts)
    taken = list(column.taken)
    height = column.height_px
    for _ in range(MAX_FILL_ROWS):
        spare = datum - height
        if hole_px(out, datum) <= SPINE_HOLE_PX:
            break
        # The row stands one gutter clear of the ink above it, always. The old last resort
        # placed a row that only fitted in `spare` flush on the cell's own rule (live a4 p6:
        # rule bottom 652, the row's first line at 652). A row that needs the gutter takes it
        # from the band: the band stands up to one gap taller, and the datum is re-read below.
        got = _row(page, zone, (*blocked, *taken), spare - page.band_gap_px)
        if got is None:
            got = _row(page, zone, (*blocked, *taken), spare)
        if got is None:
            break
        rendered, item_id = got
        out.extend(moved(rendered, 0, height + page.band_gap_px, item_id, page.group_of(item_id)))
        taken.append(item_id)
        height += page.band_gap_px + height_of(rendered)
    return out, taken, height


def _row(
    page: SpineHost, zone: Zone, seen: Sequence[str], room: int
) -> tuple[list[Part], str] | None:
    """One more row of the column's kind, copyfitted to the room left, or None.

    A `brief` zone's row is cut to whole sentences: the largest line count that still stands
    inside `room` is the one printed, so the row ends on the datum's own line and never ends in
    an ellipsis (§15 rules 10 and 13). A zone whose block states no brief (a picture, a digest)
    prints whole or not at all.
    """
    zone = page.resolve_zone(zone)
    item_id = page.pick(zone, seen)
    if item_id is None:
        return None
    width = page.width_of(zone)
    if zone.min_px and width < zone.min_px:
        return None
    fit = zone.fit == "brief" or zone.block == BRIEF_BLOCK
    for lines in range(MAX_BRIEF_LINES, -1, -1) if fit else (None,):
        rendered = page.block_parts(zone, item_id, width, lines=lines)
        if rendered is None:
            return None
        if height_of(rendered) <= room:
            page.fill_lines[item_id] = MAX_BRIEF_LINES if lines is None else lines
            return rendered, item_id
    return _close_row(page, zone, item_id, width, room)


def _close_row(
    page: SpineHost, zone: Zone, item_id: str, width: int, room: int
) -> tuple[list[Part], str] | None:
    """The closing row: the shorter block a brief column reaches for when its own row cannot
    stand in the room left.

    A brief row's own floor is 57 px (a one-line title, an empty brief), so a gap between
    the hole allowance (48) and that floor had nowhere to go but air: the r10 bar's two cell
    holes (live a4 p9, 57 px; heavy a4 p13, 60 px). The closing row states no brief and
    stands 43 px, so it closes a gap no line count of the column's own block can. It is
    offered only to a column of briefs — a picture or digest column never changes kind to
    reach the datum — and only from `_row`'s last resort, which makes it the column's
    closing row, never a stride row (§15 rules 10 and 13).
    """
    if not (zone.fit == "brief" or zone.block == BRIEF_BLOCK):
        return None
    rendered = page.block_parts(replace(zone, block=CLOSE_BLOCK, fit=""), item_id, width)
    if rendered is None or height_of(rendered) > room:
        return None
    page.fill_lines[item_id] = 0
    return rendered, item_id


def hole_px(parts: Sequence[Part], datum: int) -> int:
    """The air a column would leave under its foot rule, read as the critic reads a cell.

    One law for the two measures: a row's own trailing rule is not ink, so the hole runs
    from the column's last word to the foot rule's own bottom — the same number
    `critic.fill.cells_of` names against `CELL_HOLE_PX`. The composer budgets to it, so a
    spine never calls a column closed on air the reader sees (the r10 split: a brief row's
    trailing rule glued 10 px of air the composer counted as filled and the eye did not).
    """
    ink = max((part.y_px + part.height_px for part in parts if part.type != "rule"), default=0)
    return datum + FOOT_RULE_PX - ink


def moved(parts: Sequence[Part], x: int, y: int, item_id: str, group_id: str) -> list[Part]:
    """A band's parts, placed across the page and down it, named by the item they print.

    Every part carries its item and its one row group, so the page names what it prints: the
    every-item-once guard, the contents' page numbers and the running head all read them.
    """
    return [
        copy_part(part, x_px=part.x_px + x, y_px=part.y_px + y, item_id=item_id, group_id=group_id)
        for part in parts
    ]


def shift_x(parts: Sequence[Part], dx: int) -> list[Part]:
    """The same parts, moved across the page: a spine column's own measure."""
    return [copy_part(part, x_px=part.x_px + dx) for part in parts]


def without_tail_rule(parts: Sequence[Part]) -> list[Part]:
    """A column's parts without the rule its last cell already ends on.

    A brief row and a rundown row print their own trailing rule, and the spine adds the band's
    foot rule at the datum on top of it. The reader saw two rules close one band: 1 px apart
    where the cell reached the datum (a 2 px bar) and up to 37 px apart where it could not
    (live a4 p6, the r11 review). One rule separates rows and one foot rule closes the band
    (§15 rule 14a), so the cell's own rule gives way when it is the lowest thing the column
    prints: the foot rule stands where the band ends, and every row above keeps its separator.
    """
    if not parts:
        return list(parts)
    lowest = max(range(len(parts)), key=lambda index: parts[index].y_px + parts[index].height_px)
    if parts[lowest].type != "rule":
        return list(parts)
    return [part for index, part in enumerate(parts) if index != lowest]


def foot_rule(x: int, y: int, width: int, item_id: str, group_id: str) -> Part:
    """A cell's foot rule: what makes two cells of one band end on the same line."""
    return Part(
        type="rule",
        role="rule",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=FOOT_RULE_PX,
        x_px=x,
        y_px=y,
        item_id=item_id,
        group_id=group_id,
    )
