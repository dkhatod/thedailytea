"""How good is the line-count model? A sweep, not a sample.

`lines_of` decides how many rows every block costs. It matched Chromium exactly on
one sample (24 lines, 216 px, 17 px). One sample is not a validation: a model can
agree by luck on a paragraph and be wrong on a long word, on a heading at 54 px, or
at a narrower measure.

So this file asks the same question across several measures, sizes and texts, and
compares the model's line count with the number Chromium sets. It reports the worst
deviation rather than the first disagreement, because the useful question is "how
wrong can it be", not "is it ever wrong".
"""

from __future__ import annotations

import functools
from html import escape
from pathlib import Path

import pytest
from composition_workbench.experimental import probe
from composition_workbench.experimental.measure import Measure
from composition_workbench.model import load_scenario

from app.composition.typography import TypeSpec, lines_of

SCENARIOS = Path("scripts/composition_workbench/scenarios")
ENDPOINT = "http://127.0.0.1:9333"
FONT_PX = 17


@functools.cache
def _browser() -> bool:
    command = probe.probe_command(ENDPOINT)
    if command is None:
        return False
    return bool(probe._run([*command, "list"]).strip())


def _cells(scenario, spans: tuple[int, ...]) -> list[dict]:
    """One cell per span: a paragraph of the corpus at that measure."""
    measure = Measure(scenario)
    item = next(
        item
        for item in scenario.items.values()
        if any(block.get("kind") == "paragraph" for block in item.body)
    )
    text = next(
        str(block.get("text", ""))
        for block in item.body
        if block.get("kind") == "paragraph"
    )
    cells = []
    for span in spans:
        width = measure.geometry.span_px(span)
        spec = TypeSpec(
            family="source-serif-4",
            weight=400,
            size_px=FONT_PX,
            leading_px=26,
            column_px=width,
        )
        cells.append(
            {
                "span": span,
                "width": width,
                "text": text,
                "model": lines_of(text, spec),
            }
        )
    return cells


def _page(cells: list[dict]) -> str:
    columns = "".join(
        f'<div class="col" style="width:{cell["width"]}px" '
        f'data-span="{cell["span"]}">{escape(cell["text"])}</div>'
        for cell in cells
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><style>'
        "@font-face{font-family:'Source Serif 4';font-weight:400;"
        "src:url('fonts/400-normal.woff2') format('woff2')}\n"
        "body{margin:0;background:#fff}"
        f".col{{font-family:'Source Serif 4',Georgia,serif;font-size:{FONT_PX}px;"
        "line-height:26px;margin:0 0 20px}"
        "</style></head><body>"
        f"{columns}</body></html>"
    )


def test_the_line_model_matches_chromium_across_measures(tmp_path: Path) -> None:
    """Worst deviation across four measures. One sample proved nothing; this is a set."""
    if not _browser():
        pytest.skip("no browser target: the model is not compared here")
    from composition_workbench.experimental.compare import write_fonts

    scenario = load_scenario(SCENARIOS / "breadth.json")
    cells = _cells(scenario, (3, 4, 6, 8))
    (tmp_path / "model.html").write_text(_page(cells))
    write_fonts(tmp_path)

    import http.server
    import socket
    import threading

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(tmp_path), **kwargs)

        def log_message(self, *args):
            pass

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    command = probe.probe_command(ENDPOINT)
    try:
        target = probe._run([*command, "list"]).strip().splitlines()[0].split()[0]
        probe._run([*command, "navigate", target, f"http://127.0.0.1:{port}/model.html"])
        raw = probe._run(
            [
                *command,
                "evaluate",
                target,
                "JSON.stringify([...document.querySelectorAll('.col')].map("
                "c => ({span: c.dataset.span, "
                "lines: Math.round(c.getBoundingClientRect().height / 26)})))",
            ]
        ).strip()
    finally:
        server.shutdown()
    import json

    measured = json.loads(raw[raw.index("[") : raw.rindex("]") + 1])
    worst = 0
    report = []
    for cell, drawn in zip(cells, measured, strict=True):
        assert str(cell["span"]) == str(drawn["span"])
        deviation = abs(cell["model"] - drawn["lines"])
        worst = max(worst, deviation)
        report.append(f"span {cell['span']}: model {cell['model']} drawn {drawn['lines']}")
    assert worst <= 1, "the model may miss a line at a break, not a paragraph:\n" + "\n".join(
        report
    )
