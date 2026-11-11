"""The fold pass: fit is measured, an empty sheet is not a page, and a boundary is not a fold.

Classes at risk, named before the tests were written (`evidence-discipline`):

* **2, unbound claim** — a fold decided by adding two planned page heights can disagree with the
  page the browser drew, and nothing compared them. The falsifier is a measurement that says the
  merge is taller than its box while the plan says it fits.
* **3, plan not output** — a page was judged by its block list rather than by what it prints, so a
  close page holding a held list read as "no rows". The falsifier is a page with no body row that
  still prints entries.
* **9, silent omission** — a sheet removed without a record. The falsifier is a page that prints
  nothing and does not appear in the findings.
* **6, boundary off-by-one** — the fold's record names the page the reader will find the material
  on, before and after a renumbering.

The three items in the brief, one section each, then the renumbering the brief asked for.
"""

from __future__ import annotations

from typing import Any

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import earn_pages
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Fitted, PageFit
from app.composition.intent.terms import Reason


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def item(index: int, body: list[dict[str, Any]], title: str) -> dict[str, Any]:
    return {
        "id": f"item-{index:02d}",
        "title": title,
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/fold-{index}",
        "body": body,
        "image": None,
    }


def material(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": 1, "name": "fold", "blurb": "", "sections": [], "items": items}


def closing_edition(paragraphs: int = 12) -> dict[str, Any]:
    """A story whose closing matter the paginator cuts onto a page of its own, plus one held story.

    The shape `long-read` A4 has: the last content page is a `break.segment-start` cut holding the
    closing matter, it is well under `MIN_PAGE_SHARE`, and it fits on the page before it.
    """
    body = [
        paragraph(f"Paragraph {n} of the piece, long enough to need a second line here.")
        for n in range(paragraphs)
    ]
    body += [
        paragraph("Subscribe to the newsletter"),
        paragraph("Read more from the archive"),
    ]
    held = [paragraph(f"Held story paragraph {n}, a sentence of its own piece.") for n in range(3)]
    return material([item(0, body, "Lead story"), item(1, held, "The held story")])


def row(kind: str) -> Any:
    """The one thing `earn_pages` reads from a segment: its kind (and its title, unused here)."""
    return type("Row", (), {"kind": kind, "title": None})()


def owners(*kinds: str) -> dict[int, Any]:
    return {block: row(kind) for block, kind in enumerate(kinds)}


def fit_with(pages: tuple[float, ...], *, reason: str = "break.capacity") -> PageFit:
    """A full first page, then one thin page per number: the shape the fold pass is given."""
    rows = [Fitted(1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", reason, {}))]
    for number, used in enumerate(pages, start=2):
        rows.append(Fitted(number, (number,), used, 0.0, Reason("break", reason, {})))
    return PageFit(tuple(rows), ())


def folded(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code == "page.folded"]


def thin(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code == "page.thin"]


# 1. Fit is measured, not added -------------------------------------------------


def test_a_page_the_browser_drew_over_its_box_refuses_a_fold_the_plan_allows():
    """Class 2: `planned_px` is a sum of two pages, and a sum is not a page.

    The plan fits: 517.6 on page 1 plus 30.0 on page 2 against a 577.6 box. The browser drew the
    merged page 9px taller than its paper, and that number decides, so no fold happens and the thin
    page keeps its sheet with both numbers in the record.
    """
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        measured_page_px={1: A4.page_h + 9.0},
    )

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "the sheet stays"
    assert folded(earned) == [], "a page that does not fit its paper may not be created"
    record = thin(earned)[0]
    assert record.params["class"] == "accidental"
    assert record.params["page"] == 2 and record.params["blocks"] == [2]
    assert record.params["measured_px"] == round(A4.page_h + 9.0, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)


def test_a_fold_the_paper_was_consulted_for_records_both_heights():
    """The record carries what the plan added and what the paper drew, and says which decided."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        measured_page_px={1: A4.page_h},
    )

    record = folded(earned)[0]
    assert record.params["measured"] is True
    assert record.params["measured_px"] == round(A4.page_h, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)
    assert record.params["page"] == 2 and record.params["into"] == 1


def test_a_fold_nothing_measured_says_it_was_not_measured():
    """Class 2 from the other side: an estimate may fold, but it may not claim a fit nobody saw."""
    earned = earn_pages(fit_with((30.0,)), owner=owners("section", "section", "section"), box=A4)

    record = folded(earned)[0]
    assert record.params["measured"] is False
    assert record.params["measured_px"] is None
    assert record.params["planned_px"] is not None


def test_the_measured_page_height_reaches_the_fold_through_build_intent():
    """The seam: `report.py` reads the render, `contract.py` hands it on, the fold obeys it."""
    contract = build_intent(closing_edition())
    plan = surface_plan(contract)
    folds = [finding for finding in contract.findings if finding.code == "page.folded"]
    assert folds, "the fixture folds on the plan alone, or this test proves nothing"
    into = folds[0].params["into"]

    refused = build_intent(closing_edition(), measured_page_px={into: A4.page_h + 12.0})
    assert len(refused.pages) == len(plan["pages"]) + 1, "one sheet is kept, so one page more"
    assert not [row for row in refused.findings if row.code == "page.folded"]
    record = next(
        row for row in refused.findings if row.code == "page.thin" and "measured_px" in row.params
    )
    assert record.params["page"] == into + 1, "the sheet that stayed is the one after the merge"
    assert record.params["measured_px"] == round(A4.page_h + 12.0, 1)
    assert record.params["class"] == "accidental"
