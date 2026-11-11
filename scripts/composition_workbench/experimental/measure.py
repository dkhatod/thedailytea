"""Measurement for the experimental planner.

This module adds no arithmetic. It wraps the production `Measurer` with the
production `PageGeometry` and `TypeSpec`, and exposes what a device needs: rows
for a range at a given span and role, the column count a block prints at, and the
type constants the drawing must use so the drawn page matches the planned rows.

The workbench has one measurement rule. Planning rows from one model and drawing
them with another produced a page with a single story and 526 px of unused space
below it (TASK-DK0200).
"""

from __future__ import annotations

import math
import uuid
from dataclasses import replace

from app.composition.measure import (
    BLOCK_GAP_UNITS,
    BYLINE_PX,
    DECK_LEADING_PX,
    DECK_PX,
    FURNITURE_GAP_PX,
    HEADING_GAP_UNITS,
    KICKER_GAP_PX,
    KICKER_PX,
    LEAD_ASPECT,
    ROLES,
    BlockItem,
    Measurer,
    picture_rows,
)
from app.composition.page_measure import text_columns
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec, lines_of

from ..cleaning import CleanPolicy, clean_scenario
from ..emit import charged_height
from ..model import Item, Scenario
from . import events, look
from .plan import Tokens
from .spec import LADDER, role_for

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42c-c004fc964ff0")

TITLE_PX = {name: role.title_px for name, role in ROLES.items()}
"""The production ladder's headline sizes."""

TITLE_LEADING = {name: role.title_leading for name, role in ROLES.items()}

#: The paper inset, as a fraction of the type area's width. The art studies use
#: 25 px on a 400 px sheet; 6.25% keeps the same proportion at any width.
PAGE_MARGIN_NUM, PAGE_MARGIN_DEN = 1, 16

#: A caption is small type under a picture: 11 over 14, with a hairline and air.
CAPTION_PX = 11
CAPTION_LEADING_PX = 14
CAPTION_GAP_PX = 10

MASTHEAD_ROWS = 6
BAND_ROWS = 2

PICTURE_ROWS_CAP = 14
"""Rows a body picture may cost. `docs/paper-page-design.md` rule 5: a body
picture spans the measure and breaks the text, "capped at 14 rows". Without the
cap a real long read's hero image costs twenty-six rows, which no page can absorb:
the page before it closes short and the page after it holds one picture."""


def _role(name: str) -> str:
    """The ladder step a plan role measures at.

    A continuation prints at story type, and a plate prints no type. Keeping
    that mapping here means a device never guesses a step the measurer lacks.
    """
    return "story" if name in {"continuation", "plate"} else name


def block_item(scenario: Scenario, item: Item, *, plate: bool = True) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid5(_NAMESPACE, f"{scenario.name}:{item.id}"),
        text="\n\n".join(str(block.get("text", "")) for block in item.body),
        blocks=tuple(dict(block) for block in item.body),
        title=item.title,
        summary=item.deck,
        byline=item.byline,
        source=item.source,
        image_url=item.image if plate else None,
    )


