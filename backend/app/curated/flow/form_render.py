"""Draw one selected form from its route, its marks and the facts it names.

The editor owns the route and the art direction; this module owns only the geometry a
frame needs. No form is named here: every number comes from the route's rung, the
style's form tokens and the frame. `Primitive.type` stays closed and the reader still
draws only what the plan states (ADR-0088 amendment 15 §2).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import FactPath, RouteSelection
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef, TextLine
from app.curated.contracts.style import Frame, Style

from .form_compose import selected_recipe
from .form_marks import compile_form_marks, validate_form_marks

#: A line is measured conservatively: the plan is never allowed to overstate its width.
CHAR_WIDTH_SHARE = 0.72
#: Room the folio needs below the lowest band, in pixels.
FOLIO_ROOM_PX = 26


def will_render_form(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
) -> bool:
    """Whether this day's route still uses the legacy whole-paper drawer.

    A route with a recipe contributes page sources inside composition. It must not
    reach this overwrite: More and the colophon were counted before it ran.
    """
    if selected_recipe(editorial, style, facts) is not None:
        return False
    route = editorial.art.route
    if route is None or not any(
        form.route_id == route.route_id for form in editorial.art.forms
    ):
        return False
    if not any(frame.frame_id == frame_id for frame in style.frames):
        return False
    return bool(_entries(route, editorial, facts))


def render_form(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> PagePlan:
    """Replace the routed department's pages with the form the editor selected.

    A day without a route keeps the paper untouched. A routed day keeps the plan's
    palette, provenance and contract; only the pages the route owns are redrawn.
    """
    if not will_render_form(editorial, facts, style, plan.frame_id):
        return plan
    route = editorial.art.route
    if route is None:  # pragma: no cover - `will_render_form` just proved otherwise
        return plan
    direction = next(
        form for form in editorial.art.forms if form.route_id == route.route_id
    )
    frame = next(f for f in style.frames if f.frame_id == plan.frame_id)
    entries = _entries(route, editorial, facts)
    pages = _pages(plan, frame, route, direction, entries, style)
    marked = []
    for page in pages:
        primitives = compile_form_marks(
            direction, page.primitives, facts, ground=plan.palette.paper
        )
        validate_form_marks(primitives)
        marked.append(page.model_copy(update={"primitives": primitives}))
    return plan.model_copy(
        update={
            "pages": marked,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in marked
                for index in range(len(page.primitives))
            ],
        }
    )


def _entries(
    route: RouteSelection, editorial: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> list[Entry]:
    """The day's stated entries, in the rung's own sort order."""
    ids = {feature.item_id for feature in editorial.features}
    ids.update(item for group in editorial.rundown for item in group.item_ids)
    rows = [
        entry
        for item_id, item in facts.items()
        if (not ids or item_id in ids) and item.shape == route.shape
        for entry in item.entries
    ]
    for path in reversed(route.band_sort):
        rows.sort(key=lambda entry: _sort_key(entry, path))
    return rows


def _sort_key(entry: Entry, path: FactPath) -> tuple[int, str]:
    """Sort by a stated, allowlisted typed value; absence sorts last, never first."""
    value = getattr(entry, path.partition(".")[2], None)
    if value is None:
        return (1, "")
    return (0, value.isoformat() if isinstance(value, (date, datetime)) else str(value))


def _pages(
    plan: PagePlan,
    frame: Frame,
    route: RouteSelection,
    direction: FormDirection,
    entries: Sequence[Entry],
    style: Style,
) -> list[Page]:
    """One page per batch the frame can seat at the rung's own band floor."""
    floor = max(1, route.floor_px.get("band", 120))
    room = frame.height_px - frame.margin_top_px - frame.folio_bottom_px - FOLIO_ROOM_PX
    # Greedy packing from the band's own floor and its stated title: a crowded
    # wall gets fewer bands per page, never a squeezed title (method §6).
    batches: list[Sequence[Entry]] = []
    batch: list[Entry] = []
    used = 0
    for entry in entries:
        need = _required(entry, frame, route, floor)
        if batch and used + need > room:
            batches.append(tuple(batch))
            batch, used = [], 0
        batch.append(entry)
        used += need
    if batch:
        batches.append(tuple(batch))
    template = plan.pages[0]
    return [
        Page(
            n=index + 1,
            role="body",
            section=template.section,
            slack_px=template.slack_px,
            primitives=_band(frame, route, direction, batch, style, index + 1, len(batches)),
            air=index == 0,
            finding=template.finding,
        )
        for index, batch in enumerate(batches)
    ]


