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
    if plan.ledger is not None and plan.ledger.numbers:
        bound = cut_trace.pass_bound(plan, facts, style)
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
