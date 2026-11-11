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
from app.composition.intent.folding import candidate_key, earn_pages
from app.composition.intent.geometry import A4, PHONE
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


def owners(*kinds: str, story: str = "lead") -> dict[int, tuple[str, str, str | None]]:
    """The owner map `contract._story_key` builds: one story, one kind per block."""
    return {block: (story, kind, None) for block, kind in enumerate(kinds)}


def key(blocks: tuple[int, ...], box: Any = A4) -> str:
    """What a rendered page holding `blocks` in this box is filed under."""
    return candidate_key(blocks, box.as_dict())


def fit_with(pages: tuple[float, ...], *, reason: str = "break.capacity") -> PageFit:
    """A full first page, then one thin page per number: the shape the fold pass is given."""
    rows = [Fitted(1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", reason, {}))]
    for number, used in enumerate(pages, start=2):
        rows.append(Fitted(number, (number,), used, 0.0, Reason("break", reason, {})))
    return PageFit(tuple(rows), ())


def folded(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code == "page.folded"]


def thin(earned: PageFit) -> list[Any]:
    return [
        finding for finding in earned.findings if finding.code.startswith("page.thin")
    ]


# 1. Fit is measured, not added -------------------------------------------------


def test_a_page_the_browser_drew_over_its_box_refuses_a_fold_the_plan_allows():
    """Class 2: `planned_px` is a sum of two pages, and a sum is not a page.

    The plan fits: 517.6 on page 1 plus 30.0 on page 2 against a 577.6 box. The browser drew the
    merged page 9px taller than its paper, and that number decides, so no fold happens and the thin
    page keeps its sheet with both numbers in the record.
    """
    candidate = key((0, 1, 2))
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={candidate: A4.page_h + 9.0},
    )

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "the sheet stays"
    assert folded(earned) == [], "a page that does not fit its paper may not be created"
    record = thin(earned)[0]
    assert record.code == "page.thin.accidental"
    assert record.params["page"] == 2 and record.params["blocks"] == [2]
    assert record.params["candidate"] == candidate, "the refusal names the candidate it measured"
    assert record.params["verified"] is True
    assert record.params["measured_px"] == round(A4.page_h + 9.0, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)


def test_a_fold_the_paper_was_consulted_for_records_both_heights():
    """The record carries what the plan added and what the paper drew, and says which decided."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={key((0, 1, 2)): A4.page_h},
    )

    record = folded(earned)[0]
    assert record.params["verified"] is True
    assert record.params["measured_px"] == round(A4.page_h, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)
    assert record.params["page"] == 2 and record.params["into"] == 1


def test_a_fold_nothing_measured_says_it_was_not_verified():
    """Class 2 from the other side: an estimate may fold, but it may not claim a fit nobody saw."""
    earned = earn_pages(fit_with((30.0,)), owner=owners("section", "section", "section"), box=A4)

    record = folded(earned)[0]
    assert record.params["verified"] is False, "no measurement of this candidate exists"
    assert record.params["measured_px"] is None
    assert record.params["planned_px"] is not None
    assert record.params["candidate"] == key((0, 1, 2)), "the record says what it looked for"


def test_a_measurement_of_other_blocks_in_the_same_box_neither_vetoes_nor_permits():
    """Q44 #4: a folio is not the candidate. This page held different blocks.

    The record below would have vetoed the merge if it were attributed by page number, because a
    number-keyed channel cannot tell the page at that number from any other. It must be ignored:
    the fold stands, and it says it was not verified.
    """
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={key((0, 97, 98)): A4.page_h + 50.0},
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)], "another page's height is no veto"
    assert folded(earned)[0].params["verified"] is False


def test_a_measurement_of_the_same_blocks_in_another_box_is_no_evidence():
    """The box is half the key: a height drawn in the phone's box says nothing about A4."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={key((0, 1, 2), PHONE): A4.page_h + 50.0},
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)]
    assert folded(earned)[0].params["verified"] is False, "a different geometry is no evidence"


def test_the_measured_page_height_reaches_the_fold_through_build_intent():
    """The seam: `report.py` reads the render, `contract.py` hands it on, the fold obeys it."""
    contract = build_intent(closing_edition())
    plan = surface_plan(contract)
    folds = [finding for finding in contract.findings if finding.code == "page.folded"]
    assert folds, "the fixture folds on the plan alone, or this test proves nothing"
    into = folds[0].params["into"]

    candidate = str(folds[0].params["candidate"])
    refused = build_intent(closing_edition(), rendered_pages={candidate: A4.page_h + 12.0})
    assert len(refused.pages) == len(plan["pages"]) + 1, "one sheet is kept, so one page more"
    assert not [row for row in refused.findings if row.code == "page.folded"]
    record = next(
        row
        for row in refused.findings
        if row.code.startswith("page.thin") and "measured_px" in row.params
    )
    assert record.params["page"] == into + 1, "the sheet that stayed is the one after the merge"
    assert record.params["candidate"] == candidate
    assert record.params["measured_px"] == round(A4.page_h + 12.0, 1)
    assert record.code == "page.thin.accidental"


