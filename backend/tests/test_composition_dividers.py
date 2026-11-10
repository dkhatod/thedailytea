"""A repeated image inside one article prints, unless that occurrence carries divider evidence.

The owner's policy (stock-taking §4.1, `harness-local/answers.md` Q23 and the review after it): a
publisher drops one image into a long piece to break it up, and the same asset comes back as the
article goes on — but **identity is not evidence of intent**. A chart discussed twice, a map
repeated beside its paragraph, a photograph deliberately reused: all repeat an identity and are
content. So the rule is narrow and the default is to print:

1. **a repeat prints** by default and is recorded as `picture.repeat-kept` with the block, the
   identity and the block whose picture printed first. The count stays visible without a picture
   disappearing;
2. **suppression needs positive evidence** for that occurrence — an explicit `alt`/`role` naming a
   divider, rule, separator or ornament, or a stated shape that is a thin wide strip
   (`height ≤ 100` and `width/height ≥ 4`). A 900x300 banner is a picture, however often it repeats;
3. **absence is not evidence**: the frozen image blocks carry no caption or credit field, so a bare
   repeat proves nothing and prints;
4. the decision runs against what has **printed**, so a copy whose earlier occurrence was itself
   dropped (paid copy, a banner) prints — a chain must not collapse an article to no separator;
5. a suppressed separator's space collapses, claims no seam, and is **not a picture**: nothing reads
   it as a lost picture in the accounting;
6. within one article only. The same photograph in two stories both prints, and that is the
   edition's curation question, not this walk's.
"""
from __future__ import annotations

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.segments import segment

ONE = "https://example.invalid/rule.png"
WIDE = (1200, 100)  # 12:1, the shape the old rule called a divider
SQUARE = (600, 600)  # the shape the old rule called content-both-times


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str) -> dict:
    return {"kind": "image", "url": url}


def material(body: list[dict], *, plate: str | None = None) -> dict:
    return {
        "schema": 1,
        "name": "separators",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "One story",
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


def two_runs(url: str) -> list[dict]:
    """One story, the same image twice, each copy between two runs of text."""
    return [
        paragraph("The first run of text is long enough to be a paragraph on this page."),
        paragraph("It ends here and the story pauses before the next piece of the story."),
        image(url),
        paragraph("The second run of text opens after the separator and carries on for a while."),
        paragraph("It keeps going, so the separator sits between two runs and not at an edge."),
        image(url),
        paragraph("The third run of text follows the second copy in the same story."),
        *[
            paragraph(f"Closing paragraph {n} of the piece, long enough to be a sentence.")
            for n in range(12)
        ],
    ]


def separators(contract) -> list:
    return list(contract.segmentation.separators)


def drawn_blocks(plan: dict) -> list[dict]:
    return [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def test_a_repeated_image_is_a_separator_and_the_blocks_around_it_close_up():
    contract = build_intent(material(two_runs(ONE)), image_shapes={2: WIDE, 5: WIDE})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(5,)]
    assert rows[0].kind == "separator"
    assert rows[0].reason.code == "separator.repeat"
    assert rows[0].reason.params["first_printed_at_block"] == 2
    assert rows[0].reason.params["identity"] == "example.invalid/rule.png"
    plan = surface_plan(contract)
    printed = [row["block"] for row in drawn_blocks(plan)]
    assert 2 in printed, "the first occurrence is the publisher's one deliberate mark"
    assert 5 not in printed, "and the repeat is not drawn at all"
    assert printed.index(4) == printed.index(3) + 1, (
        "the paragraphs either side of the separator are neighbours: the space closed up"
    )


def test_a_separator_is_not_a_picture_in_the_accounting():
    """It sits on neither side of `printed + excluded = source`: nothing reads as a lost picture."""
    contract = build_intent(material(two_runs(ONE)), image_shapes={2: WIDE, 5: WIDE})
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.pictures] == [2], (
        "one picture is expected and drawn; the separator is not a picture the ledger wants"
    )
    rows = contract.accounting
    source = sum(row["source"] for row in rows.values())
    printed = sum(row["printed"] for row in rows.values())
    excluded = sum(row["excluded"] for row in rows.values())
    body = len(two_runs(ONE))
    assert source == body - 1, "the separator is not counted as a source block at all"
    assert printed + excluded == source, "and the summary still adds up"
    assert reconcile(ledger, plan=surface_plan(contract)) == []


