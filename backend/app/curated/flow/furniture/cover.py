"""The cover: the page that breathes (page kit §5, §8).

It is a whole page, so it is drawn as a whole: the blocks are rendered, stacked, and the
spare height is spread evenly between its parts rather than left as one gap at the foot.
The list holds **every** other feature (the owner's rule): the cover's picture is what gives
way, shrinking from its ideal width towards the floor its kind allows (§5a), and never
passing the foot. Only a cover that cannot list a feature even at the floor says so, as a
structured finding.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part, aspect_of, height_of
from ..desks import reading_minutes
from ..pairing import pairing_items
from ..pieces import item_words
from .covers import CoverLayout, choose_cover
from .head import PageBox, print_box
from .page import blank, other_features, own, render, stack, written
from .words import edition_words, fact, section_of


def _for_kind(style: Style, block: str, item: ItemFacts) -> str:
    """The block a cover prints for this item: the kind's own when the style has one.

    A video's credit carries no length, because its still's badge prints it (§8.0), so the
    style names `<block>-video` and a style without it prints the plain block.
    """
    own_block = f"{block}-{item.kind}"
    return own_block if own_block in style.blocks else block


def cover_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    n: int = 1,
    refs: Mapping[str, int] | None = None,
    pairing_on_cover: bool = False,
) -> Page:
    """The cover: the lead once, every other feature with its page, and the minutes (§5).

    A **rundown edition** has no lead and no features (§8.0, the owner's decision): its cover
    is the masthead, the date line, the edition statement, the first rows of the rundown
    themselves, the line that says where the rest are, and the minutes. A masthead over a void
    is not a cover (the manager's review, 16 November), so the paper shows what it has.

    A video lead's pairing prints beneath the still when `pairing_on_cover` says so (§8.0, the
    owner's decision of 16 November); `cover_holds_pairing` is how the book decides.
    """
    pages = dict(refs or {})
    box = print_box(style, frame, "cover")
    layout = choose_cover(plan, facts)
    if plan.lead is None:
        return _rundown(style, plan, facts, cuts, frame, box, pages, n=n)
    lead = fact(facts, plan.lead)
    if not layout.picture:
        # A cover whose layout prints no picture: the fitter reads the facts, so the copy
        # without a picture is how a layout says "type only" without a second code path.
        lead = lead.model_copy(update={"picture": None})
    room = box.height_px
    head = _head(style, plan, facts, frame, cuts)
    # A layout block prints the edition's own words (`{edition.items}   {edition.minutes}`
    # for the briefing, `{edition.statement}` for the contents) as well as the lead's, and
    # an unfilled slot prints nothing at all.
    rows = _layout_rows(style, layout, plan, facts, pages)

    def body_of(rows: list[str]) -> list[Part]:
        """The layout block, with the edition's words and the day's rows."""
        return render(
            style,
            _lead_block(style, layout, lead),
            {**_edition_words(style, plan), **_lead_words(style, plan, lead, pages)},
            frame.content_px,
            cuts,
            item=lead,
            rows=rows,
            type_scale=frame.type_scale,
        )

    body = body_of(rows)
    tail = render(
        style,
        "cover-end",
        _edition_words(style, plan),
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    pairing = _pairing(style, plan, facts, cuts, frame) if pairing_on_cover else []
    lines: list[list[Part]] = []
    listed: list[str] = []
    others = other_features(style, plan)
    for number, item_id in enumerate(others[: layout.list_rows] if layout.list_rows else others, 2):
        item = fact(facts, item_id)
        lines.append(
            render(
                style,
                "cover-line",
                {
                    "item.title": f"{number}  {item.title}",
                    "item.length": item_words(style, item)["item.length"],
                    "item.page": f"page {pages[item_id]}" if item_id in pages else "",
                },
                frame.content_px,
                cuts,
                item=item,
                type_scale=frame.type_scale,
            )
        )
        listed.append(item_id)
    more = (
        render(
            style,
            "cover-more",
            {
                **_edition_words(style, plan),
                "edition.features": str(len(plan.features)),
                "contents.page": str(pages.get("_contents", 2)),
            },
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
        # The owner's decision (15 November): an edition with a contents page says where the
        # rest of the features are, whether or not the cover had to drop a row for the room
        # (`edition.html`'s rule; page kit §5). A short edition has no page 2 to point at.
        if plan.features and len(plan.features) > style.pages.contents.min_features
        else []
    )
    picture, kept, keep_end, finding = _fitted(
        style, lead, cuts, frame, room, [head, body, pairing, more], lines, tail
    )
    # The page never prints past its box: the fitter chooses the picture's width from an
    # arithmetic of its own, so the *stacked* height is checked and the end line, then a list
    # row, give way until the ink stands inside the box. A pixel of rounding is enough to trip
    # this (the phone's reading cover did, at 763 px in a 754 px box).
    kept, keep_end, finding = _guard(
        kept, keep_end, finding, tail, more, head, body, picture, pairing, room
    )
    # The layout's own rows give way last, one a time: a cover that cannot hold the day's
    # briefs still prints as many as it holds, and says so, rather than printing past its box.
    while (
        rows
        and height_of(
            stack([head, body, picture, pairing, *kept, more, *([tail] if keep_end else [])])
        )
        > room
    ):
        rows.pop()
        body = body_of(rows)
        finding = Reason(
            kind="limit",
            code="fit.cover_rows_cut",
            params={"rows": len(rows), "overflow_px": height_of(stack([head, body]))},
        )
    parts = stack([head, body, picture, pairing, *kept, more, *([tail] if keep_end else [])])
    parts = _to_the_foot(parts, room)
    owners = [
        *blank(head),
        # the block the cover actually drew, so the variety measure and the report read the
        # shape rather than one name for every layout
        *own(body, plan.lead, _lead_block(style, layout, lead)),
        *blank(picture),
        # a pairing row names the paired item it prints, so a reader can open it
        *(
            (part.line_ids[0] if part.line_ids else None, f"pairing:{plan.lead}")
            for part in pairing
        ),
        *(
            name
            for line, item_id in zip(kept, listed, strict=False)
            for name in own(line, item_id, "cover:list")
        ),
        *blank(more),
        *(blank(tail) if keep_end else []),
    ]
    primitives, _ = written(parts, frame, owners=owners, top_px=box.top_px)
    return Page(
        n=n,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        primitives=primitives,
        feats=[],
        # The cover's `refs` are the page numbers it *prints*, one a listed feature: the lead's
        # own head names no page, so it is not a reference (page kit §5; the critic's leadrepeat).
        refs={item_id: pages[item_id] for item_id in listed[: len(kept)] if item_id in pages},
        finding=finding,
    )


def _edition_words(style: Style, plan: EditorialPlan) -> dict[str, str]:
    """The edition's own words, with the item count filled when the plan states no count.

    A desk paper's `edition.items` is empty (the desks hold the items), and an empty slot
    prints nothing: the briefing's count line then read ` · 25 min`. The count is the
    edition's own material, so it is computed here and never left blank.
    """
    words = dict(edition_words(style, plan))
    items = len(plan.features) + sum(len(group.item_ids) for group in plan.rundown)
    if not words.get("edition.items"):
        words["edition.items"] = str(items)
    return words


def _to_the_foot(parts: list[Part], room: int) -> list[Part]:
    """The end block on the foot: the row that closes the page is the lowest thing it prints.

    A cover whose last row stops mid-page leaves a band of white under it (the audit's 150 to
    350 px voids). Spreading the stack already shares the spare height; this pins the closing
    block to the foot as well, so what is left over reads as air between the rows rather than
    a hole under the page's last line.
    """
    spread(parts, room)
    if len(parts) < 2:
        return parts
    tail = parts[-1]
    foot = room - height_of([tail])
    # A page whose words alone are taller than its box records that limit and keeps its own
    # order: pinning the last block to a foot it already passed would print past the box.
    if foot <= tail.y_px or height_of(parts) > room:
        return parts
    above = max((part.y_px + part.height_px for part in parts[:-1]), default=0)
    return [*parts[:-1], replace(tail, y_px=max(above, foot))]


def _layout_rows(
    style: Style,
    layout: CoverLayout,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    pages: Mapping[str, int],
) -> list[str]:
    """The rows a layout block prints: numbered briefs, the sections band, or the first rows."""
    if layout.name == "briefing":
        # The briefing cover is the briefs, numbered (`01  Title  ·  2 min`): a brief is what
        # the day is made of, so the cover prints the day's news and not its features.
        rows = []
        for index, item_id in enumerate(_brief_items(plan)[:BRIEFING_ROWS], 1):
            item = facts.get(item_id)
            if item is not None:
                minutes = f"  ·  {item.length.value} min" if item.length else ""
                rows.append(f"{index:02d}  {item.title}{minutes}")
        return rows
    if layout.name == "sections":
        rows = []
        for desk in plan.desks:
            page = pages.get(desk.item_ids[0]) if desk.item_ids else None
            minutes = reading_minutes(facts, desk.item_ids)
            said = f"{minutes} min" if minutes else ""
            rows.append(
                f"{desk.name}  {len(desk.item_ids)} items"
                + (f" · {said}" if said else "")
                + (f"  page {page}" if page else "")
            )
        return rows
    return [
        facts[item_id].title
        for item_id in _first_rows(plan, COVER_RUNDOWN_ROWS)
        if item_id in facts
    ]


def _lead_words(
    style: Style,
    plan: EditorialPlan,
    lead: ItemFacts,
    pages: Mapping[str, int],
) -> dict[str, str]:
    """The lead's words, with the label's section and page (§4, the cover lead's label).

    `item.page` carries the word (`page 6`), so a page the plan did not resolve prints no
    dangling `page`, and an unfilled slot prints nothing at all.
    """
    page = pages.get(lead.item_id)
    return {
        **item_words(style, lead),
        "item.section": section_of(style, plan, lead.item_id),
        "item.page": f"page {page}" if page is not None else "",
    }


def _lead_block(style: Style, layout: CoverLayout, lead: ItemFacts) -> str:
    """The style block that prints the lead, from the layout and, else, from the item's kind."""
    if layout.lead_block in style.blocks:
        return layout.lead_block
    return _for_kind(style, "cover-lead", lead)


def _pairing(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> list[Part]:
    """The lead's pairing block ("Also from <source>" and its items), as the body prints it."""
    feature = next((one for one in plan.features if one.item_id == plan.lead), None)
    if feature is None:
        return []
    items = pairing_items(
        feature,
        style=style,
        cuts=cuts,
        pairings=plan.pairings,
        facts=facts,
        paired=set(),
        column_width=frame.content_px,
        type_scale=frame.type_scale,
    )
    return list(items[0].parts) if items else []


def cover_holds_pairing(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> bool:
    """Whether the cover prints the lead's pairing and still lists every feature (§8.0).

    The pairing is the first thing to give way after the picture's floor: a cover that would cut
    its list or its end line for it hands the items to the rundown instead.
    """
    if not _pairing(style, plan, facts, cuts, frame):
        return False
    page = cover_page(style, plan, facts, cuts, frame, pairing_on_cover=True)
    return page.finding is None


#: The page map's key for the rundown (`flow.book.RUNDOWN`), which the cover names.
RUNDOWN_KEY = "_rundown"

#: How many of the rundown's first rows a rundown edition's cover shows (§5).
COVER_RUNDOWN_ROWS = 5

#: How many briefs a briefing cover prints: the day's news, as many as the cover holds.
BRIEFING_ROWS = 6


def _brief_items(plan: EditorialPlan) -> list[str]:
    """The day's briefs, once each, in the plan's own order: rundown rows, then desk rows."""
    order = [
        *(item_id for group in plan.rundown for item_id in group.item_ids),
        *(item_id for desk in plan.desks for item_id in (*desk.briefs, *desk.rows)),
    ]
    seen: list[str] = []
    for item_id in order:
        if item_id not in seen:
            seen.append(item_id)
    return seen


def _rundown(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    box: PageBox,
    pages: Mapping[str, int],
    *,
    n: int,
) -> Page:
    """A rundown edition's cover: the masthead, the statement, the first rows, the rest's page.

    The page kit's cover order without a lead: the masthead and its date line, the edition's
    own statement, then the rundown's first rows in the cover's list style (title, source,
    minutes), the line that says where every other item is, and the minutes. The spare height
    is spread as the other cover spreads it, so the page never ends in a void.
    """
    head = _head(style, plan, facts, frame, cuts)
    opening = render(
        style,
        "cover-rundown-open",
        _edition_words(style, plan),
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    rows: list[list[Part]] = []
    listed: list[str] = []
    for item_id in _first_rows(plan, COVER_RUNDOWN_ROWS):
        item = fact(facts, item_id)
        rows.append(
            render(
                style,
                "cover-rundown-row",
                item_words(style, item),
                frame.content_px,
                cuts,
                item=item,
                type_scale=frame.type_scale,
            )
        )
        listed.append(item_id)
    more = render(
        style,
        "cover-rundown-more",
        {
            **_edition_words(style, plan),
            "contents.page": str(pages[RUNDOWN_KEY]) if RUNDOWN_KEY in pages else "2",
        },
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    minutes = render(style, "cover-minutes", _edition_words(style, plan), frame.content_px, cuts)
    parts = stack([head, opening, *rows, more, minutes])
    # The rows are the only part of this cover that may give way: the masthead, the date line
    # and the statement are the edition's name. A narrow frame prints fewer teasers and says so.
    finding: Reason | None = None
    while rows and height_of(parts) > box.height_px:
        rows.pop()
        listed.pop()
        finding = Reason(
            kind="limit",
            code="fit.cover_rundown_cut",
            params={"rows": len(rows), "asked": COVER_RUNDOWN_ROWS},
        )
        parts = stack([head, opening, *rows, more, minutes])
    spread(parts, box.height_px)
    owners = [
        *blank(head),
        *blank(opening),
        *(
            name
            for row, item_id in zip(rows, listed, strict=False)
            for name in own(row, item_id, "cover:rundown")
        ),
        *blank(more),
        *blank(minutes),
    ]
    primitives, _ = written(parts, frame, owners=owners, top_px=box.top_px)
    return Page(
        n=n,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        primitives=primitives,
        feats=[],
        refs={item_id: pages.get(item_id, 0) for item_id in listed},
        finding=finding,
    )


#: The cover head a narrow frame sets its masthead smaller in (plan §8.0, the owner's decision).
NARROW_COVER_HEAD = "cover-head-phone"


def _head(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frame: Frame,
    cuts: Mapping[str, Cut],
) -> list[Part]:
    """The cover's masthead block: the narrow frame's own when the paper's name cannot fit.

    The owner's rule of 16 November is "on a frame narrower than 400 px the masthead is set at
    48 px". The engine asks the rule's own question instead of carrying its number: `The Daily
    Tea` needs 538 px at 96 px and the phone's measure is 342, so the masthead wraps and the
    style's `cover-head-phone` — the same head with the smaller masthead — is used. Both the
    sizes and the block are data; a style that names no narrow head keeps the one head it has.
    """
    words = _edition_words(style, plan)
    head = render(style, "cover-head", words, frame.content_px, cuts, type_scale=frame.type_scale)
    narrow = style.blocks.get(NARROW_COVER_HEAD)
    if narrow is None or not head or len(head[0].lines) <= 1:
        return head
    return render(
        style, NARROW_COVER_HEAD, words, frame.content_px, cuts, type_scale=frame.type_scale
    )


def _first_rows(plan: EditorialPlan, count: int) -> list[str]:
    """The rundown's first `count` items, in the plan's own order (the editor's by weight)."""
    out: list[str] = []
    for group in plan.rundown:
        for item_id in group.item_ids:
            if item_id not in out:
                out.append(item_id)
            if len(out) == count:
                return out
    return out


def _guard(
    kept: list[list[Part]],
    keep_end: bool,
    finding: Reason | None,
    tail: list[Part],
    more: list[Part],
    head: list[Part],
    body: list[Part],
    picture: list[Part],
    pairing: list[Part],
    room: int,
) -> tuple[list[list[Part]], bool, Reason | None]:
    """The page never prints past its box: the end line, then a list row, give way."""

    def height() -> int:
        blocks = [head, body, picture, pairing, *kept, more, *([tail] if keep_end else [])]
        return height_of(stack(blocks))

    while kept and height() > room:
        if keep_end:
            keep_end = False
            finding = Reason(
                kind="limit", code="fit.cover_end_cut", params={"features": len(kept) + 1}
            )
            continue
        kept = kept[:-1]
        finding = Reason(
            kind="limit",
            code="fit.cover_list_cut",
            params={"listed": len(kept), "features": len(kept) + 1, "end_line": keep_end},
        )
    return kept, keep_end, finding


def _fitted(
    style: Style,
    lead: ItemFacts | None,
    cuts: Mapping[str, Cut],
    frame: Frame,
    room: int,
    fixed: list[list[Part]],
    lines: list[list[Part]],
    tail: list[Part],
) -> tuple[list[Part], list[list[Part]], bool, Reason | None]:
    """What the cover prints when its room is short: the picture, the list, and the end line.

    The order is the page's own priority (§5): the picture gives way first, down to the floor
    its kind allows (§5a); then the edition's end line (the statement and the minutes) is
    left out; then a list line is dropped, and the page says so. A cover never prints past its
    box, so on a frame where the words alone are too tall — the phone, whose type is the a4
    type — this is what keeps it on the page.
    """
    if lead is None or lead.picture is None:
        return _fit_lines([], fixed, lines, tail, room)
    block = _picture_block(style, lead)
    ideal = render(style, block, {}, frame.content_px, cuts, item=lead, type_scale=frame.type_scale)
    if not ideal:
        return _fit_lines([], fixed, lines, tail, room)
    shrink = ideal[0].height_px / ideal[0].w_px if ideal[0].w_px else 1.0
    floor_px = _floor(style, lead, ideal[0].w_px)
    need = height_of(stack([*fixed, *lines, tail]))
    avail = room - need
    if avail >= ideal[0].height_px:
        return ideal, lines, True, None
    width = max(floor_px, min(ideal[0].w_px, int(avail / shrink)))
    picture = render(style, block, {}, width, cuts, item=lead, type_scale=frame.type_scale)
    return _fit_lines(picture, fixed, lines, tail, room)


def _fit_lines(
    picture: list[Part],
    fixed: list[list[Part]],
    lines: list[list[Part]],
    tail: list[Part],
    room: int,
) -> tuple[list[Part], list[list[Part]], bool, Reason | None]:
    """The end line, then the list, give way until the page holds what it prints."""
    if height_of(stack([*fixed, picture, *lines, tail])) <= room:
        return picture, lines, True, None
    # The edition's end line (its statement and its minutes) is the first thing to go: the
    # list is how a reader finds the rest of the paper, the end line is not.
    if height_of(stack([*fixed, picture, *lines])) <= room:
        return (
            picture,
            lines,
            False,
            Reason(kind="limit", code="fit.cover_end_cut", params={"features": len(lines) + 1}),
        )
    kept = _fitted_lines([*fixed, picture], lines, room)
    # A cover that still does not fit is a page whose *words* are too tall, not a list that was
    # cut: the phone frame sets the a4 type in a 342 px column, so its masthead alone can take
    # three lines. The page says that instead of pretending the list is why it is short.
    over = height_of(stack([*fixed, picture, *kept])) - room
    if over > 0:
        return (
            picture,
            kept,
            False,
            Reason(
                kind="limit",
                code="fit.cover_overfull",
                params={
                    "overflow_px": over,
                    "listed": len(kept),
                    "features": len(lines),
                },
            ),
        )
    return (
        picture,
        kept,
        False,
        Reason(
            kind="limit",
            code="fit.cover_list_cut",
            params={"listed": len(kept), "features": len(lines), "end_line": False},
        ),
    )


def _picture_block(style: Style, lead: ItemFacts) -> str:
    """The cover's picture block: a picture taller than it is wide does not span the page.

    magazine.html's `coverPage`: `cw = ratio > 1 ? 240 : 646`, and `.cover-art .art` fills
    85 % of that. The choice is the picture's own shape, so it is a rule of the page, not a
    number a hand sets — and the shape is `blocks.aspect_of`'s answer, so the cover reads a
    stated aspect, a measured pixel size and the style's row for the kind the way the flow does.
    """
    picture = lead.picture
    if picture is not None:
        across, down = (int(side) for side in aspect_of(style, picture).split(":"))
        if down > across:
            return "cover-picture-portrait"
    return "cover-picture"


def _fitted_lines(fixed: list[list[Part]], lines: list[list[Part]], room: int) -> list[list[Part]]:
    """The feature lines that fit under `fixed`, in the order the plan lists them."""
    kept = [list(line) for line in lines]
    while kept and height_of(stack([*fixed, *kept])) > room:
        kept.pop()
    return kept


def _finding(kept: list[list[Part]], lines: list[list[Part]]) -> Reason | None:
    """A cover that cannot list every feature even at the picture's floor, and why."""
    if len(kept) == len(lines):
        return None
    return Reason(
        kind="limit",
        code="fit.cover_list_cut",
        params={"listed": len(kept), "features": len(lines)},
    )


def _floor(style: Style, lead: ItemFacts, ideal_px: int) -> int:
    """The narrowest the cover's picture may be: its kind's `shrink` (§5a)."""
    picture = lead.picture
    if picture is None:
        return ideal_px
    stretch = next((one for one in style.picture_stretch if one.picture_kind == picture.kind), None)
    return int(ideal_px * (stretch.shrink if stretch is not None else 0.85))


def spread(parts: list[Part], available_px: int) -> None:
    """Give the cover its spare height, evenly between its parts (page kit §8)."""
    spare = available_px - height_of(parts)
    if spare <= 0 or len(parts) < 2:
        return
    extra = spare // len(parts)
    for index, part in enumerate(parts):
        parts[index] = replace(part, y_px=part.y_px + extra * index)
