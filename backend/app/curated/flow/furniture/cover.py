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
from ..keyed import Keyed
from ..pairing import pairing_items
from ..pieces import item_words, printed_length, src_key
from . import cover_air, cover_head, cover_inside, cover_opening, cover_promise, cover_rundown
from .cover_air import above_folio, quiet_air, stack_tail, tail_gap, to_the_foot
from .cover_quiet import NARROW_FRAME_PX, quiet_block, quiet_index
from .cover_rundown import rundown_page
from .covers import (
    LAYOUTS,
    CoverLayout,
    covers_for,
    lead_family,
    picture_block,
)
from .desk_contents import quiet_sentence
from .head import cover_box
from .page import Owner, blank, other_features, own, render, stack, unsaid, written
from .rows import Row, layout_rows, row_groups
from .words import cover_words, fact, keyed_words, lead_words

#: The display steps a type-led cover tries, largest first. Style data names the blocks;
#: a cover shape absent here is already set at display weight (the quiet fold) or carries a
#: still. The fit keeps the first step whose lead, opening, plate and foot all stand.
TYPE_LED_STEPS: Mapping[str, tuple[str, ...]] = {
    "type-only": ("cover-lead-type-opening-big", "cover-lead-type-opening"),
    "sections": ("cover-sections-display",),
}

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
    choices = covers_for(plan, facts, lead_family(style))
    layout = next(
        (one.layout for one in choices if one.layout.name == layout_name), choices[0].layout
    ) if choices else LAYOUTS["type-only"]
    head = cover_head.compose(style, plan, frame, cuts, findings)
    why = cover_promise.why_line(style, plan, cuts, frame)
    why_band: list[list[Part]] = [why] if why else []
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
            why=why_band,
        )
    box = cover_box(style, plan, frame, cuts)
    lead = fact(facts, plan.lead)
    if not layout.picture or not has_still(lead):
        # A cover whose layout prints no picture, or whose lead's picture the facts refuse (a
        # void, a spacer, a headshot): the fitter reads the facts, so the copy without a
        # picture is how a layout says "type only" without a second code path. A frame that
        # would paint nothing prints type instead (the owner's rule, 17 November).
        lead = lead.model_copy(update={"picture": None})
    room = above_folio(box, style).height_px
    # The opening promise: every active desk, numbered without a gap, its page and minutes,
    # then one line from the edition's own art direction saying why today looks so. The quiet
    # cover has its own fold, so it is not given a second index here.
    promise = (
        cover_promise.compose(style, plan, cuts, frame, pages, why)
        if plan.desks and layout.name != "quiet"
        else None
    )
    if promise is not None and findings is not None:
        findings.append(promise.reason)
    opening: list[Part] = []
    plate: list[Part] = []
    inside: cover_inside.Inside | None = None
    if layout.name == "type-only":
        opening = cover_opening.compose(style, lead, cuts, frame)
        inside = cover_inside.choose(plan, facts, pages)
        if inside is not None:
            plate = cover_inside.plate(style, inside, plan, cuts, frame)
            if findings is not None:
                findings.append(inside.reason)
    front: list[list[Part]] = [head, *why_band]
    if promise is not None:
        front.extend(promise.index)
    # A layout block prints the edition's own words (`{edition.items}   {edition.minutes}`
    # for the briefing, `{edition.statement}` for the contents) as well as the lead's, and
    # an unfilled slot prints nothing at all.
    # The sections cover's lead and picks are its own primitives, not a rows band; the
    # briefing and the rundown still print the rows their layout blocks ask for.
    day_rows = [] if layout.name == "sections" else layout_rows(layout, plan, facts)

    # An opening cover sets its headline at the reader's reading step, not the poster step:
    # the page is the story's first page, so its own words need the room (mockup C).
    type_block = (
        "cover-lead-type-opening"
        if layout.name == "type-only" and opening and "cover-lead-type-opening" in style.blocks
        else _lead_block(style, layout, lead)
    )
    block = quiet_block(style, layout, frame) or type_block

    def body_of(rows: list[Row] | list[Keyed], block_name: str | None = None) -> list[Part]:
        """The layout block, with the edition's words and the day's rows.

        Each row becomes a `Keyed` row, so the number a row states and its ledger key
        travel together into the measured part instead of being matched later.
        """
        keyed_rows = [
            row if isinstance(row, Keyed) else Keyed(str(row), row.numbers) for row in rows
        ]
        return render(
            style,
            block_name or block,
            {**cover_words(style, plan), **lead_words(style, plan, lead, pages)},
            frame.content_px,
            cuts,
            item=lead,
            rows=keyed_rows,
            type_scale=frame.type_scale,
        )

    body = body_of(list(day_rows))
    # A type-led cover has no picture, so its headline is the picture. `type-cover.html`
    # sets the statement headline at 50-58 px and the opening at 44 px; the Look's own
    # 56 px and 40 px display tokens are those two steps. Try the larger one first and
    # keep it when the opening, plate and end line still stand inside the cover's box.
    if layout.name in TYPE_LED_STEPS:
        # One rule for every type-led cover: try this shape's display step first and keep
        # it when the page still holds its own furniture. The step blocks are style data,
        # keyed by the cover shape, so a new Look adds a token instead of a branch here.
        steps = [name for name in TYPE_LED_STEPS[layout.name] if name in style.blocks]
        extras = [band for band in (opening, plate) if band]
        for candidate in steps:
            trial = body_of(list(day_rows), candidate)
            trial_tail = render(
                style,
                "cover-end",
                unsaid(trial, cover_words(style, plan)),
                frame.content_px,
                cuts,
                type_scale=frame.type_scale,
            )
            if height_of(stack([*front, trial, *extras, trial_tail])) <= room:
                block, body = candidate, trial
                break
        else:
            if steps:
                block = steps[-1]
                body = body_of(list(day_rows), block)
    # A row wider than the measure wraps to a second line (§15 rule 9: a headline is never
    # cut), and a row that cannot print in two gives way. Both are the day's own material,
    # so the body is rendered again with the lines the rows actually print.
    groups, row_finding = row_groups(day_rows, body, frame.content_px, cuts)
    flat = [line for group in groups for line in group]
    if [str(row) for row in flat] != [str(row) for row in day_rows]:
        body = body_of(flat)
    tail = render(
        style,
        "cover-end",
        unsaid(body, cover_words(style, plan)),
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    pairing = _pairing(style, plan, facts, cuts, frame) if pairing_on_cover else []
    lines: list[list[Part]] = []
    listed: list[str] = []
    # The quiet cover has no ranked cast to open: a day with no other story (or one) prints
    # the lone lead and keeps its picks in the contents, which indexes them anyway. That
    # absence is the cover's own rule, stated as a reason (`fit.cover_picks_absent`).
    picks_absent: Reason | None = None
    if layout.name == "quiet":
        others = other_features(style, plan)
        picks_absent = Reason(
            kind="layout", code="fit.cover_picks_absent", params={"picks": len(others)}
        )
        others = []
    else:
        # The sections cover's ranked picks: the lead leads at display weight, these follow
        # at row weight (the lead is never in the list).
        others = other_features(style, plan)
    rank_block = (
        "cover-rank-row-phone"
        if frame.width_px < NARROW_FRAME_PX and "cover-rank-row-phone" in style.blocks
        else "cover-rank-row"
    )
    for number, item_id in enumerate(others[: layout.list_rows] if layout.list_rows else others, 2):
        item = fact(facts, item_id)
        lines.append(
            render(
                style,
                rank_block,
                {
                    **item_words(style, item, plan.ledger),
                    "rank.number": str(number),
                    "item.length": printed_length(style, plan, item),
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
                **cover_words(style, plan),
                "edition.features": keyed_words(
                    plan, str(len(plan.features)), ("edition.features",)
                ),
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
    # The pointer is the quiet cover's only other foot line, so it prints there even when the
    # edition is too short for a contents page: `→ page 2` is where the picks went.
    if layout.name == "quiet":
        # The fold: the day's honest tenants under the lead. One index row names its single
        # active desk and page; the shared quiet sentence and the minutes close the foot. The
        # quiet cover spends no contents page, so the body begins on page 2 (`book`).
        more = render(
            style,
            "cover-quiet-fold",
            {
                **cover_words(style, plan),
                "edition.index": quiet_index(plan, pages),
                "edition.quiet_sentence": quiet_sentence(style, plan),
            },
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
    if layout.name == "sections":
        # The opening index states every active desk, its page and its minutes above the
        # lead. A second digest under the picks would say the same thing twice, so the
        # contents pointer rides alone in the foot. It rides in `more`, which the fitter
        # never drops, so a ranked pick gives way before it.
        more = stack_tail([more], tail_gap(style))
    elif layout.name == "quiet":
        # The quiet fold is the whole foot: it already states the desks, the index row and
        # the minutes, so no second desk line and no extent line are printed under the lead.
        tail = []
    # A narrow frame may not hold the display lead *and* the paper's own furniture. The display
    # headline is the largest thing on a sections cover, so it is what the page spends to set
    # one: when the display block and the desk line cannot both stand, the cover keeps the same
    # hierarchy at row weight (the style's compact block) and states the demotion, rather than
    # buying display type with the end line (§15 rule 9).
    lead_cut: Reason | None = None
    if layout.name == "sections" and height_of(stack([*front, body])) > room - height_of(tail):
        body = body_of([], "cover-sections-compact")
        lead_cut = Reason(
            kind="limit",
            code="fit.cover_lead_cut",
            params={"frame": frame.frame_id, "display": "row"},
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
    finding = finding or cut or picks_absent or row_finding or lead_cut
    # The layout's own rows give way last, one row (with its wrapped line) at a time: a cover
    # that cannot hold the day's briefs still prints as many as it holds, and says so, rather
    # than printing past its box.
    while (
        groups
        and height_of(stack([*fixed, picture, *kept, more, *([tail] if keep_end else [])])) > room
    ):
        groups.pop()
        body = body_of([line for group in groups for line in group])
        fixed: list[list[Part]] = [*front, body, *extra, pairing]
        finding = Reason(
            kind="limit",
            code="fit.cover_rows_cut",
            params={"rows": len(groups), "overflow_px": height_of(stack([*front, body]))},
        )
    parts = stack([*fixed, picture, *kept, more, *([tail] if keep_end else [])])
    if layout.name == "quiet":
        # A quiet cover's air is NAMED air: at most two stated fields (after the masthead
        # and above the closing furniture), each no deeper than a quarter of the page. The
        # spare is never spread evenly between every part, which read as loose, not quiet.
        closing = len(more) + (len(tail) if keep_end else 0)
        parts, short = quiet_air(parts, len(head), closing, room, frame)
        if short > 0 and finding is None:
            finding = Reason(kind="limit", code="fit.cover_short", params={"spare_px": short})
    else:
        parts = to_the_foot(parts, room)
    # The index, why-line and opening carry their own groups; the Inside plate names the
    # item whose still it prints so a reader can check the pointer.
    signature_owners = [(None, "cover:why")] * len(why) + [
        (None, "cover:index")
        for band in (promise.index if promise is not None else [])
        for _part in band
    ]
    rank_and_list: list[Owner] = []
    for line, item_id in zip(kept, listed, strict=False):
        for part in line:
            is_number = (
                part.type == "text"
                and bool(part.lines)
                and all(text.text.strip().isdigit() for text in part.lines)
            )
            rank_and_list.extend(own([part], item_id, "cover:rank" if is_number else "cover:list"))
    owners = [
        *blank(head),
        *signature_owners,
        # the block the cover actually drew, so the variety measure and the report read the
        # shape rather than one name for every layout
        *own(body, plan.lead, block),
        *[(None, "cover:opening")] * len(opening),
        *([(inside.item_id, "cover:inside")] * len(plate) if inside is not None else []),
        *blank(picture),
        # a pairing row names the paired item it prints, so a reader can open it
        *(
            (part.line_ids[0] if part.line_ids else None, f"pairing:{plan.lead}")
            for part in pairing
        ),
        *rank_and_list,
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
            **{item_id: pages[item_id] for item_id in listed[: len(kept)] if item_id in pages},
        },
        finding=finding,
    )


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
