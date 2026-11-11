"""S1d: the reopened S1c findings, each as the case that used to fail.

1. pagination could loop forever (a heading at the top of an empty page);
2. the image shrink was recorded but never applied by the surface;
3. every overflow was given the same cause, whether or not the evidence showed it;
4. three design answers: the front page must give the reader a start, a figure must carry
   its own meaning, and orientation must name the destination without repeating itself.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import Figure, build_intent, surface_plan
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, paginate
from app.composition.intent.report import diagnose_overflow

ROOT = Path(__file__).resolve().parents[2]


# 1. Pagination must make progress -------------------------------------------


def test_a_heading_that_cannot_fit_beside_its_block_still_finishes():
    capacity = A4.capacity(2)
    items = [
        Item(0, "heading", 100, lines=1),
        Item(1, "paragraph", 700, lines=26),
        Item(2, "paragraph", 50, lines=3),
    ]
    fit = paginate(items, A4, max_pages=10)

    placed = [block for page in fit.pages for block in page.blocks]
    assert placed == [0, 1, 2], "every block is placed exactly once"
    assert all(page.blocks for page in fit.pages), "no empty page is ever emitted"
    codes = [finding.code for finding in fit.findings]
    assert "pagination.heading-orphaned" in codes
    assert "pagination.no-progress" not in codes
    assert fit.pages[0].reason.code == "break.heading-alone"
    assert capacity > 0


def test_a_heading_followed_by_an_oversized_block_still_finishes():
    items = [
        Item(0, "heading", 100, lines=1),
        Item(1, "paragraph", A4.capacity(2) * 2, lines=60),
    ]
    fit = paginate(items, A4, max_pages=10)

    assert [page.blocks for page in fit.pages] == [(0,), (1,)]
    codes = sorted(f.code for f in fit.findings)
    assert "pagination.heading-orphaned" in codes
    assert "pagination.block-overflows" in codes
    assert "pagination.no-progress" not in codes


def test_pagination_refuses_rather_than_looping_when_it_cannot_advance():
    # A step budget is a guard, not a plan: if it trips, the caller hears about it.
    items = [Item(index, "paragraph", 10, lines=1) for index in range(400)]
    fit = paginate(items, A4, max_pages=3)
    assert len(fit.pages) <= 3
    assert any(f.code == "pagination.budget-exhausted" for f in fit.findings)


# 2. The image shrink is applied, not just recorded --------------------------


def shrunk_material():
    body = [
        {"kind": "image", "url": "https://example.invalid/tall.png"},
        *[
            {
                "kind": "paragraph",
                "text": f"Paragraph {n}: enough words to take a line or two here.",
            }
            for n in range(20)
        ],
    ]
    return {
        "schema": 1,
        "name": "shrunk",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A tall picture",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/x",
                "body": body,
                "image": None,
            }
        ],
    }


# The picture rules moved to `test_composition_pictures.py` when the owner decided that a
# picture is content: one drawing path, a computed legibility floor, a declared box the
# browser is measured against, and deferral when the floor does not fit. The tests that stood
# here asserted the old shape (a `max_height_px` ceiling and a plate that could crop), and two
# homes for one rule is how the plate's planned height came to be ignored.


# 3. Overflow causes are diagnosed, not asserted -----------------------------


def test_an_overflow_with_a_device_on_the_page_names_the_device():
    plan_page = {
        "number": 2,
        "used_px": 700.0,
        "regions": [
            {"role": "stat", "value": "42 states", "clause": "…"},
            {
                "role": "continuation",
                "blocks": {"body": [{"block": 3, "kind": "paragraph", "height_px": 400}]},
            },
        ],
    }
    drawn_page = {
        "number": 2,
        "height": 1200,
        "blocks": [{"block": 3, "kind": "paragraph", "height": 400}],
    }
    cause, evidence = diagnose_overflow(plan_page, drawn_page, A4)
    assert cause == "device-furniture"
    assert evidence["devices"] == ["stat"]


def test_an_overflow_without_a_device_is_not_blamed_on_one():
    plan_page = {
        "number": 7,
        # The plan itself over-filled the page: no device to blame, and the planned use is not
        # within capacity, so the box arithmetic is not the story either.
        "used_px": 900.0,
        "regions": [
            {
                "role": "continuation",
                "blocks": {"body": [{"block": 30, "kind": "paragraph", "height_px": 500}]},
            },
        ],
    }
    drawn_page = {
        "number": 7,
        "height": 1160,
        "blocks": [{"block": 30, "kind": "paragraph", "height": 500}],
    }
    cause, evidence = diagnose_overflow(plan_page, drawn_page, A4)
    assert cause == "unknown", "no device, no oversized block: the evidence does not say"
    assert evidence["devices"] == []
    assert evidence["over_px"] == round(1160 - A4.page_h, 1)


def test_a_block_taller_than_the_box_is_named_as_the_cause():
    plan_page = {
        "number": 3,
        "used_px": 1000.0,
        "regions": [{"role": "continuation", "blocks": {"body": []}}],
    }
    drawn_page = {
        "number": 3,
        "height": 1400,
        "blocks": [{"block": 9, "kind": "paragraph", "height": 1200}],
    }
    cause, _ = diagnose_overflow(plan_page, drawn_page, A4)
    assert cause == "block-taller-than-box"


# 4a. The front page gives the reader a start --------------------------------


def test_the_front_page_carries_at_least_eight_lines_of_body():
    material = shrunk_material()
    contract = build_intent(material, shape="a4")
    first = contract.pages[0]
    span = first.ranges[0]
    body_lines = sum(
        max(1, round(contract.heights[index] / A4.line_px))
        for index in range(span.start, span.end)
        if index != 0
    )
    assert body_lines >= 8, f"front page has only {body_lines} body lines"


def test_a_front_page_that_cannot_reach_eight_lines_records_it():
    material = {
        "schema": 1,
        "name": "thin",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "One line",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/x",
                "body": [{"kind": "paragraph", "text": "A single short paragraph."}],
                "image": None,
            }
        ],
    }
    contract = build_intent(material)
    assert any(f.code == "pagination.front-short" for f in contract.findings)


# 4b. The figure carries its own meaning -------------------------------------


def figure_of(sentence: str):
    material = {
        "schema": 1,
        "name": "figure",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A number",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/x",
                "body": [
                    {"kind": "paragraph", "text": sentence},
                    *[
                        {"kind": "paragraph", "text": "Filler: more text for the measure."}
                        for _ in range(16)
                    ],
                ],
                "image": None,
            }
        ],
    }
    return build_intent(material).devices["figure"]


def test_a_figure_carries_its_noun_so_the_reader_need_not_decode_it():
    figure = figure_of("And 42 states led by New York are investigating the company this month.")
    assert figure.used is True
    assert isinstance(figure.payload, Figure)
    assert figure.payload.value == "42 states"
    assert figure.reason.params["salience"] == "noun-with-clause"


def test_a_bare_number_without_its_meaning_is_withheld():
    figure = figure_of("The company was mentioned 42 times in the filing that nobody read.")
    assert figure.used is False
    assert figure.reason.code == "figure.withheld"
    assert figure.reason.params["why"] in {"no-meaning", "no-context"}


# 4c. Orientation names the destination --------------------------------------


def test_the_page_orients_with_the_story_title_not_a_generic_role():
    contract = build_intent(shrunk_material())
    plan = surface_plan(contract)
    reading = [page for page in plan["pages"] if page.get("role") == "reading"]
    assert reading
    assert reading[0]["running_title"] == "A tall picture"
    assert reading[0]["section"] == "The Harbour Gazette"


def test_a_continuation_names_where_it_goes_and_the_last_segment_does_not():
    contract = build_intent(shrunk_material())
    plan = surface_plan(contract, shape="a4")
    content = [page for page in plan["pages"] if page.get("role") in ("front", "reading")]
    assert content[-1]["jump_out"] is None, "no continuation cue on the final segment"
    for page in content[:-1]:
        assert page["jump_out"] == f"Continued on A{page['number'] + 1}"
    assert content[1]["jump_in"] == "continued from A1"


def test_only_the_page_states_a_cue_so_a_reader_actually_meets_it():
    """`jump_out` had two authors: the plan wrote the page, the renderer read a region.

    A region field nothing wrote meant 0 `.jump` elements in every snapshot while every page
    that ended mid-story was planned to print one. One author now: the page.
    """
    plan = surface_plan(build_intent(shrunk_material()), shape="a4")
    regions = [region for page in plan["pages"] for region in page.get("regions") or ()]
    assert regions, "the plan has regions to check"
    for region in regions:
        assert "jump_out" not in region and "jump" not in region, (
            "a region does not carry a page's cue: that is the second author"
        )
    content = [page for page in plan["pages"] if page.get("role") in ("front", "reading")]
    assert any(page.get("jump_out") for page in content)


def drawn_page(page, *, cue_in="head", cue_in_top=10.0):
    """One page as the probe reports it: the cue's text, the region it prints in, and its box."""
    return {
        "id": f"page-{page['number']}",
        # The blocks the page prints. The out-cue's target is a block, and it is checked against
        # the blocks the *destination* page prints, so a drawn page has to state them.
        "blocks": [
            {"block": row["block"]}
            for region in page.get("regions") or ()
            for row in region["blocks"]["body"]
        ],
        "jump": page.get("jump_out"),
        "jump_in": page.get("jump_in"),
        "folio": f"{page['folio']['label']} / {page['folio']['of']}",
        "cues": {
            "in": {
                "text": page.get("jump_in"),
                "inside": cue_in,
                "box": {"top": cue_in_top, "bottom": cue_in_top + 22.0},
            }
            if page.get("jump_in")
            else None,
            "out": {
                "text": page.get("jump_out"),
                "inside": "folio",
                "box": {"top": 910.0, "bottom": 930.0},
                "block": page.get("jump_out_block"),
            }
            if page.get("jump_out")
            else None,
            "head": {"top": 10.0, "bottom": 40.0},
            "folio_box": {"top": 905.0, "bottom": 935.0},
            "first_block": {"top": 60.0},
            "last_block": {"bottom": 900.0},
        },
    }


