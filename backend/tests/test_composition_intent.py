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

from app.composition.intent import (
    ContractError,
    Figure,
    build_intent,
    check_contract,
    surface_plan,
)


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
    assert contract.devices["pull_quote"].reason.code == "quote.no-verbatim-sentence"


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
