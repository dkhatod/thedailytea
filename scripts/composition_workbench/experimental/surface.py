"""The surface data: one plan, and everything a renderer needs to draw it.

The legacy reader draws a page from placements: a grid cell holds a block, and the
page is finished before it is drawn. That contract is why a phone cannot read the
paper — the sheet has a fixed width and the reader pans across it.

This module produces a different artifact for a different kind of reader: the plan
as data, with the material attached, so a surface can decide **how** to draw it at
the width it actually has. The plan keeps the decisions (what leads, what
continues, what the page is for, why). The surface keeps the typography, the
columns, and the reflow.

Nothing here decides anything. It is a projection of `EditionPlan` plus the items
it prints, shaped for a browser and honest about the reasons.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ..model import Scenario, load_scenario
from . import designers, look, studio
from .plan import EditionPlan, Region, plan_json


def _block(block: dict[str, Any]) -> dict[str, Any]:
    """One body block, in the shape a surface can print without guessing."""
    kind = str(block.get("kind", "paragraph"))
    out: dict[str, Any] = {"kind": kind}
    for key in ("text", "level", "url", "alt", "caption", "width", "height"):
        if key in block and block[key] not in (None, ""):
            out[key] = block[key]
    if kind == "list":
        out["items"] = list(block.get("items") or [])
    return out


def _item(scenario: Scenario, item_id: str, blocks: range) -> dict[str, Any]:
    item = scenario.item(item_id)
    body = [_block(block) for block in item.body]
    printed = [
        _block(block)
        for block in body[blocks.start : blocks.stop]
        if block.get("text") or block.get("url")
    ]
    return {
        "id": item.id,
        "title": item.title,
        "deck": item.deck,
        "byline": item.byline,
        "source": item.source,
        "url": getattr(item, "url", None),
        "image": {
            "url": item.image,
            "width": item.image_width,
            "height": item.image_height,
        }
        if item.image
        else None,
        "body": printed,
    }


def _region(scenario: Scenario, region: Region) -> dict[str, Any]:
    part = region.part
    out: dict[str, Any] = {
        "slot": region.slot,
        "role": region.role,
        "type": region.type_role,
        "layout": region.layout,
        "span": region.span,
        "col": region.col,
        "row": region.row,
        "rows": region.rows,
        "item": part.item_id,
        "part": {"start": part.start, "end": part.end},
        "drop_cap": region.drop_cap,
        "pull_quote": region.pull_quote,
        "caption": region.caption,
        "jump": region.jump,
        "blocks": _item(scenario, part.item_id, range(part.start, part.end + 1)),
    }
    if region.figure is not None:
        out["figure"] = {
            "number": getattr(region.figure, "number", None),
            "caption": getattr(region.figure, "caption", None),
        }
    return out


def surface_json(scenario: Scenario, plan: EditionPlan, *, title: str = "") -> dict[str, Any]:
    """The plan, the material it prints, and the reasons behind each page."""
    pages: list[dict[str, Any]] = []
    for page in plan.pages:
        pages.append(
            {
                "number": page.number,
                "section": page.section,
                "kind": page.role or "page",
                "device": page.device,
                "role": page.role,
                "reason": page.role_reason,
                "labels": [
                    {"section": label.section, "kind": label.kind, "row": label.row}
                    for label in page.labels
                ],
                "regions": [_region(scenario, region) for region in page.regions],
            }
        )
    data = plan_json(plan)
    data["title"] = title or plan.label
    data["pages"] = pages
    return data


def from_spread(plan_path: Path, scenario_path: Path) -> dict[str, Any]:
    """The spread plan and its material, as one document a surface can draw.

    The spread composer keeps its pages as moves and block indices; the material
    stays in the scenario. A surface needs both, so this joins them once instead
    of making every renderer do it, and it keeps each page's structured reason so
    the reader can be told why a page looks the way it does.
    """
    plan = json.loads(plan_path.read_text())
    scenario = json.loads(scenario_path.read_text())
    items = {item["id"]: item for item in scenario["items"]}
    pages: list[dict[str, Any]] = []
    for index, page in enumerate(plan["pages"], start=1):
        item = items.get(page.get("item_id") or "", {})
        body = item.get("body") or []
        printed = page.get("printed") or []
        kind = page.get("page") or "inside"
        if kind == "rest" or kind == "contents":
            rows = []
            for move in page.get("moves", []):
                rows.extend(move.get("params", {}).get("rows") or [])
            pages.append(
                {
                    "number": index,
                    "section": page.get("section") or "The Daily Tea",
                    "role": kind,
                    "device": kind,
                    "reason": (page.get("reasons") or [{}])[0],
                    "labels": [],
                    "regions": [],
                    "list": rows,
                }
            )
            continue
        region = {
            "slot": "story",
            "role": "lead" if index == 1 else ("continuation" if page.get("start") else "story"),
            "type": "story",
            "layout": "measure",
            "span": 12,
            "col": 0,
            "row": 0,
            "rows": 0,
            "drop_cap": bool(page.get("moves") and page["moves"][0]["kind"] == "display"),
            "jump": bool(page.get("jump")),
            "blocks": {
                "title": item.get("title", ""),
                "deck": item.get("deck"),
                "byline": item.get("byline"),
                "source": item.get("source"),
                "url": item.get("url"),
                "image": None,
                "body": [body[i] for i in printed if 0 <= i < len(body)],
            },
        }
        pages.append(
            {
                "number": index,
                "section": page.get("section") or "The Daily Tea",
                "role": page.get("role") or kind,
                "device": (page.get("moves") or [{}])[0].get("kind", ""),
                "reason": (page.get("reasons") or [{}])[0],
                "labels": [],
                "regions": [region],
            }
        )
    return {
        "title": plan.get("edition") or "The Daily Tea",
        "label": f"{len(pages)} pages · {plan.get('format') or ''}",
        "pages": pages,
        "ledger": plan.get("ledger"),
        "status": plan.get("status"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out", required=True, help="the JSON a surface loads")
    parser.add_argument("--look", default="conversation")
    parser.add_argument("--stance", default="daily")
    parser.add_argument("--title", default="")
    parser.add_argument(
        "--spread", action="store_true", help="read a spread plan instead of composing"
    )
    parser.add_argument("--plan", default="", help="the spread plan to join with --scenario")
    args = parser.parse_args(argv)

    if args.spread:
        data = from_spread(Path(args.plan or args.out), Path(args.scenario))
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=1, ensure_ascii=False))
        print(f"wrote {out} — {len(data['pages'])} pages")
        return 0

    scenario = load_scenario(Path(args.scenario))
    cell = studio.compose_cell(
        scenario,
        look.load(studio.LOOKS_DIR / f"{args.look}.toml"),
        designers.of(args.stance),
    )
    if cell.plan is None:
        print(f"no edition: {cell.error}")
        return 1
    data = surface_json(scenario, cell.plan, title=args.title or scenario.name)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    regions = sum(len(page["regions"]) for page in data["pages"])
    print(f"wrote {out} — {len(data['pages'])} pages, {regions} regions")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())