def test_a_page_that_ends_mid_story_prints_its_cue_and_the_snapshot_says_so():
    """The plan states the cue; only the drawn page can show that it printed."""
    from app.composition.intent.report import cue_findings

    plan = surface_plan(build_intent(shrunk_material()), shape="a4")
    pages = [drawn_page(page) for page in plan["pages"]]
    assert cue_findings(plan, {"pages": pages}) == [], "every cue the plan states is printed"
    # The defect, put back: the page planned a cue and the drawn page has none.
    blind = [dict(page, jump=None) for page in pages]
    refused = cue_findings(plan, {"pages": blind})
    assert [finding.code for finding in refused] == ["page.jump-missing"] * len(refused)
    assert refused[0].params["page"] == 1
    assert refused[0].params["cue"].startswith("Continued on")


def test_the_incoming_cue_prints_above_the_first_body_block():
    """The invariant both placements share, read from the drawn box — never from the string.

    The defect the owner saw: `long-read` A4 p6 printed "CONTINUED FROM A5" in the folio, beside
    "CONTINUED ON A8", so the cue that names where the reader came from read as if it pointed
    away. A test that greps the cue text passes while that is true.
    """
    from app.composition.intent.report import cue_findings

    plan = surface_plan(build_intent(shrunk_material()), shape="a4")
    cued = [page for page in plan["pages"] if page.get("jump_in")]
    assert cued, "the fixture spans a page break"

    # The measured defect, put back: the incoming cue is drawn at the foot, below the last block.
    moved = [
        drawn_page(page, cue_in="folio", cue_in_top=920.0)
        if page.get("jump_in")
        else drawn_page(page)
        for page in plan["pages"]
    ]
    refused = cue_findings(plan, {"pages": moved})
    assert [finding.code for finding in refused] == ["page.cue-misplaced"] * len(cued)
    assert refused[0].params["where"] == "in"
    assert refused[0].params["prints_in"] == "folio"

    # And a cue inside the head band but drawn under the text is the same defect: the check reads
    # the box as well as the region, because a cue can be in the right element and the wrong place.
    under = [
        drawn_page(page, cue_in="head", cue_in_top=500.0)
        if page.get("jump_in")
        else drawn_page(page)
        for page in plan["pages"]
    ]
    refused = cue_findings(plan, {"pages": under})
    assert [finding.code for finding in refused] == ["page.cue-misplaced"] * len(cued)
    assert refused[0].params["cue_top"] == 500.0
    assert refused[0].params["first_block_top"] == 60.0

    # Either placement is accepted, because the invariant is "above the first block" and the phone
    # satisfies it on its own line inside the column.
    column = [
        drawn_page(page, cue_in="column", cue_in_top=45.0)
        if page.get("jump_in")
        else drawn_page(page)
        for page in plan["pages"]
    ]
    assert cue_findings(plan, {"pages": column}) == []

    # A drawn page with no box is not evidence, and that is said rather than passed.
    blind = [dict(drawn_page(page), cues=None) for page in plan["pages"]]
    codes = [finding.code for finding in cue_findings(plan, {"pages": blind})]
    assert "page.cue-unmeasured" in codes


