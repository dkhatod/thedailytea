"""What a bad page costs: one number per page and per edition, so a regression shows.

`badness.py` is one small thing: a weight for each finding, and the fill cost the fit
search pays for (`docs/archive/curated-edition-implementation-plan-2026-11.md` §5):
`|g| * 1500 + pages * 200 + sum(slack^2 / 10)`). Step 3 and later compare two editions by
comparing this number, so it must move when a page gets worse and stay put when it does
not.

**The weights are provisional.** No owner has ruled on them, the style does not set them
yet, and `style.fit.penalties` overrides any of them the moment a designer does. Until
then they are ordered by what a reader would notice first — a collision or a box off the
page costs most, a narrow picture or a tight pair of words costs least — and nothing else
should read them as more than that.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Style

from .rules import RULES, RuleRow

#: What one finding of each rule costs. **Provisional**: see the module's docstring.
PROVISIONAL_WEIGHTS: Mapping[str, int] = {
    # The bands first: a word printed over the running head or the page number is unreadable,
    # and it is the defect the flow rules cannot see.
    "furniture": 100,
    "frame": 100,
    "overlap": 100,
    "once": 80,
    "whole": 80,
    "type": 60,
    "junk": 60,
    "refs": 60,
    "reasons": 60,
    "numbers": 60,
    "leadrepeat": 60,
    # An edition longer than its sitting has no end; a picture left of its title reads backwards.
    "length": 60,
    "title": 40,
    "dup": 40,
    "rule": 40,
    "orphan": 40,
    # A picture without its headline is the owner's first real-morning complaint.
    "picture_binding": 40,
    "colour": 40,
    # Owner ruling, 14 Dec 2026: a story shows two of its quotations large, and a page that
    # shows a third reads as shouting. The same tier as a repeated name or a stray rule.
    "quotes": 40,
    "hole": 30,
    "air": 30,
    "touch": 25,
    "picfill": 25,
    "slack": 20,
    # A room past the paper's own floor is a gap the reader sees, not air.
    "room": 30,
    "balance": 20,
    # A decimal minute or a masthead that leaves the ledger breaks the same promise.
    "minute": 100,
    # A printed number that disagrees with the ledger breaks the paper's promise; so does
    # a cut that disagrees with its editor or claims minutes the frame did not print.
    "number_disagrees": 100,
    "cut": 100,
    # Owner decision 13: the faults a lane's gate refuses before eye review — a closing
    # field past the one-sixth law, and a grid row a cell short.
    "fill": 30,
    "rhythm": 30,
    # A word a reader cannot read is not a page: unreadable type, an accent that only reads
    # on one of a Look's two grounds, and a Look with one ground for both.
    "text_contrast": 100,
    "look_contrast": 100,
    "stock_not_paper": 100,
    # A picture that claims more detail than its pixels hold breaks R0's truth.
    "picture_scale": 100,
}

#: A rule with no weight would cost nothing, which reads as a pass. Charge it a known sum
#: instead, so a forgotten weight is visible in the number.
UNKNOWN_WEIGHT = 10

#: The fit search's own costs, from the plan's §5.
SCALE_COST = 1500
PAGE_COST = 200
SLACK_COST = 10


def weights_for(style: Style | None = None) -> dict[str, int]:
    """The weight of each rule, with the style's own penalties over the provisional ones."""
    penalties = style.fit.penalties if style is not None else None
    if not penalties:
        return dict(PROVISIONAL_WEIGHTS)
    return {**PROVISIONAL_WEIGHTS, **penalties}


def slack_cost(slack_px: int) -> float:
    """What an empty foot costs: the square, so a little slack is cheap and a lot is not."""
    return slack_px * slack_px / SLACK_COST


def finding_cost(rows: Iterable[RuleRow], weights: Mapping[str, int], page: int | None) -> float:
    """What the findings about one page cost, or about the edition when `page` is `None`."""
    return sum(_weight(weights, row.rule) for row in rows if row.page == page)


def page_badness(page: Page, rows: Iterable[RuleRow], weights: Mapping[str, int]) -> float:
    """One page's cost: the findings on it, and the foot it left empty."""
    return finding_cost(rows, weights, page.n) + slack_cost(0 if page.air else page.slack_px)


def fit_cost(plan: PagePlan, *, scale_step: float | None = None) -> float:
    """What the plan itself costs before any rule fails: its pages, its scale and its feet."""
    step = plan.scale_step if scale_step is None else scale_step
    return (
        abs(step) * SCALE_COST
        + len(plan.pages) * PAGE_COST
        + sum(slack_cost(0 if page.air else page.slack_px) for page in plan.pages)
    )


def badness(
    rows: Iterable[RuleRow],
    weights: Mapping[str, int],
    plan: PagePlan,
    *,
    scale_step: float | None = None,
) -> float:
    """The edition's cost: every finding, plus the fit cost of the plan that earned them.

    It is written as its parts — each page's findings and foot, the findings about the
    edition, the pages and the scale — so a total and its parts can never disagree, and no
    finding is charged to a page it is not on.
    """
    found = list(rows)
    step = plan.scale_step if scale_step is None else scale_step
    return (
        sum(page_badness(page, found, weights) for page in plan.pages)
        + finding_cost(found, weights, None)
        + len(plan.pages) * PAGE_COST
        + abs(step) * SCALE_COST
    )


def with_badness(
    plan: PagePlan,
    rows: Iterable[RuleRow],
    weights: Mapping[str, int],
    *,
    scale_step: float | None = None,
) -> PagePlan:
    """The same plan with the critic's cost recorded (`PagePlan.badness`, §2.3)."""
    return plan.model_copy(update={"badness": badness(rows, weights, plan, scale_step=scale_step)})


def _weight(weights: Mapping[str, int], rule: str) -> int:
    """One finding's weight, and a known sum for a rule nobody weighted."""
    return weights.get(rule, UNKNOWN_WEIGHT)


def unweighted(weights: Mapping[str, int]) -> set[str]:
    """The rules with no weight of their own: a mismatch, not a cheap rule."""
    return set(RULES) - set(weights)
