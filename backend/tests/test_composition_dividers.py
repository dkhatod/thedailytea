"""A known divider is removed; a picture prints at most once per article.

The owner's policy (ADR-0075 amendment 03, `harness-local/answers.md` Q33 and Q34). A divider is
evidence about an occurrence - the source's `alt`/`role`, or a name in the asset's path - and it is
removed wherever it appears, counted as an excluded source occurrence. A picture is content that
prints once per article: every later occurrence of the same identity is `picture.repeat` with
`first_printed_at_block`, never `separator.divider`. Shape and repetition do **not** make a
divider. The walk runs against what has **printed**, and within one article.

Identity now suppresses, so it must not collide (Q34, `test_composition_identity.py`): a doubt
prints, and says so.

Classes at risk: 2 (an unbound claim - a recorded height must be the height the page draws),
9 (a silent omission - a suppressed repeat is named), 6 (the neighbour the space closes up to).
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
        paragraph(
            f"Paragraph {n} of the piece, long enough to be a sentence on the page, and it says "
            "one thing at a time."
        )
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
    """Once or five times, the same signal: what the asset is, not that it came back."""
    body = story({4: image(LINEBREAK), 11: image(LINEBREAK)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 11: DIVIDER})
    rows = separators(contract)
    assert [row.blocks for row in rows] == [(4,), (11,)]
    assert {row.reason.code for row in rows} == {"separator.divider"}
    assert [row.reason.params["evidence"] for row in rows] == ["name", "name"], (
        "not `shape-repeat`: the second copy is deleted for what the asset is, not for repeating"
    )
    assert contract.segmentation.identity_uncertain == (), "a divider is never a repeat"
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 not in printed and 11 not in printed


# 2. A shape is not evidence of intent --------------------------------------


def test_a_wide_screenshot_with_no_name_prints_once():
    """4.17:1 at 157.8px looks like a rule, and it is content: the shape never decides."""
    body = story({4: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT})
    assert separators(contract) == [], "shape alone is never a divider (amendment 03, item 1)"
    pictures = drawn_pictures(surface_plan(contract))
    assert [row["block"] for row in pictures] == [4], "the screenshot prints"
    assert pictures[0]["height_px"] == pytest.approx(157.8, abs=0.1), (
        "at the height the reader meets: 600 wide upscaled to the 657.6px column"
    )
    below = [row for row in contract.findings if row.code == "pagination.picture-below-floor"]
    assert [row.params["block"] for row in below] == [4], (
        "and the paper says why it is short: the existing below-floor note, not a deletion"
    )


def test_a_wide_screenshot_that_repeats_is_a_repeat_and_not_a_divider():
    """Amendment 03: a repeated screenshot prints once, recorded as a repeat, never a rule."""
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    assert separators(contract) == [], "no shape makes this occurrence a divider"
    assert [row.start for row in repeats(contract)] == [11]
    assert repeats(contract)[0].reason.params == {
        "block": 11,
        "identity": identity_of(PICTURE),
        "first_printed_at_block": 4,
    }
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4]


def test_a_hairline_strip_prints_until_it_repeats():
    """12:1 at 54.8px is the most rule-like shape in the corpus, and it is still a picture."""
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: WIDE, 11: WIDE})
    assert separators(contract) == [], "not a divider, whatever the ratio"
    assert [row.start for row in repeats(contract)] == [11]
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4]


def test_two_distinct_wide_screenshots_both_print():
    """Identity has nothing to do with it, and neither has a first occurrence without a repeat."""
    body = story({4: image(PICTURE), 11: image(GRAPHIC_URL)})
    contract = build_intent(material(body), image_shapes={4: SCREENSHOT, 11: SCREENSHOT})
    assert separators(contract) == [], "each occurrence is the first of its own identity"
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4, 11]
    assert contract.segmentation.identity_uncertain == (), "neither is a repeat of the other"


# 3. A picture prints at most once per article ----------------------------------


def repeats(contract) -> list:
    """The suppressed repeats, read from the one exclusion list every record comes from."""
    return [row for row in contract.exclusions if row.reason.code == "picture.repeat"]


def test_a_repeat_without_divider_evidence_is_suppressed_as_a_picture_repeat():
    """Q33 rules 2 and 3: a picture the reader already has, and not a divider.

    Class 9: the occurrence is named, with the block that printed first - never
    `separator.divider`, because nothing about this occurrence says the publisher used a rule.
    """
    body = story({4: image(PICTURE), 11: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: SQUARE, 11: SQUARE})
    assert separators(contract) == [], "a square repeat carries no divider evidence"
    rows = repeats(contract)
    assert [row.start for row in rows] == [11]
    assert rows[0].reason.code == "picture.repeat"
    assert rows[0].reason.params == {
        "block": 11,
        "identity": identity_of(PICTURE),
        "first_printed_at_block": 4,
    }
    assert rows[0].evidence is None, "a repeat claims no boundary"
    assert contract.segmentation.identity_uncertain == (), "proved, not uncertain"
    printed = [row["block"] for row in drawn_blocks(surface_plan(contract))]
    assert 4 in printed and 11 not in printed, "the first prints, the second does not"
    assert printed.index(12) == printed.index(10) + 1, "class 6: the space closes up with no mark"


@pytest.mark.parametrize(
    ("shapes", "why"),
    [
        ({4: PHOTO, 11: PHOTO}, "1.5:1 is never a rule"),
        (None, "no measurement reached the engine, so it cannot call a rule"),
        ({4: GRAPHIC, 11: GRAPHIC}, "219.2px at 3:1 is a picture, however often it comes"),
    ],
)
def test_a_picture_prints_once_whatever_its_shape_or_measurement(shapes, why):
    """Identity alone suppresses now, so every picture is one print, not only a wide short one."""
    contract = build_intent(
        material(story({4: image(PICTURE), 11: image(PICTURE)})), image_shapes=shapes
    )
    assert separators(contract) == [], why
    assert [row.start for row in repeats(contract)] == [11]
    assert [row["block"] for row in drawn_pictures(surface_plan(contract))] == [4]


def test_the_image_heavy_pair_loses_the_strip_and_keeps_the_graphic():
    """`image-heavy` A4 p7 as a test: a named 172.1px strip above a 219.2px graphic.

    The strip is the publisher's `floating_linebreak_600px`, so its name deletes it; the graphic
    is content at 3.00:1 and prints whole.
    """
    body = story({4: image(LINEBREAK), 5: image(GRAPHIC_URL)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 5: GRAPHIC})
    assert [row.blocks for row in separators(contract)] == [(4,)]
    assert separators(contract)[0].reason.params["evidence"] == "name"
    pictures = drawn_pictures(surface_plan(contract))
    assert [row["block"] for row in pictures] == [5], "the graphic is the one picture on the page"
    # Whole, at its own 3.00:1, across the measure the page gave it. The absolute height is a
    # fact about one page's measure, so the test asserts the ratio the picture prints at; the
    # `image-heavy` A4 p7 render said 219.2 for a 657.6 measure, and this page's measure is
    # narrower because the pull quote above it took a column of rows.
    assert pictures[0]["height_px"] == round(pictures[0]["width_px"] / 3, 1), (
        "the graphic prints whole at 3.00:1"
    )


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


def test_the_accounting_counts_a_suppressed_repeat_as_a_picture_not_given():
    """Amendment 03 item 5: the repeat is source and excluded, so the audit keeps it.

    Class 9: a repeat that left both sides would turn a suppression into a silent omission.
    """
    contract = build_intent(
        material(story({4: image(PICTURE), 11: image(PICTURE)})),
        image_shapes={4: SQUARE, 11: SQUARE},
    )
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.pictures] == [4], "one picture printed, once"
    assert [row.block for row in ledger.excluded] == [11], "and the repeat is named in the ledger"
    assert reconcile(ledger, plan=surface_plan(contract)) == []
    totals = {
        name: sum(row[name] for row in contract.accounting.values())
        for name in ("source", "printed", "excluded")
    }
    assert totals == {"source": 18, "printed": 17, "excluded": 1}, "nothing vanishes"
    assert all(r["printed"] + r["excluded"] == r["source"] for r in contract.accounting.values())


def test_every_source_picture_is_printed_or_explicitly_accounted_for():
    """Amendment 03 item 5, on the hardest case: a named divider and a repeat in one article.

    The divider is not content, but it is a source occurrence: it must be in the accounting as
    excluded, with its reason, and not vanish because a rule removed it.
    """
    body = story({4: image(LINEBREAK), 9: image(PICTURE), 14: image(PICTURE)})
    contract = build_intent(material(body), image_shapes={4: DIVIDER, 9: SQUARE, 14: SQUARE})
    reasons = {row.start: row.reason.code for row in contract.exclusions}
    assert reasons == {4: "separator.divider", 14: "picture.repeat"}
    accounted = {row.block for row in emission_ledger(contract).excluded}
    printed = {row["block"] for row in drawn_blocks(surface_plan(contract))}
    assert accounted == {4, 14}, "both suppressed occurrences are named in the ledger"
    assert printed & {4, 14} == set(), "and neither is drawn"
    assert sum(row["source"] for row in contract.accounting.values()) == 18, (
        "every source block, the divider included"
    )
    assert sum(row["excluded"] for row in contract.accounting.values()) == 2


def test_a_photo_set_prints_each_picture_once():
    """Six pictures and one repeat: the repeat is suppressed, the distinct ones print."""
    body: list[dict] = [paragraph("A short note introducing the set of pictures that follows.")]
    for n in range(6):
        body.append(image(PICTURE if n in (1, 3) else f"https://example.invalid/shot-{n}.png"))
        body.append(paragraph(f"Caption {n} under the picture, one line of text in the set."))
    body.append(paragraph("The closing note thanks the people who lent the prints for the set."))
    contract = build_intent(material(body))
    assert separators(contract) == [], "no shape and no name, so none of them is a rule"
    printed = {row["block"] for row in drawn_blocks(surface_plan(contract))}
    assert {1, 3, 5, 9, 11} <= printed and 7 not in printed, "the second copy is the suppressed one"
    assert [row.start for row in repeats(contract)] == [7]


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
    """The chain rule: a copy deleted as a divider never printed, so the next one is the first.

    Amendment 03 item 2: an earlier **excluded** occurrence is not a print. The evidence is on the
    occurrence, not on the asset - one copy carries `alt: "divider rule"` - so the same identity is
    a rule once and a picture once, and no repeat is recorded.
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
    assert contract.segmentation.identity_uncertain == (), "there is no earlier print to repeat"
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
    """One rule, one home: `segment()` is per item, so across items nothing is suppressed.

    Two stories' photographs are a curation question for the edition, not a repeat (item 3), and
    the same divider is judged on each occurrence's own evidence.
    """
    first = segment(story_item(PICTURE), item_title="First")
    second = segment(story_item(PICTURE), item_title="Second")
    assert first.exclusions == (), "the first story prints its picture"
    assert second.exclusions == (), "and the second story prints the same picture on its own"

    first_divider = segment(story_item(LINEBREAK), item_title="First", image_shapes={1: DIVIDER})
    second_divider = segment(story_item(LINEBREAK), item_title="Second", image_shapes={1: DIVIDER})
    assert [row.blocks for row in first_divider.separators] == [(1,)]
    assert [row.blocks for row in second_divider.separators] == [(1,)], (
        "the same asset in the second story is judged on its own evidence, not on the first story"
    )


def test_the_rule_changes_nothing_in_the_source():
    body = story({4: image(LINEBREAK), 11: image(LINEBREAK)})
    source = material(body, plate=LINEBREAK)
    before = repr(source)
    build_intent(source, image_shapes={4: DIVIDER, 11: DIVIDER})
    assert repr(source) == before, "recorded at print time; the payload is immutable"