def test_a_cue_quotes_the_label_the_destination_page_prints():
    """One function spells a page's number, and the folio and the cue both read it.

    The phone folio printed "1 / 16" while the cue said "continued on S2", so the destination
    the reader was sent to carried no "S2" anywhere on it. This reads both sides back from the
    plan at both widths, front and continuation: it fails if either side is spelled in a second
    place, and it fails on a bare number where the folio prints a signature.
    """
    for shape, prefix in (("a4", "A"), ("phone", "S")):
        plan = surface_plan(build_intent(shrunk_material(), shape=shape), shape=shape)
        pages = {row["number"]: row for row in plan["pages"]}
        cued_out = cued_in = 0
        for number, row in pages.items():
            assert row["folio"] == {
                "label": f"{prefix}{number}",
                "of": str(len(plan["pages"])),
            }, f"{shape} page {number} prints its own label, with its signature"
            if row.get("jump_out"):
                cued_out += 1
                assert row["jump_out"].endswith(pages[number + 1]["folio"]["label"]), (
                    f"{shape} page {number}: '{row['jump_out']}' names a label the destination "
                    f"prints as '{pages[number + 1]['folio']['label']}'"
                )
            if row.get("jump_in"):
                cued_in += 1
                assert row["jump_in"].endswith(pages[number - 1]["folio"]["label"]), (
                    f"{shape} page {number}: '{row['jump_in']}' names a label the page it came "
                    f"from prints as '{pages[number - 1]['folio']['label']}'"
                )
        assert cued_out and cued_in, f"{shape}: the fixture spans a page break both ways"
        assert pages[1].get("jump_out"), "the front page quotes the page it continues on"


