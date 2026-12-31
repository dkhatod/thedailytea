"""Page references for the book's cover and contents."""

from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Page

from .desk_format import desk_page

#: The key the page map gives the rundown, which the contents names but no item owns.
RUNDOWN = "_rundown"

#: The section a page of the rundown reports, which is how the contents finds it.
RUNDOWN_SECTION = "rundown"


def desk_pages(
    plan: EditorialPlan,
    pages: Mapping[str, int],
    *,
    owned: Mapping[str, int] | None = None,
) -> dict[str, int] | None:
    """The page each desk starts on: the first page any of its items prints on, or none.

    A desk whose items print nowhere has no page, and the contents gives it its one line
    instead (DK0382's brief). Both this page and the cover's desk digest read
    `desks.desk_page`, so the two cannot disagree.
    """
    if not plan.desks:
        return None
    out: dict[str, int] = {}
    for desk in plan.desks:
        page = (owned or {}).get(desk.desk_id)
        if page is None:
            page = desk_page(desk, pages)
        if page is not None:
            out[desk.desk_id] = page
    return out


def _page_of(body: Sequence[Page]) -> dict[str, int]:
    """The page each item first prints on, which is the number the cover and contents print."""
    pages: dict[str, int] = {}
    for page in body:
        for item_id in (*page.feats, *page.rids):
            pages.setdefault(item_id, page.n)
        if page.section == RUNDOWN_SECTION:
            pages.setdefault(RUNDOWN, page.n)
    return pages
