"""Predict the edition's flatplan and declare its legal turns, before the pour.

This module reads contracts and item facts only. It never imports the critic, composes a
page or decodes an image. The measured contour is written by `critic.sequence`; the numbers
here are a screen, not the gate.
"""

from __future__ import annotations

import colorsys
from collections.abc import Mapping, Sequence
from itertools import pairwise

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.score import (
    AlcoveRule,
    ContourReading,
    EditionScore,
    Loudness,
    ScoreSpec,
    Turn,
    art_capacity,
)
from app.curated.contracts.style import Style

TOLERANCE = 0.0001


def value_weight(picture: Picture | None) -> float | None:
    """A2's visual weight, or an ink share when A2 states one; never a guess.

    The base tree has no PictureFacts row. A duck-typed read keeps the same function when
    the batch tip lands one: the fact's own number is the only number used here.
    """
    facts = getattr(picture, "facts", None)
    capacity = getattr(facts, "capacity", None)
    stated = getattr(capacity, "value_weight", None)
    if isinstance(stated, (int, float)) and 0.0 <= float(stated) <= 1.0:
        return float(stated)
    ink = getattr(picture, "ink", None) or getattr(facts, "ink", None)
    if isinstance(ink, (int, float)) and 0.0 <= float(ink) <= 1.0:
        return float(ink)
    return None


def type_mass(item: ItemFacts, spec: ScoreSpec) -> float:
    """How much type this item carries, at the style's one mass threshold."""
    words = sum(block.words or 0 for block in item.body)
    return min(1.0, max(0.0, words / spec.mass_words))


def _hue(colour: object) -> float | None:
    """A hue from the art director's solved colour, never a palette decision."""
    if not isinstance(colour, str) or len(colour) != 7 or not colour.startswith("#"):
        return None
    try:
        red, green, blue = (int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5))
    except ValueError:
        return None
    return colorsys.rgb_to_hsv(red, green, blue)[0]


