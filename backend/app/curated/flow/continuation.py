"""Continue a desk on its own stock: the rest of its items as one calm numbered list.

A desk that states `continuation` in its row prints, after its own art, the items that art
did not carry: a numbered line of title, channel and stated minutes (amendment 35). The list
is the desk's, not a section's — its words are the `continuation.*` labels, its floors and
cuts are the form plane the desk names, and its pages are the ones the desk owns. So a new
section continues without a line here, and a cream row list is replaced by the dark run.

It never adds a show, a minute or a channel the facts do not state, and it leaves a page
with no other material to its bands and credit.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormTokenValues
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef, TextLine
from app.curated.contracts.style import Frame, Style

from .composition_facts import floor_of
from .errors import FlowError
from .form_primitives import _lines, _text
from .plan import palette_for_look

FURNITURE = frozenset({"credit", "folio"})

#: The room a page's ink leaves above the folio's band.
FOLIO_GAP_PX = 24


def _franchises(primitives: list[Primitive]) -> set[str]:
    """The shows a page's art prints: a band marks `franchise:<id>:title`, a wall `wall:<id>`."""
    out: set[str] = set()
    for primitive in primitives:
        parts = str(primitive.group_id or "").split(":")
        if len(parts) >= 3 and parts[0] in ("franchise", "wall"):
            out.add(":".join(parts[1:3]))
    return out


def _owns(page: Page, desk_id: str, section: str) -> bool:
    """Whether a page is the desk's own: the desk it states, else its section id or its rows.

    A page states the desk whose section printed it, so a page two departments share is no
    desk's and its continuation lands on a page the desk really owns (the 1 Dec paper: the
    anime list stood at the foot of the News page). A plan written before the field existed
    states no desk, and the paper keeps its section-and-rows answer.
    """
    if page.desk:
        return page.desk == desk_id
    if page.section == section:
        return True
    marks = (f"page:desk:{desk_id}", f"rundown:desk:{desk_id}:", f"desk:{desk_id}")
    return any(str(one.group_id or "").startswith(marks) for one in page.primitives)


def _channel(item: ItemFacts) -> str:
    """The channel the source names, never the show's title as a fake channel."""
    if item.kind == "video" and item.creator is not None:
        return item.creator.name
    return item.source_name or item.outlet or ""


def _fact_line(item: ItemFacts, words: Mapping[str, str]) -> str | None:
    """An aired episode or a stated runtime; never a counted fallback minute."""
    if item.episode is not None:
        word = words.get("continuation.episode", "")
        return word.format(episode=item.episode) if word else None
    if item.length is not None and item.length.source == "stated" and item.length.value > 0:
        word = words.get("continuation.minutes", "")
        return word.format(minutes=item.length.value) if word else None
    return None


def _head(
    token: FormTokenValues,
    style: Style,
    frame: Frame,
    narrow: bool,
    count: int,
    start_y: int,
) -> list[Primitive]:
    """The list's own label: what it prints, in the desk's own voice.

    One small-caps line in the desk's grotesk, never the desk's name in the display serif:
    the running head above the page already says WATCHING · ANIME (art director, 1 Dec).
    `count` is the number of rows THIS page prints, so the line never promises a row the
    page does not carry.
    """
    floors = token.floor_px
    x = floor_of(floors, "list_x", narrow, 16)
    size = floor_of(floors, "list_head_size", narrow, 9)
    return [
        _text(
            "label",
            style.labels.get("continuation.head", "").format(count=count),
            x=x,
            y=start_y,
            w=frame.width_px - 2 * x,
            h=size + 6,
            size=size,
            cut=token.cuts["display"],
            tone="accent",
            caps=True,
        )
    ]


