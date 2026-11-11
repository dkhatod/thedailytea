"""Counterexamples: ways the ledger was silent about wrong output.

The reviewer found four. Each test here is the counterexample, so the silence
cannot return:

1. a source block kind the ledger does not know vanishes without a finding;
2. an image occurrence is checked by number, not by asset identity;
3. invented emphasis text passes because only the plan's flag was checked;
4. a DOM snapshot is reconciled without being bound to the plan and renderer.

The fifth section is product policy: a figure is withheld unless its salience and
context can be justified, and the withholding carries a reason.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import (
    BlockRange,
    Figure,
    Sentence,
    build_intent,
    check_contract,
    dom_check,
    emission_ledger,
    reconcile,
    surface_plan,
)
from app.composition.intent.ledger import (
    REPEAT_LABEL,
    asset_identity,
    cut_in_characters,
    part_index,
)

ROOT = Path(__file__).resolve().parents[2]


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def item(blocks):
    return {
        "id": "item-00",
        "title": "Counterexample",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": "https://example.invalid/counterexample",
        "body": blocks,
        "image": None,
    }


def material(blocks):
    return {
        "schema": 1,
        "name": "counterexample",
        "blurb": "",
        "sections": [],
        "items": [item(blocks)],
    }


def body_of(n=18):
    return [
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence.") for n in range(n)
    ]


def plan_rows(plan):
    """The plan's own rows: mutating these is how a renderer defect is simulated."""
    return [
        block
        for page in plan["pages"]
        if page.get("regions")
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def drawn_document(ledger, plan):
    """A DOM snapshot as the probe writes it, with the repeats the ledger expects.

    One page holding every row: `id` is the probe's own page key, and the ledger reads it.
    """
    return {
        "pages": [
            {
                "id": "page-1",
                "role": plan["pages"][0].get("role"),
                "blocks": [
                    {
                        "block": block.get("block"),
                        "kind": block.get("kind"),
                        "source_kind": block.get("source_kind"),
                        "text": block.get("text"),
                        "items": block.get("items"),
                        "occurrence": block.get("occurrence"),
                        "url": block.get("url"),
                        "src": block.get("url"),
                        # The probe writes `deferred_from` on a picture that prints on a later
                        # page than its source position; the ledger steps around exactly that,
                        # and nothing else, when it compares reading order.
                        "deferred_from": block.get("deferred_from_page"),
                    }
                    for block in plan_rows(plan)
                ],
                "repeats": [
                    {
                        "device": repeat.device,
                        "text": repeat.text,
                        "value": repeat.value,
                        "clause": repeat.text if repeat.device == "figure" else None,
                        "label": REPEAT_LABEL,
                    }
                    for repeat in ledger.repeats
                ],
            }
        ]
    }


# 1. Unsupported block kinds --------------------------------------------------


def test_a_list_block_is_rendered_and_accounted_not_dropped():
    body = body_of()
    body[4] = {"kind": "list", "items": ["A first row", "A second row"]}
    source = material(body)
    contract = build_intent(source)
    ledger = emission_ledger(contract)

    row = next(row for row in ledger.reading if row.block == 4)
    assert row.kind == "list"
    assert row.items == ("A first row", "A second row"), "the list's rows are the source identity"
    assert ledger.unresolved == ()

    plan = surface_plan(contract)
    drawn = next(block for block in plan_rows(plan) if block["block"] == 4)
    assert drawn["kind"] == "list"
    assert tuple(drawn["items"]) == ("A first row", "A second row")
    assert reconcile(ledger, plan=plan) == []
    assert check_contract(contract, source) == []


def test_a_quote_block_is_rendered_and_accounted_not_dropped():
    body = body_of()
    body[5] = {"kind": "quote", "text": "“A quotation the source carries, set apart.”"}
    source = material(body)
    ledger = emission_ledger(build_intent(source))

    row = next(row for row in ledger.reading if row.block == 5)
    assert row.kind == "quote"
    assert row.text == "“A quotation the source carries, set apart.”"
    assert reconcile(ledger, plan=surface_plan(build_intent(source))) == []


def test_an_unknown_block_kind_is_a_finding_not_silence():
    body = body_of()
    body[6] = {"kind": "embed", "url": "https://example.invalid/widget"}
    source = material(body)
    contract = build_intent(source)
    ledger = emission_ledger(contract)

    assert [row.kind for row in ledger.unresolved] == ["embed"]
    assert ledger.unresolved[0].block == 6

    findings = reconcile(ledger, plan=surface_plan(contract))
    codes = [finding.code for finding in findings]
    assert "ledger.unsupported-kind" in codes
    assert any(finding.params.get("kind") == "embed" for finding in findings)
    # and the plan does not pretend: it names the block it could not render
    plan = surface_plan(contract)
    marker = next(block for block in plan_rows(plan) if block["block"] == 6)
    assert marker["kind"] == "unsupported"
    assert marker["source_kind"] == "embed"


# 2. Image identity ----------------------------------------------------------


def test_a_changed_image_url_in_the_plan_is_a_finding():
    body = body_of()
    body[3] = {"kind": "image", "url": "https://example.invalid/one.png"}
    source = material(body)
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)

    row = next(block for block in plan_rows(plan) if block["kind"] == "image")
    row["url"] = "https://example.invalid/swapped.png"

    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.picture-url-mismatch" in codes


