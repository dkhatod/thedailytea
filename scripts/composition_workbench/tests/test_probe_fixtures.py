"""Prove the ruler before trusting it: the same content, three boxes.

The probe is the bench's only outside judge, and it was wrong in a way no test
noticed: it measured the bottom of `.body`'s last child, which reported **0 rows**
for a front-page lead whose content is 13.6 rows. A measurement instrument needs
ground truth, not agreement with another heuristic.

The ground truth here is a box that is deliberately the wrong size. The same
content is drawn three times — in a box too tall, too short, and one that fits —
so the rows of the *content* must not change while the slack and the clip follow
the box. An instrument that reads the box instead of the content fails this, and
the old probe did.

A browser is required for the real thing; the classifier is proved from canned
measurements so CI runs the same claims without one.
"""

from __future__ import annotations

import functools
import http.server
import json
import socket
import threading
from pathlib import Path

import pytest
from composition_workbench.experimental import draw, probe
from composition_workbench.experimental.compare import write_fonts
from composition_workbench.experimental.plan import EditionPlan, PagePlan, Part, Region
from composition_workbench.experimental.proof import _one_page
from composition_workbench.model import load_scenario

SCENARIOS = Path("scripts/composition_workbench/scenarios")
ENDPOINT = "http://127.0.0.1:9333"


def _canned(rows: float, box_rows: float, content_rows: float) -> dict:
    """One page as the browser reports it, in rows rather than pixels."""
    leading = 26
    return {
        "leading_px": leading,
        "regions": [
            {
                "item": "one",
                "slot": "primary",
                "region": "primary:one:0:2",
                "planned_rows": rows,
                "height_px": round(box_rows * leading),
                "content_px": round(content_rows * leading),
                "closing_px": 0,
                "clipped_px": max(0, round((content_rows - box_rows) * leading)),
                "leading_px": leading,
            }
        ],
    }


def test_the_classifier_reads_content_not_the_box() -> None:
    """Same content in a tall, a short and a fitting box: the content is constant."""
    page = probe.classify("fixture", _canned(rows=13, box_rows=13, content_rows=10))
    tall = page.regions[0]
    short = probe.classify("fixture", _canned(rows=8, box_rows=8, content_rows=10)).regions[0]
    fit = probe.classify("fixture", _canned(rows=10, box_rows=10, content_rows=10)).regions[0]

    assert tall.content_rows == short.content_rows == fit.content_rows == 10.0
    assert tall.slack_rows == pytest.approx(3.0), "a taller box holds the same air"
    assert short.clipped_rows == pytest.approx(2.0), "a box two rows short clips two rows"
    assert fit.slack_rows == 0.0 and fit.clipped_rows == 0.0


def _fixture_plan(scenario: object, boxes: tuple[int, ...]) -> EditionPlan:
    """The same part drawn in three boxes of different heights, down one column."""
    measure = draw.Measure(scenario)
    with_body = next(
        item
        for item in scenario.items.values()
        if sum(1 for block in item.body if block.get("kind") == "paragraph") >= 2
    )
    regions = []
    row = 2
    for index, box in enumerate(boxes):
        regions.append(
            Region(
                slot=f"box{index}",
                role="story",
                layout="quiet-measure",
                span=6,
                row=row,
                rows=box,
                part=Part(with_body.id, 0, 1),
                col=0,
                type_role="story",
            )
        )
        row += box + 1
    page = PagePlan(number=1, section="Fixture", device="fixture", regions=tuple(regions))
    return EditionPlan(
        name="probe-fixture",
        label="The ruler",
        caveat="The same content in three boxes.",
        tokens=measure.tokens(),
        pages=(page,),
    )


def _serve(directory: Path) -> tuple[str, http.server.ThreadingHTTPServer]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, *args):
            pass

    with socket.socket() as probe_socket:
        probe_socket.bind(("127.0.0.1", 0))
        port = probe_socket.getsockname()[1]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}", server


@functools.cache
def _browser() -> bool:
    command = probe.probe_command(ENDPOINT)
    if command is None:
        return False
    return bool(probe._run([*command, "list"]).strip())


def _measure_boxes(scenario, boxes: tuple[int, ...], tmp_path: Path) -> dict[str, dict]:
    """Draw the same part in boxes of the given heights and read them back."""
    plan = _fixture_plan(scenario, boxes)
    (tmp_path / "fixture.html").write_text(_one_page(scenario, plan, plan.pages[0]))
    write_fonts(tmp_path)
    base_url, server = _serve(tmp_path)
    try:
        measured = probe.measure(
            {"fixture": "fixture.html"}, endpoint=ENDPOINT, base_url=base_url
        )
    finally:
        server.shutdown()
    assert measured["state"] == "measured", measured.get("note")
    return {
        region["slot"]: region
        for region in measured["pages"][0]["measured"]
    }