def test_the_cue_check_resolves_its_label_on_the_destination_page():
    """The defect this fixes: a cue names a page by a label that page does not print.

    Both directions are refused, and so is a bare number where the folio prints a signature —
    the phone's folio prints S3, so "continued on 3" sends the reader looking for a label that
    is not on the page they arrive at either.
    """
    from app.composition.intent.report import cue_findings

    plan = surface_plan(build_intent(shrunk_material(), shape="phone"), shape="phone")

    def drawn(mutate=None):
        rows = [drawn_page(page, cue_in="column", cue_in_top=45.0) for page in plan["pages"]]
        if mutate:
            mutate(rows)
        return {"pages": rows}

    assert cue_findings(plan, drawn()) == [], "S3 in the cue, S3 in the destination folio"

    def folio_without_signature(rows):
        # The measured defect: the folio printed "3 / 12" while the cue said "S3".
        for row in rows:
            label, _, rest = row["folio"].partition(" / ")
            row["folio"] = f"{label.lstrip('S')} / {rest}"

    refused = [f.code for f in cue_findings(plan, drawn(folio_without_signature))]
    assert refused.count("page.cue-destination-mismatch") >= 2, (
        "both directions are refused: the outgoing cue and the incoming one"
    )

    def cue_without_signature(rows):
        for row in rows:
            for key in ("jump", "jump_in"):
                if row.get(key):
                    head, _, label = row[key].rpartition(" ")
                    row[key] = f"{head} {label.lstrip('S')}"

    refused = [f.code for f in cue_findings(plan, drawn(cue_without_signature))]
    assert "page.cue-destination-mismatch" in refused, (
        "a bare number is not the label the folio prints"
    )

    def no_folio(rows):
        for row in rows:
            row["folio"] = None

    refused = [f.code for f in cue_findings(plan, drawn(no_folio))]
    assert "page.cue-destination-unmeasured" in refused, (
        "without a drawn folio the label cannot be resolved, and that is said, not passed"
    )