def test_a_changed_image_src_in_the_dom_is_a_finding():
    body = body_of()
    body[3] = {"kind": "image", "url": "https://example.invalid/one.png"}
    contract = build_intent(material(body))
    ledger = emission_ledger(contract)
    drawn = drawn_document(ledger, surface_plan(contract))
    assert reconcile(ledger, drawn=drawn) == []

    image = next(row for row in drawn["pages"][0]["blocks"] if row["kind"] == "image")
    image["src"] = "https://example.invalid/another-asset.png"
    codes = [finding.code for finding in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.picture-src-mismatch" in codes


def test_a_resized_copy_of_one_asset_counts_as_one_identity():
    asset = asset_identity(
        "https://substackcdn.com/image/fetch/$s_!Xfmi!,w_1456,c_limit/https%3A%2F%2Fcdn.example%2Fa%2F969c1e39.png"
    )
    plain = asset_identity("https://cdn.example/a/969c1e39.png")
    sized = asset_identity("https://storage.example/images/Plaid-Mock--1100x100---21-.png")
    plain_sized = asset_identity("https://storage.example/images/Plaid-Mock---21-.png")

    assert asset == plain == "cdn.example/a/969c1e39.png"
    assert sized != plain_sized, (
        "a path token is identity-bearing where the host has no resize evidence (Q53)"
    )
    assert asset_identity("https://storage.example/images/Plaid-Mock--1100x100---21-.png") == (
        "storage.example/images/Plaid-Mock--1100x100---21-.png"
    ), "and the case is kept (Q34)"
    assert asset_identity("https://a.example/x/cover.jpg") != asset_identity(
        "https://b.example/y/cover.jpg"
    )
    assert asset_identity("https://example.invalid/a.png") != asset_identity(
        "https://example.invalid/b.png"
    )


def test_a_suppressed_repeat_still_catches_a_swap():
    """The occurrence-identity counterexample, under Q33.

    Two copies of one URL are one print now, so the falsifier is not "same URL twice": the
    pictures that print are matched by occurrence **and** by identity, so a swap is still a
    finding. A repeat with divider evidence (here an `alt` naming a rule) is a divider instead.
    """
    body = body_of()
    body[3] = {"kind": "image", "url": "https://example.invalid/one.png"}
    body[9] = {"kind": "image", "url": "https://example.invalid/one.png"}
    contract = build_intent(material(body))
    ledger = emission_ledger(contract)
    assert [row.occurrence for row in ledger.pictures] == [0], "one identity, one print"
    repeat = next(row for row in contract.exclusions if row.reason.code == "picture.repeat")
    assert repeat.blocks == (9,)
    assert repeat.reason.params == {
        "block": 9,
        "identity": "example.invalid/one.png",
        "first_printed_at_block": 3,
    }
    plan = surface_plan(contract)
    assert reconcile(ledger, plan=plan) == []
    only = next(block for block in plan_rows(plan) if block["kind"] == "image")
    only["url"] = "https://example.invalid/elsewhere.png"
    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.picture-url-mismatch" in codes
    assert any(finding.params.get("occurrence") == 0 for finding in reconcile(ledger, plan=plan))

    # The exception: a divider `alt` is evidence about *that occurrence*, so it is deleted.
    body[9] = {
        "kind": "image",
        "url": "https://example.invalid/one.png",
        "alt": "A divider rule between sections",
    }
    contract = build_intent(material(body))
    ledger = emission_ledger(contract)
    assert [row.occurrence for row in ledger.pictures] == [0], "one identity, one print"
    divider = next(row for row in contract.exclusions if row.reason.code == "separator.divider")
    assert divider.blocks == (9,)
    assert divider.reason.params["evidence"] == "alt"
    assert divider.reason.params["height_px"] is None, "no shape reached the engine"
    assert reconcile(ledger, plan=surface_plan(contract)) == []


# 3. Invented emphasis -------------------------------------------------------


def quotable_material():
    body = [
        paragraph(
            "The council counted 41 people in the room. That count is the one the report "
            "repeats on every page."
        ),
        paragraph(
            "We drove out to the wetlands at dawn, and the stillness there is the thing I "
            "keep coming back to on the long walk home."
        ),
        *[paragraph(f"Filler {n}: more text to hold the measure on this page.") for n in range(16)],
    ]
    return material(body)


def test_an_invented_quote_is_a_finding():
    source = quotable_material()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)

    story = next(
        region
        for page in plan["pages"]
        for region in page.get("regions", ())
        if region.get("pull_quote")
    )
    story["pull_quote"] = "A sentence the source never carried, invented for the drawer."

    codes = [finding.code for finding in reconcile(ledger, plan=plan)]
    assert "ledger.repeat-not-in-source" in codes


