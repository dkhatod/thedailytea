"""Pages that print, and the foot each one truthfully records.

The last pass over a paper owns two facts the page carries: an empty page is a reservation
and is dropped, and every surviving page's `slack_px` is the flow geometry the critic
measures. Earlier writers record a foot at the moment they build a page; later furniture or
a composed end field can move the ink, so the record is settled once here.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.page_geometry import measured_slack
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame


def pages_that_print(pages: Sequence[Page]) -> tuple[list[Page], list[Reason]]:
    """The pages that print something, and the reason each page that prints nothing was dropped.

    A page carries the primitives it prints. A page with none existed to honour a desk's
    `page_cap` before anyone knew what would fill it (`flow/desk_forms.py::_budgeted` inserts a
    blank page per paid page), so it is not material: it is a reservation. The layout changes,
    never the material by force (ADR-0121), which here means the book has no such page and the
    desk states the budget it did not spend.

    Furniture is not treated differently: the cover, the contents and the colophon are dropped by
    the same rule when they hold nothing, and kept when they hold what they were made of.
    """
    kept: list[Page] = []
    dropped: list[Reason] = []
    for page in pages:
        if page.primitives:
            kept.append(page)
            continue
        dropped.append(
            Reason(
                kind="layout",
                code="page.dropped_empty",
                params={"page": page.n, "desk": page.desk, "role": page.role},
            )
        )
    return kept, dropped


def reconcile_slack(paper: PagePlan, frame: Frame) -> PagePlan:
    """Record each page's foot from its drawn ink, the same measure the critic reads."""
    pages = [
        page.model_copy(update={"slack_px": measured_slack(frame, page)}) for page in paper.pages
    ]
    return paper.model_copy(update={"pages": pages})
