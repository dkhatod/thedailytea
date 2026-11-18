"""The page compositor: a department page filled by copyfitting, band by band (§15).

The department formats (a briefing, a watch grid, a digest) are not poured: a pour fills one
column after another and leaves the last column short, so a page ends on air (the measured
cause of 23 failing spreads on the live day). This module composes a page the way a make-up
editor draws a dummy instead:

1. a template (`flow/templates.py`) gives the bands of the page and what each zone takes;
2. an item is chosen for each zone from the day's material, in the plan's reading order;
3. every band is measured, and bands are stacked while the page has room;
4. the foot is closed by copyfitting: the standfirst of a closing row keeps as many of the
   item's own whole sentences as fill the room left, so the page ends on the foot in whole
   sentences (§15 rule 13). A title is never cut and a standfirst never ends in an ellipsis.

The page is handed to the pour as **one item** whose height is the room it took. The pour
places it atomically in the section that belongs to the desk, so the desk keeps its place in
the reading order, the page numbers still come from the pour, and a page can never be split.

The search is bounded by the caller: a department tries the templates its material can fill,
and `arrange.py`'s judge keeps the best paper. Nothing here scores or draws type.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.facts import ItemFacts, refusal_of
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .blocks import Part, height_of, render
from .columns import Item
from .desks import has_still
from .pieces import box_of, item_words, src_key
from .row import _sentences as sentences_of
from .row import fit_brief, meta_words
from .templates import CLOSE, CLOSE_TIGHT, Band, Template, Zone
from .write import item_primitives

#: A page is full when both its columns reach this share of the body box, and an empty band
#: taller than this many body lines is a defect (`critic.rhythm`, the owner's numbers).
BAND_LINES = 3

#: The most bands a page may hold: a page of many bands is a page of nothing (§15 rule 5).
MAX_BANDS = 14

#: The most lines a closing row's standfirst may take, which is how the foot is copyfitted.
#: A brief is a brief (rule 10 wants two full lines), and a page that prints twelve lines of
#: one closes its foot by spending the sitting (`length.over_sitting` is the judge of that).
MAX_BRIEF_LINES = 3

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
    drawn: set[str] = field(default_factory=set)
    """The picture addresses the edition has already drawn (`pieces.src_key`), shared with
    the sections the builder prints: a page never draws one file twice, and a still the
    spread already carries is not a candidate for another cell (the owner's rule, 17 Nov)."""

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
        """Stack bands until the page is full, and close its foot by copyfitting."""
        out: list[Part] = []
        taken: list[str] = []
        y = 0
        index = 0
        while self.remaining and index < MAX_BANDS:
            lead = self.band_gap_px if out else 0
            room_left = room_px - y - lead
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
            out.extend(_shift(measured.parts, y + lead))
            taken.extend(measured.taken)
            y += lead + measured.height_px
            index += 1
        out, taken, y = self._close_foot(out, taken, y, room_px)
        if not taken and self.remaining:
            # A page always prints: one row at the page measure, whatever the room.
            forced = self._close(max(room_px, 0), taken) or self._close(self.line_px * 30, taken)
            if forced is not None:
                out.extend(forced.parts)
                taken.extend(forced.taken)
        return out, taken

    def _close_foot(
        self, out: list[Part], taken: list[str], y: int, room_px: int
    ) -> tuple[list[Part], list[str], int]:
        """Close the foot: if more than the rule's air is left, fit a row into it (rule 13)."""
        for _ in range(4):
            lead = self.band_gap_px if out else 0
            room_left = room_px - y - lead
            if not self.remaining or room_left <= self.band_px:
                break
            close = self._close(room_left, taken)
            if close is None:
                break
            out.extend(_shift(close.parts, y + lead))
            taken.extend(close.taken)
            y += lead + close.height_px
        return out, taken, y

    def _band_at(self, index: int) -> Band | None:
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
        self, band: Band, seen: Sequence[str], *, falls_back: bool = True
    ) -> _Measured | None:
        """One band's parts and the items it would take, or None when nothing can fill it.

        `seen` is what the page already prints: the same item twice on a page is the defect
        the shot found (three identical briefs down a column), and it also flattened the
        spread's dominance, because two copies of one item are two equal blocks.

        `falls_back` is off when the caller asks whether the day has the material a band asks
        for (a still, a deck), not whether the page can be printed anyway: the page's own
        reading of a missing still is a brief row, and that would answer yes to every question.
        """
        parts: list[Part] = []
        taken: list[str] = []
        x = 0
        tallest = 0
        cells: list[tuple[int, str, int]] = []
        for zone in band.zones:
            width = self._width(zone)
            if zone.min_px and width < zone.min_px:
                # The block cannot draw in a measure this narrow (the phone's one column):
                # the page takes the next shape the template offers, and nothing oversets.
                return None
            if cells and x + width > self.content_px:
                # A one-column frame cannot stand two cells beside each other: the band prints
                # the zone that fits and the page carries the other on the next band.
                continue
            item_id = self._pick(zone, (*seen, *taken))
            if item_id is None and zone.needs == "picture" and falls_back:
                # The refusal is a treatment the page states: the cell prints a brief row
                # because no still it could take will paint (DK0415).
                for one in self._refused_stills((*seen, *taken)):
                    if one not in self.still_refused:
                        self.still_refused.append(one)
                # The day has no still left for this zone: the zone prints the same item as a
                # brief row instead, so the band keeps its two columns and the page its grid
                # (a pictureless day prints a paper of briefs, not a page of air, rule 6).
                zone = replace(zone, block=BRIEF_BLOCK, needs="text")
                item_id = self._pick(zone, (*seen, *taken))
            if item_id is None:
                if zone.span == 1 and len(cells) == 0:
                    return None
                continue
            rendered = self._zone(zone, item_id, width)
            if rendered is None:
                return None
            tallest = max(tallest, height_of(rendered))
            cells.append((x, item_id, width))
            parts.extend(_moved(rendered, x, 0, item_id, self._group(item_id)))
            taken.append(item_id)
            x += width + self.gutter_px
        if not taken:
            return None
        # The grid holds (§15 rule 14a): the cells of a band share one foot, so the shorter
        # cell gets a rule at the band's own foot, exactly as a make-up editor draws it. Two
        # cells side by side that end 100 px apart is the defect this rule prevents.
        for x_px, item_id, width in cells:
            parts.append(
                _foot_rule(x_px, tallest, width, item_id, self._group(item_id))
            )
        return _Measured(tuple(parts), tuple(taken), tallest + FOOT_RULE_PX)

    def _zone(self, zone: Zone, item_id: str, width: int) -> list[Part] | None:
        """One zone's parts at its own width, named by the desk's row group.

        A row that prints a standfirst prints it copyfitted to `MAX_BRIEF_LINES` lines, in
        whole sentences: the item's whole brief at a page-measure column is up to twelve lines
        of the sitting, and the edition may not spend more of the reader's minutes than the
        plan gave it (`length.over_sitting` is the judge that said so on the heavy day).
        """
        item = self.facts[item_id]
        values = {**item_words(self.style, item), "item.meta": meta_words(item)}
        if zone.fit == "brief" or zone.block == BRIEF_BLOCK:
            values["item.brief"] = fit_brief(
                self.style, self.cuts, item, width, self.type_scale, MAX_BRIEF_LINES
            )
        parts = _render(
            self.style,
            self.cuts,
            zone.block,
            values,
            item,
            width,
            self.type_scale,
            rows=item.tracks if zone.tracks else (),
        )
        if parts:
            self._note_drawn(parts)
        return parts

    def _note_drawn(self, parts: Sequence[Part]) -> None:
        """Note the pictures this cell draws, so no cell on a later page draws one again."""
        for part in parts:
            if part.type == "picture" and part.src:
                self.drawn.add(src_key(part.src))

    def _close(self, room_px: int, seen: Sequence[str] = ()) -> _Measured | None:
        """The band that closes the foot: a row whose standfirst fills the room in sentences."""
        if room_px <= 0 or not self.remaining:
            return None
        best: _Measured | None = None
        for band in (CLOSE, CLOSE_TIGHT):
            for item_id in self.remaining:
                if item_id in seen:
                    continue
                item = self.facts[item_id]
                if self.light and self._reserved(item):
                    continue
                for lines in range(MAX_CLOSE_LINES, 0, -1):
                    values = {**item_words(self.style, item), "item.meta": meta_words(item)}
                    if band is CLOSE:
                        values["item.brief"] = fit_brief(
                            self.style, self.cuts, item, self.content_px, self.type_scale, lines
                        )
                    parts = _render(
                        self.style,
                        self.cuts,
                        band.zones[0].block,
                        values,
                        item,
                        self._width(band.zones[0]),
                        self.type_scale,
                    )
                    if parts is None:
                        break
                    height = height_of(parts)
                    if height > room_px:
                        continue
                    named = _moved(parts, 0, 0, item_id, self._group(item_id))
                    if best is None or height > best.height_px:
                        best = _Measured(tuple(named), (item_id,), height)
                    break
                if best is not None and room_px - best.height_px <= self.band_px:
                    return best
        return best

    # --- picking and geometry ---------------------------------------------------------------

    def _pick(self, zone: Zone, taken: Sequence[str]) -> str | None:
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
        if zone.needs == "picture" and _already_on_a_page(self.drawn, item):
            # The edition already draws this still: the owner's rule is that a picture appears
            # once, so the cell prints the item as a row instead (§15 rule 8).
            return False
        if zone.sentences and len(sentences_of(item.deck or "")) < zone.sentences:
            # The block sets the item's own deck as a display statement: a deck of one clause
            # is a brief, and a display band with no prose is a box the page pretends to fill.
            return False
        if zone.tracks and not item.tracks:
            return False
        if zone.aspect > 0.0 and _aspect(item) < zone.aspect:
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

    def _width(self, zone: Zone) -> int:
        """A zone's width: one column, or the content width when it spans both.

        A one-column frame (the phone) has no gutter to stand a second cell beside: every zone
        takes the page, or a row of two cells would draw 684 px wide in a 342 px page.
        """
        if zone.span <= 1 and self.content_px > self.column_px:
            return self.column_px
        return self.content_px

    def _group(self, item_id: str) -> str:
        """The group a composed page prints a cell under: the desk's row group, once."""
        return f"rundown:desk:{self.desk_id}:{item_id}"


