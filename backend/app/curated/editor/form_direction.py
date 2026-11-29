"""Build the edition's form records, once, from one route and typed facts.

The editor owns every art decision here. A style token states planes, floors, tones,
vocabularies and art-ground values; it never picks the monumental element or a kicker.
Flow compiles the resulting `FormDirection` to marks on primitives it already draws and
never re-decides (ADR-0088 amendment 15 §1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, cast

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_grammar import (
    FillFallback,
    FillRule,
    FormDirection,
    KickerRule,
    PaletteRule,
    Plane,
    PlaneCross,
    PlaneRule,
    ScaleRule,
)
from app.curated.contracts.form_route import (
    FACT_PATHS,
    FormPredicate,
    FormRoute,
    FormRouteError,
    FormTokenCross,
    FormTokenFallback,
)
from app.curated.contracts.style import Style

#: A token may state a plane's crossing value, never the monumental element or kicker.
#: Those are editor decisions; a token that names one would be a second art authority.
_ELEMENT_DECISIONS = frozenset({"monumental", "kicker", "code"})


def _raw_tokens(style: Style) -> dict[str, dict[str, object]]:
    """The form map as plain data, so the guard sees what the style file stated."""
    return {
        token_id: values.model_dump(by_alias=True)
        for token_id, values in style.tokens.form.root.items()
    }


def reject_element_tokens(tokens: Mapping[str, Mapping[str, object]]) -> None:
    """Refuse a token that tries to choose an element or a kicker (the critic's rule).

    The guard is called before any form is built, so a copied style cannot make the
    token a second decider. A crossing's `element` stays a plane parameter: it states
    which layer a numeral crosses, not which element is monumental.
    """
    for token_id, values in tokens.items():
        for field in _ELEMENT_DECISIONS:
            if field in values:
                raise FormRouteError("art.one_authority", {"id": token_id, "field": field})


def build_forms(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style
) -> tuple[FormDirection, ...]:
    """One record per selected route, from the printed items and their typed entries."""
    reject_element_tokens(_raw_tokens(style))
    printed = list(
        dict.fromkeys(
            [
                *plan.order,
                *(feature.item_id for feature in plan.features),
                *(item_id for pair in plan.pairings for item_id in pair.item_ids),
                *(item_id for group in plan.rundown for item_id in group.item_ids),
                *plan.coming_up,
            ]
        )
    )
    items = [facts[item_id] for item_id in printed if item_id in facts]
    entries = tuple(entry for item in items for entry in item.entries)
    desks = {desk.desk_id for desk in plan.desks}
    forms: list[FormDirection] = []
    for route in style.form_routes:
        if desks and route.desk_id not in desks:
            continue
        if not any(item.shape == route.shape for item in items):
            continue
        if not all(
            _passes(predicate, _resolve(predicate.path, items, entries))
            for predicate in route.predicates
        ):
            continue
        forms.append(_direction(route, items, entries, style))
    return tuple(forms)


def _resolve(
    path: str, items: Sequence[ItemFacts], entries: Sequence[object]
) -> object:
    """Resolve one allowlisted path against typed facts, never against a payload."""
    if path not in FACT_PATHS:
        raise FormRouteError("route.unknown_fact_path", {"path": path})
    if path == "entries":
        return len(entries)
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


def _passes(predicate: FormPredicate, value: object) -> bool:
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


def _rhythm(
    vocabulary: Sequence[str], entries: Sequence[object], bands: int
) -> tuple[str, ...]:
    """Choose adjacent band shapes from each entry's stated art and weight.

    A token names the vocabulary and the band ceiling, never the sequence. The art is
    the picture the entry states and the weight is its stated episode parity, so one
    entry and a thousand entries draw different structures from the same rule.
    """
    chosen: list[str] = []
    for entry in entries[:bands]:
        has_art = getattr(entry, "picture", None) is not None
        episode = getattr(entry, "episode", None)
        weight = 0 if episode is None or episode % 2 == 0 else 1
        value = (0 if has_art else 1) ^ weight
        shape = vocabulary[value % len(vocabulary)]
        if chosen and shape == chosen[-1]:
            shape = vocabulary[(value + 1) % len(vocabulary)]
        chosen.append(shape)
    return tuple(chosen)


def _field(entry: object, name: str) -> object:
    """One named typed-entry field, read through the closed form vocabulary."""
    return getattr(entry, name, None)


def _required(value: object, token_id: str, field: str) -> object:
    """A capability value absent from the style is not a decision the editor may invent."""
    if value is None or value == () or value == "":
        raise FormRouteError("route.unknown_grammar_ref", {"field": field, "id": token_id}
    )
    return value


def _direction(
    route: FormRoute,
    items: Sequence[ItemFacts],
    entries: Sequence[object],
    style: Style,
) -> FormDirection:
    """Compile one route's five token ids and the typed facts into one record."""
    tokens = style.tokens.form.root
    plane_token = tokens[route.grammar.plane]
    fill_token = tokens[route.grammar.fill]
    scale_token = tokens[route.grammar.scale]
    palette_token = tokens[route.grammar.palette_rule]
    kicker_token = tokens[route.grammar.kicker_rule]
    for path in (fill_token.source, fill_token.colour, palette_token.key):
        if path is not None and path not in FACT_PATHS:
            raise FormRouteError("route.unknown_fact_path", {"path": path})

    order = tuple(
        cast(
            Sequence[str],
            _required(plane_token.order, route.grammar.plane, "order"),
        )
    )
    crossing = cast(
        FormTokenCross, _required(plane_token.cross, route.grammar.plane, "cross")
    )
    cross = PlaneCross.model_validate(
        {
            "element": crossing.element,
            "from_plane": crossing.from_plane,
            "to_plane": crossing.to_plane,
        }
    )
    rhythm_vocabulary = tuple(
        cast(
            Sequence[str],
            _required(plane_token.rhythm, route.grammar.plane, "rhythm"),
        )
    )
    max_bands = cast(
        int, _required(plane_token.max_bands, route.grammar.plane, "max_bands")
    )
    bands = min(len(entries), max_bands)
    plane = PlaneRule(
        order=cast(tuple[Plane, ...], order),
        cross=cross,
        art_area_pct=cast(
            float, _required(plane_token.art_area_pct, route.grammar.plane, "art_area_pct")
        ),
        bleed=bool(_required(plane_token.bleed, route.grammar.plane, "bleed")),
        rhythm=_rhythm(rhythm_vocabulary, entries, bands),
    )

    fallback_token = cast(
        FormTokenFallback, _required(fill_token.fallback, route.grammar.fill, "fallback")
    )
    fallback = FillFallback.model_validate(
        {"tone": fallback_token.tone, "edge_px": fallback_token.edge_px}
    )
    fill = FillRule(
        source=str(_required(fill_token.source, route.grammar.fill, "source")),
        colour=fill_token.colour,
        fallback=fallback,
    )

    has_numeral = any(getattr(entry, "episode", None) is not None for entry in entries)
    monumental = "episode.numeral" if has_numeral else "title"
    title = items[0].title if items else ""
    max_chars = scale_token.title_max_chars or 72
    role = "small" if len(title) > max_chars else "display"
    scale = ScaleRule(
        roles=tuple(
            cast(
                Sequence[Literal["display", "small"]],
                _required(scale_token.roles, route.grammar.scale, "roles"),
            )
        ),
        monumental=monumental,
        floor_px=cast(
            dict[str, int],
            _required(scale_token.floor_px, route.grammar.scale, "floor_px"),
        ),
        monumental_role=role,
    )

    palette = PaletteRule(
        key=str(_required(palette_token.key, route.grammar.palette_rule, "key")),
        ground_from="hero",
        accent_from="hero",
        contrast_floor=cast(
            float,
            _required(palette_token.contrast_floor, route.grammar.palette_rule, "contrast_floor"),
        ),
        spread=cast(
            float, _required(palette_token.spread, route.grammar.palette_rule, "spread")
        ),
    )

    predicate = FormPredicate(
        path="entry.episode" if has_numeral else "entries", op="present"
    )
    chosen = _passes(predicate, _resolve(predicate.path, items, entries))
    vocabulary = kicker_token.vocabulary
    limit_code = str(
        _required(kicker_token.limit_code, route.grammar.kicker_rule, "limit_code")
    )
    episode = next(
        (cast(int, _field(entry, "episode")) for entry in entries if _field(entry, "episode")),
        0,
    )
    code = (
        vocabulary[(episode - 1) % len(vocabulary)]
        if chosen and episode and vocabulary
        else limit_code
    )
    kicker = KickerRule(vocabulary=vocabulary, predicate=predicate, code=code)

    has_art = any(getattr(entry, "picture", None) is not None for entry in entries) or any(
        item.picture is not None for item in items
    )
    reasons = [
        _reason(
            "art.form_plane",
            {
                "order": ",".join(plane.order),
                "element": cross.element if cross is not None else "none",
                "art_area_pct": plane.art_area_pct,
                "bleed": plane.bleed,
                "rhythm": ",".join(plane.rhythm),
                "bands": bands,
                "entries": len(entries),
            },
        ),
        _reason(
            "art.form_fill",
            {"source": fill.source, "has_art": "stated" if has_art else "stated no"},
        ),
        _reason(
            "art.form_scale",
            {
                "element": monumental,
                "role": role,
                "chars": len(title),
                "entries": len(entries),
                "why": "long_title" if role == "small" else "fits",
            },
        ),
        _reason(
            "art.form_palette",
            {
                "key": palette.key,
                "contrast_floor": palette.contrast_floor,
                "spread": palette.spread,
            },
        ),
        _reason(
            "art.form_kicker",
            {"code": code, "predicate": predicate.path, "episode": episode},
        ),
    ]
    if not has_art:
        reasons.append(_reason("art.no_art", {"source": fill.source}))
        reasons.append(_reason("art.fill_fallback", {"tone": fallback.tone}))
    return FormDirection(
        route_id=route.route_id,
        form=route.form,
        plane=plane,
        fill=fill,
        scale=scale,
        palette=palette,
        kicker=kicker,
        reasons=tuple(reasons),
    )


def _reason(code: str, params: dict[str, JsonScalar]) -> Reason:
    """One structured decision; the sentence lives in the style."""
    return Reason(kind="art", code=code, params=params)
