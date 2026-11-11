"""The device catalogue: page compositions, not page shapes.

A shape answers "how wide is the measure". A device answers "what is this page
doing" — an opening that pairs a plate with its title, a primary story beside a
rail, a page that changes rhythm halfway down. Each device declares what it
needs from the material, so an edition without pictures cannot print an empty
image box.

Devices never invent geometry arithmetic. They ask `Measure` for rows and place
whole blocks.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from ..model import Item
from . import events, fitting, kinds
from .figures import all as figures_all
from .measure import BAND_ROWS, PICTURE_ROWS_CAP, Measure
from .plan import Figure, Label, Part, Region

OPENING: dict[str, str] = {"variant": ""}
"""The opening experiment (ticket #30). Empty is the shipped rule.

Four arrangements are compared on the same corpus: the current cover (`""`), a
quieter title (`feature`), a full-width lead with no rail on page 1 (`display-full`),
and both (`feature-full`). This exists so the comparison is one variable at a time
and the shipped policy is unchanged when the switch is empty. When the owner picks a
winner, the winner becomes the rule and this dictionary is deleted.
"""


FALLBACK_DEVICE = "any-page"
"""No shape printed the page at all. Counted as a failure by the judge."""

REMAINDER_DEVICE = "remainder"
"""A page that prints leftover material at the narrowest step.

Not a failure and not a last resort: every paper prints the tail of an issue
somewhere, and the honest shape for it is its own named page rather than a
verdict that the composer gave up. It carries a role reason like any other page.
"""


@dataclass(frozen=True, slots=True)
class Pending:
    """A story waiting for its next part."""

    item_id: str
    start: int
    role: str = "story"
    part: int = 1
    section: int = 0
    """The department this part belongs to. The planner searches a whole edition,
    so a part has to know which department it is in without a side table."""


@dataclass(frozen=True, slots=True)
class PageState:
    number: int
    section: str
    stories: tuple[Pending, ...]
    briefs: tuple[Item, ...]
    first: bool

    @property
    def head(self) -> Pending | None:
        return self.stories[0] if self.stories else None


@dataclass(frozen=True, slots=True)
class Draft:
    """A page a device proposes, and what it leaves for later pages."""

    device: str
    regions: tuple[Region, ...]
    stories: tuple[Pending, ...]
    briefs: tuple[Item, ...]
    reason: dict[str, object] | None = None
    """Why the planner had to degrade, when no curated device applied."""
    labels: tuple[Label, ...] = ()
    """Furniture the page prints that carries no item: a panel header, a label."""

    @property
    def items(self) -> set[str]:
        return {region.part.item_id for region in self.regions}

    @property
    def used(self) -> int:
        return max((region.bottom for region in self.regions), default=0)


COLOPHON_ROWS = 4
"""Rows the colophon band costs a leaf: a rule, the source, the end of the edition."""


def _colophon(item: Item) -> str:
    """What a one-page edition says at its foot. Facts only."""
    return " · ".join(part for part in (item.source, "end of edition") if part)


def _credit(item: Item) -> str:
    """The credit a first page sets vertically in its outer margin."""
    parts = [part for part in (item.source, item.byline) if part]
    return " · ".join(parts)


def _take(
    m: Measure,
    state: PageState,
    pending: Pending,
    *,
    span: int,
    role: str,
    layout: str,
    slot: str,
    row: int,
    limit: int,
    minimum: int | None = None,
    col: int = 0,
    plate: bool | None = None,
    step: str | None = None,
    allow_quote: bool = True,
    note: str | None = None,
) -> Region | None:
    """Print as much of this part as fits, or nothing at all."""
    item = m.scenario.item(pending.item_id)
    if pending.start >= len(item.body):
        return None
    if step == "brief" and not kinds.of(item).brief_able:
        return None
    room = min(limit, m.capacity_for(state.number) - row)
    if room <= 0:
        return None
    if plate is None:
        # A continuation prints no plate: the picture sits on the part that opened
        # the story. Charging one anyway cost every continuation page eighteen
        # rows of paper it did not print.
        plate = pending.part == 1
    if minimum is None:
        # A story needs a start: its kicker, headline and at least one block of
        # copy. More than one is tidier, but refusing a two-block start left pages
        # ending seven rows short with a story that would have fitted.
        minimum = 1
    fitted = fitting.fit_part(
        m,
        item,
        pending.start,
        span=span,
        role=role,
        room=room,
        plate=plate,
        step=step,
        minimum=minimum,
        allow_quote=allow_quote,
        first=pending.part == 1,
        allowed_events=m.enabled_events,
        layout=layout,
    )
    if fitted is None:
        return None
    region = Region(
        slot=slot,
        role=role,
        layout=layout,
        span=span,
        row=row,
        rows=fitted.rows,
        part=Part(item_id=item.id, start=fitted.start, end=fitted.end),
        col=col,
        type_role=step or role,
    )
    region = replace(region, jump=fitted.jump)
    region = events.apply(region, fitted.chosen)
    return replace(region, margin_note=note) if note else region


def _rest(m: Measure, pending: Pending, region: Region) -> Pending | None:
    """What is left of a story after a device printed part of it."""
    item = m.scenario.item(pending.item_id)
    if region.part.end >= len(item.body) - 1:
        return None
    return Pending(
        item_id=pending.item_id,
        start=region.part.end + 1,
        role="continuation",
        part=pending.part + 1,
        section=pending.section,
    )


def _briefs(
    m: Measure,
    state: PageState,
    *,
    span: int,
    slot: str,
    row: int,
    limit: int,
    most: int,
    col: int = 0,
) -> tuple[tuple[Region, ...], tuple[Item, ...]]:
    """Place whole briefs down a narrow region, never a clipped one."""
    placed: list[Region] = []
    remaining = list(state.briefs)
    while remaining and len(placed) < most:
        item = remaining[0]
        if not kinds.of(item).brief_able or not m.brief_complete(item, span):
            break
        height = m.brief_height(item, span)
        if row + height > min(limit, m.capacity_for(state.number)):
            break
        placed.append(
            Region(
                slot=slot,
                role="brief",
                layout="brief",
                span=span,
                row=row,
                rows=height,
                part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
                col=col,
                type_role="brief",
            )
        )
        row += height
        remaining.pop(0)
    return tuple(placed), tuple(remaining)


def _brief_bar(
    m: Measure, state: PageState, *, row: int, limit: int
) -> tuple[tuple[Region, ...], tuple[Item, ...]]:
    """Briefs across the foot of a page, two per row, never clipped.

    Two per row, not three: a brief needs six columns to print whole. Rows stack
    downwards while the page has room, so a page of briefs fills instead of
    leaving the material for a second page it does not need.
    """
    placed: list[Region] = []
    remaining = list(state.briefs)
    capacity = min(limit, m.capacity_for(state.number))
    while remaining and row < capacity:
        height = max(
            (
                m.brief_height(item, 6)
                for item in remaining[:2]
                if kinds.of(item).brief_able and m.brief_complete(item, 6)
            ),
            default=0,
        )
        if height == 0 or row + height > capacity:
            break
        for column in range(2):
            if not remaining:
                break
            item = remaining[0]
            if not m.brief_complete(item, 6):
                break
            placed.append(
                Region(
                    slot="bar",
                    role="brief",
                    layout="brief",
                    span=6,
                    row=row,
                    rows=height,
                    part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
                    col=column * 6,
                    type_role="brief",
                )
            )
            remaining.pop(0)
        row += height
    return tuple(placed), tuple(remaining)


def _brief_rows(
    m: Measure, state: PageState, *, span: int, row: int, limit: int
) -> tuple[tuple[Region, ...], tuple[Item, ...]]:
    """One brief per row at a given measure, stacking while the page has room."""
    placed: list[Region] = []
    remaining = list(state.briefs)
    capacity = min(limit, m.capacity_for(state.number))
    while remaining:
        item = remaining[0]
        if not m.brief_complete(item, span):
            break
        height = m.brief_height(item, span)
        if row + height > capacity:
            break
        placed.append(
            Region(
                slot="bar",
                role="brief",
                layout="brief",
                span=span,
                row=row,
                rows=height,
                part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
                type_role="brief",
            )
        )
        remaining.pop(0)
        row += height
    return tuple(placed), tuple(remaining)


def close_foot(m: Measure, state: PageState, draft: Draft) -> Draft:
    """Close the foot a page leaves short, with briefs or a narrow story column.

    A page that ends seven rows above the foot with material still unprinted is a
    composition failure (`docs/paper-page-design.md` rule 6). The graph of devices
    cannot reach every remaining height, so the foot is closed with what the paper
    actually has: the briefs, printed whole and two across, or — when no briefs
    are left — a short column of the next story. A block of four columns or fewer
    prints as a brief (rule 3), so the narrow opening is the documented treatment,
    and the story continues on the next page.
    """
    if draft.device == "brief-bar":
        return draft
    row = draft.used
    capacity = m.capacity_for(state.number)
    if capacity - row < 4:
        return draft
    if draft.briefs and state.briefs:
        # Only the briefs the page has not already set: the rail may hold some.
        open_briefs = replace(state, briefs=draft.briefs)
        bar, briefs = _brief_bar(m, open_briefs, row=row, limit=capacity)
        if not bar:
            bar, briefs = _brief_rows(m, open_briefs, span=12, row=row, limit=capacity)
        if bar:
            return replace(draft, regions=(*draft.regions, *bar), briefs=briefs)
    printed = {region.part.item_id for region in draft.regions}
    opener = next(
        (part for part in draft.stories if part.part == 1 and part.item_id not in printed),
        None,
    )
    if opener is None:
        return draft
    # A narrow column at the foot with eight columns blank beside it is the same
    # wasted band the width check refuses, so the foot column prints at the
    # measure first: one brief, set at brief type, which is what the doc calls a
    # four-column block or fewer. Six columns is the fallback when the measure
    # cannot hold it.
    for span in (12, 6):
        narrow = _take(
            m,
            state,
            opener,
            span=span,
            role="story",
            layout="brief",
            slot="foot",
            row=row,
            limit=capacity,
            minimum=1,
            step="brief",
            allow_quote=False,
        )
        if narrow is None or narrow.rows < 2:
            continue
        rest = _rest(m, opener, narrow)
        others = tuple(part for part in draft.stories if part is not opener)
        return replace(
            draft,
            regions=(*draft.regions, narrow),
            stories=(rest, *others) if rest else others,
        )
    return draft


def last_resort(m: Measure, state: PageState) -> Draft | None:
    """Print the head's next block when no curated device can print the page.

    A look may omit every device a kind needs, and a corpus may end on a block no
    shape was built for. The paper still prints: the block takes the measure at
    the narrowest step, with no event, and the page records why.
    `docs/paper-page-design.md` rule 13 is about never clipping; this rule is about
    never losing the material.
    """
    if not state.stories:
        if state.briefs:
            return brief_bar(m, state)
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    head = state.stories[0]
    for span, step, printed_as in (
        (12, "brief", "brief"),
        (6, "brief", "brief"),
        (4, "brief", "brief"),
        (12, "story", "story"),
    ):
        region = _take(
            m,
            state,
            head,
            span=span,
            role="continuation" if head.part > 1 else printed_as,
            layout="brief" if span <= 6 else "quiet-measure",
            slot="primary",
            row=top,
            limit=cap,
            minimum=1,
            step=step,
            plate=False,
            allow_quote=False,
        )
        if region is None:
            continue
        rest = _rest(m, head, region)
        stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
        return Draft(
            REMAINDER_DEVICE,
            (region,),
            tuple(stories),
            state.briefs,
        )
    return None


# --- the catalogue -------------------------------------------------------


def opening_pair(m: Measure, state: PageState) -> Draft | None:
    """A plate and its title share the opening; briefs answer across the foot.

    The plate prints at half the measure. Its box runs the height of its own
    picture and caption, not the height of the lead beside it: `docs/paper-page-
    design.md` rule 5 caps a body picture at fourteen rows, so a box stretched to
    match a twenty-one-row lead held seven rows of air that the plan then counted
    as printed. The browser measured exactly that: harbour's opening plate reserved
    twenty-four rows and drew fourteen. A ragged column edge is the honest picture
    of the material; a box full of air is a number that lies.
    """
    if not state.first or not state.stories:
        return None
    head = state.stories[0]
    item = m.scenario.item(head.item_id)
    plate_at = m.plate_index(item) if head.start == 0 else None
    if plate_at is None:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    text_span = 6
    plate_span = 6
    text = _take(
        m,
        state,
        Pending(item_id=head.item_id, start=plate_at + 1, role="lead", part=1),
        span=text_span,
        role="lead",
        layout="feature-pair",
        slot="lead",
        row=top,
        limit=cap,
        col=plate_span,
        plate=False,
        minimum=1,
        step=m.headline_step(item, text_span, start=plate_at + 1, plate=False, room=cap - top),
        note=_credit(item) if state.first else None,
    )
    if text is None:
        return None
    caption = str(item.body[plate_at].get("caption") or "")
    picture_rows = min(
        m.rows(item, plate_span, "plate", plate_at, plate=True)[0],
        PICTURE_ROWS_CAP,
    )
    # A picture with the pixels to survive the crop runs the height of the lead it
    # opens: the front page of a picture issue is its loudest page, and the picture
    # filling the column is what "earns its space" means. A small picture keeps its
    # own box, because cropping 600 px across a tall column is the upscale rule 5
    # forbids.
    earned = (item.image_width or 0) >= 900
    # `docs/paper-page-design.md` rule 5, amended: a picture that is a page's one
    # gesture may spend up to half the sheet. A lead of 24 rows on a 39-row page is
    # more than that, so the plate takes the lead's height *or* the budget,
    # whichever is smaller, and the sheet stays a page rather than a poster.
    budget = m.capacity_for(state.number) // 2
    plate_rows = (
        min(text.rows, budget)
        if earned
        else min(text.rows, picture_rows + m.caption_rows(caption, plate_span))
    )
    plate = Region(
        slot="plate",
        role="plate",
        layout="plate",
        span=plate_span,
        row=top,
        rows=plate_rows,
        part=Part(item_id=item.id, start=plate_at, end=plate_at),
        col=0,
        type_role="plate",
        caption=caption or None,
        # The opening picture breaks the type area on the paper's outer edge.
        bleed="left",
    )
    bar, briefs = _brief_bar(m, state, row=text.bottom + 1, limit=cap)
    rest = _rest(m, head, text)
    stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
    return Draft("opening-pair", (plate, text, *bar), tuple(stories), briefs)


def _whole_if_it_fits(
    m: Measure,
    state: PageState,
    head: Pending,
    item: Item,
    *,
    span: int,
    row: int,
    cap: int,
) -> Region | None:
    """Print the whole story on this page, at the largest step that allows it.

    A two-block notice set at display size cost eighteen rows for its title, left
    one paragraph for the next page, and produced a two-page paper whose second
    page was seven rows short. Type scales to material: the largest step that
    prints the item whole wins, and a story too long for that is not this rule's
    business.
    """
    from .measure import LADDER

    # A leaf sets one column, so its title cannot be a display headline: at half
    # the measure a 54px display broke "The ferry runs again from Monday" into four
    # lines and shouted over three lines of copy. The title steps down with the
    # measure it sits in.
    allowed = {"feature", "story"} if span < 8 else {"display", "lead", "feature", "story"}
    steps = sorted(
        (step for step in LADDER if step in allowed),
        key=lambda step: -LADDER[step].px,
    )
    for step in steps:
        region = _take(
            m,
            state,
            head,
            span=span,
            role="lead",
            layout="type-led",
            slot="lead",
            row=row,
            limit=cap,
            minimum=1,
            step=step,
            note=_credit(item),
        )
        if region is not None and region.part.end >= len(item.body) - 1:
            return region
    return None


def text_led(m: Measure, state: PageState) -> Draft | None:
    """No plate in the opening: the title carries the page, a rail answers."""
    if not state.first or not state.stories:
        return None
    head = state.stories[0]
    item = m.scenario.item(head.item_id)
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    # When this page holds the whole edition, it is a leaf, not half a sheet: the
    # type takes the measure and there is no empty column pretending to be a rail.
    leaf = len(state.stories) == 1 and not state.briefs
    variant = OPENING.get("variant") or ""
    full = variant.endswith("-full")
    wanted_step = "feature" if variant.startswith("feature") else None
    # A leaf sets one column at half the measure. At the full measure the grid
    # breaks the type into two columns, and three lines split between two columns
    # under a display headline is the page the owner called odd: loud title, then a
    # sliver of text, then air.
    main_span = 12 if full else (6 if leaf else 8)
    rail_span = 4
    lead = _whole_if_it_fits(m, state, head, item, span=main_span, row=top, cap=cap)
    if lead is None:
        lead = _take(
            m,
            state,
            head,
            span=main_span,
            role="lead",
            layout="type-led",
            slot="lead",
            row=top,
            limit=cap,
            minimum=1,
            step=wanted_step
            or m.headline_step(
                item, main_span, start=head.start, plate=False, room=cap - top
            ),
            note=_credit(item),
        )
    if lead is None:
        return None
    if full:
        # A full-width lead leaves no column for a rail on this page: the rail's
        # stories wait for the next sheet. The queue still advances past what the
        # lead printed — returning `state.stories` unchanged printed the same blocks
        # again on page 2, which the browser cannot see but exactly-once can.
        rest = _rest(m, head, lead)
        stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
        return Draft("text-led", (lead,), tuple(stories), state.briefs)
    rail, briefs = _briefs(
        m, state, span=rail_span, slot="rail", row=top, limit=cap, most=4, col=main_span
    )
    # A rail that stops well above the lead's foot leaves a tall blank band beside
    # the type. That is not this device: a band's two columns close together, or
    # the page is planned another way.
    rail_bottom = max((region.bottom for region in rail), default=top)
    if rail and lead.bottom - rail_bottom > 4:
        return None
    regions = [lead, *rail]
    stories = list(state.stories)
    rest = _rest(m, head, lead)
    stories = [rest, *stories[1:]] if rest else stories[1:]
    if not rail:
        # A column of air beside the title is the waste the owner objected to: the
        # next story takes the rail instead.
        other = next((part for part in stories if part.item_id != head.item_id), None)
        if other is not None:
            second = _take(
                m,
                state,
                other,
                span=rail_span,
                role="story",
                layout="brief",
                slot="rail",
                row=top,
                limit=cap,
                col=main_span,
                minimum=1,
                step="brief",
            )
            if second is not None:
                regions.append(second)
                second_rest = _rest(m, other, second)
                remaining = [part for part in stories if part is not other]
                stories = [second_rest, *remaining] if second_rest else remaining
    if leaf:
        # The owner chose a full sheet with composed air. Air above the foot rule
        # is the page's own, so the edition ends in a place a reader can see: a
        # colophon reserved at the foot of the measure, charged its rows.
        return Draft(
            "text-led",
            tuple(regions),
            tuple(stories),
            briefs,
            labels=(
                Label(
                    section=_colophon(item),
                    row=max(lead.bottom + 2, cap - COLOPHON_ROWS - 1),
                    rows=COLOPHON_ROWS,
                    kind="colophon",
                ),
            ),
        )
    return Draft("text-led", tuple(regions), tuple(stories), briefs)


def primary_rail(m: Measure, state: PageState) -> Draft | None:
    """One story holds the measure; the rail holds briefs, or the next story."""
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part > 1:
        # `docs/paper-page-design.md`: a continuation takes the full page width.
        # A continuation at half the measure leaves the other band blank while the
        # rows still score full, which no reader would call a printed page.
        return None
    top = m.top_rows(state.number)
    limit = m.capacity_for(state.number)
    primary = _take(
        m,
        state,
        head,
        span=6,
        role="story",
        layout="quiet-measure",
        slot="primary",
        row=top,
        limit=limit,
        step=m.headline_step(m.scenario.item(head.item_id), 6, start=head.start, room=limit - top),
    )
    if primary is None:
        return None
    stories = list(state.stories)
    rest = _rest(m, head, primary)
    stories = [rest, *stories[1:]] if rest else stories[1:]

    rail, briefs = _briefs(m, state, span=6, slot="rail", row=top, limit=limit, most=3, col=6)
    # A band with nothing in its right half is a half-printed page: rows filled,
    # measure wasted. One story alone takes the whole measure instead.
    if not rail and not any(part.item_id != head.item_id for part in stories):
        return None
    regions = [primary, *rail]
    # A rail with no briefs prints another story: a column of air beside a story
    # is the wasted space the owner objected to. The head keeps its place in
    # the queue, so its continuation still prints first on the next page.
    rail_bottom = max((region.bottom for region in rail), default=top)
    other = next((part for part in stories if part.item_id != head.item_id), None)
    if not briefs and other is not None and rail_bottom < limit - 4:
        second = _take(
            m,
            state,
            other,
            span=6,
            role=other.role if other.part > 1 else "story",
            layout="quiet-measure",
            slot="rail",
            row=rail_bottom,
            limit=limit,
            col=6,
        )
        if second is not None:
            regions.append(second)
            remaining = [part for part in stories if part is not other]
            second_rest = _rest(m, other, second)
            stories = [second_rest, *remaining] if second_rest else remaining
    return Draft("primary-rail", tuple(regions), tuple(stories), briefs)


def stacked_bands(m: Measure, state: PageState) -> Draft | None:
    """A band story up top, two stories beneath it, briefs across the foot."""
    if state.first or len(state.stories) < 2:
        return None
    if state.stories[0].part > 1:
        # The same rule as the rail: a continuation belongs on a full-measure page.
        return None
    top = m.top_rows(state.number)
    limit = m.capacity_for(state.number)
    band_height = max(6, (limit - top) // 2)
    band = _take(
        m,
        state,
        state.stories[0],
        span=12,
        role="story",
        layout="dense-columns",
        slot="band",
        row=top,
        limit=top + band_height,
        step=m.headline_step(
            m.scenario.item(state.stories[0].item_id),
            12,
            start=state.stories[0].start,
            plate=False,
            room=band_height,
        ),
        # A wide band rarely has room for a full-width plate. The picture prints
        # inside the band's columns at its own size instead.
        plate=False,
        # A page carries one event. The pair below the band stays quiet.
        allow_quote=True,
    )
    if band is None:
        return None
    regions = [band]
    stories = list(state.stories)
    rest = _rest(m, state.stories[0], band)
    stories = [rest, *stories[1:]] if rest else stories[1:]

    below = band.bottom + 1
    pair_height = max(4, limit - below)
    taken = {region.part.item_id for region in regions}
    for col in (0, 6):
        part = next((part for part in stories if part.item_id not in taken), None)
        if part is None:
            break
        region = _take(
            m,
            state,
            part,
            span=6,
            role=part.role if part.part > 1 else "story",
            layout="quiet-measure",
            slot="left" if col == 0 else "right",
            row=below,
            limit=below + pair_height,
            col=col,
            step="story",
            allow_quote=False,
        )
        if region is None:
            break
        regions.append(region)
        part_rest = _rest(m, part, region)
        remaining = [item for item in stories if item is not part]
        stories = [part_rest, *remaining] if part_rest else remaining
    if len(regions) < 2:
        return None
    bar, briefs = _brief_bar(
        m, state, row=max(region.bottom for region in regions) + 1, limit=limit
    )
    return Draft("stacked-bands", (*regions, *bar), tuple(stories), briefs)


def picture_column(m: Measure, state: PageState) -> Draft | None:
    """A picture holds a column of its own, the story runs beside it."""
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part > 1 or head.start != 0:
        return None
    item = m.scenario.item(head.item_id)
    plate_at = m.plate_index(item)
    if plate_at is None:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    plate_span = 4
    text_span = 8
    text = _take(
        m,
        state,
        Pending(item_id=head.item_id, start=plate_at + 1, role=head.role, part=1),
        span=text_span,
        role="story",
        layout="dense-columns",
        slot="text",
        row=top,
        limit=cap,
        col=plate_span,
        plate=False,
        minimum=1,
        step=m.headline_step(item, text_span, start=plate_at + 1, plate=False, room=cap - top),
    )
    if text is None:
        return None
    caption = str(item.body[plate_at].get("caption") or "")
    picture_rows = min(
        m.rows(item, plate_span, "plate", plate_at, plate=True)[0],
        PICTURE_ROWS_CAP,
    )
    # A picture with the pixels to survive the crop runs the height of the lead it
    # opens: the front page of a picture issue is its loudest page, and the picture
    # filling the column is what "earns its space" means. A small picture keeps its
    # own box, because cropping 600 px across a tall column is the upscale rule 5
    # forbids.
    earned = (item.image_width or 0) >= 900
    # `docs/paper-page-design.md` rule 5, amended: a picture that is a page's one
    # gesture may spend up to half the sheet. A lead of 24 rows on a 39-row page is
    # more than that, so the plate takes the lead's height *or* the budget,
    # whichever is smaller, and the sheet stays a page rather than a poster.
    budget = m.capacity_for(state.number) // 2
    plate_rows = (
        min(text.rows, budget)
        if earned
        else min(text.rows, picture_rows + m.caption_rows(caption, plate_span))
    )
    plate = Region(
        slot="plate",
        role="plate",
        layout="plate",
        span=plate_span,
        row=top,
        rows=plate_rows,
        part=Part(item_id=item.id, start=plate_at, end=plate_at),
        col=0,
        type_role="plate",
        caption=caption or None,
    )
    rest = _rest(m, head, text)
    stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
    return Draft("picture-column", (plate, text), tuple(stories), state.briefs)


def quiet_close(m: Measure, state: PageState) -> Draft | None:
    """The section closes on one story, with briefs answering from the rail.

    A page that starts fresh when only one story and a few briefs remain leaves
    the foot empty. The close device spends the material it has: the story holds
    the measure it needs, and the briefs sit beside it. It never opens a section;
    it is only for the end.
    """
    if state.first or not state.stories or len(state.stories) > 2:
        return None
    head = state.stories[0]
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    # A continuation is alone on its page, so it takes the measure and the briefs
    # go across the foot rather than beside it.
    span = 12 if (head.part > 1 or not state.briefs) else 6
    primary = _take(
        m,
        state,
        Pending(item_id=head.item_id, start=head.start, role=head.role, part=head.part),
        span=span,
        role="story" if head.part == 1 else "continuation",
        layout="quiet-measure",
        slot="primary",
        row=top,
        limit=cap,
        minimum=1,
        step="story" if head.part > 1 else "feature",
    )
    if primary is None:
        return None
    if span == 12:
        bar, briefs = _brief_bar(m, state, row=primary.bottom + 1, limit=cap)
    else:
        bar, briefs = _briefs(
            m,
            state,
            span=12 - span,
            slot="rail",
            row=top,
            limit=cap,
            most=4,
            col=span,
        )
    rest = _rest(m, head, primary)
    stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
    return Draft("quiet-close", (primary, *bar), tuple(stories), briefs)


def quiet_sheet(m: Measure, state: PageState) -> Draft | None:
    """A page left with little material becomes the edition's quiet page.

    A page that holds one short story and a sheet of air is not proof that the
    page before it ran out. Given the room, the paper can do what no other page
    affords: one wide measure, the headline a step up, the picture printed inside
    the type as a plate, and a credit set in the margin. The page is deliberate,
    and the reader meets a paper that knows what to do with silence.

    It refuses pages with real material on them, so it cannot become the device
    that hides an over-split story.
    """
    if state.first or not state.stories or len(state.stories) > 2:
        return None
    head = state.stories[0]
    item = m.scenario.item(head.item_id)
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    room = cap - top
    plate = head.part == 1
    step = m.headline_step(
        item, 12, allowed=("lead", "feature", "story"), start=head.start, plate=plate, room=room
    )
    left = sum(
        sum(m.rows(item, 12, part.role, part.start, plate=part.part == 1, step=step))
        for part in state.stories
        if part.item_id == head.item_id
    ) + sum(
        sum(m.rows(m.scenario.item(part.item_id), 12, part.role, part.start, plate=False))
        for part in state.stories
        if part.item_id != head.item_id
    )
    if left > room // 2:
        # Half a sheet or more: another device must fill it. This page is not quiet,
        # it is unfinished.
        return None
    primary = _take(
        m,
        state,
        head,
        span=12,
        role="story" if head.part == 1 else "continuation",
        layout="type-led",
        slot="primary",
        row=top,
        limit=cap,
        minimum=1,
        plate=plate,
        step=step,
        note=_credit(item),
        allow_quote=True,
    )
    if primary is None:
        return None
    bar, briefs = _brief_bar(m, state, row=primary.bottom + 1, limit=cap)
    rest = _rest(m, head, primary)
    stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
    return Draft("quiet-sheet", (primary, *bar), tuple(stories), briefs)


def catch_up(m: Measure, state: PageState) -> Draft | None:
    """A page of continuations: the head at the measure, the next story below it.

    When the material left is two continuations, no other device can print it: a
    continuation takes the full measure and the page has no briefs. The page is a
    catch-up page, and nothing on it competes, because each block is the rest of a
    story the reader already started (`rules.facts` says the same).
    """
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part == 1:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    regions: list[Region] = []
    stories = list(state.stories)
    row = top
    for part in state.stories[:3]:
        region = _take(
            m,
            state,
            part,
            span=12,
            role=part.role if part.part > 1 else "story",
            layout="quiet-measure",
            slot="primary" if not regions else "second",
            row=row,
            limit=cap,
            minimum=1,
            step="story" if part.part > 1 else "feature",
            allow_quote=not regions,
        )
        if region is None:
            break
        regions.append(region)
        rest = _rest(m, part, region)
        if rest:
            stories = [rest, *[p for p in stories if p is not part]]
        else:
            stories = [p for p in stories if p is not part]
        row = region.bottom + 1
    if not regions:
        return None
    return Draft("catch-up", tuple(regions), tuple(stories), state.briefs)


def brief_bar(m: Measure, state: PageState) -> Draft | None:
    """Only briefs remain: they print across the foot, never clipped.

    Two per row where a brief prints whole at six columns; one per row at the full
    measure when it does not. This is the correct page for leftover briefs, not a
    degradation, so it is a device in the catalogue and not part of the fallback.
    """
    if state.stories or not state.briefs:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    bar, briefs = _brief_bar(m, state, row=top, limit=cap)
    if not bar:
        bar, briefs = _brief_rows(m, state, span=12, row=top, limit=cap)
    if not bar:
        return None
    return Draft("brief-bar", bar, (), briefs)


def any_page(m: Measure, state: PageState) -> Draft | None:
    """Whatever is left prints, and the page keeps filling until nothing else fits.

    The last resort used to print one story and stop, which is how a page came out
    with a five-row tail and thirty-two rows of paper. A fallback is still a page:
    the head prints, then the next story, then the next, and only then does the foot
    go to briefs. It takes any kind of material — a long read's tail, a two-block
    notice, a video whose panel could not fit — and it prints whole blocks, so
    nothing it takes can be clipped.
    """
    if not state.stories and not state.briefs:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    row = top
    regions: list[Region] = []
    stories = list(state.stories)
    briefs = state.briefs
    while stories and row < cap:
        head = stories[0]
        continuing = head.part > 1 or head.role == "continuation"
        region = None
        for span in (12, 8, 6, 4):
            region = _take(
                m,
                state,
                head,
                span=span,
                role="continuation" if continuing else "story",
                layout="committed" if continuing else "dense-columns",
                slot="primary" if not regions else "below",
                row=row,
                limit=cap,
                minimum=1,
                step="story",
                allow_quote=False,
            )
            if region is not None:
                break
        if region is None:
            break
        regions.append(region)
        row = region.bottom + 1
        rest = _rest(m, head, region)
        stories = [rest, *stories[1:]] if rest else stories[1:]
    if row < cap and state.briefs:
        bar, briefs = _brief_bar(m, state, row=row, limit=cap)
        regions.extend(bar)
    if not regions:
        return None
    return Draft(FALLBACK_DEVICE, tuple(regions), tuple(stories), briefs)


PHOTO_BAND_PICTURES = 3
"""Pictures across a photo band. Three at four columns each hold the measure."""


def photo_band(m: Measure, state: PageState) -> Draft | None:
    """A band of pictures across the page, the story's text beneath it.

    A real long read carries ten pictures. Printed one to a page they cost ten
    pages of a fourteen-page paper, and printed inside the text run they break the
    measure every few paragraphs. A photo band gives the first pictures a row of
    their own — three across, each with the paragraph that follows it as its
    caption — and the text continues underneath at the measure.

    The band prints a contiguous run of blocks, so coverage holds: a picture
    becomes a tile, a paragraph becomes a caption, and nothing is skipped.
    """
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part > 1:
        return None
    item = m.scenario.item(head.item_id)
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    taken = _band_blocks(item, head.start)
    pictures = sum(1 for index in taken if item.body[index].get("kind") == "image")
    if pictures < 2:
        return None
    captions = len(taken) - pictures
    rows = tile_rows(m, 4, PHOTO_BAND_PICTURES) + captions
    if top + rows + 2 > cap:
        return None
    band = Region(
        slot="band",
        role="photo-band",
        layout="band-tiles",
        span=12,
        row=top,
        rows=rows,
        part=Part(item_id=item.id, start=taken[0], end=taken[-1]),
        type_role="feature",
    )
    regions = [band]
    stories = list(state.stories)
    after = taken[-1] + 1
    if after < len(item.body):
        text = _take(
            m,
            state,
            Pending(item_id=head.item_id, start=after, role=head.role, part=head.part),
            span=12,
            role="continuation" if head.part > 1 else "story",
            layout="committed" if head.part > 1 else "dense-columns",
            slot="text",
            row=band.bottom + 1,
            limit=cap,
            minimum=1,
            step="story" if head.part > 1 else "feature",
            allow_quote=False,
        )
        if text is not None:
            regions.append(text)
            rest = _rest(m, head, text)
            stories = [rest, *stories[1:]] if rest else stories[1:]
        else:
            stories = [
                Pending(
                    item_id=item.id,
                    start=after,
                    role="continuation",
                    part=head.part + 1,
                    section=head.section,
                ),
                *stories[1:],
            ]
    else:
        stories = stories[1:]
    return Draft("photo-band", tuple(regions), tuple(stories), state.briefs)


def _band_blocks(item: Item, start: int) -> list[int]:
    """The contiguous run of blocks a photo band prints: pictures and captions."""
    taken: list[int] = []
    pictures = 0
    index = start
    while index < len(item.body) and pictures < PHOTO_BAND_PICTURES:
        kind = item.body[index].get("kind")
        if kind == "image":
            pictures += 1
        elif kind not in {"paragraph", "heading"}:
            break
        taken.append(index)
        index += 1
        # A caption belongs to the picture it follows, and no more than two.
        if kind == "image" and index < len(item.body):
            captions = 0
            while (
                captions < 2
                and index < len(item.body)
                and item.body[index].get("kind") == "paragraph"
            ):
                taken.append(index)
                index += 1
                captions += 1
    return taken


# --- panels: material printed as one unit, not as a story ---------------

TILE_ASPECT_NUM, TILE_ASPECT_DEN = 3, 2
"""A panel tile is a 3:2 plate, cropped. The same box a lead plate uses."""

PANEL_GAP_ROWS = 1
"""Two rows of air between the panel header and its tiles."""


def _tile_width_px(m: Measure, span: int, across: int) -> int:
    """The width a tile prints at, from the same grid the page uses."""
    return max(1, (m.block_px(span) - (across - 1) * m.geometry.gutter_px) // across)


def tile_rows(m: Measure, span: int, across: int = 3) -> int:
    """Rows one row of tiles costs: the picture box plus its label line."""
    width = _tile_width_px(m, span, across)
    height = width * TILE_ASPECT_DEN // TILE_ASPECT_NUM
    return math.ceil(height / m.leading_px) + 1


PANEL_BESIDE_ROWS = 14
"""Rows a panel needs before a column can sit beside it.

A six-row chart at eight columns with a story beside it at four left an eight-column
hole under the chart, twenty-three rows deep: the block of air under the numbers
that the owner saw and could not explain. A band lower than this takes the measure
and the story starts beneath it."""


def _panel_page(m: Measure, state: PageState, panel: Region, device: str) -> Draft | None:
    """A panel is a band on a page, not a page of its own.

    `docs/paper-page-design.md`: "An inside page can give a panel the width it
    needs." A page that printed only the panel closed twenty-four rows short of
    the foot while stories were still queued, so the page carries the panel above
    and the next story beneath it, or briefs across the foot when the panel is
    narrow.
    """
    if panel.span < 12 and panel.rows < PANEL_BESIDE_ROWS:
        panel = replace(panel, span=12)
    top = panel.bottom + PANEL_GAP_ROWS
    cap = m.capacity_for(state.number)
    regions = [panel]
    stories = list(state.stories[1:])
    briefs = state.briefs
    if top < cap:
        # A continuation under a panel competes with nothing: the panel is a
        # picture, not a second entry point.
        head = next(iter(stories), None)
        if head is not None:
            body = _take(
                m,
                state,
                head,
                span=12 - panel.span if panel.span < 12 else 12,
                role=head.role if head.part > 1 else "story",
                layout="dense-columns",
                slot="story",
                row=top,
                limit=cap,
                minimum=1,
                step="story",
                col=panel.span if panel.span < 12 else 0,
                allow_quote=False,
            )
            if body is not None:
                regions.append(body)
                rest = _rest(m, head, body)
                others = [part for part in stories if part is not head]
                stories = [rest, *others] if rest else others
    foot = max(region.bottom for region in regions) + 1
    if foot < cap:
        bar, briefs = _brief_bar(m, state, row=foot, limit=cap)
        regions.extend(bar)
    return Draft(device, tuple(regions), tuple(stories), briefs)


def picture_panel(m: Measure, state: PageState) -> Draft | None:
    """A picture story printed as a panel: a header, then its pictures as tiles.

    The panel is not a summary. Every block of the item prints, in reading order:
    a picture becomes a tile, a paragraph becomes a label under the tile row. The
    header states how many tiles the panel prints, so the page never implies more
    than it shows. `docs/paper-page-design.md` §"The page model" — panel.
    """
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part > 1 or head.start != 0:
        return None
    item = m.scenario.item(head.item_id)
    pictures = [b for b in item.body if b.get("kind") == "image"]
    words = [b for b in item.body if b.get("kind") in {"paragraph", "heading"}]
    if not pictures or not words:
        return None
    across = 3
    span = 12
    rows = tile_rows(m, span, across) * math.ceil(len(pictures) / across)
    rows += len(words)
    top = m.top_rows(state.number)
    if top + rows + PANEL_GAP_ROWS > m.capacity_for(state.number):
        return None
    region = Region(
        slot="panel",
        role="panel",
        layout="tiles",
        span=span,
        row=top,
        rows=rows,
        part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
        type_role="feature",
        caption=item.title,
    )
    return _panel_page(m, state, region, "picture-panel")


def chart_panel(m: Measure, state: PageState) -> Draft | None:
    """A data report printed as a chart panel: its own figures, drawn as bars.

    A report whose body states numbers gets a panel that draws them, with the
    sentence that states each figure beneath the bar. The values are the item's
    own; the panel invents no data. A report with fewer than two figures prints as
    a story instead.
    """
    if state.first or not state.stories:
        return None
    head = state.stories[0]
    if head.part > 1 or head.start != 0:
        return None
    item = m.scenario.item(head.item_id)
    figures: tuple[Figure, ...] = tuple(figures_all(item))
    if len(figures) < 2:
        return None
    # A chart panel draws bars, not prose. Claiming a report that argues in
    # sentences printed the bars and dropped the argument: the round-trip check in
    # tests/test_rendered_content.py caught it, which is exactly what it is for.
    # An item with body prose prints as a story instead.
    if any(block.get("kind") in {"paragraph", "quote"} for block in item.body):
        return None
    span = 8
    rows = len(figures) * 2 + 2
    top = m.top_rows(state.number)
    if top + rows > m.capacity_for(state.number):
        return None
    region = Region(
        slot="panel",
        role="panel",
        layout="bars",
        span=span,
        row=top,
        rows=rows,
        part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
        type_role="feature",
        caption=item.title,
    )
    return _panel_page(m, state, region, "chart-panel")


PANEL_TILE_LIMIT = 5
"""Tiles a media panel prints. The header states how many of how many."""


def _duration(seconds: int | None) -> str:
    """A duration as a reader reads it: 4:31, or 1:04:00 for an hour."""
    if not seconds:
        return ""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def media_panel(m: Measure, state: PageState) -> Draft | None:
    """Video or audio printed as a panel: a header, a row of tiles, a count.

    `docs/paper-page-design.md` rule 8: a panel holds items of one kind, up to a
    per-block maximum, and its header states how many it prints. A tile is the
    picture plus its duration, and it carries no per-item text: the title, source
    and play affordance live in the article view, so a plugin cannot clutter the
    page. Each tile is one item, so a panel and a story cannot both hold it.
    """
    if not state.stories:
        return None
    kind = m.scenario.item(state.stories[0].item_id).kind
    if kind not in {"video", "audio"}:
        return None
    usable: list[Pending] = []
    for part in state.stories:
        if m.scenario.item(part.item_id).kind != kind or part.part > 1:
            break
        usable.append(part)
        if len(usable) >= PANEL_TILE_LIMIT:
            break
    if not usable:
        return None
    top = m.top_rows(state.number)
    cap = m.capacity_for(state.number)
    across = min(3, len(usable))
    tile = tile_rows(m, 12, across)
    header = 1
    if top + header + tile > cap:
        return None
    width = max(1, 12 // across)
    regions: list[Region] = []
    for index, part in enumerate(usable):
        item = m.scenario.item(part.item_id)
        regions.append(
            Region(
                slot="tile",
                role="tile",
                layout="tile",
                span=width,
                row=top + header,
                rows=tile,
                part=Part(item_id=item.id, start=0, end=len(item.body) - 1),
                col=index * width,
                type_role="brief",
                caption=_duration(item.duration_s),
            )
        )
    head = Label(
        section=f"{kind.upper()} \u00b7 {len(usable)} of {len(state.stories)}",
        row=top,
        rows=header,
        kind="panel",
    )
    stories = tuple(part for part in state.stories if part not in usable)
    draft = Draft("media-panel", tuple(regions), stories, state.briefs, labels=(head,))
    # The rest of the sheet carries the paper's own material, never an empty band.
    return _fill_below(m, draft, state, row=top + header + tile)


def _fill_below(m: Measure, draft: Draft, state: PageState, *, row: int) -> Draft:
    """Fill the rows under a panel with the next story, or briefs across the foot."""
    cap = m.capacity_for(state.number)
    if row >= cap:
        return draft
    regions = list(draft.regions)
    stories = list(draft.stories)
    head = next((part for part in stories if part.part == 1), None)
    if head is not None:
        region = _take(
            m,
            state,
            head,
            span=12,
            role="story",
            layout="dense-columns",
            slot="below",
            row=row,
            limit=cap,
            minimum=1,
            step="story",
            allow_quote=False,
        )
        if region is not None:
            regions.append(region)
            rest = _rest(m, head, region)
            others = [part for part in stories if part is not head]
            stories = [rest, *others] if rest else others
    foot = max(region.bottom for region in regions)
    if foot < cap:
        bar, briefs = _brief_bar(m, state, row=foot + 1, limit=cap)
        if bar:
            regions.extend(bar)
            return replace(draft, regions=tuple(regions), stories=tuple(stories), briefs=briefs)
    return replace(draft, regions=tuple(regions), stories=tuple(stories))


def _media_tail(m: Measure, state: PageState, *, row: int, room: int) -> Draft | None:
    """A media department opening on the foot of another department's sheet."""
    head = state.stories[0]
    kind = m.scenario.item(head.item_id).kind
    usable: list[Pending] = []
    for part in state.stories:
        if m.scenario.item(part.item_id).kind != kind or part.part > 1:
            break
        usable.append(part)
    across = min(3, len(usable))
    tile = tile_rows(m, 12, across)
    if room < 1 + tile:
        return None
    width = max(1, 12 // across)
    regions = [
        Region(
            slot="tile",
            role="tile",
            layout="tile",
            span=width,
            row=row + 1,
            rows=tile,
            part=Part(
                item_id=part.item_id,
                start=0,
                end=len(m.scenario.item(part.item_id).body) - 1,
            ),
            col=index * width,
            type_role="brief",
            caption=_duration(m.scenario.item(part.item_id).duration_s),
        )
        for index, part in enumerate(usable)
    ]
    label = Label(
        section=f"{kind.upper()} \u00b7 {len(usable)} of {len(state.stories)}",
        row=row,
        rows=1,
        kind="panel",
    )
    rest = tuple(part for part in state.stories if part not in usable)
    draft = Draft("department-open", tuple(regions), rest, state.briefs, labels=(label,))
    return draft


def department_tail(m: Measure, state: PageState, *, row: int, limit: int) -> Draft | None:
    """Open a department at the foot of a sheet another department left short.

    `docs/paper-page-design.md` §"The page model" says a section that ends a sheet
    short shares it with the next, which starts below it under a two-row
    department label (ADR-0018). This is that opening: the label, then as much of
    the new department's first story as the foot holds — a real start, not a
    scrap — or a brief row when the department is briefs only.

    The label costs `BAND_ROWS` of the room offered. A tail that cannot pay for
    the label and a start returns nothing, and the department opens on its own
    sheet instead.
    """
    room = min(limit, m.capacity_for(state.number)) - row - BAND_ROWS
    if room <= 0:
        return None
    start = row + BAND_ROWS
    if state.stories and m.scenario.item(state.stories[0].item_id).kind in {"video", "audio"}:
        # A department that opens with media opens with its panel, even on a tail.
        # Refusing the tail cost twenty rows of paper: the panel needs a header and
        # one row of tiles, which is nine rows, and a tail of twenty holds it.
        return _media_tail(m, state, row=start, room=room)
    if state.stories:
        head = state.stories[0]
        region = _take(
            m,
            state,
            head,
            span=12,
            role=head.role,
            layout="department",
            slot="department",
            row=start,
            limit=start + room,
            minimum=1,
            allow_quote=False,
        )
        if region is None:
            if state.briefs:
                bar, briefs = _brief_bar(m, state, row=start, limit=start + room)
                if bar:
                    return Draft("department-open", bar, (), briefs)
            return None
        rest = _rest(m, head, region)
        stories = (rest, *state.stories[1:]) if rest else state.stories[1:]
        return Draft("department-open", (region,), tuple(stories), state.briefs)
    if state.briefs:
        bar, briefs = _brief_bar(m, state, row=start, limit=start + room)
        if not bar:
            return None
        return Draft("department-open", bar, (), briefs)
    return None


@dataclass(frozen=True, slots=True)
class Device:
    """One page composition, declared once.

    The planner, the study sheet and the drawing all read this record, so a new
    device is one entry here plus one drawing function for its layout. Nothing
    else changes, and a device cannot exist without a layout to draw it.
    """

    name: str
    label: str
    compose: Callable[[Measure, PageState], Draft | None]
    layouts: tuple[str, ...]
    """The drawing treatments this device uses. The drawing must know each one."""


@dataclass(frozen=True, slots=True)
class TailDevice:
    """A composition for the foot of a page another department left short.

    A tail is not a page device: it needs to be told the row it starts at and the
    row it must stop by. Declared the same way, so the drawing and the labels
    still come from one record.
    """

    name: str
    label: str
    compose: Callable[..., Draft | None]
    layouts: tuple[str, ...]


DEVICES: tuple[Device, ...] = (
    Device(
        "opening-pair",
        "a plate and its title share the opening, answered by a rail",
        opening_pair,
        ("plate", "feature-pair"),
    ),
    Device(
        "text-led",
        "the title carries the opening, a rail answers",
        text_led,
        ("type-led", "brief"),
    ),
    Device(
        "primary-rail",
        "one story holds the measure, briefs sit in the rail",
        primary_rail,
        ("primary-rail", "brief", "dense-columns"),
    ),
    Device(
        "stacked-bands",
        "a band story, two stories beneath, briefs across the foot",
        stacked_bands,
        ("dense-columns", "quiet-measure", "brief"),
    ),
    Device(
        "picture-column",
        "a picture holds a column of its own, the story runs beside it",
        picture_column,
        ("plate", "picture-column"),
    ),
    Device(
        "quiet-close",
        "the section closes on one story, briefs answering from the rail",
        quiet_close,
        ("quiet-measure", "brief"),
    ),
    Device(
        "quiet-sheet",
        "one story given the whole sheet: a wide measure, a plate, a margin credit",
        quiet_sheet,
        ("type-led", "brief"),
    ),
    Device(
        "catch-up",
        "a page of continuations, stacked at the full measure",
        catch_up,
        ("quiet-measure",),
    ),
    Device(
        "any-page",
        "whatever is left prints, and the page keeps filling",
        any_page,
        ("dense-columns", "committed", "brief"),
    ),
    Device(
        "media-panel",
        "video or audio as a panel: a header, tiles, a count",
        media_panel,
        ("tile", "brief"),
    ),
    Device(
        "photo-band",
        "pictures across the top of the page, the story's text beneath",
        photo_band,
        ("band-tiles", "dense-columns", "committed"),
    ),
    Device(
        "picture-panel",
        "a picture story printed as one panel of tiles",
        picture_panel,
        ("tiles",),
    ),
    Device(
        "chart-panel",
        "a data report printed as a chart of its own figures",
        chart_panel,
        ("bars",),
    ),
    Device(
        "brief-bar",
        "briefs alone: two across the foot, never clipped",
        brief_bar,
        ("brief",),
    ),
)

TAILS: tuple[TailDevice, ...] = (
    TailDevice(
        "department-open",
        "a department opens on a sheet the last one ended short of",
        department_tail,
        ("department", "brief"),
    ),
)

DEVICE_LABELS = {
    **{device.name: device.label for device in DEVICES},
    FALLBACK_DEVICE: "no curated device fits; the page fills with whatever is left",
    REMAINDER_DEVICE: "the tail of the issue, at the narrowest step",
    **{tail.name: tail.label for tail in TAILS},
}

__all__ = [
    "BAND_ROWS",
    "DEVICES",
    "DEVICE_LABELS",
    "FALLBACK_DEVICE",
    "PANEL_GAP_ROWS",
    "REMAINDER_DEVICE",
    "TAILS",
    "TILE_ASPECT_DEN",
    "TILE_ASPECT_NUM",
    "Draft",
    "PageState",
    "Pending",
    "catch_up",
    "chart_panel",
    "close_foot",
    "department_tail",
    "last_resort",
    "media_panel",
    "opening_pair",
    "photo_band",
    "picture_column",
    "picture_panel",
    "primary_rail",
    "quiet_close",
    "stacked_bands",
    "text_led",
    "tile_rows",
]