def test_a_quote_cited_from_the_wrong_block_is_a_finding():
    source = quotable_material()
    contract = build_intent(source)
    quote = contract.devices["pull_quote"]
    assert isinstance(quote.payload, Sentence)

    sentence = Sentence(quote.payload.text, BlockRange(0, 1))  # cites a block that does not hold it
    quote_replaced = replace(quote, payload=sentence)
    item_devices = {contract.lead.item: {**contract.devices, "pull_quote": quote_replaced}}
    tampered = replace(contract, item_devices=item_devices)
    ledger = emission_ledger(tampered)

    codes = [finding.code for finding in reconcile(ledger, plan=surface_plan(tampered))]
    assert "ledger.repeat-not-in-source" in codes
    assert any(
        finding.params.get("device") == "pull_quote"
        for finding in reconcile(ledger, plan=surface_plan(tampered))
    )


def test_a_figure_whose_value_is_not_in_its_cited_block_is_a_finding():
    source = quotable_material()
    contract = build_intent(source)
    figure = contract.devices["figure"]
    assert figure.payload is not None and isinstance(figure.payload, Figure)

    invented = Figure("999", "Nine hundred and ninety-nine people, said nobody.", BlockRange(0, 1))
    own = {**contract.devices, "figure": replace(figure, payload=invented)}
    item_devices = {contract.lead.item: own}
    tampered = replace(contract, item_devices=item_devices)
    ledger = emission_ledger(tampered)

    codes = [finding.code for finding in reconcile(ledger, plan=surface_plan(tampered))]
    assert "ledger.repeat-not-in-source" in codes


