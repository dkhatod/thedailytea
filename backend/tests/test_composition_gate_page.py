"""The gate is generated from the captures, and it fails closed.

A hand-authored gate page sat beside real measurement files and disagreed with them: typed
captions said `p1 · front · 1123px` next to a capture that measured 1502px, and the manifest
reported no stale records. These tests pin the three things that fix makes checkable:

* a record is evidence only while the plan and surface it was taken under are the current
  ones, and the page count agrees;
* a capture with no sidecar is `unbound`, which is not `stale` and not `not-captured`;
* the caption on the generated page is the height the capture recorded, so no number on the
  page has an author other than the record it sits above.
"""

from __future__ import annotations

import re

from app.composition.intent.gate import (
    CURRENT,
    NOT_CAPTURED,
    REFUSED,
    capture_status,
    refused,
    render_gate,
)

PLAN = "a" * 64
SURFACE = "b" * 64


def sidecar(**overrides):
    row = {
        "image": "harness-local/slice/shots/s1-long-read-1440-p1.png",
        "image_bytes": 1000,
        "capture_w": 1440,
        "capture_h": 900,
        "page": 1,
        "role": "front",
        "rendered_px": 1122.5,
        "box_height_px": 1122.5,
        "plan_sha256": PLAN,
        "surface_sha256": SURFACE,
        "pages": 11,
        "taken_at": "2026-11-10T00:00:00Z",
    }
    row.update(overrides)
    return row


def record(**overrides):
    """A manifest capture row, as the manifest writes it: the sidecar's measurements, merged."""
    source = sidecar()
    row: dict = {
        "page": 1,
        "status": CURRENT,
        "details": {},
        "image": "shots/s1-p1.png",
        "role": source["role"],
        "rendered_px": source["rendered_px"],
        "box_height_px": source["box_height_px"],
    }
    row.update(overrides)
    return row


# 1. A record is evidence only under the plan it was taken with -----------------


def test_a_capture_under_the_current_plan_and_surface_is_current():
    status, details = capture_status(sidecar(), plan_sha256=PLAN, surface_sha256=SURFACE, pages=11)
    assert (status, details) == (CURRENT, {})


def test_a_changed_plan_invalidates_every_record_that_used_it():
    status, details = capture_status(
        sidecar(), plan_sha256="c" * 64, surface_sha256=SURFACE, pages=11
    )
    assert status == "stale-plan"
    assert details["why"] == "taken under another plan"
    assert details["plan_sha256"] == "c" * 16


def test_a_changed_surface_invalidates_the_record_too():
    status, _details = capture_status(
        sidecar(), plan_sha256=PLAN, surface_sha256="d" * 64, pages=11
    )
    assert status == "stale-surface"


def test_a_page_count_mismatch_is_stale():
    """The plan has 13 pages and the capture saw 10: the capture is of another edition."""
    status, details = capture_status(
        sidecar(pages=10), plan_sha256=PLAN, surface_sha256=SURFACE, pages=13
    )
    assert status == "stale-pages"
    assert details["sidecar_pages"] == 10
    assert details["plan_pages"] == 13


def test_a_screenshot_without_a_sidecar_is_unbound():
    status, details = capture_status(None, plan_sha256=PLAN, surface_sha256=SURFACE, pages=11)
    assert status == "unbound"
    assert "no sidecar" in details["why"]


def test_a_sidecar_without_hashes_is_unbound():
    status, details = capture_status(
        sidecar(plan_sha256=None, surface_sha256=None),
        plan_sha256=PLAN,
        surface_sha256=SURFACE,
        pages=11,
    )
    assert status == "unbound"
    assert "no plan or surface hash" in details["why"]


def test_unbound_and_stale_are_refused_but_not_captured_is_not():
    rows = [
        record(page=1, status=CURRENT),
        record(page=2, status=NOT_CAPTURED),
        record(page=3, status="unbound"),
        record(page=4, status="stale-plan"),
    ]
    assert [row["page"] for row in refused(rows)] == [3, 4]
    assert set(REFUSED) == {"unbound", "stale-plan", "stale-surface", "stale-pages"}


# 2. The generated page says what the records say -------------------------------


def manifest_with(rows):
    return {
        "schema": 1,
        "surface_sha256": SURFACE,
        "records": [
            {
                "snapshot": "long-read",
                "shape": "a4",
                "width": 1440,
                "plan_sha256": PLAN,
                "captures": rows,
            }
        ],
        "stale": [],
    }


def test_the_generated_caption_is_the_measured_height_from_the_sidecar():
    rows = [record(page=2, rendered_px=1122.5, box_height_px=1122.5, role="reading")]
    page = render_gate(manifest_with(rows))
    caption = re.search(r"<figcaption>(.*?)</figcaption>", page)
    assert caption is not None
    assert caption.group(1) == "p2 · reading · 1122.5px of 1122.5px"


def test_the_generated_caption_follows_the_sidecar_when_it_changes():
    """No caption is typed: change the record and the page changes with it."""
    rows = [record(page=1, rendered_px=1502.2, box_height_px=1122.5, role="front")]
    page = render_gate(manifest_with(rows))
    assert "p1 · front · 1502.2px of 1122.5px" in page
    assert "1123px" not in page


def test_the_panel_names_its_plan_and_surface_hash():
    page = render_gate(manifest_with([record()]))
    assert PLAN[:12] in page
    assert SURFACE[:12] in page


def test_a_refused_record_is_shown_as_stale_and_never_as_evidence():
    rows = [
        record(page=1, status="stale-plan", details={"why": "taken under another plan"}),
    ]
    page = render_gate(manifest_with(rows))
    assert "STALE — not evidence" in page
    assert ">p1 · a4" not in page.replace("STALE", ""), "a stale capture gets no picture"
    assert "taken under another plan" in page


def test_a_page_nobody_captured_is_counted_and_not_an_error():
    rows = [record(page=1, status=NOT_CAPTURED), record(page=2, status=NOT_CAPTURED)]
    page = render_gate(manifest_with(rows))
    assert "2 not captured" in page
    assert "STALE" not in page
    assert "Every record below is bound" in page
