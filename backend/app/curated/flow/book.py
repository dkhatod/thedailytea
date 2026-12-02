"""The book: an editorial plan composed into one page plan, cover to end panel.

`flow.js`'s `layout()` is the reference here: the cover and contents lead with their page
numbers, every section is poured, and the end panel closes on the last page's spare room
(§7.6). The scale search of §7.5 step 3 is not ported yet: `scale_step` is 0.

The furniture (`furniture/`) decides what prints; this module decides where it stands.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, load_cut

from . import cut_trace, page_end
from .accent import accent_knobs
from .arrangement_cost import _cost
from .choices import Candidate, Composed, Variant
from .colophon_facts import accents_of, desk_pages_of, inks_of, pictures_printed
from .compose_settle import settle_winner
from .composition import render_composition, will_render_composition
from .desk_more_count import restated_details
from .desks import desk_page, has_still
from .errors import FlowError
from .findings import layout_findings
from .folios import refolio
from .form_compose import RecipePass
from .form_marks import apply_form_marks
from .furniture import contents_pages, cover_holds_pairing, cover_page
from .furniture.closing import close as close_pages
from .furniture.closing import panel_reserve
from .furniture.colophon import colophon_pages
from .furniture.contents import contents_page_count
from .furniture.covers import covers_for, family_reason, floor_family, has_contents, lead_family
from .furniture.end import more_ending
from .furniture.head import folio, head, head_fits
from .furniture.more import more_pages, move_close, point_cue
from .glyphs import glyph_findings
from .main_article import no_main_reason
from .more_entries import collect_more, ledger_with, printed_ids, spilled_from
from .page_accent import accent_pages
from .page_names import (
    align_folios,
    section_label,
    section_name,
)
from .pieces import pictures_of, src_key
from .plan import Edition, page_plan, palette_for_look
from .pour import pour
from .route_pages import closing_pages as route_closing_pages
from .sections import build, lead_on_cover
from .settlement import settled_plan
from .style_findings import with_style_findings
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
    cut_ends: Mapping[str, int] | None = None,
    strict: bool = True,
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

    `cut_ends` is the words the print frame already decided (`printed_cut_ends`): a later frame
    prints those words over the pages they take and re-decides none of them (ruling D134).
    """
    require_current_inputs(style, plan, facts)
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    tables = dict(cuts) if cuts is not None else cuts_for(style)
    steps = list(style.fit.scale_steps) or [0.0]

    def _with_axis_findings(paper, judge, frame):
        """The critic states failed checks on the plan before the judge reads it."""
        reader = getattr(judge, "axis_findings", None)
        if reader is None:
            return paper
        return paper.model_copy(update={"findings": [*paper.findings, *reader(paper, frame)]})

    def drawer(settled: bool, cut_ends: Mapping[str, int] | None) -> Callable[..., PagePlan]:
        """The callback the walk calls: one candidate, at one scale, in this edition's frame.

        `run` walks it and `pinned` recomposes it, so the two paths cannot measure a paper two
        different ways.
        """

        def composed_at(
            style: Style,
            chosen: Candidate,
            facts: Mapping[str, ItemFacts],
            cuts: Mapping[str, Cut],
            frame: Frame,
            step: float,
        ) -> PagePlan:
            paper = _compose_at(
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
                already_settled=settled,
                cut_ends=cut_ends,
                candidate=chosen,
                drawer=chosen.treatment("recipe"),
            )
            return _with_axis_findings(paper, judge, frame)

        return composed_at

    def run(
        candidate: EditorialPlan,
        already_settled: bool,
        caps: Mapping[str, int] | None = None,
        variants: tuple[Variant, ...] = (),
    ) -> Composed:
        if candidate.desks:
            from . import arrange

            walked = arrange.walked(
                style=style,
                plan=candidate,
                facts=facts,
                cuts=tables,
                frame=frame,
                steps=steps,
                compose_at=drawer(already_settled, caps),
                cost=_cost,
                judge=judge,
                variants=variants,
                sequence_reason=sequence_reason,
            )
            if will_render_composition(candidate, facts, style, frame.frame_id):
                return walked  # the drawn form replaces the colophon, as it did before
            paper = _with_colophon(style, candidate, facts, tables, frame, walked.paper)
            return replace(walked, paper=paper)
        from . import arrange

        editorial = variants[0].plan if variants else candidate
        reasons = arrange.variant_reasons(variants[0], facts, style) if variants else ()
        best: tuple[float, float, PagePlan] | None = None
        for step in steps:
            composed = _compose_at(
                style,
                editorial,
                facts,
                tables,
                frame,
                step,
                goodbye=goodbye,
                already_settled=already_settled,
                cut_ends=caps,
                candidate=Candidate({}, {}, {}, editorial, reasons=reasons),
            )
            cost = _cost(composed, step, style, frame)
            if best is None or cost < best[0]:
                best = (cost, step, composed)
        if best is None:  # pragma: no cover - `steps` is never empty
            raise FlowError("the style names no scale to compose the edition at")
        cost, step, composed = best
        if will_render_composition(editorial, facts, style, frame.frame_id):
            return Composed(paper=composed, candidate=None, step=step)
        paper = _with_colophon(style, candidate, facts, tables, frame, composed)
        return Composed(paper=paper, candidate=None, step=step)

    def pinned(settled: EditorialPlan, first: Composed, caps: Mapping[str, int] | None) -> PagePlan:
        """The paper the search chose, composed again at the step it was drawn at.

        A settling pass moves the ledger's figures, not the arrangement: recomposing the choice
        costs one composition, where searching for it again cost the whole walk (measured 86%
        of an edition's work). The search's own reasons ride along unchanged.
        """
        from . import arrange, search

        chosen = first.settled(settled)
        if chosen is None:  # pragma: no cover - `again` only calls this when a choice exists
            raise FlowError("the settled paper has no choice to recompose")
        chosen = arrange.scored(style, chosen, settled, facts)
        paper, _at = search.rank(
            style,
            settled,
            facts,
            tables,
            frame,
            steps,
            drawer(True, caps),
            _cost,
            judge,
            chosen,
            pinned_step=first.step,
        )
        # The search's own reasons and the flatplan record its paper carries travel with the
        # choice: a settling pass prints what the reader was already given, not a paper without one.
        paper = paper.model_copy(
            update={"findings": [*paper.findings, *first.trace], "score": chosen.score}
        )
        if will_render_composition(settled, facts, style, frame.frame_id):
            return paper
        return _with_colophon(style, settled, facts, tables, frame, paper)

    winner = run(plan, False, cut_ends, variants)
    settled = settle_winner(
        plan=plan,
        variants=variants,
        facts=facts,
        style=style,
        winner=winner,
        compose=run,
        pinned=pinned,
        cut_ends=cut_ends,
    )
    # The ground is resolved on the paper that really prints, after every pass that rebuilds
    # pages (recipes, composition, colophon): a desk's Look reaches its pages whichever path
    # built them. `refolio` follows, because a ground changes which ink reads on it, and the
    # style's findings close the paper.
    grounded = settled.model_copy(update={"pages": _grounded(style, plan, settled.pages)})
    return with_style_findings(
        refolio(grounded, plan=plan, style=style, frame=frame, cuts=tables, strict=strict),
        style,
        strict=strict,
    )


