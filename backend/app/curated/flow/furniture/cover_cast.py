"""The front's cast: one story leads, at most four others follow.

The editor authors `plan.lead`. This module reads the style's desk row and picks the
printed cast from the plan's own items; a desk the row does not admit leaves a structured
reason, never a second lead. One cast story may carry its own picture when the lead has
none of its own, bound to the headline the row prints (ADR-0088 amendment 27).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture, can_dominate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from ..desk_format import has_still
from ..keyed import Keyed, joined
from ..column_items import printed_length


@dataclass(frozen=True)
class CastRow:
    """One also-today line: its item, printed number, desk fact and optional picture."""

    item_id: str
    number: int
    title: str
    #: The desk and the minutes the row prints: `Keyed`, so a printed minute keeps the
    #: ledger number it states (amendment 10 §1).
    meta: Keyed
    desk: str | None
    picture: ItemFacts | None


@dataclass(frozen=True)
class Cast:
    """The lead the front may print, its cast, and the reasons for any refusal."""

    lead: str | None
    rows: tuple[CastRow, ...]
    reasons: tuple[Reason, ...]
    pictured: str | None


def _desk_of(plan: EditorialPlan, item_id: str) -> str | None:
    for desk in plan.desks:
        if item_id in desk.item_ids:
            return desk.desk_id
    return None


def cast(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    pages: Mapping[str, int] | None = None,
) -> Cast:
    """The front's one lead and at most `style.cover.cast_rows` other lines."""
    rules = style.cover
    allowed = set(rules.lead_desks)
    reasons: list[Reason] = []
    lead = plan.lead
    lead_desk = _desk_of(plan, lead) if lead is not None else None
    if lead_desk is not None and lead_desk not in allowed:
        reasons.append(
            Reason(
                kind="layout",
                code="cover.lead_refused",
                params={"desk": lead_desk, "item": str(lead)},
            )
        )
        lead = None
    if lead is not None and facts.get(lead) is not None and facts[lead].picture is None:
        reasons.append(
            Reason(kind="layout", code="cover.picture_absent_on_lead", params={"item": lead})
        )

    candidates: list[str] = []
    if lead is not None:
        candidates.extend(feature.item_id for feature in plan.features if feature.item_id != lead)
    else:
        candidates.extend(feature.item_id for feature in plan.features)
    candidates.extend(item_id for group in plan.rundown for item_id in group.item_ids)
    for desk in plan.desks:
        candidates.extend(desk.briefs)
        candidates.extend(desk.rows)
    seen: set[str] = set()
    rows: list[CastRow] = []
    for item_id in candidates:
        if item_id in seen or item_id == lead or item_id not in facts:
            continue
        seen.add(item_id)
        desk_id = _desk_of(plan, item_id)
        if desk_id is not None and desk_id not in allowed:
            reasons.append(
                Reason(
                    kind="layout",
                    code="cover.lead_refused",
                    params={"desk": desk_id, "item": item_id},
                )
            )
            continue
        item = facts[item_id]
        desk = next((one for one in plan.desks if one.desk_id == desk_id), None)
        minutes = printed_length(style, plan, item, short=True)
        meta = joined(part for part in (desk.name if desk else "", minutes) if str(part))
        rows.append(
            CastRow(
                item_id=item_id,
                number=len(rows) + 2,
                title=item.title,
                meta=meta,
                desk=desk_id,
                picture=None,
            )
        )
        if len(rows) >= rules.cast_rows:
            break

    pictured: str | None = None
    lead_item = facts.get(lead) if lead is not None else None
    if rules.cast_picture and (lead_item is None or not has_still(lead_item)):
        eligible: list[tuple[CastRow, Picture]] = []
        for row in rows:
            picture = facts[row.item_id].picture if row.item_id in facts else None
            if picture is None or not can_dominate(picture):
                continue
            if (of(picture).capacity.px_w or 0) >= rules.cast_picture_min_px:
                eligible.append((row, picture))
        if eligible:
            pictured = max(eligible, key=lambda one: of(one[1]).capacity.px_w or 0)[0].item_id
            rows = [
                replace(
                    row,
                    picture=facts[row.item_id] if row.item_id == pictured else None,
                )
                for row in rows
            ]
    return Cast(lead=lead, rows=tuple(rows), reasons=tuple(reasons), pictured=pictured)
