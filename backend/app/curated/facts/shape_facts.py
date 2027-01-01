"""Reading a plugin's declared shape facts (ADR-0097, decisions 18 and 22).

A plugin states values; this module types them. Every read goes through
`values`, so a drifted payload states an absent fact and never raises. The two
small parsers here are the only place prose becomes a number:

- a quantity the source pairs with a step or ingredient (`200 g flour`);
- a stated total time (`1 hr 30 min`), as seconds, bounded like every length.

A shape is declared only when its defining fact is present. A `ranking` without
an ordinal, a `procedure` with fewer than two steps and a `data` item with no
metric are Story: the editor records the fallback, and facts never carry a
reason.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING

from app.curated.contracts.shapes import (
    MAX_DURATION_S,
    SHAPE_NAMES,
    Ingredient,
    Makes,
    Metric,
    Quantity,
    Score,
    Shape,
    Step,
)

from .values import mapping, positive, text

if TYPE_CHECKING:
    from app.curated.contracts.plugin_facts import ProcedureBlock

#: The closed shape vocabulary (`contracts.shapes.Shape`).
SHAPES: frozenset[str] = frozenset(SHAPE_NAMES)

#: A stated amount at the head of a text: `200 g`, `1,5 l`, `2 tbsp`.
_QUANTITY = re.compile(r"^(\d+(?:[.,]\d+)?)\s*([A-Za-z][A-Za-z.]*)\b")

#: A stated duration part: `1 hr`, `30 min`, `90 s`.
_DURATION_PART = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b"
)
_ISO_DURATION = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$", re.IGNORECASE)


def declared(payload: object) -> Shape | None:
    """The shape a plugin declared, or `None` when it declared none or an unknown one."""
    value = payload.get("shape") if isinstance(payload, Mapping) else None
    return value if isinstance(value, str) and value in SHAPES else None  # type: ignore[return-value]


def ranking(payload: Mapping[str, object]) -> tuple[int | None, int | None, Score | None]:
    """`(ordinal, of, score)`, each only when the source states it."""
    ordinal = positive(payload.get("ordinal"))
    total = positive(payload.get("of"))
    if total is not None and ordinal is not None and total < ordinal:
        total = None
    return ordinal, total, score(payload.get("score"))


def score(value: object) -> Score | None:
    """A stated score with its scale label, or `None`: an unlabelled number is no value."""
    fields = mapping(value)
    stated = fields.get("value")
    label = text(fields.get("label"))
    if isinstance(stated, bool) or not isinstance(stated, (int, float)) or label is None:
        return None
    of = fields.get("of")
    return Score(
        value=stated,
        label=label,
        of=of if isinstance(of, (int, float)) and not isinstance(of, bool) else None,
    )


def metrics(payload: Mapping[str, object]) -> list[Metric]:
    """Every stated metric, in the order the plugin wrote them; a bad one is absent."""
    raw = payload.get("metrics")
    if not isinstance(raw, list):
        return []
    kept: list[Metric] = []
    for entry in raw:
        fields = mapping(entry)
        name = text(fields.get("metric"))
        stated = fields.get("value")
        as_of = _instant(fields.get("as_of"))
        if name is None or as_of is None:
            continue
        unit = text(fields.get("unit"))
        if isinstance(stated, (bool, str)):
            kept.append(Metric(metric=name, value=stated, unit=unit, as_of=as_of))
        elif isinstance(stated, (int, float)):
            if unit is None:
                continue
            kept.append(Metric(metric=name, value=stated, unit=unit, as_of=as_of))
    return kept


def declared_procedure(
    block: ProcedureBlock,
) -> tuple[list[Step], list[Ingredient], list[str], Makes | None, int | None]:
    """Type one declared ProcedureBlock with the same quantity parser as a recipe payload."""
    return (
        [Step(text=prose, quantity=quantity_in(prose)) for prose in block.steps],
        [Ingredient(text=prose, quantity=quantity_in(prose)) for prose in block.ingredients],
        list(block.tools),
        block.makes,
        block.duration_s,
    )


def procedure(
    payload: Mapping[str, object],
) -> tuple[list[Step], list[Ingredient], list[str], Makes | None, int | None]:
    """`(steps, ingredients, tools, yield, duration_s)`, each only from stated values."""
    steps = [
        Step(text=prose, quantity=quantity_in(prose)) for prose in _texts(payload.get("steps"))
    ]
    ingredients = [
        Ingredient(text=prose, quantity=quantity_in(prose))
        for prose in _texts(payload.get("ingredients"))
    ]
    tools = _texts(payload.get("tools"))
    return (
        steps,
        ingredients,
        tools,
        _makes(payload.get("yield")),
        duration_s(payload.get("total_time")),
    )


def quantity_in(value: str) -> Quantity | None:
    """The quantity a text opens with (`200 g`), or `None` when it opens with words."""
    match = _QUANTITY.match(value.strip())
    if match is None:
        return None
    amount = float(match.group(1).replace(",", "."))
    return Quantity(value=int(amount) if amount.is_integer() else amount, unit=match.group(2))


def duration_s(value: object) -> int | None:
    """A stated total time in seconds, or `None` when the source states no readable one."""
    stated = text(value)
    if stated is None:
        return None
    iso = _ISO_DURATION.match(stated.strip())
    if iso is not None and any(iso.groups()):
        hours, minutes, seconds = (float(part) if part else 0.0 for part in iso.groups())
        total = hours * 3600 + minutes * 60 + seconds
    else:
        total = 0.0
        for amount, unit in _DURATION_PART.findall(stated.casefold()):
            number = float(amount.replace(",", "."))
            if unit.startswith(("h", "hour")):
                total += number * 3600
            elif unit.startswith(("m", "minute")):
                total += number * 60
            else:
                total += number
        if total <= 0:
            return None
    whole = round(total)
    return whole if 0 < whole <= MAX_DURATION_S else None


def _makes(value: object) -> Makes | None:
    """`1 loaf` or `{value, unit}` as a `Makes`; anything else states none."""
    if isinstance(value, Mapping):
        amount, unit = positive(value.get("value")), text(value.get("unit"))
        return Makes(value=amount, unit=unit) if amount is not None and unit is not None else None
    stated = text(value)
    if stated is None:
        return None
    match = re.match(r"^(\d+)\s+(.+)$", stated.strip())
    if match is None:
        return None
    amount = int(match.group(1))
    return Makes(value=amount, unit=match.group(2).strip()) if amount > 0 else None


def _texts(value: object) -> list[str]:
    """A list of non-empty strings, in order; anything else is an empty list."""
    if not isinstance(value, list):
        return []
    return [entry.strip() for entry in value if isinstance(entry, str) and entry.strip()]


def _instant(value: object) -> datetime | None:
    """A timezone-aware instant, or `None`: a value with no date is not a Data fact."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None
