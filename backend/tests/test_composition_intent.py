"""S1: the intent contract v0 (ADR-0072 §6a, milestone before F2).

These tests hold the slice's four promises, on material built here so the test
never needs the git-ignored frozen snapshots:

1. every displayed range maps to the input, and its text is verbatim;
2. the opening and the continuation partition the lead: nothing lost, nothing
   printed twice;
3. every device used *or withheld* carries a `{kind, code, params}` reason;
4. withholding is allowed, and it is not an error.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import (
    ContractError,
    Figure,
    Sentence,
    build_intent,
    check_contract,
    emission_ledger,
    reconcile,
    surface_plan,
)
from tests._multi import filling_lead


def item(ident, *, title, blocks, image=None, source="A Source", deck=""):
    return {
        "id": ident,
        "title": title,
        "source": source,
        "byline": source,
        "deck": deck,
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": blocks,
        "image": image,
    }


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def material(*items):
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def long_item(blocks=20):
    body = [
        paragraph(f"Paragraph {n} of the lead, long enough to be a sentence.")
        for n in range(blocks)
    ]
    body[3] = paragraph(
        "The room held 41 people and one white egret, which is the number that matters."
    )
    return item(
        "item-00", title="The lead", blocks=body, image={"url": "https://example.invalid/lead.png"}
    )


# 1. Traceability ---------------------------------------------------------


def test_every_displayed_range_maps_to_the_frozen_input():
    source = material(long_item())
    contract = build_intent(source)

    assert check_contract(contract, source) == []

    lead_body = source["items"][0]["body"]
    for page in contract.pages:
        for passage in page.passages:
            assert 0 <= passage.range.start < passage.range.end <= len(lead_body)
            for index, text in zip(
                range(passage.range.start, passage.range.end), passage.texts, strict=True
            ):
                assert text == lead_body[index].get("text"), "displayed text must be the input text"


def test_invented_text_is_a_violation_not_a_display():
    source = material(long_item())
    contract = build_intent(source)
    page = contract.pages[0]
    passage = page.passages[0]
    object.__setattr__(passage, "texts", ("A sentence nobody wrote.",))

    codes = [finding.code for finding in check_contract(contract, source)]
    assert "range.text-not-in-source" in codes


# 2. A real continuation --------------------------------------------------


def test_the_pages_partition_the_lead_without_loss_or_duplication():
    source = material(long_item(blocks=20))
    contract = build_intent(source)

    first, second = contract.pages[0], contract.pages[1]
    assert first.role == "front"
    assert second.role == "reading"
    covered = [
        index for page in contract.pages for r in page.ranges for index in range(r.start, r.end)
    ]
    assert covered == list(range(20)), "each block printed once, in order"


def test_the_continuation_names_where_it_resumes():
    contract = build_intent(material(long_item(blocks=20)))
    continuation = contract.pages[1]
    assert continuation.jump_head is not None
    assert continuation.jump_head.startswith("continued")
    # The resumed range starts where the opening stopped.
    assert continuation.ranges[0].start == contract.pages[0].ranges[-1].end


# 3. Every device carries a reason ---------------------------------------


def test_every_device_used_or_withheld_carries_a_structured_reason():
    contract = build_intent(material(long_item()))
    assert contract.devices, "the contract must state a verdict for each device it considered"
    for name, device in contract.devices.items():
        assert device.reason.kind, name
        assert device.reason.code, name
        assert isinstance(device.reason.params, dict), name
        if device.used:
            assert device.payload is not None, f"{name} used without something to print"


def test_a_number_with_its_clause_is_a_figure_candidate():
    contract = build_intent(material(long_item()))
    figure = contract.devices["figure"]
    assert figure.used
    assert isinstance(figure.payload, Figure)
    assert "41" in figure.payload.value
    assert "egret" in figure.payload.clause
    assert figure.payload.range.end - figure.payload.range.start == 1


def test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them():
    sparse = material(
        item(
            "item-00", title="A short note", blocks=[paragraph("Two sentences only. Nothing more.")]
        )
    )
    contract = build_intent(sparse)

    assert contract.pages[0].role == "front"
    assert contract.structure["continuation"].used is False
    assert contract.structure["continuation"].reason.code == "continuation.not-enough-substance"
    assert contract.devices["figure"].used is False
    assert contract.devices["figure"].reason.code == "figure.no-number-in-source"
    # Withholding is a rendered outcome: the page says so, it does not pretend.
    codes = [finding.code for finding in check_contract(contract, sparse)]
    assert codes == []


def test_a_lead_without_a_quotable_sentence_withholds_the_quote():
    source = material(
        item(
            "item-00",
            title="No quote here",
            blocks=[paragraph("Short. "), paragraph("Also short.")],
        ),
    )
    contract = build_intent(source)
    assert contract.devices["pull_quote"].used is False
    assert contract.devices["pull_quote"].reason.code == "no-quotable-sentence"


# 4. Images are occurrences, not decorations ------------------------------


def test_printed_pictures_match_the_pictures_in_displayed_ranges():
    body = [paragraph(f"Paragraph {n}.") for n in range(12)]
    body[6] = {"kind": "image", "url": "https://example.invalid/inline.png"}
    source = material(item("item-00", title="With a picture", blocks=body))
    contract = build_intent(source)

    in_ranges = sum(
        1
        for page in contract.pages
        for r in page.ranges
        for block in source["items"][0]["body"][r.start : r.end]
        if block["kind"] == "image"
    )
    printed = [url for page in contract.pages for url in page.pictures]
    assert len(printed) == in_ranges
    assert "https://example.invalid/inline.png" in printed


# 5. Determinism, and the plan the renderer draws -------------------------


def test_the_contract_is_deterministic():
    source = material(long_item(), item("item-01", title="Second", blocks=[paragraph("x")]))
    assert build_intent(source).as_dict() == build_intent(source).as_dict()


def test_the_surface_plan_draws_the_same_ranges_as_the_contract():
    source = material(long_item())
    contract = build_intent(source)
    plan = surface_plan(contract, shape="a4")

    drawn = [
        (region["range"]["start"], region["range"]["end"])
        for page in plan["pages"]
        for region in page.get("regions", ())
        if region.get("ranges")
    ]
    contract_ranges = [(r.start, r.end) for page in contract.pages for r in page.ranges]
    assert drawn == contract_ranges
    assert json.dumps(plan, sort_keys=True) == json.dumps(
        surface_plan(contract, shape="a4"), sort_keys=True
    )


def test_a_source_that_is_not_the_frozen_shape_is_refused():
    try:
        build_intent({"items": []})
    except ContractError as error:
        assert "no items" in str(error)
    else:  # pragma: no cover
        raise AssertionError("an empty edition must be refused, not silently composed")


# 6. Emphasis repeats text; it never replaces a paragraph --------------------
#
# The first S1 slice marked a block "claimed" by a device and then drew only the
# device's sentence, so 174 to 460 characters of each source paragraph vanished
# from the reading flow. A device may repeat a sentence; it may not stand in for
# the paragraph it came from.


def paragraph_of_several_sentences(block, opening):
    return [
        paragraph("A plain opener for the piece, with no figure in it at all."),
        paragraph(
            "The council counted 41 people in the room. That count is the one the report "
            "repeats on every page."
        ),
        paragraph(
            "We drove out to the wetlands at dawn, and the stillness there is the thing I "
            "keep coming back to on the long walk home."
        ),
        *[paragraph(f"Filler {n}: more text to hold the measure on this page.") for n in range(9)],
    ]


def drawn_blocks(plan):
    """Every body block the plan asks a renderer to draw, in page order."""
    return [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def test_a_multi_sentence_paragraph_prints_in_full_and_the_quote_repeats_it():
    source = material(
        item("item-00", title="With a quote", blocks=paragraph_of_several_sentences(None, None))
    )
    contract = build_intent(source)
    plan = surface_plan(contract)
    body = source["items"][0]["body"]

    quote = contract.devices["pull_quote"]
    assert quote.used and quote.repeats, "a pull quote repeats text; it does not replace it"
    assert isinstance(quote.payload, Sentence)

    drawn = {block["block"]: block for block in drawn_blocks(plan) if block["kind"] == "paragraph"}
    quoted_from = quote.payload.range.start
    assert drawn[quoted_from]["text"] == body[quoted_from]["text"], (
        "the quoted paragraph must still print in full, in the reading flow"
    )

    story = next(
        region
        for page in plan["pages"]
        for region in page.get("regions", ())
        if region.get("pull_quote")
    )
    assert story["repeat"] is True, "the quote must be labelled as a repeat, not a substitute"
    assert quote.payload.text in body[quoted_from]["text"]


def test_a_figure_repeats_its_clause_and_the_paragraph_still_prints_in_full():
    source = material(
        item("item-00", title="With a figure", blocks=paragraph_of_several_sentences(None, None))
    )
    contract = build_intent(source)
    plan = surface_plan(contract)
    body = source["items"][0]["body"]

    figure = contract.devices["figure"]
    assert figure.used and figure.repeats
    assert isinstance(figure.payload, Figure)
    drawn = {block["block"]: block for block in drawn_blocks(plan) if block["kind"] == "paragraph"}
    figure_block = figure.payload.range.start
    assert drawn[figure_block]["text"] == body[figure_block]["text"]

    stat = next(
        region
        for page in plan["pages"]
        for region in page.get("regions", ())
        if region["role"] == "stat"
    )
    assert stat["repeat"] is True
    assert figure.payload.clause in body[figure_block]["text"]


def test_no_drawn_paragraph_is_a_fragment_of_its_source_block():
    source = material(
        item("item-00", title="Full text", blocks=paragraph_of_several_sentences(None, None))
    )
    contract = build_intent(source)
    body = source["items"][0]["body"]
    for block in drawn_blocks(surface_plan(contract)):
        if block["kind"] != "paragraph":
            continue
        assert block["text"] == body[block["block"]]["text"], (
            "every drawn paragraph is the whole block"
        )


# 7. The emission ledger: what was rendered, not what was declared -------------


def image(url):
    return {"kind": "image", "url": url}


def with_pictures(blocks=20):
    body = [
        paragraph(
            f"Paragraph {n} of the piece, long enough to be a sentence, and it says one thing "
            "at a time."
        )
        for n in range(blocks)
    ]
    body[3] = image("https://example.invalid/one.png")
    body[9] = image("https://example.invalid/two.png")
    body[12] = image("https://example.invalid/three.png")  # a third picture, a third identity
    return material(item("item-00", title="Pictures", blocks=body))


def test_the_ledger_lists_every_source_block_once_in_reading_order():
    source = with_pictures()
    ledger = emission_ledger(build_intent(source))

    assert [row.block for row in ledger.reading] == list(range(len(source["items"][0]["body"])))
    assert [row.occurrence for row in ledger.pictures] == [0, 1, 2]
    assert reconcile(ledger, plan=surface_plan(build_intent(source))) == []


def test_a_removed_picture_is_a_finding():
    source = with_pictures()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)

    # The renderer drops the first picture and keeps every word.
    first = next(
        region
        for page in plan["pages"]
        for region in page.get("regions", ())
        if any(block["kind"] == "image" for block in region["blocks"]["body"])
    )
    first["blocks"]["body"] = [
        block for block in first["blocks"]["body"] if block["kind"] != "image"
    ]

    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.picture-missing" in codes


def test_a_removed_header_picture_is_a_finding_even_though_the_text_is_intact():
    source = with_pictures()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    # Pictures move between pages as capacity changes, so find the page that holds the
    # first occurrence rather than assuming which page it lands on.
    regions = [region for page in plan["pages"] for region in page.get("regions", ())]
    holder = next(
        region
        for region in regions
        if any(block.get("occurrence") == 0 for block in region["blocks"]["body"])
    )
    holder["blocks"]["body"] = [
        block for block in holder["blocks"]["body"] if block.get("occurrence") != 0
    ]

    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.picture-missing" in codes
    assert any(finding.params.get("occurrence") == 0 for finding in reconcile(ledger, plan=plan))


def test_an_emptied_paragraph_is_a_finding():
    source = with_pictures()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    drawn_blocks(plan)[0]["text"] = ""

    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.text-missing" in codes


def test_a_paragraph_replaced_by_a_sentence_is_a_finding():
    # This was the reviewer's finding on the first slice: a device printed one
    # sentence of a 555-character paragraph and the rest of the paragraph vanished.
    source = material(
        item("item-00", title="Two sentences", blocks=paragraph_of_several_sentences(None, None))
    )
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    two_sentence = next(block for block in drawn_blocks(plan) if block["text"].count(". ") == 1)
    two_sentence["text"] = two_sentence["text"].split(". ")[0] + "."

    findings = reconcile(ledger, plan=plan)
    codes = [finding.code for finding in findings]
    assert "ledger.text-truncated" in codes
    assert any(
        finding.params.get("source_chars", 0) > finding.params.get("drawn_chars", 0)
        for finding in findings
    )


def test_a_repeated_url_is_suppressed_and_a_divider_is_named_as_one():
    """A picture prints at most once per article, and evidence makes a block a divider (Q33).

    Two occurrences of one URL are one print: the second is `picture.repeat` with
    `first_printed_at_block`; a stated 12:1 strip is a picture too, not a rule.
    """
    source = with_pictures()
    source["items"][0]["body"][12] = image("https://example.invalid/one.png")  # the repeat

    contract = build_intent(source)
    ledger = emission_ledger(contract)
    one = [row for row in ledger.pictures if row.url == "https://example.invalid/one.png"]
    assert [row.block for row in one] == [3], "one identity, one print, numbered in source order"
    repeats = [row for row in contract.exclusions if row.reason.code == "picture.repeat"]
    assert [row.start for row in repeats] == [12]
    assert repeats[0].reason.params["first_printed_at_block"] == 3
    assert contract.identity_uncertain == (), "a proved repeat is not an uncertain one"
    assert contract.segmentation.separators == (), "nothing was called a divider on identity alone"
    drawn = [
        block.get("occurrence")
        for page in surface_plan(contract)["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
        if block["kind"] == "image"
    ]
    assert drawn == [row.occurrence for row in ledger.pictures], (
        "the pictures drawn are the pictures the ledger expects, in order"
    )

    # The measured shape changes nothing: a 12:1 strip is not a divider, so its repeat is a
    # repeat like any other (amendment 03, item 1).
    strip = build_intent(source, image_shapes={3: (1200, 100), 12: (1200, 100)})
    ledger = emission_ledger(strip)
    assert [row.block for row in ledger.pictures] == [3, 9], "the strip at 12 is the suppressed one"
    rows = [row for row in strip.exclusions if row.reason.code == "picture.repeat"]
    assert [row.blocks for row in rows] == [(12,)]
    assert rows[0].reason.params["first_printed_at_block"] == 3
    drawn = [
        block.get("occurrence")
        for page in surface_plan(strip)["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
        if block["kind"] == "image"
    ]
    assert drawn == [row.occurrence for row in ledger.pictures], (
        "the pictures drawn are the pictures the ledger expects, in order"
    )


def test_a_held_item_is_a_justified_omission_with_a_reason():
    # A second item prints now unless the ceiling stops it (TASK-DK0291): a lead that fills the
    # budget keeps the claim - a held item carries a reason.
    source = material(filling_lead(), item("item-01", title="Second", blocks=[paragraph("x")]))
    ledger = emission_ledger(build_intent(source))
    assert [row.item for row in ledger.omissions] == ["item-big"]
    assert ledger.omissions[0].reason.code == "held.needs-block"
    assert ledger.omissions[0].reason.params


def test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding():
    # The closest realistic way the checker could be fooled: keep every declared
    # range (so a range-based checker passes) and emit no blocks at all.
    source = with_pictures()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)

    declared = [dict(page["ranges"]) for page in plan["pages"] if page.get("ranges")]
    for page in plan["pages"]:
        for region in page.get("regions", ()):
            if "blocks" in region:
                region["blocks"]["body"] = []

    findings = reconcile(ledger, plan=plan)
    codes = [finding.code for finding in findings]
    assert declared, "the plan still declares its ranges: coverage alone proves nothing"
    assert "ledger.count" in codes
    assert "ledger.picture-missing" in codes
    assert not any(code.startswith("range.") for code in codes), (
        "the ledger, not the ranges, decides"
    )


def test_a_held_item_without_a_destination_prints_no_link():
    source = material(filling_lead(), item("item-01", title="Second", blocks=[paragraph("x")]))
    plan = surface_plan(build_intent(source))
    held = [row for page in plan["pages"] for row in page.get("list") or ()]

    assert held, "the held item must be stated, not dropped"
    assert all(row["url"] is None for row in held), "a held item has no destination to link to"
    surface = (
        Path(__file__).resolve().parents[2] / "scripts" / "slice" / "surface" / "slice.js"
    ).read_text()
    assert '|| "#"' not in surface and 'href="#"' not in surface


def test_a_held_item_names_the_edition_not_a_slice():
    """Q84: the close page says "Not in this edition", and no page says "slice" (Q82 §6)."""
    source = material(filling_lead(), item("item-01", title="Second", blocks=[paragraph("x")]))
    contract = build_intent(source)
    plan = surface_plan(contract)
    held = [row for page in plan["pages"] for row in page.get("list") or ()]

    assert held, "the held item must be stated, not dropped"
    assert {row["code"] for row in held} == {"held.needs-block"}, (
        "the plan names a product reason, not a slice of a demo"
    )
    surface = (
        Path(__file__).resolve().parents[2] / "scripts" / "slice" / "surface" / "slice.js"
    ).read_text()
    assert "Not in this edition" in surface, "the close page prints the owner's words"
    assert "not included in this slice" not in surface, "no page prints the old words"
    assert "not-in-this-slice" not in surface and "not-in-this-slice" not in str(plan), (
        "the old reason code survives nowhere a reader could meet it"
    )


def test_the_ledger_reconciles_what_the_renderer_draws():
    source = with_pictures()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)

    def as_drawn(document):
        """A DOM snapshot as scripts/slice/probe-dom.mjs writes it."""
        return {
            "pages": [
                {
                    "id": f"page-{page.get('number')}",
                    "role": page.get("role"),
                    "blocks": [
                        {
                            "block": block["block"],
                            "kind": block["kind"],
                            "text": block.get("text"),
                            "items": block.get("items"),
                            "occurrence": block.get("occurrence"),
                            "url": block.get("url"),
                            "src": block.get("url"),
                            # The probe copies the row's deferral into the DOM, so a block that
                            # prints on a later page says so on the page it reached.
                            "deferred_from": block.get("deferred_from_page"),
                        }
                        for region in page.get("regions", ())
                        for block in region.get("blocks", {}).get("body", ())
                    ],
                    "repeats": [
                        {
                            "device": repeat.device,
                            "text": repeat.text,
                            "value": repeat.value,
                            "clause": repeat.text if repeat.device == "figure" else None,
                            "label": "repeated from the text",
                        }
                        for repeat in ledger.repeats
                    ],
                }
                for page in document["pages"]
                if page.get("regions")
            ]
        }

    drawn = as_drawn(plan)
    assert reconcile(ledger, drawn=drawn) == []

    first_text = next(
        row for row in drawn["pages"][0]["blocks"] if row["kind"] in ("paragraph", "heading")
    )
    first_text["text"] = "A sentence the renderer invented."
    codes = [finding.code for finding in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.text-mismatch" in codes


# 5. The structure device states that the edition runs on, not why --------


def test_a_multi_page_edition_says_only_that_it_runs_past_one_page():
    """`continuation.*` is not a cause: the pages state why the breaks fell where they did.

    A derived "capacity-break" was a second author for a claim the pages already make, and it
    said "capacity" on editions that broke for a deferred picture, a widow or a section start
    (Q82 §4). The structure device may say only the fact it can prove from its own inputs.
    """
    source = material(long_item(blocks=20))
    contract = build_intent(source)
    assert len(contract.pages) > 1, "the fixture must paginate for this test to mean anything"

    continuation = contract.structure["continuation"]
    assert continuation.used is True
    assert continuation.reason.code == "continuation.multi-page"
    assert "capacity" not in continuation.reason.code, "a cause the pages do not state"
    # The close page is added after the paginator has placed the content, so this counts
    # the pages the break decision saw, which is the number the device can honestly state.
    content_pages = [page for page in contract.pages if page.role != "close"]
    assert continuation.reason.params["pages"] == len(content_pages)

    single = build_intent(material(long_item(blocks=5)))
    assert len(single.pages) == 1
    assert single.structure["continuation"].reason.code == "continuation.not-enough-substance"
