"""The book: an editorial plan composed into one page plan, cover to end panel.

`flow.js`'s `layout()` is the reference here: the cover and contents lead with their page
numbers, every section is poured, and the end panel closes on the last page's spare room
(§7.6). The scale search of §7.5 step 3 is not ported yet: `scale_step` is 0.

The furniture (`furniture/`) decides what prints; this module decides where it stands.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.minutes import printed_words_by_item
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, load_cut

from . import cut_trace
from .choices import Candidate, Variant
from .desk_more_count import restated_details
from .desks import desk_page, has_still
from .errors import FlowError
from .findings import layout_findings
from .form_compose import RecipePass
from .form_marks import apply_form_marks
from .form_render import render_form, will_render_form
from .furniture import contents_pages, cover_holds_pairing, cover_page
from .furniture.closing import close as close_pages
from .furniture.closing import panel_reserve
from .furniture.colophon import colophon_pages
from .furniture.contents import contents_page_count
from .furniture.covers import LAYOUTS, covers_for, family_reason, is_quiet_day, lead_family
from .furniture.head import folio, head, head_fits
from .furniture.more import more_pages, move_close, point_cue
from .glyphs import glyph_findings
from .more_entries import collect_more, ledger_with, printed_ids, spilled_from
from .pieces import length_label, pictures_of, src_key
from .plan import Edition, page_plan
from .pour import pour
from .sections import build, lead_on_cover
from .settlement import settled_plan
from .versions import require_current_inputs


def cuts_for(style: Style) -> dict[str, Cut]:
    """Every cut the style draws, loaded from its committed table (§2.6)."""
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}


def compose(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut] | None = None,
    frame_id: str = "a4",
    judge: Callable[[PagePlan, Frame], float | tuple[float, ...]] | None = None,
    goodbye: str = "",
    variants: tuple[Variant, ...] = (),
    sequence_reason: Callable[[PagePlan], Reason] | None = None,
) -> PagePlan:
    """Compose an edition's page plan in `frame_id`'s frame, at the scale it fills best.

    `judge` scores a desk paper's candidate arrangements (the caller passes
    `critic.rhythm.score`, which states the pass share, the entry share, then the clarity
    share); without one, the cheapest arrangement wins.

    `flow.js`'s `layout()`: every setting of `style.fit.scale_steps` is composed, the one with
    the least empty space is kept, and the plan says which it was (§7.5 step 3). "Least empty
    space" is the edition's own change, its pages, the room it leaves and the room the end
    panel needs, weighted by the style (`_cost`). The smallest change wins a tie, because the
    style lists 0 first and a strictly cheaper edition has to beat it. `badness` is the
    critic's.
    """
    require_current_inputs(style, plan, facts)
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    tables = dict(cuts) if cuts is not None else cuts_for(style)
    steps = list(style.fit.scale_steps) or [0.0]

    def run(
        candidate: EditorialPlan,
        already_settled: bool,
        caps: Mapping[str, int] | None = None,
    ) -> PagePlan:
        if candidate.desks:
            from . import arrange

            def composed_at(
                style: Style,
                chosen: Candidate,
                facts: Mapping[str, ItemFacts],
                cuts: Mapping[str, Cut],
                frame: Frame,
                step: float,
            ) -> PagePlan:
                return _compose_at(
                    style,
                    chosen.plan,
                    facts,
                    cuts,
                    frame,
                    step,
                    chosen.arrangements,
                    chosen.templates,
                    chosen.crowns or None,
                    goodbye=goodbye,
                    already_settled=already_settled,
                    cut_ends=caps,
                    candidate=chosen,
                )

            chosen = arrange.choose(
                style=style,
                plan=candidate,
                facts=facts,
                cuts=tables,
                frame=frame,
                steps=steps,
                compose_at=composed_at,
                cost=_cost,
                judge=judge,
                variants=variants,
                sequence_reason=sequence_reason,
            )
            if will_render_form(candidate, facts, style, frame.frame_id):
                return chosen  # the drawn form replaces the colophon, as it did before
            return _with_colophon(style, candidate, facts, tables, frame, chosen)
        from . import arrange

        editorial = variants[0].plan if variants else candidate
        reasons = (
            arrange.variant_reasons(variants[0], facts, style) if variants else ()
        )
        best: tuple[float, float, PagePlan] | None = None
        for step in steps:
            composed = _compose_at(
                style, editorial, facts, tables, frame, step,
                goodbye=goodbye, already_settled=already_settled, cut_ends=caps,
                candidate=Candidate({}, {}, {}, editorial, reasons=reasons),
            )
            cost = _cost(composed, step, style, frame)
            if best is None or cost < best[0]:
                best = (cost, step, composed)
        if best is None:  # pragma: no cover - `steps` is never empty
            raise FlowError("the style names no scale to compose the edition at")
        if will_render_form(editorial, facts, style, frame.frame_id):
            return best[2]
        return _with_colophon(style, candidate, facts, tables, frame, best[2])

    winner = run(plan, False)
    # The price is a fact about the printed page, not a prediction from the plan. The
    # first pass gives the atoms; settle from them and compose once more with that
    # ledger, so the masthead and the item labels state what the frame really printed.
    # Two passes are enough: the second paper's atoms are the ones it states.
    stable = 0
    caps: dict[str, int] = {}
    if plan.ledger is not None and plan.ledger.numbers:
        bound = cut_trace.pass_bound(plan, facts, style)
        for _ in range(bound):
            words = printed_words_by_item(winner.pages)
            settled = plan.ledger.settle(words)
            before = cut_trace.page_fingerprints(
                winner.printed_bodies, winner.pages, winner.scale_step
            )
            extent = plan.extent.model_copy(
                update={"read": settled.numbers["edition.read"].value}
            )
            plan = plan.model_copy(update={"ledger": settled, "extent": extent})
            if variants:
                first = variants[0]
                variants = (
                    cast(
                        Any,
                        SimpleNamespace(
                            axis=first.axis,
                            reason=first.reason,
                            lead_reason=first.lead_reason,
                            plan=plan,
                        ),
                    ),
                    *variants[1:],
                )
            winner = run(plan, True, caps)
            after = cut_trace.page_fingerprints(
                winner.printed_bodies, winner.pages, winner.scale_step
            )
            if before and before == after:
                stable += 1
            else:
                stable = 0
            if stable:
                break
            if winner.printed_bodies:
                # A conflicting figure lowers the cap, never lengthens the cut. The
                # ratchet's cap set is finite, so this loop cannot circle for ever.
                caps = cut_trace.lower_caps(plan, facts, style, caps, winner.printed_bodies)
        else:
            if winner.printed_bodies:
                raise FlowError(
                    "layout.cut.label_mismatch: the label figures did not settle",
                )
    if plan.ledger is not None and plan.ledger.numbers:
        # A row's length label is a printed atom, but the settled figure can make that
        # label disappear: the first pass prices it, the next paper drops it, and the
        # cut fingerprints still match. Settle that remaining drift without moving a
        # cap, so the masthead states the words the final paper actually prints.
        for _ in range(3):
            words = printed_words_by_item(winner.pages)
            settled = plan.ledger.settle(words)
            read = settled.number("edition.read").value
            if read == plan.ledger.number("edition.read").value:
                break
            extent = plan.extent.model_copy(update={"read": read})
            plan = plan.model_copy(update={"ledger": settled, "extent": extent})
            winner = run(plan, True, caps)
    return winner


def _with_colophon(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    composed: PagePlan,
) -> PagePlan:
    """Append the colophon once, after the arrangement search has chosen its paper.

    A candidate is judged on its body; the last page adds no arrangement choice and no
    cost. Composing it once, on the winner, is what keeps the search's memory bounded.
    """
    last = composed.pages[-1].n
    colophon, figures = colophon_pages(
        style,
        plan,
        facts,
        frame,
        cuts,
        findings=composed.findings,
        printed=printed_ids(*composed.pages),
        more_page=last,
        first=last + 1,
    )
    colophon = [_furnished(style, plan, facts, cuts, frame, page) for page in colophon]
    pages = [*composed.pages, *colophon]
    order = [
        *composed.reading_order,
        *(
            PrimitiveRef(page_n=page.n, index=index)
            for page in colophon
            for index in range(len(page.primitives))
        ),
    ]
    # Every count the last page prints reads the edition's ledger, never its own words
    # (ADR-0088 amendment 10 §1); the page's figures join it here, additively. An edition
    # that keeps no ledger keeps none: a ledger holding only the colophon's counts would
    # tell the critic that every other figure on the paper is unauthorised.
    ledger = composed.ledger
    if ledger is not None and ledger.numbers:
        ledger = ledger_with(ledger, list(figures))
    return composed.model_copy(
        update={"pages": pages, "reading_order": order, "ledger": ledger}
    )


def _compose_at(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    tables: Mapping[str, Cut],
    frame: Frame,
    step: float,
    arrangements: Mapping[str, str] | None = None,
    templates: Mapping[str, str] | None = None,
    crowns: Mapping[int, str] | None = None,
    goodbye: str = "",
    already_settled: bool = False,
    cut_ends: Mapping[str, int] | None = None,
    candidate: Candidate | None = None,
) -> PagePlan:
    """One edition at one scale: every section poured, the front matter, the end panel.

    The contents may need more than one page (a day with fourteen features), and every page
    number depends on how many pages stand in front of the first body page: the count comes
    first, from a form that needs no page numbers, and sets the offset the pour starts at.
    """
    if candidate is not None:
        plan = candidate.plan
        arrangements, templates = candidate.arrangements, candidate.templates
        crowns = candidate.crowns or None
    else:
        arrangements, templates = arrangements or {}, templates or {}
    if not already_settled:
        plan = settled_plan(style, plan, facts, step)
    plan = cut_trace.bind_numbers(plan, facts, style, frame.frame_id, cut_ends=cut_ends)
    # A quiet day folds its front matter into the cover: no contents page, either frame
    # (owner, capture 3057aeec), so the body begins on page 2.
    has_contents = not is_quiet_day(plan) and (
        bool(plan.desks) or len(plan.features) > style.pages.contents.min_features
    )
    offset = 1 + (contents_page_count(style, plan, facts, tables, frame) if has_contents else 0)
    opener, stated = _opener_picture(plan, facts)
    # The cover holds a video lead's pairing or hands its items to the rundown; the pour needs
    # the answer first, because a paired item leaves the rundown (§8.0, 16 November).
    on_cover = lead_on_cover(style, plan, facts) and cover_holds_pairing(
        style, plan, facts, tables, frame
    )
    # The cover is page one, and it is composed last (it needs every page number). Its still is
    # therefore reserved here, before the body is built: the registry the builder shares with
    # the compositor and the notices starts with it, so no page after the cover prints that
    # file again and the cover does not have to give up its own picture (§15 rule 8).
    claimed = _cover_claim(style, plan, facts, candidate.cover if candidate else None)
    built = build(
        style,
        plan,
        facts,
        tables,
        frame_id=frame.frame_id,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=step,
        lead_picture=opener,
        lead_picture_stated=stated,
        type_scale=frame.type_scale,
        pairing_on_cover=on_cover,
        arrangements=arrangements,
        templates=templates,
        crowns=crowns,
        drawn=claimed,
        cut_ends=cut_ends,
    )
    poured = pour(
        built,
        style=style,
        frame=frame,
        cuts=tables,
        edition=_edition(plan, style),
        offset=offset,
        reserve_px=panel_reserve(style, plan, facts, tables, frame),
    )
    body = list(poured.pages)
    recipe = RecipePass.start(plan, style, facts, built, tables, frame,
                              _edition(plan, style), offset)
    if recipe.body is not None and recipe.body.pages:
        body = recipe.body.pages
    pages = _page_of(body)
    # A video lead's page is the cover (§8.0, the owner's decision of 16 November): the build
    # prints no watch page for it in the body, so the cover states the lead as the feature it
    # prints and the page number the contents prints for it is the cover's own.
    on_the_cover = plan.lead is not None and plan.lead not in pages
    if on_the_cover:
        pages[str(plan.lead)] = 1
    picture_reasons: list[Reason] = []
    cover_findings: list[Reason] = []
    cover = cover_page(
        style,
        plan,
        facts,
        tables,
        frame,
        n=1,
        refs=pages,
        pairing_on_cover=on_cover,
        drawn=claimed,
        picture_reasons=picture_reasons,
        findings=cover_findings,
        layout_name=candidate.cover if candidate else None,
    )
    front = [cover.model_copy(update={"feats": [str(plan.lead)]}) if on_the_cover else cover]
    if has_contents:
        front.extend(
            contents_pages(
                style,
                plan,
                facts,
                tables,
                frame,
                n=2,
                refs=pages,
                rundown_page=pages.get(RUNDOWN, 0),
                desk_pages=desk_pages(plan, pages),
            )
        )
    body = close_pages(style, plan, facts, tables, frame, body, goodbye=goodbye)
    # More is the last page: it reads the counts the fronts returned after the pour and names
    # the strongest leftovers the paper did not print. Nothing here mutates the plan.
    spilled = spilled_from(built)
    owed = collect_more(
        plan,
        facts,
        plan.ledger,
        printed=printed_ids(*front, *body),
        spilled=spilled,
        frame_id=frame.frame_id,
        style=style,
        stories=getattr(plan, "stories", ()),
    )
    back_first = len(front) + len(body) + 1
    more = more_pages(style, plan, facts, owed, frame, tables, first=back_first)
    if more:
        # More's foot names the page the colophon will take. The colophon is appended
        # once on the winning paper, after this candidate search has finished.
        more = point_cue(more, more[-1].n + 1, tables)
        # One ending: the mark and goodbye travel to the last page of More (owner Q4).
        body, closing = move_close(body, more[-1], frame)
        body.extend([*more[:-1], closing])
    ledger = ledger_with(plan.ledger, [*spilled.values(), *owed.counts])
    # The back page is the owner of `more.desk.<id>`; only now can the front and the
    # desk heads state how many of that desk's rows it really prints (decision 9).
    restated = restated_details([*front, *body], style, ledger, tables)
    front, body = restated[: len(front)], restated[len(front) :]
    body = [_furnished(style, plan, facts, tables, frame, page) for page in body]
    front = [_furnished(style, plan, facts, tables, frame, page) for page in front]
    edition = _edition(plan, style)
    composed = page_plan(style, frame, [*front, *body], edition, ledger)
    composed = recipe.stamp(composed, facts, style) or (
        apply_form_marks(render_form(composed, plan, facts, style), plan.art, facts)
        if candidate is not None
        else composed
    )
    composed = composed.model_copy(
        update={
            "printed_bodies": cut_trace.records(plan, facts, style, frame.frame_id, composed.pages)
        }
    )
    findings = [
        *(candidate.reasons if candidate is not None else ()),
        *picture_reasons,
        *glyph_findings(built),
        *owed.reasons,
        *layout_findings(built),
        *poured.crowns,
        *cover_findings,
        *recipe.findings,
    ]
    # The Look's lead family shaped the cover chooser; the plan says so as a reason (§2.10).
    family = family_reason(style, plan, facts)
    if family is not None:
        findings.append(family)
    return composed.model_copy(update={"scale_step": step, "findings": findings})


def _cover_claim(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    layout_name: str | None = None,
) -> set[str]:
    """The still the cover will print, reserved before the body is built.

    A cover that prints no picture (a "type only" layout, a lead with no file, a missing file)
    claims nothing. Otherwise it claims the lead's still, which is what `cover_page` draws: the
    body is built against this set, so the one file appears once and it appears on page one.
    """
    if plan.lead is None:
        return set()
    choices = covers_for(plan, facts, lead_family(style))
    layout = next(
        (one.layout for one in choices if one.layout.name == layout_name), choices[0].layout
    ) if choices else LAYOUTS["type-only"]
    item = facts.get(plan.lead)
    picture = item.picture if item is not None else None
    if not layout.picture or picture is None:
        return set()
    if picture.missing or not (picture.url or "").strip():
        return set()
    return {src_key(picture.url)}


#: The weights of the edition's cost, until the style states them (§7.5 step 3, flow.js's own).
SCALE_WEIGHT_PX = 1500.0
PAGE_WEIGHT_PX = 200.0
SLACK_DIVISOR = 10.0
PANEL_FREE_PX = 560.0
PANEL_DIVISOR = 10.0


def _cost(plan: PagePlan, step: float, style: Style, frame: Frame) -> float:
    """How much empty space an edition at one scale leaves, in `flow.js`'s own money.

    A step of the scale costs, each page costs, every page that falls more than a line short
    costs the square of its slack, and an end panel that needs more than a screenful costs the
    square of its excess. The weights are the style's where it states them.
    """
    weights = _weights(style)
    body = [page for page in plan.pages if page.role == "body"]
    cost = abs(step) * weights["scale"] + len(body) * weights["page"]
    for page in body:
        if page.slack_px > frame.line_px:
            cost += page.slack_px**2 / weights["slack"]
    room = _panel_room(plan)
    if room > weights["panel_free"]:
        cost += (room - weights["panel_free"]) ** 2 / weights["panel"]
    return cost


def _weights(style: Style) -> dict[str, float]:
    """The cost's weights: the step-3 move's parameters where the style states them."""
    params: Mapping[str, object] = {}
    for move in style.fit.moves:
        if move.step == 3:
            params = move.params
            break
    return {
        "scale": float(params.get("scale_cost_px", SCALE_WEIGHT_PX)),  # type: ignore[arg-type]
        "page": float(params.get("page_cost_px", PAGE_WEIGHT_PX)),  # type: ignore[arg-type]
        "slack": float(params.get("slack_cost_div", SLACK_DIVISOR)),  # type: ignore[arg-type]
        "panel_free": float(params.get("panel_free_px", PANEL_FREE_PX)),  # type: ignore[arg-type]
        "panel": float(params.get("panel_cost_div", PANEL_DIVISOR)),  # type: ignore[arg-type]
    }


def _panel_room(plan: PagePlan) -> int:
    """The room the end panel took, off the page's fit record (0 when it took none)."""
    for page in reversed(plan.pages):
        for record in page.fit:
            if record.code.startswith("fit.end_panel"):
                return int(record.params["room_px"])
    return 0