def _rows(
    items: list[ItemFacts],
    *,
    token: FormTokenValues,
    style: Style,
    frame: Frame,
    narrow: bool,
    start_y: int,
    first: int,
) -> list[Primitive]:
    """One numbered line an item: its number, title, channel and stated fact."""
    words = style.labels
    floors = token.floor_px
    cuts = token.cuts
    x = floor_of(floors, "list_x", narrow, 16)
    title_x = floor_of(floors, "list_title_x", narrow, 44)
    gap = floor_of(floors, "list_gap", narrow, 52)
    title_size = floor_of(floors, "list_title_size", narrow, 14)
    meta_size = floor_of(floors, "list_meta_size", narrow, 8)
    minutes_w = floor_of(floors, "list_minutes_w", narrow, 48)
    title_w = frame.width_px - title_x - minutes_w - x
    number_word = words.get("continuation.number", "")
    out: list[Primitive] = []
    for index, item in enumerate(items, start=first):
        y = start_y + (index - first) * gap
        out.append(
            _text(
                "label",
                number_word.format(number=index),
                x=x,
                y=y,
                w=title_x - x - 8,
                h=12,
                size=meta_size,
                cut=cuts["text"],
                tone="accent",
            )
        )
        title = item.title or ""
        lines = _lines(title, title_w, title_size, cuts["display"], 0.0, limit=2)
        out.append(
            _text(
                "title",
                " ".join(line.text for line in lines),
                x=title_x,
                y=y,
                w=title_w,
                h=title_size * len(lines) + 2,
                size=title_size,
                cut=cuts["display"],
                lines=[TextLine(text=line.text, width_px=line.width_px) for line in lines],
            )
        )
        channel = _channel(item)
        if channel:
            out.append(
                _text(
                    "label",
                    channel,
                    x=title_x,
                    y=y + title_size * len(lines) + floor_of(floors, "list_channel_gap", narrow, 2),
                    w=title_w - minutes_w,
                    h=11,
                    size=meta_size,
                    cut=cuts["text"],
                    tone="soft",
                )
            )
        fact_line = _fact_line(item, words)
        if fact_line:
            out.append(
                _text(
                    "label",
                    fact_line,
                    x=frame.width_px - x - minutes_w,
                    y=y,
                    w=minutes_w,
                    h=11,
                    size=meta_size,
                    cut=cuts["text"],
                    align="right",
                )
            )
        out.append(
            Primitive(
                type="rule",
                role="rule",
                x_px=x,
                y_px=y + gap - 6,
                w_px=frame.width_px - 2 * x,
                h_px=1,
                tone="soft",
            )
        )
    return out


def _remainder(
    desk_items: list[str],
    facts: Mapping[str, ItemFacts],
    bodies: Mapping[int, list[Primitive]],
    art: Mapping[int, bool],
) -> list[ItemFacts]:
    """The desk's items its own art has not printed: no item and no show prints twice."""
    shown = {name for index, body in bodies.items() if art[index] for name in _franchises(body)}
    printed = {one.item_id for body in bodies.values() for one in body if one.item_id}
    out: list[ItemFacts] = []
    for item_id in desk_items:
        item = facts.get(item_id)
        if item is None or item_id in printed or not item.title:
            continue
        shows = {one.series_id or one.entry_id for one in item.entries}
        if item.series_id:
            shows.add(item.series_id)
        if shows & shown:
            continue
        out.append(item)
    return out


