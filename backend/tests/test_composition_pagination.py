"""S1c: measured pagination — the page box, capacity breaks, and explicit fallbacks.

Written after `geometry.py` and `pagination.py` existed, so these tests assert the
*integration*: that the contract breaks pages by capacity, that the plan carries the
geometry the renderer uses, and that a block that cannot fit is recorded rather than
clipped. The first run of this file is the red step: none of that was wired.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import build_intent, emission_ledger, surface_plan
from app.composition.intent.contract import reconciled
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
    # The box's own fields, unchanged. `geometry` also states the reserve table + its stance.
    assert plan["geometry"].items() >= A4.as_dict().items()
    assert surface_plan(contract, shape="phone")["geometry"].items() >= PHONE.as_dict().items()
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
    # 844 - 12 - 12 - 61.0 (the page head, two rows since the title stops truncating) - 75.9 (the
    # folio and its margin) = 683.1. The earlier 715 counted a one-line 29.4px head; the title
    # needs the second row (measured 2026-11-10), and the box carries it.
    assert round(PHONE.content_h) == 683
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
    assert [row.block for row in emission_ledger(build_intent(source)).reading] == list(range(40))
    for shape in ("a4", "phone"):
        # One contract per shape: a page is cut in its own box, and reconciling an A4 contract
        # against a phone plan named blocks "missing" that the phone had printed (TASK-DK0326).
        contract = build_intent(source, shape=shape)
        assert reconciled(contract, plan=surface_plan(contract, shape=shape)) == []


def test_the_tracked_fixture_paginates_without_findings_on_both_shapes():
    material_json = json.loads(
        (ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json").read_text()
    )
    for shape in ("a4", "phone"):
        contract = build_intent(material_json, shape=shape)
        # A recorded outcome is not a defect. One list decides which is which (`report.py`),
        # so a new check cannot be added here and quietly allowed there.
        allowed = RECORDED_CODES
        assert not [f.code for f in contract.findings if f.code not in allowed]
        assert reconciled(contract, plan=surface_plan(contract, shape=shape)) == []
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


# --- A paragraph may continue, but only as a recorded continuation -----------
#
# The owner's call (item 4, round 2): a paragraph that does not fit may be continued across the
# page break instead of moving whole. Four rules make that safe, and each has a test here:
#   * split at a line boundary, with at least two lines on each side;
#   * never split a paragraph of four lines or fewer (2/2 reads as a mistake);
#   * a one-line remainder is never allowed — the paragraph moves whole;
#   * a paragraph taller than a whole page is not sliced: it prints alone and is named.


def test_a_paragraph_that_does_not_fit_continues_with_a_record():
    # Page 1 carries the larger furniture reserve, so the split happens against `capacity(1)`.
    capacity = A4.capacity(1)
    line = A4.line_px
    # A page with exactly four lines left, and a ten-line paragraph behind it.
    filler = capacity - 4 * line
    items = [
        Item(0, "paragraph", filler, lines=30),
        Item(1, "paragraph", 10 * line + A4.para_gap, lines=10),
    ]
    fit = paginate(items, A4, max_pages=10)

    assert [page.blocks for page in fit.pages] == [(0, 1), (1,)], (
        "the block prints on both pages: the first four lines, then the rest"
    )
    record = [finding for finding in fit.findings if finding.code == "paragraph.continued"]
    assert len(record) == 1, "one continuation, recorded once"
    assert record[0].params == {
        "block": 1,
        "from_page": 1,
        "to_page": 2,
        "lines_before": 4,
        "lines_after": 6,
        "split_after_lines": 4,
        "height_px": round(4 * line, 1),
    }
    assert fit.pages[0].reason.code == "break.paragraph-continued", (
        "the page that left the paragraph says why it stopped"
    )
    assert fit.pages[0].used_px <= capacity


def test_a_one_line_remainder_moves_the_cut_not_the_block():
    """A paragraph one line too tall: the cut moves, so the block continues (supersedes
    `test_a_one_line_remainder_moves_the_paragraph_whole`).

    Eight lines, not five: `SPLIT_MIN_PARAGRAPH_LINES` (7) is newer than this fixture and a
    five-line paragraph is never split at all, so the shape of room is seven lines and the
    clamp — never leave one line over — is what the numbers below state (TASK-DK0326).
    """
    capacity = A4.capacity(1)
    line = A4.line_px
    filler = capacity - 7 * line
    items = [
        Item(0, "paragraph", filler, lines=30),
        # Eight lines against seven lines of room: keeping seven would leave a single line over.
        Item(1, "paragraph", 8 * line + A4.para_gap, lines=8),
    ]
    fit = paginate(items, A4, max_pages=10)

    assert [page.blocks for page in fit.pages] == [(0, 1), (1,)], "the cut moves, not the block"
    (record,) = [f for f in fit.findings if f.code == "paragraph.continued"]
    assert record.params["lines_before"] == 6, "two lines stay for the next page, never one"
    assert record.params["lines_after"] == 2
    assert fit.pages[0].reason.code == "break.paragraph-continued"


def test_a_short_paragraph_is_never_split():
    """A four-line paragraph in one line of room moves whole: 2/2 reads as a mistake."""
    capacity = A4.capacity(1)
    line = A4.line_px
    items = [
        Item(0, "paragraph", capacity - line, lines=30),
        Item(1, "paragraph", 4 * line + A4.para_gap, lines=4),
    ]
    fit = paginate(items, A4, max_pages=10)
    assert [page.blocks for page in fit.pages] == [(0,), (1,)]
    assert not [f for f in fit.findings if f.code == "paragraph.continued"]


def test_a_paragraph_taller_than_a_page_is_named_not_sliced():
    """A held limit: it prints alone on its own page and the record names the block."""
    items = [
        Item(0, "paragraph", 200, lines=7),
        Item(1, "paragraph", A4.capacity(2) + 400, lines=60),
        Item(2, "paragraph", 100, lines=3),
    ]
    fit = paginate(items, A4, max_pages=10)
    assert [page.blocks for page in fit.pages] == [(0,), (1,), (2,)]
    assert not [f for f in fit.findings if f.code == "paragraph.continued"], (
        "a paragraph taller than a page is not sliced: the limit is named"
    )
    overflow = [f for f in fit.findings if f.code == "pagination.block-overflows"]
    assert [f.params["block"] for f in overflow] == [1]


# --- The drawn page is the witness for the split -----------------------------
#
# "At least two lines on each side" and "no indent, no cap on the second half" are facts about
# the render, not about the plan that asked for them: the check reads the drawn pieces.


def drawn_pages(rows_by_page):
    return {
        "pages": [
            {"id": f"page-{number}", "blocks": rows}
            for number, rows in sorted(rows_by_page.items())
        ]
    }


def plan_pages(rows_by_page):
    """The plan's side of the same pages: which piece the plan said prints where."""
    return {
        "pages": [
            {
                "number": number,
                "regions": [
                    {
                        "blocks": {
                            "body": [
                                {
                                    "block": row["block"],
                                    "kind": "paragraph",
                                    "part": {"index": row["part"], "of": 2},
                                }
                                for row in rows
                            ]
                        }
                    }
                ],
            }
            for number, rows in sorted(rows_by_page.items())
        ]
    }


