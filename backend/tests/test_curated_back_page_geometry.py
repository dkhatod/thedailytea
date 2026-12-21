"""Every back page keeps its blocks above the folio and inside the sheet (AD Keep2 M2).

The first repair of Keep2 cleared the source rows from the folio but let the next panel
("The numbers", the paper's name) start on the same page and run past its edge. The
general law is geometric, not about one block: a back page is a page, so nothing printed
on it may touch the folio or cross the sheet. A panel that cannot fit whole moves to the
next page with its heading and first row together.
"""

from __future__ import annotations

import pytest

from app.curated.flow import book
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.end import END_MARK
from app.curated.styles import load_style

BACK_ROLES = frozenset({"back-cover", "colophon"})
DAYS = ("live-2026-11-16", "live-2026-11-16-desks")


@pytest.mark.parametrize("day", DAYS)
def test_back_page_blocks_clear_the_folio_and_the_sheet(day: str) -> None:
    """Ids and geometry only: no item content leaves the process."""
    from app.curated.probes.review import _real_days

    found = next((one for one in _real_days() if one[0] == day), None)
    if found is None:
        pytest.skip("the open corpus is private and absent")
    _name, plan, pool = found
    style = load_style()
    facts = {item.item_id: item for item in pool}
    cuts = cuts_for(style)
    for frame in style.frames:
        composed = book.compose(
            style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame.frame_id
        )
        pages = [page for page in composed.pages if page.role in BACK_ROLES]
        assert pages, f"{day} {frame.frame_id} prints a back page"
        line_px = style.types["body"].line_px
        # A back section's last page may end short when its mark names the close.
        last_of_section = {page.section: page.n for page in pages}
        for page in pages:
            folios = [part for part in page.primitives if part.role == "folio"]
            assert folios, f"{page.role} p{page.n} carries a folio"
            for part in page.primitives:
                # The tombstone is furniture set at the foot below the folio; the AD's
                # no-overlap law names the content panels, not the printer's own mark.
                if part.role == "folio" or part.alt == END_MARK:
                    continue
                lower = part.y_px + part.h_px
                assert lower <= frame.height_px, (frame.frame_id, page.n, part.role, lower)
                for folio in folios:
                    overlap = (
                        part.x_px < folio.x_px + folio.w_px
                        and folio.x_px < part.x_px + part.w_px
                        and part.y_px < folio.y_px + folio.h_px
                        and folio.y_px < lower
                    )
                    assert not overlap, (frame.frame_id, page.n, part.role, part.y_px, lower)
            if page.n == last_of_section[page.section]:
                if page.section == "end":
                    assert any(part.alt == END_MARK for part in page.primitives), page.n
                continue
            content = [
                part for part in page.primitives if part.role != "folio" and part.alt != END_MARK
            ]
            if content:
                empty = min(folio.y_px for folio in folios) - max(
                    part.y_px + part.h_px for part in content
                )
                # A column may end on the air a section head needs above it: the record that
                # takes more than one page breaks at a band, and the head that opens the next
                # page costs this column a head's own two lines plus the rules' lead above it.
                assert empty <= 4 * line_px, (frame.frame_id, page.n, empty)