def test_the_drawn_quote_must_match_the_source_and_carry_its_label():
    source = quotable_material()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    repeat = ledger.repeats[0]
    drawn = drawn_document(ledger, plan)
    assert reconcile(ledger, drawn=drawn) == []

    drawn["pages"][0]["repeats"][0]["text"] = "An invented sentence in the drawer."
    codes = [finding.code for finding in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.repeat-mismatch" in codes

    drawn["pages"][0]["repeats"][0]["text"] = repeat.text
    drawn["pages"][0]["repeats"][0]["label"] = ""
    codes = [finding.code for finding in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.repeat-unlabelled" in codes


# 4. A snapshot is current, or it is not checked -----------------------------


def test_a_dom_snapshot_is_bound_to_its_plan_and_renderer():
    source = quotable_material()
    contract = build_intent(source)
    ledger = emission_ledger(contract)
    plan = surface_plan(contract)
    plan_bytes = json.dumps(plan, indent=2).encode()
    surface_bytes = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_bytes()

    def sha(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    dom: dict = drawn_document(ledger, plan)
    dom["plan_sha256"] = sha(plan_bytes)
    dom["surface_sha256"] = sha(surface_bytes)

    status, findings = dom_check(
        ledger, dom, plan_sha256=sha(plan_bytes), surface_sha256=sha(surface_bytes)
    )
    assert status == "current"
    assert findings == []

    status, findings = dom_check(
        ledger, dom, plan_sha256=sha(plan_bytes + b" "), surface_sha256=sha(surface_bytes)
    )
    assert status == "stale-plan"
    assert findings == [], "a stale snapshot is not evidence either way"

    status, findings = dom_check(
        ledger, dom, plan_sha256=sha(plan_bytes), surface_sha256=sha(surface_bytes + b" ")
    )
    assert status == "stale-surface"
    assert findings == []

    status, findings = dom_check(
        ledger, {"pages": []}, plan_sha256=sha(plan_bytes), surface_sha256=sha(surface_bytes)
    )
    assert status == "missing-binding"
    assert findings == []


def test_a_snapshot_that_cannot_be_trusted_is_reported_not_reconciled_to_zero(tmp_path):
    from app.composition.intent import slice_report

    material = json.loads((ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json").read_text())
    surface = ROOT / "scripts" / "slice" / "surface"

    unchecked = slice_report(
        material,
        snapshot="synthetic",
        origin="",
        out_dir=tmp_path,
        surface_dir=surface,
        reconcile_dom=False,
    )
    assert unchecked["dom"]["status"] == "not checked"
    assert unchecked["dom"]["note"], "an unchecked DOM must say so, not read as zero findings"

    absent = slice_report(
        material, snapshot="synthetic", origin="", out_dir=tmp_path, surface_dir=surface
    )
    assert absent["dom"]["status"] == "not present", "no snapshot is not a clean snapshot"

    (tmp_path / "synthetic" / "dom-1440.json").write_text(
        json.dumps({"pages": [], "plan_sha256": "old", "surface_sha256": "old"})
    )
    stale = slice_report(
        material, snapshot="synthetic", origin="", out_dir=tmp_path, surface_dir=surface
    )
    assert stale["dom"]["status"] == "not checked"
    assert "stale" in stale["dom"]["note"].lower()
    assert not any("dom-1440/" in code for code in stale["findings"]), (
        "a stale snapshot must not be reconciled to zero findings, nor to false findings"
    )


# 5. Figure policy: withhold what cannot be justified ------------------------


def with_sentence(sentence: str):
    body = [
        paragraph(sentence),
        *[paragraph("Filler: more text to hold the measure on the page.") for _ in range(17)],
    ]
    return material(body)


def test_a_year_in_a_parenthetical_withholds_the_figure():
    contract = build_intent(
        with_sentence(
            "The action is smaller than the earlier case. (It is also smaller than the 2023 "
            "litigation against the other company, which included 42 states.)"
        )
    )
    figure = contract.devices["figure"]

    assert figure.used is False
    assert figure.reason.code == "figure.withheld"
    assert figure.reason.params["why"] == "parenthetical"
    plan = surface_plan(contract)
    assert not any(
        region["role"] == "stat" for page in plan["pages"] for region in page.get("regions", ())
    )


def test_a_rejected_number_is_recorded_even_when_another_number_is_used():
    body = [
        paragraph("(It is smaller than the 2023 case, which named 42 states.)"),
        paragraph("The office counted 64 boats leaving before the weather turned early."),
        *[paragraph("Filler: more text to hold the measure on the page.") for _ in range(16)],
    ]
    contract = build_intent(material(body))
    figure = contract.devices["figure"]

    assert figure.used is True
    assert isinstance(figure.payload, Figure)
    # "42 states" carries its own meaning now, so it is used, not skipped; the year in the
    # parenthetical is still recorded as rejected.
    assert figure.payload.value == "64 boats"
    skipped = figure.reason.params["skipped"]
    # Both numbers in the parenthetical are recorded as rejected; the used figure comes
    # from the next paragraph, where the count has its noun and its clause.
    assert {row["value"]: row["why"] for row in skipped} == {
        "2023": "parenthetical",
        "42 states.)": "parenthetical",
    }


def test_a_bare_year_is_not_promoted():
    contract = build_intent(
        with_sentence("In 2023 the council met twice and agreed to meet again.")
    )
    figure = contract.devices["figure"]

    assert figure.used is False
    assert figure.reason.code == "figure.withheld"
    assert figure.reason.params["why"] == "year-alone"


def test_a_quantity_with_context_is_printed_with_its_clause():
    contract = build_intent(
        with_sentence(
            "The company lost 12.6 percent of its value, erasing about $500 billion in a day."
        )
    )
    figure = contract.devices["figure"]

    assert figure.used is True
    assert figure.reason.code == "figure.number-with-context"
    assert isinstance(figure.payload, Figure)
    assert "12.6 percent" in figure.payload.value


# --- 6. A paragraph on two pages is one block, and only a record may say so ----
#
# Owner's item-4 rule: a paragraph appears on two pages **if and only if** a
# `paragraph.continued` record names both, with at least two lines on each side. The ledger is
# where "if and only if" is enforced: the pieces are joined into one block and compared with the
# source word for word, and a two-page block with no record stays a count, an extra and a
# duplicate.


def continued_material():
    long_text = " ".join(f"word{n}" for n in range(120))
    return material(
        [
            paragraph(long_text),
            paragraph(long_text.replace("word", "term")),
            paragraph(long_text.replace("word", "item")),
        ]
    )


def continued_plan():
    """A plan in which the paginator continued a paragraph: heights force the break."""
    from app.composition.intent.geometry import A4

    heights = {0: 300.0, 1: 500.0, 2: 300.0}
    contract = build_intent(continued_material(), heights=heights)
    records = [row for row in contract.findings if row.code == "paragraph.continued"]
    assert records, "the fixture must produce a continuation"
    assert A4.capacity(1) > 0
    return contract, surface_plan(contract)


def utf16_units(text: str) -> int:
    """How many UTF-16 code units a string occupies: the unit of a JavaScript string index.

    `"\U0001f600".length` is 2 in the renderer and `len("\U0001f600")` is 1 in Python, so a cut
    stated in this unit is not a Python index. The conversion lives in the ledger, once.
    """
    return len(text.encode("utf-16-le")) // 2


def drawn_pieces(plan) -> dict[str, list[dict[str, Any]]]:
    """The drawn rows as the renderer would draw them: each piece is a *slice* of the source at
    the word boundary the cut fell on, and the cut is stated in UTF-16 code units
    (`data-split-offset-utf16`), never as a re-join of words."""
    pages = []
    for page in plan["pages"]:
        blocks = []
        for region in page.get("regions") or ():
            for row in region.get("blocks", {}).get("body") or ():
                piece = dict(row)
                part = row.get("part")
                if part:
                    text = str(row.get("text") or "")
                    starts = [match.start() for match in re.finditer(r"\S+", text)]
                    cut = starts[len(starts) // 2] if len(starts) > 1 else len(text)
                    piece["text"] = text[:cut] if part["index"] == 1 else text[cut:]
                    piece["part"] = part["index"]
                    piece["split_offset_utf16"] = utf16_units(text[:cut])
                    piece["lines"] = 4
                blocks.append(piece)
        pages.append({"id": f"page-{page['number']}", "blocks": blocks})
    return {"pages": pages}


def test_a_recorded_continuation_reconciles_as_one_block():
    contract, plan = continued_plan()
    ledger = emission_ledger(contract)
    pieces = [row for row in (r for page in plan["pages"] for r in _rows(page)) if row.get("part")]
    assert len(pieces) == 2, "one block, two pieces, both in the plan"
    assert pieces[0]["block"] == pieces[1]["block"]
    assert pieces[0]["part"]["split_after_lines"] == pieces[1]["part"]["split_after_lines"]

    assert [f.code for f in reconcile(ledger, plan=plan)] == [], (
        "the plan states one text per block, on both pieces"
    )
    findings = [f.code for f in reconcile(ledger, drawn=drawn_pieces(plan))]
    assert findings == [], f"the two halves join back into the source's one paragraph: {findings}"


def _rows(page):
    return [
        row
        for region in page.get("regions") or ()
        for row in region.get("blocks", {}).get("body") or ()
    ]


def test_a_two_page_block_without_a_record_is_refused():
    """The exemption is the record, not the shape of the page."""
    contract, plan = continued_plan()
    ledger = emission_ledger(contract)
    drawn = drawn_pieces(plan)
    for page in drawn["pages"]:
        for row in page["blocks"]:
            row["part"] = None
    findings = [f.code for f in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.duplicated" in findings
    assert "ledger.drawn.count" in findings


def test_a_continued_block_is_not_a_duplicate_in_the_contract():
    """`body.duplicated` allows a block twice only when the record names both pages."""
    contract, _ = continued_plan()
    codes = [finding.code for finding in check_contract(contract, continued_material())]
    assert "body.duplicated" not in codes
    stripped = replace(
        contract,
        findings=tuple(row for row in contract.findings if row.code != "paragraph.continued"),
    )
    refused = [finding.code for finding in check_contract(stripped, continued_material())]
    assert "body.duplicated" in refused, "without the record, a block on two pages is a defect"


# 6b. Nothing prints between two halves of one paragraph --------------------------
#
# Owner's Q20: the picture pays. `long-read`'s phone front ended mid-block 5 and page 2 opened
# with the deferred lead photograph, then printed the rest of block 5 — a sentence with a
# photograph in the middle of it. The join paired the halves wherever they came, so the ledger
# called that page clean. The exemption is gone and the break no longer separates them.


def front_page_with_a_deferred_plate_and_a_split():
    """One break carrying both events: a picture defers and a paragraph continues.

    The same numbers as the front-fill counterexample: the plate's floor cannot sit beside the
    reader's start, so the plate waits, and the paragraph behind the start is long enough to be
    cut legally.
    """
    from app.composition.intent.geometry import PHONE
    from app.composition.intent.pagination import Item, paginate

    # Eight lines, not five: `SPLIT_MIN_PARAGRAPH_LINES` refuses to split a paragraph a reader
    # reads as short, so a five-line block has no continuation to place and the break the test is
    # about never happens. Eight lines of the drawn 15px body and its 11.7px gap are 191.7px, and
    # the room after the start is still two lines, so the cut lands where the plate defers
    # (TASK-DK0326).
    return paginate(
        [
            Item(0, "image", 300.0, picture_px=300.0),
            Item(1, "paragraph", 400.0, lines=16, text="The start of the piece."),
            Item(2, "paragraph", 191.7, lines=8, text="The paragraph that has to be cut."),
        ],
        PHONE,
    )


def test_a_deferred_picture_prints_behind_the_tail_not_between_the_halves():
    """The break may carry a deferral and a continuation, but not in that order on the page."""
    fit = front_page_with_a_deferred_plate_and_a_split()
    deferred = [f for f in fit.findings if f.code == "pagination.picture-deferred"]
    continued = [f for f in fit.findings if f.code == "paragraph.continued"]
    assert deferred and deferred[0].params["block"] == 0, "the fixture defers the plate"
    assert continued, "the fixture continues a paragraph at the same break"
    block = continued[0].params["block"]

    # The tail opens the page it continues on; the picture that waited for it follows it, so
    # the two halves are neighbours in the drawn order and nothing prints between them.
    assert fit.pages[0].blocks[-1] == block, "the first half ends the page it was cut on"
    assert fit.pages[1].blocks[:2] == (block, 0), (
        "the reader meets the rest of the sentence first, and the plate after it"
    )


def test_a_block_between_two_halves_of_one_paragraph_is_refused():
    """Class 10's neighbour: material separated from its own sentence, on both artifacts."""
    contract, plan = continued_plan()
    ledger = emission_ledger(contract)
    record = next(f for f in contract.findings if f.code == "paragraph.continued")
    block, to_page = int(record.params["block"]), int(record.params["to_page"])
    assert [f.code for f in reconcile(ledger, plan=plan) if "continued" in f.code] == []
    drawn_codes = [f.code for f in reconcile(ledger, drawn=drawn_pieces(plan))]
    assert not [code for code in drawn_codes if "continued" in code]

    intruder = {
        "kind": "image",
        "block": 99,
        "occurrence": 99,
        "url": "https://example.invalid/between.png",
        "deferred_from_page": 1,
    }

    def put_between(rows):
        at = next(i for i, row in enumerate(rows) if part_index(row) == 2)
        return [*rows[:at], dict(intruder), *rows[at:]]

    # The plan says the picture prints between the halves: refused, with the three facts a
    # reader of the record needs — the block, both pages, and what interrupted them.
    page = plan["pages"][to_page - 1]
    page["regions"][0]["blocks"]["body"] = put_between(page["regions"][0]["blocks"]["body"])
    findings = [f for f in reconcile(ledger, plan=plan) if f.code == "ledger.continued-interrupted"]
    assert findings, "the plan cannot print a block between the halves"
    assert findings[0].params["block"] == block
    assert findings[0].params["to_page"] == to_page
    assert findings[0].params["interrupted_by"] == 99

    # The drawn page says the same, whatever the plan said (class 3).
    contract, plan = continued_plan()
    ledger = emission_ledger(contract)
    drawn = drawn_pieces(plan)
    for page in drawn["pages"]:
        if any(part_index(row) == 2 for row in page["blocks"]):
            page["blocks"] = put_between(page["blocks"])
    drawn_findings = [
        f for f in reconcile(ledger, drawn=drawn) if f.code == "ledger.drawn.continued-interrupted"
    ]
    assert drawn_findings, "the drawn page cannot print a block between the halves"
    assert drawn_findings[0].params["interrupted_by"] == 99


# 6c. A split is faithful to the source, character for character -------------------
#
# `slice.js` split with `text.split(/\s+/)` and re-joined with single spaces, and the ledger
# normalised both sides before comparing — so an NBSP, a double space or a curly quote could
# change on the way through and the check still reported a match. The renderer now cuts at a
# word boundary and each half is a slice; the ledger compares each half with its own slice.
#
# What `<em>` here is: the source carries the six literal characters `<`, `e`, `m`, `>`. The
# surface draws a block's text as a text node (`textContent`, asserted below), so there are no
# inline elements for a split to cut through, and these tests prove characters survive the cut —
# they prove nothing about styled markup, because the renderer has none.

EXACT = (
    "The first sentence keeps\u00a0its no-break space.  Then a double space follows. "
    "A quote reads \u201clike this\u201d and an <em>inline</em> span is its own characters. "
) * 14  # 14, not 6: 500px is 22 lines at the drawn 15px body, 1949 characters at 87.7 a line


def exact_material():
    return material(
        [paragraph("A short opening paragraph, long enough to be a line."), paragraph(EXACT)]
    )


def exact_plan():
    contract = build_intent(exact_material(), heights={0: 300.0, 1: 500.0})
    record = next(f for f in contract.findings if f.code == "paragraph.continued")
    return contract, surface_plan(contract), int(record.params["block"])


def halves_of(drawn, block):
    rows = [row for page in drawn["pages"] for row in page["blocks"] if row.get("block") == block]
    return sorted(rows, key=lambda row: row["part"])


def test_a_continued_paragraph_is_its_own_slices_of_the_source():
    contract, plan, block = exact_plan()
    ledger = emission_ledger(contract)
    source = str(next(row.text for row in ledger.reading if row.block == block))
    drawn = drawn_pieces(plan)
    first, second = halves_of(drawn, block)
    offset = cut_in_characters(source, first["split_offset_utf16"])
    assert offset is not None

    assert first["text"] == source[:offset]
    assert second["text"] == source[offset:]
    assert first["text"] + second["text"] == source, "the halves join back into the source exactly"
    for character in ("\u00a0", "  ", "\u201clike this\u201d", "<em>inline</em>"):
        assert character in first["text"] + second["text"], f"{character!r} survived the cut"
    codes = [f.code for f in reconcile(ledger, drawn=drawn)]
    assert not [code for code in codes if "split" in code or "text" in code], (
        f"the ledger compares each half with its slice, without normalising whitespace: {codes}"
    )


@pytest.mark.parametrize(
    "normalise",
    [
        lambda text: text.replace("\u00a0", " "),
        lambda text: " ".join(text.split()),
        lambda text: text.replace("<em>", "").replace("</em>", ""),
    ],
    ids=["nbsp-to-space", "collapsed-whitespace", "inline-tag-characters-dropped"],
)
def test_a_half_that_normalises_the_source_is_refused(normalise):
    """Class 2: the claim and the artifact are compared, not both normalised."""
    contract, plan, block = exact_plan()
    ledger = emission_ledger(contract)
    drawn = drawn_pieces(plan)
    _, second = halves_of(drawn, block)
    second["text"] = normalise(second["text"])

    codes = [f.code for f in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.split-mismatch" in codes, codes
    assert "ledger.drawn.text-mismatch" in codes, "the whole block no longer reads as the source"


def test_the_surface_draws_text_as_text_so_a_split_has_no_inline_elements_to_cut():
    """The reason the `<em>` above is characters: the renderer parses no markup.

    If the surface ever learned `innerHTML`, a split could fall inside an element and the
    character tests above would stop describing what the renderer does. One line, so the claim in
    the comment above cannot quietly become false.
    """
    script = (ROOT / "scripts" / "slice" / "surface" / "slice.js").read_text()
    for parser in ("innerHTML", "insertAdjacentHTML", "outerHTML", "createContextualFragment"):
        assert parser not in script, f"the surface parses markup with {parser}: a split can cut it"


def test_a_half_that_does_not_say_where_it_was_cut_is_refused():
    contract, plan, block = exact_plan()
    ledger = emission_ledger(contract)
    drawn = drawn_pieces(plan)
    for row in halves_of(drawn, block):
        row["split_offset_utf16"] = None
    codes = [f.code for f in reconcile(ledger, drawn=drawn)]
    assert "ledger.drawn.split-offset-unstated" in codes, codes