def test_a_kept_repeat_is_a_picture_in_the_accounting():
    """The other side of the previous test: a kept repeat is a source block, and a printed one.

    Nothing may read "repeat" as "separator": the kept occurrence stays inside `printed + excluded
    = source`, on the printed side, so a later change cannot report it as a picture that went
    missing, nor leave it uncounted.
    """
    body = two_runs(ONE)
    contract = build_intent(material(body), image_shapes={2: SQUARE, 5: SQUARE})
    rows = contract.accounting
    source = sum(row["source"] for row in rows.values())
    printed = sum(row["printed"] for row in rows.values())
    excluded = sum(row["excluded"] for row in rows.values())
    assert source == len(body), "both occurrences are source blocks"
    assert printed == len(body), "and both print, so neither sits on the excluded side"
    assert excluded == 0
    assert printed + excluded == source, "and the summary still adds up"
    drawn = {row["block"] for row in drawn_blocks(surface_plan(contract))}
    assert drawn == set(range(len(body))), "the repeat is a block on the page, like any other"


def test_the_separator_claims_no_boundary_and_opens_no_page():
    contract = build_intent(material(two_runs(ONE)), image_shapes={2: WIDE, 5: WIDE})
    assert not [
        row for row in contract.segmentation.segments if row.evidence.code == "boundary.divider"
    ], "no divider code exists any more: a separator claims no seam"
    assert 5 not in {row.start for row in contract.segmentation.segments}, (
        "the separator is not the first block of a piece, so it prints no opener"
    )
    assert [row.code for row in contract.findings if row.code.startswith("break.")] == []
    assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []


def test_a_square_repeat_prints_because_nothing_proves_it_decorative():
    """Identity alone is not evidence of intent (stock-taking §4.1): a repeat that does not
    look like a rule keeps printing, and the repeat is recorded so the count stays visible."""
    contract = build_intent(material(two_runs(ONE)), image_shapes={2: SQUARE, 5: SQUARE})
    assert separators(contract) == [], "no positive divider evidence, so no suppression"
    assert [row.params["block"] for row in contract.segmentation.repeats_kept] == [5]
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert {2, 5} <= set(printed), "both occurrences print, because both are content"


def test_a_hairline_strip_is_suppressed_however_small():
    hairline = build_intent(
        material(two_runs(ONE)), image_shapes={2: (600, 48), 5: (600, 48)}
    )
    assert [row.blocks for row in separators(hairline)] == [(5,)]


def test_no_shape_measurement_means_no_suppression():
    """No shape means the engine cannot tell a rule from a chart, so the safe answer is to print."""
    contract = build_intent(material(two_runs(ONE)))
    assert separators(contract) == []
    assert [row.params["block"] for row in contract.segmentation.repeats_kept] == [5]


def test_a_publisher_divider_is_suppressed_and_a_graphic_is_not():
    """Calibrated on the corpus as the reader meets it (stock-taking §4.1).

    `long-read`'s divider prints 172.1px tall at 657.6 wide (3.82:1) and must be suppressed;
    `image-heavy` block 28 prints 219.2px (3.0:1) and must keep printing. The window sits between.
    """
    divider = build_intent(
        material(two_runs(ONE)), image_shapes={2: (600, 157), 5: (600, 157)}
    )
    assert [row.blocks for row in separators(divider)] == [(5,)], "the publisher's rule"

    graphic = build_intent(
        material(two_runs(ONE)), image_shapes={2: (900, 300), 5: (900, 300)}
    )
    assert separators(graphic) == [], "219.2px at 3:1 is a picture, however often it repeats"
    assert [row.params["block"] for row in graphic.segmentation.repeats_kept] == [5]

    photo = build_intent(
        material(two_runs(ONE)), image_shapes={2: (1200, 800), 5: (1200, 800)}
    )
    assert separators(photo) == [], "a 1.5:1 photograph is never a rule"


def test_an_explicit_divider_alt_is_evidence_without_any_shape():
    body = two_runs(ONE)
    body[5] = {"kind": "image", "url": ONE, "alt": "A divider ornament between sections"}
    contract = build_intent(material(body))
    assert [row.blocks for row in separators(contract)] == [(5,)]