def printed_cut_ends(paper: PagePlan) -> dict[str, int]:
    """The words one composed frame decided, per cut story: each body's printed end block.

    The print frame composes first and states what every later frame lays out (ruling D134:
    "the print frame decides the words; every later frame lays out the same words"). It is the
    same number `PrintedBody.end_block` records, so the reader, the critic and the next frame
    read one figure.
    """
    return {item_id: body.end_block for item_id, body in paper.printed_bodies.items()}


def _grounded(style: Style, plan: EditorialPlan, pages: Sequence[Page]) -> list[Page]:
    """Every page takes the ground its desk states: the Look's palette and its stock.

    A page's palette is an **empty model** when nothing states one, and an empty model is
    truthy, so `page.palette or look_palette` kept the blank and no desk ever printed on its
    Look's ground (the 1 Dec YouTube pages: `stock` true, cream paper). This is the one place
    that resolves a page's ground from its desk row — a desk that states a Look gets that
    Look's palette and its stock; a desk that states none keeps the paper.
    """
    out: list[Page] = []
    for page in pages:
        desk = page.desk or _drawn_desk(page)
        record = style.desk_row(desk) if desk else None
        if record is None or record.look is None:
            out.append(page)
            continue
        look = style.look(record.look)
        if look is None:
            out.append(page)
            continue
        out.append(
            page.model_copy(
                update={
                    "palette": palette_for_look(style, look),
                    "stock": record.stock or lookup_stock(style, page),
                }
            )
        )
    return out


