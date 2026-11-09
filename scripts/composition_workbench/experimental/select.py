"""Choose a device for each page.

Constraints come first: a page must place the next unit of material, must fit
its own regions, must not strand a subheading, and must not end far short of the
foot while material remains. Preferences choose among the pages that pass.

Greedy choice per page leaves runts. A story with one block still to print
becomes a page of one short column, which is the empty sheet the owner objected
to. So the section is planned as a whole: the planner tries a few device bans,
keeps the plan with the least unused space, and reports every choice.
"""

from __future__ import annotations

from typing import Any

from ..cleaning import CleanPolicy
from ..experiments.shapes import _split
from ..model import Item, Scenario
from . import designers, kinds, look, rules, search
from .devices import DEVICE_LABELS, Pending
from .measure import Measure
from .plan import EditionPlan, Region

# The rules live in `rules`; these aliases keep the planner's public names stable.
Weights = rules.Weights
Refused = rules.Refused


def _queues(section: Any, scenario: Scenario, m: Measure) -> tuple[list[Pending], list[Item]]:
    lead, briefs, stories = _split(section, scenario)
    pending = [
        Pending(item.id, 0, "lead" if item in lead else "story") for item in [*lead, *stories]
    ]
    # A brief the reader cannot print whole is promoted to a story, never clipped.
    # Six columns is the widest a brief box gets, so a brief that fails there is
    # tested at four: a narrow foot column can strand one that looked fine at six,
    # and a stranded brief is what leaves a page ending thirty rows short while
    # material it cannot print waits behind it.
    promotable = [item for item in briefs if not m.brief_complete(item, 6)]
    for item in briefs:
        if item not in promotable and not m.brief_complete(item, 4):
            promotable.append(item)
    for item in briefs:
        if item not in promotable and not kinds.of(item).brief_able:
            promotable.append(item)
    pending.extend(Pending(item.id, 0, "story") for item in promotable)
    kept = [item for item in briefs if item not in promotable]
    return pending, kept


def compose(
    scenario: Scenario,
    *,
    name: str = "planned",
    label: str = "",
    weights: rules.Weights | None = None,
    chosen_look: look.Look | None = None,
    designer: designers.Designer | None = None,
    calibration: dict[str, int] | None = None,
    cleaning: CleanPolicy | None = None,
) -> EditionPlan:
    """Compose the edition: one search over the material of the whole paper.

    The artist's look supplies what a page may print and what it is worth; the
    designer supplies the page cost and whether a department may start on a sheet
    another department ended short of. Nothing here decides either.
    """
    active = chosen_look or look.DEFAULT
    stance = designer or designers.of("daily")
    base = rules.Weights(
        **{
            key: value
            for key, value in active.weights.items()
            if key in rules.Weights.__dataclass_fields__
        }
    )
    chosen_weights = stance.weights_for(weights or base)
    policy = stance.policy
    if policy.page is not None:
        chosen_weights = rules.Weights(
            **{**{f: getattr(chosen_weights, f) for f in rules.FIELDS}, "page": policy.page}
        )
    m = Measure(scenario, chosen_look=active, calibration=calibration, cleaning=cleaning)
    scenario = m.scenario
    sections = [(section.title, *_queues(section, scenario, m)) for section in scenario.sections]
    queue = search.Queue.of(scenario, sections)
    plans = search.plan_edition(
        m,
        queue,
        weights=chosen_weights,
        policy=policy,
        beam=policy.beam,
    )
    if not plans:
        raise rules.Refused("No device can print this material safely.", 1)
    return _edition(scenario, m, name, label, plans[0])


def _edition(
    scenario: Scenario,
    m: Measure,
    name: str,
    label: str,
    plan: search.Plan,
) -> EditionPlan:
    """Turn a planned sequence into the edition record the drawing reads."""
    pages = plan.pages
    decisions: list[str] = []
    for route in plan.routes:
        if route.labels:
            decisions.append(
                f"Page {route.page.number}: {route.labels[0].section} opens at row "
                f"{route.labels[0].row} under the department label, on the sheet "
                f"{route.page.section} ended short of."
            )
        decisions.append(
            f"Page {route.page.number}: {route.device} — {DEVICE_LABELS[route.device]}; "
            f"{route.used}/{route.capacity} rows, {route.items} items, {route.briefs} briefs."
        )
    return EditionPlan(
        name=name,
        label=label or "Planned edition",
        caveat=(
            "A page plan measured by the production measurer and drawn by the "
            "experimental drawing. Device scores are structural preferences, not "
            "measured attention or artistic quality. It is not the production "
            "reader and not a stored edition."
        ),
        tokens=m.tokens(),
        pages=pages,
        decisions=tuple(decisions),
        notes=(f"{len(pages)} pages, {len(scenario.all_item_ids())} source items.",),
        meta={
            "cleaning": m.cleaning.as_dict(),
            "fallbacks": list(plan.fallbacks),
            "choices": [
                {
                    "page": route.page.number,
                    "device": route.device,
                    "used": route.used,
                    "capacity": route.capacity,
                    "items": route.items,
                    "briefs": route.briefs,
                    "labels": [label.section for label in route.labels],
                }
                for route in plan.routes
            ],
        },
    )


def _depth(region: Region) -> int:
    """Reading order inside a page: top to bottom, then left to right."""
    return region.row * 100 + region.col


__all__ = ["Refused", "Weights", "compose"]