@dataclass(frozen=True)
class _Measured:
    """One band's parts, the items it takes, and how tall it stands."""

    parts: tuple[Part, ...]
    taken: tuple[str, ...]
    height_px: int


def _render(
    style: Style,
    cuts: Mapping[str, Cut],
    block: str,
    values: Mapping[str, str],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    rows: Sequence[str] = (),
) -> list[Part] | None:
    """One block's parts at `width`, or None when the style has no such block."""
    if block not in style.blocks:
        return None
    parts = render(
        style,
        block,
        _context(values, item, type_scale, rows),
        width,
        cuts,
    )
    return parts or None


def _context(
    values: Mapping[str, str],
    item: ItemFacts,
    type_scale: TypeScale | None,
    rows: Sequence[str] = (),
):
    """A block's render context: the words, the item, the list it prints, the type factors."""
    from .blocks import BlockContext

    return BlockContext(
        values=dict(values), item=item, type_scale=type_scale or TypeScale(), rows=tuple(rows)
    )


def _moved(parts: Sequence[Part], x: int, y: int, item_id: str, group_id: str) -> list[Part]:
    """A band's parts, placed across the page and down it, named by the item they print.

    Every part carries its item and its one row group, so the page names what it prints: the
    every-item-once guard, the contents' page numbers and the running head all read them.
    """
    return [
        replace(
            part,
            x_px=part.x_px + x,
            y_px=part.y_px + y,
            item_id=item_id,
            group_id=group_id,
        )
        for part in parts
    ]


