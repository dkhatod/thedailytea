"""Fixtures for the From More band integration proofs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.contracts.editorial import LedgerNumber, RundownMore
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.flow import cut_trace
from tests.curated_editor_fixtures import edit, edition, facts, with_a_stated_break


def band_spares(spares: int):
    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    return [
        facts(
            f"m{index}",
            minutes=2,
            words=200,
            ways=2,
            source=f"m{index}",
            title=f"A spare story {index}",
        ).model_copy(
            update={"body": (BodyBlock(kind="paragraph", text=clean, words=len(clean.split())),)}
        )
        for index in range(spares)
    ]


def left_in_more(plan: Any, item_ids: list[str], facts_by_id: Mapping[str, ItemFacts]) -> Any:
    """Move spare items from returned pairings into the desk's More remainders."""
    ids = [item_id for item_id in item_ids if item_id in facts_by_id]
    if not ids:
        return plan
    drop = set(ids)
    pairings = [one for one in plan.pairings if not (set(one.item_ids) & drop)]
    desks = [
        desk.model_copy(update={"item_ids": [one for one in desk.item_ids if one not in drop]})
        for desk in plan.desks
    ]
    grouped: dict[tuple[str, str], list[str]] = {}
    for item_id in ids:
        reason = plan.desk_reasons.get(item_id)
        desk = reason.params.get("desk") if reason is not None else ""
        desk = desk if isinstance(desk, str) and desk else ""
        grouped.setdefault((desk, facts_by_id[item_id].source_id), []).append(item_id)
    known = {(entry.desk_id or "", entry.source_id) for entry in plan.rundown_more}
    more = list(plan.rundown_more)
    for (desk, source), group in grouped.items():
        if (desk, source) in known:
            continue
        more.append(
            RundownMore(
                source_id=source,
                source_name=facts_by_id[group[0]].outlet or source,
                desk_id=desk or None,
                count=len(group),
                item_ids=group,
                capped_count=0,
            )
        )
    numbers = dict(plan.ledger.numbers)
    by_desk: dict[str, list[str]] = {}
    for item_id in ids:
        reason = plan.desk_reasons.get(item_id)
        desk = reason.params.get("desk") if reason is not None else ""
        if isinstance(desk, str) and desk:
            by_desk.setdefault(desk, []).append(item_id)
    for desk, items in by_desk.items():
        key = f"desk.{desk}.left"
        old = numbers.get(key)
        if old is None:
            numbers[key] = LedgerNumber(
                key=key,
                value=float(len(items)),
                unit="items",
                sitting_minutes=int(plan.ledger.sitting.value),
                item_ids=tuple(items),
                destination="More",
            )
        else:
            kept = tuple(one for one in old.item_ids if one not in drop)
            numbers[key] = old.model_copy(
                update={
                    "value": old.value + len(items),
                    "unit": "items",
                    "item_ids": (*kept, *items),
                    "destination": "More",
                }
            )
    for key, number in list(numbers.items()):
        if not (key.startswith("desk.") and number.item_ids and (set(number.item_ids) & drop)):
            continue
        if key.endswith(".left") or number.destination == "More":
            continue
        kept = tuple(one for one in number.item_ids if one not in drop)
        value = float(len(kept)) if number.unit == "items" else number.value
        numbers[key] = number.model_copy(update={"item_ids": kept, "value": value})
    ledger = plan.ledger.model_copy(update={"numbers": numbers})
    return plan.model_copy(
        update={"pairings": pairings, "desks": desks, "rundown_more": more, "ledger": ledger}
    )


def _with_spares(style, materials: int = 4, spares: int = 3):
    """A plan whose reads fill the front AND whose More rows still hold the spares."""
    pool = [
        with_a_stated_break(facts(f"a{index}", minutes=8, words=600, ways=3, source=f"a{index}"))
        for index in range(materials)
    ]
    pool += band_spares(spares)
    plan = edit(edition(*pool, source_desks={item.source_id: "news" for item in pool}), style=style)
    item_facts = {item.item_id: item for item in pool}
    found = cut_trace.numbers(plan, item_facts, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    plan = plan.model_copy(update={"ledger": ledger})
    plan = left_in_more(
        plan, [item.item_id for item in pool if item.item_id.startswith("m")], item_facts
    )
    return plan, item_facts


BAND_GROUPS = ("preview:band:", "band:", "preview:band-rows:")


def _bands(paper) -> list:
    """Every 'From More' band primitive the composed paper prints, in any band family."""
    return [
        primitive
        for page in paper.pages
        for primitive in page.primitives
        if (primitive.group_id or "").startswith(BAND_GROUPS)
    ]


def _with_band_share(style, share: float, *, per_edition: int = 2):
    """The same style, asking for bands at another share of the sheet. Data only."""
    shape = style.pages.shape("long")
    changed = shape.model_copy(
        update={"band_min_share": share, "band_max_per_edition": per_edition}
    )
    pages = style.pages.model_copy(update={"shapes": {"long": changed}})
    return style.model_copy(update={"pages": pages})
