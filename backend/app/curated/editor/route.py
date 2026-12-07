"""The one form-route validator and the reason-emission check (design §3.1, §3.5).

Contracts hold records; this module knows the desks and the style's token ids,
so it is the only place that answers whether a route can be honoured. A refusal
is a `FormRouteError` with a code and `JsonScalar` params, never prose.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import ArtDirection
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import (
    FACT_PATHS,
    FORM_REASON_CODES,
    FormRoute,
    FormRouteError,
    RouteSelection,
    RungSpec,
    passes_predicate,
    resolve_fact,
)
from app.curated.contracts.style import Style
from app.curated.facts.franchise import canonical_id


def validate_route(route: FormRoute, style: Style, desk_ids: Collection[str]) -> None:
    """Resolve a route against the style; raise on the first broken claim."""
    for predicate in route.predicates:
        if predicate.path not in FACT_PATHS:
            raise FormRouteError("route.unknown_fact_path", {"path": predicate.path})
        if predicate.op in ("present", "absent") and predicate.value is not None:
            raise FormRouteError("route.predicate_value_for_presence", {"path": predicate.path})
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
            raise FormRouteError("route.unknown_grammar_ref", {"field": field, "id": str(token_id)})
    if route.desk_id not in desk_ids:
        raise FormRouteError("route.unknown_desk", {"desk_id": route.desk_id})
    if route.head_block not in style.blocks:
        raise FormRouteError("route.unknown_head_block", {"head_block": route.head_block})
    words = (
        ("folio", route.folio_label),
        ("credit", route.credit_label),
        ("desk", route.desk_label),
    )
    for field, label in words:
        if label is not None and label not in style.labels:
            raise FormRouteError("route.unknown_word", {"field": field, "label": label})
    if route.count_from == "facts" and route.drawer is None and route.page_slot != "closing":
        raise FormRouteError("route.recipe_needs_facts", {"drawer": route.route_id})
    if route.drawer is not None:
        recipe = style.form_recipes.get(route.drawer)
        if recipe is None:
            raise FormRouteError("route.unknown_recipe", {"drawer": route.drawer})
        if recipe.recipe_id != route.drawer:
            raise FormRouteError("route.unknown_recipe", {"drawer": route.drawer})
        if route.page_owner != recipe.owner:
            raise FormRouteError("route.recipe_owner_mismatch", {"drawer": route.drawer})
        # A body recipe counts printed article facts. A named composition counts
        # whatever its route counts: an Anime band counts its entries.
        if recipe.composition is None and route.count_from != "facts":
            raise FormRouteError("route.recipe_needs_facts", {"drawer": route.drawer})
    if route.kicker_predicate is not None and route.kicker_predicate.path not in FACT_PATHS:
        raise FormRouteError("route.unknown_fact_path", {"path": route.kicker_predicate.path})
    if route.kicker_code is not None:
        token = style.tokens.form.root.get(route.grammar.kicker_rule)
        if token is None or route.kicker_code not in token.vocabulary:
            raise FormRouteError("route.unknown_kicker_code", {"code": route.kicker_code})
        if route.kicker_code not in token.labels:
            raise FormRouteError("route.unknown_kicker_code", {"code": route.kicker_code})
    previous_max: int | None = None
    for rung in route.rungs:
        if rung.max_entries is not None and rung.max_entries < rung.min_entries:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
        if previous_max is not None and rung.min_entries <= previous_max:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
        previous_max = rung.max_entries
        if previous_max is None and rung is not route.rungs[-1]:
            raise FormRouteError("route.bad_rung_order", {"route_id": route.route_id})
    # A new transparency code is declared by style data; no engine constant is needed.
    for code in sorted(set(FORM_REASON_CODES) | set(style.reason_text)):
        if code not in style.reason_text:
            raise FormRouteError("route.unknown_reason_code", {"code": code})


def require_form_reasons(direction: ArtDirection) -> None:
    """Refuse a form whose rule-chosen decisions emitted no typed reason."""
    for form in direction.forms:
        missing = form.missing_reasons()
        if missing:
            params: dict[str, JsonScalar] = {"route_id": form.route_id, "code": missing[0]}
            raise FormRouteError("route.reason_missing", params)


@dataclass(frozen=True)
class RouteDecision:
    """The one route and rung the editor picked, and what it will emit."""

    route: FormRoute
    rung: int
    selection: RouteSelection


def select_routes(
    items: Sequence[ItemFacts],
    entries: Sequence[Entry],
    *,
    style: Style,
    desk_ids: Collection[str],
    desks: Collection[str] | None = None,
) -> tuple[RouteDecision, ...]:
    """Validate the style's routes, then emit every route whose rules hold.

    The validator runs here, on the production path, before any route is used.
    `desks` is this edition's printed desks; a route for an absent desk cannot win.
    Rung bands are exclusive, so a route contributes one decision: its first
    matching rung. The style's own order is preserved, so a single-route day emits
    exactly the paper it printed before (design §3.2).
    """
    for route in style.form_routes:
        validate_route(route, style, desk_ids)
    occupied = set(desks) if desks is not None else None
    found: list[RouteDecision] = []
    for route in style.form_routes:
        count = _count(route, items, entries)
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
            found.append(
                RouteDecision(route, index, _selection(route, rung, index, count, entries))
            )
            break
    return tuple(found)


def _route_reason(route: FormRoute, code: str, **params: JsonScalar) -> Reason:
    """One structured route reason; the route id is always in scope."""
    return Reason(kind="editor", code=code, params={"route_id": route.route_id, **params})


def seed_decisions(
    decisions: Sequence[RouteDecision], *, printed_by_desk: Mapping[str, int]
) -> tuple[RouteDecision, ...]:
    """One seed per desk: the first matching route the style offers that desk.

    A desk has one shape's worth of material, so two routes on one desk are two answers to
    the same question and the style's order decides which is the incumbent there. Two
    desks are two departments, and each keeps its own seed (D17 (4), 1 December 2026).
    """
    by_desk: dict[str, RouteDecision] = {}
    for decision in decisions:
        by_desk.setdefault(decision.route.desk_id, decision)
    return tuple(
        decision
        for decision in by_desk.values()
        if printed_by_desk.get(decision.route.desk_id, 0) > 0
    )


def seed_decision(
    decisions: Sequence[RouteDecision],
    *,
    style: Style,
    lead_desk: str | None,
    printed_by_desk: Mapping[str, int],
    departments: int,
) -> RouteDecision | None:
    """The edition's incumbent form: a seed of a desk that can draw this paper.

    Not `decisions[0]`. Two facts decide it, and neither names a section:

    - A route whose recipe names a whole composition draws its own department as the whole
      paper (`flow/form_compose.py`), so an edition of several departments can only be
      owned by a route that contributes pages. On 1 December 2026 `anime.grid` came first
      in the style and took the edition's form from `news.front`; the anime form then drew
      a fifteen-page day on one page and the A4 frame refused (D17 (4)).
    - Among the routes that remain, the desk that holds the lead owns the paper, and a day
      with no route on its lead's desk keeps the style's order (the desk that prints most).
    """
    per_desk = seed_decisions(decisions, printed_by_desk=printed_by_desk)
    if not per_desk:
        return None
    if departments > 1:
        contributing = tuple(
            decision for decision in per_desk if whole_paper(decision, style) is not True
        )
        per_desk = contributing or per_desk
    leading = next((decision for decision in per_desk if decision.route.desk_id == lead_desk), None)
    if leading is not None:
        return leading
    return max(per_desk, key=lambda decision: printed_by_desk.get(decision.route.desk_id, 0))


def whole_paper(decision: RouteDecision, style: Style) -> bool | None:
    """Whether this route's recipe draws its department as the whole paper, or None.

    `None` is a route with no recipe drawer: it owns no pages and composes nothing, so it
    cannot be refused for the shape of its drawing either.
    """
    drawer = decision.route.drawer
    if drawer is None:
        return None
    recipe = style.form_recipes.get(drawer)
    if recipe is None:
        return None
    return recipe.composition is not None


def _count(route: FormRoute, items: Sequence[ItemFacts], entries: Sequence[Entry]) -> int:
    """The band count from the authority the route names, never from both."""
    if route.count_from == "entries":
        return len(entries)
    if route.count_from == "franchises":
        return len(
            {canonical_id(entry.series_id, entry.relations) or entry.entry_id for entry in entries}
        )
    return sum(1 for item in items if item.shape == route.shape)


def fallback_reason(
    items: Sequence[ItemFacts],
    *,
    style: Style,
    routed: bool = False,
    held_by: str | None = None,
) -> Reason | None:
    """Name the shape the style routes but this edition could not seat.

    A shape with no route keeps Story silently: it was never offered a form. A routed
    shape whose desk, predicates or rungs all fail is a limit, so the paper states it.
    `routed` is true when a route was found for this shape before the match was tried.

    `held_by` is the desk that holds material of this shape, when another desk has it and the
    route's own does not. A route names a desk; the desk partition may give that desk's
    material to a more specific claim (`anime` over `watching` for an anilist series, 7 Dec
    2026), and then the day lost its form with nothing on the plan saying where it went. The
    limit now states the desk, so the fix is the style row it belongs to.
    """
    if not routed or not items:
        return None
    params: dict[str, JsonScalar] = {
        "shape": str(items[0].shape),
        "routes": len(style.form_routes),
    }
    if held_by is not None:
        params["held_by"] = held_by
    return Reason(kind="limit", code="route.fallback", params=params)


def held_by(
    shape: str, items: Sequence[ItemFacts], held: Mapping[str, Sequence[str]] | None
) -> str | None:
    """The desk that holds material of this shape, in the plan's own desk order.

    The plan's desk records are the partition's one statement (`editor.desk_plan` builds
    them), so a route asks who holds its shape and never restates who should.
    """
    if held is None:
        return None
    drawn = {item.item_id for item in items if item.shape == shape}
    return next(
        (
            desk_id
            for desk_id, item_ids in held.items()
            if any(item_id in drawn for item_id in item_ids)
        ),
        None,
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
    # A style that states no preference and no extra slot adds no reason: the
    # shipped day keeps its two-decision record byte for byte.
    extra: list[Reason] = []
    if route.preference or route.page_slot != "body":
        extra.append(
            _route_reason(
                route,
                "route.candidate",
                desk_id=route.desk_id,
                shape=str(route.shape),
                preference=route.preference,
            )
        )
    if route.preference:
        extra.append(_route_reason(route, "route.preference", preference=route.preference))
    if route.page_slot == "closing":
        extra.append(_route_reason(route, "route.closing", slot=route.page_slot))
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
                "count_from": route.count_from,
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
                "count_from": route.count_from,
                "franchises": len(bands),
            },
        ),
        *extra,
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
        plane_token=route.grammar.plane,
        slots=route.slots,
        band_sort=rung.band_sort,
        floor_px=rung.floor_px,
        count_from=route.count_from,
        composition=rung.composition,
        followers=rung.followers,
        drawer=route.drawer,
        cut_role=route.cut_role,
        page_owner=route.page_owner,
        page_slot=route.page_slot,
        folio_label=route.folio_label,
        credit_label=route.credit_label,
        desk_label=route.desk_label,
        preference=route.preference,
        franchise_bands=bands,
        reasons=reasons,
    )
