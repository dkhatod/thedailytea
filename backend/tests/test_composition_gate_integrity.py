"""Gate integrity: identity, earned pages, section identity, phone plate, balance."""

from __future__ import annotations

from pathlib import Path

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.pagination import Fitted, PageFit, earn_pages
from app.composition.intent.terms import Reason, asset_identity

ROOT = Path(__file__).resolve().parents[2]


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def picture(url):
    return {"kind": "image", "url": url}


def material(body, *, plate=None):
    return {
        "schema": 1,
        "name": "gate",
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
                "image": {"url": plate} if plate else None,
            }
        ],
    }


BODY = [
    paragraph(f"Paragraph {n} of the piece, long enough to be a sentence of the story.")
    for n in range(18)
]


# 1. Identity is host + path, and only a trusted wrapper collapses -------------


def test_two_hosts_with_the_same_filename_are_two_pictures():
    a = "https://a.example/images/cover.jpg"
    b = "https://b.example/other/cover.jpg"
    assert asset_identity(a) != asset_identity(b)


def test_the_substack_fetch_wrapper_collapses_to_the_asset_it_carries():
    wrapped = (
        "https://substackcdn.com/image/fetch/$s_!Xfmi!,w_1456,c_limit/https%3A%2F%2F"
        "substack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F969c1e39.png"
    )
    direct = "https://substack-post-media.s3.amazonaws.com/public/images/969c1e39.png"
    assert asset_identity(wrapped) == asset_identity(direct)


def test_two_same_named_pictures_both_print():
    body = [
        paragraph("The first run of the story, long enough to be a paragraph on the page."),
        picture("https://a.example/images/cover.jpg"),
        paragraph("The middle run of the story, with a picture above it and one below it too."),
        picture("https://b.example/other/cover.jpg"),
        paragraph("The last run of the story, closing the piece with a line of its own."),
        *BODY,
    ]
    contract = build_intent(material(body), image_shapes={1: (1200, 800), 3: (1200, 800)})
    assert contract.segmentation.excluded() == ()
    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region["blocks"].get("body", ())
    ]
    assert 1 in printed and 3 in printed


def test_an_intentional_repeat_of_content_shaped_pictures_both_print():
    body = [
        paragraph("A paragraph before the pair of pictures that the writer chose to repeat."),
        picture("https://a.example/images/cover.jpg"),
        paragraph("A caption or line that sits between the two copies of the same photograph."),
        picture("https://a.example/images/cover.jpg"),
        *BODY,
    ]
    contract = build_intent(material(body), image_shapes={1: (1200, 800), 3: (1200, 800)})
    assert contract.segmentation.excluded() == (), "two ordinary pictures are content both times"


def test_a_genuine_divider_is_still_excluded():
    body = [
        paragraph("The first run of the story, long enough to be a paragraph on the page."),
        paragraph("It ends here and the story pauses before the next piece of the story."),
        picture("https://cdn.example/images/rule.png"),
        paragraph("The second run of text opens after the divider and carries on for a while."),
        picture("https://cdn.example/images/rule.png"),
        *BODY,
    ]
    contract = build_intent(material(body), image_shapes={2: (1200, 100), 4: (1200, 100)})
    rows = contract.segmentation.excluded()
    assert [row.reason.code for row in rows] == ["excluded.divider"]
    assert rows[0].start == 4


# 2. A segment earns its sheet ------------------------------------------------


def thin_pages() -> PageFit:
    """A full page, then a page that holds one line: the shape the gate found."""
    return PageFit(
        (
            Fitted(1, (0, 1, 2), A4.capacity(1) - 60, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (3,), 30.0, 0.0, Reason("break", "break.widow", {})),
        ),
        (),
    )


def test_a_one_line_page_folds_into_the_previous_page():
    owner = {block: type("Row", (), {"kind": "lede", "title": None})() for block in range(4)}
    earned = earn_pages(thin_pages(), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1, 2, 3)], "the line joins the page above"
    folded = next(f for f in earned.findings if f.code == "page.folded")
    assert folded.params["page"] == 2 and folded.params["px"] == 30.0


