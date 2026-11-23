"""The flow's second ledger stage: price the words this fit step really printed.

Selection reads the editor's estimate. Flow owns the fit scale, so only flow can say how
many paragraphs an opening prints; here it reports those words to the ledger and returns
the settled plan the reader and the critic consume (ADR amendment 10 §1).
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan, Extent
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .preview_cut import _preview_paragraphs

#: The block kinds whose words the paper sets; a picture's own words are not read.
PRINTED_KINDS = frozenset({"paragraph", "heading", "quote", "list", "code"})


def settled_plan(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    step: float,
) -> EditorialPlan:
    """Price the opening this fit step prints, leaving the editor's estimate untouched.

    The fit step differs by frame, so it may change an item's printed credit. It never
    changes the edition's reading minutes: those belong to the editor's chosen words.
    """
    if not plan.ledger.numbers:
        return plan
    words: dict[str, int] = {}
    for feature in plan.features:
        item = facts.get(feature.item_id)
        if item is None or item.length is None or item.length.unit != "read":
            continue
        if feature.mode == "preview":
            count = _preview_paragraphs(style, item, step)
        elif feature.mode == "full":
            count = len(item.body)
        else:
            continue
        words[item.item_id] = sum(
            block.words or 0 for block in item.body[:count] if block.kind in PRINTED_KINDS
        )
    ledger = plan.ledger.settle(words)
    extent = Extent(
        read=ledger.numbers["edition.read"].value,
        watch=ledger.numbers["edition.watch"].value,
        listen=ledger.numbers["edition.listen"].value,
    )
    return plan.model_copy(update={"extent": extent, "ledger": ledger})
