"""S1g: one payload is not one story, and a page must not dress it as one.

The reviewer's finding: a newsletter payload carries sponsor copy, a second item's
title, and closing matter; the slice printed all of it under the lead's running title,
which implies it belongs to the lead. Measured: 2 of 12 A4 pages (long-read) and 1 of
15 (image-heavy) carried promo or closing matter under the lead's title.

Source fidelity is not editorial identity: the blocks stay accounted for, they are not
dressed as the lead. Each test below is one half of that sentence:

1. boundaries are derived from the payload's own structure, with the rule that fired;
2. where the rules cannot decide, the page says so (`boundary.unresolved`);
3. sponsor material is excluded with a reason, and printed + excluded = source per kind;
4. no page prints material under a title that is not its own;
5. the ledger stays at zero findings for what prints.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

from app.composition.intent import (
    build_intent,
    check_contract,
    surface_plan,
)
from app.composition.intent.segments import (
    CLOSING_MARKER,
    KIND_CLOSING,
    KIND_LEDE,
    KIND_OTHER,
    KIND_SECTION,
    KIND_SPONSOR,
    segment,
)

ROOT = Path(__file__).resolve().parents[2]
WORKBENCH = ROOT / "scripts" / "composition_workbench" / "directions.py"


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def heading(text):
    return {"kind": "heading", "text": text}


def item(item_id, title, blocks):
    return {
        "id": item_id,
        "title": title,
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{item_id}",
        "body": blocks,
        "image": None,
    }


LEAD = [
    paragraph("The harbour clock is wrong on purpose, and the town keeps it that way."),
    paragraph("We walked the seawall before dawn and counted the chimes."),
    heading("The keeper of the dial"),
    paragraph("He has had the key since the ferry stopped running in the spring."),
    paragraph("A word from our sponsor"),
    paragraph("Our sponsor makes sturdy boots in three colours and ships them free."),
    {"kind": "image", "url": "https://example.invalid/boots.png", "alt": "boots"},
    heading("The tide comes for the workshop"),
    paragraph("When the water rises, the line on the wall rises with it."),
    paragraph("The tension is this:"),
    paragraph("The town calls a wrong clock a kind of honesty, and the keeper agrees."),
    heading("Notes from the other desk"),
    paragraph("That desk keeps its own record in pencil."),
    paragraph("Subscribe now"),
    paragraph("You can also leave a comment below."),
    paragraph("Send us a tip if you liked the walk."),
]

OTHER_TITLE = "Notes from the other desk"


def material():
    return {
        "schema": 1,
        "name": "segment payload",
        "blurb": "Invented text, so the case reproduces from the repository alone.",
        "sections": [],
        "items": [
            item("item-00", "The clock that is wrong on purpose", LEAD),
            item("item-01", OTHER_TITLE, [paragraph("A second item, held, and named.")]),
        ],
    }


def test_boundaries_come_from_the_payloads_own_structure():
    found = segment(
        LEAD,
        item_title="The clock that is wrong on purpose",
        other_titles=[("item-01", OTHER_TITLE)],
    )
    assert [(row.kind, row.start, row.end) for row in found.segments] == [
        (KIND_LEDE, 0, 2),
        (KIND_SECTION, 2, 4),
        (KIND_SPONSOR, 4, 7),
        (KIND_SECTION, 7, 11),
        (KIND_OTHER, 11, 13),
        (KIND_CLOSING, 13, 16),
    ]
    # The evidence is the rule that fired, per boundary, not a guess about the text.
    assert [row.evidence.code for row in found.segments] == [
        "boundary.lede-start",
        "boundary.section",
        "boundary.sponsor",
        "boundary.section",
        "boundary.item-title",
        "boundary.closing",
    ]
    assert found.segments[1].title == "The keeper of the dial"
    assert found.segments[2].evidence.params["cap"] == 10
    assert found.segments[2].evidence.params["at_cap"] is False
    # A second item's title is named by the material, not by a guess about style.
    assert found.segments[4].title == OTHER_TITLE
    assert found.segments[4].evidence.params["item"] == "item-01"


def test_a_boundary_the_rules_cannot_establish_is_reported_not_invented():
    found = segment(
        LEAD,
        item_title="The clock that is wrong on purpose",
        other_titles=[("item-01", OTHER_TITLE)],
    )
    assert [gap.at for gap in found.gaps] == [9, 14, 15], "one seam per undecided block"
    # Each block is still accounted for: an unresolved seam is not a silent removal.
    owner = found.owner(9)
    assert (owner.kind, owner.start, owner.end) == (KIND_SECTION, 7, 11)


def test_paid_copy_and_prompts_are_excluded_by_their_own_evidence():
    contract = build_intent(material())
    excluded = [(row.start, row.end) for row in contract.exclusions]
    assert excluded == [(4, 7), (13, 14)]
    assert set(contract.exclusions[0].evidence_codes) == {
        "boundary.sponsor",
        "exclude.sponsor-copy",
    }
    assert contract.pages, "an exclusion never leaves the edition with no page"


def test_printed_plus_excluded_equals_source_per_kind():
    contract = build_intent(material())
    accounting = contract.accounting
    assert set(accounting) == {KIND_LEDE, KIND_SECTION, KIND_SPONSOR, KIND_OTHER, KIND_CLOSING}
    for kind, row in accounting.items():
        assert row["printed"] + row["excluded"] == row["source"], kind
    assert accounting[KIND_SPONSOR] == {"source": 3, "printed": 0, "excluded": 3}
    # Both items print now (TASK-DK0291): `printed` is every item's rows less what each dropped.
    # The per-kind closure above is the invariant; this is its total, counted from the pages.
    printed_rows = sum(
        len(range(span.start, span.end)) for page in contract.pages for span in page.ranges
    )
    assert sum(row["printed"] for row in accounting.values()) == printed_rows


def test_no_page_prints_material_under_a_title_that_is_not_its_own():
    contract = build_intent(material())
    plan = surface_plan(contract)
    lead_title = "The clock that is wrong on purpose"
    seen = set()
    for page in plan["pages"]:
        if not page.get("regions"):
            continue
        segment = page["segment"]
        seen.add(segment["kind"])
        expected = segment["title"] or ""
        for region in page["regions"]:
            title = region["blocks"]["title"]
            assert title == expected, (page["number"], segment, title)
            if segment["kind"] == KIND_OTHER:
                assert title == OTHER_TITLE, "another story prints under its own title"
            if title in (lead_title, OTHER_TITLE):
                # A closing run that keeps the item's material is named by the item (TASK-DK0270).
                # Since TASK-DK0291 every item opens its own `lede`, so the rule is stated per
                # item: a page's head names the piece it opens, whichever item owns that piece.
                item_of = {row.number: row.item for row in contract.pages}[page["number"]]
                own = {i["id"]: str(i.get("title") or "") for i in material()["items"]}
                assert title == own.get(item_of) or segment["kind"] in (
                    KIND_OTHER,
                    KIND_SECTION,
                    KIND_CLOSING,
                ), (page["number"], item_of, title, segment["kind"])
    # A fold gives one page two pieces; the later one names itself where it starts (Q44 item 5).
    assert seen <= {KIND_LEDE, KIND_SECTION, KIND_OTHER, KIND_CLOSING}
    openers = {
        row["section_opener"]["title"]
        for page in plan["pages"] for region in page.get("regions") or ()
        for row in region["blocks"]["body"] if row.get("section_opener")
    }
    assert "closing matter" not in openers, "the tail's own opener is excluded, so it heads none"


def test_a_page_never_straddles_a_story_boundary():
    """A section keeps the text flowing; another story takes its own page.

    The test is about *stories*, not segments: a section mark gives a page its own head without
    starting a page. Furniture is not a story, so a thin closing row may join the page before it
    without giving that page two stories (Q44 item 5).
    """
    contract = build_intent(material())
    stories = {
        row.start: "lead" if row.kind in (KIND_LEDE, KIND_SECTION) else row.kind
        for row in contract.segmentation.segments
    }
    for page in surface_plan(contract)["pages"]:
        blocks = [
            index
            for region in page.get("regions", ())
            for row in region["blocks"]["body"]
            for index in [row["block"]]
        ]
        owners = {stories[contract.segmentation.owner(index).start] for index in blocks}
        assert len(owners - {KIND_CLOSING}) <= 1, (page["number"], owners)
        if blocks and "lead" not in owners:
            # Another story or closing matter starts its own page, under its own name.
            started = contract.segmentation.owner(blocks[0])
            assert page["segment"]["start"] == started.start


def test_an_unresolved_boundary_reaches_the_page_that_carries_it():
    contract = build_intent(material())
    plan = surface_plan(contract)
    carrying = [
        page
        for page in plan["pages"]
        if any(span["start"] <= 9 < span["end"] for span in page.get("ranges", ()))
    ]
    assert carrying, "block 9 is printed, so some page carries it"
    assert [row["reason"]["code"] for row in carrying[0]["unresolved"]] == ["boundary.unresolved"]
    assert carrying[0]["unresolved"][0]["at"] == 9


def test_a_block_that_is_neither_printed_nor_excluded_is_a_finding():
    """The guarantee the exclusion must not weaken: no silent drop, ever.

    Removing the exclusion from a built contract is the counterexample: the paid blocks are
    then neither printed nor accounted for, and the check says so by block number.
    """
    material_payload = material()
    contract = build_intent(material_payload)
    undeclared = replace(contract, exclusions=())
    findings = check_contract(undeclared, material_payload)
    omitted = next(finding for finding in findings if finding.code == "body.omitted")
    assert omitted.params["blocks"] == [4, 5, 6, 13]
    # The excluded picture is unaccounted too, and the picture count says so.
    assert [finding.code for finding in findings] == ["body.omitted", "range.picture-count"]


def test_the_closing_vocabulary_matches_the_prototype_it_replaces():
    """ADR-0068's prototype list lives in the workbench; this is the production home.

    The two lists must agree, so the vocabulary cannot drift into two copies.
    """
    tree = ast.parse(WORKBENCH.read_text())
    chrome = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name) and target.id == "CHROME"
    )
    unmatched = [phrase for phrase in chrome if not CLOSING_MARKER.search(phrase)]
    assert unmatched == [], f"the prototype knows phrases the closing rule does not: {unmatched}"


# 6. A short source block, and what it is (owner's Q18, amended by Q21) --------------
#
# `long-read` block 3 is the text `I.` — a stray numeral between the disclosure and the drop-cap
# opening. Q18's rule (`<12 chars` and no sentence-ending punctuation) names the class and keeps
# printing it, but it does not catch `I.`, because `I.` ends in a period. Q21: one predicate in
# the module that already says what kind of block this is, three verdicts plus "uncertain", and
# source element evidence wins over text shape. Nothing prints differently, nothing is refused.

def test_the_short_block_classifier_separates_a_mark_from_a_sentence_and_a_fragment():
    from app.composition.intent.segments import short_block_kind

    assert short_block_kind("paragraph", "I.") == "marker", "a roman numeral is a section mark"
    assert short_block_kind("paragraph", "II.") == "marker", "and so is the next one"
    assert short_block_kind("paragraph", "Go.") == "sentence", "a short sentence is a sentence"
    assert short_block_kind("paragraph", "Following") == "fragment", "a bare word is a fragment"
    assert short_block_kind("heading", "Go.") == "marker", (
        "source element evidence wins over text shape: a heading is a mark"
    )
    assert short_block_kind("paragraph", "A whole sentence of ordinary length.") is None, (
        "a block that is not short is not this question"
    )
    assert short_block_kind("list", "I.") == "uncertain", (
        "the rules say nothing about a short list row, and saying so is the answer"
    )


def test_a_mark_prints_where_it_printed_and_changes_nothing():
    body = [
        {"kind": "paragraph", "text": "A disclosure line, printed as a note on the front page."},
        {"kind": "paragraph", "text": "I."},
        {
            "kind": "paragraph",
            "text": "A year ago, when the first controls arrived, the pattern held.",
        },
        {"kind": "paragraph", "text": "II."},
        {"kind": "paragraph", "text": "The second part of the piece, in the same words."},
    ]
    payload = material()
    payload["items"] = [item("item-00", "A piece with two marks", body)]
    contract = build_intent(payload)
    marks = [(row.block, row.kind, row.text, row.source_element) for row in contract.short_blocks]
    assert marks == [(1, "marker", "I.", "paragraph"), (3, "marker", "II.", "paragraph")]
    plan = surface_plan(contract)
    drawn = [
        (row["block"], row["kind"])
        for region in plan["pages"][0]["regions"]
        for row in region["blocks"]["body"]
    ]
    assert [block for block, _kind in drawn] == [0, 1, 2, 3, 4], (
        "each mark keeps its text and its position: nothing is merged, dropped or reflowed"
    )
    assert not [f for f in contract.findings if "fragment" in f.code], (
        "classification is not a refusal: a fragment is named on the record, never thrown"
    )