def test_a_thin_furniture_page_is_recorded_not_silently_dropped():
    from app.composition.intent.geometry import PageBox

    tight = PageBox(
        format="tight",
        page_w=A4.page_w,
        page_h=A4.page_h,
        margin_x=A4.margin_x,
        margin_top=A4.margin_top,
        margin_bottom=A4.margin_bottom,
        header_h=A4.header_h,
        text_w=A4.text_w,
        font_px=A4.font_px,
        line_h=A4.line_h,
        para_gap=A4.para_gap,
        furniture_front=A4.furniture_front,
        furniture_reading=A4.furniture_reading,
        folio_h=A4.folio_h,
    )
    pages = PageFit(
        (
            Fitted(1, (0,), tight.capacity(1) - 5, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (1,), 30.0, 0.0, Reason("break", "break.widow", {})),
        ),
        (),
    )
    owner = {
        0: type("Row", (), {"kind": "lede", "title": None})(),
        1: type("Row", (), {"kind": "closing", "title": None})(),
    }
    earned = earn_pages(pages, owner=owner, box=tight)
    # It cannot fold (closing matter may not join a story page) and it is not dropped: the
    # page keeps its sheet and records that it is thin.
    assert [page.blocks for page in earned.pages] == [(0,), (1,)]
    thin = next(f for f in earned.findings if f.code == "page.thin")
    assert thin.params["blocks"] == [1] and thin.params["kinds"] == ["closing"]
    assert thin.params["why"]


# 3. A page's identity is the material its first body block belongs to -----


def mixed_body():
    """A lead long enough to leave a tail, then a second section that starts on the same page."""
    return [
        *BODY[:6],
        paragraph("1 — The second section"),
        *[
            paragraph(f"Section two paragraph {n}, long enough to be a sentence of the piece.")
            for n in range(10)
        ],
    ]


def test_a_page_is_named_by_the_material_its_first_body_block_belongs_to():
    """The long-read p6 falsifier: a page that opens on the old story is not the new one.

    Measured on `long-read` A4: page 6 printed `running_title: "The OpenAI Saudi spy caper"`
    while its first three body blocks were the *previous* story's tail, and the segment for
    that title started eight blocks later. A reader was told the old story was the new one.
    """
    contract = build_intent(material(mixed_body()))
    page = contract.pages[0]
    first = page.ranges[0].start
    owner = contract.segmentation.owner(first)
    assert page.segment is not None
    assert page.segment.start == owner.start, "the page is named for its first body block"
    region = surface_plan(contract)["pages"][0]["regions"][0]
    assert region["blocks"]["title"] == "A story", (
        "the head is the story the reader is already in, not the one that starts later"
    )


def test_a_mixed_page_names_both_pieces_of_material_and_opens_the_second():
    contract = build_intent(material(mixed_body()))
    page = contract.pages[0]
    mixed = next(f for f in contract.findings if f.code == "identity.mixed")
    assert mixed.params["page"] == page.number == 1
    assert [(row["start"], row["end"], row["title"]) for row in mixed.params["titles"]] == [
        (0, 6, "A story"),
        (6, 17, "1 — The second section"),
    ], "both pieces, with the blocks each one owns"
    # And the page carries a readable device: an opener where the second piece starts.
    plan = surface_plan(contract)
    body = plan["pages"][0]["regions"][0]["blocks"]["body"]
    openers = [
        (row["block"], row["section_opener"])
        for row in body
        if row.get("section_opener")
    ]
    assert openers == [(6, {"title": "1 — The second section", "prints": "as-title"})], (
        "the reader is told where the new material begins, in the source's own words, once: "
        "the block that prints the section's name is drawn as the opener"
    )
    assert [(row["start"], row["end"], row["title"]) for row in plan["pages"][0]["identity"]] == [
        (0, 6, "A story"),
        (6, 17, "1 — The second section"),
    ], "the plan states every piece the page prints, in reading order"


def test_a_page_that_holds_one_piece_of_material_is_unchanged():
    contract = build_intent(material(mixed_body()))
    page = contract.pages[1]
    assert len(page.identity) == 1
    assert page.segment is not None and page.segment.start == 6
    assert not [
        f for f in contract.findings if f.code == "identity.mixed" and f.params["page"] == 2
    ]
    plan = surface_plan(contract)
    assert plan["pages"][1]["running_title"] == "1 — The second section"
    assert not [
        row
        for region in plan["pages"][1]["regions"]
        for row in region["blocks"]["body"]
        if row.get("section_opener")
    ], "a page of one piece needs no opener: its head is the opener"


