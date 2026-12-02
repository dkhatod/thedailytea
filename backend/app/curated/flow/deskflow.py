"""The paper's desks: each one printed once, in its own format (plan §8.0).

The owner's decision of 16 November: a paper prints its desks — News, Local, Watching,
Listening, Long reads, More — in the reader's order, every day. A busy day gives a desk more
room; it never moves the desk. A desk with nothing new prints one line in the contents and no
page.

This module is the procedure that walks the desks; `sections.py` still builds one section and
`desks.py` still knows the formats. It sits here, and not in `sections.py`, because the two
responsibilities are different: the builder builds a section, this decides which sections a day
has. The names it reads from the builder are its own working state, the same ones `build()`
uses on the legacy path; importing them keeps one implementation of a feature's sections.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Feature
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from . import program, templates
from .columns import Item
from .compose_page import PageFiller
from .crown import CrownedFiller
from .desk_words import section_id
from .desks import (
    DESK_BLOCK_PX,
    DeskPlan,
    format_spec,
    has_still,
    listed,
    returned_rows,
)
from .desks import more as desk_more
from .desks import opener as desk_opener
from .desks import rows as desk_rows
from .errors import FlowError
from .feature_sections import _article, _lead, _ordered
from .pieces import block_item, item_words
from .row import meta_words
from .section_types import SECTION_ARTICLE, Built, make_section
from .sections import _flush_notices, _mixed, _notices, _place


def build_desks(state: Built) -> None:
    """Every desk of the plan, in the order it gives, each in its own format (§8.0).

    A desk prints its front, then what it owns: its features by the style's section rules, its
    briefs, its events, its stills or its digest rows. A notice run flushes inside its desk, so
    neither a run nor a tempo yield crosses a desk boundary, and a desk with nothing new prints
    no page: the contents says its one line (DK0382's brief).
    """
    plan = state.plan
    width = min(DESK_BLOCK_PX, state.frame_width)
    after_listing = False
    for desk in plan.desks:
        state.desk_id = desk.desk_id
        owned = set(desk.item_ids)
        features = [f for f in _ordered(plan) if f.item_id in owned] if plan.features else []
        lead = next((f for f in features if f.item_id == plan.lead), None)
        start = len(state.sections)
        # The desk's `source, n more` tail is a rundown line of this desk (the design's fill
        # ladder). It is read here, before the desk is built, so a poured desk can print it
        # under its own rows; a composed desk cannot take it (its pages are measured whole),
        # so it is not given a page of its own (the live day's a4 p11, fill 0.09).
        tail = desk_more(
            state.style,
            plan,
            desk,
            state.facts,
            width=width,
            cuts=state.cuts,
            type_scale=state.type_scale,
        )
        if desk.format == "feature":
            # A feature desk is the old paper: the style's own sections, then its row list.
            print_features(state, features)
            _flush_notices(state)
            items = [
                *desk_rows(
                    state.style,
                    desk,
                    state.facts,
                    desk_groups(state, desk),
                    width=width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                ),
                *tail,
            ]
            tail = []
            _append_rows(state, desk, items, width)
        else:
            # Every other format prints every item it owns in that format's own shape. A
            # briefing opens its desk with READS — its strongest articles, each cut to the desk's
            # page cap, as many as its reading room allows — and prints the rest as briefs
            # (owner, D149: turning Long reads off never demotes the day's best articles to
            # rows). The count is the ledger's room, not a code number (ADR-0114: a count band).
            print_features(state, _reading_front(state, desk, features))
            ids = [
                one
                for one in _desk_item_ids(state, desk)
                if (lead is None or one != lead.item_id) and one not in state.paired
            ]
            if format_spec(state.style, desk).body_shape == "program":
                # A format that states the programme slate is the Screening Room (§14.6, the
                # owner's r10 plan): a marquee, then the numbered slate. It pours as one
                # full-measure column, so no row ever stands beside a hole.
                _watch_program(state, desk, ids, stage=_stocked(state, desk))
            elif ids and format_spec(state.style, desk).group_by is not None:
                # A format that groups its rows under a stated fact is a listing (the agenda's
                # week): its shape is the day head and the rows under it, not a dominant band
                # and a cast, so it pours as row sections and a day head leads each block.
                # One section, not one a day: the pour prints a section's head once and
                # continues its rows on the next page, so a day per section still splits a long
                # day headlessly (30 Nov a4 p8 opened on "19:30 Cabaret") AND cost a page
                # (30 Nov measured 2 pages as one section, 4 as one a day). A day head repeated
                # on a continuation page is the pour's to print, and the pour is NR1's file.
                _append_rows(
                    state,
                    desk,
                    desk_rows(
                        state.style,
                        desk,
                        state.facts,
                        listed(state.style, desk, state.facts, ids),
                        width=width,
                        cuts=state.cuts,
                        type_scale=state.type_scale,
                    ),
                    width,
                )
            elif ids:
                # A department prints in rows across the content width: the row is the unit
                # the pour places, so its cells are level and the page cannot leave a hole
                # (DK0404). §15 rules 3-4: a department page needs one dominant piece and a
                # cast, so the page is composed band by band (`flow/compose_page.py`), not
                # poured: a pour ends its last column short, and a 400 px band of air under one
                # row was the measured cause of 23 failing spreads on the live day (DK0406).
                filler, opening_px = _composer(state, desk, ids)
                _append_pages(state, desk, filler, state.frame_width, opening_px)
            # A desk with no rows after the lead and the pairings prints no header-only
            # page: the contents gives it its one line (§8.0). Fullstory's News p5 was
            # exactly that page.
        if tail:
            _drop_tail(state, desk, lines=len(tail), start=start)
        # A cover that could not hold the lead's pairing hands its items here, after the lead
        # (`_lead` fills `state.returned` while it prints): the desk that owns them prints rows.
        returned = [one for one in state.returned if one in owned]
        if returned:
            state.returned = [one for one in state.returned if one not in owned]
            _append_rows(
                state,
                desk,
                returned_rows(
                    state.style,
                    state.facts,
                    returned,
                    width=width,
                    cuts=state.cuts,
                    type_scale=state.type_scale,
                ),
                width,
            )
        if len(state.sections) == start:
            # Nothing printed: the desk takes one line in the contents and no page (§8.0).
            continue
        if after_listing:
            # A listing ends where its last row ends, and the next desk brings its own ground
            # and its own head. Sharing the listing's page, a Screening Room marquee printed
            # its title across Local's last rows on a dark ground (1 Dec a4 p10).
            state.sections[start] = replace(state.sections[start], starts_page=True)
        if _owns_pages(state, desk):
            # A desk the paper draws as a form prints its sheets, not a pour: its section
            # starts its own page, so its rows never stand under another department's
            # (the 1 Dec paper's anime rows on the News page, EXTENSIBILITY-GAPS G17).
            state.sections[start] = replace(state.sections[start], starts_page=True)
        _open_section(state, start, desk)
        after_listing = format_spec(state.style, desk).group_by is not None
    state.desk_id = None


def _owns_pages(state: Built, desk: DeskPlan) -> bool:
    """Whether the paper draws this desk as a form: its route names a composition.

    The route is the editor's decision and the recipe is style data, so this reads two
    records and names no section. A desk whose recipe composes draws whole pages; a desk
    that names none pours rows into the paper's own columns.
    """
    art = state.plan.art
    selections = art.routes or ((art.route,) if art.route is not None else ())
    for selection in selections:
        if selection is None or selection.desk_id != desk.desk_id:
            continue
        recipe = state.style.form_recipes.get(selection.drawer or "")
        if recipe is not None and recipe.composition is not None:
            return True
    return False


def _character(state: Built, desk: DeskPlan) -> dict[str, object]:
    """The section a desk's rows print in: its own row states the stock and the section id.
    A desk that states neither keeps the format's name and the paper's stock (amendment 35).
    """
    record = state.style.desk_row(desk.desk_id)
    if record is None:
        return {"section_id": desk.format}
    return {
        "section_id": record.section or desk.format,
        "stock": record.stock and _stocked(state, desk),
    }


def _drop_tail(state: Built, desk: DeskPlan, *, lines: int, start: int) -> None:
    """A composed desk's `source, n more` line is not given a page of its own.

    The line is true, but one row does not make a page: on the live day it opened a4 page 11
    at fill 0.09 (`rhythm.underfill` + `rhythm.divider`). The end panel already names every
    source, so nothing is lost from the paper; the edition states the choice, as it states
    every automated choice (`layout.rundown_more_dropped`).
    """
    if len(state.sections) == start:
        return
    state.sections.append(
        make_section(
            state,
            name=desk.format,
            items=(),
            width_px=state.frame_width,
            **_character(state, desk),
            finding=Reason(
                kind="layout",
                code="layout.rundown_more_dropped",
                params={"desk": desk.desk_id, "lines": lines},
            ),
        )
    )


def _watch_program(state: Built, desk: DeskPlan, ids: list[str], *, stage: bool) -> None:
    """The Screening Room: the marquee section, then the numbered program slate (§14.6, r10).

    Two sections, because they are two shapes: the marquee opens a page of its own on the Look's
    ground (`stock`) and the slate continues under it and after it, back on the paper. The head
    `_open_section` prints stands on the marquee's page, above the still, where a program's title
    belongs. A desk with one item prints the marquee and no slate.
    """
    width = state.frame_width
    lead = program.marquee(
        state.style,
        state.facts,
        ids,
        width=width,
        cuts=state.cuts,
        type_scale=state.type_scale,
        desk_id=desk.desk_id,
    )
    shown = list(ids)
    if lead is not None:
        # The marquee is the item the program printed, not the head of the list: a list whose
        # head another shape took would print its rank 1 twice or not at all.
        shown = [one for one in ids if one != lead.item_id]
        state.sections.append(
            replace(
                make_section(
                    state,
                    name=desk.format,
                    items=(lead,),
                    width_px=width,
                    **_character(state, desk),
                ),
                # The stage: the marquee page is drawn on the Look's own ground (House's dark
                # green stock, Daylight's paper tint), so one law prints two temperatures. It
                # stands on the desk's first page, which only `starts_page` can promise.
                stock=stage or bool(_character(state, desk)["stock"]),
                starts_page=stage,
            )
        )
    _append_rows(
        state,
        desk,
        program.slate(
            state.style,
            state.facts,
            shown,
            width=width,
            cuts=state.cuts,
            type_scale=state.type_scale,
            desk_id=desk.desk_id,
        ),
        width,
    )
    # A row the program printed is printed: the row `build_desks` prints for the lead's pairing
    # would state the same video's title a second time, at another width.
    printed = set(ids)
    state.returned = [one for one in state.returned if one not in printed]


def _stocked(state: Built, desk: DeskPlan) -> bool:
    """Whether this desk's marquee page carries the edition's one interior stage.

    A stage is a page drawn on the Look's ground, so it is never the paper's last page: beside
    the back cover it reads as a second cover. A desk that closes the paper therefore stages
    nothing — the paper's last desk is the one answered here, and every other desk has a section
    of its own after it. The cover is never at risk: the contents page stands between it and
    the body (the cover is page 1, the contents page 2).
    """
    printed = [one.desk_id for one in state.plan.desks if one.item_ids]
    return bool(printed) and printed[-1] != desk.desk_id


def _across(state: Built, desk: DeskPlan) -> int:
    """How many cells a row holds in this frame: never more than the page can keep legible.

    A phone is one 342 px column: three cells would be 103 px wide and a word would not fit.
    A row of one takes the page, so the phone prints every cell at its own width.
    """
    wanted = format_spec(state.style, desk).rows_across
    if state.frame_width < 520:
        return 1
    return min(wanted, max(len(state.column_widths), 1))


#: The arrangements that open a department with a dominant module.
MODULE_ARRANGEMENTS = ("brief_columns", "hero_rows", "digest_columns")


def _module(state: Built, desk: DeskPlan, ids: list[str]) -> tuple[Item | None, list[str]]:
    """The one dominant piece a department opens with, and the items left for its rows.

    Watching opens on a hero still (`watch-hero`), and any other department opens on its first
    pictureless-cast piece with a picture (`second-module`): a picture and a headline at the
    page's own measure. The module is what gives a spread its dominant (§15 rule 3); a
    department with no picture keeps its rows and no module.
    """
    for item_id in ids:
        item = state.facts.get(item_id)
        if item is None or not has_still(item):
            continue
        # A still with no measured pixels is a frame with nothing in it. The row
        # keeps the story's words; the next pictured item may open the module.
        capacity = of(item.picture).capacity if item.picture is not None else None
        if capacity is None or capacity.px_w is None or capacity.px_h is None:
            continue
        spec = format_spec(state.style, desk)
        block = spec.module_block if state.frame_width >= 520 else spec.module_block_narrow
        values = {**item_words(state.style, item), "item.meta": meta_words(item)}
        module = block_item(
            state.style,
            block,
            values,
            state.frame_width,
            state.cuts,
            item=item,
            item_id=item_id,
            group_id=f"rundown:desk:{desk.desk_id}:{item_id}",
            type_scale=state.type_scale,
        )
        return module, [one for one in ids if one != item_id]
    return None, ids


def _desk_item_ids(state: Built, desk: DeskPlan) -> list[str]:
    """Every item the desk owns, in the plan's reading order, once each."""
    order = [*state.plan.order, *desk.item_ids]
    seen: set[str] = set()
    out: list[str] = []
    for item_id in order:
        if item_id in desk.item_ids and item_id not in seen and item_id in state.facts:
            seen.add(item_id)
            out.append(item_id)
    return out


def _append_rows(state: Built, desk: DeskPlan, items: list, width_px: int | None) -> None:
    """One section of the desk's own rows, in its format: the desk's items in that shape."""
    if not items:
        return
    state.sections.append(
        make_section(
            state,
            name=desk.format,
            items=tuple(items),
            width_px=width_px,
            **_character(state, desk),
        )
    )


#: The templates a format tries, in the order the judge sees them: a page that opens on a
#: still across the measure reads as a newspaper spread, so it is tried first wherever the
#: day has stills (the owner's mixed spreads, plan §8.0). A format's DISPLAY names follow the
#: still bands: a day with no still to open on opens on one piece of text at the page measure
#: instead of on two brief rows of one weight, which is the mass `rhythm.dominance` wants.
TEMPLATE_ORDER: dict[str, tuple[str, ...]] = {
    "briefing": ("still_hero", "second_still", "display_page", "briefing_lead"),
    "digest": ("second_still", "display_page", "briefing_lead", "grid_of_stills"),
    "feature": ("second_still", "display_page", "briefing_lead"),
    "agenda": ("briefing_lead", "display_page"),
}


def _composer(state: Built, desk: DeskPlan, ids: list[str]) -> tuple[PageFiller, int]:
    """The page compositor for one department, and the band it opens on's measured height.

    The order is the one the judge would try (`TEMPLATE_ORDER`), and the material decides: a
    department with no landscape still cannot open on a hero, a day of text with no deck to set
    has no display piece, and the first name that answers is the page's shape — unless the
    search chose one (`state.templates`), which is tried first and kept when it still fits.
    The choice leaves `page.template` on the section, so a reader of the record sees which
    template printed and what the search scored it (ADR-0088 amendment 01's layout reason).
    """
    frame = next((one for one in state.style.frames if one.content_px == state.frame_width), None)
    filler = PageFiller(
        style=state.style,
        cuts=state.cuts,
        facts=state.facts,
        ids=tuple(ids),
        template=templates.TEMPLATES[0],
        content_px=state.frame_width,
        column_px=state.column_width,
        gutter_px=state.gutter_px,
        desk_id=desk.desk_id,
        line_px=frame.line_px if frame is not None else 24,
        ledger=state.plan.ledger,
        band_gap_px=state.style.tokens.spacing_px[1],
        type_scale=state.type_scale,
        drawn=state.drawn,
    )
    options = _options(state, desk)
    # A band that fills more than nine tenths of the page cannot share it with its cast, so a
    # template that opens on one is not a page this department can print (§15 rule 3).
    body_px = _body_px(state)
    if state.templates.get(desk.desk_id) == templates.CROWNED_CAST:
        # The crowned pass (arrange._search_crowned) asks this department to crown the lead of
        # its first-fit page: the base template is chosen exactly as it would be without the
        # sentinel, and the filler only changes the opener page's first band.
        options = [one for one in options if one.name != templates.CROWNED_CAST]
    chosen = next(
        (
            (one, height)
            for one in options
            if 0 < (height := filler.opening_px(one)) <= body_px * 0.9
        ),
        (options[0] if options else filler.template, 0),
    )
    if chosen[0] is not filler.template:
        filler = replace(filler, template=chosen[0])
    if state.templates.get(desk.desk_id) == templates.CROWNED_CAST:
        return CrownedFiller.from_filler(filler, crowns=state.crowns), chosen[1]
    return filler, chosen[1]


def _options(state: Built, desk: DeskPlan) -> list[templates.Template]:
    """The templates this department's format offers, the searched one first.

    The search (`arrange.choose`) hands its winner in by desk id; it leads, so a template that
    beat the first fit on the whole paper is the one that prints. It is not tried alone: the
    winner was composed against the same material, but a template the material cannot open on
    is not a page (the fit test below), and the format's order is the fallback.
    """
    named = state.templates.get(desk.desk_id)
    order = [named] if named else []
    order += [one for one in TEMPLATE_ORDER.get(desk.format, ("briefing_lead",)) if one != named]
    return [one for name in order if (one := templates.by_name(name)) is not None]


def _append_pages(
    state: Built,
    desk: DeskPlan,
    filler: PageFiller,
    width_px: int,
    opening_px: int = 0,
) -> None:
    """One section a department, composed page by page (the page kit's make-up, §15)."""
    if filler.done:
        return
    state.sections.append(
        make_section(
            state,
            name=desk.format,
            items=(),
            width_px=width_px,
            pages=filler,
            **_character(state, desk),
            finding=template_reason(filler.template, opening_px, _body_px(state)),
        )
    )


def _body_px(state: Built) -> int:
    """The page's body box: the height a template's opening band fills a share of."""
    frame = next((one for one in state.style.frames if one.content_px == state.frame_width), None)
    if frame is None:
        return 0
    return frame.height_px - frame.margin_top_px - frame.margin_bottom_px


def template_reason(template: templates.Template, height_px: int, body_px: int) -> Reason | None:
    """The layout reason a department's template leaves: its name and the band's own measure.

    `score` is the share of the page's body box the opening band fills — what the engine measured
    about the choice. It is not a rhythm verdict: the judge is `critic.rhythm`'s, and
    `arrange.py` states that score where the whole paper is scored.
    """
    if body_px <= 0:
        return None
    return Reason(
        kind="layout",
        code="page.template",
        params={"name": template.name, "score": round(height_px / body_px, 3)},
    )


def _open_section(state: Built, start: int, desk: DeskPlan) -> None:
    """A section's opener stands at the top of the page where the section starts (§8.0).

    There are no divider pages (the owner's decision of 16 November 2026): the opener is the
    head of the section's own first section — its name, today's count and its minutes — and
    the section's items follow on the same page. `starts_page` keeps a section from opening
    under the last one.
    """
    parts = desk_opener(
        state.style,
        desk,
        state.facts,
        _desk_item_ids(state, desk),
        count=len(desk.item_ids),
        width=state.frame_width,
        cuts=state.cuts,
        type_scale=state.type_scale,
        ledger=state.plan.ledger,
    )
    first = state.sections[start]
    # The section's own head moves down by the opener: two blocks each start at y 0, and a
    # head that is not moved prints on top of the opener (the lead's title over "News").
    moved = sum(part.height_px + part.glue_px for part in parts)
    # §15 rule 2: a section that starts takes a page *only when the page has no room for it*.
    # The pour already moves a head that does not fit, so a short department shares its page
    # with the next one (`rhythm.underfill` was the cost of forcing every department to a page).
    state.sections[start] = replace(
        first,
        head=tuple(parts) + tuple(replace(part, y_px=part.y_px + moved) for part in first.head),
    )


def print_features(state: Built, features: Sequence[Feature]) -> None:
    """Each feature printed by the section the style's rules give it, in this order."""
    for feature in features:
        item = state.facts.get(feature.item_id)
        if item is None:
            raise FlowError(f"the plan features `{feature.item_id}`, which the facts lack")
        # No note prints on a page any more (the owner's decision, 16 November): a reason sits
        # in the editorial plan, where the reader shows it behind a tap.
        feature_notes: list = []
        if feature.item_id == state.plan.lead:
            _lead(state, feature, item, feature_notes)
        elif section_id(state.style, feature, item) == SECTION_ARTICLE:
            _flush_notices(state)
            _article(state, feature, item, feature_notes)
        elif not item.body:
            _place(state, _notices(state).add(feature, item, feature_notes))
        else:
            _flush_notices(state)
            _mixed(state, feature, item, feature_notes)


def _reading_front(state: Built, desk: DeskPlan, features: Sequence[Feature]) -> list[Feature]:
    """The desk's features that print as READS: the strongest that fit its reading room.

    A desk's front is reads and its list is briefs (owner, D149). How many reads is what the
    edition's room allows — the desk's own printed minutes from the ledger — never a fixed
    count: a quiet day opens one read, a full day several, and the rest of the day's articles
    print as briefs. Each read is cut to the desk's `page_cap` by the settle, so a read cannot
    outgrow the paper.

    Every feature whose body the paper will not pour stays a brief: a notice, an item with no
    cut, or a story whose own mode is not a full read.
    """
    pours = [
        feature
        for feature in features
        if feature.cut is not None and feature.mode == "full" and state.facts[feature.item_id].body
    ]
    if not pours:
        return []
    room = _reading_room(state, desk)
    depth = state.plan.inputs.preset.time
    allowance = read_allowance(state.style, desk, depth)
    spends = _ledger_numbers(state)
    taken: list[Feature] = []
    spent = 0.0
    for feature in sorted(pours, key=lambda one: -one.weight):
        minutes = spends.get(f"item.{feature.item_id}.printed")
        if minutes is None:
            # An unpriced cut (a plan without a ledger) prints as a brief: the paper never
            # promises a read it cannot length.
            continue
        if len(taken) >= allowance:
            break
        if taken and spent + minutes > room:
            break
        taken.append(feature)
        spent += minutes
    taken_ids = {feature.item_id for feature in taken}
    for feature in pours:
        if feature.item_id in taken_ids:
            continue
        state.read_demoted.append(
            Reason(
                kind="editor",
                code="news.read_demoted",
                params={
                    "item": feature.item_id,
                    "desk": desk.desk_id,
                    "cause": "read_max",
                    "shape": state.style.pages.shape(depth).name,
                    "page_target": _target(state.style, depth),
                    "reads_max": allowance,
                },
            )
        )
    # The reads print in the reader's order, never in the order they were chosen.
    order = {feature.item_id: index for index, feature in enumerate(features)}
    return sorted(taken, key=lambda one: order[one.item_id])


def read_allowance(style: Style, desk: DeskPlan, depth: str = "") -> int:
    """How many reads this desk may open with: the edition shape's own numbers (D150/D151).

    The shape is the reader's length (`preset.time`), and it states the page target and the read
    bounds for the PRINT frame — the frame the edition counts its pages on, `style.frames[0]`.
    Every frame reads the same numbers, so the phone opens the same reads as the sheet. One read
    costs at most its desk's `page_cap` pages and the rest of the paper takes about as many pages
    again, so the reads may take half the budget. A style that states no target lets the reading
    room decide alone.
    """
    shape = style.pages.shape(depth)
    frame = next(
        (one for one in shape.frames if one == style.frames[0].frame_id),
        next(iter(shape.frames), ""),
    )
    numbers = shape.frames.get(frame)
    if numbers is None:
        return 1
    row = style.desk_row(desk.desk_id)
    cap = max(1, (row.page_cap if row is not None and row.page_cap else 1))
    if numbers.page_target <= 0:
        return max(1, numbers.reads_max)
    affordable = numbers.page_target // (2 * cap)
    return max(numbers.reads_min, min(numbers.reads_max, affordable))


def _target(style: Style, depth: str) -> int:
    """The print frame's page target, for a reason's parameters."""
    shape = style.pages.shape(depth)
    numbers = shape.frames.get(style.frames[0].frame_id)
    return numbers.page_target if numbers is not None else 0


def _reading_room(state: Built, desk: DeskPlan) -> float:
    """The minutes this desk may spend on its reads: its room, from the edition's ledger."""
    reason = next(
        (one for one in desk.reasons if one.kind == "room" and one.code == "usual"),
        None,
    )
    usual = float(reason.params.get("usual", 0) if reason is not None else 0)
    if usual > 0:
        return usual
    ledger = state.plan.ledger
    if ledger is None:
        return 0.0
    numbers = ledger.numbers
    key = f"desk.{desk.desk_id}.room"
    return float(numbers[key].value) if key in numbers else 0.0


def _ledger_numbers(state: Built) -> dict[str, float]:
    """Each item's estimated printed minutes, from the ledger's own keys."""
    ledger = state.plan.ledger
    if ledger is None:
        return {}
    return {
        key: number.value
        for key, number in ledger.numbers.items()
        if key.startswith("item.") and key.endswith(".printed")
    }


def desk_groups(state: Built, desk: DeskPlan) -> list[tuple[str, list[str]]]:
    """The desk's rows, in the plan's own group order, without the items already printed.

    A feature prints as its section and a pairing line prints with its feature, so neither
    returns as a row. The groups are the rundown's own: the reading order of every item the
    desks did not feature.
    """
    features = {feature.item_id for feature in state.plan.features}
    paired = set(state.paired)
    groups: list[tuple[str, list[str]]] = []
    for group in state.plan.rundown:
        ids = [
            item_id
            for item_id in group.item_ids
            if item_id in desk.item_ids
            and item_id in state.facts
            and item_id not in features
            and item_id not in paired
        ]
        if ids:
            label = state.style.labels.get(f"sections.{group.group_id}", group.group_id)
            groups.append((label, ids))
    return groups
