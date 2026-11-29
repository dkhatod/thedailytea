"""The one form-route validator and the reason-emission check (design §3.1, §3.5).

Contracts hold records; this module knows the desks and the style's token ids,
so it is the only place that answers whether a route can be honoured. A refusal
is a `FormRouteError` with a code and `JsonScalar` params, never prose.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import ArtDirection
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import (
    FACT_PATHS,
    FORM_REASON_CODES,
    FormPredicate,
    FormRoute,
    FormRouteError,
    RouteSelection,
    RungSpec,
)
from app.curated.contracts.style import Style
from app.curated.facts.franchise import canonical_id


def validate_route(
    route: FormRoute, style: Style, desk_ids: Collection[str]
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


def resolve_fact(
    path: str, items: Sequence[ItemFacts], entries: Sequence[Entry]
) -> object:
    """Resolve one allowlisted path against typed facts, never against a payload."""
    if path not in FACT_PATHS:
        raise FormRouteError("route.unknown_fact_path", {"path": path})
    if path == "entries":
        return list(entries)
    if path == "shape":
        return items[0].shape if items else None
    root, _, field = path.partition(".")
    if root == "entry":
        return [getattr(entry, field, None) for entry in entries]
    if root == "facts":
        return getattr(items[0], field, None) if items else None
    if root == "body":
        return [getattr(block, field, None) for block in items[0].body] if items else []
    return None


def passes_predicate(predicate: FormPredicate, value: object) -> bool:
    """One typed predicate evaluator, shared by route selection and the kicker rule."""
    values = value if isinstance(value, list) else [value]
    if predicate.op == "present":
        return bool(values) and all(one is not None for one in values)
    if predicate.op == "absent":
        return not values or all(one is None for one in values)
    wanted = predicate.value
    if predicate.op == "eq":
        return any(one == wanted for one in values)
    if predicate.op == "in":
        return any(str(wanted) in str(one) for one in values if one is not None)
    if predicate.op in ("gte", "lte"):
        for one in values:
            if (
                isinstance(one, (int, float))
                and isinstance(wanted, (int, float))
                and (one >= wanted if predicate.op == "gte" else one <= wanted)
            ):
                return True
    return False


@dataclass(frozen=True)
class RouteDecision:
    """The one route and rung the editor picked, and what it will emit."""

    route: FormRoute
    rung: int
    selection: RouteSelection


def select_route(
    items: Sequence[ItemFacts],
    entries: Sequence[Entry],
    *,
    style: Style,
    desk_ids: Collection[str],
    desks: Collection[str] | None = None,
) -> RouteDecision | None:
    """Validate the style's routes, then pick the first one whose rules hold.

    The validator runs here, on the production path, before any route is used.
    `desks` is this edition's printed desks; a route for an absent desk cannot
    win, and a shape with no route leaves today's paper unchanged.
    """
    for route in style.form_routes:
        validate_route(route, style, desk_ids)
    occupied = set(desks) if desks is not None else None
    count = len(entries)
    for route in style.form_routes:
        if occupied is not None and route.desk_id not in occupied:
            continue
        if not any(item.shape == route.shape for item in items):
            continue
        if not all(
            passes_predicate(predicate, resolve_fact(predicate.path, items, entries))
            for predicate in route.predicates
        ):
            continue
        for index, rung in enumerate(route.rungs):
            if count < rung.min_entries or (
                rung.max_entries is not None and count > rung.max_entries
            ):
                continue
            return RouteDecision(
                route, index, _selection(route, rung, index, count, entries)
            )
    return None


def fallback_reason(
    items: Sequence[ItemFacts], *, style: Style, routed: bool = False
) -> Reason | None:
    """Name the shape the style routes but this edition could not seat.

    A shape with no route keeps Story silently: it was never offered a form. A routed
    shape whose desk, predicates or rungs all fail is a limit, so the paper states it.
    `routed` is true when a route was found for this shape before the match was tried.
    """
    if not routed or not items:
        return None
    return Reason(
        kind="limit",
        code="route.fallback",
        params={"shape": str(items[0].shape), "routes": len(style.form_routes)},
    )


def shape_has_route(items: Sequence[ItemFacts], style: Style) -> bool:
    """Whether the style offers this day's shape a form at all."""
    return any(item.shape == route.shape for item in items for route in style.form_routes)


def _selection(
    route: FormRoute, rung: RungSpec, index: int, count: int, entries: Sequence[Entry]
) -> RouteSelection:
    """The emitted record: one reason for the route, one for the rung."""
    form = rung.form
    groups: dict[str, list[str]] = {}
    for entry in entries:
        key = canonical_id(entry.series_id, entry.relations) or entry.entry_id
        groups.setdefault(key, []).append(entry.entry_id)
    bands = tuple((key, tuple(ids)) for key, ids in groups.items())
    reasons = (
        Reason(
            kind="editor",
            code="route.selected",
            params={
                "route_id": route.route_id,
                "form": form,
                "route_form": route.form,
                "desk_id": route.desk_id,
                "shape": str(route.shape),
                "head_block": route.head_block,
                "entries": count,
            },
        ),
        Reason(
            kind="editor",
            code="route.rung",
            params={
                "n": count,
                "form": form,
                "rung": index,
                "min": rung.min_entries,
                "band_floor": rung.floor_px.get("band", 0),
                "sort": ",".join(rung.band_sort),
                "franchises": len(bands),
            },
        ),
    )
    return RouteSelection(
        route_id=route.route_id,
        desk_id=route.desk_id,
        shape=route.shape,
        form=form,
        rung=index,
        entries=count,
        min_entries=rung.min_entries,
        max_entries=rung.max_entries,
        head_block=route.head_block,
        slots=route.slots,
        band_sort=rung.band_sort,
        floor_px=rung.floor_px,
        franchise_bands=bands,
        reasons=reasons,
    )
