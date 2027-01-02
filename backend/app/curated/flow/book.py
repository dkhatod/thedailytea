"""The book: an editorial plan composed into one page plan, cover to end panel.

The furniture (`furniture/`) decides what prints; this module decides where it stands.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from typing import Any, cast

from app.curated.contracts.absence import withdraw
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan, PrimitiveRef
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..runtime import fanout
from ..runtime import memo as memo_mod
from . import budget, compose_batch, cut_trace, placement_transfer
from .accent import accent_parameters
from .book_back import body_plan, close_and_furnish, with_ledger
from .book_furniture import _cover_claim, _edition, _with_colophon
from .book_navigation import RUNDOWN, _page_of, desk_pages
from .choices import Candidate, Composed, Variant
from .column_items import src_key
from .compile_form_marks import apply_form_marks
from .compose_settle import settle_winner, with_critique
from .composition import render_composition
from .composition_items import render_item_compositions
from .continuation import forward_marks, with_continuation
from .cut_tables import cuts_for
from .desk_more_count import restated_details
from .edition_sections import build, lead_on_cover
from .form_compose import RecipePass
from .furniture import contents_pages, cover_holds_pairing, cover_page
from .furniture.closing import panel_reserve
from .furniture.contents import contents_page_count
from .furniture.covers import (
    _opener_picture,
    family_reason,
    has_contents,
)
from .furniture.end import more_ending
from .furniture.head import furnish_run
from .furniture.more import more_pages
from .furniture.more_close import move_close
from .glyph_findings import glyph_findings
from .ground import grounded, printed_paper
from .layout_findings import layout_findings
from .main_article import no_main_reason
from .more_entries import collect_more, ledger_with, printed_ids, spilled_from
from .pages import page_end
from .pages.page_accent import accent_pages
from .pages.page_end import printed_cut_ends as printed_cut_ends
from .pages.page_names import align_folios
from .picture_binding import require_proven_pictures
from .placement_errors import FlowError
from .plan_assemble import page_plan
from .pour.pour import pour
from .settle.arrangement_cost import _cost
from .settle.settlement import settled_plan
from .stage_timer import OnStage, timed
from .versions import require_current_inputs


@budget.guarded_compose
@memo_mod.scoped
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
    cannot_serve: Collection[str] = (),
    on_stage: OnStage | None = None,
    executor: fanout.Executor | None = None,
    deadline_s: float | None = None,
) -> PagePlan:
    """Compose an edition's page plan in `frame_id`'s frame, at the scale it fills best.

    `judge` scores a desk paper's candidate arrangements (the caller passes `critic.rhythm.score`,
    which states the pass share, the entry share, then the clarity share); without one, the cheapest
    arrangement wins.

    `flow.js`'s `layout()`: every setting of `style.fit.scale_steps` is composed, the one with the
    least empty space is kept, and the plan says which it was (§7.5 step 3). "Least empty space" is
    the edition's own change, its pages, the room it leaves and the room the end panel needs,
    weighted by the style (`_cost`). The smallest change wins a tie, because the style lists 0 first
    and a strictly cheaper edition has to beat it. `badness` is the critic's.

    `cut_ends` is the words the print frame already decided (`printed_cut_ends`): a later frame
    prints those words over the pages they take and re-decides none of them (ruling D134).
    """
    with timed(on_stage, "compose.setup"):
        require_current_inputs(style, plan, facts)
        withdrawal = withdraw(facts, cannot_serve)
        facts = withdrawal.items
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

    with timed(on_stage, "compose.setup"):
        more_words = page_end.MoreWords(
            min_chars=style.pages.shape(plan.inputs.preset.time).blurb_min_chars
        )

    memo = memo_mod.active()
    if memo is None:  # pragma: no cover - @scoped always sets one
        raise FlowError("compose ran outside its request memo")
    workers = executor if executor is not None else fanout.SerialExecutor()

    def critique(paper: PagePlan) -> PagePlan:
        return _with_axis_findings(paper, judge, frame)

    def drawer(settled: bool, cut_ends: Mapping[str, int] | None) -> Callable[..., PagePlan]:
        """The callback the walk calls: one candidate, at one scale, in this edition's frame.

        `run` walks it and `pinned` recomposes it, so the two paths cannot measure a paper two
        different ways. The request's memo answers a compose whose inputs are equal to one it
        already made (the exact key names everything `_compose_at` reads; `runtime.memo`).
        """

        def composed_at(
            style: Style,
            chosen: Candidate,
            facts: Mapping[str, ItemFacts],
            cuts: Mapping[str, Cut],
            frame: Frame,
            step: float,
        ) -> PagePlan:
            key = memo_mod.compose_key(
                memo,
                style=style,
                facts=facts,
                cuts=cuts,
                frame_id=frame.frame_id,
                step=step,
                already_settled=settled,
                cut_ends=cut_ends,
                goodbye=goodbye,
                candidate=chosen,
                plan=chosen.plan,
            )
            remembered = memo.composed.get(key)
            if remembered is not None:
                memo.composed.move_to_end(key)
                memo.hits["compose"] += 1
                return remembered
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
                words=more_words,
            )
            memo.misses["compose"] += 1
            memo.remember_compose(key, paper)
            return paper

        def batch(
            style: Style,
            chosen: Candidate,
            facts: Mapping[str, ItemFacts],
            cuts: Mapping[str, Cut],
            frame: Frame,
            step_list: Sequence[float],
            cost_fn: Callable[[PagePlan, float, Style, Frame], float],
        ) -> tuple[list[tuple[float, float]], PagePlan, float, float]:
            """One candidate's scale steps: see `flow.compose_batch.batch_steps`."""
            return compose_batch.batch_steps(
                composed_at, workers, style, chosen, facts, cuts, frame, step_list, cost_fn
            )

        cast(Any, composed_at).batch = batch
        return composed_at

    def run(
        candidate: EditorialPlan,
        already_settled: bool,
        caps: Mapping[str, int] | None = None,
        variants: tuple[Variant, ...] = (),
    ) -> Composed:
        stage = on_stage if not already_settled else None
        if candidate.desks:
            from . import settle

            walked = settle.arrange.walked(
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
                on_stage=stage,
                executor=workers,
            )
            with timed(stage, "compose.critic"):
                winner_paper = (
                    with_critique(walked.paper, walked.trace, critique)
                    if judge is not None
                    else walked.paper
                )
            walked = replace(walked, paper=winner_paper)
            with timed(stage, "compose.finish"):
                paper = _with_colophon(style, candidate, facts, tables, frame, walked.paper)
            return replace(walked, paper=paper)
        from . import settle

        editorial = variants[0].plan if variants else candidate
        reasons = settle.arrange.variant_reasons(variants[0], facts, style) if variants else ()
        best: tuple[float, float, PagePlan] | None = None
        with timed(stage, "compose.scales"):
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
                    words=more_words,
                )
                cost = _cost(composed, step, style, frame)
                if best is None or cost < best[0]:
                    best = (cost, step, composed)
        if best is None:  # pragma: no cover - `steps` is never empty
            raise FlowError("the style names no scale to compose the edition at")
        cost, step, composed = best
        with timed(stage, "compose.finish"):
            paper = _with_colophon(style, candidate, facts, tables, frame, composed)
        return Composed(paper=paper, candidate=None, step=step)

    def pinned(settled: EditorialPlan, first: Composed, caps: Mapping[str, int] | None) -> PagePlan:
        """The paper the search chose, composed again at the step it was drawn at.

        A settling pass moves the ledger's figures, not the arrangement: recomposing the choice
        costs one composition, where searching for it again cost the whole walk (measured 86%
        of an edition's work). The search's own reasons ride along unchanged.
        """
        from . import candidate_walk, settle

        chosen = first.settled(settled)
        if chosen is None:  # pragma: no cover - `again` only calls this when a choice exists
            raise FlowError("the settled paper has no choice to recompose")
        chosen = settle.arrange.scored(style, chosen, settled, facts)
        paper, _at = candidate_walk.rank(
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
        # The search's own reasons and the flatplan record its paper carries travel with the choice:
        # a settling pass prints what the reader was already given, not a paper without one.
        paper = paper.model_copy(
            update={"findings": [*paper.findings, *first.trace], "score": chosen.score}
        )
        # A hand-drawn frame's colophon is furniture appended after the settle: the settle's
        # decisions read the body pages and the printed bodies, never the colophon pages, so
        # the one colophon the reader gets is drawn once, on the settled paper
        # (`book.compose.finish`). Every pass of the settle stays a pure compose.
        return paper

    def finish_paper(paper: PagePlan, settled: EditorialPlan) -> PagePlan:
        """A hand-drawn frame's colophon, drawn once on the settled paper before its S reasons.

        The critic's findings are already on the paper (in their place before the walk's
        trace), so the colophon counts the same labelled reasons it counted when every
        settling pass drew it; the settle's decisions never read the colophon pages.
        """
        return _with_colophon(style, settled, facts, tables, frame, paper)

    winner = run(plan, False, cut_ends, variants)
    # The settle guard's measurement is the judge's own critic reading, when it has one: the
    # flow never imports the critic, and a judge without `badness` leaves the guard inert.
    with timed(on_stage, "compose.settle_pinned"):
        settled = settle_winner(
            plan=plan,
            variants=variants,
            facts=facts,
            style=style,
            winner=winner,
            compose=run,
            pinned=pinned,
            cut_ends=cut_ends,
            badness=getattr(judge, "badness", None),
            critique=critique,
            executor=workers,
            finish=finish_paper,
        )
    with timed(on_stage, "compose.finish"):
        paper = printed_paper(
            settled, style=style, plan=plan, frame=frame, cuts=tables, strict=strict
        )
        require_proven_pictures(paper, facts)
        if not withdrawal.reasons:
            return paper
        return paper.model_copy(update={"findings": [*paper.findings, *withdrawal.reasons]})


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
    words: page_end.MoreWords | None = None,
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
    display = body_plan(plan, style)
    # A quiet day folds its front matter into the cover: no contents page, either frame (owner,
    # capture 3057aeec), so the body begins on page 2.
    prints_contents = has_contents(style, plan)
    offset = 1 + (
        contents_page_count(style, display, facts, tables, frame) if prints_contents else 0
    )
    opener, stated = _opener_picture(display, facts)
    # The cover holds a video lead's pairing or hands its items to the rundown; the pour needs the
    # answer first, because a paired item leaves the rundown (§8.0, 16 November).
    on_cover = lead_on_cover(style, display, facts) and cover_holds_pairing(
        style, display, facts, tables, frame
    )
    # The cover is page one, and it is composed last (it needs every page number). Its still is
    # therefore reserved here, before the body is built: the registry the builder shares with the
    # compositor and the notices starts with it, so no page after the cover prints that file again
    # and the cover does not have to give up its own picture (§15 rule 8).
    claimed = _cover_claim(style, display, facts, candidate.cover if candidate else None)
    built = build(
        style,
        display,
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
    # A trial may offer one selected body picture a spanning plate. The offer splits the measured
    # stream before pagination, so page numbers and reading order remain the ordinary pour's
    # responsibility. An absent or unfit image leaves the stream.
    plate_selection: tuple[str, int] | None = None
    plate_choice = candidate.treatment("immersive_plate") if candidate else None
    if plate_choice:
        from .immersive_plate import offer_plate

        story, separator, index = plate_choice.rpartition(":")
        if separator and index.isdecimal():
            offered = offer_plate(
                built,
                facts,
                style,
                tables,
                story,
                int(index),
                frame.content_px,
                frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
                type_scale=frame.type_scale,
            )
            if tuple(built) != offered:
                built[:] = offered
                plate_selection = (story, int(index))
    # The beat negotiation: every story offers its stills for its head page (the over-lead is the
    # first form in production), and each decision rides a reason into the colophon. It runs before
    # the pour, on the stream as built; the pour owns pages, as always.
    from .beat.offer import offer_beats

    beat_reasons, beat_sections = (
        offer_beats(
            built,
            facts,
            style,
            display,
            {
                "content_px": float(frame.content_px),
                "content_height_px": float(
                    frame.height_px - frame.margin_top_px - frame.margin_bottom_px
                ),
                "lead_picture_share": style.beat.lead_picture_share,
                "page_fill_min": style.beat.page_fill_min,
                "reserved_room_share": style.beat.reserved_room_share,
                "paper": style.tokens.colours.get("paper", "#ffffff"),
                "dark_room_mix": style.beat.dark_room_mix,
            },
            tables,
            claimed=claimed
            | {src_key(one.url) for one in (opener,) if one is not None and one.url},
            type_scale=frame.type_scale,
        )
        if style.beat is not None
        else ([], None)
    )
    if beat_sections is not None:
        built[:] = beat_sections
    poured = pour(
        built,
        style=style,
        frame=frame,
        cuts=tables,
        edition=_edition(display, style),
        offset=offset,
        reserve_px=panel_reserve(style, display, facts, tables, frame),
    )
    body = list(poured.pages)
    # The room's lingering: the page a dark room leaves behind takes the room's own colour at the
    # wash share (beat.json `wash_mix`), and fades — the next page is paper.
    from .beat.dark_room import wash_pages

    body = wash_pages(style, body)
    recipe = RecipePass.start(
        display, style, facts, built, tables, frame, _edition(display, style), offset, drawer=drawer
    )
    if recipe.body is not None and recipe.body.pages:
        body = list(recipe.body.pages)

    body, item_findings = render_item_compositions(
        body, display, facts, style, frame, drawer=drawer
    )
    pages = _page_of(body)
    # A video lead's page is the cover (§8.0, the owner's decision of 16 November): the build prints
    # no watch page for it in the body, so the cover states the lead as the feature it prints and
    # the page number the contents prints for it is the cover's own.
    on_the_cover = plan.lead is not None and plan.lead not in pages
    if on_the_cover:
        pages[str(plan.lead)] = 1
    picture_reasons: list[Reason] = []
    cover_findings: list[Reason] = []
    cover = cover_page(
        style,
        display,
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
                display,
                facts,
                tables,
                frame,
                n=2,
                refs=pages,
                rundown_page=pages.get(RUNDOWN, 0),
                desk_pages=desk_pages(display, pages),
            )
        )
    spilled = spilled_from(built)
    ledger = ledger_with(plan.ledger, [*spilled.values()])
    body = furnish_run(style, display, facts, tables, frame, body)
    front = furnish_run(style, display, facts, tables, frame, front)
    edition = _edition(display, style)
    composed = page_plan(style, frame, [*front, *body], edition, ledger, facts)
    composed = composed.model_copy(update={"findings": [*composed.findings, *item_findings]})
    stamped = recipe.stamp(composed, facts, style)
    drawn: PagePlan = render_composition(stamped or composed, display, facts, style, drawer=drawer)
    if stamped is None and candidate is not None:
        drawn = apply_form_marks(drawn, display.art, facts, style)
    composed = with_continuation(drawn, display, facts, style, frame)
    if prints_contents:
        final_body = list(composed.pages[offset:])
        final_pages = _page_of(final_body)
        if on_the_cover:
            final_pages[str(plan.lead)] = 1
        owned_desks: dict[str, int] = {}
        for page in final_body:
            if page.desk and page.desk not in owned_desks:
                owned_desks[page.desk] = page.n
        if getattr(display, "rundown_more", ()) and "more" not in owned_desks:
            owned_desks["more"] = max((page.n for page in composed.pages), default=0) + 1
        rebuilt = contents_pages(
            style,
            display,
            facts,
            tables,
            frame,
            n=2,
            refs=final_pages,
            rundown_page=final_pages.get(RUNDOWN, 0),
            desk_pages=desk_pages(display, final_pages, owned=owned_desks),
        )
        rebuilt = furnish_run(style, display, facts, tables, frame, rebuilt)
        if len(rebuilt) == offset - 1:
            pages = [*composed.pages[:1], *rebuilt, *final_body]
            composed = composed.model_copy(
                update={
                    "pages": pages,
                    "reading_order": [
                        PrimitiveRef(page_n=page.n, index=index)
                        for page in pages
                        for index in range(len(page.primitives))
                    ],
                }
            )
    composed = accent_pages(
        composed, facts, base=composed.palette, parameters=accent_parameters(style)
    )
    composed = align_folios(style, display, frame, tables, composed)
    composed = composed.model_copy(
        update={
            "printed_bodies": cut_trace.records(
                display, facts, style, frame.frame_id, composed.pages
            )
        }
    )
    composed = page_end.mark_cut_stories(composed, display, style)
    plan, display, composed = placement_transfer.filled(
        plan, display, composed, style, facts, tables, frame, words
    )
    composed = forward_marks(composed, style, frame)
    pages = list(composed.pages)
    if not plan.desks:
        pages = close_and_furnish(style, display, facts, tables, frame, pages, goodbye)
    bodies = cut_trace.records(plan, facts, style, frame.frame_id, pages)
    owed = collect_more(
        plan,
        facts,
        plan.ledger,
        printed=printed_ids(*pages),
        spilled=spilled,
        bodies=frozenset(bodies),
        frame_id=frame.frame_id,
        style=style,
        stories=getattr(plan, "stories", ()),
    )
    first_more = max((page.n for page in pages), default=0) + 1
    more = more_pages(style, display, facts, owed, frame, tables, first=first_more)
    if more:
        if plan.desks:
            closing = more_ending(
                style, frame, more[-1], goodbye, plan=display, facts=facts, cuts=tables
            )
            more = [*more[:-1], closing]
        else:
            pages, closing = move_close(pages, more[-1], frame)
            more = [*more[:-1], closing]
        more = furnish_run(style, display, facts, tables, frame, more)
        pages.extend(more)
    elif plan.desks:
        pages = close_and_furnish(style, display, facts, tables, frame, pages, goodbye)
    ledger = ledger_with(plan.ledger, [*spilled.values(), *owed.counts])
    restated = restated_details(pages, style, ledger, tables)
    composed = with_ledger(composed, ledger, restated)
    findings = [
        *(candidate.reasons if candidate is not None else ()),
        *picture_reasons,
        *built.pairing_returns,
        *glyph_findings(built),
        *owed.reasons,
        *layout_findings(built),
        *poured.crowns,
        *poured.reached,
        *cover_findings,
        *recipe.findings,
        *beat_reasons,
        # Every reason a composed page added (a crop refused, a type fitted, a row short) rides the
        # composed plan; rebuild the final list from it, never from scratch.
        *composed.findings,
        *([reason] if (reason := no_main_reason(built, display, style)) is not None else []),
    ]
    if plate_selection is not None:
        story, index = plate_selection
        if any(
            part.type == "picture"
            and part.item_id == story
            and part.block_index == index
            and part.w_px == frame.content_px
            for page in composed.pages
            for part in page.primitives
        ):
            findings.append(
                Reason(
                    kind="layout",
                    code="layout.immersive_plate",
                    params={"item": story, "block": index, "width_px": frame.content_px},
                )
            )
    # The Look's lead family shaped the cover chooser; the plan says so as a reason (§2.10).
    family = family_reason(style, display, facts)
    if family is not None:
        findings.append(family)
    pages = grounded(style, display, composed.pages)
    return composed.model_copy(update={"scale_step": step, "findings": findings, "pages": pages})


#: The group the running head prints under. A page's head is furniture of the page, not the head of
#: the first piece that stands under it: named, so the judge reads it as its own small piece instead
#: of widening the first cell of the page to the whole measure (that widening flattened every
#: spread's dominance: 646 x 323 px against 646 x 303 px, wanted 1.8x).