def _proof_sheet(
    pages: list[Page],
    desk: DeskPlan,
    record: DeskRecord,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    own: list[int],
) -> tuple[list[Page], list[Reason]]:
    """Lay the desk's remainder as a proof sheet on the pages after its first.

    The desk's own program spills its numbered rows onto the pages after its opener; a desk
    that states `sheet` prints them as a photographer's proof sheet instead. The rows are
    lifted back off the page (they are the sheet's frames), and the sheet is drawn in their
    place. One place, and the pour is untouched: the desk's own pages are the sheet's.
    """
    from .proof_sheet import proof_sheet
    from .write import parts_primitives  # noqa: F401  (a cycle, broken where it is only a name)

    findings: list[Reason] = []
    tail = own[1:]
    first = pages[own[0]]
    # The roll starts at 01 and runs over both pages: the frames the desk's first page prints
    # are counted first, so the sheet continues the roll and never restarts it.
    printed_first = {one.item_id for one in first.primitives if one.item_id in set(desk.item_ids)}
    tape: list[str] = []
    for index in tail:
        for one in pages[index].primitives:
            if one.item_id and one.item_id in desk.item_ids and one.item_id not in tape:
                tape.append(one.item_id)
    if not tape:
        return pages, findings
    look = style.look(record.look) if record.look is not None else None
    palette = palette_for_look(style, look) if look is not None else None
    token = style.tokens.form.root[record.plane]  # type: ignore[index]
    from .book import cuts_for

    cuts = cuts_for(style)
    narrow = frame.width_px < 500
    first_line = floor_of(token.floor_px, "list_y", narrow, 120)
    last = 0
    first_sheet_page = True
    for index in tail:
        page = pages[index]
        # The page keeps its head and its furniture; the desk's own rows become frames.
        kept = [
            one
            for one in page.primitives
            if not (one.item_id and one.item_id in desk.item_ids)
            and not str(one.group_id or "").startswith(f"rundown:desk:{desk.desk_id}:")
        ]
        # The sheet ends above the folio's own band, never against its type.
        foot = (
            min((one.y_px for one in kept if one.role in FURNITURE), default=page_foot(frame))
            - FOLIO_GAP_PX
        )
        ink = [one for one in kept if one.type != "rule" and one.role not in FURNITURE]
        label_gap = floor_of(token.floor_px, "band_label_y", narrow, 14)
        top = (
            max(one.y_px + one.h_px for one in ink) + label_gap
            if ink
            else min(first_line, frame.height_px - frame.margin_bottom_px)
        )
        remaining = tape[last:]
        if not remaining:
            pages[index] = page.model_copy(update={"primitives": kept})
            continue
        sheet = proof_sheet(
            style,
            facts,
            remaining,
            head=first_sheet_page,
            pulled=tape[0],
            frame=frame,
            token=token,
            cuts=cuts,
            top=top,
            foot=foot,
            first_number=len(printed_first) + last + 1,
        )
        if sheet is None or not sheet.printed:
            pages[index] = page.model_copy(update={"primitives": kept})
            continue
        last += sheet.printed
        first_sheet_page = False
        findings.extend(sheet.reasons)
        pages[index] = page.model_copy(
            update={
                "stock": record.stock or page.stock,
                "palette": _stated(page.palette) or palette,
                "primitives": [*kept, *sheet.primitives],
            }
        )
    if last < len(tape):
        findings.append(
            Reason(
                kind="editor",
                code="sheet.unplaced",
                params={"desk": desk.desk_id, "frames": len(tape) - last},
            )
        )
    if last:
        findings.append(
            Reason(
                kind="editor",
                code="sheet.printed",
                params={"desk": desk.desk_id, "frames": last},
            )
        )
    return pages, findings


def _stated(palette: object | None) -> object | None:
    """The palette a page already states, or None when it states none.

    A page's palette is a model, and an unstated one is an **empty model**, not None: `page.
    palette or look_palette` keeps the empty one, so the Look's ground and ink never reach the
    reader (1 Dec a4 p13: `stock: true`, cream page). The test is "does it state a ground".
    """
    stated = getattr(palette, "paper", None) or getattr(palette, "stock", None)
    return palette if stated else None


def page_foot(frame: Frame) -> int:
    """The page's own foot: where a section's ink stops and the folio's band begins."""
    return frame.height_px - frame.margin_bottom_px


def _names(page: Page, desk_id: str) -> bool:
    """Whether a page's own primitives name this desk (`<desk>:feature:<item>`, `<desk>:wall:`)."""
    prefix = f"{desk_id}:"
    return any(str(one.group_id or "").startswith(prefix) for one in page.primitives)


