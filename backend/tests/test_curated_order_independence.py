"""One edition's plan does not depend on which editions composed before it.

The guard is the plan bytes a reader would get, not a page count: pages, primitives,
numbers, reasons and frame plans all live in the stored documents. Only committed
fixtures are used, so the test runs without the private corpus.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans, stored_plans
from tests.curated_fixture import load_editions, load_facts


def _plan_digest(style: Style, edition: EditorialPlan, facts: Mapping[str, ItemFacts]) -> str:
    plans = compose_plans(style=style, editorial=edition, facts=facts)
    return hashlib.sha256(json.dumps(stored_plans(plans), sort_keys=True).encode()).hexdigest()


def test_two_editions_compose_to_the_same_plan_in_either_order() -> None:
    """Composing B between two cuts of A must not change A, and neither must the order."""
    style = load_style()
    morning, weekend = load_editions()[:2]
    facts = load_facts()

    morning_alone = _plan_digest(style, morning, facts)
    _plan_digest(style, weekend, facts)
    morning_after = _plan_digest(style, morning, facts)

    weekend_alone = _plan_digest(style, weekend, facts)
    _plan_digest(style, morning, facts)
    weekend_after = _plan_digest(style, weekend, facts)

    assert morning_after == morning_alone, "an earlier edition changed this edition's plan"
    assert weekend_after == weekend_alone, "an earlier edition changed this edition's plan"
    assert morning_after == _plan_digest(style, morning, facts), "the order of the pair matters"
