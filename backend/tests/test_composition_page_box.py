"""The page is the witness: no rendered page may be taller than its box.

The first render put a 1502px page inside a 1123px box and the gate called it a pass,
because nothing compared the pixels with the box. These tests pin the comparison and the
arithmetic it depends on:

* the rendered height of every page is compared with `geometry.page_h`, and a difference
  over two pixels is a finding that names the page and both numbers;
* the content box accounts for the page's own chrome, so a page with no content at all
  renders at its box and not 23px over it;
* a display repeat (a pull quote, a number-with-clause) is a block the paginator places,
  so it costs the page it prints on. It is not furniture, and it is not free.
"""

from __future__ import annotations

import pytest

from app.composition.intent import build_intent
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.report import blocking, page_box_findings

# The chrome measured on the rendered page: `.page-head` box (one line, on both formats),
# the sheet's grid margin, the folio box and its margin, the page's bottom rule.
#: The chrome around the content box, measured on the rendered page. The phone's running head is
#: two rows since 2026-11-10 (the paper's name and the page's role, then the title across the full
#: width) because one row could not hold a 190.2px title in the 154.4px it had left; measured at
#: 61.0px, and the page box pays for it.
RENDERED_CHROME = {
    "a4": {"head": 29.4, "gap": 24.0, "folio": 50.9, "border": 1.0},
    "phone": {"head": 61.0, "gap": 24.0, "folio": 50.9, "border": 1.0},
}


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def material(body, *, deck=""):
    return {
        "schema": 1,
        "name": "box",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story on a page",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": deck,
                "kind": "article",
                "url": "https://example.invalid/box",
                "body": body,
                "image": None,
            }
        ],
    }


def story(n=24):
    return [
        paragraph(
            f"Paragraph {index} of the piece, long enough to need more than one line of type, "
            f"and it says one thing at a time."
        )
        for index in range(n)
    ]


# 1. The comparison that would have caught 1502 against 1123 ------------------


def plan_with(page_h: float, pages: int = 1) -> dict:
    return {
        "geometry": {"page_h": page_h},
        "pages": [
            {"number": number + 1, "regions": [{"blocks": {"body": []}}]} for number in range(pages)
        ],
    }


def test_a_page_rendered_taller_than_its_box_is_a_finding():
    drawn = {"pages": [{"id": "page-1", "height": 1502.2, "scroll_height": 1501}]}
    findings = page_box_findings(plan_with(1122.52), drawn)

    assert [finding.code for finding in findings] == ["page.over-box"]
    assert findings[0].params["page"] == 1
    assert findings[0].params["rendered_px"] == 1502.2
    assert findings[0].params["box_px"] == pytest.approx(1122.5, abs=0.1)
    assert findings[0].params["over_px"] == pytest.approx(379.7, abs=0.1)


def test_a_page_within_two_pixels_of_its_box_passes():
    drawn = {"pages": [{"id": "page-1", "height": 1124.4, "scroll_height": 1124}]}
    assert page_box_findings(plan_with(1122.52), drawn) == []


def test_an_over_box_finding_blocks_the_build():
    drawn = {"pages": [{"id": "page-1", "height": 1181.6, "scroll_height": 1181}]}
    codes = [f"dom-1440/{finding.code}" for finding in page_box_findings(plan_with(1122.52), drawn)]
    assert blocking(codes) == codes, "a page over its box is not a recorded decision"


def test_the_finding_names_the_page_and_both_heights():
    drawn = {
        "pages": [
            {"id": "page-1", "height": 1122.5},
            {"id": "page-2", "height": 1181.6},
        ]
    }
    findings = page_box_findings(plan_with(1122.52, pages=2), drawn)
    assert len(findings) == 1
    assert findings[0].params["page"] == 2
    assert findings[0].params["rendered_px"] == 1181.6
    assert findings[0].params["box_px"] == pytest.approx(1122.5, abs=0.1)


# 2. The box accounts for the page's own chrome ------------------------------