def _alcove(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> AlcoveRule:
    """The editor's lead decision, with the art facts it already read."""
    lead = next((feature for feature in plan.features if feature.item_id == plan.lead), None)
    item = facts.get(plan.lead or "")
    eligible = next(
        (
            reason
            for feature in plan.features
            for reason in feature.reasons
            if reason.code == "editor.lead_eligible" and reason.params.get("item") == plan.lead
        ),
        None,
    )
    worth = float(eligible.params.get("worth", lead.weight if lead else 0)) if eligible else 0.0
    capacity = (
        float(eligible.params.get("art_capacity", art_capacity(item.picture if item else None)))
        if eligible
        else art_capacity(item.picture if item else None)
    )
    poster = next((one for one in plan.art.moves if one.code == "poster_cover" and one.on), None)
    treatment = (
        "typographic_monument"
        if item is None or item.picture is None
        else "collide"
        if poster is not None
        else "plate_alone"
    )
    return AlcoveRule(
        item_id=plan.lead or "",
        worth=worth,
        art_capacity=capacity,
        treatment=treatment,
        quiet_share=None,
        reason=eligible
        or Reason(kind="editor", code="editor.lead_eligible", params={"item": plan.lead or ""}),
    )


def _day_hue(plan: EditorialPlan) -> tuple[float | None, Reason]:
    """Read the solved hue; refuse to set one when art refused the day accent."""
    move = next((one for one in plan.art.moves if one.code == "day_accent"), None)
    if move is not None and move.on:
        hue = _hue(move.params.get("colour"))
        if hue is not None:
            return hue, Reason(kind="art", code="art.score_hue", params={"hue": round(hue, 4)})
    why = str(move.params.get("why", "unmeasured")) if move is not None else "unmeasured"
    return None, Reason(kind="art", code="art.score_hue_refused", params={"why": why})


def _reading(
    values: Sequence[float], source: str, *, peak_budget: int
) -> tuple[ContourReading, tuple[int, ...]]:
    """Peaks and repeats at one resolution; an excess peak costs, it does not forbid."""
    peaks = tuple(
        index
        for index in range(1, len(values) - 1)
        if values[index] > values[index - 1] and values[index] > values[index + 1]
    )
    repeats = tuple(
        index
        for index in range(len(values) - 1)
        if abs(values[index] - values[index + 1]) <= TOLERANCE
    )
    flatness = max(values) - min(values) if values else 0.0
    cost = (
        (max(0, len(peaks) - peak_budget) + len(repeats) + int(flatness == 0.0)) / len(values)
        if values
        else 0.0
    )
    reading = ContourReading(
        source=source,  # type: ignore[arg-type]
        loudness=tuple(
            Loudness(source=source, at=at, value=value)  # type: ignore[arg-type]
            for at, value in enumerate(values)
        ),
        peaks=len(peaks),
        repeats=len(repeats),
        flatness=flatness,
        cost=cost,
    )
    return reading, peaks


def predict(plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style) -> EditionScore:
    """One predicted contour, one alcove and the reasons Style may print."""
    spec = style.score
    order = tuple(desk.desk_id for desk in plan.desks)
    if spec is None:
        return EditionScore(
            desk_order=order,
            alcove=_alcove(plan, facts),
            reasons=(
                Reason(kind="layout", code="layout.score_inactive", params={"desks": len(order)}),
            ),
        )
    hue, hue_reason = _day_hue(plan)
    values: list[float] = []
    unmeasured = False
    reasons = [
        Reason(kind="layout", code="layout.score_order", params={"order": ",".join(order)}),
        hue_reason,
    ]
    for desk in plan.desks:
        items = [facts[item_id] for item_id in desk.item_ids if item_id in facts]
        masses = [
            spec.alpha * (value_weight(item.picture) or 0.0)
            + (1 - spec.alpha) * type_mass(item, spec)
            for item in items
        ]
        unmeasured |= any(value_weight(item.picture) is None for item in items)
        values.append(min(1.0, sum(masses) / len(masses)) if masses else 0.0)
    sitting = plan.extent.read + plan.extent.watch + plan.extent.listen
    budget = max(1, min(spec.peak_budget, round(sitting / spec.minutes_per_peak)))
    reading, _ = _reading(values, "predicted", peak_budget=budget)
    reasons.append(
        Reason(
            kind="layout",
            code="layout.score_loudness",
            params={
                "desks": len(values),
                "peaks": reading.peaks,
                "budget": budget,
                "cost": round(reading.cost, 4),
            },
        )
    )
    if unmeasured:
        reasons.append(
            Reason(
                kind="layout",
                code="layout.score_loudness_unmeasured",
                params={"desks": len(values)},
            )
        )
    return EditionScore(
        desk_order=order,
        page_sequence=(),
        alcove=_alcove(plan, facts),
        day_hue=hue,
        predicted=reading,
        reasons=tuple(reasons),
        peak_budget=budget,
        peak_threshold=spec.peak_threshold,
    )


def candidates(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    cap: int,
) -> tuple[EditionScore, ...]:
    """The incumbent, then one legal turn at a time in style order, within the cap."""
    spec = style.score
    if spec is None:
        return (predict(plan, facts, style),)
    incumbent = predict(plan, facts, style)
    found = [incumbent]
    _, peaks = _reading(
        [one.value for one in incumbent.predicted.loudness],
        "predicted",
        peak_budget=incumbent.peak_budget,
    )
    for turn_spec in spec.turns:
        if len(found) >= cap + 1:
            break
        # Adjacency is the one hard contour rule: two peaks that touch are never a paper.
        if turn_spec.delta > 0 and any(b - a <= 1 for a, b in pairwise(peaks)):
            continue
        trial_turn = Turn(
            id=turn_spec.id,
            at_desk=turn_spec.at_desk,
            kind=turn_spec.kind,
            hue_use=turn_spec.hue_use,
            delta=turn_spec.delta,
            options=dict(turn_spec.options),
            reason=Reason(
                kind="layout",
                code="layout.score_turn",
                params={
                    "turn": turn_spec.id,
                    "desk": turn_spec.at_desk,
                    "kind": turn_spec.kind,
                },
            ),
        )
        values = [one.value for one in incumbent.predicted.loudness]
        at = next(
            (index for index, desk in enumerate(plan.desks) if desk.desk_id == turn_spec.at_desk),
            None,
        )
        if at is not None and at < len(values):
            values[at] = min(1.0, max(0.0, values[at] + turn_spec.delta))
        reading, _ = _reading(values, "predicted", peak_budget=incumbent.peak_budget)
        value = incumbent.model_copy(
            update={
                "turns": (trial_turn,),
                "page_sequence": (turn_spec.id,),
                "predicted": reading,
                "reasons": (*incumbent.reasons, trial_turn.reason),
            }
        )
        found.append(value)
    return tuple(found)


def reasons(score: EditionScore) -> tuple[Reason, ...]:
    """Every reason this record states, with scalar params only."""
    return score.reasons
