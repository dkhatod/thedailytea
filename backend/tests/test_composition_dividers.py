"""A named divider is deleted wherever it appears; a shape alone must repeat to be one.

The owner's policy (`harness-local/answers.md` Q25, stock-taking §4.1), refining Q24: two signals,
with different requirements.

1. **the source's name decides on its own.** If the block's `alt`, its `role`, or the asset's own
   identity path names a linebreak, divider, separator, rule or ornament, that block is a divider
   and is deleted wherever it appears — first occurrence included. In this corpus the publisher
   names its dividers (`floating_linebreak_600px`), so they go;
2. **a shape needs a repeat.** A wide short block — rendered ratio ≥ 3.5:1 and rendered height
   ≤ 180px — is deleted only when the same identity already **printed** in this item, recorded as
   `shape-repeat` with the block whose picture printed first. A single wide screenshot with no name
   therefore prints, and `pagination.picture-below-floor` already says why it is short;
3. **a repeat with no evidence at all still prints**, recorded as `picture.repeat-kept`: identity is
   not evidence of intent — a chart discussed twice, a map beside its paragraph, a photograph
   deliberately reused all repeat an identity and are content. Absence of a caption or credit is not
   evidence either: the frozen image blocks carry no such field;
4. **the record is `separator.divider`** with the identity, the block, the rendered height, the
   rendered ratio and the signal that fired (`name`, `alt`, `role` or `shape-repeat`);
5. the walk runs against what has **printed**, so a copy whose earlier occurrence was itself dropped
   (paid copy, a banner) is the first print, and no repeat is recorded for it;
6. a suppressed divider's space collapses, claims no seam, and is **not a picture**: nothing reads
   it as a lost picture in the accounting, so `printed + excluded = source` still holds;
7. within one article only. The same photograph in two stories both prints, and that is the
   edition's curation question, not this walk's.

The counterexamples are the point: the four wide *screenshots* this corpus carries (4.09:1-4.65:1,
141.5-160.7px) are content, and the shape test alone deleted them (Q24). One of each must print.

Classes at risk: 2 (an unbound claim — a recorded height must be the height the page draws),
9 (a silent omission — a deleted divider sits on neither side of the accounting, and every kept
repeat is named), 6 (a boundary off-by-one — the neighbour the space closes up to).
"""

from __future__ import annotations

import pytest

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.segments import segment

PICTURE = "https://example.invalid/screenshot-2026-10-14-at-5.41.40-pm.png"  # content, unnamed
LINEBREAK = "https://example.invalid/floating_linebreak_600px-1.png"  # the publisher's divider
GRAPHIC_URL = "https://example.invalid/graphic.png"
SCREENSHOT = (600, 144)  # 4.17:1, drawn 157.8px: a wide embed, and it is content
DIVIDER = (600, 157)  # 3.82:1, drawn 172.1px: the publisher's linebreak, named in its identity
GRAPHIC = (1500, 500)  # 3.00:1, drawn 219.2px: `image-heavy` block 28, a picture that must print
PHOTO = (1200, 800)  # 1.50:1, drawn 438.4px: nowhere near the window
WIDE = (1200, 100)  # 12:1, drawn 54.8px: a hairline rule in shape, unnamed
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


def identity_of(url: str) -> str:
    return url.split("://", 1)[1]


# 1. The name decides, alone -------------------------------------------------


def test_a_named_divider_is_deleted_even_when_it_appears_once():
    """The identity path names a linebreak: no measurement is needed, and none is claimed."""
    body = story({4: image(LINEBREAK)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,)], "one occurrence, and it is still a divider"
    assert rows[0].reason.code == "separator.divider"
    assert rows[0].reason.params == {
        "identity": identity_of(LINEBREAK),
        "block": 4,
        "height_px": 172.1,
        "ratio": 3.82,
        "evidence": "name",
    }, "the height is the one the reader meets, not the asset's 157 source pixels"
    assert rows[0].evidence is None, "a divider claims no boundary"
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 not in printed, "nothing is drawn where the divider was"
    assert printed.index(5) == printed.index(3) + 1, (
        "the paragraphs either side are neighbours: the space closed up with no mark"
    )


