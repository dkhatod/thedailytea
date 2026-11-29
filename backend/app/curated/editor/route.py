"""The one form-route validator and the reason-emission check (design §3.1, §3.5).

Contracts hold records; this module knows the desks and the style's token ids,
so it is the only place that answers whether a route can be honoured. A refusal
is a `FormRouteError` with a code and `JsonScalar` params, never prose.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import JsonScalar
from app.curated.contracts.editorial import ArtDirection
from app.curated.contracts.form_route import (
    FACT_PATHS,
    FORM_REASON_CODES,
    FormRoute,
    FormRouteError,
)
from app.curated.contracts.style import Style


def validate_route(
    route: FormRoute, style: Style, desk_ids: tuple[str, ...] | Sequence[str]
) -> None:
    """Resolve a route against the style; raise on the first broken claim."""
    for predicate in route.predicates:
        if predicate.path not in FACT_PATHS:
            raise FormRouteError("route.unknown_fact_path", {"path": predicate.path})
        if predicate.op in ("present", "absent") and predicate.value is not None:
            raise FormRouteError(
                "route.predicate_value_for_presence", {"path": predicate.path}
            )
        if predicate.op not in ("present", "absent") and predicate.value is None:
            raise FormRouteError("route.predicate_needs_value", {"path": predicate.path})
    for rung in route.rungs:
        for path in rung.band_sort:
            if path not in FACT_PATHS:
                raise FormRouteError("route.unknown_fact_path", {"path": path})
    for binding in route.slots:
        if binding.fact not in FACT_PATHS:
            raise FormRouteError("route.unknown_fact_path", {"path": binding.fact})
    for field, token_id in route.grammar.model_dump().items():
        if token_id not in style.tokens.form.root:
            raise FormRouteError(
                "route.unknown_grammar_ref", {"field": field, "id": str(token_id)}
            )
    if route.desk_id not in desk_ids:
        raise FormRouteError("route.unknown_desk", {"desk_id": route.desk_id})
    if route.head_block not in style.blocks:
        raise FormRouteError("route.unknown_head_block", {"head_block": route.head_block})
    previous_max: int | None = None
    for rung in route.rungs:
        if rung.max_entries is not None and rung.max_entries < rung.min_entries:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
        if previous_max is not None and rung.min_entries <= previous_max:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
        previous_max = rung.max_entries
        if previous_max is None and rung is not route.rungs[-1]:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
    for code in sorted(FORM_REASON_CODES):
        if code not in style.reason_text:
            raise FormRouteError("route.unknown_reason_code", {"code": code})


def require_form_reasons(direction: ArtDirection) -> None:
    """Refuse a form whose rule-chosen decisions emitted no typed reason."""
    for form in direction.forms:
        missing = form.missing_reasons()
        if missing:
            params: dict[str, JsonScalar] = {"route_id": form.route_id, "code": missing[0]}
            raise FormRouteError("route.reason_missing", params)