def piece(block, part, lines, *, indent=0.0, start=False):
    return {
        "block": block,
        "kind": "paragraph",
        "part": part,
        "lines": lines,
        "indent_px": indent,
        "starts_paragraph": start,
    }


def test_a_recorded_continuation_with_two_lines_each_side_is_accepted():
    from app.composition.intent.report import continuation_findings

    rows = {1: [piece(1, 1, 4)], 2: [piece(1, 2, 3)]}
    assert continuation_findings(plan_pages(rows), drawn_pages(rows)) == []


def test_a_one_line_half_is_refused_on_either_side():
    from app.composition.intent.report import continuation_findings

    before_rows = {1: [piece(1, 1, 1)], 2: [piece(1, 2, 5)]}
    before = continuation_findings(plan_pages(before_rows), drawn_pages(before_rows))
    assert [f.code for f in before] == ["page.continuation-too-short"]
    assert before[0].params["side"] == "before"
    after_rows = {1: [piece(1, 1, 5)], 2: [piece(1, 2, 1)]}
    after = continuation_findings(plan_pages(after_rows), drawn_pages(after_rows))
    assert [f.code for f in after] == ["page.continuation-too-short"]
    assert after[0].params["side"] == "after"


def test_the_second_half_opens_flush_and_without_a_cap():
    from app.composition.intent.report import continuation_findings

    indented_rows = {1: [piece(1, 1, 4)], 2: [piece(1, 2, 4, indent=19.8)]}
    indented = continuation_findings(plan_pages(indented_rows), drawn_pages(indented_rows))
    assert [f.code for f in indented] == ["page.continuation-indented"]
    capped_rows = {1: [piece(1, 1, 4)], 2: [piece(1, 2, 4, start=True)]}
    capped = continuation_findings(plan_pages(capped_rows), drawn_pages(capped_rows))
    assert [f.code for f in capped] == ["page.continuation-capped"]