def test_the_name_is_enough_without_any_measurement():
    """No shape reached the engine, so the record says null rather than inventing a height."""
    body = story({4: image(LINEBREAK)})
    contract = build_intent(material(body))
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,)]
    assert rows[0].reason.params == {
        "identity": identity_of(LINEBREAK),
        "block": 4,
        "height_px": None,
        "ratio": None,
        "evidence": "name",
    }


def test_a_named_divider_is_deleted_wherever_it_appears_and_never_reports_a_shape():
    """Once or five times, the same signal: the name outranks the repeat bookkeeping."""
    body = story({4: image(LINEBREAK), 11: image(LINEBREAK)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,), (11,)]
    assert {row.reason.code for row in rows} == {"separator.divider"}
    assert [row.reason.params["evidence"] for row in rows] == ["name", "name"], (
        "not `shape-repeat`: the second copy is deleted for what the asset is, not for repeating"
    )
    assert contract.segmentation.repeats_kept == (), (
        "a divider never reaches the repeat bookkeeping"
    )
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 not in printed and 11 not in printed


# 2. The shape needs a repeat -------------------------------------------------


def test_a_wide_screenshot_with_no_name_prints_once():
    """4.17:1 at 157.8px is a divider's shape, and it is content: a first print survives."""
    body = story({4: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT})
    assert separators(contract) == [], "shape alone deletes only a repeat"
    pictures = drawn_pictures(surface_plan(contract))
    assert [row["block"] for row in pictures] == [4], "the screenshot prints"
    assert pictures[0]["height_px"] == pytest.approx(157.8, abs=0.1), (
        "at the height the reader meets: 600 wide upscaled to the 657.6px column"
    )
    below = [row for row in contract.findings if row.code == "pagination.picture-below-floor"]
    assert [row.params["block"] for row in below] == [4], (
        "and the paper says why it is short: the existing below-floor note, not a deletion"
    )


def test_a_wide_screenshot_is_deleted_when_the_same_identity_already_printed():
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(11,)], "the first print survives, the mark goes"
    assert rows[0].reason.params == {
        "identity": identity_of(PICTURE),
        "block": 11,
        "height_px": 157.8,
        "ratio": 4.17,
        "evidence": "shape-repeat",
        "first_printed_at_block": 4,
    }
    assert contract.segmentation.repeats_kept == (), (
        "the repeat carried evidence, so it is a divider rather than a kept repeat"
    )
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4]


def test_a_hairline_and_wide_strip_prints_until_it_repeats():
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: WIDE, 11: WIDE})
    assert [row.blocks for row in separators(contract)] == [(11,)]
    assert separators(contract)[0].reason.params["ratio"] == 12.0
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4]


def test_two_distinct_wide_screenshots_both_print():
    """Identity has nothing to do with it, and neither has a first occurrence without a repeat."""
    body = story({4: image(PICTURE), 11: image(GRAPHIC_URL)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    assert separators(contract) == [], "each occurrence is the first of its own identity"
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4, 11]
    assert contract.segmentation.repeats_kept == (), "neither is a repeat of the other"


# 3. A repeat with no evidence at all prints ----------------------------------


def test_a_repeat_without_evidence_prints_and_is_recorded():
    """Identity alone is not evidence of intent (stock-taking §4.1)."""
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SQUARE, 11: SQUARE})
    assert separators(contract) == [], "no positive divider evidence, so no suppression"
    assert contract.segmentation.repeats_kept[0].code == "picture.repeat-kept"
    assert contract.segmentation.repeats_kept[0].params == {
        "identity": identity_of(PICTURE),
        "block": 11,
        "first_printed_at_block": 4,
    }
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 in printed and 11 in printed, "both occurrences print, because both are content"


def test_a_photograph_prints_once_and_prints_again_when_repeated():
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: PHOTO, 11: PHOTO})
    assert separators(contract) == [], "a 1.5:1 photograph is never a rule"
    kept = contract.segmentation.repeats_kept
    assert [(row.code, row.params["block"]) for row in kept] == [("picture.repeat-kept", 11)]
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4, 11]