def test_the_ruler_measures_a_known_content_height(tmp_path: Path) -> None:
    """Too small, exact, and oversized — against a height the ruler reports itself.

    The first version of this test drew three boxes that ALL clipped, so it proved
    the ruler was consistent without ever knowing what the right answer was. This
    one learns the content height from a generous box, then builds three boxes
    around it: two rows short, exactly the height, five rows over. The clip and the
    slack must be those numbers, not merely "some".
    """
    if not _browser():
        pytest.skip("no browser target: the ruler is proved from canned rows only")
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    generous = _measure_boxes(scenario, (52,), tmp_path)
    content = generous["box0"]["content_rows"]
    assert content > 5, "the fixture must print enough to be worth measuring"

    exact = round(content)
    boxes = (exact - 2, exact, exact + 5)
    measured = _measure_boxes(scenario, boxes, tmp_path)
    tall, fit, wide = (
        measured["box0"],
        measured["box1"],
        measured["box2"],
    )
    assert {round(region["content_rows"]) for region in (tall, fit, wide)} == {exact}, (
        "the same content must measure the same rows in every box"
    )
    assert fit["clipped_rows"] == 0, "the exact-fit box clips nothing"
    assert fit["box_rows"] == pytest.approx(exact, abs=0.3)
    assert tall["clipped_rows"] == pytest.approx(2, abs=0.7), "two rows short clips two"
    assert wide["clipped_rows"] == 0 and wide["content_rows"] == pytest.approx(
        content, abs=0.3
    ), "five rows over clips nothing and measures the same content"

def test_the_plan_that_draws_the_fixture_is_consistent() -> None:
    """The fixture itself must not be the reason the fixture passes."""
    scenario = load_scenario(SCENARIOS / "harbour-issue.json")
    plan = _fixture_plan(scenario, (11, 5, 17))
    page = plan.pages[0]
    assert len({region.part.item_id for region in page.regions}) == 1
    assert len({region.span for region in page.regions}) == 1
    assert len({(region.part.start, region.part.end) for region in page.regions}) == 1
    bottom = max(region.row + region.rows for region in page.regions)
    assert bottom <= 39, "the fixture must fit one sheet or the boxes are not comparable"


def test_the_json_the_probe_writes_carries_the_rows_a_calibration_needs() -> None:
    """A measurement nobody can adopt is a measurement nobody can use."""
    page = probe.classify("fixture", _canned(rows=13, box_rows=13, content_rows=10))
    payload = page.as_json()
    region = payload["measured"][0]
    assert region["region"] == "primary:one:0:2"
    assert region["rows"] == 13
    assert region["content_rows"] == 10
    assert json.dumps(payload)


KNOWN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
body{margin:0;background:#ddd}
.sheet{--leading:26px;--columns:12;--gutter:12px;--rows:39;
  width:674px;padding:60px;background:#fff;box-sizing:content-box;
  display:grid;grid-template-columns:repeat(12,minmax(0,1fr));
  grid-template-rows:repeat(39,26px);column-gap:12px}
.region{min-width:0;overflow:hidden}
</style></head><body><article class="sheet">
<div class="region" data-slot="three" data-rows="3" data-span="6" data-region="three:x:0:0"
     style="grid-column:1/span 6;grid-row:2/span 3"><div style="height:78px"></div></div>
<div class="region" data-slot="five" data-rows="5" data-span="6" data-region="five:x:0:0"
     style="grid-column:7/span 6;grid-row:2/span 5"><div style="height:78px"></div></div>
</article></body></html>"""


def test_the_ruler_reads_an_independently_known_height(tmp_path: Path) -> None:
    """A page nobody composed: three rows of content, in a three-row and a five-row box.

    Every other fixture learns the content height from the ruler itself, which
    proves consistency and not truth. Here the height is arithmetic — a 78 px block
    on a 26 px grid is three rows — so the clip and the slack have a right answer
    that does not depend on the instrument being checked.
    """
    if not _browser():
        pytest.skip("no browser target: the ruler is proved from canned rows only")
    (tmp_path / "known.html").write_text(KNOWN_PAGE)
    base_url, server = _serve(tmp_path)
    try:
        measured = probe.measure(
            {"known": "known.html"}, endpoint=ENDPOINT, base_url=base_url
        )
    finally:
        server.shutdown()
    assert measured["state"] == "measured", measured.get("note")
    boxes = {
        region["slot"]: region for region in measured["pages"][0]["measured"]
    }
    for slot in ("three", "five"):
        assert boxes[slot]["content_rows"] == pytest.approx(3.0, abs=0.05), (
            f"{slot}: 78 px on a 26 px grid is three rows"
        )
        assert boxes[slot]["clipped_rows"] == 0
    assert boxes["three"]["box_rows"] == pytest.approx(3.0, abs=0.05)
    assert boxes["five"]["box_rows"] == pytest.approx(5.0, abs=0.05)
    assert boxes["five"]["content_rows"] < boxes["five"]["box_rows"], (
        "the five-row box holds two rows of air and must say so"
    )