def test_a_continuation_with_a_page_between_its_halves_is_refused():
    from app.composition.intent.report import continuation_findings

    rows = {1: [piece(1, 1, 4)], 3: [piece(1, 2, 4)]}
    findings = continuation_findings(plan_pages(rows), drawn_pages(rows))
    assert [f.code for f in findings] == ["page.continuation-gap"]
    assert findings[0].params["from_page"] == 1
    assert findings[0].params["to_page"] == 3


def test_a_record_that_names_a_page_is_renamed_with_it():
    """Class 2: a record can name a page the artifact does not print.

    `image-heavy` phone recorded a continuation 16 -> 17 that printed on 18 -> 19, because a page
    boundary split two pages ahead of it and nothing renamed the record. The plan then looked for
    the paragraph on pages it was not on, and the ledger reported a duplicate.
    """
    from app.composition.intent.pagination import renumbered
    from app.composition.intent.terms import Finding

    findings = (
        Finding("paragraph.continued", {"block": 4, "from_page": 16, "to_page": 17}),
        Finding("pagination.picture-deferred", {"block": 9, "from_page": 3, "to_page": 4}),
        Finding("page.thin", {"page": 5, "blocks": [7]}),
    )
    renamed = renumbered(findings, {16: 18, 17: 19, 3: 3, 4: 5, 5: 7})
    # A continuation's pair is resolved against the pages its block prints on, not shifted with a
    # number: a boundary split can move one half without the other. So this record is left for
    # `relocated`, and the other two are renamed here.
    assert renamed[0].params == {"block": 4, "from_page": 16, "to_page": 17}
    assert renamed[1].params == {"block": 9, "from_page": 3, "to_page": 5}
    assert renamed[2].params["page"] == 7
    assert renamed[0].code == "paragraph.continued", "the code says what happened, not where"


def test_a_continuation_record_names_the_pages_the_paragraph_prints_on():
    """The record and the plan agree: class 2, from the other side.

    For every recorded continuation, the block prints on exactly the two pages the record names,
    in order, and nowhere else. This is the assertion that catches a record left behind by a page
    boundary split or a fold.
    """
    from app.composition.intent.pagination import SPLIT_MIN_LINES

    long_text = " ".join(f"word{n}" for n in range(120))
    fixture = material(
        [
            paragraph(long_text),
            paragraph(long_text.replace("word", "term")),
            paragraph(long_text.replace("word", "item")),
            paragraph(long_text.replace("word", "token")),
        ]
    )
    for shape in ("a4", "phone"):
        contract = build_intent(fixture, shape=shape)
        plan = surface_plan(contract, shape=shape)
        printed: dict[int, list[int]] = {}
        for page in plan["pages"]:
            for region in page.get("regions") or ():
                for row in region.get("blocks", {}).get("body") or ():
                    printed.setdefault(row["block"], []).append(page["number"])
        for finding in contract.findings:
            if finding.code != "paragraph.continued":
                continue
            block = finding.params["block"]
            pages = printed[block]
            assert pages == [finding.params["from_page"], finding.params["to_page"]], (
                f"{shape}: block {block} prints on {pages}, the record names "
                f"{[finding.params['from_page'], finding.params['to_page']]}"
            )
            assert finding.params["lines_before"] >= SPLIT_MIN_LINES
            assert finding.params["lines_after"] >= SPLIT_MIN_LINES


def test_a_continuation_pair_is_resolved_against_the_pages_its_block_prints_on():
    """Class 2 from the other side: the record follows the block, not the page number.

    `image-heavy` A4 straddled a story boundary on page 8; the paragraph's first half moved to 9
    and the record still said 8 -> 11, so the plan could not find the paragraph on the page it
    named and the ledger reported a duplicate.
    """
    from app.composition.intent.pagination import Fitted, relocated
    from app.composition.intent.terms import Finding, Reason

    pages = (
        Fitted(1, (0, 1), 100.0, 0.0, Reason("break", "break.capacity", {})),
        Fitted(2, (2,), 100.0, 0.0, Reason("break", "break.capacity", {})),
        Fitted(3, (2, 3), 100.0, 0.0, Reason("break", "break.capacity", {})),
    )
    findings = (Finding("paragraph.continued", {"block": 2, "from_page": 1, "to_page": 2}),)
    moved = relocated(findings, pages)
    assert moved[0].params["from_page"] == 2
    assert moved[0].params["to_page"] == 3
    # A record whose block prints on one page only is **withdrawn**: the halves were re-joined, so
    # there is no continuation to state (TASK-DK0317 — supersedes "left as written, for the check
    # to refuse", which named a page that does not hold the block). Three pages is still a defect
    # and is left for the check.
    assert relocated((Finding("paragraph.continued", {"block": 0, "from": 1}),), pages) == ()