# 4d. A phone page is not left mostly empty ----------------------------------


def test_a_page_that_would_hold_one_short_line_is_rebalanced():
    material = {
        "schema": 1,
        "name": "balanced",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "Balance",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/x",
                "body": [
                    *[
                        {"kind": "paragraph", "text": f"Paragraph {n}: " + "word " * 60}
                        for n in range(6)
                    ],
                    {"kind": "paragraph", "text": "The last line."},
                ],
                "image": None,
            }
        ],
    }
    contract = build_intent(material, shape="phone")
    content = [page for page in contract.pages if page.role != "close"]
    last = content[-1]
    from app.composition.intent.geometry import PHONE

    lines = max(1, round(last.used_px / PHONE.line_px))
    assert lines >= 2 or any(f.code == "pagination.short-page" for f in contract.findings)


# 5. A close page must spend or fold -----------------------------------------


def one_short_item():
    return {
        "schema": 1,
        "name": "one",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A short note",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/x",
                "body": [
                    {"kind": "paragraph", "text": "Two sentences only. Nothing more follows them."},
                ],
                "image": None,
            }
        ],
    }


def test_a_one_page_edition_has_no_close_page():
    contract = build_intent(one_short_item())
    content = [page for page in contract.pages if page.role != "close"]
    assert len(content) == 1
    assert [page.role for page in contract.pages] == ["front"], "the paper ends with the story"
    assert any(f.code == "close.folded" for f in contract.findings)
    assert not any(f.code == "close.spent" for f in contract.findings)


def test_a_multi_page_close_carries_something_and_says_what():
    contract = build_intent(shrunk_material())
    assert len([page for page in contract.pages if page.role != "close"]) > 1
    close = next((page for page in contract.pages if page.role == "close"), None)
    assert close is not None
    assert close.note is None, "no bordered box with one sentence announcing the end"
    spent = next(f for f in contract.findings if f.code == "close.spent")
    assert spent.params["carried"], "a close page says what it carried"
    plan = surface_plan(contract)
    drawn_close = next(page for page in plan["pages"] if page.get("role") == "close")
    assert any(drawn_close.get(key) for key in ("list", "counts", "archive")), (
        "the close page carries counts, held rows, or the archive — not an announcement"
    )


def test_the_surface_draws_no_empty_announcement_box():
    script = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_text()
    assert "This edition has one short item" not in script
    assert "page.note" not in script, (
        "the one-sentence box is gone; the surface has no such element"
    )


# 4c. The out-cue belongs to the material that continues (owner's Q19) --------------
#
# The old rule asked whether the page's *own* piece went on, so `long-read` A4 page 6 — which
# ends story A and starts story B, continuing on page 7 — printed only "continued from A5". The
# rule is now: a page prints an out-cue when any material on it continues on the next page, and
# the cue's destination is resolved from the block that continues.

def mixed_material(second_story_paragraphs: int):
    def paragraph(text):
        return {"kind": "paragraph", "text": text}

    def heading(text):
        return {"kind": "heading", "text": text}

    body = [
        paragraph(
            "Paragraph 0 of the first story, long enough to be a sentence of the piece. The tail "
            "of it says one thing at a time, which is all that the piece asks of it, and no more "
            "than that."
        ),
        paragraph("Paragraph 1, the tail of the first story."),
        {"kind": "image", "url": "https://cdn.example/images/cube-divider.png"},
        heading("Following"),
        heading("The second story"),
        *[
            paragraph(f"Paragraph {n} of the second story, long enough to be a sentence.")
            for n in range(second_story_paragraphs)
        ],
    ]
    # Block 2 is the publisher's divider: divider-shaped, so it is deleted wherever it appears
    # (Q24) and it takes no height on any page. The heights below are the material that prints.
    heights = {0: A4.capacity(1) - 120.0, 1: 60.0, 3: 40.0, 4: 40.0}
    for block in range(5, 5 + second_story_paragraphs):
        heights[block] = 150.0
    material = {
        "schema": 1,
        "name": "mixed",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }
    return build_intent(material, heights=heights, image_shapes={2: (600, 157)})


