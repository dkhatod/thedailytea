"""Nothing is lost, nothing is printed twice: over every fixture and real day, both frames.

The editorial plan names every item the edition holds; the critic's `once` reads the page plan
and says which one is missing, printed twice or foreign. A lost item is the one thing the
engine must never do (the owner, 17 November), so this is the guard over the whole corpus.

One test node per day and frame, so a failure names its day and a `-k` run pays for one
day's compose only. The day's plan and pool are built once at collection and handed to both
frame nodes unchanged (`compose` mutates neither): the captured days come through the
station's disk-cached `real_day_plans`, whose legacy entries are the same plans and pools
`_real_days` edits from scratch. The composed station bundles are deliberately not read
here: `bundle_of` shares the print frame's cut ends into later frames and adds the rhythm
judge and the station goodbye, a different compose than the direct one asserted below.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import compose
from app.curated.probes.review import CORPUS, real_day_plans
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

pytestmark = [pytest.mark.slow, pytest.mark.heavy]

STYLE = load_style()


def _days() -> list[tuple[str, EditorialPlan, dict[str, ItemFacts]]]:
    plans = {plan.edition_id: plan for plan in load_editions()}
    facts = load_facts()
    days = [(key, plans[edition], facts) for key, edition in EDITIONS.items()]
    if CORPUS.is_dir():
        # `real_day_plans` also carries each day's desk papers (`-desks`) and re-fetched
        # (`-refetched-desks`) papers; the legacy papers are excluded by neither signal
        # alone: a day drops out only when its name carries a desks tag *and* its plan
        # states desks, so a captured day that merely ends in `-desks` is never lost.
        days += [
            (name, plan, {item.item_id: item for item in pool})
            for name, plan, pool in real_day_plans()
            if not name.endswith("-desks") or not plan.desks
        ]
    return days


def _day_ids(days: list[tuple[str, EditorialPlan, dict[str, ItemFacts]]]) -> list[str]:
    """One node id per day: captured days can share a name, so repeats take a suffix."""
    seen: dict[str, int] = {}
    ids: list[str] = []
    for name, _plan, _facts in days:
        count = seen.get(name, 0) + 1
        seen[name] = count
        ids.append(name if count == 1 else f"{name}-{count}")
    return ids


#: Built once, at collection: both frame nodes of a day read this same plan and pool.
_DAYS = _days()


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
@pytest.mark.parametrize(("name", "plan", "facts"), _DAYS, ids=_day_ids(_DAYS))
def test_every_item_of_the_editorial_plan_prints_exactly_once(
    name: str,
    plan: EditorialPlan,
    facts: dict[str, ItemFacts],
    frame_id: str,
) -> None:
    composed = compose(style=STYLE, plan=plan, facts=facts, frame_id=frame_id)
    rows = once(Context.of(composed, plan, facts, STYLE))
    assert not rows, [f"{name}/{frame_id}: {row.code} {row.params}" for row in rows]