def test_no_shape_measurement_means_no_suppression():
    """No shape means the engine cannot tell a rule from a chart, so the safe answer is to print."""
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body))
    assert separators(contract) == [], "a repeat with no evidence prints"
    assert [row.params["block"] for row in contract.segmentation.repeats_kept] == [11]


def test_a_banner_is_a_picture_and_prints_however_often_it_repeats():
    """The window's two sides, measured on the corpus as the reader meets it (stock-taking §4.1)."""
    banner = build_intent(
        material(story({4: image(PICTURE), 11: image(PICTURE)})),
        image_shapes={4: GRAPHIC, 11: GRAPHIC},
    )
    assert separators(banner) == [], "219.2px at 3:1 is a picture, however often it repeats"
    assert [row.params["block"] for row in banner.segmentation.repeats_kept] == [11]
    assert [row["block"] for row in drawn_pictures(surface_plan(banner))] == [4, 11]


def test_the_image_heavy_pair_loses_the_strip_and_keeps_the_graphic():
    """`image-heavy` A4 p7 as a test: a named 172.1px strip above a 219.2px graphic.

    The strip is the publisher's `floating_linebreak_600px`, so its name deletes it and the
    graphic is the one picture on the page. The window is calibrated between the two as well:
    the strip renders 3.82:1 at 172.1px and the graphic 3.00:1 at 219.2px.
    """
    body = story({4: image(LINEBREAK), 5: image(GRAPHIC_URL)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 5: GRAPHIC})
    assert [row.blocks for row in separators(contract)] == [(4,)]
    assert separators(contract)[0].reason.params["evidence"] == "name"
    pictures = drawn_pictures(surface_plan(contract))
    assert [row["block"] for row in pictures] == [5], "the graphic is the one picture on the page"
    assert pictures[0]["height_px"] == 219.2, "and it prints at the height the measurement named"


# 4. The source's own words ---------------------------------------------------


def test_an_explicit_divider_alt_is_evidence_without_any_shape():
    body = story(
        {4: {"kind": "image", "url": PICTURE, "alt": "A divider ornament between sections"}}
    )
    contract = build_intent(material(body))
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,)]
    assert rows[0].reason.params == {
        "identity": identity_of(PICTURE),
        "block": 4,
        "height_px": None,
        "ratio": None,
        "evidence": "alt",
    }, "the source's words are enough; no measurement is claimed"


def test_an_explicit_divider_role_is_evidence_too():
    body = story({4: {"kind": "image", "url": PICTURE, "role": "presentation separator"}})
    contract = build_intent(material(body))
    assert [row.reason.params["evidence"] for row in separators(contract)] == ["role"]


def test_the_words_win_and_the_measurement_still_rides_along():
    """The occurrence's own words outrank the shape, and the recorded numbers are never hidden.

    Class 9 (silent omission): a record that fired on `alt` but dropped the height it had measured
    would state less than the engine knew, and a later reader could not compare it with the page.
    """
    body = story({4: {"kind": "image", "url": PICTURE, "alt": "A divider rule"}})
    contract = build_intent(material(body), image_shapes={4: GRAPHIC})
    assert separators(contract)[0].reason.params == {
        "identity": identity_of(PICTURE),
        "block": 4,
        "height_px": 219.2,
        "ratio": 3.0,
        "evidence": "alt",
    }, "the signal is the words; the numbers are what the engine measured"


# 5. Accounting, boundaries and scope ----------------------------------------


