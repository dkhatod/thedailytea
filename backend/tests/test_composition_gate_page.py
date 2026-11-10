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

import html
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urljoin
from urllib.request import urlopen

from app.composition.intent.gate import (
    CURRENT,
    NOT_CAPTURED,
    REFUSED,
    capture_status,
    page_balance,
    refused,
    relative_src,
    render_gate,
    summary,
    summary_line,
)

PLAN = "a" * 64
SURFACE = "b" * 64
IMAGE = {
    "path": "harness-local/slice/shots/s1-long-read-1440-p1.png",
    "sha256": "e" * 64,
    "bytes": 1000,
}
#: A 1x1 PNG. The server answers by file extension; the bytes only have to be a real image.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
    "890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


def state_of(row, **overrides):
    """`capture_status` with the binding this capture must prove, filled in."""
    arguments = {
        "page": 1,
        "image": IMAGE,
        "plan_sha256": PLAN,
        "surface_sha256": SURFACE,
        "pages": 11,
        "box_px": 1122.52,
    }
    arguments.update(overrides)
    return capture_status(row, **arguments)


def sidecar(**overrides):
    row = {
        "image": IMAGE["path"],
        "path": IMAGE["path"],
        "image_sha256": IMAGE["sha256"],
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
    status, details = state_of(sidecar())
    assert (status, details) == (CURRENT, {})


def test_a_changed_plan_invalidates_every_record_that_used_it():
    status, details = state_of(sidecar(), plan_sha256="c" * 64)
    assert status == "stale-plan"
    assert details["why"] == "taken under another plan"
    assert details["plan_sha256"] == "c" * 16


def test_a_changed_surface_invalidates_the_record_too():
    status, _details = state_of(sidecar(), surface_sha256="d" * 64)
    assert status == "stale-surface"


def test_a_page_count_mismatch_is_stale():
    """The plan has 13 pages and the capture saw 10: the capture is of another edition."""
    status, details = state_of(sidecar(pages=10), pages=13)
    assert status == "stale-pages"
    assert details["sidecar_pages"] == 10
    assert details["plan_pages"] == 13


def test_a_screenshot_without_a_sidecar_is_unbound():
    status, details = state_of(None)
    assert status == "unbound"
    assert "no sidecar" in details["why"]


def test_a_sidecar_without_hashes_is_unbound():
    status, details = state_of(sidecar(plan_sha256=None, surface_sha256=None))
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
    assert set(REFUSED) == {
        "unbound",
        "stale-plan",
        "stale-surface",
        "stale-pages",
        "stale-sidecar",
    }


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


# 2. Every image on the page resolves where the image actually is ---------------


def test_every_image_on_the_gate_resolves_from_the_gate_pages_own_directory(tmp_path):
    """The page is written into `out/`; the shots live beside `out/`, not under it.

    The record stores the image repo-relative, and an `<img src=…>` with that value asked the
    browser for `out/harness-local/slice/shots/p1.png`. Asserting the tag exists proved
    nothing; this requests every `src` from the gate page's real URL.
    """
    root = tmp_path / "repo"
    gate_dir = root / "harness-local" / "slice" / "out"
    image = root / IMAGE["path"]
    gate_dir.mkdir(parents=True)
    image.parent.mkdir(parents=True)
    image.write_bytes(PNG)
    rows = [
        record(
            page=1,
            image=IMAGE["path"],
            src=relative_src(IMAGE["path"], gate_dir=gate_dir, root=root),
        )
    ]
    (gate_dir / "gate.html").write_text(render_gate(manifest_with(rows)))

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # a test server logs nothing
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(root)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        page_url = f"http://127.0.0.1:{server.server_address[1]}"
        page_url += "/harness-local/slice/out/gate.html"
        with urlopen(page_url) as response:  # noqa: S310 - a loopback test server
            body = response.read().decode()
        sources = re.findall(r'<img src="([^"]+)"', body)
        assert sources, "the page shows the capture it was given"
        for source in sources:
            with urlopen(urljoin(page_url, html.unescape(source))) as response:  # noqa: S310
                assert response.status == 200
                assert response.headers["Content-Type"] == "image/png"
    finally:
        server.shutdown()
        server.server_close()


def test_the_repo_relative_path_is_not_the_pages_url(tmp_path):
    """The one rule, stated: the page's URL is computed from the page's own directory."""
    root = tmp_path / "repo"
    gate_dir = root / "harness-local" / "slice" / "out"
    assert (
        relative_src(IMAGE["path"], gate_dir=gate_dir, root=root)
        == "../shots/s1-long-read-1440-p1.png"
    )


# 3. A sidecar vouches for the image and the page it sits beside --------------------


def test_a_sidecar_bound_to_another_page_is_refused():
    """Swap two sidecars between pages: both now describe the other page's file."""
    status_one, details = state_of(sidecar(page=2), page=1)
    assert status_one == "stale-sidecar"
    assert details["sidecar_page"] == 2
    assert details["page"] == 1


def test_a_replaced_image_with_its_old_sidecar_is_refused():
    replaced = {**IMAGE, "sha256": "f" * 64}
    status_one, details = state_of(sidecar(), image=replaced)
    assert status_one == "stale-sidecar"
    assert details["sidecar_sha256"] == "e" * 16
    assert details["image_sha256"] == "f" * 16


def test_a_sidecar_that_records_no_height_is_refused():
    for missing in ("rendered_px", "box_height_px"):
        status_one, details = state_of(sidecar(**{missing: None}))
        assert status_one == "stale-sidecar", missing
        assert details["why"], missing


def test_a_sidecar_measured_against_another_box_is_refused():
    status_one, details = state_of(sidecar(box_height_px=844.0))
    assert status_one == "stale-sidecar"
    assert details["why"] == "measured against another page box"
    # Two pixels is the box's own rounding, and not a page that does not fit.
    assert state_of(sidecar(box_height_px=1124.0))[0] == CURRENT


# 4. The summary line counts the records' states -------------------------------


def test_the_summary_line_counts_the_records_it_is_given():
    """An over-box record withholds its `over` list; the line must still count the state."""
    rows = [
        {"snapshot": "a", "status": CURRENT, "over": []},
        {"snapshot": "b", "status": "over-box", "over": []},
        {"snapshot": "c", "status": "over-box", "over": []},
        {"snapshot": "d", "status": "stale-plan", "over": []},
        {"snapshot": "e", "status": "not-captured", "over": []},
    ]
    line = summary_line(rows)
    assert line == "manifest: 5 records, 4 not current, 2 over-box"
    counts = summary(rows)
    assert counts["over-box"] == sum(1 for row in rows if row["status"] == "over-box")
    assert counts["not-current"] == sum(1 for row in rows if row["status"] != CURRENT)
    assert counts["records"] == len(rows)


# 5. The balance table is bound to the pages the probe wrote -------------------


def test_the_balance_table_reads_the_height_the_probe_recorded():
    """The probe writes `id` ("page-2") and no `number`; a lookup by number bound nothing.

    Every `measured_h` in the generated table was null while the table looked bound. This pins
    the binding to the field the probe actually writes.
    """
    plan = {
        "geometry": {"content_w": 657.6},
        "pages": [
            {"number": 1, "role": "front", "regions": [{}], "text_w": 657.6, "used_px": 500.0},
            {"number": 2, "role": "reading", "regions": [{}], "text_w": 657.6, "used_px": 700.0},
            {"number": 3, "role": "close", "regions": []},
        ],
    }
    drawn = {
        "pages": [
            {"id": "page-1", "height": 1122.5},
            {"id": "page-2", "height": 1187.9},
            {"id": "page-3", "height": 1122.5},
        ]
    }
    rows = page_balance(plan, drawn)
    assert [(row["page"], row["measured_h"]) for row in rows] == [(1, 1122.5), (2, 1187.9)]
    assert all(row["measured_h"] is not None for row in rows), "no row may claim a null height"