def _desk_forms(
    pages: list[Page],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
) -> tuple[list[Page], list[Reason]]:
    """Give a desk that states a feature page or a wall its pages, on the paper that prints.

    A desk's own form is built while the paper is composed, and the candidate the search keeps
    can be a paper composed without it (measured 1 Dec: the pour prints 9 wall primitives on a
    29-page candidate, the reader gets 23 pages and none). This pass runs on the composed paper
    (book.py calls it after the composition), so a desk's stated form always reaches the page
    that prints, whichever candidate won.
    """
    from .feature_page import feature_page
    from .wall import wall as draw_wall

    out = list(pages)
    findings: list[Reason] = []
    for desk in editorial.desks:
        record = style.desk_row(desk.desk_id)
        if record is None or (record.feature is None and record.wall is None):
            continue
        own = [
            index
            for index, page in enumerate(out)
            if page.desk == desk.desk_id or _names(page, desk.desk_id)
        ]
        if not own:
            continue
        first = out[own[0]]
        # What the desk already printed there leaves: its own form replaces it.
        kept = [
            one
            for one in first.primitives
            if not (one.item_id and one.item_id in desk.item_ids)
            and not str(one.group_id or "").startswith(f"rundown:desk:{desk.desk_id}:")
        ]
        floor = min((one.y_px for one in kept if one.role in FURNITURE), default=page_foot(frame))
        top = max((one.y_px + one.h_px for one in kept), default=frame.margin_top_px)
        look = style.look(record.look) if record.look is not None else None
        palette = palette_for_look(style, look) if look is not None else first.palette
        printed: list[Primitive] = []
        chosen = ""
        if record.feature is not None:
            page = feature_page(
                style,
                facts,
                desk.item_ids,
                frame=frame,
                spec=record.feature,
                cuts={},
                desk_id=desk.desk_id,
            )
            printed.extend(page.primitives)
            chosen = page.chosen
            findings.extend(page.reasons)
        out[own[0]] = first.model_copy(
            update={
                "primitives": [*kept, *printed],
                "stock": record.stock or first.stock,
                "palette": palette,
                "desk": desk.desk_id,
                "section": record.section or first.section,
            }
        )
        if record.wall is not None:
            tape = [one for one in desk.item_ids if one != chosen]
            box = (
                0,
                0,
                frame.width_px,
                frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
            )
            drawn = draw_wall(
                style,
                facts,
                tape,
                box=box,
                spec=record.wall,
                cuts={},
                frame=frame,
                desk_id=desk.desk_id,
            )
            findings.extend(drawn.reasons)
            if drawn.primitives and len(own) == 1:
                # A desk with one page of its own: the wall follows its form on the same page.
                below = max((one.y_px + one.h_px for one in printed), default=0)
                out[own[0]] = out[own[0]].model_copy(
                    update={
                        "primitives": [
                            *out[own[0]].primitives,
                            *(
                                one.model_copy(update={"y_px": one.y_px + below + 12})
                                for one in drawn.primitives
                                if one.y_px + one.h_px + below + 12 < frame.height_px - 40
                            ),
                        ]
                    }
                )
            elif drawn.primitives and len(own) < max(1, record.page_cap or 1):
                # The desk's page budget is its row's `page_cap` (the one number the reading
                # front and the settle already read): a desk that states two pages gets the
                # second for the wall, and the plan's page list states it, never the bundle's
                # alone.
                pages_after = len(out)
                out.insert(
                    own[0] + 1,
                    out[own[0]].model_copy(
                        update={
                            "n": out[own[0]].n + 1,
                            "primitives": [
                                *(one for one in out[own[0]].primitives if one.role in FURNITURE),
                                *(
                                    one.model_copy(
                                        update={"group_id": f"{desk.desk_id}:{one.group_id}"}
                                    )
                                    for one in drawn.primitives
                                ),
                            ],
                            "stock": True,
                            "palette": palette,
                            "desk": desk.desk_id,
                            "section": record.section or out[own[0]].section,
                        },
                    ),
                )
                findings.append(
                    Reason(
                        kind="layout",
                        code="desk.page_budget",
                        params={
                            "desk": desk.desk_id,
                            "cap": record.page_cap or 1,
                            "pages": min(pages_after + 1, record.page_cap or 1),
                        },
                    )
                )
            elif drawn.primitives and len(own) > 1:
                # The wall takes the desk's own next page (never a page inserted: the plan's
                # page count and the bundle's must agree, or the reader draws one page fewer).
                target = out[own[-1]]
                out[own[-1]] = target.model_copy(
                    update={
                        # The page is the wall's own: another section's rows do not stay on it,
                        # only the furniture every page carries (its folio, its running head).
                        "primitives": [
                            *(one for one in target.primitives if one.role in FURNITURE),
                            *drawn.primitives,
                        ],
                        "stock": record.stock or target.stock,
                        "palette": palette,
                        "desk": desk.desk_id,
                        "section": record.section or target.section,
                    }
                )
        _ = floor, top
    return out, findings


