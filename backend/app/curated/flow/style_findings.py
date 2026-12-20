"""A style value the reader cannot draw is refused, or stated on the plan (G26).

Two of a block's values used to print nothing and say nothing: a text part that takes a role
the page's furniture owns (the folio pass eats its words) and a rule whose `tone` is not one the
reader draws (it comes out in ink). `contracts/block_rows.py` reads the style and names them;
this module decides what happens next, which is ADR-0117's one rule:

- **under tests and dev** the style is refused, because a row that says the wrong thing is a bug
  to fix, and a composed page would hide it;
- **in the 05:30 nightly** the paper still prints, and the plan carries the block and the value
  as a finding the review page shows — a bad style row never costs the reader his paper.

`flow/book.py::compose` calls this once, last, beside the folio pass, so a page never leaves the
press with a part whose words nobody can find.
"""

from __future__ import annotations

from app.curated.contracts import block_rows
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from .placement_errors import FlowError


def with_style_findings(paper: PagePlan, style: Style, *, strict: bool) -> PagePlan:
    """The composed paper, with a style value the reader cannot draw refused or stated."""
    found = block_rows.check(style)
    if not found:
        return paper
    if strict:
        first = found[0]
        raise FlowError(
            f"the style's {first.params.get('block')} block states {first.code}: "
            f"{dict(first.params)}. The reader draws something nobody chose."
        )
    return paper.model_copy(update={"findings": [*paper.findings, *found]})
