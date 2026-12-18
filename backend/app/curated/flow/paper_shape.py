"""What a candidate prints: two candidates with one shape compose one paper.

`book._compose_at` reads the plan, the desk templates, the crowns, the resolved cover layout and
the two treatment domains it draws (`recipe`, `immersive_plate`). The arrangement map reaches
`section_types.Built.arrangements` and has no reader; any other treatment domain is unread (study
curated-prune-2026-12-16: 46/50 axis trials print the incumbent paper; levers-2 review measured
`Built.arrangements` unread). Two candidates with one printed shape compose the same paper and tie
the same rank, so `arrange.walked` declines the trial before composing it and still counts it in
the allowance and in `tried`. If the composer starts reading another field, add it here in the
same commit; `test_curated_walk_axis_repro.py` pins the field lists.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .choices import Candidate
from .furniture.covers import covers_for, floor_family, lead_family

#: Candidate fields `book._compose_at` reads; every other field is named in `IGNORED_FIELDS`.
READ_FIELDS = ("plan", "templates", "crowns", "cover", "reasons")
#: Candidate fields the composer does not read.
IGNORED_FIELDS = frozenset({"arrangements", "treatments", "score"})
#: Treatment domains `book._compose_at` reads; any other domain is unread.
READ_TREATMENTS = ("recipe", "immersive_plate")


def declines_trial(
    incumbent: Candidate,
    trial: Candidate,
    style: Style,
    facts: Mapping[str, ItemFacts],
    tried: list[str],
) -> bool:
    """Record the trial name and report whether it would print the incumbent unchanged."""
    tried.append(trial.name())
    return prints_alike(incumbent, trial, style, facts)


def _cover(candidate: Candidate, style: Style, facts: Mapping[str, ItemFacts]) -> str:
    """The cover layout the composer resolves: an absent or unknown name falls to the first."""
    choices = covers_for(candidate.plan, facts, lead_family(style), style)
    if not choices:
        return floor_family(style).name
    return next(
        (one.layout.name for one in choices if one.layout.name == candidate.cover),
        choices[0].layout.name,
    )


def printed_shape(
    candidate: Candidate, style: Style, facts: Mapping[str, ItemFacts]
) -> tuple[Any, ...]:
    """Every candidate input the composer reads, with the cover resolved as it resolves it."""
    return (
        candidate.plan,
        dict(sorted(candidate.templates.items())),
        dict(sorted(candidate.crowns.items())),
        _cover(candidate, style, facts),
        tuple(candidate.treatment(domain) for domain in READ_TREATMENTS),
        candidate.reasons,
    )


def prints_alike(
    incumbent: Candidate, trial: Candidate, style: Style, facts: Mapping[str, ItemFacts]
) -> bool:
    """Whether composing `trial` would print the incumbent paper and tie its rank."""
    return printed_shape(incumbent, style, facts) == printed_shape(trial, style, facts)