def with_continuation(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
) -> PagePlan:
    """Continue every desk that states one on the pages the desk owns."""
    pages, form_findings = _desk_forms(list(plan.pages), editorial, facts, style, frame)
    findings: list[Reason] = [*form_findings]
    for desk in editorial.desks:
        record = style.desk_row(desk.desk_id)
        if record is None or not (record.continuation or record.form != "list"):
            continue
        if record.plane is None:
            raise FlowError(f"desks.json: desks[{desk.desk_id!r}] continues with no plane row")
        section = record.section or desk.format
        own = [index for index, page in enumerate(pages) if _owns(page, desk.desk_id, section)]
        if not own:
            continue
        if record.form == "film":
            # A desk of pictures continues as a photographer's proof sheet, not as a list.
            pages, sheet_findings = _proof_sheet(pages, desk, record, facts, style, frame, own)
            findings.extend(sheet_findings)
            continue
        bodies = {
            index: [one for one in pages[index].primitives if one.role not in FURNITURE]
            for index in own
        }
        art = {index: any(one.type == "picture" for one in body) for index, body in bodies.items()}
        items = _remainder(desk.item_ids, facts, bodies, art)
        if not items:
            continue
        token = style.tokens.form.root[record.plane]
        look = style.look(record.look) if record.look is not None else None
        palette = palette_for_look(style, look) if look is not None else None
        narrow = frame.width_px < 500
        gap = floor_of(token.floor_px, "list_gap", narrow, 52)
        cursor = 0
        head_size = floor_of(token.floor_px, "list_head_size", narrow, 9)
        # The label's own advance: its line plus the room under it (one small-caps line,
        # not the two-line display head a desk name used to take).
        head_room = head_size + 12
        for index in own:
            if cursor >= len(items):
                break
            page = pages[index]
            body = bodies[index]
            furniture = [one for one in page.primitives if one.role in FURNITURE]
            # The list never replaces a page's ink: a page keeps its art and its rows, and
            # the list follows the last pixel; an empty page opens at its own first line.
            ink = [one for one in body if one.type != "rule" and one.role != "ground"]
            start = (
                max(one.y_px + one.h_px for one in ink)
                + floor_of(token.floor_px, "band_label_y", narrow, 14)
                if ink
                else floor_of(token.floor_px, "list_y", narrow, 120)
            )
            # The list ends above the flow's own foot: the folio's band is furniture's alone,
            # so a row or its closing rule never prints into it.
            foot = min(
                (one.y_px for one in furniture),
                default=frame.height_px - frame.margin_bottom_px,
            )
            # A page that already prints the section's head does not say it twice, and a page
            # with no room for a row takes no head: an empty list states nothing on the art.
            needs_head = not any(one.role == "masthead" for one in page.primitives)
            # The rows are counted first, then the label says how many print: the line never
            # promises one the page cannot hold (A4 said "2 to watch" over one row, 1 Dec).
            rows_room = foot - start - (head_room if needs_head else 0) - 8
            fit = max(0, rows_room // gap)
            page_items = items[cursor : cursor + fit]
            if not page_items:
                continue
            head = _head(token, style, frame, narrow, len(page_items), start) if needs_head else []
            start += head_room if head else 0
            cursor += len(page_items)
            pages[index] = page.model_copy(
                update={
                    "stock": record.stock or page.stock,
                    "palette": page.palette or palette,
                    "primitives": [
                        *body,
                        *head,
                        *_rows(
                            page_items,
                            token=token,
                            style=style,
                            frame=frame,
                            narrow=narrow,
                            start_y=start,
                            first=cursor - len(page_items) + 1,
                        ),
                        *furniture,
                    ],
                }
            )
        if cursor:
            # The list states what it printed; a desk with no room for a row states the rows
            # it could not place, so a silent page is never a page that lost its items.
            findings.append(
                Reason(
                    kind="editor",
                    code="continuation.list",
                    params={"desk": desk.desk_id, "items": cursor},
                )
            )
        if cursor < len(items):
            findings.append(
                Reason(
                    kind="editor",
                    code="continuation.unplaced",
                    params={"desk": desk.desk_id, "unplaced": len(items) - cursor},
                )
            )
    if not findings:
        return plan
    return plan.model_copy(
        update={
            "pages": pages,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in pages
                for index in range(len(page.primitives))
            ],
            "findings": [*plan.findings, *findings],
        }
    )
