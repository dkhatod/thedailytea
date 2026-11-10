"""S1c: measured pagination — the page box, capacity breaks, and explicit fallbacks.

Written after `geometry.py` and `pagination.py` existed, so these tests assert the
*integration*: that the contract breaks pages by capacity, that the plan carries the
geometry the renderer uses, and that a block that cannot fit is recorded rather than
clipped. The first run of this file is the red step: none of that was wired.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.geometry import A4, BOXES, PHONE, box
from app.composition.intent.pagination import Item, paginate
from app.composition.intent.report import RECORDED_CODES

ROOT = Path(__file__).resolve().parents[2]


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def item(blocks):
    return {
        "id": "item-00",
        "title": "Pagination",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": "https://example.invalid/pagination",
        "body": blocks,
        "image": None,
    }


def material(blocks):
    return {"schema": 1, "name": "pagination", "blurb": "", "sections": [], "items": [item(blocks)]}


def long_body(n=40):
    return [
        paragraph(
            f"Paragraph {index} of the piece, long enough to need more than one line of the page."
        )
        for index in range(n)
    ]


# 1. The geometry is one home -------------------------------------------------


def test_the_geometry_is_one_home_and_the_plan_carries_it():
    contract = build_intent(material(long_body(12)))
    plan = surface_plan(contract, shape="a4")

    assert plan["geometry"] == A4.as_dict()
    assert surface_plan(contract, shape="phone")["geometry"] == PHONE.as_dict()
    assert box("a4") is A4 and BOXES["phone"] is PHONE


def test_the_renderer_reads_the_geometry_and_declares_no_width_of_its_own():
    contract = build_intent(material(long_body(12)))
    geometry = surface_plan(contract)["geometry"]
    script = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_text()
    style = (ROOT / "scripts" / "slice" / "surface" / "slice.css").read_text()

    assert "--content-w" in script and "--content-h" in script, (
        "the renderer must take the box from the plan"
    )
    for field in ("content_w", "content_h", "text_w", "font_px", "line_h"):
        assert geometry[field] is not None
    # The page's width may not be hard-coded in CSS: one home, or they drift apart.
    assert "max-width: 92rem" not in style
    assert "width: 34rem" not in style


def test_the_box_numbers_are_the_a4_and_phone_numbers():
    assert round(A4.page_w) == 794 and round(A4.page_h) == 1123
    assert round(A4.content_w) == 658 and round(A4.content_h) == 881
    assert PHONE.content_w == 358
    # 844 - 12 - 12 - 29.4 (the page head, one line) - 75.9 (the folio and its margin) = 714.7.
    # The earlier 715 counted a 44px head and a 61px folio; the head actually rendered 75px
    # when the running title wrapped to three lines, so every phone page was over its box.
    assert round(PHONE.content_h) == 715
    # The box adds up: page = margins + head + folio + content.
    for page_box in (A4, PHONE):
        assert (
            abs(
                page_box.content_h
                + page_box.margin_top
                + page_box.margin_bottom
                + page_box.header_h
                + page_box.folio_h
                - page_box.page_h
            )
            < 0.01
        )
    assert A4.columns == 1 and PHONE.columns == 1


# 2. Capacity breaks ---------------------------------------------------------


def test_pages_fit_the_content_box_and_lose_nothing():
    contract = build_intent(material(long_body(40)))
    pages = contract.pages

    assert len(pages) > 1, "40 paragraphs do not fit on one page"
    placed = [index for page in pages for row in page.ranges for index in range(row.start, row.end)]
    assert placed == list(range(40)), "capacity breaking loses nothing and reorders nothing"
    for page in pages:
        assert page.used_px <= A4.capacity(page.number) + 0.5, (
            f"page {page.number} overflows: {page.used_px}"
        )
        assert page.overflow_px == 0


def test_the_break_carries_its_reason_and_the_numbers_that_caused_it():
    contract = build_intent(material(long_body(40)))
    first = contract.pages[0]
    assert first.reason.code.startswith("break.")
    assert "room_px" in first.reason.params or "needed_px" in first.reason.params


def test_the_continuation_names_where_it_resumes():
    contract = build_intent(material(long_body(40)))
    for page in contract.pages[1:]:
        if page.role == "close":
            assert page.jump_head is None
            continue
        assert page.jump_head is not None
        assert page.jump_head.startswith("continued")
    assert contract.pages[1].ranges[0].start == contract.pages[0].ranges[-1].end


# 3. A block or picture that cannot fit --------------------------------------


def test_a_block_taller_than_a_page_is_placed_alone_and_recorded():
    fit = paginate(
        [Item(0, "paragraph", A4.capacity(1) * 2.0), Item(1, "paragraph", 40.0, lines=3)],
        A4,
    )
    first = fit.pages[0]
    assert first.blocks == (0,), "a block that cannot fit goes alone; it is not clipped"
    assert first.overflow_px > 0
    assert first.reason.code == "break.single-block"
    codes = [finding.code for finding in fit.findings]
    assert "pagination.block-overflows" in codes
    assert "pagination.no-progress" not in codes
    assert fit.pages[1].blocks == (1,)


def test_an_image_taller_than_a_page_is_shrunk_not_clipped():
    fit = paginate(
        [Item(0, "image", A4.capacity(1) * 3.0), Item(1, "paragraph", 40.0, lines=3)], A4
    )
    image = fit.pages[0]
    assert image.blocks[0] == 0
    assert image.used_px <= A4.capacity(1) + 0.5, "a shrunk picture still fits the page"
    assert image.shrunk and image.shrunk[0][0] == 0
    assert image.overflow_px == 0
    codes = [finding.code for finding in fit.findings]
    assert "pagination.picture-shrunk" in codes
    assert "pagination.block-overflows" not in codes


def test_the_page_reserves_room_for_its_own_furniture():
    assert A4.capacity(1) == A4.content_h - A4.furniture_front
    assert A4.capacity(2) == A4.content_h - A4.furniture_reading
    assert PHONE.capacity(1) < PHONE.content_h
    fit = paginate([Item(0, "paragraph", A4.capacity(1) - 10, lines=20)], A4)
    assert fit.pages[0].fits


def test_a_heading_is_not_left_at_the_foot_of_a_page():
    capacity = A4.capacity(1)
    items = [
        Item(0, "paragraph", capacity - 60, lines=20),
        Item(1, "heading", 40, lines=1),
        Item(2, "paragraph", 200, lines=6),
        Item(3, "paragraph", 50, lines=3),
    ]
    fit = paginate(items, A4)
    assert fit.pages[0].blocks == (0,), "the heading moves with what it introduces"
    assert fit.pages[0].reason.code == "break.stranded-heading"
    assert fit.pages[1].blocks[0] == 1


def test_a_two_line_widow_is_pushed_to_the_next_continuation_page():
    # The front page fills; the widow rule applies to continuation pages.
    first = A4.capacity(1)
    second = A4.capacity(2)
    items = [
        Item(0, "paragraph", first - 10, lines=20),
        Item(1, "paragraph", second - 40, lines=18),
        Item(2, "paragraph", 40, lines=2),
        Item(3, "paragraph", 150, lines=5),
    ]
    fit = paginate(items, A4)
    assert fit.pages[0].blocks == (0,)
    assert fit.pages[1].blocks == (1,)
    assert fit.pages[1].reason.code == "break.widow"
    assert fit.pages[2].blocks == (2, 3)


# 4. Integration: the contract, the plan and the ledger ----------------------


def test_every_page_either_fits_or_says_why_in_the_contract():
    for blocks in (long_body(40), [paragraph("One short line.")]):
        contract = build_intent(material(blocks))
        for page in contract.pages:
            assert page.fits or any(
                finding.code == "pagination.block-overflows" for finding in contract.findings
            ), f"page {page.number} overflows with no recorded reason"


def test_the_contract_records_pagination_findings():
    tall = paragraph("x " * 4000)
    contract = build_intent(material([tall, *long_body(6)]))
    assert any(finding.code == "pagination.block-overflows" for finding in contract.findings)


def test_the_ledger_still_holds_across_the_capacity_breaks():
    source = material(long_body(40))
    contract = build_intent(source)
    ledger = emission_ledger(contract)

    assert [row.block for row in ledger.reading] == list(range(40))
    for shape in ("a4", "phone"):
        assert reconcile(ledger, plan=surface_plan(contract, shape=shape)) == []


def test_the_tracked_fixture_paginates_without_findings_on_both_shapes():
    material_json = json.loads(
        (ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json").read_text()
    )
    for shape in ("a4", "phone"):
        contract = build_intent(material_json, shape=shape)
        ledger = emission_ledger(contract)
        # A recorded outcome is not a defect. One list decides which is which (`report.py`),
        # so a new check cannot be added here and quietly allowed there.
        allowed = RECORDED_CODES
        assert not [f.code for f in contract.findings if f.code not in allowed]
        assert reconcile(ledger, plan=surface_plan(contract, shape=shape)) == []
        for page in contract.pages:
            assert page.fits, f"{shape} page {page.number} does not fit its content box"


# A lead-in mark keeps with the material it introduces ------------------------


def test_a_lead_in_mark_moves_down_with_the_material_it_introduces():
    """`long-read` p6 ended with the one-word mark "Following" and its section on p7.

    A heading with nothing under it reads as a mistake. The mark is `keep_with_next`: if the
    block that follows it does not fit, the mark goes with that block to the next page.
    """
    capacity = PHONE.capacity(2)
    items = [
        Item(0, "paragraph", capacity * 0.55, lines=9, text="A paragraph of the piece."),
        Item(1, "heading", 40.0, lines=1, text="Following", keep_with_next=True),
        Item(2, "paragraph", capacity * 0.6, lines=10, text="The section it introduces."),
    ]
    fit = paginate(items, PHONE)
    first, second = fit.pages[0], fit.pages[1]
    assert first.blocks == (0,), "the mark does not end the page"
    assert second.blocks == (1, 2), "the mark and the material it introduces are one unit"
    assert second.reason.code != "break.orphan-opener"


def test_a_lead_in_mark_alone_at_the_top_of_a_page_is_named():
    """It cannot move again without emitting an empty page: the state must be named."""
    capacity = A4.capacity(2)
    items = [
        Item(0, "paragraph", capacity + 1, lines=40, text="A block taller than the page."),
        Item(1, "heading", 40.0, lines=1, text="Following", keep_with_next=True),
        Item(2, "paragraph", capacity + 1, lines=40, text="The section it introduces."),
    ]
    fit = paginate(items, A4)
    placed = [page.blocks for page in fit.pages]
    assert (1,) in placed, "the mark is placed somewhere"
    assert "page.orphan-opener" in [finding.code for finding in fit.findings]
    orphan = next(f for f in fit.findings if f.code == "page.orphan-opener")
    assert orphan.params["block"] == 1
    assert orphan.params["next"] == 2
