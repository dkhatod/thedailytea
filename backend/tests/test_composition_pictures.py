"""One picture path: a legibility floor, an exact planned box, and deferral.

The plate had a private drawing path: `slice.js` drew `item.plate` through a second branch
and `slice.css` capped it at `26rem`, so the plan said a 90px plate and the browser drew
416px. These tests pin the single path. The box is computed once — from the aspect ratio
the browser measured and the legibility floor — and the plan declares exactly the box the
renderer will draw, so a browser that disagrees is a finding, not a surprise.

The floor is a **shrink limit**, not an enlargement demand. A picture's largest legal height
at the column width is `content_w * h / w`: aspect preserved, never cropped, never wider
than the measure. The floor bounds how far below that it may be reduced. A picture already
shorter than the floor at the full column width cannot be raised by any legal operation, so
it prints whole and the reason is recorded — never silently, never cropped to fit.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.geometry import (
    A4,
    PHONE,
    PICTURE_FLOOR_COLUMN_SHARE,
    PICTURE_FLOOR_MIN_PX,
    PICTURE_MAX_SHARE_OF_PAGE,
)
from app.composition.intent.pagination import Item, paginate
from app.composition.intent.report import picture_box_findings

ROOT = Path(__file__).resolve().parents[2]
SURFACE = ROOT / "scripts" / "slice" / "surface"


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def picture(url="https://cdn.example/images/hero.png"):
    return {"kind": "image", "url": url, "alt": ""}


def material(body, *, plate=None, deck=""):
    return {
        "schema": 1,
        "name": "pictures",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story with pictures",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": deck,
                "kind": "article",
                "url": "https://example.invalid/pictures",
                "body": body,
                "image": {"url": plate} if plate else None,
            }
        ],
    }


def story(n=14):
    return [
        paragraph(f"Paragraph {index} of the piece, long enough to need more than one line.")
        for index in range(n)
    ]


# 1. The floor is computed, not typed at the call site ------------------------


def test_the_picture_floor_is_computed_from_the_box():
    assert A4.picture_floor_px == pytest.approx(
        max(PICTURE_FLOOR_MIN_PX, A4.content_w * PICTURE_FLOOR_COLUMN_SHARE)
    )
    assert PHONE.picture_floor_px == pytest.approx(PICTURE_FLOOR_MIN_PX), (
        "on the phone the fixed minimum binds, not the column share"
    )
    assert A4.picture_floor_px > PICTURE_FLOOR_MIN_PX, (
        "on A4 the column share binds: a column-wide picture may not shrink to a band"
    )
    assert A4.picture_max_px == pytest.approx(A4.content_h * PICTURE_MAX_SHARE_OF_PAGE)


# 2. Placement: at the ceiling, at the room, at the floor, or on another page --


def test_a_picture_never_prints_below_its_floor():
    capacity = A4.capacity(1)
    fit = paginate(
        [
            Item(0, "paragraph", capacity - 100.0, lines=8),
            Item(1, "image", 400.0, picture_px=400.0),
        ],
        A4,
    )
    # 100px of room is less than the floor, so the picture does not print at 100px.
    assert fit.pages[0].blocks == (0,)
    assert fit.pages[0].pictures == ()
    assert fit.pages[1].blocks == (1,)


def test_a_picture_that_does_not_fit_defers_and_the_page_ends_at_the_gap():
    # Page one is exactly full, so the deferral happens on page two with no front-page
    # reservation in play: the picture is offered the real 100px of room.
    fit = paginate(
        [
            Item(0, "paragraph", A4.capacity(1), lines=24),
            Item(1, "paragraph", A4.capacity(2) - 100.0, lines=25),
            Item(2, "image", 400.0, picture_px=400.0),
            Item(3, "paragraph", 100.0, lines=4),
            Item(4, "paragraph", 200.0, lines=7),
        ],
        A4,
    )
    deferred = [f for f in fit.findings if f.code == "pagination.picture-deferred"]
    assert len(deferred) == 1
    assert deferred[0].params["block"] == 2
    assert deferred[0].params["from_page"] == 2
    assert deferred[0].params["to_page"] == 3
    assert deferred[0].params["needed_px"] == pytest.approx(400.0)
    assert deferred[0].params["room_px"] == pytest.approx(100.0)
    assert fit.pages[1].blocks == (1,), "the page ends at the picture, not after it"
    assert fit.pages[1].reason.code == "break.picture-deferred", (
        "the text that follows the picture may not fill the room it left: `long-read` p6 "
        "drew the next story's title above the divider that precedes it"
    )
    assert fit.pages[2].blocks == (2, 3, 4), (
        "it prints on the page the record names, before the text that follows it"
    )


def test_a_picture_shrinks_to_the_room_but_never_below_the_floor():
    fit = paginate(
        [Item(0, "paragraph", 300.0, lines=9), Item(1, "image", 400.0, picture_px=400.0)], A4
    )
    room = A4.capacity(1) - 300.0
    assert room >= A4.picture_floor_px
    assert fit.pages[0].blocks == (0, 1)
    assert fit.pages[0].pictures[0][0] == 1
    assert fit.pages[0].pictures[0][1] == pytest.approx(room, abs=0.2)
    shrunk = [f for f in fit.findings if f.code == "pagination.picture-shrunk"]
    assert shrunk and shrunk[0].params["block"] == 1
    assert fit.pages[0].used_px <= A4.capacity(1) + 0.5


def test_a_picture_shorter_than_the_floor_at_full_width_prints_whole():
    # 100px at the column width: below the floor, and no legal operation raises it.
    fit = paginate([Item(0, "image", 100.0, picture_px=100.0, aspect=2.0)], A4)
    assert fit.pages[0].pictures[0][:2] == (0, pytest.approx(100.0))
    short = [f for f in fit.findings if f.code == "pagination.picture-below-floor"]
    assert len(short) == 1
    assert short[0].params["picture_px"] == pytest.approx(100.0)
    assert short[0].params["floor_px"] == pytest.approx(A4.picture_floor_px, abs=0.1)


def test_a_picture_may_not_take_more_than_its_share_of_the_page():
    fit = paginate([Item(0, "image", 4000.0, picture_px=4000.0)], A4)
    height = fit.pages[0].pictures[0][1]
    assert height == pytest.approx(A4.picture_max_px)


# 3. The plate is a picture like any other -----------------------------------


def test_the_plate_is_a_body_picture_and_the_plan_declares_its_box():
    body = [picture(), *story()]
    contract = build_intent(material(body, plate=body[0]["url"]), image_shapes={0: (1200, 800)})
    plan = surface_plan(contract)
    front = next(page for page in plan["pages"] if page["number"] == 1)
    rows = [row for row in front["regions"][0]["blocks"]["body"] if row["kind"] == "image"]
    assert len(rows) == 1
    row = rows[0]
    natural = A4.content_w * 800 / 1200
    # The plan declares the box it will draw: capped by the page share, never below the floor.
    assert row["height_px"] <= min(natural, A4.picture_max_px) + 0.5
    assert row["height_px"] >= A4.picture_floor_px - 0.5
    assert row["width_px"] == pytest.approx(row["height_px"] * 1200 / 800, abs=0.5)
    assert row["plate"] is True, "the lead picture is flagged, not drawn through another path"
    assert front["regions"][0]["blocks"].get("plate") is None, (
        "there is no second copy of the picture for the renderer to draw"
    )


def test_the_surface_has_one_picture_path():
    script = (SURFACE / "slice.js").read_text()
    style = (SURFACE / "slice.css").read_text()

    assert script.count('el("img"') == 1, "one function draws every picture"
    assert "max-height: 26rem" not in style, "the plate's own cap is gone; the plan decides"
    assert "object-fit: cover" not in style, "a picture is never cropped"
    assert ".plate img" not in style, "the plate has no private styling of its own"
    # A `max-height` would let the drawn box be shorter than the declared one without the
    # plan knowing. The renderer applies the declared height itself.
    assert "img.style.height" in script and "row.height_px" in script
    assert "maxHeight" not in script, "the plan declares the box; it is not a ceiling"


# 4. The drawn box is compared with the declared box -------------------------


def test_a_rendered_picture_box_that_differs_from_the_plan_is_a_finding():
    plan = {
        "pages": [
            {
                "number": 1,
                "regions": [
                    {
                        "blocks": {
                            "body": [
                                {
                                    "block": 1,
                                    "kind": "image",
                                    "height_px": 300.0,
                                    "width_px": 600.0,
                                }
                            ]
                        }
                    }
                ],
            }
        ]
    }
    drawn = {
        "pages": [
            {
                "number": 1,
                "blocks": [{"block": 1, "kind": "image", "height": 416.0, "width": 657.5}],
            }
        ]
    }
    findings = picture_box_findings(plan, drawn)
    assert [finding.code for finding in findings] == ["pagination.picture-box-mismatch"]
    assert findings[0].params["page"] == 1
    assert findings[0].params["block"] == 1
    assert findings[0].params["declared_px"] == 300.0
    assert findings[0].params["rendered_px"] == 416.0


def test_a_rendered_picture_box_within_two_pixels_passes():
    plan = {
        "pages": [
            {
                "number": 1,
                "regions": [
                    {"blocks": {"body": [{"block": 1, "kind": "image", "height_px": 300.0}]}}
                ],
            }
        ]
    }
    drawn = {"pages": [{"number": 1, "blocks": [{"block": 1, "kind": "image", "height": 302.0}]}]}
    assert picture_box_findings(plan, drawn) == []
