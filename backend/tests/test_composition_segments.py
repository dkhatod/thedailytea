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
    emission_ledger,
    reconcile,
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
    assert [(gap.at, gap.reason.code) for gap in found.gaps] == [(9, "boundary.unresolved")]
    # The block is still accounted for: an unresolved seam is not a silent removal.
    owner = found.owner(9)
    assert (owner.kind, owner.start, owner.end) == (KIND_SECTION, 7, 11)


def test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is():
    contract = build_intent(material())
    excluded = [(row.start, row.end) for row in contract.exclusions]
    assert excluded == [(4, 7)]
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
    assert sum(row["printed"] for row in accounting.values()) == len(LEAD) - 3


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
            # A page of closing matter is never dressed as the lead.
            if segment["kind"] == KIND_CLOSING:
                assert title == "", "closing matter carries no story head of its own"
                assert page["running_title"] == "closing matter"
                assert region["blocks"]["label"] == "closing matter"
            if segment["kind"] == KIND_OTHER:
                assert title == OTHER_TITLE, "another story prints under its own title"
            if title in (lead_title, OTHER_TITLE):
                assert (title == lead_title) == (segment["kind"] in (KIND_LEDE, KIND_SECTION))
    # Folding thin pages can give one page two pieces of material; the identity it carries is
    # the newest piece that starts on it, so not every kind needs a page of its own.
    assert KIND_CLOSING in seen
    assert seen <= {KIND_LEDE, KIND_SECTION, KIND_OTHER, KIND_CLOSING}


def test_a_page_never_straddles_a_story_boundary():
    """A section keeps the text flowing; another story or closing matter takes a page.

    The test is about stories, not segments: a section mark gives a page its own head
    without starting a page, because the story continues.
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
        assert len(owners) <= 1, (page["number"], owners)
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


def test_counts_never_float_off_the_source():
    material_payload = material()
    contract = build_intent(material_payload, shape="a4")
    ledger = emission_ledger(contract)
    assert [row.block for row in ledger.excluded] == [4, 5, 6]
    assert reconcile(ledger, plan=surface_plan(contract)) == []
    assert check_contract(contract, material_payload) == []
    assert not [row for row in ledger.reading if row.block in {4, 5, 6}], (
        "an excluded block is never also printed"
    )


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
    assert omitted.params["blocks"] == [4, 5, 6]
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
