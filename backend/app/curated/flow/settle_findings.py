"""Why the settled paper states its reasons: the critic placement, the cap and the air.

Split out of `flow/compose_settle.py` (which sat at its recorded budget) so the paper's
appended findings stay one small module; `compose_settle` imports them back.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from .settle_ends import _depth
from .settle_measure import _body_pages, _desk_page_cap, _fill_share, _last_body_page


def with_critique(
    paper: PagePlan,
    trace: tuple[Reason, ...],
    critique: Callable[[PagePlan], PagePlan],
) -> PagePlan:
    """The critic's findings on a paper the walk or settle chose, in their one place (C2).

    A paper carries the composed paper's own reasons `R`, then the critic's findings `A`,
    then the walk's trace `T` (`winner.trace`, which every chosen paper ends with); the
    critic reads the paper with `R` alone, exactly as it did when every candidate paid it.
    The findings are computed once, on the paper that prints, never on a discarded trial.
    """
    base = len(paper.findings) - len(trace)
    bare = paper.model_copy(update={"findings": list(paper.findings[:base])})
    added = critique(bare).findings[base:]
    return paper.model_copy(
        update={"findings": [*paper.findings[:base], *added, *paper.findings[base:]]}
    )



#: The share of a page's working area a body must fill for the page to earn its place.
#: The art-direction loop's `main_fill` row measures the same number on the printed plan;
#: a page under it is a printed page the reader paid for and did not get (owner, 30 Nov 2026).
def _with_read_findings(
    plan: EditorialPlan, style: Style, paper: PagePlan, moved: Mapping[str, int]
) -> PagePlan:
    """State the reads' decisions on the plan: the cap's move, and the air a last page keeps."""
    stated: list[Reason] = []
    for item_id, before in moved.items():
        body = paper.printed_bodies.get(item_id)
        cap = _desk_page_cap(plan, style, item_id)
        if body is None or cap is None:
            continue
        reason = plan.desk_reasons.get(item_id)
        pages = _body_pages(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.page_cap",
                params={
                    "item": item_id,
                    "desk": str(reason.params.get("desk", "")) if reason is not None else "",
                    "cap": cap,
                    "pages": pages,
                    "from_break": before,
                    "to_break": body.end_block,
                    # The reading floor outranks the cap: 1 is the stated conflict.
                    "over_cap": 1 if pages > cap else 0,
                },
            )
        )
    # A read's last page under the shape's fill target states its air, so a hole is a decision
    # the colophon can print and never an accident (owner, D138/D149; the target is data).
    target = style.pages.shape(_depth(plan)).reading_fill
    for item_id in paper.printed_bodies:
        if _desk_page_cap(plan, style, item_id) is None:
            continue
        share = _fill_share(paper, style, item_id)
        if share >= target:
            continue
        page = _last_body_page(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.reading_air",
                params={
                    "item": item_id,
                    "page": page.n if page is not None else 0,
                    "fill": round(share, 3),
                    "target": target,
                },
            )
        )
    if not stated:
        return paper
    return paper.model_copy(update={"findings": [*paper.findings, *stated]})



#: How many of the editor's endings one underfilled body may try on each side of the one
#: it printed. A cut lists nine or ten endings on the captured days, so a body whose every
#: nearest ending leaves the page short still reaches the one that ends at a page foot.
#: Each try is one settled recomposition of the same choice, never a search.
def _with_floor_findings(style: Style, paper: PagePlan, moved: Mapping[str, int]) -> PagePlan:
    """State every read the empty floor shortened: the page it kept and the share it fills."""
    shape = style.pages.default_shape
    stated = [
        Reason(
            kind="layout",
            code="page_end.floor_shortened",
            params={
                "item": item_id,
                "from_break": before,
                "to_break": paper.printed_bodies[item_id].end_block
                if item_id in paper.printed_bodies
                else before,
                "empty_floor": style.pages.shapes[shape].empty_floor
                if shape in style.pages.shapes
                else 0.25,
            },
        )
        for item_id, before in moved.items()
    ]
    return paper.model_copy(update={"findings": [*paper.findings, *stated]}) if stated else paper
