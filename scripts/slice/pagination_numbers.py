#!/usr/bin/env python3
"""Write the S1 pagination numbers from the recorded measurements, never by hand.

    PYTHONPATH=backend uv run --project backend python scripts/slice/pagination_numbers.py

Reads `harness-local/slice/shots/*-measure.json` (the renderer's own numbers) and
`harness-local/slice/out/*/dom-*.json` (the drawn pages), and writes
`docs/studies/slice-pagination-numbers.md`. A study that quotes hand-copied maxima drifts
from the artifacts; this file is regenerated or it is wrong.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.composition.intent.geometry import BOXES
from app.composition.intent.report import diagnose_overflow

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "harness-local" / "slice" / "shots"
OUT = ROOT / "harness-local" / "slice" / "out"
DOC = ROOT / "docs" / "studies" / "slice-pagination-numbers.md"

SNAPSHOTS = ("synthetic", "long-read", "sparse", "image-heavy")
WIDTHS = {1440: ("a4", 1122.52), 390: ("phone", 844.0)}


def rows() -> list[dict]:
    data = []
    for snapshot in SNAPSHOTS:
        for width, (shape, page_h) in WIDTHS.items():
            # DOM snapshots only: the pass does not take screenshots. Each page's height is
            # the browser's measurement of the rendered page element.
            path = OUT / snapshot / f"dom-{width}.json"
            if not path.exists():
                continue
            drawn = json.loads(path.read_text())
            heights = [page["height"] for page in drawn["pages"] if page.get("height") is not None]
            if not heights:
                continue
            over = [
                (index + 1, round(height - page_h, 1))
                for index, height in enumerate(heights)
                if height > page_h + 2
            ]
            data.append(
                {
                    "snapshot": snapshot,
                    "shape": shape,
                    "width": width,
                    "pages": len(heights),
                    "fits": len(heights) - len(over),
                    "max_px": max(heights) if heights else None,
                    "page_h": page_h,
                    "over": over,
                }
            )
    return data


def causes_rows(drawn: dict, plan: dict, shape: str, page_h: float, snapshot: str) -> list[str]:
    page_box = BOXES[shape]
    rows = []
    for index, entry in enumerate(drawn.get("pages") or ()):
        height = entry.get("height")
        if height is None or height <= page_h + 2:
            continue
        plan_page = next((p for p in plan["pages"] if p.get("number") == index + 1), {})
        cause, evidence = diagnose_overflow(plan_page, entry, page_box)
        rows.append(
            f"| {snapshot} | {shape} | {index + 1} | "
            f"+{round(height - page_h, 1)} | {cause} | {', '.join(evidence['devices']) or '—'} |"
        )
    return rows


def main() -> int:
    data = rows()
    lines = [
        "# S1 pagination numbers (generated)",
        "",
        "Written by `scripts/slice/pagination_numbers.py` from the recorded DOM measurements.",
        "Do not edit by hand; regenerate after a rebuild. Every number is the renderer's own.",
        "",
        "| snapshot | shape | width | pages | fit | max height | page box | over |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in data:
        over = ", ".join(f"{page}: +{px}" for page, px in row["over"]) or "—"
        lines.append(
            f"| {row['snapshot']} | {row['shape']} | {row['width']} | {row['pages']} | "
            f"{row['fits']} | {row['max_px']} | {row['page_h']} | {over} |"
        )
    lines += [
        "",
        "Regenerated from `harness-local/slice/out/*/dom-*.json` (page element heights).",
        "",
    ]

    # Overflow causes: the evidence on each page decides, or the answer is "unknown".
    causes = [
        "",
        "## Overflow causes (diagnosed, not assumed)",
        "",
        "| snapshot | shape | page | over px | cause | devices on the page |",
        "|---|---|---|---|---|---|",
    ]
    for snapshot in SNAPSHOTS:
        for width, (shape, page_h) in WIDTHS.items():
            dom_path = OUT / snapshot / f"dom-{width}.json"
            plan_path = OUT / snapshot / f"plan-{shape}.json"
            if not dom_path.exists() or not plan_path.exists():
                continue
            drawn = json.loads(dom_path.read_text())
            plan = json.loads(plan_path.read_text())
            for row in causes_rows(drawn, plan, shape, page_h, snapshot):
                causes.append(row)
    lines = [*lines, *causes, ""]

    DOC.write_text("\n".join(lines))
    print(f"wrote {DOC.relative_to(ROOT)} ({len(data)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
