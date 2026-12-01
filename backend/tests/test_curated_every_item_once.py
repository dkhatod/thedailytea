"""Nothing is lost, nothing is printed twice: over every fixture and real day, both frames.

The editorial plan names every item the edition holds; the critic's `once` reads the page plan
and says which one is missing, printed twice or foreign. A lost item is the one thing the
engine must never do (the owner, 17 November), so this is the guard over the whole corpus.

Slow, measured 30 November: this module composes captured days from scratch rather than
reading the station cache, and one warm run costs 110 s (single process, warm corpus).
It runs under `make verify-full` until its fixtures read `real_cache.build_real_bundles`.

"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.membership import once
from app.curated.dev.review import CORPUS, _real_days
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

pytestmark = pytest.mark.slow

STYLE = load_style()


def _days() -> list[tuple[str, EditorialPlan, dict[str, ItemFacts]]]:
    plans = {plan.edition_id: plan for plan in load_editions()}
    facts = load_facts()
    days = [(key, plans[edition], facts) for key, edition in EDITIONS.items()]
    if CORPUS.is_dir():
        days += [(name, plan, {i.item_id: i for i in pool}) for name, plan, pool in _real_days()]
    return days


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_every_item_of_the_editorial_plan_prints_exactly_once(frame_id: str) -> None:
    failures: list[str] = []
    for name, plan, facts in _days():
        composed = compose(style=STYLE, plan=plan, facts=facts, frame_id=frame_id)
        for row in once(Context.of(composed, plan, facts, STYLE)):
            failures.append(f"{name}/{frame_id}: {row.code} {row.params}")
    assert not failures, failures