@pytest.mark.parametrize(
    ("format_name", "box"),
    (("a4", A4), ("phone", PHONE)),
)
def test_the_content_box_plus_its_chrome_is_the_page(format_name, box):
    chrome = RENDERED_CHROME[format_name]
    rendered = (
        box.margin_top
        + chrome["head"]
        + chrome["gap"]
        + box.content_h
        + chrome["folio"]
        + box.margin_bottom
        + chrome["border"]
    )
    assert rendered == pytest.approx(box.page_h, abs=1.0), (
        f"{format_name}: the plan's content box and the page's own chrome must add up to the "
        f"page, or every page renders over its box by the difference"
    )


# 3. A display repeat costs the page it prints on ----------------------------


def test_a_display_repeat_is_placed_and_costs_the_page():
    contract = build_intent(material(story()))
    carrying = [page for page in contract.pages if page.repeats]
    assert carrying, "this material earns a display repeat, so the test can see one"
    for page in carrying:
        assert page.used_px <= contract.box.capacity(page.number) + 0.5, (
            "the device is part of what the page holds; the page must still fit"
        )


def test_every_page_fits_the_device_it_carries():
    for shape in ("a4", "phone"):
        contract = build_intent(material(story(40)), shape=shape)
        for page in contract.pages:
            if page.role == "close":
                continue
            assert page.used_px <= contract.box.capacity(page.number) + 0.5, (
                f"{shape} page {page.number}: used {page.used_px:.0f}px of "
                f"{contract.box.capacity(page.number):.0f}px with {[n for n, _ in page.repeats]}"
            )


def test_a_measured_repeat_height_replaces_the_estimate():
    """The device's height comes from the render, like every other block height."""
    estimated = build_intent(material(story()))
    measured = build_intent(material(story()), device_heights={"pull_quote": 400.0})
    assert measured.devices["pull_quote"].height_px == pytest.approx(400.0)
    assert estimated.devices["pull_quote"].height_px < 400.0, (
        "the estimate is the bootstrap, not the answer"
    )


# 4. The reserve is authored, and the render checks it -----------------------


def test_a_short_furniture_reserve_is_a_finding():
    from app.composition.intent.report import furniture_findings

    plan = {"geometry": {"furniture_front": 231.0, "furniture_reading": 51.5}}
    drawn = {
        "pages": [
            {"role": "front", "chrome_px": 303.4},
            {"role": "reading", "chrome_px": 51.5},
        ]
    }
    findings = furniture_findings(plan, drawn)
    assert [finding.code for finding in findings] == ["page.furniture-mismatch"]
    assert findings[0].params["role"] == "front"
    assert findings[0].params["declared_px"] == 231.0
    assert findings[0].params["measured_px"] == 303.4
    assert findings[0].params["delta_px"] == pytest.approx(72.4, abs=0.1)
    assert "taller than its box" in findings[0].params["why"]


def test_a_furniture_reserve_within_four_pixels_passes():
    from app.composition.intent.report import furniture_findings

    plan = {"geometry": {"furniture_front": 303.4, "furniture_reading": 51.5}}
    drawn = {
        "pages": [{"role": "front", "chrome_px": 306.0}, {"role": "reading", "chrome_px": 50.0}]
    }
    assert furniture_findings(plan, drawn) == []


def test_the_plan_does_not_read_the_furniture_it_is_checked_against():
    """The witness may not write the plan: no render number may reach `build_intent`.

    A reserve fed from the previous render is judged against itself on the next pass, which is
    the failure this whole task exists to remove. The reserve is authored here and asserted in
    the manifest; `build_intent` takes no furniture argument at all.
    """
    from app.composition.intent import build_intent

    assert "furniture" not in build_intent.__code__.co_varnames
    contract = build_intent(material(story()), shape="a4")
    assert contract.box.furniture_front == A4.furniture_front


def test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal():
    """One authored number covers the tallest front; a shorter front prints less, not more."""
    from app.composition.intent.report import blocking, furniture_findings

    plan = {"geometry": {"furniture_front": 303.4, "furniture_reading": 51.5}}
    drawn = {"pages": [{"role": "front", "chrome_px": 244.6}]}
    findings = furniture_findings(plan, drawn)
    assert [finding.code for finding in findings] == ["page.furniture-reserve-long"]
    assert findings[0].params["delta_px"] == pytest.approx(-58.8, abs=0.1)
    assert blocking([finding.code for finding in findings]) == [], "safe, so it does not block"
