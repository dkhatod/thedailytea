"""Build the edition's form records, once, from one route and typed facts.

The editor owns every art decision here. A style token states planes, floors, tones,
vocabularies and art-ground values; it never picks the monumental element or a kicker.
Flow compiles the resulting `FormDirection` to marks on primitives it already draws and
never re-decides (ADR-0088 amendment 15 §1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Literal, cast

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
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
    FormRouteError,
    FormTokenCross,
    FormTokenFallback,
)
from app.curated.contracts.style import Style

from .batches import dropped_together, group_batches, morning
from .route import RouteDecision, passes_predicate, resolve_fact

#: A token may state a plane's crossing value, never the monumental element or kicker.
#: Those are editor decisions; a token that names one would be a second art authority.
_ELEMENT_DECISIONS = frozenset({"monumental", "kicker", "code"})
#: The style names a role; the editor picks the emitted instance for that role.
ROLE_ELEMENTS = {"numeral": "episode.numeral", "figure": "picture.lead", "title": "title"}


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


def printed_items(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> tuple[list[ItemFacts], tuple[Entry, ...]]:
    """The printed items, and their typed entries in source order."""
    printed = dict.fromkeys(
        [
            *plan.order,
            *(feature.item_id for feature in plan.features),
            *(item_id for pair in plan.pairings for item_id in pair.item_ids),
            *(item_id for group in plan.rundown for item_id in group.item_ids),
        ]
    )
    items = [facts[item_id] for item_id in printed if item_id in facts]

    def stated_at(entry: Entry) -> datetime | None:
        return entry.batch.aired_to if entry.batch and entry.batch.aired_to else entry.airs_at

    cut = morning(plan.date)
    stated = tuple(
        entry
        for item in items
        for entry in item.entries
        if (aired := stated_at(entry)) is None or aired <= cut
    )
    # Coming-up rows are More, not a release band; only aired episodes become batch
    # entries (amendment 25). The band groups what aired since the last edition, so it
    # states no release window: an episode the paper prints passed the morning cut.
    return items, (*stated, *group_batches(items, day=plan.date, window_days=None))


def build_forms(
    decisions: Sequence[RouteDecision],
    items: Sequence[ItemFacts],
    entries: Sequence[Entry],
    style: Style,
) -> tuple[FormDirection, ...]:
    """One editor-owned record per desk's selected route, the incumbent's first.

    A paper of several departments prints each desk in its own form (D21, 1 December 2026),
    so the selector's one route per desk is one record per desk. The order is the caller's:
    the incumbent leads, and a day with one route keeps exactly its one record.
    """
    reject_element_tokens(_raw_tokens(style))
    return tuple(_direction(decision, items, entries, style) for decision in decisions)


def _rhythm(vocabulary: Sequence[str], entries: Sequence[object], bands: int) -> tuple[str, ...]:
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
        raise FormRouteError("route.unknown_grammar_ref", {"field": field, "id": token_id})
    return value


def _cross(role: str, entries: Sequence[Entry]) -> tuple[str, str]:
    """Select the emitted instance for the role the style allowed to cross."""
    element = ROLE_ELEMENTS.get(role)
    if element is None:
        raise FormRouteError("route.unknown_grammar_ref", {"field": "cross.element", "id": role})
    if element == "episode.numeral":
        stated = [entry for entry in entries if entry.episode is not None]
        if stated:
            chosen = max(stated, key=lambda entry: (entry.episode or 0, entry.entry_id))
            return element, chosen.entry_id
        return "title", "none"
    if element == "picture.lead":
        pictured = [entry for entry in entries if entry.picture is not None]
        if pictured:
            return element, pictured[0].entry_id
        return "title", "none"
    return element, "none"


def _direction(
    decision: RouteDecision,
    items: Sequence[ItemFacts],
    entries: Sequence[Entry],
    style: Style,
) -> FormDirection:
    """Compile one route's five token ids and the typed facts into one record."""
    route = decision.route
    tokens = style.tokens.form.root
    plane_token = tokens[route.grammar.plane]
    fill_token = tokens[route.grammar.fill]
    scale_token = tokens[route.grammar.scale]
    palette_token = tokens[route.grammar.palette_rule]
    kicker_token = tokens[route.grammar.kicker_rule]
    for path in (
        fill_token.source,
        fill_token.colour,
        palette_token.key,
        palette_token.night_from,
    ):
        if path is not None and path not in FACT_PATHS:
            raise FormRouteError("route.unknown_fact_path", {"path": path})

    order = tuple(
        cast(
            Sequence[str],
            _required(plane_token.order, route.grammar.plane, "order"),
        )
    )
    crossing = cast(FormTokenCross, _required(plane_token.cross, route.grammar.plane, "cross"))
    element, instance = _cross(crossing.element, entries)
    cross = PlaneCross.model_validate(
        {
            "element": element,
            "role": crossing.element,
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
    max_bands = cast(int, _required(plane_token.max_bands, route.grammar.plane, "max_bands"))
    bands = min(len(entries), max_bands)
    plane = PlaneRule(
        order=cast(tuple[Plane, ...], order),
        cross=cross,
        art_area_pct=cast(
            float, _required(plane_token.art_area_pct, route.grammar.plane, "art_area_pct")
        ),
        bleed=bool(_required(plane_token.bleed, route.grammar.plane, "bleed")),
        rhythm=_rhythm(rhythm_vocabulary, entries, bands),
        source=plane_token.source,
        fit=plane_token.fit,
        treatment=plane_token.treatment,
        floor_px={key: int(value) for key, value in plane_token.floor_px.items()},
    )

    fallback_token = cast(
        FormTokenFallback, _required(fill_token.fallback, route.grammar.fill, "fallback")
    )
    fallback = FillFallback.model_validate(
        {
            "tone": fallback_token.tone,
            "edge_px": fallback_token.edge_px,
            "ink": fallback_token.ink,
            "display_floor": fallback_token.display_floor,
        }
    )
    fill = FillRule(
        source=str(_required(fill_token.source, route.grammar.fill, "source")),
        colour=fill_token.colour,
        fallback=fallback,
        treatment=fill_token.treatment,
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
        spread=cast(float, _required(palette_token.spread, route.grammar.palette_rule, "spread")),
        night_from=palette_token.night_from,
        feather_px=palette_token.feather_px or 64,
        scrim_px=palette_token.scrim_px or 260,
        scrim_side=palette_token.scrim_side or "left",
    )

    # A route may state its kicker predicate and code. The editor still evaluates the
    # predicate; a style token only names the reader word (`labels`). A route that
    # states none keeps the Anime episode rule, so the frozen look is unchanged.
    predicate = route.kicker_predicate or FormPredicate(
        path="entry.episode" if has_numeral else "entries", op="present"
    )
    chosen = passes_predicate(predicate, resolve_fact(predicate.path, items, entries))
    vocabulary = kicker_token.vocabulary
    limit_code = str(_required(kicker_token.limit_code, route.grammar.kicker_rule, "limit_code"))
    batch = next((entry.batch for entry in entries if getattr(entry, "batch", None)), None)
    episode = (
        batch.last
        if batch is not None
        else next(
            (cast(int, _field(entry, "episode")) for entry in entries if _field(entry, "episode")),
            0,
        )
    )
    window = (
        batch.aired_to - batch.aired_from
        if batch is not None and batch.aired_from is not None and batch.aired_to is not None
        else None
    )
    if route.kicker_code is not None:
        code = route.kicker_code if chosen else limit_code
    else:
        # A dropped-together batch earns the bright window; the style states both
        # thresholds. The vocabulary's rotation names the smaller returns.
        code = (
            "binge_drop"
            if chosen
            and batch is not None
            and "binge_drop" in vocabulary
            and dropped_together(batch.count, window, rules=style.release_batches)
            else vocabulary[(episode - 1) % len(vocabulary)]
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
                "role": crossing.element,
                "entry_id": instance,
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
                "night_from": palette.night_from or "none",
                "feather_px": palette.feather_px,
                "scrim_px": palette.scrim_px,
            },
        ),
        _reason(
            "art.form_kicker",
            {
                "code": code,
                "predicate": predicate.path,
                "episode": episode,
                "value": _scalar(predicate.value),
            },
        ),
    ]
    if not has_art:
        reasons.append(_reason("art.no_art", {"source": fill.source}))
        reasons.append(_reason("art.fill_fallback", {"tone": fallback.tone}))
    return FormDirection(
        route_id=route.route_id,
        form=decision.selection.form,
        plane=plane,
        fill=fill,
        scale=scale,
        palette=palette,
        kicker=kicker,
        reasons=tuple(reasons),
    )


def _scalar(value: object) -> str:
    """A reason param is a scalar; absence is named, never left as `None`."""
    return "none" if value is None else str(value)


def _reason(code: str, params: dict[str, JsonScalar]) -> Reason:
    """One structured decision; the sentence lives in the style."""
    return Reason(kind="art", code=code, params=params)
