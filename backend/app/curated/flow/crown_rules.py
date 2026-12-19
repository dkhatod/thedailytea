"""The crown's page reads: which cast pages are judged, and what a crown states.

Split out of `flow/candidate_walk.py` so the walk keeps room for its anytime loop guards.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.page_plan import PagePlan


def stated_a_crown(paper: PagePlan, page: int) -> bool:
    """Whether the trial's paper actually states a crown on the page it was asked to crown."""
    return any(
        one.code == "layout.desk_crowned" and one.params.get("page") == page
        for one in paper.findings
    )


def crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    """The first item each judged cast page prints, as the crown's own lead."""
    wanted = set(pages)
    pins: dict[int, str] = {}
    for page in paper.pages:
        if page.n not in wanted:
            continue
        for primitive in page.primitives:
            item_id = primitive.item_id or primitive.picture_item_id
            if item_id is not None:
                pins[page.n] = item_id
                break
    return pins


def cast_desks(paper: PagePlan, pins: Mapping[int, str]) -> list[str]:
    """The departments that print the judged cast pages, in page order, once each."""
    found: dict[str, int] = {}
    for page in paper.pages:
        if page.n not in pins:
            continue
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if not group.startswith(("rundown:desk:", "page:desk:")):
                continue
            found.setdefault(group.split(":", 3)[2], page.n)
            break
    return [desk for desk, _ in sorted(found.items(), key=lambda one: one[1])]
