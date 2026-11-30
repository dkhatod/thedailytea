"""One claim resolver over the paper's style records (ADR-0100 §2).

The style owns the rows and their predicates; this module owns the order in which
they are tried and the one structured reason each decision emits. There is no
kind ladder and no document read at import: a second section is a style row.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import passes_predicate, resolve_fact
from app.curated.contracts.style import Style


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule,
    style: Style,
) -> tuple[str, Reason]:
    """Return the item's desk and the one rule that chose it."""
    ids = style.desk_ids()
    stated = source_desks.get(item.source_id)

    for rule in style.desk_rules:
        if rule.source_name == item.source_name and rule.shape == item.shape:
            return rule.desk, rule.reason()
    if stated is not None and stated in ids:
        return stated, Reason(kind="desk", code="desk.stated", params={"desk": stated})

    rows = sorted(
        (row for row in style.desks if not row.fallback),
        key=lambda row: (-int(row.length_min_minutes is not None), -row.priority, row.position),
    )
    for row in rows:
        if any(
            passes_predicate(predicate, resolve_fact(predicate.path, [item], ()))
            for predicate in row.subject_claim
        ):
            return row.id, Reason(
                kind="desk",
                code=row.subject_code,
                params={"outlet": str(item.outlet or ""), "desk": row.id},
            )
        if row.length_min_minutes is not None:
            floor = row.length_min_minutes or cut_rule.medium_max_minutes + 1
            if item.length is None or item.length.value < floor:
                continue
        if any(
            passes_predicate(predicate, resolve_fact(predicate.path, [item], ()))
            for predicate in row.claim
        ):
            if stated is not None and stated not in ids:
                return row.id, Reason(
                    kind="desk",
                    code="desk.fallback",
                    params={"stated": stated, "desk": row.id},
                )
            return row.id, row.claim_reason(row.id, item.kind)

    fallback = next(row for row in style.desks if row.fallback)
    params: dict[str, str] = {"kind": item.kind, "desk": fallback.id}
    if stated is not None:
        params["stated"] = stated
    return fallback.id, Reason(kind="desk", code=fallback.code, params=params)