# 2. `page.empty`, both directions ----------------------------------------------


def test_a_sheet_that_prints_nothing_is_removed_and_named():
    """Class 9: a sheet that prints nothing may not be dropped in silence, and may not be kept."""
    fit = PageFit(
        (
            Fitted(1, (0,), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (), 0.0, 0.0, Reason("break", "break.capacity", {})),
        ),
        (),
    )
    earned = earn_pages(fit, owner=owners("section"), box=A4)

    assert [page.blocks for page in earned.pages] == [(0,)]
    record = next(row for row in earned.findings if row.code == "page.empty")
    assert record.params["page"] == 2, "the record names the sheet the reader will not find"
    assert record.params["why"]


def test_a_sheet_that_prints_a_repeat_is_not_empty():
    """Class 3: a page is judged by what it prints, not by how many body rows it holds."""
    fit = PageFit(
        (
            Fitted(1, (0,), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(
                2,
                (),
                A4.capacity(2) * 0.5,
                0.0,
                Reason("break", "break.capacity", {}),
                repeats=(("pull_quote", A4.capacity(2) * 0.5),),
            ),
        ),
        (),
    )
    earned = earn_pages(fit, owner=owners("section"), box=A4)

    assert not [row for row in earned.findings if row.code == "page.empty"], (
        "a display repeat is paper: the sheet prints a quote, not a folio"
    )
    assert [page.blocks for page in earned.pages] == [(0,), ()]


def test_a_held_list_page_survives_and_names_every_held_story():
    """Class 3 and class 9: the close page prints no body row and is still material.

    `long-read` A4 carries 3 held stories on its close page and `image-heavy` 4. Counting "rows"
    as source body blocks read that sheet as empty. This asserts the page survives the fold of the
    page before it, prints the held list, and says how many pages the edition has.
    """
    contract = build_intent(closing_edition())
    plan = surface_plan(contract)
    close = plan["pages"][-1]

    assert close["role"] == "close"
    assert not close.get("regions"), "the close page draws no body rows: that was the doubt"
    assert [row["title"] for row in close["list"]] == [held.title for held in contract.held]
    assert close["counts"]["held"] == len(contract.held) > 0
    assert close["counts"]["edition_pages"] == len(plan["pages"]) - 1
    assert not [
        row for row in contract.findings if row.code == "held.omitted-for-space"
    ], "a page printed the list, so nothing was omitted for space"
    assert not [row for row in contract.findings if row.code == "page.empty"]


def test_every_page_of_a_plan_prints_something_a_reader_can_use():
    """The invariant behind `page.empty`: a sheet earns its place with rows, a list or counts.

    Read from the plan, not from the contract's block lists: the close page's list and counts are
    what it prints, and a page carrying only a folio would fail here.
    """
    plan = surface_plan(build_intent(closing_edition()))

    for page in plan["pages"]:
        rows = [
            row
            for region in page.get("regions") or ()
            for row in region.get("blocks", {}).get("body") or ()
        ]
        prints = rows or page.get("list") or page.get("counts") or page.get("note")
        assert prints, f"page {page['number']} prints nothing but its folio"


# 3. A boundary that must not fold ----------------------------------------------


def test_a_thin_last_page_of_story_material_keeps_its_sheet():
    """Class 6: the negative case. A fold here moves a break the reader is following.

    The page carries *story* material whose piece was opened on another page (a capacity break, not
    `break.segment-start`), so folding it would move a break mid-story: the sheet stays and the
    record says why with its numbers.
    """
    owner = {
        0: ("other:0", "other", "A first item"),
        1: ("other:0", "other", "A first item"),
        2: ("other:0", "other", "A first item"),
        3: ("other:9", "other", "A second item"),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,), (3,)]
    assert folded(earned) == [], "two items of one kind are still two stories"
    record = thin(earned)[0]
    assert record.code == "page.thin.by-design"
    assert record.params["kinds"] == ["other"]
    assert record.params["px"] == 30.0 and record.params["share"] > 0
    assert "mid-story" in record.params["why"]