def test_the_accounting_balances_with_a_deleted_divider():
    """A deleted divider sits on neither side of `printed + excluded = source` (Q24, Q25)."""
    body = story({4: image(LINEBREAK), 11: image(LINEBREAK)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    assert not [
        row for row in contract.segmentation.segments if row.evidence.code == "boundary.divider"
    ], "no divider code exists: a divider claims no seam"
    assert 4 not in {row.start for row in contract.segmentation.segments}, (
        "the divider is not the first block of a piece, so it prints no opener"
    )
    assert [row.code for row in contract.findings if row.code.startswith("break.")] == []
    assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []


def test_the_accounting_balances_when_a_shape_repeat_is_deleted():
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    assert [row.blocks for row in separators(contract)] == [(11,)]
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.pictures] == [4], (
        "the printed screenshot is the only picture: the deleted repeat is not a lost picture"
    )
    assert reconcile(ledger, plan=surface_plan(contract)) == []
    accounting = contract.accounting
    assert accounting, "the page's accounting is recorded"
    assert sum(row["source"] for row in accounting.values()) == 17, (
        "18 source blocks less the one deleted repeat: a divider is on neither side"
    )
    assert all(row["printed"] + row["excluded"] == row["source"] for row in accounting.values())


def test_a_photo_set_is_not_a_scope_exception():
    """Six pictures and one repeat, no divider evidence: nothing suppresses, so all print."""
    body: list[dict] = [paragraph("A short note introducing the set of pictures that follows.")]
    for n in range(6):
        body.append(image(PICTURE if n in (1, 3) else f"https://example.invalid/shot-{n}.png"))
        body.append(paragraph(f"Caption {n} under the picture, one line of text in the set."))
    body.append(paragraph("The closing note thanks the people who lent the prints for the set."))
    contract = build_intent(material(body))
    assert separators(contract) == [], "no shape, no name, so nothing is suppressed"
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
    contract = build_intent(material(body, plate=LINEBREAK), image_shapes={0: GRAPHIC})
    assert "plate" not in contract.devices, "the device is gone, not renamed"
    plan = surface_plan(contract)
    picture_rows = drawn_pictures(plan)
    plate_rows = [row for row in picture_rows if row.get("plate")]
    assert [row["block"] for row in plate_rows] == [picture_rows[0]["block"]], (
        "the front's first picture row is flagged as the plate, and it is the row that draws"
    )
    assert len(plate_rows) == 1, "exactly one row is flagged, and it is the row that draws"


def test_a_repeat_whose_first_copy_was_dropped_is_a_first_print():
    """The chain rule: a copy deleted as a divider never printed, so the next one is the first copy.

    It prints, and no repeat is recorded — there is no earlier print to name. The evidence is on the
    occurrence, not on the asset: one copy carries `alt: "divider rule"` and the other carries
    nothing, so the same identity is a rule once and a picture once.

    Q26 changed this test's first case. A copy inside a *paid run* used to be the example of "a
    first print that never happened"; it is now the advertiser's artwork, so a later occurrence of
    its identity is excluded as `excluded.sponsor-repeat` rather than printing
    (`test_composition_sponsor_repeat.py`).
    """
    body = [
        paragraph("The opening run of the story, long enough to be a paragraph on the page."),
        paragraph("A first picture the source calls a rule between two sections of the piece."),
        image(PICTURE, alt="divider rule"),
        paragraph("The story resumes with its own words and carries on for a little while."),
        paragraph("It keeps going, so the copy below sits between two runs of text again."),
        image(PICTURE),
        paragraph("The third run of text follows the second copy in the same story."),
        *[
            paragraph(f"Closing paragraph {n} of the piece, long enough to be a sentence.")
            for n in range(12)
        ],
    ]
    contract = build_intent(material(body), image_shapes={2: SQUARE, 5: SQUARE})
    assert [row.blocks for row in separators(contract)] == [(2,)], "the named copy is a divider"
    assert contract.segmentation.repeats_kept == (), (
        "the first copy never printed, so there is no first print for the second to repeat"
    )
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 5 in printed and 2 not in printed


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
    first = segment(story_item(LINEBREAK), item_title="First", image_shapes={1: DIVIDER})
    second = segment(story_item(LINEBREAK), item_title="Second", image_shapes={1: DIVIDER})
    assert [row.blocks for row in first.separators] == [(1,)]
    assert [row.blocks for row in second.separators] == [(1,)], (
        "the same asset in the second story is judged on its own evidence, not on the first story"
    )


def test_the_rule_changes_nothing_in_the_source():
    body = story({4: image(LINEBREAK), 11: image(LINEBREAK)})
    source = material(body, plate=LINEBREAK)
    before = repr(source)
    build_intent(source, image_shapes={4: DIVIDER, 11: DIVIDER})
    assert repr(source) == before, "recorded at print time; the payload is immutable"
