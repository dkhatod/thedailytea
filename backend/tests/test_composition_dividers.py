"""A divider is deleted wherever it appears; a picture prints, and a kept repeat says so.

The owner's policy (`harness-local/answers.md` Q24, stock-taking §4.1): a divider is a divider
whether it appears once or five times, so evidence decides **per occurrence**, before any repeat
bookkeeping. Identity is **not** evidence of intent — a chart discussed twice, a map repeated beside
its paragraph, a photograph deliberately reused all repeat an identity and are content — so the
record of a repeat that printed is an observation, not a suppression.

1. **divider evidence suppresses that occurrence**, first or fifth, as `separator.divider` with the
   identity, the block, the rendered height, the rendered ratio and which signal fired;
2. **the two signals are positive**: an explicit `alt`/`role` naming a divider, rule, separator or
   ornament, or a divider shape *as the reader meets it* — rendered ratio ≥ 3.5:1 and rendered
   height ≤ 180px. Not source pixels: a 600px-wide asset is upscaled to the 657.6px column and
   costs the page 172.1px;
3. **a repeat without evidence prints**, recorded as `picture.repeat-kept` with the block, the
   identity and the block whose picture printed first;
4. **absence is not evidence**: the frozen image blocks carry no caption or credit field, so a bare
   repeat proves nothing and prints;
5. the walk runs against what has **printed**, so a copy whose earlier occurrence was itself dropped
   (paid copy, a banner) is the first print, and no repeat is recorded for it;
6. a suppressed divider's space collapses, claims no seam, and is **not a picture**: nothing reads
   it as a lost picture in the accounting, so `printed + excluded = source` still holds;
7. within one article only. The same photograph in two stories both prints, and that is the
   edition's curation question, not this walk's.

Classes at risk: 2 (an unbound claim — the recorded height must be the height the page draws),
9 (a silent omission — a deleted divider is on neither side of the accounting, and every kept
repeat is named), 6 (a boundary off-by-one — the neighbour the space closes up to).
"""
from __future__ import annotations

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.segments import segment

ONE = "https://example.invalid/rule.png"
GRAPHIC_URL = "https://example.invalid/graphic.png"
DIVIDER = (600, 157)  # 3.82:1, drawn 172.1px tall at the A4 column: the publisher's linebreak
GRAPHIC = (1500, 500)  # 3.00:1, drawn 219.2px: `image-heavy` block 28, a picture that must print
PHOTO = (1200, 800)  # 1.50:1, drawn 438.4px: nowhere near the window
WIDE = (1200, 100)  # 12:1, drawn 54.8px: a hairline rule at any width
SQUARE = (600, 600)  # 1:1, drawn 657.6px: content both times


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str, **extra) -> dict:
    return {"kind": "image", "url": url, **extra}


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


def story(pictures: dict[int, dict], total: int = 18) -> list[dict]:
    """One story of `total` blocks with the named pictures put in the named places."""
    body = [
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence on the page.")
        for n in range(total)
    ]
    for index, block in pictures.items():
        body[index] = block
    return body


def separators(contract) -> list:
    return list(contract.segmentation.separators)


def drawn_blocks(plan: dict) -> list[dict]:
    return [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def drawn_pictures(plan: dict) -> list[dict]:
    return [block for block in drawn_blocks(plan) if block.get("kind") == "image"]


def test_a_divider_shaped_image_is_deleted_even_when_it_appears_once():
    """The case that motivated the change: a strip above a graphic is not a second asset."""
    body = story({4: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,)], "one occurrence, and it is still a divider"
    assert rows[0].reason.code == "separator.divider"
    assert rows[0].reason.params == {
        "identity": "example.invalid/rule.png",
        "block": 4,
        "height_px": 172.1,
        "ratio": 3.82,
        "evidence": "shape",
    }, "the height is the one the reader meets, not the asset's 157 source pixels"
    assert rows[0].evidence is None, "a divider claims no boundary"
    plan = surface_plan(contract)
    printed = [row["block"] for row in drawn_blocks(plan)]
    assert 4 not in printed, "nothing is drawn where the divider was"
    assert printed.index(5) == printed.index(3) + 1, (
        "the paragraphs either side are neighbours: the space closed up with no mark"
    )


def test_a_divider_is_deleted_wherever_it_appears():
    """Once or five times, the same evidence, the same code: the count is not the question."""
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,), (11,)]
    assert {row.reason.code for row in rows} == {"separator.divider"}
    assert contract.segmentation.repeats_kept == (), (
        "a divider never reaches the repeat bookkeeping"
    )
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 not in printed and 11 not in printed


