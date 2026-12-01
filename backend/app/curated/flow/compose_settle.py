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
) -> PagePlan:
    """Compose again with the ledger each printed page states, then return the book.

    `pinned` recomposes the choice `winner` already made at the step it was drawn at; `compose`
    is the whole walk, kept for an edition the walk made no choice for (no departments) and for
    the variant rebind below.
    """

    def again(caps: Mapping[str, int] | None) -> PagePlan:
        """The settled paper: the same choice when there is one, else the walk."""
        if winner.candidate is None:
            return compose(plan, True, caps, variants).paper
        return pinned(plan, winner, caps)

    stable = 0
    caps: dict[str, int] = {}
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
            excess = cut_trace.too_many_pages(plan, style, paper.pages)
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
            # A main that ends on a page under the floor wasted the page the reader paid
            # for. The one move left is the editor's own earlier ending: the deepest one
            # that ends where this paper's page already fills.
            moves = _fill_moves(style, paper, tried)
            if moves:
                tried.update(moves)
                filled = again({**caps, **moves})
                if _fill_kept(paper, filled, moves, style):
                    caps = {**caps, **moves}
                    paper = filled
                    stable = 0
                    continue
            if stable:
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


def _fill_moves(style: Style, paper: PagePlan, tried: set[str]) -> dict[str, int]:
    """The editor's ending that lands each underfilled main on the page it already fills.

    The move is measured against the end the pages printed (never the cap a pass asked for):
    the last body page is short, and the editor's deepest ending before that page's first
    paragraph ends where the preceding page is full. A body this pass already moved is left
    alone, so the settle makes one measured move per body and never hunts.
    """
    moves: dict[str, int] = {}
    for item_id, body in paper.printed_bodies.items():
        if item_id in tried:
            continue
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        if frame is None:
            continue
        page = _last_body_page(paper, item_id)
        if page is None or _fill(page, frame) >= FILL_FLOOR:
            continue
        first = min(
            (
                primitive.block_index or 0
                for primitive in page.primitives
                if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
            ),
            default=None,
        )
        earlier = [end for end in body.cut.endings if first is not None and end < first]
        if not earlier:
            continue
        end = max(earlier)
        if end < body.end_block:
            moves[item_id] = end
    return moves


def _fill_kept(before: PagePlan, after: PagePlan, moves: Mapping[str, int], style: Style) -> bool:
    """Whether every moved ending prints what it promises and fills more than it replaced."""
    for item_id, end in moves.items():
        body = after.printed_bodies.get(item_id)
        if body is None or body.end_block != end:
            return False
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        page, old = _last_body_page(after, item_id), _last_body_page(before, item_id)
        if frame is None or page is None or old is None:
            return False
        if _fill(page, frame) < FILL_FLOOR or _fill(page, frame) <= _fill(old, frame):
            return False
    return True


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


def _fill(page: Any, frame: Any) -> float:
    """The share of the working area a page's bodies reach, measured as the loop measures it."""
    top = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    bottom = max(
        (
            primitive.y_px + primitive.h_px
            for primitive in page.primitives
            if (primitive.group_id or "").startswith("body:")
        ),
        default=top,
    )
    return (bottom - top) / max(1, foot - top)
