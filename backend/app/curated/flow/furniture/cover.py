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

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_layout import height_of
from ..blocks import Part
from ..desks import has_still
from ..pairing import pairing_items
from ..pieces import item_words, src_key
from . import cover_air, cover_cast, cover_head, cover_opening, cover_rundown, cover_step
from .cover_air import above_folio, glue_px, one_band, quiet_air, to_the_foot
from .cover_cast import Cast
from .cover_quiet import quiet_block
from .cover_rundown import rundown_page
from .covers import (
    CoverLayout,
    covers_for,
    floor_family,
    lead_family,
    picture_block,
)
from .head import PageBox, cover_box
from .page import Owner, blank, own, render, stack, written
from .words import cover_words, fact, lead_words, section_of

#: Re-exported for the consumer tests that learned these names from `cover`.
RUNDOWN_FILL_ROWS = cover_rundown.RUNDOWN_FILL_ROWS
breathe = cover_air.breathe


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
    drawn: set[str] | None = None,
    picture_reasons: list[Reason] | None = None,
    findings: list[Reason] | None = None,
    layout_name: str | None = None,
) -> Page:
    """The cover: the lead once, every other feature with its page, and the minutes (§5).

    `drawn` is the edition's picture registry: the cover is page one, so it *claims* the still
    it prints rather than deferring to it, and the book reserves that address before the body is
    built (`book._cover_claim`).

    A **rundown edition** has no lead and no features (§8.0, the owner's decision): its cover
    is the masthead, the date line, the edition statement, the first rows of the rundown
    themselves, the line that says where the rest are, and the minutes. A masthead over a void
    is not a cover (the manager's review, 16 November), so the paper shows what it has.

    A video lead's pairing prints beneath the still when `pairing_on_cover` says so (§8.0, the
    owner's decision of 16 November); `cover_holds_pairing` is how the book decides.

    `findings` collects this page's own decisions (the opening index and, on a type cover,
    the Inside plate), so the plan states them without a second reading of the same rule.
    """
    pages = dict(refs or {})
    choices = covers_for(plan, facts, lead_family(style), style)
    layout = (
        next((one.layout for one in choices if one.layout.name == layout_name), choices[0].layout)
        if choices
        else floor_family(style)
    )
    head = cover_head.compose(style, plan, frame, cuts, findings)
    if plan.lead is None:
        box = cover_box(style, plan, frame, cuts)
        return rundown_page(
            style,
            plan,
            facts,
            cuts,
            frame,
            above_folio(box, style),
            pages,
            n=n,
            head=head,
            why=[],
        )
    box = cover_box(style, plan, frame, cuts)
    cast = cover_cast.cast(style, plan, facts, pages)
    if findings is not None:
        findings.extend(cast.reasons)
    if cast.lead is None:
        return _desk_front(style, plan, facts, cuts, frame, box, head, cast, n=n)
    lead = fact(facts, cast.lead)
    honest_picture = layout.picture and has_still(lead)
    if not honest_picture:
        # A refused still is not a smaller still: the front is a designed typographic event.
        lead = lead.model_copy(update={"picture": None})
    #: A front this page *sets in type*: the family designs the lead as type (`picture: false` in
    #: `covers.json`), and it is not the quiet fold, whose two stated fields are its whole
    #: composition (`cover_quiet`). A picture family whose still this run cannot serve keeps the
    #: pictured front's air: it is that design with its plate missing, not a type front.
    type_front = not layout.picture and layout.name != "quiet"
    room = above_folio(box, style).height_px
    plate: list[Part] = []
    front: list[list[Part]] = [head]
    # One lead owns the front. The block comes from the chosen family's style row; the
    # *step* comes from that row's own type role, which states its fit ladder and line cap
    # (`TypeSpec.sizes`), so the largest step this frame allows is data and the front sets the
    # same words at the same size whether or not its picture printed.
    block = quiet_block(style, layout, frame) or _lead_block(style, layout, lead)

    def body_of(block_name: str | None = None, sheet: Style | None = None) -> list[Part]:
        credit = {
            "creator": lead.creator.name,
            "source_name": lead.source_name or lead.creator.name,
            "outlet": lead.outlet or lead.creator.name,
        }[style.cover.credit_from]
        kicker = style.labels.get("cover.kicker", "Lead · {desk} · {page}")
        desk = section_of(style, plan, cast.lead or "")
        page = pages.get(cast.lead or "")
        kicker_text = kicker.format(
            desk=desk, page=f"page {page}" if page is not None else ""
        ).strip(" ·")
        values = {
            **cover_words(style, plan),
            **lead_words(style, plan, lead, pages),
            "item.creator": credit,
            "cover.kicker": kicker_text,
        }
        # A deck that repeats its own title is not a sentence: it is the same fact twice.
        deck = str(values.get("item.deck", "")).strip().casefold()
        title = str(values.get("item.title", "")).strip().casefold()
        if deck and (deck in title or title in deck):
            values["item.deck"] = ""
        return render(
            sheet or style,
            block_name or block,
            values,
            frame.content_px,
            cuts,
            item=lead,
            type_scale=frame.type_scale,
        )

    body = body_of()
    # A title that needs more display lines than the style allows gives the room back
    # to its cast: the smaller step is still display type, not a demotion to a list.
    if not honest_picture:
        printed_lines = max((len(part.lines) for part in body if part.role == "title"), default=0)
        compact = (
            "cover-lead-type-sections-compact"
            if layout.name == "sections"
            else "cover-lead-type-compact"
        )
        if printed_lines > style.cover.headline_max_lines and compact in style.blocks:
            block, body = compact, body_of(compact)
    # No count, no extent line, no reason prose: the cover ends with its cast.
    tail: list[Part] = []
    row_finding: Reason | None = None
    pairing = _pairing(style, plan, facts, cuts, frame) if pairing_on_cover else []
    lines: list[list[Part]] = []
    line_owners: list[list[Owner]] = []
    line_ids: list[str | None] = []
    cast_row_finding: Reason | None = None
    if cast.rows:
        head_band = render(
            style,
            "cover-cast-head",
            {"cover.label": style.labels.get("cover.also_today", "Also today")},
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
        lines.append(head_band)
        line_owners.append(blank(head_band))
        line_ids.append(None)
    for row in cast.rows:
        values = {
            **item_words(style, facts[row.item_id], plan.ledger),
            "cast.number": str(row.number),
            "cast.title": row.title,
            "cast.meta": row.meta,
        }
        if row.picture is None:
            row_block = "cover-cast-row"
        else:
            row_block = (
                "cover-cast-row-picture-phone"
                if frame.frame_id == "phone"
                else "cover-cast-row-picture"
            )
        trial = render(
            style,
            row_block,
            values,
            frame.content_px,
            cuts,
            item=row.picture,
            type_scale=frame.type_scale,
        )
        limit = (
            style.cover.cast_max_lines_phone
            if frame.frame_id == "phone"
            else style.cover.cast_max_lines
        )
        tallest_line = max((len(part.lines) for part in trial if part.type == "text"), default=0)
        if tallest_line > limit:
            cast_row_finding = Reason(
                kind="limit",
                code="fit.cover_row",
                params={"dropped": 1, "rows": len(cast.rows), "lines": limit},
            )
            continue
        lines.append(trial)
        line_owners.append(own(trial, row.item_id, "cover:cast"))
        line_ids.append(row.item_id)
    # The closing hairline is the foot margin the fitter reserves before the folio.
    tail = render(style, "cover-cast-foot", {}, frame.content_px, cuts, type_scale=frame.type_scale)
    more: list[Part] = []
    picks_absent: Reason | None = (
        Reason(kind="layout", code="fit.cover_picks_absent", params={"picks": 0})
        if not cast.rows
        else None
    )
    # A narrow frame may not hold the display lead *and* the paper's own furniture. The display
    # headline is the largest thing on a sections cover, so it is what the page spends to set
    # one: when the display block and the desk line cannot both stand, the cover keeps the same
    # hierarchy at row weight (the style's compact block) and states the demotion, rather than
    # buying display type with the end line (§15 rule 9).
    lead_cut: Reason | None = None
    if layout.name == "sections" and height_of(stack([*front, body])) > room - height_of(tail):
        body = body_of("cover-sections-compact")
        lead_cut = Reason(
            kind="limit",
            code="fit.cover_lead_cut",
            params={"frame": frame.frame_id, "display": "row"},
        )

    # A type front opens on the lead's own words: its stated deck prints in the block's deck
    # line, and when it states none its first whole paragraphs are the standfirst (printed rule
    # 10 asks a standfirst to say something the headline and the first paragraph do not, and a
    # lead whose summary is its own title has nothing else to offer). How many paragraphs is the
    # page's answer, not a constant: the front keeps the largest run its room still holds, so a
    # front with a deep cast prints two and a front with a short one prints six (ADR-0121: the
    # material offers, the layout asks). The one band is reserved before the words are asked for,
    # so a front with a body spends its room on the story and still breathes once. Before this,
    # only the `type-only` family composed it, so a `sections` day - the common one - printed a
    # headline and nothing under it.
    # The page reserves its own gaps before it asks for words: one band under the masthead and one
    # `glue_px` step between each pair of bands below it. A cover that reserves neither prints a
    # standfirst that runs into "Also today" (measured on the first draft of this rule). The count
    # is taken from the stack the trial would print, not from a guess at it: a block is not a band.
    # Two heights, and the difference between them is the rule: `air` is what the page needs with
    # its band and its stated steps paid for, `bare` is the same page with no air at all. A short
    # front spends its air before it spends its story, never the other way round.
    def air(trial: list[Part], sheet: list[Part]) -> int:
        return cover_step.reserved(stack([*front, sheet, trial, *lines, tail]), head, style)

    def bare(trial: list[Part], sheet: list[Part]) -> int:
        return height_of(stack([*front, sheet, trial, *lines, tail]))

    def room_for(trial: list[Part]) -> int:
        return air(trial, body)

    opening: list[Part] = []
    if type_front:
        opening = cover_opening.compose(
            style, lead, cuts, frame, fits=lambda trial: room_for(trial) <= room
        )
        if not opening:
            # A front too short for its own air prints the story with less air, not a smaller
            # story: the band and the steps are the first things a full front gives up.
            opening = cover_opening.compose(
                style, lead, cuts, frame, fits=lambda trial: bare(trial, body) <= room
            )
        # The display step is the largest rung of the block's own ladder that leaves the page
        # standing *with* the lead's opening: a headline may not spend the room the story needs
        # (the type cover's promise, `test_a_type_lead_opens_with_the_story_its_own_facts_carry`;
        # measured on `fullstory-2026-11-16`, whose 46 px rung refused the lead its own words).
        if opening:
            body = cover_step.largest_rung(
                style,
                block,
                body_of,
                opening,
                lambda trial, opening: air(opening, trial) <= room or bare(opening, trial) <= room,
            )
    extra: list[list[Part]] = [band for band in (opening, plate) if band]
    fixed: list[list[Part]] = [*front, body, *extra, pairing]
    # The opening and the plate are the type cover's chosen air, but they are not more
    # important than the page's own box: on a narrow frame the plate, then the opening,
    # give way before the lead or the foot is allowed past the folio.
    cut: Reason | None = None
    if extra and height_of(stack(fixed)) > room:
        if plate:
            plate = []
            extra = [opening] if opening else []
            cut = Reason(kind="limit", code="fit.cover_plate_cut", params={})
            fixed = [*front, body, *extra, pairing]
        if opening and height_of(stack(fixed)) > room:
            opening = []
            extra = []
            cut = Reason(
                kind="limit", code="fit.cover_opening_cut", params={"frame": frame.frame_id}
            )
            fixed = [*front, body, pairing]
    picture, kept, keep_end, finding = _fitted(
        style, lead, cuts, frame, room, fixed, lines, tail, picture_reasons
    )
    # The page never prints past its box: the fitter chooses the picture's width from an
    # arithmetic of its own, so the *stacked* height is checked and the end line, then a list
    # row, give way until the ink stands inside the box. A pixel of rounding is enough to trip
    # this (the phone's reading cover did, at 763 px in a 754 px box).
    kept, keep_end, finding = _guard(kept, keep_end, finding, tail, more, fixed, picture, room)
    finding = finding or cut or picks_absent or row_finding or lead_cut or cast_row_finding
    parts = stack([*fixed, picture, *kept, more, *([tail] if keep_end else [])])
    if layout.name == "quiet":
        # A quiet cover's air is NAMED air: at most two stated fields (after the masthead
        # and above the closing furniture), each no deeper than a quarter of the page. The
        # spare is never spread evenly between every part, which read as loose, not quiet.
        band = 0
        closing = len(more) + (len(tail) if keep_end else 0)
        parts, short = quiet_air(parts, len(head), closing, room, frame)
        if short > 0 and finding is None:
            finding = Reason(kind="limit", code="fit.cover_short", params={"spare_px": short})
    elif honest_picture:
        # A pictured front's parts may each take a breath: the picture is the mass, and the
        # air around it is the composition.
        parts = to_the_foot(parts, room)
        band = 0
    else:
        # A type front has no mass to hold the eye, so its air is a single band between the
        # masthead and the lead; spread over eleven gaps it read as floating lines, not a front.
        parts, band = one_band(parts, head, room, glue_px(style))
    # The colophon says how this front was designed, in the numbers a reader can check: the step it
    # set the lead at, the one band it breathed in (and how deep), and whether anything stands under
    # the headline. One reason per type front, naming the family it was drawn as.
    if findings is not None and type_front:
        standfirst = bool(opening) or any(part.role == "deck" and part.lines for part in body)
        findings.append(
            Reason(
                kind="layout",
                code="layout.cover.type_led",
                params={
                    "family": layout.name,
                    "step": int(
                        max((part.size_px or 0 for part in body if part.role == "title"), default=0)
                    ),
                    "bands": 1 if band else 0,
                    "band_px": band,
                    "deck": "summary" if standfirst else "none",
                },
            )
        )
    # A cast picture and its headline carry the same item id and group, so the critic can
    # prove the still belongs to the story it sits beside. No dev index or why-line survives.
    kept_owners: list[Owner] = [owner for band in line_owners[: len(kept)] for owner in band]
    owners = [
        *blank(head),
        *own(body, cast.lead, block),
        *[(None, "cover:opening", None)] * len(opening),
        *blank(picture),
        *(
            (part.line_ids[0] if part.line_ids else None, f"pairing:{cast.lead}", None)
            for part in pairing
        ),
        *kept_owners,
        *blank(more),
        *(blank(tail) if keep_end else []),
    ]
    primitives, _ = written(parts, frame, owners=owners, top_px=box.top_px)
    if drawn is not None:
        # The cover is page one, so it claims rather than defers: the still it prints is noted
        # on the edition's registry, and `book._compose_at` reserves that address before the
        # body is built, so no page after the cover draws the same file (§15 rule 8).
        drawn.update(src_key(part.src) for part in parts if part.type == "picture" and part.src)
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
        refs={
            item_id: pages[item_id]
            for item_id in line_ids[: len(kept)]
            if item_id is not None and item_id in pages
        },
        finding=finding,
    )


