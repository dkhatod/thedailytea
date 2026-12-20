"""Project the body plan without the residual desk, and settle the back after the body."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import EditorialPlan, Ledger
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, PrimitiveRef
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .furniture.closing import close as close_pages
from .furniture.head import furnish_run
from .plan_assemble import _stamp_numbers


def residual_desks(style: Style) -> set[str]:
    return {row.id for row in style.desks if row.fallback}


def residual_items(plan: EditorialPlan, style: Style) -> set[str]:
    ids = residual_desks(style)
    found: set[str] = set()
    for desk in plan.desks:
        if desk.desk_id in ids:
            found.update(desk.item_ids, desk.features, desk.briefs, desk.rows, desk.offers)
    for item_id, reason in plan.desk_reasons.items():
        if (reason.code == "desk.hidden" and reason.params.get("into") in ids) or reason.params.get(
            "desk"
        ) in ids:
            found.add(item_id)
    return found


def body_plan(plan: EditorialPlan, style: Style) -> EditorialPlan:
    residual = residual_desks(style)
    if not any(desk.desk_id in residual for desk in plan.desks):
        return plan
    drop = residual_items(plan, style)
    desks = [
        desk.model_copy(
            update={
                "item_ids": [one for one in desk.item_ids if one not in drop],
                "features": [one for one in desk.features if one not in drop],
                "briefs": [one for one in desk.briefs if one not in drop],
                "rows": [one for one in desk.rows if one not in drop],
                "offers": [one for one in desk.offers if one not in drop],
                "lead": None if desk.lead in drop else desk.lead,
            }
        )
        if desk.desk_id in residual
        else desk
        for desk in plan.desks
    ]
    features = [
        feature.model_copy(
            update={
                "also": tuple(line for line in feature.also or () if line.item_id not in drop),
                "also_more": 0,
            }
        )
        if feature.item_id in drop or any(line.item_id in drop for line in feature.also or ())
        else feature
        for feature in plan.features
    ]
    features = [feature for feature in features if feature.item_id not in drop]
    lead = plan.lead
    if lead in drop:
        lead = features[0].item_id if features else None
    order = [one for one in plan.order if one not in drop]
    pairings = [
        pairing.model_copy(
            update={"item_ids": [one for one in pairing.item_ids if one not in drop]}
        )
        for pairing in plan.pairings
    ]
    pairings = [pairing for pairing in pairings if pairing.item_ids]
    rundown = [
        group.model_copy(update={"item_ids": [one for one in group.item_ids if one not in drop]})
        for group in plan.rundown
    ]
    rundown = [group for group in rundown if group.item_ids]
    coming = [one for one in plan.coming_up if one not in drop]
    numbers = {}
    for key, number in plan.ledger.numbers.items():
        if any(key.startswith(f"desk.{desk_id}.") for desk_id in residual):
            continue
        kept = tuple(one for one in number.item_ids if one not in drop)
        numbers[key] = number.model_copy(update={"item_ids": kept})
    update: dict[str, object] = {
        "desks": desks,
        "features": features,
        "lead": lead,
        "order": order,
        "pairings": pairings,
        "rundown": rundown,
        "coming_up": coming,
        "ledger": plan.ledger.model_copy(update={"numbers": numbers}),
    }
    if lead is None and plan.kind == "edition" and not features:
        update["kind"] = "rundown"
    return plan.model_copy(update=update)


def page_order(pages: Sequence[Page]) -> list[PrimitiveRef]:
    return [
        PrimitiveRef(page_n=page.n, index=index)
        for page in pages
        for index in range(len(page.primitives))
    ]


def with_ledger(paper: PagePlan, ledger: Ledger, pages: Sequence[Page]) -> PagePlan:
    rebuilt = paper.model_copy(
        update={"pages": list(pages), "reading_order": page_order(pages), "ledger": ledger}
    )
    return _stamp_numbers(rebuilt, ledger)


def close_and_furnish(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    tables: Mapping[str, Cut],
    frame: Frame,
    pages: Sequence[Page],
    goodbye: str,
) -> list[Page]:
    before = len(pages)
    folios = {page.n: [part for part in page.primitives if part.role == "folio"] for page in pages}
    stripped = [
        page.model_copy(
            update={"primitives": [part for part in page.primitives if part.role != "folio"]}
        )
        for page in pages
    ]
    closed = close_pages(style, plan, facts, tables, frame, list(stripped), goodbye=goodbye)
    restored = []
    for page in closed:
        if page.n in folios and not any(part.role == "folio" for part in page.primitives):
            page = page.model_copy(update={"primitives": [*page.primitives, *folios[page.n]]})
        restored.append(page)
    if len(restored) > before:
        tail = furnish_run(style, plan, facts, tables, frame, restored[before:])
        restored = [*restored[:before], *tail]
    return restored