def test_a_repeat_without_evidence_prints_and_is_recorded():
    """Identity alone is not evidence of intent (stock-taking §4.1)."""
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: SQUARE, 11: SQUARE})
    assert separators(contract) == [], "no positive divider evidence, so no suppression"
    assert contract.segmentation.repeats_kept[0].code == "picture.repeat-kept"
    assert contract.segmentation.repeats_kept[0].params == {
        "identity": "example.invalid/rule.png",
        "block": 11,
        "first_printed_at_block": 4,
    }
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 in printed and 11 in printed, "both occurrences print, because both are content"


def test_a_photograph_prints_once_and_prints_again_when_repeated():
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: PHOTO, 11: PHOTO})
    assert separators(contract) == [], "a 1.5:1 photograph is never a rule"
    kept = contract.segmentation.repeats_kept
    assert [(row.code, row.params["block"]) for row in kept] == [("picture.repeat-kept", 11)]
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4, 11]


def test_the_image_heavy_pair_loses_the_strip_and_keeps_the_graphic():
    """`image-heavy` A4 p7 as a test: a 172.1px strip above a 219.2px graphic.

    The window is calibrated between these two: the strip renders 3.82:1 at 172.1px and the
    graphic 3.00:1 at 219.2px, so one is a rule and the other is a picture.
    """
    body = story({4: image(ONE), 5: image(GRAPHIC_URL)})
    contract = build_intent(
        material(body), image_shapes={4: DIVIDER, 5: GRAPHIC}
    )
    assert [row.blocks for row in separators(contract)] == [(4,)]
    pictures = drawn_pictures(surface_plan(contract))
    assert [row["block"] for row in pictures] == [5], "the graphic is the one picture on the page"
    assert pictures[0]["height_px"] == 219.2, "and it prints at the height the measurement named"


def test_the_accounting_balances_with_a_deleted_divider():
    """A deleted divider sits on neither side of `printed + excluded = source` (Q24)."""
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    rows = contract.accounting
    source = sum(row["source"] for row in rows.values())
    printed = sum(row["printed"] for row in rows.values())
    excluded = sum(row["excluded"] for row in rows.values())
    assert source == len(body) - 2, "neither divider is counted as a source block at all"
    assert printed + excluded == source, "and the summary still adds up"
    assert [row.block for row in emission_ledger(contract).pictures] == [], (
        "no picture is expected: the only two pictures were dividers"
    )
    assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []


def test_a_kept_repeat_is_a_picture_in_the_accounting():
    """The other side of the previous test: a kept repeat is a source block, and a printed one.

    Nothing may read "repeat" as "divider": the kept occurrence stays inside `printed + excluded
    = source`, on the printed side, so a later change cannot report it as a picture that went
    missing, nor leave it uncounted.
    """
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: SQUARE, 11: SQUARE})
    rows = contract.accounting
    source = sum(row["source"] for row in rows.values())
    printed = sum(row["printed"] for row in rows.values())
    excluded = sum(row["excluded"] for row in rows.values())
    assert source == len(body), "both occurrences are source blocks"
    assert printed == len(body), "and both print, so neither sits on the excluded side"
    assert excluded == 0
    assert printed + excluded == source, "and the summary still adds up"


def test_a_divider_claims_no_boundary_and_opens_no_page():
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    assert not [
        row for row in contract.segmentation.segments if row.evidence.code == "boundary.divider"
    ], "no divider code exists: a divider claims no seam"
    assert 4 not in {row.start for row in contract.segmentation.segments}, (
        "the divider is not the first block of a piece, so it prints no opener"
    )
    assert [row.code for row in contract.findings if row.code.startswith("break.")] == []
    assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []


def test_a_hairline_strip_is_deleted_however_small():
    body = story({4: image(ONE)})
    contract = build_intent(material(body), image_shapes={4: (600, 48)})
    assert [row.blocks for row in separators(contract)] == [(4,)]


def test_no_shape_measurement_means_no_suppression():
    """No shape means the engine cannot tell a rule from a chart, so the safe answer is to print."""
    body = story({4: image(ONE), 11: image(ONE)})
    contract = build_intent(material(body))
    assert separators(contract) == [], "a repeat with no evidence prints"
    assert [row.params["block"] for row in contract.segmentation.repeats_kept] == [11]