def test_a_mixed_page_names_both_cues_and_the_one_that_goes_on():
    """The first story ends and the second continues: an in-cue and an out-cue, both true."""
    contract = mixed_material(6)
    plan = surface_plan(contract)
    page = plan["pages"][1]
    assert len(contract.pages[1].identity) > 1, (
        "the fixture page prints the tail of one story and the start of another"
    )

    assert page["jump_in"] == "continued from A1", "the story it finishes came from page 1"
    assert page["jump_out"] == "Continued on A3", "the story it starts goes on to page 3"
    assert page["jump_out_block"] == 9, (
        "the destination is resolved from the block on page 3 that continues the second story"
    )


def test_a_mixed_page_whose_second_story_also_ends_prints_no_out_cue():
    """Nothing on the page goes on, so nothing is promised."""
    contract = mixed_material(1)
    plan = surface_plan(contract)
    page = plan["pages"][1]
    assert len(contract.pages[1].identity) > 1, "still a mixed page"
    assert page["jump_in"] == "continued from A1", "it finishes a story that came from page 1"
    assert page["jump_out"] is None, "and both stories end here"


def test_a_page_whose_only_continuing_material_is_its_own_story_prints_one_cue():
    contract = mixed_material(6)
    plan = surface_plan(contract)
    for row in (plan["pages"][0], plan["pages"][2]):
        assert row["jump_out"] or row["jump_in"], "each carries a cue"
        assert not (row["jump_out"] and row["jump_in"]), (
            "one story, one direction: a page never prints both cues for the same piece"
        )
    assert plan["pages"][0]["jump_out"] == "Continued on A2"
    assert plan["pages"][2]["jump_in"] == "continued from A2"
    assert plan["pages"][2]["jump_out"] is None, "the second story ends on the last content page"


def test_the_out_cue_states_the_block_that_continues_and_the_check_reads_it():
    """Q19 on the drawn page: the target is a block, and only the block can be checked.

    The mixed page's cue could name the right page and still be about the wrong material — the
    page it finishes or the story it starts. So the drawing states the block (`data-jump-block`)
    and the check compares it with the plan's, then with the blocks the destination prints.
    """
    from app.composition.intent.report import cue_findings

    contract = mixed_material(6)
    plan = surface_plan(contract)
    pages = [drawn_page(page) for page in plan["pages"]]

    assert cue_findings(plan, {"pages": pages}) == [], (
        "the cue states the block that continues, and that block prints on the page it names"
    )
    mixed = pages[1]
    out_cue = ((mixed.get("cues") or {}).get("out") or {})
    assert out_cue.get("block") == 9, "the second story's next block, on page 3"

    # The destination is resolved from the block: a cue drawn with another block's number is
    # refused even though its wording and its page are right.
    wrong = json.loads(json.dumps(pages))
    wrong[1]["cues"]["out"]["block"] = 5
    codes = [finding.code for finding in cue_findings(plan, {"pages": wrong})]
    assert codes == ["page.cue-target-mismatch"], codes
    assert cue_findings(plan, {"pages": wrong})[0].params["planned_block"] == 9

    # A block that does not print on the page the cue names: the promise is false.
    missing = json.loads(json.dumps(pages))
    missing[2]["blocks"] = [row for row in missing[2]["blocks"] if row["block"] != 9]
    codes = [finding.code for finding in cue_findings(plan, {"pages": missing})]
    assert codes == ["page.cue-target-missing"], codes

    # A drawing that states no block is not evidence either way, and says so.
    silent = json.loads(json.dumps(pages))
    silent[1]["cues"]["out"].pop("block")
    codes = [finding.code for finding in cue_findings(plan, {"pages": silent})]
    assert codes == ["page.cue-target-unstated"], codes
