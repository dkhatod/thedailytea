"""Regressions: the paragraphs S1 lost must not come back.

The first slice let an emphasis device mark a source paragraph "claimed", then drew
only the device's one sentence. Measured against the frozen inputs: a 555-character
paragraph displayed 95 characters, a 477-character one displayed 72. This file holds
the defect still.

The frozen originals are real article text and stay in git-ignored `harness-local/`
(`harness-local/agent-workflow/handoffs/evidence.md`,
not tracked); these are invented twins at the same lengths, each with
the device that used to consume it, so any checkout can run the regression.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.composition.intent import (
    Figure,
    Sentence,
    build_intent,
    emission_ledger,
    reconcile,
    surface_plan,
)

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "slice"
    / "fixtures"
    / "regressions"
    / "lost-paragraphs.json"
)


def cases() -> list[dict]:
    return json.loads(FIXTURE.read_text())["cases"]


def material_for(case: dict) -> dict:
    return {
        "schema": 1,
        "name": case["name"],
        "blurb": "invented regression twin",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": f"Regression: {case['name']}",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/regression",
                "body": case["blocks"],
                "image": None,
            }
        ],
    }


def drawn(plan):
    return [
        block
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]


def test_the_regression_fixture_keeps_the_original_lengths():
    lengths = {case["name"]: case["chars"] for case in cases()}
    assert lengths == {
        "long-read-figure-555": 555,
        "long-read-quote-281": 281,
        "image-heavy-figure-408": 408,
        "image-heavy-quote-477": 477,
        "sparse-quote-328": 328,
    }
    for case in cases():
        assert len(case["blocks"][0]["text"]) == case["chars"], case["name"]


def test_a_device_no_longer_consumes_the_paragraph_it_quotes():
    for case in cases():
        material = material_for(case)
        contract = build_intent(material)
        device = contract.devices[case["device"]]
        source_text = case["blocks"][0]["text"]
        if not device.used:
            # A device that declines is a record, not a loss (Q81: the profile's window is the
            # only author of "quotable"). The three quote twins carry sentences shorter than the
            # 90-character window, so they now decline by name — and the paragraph must still be
            # printed whole, which is the defect class this case exists to hold.
            assert device.reason.code == "no-quotable-sentence", case["name"]
            assert device.reason.params, f"{case['name']}: a refusal states why"
            printed = next(block for block in drawn(surface_plan(contract)) if block["block"] == 0)
            assert printed["text"] == source_text, f"{case['name']}: the whole paragraph must print"
            assert reconcile(emission_ledger(contract), plan=surface_plan(contract)) == []
            continue

        assert device.repeats is True, f"{case['name']}: the device must repeat, not replace"
        assert device.payload is not None
        assert device.payload.range.start == 0, (
            f"{case['name']}: the device must claim the long paragraph"
        )

        payload = device.payload
        payload_chars = len(payload.clause if isinstance(payload, Figure) else payload.text)
        assert payload_chars < len(source_text) * 0.6, (
            f"{case['name']}: the payload is the fragment that used to replace the paragraph"
        )
        assert payload.text if isinstance(payload, Sentence) else payload.clause in source_text

        plan = surface_plan(contract)
        printed = next(block for block in drawn(plan) if block["block"] == 0)
        assert printed["text"] == source_text, f"{case['name']}: the whole paragraph must print"
        assert any(
            region.get("repeat") is True
            for page in plan["pages"]
            for region in page.get("regions", ())
        ), f"{case['name']}: the repeat must be labelled"
        assert reconcile(emission_ledger(contract), plan=plan) == [], case["name"]


def test_the_regression_fixture_is_invented_and_tracked():
    text = FIXTURE.read_text()
    payload = json.loads(text)
    assert "invented" in payload["note"].lower()
    assert "harness-local" in payload["note"]