def _lead_block(style: Style, layout: CoverLayout, lead: ItemFacts) -> str:
    """The style block that prints the lead, from the layout and, else, from the item's kind."""
    if layout.lead_block in style.blocks:
        return layout.lead_block
    return _for_kind(style, "cover-lead", lead)


def _desk_front(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    box: PageBox,
    head: list[Part],
    cast: Cast,
    *,
    n: int,
) -> Page:
    """A refused lead leaves a desk-led typographic front, never a second story lead."""
    names = [
        desk.name
        for desk in plan.desks
        if not desk.empty and desk.desk_id in style.cover.lead_desks
    ]
    band = render(
        style,
        "cover-desk-front",
        {
            "cover.label": style.labels.get("contents.head", "In this edition"),
            "cover.desks": "\n".join(names),
        },
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    room = above_folio(box, style).height_px
    parts = to_the_foot(stack([head, band]), room)
    primitives, _ = written(parts, frame, owners=[*blank(head), *blank(band)], top_px=box.top_px)
    return Page(
        n=n,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        primitives=primitives,
        feats=[],
        refs={},
        finding=None,
    )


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
        ledger=plan.ledger,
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


def _guard(
    kept: list[list[Part]],
    keep_end: bool,
    finding: Reason | None,
    tail: list[Part],
    more: list[Part],
    fixed: list[list[Part]],
    picture: list[Part],
    room: int,
) -> tuple[list[list[Part]], bool, Reason | None]:
    """A list row gives way before the end line ever does (round 5's pinned order).

    The closing line is the edition's own statement, so the folio's own step
    (`above_folio`) is paid by a row first, never by it.
    """

    def height() -> int:
        blocks = [*fixed, picture, *kept, more, *([tail] if keep_end else [])]
        return height_of(stack(blocks))

    while kept and height() > room:
        kept = kept[:-1]
        finding = Reason(
            kind="limit",
            code="fit.cover_list_cut",
            params={"listed": len(kept), "features": len(kept) + 1, "end_line": keep_end},
        )
    if keep_end and height() > room:
        keep_end = False
        finding = Reason(kind="limit", code="fit.cover_end_cut", params={"features": len(kept) + 1})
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
    picture_reasons: list[Reason] | None = None,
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
    block, choice = _picture_block(style, lead)
    ideal = render(style, block, {}, frame.content_px, cuts, item=lead, type_scale=frame.type_scale)
    if not ideal:
        return _fit_lines([], fixed, lines, tail, room)
    shrink = ideal[0].height_px / ideal[0].w_px if ideal[0].w_px else 1.0
    floor_px = _floor(style, lead, ideal[0].w_px)
    need = height_of(stack([*fixed, *lines, tail]))
    avail = room - need
    if picture_reasons is not None:
        picture_reasons.append(choice)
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
    """A list row, then the end line, give way until the page holds what it prints.

    The order is round 5's pinned rule: the closing line never loses to the list, so a row
    pays first - the folio's own step (`above_folio`) included. The end line goes only
    when no row is left to give.
    """
    if height_of(stack([*fixed, picture, *lines, tail])) <= room:
        return picture, lines, True, None
    # A row gives way before the closing line ever does: the rows are cut against the room
    # the tail still stands in, so the end line survives the folio's step.
    kept = _fitted_lines([*fixed, picture, tail], lines, room)
    if height_of(stack([*fixed, picture, *kept, tail])) <= room:
        return (
            picture,
            kept,
            True,
            Reason(
                kind="limit",
                code="fit.cover_list_cut",
                params={"listed": len(kept), "features": len(lines), "end_line": True},
            ),
        )
    # The end line (its statement and its minutes) goes only when no row is left to give.
    if height_of(stack([*fixed, picture, *kept])) <= room:
        return (
            picture,
            kept,
            False,
            Reason(kind="limit", code="fit.cover_end_cut", params={"features": len(kept) + 1}),
        )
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


def _picture_block(style: Style, lead: ItemFacts) -> tuple[str, Reason]:
    """The cover's picture block and its choice reason, from the picture's own shape."""
    return picture_block(style, lead)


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