def _already_on_a_page(drawn: set[str], item: ItemFacts) -> bool:
    """Whether the item's still is already printed somewhere in the edition."""
    picture = item.picture
    return picture is not None and bool(picture.url) and src_key(picture.url) in drawn


def _aspect(item: ItemFacts) -> float:
    """A still's width over its height: what decides how tall a full-width picture draws.

    The facts state the shape twice: as measured pixels (`px_w`/`px_h`) and as the item's own
    `aspect` label. The label is used when the pixels are absent, and 0.0 means "unknown",
    which a full-width zone refuses: a picture drawn at the content width whose height no one
    measured is how a portrait still came out 860 px tall and took a page of its own.
    """
    picture = item.picture
    if picture is None:
        return 0.0
    if picture.px_w and picture.px_h:
        return picture.px_w / picture.px_h
    label = (picture.aspect or "").replace(" ", "")
    if ":" in label:
        width, _, height = label.partition(":")
        try:
            return float(width) / float(height) if float(height) else 0.0
        except ValueError:
            return 0.0
    return 0.0


#: The height of the rule a band stands on (§15 rule 14a), and the space above it.
FOOT_RULE_PX = 1

#: What a zone that needs a still prints on a day with none left: the same item as a row, so
#: the band keeps its columns and the page keeps its grid (§15 rule 14b).
BRIEF_BLOCK = "brief-row"


def _shift(parts: Sequence[Part], dy: int) -> list[Part]:
    """The same parts, moved down the page; each keeps the item and group it names."""
    return [replace(part, y_px=part.y_px + dy) for part in parts]


