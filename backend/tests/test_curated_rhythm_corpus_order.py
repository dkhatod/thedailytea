"""The open corpus composes to the same plan in either order, in one process.

The page plan is the reader's artifact: pages, primitives, numbers and reasons all live in
its stored form. A page count alone would miss a picture that moved between two pages with
the same total (round 11's picture-share alternation). Only edition ids and digests leave
this test; the private corpus's words never enter a tracked file.
"""

from __future__ import annotations

import hashlib
import json

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.critic.rhythm import score
from app.curated.critic.variety import signature
from app.curated.flow import compose, cuts_for
from app.curated.probes.review import CORPUS, _real_days
from app.curated.styles import load_style
from tests.curated_fixture.order_keys import day_rows

#: A full corpus pass in each order; keep this in verify-full (`-m slow`), not verify-fast.
pytestmark = pytest.mark.slow


def _digest(plan: PagePlan) -> str:
    """The whole page plan as one stable digest."""
    stored = plan.model_dump(mode="json")
    return hashlib.sha256(json.dumps(stored, sort_keys=True, default=str).encode()).hexdigest()


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_captured_days_compose_to_the_same_plan_in_either_order() -> None:
    """A day's plan must not depend on which day composed before it.

    The corpus loads twice — once per pass — with the day order reversed. Both passes share
    one process and one style, the shape that used to let a caller's nested edit reach a later
    edition. The oracle is each day's plan digest, not the editor's plan or the bundle cache.
    """
    style = load_style()
    cuts = cuts_for(style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    days = day_rows(sorted(CORPUS.glob("*.json")), _real_days())

    readings: dict[str, dict[str, tuple[str, int, float]]] = {}
    for label, order in (("forward", days), ("reverse", list(reversed(days)))):
        readings[label] = {}
        for key, _name, plan, pool in order:
            facts = {item.item_id: item for item in pool}
            composed = compose(
                style=style,
                plan=plan,
                facts=facts,
                cuts=cuts,
                frame_id=frame.frame_id,
                judge=score,
            )
            shape = signature(composed)
            readings[label][key] = (
                _digest(composed),
                shape.page_count,
                shape.picture_share,
            )

    assert set(readings["forward"]) == {key for key, *_ in days}
    assert readings["forward"] == readings["reverse"], (
        "a day's pages changed with the order in which the corpus composed"
    )