def test_two_distinct_images_are_not_a_separator():
    body = two_runs(ONE)
    body[5] = image("https://example.invalid/another.png")
    contract = build_intent(material(body), image_shapes={2: WIDE, 5: WIDE})
    assert separators(contract) == []
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert {2, 5} <= set(printed), "both pictures print"


def test_a_photo_set_is_not_a_scope_exception():
    """Six pictures and one repeat, no shape evidence: identity does not suppress, so it prints."""
    body: list[dict] = [paragraph("A short note introducing the set of pictures that follows.")]
    for n in range(6):
        body.append(image(ONE if n in (1, 3) else f"https://example.invalid/shot-{n}.png"))
        body.append(paragraph(f"Caption {n} under the picture, one line of text in the set."))
    body.append(paragraph("The closing note thanks the people who lent the prints for the set."))
    contract = build_intent(material(body))
    assert separators(contract) == [], "no shape, no divider evidence, so nothing is suppressed"
    printed = {row["block"] for row in drawn_blocks(surface_plan(contract))}
    assert {1, 5, 7, 9, 11} <= printed, "each occurrence prints, including the repeat"
    assert [row.params["block"] for row in contract.segmentation.repeats_kept] == [7]


def test_there_is_no_plate_device_and_the_front_draws_its_first_picture_row():
    """One author for "which picture leads": the row that prints.

    The device was deleted because it named the item's metadata image — on a sponsor-carrying
    article the advertiser's strip — while the front drew the first body picture row. Two
    statements about the same thing, and the one nobody drew was the one that could print an
    advertisement.
    """
    contract = build_intent(material(two_runs(ONE), plate=ONE), image_shapes={2: WIDE, 5: WIDE})
    assert "plate" not in contract.devices, "the device is gone, not renamed"
    plan = surface_plan(contract)
    picture_rows = [row for row in drawn_blocks(plan) if row.get("kind") == "image"]
    plate_rows = [row for row in picture_rows if row.get("plate")]
    assert [row["block"] for row in plate_rows] == [picture_rows[0]["block"]], (
        "the front's first picture row is flagged as the plate, and it is the row that draws"
    )
    assert len(plate_rows) == 1, "exactly one row is flagged, and it is the row that draws"


def test_a_repeat_whose_first_print_was_dropped_still_prints():
    """The chain rule: a copy inside a paid run never printed, so the next one is the first copy."""
    body = [
        paragraph("The opening run of the story, long enough to be a paragraph on the page."),
        paragraph("A MESSAGE FROM OUR SPONSOR"),
        paragraph("The paid copy mentions infrastructure, scale and a discount code besides."),
        image(ONE),
        {"kind": "heading", "text": "What happens next"},
        paragraph("The story resumes with its own words and carries on for a little while."),
        paragraph("It keeps going, so the copy below sits between two runs of text again."),
        image(ONE),
        paragraph("The third run of text follows the second copy in the same story."),
        *[
            paragraph(f"Closing paragraph {n} of the piece, long enough to be a sentence.")
            for n in range(12)
        ],
    ]
    contract = build_intent(material(body), image_shapes={3: WIDE, 7: WIDE})
    assert separators(contract) == [], (
        "the first copy was dropped, so the second is the first print and must print"
    )
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 7 in printed and 3 not in printed


def story_item(url: str) -> list[dict]:
    return [
        paragraph("A story of its own, long enough to be a paragraph on the page it opens."),
        image(url),
        paragraph("The story carries on after its picture and ends a few lines later."),
        *[
            paragraph(f"Paragraph {n} of this story, long enough to be a sentence of it.")
            for n in range(10)
        ],
    ]


def test_the_same_photo_in_two_articles_both_print():
    """One rule, one home: `segment()` is per item, so across items nothing happens here.

    A page carrying two stories' photographs is a curation question for the edition, not a
    separator. This asserts the scope boundary at the function that owns it, so a later "finish
    the job" cannot quietly turn an edition-wide repeat into an exclusion.
    """
    first = segment(story_item(ONE), item_title="First")
    second = segment(story_item(ONE), item_title="Second")
    assert first.excluded() == () and second.excluded() == ()


def test_the_rule_changes_nothing_in_the_source():
    body = two_runs(ONE)
    source = material(body, plate=ONE)
    before = repr(source)
    build_intent(source, image_shapes={2: WIDE, 5: WIDE})
    assert repr(source) == before, "recorded at print time; the payload is immutable"