def _foot_rule(x: int, y: int, width: int, item_id: str, group_id: str) -> Part:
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


# --- the pour's seam ------------------------------------------------------------------------


def carries_a_dominant(parts: Sequence[Primitive], content_px: int, body_px: int) -> bool:
    """Whether a page already carries its spread's dominant: a still across the measure.

    The measure is the content width and the share is `DOMINANT_SHARE` of the body box: a
    picture that wide and that deep is the mass a reader's eye lands on first, wherever the
    page stands it. A page of rows and tiles never answers yes. It reads the *printed*
    primitives, which is what the pour keeps of a page it has closed.
    """
    return any(
        part.role == "picture"
        and part.w_px >= content_px - 1
        and part.h_px >= body_px * DOMINANT_SHARE
        for part in parts
    )


def sheet_carries_a_dominant(pour, body_px: int) -> bool:
    """Whether the sheet this page prints on already carries the spread's dominant.

    A sheet is the page in hand and, while that page is still empty, the page it faces. A
    page that prints on a half-printed page is not the page's dominant: its top band stands
    under the desk's opener or another section's rows.
    """
    content_px = pour.frame.content_px
    sheets = [pour.page.primitives]
    if pour.page.y <= pour.top and pour.pages:
        sheets.append(pour.pages[-1].primitives)
    return any(carries_a_dominant(one, content_px, body_px) for one in sheets)


def place(pour, section, *, last: bool = False) -> None:
    """Compose a department's pages into the pour, one page at a time.

    The pour owns the page number, the running head and the folio; this owns the page's own
    make-up. `pour` is the pour's own state object (the caller passes `self`), and the only
    things this reads from it are the page it stands on, the body box and the room the end
    panel keeps. A composed page is written whole and never split: the next page opens fresh.

    A page that has less than half its body box left opens a fresh one, because a band needs
    room to make a page, and a section that starts on the last third of a page prints a page
    of air (the owner's rule 2 still holds: a *short* department shares what it can).
    """
    filler: PageFiller = section.pages
    reserve = pour.reserve if last else 0
    body_px = pour.bottom - pour.top
    # §15 rule 2: a section opens where it starts and a short one shares its spread with the
    # next. A page is opened only when less than half the body box is left *and* the department's
    # opening band does not fit what is left: asking the half-box question alone left 79-454 px
    # of air on the last page of seven departments (`rhythm.underfill`).
    #
    # Round 5 measured the *continuation* here: a department that starts on another section's
    # half-filled page prints its opener line and one small stride band there instead of opening
    # a fresh page. It moved underfill only 41 -> 40, and cost heavy-desks 0.571 -> 0.429,
    # live-desks 0.250 -> 0.222, dominance rows 20 -> 22 and run rows 18 -> 20: the shared page
    # breaks the heavy/light alternation the spreads were measured for. Measured, not wired;
    # the numbers are in `harness-local/agent-workflow/evidence/dk0406/handoff.md`.
    if pour.page.y > pour.top and pour.bottom - pour.page.y - reserve < body_px * 0.5:
        pour.open_page()
    pour._begin(section)
    tries = 0
    while not filler.done:
        # §15 rule 3: one dominant a spread, so each page is told whether its sheet already
        # carries it. The page in hand is already printed, so this asks the sheet, not the
        # department: a long department alternates heavy and light pages.
        filler.light = sheet_carries_a_dominant(pour, body_px)
        room_px = pour.bottom - pour.page.y - reserve
        item = filler.next(room_px)
        if item is None:
            # No room on this page for a band: give the filler a fresh one, once or twice.
            tries += 1
            if tries > 2:
                return
            pour.open_page()
            continue
        tries = 0
        primitives, bottom = item_primitives(
            item, pour.frame.margin_left_px, pour.page.y, section.width_px or pour.frame.content_px
        )
        pour.page.primitives.extend(primitives)
        pour._collect((item,))
        pour.page.y = bottom
        if filler.still_refused:
            # One record per refusal, so the page says *why* it printed type: a headshot, a
            # void, a beacon and a file past the decode ceiling are four different treatments.
            refused = Counter(
                one
                for one in (refusal_of(filler.facts[key]) for key in filler.still_refused)
                if one is not None
            )
            for why, count in sorted(refused.items()):
                pour.page.fit.append(
                    {
                        "step": 3,
                        "code": "fit.still_refused",
                        "params": {"items": count, "why": why},
                    }
                )
            filler.still_refused = []
        if filler.done:
            return
        pour.open_page()
