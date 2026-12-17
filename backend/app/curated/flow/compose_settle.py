"""Settle the printed ledger of one composed book.

The first composition states the figures; this module re-composes with what the
paper actually printed until the masthead and the length labels agree. It owns
the variant rebind and the finite cap ratchet, so `book.py` only decides where
pages stand.

A settling pass composes the paper the search already chose (`pinned`), never a second
search: the ledger moves words and their figures, and re-deciding the arrangement there costs
the whole walk again (measured: 86% of an edition's compositions, up to twelve passes).

The ladder this ratchet calls — which of the editor's stated endings a printed page is worth
— lives in `settle_ends`, and the numbers both ask a printed page, in `settle_measure`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import printed_words_by_item
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from . import cut_trace
from .choices import Composed, Variant
from .errors import FlowError
from .page_keep import keeps_pages
from .settle_ends import _depth, _fill_settled, _lower_to_paragraphs, _section_ends
from .settle_measure import (
    _body_pages,
    _desk_page_cap,
    _fill_share,
    _last_body_page,
    _over_cap,
    _over_patience,
)

Compose = Callable[[EditorialPlan, bool, Mapping[str, int] | None, tuple[Variant, ...]], Composed]
Pinned = Callable[[EditorialPlan, Composed, Mapping[str, int] | None], PagePlan]


def settle_winner(
    *,
    plan: EditorialPlan,
    variants: tuple[Variant, ...],
    facts: Mapping[str, ItemFacts],
    style: Style,
    winner: Composed,
    compose: Compose,
    pinned: Pinned,
    cut_ends: Mapping[str, int] | None = None,
    critique: Callable[[PagePlan], PagePlan] | None = None,
    executor: Any | None = None,
    finish: Callable[[PagePlan, EditorialPlan], PagePlan] | None = None,
) -> PagePlan:
    """Compose again with the ledger each printed page states, then return the book.

    `pinned` recomposes the choice `winner` already made at the step it was drawn at; `compose`
    is the whole walk, kept for an edition the walk made no choice for (no departments) and for
    the variant rebind below.

    `cut_ends` is what the print frame already decided: the words each story prints (`flow.book
    .printed_cut_ends`). A frame that received them lays the same words out and never re-decides
    them — no page-count cap, no fill ladder, only the ratchets that can shorten (ruling D134).
    """
    decides = not cut_ends

    recomposed = False

    def again(caps: Mapping[str, int] | None) -> PagePlan:
        """The settled paper: the same choice when there is one, else the walk."""
        nonlocal recomposed
        recomposed = True
        if winner.candidate is None:
            return compose(plan, True, caps, variants).paper
        return pinned(plan, winner, caps)

    stable = 0
    caps: dict[str, int] = dict(cut_ends or {})
    paper = winner.paper
    #: Each body the page cap moved, and the end it printed before the cap bit.
    capped: dict[str, int] = {}
    #: Each read the empty floor shortened, and the end it printed before the floor bit.
    shortened: dict[str, int] = {}
    #: Reads whose floor move was refused because it would change a page the reader keeps.
    floor_refused: set[str] = set()
    #: Ends this pass already tried to fill a page with: one move per body, never a hunt.
    tried: set[str] = set()
    #: Each paper this settle composed, by its caps and cut fingerprint, with the plan it was
    #: composed under: a paper the walk returns to is a cycle, not a settle (see below).
    visited: dict[tuple[frozenset[tuple[str, int]], object], list[tuple[EditorialPlan, PagePlan]]]
    visited = {}
    cycled = False
    if plan.ledger is not None and plan.ledger.numbers:
        # The bound includes each body's possible cap moves and final stable passes.
        # Keep one extra pass per feature for the ledger and fill moves.
        bound = cut_trace.pass_bound(plan, facts) + len(plan.features)
        for _ in range(bound):
            words = printed_words_by_item(paper.pages)
            settled = plan.ledger.settle(words)
            before = cut_trace.page_fingerprints(
                paper.printed_bodies, paper.pages, paper.scale_step
            )
            extent = plan.extent.model_copy(update={"read": settled.numbers["edition.read"].value})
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
            paper = again(caps)
            after = cut_trace.page_fingerprints(paper.printed_bodies, paper.pages, paper.scale_step)
            if before and before == after:
                stable += 1
            else:
                stable = 0
            # **A figure that flips the paper that prints it is a cycle.** The ledger prices the
            # paper, the price sets the sitting, the sitting sets the peak budget, and the
            # budget can choose a paper that prints a different read: the two never agree, and
            # the walk used to run out its bound and raise. The page negotiates with its
            # material (ADR-0121): when a paper comes round again under the same caps, the
            # paper that prints the most of what the editor offered wins, and it says so.
            seen = visited.setdefault((frozenset(caps.items()), after), [])
            seen.append((plan, paper))
            if len(seen) > 1 and not stable:
                rounds = [
                    one
                    for key, ones in visited.items()
                    if key[0] == frozenset(caps.items())
                    for one in ones
                ]
                plan, paper = max(rounds, key=lambda one: len(one[1].printed_bodies))
                cycled = True
                break
            excess = _over_patience(plan, style, paper.printed_bodies)
            if excess and paper.printed_bodies:
                # A continuation the house forbids is a fit conflict: move to the next
                # ending in the editor's order, never to a break the editor did not state.
                next_caps = cut_trace.lower_caps(
                    plan,
                    facts,
                    style,
                    caps,
                    {item: paper.printed_bodies[item] for item in excess},
                    allow_exhausted=True,
                )
                if next_caps == caps:
                    break
                caps = next_caps
                stable = 0
                continue
            if decides:
                # The desk's page cap is a hard rule, not a score term (rulings D128/D134):
                # a body that prints past it is cut to the next earlier ending the editor
                # state, and the settle recomposes. The floor wins: `lower_caps` only ever
                # lands on a legal ending, so a cap no legal end fits is left as it printed
                # and stated (`layout.page_cap` with `pages` over `cap`).
                over = _over_cap(plan, style, paper)
                if over:
                    next_caps = _lower_to_paragraphs(plan, facts, style, caps, over, paper)
                    if next_caps != caps:
                        for item in over:
                            capped.setdefault(item, paper.printed_bodies[item].end_block)
                        caps = next_caps
                        stable = 0
                        continue
                empty = tuple(
                    one for one in _under_floor(plan, style, paper) if one not in floor_refused
                )
                if empty:
                    # A last page under the floor: the read ends one page earlier and the paper
                    # says why (owner, D183). The cap only ever moves earlier, and the move is
                    # refused when it would change a page the reader keeps (owner, D198: the
                    # floor may remove only the words that were on the last page, never more).
                    next_caps = _lower_to_paragraphs(plan, facts, style, caps, empty, paper)
                    moved = [one for one in empty if next_caps.get(one) != caps.get(one)]
                    if moved:
                        candidate = again(next_caps)
                        if all(keeps_pages(paper, candidate, one) for one in moved):
                            for item in moved:
                                shortened.setdefault(item, paper.printed_bodies[item].end_block)
                            caps = next_caps
                            stable = 0
                            continue
                        # The shortening would take words from the page it keeps: the page
                        # keeps its ink and states its air instead of printing a stub.
                        floor_refused.update(moved)
            # The end the page prints is the promise: the record and the byline both read
            # it. Write that end back before any filling end may be preferred, so a pass
            # can never price a cut the paper did not reach.
            written = _written_back(caps, paper)
            if written != caps:
                caps = written
                stable = 0
                continue
            if stable:
                # The caps have settled, so the paper below is the one the reader gets.
                # The fill ladder measures THAT paper, never this pass's (it used to run
                # here, where every pass had already been judged before the ratchet moved
                # the caps, and on a day whose caps cannot move it never ran at all).
                break
            if paper.printed_bodies and not any(
                feature.cut is not None and feature.cut.endings for feature in plan.features
            ):
                # Older single-cut plans still let a label conflict lower the cap. An
                # ordered ending is moved only by a measured page-fit conflict below.
                lowered = cut_trace.lower_caps(
                    plan, facts, style, caps, paper.printed_bodies, allow_exhausted=True
                )
                if lowered == caps:
                    break
                caps = lowered
        else:
            if paper.printed_bodies:
                raise FlowError(
                    "layout.cut.label_mismatch: the label figures did not settle",
                )
        # A main that ends on a page under the floor wasted the page the reader paid for:
        # the promise is honest, and the editor's own endings may set a full page instead.
        # The ladder runs once, here, on the SETTLED paper (ruling D32, 1 December 2026).
        # Only the frame that decides the words fills: a later frame lays the same words out,
        # so a rung it climbed would print a different story on the phone (ruling D134).
        if decides:
            caps, paper = _fill_settled(plan, style, caps, paper, again, tried, executor=executor)
            # A cut story ends like a chapter, not like a truncation (owner, D138): among the
            # endings that print inside the cap, the deepest SECTION end wins over the deepest
            # paragraph, because a section end closes a thought. It runs last, so the fill
            # ladder cannot trade the whole ending for a fuller page.
            caps, paper = _section_ends(plan, facts, style, caps, paper, again)
    if plan.ledger is not None and plan.ledger.numbers and not cycled:
        # A row's length label is a printed atom, but the settled figure can make that
        # label disappear: the first pass prices it, the next paper drops it, and the
        # cut fingerprints still match. Settle that remaining drift without moving a
        # cap, so the masthead states the words the final paper actually prints.
        for _ in range(3):
            words = printed_words_by_item(paper.pages)
            settled = plan.ledger.settle(words)
            read = settled.number("edition.read").value
            if read == plan.ledger.number("edition.read").value:
                break
            extent = plan.extent.model_copy(update={"read": read})
            plan = plan.model_copy(update={"ledger": settled, "extent": extent})
            paper = again(caps)
    # The critic's findings ride the paper that prints, in the one place they always stood:
    # after the composed paper's own reasons and before the walk's trace (`winner.trace`),
    # which the pinned paper carries at its end. Every trial the settle discarded paid no
    # critic; the page the reader gets carries the same findings in the same order.
    if critique is not None and recomposed and winner.candidate is not None:
        paper = with_critique(paper, winner.trace, critique)
    if finish is not None and recomposed and winner.candidate is not None:
        paper = finish(paper, plan)
    # The cap's decision is stated on the paper the reader gets, after the last recompose:
    # a reason written before it would be dropped with the paper it described (D128).
    paper = _with_floor_findings(style, paper, shortened) if shortened else paper
    if cycled:
        paper = paper.model_copy(
            update={
                "findings": [
                    *paper.findings,
                    Reason(
                        kind="layout",
                        code="layout.settle_cycle",
                        params={"bodies": len(paper.printed_bodies)},
                    ),
                ]
            }
        )
    return _with_read_findings(plan, style, paper, capped) if capped else paper


def with_critique(
    paper: PagePlan,
    trace: tuple[Reason, ...],
    critique: Callable[[PagePlan], PagePlan],
) -> PagePlan:
    """The critic's findings on a paper the walk or settle chose, in their one place (C2).

    A paper carries the composed paper's own reasons `R`, then the critic's findings `A`,
    then the walk's trace `T` (`winner.trace`, which every chosen paper ends with); the
    critic reads the paper with `R` alone, exactly as it did when every candidate paid it.
    The findings are computed once, on the paper that prints, never on a discarded trial.
    """
    base = len(paper.findings) - len(trace)
    bare = paper.model_copy(update={"findings": list(paper.findings[:base])})
    added = critique(bare).findings[base:]
    return paper.model_copy(
        update={"findings": [*paper.findings[:base], *added, *paper.findings[base:]]}
    )


#: The share of a page's working area a body must fill for the page to earn its place.
#: The art-direction loop's `main_fill` row measures the same number on the printed plan;
#: a page under it is a printed page the reader paid for and did not get (owner, 30 Nov 2026).
def _with_read_findings(
    plan: EditorialPlan, style: Style, paper: PagePlan, moved: Mapping[str, int]
) -> PagePlan:
    """State the reads' decisions on the plan: the cap's move, and the air a last page keeps."""
    stated: list[Reason] = []
    for item_id, before in moved.items():
        body = paper.printed_bodies.get(item_id)
        cap = _desk_page_cap(plan, style, item_id)
        if body is None or cap is None:
            continue
        reason = plan.desk_reasons.get(item_id)
        pages = _body_pages(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.page_cap",
                params={
                    "item": item_id,
                    "desk": str(reason.params.get("desk", "")) if reason is not None else "",
                    "cap": cap,
                    "pages": pages,
                    "from_break": before,
                    "to_break": body.end_block,
                    # The reading floor outranks the cap: 1 is the stated conflict.
                    "over_cap": 1 if pages > cap else 0,
                },
            )
        )
    # A read's last page under the shape's fill target states its air, so a hole is a decision
    # the colophon can print and never an accident (owner, D138/D149; the target is data).
    target = style.pages.shape(_depth(plan)).reading_fill
    for item_id in paper.printed_bodies:
        if _desk_page_cap(plan, style, item_id) is None:
            continue
        share = _fill_share(paper, style, item_id)
        if share >= target:
            continue
        page = _last_body_page(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.reading_air",
                params={
                    "item": item_id,
                    "page": page.n if page is not None else 0,
                    "fill": round(share, 3),
                    "target": target,
                },
            )
        )
    if not stated:
        return paper
    return paper.model_copy(update={"findings": [*paper.findings, *stated]})


#: The break reasons that close a section of the story rather than stop it mid-thought
#: (`contracts.breaks`: the author's divider, a change of subject, a subhead's first lines).
def _under_floor(plan: EditorialPlan, style: Style, paper: PagePlan) -> tuple[str, ...]:
    """Reads whose last page is emptier than design §13 allows (owner, D183).

    A page but the paper's last may not be emptier than `empty_floor`. A read with a page to
    spare re-cuts one shorter: the cap is a ceiling, not a target, and air on a page the reader
    paid for is a defect unless it is stated.
    """
    floor = 1.0 - style.pages.shape(_depth(plan)).empty_floor
    return tuple(
        item_id
        for item_id in paper.printed_bodies
        if _desk_page_cap(plan, style, item_id) is not None
        and _body_pages(paper, item_id) > 1
        and _fill_share(paper, style, item_id) < floor
    )


def _written_back(caps: Mapping[str, int], paper: PagePlan) -> dict[str, int]:
    """The caps with every printed body's end, so no pass prices a cut the page did not reach.

    A record states the block the pages printed, and the byline states the minutes of that
    prefix; when a pass asked for a later end than the frame could set, the next pass must
    state the printed end, not the request (ruling 11, 30 November 2026).
    """
    out = dict(caps)
    for item_id, body in paper.printed_bodies.items():
        if out.get(item_id, body.end_block) != body.end_block:
            out[item_id] = body.end_block
    return out


#: How many of the editor's endings one underfilled body may try on each side of the one
#: it printed. A cut lists nine or ten endings on the captured days, so a body whose every
#: nearest ending leaves the page short still reaches the one that ends at a page foot.
#: Each try is one settled recomposition of the same choice, never a search.
def _with_floor_findings(style: Style, paper: PagePlan, moved: Mapping[str, int]) -> PagePlan:
    """State every read the empty floor shortened: the page it kept and the share it fills."""
    shape = style.pages.default_shape
    stated = [
        Reason(
            kind="layout",
            code="page_end.floor_shortened",
            params={
                "item": item_id,
                "from_break": before,
                "to_break": paper.printed_bodies[item_id].end_block
                if item_id in paper.printed_bodies
                else before,
                "empty_floor": style.pages.shapes[shape].empty_floor
                if shape in style.pages.shapes
                else 0.25,
            },
        )
        for item_id, before in moved.items()
    ]
    return paper.model_copy(update={"findings": [*paper.findings, *stated]}) if stated else paper
