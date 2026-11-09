"""Every generated page, drawn and measured: geometry, faces and assets.

This is the gate that catches a page the plan believes in and a reader cannot see.
It composes every corpus, draws every page with the measured face, and then asks a
browser four questions per page:

* did every page load and print at least one region (no page silently missing)?
* does any region draw more rows than the plan charged it?
* are the measured faces loaded, not substituted?
* does any image fail to load?

**The tolerance is half a row, and it is named.** A row is the grid's quantum: the
page cannot represent a difference smaller than one row, so half a row is the point
at which a difference starts to mean a line of type rather than arithmetic. Overflow
under that threshold is still *reported* in the summary — it is not called rounding
and dismissed. Overflow over it fails.

The class this exists for: seven regions on `breadth` clipped for a week while the
plan passed every test, because a picture's box was sized to a block that included
the head. `clip = head_rows + pictures` predicted all seven.
"""

from __future__ import annotations

import functools
import http.server
import json
import socket
import threading
from pathlib import Path

import pytest
from composition_workbench.experimental import probe, voice
from composition_workbench.experimental.compare import write_fonts
from composition_workbench.experimental.proof import _one_page
from composition_workbench.model import load_scenario

SCENARIOS = Path("scripts/composition_workbench/scenarios")
ENDPOINT = "http://127.0.0.1:9333"
CORPORA = ("harbour-issue", "mixed-kinds", "media-issue", "breadth")

TOLERANCE_ROWS = 0.5
"""Half a row, named. Below it the grid cannot express the difference; above it the
difference is a line of type a reader may lose. Sub-threshold overflow is reported,
not ignored: `test_no_drawn_page_region_clips_its_box` prints the worst of it."""

FACES = (
    ("17px 'Source Serif 4'", "body"),
    ("700 38px 'Source Serif 4'", "headline"),
)

ASSETS_JS = """JSON.stringify({
  // A face reports "unloaded" until a box uses it. The page loads its own faces, so
  // ask the FontFaceSet what state each face is in rather than racing `check()`.
  faces: [
    ["17px 'Source Serif 4'", [...document.fonts].some(
      f => f.family.replace(/["']/g, '') === 'Source Serif 4'
        && (f.weight === '400' || f.weight === 'normal')
        && f.status === 'loaded')],
    ["700 38px 'Source Serif 4'", [...document.fonts].some(
      f => f.family.replace(/["']/g, '') === 'Source Serif 4'
        && (f.weight === '700' || f.weight === 'bold')
        && f.status === 'loaded')]
  ],
  images: [...document.images].map(i => ({
    ok: i.complete && i.naturalWidth > 0,
    alt: i.getAttribute('alt') || '',
    src: (i.currentSrc || i.src).slice(0, 48)
  }))
})"""


@functools.cache
def _browser() -> bool:
    command = probe.probe_command(ENDPOINT)
    if command is None:
        return False
    return bool(probe._run([*command, "list"]).strip())


def _serve(directory: Path) -> tuple[str, http.server.ThreadingHTTPServer]:
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(directory), **kwargs)

        def log_message(self, *args):
            pass

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}", server


def test_every_generated_page_measures_clean(tmp_path: Path) -> None:
    """Every page of every corpus: no missing page, no clip, no substituted face,
    no broken image. The worst sub-threshold overflow is printed, not ignored."""
    if not _browser():
        pytest.skip("no browser target: the drawn pages are not measured here")
    command = probe.probe_command(ENDPOINT)
    target = probe._run([*command, "list"]).strip().splitlines()[0].split()[0]

    expected: set[str] = set()
    urls: dict[str, str] = {}
    plans: dict[str, int] = {}
    planned_regions: dict[str, set[str]] = {}
    for name in CORPORA:
        scenario = load_scenario(SCENARIOS / f"{name}.json")
        plan = voice.compose(scenario)
        plans[name] = len(plan.pages)
        for page in plan.pages:
            key = f"{name}-{page.number}"
            (tmp_path / f"{key}.html").write_text(_one_page(scenario, plan, page))
            expected.add(key)
            urls[key] = f"{key}.html"
            planned_regions[key] = {
                f"{region.slot}:{region.part.item_id}:{region.part.start}:{region.part.end}"
                for region in page.regions
            }
    write_fonts(tmp_path)
    base_url, server = _serve(tmp_path)
    measured = probe.measure(urls, endpoint=ENDPOINT, base_url=base_url)
    try:
        assert measured["state"] == "measured", measured.get("note")
        seen = {page["page"] for page in measured["pages"]}
        missing = expected - seen
        assert not missing, f"pages never measured: {sorted(missing)}"
        assert seen == expected, f"pages measured that were not drawn: {seen - expected}"

        failures: list[str] = []
        worst_subthreshold = 0.0
        regions = 0
        for report in measured["pages"]:
            page = report["page"]
            if not report["measured"]:
                failures.append(f"{page}: no region measured (the page did not load)")
                continue
            probe._run([*command, "navigate", target, f"{base_url}/{urls[page]}"])
            raw = probe._run([*command, "evaluate", target, ASSETS_JS]).strip()
            assets = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
            for face, loaded in assets["faces"]:
                if not loaded:
                    failures.append(f"{page}: the face {face!r} is not loaded")
            for image in assets["images"]:
                if not image["ok"]:
                    failures.append(f"{page}: image failed to load: {image['src']}")
            drawn_ids = {
                str(region.get("region")) for region in report["measured"]
            }
            if drawn_ids != planned_regions[page]:
                failures.append(
                    f"{page}: planned regions {sorted(planned_regions[page])} but the "
                    f"page drew {sorted(drawn_ids)}"
                )
            for region in report["measured"]:
                regions += 1
                over = float(region["content_rows"]) - float(region["rows"])
                if over > TOLERANCE_ROWS:
                    failures.append(
                        f"{page} {region['slot']}: charged {region['rows']} rows, "
                        f"drew {region['content_rows']} (+{over:.1f} over tolerance "
                        f"{TOLERANCE_ROWS})"
                    )
                elif over > 0:
                    worst_subthreshold = max(worst_subthreshold, over)
    finally:
        server.shutdown()

    assert len(expected) == sum(plans.values()), "the corpora changed under the gate"
    # 33 pages of the four corpora hold about seventy regions; the floor exists so a
    # page that fails to load cannot pass by contributing nothing.
    assert regions >= 60, f"the gate must measure the whole sheet, saw {regions} regions"
    print(
        f"\nmeasured {len(seen)} pages, {regions} regions in {len(CORPORA)} corpora; "
        f"faces loaded, assets loaded; worst sub-threshold overflow "
        f"{worst_subthreshold:.2f} rows (tolerance {TOLERANCE_ROWS})"
    )
    assert not failures, "drawn pages are not clean:\n" + "\n".join(failures)
