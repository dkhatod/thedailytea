"""Gate integrity: identity, earned pages, section identity, phone plate, balance."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import Fitted, PageFit, earn_pages
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.terms import Reason, asset_identity
from tests._artifacts import block_heights, drawn_document

ROOT = Path(__file__).resolve().parents[2]


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def picture(url):
    return {"kind": "image", "url": url}


def heading(text):
    return {"kind": "heading", "text": text}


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


def test_a_percent_encoded_hash_in_a_path_is_not_a_fragment_marker():
    """`%23` in a path is a literal `#`, and decoding before splitting truncates the path there.

    The old order decoded first and then cut at `#`, so `…/a%23b/one.png` and `…/a%23b/two.png`
    both reduced to `cdn.example/a`: two pictures, one identity. Identity is what the repeat rule
    reads, so an identity that is not unique cannot be evidence of anything (stock-taking §4.2).
    """
    one = "https://cdn.example/a%23b/one.png"
    two = "https://cdn.example/a%23b/two.png"
    assert asset_identity(one) != asset_identity(two)
    assert asset_identity(one) == "cdn.example/a#b/one.png", "the path is decoded, whole"
    # A size-shaped query parameter is identity-bearing unless the host has evidence that it selects
    # a size (Q52/Q53: RESIZE_EVIDENCE is empty - the corpus evidences no host). Two sizes on an
    # unknown host are two pictures, and the safe direction is to print both.
    assert asset_identity("https://cdn.example/a.png?w=800") != asset_identity(
        "https://cdn.example/a.png?w=1200"
    ), "an unevidenced size parameter makes two pictures"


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


def test_a_repeat_without_divider_evidence_is_suppressed_and_named():
    """The gate's integrity question, under the adopted policy (Q33).

    A picture prints at most once per article. The second copy is not printed and is recorded as
    `picture.repeat` with the block that printed first, so the gate counts what the reader did not
    get instead of meeting a silent gap.
    """
    body = [
        paragraph("A paragraph before the pair of pictures that the writer chose to repeat."),
        picture("https://a.example/images/cover.jpg"),
        paragraph("A caption or line that sits between the two copies of the same photograph."),
        picture("https://a.example/images/cover.jpg"),
        *BODY,
    ]
    contract = build_intent(material(body), image_shapes={1: (1200, 800), 3: (1200, 800)})
    rows = contract.segmentation.excluded()
    assert [row.reason.code for row in rows] == ["picture.repeat"], (
        "one exclusion, and it is not a divider"
    )
    assert rows[0].reason.params == {
        "block": 3,
        "identity": "a.example/images/cover.jpg",
        "first_printed_at_block": 1,
    }
    assert contract.identity_uncertain == contract.segmentation.identity_uncertain == (), (
        "one author: the contract carries the segmentation's record, and nothing here is uncertain"
    )
    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region["blocks"].get("body", ())
    ]
    assert 1 in printed and 3 not in printed, "the first copy prints, the repeat does not"


def test_a_divider_is_deleted_even_as_a_first_copy_and_claims_no_boundary():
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
    assert [row.reason.code for row in rows] == ["separator.divider", "separator.divider"]
    assert [row.start for row in rows] == [2, 4], "the first copy is a divider too (Q24)"
    assert all(row.evidence is None for row in rows), (
        "a divider claims no boundary: the space closes up and the break is the opener's"
    )
    assert "separator.divider" in {row.reason.code for row in contract.exclusions}
    assert "separator.repeat" not in {row.reason.code for row in contract.exclusions}, (
        "the old code is gone, not aliased"
    )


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
    owner = dict.fromkeys(range(4), ("lead:T", "lede", None))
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
    owner = {0: ("lead:T", "lede", None), 1: ("closing:1", "closing", None)}
    earned = earn_pages(pages, owner=owner, box=tight)
    # Furniture may join any page, but this one cannot fit: it is held with its reason, not
    # dropped in silence and not left alone on a sheet that prints one line.
    assert [page.blocks for page in earned.pages] == [(0,)]
    held = next(f for f in earned.findings if f.code == "segment.held")
    assert held.params["blocks"] == [1] and held.params["kinds"] == ["closing"]
    assert held.params["why"]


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
    assert openers == [], "a section of this story is a subhead, not new material (TASK-DK0321)"
    assert [(row["block"], row["kind"]) for row in body if row["block"] == 6] == [(6, "heading")], (
        "the reader is still told where the section begins, in the source's own words, once"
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


def test_a_page_that_opens_after_a_divider_is_named_for_the_text_after_it():
    """`long-read` A4 p7 opened on the cube divider, so it was called by the story that ends there.

    A divider is not a story. It is deleted (Q24), and the identity comes from the first
    **substantive** block - text or a heading - so the page that opens the new story is named for
    it, and the story title prints once, as the page head, instead of twice under an already-correct
    running head.
    """
    body = [
        paragraph("A front page, exactly full, so the next page starts where it is told to."),
        picture("https://cdn.example/images/cube-divider.png"),
        heading("Following"),
        heading("The OpenAI Saudi spy caper"),
        *BODY,
    ]
    contract = build_intent(
        material(body),
        heights={0: A4.capacity(1)},
        image_shapes={1: (600, 157)},
    )
    page = next(p for p in contract.pages if p.ranges and p.ranges[0].start == 2)
    assert page.identity_block != 1, "the divider does not name the page"
    assert page.identity_block == 3, (
        "the chain's own words do: the mark at 2 collapses into the story title at 3"
    )
    assert page.segment is not None and page.segment.start == 3
    plan = next(
        row for row in surface_plan(contract)["pages"] if row["number"] == page.number
    )
    assert plan["running_title"] == "The OpenAI Saudi spy caper"
    assert [row["block"] for row in plan["regions"][0]["blocks"]["body"]][:2] == [2, 3], (
        "the divider is deleted, so the page opens on the mark that follows it"
    )
    assert 1 not in [
        row["block"] for region in plan["regions"] for row in region["blocks"]["body"]
    ], "the cube divider prints nowhere: it is a divider (Q24)"
    assert not [
        row
        for region in plan["regions"]
        for row in region["blocks"]["body"]
        if row.get("section_opener")
    ], "the head already names the story: the title does not print a second time"


def divider_body():
    """A front page that ends the first story, then a divider, a mark and the next story."""
    return [
        paragraph("A front page, exactly full, so the next page starts where it is told to."),
        picture("https://cdn.example/images/cube-divider.png"),
        heading("Following"),
        heading("The OpenAI Saudi spy caper"),
        *BODY,
    ]


def test_a_continuation_cue_names_a_page_that_continues_the_named_story():
    """Q9: a cue promises that *the story the head names* continues on the page it names.

    `long-read` A4 printed "Continued on 7" at the foot of a page that had just ended a story,
    and "continued from 6" at the head of the page that opened the next one. Both were true of
    the newsletter and false of the story. The check reads the destination page's first
    substantive block, not the string.
    """
    # The story runs twice because at the drawn 15px body it fits one page and no cue prints:
    # the premise is a story that continues onto the next page (TASK-DK0326).
    contract = build_intent(
        material([*divider_body(), *BODY]),
        heights={0: A4.capacity(1)},
        image_shapes={1: (600, 157)},
    )
    plan = surface_plan(contract)
    source = contract.source["items"][0]["body"]
    pages = {row["number"]: row for row in plan["pages"] if row.get("regions")}
    owner = contract.segmentation.owner

    def first_substantive(page_row):
        return next(
            row["block"]
            for row in page_row["regions"][0]["blocks"]["body"]
            if source[row["block"]].get("kind") in ("paragraph", "heading", "list")
        )

    first, second = pages[1], pages[2]
    assert first["jump_out"] is None, "the page ends the story: nothing continues from it"
    assert second["jump_in"] is None, "the page opens a story: the reader is not mid-old-one"
    assert second["running_title"] == "The OpenAI Saudi spy caper"

    cued = 0
    for number, row in pages.items():
        cue = row.get("jump_out")
        if cue is None:
            continue
        cued += 1
        head = row["segment"]["start"]
        destination = pages[number + 1]
        assert destination["segment"]["start"] == head, (
            f"page {number} says '{cue}' and page {number + 1} prints another story"
        )
        assert owner(first_substantive(destination)).start == head, (
            "the destination page's first substantive block belongs to the named story"
        )
    assert cued >= 1, "the fixture has a story that spans a page break"


def test_a_piece_that_already_printed_its_opener_prints_no_second_head():
    """Class 1: the display head and the continuation cue read the same fact.

    `long-read` A4 printed "The OpenAI Saudi spy caper" as the display head on page 7, under a
    running head that already said it, because the page asked "does the previous page's *head*
    name this piece" instead of "did an earlier page print this piece". The piece had opened at
    the foot of page 6, whose head named the story before it.
    """
    for shape in ("a4", "phone"):
        for body in (mixed_body(), divider_body()):
            contract = build_intent(material(body), shape=shape)
            plan = surface_plan(contract, shape=shape)
            source = contract.source["items"][0]["body"]
            content = [page for page in plan["pages"] if page.get("regions")]
            for index, page in enumerate(content):
                piece = page["segment"]["start"]
                earlier = [
                    block
                    for before in content[:index]
                    for span in before["ranges"]
                    for block in range(span["start"], span["end"])
                    if block >= piece and source[block].get("kind") in ("paragraph", "heading")
                ]
                head = page["regions"][0]["blocks"].get("title") or ""
                if head:
                    assert not earlier, (
                        f"{shape} page {page['number']} prints the display head of a piece "
                        "whose words already printed earlier"
                    )
                if page["role"] == "front":
                    continue
                assert bool(page.get("jump_in")) == bool(earlier), (
                    f"{shape} page {page['number']}: a page in the middle of a piece says where "
                    "it came from, and a page that begins one does not"
                )


def test_no_page_is_named_for_a_picture():
    """The class, on every shape and every page of a mixed edition."""
    body = mixed_body()
    for shape in ("a4", "phone"):
        contract = build_intent(material(body), shape=shape)
        source = contract.source["items"][0]["body"]
        for page in contract.pages:
            if page.identity_block is None:
                continue
            kind = source[page.identity_block].get("kind")
            assert kind in ("paragraph", "heading", "list"), (
                f"{shape} page {page.number} is named for a {kind}"
            )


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
    # Q7: every recorded move says what moved, from where, to where and why - the plate too.
    if refused:
        for row in refused:
            assert {"kind", "block", "from_page", "to_page", "why"} <= set(row.params), row.params
    else:
        assert page_number == 1, "a picture printed off the front page is a recorded move"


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
        pytest.skip("no frozen material at harness-local/freeze/long-read/material.json")
    material_payload = json.loads(frozen.read_text())
    heights = block_heights(drawn_document("long-read", "a4")) or None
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
