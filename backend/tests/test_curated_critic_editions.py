"""The critic on the plan the engine really composes, so a green suite is not a toy.

Step 2 asks the critic to run on the step-1 lead plan and on whatever `flow.book.compose`
returns, and to post the counts. A run that raises is the failure this test catches; the
counts themselves are the report, not an assertion, because the pour under them is still a
stub and a number written down here would only record today's stub.
"""

from __future__ import annotations

import pytest

from app.curated.critic import RULES, check
from app.curated.flow import compose_lead
from app.curated.flow.book import compose, cuts_for
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.test_curated_critic_fixture import STYLE


def test_the_step_one_lead_plan_is_judged() -> None:
    """The lead alone is a plan, and the critic reads it without the rest of the edition."""
    edition = next(e for e in load_editions() if e.edition_id == "days-reading")
    facts = load_facts()
    lead = compose_lead(style=STYLE, plan=edition, facts=facts, cuts=cuts_for(STYLE), frame_id="a4")
    rows = check(lead, edition, facts, STYLE)
    assert rows, "the stub pour has an empty cover page: the critic must say so"
    assert {row.code.split(".")[0] for row in rows} <= set(RULES)
    assert {row.page for row in rows if row.page} <= {page.n for page in lead.pages}


@pytest.mark.parametrize("key", sorted(EDITIONS))
def test_every_fixture_edition_is_judged(key: str) -> None:
    """`compose` for each of the seven editions, and every finding is a real one."""
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[key])
    facts = load_facts()
    plan = compose(style=STYLE, plan=edition, facts=facts, frame_id="a4")
    rows = check(plan, edition, facts, STYLE)
    assert {row.code.split(".")[0] for row in rows} <= set(RULES)
    assert {row.page for row in rows if row.page} <= {page.n for page in plan.pages}