def _drawn_desk(page: Page) -> str:
    """The desk a page's own primitives name, when the section link is empty.

    A page procedure stamps the desk it drew for on its groups (`feature:<desk>`,
    `wall:<desk>`), so a page the pour could not link to a section still states whose it is.
    """
    for one in page.primitives:
        parts = str(one.group_id or "").split(":")
        # `page_parts.items_of` prefixes every part with its desk: `<desk>:feature:<item>`.
        if len(parts) >= 3 and parts[1] in ("feature", "wall", "tape"):
            return parts[0]
    return ""


def lookup_stock(style: Style, page: Page) -> bool:
    """Whether the page already stands on a stock ground (a cover, a staged desk page)."""
    return bool(page.stock)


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
    closing = route_closing_pages(plan.art.route, facts, style, frame, first=last + 1)
    # Every page's accent and its ink, in page order: `colophon_facts` owns both lists, so
    # the strip and the colour band cannot disagree (D132, D138).
    accents = accents_of(composed.pages)
    inks = inks_of(
        composed.pages,
        house_ink=str(composed.palette.accent) if composed.palette is not None else "",
        labels=style.labels,
    )
    colophon, figures = colophon_pages(
        style,
        plan,
        facts,
        frame,
        cuts,
        findings=composed.findings,
        accents=accents,
        inks=inks,
        desk_pages=desk_pages_of(composed.pages, plan),
        pictures=pictures_printed(composed.pages),
        ink=str(composed.palette.ink) if composed.palette is not None else "",
        paper_ink=str(composed.palette.paper) if composed.palette is not None else "",
        printed=printed_ids(*composed.pages),
        more_page=last,
        first=last + 1 + len(closing),
    )
    colophon = [_furnished(style, plan, facts, cuts, frame, page) for page in colophon]
    pages = [*composed.pages, *closing, *colophon]
    order = [
        *composed.reading_order,
        *(
            PrimitiveRef(page_n=page.n, index=index)
            for page in [*closing, *colophon]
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
    return composed.model_copy(update={"pages": pages, "reading_order": order, "ledger": ledger})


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
    drawer: str | None = None,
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
    prints_contents = has_contents(style, plan)
    offset = 1 + (contents_page_count(style, plan, facts, tables, frame) if prints_contents else 0)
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
    recipe = RecipePass.start(
        plan, style, facts, built, tables, frame, _edition(plan, style), offset, drawer=drawer
    )
    if recipe.body is not None and recipe.body.pages:
        body = list(recipe.body.pages)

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
    if prints_contents:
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
    # More is the last page: it reads the counts the fronts returned after the pour and names
    # the strongest leftovers the paper did not print. Nothing here mutates the plan.
    spilled = spilled_from(built)
    # Which stories poured a body on these pages: the one authority a cut's continuation row
    # needs (a story printed as a brief row was never cut, ruling D149).
    bodies = cut_trace.records(plan, facts, style, frame.frame_id, [*front, *body])
    owed = collect_more(
        plan,
        facts,
        plan.ledger,
        printed=printed_ids(*front, *body),
        spilled=spilled,
        bodies=frozenset(bodies),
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
        closing = more_ending(style, frame, closing, goodbye)
        body.extend([*more[:-1], closing])
    else:
        body = close_pages(style, plan, facts, tables, frame, body, goodbye=goodbye)
    ledger = ledger_with(plan.ledger, [*spilled.values(), *owed.counts])
    # The back page is the owner of `more.desk.<id>`; only now can the front and the
    # desk heads state how many of that desk's rows it really prints (decision 9).
    restated = restated_details([*front, *body], style, ledger, tables)
    front, body = restated[: len(front)], restated[len(front) :]
    body = [_furnished(style, plan, facts, tables, frame, page) for page in body]
    front = [_furnished(style, plan, facts, tables, frame, page) for page in front]
    edition = _edition(plan, style)
    composed = page_plan(style, frame, [*front, *body], edition, ledger, facts)
    stamped = recipe.stamp(composed, facts, style)
    # Each desk draws its own pages from its route's named blocks, on top of the pages the
    # incumbent's recipe already owns (G17): one department's shape never replaces the paper.
    # A sheet leaves the form compiler carrying its own desk's marks; a paper no recipe owns
    # has the edition's form stamped over the plan it settled on, desk by desk (G16).
    drawn: PagePlan = render_composition(stamped or composed, plan, facts, style, drawer=drawer)
    if stamped is None and candidate is not None:
        drawn = apply_form_marks(drawn, plan.art, facts, style)
    composed = drawn
    from .continuation import with_continuation

    composed = with_continuation(composed, plan, facts, style, frame)
    # The article's accent is its own pictures' colour (ADR-0113 §2); the folio that states it
    # is drawn after, so one pass has the last word on both the palette and the words.
    composed = accent_pages(composed, facts, base=composed.palette, knobs=accent_knobs(style))
    composed = align_folios(style, plan, frame, tables, composed)
    composed = composed.model_copy(
        update={
            "printed_bodies": cut_trace.records(plan, facts, style, frame.frame_id, composed.pages)
        }
    )
    # The page's end: a story the paper cut closes on its own mark, decided on the PRINTED pages
    # so no later pass can lose it (owner, D138/D162).
    composed = page_end.mark_cut_stories(composed, plan, style)
    # …and the hole below it takes the one offer that fits: today the 'From More' band (D172).
    composed = page_end.fill_last_page(
        composed, plan, style, facts, tables, type_scale=frame.type_scale
    )
    findings = [
        *(candidate.reasons if candidate is not None else ()),
        *picture_reasons,
        *built.pairing_returns,
        *glyph_findings(built),
        *owed.reasons,
        *layout_findings(built),
        *poured.crowns,
        *cover_findings,
        *recipe.findings,
        # Every reason a composed page added (a crop refused, a type fitted, a row short)
        # rides the composed plan; rebuild the final list from it, never from scratch.
        *composed.findings,
        *([reason] if (reason := no_main_reason(built, plan, style)) is not None else []),
    ]
    # The Look's lead family shaped the cover chooser; the plan says so as a reason (§2.10).
    family = family_reason(style, plan, facts)
    if family is not None:
        findings.append(family)
    # The ground is resolved LAST: the recipes and the composition pass rebuild the pages, so a
    # desk's Look reaches the page that really prints whichever path built it.
    composed = composed.model_copy(update={"pages": _grounded(style, plan, composed.pages)})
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
    choices = covers_for(plan, facts, lead_family(style), style)
    layout = (
        next((one.layout for one in choices if one.layout.name == layout_name), choices[0].layout)
        if choices
        else floor_family(style)
    )
    item = facts.get(plan.lead)
    picture = item.picture if item is not None else None
    if not layout.picture or picture is None:
        return set()
    if of(picture).affordance.refusal == "missing_file" or not (picture.url or "").strip():
        return set()
    return {src_key(picture.url)}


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
    section = section_name(style, plan, page) if page.role == "body" else ""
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
                label=section_label(style, plan, facts, page),
                cuts=cuts,
            )
        ]
    # The folio repeats the name the running head prints, never a second guess: asking the
    # desk again put "LONG READS" under a News page (M6, ruling 30 Nov 2026).
    drawn = next(
        (
            " ".join(line.text for line in primitive.lines).strip()
            for primitive in above
            if primitive.role == "label"
        ),
        "",
    )
    # The back page is its own room: its folio names it, where a body page names the
    # preset (ADR §8: the cover states the preset, and the internal shape names never print).
    room = {"more": "More", "colophon": "Colophon"}.get(page.section, "")
    section = drawn or section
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
