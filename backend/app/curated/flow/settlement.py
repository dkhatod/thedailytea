"""The flow's second ledger stage: price the words this frame really prints.

Selection prices its seats. Flow owns the fit step and the desk format, so only flow can
say whether an opening prints paragraphs or a row; here it reports every printed atom
to the ledger and returns the settled plan the reader and the critic consume
(ADR amendment 12).
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Mode
from app.curated.contracts.editorial import EditorialPlan, Extent, Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import printed_words
from app.curated.contracts.style import Style

from .preview_cut import _preview_paragraphs


def _frame_mode(plan: EditorialPlan, feature: Feature, desks: Mapping[str, str]) -> Mode:
    """What this feature really prints: a body on a feature desk, a row elsewhere.

    A briefing and a watch grid print even their features as rows (a lead may still open
    the desk), so pricing the editor's `full` body there would state minutes no page holds.
    """
    desk = desks.get(feature.item_id)
    if desk and desk != "feature" and feature.item_id != plan.lead:
        return "notice"
    return feature.mode


def settled_plan(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    step: float,
) -> EditorialPlan:
    """Price every printed item at this fit step, from the one atom rule.

    A row keeps its own headline and line; a preview keeps the step's paragraphs. The
    edition figure is the floor of their sum; the fit step cannot claim more than the
    frame prints (OakNova's per-frame ruling of 24 November).
    """
    if not plan.ledger.numbers:
        return plan
    desks = {
        item_id: desk.format
        for desk in plan.desks
        for item_id in desk.item_ids
    }
    modes: dict[str, Mode] = {
        feature.item_id: _frame_mode(plan, feature, desks) for feature in plan.features
    }
    printed_ids = set(modes)
    for desk in plan.desks:
        printed_ids.update(desk.item_ids)
    for group in plan.rundown:
        printed_ids.update(group.item_ids)
    for pair in plan.pairings:
        printed_ids.update(pair.item_ids)
    printed_ids.update(plan.coming_up)
    words: dict[str, int] = {}
    for key in plan.ledger.numbers:
        if key.startswith("item.") and key.endswith(".printed"):
            words[key.removeprefix("item.").removesuffix(".printed")] = 0
    for item_id in printed_ids:
        item = facts.get(item_id)
        if item is None:
            continue
        mode = modes.get(item_id, "notice")
        paragraphs = (
            _preview_paragraphs(style, item, step) if mode == "preview" else 3
        )
        words[item_id] = printed_words(item, mode, paragraphs)
    ledger = plan.ledger.settle(words)
    extent = Extent(
        read=ledger.numbers["edition.read"].value,
        watch=ledger.numbers["edition.watch"].value,
        listen=ledger.numbers["edition.listen"].value,
    )
    return plan.model_copy(update={"extent": extent, "ledger": ledger})