class Measure:
    """Rows, display data and drawing tokens for one edition."""

    def __init__(
        self,
        scenario: Scenario,
        geometry: PageGeometry | None = None,
        chosen_look: look.Look | None = None,
        calibration: dict[str, int] | None = None,
        cleaning: CleanPolicy | None = None,
    ) -> None:
        # The body every other experimental boundary sees. Cleaning here, once,
        # is what keeps the plan's block ranges, the drawing and the verifier on
        # the same body. It is idempotent, so a caller may pass an already
        # cleaned scenario.
        self.scenario, self.cleaning = clean_scenario(scenario, cleaning)
        #: Rows the browser drew for a region that the model charged less. Opt-in:
        #: a table on one machine must not silently change what a test asserts.
        self.calibration: dict[str, int] = dict(calibration or {})
        #: Region keys whose charge the calibration raised, for the report.
        self.calibrated: list[str] = []
        self.geometry = geometry or PageGeometry()
        self.spec = TypeSpec()
        self.look = chosen_look or look.DEFAULT
        self._events: tuple[str, ...] | None = None
        self.palette: dict[str, str] = dict(self.look.palette)
        self.measurer = Measurer(self.geometry, self.spec)
        self.capacity = self.geometry.rows_per_page(self.spec.leading_px)
        self._rows: dict[tuple, tuple[int, ...]] = {}

    # -- geometry ---------------------------------------------------------

    @property
    def first_page_capacity(self) -> int:
        """The last row a region may occupy on page one.

        Row numbers are absolute on the sheet: the masthead holds rows 1-6 and
        `top_rows` starts the content at row 8, so the foot of the page is the same
        row as on every other page. Subtracting the masthead here charged page one
        for its furniture twice, and the browser showed the consequence: a lead that
        stopped at row 33 of a 39-row sheet, six rows of white below it, on the page
        the reader sees first.
        """
        return self.capacity

    def capacity_for(self, page_number: int) -> int:
        """Rows a page offers after its furniture."""
        return self.first_page_capacity if page_number == 1 else self.capacity

    def top_rows(self, page_number: int) -> int:
        """Rows before the first region: masthead, then the section band."""
        return (MASTHEAD_ROWS if page_number == 1 else 0) + BAND_ROWS

    def columns_for(self, span: int) -> int:
        """How many text columns a block of this span prints in."""
        return text_columns(span)

    @property
    def margin_px(self) -> int:
        """The paper inset, so type sits on the sheet and not on its edge."""
        return self.geometry.content_width_px * PAGE_MARGIN_NUM // PAGE_MARGIN_DEN

    def tokens(self) -> Tokens:
        return Tokens(
            columns=self.geometry.columns,
            gutter_px=self.geometry.gutter_px,
            content_width_px=self.geometry.content_width_px,
            content_height_px=self.geometry.content_height_px,
            leading_px=self.spec.leading_px,
            rows_per_page=self.capacity,
            masthead_rows=MASTHEAD_ROWS,
            band_rows=BAND_ROWS,
            title_px=dict(TITLE_PX),
            title_leading=dict(TITLE_LEADING),
            ladder=dict(LADDER),
            body_px=self.spec.size_px,
            body_leading_px=self.spec.leading_px,
            block_gap_px=BLOCK_GAP_UNITS * self.spec.leading_px,
            heading_gap_px=HEADING_GAP_UNITS * self.spec.leading_px,
            kicker_px=KICKER_PX,
            kicker_gap_px=KICKER_GAP_PX,
            deck_px=DECK_PX,
            deck_leading_px=DECK_LEADING_PX,
            byline_px=BYLINE_PX,
            furniture_gap_px=FURNITURE_GAP_PX,
            page_margin_px=self.margin_px,
            quote_px=events.QUOTE_PX,
            quote_leading_px=events.QUOTE_LEADING_PX,
            quote_rule_px=events.QUOTE_RULE_PX,
            cap_width_px=events.CAP_WIDTH_PX,
            numeral_px=events.NUMERAL_PX,
            numeral_leading_px=events.NUMERAL_LEADING_PX,
            figure_label_px=events.FIGURE_LABEL_PX,
            figure_label_leading_px=events.FIGURE_LABEL_LEADING_PX,
            palette=dict(self.palette),
        )

    @property
    def enabled_events(self) -> tuple[str, ...]:
        """The events the planner may print. A search can try both answers."""
        return self.look.events if self._events is None else self._events

    def without_events(self) -> Measure:
        """The same page measured with no typographic events."""
        self._events = ()
        return self

    def with_events(self) -> Measure:
        self._events = None
        return self

    def block_px(self, span: int) -> int:
        """The text width of a block covering `span` columns."""
        return self.geometry.span_px(span)

    @property
    def leading_px(self) -> int:
        return self.spec.leading_px

    def caption_rows(self, text: str, span: int) -> int:
        """Rows a picture caption adds: its lines plus the hairline above it."""
        if not text:
            return 0
        spec = TypeSpec(
            size_px=CAPTION_PX,
            leading_px=CAPTION_LEADING_PX,
            column_px=self.block_px(span),
        )
        lines = lines_of(text, spec)
        return math.ceil((lines * CAPTION_LEADING_PX + CAPTION_GAP_PX) / self.leading_px)

    # -- measurement ------------------------------------------------------

    def head_rows(
        self,
        item: Item,
        span: int,
        role: str,
        start: int = 0,
        *,
        plate: bool = False,
        step: str | None = None,
    ) -> int:
        """Rows the measurer charges for the head the drawing prints above the text.

        Read as the difference between the same slice with its furniture and the
        same slice stripped of it, so this number cannot drift from the production
        charge: there is one furniture rule, and this asks it twice. A caller that
        needs "does this region leave a reader something to read" needs this,
        because rows alone count the headline and the copy as one number.
        """
        # The delta the furniture rule charges to the first block it measures. Read
        # from `rows`, which takes it before a picture is capped, so a head over a
        # picture is still a head.
        return sum(
            self.rows(item, span, role, start, plate=plate, step=step, furniture=True)
        ) - sum(self.rows(item, span, role, start, plate=plate, step=step, furniture=False))

    def _sliced(
        self,
        item: Item,
        start: int,
        *,
        plate: bool,
        step: str | None = None,
        furniture: bool = True,
    ) -> tuple[tuple[dict, ...], BlockItem]:
        """The item as it would be if its body began at `start`.

        The measurer charges a story's title, deck and byline to the first block
        it measures. A continuation measured on a later block would carry no
        furniture charge, so the page would plan fewer rows than it draws.
        Slicing the body first keeps that one rule in one place.
        """
        body = tuple(dict(block) for block in item.body[start:])
        unit = BlockItem(
            # The measurer caches by item version, role, span and image. A slice
            # with the same version id would read another slice's rows.
            item_version_id=uuid.uuid5(
                _NAMESPACE,
                f"{self.scenario.name}:{item.id}:{start}:{plate}:{step or 'role'}"
                f":{furniture}",
            ),
            text="\n\n".join(str(block.get("text", "")) for block in body),
            blocks=body,
            title=item.title if furniture else None,
            summary=item.deck if furniture else None,
            byline=item.byline if furniture else None,
            source=item.source if furniture else None,
            image_url=item.image if plate else None,
        )
        return body, unit

    def rows(
        self,
        item: Item,
        span: int,
        role: str,
        start: int = 0,
        *,
        plate: bool = True,
        step: str | None = None,
        furniture: bool = True,
    ) -> tuple[int, ...]:
        """Rows per block from `start`, with the furniture charged where it prints."""
        key = (item.id, span, role, plate, start, step, furniture)
        cached = self._rows.get(key)
        if cached is None:
            _, unit = self._sliced(item, start, plate=plate, step=step, furniture=furniture)
            charged = role_for(step or _role(role))
            raw = self.measurer.rows(unit, span, charged)
            _, bare_unit = self._sliced(
                item, start, plate=plate, step=step, furniture=False
            )
            bare = self.measurer.rows(bare_unit, span, charged)
            # The head is printed above the blocks and charged to the first one it
            # measures. Asking for it as a *difference* keeps one furniture rule,
            # and the difference has to be taken before any picture is capped:
            # a capped block used to swallow the head with it (a 54px display
            # headline over a picture was charged nought), which is how a region
            # reserved 30 rows and printed 38. The cap belongs to the picture, not
            # to the block's total.
            head = tuple(
                max(0, rows - (bare[index] if index < len(bare) else 0))
                for index, rows in enumerate(raw)
            )
            # A picture is capped at the rows a page can spare, and the drawing
            # crops it to that box, so what is planned is what prints. The head is
            # added back after the cap, so the cap is the picture's and not the
            # block's.
            cached = tuple(
                (
                    min(bare[index] if index < len(bare) else rows, PICTURE_ROWS_CAP)
                    if item.body[start + index].get("kind") == "image"
                    else bare[index] if index < len(bare) else rows
                )
                + head[index]
                for index, rows in enumerate(raw)
            )
            self._rows[key] = cached
        return cached

    def height(
        self,
        item: Item,
        span: int,
        role: str,
        start: int,
        end: int,
        *,
        plate: bool = True,
        step: str | None = None,
        event_rows: int = 0,
        layout: str = "",
    ) -> int:
        # A region drawn by the brief rule is charged by the brief rule, whatever
        # role it wears. The front-page rail places a *story* in a brief box, and
        # charging it as a story reserved 30 rows for 21 rows of print — the same
        # role-versus-layout split that started this session.
        if layout == "brief":
            return event_rows + self.brief_height(item, span, start, end)
        body, _ = self._sliced(item, start, plate=plate, step=step)
        # No closing clearance: the measurement charges the blocks the page prints
        # and one row of air is not one of them. A region that reserves the row and
        # does not print it also makes a part that needs exactly its room refuse to
        # place (13 charged for 12 rows of blocks), which is how a hand plan lost a
        # band to an off-by-one.
        charged = event_rows + charged_height(
            body,
            self.rows(item, span, role, start, plate=plate, step=step),
            0,
            end - start,
            clearance=False,
        )
        if not self.calibration:
            return charged
        from .calibrate import key

        name = key(
            self.scenario.name,
            item.id,
            span,
            step or _role(role),
            start,
            end,
            plate=plate,
        )
        drawn = self.calibration.get(name)
        if drawn is None:
            return charged
        # The page is the source of truth in both directions: a region that drew
        # less than it reserved holds air a reader can see, and reserving the air
        # again moves the next block down for no reason.
        self.calibrated.append(name)
        return drawn

    def take(
        self,
        item: Item,
        span: int,
        role: str,
        start: int,
        room: int,
        *,
        plate: bool = True,
        step: str | None = None,
    ) -> int:
        """How many whole blocks fit, never cutting one in half."""
        used = 0
        taken = 0
        for row in self.rows(item, span, role, start, plate=plate, step=step):
            if used + row > room:
                break
            used += row
            taken += 1
        return taken

    def ends_on_heading(self, item: Item, end: int) -> bool:
        """A part that stops on a subheading strands it on the next page."""
        if end < 0 or end >= len(item.body):
            return False
        return item.body[end].get("kind") == "heading"

    def headline_step(
        self,
        item: Item,
        span: int,
        *,
        allowed: tuple[str, ...] = ("display", "lead", "feature", "story"),
        max_lines: int = 4,
        start: int = 0,
        plate: bool = True,
        room: int | None = None,
    ) -> str:
        """The largest ladder step whose headline fits the lines and the room.

        Headline size is a typographic fit, not a template. A short title holds
        the display step; a long title, or a tight page, steps down. Two pages
        therefore never print the same rank only because they use one device.
        """
        block_px = self.geometry.span_px(span)
        for step in allowed:
            value = LADDER[step]
            spec = replace(
                self.spec,
                family="source-serif-4",
                weight=700,
                size_px=value.px,
                column_px=block_px,
            )
            if lines_of(item.title, spec) > max_lines:
                continue
            if room is not None:
                first = self.height(item, span, "story", start, start, plate=plate, step=step)
                if first > room:
                    continue
            return step
        return allowed[-1]

    def brief_height(self, item: Item, span: int, start: int = 0, end: int | None = None) -> int:
        """Rows a brief costs: the rows of the node list it prints, from `BriefStyle`.

        `spec.brief_nodes` decides *what* a brief prints; `spec.BRIEF` decides how
        big each node is and how far apart they sit. This sums those nodes, and the
        CSS the drawing uses is generated from the same table, so the charge and the
        print cannot disagree — which they did in both directions (`weather` charged
        4 and printed 14; `tide-study` charged 11 and printed 1).
        """
        from . import spec

        nodes = spec.brief_nodes(item, start, end)
        style = spec.BRIEF
        block_px = self.geometry.span_px(span)
        text_spec = replace(
            self.spec,
            family="source-serif-4",
            weight=400,
            size_px=style.text_px,
            column_px=block_px,
        )
        title_spec = replace(text_spec, weight=700)
        caption_spec = TypeSpec(
            size_px=style.caption_px,
            leading_px=style.caption_leading_px,
            column_px=block_px,
        )
        printed_px = 0
        for node in nodes:
            if node.kind == "title":
                printed_px += max(1, lines_of(node.text, title_spec)) * style.text_leading_px
                printed_px += style.title_gap_px
            elif node.kind == "text":
                printed_px += lines_of(node.text, text_spec) * style.text_leading_px
            elif node.kind == "picture":
                printed_px += style.picture_rows * self.leading_px + style.picture_gap_px
            elif node.kind == "list":
                list_spec = replace(text_spec, column_px=block_px - style.list_indent_px)
                printed_px += sum(
                    max(1, lines_of(entry, list_spec)) for entry in node.items
                ) * style.text_leading_px
                printed_px += style.list_gap_px
            elif node.kind == "caption":
                printed_px += max(1, lines_of(node.caption, caption_spec)) * (
                    style.caption_leading_px + style.caption_gap_px
                )
        return max(2, math.ceil(printed_px / self.leading_px))

    def brief_complete(self, item: Item, span: int) -> bool:
        """The reader's brief treatment must print every word of the entry."""
        if len(item.body) != 1 or item.body[0].get("kind") != "paragraph":
            return False
        display = self.measurer.display(block_item(self.scenario, item), ROLES["brief"], span).get(
            "brief"
        )
        return (
            isinstance(display, dict)
            and not display.get("truncated")
            and display.get("text") == item.body[0].get("text")
        )

    def usable_art(self, item: Item) -> bool:
        """A story can carry a plate only when a source image exists."""
        return bool(item.image)

    def plate_index(self, item: Item) -> int | None:
        """The body block a plate may print, or None when the story opens on text.

        A plate opens the story, so it can only print the story's *first* block. A
        real long read often carries its cover picture halfway down the page (a
        Substack hero image at block 42 of 84); printing that as the opening plate
        skipped the 42 blocks before it. So a plate needs the cover to be block 0,
        and a story whose cover sits later opens as text with the picture printing
        where the story puts it.
        """
        if not item.image or not item.body:
            return None
        first = item.body[0]
        if first.get("kind") == "image" and first.get("url") == item.image:
            return 0
        return None

    def plate_rows(self, item: Item, span: int) -> int:
        """Rows a plate costs at the width it prints, by the production rule."""
        aspect = LEAD_ASPECT if item.aspect is None else (int(item.aspect * 1000), 1000)
        return picture_rows(self.geometry.span_px(span), aspect, self.spec.leading_px)


__all__ = [
    "BAND_ROWS",
    "LADDER",
    "MASTHEAD_ROWS",
    "PICTURE_ROWS_CAP",
    "TITLE_LEADING",
    "TITLE_PX",
    "Measure",
    "block_item",
    "role_for",
]