def _band(
    frame: Frame,
    route: RouteSelection,
    direction: FormDirection,
    entries: Sequence[Entry],
    style: Style,
    number: int,
    total: int,
) -> list[Primitive]:
    """One batch of bands: a picture, a fitted crossing numeral, a title and its label."""
    floor = max(1, route.floor_px.get("band", 120))
    room = frame.height_px - frame.margin_top_px - frame.folio_bottom_px - FOLIO_ROOM_PX
    weights = [
        _required(entry, frame, route, floor) + (floor if index == 0 else 0)
        for index, entry in enumerate(entries)
    ]
    weight_sum = sum(weights)
    heights = [weight * room / weight_sum for weight in weights]
    margin = frame.margin_left_px
    width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    numeral_floor = int(direction.scale.floor_px.get("numeral", 30))
    title_floor = max(12, int(route.floor_px.get("title", 16)))
    kicker = _kicker(direction, style)
    primitives: list[Primitive] = []
    y = frame.margin_top_px
    for index, (entry, height) in enumerate(zip(entries, heights, strict=True)):
        picture = entry.picture
        dense = route.entries > 8
        ratio = (0.44 if dense else 0.50) if index == 0 else (0.40 if dense else 0.46)
        picture_w = int(width * ratio)
        band_top = int(y)
        # The band's own ground is a full-height plane, not leftover paper. It
        # is a rule primitive (an existing type) and fixes the dead strip.
        primitives.append(
            Primitive(
                type="rule",
                role="rule",
                x_px=0,
                y_px=band_top,
                w_px=frame.width_px,
                h_px=max(8, int(height)),
                tone="ink",
                lines=[],
                group_id=f"band:{entry.entry_id}:field",
            )
        )
        if picture is not None and picture.url and not picture.missing:
            # The plan never draws a picture larger than the pixels the source stated.
            picture_h = max(8, int(height) - 8)
            if picture.px_w is not None:
                picture_w = min(picture_w, picture.px_w)
            if picture.px_h is not None:
                picture_h = min(picture_h, picture.px_h)
            primitives.append(
                Primitive(
                    type="picture",
                    role="picture",
                    x_px=margin,
                    y_px=band_top,
                    w_px=picture_w,
                    h_px=picture_h,
                    src=picture.url,
                    alt=picture.label or entry.series or "",
                    credit=picture.credit,
                    picture_item_id=entry.entry_id,
                    group_id=f"band:{entry.entry_id}",
                )
            )
        # The numeral is the one hard edge: fitted to this frame, never cropped by
        # it and never covering the title. The same rule holds on every device.
        gutter = max(66, int(frame.width_px * (0.19 if route.entries > 8 else 0.13)))
        text_x = margin + picture_w + gutter
        numeral_h = min(
            int(height * 0.72), max(numeral_floor * 2, int(frame.width_px * 0.20))
        )
        # Two levels only: the crossing is monumental; the other episodes are
        # accents, never a second shout (method §12, §13 step 6).
        if index > 0:
            numeral_h = max(numeral_floor, int(numeral_h * 0.62))
        numeral_w = min(int(frame.width_px * 0.50), int(numeral_h * 1.22),
                        max(numeral_floor * 2, text_x - margin - 10))
        numeral_x = text_x - numeral_w - 14
        primitives.append(
            Primitive(
                type="text",
                role="numeral",
                x_px=max(0, numeral_x),
                y_px=band_top,
                w_px=numeral_w,
                h_px=numeral_h,
                cut="fraunces-600-opsz96",
                size_px=min(320, numeral_h),
                line_px=min(320, numeral_h),
                lines=[TextLine(text=f"{entry.episode:02d}", width_px=int(numeral_w * 0.9))]
                if entry.episode is not None
                else [],
                src=picture.url if picture is not None and picture.url else None,
                item_id=entry.entry_id,
                tone="chalk",
                group_id=f"band:{entry.entry_id}:numeral",
            )
        )
        text_w = max(12, frame.width_px - text_x - frame.margin_right_px)
        title_size = max(
            title_floor, min(title_floor + 4, int(height / 8), text_w // 9)
        )
        title_lines = _lines(entry.series or "", text_w, title_size)
        title_line_px = title_size + 10
        title_h = len(title_lines) * title_line_px
        meta_y = band_top + 4 + title_h + 6
        primitives.append(
            Primitive(
                type="text",
                role="title",
                x_px=text_x,
                y_px=band_top + 4,
                w_px=text_w,
                h_px=title_h,
                cut="fraunces-600-opsz44",
                size_px=title_size,
                line_px=title_line_px,
                lines=title_lines,
                item_id=entry.entry_id,
                tone="chalk",
                group_id=f"band:{entry.entry_id}:title",
            )
        )
        primitives.append(
            Primitive(
                type="text",
                role="label",
                x_px=text_x,
                y_px=meta_y,
                w_px=text_w,
                h_px=18,
                cut="newsreader-400-opsz16",
                size_px=11,
                line_px=14,
                lines=[TextLine(text=_meta(entry), width_px=min(text_w, 140))],
                item_id=entry.entry_id,
                tone="chalk",
                group_id=f"band:{entry.entry_id}:meta",
            )
        )
        if kicker is not None and meta_y + 44 <= band_top + height:
            primitives.append(
                Primitive(
                    type="rule",
                    role="rule",
                    x_px=text_x,
                    y_px=meta_y + 24,
                    w_px=min(text_w, 34),
                    h_px=2,
                    lines=[],
                    group_id=f"band:{entry.entry_id}:kicker",
                )
            )
            primitives.append(
                Primitive(
                    type="text",
                    role="label",
                    x_px=text_x,
                    y_px=meta_y + 30,
                    w_px=text_w,
                    h_px=14,
                    cut="newsreader-400-opsz16",
                    size_px=10,
                    line_px=12,
                    caps=True,
                    lines=[TextLine(text=kicker, width_px=min(text_w, 90))],
                    tone="chalk",
                    group_id=f"band:{entry.entry_id}:kicker-label",
                )
            )
        y += height
    primitives.append(
        Primitive(
            type="text",
            role="folio",
            x_px=margin,
            y_px=frame.height_px - frame.folio_bottom_px - 12,
            w_px=width,
            h_px=12,
            cut="newsreader-400-opsz16",
            size_px=10,
            line_px=12,
            lines=[TextLine(text=f"{route.desk_id} · {number} / {total}", width_px=90)],
        )
    )
    return primitives


def _required(entry: Entry, frame: Frame, route: RouteSelection, floor: int) -> int:
    """The room one band needs for its title, meta and rule at this frame's scale."""
    width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    gutter = max(66, int(frame.width_px * (0.19 if route.entries > 8 else 0.13)))
    ratio = 0.40 if route.entries > 8 else 0.46
    text_w = max(12, width - int(width * ratio) - gutter)
    title_floor = max(12, int(route.floor_px.get("title", 16)))
    size = max(title_floor, min(title_floor + 4, text_w // 9))
    lines = len(_lines(entry.series or "", text_w, size))
    return max(floor, 8 + lines * (size + 10) + 50)


def _lines(text: str, width_px: int, size_px: int) -> list[TextLine]:
    """Break a stated title into lines the plan can measure without the style."""
    limit = max(6, int(width_px / (size_px * CHAR_WIDTH_SHARE)))
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > limit:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return [TextLine(text=line, width_px=min(width_px, len(line) * size_px)) for line in lines]


def _meta(entry: Entry) -> str:
    """Only stated facts: the episode range and the total when the source states one."""
    if entry.episode is None:
        return entry.studio or entry.series or ""
    total = f" of {entry.of}" if entry.of is not None else ""
    return f"Ep {entry.episode:02d}{total}"


def _kicker(direction: FormDirection, style: Style) -> str | None:
    """The rule's reader word from style data; a code never reaches the page."""
    token = next(
        (
            value
            for value in style.tokens.form.root.values()
            if direction.kicker.code in value.labels
        ),
        None,
    )
    return token.labels.get(direction.kicker.code) if token is not None else None
