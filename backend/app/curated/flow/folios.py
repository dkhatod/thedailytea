"""A page's printed number: drawn from its place, last.

The folio is text the page carries, and two passes can move a page after it is stamped: the desk
replacement in `composition.py` renumbers every page while the printed number stays what it was
(the phone frame of 1-2 December printed `18` on its seventeenth page). A number is derived from
the page's place, so it is drawn from that place at the end of the book, and a page may not leave
the book stating another page's number.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .placement_errors import FlowError
from .furniture.head import folio
from .pages.page_names import _printed_folio_label


def refolio(
    composed: PagePlan,
    *,
    plan: EditorialPlan,
    style: Style,
    frame: Frame,
    cuts: Mapping[str, Cut],
    strict: bool = True,
) -> PagePlan:
    """Redraw a page's folio number from the page's own number, and refuse a contradiction.

    A pass after the folios are stamped can move a page: `composition.py:620-623` replaces a
    desk's pages and renumbers every one (`n=index+1`) while the folio is *text*, so the print
    kept the number it was stamped with. On the night of 1-2 December the phone frame printed
    `18` on its seventeenth page, and every page to 23 was one ahead until the count evened out
    (duplicate `24`). The number is a fact about the page, so it is redrawn here, after every
    edit, from `n` — and a page may not leave the book saying another page's number.

    A page that prints no number prints none (a picture page, measured: a4 p11, phone p16 of the
    same night); that is silence, not a contradiction, so it stays untouched.
    """
    pages: list[Page] = []
    for page in composed.pages:
        folio_parts = [one for one in page.primitives if one.role == "folio"]
        numbers = [
            line.text
            for one in folio_parts
            for line in (one.lines or ())
            if line.text.strip().isdigit()
        ]
        if not numbers or numbers == [str(page.n)]:
            pages.append(page)
            continue
        label = _printed_folio_label(page)
        kept = [one for one in page.primitives if one.role != "folio"]
        pages.append(
            page.model_copy(
                update={
                    "primitives": [
                        *kept,
                        *folio(
                            style,
                            plan,
                            frame,
                            page.n,
                            cuts=cuts,
                            section=label,
                            cover=page.role == "cover",
                        ),
                    ]
                }
            )
        )
    redrawn = composed.model_copy(update={"pages": pages})
    findings: list[Reason] = []
    for page in redrawn.pages:
        printed = [
            line.text.strip()
            for one in page.primitives
            if one.role == "folio"
            for line in (one.lines or ())
            if line.text.strip().isdigit()
        ]
        if printed and printed != [str(page.n)]:
            # ADR-0117: an edition invariant is checked once, last. Under tests and dev it
            # raises, because a contradiction is a bug to fix. In the 05:30 nightly it never
            # stops the reader's paper over a page number: it is stated as a loud finding the
            # review page prints, like a missing picture.
            if strict:
                raise FlowError(
                    f"page {page.n} prints the folio {printed[0]}: a page may not state "
                    "another page's number"
                )
            findings.append(
                Reason(
                    kind="layout",
                    code="edition.folio_mismatch",
                    params={"page": page.n, "printed": printed[0], "n": page.n},
                )
            )
    return redrawn.model_copy(update={"findings": [*redrawn.findings, *findings]})


#: Two pixels: a box's edge and its size round separately, so a foot plate can land a pixel short.
TRIM_TOLERANCE_PX = 2


def clear_folios_under_plates(composed: PagePlan, frame: Frame) -> PagePlan:
    """A plate that bleeds off the foot owns the foot where it stands: a folio part under it goes.

    The paper's name and the page's number stand at the left, clear of the plate; the section
    word that would print on the photograph is left out, and the page says so
    (`fit.folio_under_plate`) so the colophon can explain the gap. A page with no foot plate is
    untouched.
    """
    pages: list[Page] = []
    for page in composed.pages:
        plates = [
            one
            for one in page.primitives
            if one.type == "picture" and one.y_px + one.h_px >= frame.height_px - TRIM_TOLERANCE_PX
        ]
        under = [
            one
            for one in page.primitives
            if one.role == "folio" and any(one.x_px >= plate.x_px for plate in plates)
        ]
        if not under:
            pages.append(page)
            continue
        kept = [one for one in page.primitives if all(one is not gone for gone in under)]
        move = FitCode(step=5, code="fit.folio_under_plate", params={"parts": len(under)})
        pages.append(page.model_copy(update={"primitives": kept, "fit": [*page.fit, move]}))
    return composed.model_copy(update={"pages": pages})