def test_a_banner_is_a_picture_and_a_publisher_divider_is_not():
    """The window's two sides, measured on the corpus as the reader meets it (stock-taking §4.1)."""
    banner = build_intent(
        material(story({4: image(ONE), 11: image(ONE)})),
        image_shapes={4: (900, 300), 11: (900, 300)},
    )
    assert separators(banner) == [], "219.2px at 3:1 is a picture, however often it repeats"
    assert [row.params["block"] for row in banner.segmentation.repeats_kept] == [11]
    assert [row["block"] for row in drawn_pictures(surface_plan(banner))] == [4, 11]


def test_an_explicit_divider_alt_is_evidence_without_any_shape():
    body = story({4: {"kind": "image", "url": ONE, "alt": "A divider ornament between sections"}})
    contract = build_intent(material(body))
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,)]
    assert rows[0].reason.params == {
        "identity": "example.invalid/rule.png",
        "block": 4,
        "height_px": None,
        "ratio": None,
        "evidence": "alt",
    }, "the source's words are enough; no measurement is claimed"


def test_an_explicit_divider_role_is_evidence_too():
    body = story({4: {"kind": "image", "url": ONE, "role": "presentation separator"}})
    contract = build_intent(material(body))
    assert [row.reason.params["evidence"] for row in separators(contract)] == ["role"]


def test_the_words_win_and_the_measurement_still_rides_along():
    """The source's words outrank the shape, and the recorded numbers are never hidden.

    Class 9 (silent omission): a record that fired on `alt` but dropped the height it had measured
    would state less than the engine knew, and a later reader could not compare it with the page.
    """
    body = story({4: {"kind": "image", "url": ONE, "alt": "A divider rule"}})
    contract = build_intent(material(body), image_shapes={4: GRAPHIC})
    assert separators(contract)[0].reason.params == {
        "identity": "example.invalid/rule.png",
        "block": 4,
        "height_px": 219.2,
        "ratio": 3.0,
        "evidence": "alt",
    }, "the signal is the words; the numbers are what the engine measured"


def test_two_distinct_images_are_not_a_divider():
    body = story({4: image(ONE), 11: image(GRAPHIC_URL)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    assert [row.blocks for row in separators(contract)] == [(4,), (11,)], (
        "each is divider-shaped on its own evidence, and identity has nothing to do with it"
    )
    kept = build_intent(
        material(story({4: image(ONE), 11: image(GRAPHIC_URL)})),
        image_shapes={4: SQUARE, 11: SQUARE},
    )
    assert separators(kept) == [], "two content-shaped pictures, two identities, two prints"


def test_a_photo_set_is_not_a_scope_exception():
    """Six pictures and one repeat, no shape evidence: nothing suppresses, so all of them print."""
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
    statements about the same thing, and the one nobody drew was the one that could print.
    """
    body = story({0: image("https://example.invalid/lead.png")})
    contract = build_intent(material(body, plate=ONE), image_shapes={0: GRAPHIC})
    assert "plate" not in contract.devices, "the device is gone, not renamed"
    plan = surface_plan(contract)
    picture_rows = drawn_pictures(plan)
    plate_rows = [row for row in picture_rows if row.get("plate")]
    assert [row["block"] for row in plate_rows] == [picture_rows[0]["block"]], (
        "the front's first picture row is flagged as the plate, and it is the row that draws"
    )
    assert len(plate_rows) == 1, "exactly one row is flagged, and it is the row that draws"


def test_a_repeat_whose_first_print_was_dropped_is_a_first_print():
    """The chain rule: a copy inside a paid run never printed, so the next one is the first copy.

    It prints, and no repeat is recorded — there is no earlier print to name.
    """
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
    contract = build_intent(material(body), image_shapes={3: SQUARE, 7: SQUARE})
    assert separators(contract) == [], "no divider evidence, so neither copy is suppressed"
    assert contract.segmentation.repeats_kept == (), (
        "the first copy never printed, so there is no first print for the second to repeat"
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
    divider. This asserts the scope boundary at the function that owns it, so a later "finish
    the job" cannot quietly turn an edition-wide repeat into an exclusion.
    """
    first = segment(story_item(ONE), item_title="First", image_shapes={1: DIVIDER})
    second = segment(story_item(ONE), item_title="Second", image_shapes={1: DIVIDER})
    assert [row.blocks for row in first.separators] == [(1,)]
    assert [row.blocks for row in second.separators] == [(1,)], (
        "the same asset in the second story is judged on its own evidence, not on the first story"
    )


def test_the_rule_changes_nothing_in_the_source():
    body = story({4: image(ONE), 11: image(ONE)})
    source = material(body, plate=ONE)
    before = repr(source)
    build_intent(source, image_shapes={4: DIVIDER, 11: DIVIDER})
    assert repr(source) == before, "recorded at print time; the payload is immutable"