def test_a_thin_closing_matter_page_folds_into_the_story_page():
    """Furniture is not a story boundary (Q35's accidental class).

    Measured before this: `image-heavy` A4 p8 printed "CLOSING MATTER / YouTube | Apple | Spotify |
    RSS | NPR" alone on a sheet of 58.0px, because the page's kind ("closing") differed from the
    page before it and the boundary rule protected it. A closing row moves nothing: the story
    before it stays exactly where it printed.
    """
    owner = {
        0: ("lead:T", "lede", "T"),
        1: ("lead:T", "lede", "T"),
        2: ("lead:T", "lede", "T"),
        3: ("closing:3", "closing", None),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2, 3)], "the closing row joins it"
    fold = folded(earned)[0]
    assert fold.params["page"] == 3 and fold.params["into"] == 2
    assert fold.params["kinds"] == ["closing"]
    assert thin(earned) == [], "a folded page is not a short page"


def test_a_section_transition_inside_one_story_still_folds():
    """The other side of the story rule: one item's section is not a new story.

    A section mark keeps its item's story key, so a thin section page is the tail of the piece the
    page before it carries. Comparing kinds alone refused this merge, which moved no break.
    """
    owner = {
        0: ("lead:T", "lede", "T"),
        1: ("lead:T", "lede", "T"),
        2: ("lead:T", "lede", "T"),
        3: ("lead:T", "section", "Part two"),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2, 3)]
    assert folded(earned)[0].params["page"] == 3
    assert thin(earned) == []


def test_a_thin_page_that_opens_its_own_piece_folds_into_the_page_before():
    """The positive case: `long-read` A4 p10 is a `break.segment-start` cut that fits.

    It is a different piece from the page before it, and it is allowed because the paginator
    already cut the boundary: the merged page prints the new piece's opener, so a reader is told.
    """
    earned = earn_pages(
        PageFit(
            (
                Fitted(
                    1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})
                ),
                Fitted(2, (2,), 30.0, 0.0, Reason("break", "break.segment-start", {"at": 2})),
            ),
            (),
        ),
        owner={
            0: ("lead:T", "section", "T"),
            1: ("lead:T", "section", "T"),
            2: ("x:2", "closing", None),
        },
        box=A4,
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)]
    assert folded(earned)[0].params["page"] == 2


def test_a_stranded_tail_that_cannot_fit_records_the_accidental_class():
    """Q35: a tail that could not be placed is `accidental`, and it names the reason."""
    earned = earn_pages(
        PageFit(
            (
                Fitted(1, (0, 1), A4.capacity(1) - 5.0, 0.0, Reason("break", "break.capacity", {})),
                Fitted(2, (2,), 30.0, 0.0, Reason("break", "break.capacity", {})),
            ),
            (),
        ),
        owner=owners("section", "section", "section"),
        box=A4,
    )

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)]
    record = thin(earned)[0]
    assert record.code == "page.thin.accidental"
    assert record.params["why"] == "it does not fit into the page before it"
    assert record.params["page"] == 2 and record.params["px"] == 30.0


# 4. After a fold, the numbers are recomputed ----------------------------------


def test_a_fold_renumbers_folios_cues_and_the_edition_count_together():
    """Class 6: the page a folio, a cue and the close page's count name must be the page printed.

    The two plans are the same fixture folded and not folded. Everything that names a page — the
    folio label, its "of", the in and out cue destinations, and `counts.edition_pages` — agrees
    with its own plan and with the page count, so a fold cannot leave one of them on the old
    numbering.
    """
    folded_contract = build_intent(closing_edition())
    candidate = next(
        str(row.params["candidate"])
        for row in folded_contract.findings
        if row.code == "page.folded"
    )
    plans = [
        surface_plan(folded_contract),
        surface_plan(
            build_intent(closing_edition(), rendered_pages={candidate: A4.page_h + 12.0})
        ),
    ]
    assert len(plans[0]["pages"]) != len(plans[1]["pages"]), "the fold must change the page count"

    for plan in plans:
        pages = plan["pages"]
        total = len(pages)
        numbers = {page["number"] for page in pages}
        for page in pages:
            label = f"A{page['number']}"
            assert page["folio"] == {"label": label, "of": str(total)}
            for cue in ("jump_in", "jump_out"):
                text = page.get(cue)
                if text:
                    destination = int(text.split()[-1].lstrip("A"))
                    assert destination in numbers, f"{cue} {text!r} names a page that is not drawn"
        assert pages[-1]["counts"]["edition_pages"] == total - 1