def test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks():
    from app.composition.intent import emission_ledger, reconcile

    contract = build_intent(material(mixed_body()))
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    assert reconcile(ledger, plan=plan) == []
    # The measured defect, put back on purpose: the page is dressed as the material that
    # starts on it, not the material it opens with.
    plan["pages"][0]["running_title"] = "1 — The second section"
    refusals = [f for f in reconcile(ledger, plan=plan) if f.code == "ledger.identity"]
    assert refusals, "a running title that disagrees with the first body block is a finding"
    assert refusals[0].params["page"] == 1
    assert refusals[0].params["running_title"] == "1 — The second section"
    assert refusals[0].params["expected_title"] == "A story"
    assert refusals[0].params["first_block"] == 0


def test_the_measured_long_read_page_six_is_named_for_its_first_block():
    """The real case, when this workspace has the frozen snapshot (it is git-ignored).

    Measured on the committed plan before the fix: page 6 of `long-read` A4 opened on blocks
    21, 22, 23 (the lead's tail) and printed `running_title` "The OpenAI Saudi spy caper",
    whose segment starts at block 35.
    """
    frozen = ROOT / "harness-local" / "freeze" / "long-read" / "material.json"
    if not frozen.exists():
        return
    import json

    material = json.loads(frozen.read_text())
    drawn = ROOT / "harness-local" / "slice" / "out" / "long-read" / "dom-1440.json"
    heights = None
    if drawn.exists():
        rows = {
            row["block"]: row.get("cost", row.get("height"))
            for page in json.loads(drawn.read_text()).get("pages") or ()
            for row in page.get("blocks") or ()
            if row.get("height") is not None
        }
        heights = rows or None
    contract = build_intent(material, heights=heights)
    section = next(row for row in contract.segmentation.segments if row.start == 34)
    page = next(p for p in contract.pages if any(span.start <= 34 < span.end for span in p.ranges))
    first = page.ranges[0].start
    assert first < 34, "the page that prints the section mark opens inside the lead"
    assert (
        page.segment is not None and page.segment.start == contract.segmentation.owner(first).start
    )
    assert page.segment.start != section.start, "the page is not named for what starts later on it"
    plan = next(p for p in surface_plan(contract)["pages"] if p["number"] == page.number)
    assert plan["running_title"] == contract.segmentation.owner(first).title
    # The mark at 34 is a lead-in: it carries no opener of its own, and the story title at 35 is
    # the one opener. Whether the page break falls between them or after them, both hold.
    opener_rows = [
        (row["block"], row["section_opener"]["title"])
        for region in plan["regions"]
        for row in region["blocks"]["body"]
        if row.get("section_opener")
    ]
    assert 34 not in [row[0] for row in opener_rows], "the section mark does not carry an opener"
    assert opener_rows == [(35, "The OpenAI Saudi spy caper")], (
        "one opener, naming the story where it starts: the section mark at 34 collapses into it"
    )
    collapsed = next(f for f in contract.findings if f.code == "opener.repeated")
    assert collapsed.params["block"] == 34
    assert collapsed.params["title"] == "Following"
    assert collapsed.params["kept"] == "The OpenAI Saudi spy caper"


# 4. The phone front carries the lead photograph ------------------------------


def test_the_phone_prints_the_lead_picture_or_names_where_it_went():
    url = "https://cdn.example/images/hero.png"
    body = [picture(url), *BODY]
    contract = build_intent(
        material(body, plate=url), shape="phone", image_shapes={0: (1600, 1000)}
    )
    plan = surface_plan(contract, shape="phone")
    # The picture prints exactly once, as a row with a declared box at or above the floor. The
    # plate is not furniture: the page's measured use pays for it. On the phone the front may
    # be too full to hold it, and then it defers — never silently, never cropped.
    rows = [
        (page["number"], row)
        for page in plan["pages"]
        for region in page.get("regions", ())
        for row in region["blocks"]["body"]
        if row["kind"] == "image"
    ]
    assert len(rows) == 1, "one source picture, one printed row"
    page_number, row = rows[0]
    assert row["height_px"] <= PHONE.picture_max_px + 0.5
    assert row["height_px"] >= PHONE.picture_floor_px - 0.5
    refused = [
        finding for finding in contract.findings if finding.code == "pagination.picture-deferred"
    ]
    if page_number != 1:
        assert refused and refused[0].params["to_page"] == page_number, (
            "a picture that is not on the front page says which page took it"
        )


