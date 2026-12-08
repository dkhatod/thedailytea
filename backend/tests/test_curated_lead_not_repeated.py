"""`lead.not_repeated` measures prints, not names (ADR-0147 §3).

The check asked the page plan how many primitives *named* the lead with a title role. On a
real page that count is the cover's title, the rail's note heading, the lead's own headline and
a deck that repeats it — three or four "prints" of one story, so the axis failed on a paper that
printed the lead exactly once. It now asks the plan's print record (`critic.reading.printed`),
the one owner of how an item prints, and it still fails a lead the paper prints twice.

These read the judge's own path (`critic.checks.findings`), not the private helper: a check a
style declares is the thing a candidate is judged on.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.style import AxisSpec, CheckPredicate
from app.curated.critic import checks
from tests.test_curated_critic_fixture import LEFT, TOP, page, plan_of, text

LEAD = "lead-item"

#: The style-declared axis a critic test asks about: the reader the judge reads.
AXIS = AxisSpec(
    name="lead",
    source="treatment",
    domain="lead",
    reader="checks",
    slot=11,
    checks=(CheckPredicate(path="lead.not_repeated", op="present"),),
)


def _judged(plan) -> tuple[Reason, ...]:
    """The findings this axis states on this plan: empty when the check passes."""
    plan = plan.model_copy(
        update={
            "findings": [Reason(kind="editor", code="editor.lead_eligible", params={"item": LEAD})]
        }
    )
    return checks.findings(plan, [(AXIS, AXIS.checks[0])])


def _head_page():
    """A lead's own page: its headline, its deck and the rail's note all name the lead."""
    return page(
        1,
        [
            text(LEFT, TOP, role="title", words="The yearly recap nobody asked for", item_id=LEAD),
            text(LEFT + 200, TOP, role="deck", words="This is the stepback", item_id=LEAD),
            text(LEFT + 200, TOP + 40, role="heading", words="How it started", item_id=LEAD),
            text(LEFT, TOP + 120, words="Body words about the thing.", item_id=LEAD),
        ],
        feats=[LEAD],
    )


def test_a_story_named_by_its_headline_deck_and_note_prints_once() -> None:
    """The defect: naming is not printing, however many primitives carry the name."""
    assert _judged(plan_of([_head_page()])) == ()


def test_a_lead_the_paper_also_prints_as_a_row_is_repeated() -> None:
    """A lead printed as a feature *and* as a rundown row is the repeat this check is for."""
    row = page(
        2,
        [
            text(
                LEFT,
                TOP,
                role="title",
                words="The yearly recap nobody asked for",
                item_id=LEAD,
                group_id="rundown:read",
            )
        ],
    )
    assert _judged(plan_of([_head_page(), row])), "the axis passed a lead printed twice"


def test_a_lead_with_no_print_record_is_not_called_repeated() -> None:
    """A plan that prints no feature (a synthetic one) is not evidence of a repeat."""
    assert _judged(plan_of([page(1, feats=[])])) == ()
