"""Repeated images are a boundary signal, handled with evidence.

A divider is a repeat *and* a shape *and* a position. Anything less is a duplicate figure:
the first occurrence prints and the repeats do not, and no seam is claimed.
"""

from __future__ import annotations

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan

WIDE = (1200, 100)  # 12:1
SQUARE = (600, 600)


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str) -> dict:
    return {"kind": "image", "url": url}


def material(body: list[dict], *, plate: str | None = None) -> dict:
    return {
        "schema": 1,
        "name": "dividers",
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
    """One item with the same picture twice, each occurrence between two runs of text."""
    return [
        paragraph("The first run of text is long enough to be a paragraph on this page."),
        paragraph("It ends here and the story pauses before the next piece of the story."),
        image(url),
        paragraph("The second run of text opens after the divider and carries on for a while."),
        paragraph("It keeps going, so the divider sits between two runs and not at an edge."),
        image(url),
        paragraph("The third run of text follows the second rule image in the same story."),
        *[
            paragraph(f"Closing paragraph {n} of the piece, long enough to be a sentence.")
            for n in range(12)
        ],
    ]


def dividers(contract):
    return [
        segment.evidence
        for segment in contract.segmentation.segments
        if segment.evidence.code == "boundary.divider"
    ]


def excluded(contract):
    return [
        row for row in contract.segmentation.excluded() if row.reason.code.startswith("excluded.")
    ]


def test_a_wide_repeat_between_text_runs_is_a_divider():
    source = material(two_runs("https://example.invalid/rule.png"))
    contract = build_intent(source, image_shapes={2: WIDE, 5: WIDE})

    assert [row.code for row in dividers(contract)] == ["boundary.divider"]
    assert dividers(contract)[0].params["occurrence"] == 1
    assert dividers(contract)[0].params["block"] == 5

    rows = excluded(contract)
    assert [row.reason.code for row in rows] == ["excluded.divider"]
    assert rows[0].blocks == (5,)
    assert rows[0].reason.params["count"] == 2, "the rule records how often the identity repeats"

    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert 5 not in printed, "a divider is furniture: the paper's own rule replaces it"
    assert 2 in printed, "the first occurrence is content and still prints"
    ledger = emission_ledger(contract)
    assert 5 not in [row.block for row in ledger.reading]
    assert {2, 5} <= {row.block for row in ledger.reading} | {
        row.block for row in ledger.excluded
    }, "the ledger accounts for both occurrences"
    assert reconcile(ledger, plan=plan) == []


def test_a_square_repeat_is_a_duplicate_figure_not_a_boundary():
    source = material(two_runs("https://example.invalid/logo.png"))
    contract = build_intent(source, image_shapes={2: SQUARE, 5: SQUARE})

    assert dividers(contract) == [], "a logo that appears twice is not a seam"
    rows = excluded(contract)
    assert [row.reason.code for row in rows] == ["excluded.duplicate-figure"]
    assert rows[0].reason.params["why"] == "shape"

    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert printed.count(2) == 1 and printed.count(5) == 0, "the first prints, the repeat does not"
    assert reconcile(emission_ledger(contract), plan=plan) == []


def test_two_distinct_images_are_not_a_repeat():
    body = two_runs("https://example.invalid/one.png")
    body[5] = image("https://example.invalid/two.png")
    contract = build_intent(material(body), image_shapes={2: WIDE, 5: WIDE})

    assert dividers(contract) == []
    assert excluded(contract) == []
    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert {2, 5} <= set(printed), "both pictures print"


def test_a_divider_identity_on_the_lead_plate_still_prints_the_plate():
    url = "https://example.invalid/rule.png"
    contract = build_intent(material(two_runs(url), plate=url), image_shapes={2: WIDE, 5: WIDE})

    plate = contract.devices["plate"]
    assert plate.used is True, "the plate is content in the lead position"
    rows = excluded(contract)
    assert [row.reason.code for row in rows] == ["excluded.divider", "excluded.divider"]
    assert {row.reason.params["occurrence"] for row in rows} == {0, 1}, (
        "the plate is the first occurrence; the body copies are furniture"
    )


def test_without_measured_shape_no_divider_is_claimed():
    contract = build_intent(material(two_runs("https://example.invalid/rule.png")))
    assert dividers(contract) == [], (
        "shape is evidence; without it the engine does not claim a seam"
    )


def gallery_body() -> list[dict]:
    """Six pictures, two of them the same wide asset: a photo set, not a feed."""
    body: list[dict] = [paragraph("A short note introducing the set of pictures that follows.")]
    for n in range(6):
        body.append(
            image(
                "https://example.invalid/rule.png"
                if n in (1, 3)
                else f"https://example.invalid/shot-{n}.png"
            )
        )
        body.append(paragraph(f"Caption {n} under the picture, one line of text in the set."))
    body.append(paragraph("The closing note thanks the people who lent the prints for the set."))
    return body


def test_a_gallery_of_pictures_gets_no_divider_and_is_left_alone():
    contract = build_intent(material(gallery_body()))

    assert dividers(contract) == [], "repeated pictures in a photo set are the content"
    assert excluded(contract) == [], (
        "no exclusion: in a gallery the two occurrences are the same occurrence class (content)"
    )
    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert printed.count(2) == 1 and printed.count(6) == 1, "both copies print"


def test_the_rule_changes_nothing_in_the_source():
    body = two_runs("https://example.invalid/rule.png")
    source = material(body, plate="https://example.invalid/rule.png")
    before = repr(source)
    build_intent(source, image_shapes={2: WIDE, 5: WIDE})
    assert repr(source) == before, (
        "an exclusion is recorded at print time; the payload is immutable"
    )
