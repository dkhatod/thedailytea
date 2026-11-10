#!/usr/bin/env python3
"""The gate manifest: bind every number to the artifact it came from.

    PYTHONPATH=backend uv run --project backend python scripts/slice/manifest.py

The gate used to mix revisions: a fit table from one build next to prose from another. This
script writes one manifest that ties together, per snapshot and format:

* the plan file and its sha256,
* the surface revision (the same hash the DOM probe records),
* the DOM snapshot and the plan/surface hashes it was taken under,
* the capture and measure files, when a gate captured any,
* the fit table and the balance table, generated from those artifacts only.

A DOM snapshot whose plan or surface hash does not match is reported as **stale** and is not
used for a number. Captures without a matching plan hash are stale in the same way.

Outputs:

* `harness-local/slice/out/manifest.json` — the machine record;
* `docs/studies/slice-pagination-numbers.md` — the numbers, generated, with provenance.

Nothing here takes a screenshot: the DOM measurement is the evidence.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent.report import furniture_findings, surface_revision  # noqa: E402
from app.composition.intent.terms import asset_identity  # noqa: E402

OUT = ROOT / "harness-local" / "slice" / "out"
SHOTS = ROOT / "harness-local" / "slice" / "shots"
SURFACE = ROOT / "scripts" / "slice" / "surface"
DOC = ROOT / "docs" / "studies" / "slice-pagination-numbers.md"

SNAPSHOTS = ("synthetic", "long-read", "sparse", "image-heavy")
WIDTHS = {1440: ("a4", 1122.52), 390: ("phone", 844.0)}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_record(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(data), "sha256": sha256(data)}


def page_balance(plan: dict, drawn: dict) -> list[dict[str, Any]]:
    """Per page: the body column, the content box, what uses the leftover, and the height."""
    rows: list[dict[str, Any]] = []
    geometry = plan.get("geometry") or {}
    content_w = geometry.get("content_w")
    for index, page in enumerate(plan.get("pages") or ()):
        if not page.get("regions"):
            continue
        drawn_page = next(
            (row for row in drawn.get("pages") or () if row.get("number") == index + 1), {}
        )
        text_w = page.get("text_w")
        rows.append(
            {
                "page": page.get("number"),
                "role": page.get("role"),
                "column_px": text_w,
                "content_px": content_w,
                "remainder_px": round(max(0.0, (content_w or 0) - (text_w or 0)), 1),
                "remainder_use": page.get("remainder_use"),
                "measured_h": drawn_page.get("height"),
                "used_px": page.get("used_px"),
                "fits": page.get("fits"),
            }
        )
    return rows


def fit_rows(snapshot: str, shape: str, width: int, page_h: float) -> dict[str, Any]:
    plan_path = OUT / snapshot / f"plan-{shape}.json"
    dom_path = OUT / snapshot / f"dom-{width}.json"
    plan = json.loads(plan_path.read_text()) if plan_path.exists() else None
    drawn = json.loads(dom_path.read_text()) if dom_path.exists() else None
    plan_hash = sha256(plan_path.read_bytes()) if plan_path.exists() else None
    surface_hash = surface_revision(SURFACE)
    dom_plan = (drawn or {}).get("plan_sha256")
    dom_surface = (drawn or {}).get("surface_sha256")
    status = "current"
    if drawn is None:
        status = "no-snapshot"
    elif not dom_plan or not dom_surface:
        status = "unbound"
    elif dom_plan != plan_hash:
        status = "stale-plan"
    elif dom_surface != surface_hash:
        status = "stale-surface"

    heights = [
        page.get("height")
        for page in (drawn or {}).get("pages") or ()
        if page.get("height") is not None
    ]
    # The page against its box: what the browser drew, not what the plan intended.
    over = [
        {
            "page": index + 1,
            "rendered_px": round(height, 1),
            "box_px": round(page_h, 1),
            "over_px": round(height - page_h, 1),
        }
        for index, height in enumerate(heights)
        if height > page_h + 2
    ]
    if status == "current" and over:
        # A page taller than its box is not a number to report: it is a failed record.
        status = "over-box"
    # The authored furniture reserve against what the page prints. Not fed back into the plan:
    # the render checks the number, and a human changes it.
    chrome = furniture_findings(plan, drawn) if plan and drawn and status != "no-snapshot" else []
    if status == "current" and chrome:
        status = "chrome-mismatch"
    # Front pictures are counted from the **plan**, which by construction contains no excluded
    # block: a "two front photographs" claim must not be satisfiable by an advertisement that
    # the segmentation removed. The DOM is used only to confirm each planned picture rendered
    # with a non-zero box.
    front_paragraph = None
    front_pictures: list[dict[str, Any]] = []
    if plan:
        first = next((page for page in plan.get("pages") or () if page.get("number") == 1), {})
        region = (first.get("regions") or [{}])[0]
        blocks = region.get("blocks") or {}
        drawn_first = (drawn or {}).get("pages") or []
        drawn_blocks = (drawn_first[0].get("blocks") if drawn_first else []) or []
        for row in blocks.get("body") or ():
            if row.get("kind") != "image":
                continue
            front_pictures.append(
                {
                    "block": row.get("block"),
                    "role": "plate" if row.get("plate") else "body",
                    "src": row.get("url"),
                    "height_px_planned": row.get("height_px"),
                }
            )
        # Confirm each planned picture rendered: a body picture by its block row, the plate by
        # the page's picture list (the plate is drawn as a figure, not as a block row).
        drawn_pictures = (drawn_first[0].get("pictures") if drawn_first else []) or []
        drawn_identities = {
            asset_identity(str(pic.get("src") or "")): pic for pic in drawn_pictures
        }
        for picture in front_pictures:
            rows = [
                row
                for row in drawn_blocks
                if row.get("kind") == "image" and row.get("block") == picture["block"]
            ]
            picture["visible"] = bool(rows) and all(row.get("visible") for row in rows)
            # The height the browser drew, against the box the plan declared.
            picture["height_px"] = rows[0].get("height") if rows else None
            seen = drawn_identities.get(asset_identity(str(picture["src"])))
            picture["natural"] = [seen.get("w"), seen.get("h")] if seen else None
        paragraph = next(
            (row for row in blocks.get("body") or () if row.get("kind") == "paragraph"), None
        )
        if paragraph:
            front_paragraph = {
                "block": paragraph.get("block"),
                "chars": len(paragraph.get("text") or ""),
                "text": (paragraph.get("text") or "")[:80],
            }
    return {
        "snapshot": snapshot,
        "shape": shape,
        "width": width,
        "status": status,
        "plan": file_record(plan_path),
        "dom": file_record(dom_path),
        "plan_sha256": plan_hash,
        "dom_plan_sha256": dom_plan,
        "surface_sha256": surface_hash,
        "dom_surface_sha256": dom_surface,
        "pages": len(heights),
        "pages_that_fit": len(heights) - len(over) if status == "current" else None,
        "max_height": max(heights) if heights and status == "current" else None,
        "over": over if status == "current" else [],
        "front_pictures": front_pictures if status == "current" else [],
        "front_paragraph": front_paragraph if status == "current" else None,
        "chrome": [finding.params for finding in chrome],
        "balance": page_balance(plan, drawn or {}) if plan and status == "current" else [],
        "findings": [],
    }


def capture_records(snapshot: str, width: int) -> dict[str, Any] | None:
    """A gate capture, if one exists, with the measure file beside it."""
    pattern = f"s1*-{snapshot}-{width}"
    measure = next(iter(sorted(SHOTS.glob(f"{pattern}-measure.json"))), None)
    pages = sorted(SHOTS.glob(f"{pattern}-p*.png"))
    if measure is None and not pages:
        return None
    return {
        "measure": file_record(measure) if measure else None,
        "pages": [file_record(page) for page in pages[:3]],
        "pages_total": len(pages),
    }


def findings_for(snapshot: str) -> list[dict[str, Any]]:
    contract = OUT / snapshot / "contract-a4.json"
    if not contract.exists():
        return []
    rows = json.loads(contract.read_text()).get("findings") or []
    return [
        row
        for row in rows
        if row.get("code")
        in {"page.folded", "page.thin", "segment.held", "page.unbalanced", "pagination.front-short"}
    ]


def build() -> dict[str, Any]:
    records = []
    for snapshot in SNAPSHOTS:
        for width, (shape, page_h) in WIDTHS.items():
            record = fit_rows(snapshot, shape, width, page_h)
            record["capture"] = capture_records(snapshot, width)
            record["findings"] = findings_for(snapshot) if shape == "a4" else []
            records.append(record)
    return {
        "schema": 1,
        "surface_sha256": surface_revision(SURFACE),
        "snapshots": list(SNAPSHOTS),
        "records": records,
        "stale": [row for row in records if row["status"] != "current"],
    }


def render_doc(manifest: dict[str, Any]) -> str:
    lines = [
        "# S1 pagination numbers (generated)",
        "",
        "Written by `scripts/slice/manifest.py` from the recorded artifacts. Do not edit by hand.",
        f"Surface revision: `{manifest['surface_sha256'][:16]}`.",
        "",
        "A DOM snapshot whose plan hash or surface hash does not match is **stale** and is not",
        "used for a number. Stale records are listed at the end.",
        "",
        "## Fit",
        "",
        "| snapshot | shape | width | status | pages | fit | max height | box | over (page: px) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in manifest["records"]:
        over = ", ".join(f"{item['page']}: +{item['over_px']}" for item in row["over"]) or "—"
        box = next((h for w, (_s, h) in WIDTHS.items() if w == row["width"]), None)
        lines.append(
            f"| {row['snapshot']} | {row['shape']} | {row['width']} | {row['status']} | "
            f"{row['pages']} | {row['pages_that_fit']} | {row['max_height']} | {box} | {over} |"
        )

    lines += [
        "",
        "## Balance: column vs content box",
        "",
        "| snapshot | shape | page | column px | content px | remainder px | used by |",
        "|---|---|---|---|---|---|---|",
    ]
    unbalanced = 0
    for row in manifest["records"]:
        for page in row["balance"]:
            if page["remainder_px"] > 1 and not page["remainder_use"]:
                unbalanced += 1
            used_by = page["remainder_use"] or "**unused**"
            lines.append(
                f"| {row['snapshot']} | {row['shape']} | {page['page']} | {page['column_px']} | "
                f"{page['content_px']} | {page['remainder_px']} | {used_by} |"
            )

    lines += [
        "",
        f"Pages with an unused remainder: **{unbalanced}**.",
        "",
        "## Phone front photograph",
        "",
        (
            "| snapshot | desktop front pictures | phone front pictures | phone visible | "
            "first paragraph the reader gets |"
        ),
        "|---|---|---|---|---|",
    ]
    for snapshot in SNAPSHOTS:
        desktop = next(
            (
                row
                for row in manifest["records"]
                if row["snapshot"] == snapshot and row["shape"] == "a4"
            ),
            {},
        )
        phone = next(
            (
                row
                for row in manifest["records"]
                if row["snapshot"] == snapshot and row["shape"] == "phone"
            ),
            {},
        )
        visible = [
            row
            for row in phone.get("front_pictures", [])
            if row.get("visible") and row.get("height_px")
        ]
        first = phone.get("front_paragraph") or desktop.get("front_paragraph") or {}
        lines.append(
            f"| {snapshot} | {len(desktop.get('front_pictures', []))} | "
            f"{len(phone.get('front_pictures', []))} | {len(visible)} | "
            f"block {first.get('block')}: {first.get('chars')} chars |"
        )

    lines += ["", "## Stale or missing", ""]
    if not manifest["stale"]:
        lines.append("None: every record is bound to the current plan and surface.")
    for row in manifest["stale"]:
        lines.append(
            f"- {row['snapshot']} {row['shape']}: **{row['status']}** (not used for any number)"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    manifest = build()
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    DOC.write_text(render_doc(manifest))
    stale = len(manifest["stale"])
    over = [row for row in manifest["records"] if row["over"]]
    chrome = [row for row in manifest["records"] if row["chrome"]]
    count = len(manifest["records"])
    print(
        f"manifest: {count} records, {stale} not current, "
        f"{len(over)} over-box; wrote {DOC.relative_to(ROOT)}"
    )
    for row in chrome:
        for finding in row["chrome"]:
            print(
                f"  furniture-mismatch: {row['snapshot']} {row['shape']} {finding['role']} "
                f"declares {finding['declared_px']}px, prints {finding['measured_px']}px "
                f"({finding['delta_px']:+}px) — {finding['why']}",
                file=sys.stderr,
            )
    for row in over:
        worst = max(row["over"], key=lambda item: item["over_px"])
        print(
            f"  over-box: {row['snapshot']} {row['shape']} page {worst['page']} "
            f"{worst['rendered_px']}px against a {worst['box_px']}px box "
            f"(+{worst['over_px']}px)",
            file=sys.stderr,
        )
    # Fail closed: a page that does not fit its box, or a record that is not bound to the
    # current plan and surface, is not a number to publish.
    return 1 if (stale or over or chrome) else 0


if __name__ == "__main__":
    raise SystemExit(main())