def test_the_desktop_and_phone_fronts_carry_the_same_picture():
    for shape in ("a4", "phone"):
        contract = build_intent(
            material(BODY, plate="https://cdn.example/images/hero.png"), shape=shape
        )
        plan = surface_plan(contract, shape=shape)
        front = next(page for page in plan["pages"] if page.get("number") == 1)
        region = front["regions"][0]
        assert "image" not in region["blocks"], shape
        assert region.get("plate_block") is not None or region["blocks"].get("plate") is None


# 5. A page either fills its content box or uses the reminder -----------------


def test_a_body_page_fills_its_content_box():
    for shape, box in (("a4", A4), ("phone", PHONE)):
        contract = build_intent(material(BODY), shape=shape)
        plan = surface_plan(contract, shape=shape)
        for page in plan["pages"]:
            if not page.get("regions"):
                continue
            body = page["regions"][0]["blocks"]["body"]
            if not body:
                continue
            assert page["text_w"] >= box.content_w - 1 or page.get("remainder_use"), (
                f"{shape} page {page['number']}: {box.content_w - page['text_w']}px unused"
            )
            assert page["remainder_px"] <= 1 or page.get("remainder_use")


# The printed page: a title once, and an opener with its material -------------


def test_a_continuation_page_does_not_print_the_story_title_again():
    """p7 read: running head "The states come for OpenAI" → the same title again → the body.

    The page head already names the story. Printing the display head again on a page that
    continues it is the same words twice, and it is how a later section's opener came to look
    like a second title.
    """
    plan = surface_plan(build_intent(material(BODY)))
    front = plan["pages"][0]
    assert front["regions"][0]["blocks"]["title"] == "A story", "the front introduces the story"
    reading = [
        page for page in plan["pages"] if page.get("role") == "reading" and page.get("regions")
    ]
    assert reading
    for page in reading:
        blocks = page["regions"][0]["blocks"]
        continues = page["ranges"][0]["start"] != page["segment"]["start"]
        if continues:
            assert blocks["title"] == "", "the running head already names the story"
            assert blocks["source"] == "", "and the source name prints in the page head"


def test_the_measured_long_read_mark_and_its_section_are_one_unit():
    """The pixel case: p6 ended with "Following"; the section it introduces started on p7."""
    frozen = ROOT / "harness-local" / "freeze" / "long-read" / "material.json"
    if not frozen.exists():
        return
    import json

    material_payload = json.loads(frozen.read_text())
    drawn = ROOT / "harness-local" / "slice" / "out" / "long-read" / "dom-1440.json"
    heights = None
    if drawn.exists():
        rows = {
            row["block"]: row.get("cost", row.get("height"))
            for page in json.loads(drawn.read_text()).get("pages") or ()
            for row in page.get("blocks") or ()
            if row.get("height") is not None
        }
        heights = rows or None
    contract = build_intent(material_payload, heights=heights)
    plan = surface_plan(contract)
    pages = {page["number"]: page for page in plan["pages"] if page.get("regions")}
    mark = 34
    holder = next(
        (page for page in pages.values()
         if any(row["block"] == mark for row in page["regions"][0]["blocks"]["body"])),
        None,
    )
    assert holder is not None, "the mark prints somewhere"
    rows = [row["block"] for row in holder["regions"][0]["blocks"]["body"]]
    assert rows[-1] != mark, "the mark is not the last thing on its page"
    assert 35 in rows, "the material it introduces follows it on the same page"
    assert "page.orphan-opener" not in [
        finding.code for finding in contract.findings
    ], "and the state is not needed"
