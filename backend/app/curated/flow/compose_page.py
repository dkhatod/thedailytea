"""The page compositor: a department page filled by copyfitting, band by band (§15).

The department formats (a briefing, a watch grid, a digest) are not poured: a pour fills one
column after another and leaves the last column short, so a page ends on air (the measured
cause of 23 failing spreads on the live day). This module composes a page the way a make-up
editor draws a dummy instead:

1. a template (`flow/page_templates.py`) gives the bands of the page and what each zone takes;
2. an item is chosen for each zone from the day's material, in the plan's reading order;
3. every band is measured, and bands are stacked while the page has room;
4. the foot is closed by copyfitting: the standfirst of a closing row keeps as many of the
   item's own whole sentences as fill the room left, so the page ends on the foot in whole
   sentences (§15 rule 13). A title is never cut and a standfirst never ends in an ellipsis.

The page is handed to the pour as **one item** whose height is the room it took. The pour
places it atomically in the section that belongs to the desk, so the desk keeps its place in
the reading order, the page numbers still come from the pour, and a page can never be split.

The caller bounds template search; `arrange.py` judges. Nothing here scores or draws type.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.desk_records import FormatSpec
from app.curated.contracts.editorial import Ledger
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from . import spine
from .block_parts import Part
from .cell_parts import already_on_a_page, render_block, shift
from .column_items import box_of, item_words, picture_aspect, quote_of, src_key
from .columns import Item
from .desk_format import has_still
from .makeup_row import MAX_BRIEF_LINES, fit_brief, meta_words
from .makeup_row import _sentences as sentences_of
from .measure.block_layout import height_of
from .page_templates import BRIEF_BLOCK, CLOSE, CLOSE_TIGHT, Frame, Spine, Template, Zone
from .placement_errors import FlowError
from .spine import FOOT_RULE_PX, SPINE_HOLE_PX, Measured, foot_rule, moved, without_tail_rule

#: A page is full when both its columns reach this share of the body box, and an empty band
#: taller than this many body lines is a defect (`critic.rhythm`, the owner's numbers).
BAND_LINES = 3

#: The deliberate air a page keeps at its foot: the datum it fills to is the foot less this
#: budget, so a column ends within a line or two of its foot and never on its last line. It is
#: the doc's own `FILL_SHARE` (§12.4, 0.92 of the box), and the owner's heft ruling (19
#: November, capture 76ee20bd): forcing density until the last line is too much.
#:
#: It is **one line**, not two, and that is measured: at two lines the heavy day loses a passing
#: spread (0.7143 -> 0.5714, which is under the owner's 0.60 bar — the page the budget tips over
#: ends 76 px short of its foot against the fill judge's 72 px allowance). One line is inside the
#: ruling's "a line or two" and costs the corpus nothing (`evidence/r10-lane1/heft.tsv`).
BREATH_LINES = 1

#: The most bands a page may hold: a page of many bands is a page of nothing (§15 rule 5).
MAX_BANDS = 14

#: The closing row is the one band that may spend real room on a standfirst: the room it takes
#: is room the page would otherwise print as air, and air is the defect (rule 13).
MAX_CLOSE_LINES = 12

#: The group a composed page prints under. `pour` reads it to stamp the page's rows, so the
#: contents' page numbers and the every-item-once guard see each item the page prints.
PAGE_GROUP = "page:"

#: The share of the body box a full-measure still must fill to count as its spread's dominant.
#: A page that faces one opens light: two pages of one weight facing each other have no
#: dominant, which is the `rhythm.dominance` failure measured on six live spreads.
DOMINANT_SHARE = 0.25


@dataclass
class PageFiller:
    """One department's pages, composed on demand: the pour asks for the room it has left.

    The filler owns what the department still has to print, so a page never prints an item
    twice. `next(room_px)` returns the page as one item, or None when the department is done.
    """

    style: Style
    cuts: Mapping[str, Cut]
    facts: Mapping[str, ItemFacts]
    ids: Sequence[str]
    template: Template
    content_px: int
    column_px: int
    gutter_px: int
    desk_id: str
    line_px: int
    ledger: Ledger | None = None
    """The edition ledger, so a piece prices its length from the settled key (ADR a10 §1)."""
    band_gap_px: int = 12
    type_scale: TypeScale | None = None
    light: bool = False
    """Whether this page's sheet already carries its dominant, so the page opens light.

    A spread carries one dominant mass (§15 rule 3). Two pages that each open on a still
    across the measure are two masses of one weight, and the judge measures no dominance at
    all. `place` sets this from the page in hand and the facing page before each page it
    composes, so a long department alternates heavy and light pages and every spread of it
    keeps one dominant.
    """
    still_refused: list[str] = field(default_factory=list)
    """The stills this page asked for and `has_still` refused, so the plan can say why.

    A picture the pipeline cannot vouch for (`contracts.facts.has_still`) prints type instead
    (DK0415), and a page that swapped a photograph for a brief row states that in its `fit`
    list: a reader of the record sees a treatment and the refusal it took
    (`contracts.facts.refusal_of`), not a hole.
    """
    fill_lines: dict[str, int] = field(default_factory=dict)
    """The line count each spine fill row was copyfitted to, by item. A spine's short column
    takes rows until it reaches the datum; the last row is cut to whole sentences that fit, so
    the edition can state which item printed fewer lines than its block would have taken."""
    drawn: set[str] = field(default_factory=set)
    """The picture addresses the edition has already drawn (`pieces.src_key`), shared with
    the sections the builder prints: a page never draws one file twice, and a still the
    spread already carries is not a candidate for another cell (the owner's rule, 17 Nov)."""
    format: FormatSpec | None = None
    """The desk format whose declared row and module blocks this page's template zones read."""
    body_px: int | None = None
    """The full page body height, so a fresh page can refuse a block taller than any page."""

    def __post_init__(self) -> None:
        self.remaining: list[str] = [one for one in self.ids if one in self.facts]
        self.page = 0
        self.printed: list[str] = []

    # --- what the pour asks ---------------------------------------------------------------

    @property
    def done(self) -> bool:
        """Whether the department has printed every item it owns."""
        return not self.remaining

    @property
    def band_px(self) -> int:
        """How much room a page may leave at its foot and still count as full."""
        return BAND_LINES * self.line_px

    def datum_px(self, room_px: int) -> int:
        """The line a page fills to: its foot less the breathing budget (the heft law).

        The page does not pack to the last line to prove that it is full. It fills to its foot
        within a line or two, and the room between the datum and the foot is composed air, not
        leftover: the mockup's own reading of a page (`docs/composition-engine-decisions.md`
        §12.4, the owner's ruling of 19 November).
        """
        return max(room_px - self.breath_px, 0)

    @property
    def breath_px(self) -> int:
        """The air a page keeps at its foot: the datum is the foot less this many lines."""
        return BREATH_LINES * self.line_px

    def next(self, room_px: int) -> Item | None:
        """The next page, as one item, filled to `room_px`; None when nothing is left.

        None also means "no room here": a page whose body is already printed leaves no band,
        and the caller opens a fresh page and asks again, so no item is ever dropped.
        """
        if self.done:
            return None
        self.still_refused = []
        parts, taken = self._page(room_px)
        if not taken:
            return None
        self.printed.extend(taken)
        spent = set(taken)
        self.remaining = [one for one in self.remaining if one not in spent]
        self.page += 1
        return box_of(
            parts,
            item_id=None,
            group_id=f"{PAGE_GROUP}desk:{self.desk_id}",
        )

    # --- one page ---------------------------------------------------------------------------

    def _page(self, room_px: int) -> tuple[list[Part], list[str]]:
        """Stack bands until the page reaches its datum, and close its foot by copyfitting."""
        out: list[Part] = []
        taken: list[str] = []
        y = 0
        index = 0
        datum = self.datum_px(room_px)
        while self.remaining and index < MAX_BANDS:
            lead = self.band_gap_px if out else 0
            room_left = datum - y - lead
            if room_left <= self.band_px:
                break
            band = self._band_at(index)
            if band is None:
                break
            measured = self._measure(band, taken)
            if measured is None:
                # The day's material cannot fill this band (no still wide enough for the
                # hero, say): the page takes the next shape the template offers.
                index += 1
                continue
            if measured.height_px > room_left:
                break
            if self._leaves_a_column_short(measured, out, y + lead):
                # A spine whose day ran out prints one column alone. Under a band that
                # already raised both, that is a page-level hole the band's own foot rule
                # cannot see: the eye reads the two columns of the page together. Set the
                # same rows across the measure instead of closing on long standfirsts,
                # which would spend pages the desk did not have (the heft law).
                spanned = self._span_short_column(measured, band, y + lead, room_left)
                if spanned is not None:
                    rows, row_items, row_height = spanned
                    out.extend(rows)
                    taken.extend(row_items)
                    y += lead + row_height
                    index += 1
                    continue
            out.extend(shift(measured.parts, y + lead))
            taken.extend(measured.taken)
            y += lead + measured.height_px
            index += 1
        out, taken, y = self._close_foot(out, taken, y, room_px)
        if not taken and self.remaining:
            # A page always prints: one row at the page measure, whatever the room.
            forced = self._close(max(room_px, 0), taken) or self._close(self.line_px * 30, taken)
            if forced is not None and forced.height_px <= max(room_px, 0):
                out.extend(forced.parts)
                taken.extend(forced.taken)
            elif self.format is not None and self.body_px is not None and room_px >= self.body_px:
                raise self.no_fit(room_px, forced)
        return out, taken

    def resolve_zone(self, zone: Zone) -> Zone:
        """Bind a template zone's declared row or module slot to this desk format's block."""
        if self.format is None or zone.slot is None:
            return zone
        block = {
            "row": self.format.row_block,
            "module": self.format.module_block,
            "module_narrow": self.format.module_block_narrow,
        }[zone.slot]
        if block == zone.block:
            return zone
        if block not in self.style.blocks:
            raise FlowError(
                f"desk {self.desk_id!r}: format block {block!r} is missing from blocks.json; "
                "Fix: add that block row or name a block the style states."
            )
        return replace(zone, block=block)

    def no_fit(self, room_px: int, forced: Measured | None) -> FlowError:
        """A fresh page cannot print the format's declared block: refuse with the fix."""
        named = (
            f"row_block {self.format.row_block!r}, module_block {self.format.module_block!r}"
            if self.format is not None
            else "template block"
        )
        needed = f" needs {forced.height_px}px" if forced is not None else ""
        return FlowError(
            f"desk {self.desk_id!r}: {named}{needed} cannot fit the {room_px}px page box; "
            "Fix: shorten the block's glue, picture floor or type roles, or correct the format row."
        )

    def _leaves_a_column_short(self, measured: Measured, out: Sequence[Part], top: int) -> bool:
        """Whether one spine band would leave the page's other column high and dry.

        A one-column spine is a rest when the page has one column of ink: that is how a quiet
        day ends. It is a hole when both columns have already printed and this band carries
        one of them past the other by more than the reader's allowance. Rules are furniture;
        the measure runs to the last word of ink, as `spine.hole_px` does.
        """
        if self.content_px <= self.column_px or len(measured.cells) != 1:
            return False
        ink = [part for part in measured.parts if part.type != "rule" and part.item_id]
        if not ink:
            return False
        band_left = max(part.x_px for part in ink) < self.column_px
        prior = [
            part.y_px + part.height_px
            for part in out
            if part.type != "rule" and part.item_id and (part.x_px < self.column_px) != band_left
        ]
        if not prior:
            # A lone cell on a fresh two-column page is already half a page of air beside it.
            return True
        return top + max(part.y_px + part.height_px for part in ink) - max(prior) > SPINE_HOLE_PX

    def _span_short_column(
        self, measured: Measured, frame: Frame, top: int, room: int
    ) -> tuple[list[Part], list[str], int] | None:
        """A one-column brief band's rows, set at the page measure so both columns end.

        The band's own rows are already copyfitted to a column; their words are re-set at
        the page measure with the same line counts, so the page spends no extra words and
        no extra pages. Only a brief column may do this: a picture or digest column never
        changes kind to reach a datum (the Law of Modular Purity, r10).
        """
        if not isinstance(frame, Spine) or not measured.taken:
            return None
        ink = [part for part in measured.parts if part.type != "rule" and part.item_id]
        if not ink:
            return None
        column = frame.left if max(part.x_px for part in ink) < self.column_px else frame.right
        if not column:
            return None
        zone = column[-1]
        item_id = measured.taken[0] if measured.taken else ""
        if (
            item_id
            and zone.needs == "picture"
            and not self._fits(zone, self.facts[item_id])
        ):
            row_block = self.format.row_block if self.format is not None else BRIEF_BLOCK
            zone = replace(
                zone,
                block=row_block,
                needs="text",
                slot="row" if self.format is not None else None,
            )
        if not (
            zone.fit == "brief"
            or zone.block == BRIEF_BLOCK
            or (self.format is not None and zone.block == self.format.row_block)
        ):
            return None
        span = replace(zone, span=2)
        rows: list[Part] = []
        y = 0
        for item_id in measured.taken:
            rendered = self.block_parts(
                span, item_id, self.content_px, lines=self.fill_lines.get(item_id)
            )
            if not rendered:
                return None
            height = height_of(rendered)
            rows.extend(moved(rendered, 0, top + y, item_id, self.group_of(item_id)))
            y += height
        if not y or y > room:
            return None
        self.note_drawn(rows)
        return rows, list(measured.taken), y

    def _close_foot(
        self, out: list[Part], taken: list[str], y: int, room_px: int
    ) -> tuple[list[Part], list[str], int]:
        """Close the foot at the datum, and at the foot only when the air would be a hole.

        The datum is the foot less the breathing budget: the row stops where the budget starts,
        so a page ends within a line or two of its foot and never on its last line (§12.4). The
        budget is air on purpose, not a hole, so when the day's own material cannot stand a row
        between the datum and the foot the page closes on the foot instead: the heft law is never
        bought with a failing spread (`critic.fill` reads a bottom band over `band_px` as an
        underfull page, and the air here is never more than that allowance).
        """
        for target in (self.datum_px(room_px), room_px):
            for _ in range(4):
                lead = self.band_gap_px if out else 0
                room_left = target - y - lead
                if not self.remaining or room_left <= self.band_px:
                    break
                close = self._close(room_left, taken)
                if close is None:
                    break
                out.extend(shift(close.parts, y + lead))
                taken.extend(close.taken)
                y += lead + close.height_px
            if room_px - y <= self.band_px:
                break
        return out, taken, y

    def _band_at(self, index: int) -> Frame | None:
        """The band this index names: the template's opening first, then its stride.

        The opening band carries the page's dominant (§15 rule 3). It prints on a page that
        opens its *sheet*: the two pages a reader sees together hold one dominant, so the
        page that faces a still across the measure opens on the stride instead (`light`) and
        the paper alternates a heavy page with a light one. Two pages that both open on a
        still are two masses of one weight; `rhythm.dominance` measured exactly that
        (208 658 px² against 195 738 px², wanted 1.8x) on six live spreads.
        """
        opening = () if self.light else self.template.opening
        if index < len(opening):
            return opening[index]
        stride = self.template.stride
        if not stride:
            return None
        return stride[(index - len(opening)) % len(stride)]

    def opening_px(self, template: Template) -> int:
        """How tall the band this template opens on measures with the day's material, or 0.

        A department asks this of the templates its format offers, in the order the judge would
        try them (`deskflow.TEMPLATE_ORDER`), and keeps the first that answers above zero: a day
        with no landscape still cannot open on a hero, and a day of text with no deck to set has
        no display piece. The question is the material's, so a picture band is asked for a
        picture and never for the brief row it falls back to: a still-less day would otherwise
        "open" on every still template there is. It renders on a copy of the filler, so the
        pictures it *would* draw are not marked drawn on the edition's registry.
        """
        probe = replace(self, template=template, drawn=set(self.drawn), still_refused=[])
        for band in template.opening:
            measured = probe._measure(band, (), falls_back=False)
            if measured is not None:
                return measured.height_px
        return 0

    # --- one band ---------------------------------------------------------------------------

    def _measure(
        self, frame: Frame, seen: Sequence[str], *, falls_back: bool = True
    ) -> Measured | None:
        """One band's parts and the items it would take, or None when nothing can fill it.

        `seen` is what the page already prints: the same item twice on a page is the defect
        the shot found (three identical briefs down a column), and it also flattened the
        spread's dominance, because two copies of one item are two equal blocks.

        `falls_back` is off when the caller asks whether the day has the material a band asks
        for (a still, a deck), not whether the page can be printed anyway: the page's own
        reading of a missing still is a brief row, and that would answer yes to every question.
        """
        if isinstance(frame, Spine):
            return spine.measure(self, frame, seen, falls_back=falls_back)
        parts: list[Part] = []
        taken: list[str] = []
        x = 0
        tallest = 0
        cells: list[tuple[int, str, int]] = []
        cell_heights: list[int] = []
        for raw_zone in frame.zones:
            zone = self.resolve_zone(raw_zone)
            width = self.width_of(zone)
            if zone.min_px and width < zone.min_px:
                # The block cannot draw in a measure this narrow (the phone's one column):
                # the page takes the next shape the template offers, and nothing oversets.
                return None
            if cells and x + width > self.content_px:
                # A one-column frame cannot stand two cells beside each other: the band prints
                # the zone that fits and the page carries the other on the next band.
                continue
            got = self.measure_zone(zone, (*seen, *taken), falls_back=falls_back)
            if got is None:
                if zone.span == 1 and len(cells) == 0:
                    return None
                continue
            rendered, item_id, width = got
            tallest = max(tallest, height_of(rendered))
            cells.append((x, item_id, width))
            cell_heights.append(height_of(rendered))
            parts.extend(moved(without_tail_rule(rendered), x, 0, item_id, self.group_of(item_id)))
            taken.append(item_id)
            x += width + self.gutter_px
        if not taken:
            return None
        # The grid holds (§15 rule 14a): the cells of a band share one foot, so the shorter
        # cell gets a rule at the band's own foot, exactly as a make-up editor draws it. Two
        # cells side by side that end 100 px apart is the defect this rule prevents. A cell
        # that already ends on its own trailing rule gives it up for this one, so one rule
        # closes the band and not two (the r11 review's 2 px bars).
        for x_px, item_id, width in cells:
            parts.append(foot_rule(x_px, tallest, width, item_id, self.group_of(item_id)))
        return Measured(tuple(parts), tuple(taken), tallest + FOOT_RULE_PX, tuple(cell_heights))

    def measure_zone(
        self, zone: Zone, seen: Sequence[str], *, falls_back: bool, note: bool = True
    ) -> tuple[list[Part], str, int] | None:
        """One zone's rendered parts, the item it took and the width it drew at, or None.

        This is the pick and the treatment the page states: a zone that asks for a still and
        gets no file prints the item as a brief row instead (DK0415), and the page records the
        refusal. Both the horizontal band and the spine read a zone through here, so the
        treatment is one rule and the two shapes cannot drift.
        """
        zone = self.resolve_zone(zone)
        width = self.width_of(zone)
        if zone.min_px and width < zone.min_px:
            return None
        item_id = self.pick(zone, seen)
        if item_id is None and zone.needs == "picture" and falls_back:
            for one in self._refused_stills(seen):
                if one not in self.still_refused:
                    self.still_refused.append(one)
            # The day has no still left for this zone: the zone prints the same item as a
            # brief row instead, so the band keeps its two columns and the page its grid
            # (a pictureless day prints a paper of briefs, not a page of air, rule 6).
            row_block = self.format.row_block if self.format is not None else BRIEF_BLOCK
            zone = replace(zone, block=row_block, needs="text", slot="row" if self.format else None)
            item_id = self.pick(zone, seen)
        if item_id is None:
            return None
        rendered = (
            self._zone(zone, item_id, width) if note else self.block_parts(zone, item_id, width)
        )
        if rendered is None:
            return None
        return rendered, item_id, width

    def _zone(
        self,
        zone: Zone,
        item_id: str,
        width: int,
        *,
        lines: int | None = None,
        note: bool = True,
    ) -> list[Part] | None:
        """One zone's parts at its own width, named by the desk's row group.

        A row that prints a standfirst prints it copyfitted to `MAX_BRIEF_LINES` lines, in
        whole sentences: the item's whole brief at a page-measure column is up to twelve lines
        of the sitting, and the edition may not spend more of the reader's minutes than the
        plan gave it (`length.over_sitting` is the judge that said so on the heavy day).
        """
        parts = self.block_parts(zone, item_id, width, lines=lines)
        if parts and note:
            self.note_drawn(parts)
        return parts

    def block_parts(
        self, zone: Zone, item_id: str, width: int, *, lines: int | None = None
    ) -> list[Part] | None:
        """One zone's parts at `width`, without noting them drawn.

        A spine's fill candidate is measured before it is accepted, and a picture it renders
        must not register as printed until the band prints it. `_zone` is this plus the note.
        """
        zone = self.resolve_zone(zone)
        item = self.facts[item_id]
        values = {**item_words(self.style, item, self.ledger), "item.meta": meta_words(item)}
        if (
            zone.fit == "brief"
            or zone.block == BRIEF_BLOCK
            or (self.format is not None and zone.slot == "row")
        ):
            values["item.brief"] = fit_brief(
                self.style,
                self.cuts,
                item,
                width,
                self.type_scale,
                MAX_BRIEF_LINES if lines is None else lines,
            )
        if zone.quote:
            # A poster prints the source's own words: the item's first quote, attributed.
            quote = quote_of(item)
            if quote is None:
                return None
            values["block.text"] = quote.text
            values["block.by"] = quote.by or ""
        return render_block(
            self.style,
            self.cuts,
            zone.block,
            values,
            item,
            width,
            self.type_scale,
            rows=item.rows if zone.tracks else (),
        )

    def note_drawn(self, parts: Sequence[Part]) -> None:
        """Note the pictures this cell draws, so no cell on a later page draws one again."""
        for part in parts:
            if part.type == "picture" and part.src:
                self.drawn.add(src_key(part.src))

    def _close(self, room_px: int, seen: Sequence[str] = ()) -> Measured | None:
        """The band that closes the foot: a row whose standfirst fills the room in sentences."""
        if room_px <= 0 or not self.remaining:
            return None
        best: Measured | None = None
        for band in (CLOSE, CLOSE_TIGHT):
            band_zone = self.resolve_zone(band.zones[0])
            for item_id in self.remaining:
                if item_id in seen:
                    continue
                item = self.facts[item_id]
                if self.light and self._reserved(item):
                    continue
                if self.template.keeps_stills and self._opens_next_page(item):
                    continue
                for lines in range(MAX_CLOSE_LINES, 0, -1):
                    values = {
                        **item_words(self.style, item, self.ledger),
                        "item.meta": meta_words(item),
                    }
                    if band is CLOSE or (self.format is not None and band_zone.slot == "row"):
                        values["item.brief"] = fit_brief(
                            self.style, self.cuts, item, self.content_px, self.type_scale, lines
                        )
                    parts = render_block(
                        self.style,
                        self.cuts,
                        band_zone.block,
                        values,
                        item,
                        self.width_of(band_zone),
                        self.type_scale,
                    )
                    if parts is None:
                        break
                    height = height_of(parts)
                    if height > room_px:
                        continue
                    named = moved(parts, 0, 0, item_id, self.group_of(item_id))
                    if best is None or height > best.height_px:
                        best = Measured(tuple(named), (item_id,), height)
                    break
                if best is not None and room_px - best.height_px <= self.band_px:
                    return best
        return best

    # --- picking and geometry ---------------------------------------------------------------

    def pick(self, zone: Zone, taken: Sequence[str]) -> str | None:
        """The next item of the plan's reading order that the zone can print.

        A light page holds back the stills its sheet's dominant page needs. The landscape
        still a hero band opens on is the one picture of the spread, and a light page that
        spends it on a thumb leaves the page after it nothing to open on: that is how every
        spread of the live briefing desk came out as a grid of equal cells (§15 rule 3).
        """
        spare: str | None = None
        for item_id in self.remaining:
            if item_id in taken:
                continue
            item = self.facts[item_id]
            if not self._fits(zone, item):
                continue
            if self.light and self._reserved(item):
                spare = spare or item_id
                continue
            return item_id
        return spare

    def _fits(self, zone: Zone, item: ItemFacts) -> bool:
        """Whether the day's material lets this item fill this zone."""
        if zone.needs == "picture" and not has_still(item):
            return False
        # A still whose own pixels were never measured would draw an empty frame;
        # the page opens on the next story that has a picture a reader can see.
        if zone.needs == "picture":
            capacity = of(item.picture).capacity if item.picture is not None else None
            if capacity is None or capacity.px_w is None or capacity.px_h is None:
                return False
        if zone.needs == "picture" and already_on_a_page(self.drawn, item):
            # The edition already draws this still: the owner's rule is that a picture appears
            # once, so the cell prints the item as a row instead (§15 rule 8).
            return False
        if zone.sentences and len(sentences_of(item.deck or "")) < zone.sentences:
            # The block sets the item's own deck as a display statement: a deck of one clause
            # is a brief, and a display band with no prose is a box the page pretends to fill.
            return False
        if zone.tracks and not item.rows:
            return False
        if zone.quote and quote_of(item) is None:
            # The poster anchor prints a source pull-quote: an item with no quote fills it
            # with nothing the reader could call a poster, so the band is not offered it.
            return False
        if zone.aspect > 0.0 and picture_aspect(item) < zone.aspect:
            # A still across the measure draws at the content width: a portrait still is
            # 860 px tall and takes the whole page (rule 6: it is inset, not full-bleed).
            return False
        return zone.needs != "text" or bool((item.title or "").strip())

    def _refused_stills(self, seen: Sequence[str]) -> list[str]:
        """The items a page could have opened on a still, and `has_still` refuses.

        A refused still is not a hole: the cell prints the item's own words instead (the
        brief row a pictureless day prints). This names them, so the page can state the
        treatment in its `fit` list rather than leaving a reader to wonder.
        """
        return [
            one
            for one in self.remaining
            if one not in seen and one in self.facts and not has_still(self.facts[one])
        ]

    def _reserved(self, item: ItemFacts) -> bool:
        """Whether the sheet's opening band would take this item as its dominant still.

        The picture is held back for the page that opens the next sheet: a light page prints
        rows and thumbs with the material a hero cannot use, whatever zone wants the item.
        """
        opening = self.template.opening
        if not opening:
            return False
        first = opening[0].zones[0]
        return first.needs == "picture" and self._fits(first, item)

    def _opens_next_page(self, item: ItemFacts) -> bool:
        """Whether the next band would print this item as a picture card, not a closing row."""
        return any(
            zone.needs == "picture" and self._fits(zone, item)
            for frame in (*self.template.opening, *self.template.stride)
            for zone in frame.zones
        )

    def width_of(self, zone: Zone) -> int:
        """A zone's width: one column, or the content width when it spans both.

        A one-column frame (the phone) has no gutter to stand a second cell beside: every zone
        takes the page, or a row of two cells would draw 684 px wide in a 342 px page.
        """
        if zone.span <= 1 and self.content_px > self.column_px:
            return self.column_px
        return self.content_px

    def group_of(self, item_id: str) -> str:
        """The group a composed page prints a cell under: the desk's row group, once."""
        return f"rundown:desk:{self.desk_id}:{item_id}"