#: The key the page map gives the rundown, which the contents names but no item owns.
RUNDOWN = "_rundown"

#: The section a page of the rundown reports, which is how the contents finds it.
RUNDOWN_SECTION = "rundown"


def _opener_picture(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> tuple[Picture | None, bool]:
    """The picture the lead's opener prints, and whether that answer is the whole truth.

    The owner's decision of 16 November (plan §8.0): the lead's picture appears once on a
    spread. The cover shows it, so the opener takes the item's *second* picture - a body image -
    and a lead with one picture prints its opener without art rather than the same file twice.
    A lead with no picture states nothing, and the opener is what it always was.
    """
    if plan.lead is None:
        return None, False
    item = facts.get(plan.lead)
    if item is None:
        return None, False
    pictures = pictures_of(item)
    if not pictures:
        return None, False
    # The second picture is asked whether it paints before it is drawn: the picture desk's rule
    # (`desks.has_still`) reads only the item's own still, so the body image is asked as a
    # one-picture view of the item. A body image that is a beacon or one flat tone draws no art
    # and the opener states that plainly (§15 rule 8, DK0402's refusal).
    body = [one for one in pictures[1:] if _paints(item, one)]
    return (body[0] if body else None), True


def _paints(item: ItemFacts, picture: Picture) -> bool:
    """Whether one of the item's pictures is a still a page may draw (`desks.has_still`)."""
    return has_still(item.model_copy(update={"picture": picture}))


def _edition(plan: EditorialPlan, style: Style) -> Edition:
    """What the plan needs to name itself: the edition, its section and its item.

    A rundown edition names no lead (§8.0), so it names its first row instead: the plan's
    `Edition` carries one item id, and every page's block group reads it.
    """
    if plan.lead is not None:
        return Edition(edition_id=plan.edition_id, section="lead", item_id=plan.lead)
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    return Edition(edition_id=plan.edition_id, section="rundown", item_id=rows[0] if rows else "")


def desk_pages(plan: EditorialPlan, pages: Mapping[str, int]) -> dict[str, int] | None:
    """The page each desk starts on: the first page any of its items prints on, or none.

    A desk whose items print nowhere has no page, and the contents gives it its one line
    instead (DK0382's brief). Both this page and the cover's desk digest read
    `desks.desk_page`, so the two cannot disagree.
    """
    if not plan.desks:
        return None
    out: dict[str, int] = {}
    for desk in plan.desks:
        page = desk_page(desk, pages)
        if page is not None:
            out[desk.desk_id] = page
    return out


def _page_of(body: Sequence[Page]) -> dict[str, int]:
    """The page each item first prints on, which is the number the cover and contents print."""
    pages: dict[str, int] = {}
    for page in body:
        for item_id in (*page.feats, *page.rids):
            pages.setdefault(item_id, page.n)
        if page.section == RUNDOWN_SECTION:
            pages.setdefault(RUNDOWN, page.n)
    return pages


#: The group the running head prints under. A page's head is furniture of the page, not the
#: head of the first piece that stands under it: named, so the judge reads it as its own small
#: piece instead of widening the first cell of the page to the whole measure (that widening
#: flattened every spread's dominance: 646 x 323 px against 646 x 303 px, wanted 1.8x).
RUNNING_HEAD_GROUP = "head:page"


def _furnished(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    page: Page,
) -> Page:
    """The running head and the folio a page prints about itself (page kit §2).

    They stand in the frame's margins - the head in the 51 px band above the flow, the folio
    34 px above the foot - so they name no item and move no page's flow. A body page's head
    names the reading section of the first thing it prints and that feature's length; the
    cover prints no head, because the masthead is its head (ADR §8).
    """
    above: list[Primitive] = []
    section = _section_name(style, plan, page) if page.role == "body" else ""
    # More and the colophon draw their own heads in their own bodies: a second running
    # head printed the page's name twice (More5's r11 self-review of the first More shot).
    if page.role == "body" and page.section not in ("more", "colophon") and head_fits(style, frame):
        above = [
            one.model_copy(update={"group_id": RUNNING_HEAD_GROUP})
            for one in head(
                style,
                plan,
                frame,
                section=section,
                label=_section_label(style, plan, facts, page),
                cuts=cuts,
            )
        ]
    # The back page is its own room: its folio names it, where a body page names the
    # preset (ADR §8: the cover states the preset, and the internal shape names never print).
    room = {"more": "More", "colophon": "Colophon"}.get(page.section, "")
    below = folio(
        style,
        plan,
        frame,
        page.n,
        cuts=cuts,
        section=room or section,
        cover=page.role == "cover",
    )
    return page.model_copy(update={"primitives": [*above, *page.primitives, *below]})


def _section_name(style: Style, plan: EditorialPlan, page: Page) -> str:
    """The reading section a page's first feature belongs to, or `The rundown` for its rows.

    `flow.js` takes the section from the first item the page prints: a feature's section is
    the rundown group that names it (`sectionOf`), and every rundown row is tagged
    `The rundown`. A page whose first content is a row therefore names the rundown.

    A paper that prints desks names the desk instead (plan §8.0): a page prints rows of the
    desk it belongs to, and its running head says the section's own name, never "The rundown".
    """
    if page.section == "more":
        return "More"
    desk = _desk_of(plan, page)
    if desk is not None:
        return desk
    if not page.feats:
        return style.labels.get("rundown.title", "The rundown") if page.rids else ""
    feature = page.feats[0]
    for group in plan.rundown:
        if feature in group.features or feature in group.item_ids:
            return style.labels.get(f"sections.{group.group_id}", group.group_id)
    return ""


def _desk_of(plan: EditorialPlan, page: Page) -> str | None:
    """The name of the desk a page prints for, or None on the legacy path (plan §8.0).

    A desk's rows carry the desk's id in their group (`rundown:desk:<id>:<item>`) and its
    front carries it in its own (`desk:<id>`), so the running head reads the page and names
    the section a reader is in.
    """
    for primitive in page.primitives:
        group = primitive.group_id or ""
        desk_id = ""
        if group.startswith("rundown:desk:"):
            desk_id = group.split(":", 3)[2]
        elif group.startswith("desk:"):
            desk_id = group.split(":", 1)[1]
        if desk_id:
            for desk in plan.desks:
                if desk.desk_id == desk_id:
                    return desk.name
    return None


def _section_label(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts], page: Page
) -> str:
    """The length of the feature the page's head names, in the paper's words (§5)."""
    if not page.feats:
        return ""
    item = facts.get(page.feats[0])
    return str(length_label(style, item, plan.ledger)) if item is not None else ""
