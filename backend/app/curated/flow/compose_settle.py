"""Settle the printed ledger of one composed book.

The first composition states the figures; this module re-composes with what the
paper actually printed until the masthead and the length labels agree. It owns
the variant rebind and the finite cap ratchet, so `book.py` only decides where
pages stand.

A settling pass composes the paper the search already chose (`pinned`), never a second
search: the ledger moves words and their figures, and re-deciding the arrangement there costs
the whole walk again (measured: 86% of an edition's compositions, up to twelve passes).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import printed_words_by_item
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from . import cut_trace
from .choices import Composed, Variant
from .errors import FlowError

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

    def again(caps: Mapping[str, int] | None) -> PagePlan:
        """The settled paper: the same choice when there is one, else the walk."""
        if winner.candidate is None:
            return compose(plan, True, caps, variants).paper
        return pinned(plan, winner, caps)

    stable = 0
    caps: dict[str, int] = dict(cut_ends or {})
    paper = winner.paper
    #: Ends this pass already tried to fill a page with: one move per body, never a hunt.
    tried: set[str] = set()
    if plan.ledger is not None and plan.ledger.numbers:
        # One pass per legal end, plus one per feature: a fill move costs a pass and the
        # ledger it makes stale costs one more.
        bound = cut_trace.pass_bound(plan, facts, style) + len(plan.features)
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
            caps, paper = _fill_settled(plan, style, caps, paper, again, tried)
    if plan.ledger is not None and plan.ledger.numbers:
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
    return paper


#: The share of a page's working area a body must fill for the page to earn its place.
#: The art-direction loop's `main_fill` row measures the same number on the printed plan;
#: a page under it is a printed page the reader paid for and did not get (owner, 30 Nov 2026).
FILL_FLOOR = 0.80

#: The share the ladder aims at before it stops measuring endings. It is the same target the
#: editor's own ending choice states (`flow.main_article.choose_ending`, `target_fill`): a page
#: over the owner's floor but under this one is a page worth one more measured ending.
FILL_TARGET = 0.90


def _over_patience(plan: EditorialPlan, style: Style, bodies: Mapping[str, Any]) -> tuple[str, ...]:
    """Bodies whose printed reading asks for more time than the house allows one story.

    The continuation allowance is the reader's patience, and patience is time (ruling D32,
    1 December 2026). It used to count pages, so the same allowance bought an A4 sheet and a
    third of one on the phone, and a main's own cut changed from frame to frame. Measured
    here in minutes of the words a body prints, so one story costs the same wherever it lands.
    """
    ceiling = style.body_cut.continuation_max_minutes * style.words_per_minute
    return tuple(
        feature.item_id
        for feature in plan.features
        if feature.item_id in bodies and bodies[feature.item_id].body_words > ceiling
    )


def _fill_settled(
    plan: EditorialPlan,
    style: Style,
    caps: dict[str, int],
    paper: PagePlan,
    again: Callable[[Mapping[str, int] | None], PagePlan],
    tried: set[str],
) -> tuple[dict[str, int], PagePlan]:
    """Move each underfilled main to the ending that prints the fullest last page.

    Every rung of a body is measured (one recomposition each), and the best page over the
    owner's floor is kept: the first rung that reaches `FILL_TARGET` ends the search, so a
    page that can be full is not left merely acceptable. One move per body, because a body
    this round measured is in `tried`: the round count is the number of printed bodies, and
    the settle never hunts.
    """
    for _ in range(len(paper.printed_bodies) + 1):
        moved = False
        for item_id, ends in _fill_openings(style, paper, tried).items():
            tried.add(item_id)
            best: tuple[float, dict[str, int], PagePlan] | None = None
            for end in ends:
                filled = again({**caps, item_id: end})
                share = _fill_kept(plan, paper, filled, {item_id: end}, style)
                if share is None:
                    continue
                if best is None or share > best[0]:
                    best = (share, {**caps, item_id: end}, filled)
                if share >= FILL_TARGET:
                    break
            if best is not None:
                _, caps, paper = best
                moved = True
                break
        if not moved:
            break
    return caps, paper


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
FILL_TRIES = 8


def _fill_openings(style: Style, paper: PagePlan, tried: set[str]) -> dict[str, list[int]]:
    """The endings a short main may try, on both sides of the one it printed.

    A page under `FILL_TARGET` is worth measuring, not only one under the owner's floor
    (`FILL_FLOOR`, the share the art-direction loop fails): the aim is the page the reader
    gets, and the floor is the least the paper may print.

    The move is measured against the end the pages printed (never the cap a pass asked
    for): the last body page stands under the aim, so a later ending may fill it, and an
    ending one step earlier may end the body on the page before — already full — instead.
    Both sides run NEAREST first, so the ending the ladder keeps is the smallest change to
    the editor's own choice, and the later ending wins a tie (owner, 29 November 2026).

    A body this pass already tried is left alone, and each side is bounded by
    `FILL_TRIES`, so the settle makes a measured move and never hunts (ruling 11,
    30 November 2026: the promise precedes the preference). The page-break end the first
    version looked for is simply the deepest shallower ending, so one window states both.
    """
    openings: dict[str, list[int]] = {}
    for item_id, body in paper.printed_bodies.items():
        if item_id in tried:
            continue
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        if frame is None:
            continue
        page = _last_body_page(paper, item_id)
        if page is None or _fill(page, frame, item_id) >= FILL_TARGET:
            continue
        printed = body.end_block
        later = sorted(end for end in body.cut.endings if end > printed)[:FILL_TRIES]
        earlier = sorted((end for end in body.cut.endings if end < printed), reverse=True)
        ends = later + earlier[:FILL_TRIES]
        if ends:
            openings[item_id] = ends
    return openings


def _fill_kept(
    plan: EditorialPlan,
    before: PagePlan,
    after: PagePlan,
    moves: Mapping[str, int],
    style: Style,
) -> float | None:
    """The share of the last page the move earns, or None when the move is refused.

    A move is refused when it does not print the ending it promises, when it does not fill
    more than it replaced, or when it buys reading the house refuses: a full page is never
    paid for with a story past the style's patience (ruling D32, 1 December 2026).
    """
    allowed = set(_over_patience(plan, style, before.printed_bodies))
    if set(_over_patience(plan, style, after.printed_bodies)) - allowed:
        return None
    earned: list[float] = []
    for item_id, end in moves.items():
        body = after.printed_bodies.get(item_id)
        if body is None or body.end_block != end:
            return None
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        page, old = _last_body_page(after, item_id), _last_body_page(before, item_id)
        if frame is None or page is None or old is None:
            return None
        share = _fill(page, frame, item_id)
        if share <= _fill(old, frame, item_id):
            return None
        earned.append(share)
    return min(earned) if earned else None


def _last_body_page(paper: PagePlan, item_id: str) -> Any:
    """The last page that prints one cut's body."""
    found = None
    for page in paper.pages:
        if any(
            primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
            for primitive in page.primitives
        ):
            found = page
    return found


def _fill(page: Any, frame: Any, item_id: str | None = None) -> float:
    """The share of the working area a page's bodies reach, measured as the loop measures it.

    `item_id` measures only that piece's own ink (`body:` and `pull:` primitives), which is
    the number the art-direction loop's `main_fill` row checks: a page that also carries
    another story's body would otherwise read as full while the main's own page stands short.
    """
    top = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    bottom = max(
        (
            primitive.y_px + primitive.h_px
            for primitive in page.primitives
            if (primitive.group_id or "").startswith(("body:", "pull:"))
            and (item_id is None or primitive.item_id == item_id)
        ),
        default=top,
    )
    return (bottom - top) / max(1, foot - top)
