"""Gate findings: an inline sponsor unit, a stub as a front-page "start", and a bad measure."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan

ROOT = Path(__file__).resolve().parents[2]


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def image(url: str, alt: str = "") -> dict:
    return {"kind": "image", "url": url, "alt": alt}


def material(body: list[dict], *, plate: str | None = None) -> dict:
    return {
        "schema": 1,
        "name": "gate",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story",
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


BODY = [
    paragraph("The real opening of the story runs here and takes several lines to say its piece."),
    paragraph("It continues, because a lead needs substance before a reader will trust the page."),
    *[
        paragraph(f"Paragraph {n} of the piece, long enough to be a sentence of the story.")
        for n in range(14)
    ],
]


# 1. An inline sponsor unit, before the lede ---------------------------------


def test_a_banner_before_the_first_paragraph_is_an_excluded_sponsor():
    body = [
        image("https://example.invalid/chargebee-banner.png", alt="Presented by chargebee"),
        *BODY,
    ]
    contract = build_intent(material(body), image_shapes={0: (1100, 100)})

    reasons = [row.reason for row in contract.segmentation.excluded()]
    assert [row.code for row in reasons] == ["excluded.sponsor"]
    assert reasons[0].params["label"] == "Presented by chargebee"
    assert reasons[0].params["why"] == "head-banner"

    seams = [row.evidence for row in contract.segmentation.excluded()]
    assert seams[0] is not None
    assert seams[0].code == "boundary.sponsor"

    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert 0 not in printed, "page 1 prints no sponsor banner"
    assert 1 in printed, "the lede still opens on page 1"
    assert reconcile(emission_ledger(contract), plan=plan) == []


def test_a_plain_photo_at_the_head_is_not_a_sponsor():
    body = [image("https://example.invalid/shutterstock_123.jpg"), *BODY]
    contract = build_intent(material(body), image_shapes={0: (1600, 1000)})
    assert contract.segmentation.excluded() == ()
    plan = surface_plan(contract)
    printed = [
        block["block"]
        for page in plan["pages"]
        for region in page.get("regions", ())
        for block in region.get("blocks", {}).get("body", ())
    ]
    assert 0 in printed


# 2. The front page's start is not a stub ------------------------------------


DISCLOSURE = (
    "This is a column about AI. My fiancé works at Anthropic. See my full ethics disclosure here."
)


def test_a_stub_alone_does_not_count_as_the_front_start():
    # Only a disclosure and a numeral: the page has lines, but the reader has nothing to read.
    contract = build_intent(material([paragraph(DISCLOSURE), paragraph("I.")]))
    finding = next(f for f in contract.findings if f.code == "pagination.front-short")

    assert finding.params["stub"], "the finding names the stub that took the lines"
    assert {row["block"] for row in finding.params["stub"]} == {0, 1}
    assert finding.params["readable_lines"] < 8
    assert finding.params["lines"] >= 2, "the stub still occupies lines; they just do not count"


def test_a_real_opening_behind_a_stub_is_not_flagged_as_short():
    body = [paragraph(DISCLOSURE), paragraph("I."), *BODY]
    contract = build_intent(material(body))
    assert not [f for f in contract.findings if f.code == "pagination.front-short"], (
        "the real opening supplies the readable lines"
    )
    assert contract.pages[0].ranges[0].end > 3


# 3. The measure reports the body column ------------------------------------


def test_the_measure_reports_the_body_column_not_a_stray_line():
    """The recorded DOM, when this workspace has one, shows a plausible body measure."""
    path = ROOT / "harness-local" / "slice" / "out" / "long-read" / "dom-1440.json"
    if not path.exists():
        pytest.skip("no recorded DOM snapshot in this checkout")
    import json

    drawn = json.loads(path.read_text())
    body_pages = [
        page
        for page in drawn["pages"]
        if page.get("role") in ("front", "reading") and page.get("measure")
    ]
    assert body_pages, "the probe must record a measure per page"
    for page in body_pages:
        measure = page["measure"]
        if measure.get("sampled_lines", 0) < 3:
            continue
        assert 20 <= measure["chars_per_line"] <= 120, measure
        assert measure["sampled_lines"] >= 3
        assert measure["body_text_px"] >= 200
