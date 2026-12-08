"""Print a page shape's rows, its solved pixels, and its notan — the shape sheet (design §5).

A shape is style data, so the engine can read it out without a browser and without a render:
the same `shape_layout` solve the composer runs, one line per region, and a squint of the
masses. A designer judges a new page shape by reading eight lines instead of shooting a frame.

Why a script and not `harness art shape`: the harness CLI is the task/memory tool and its
subcommands are a documented seam (`docs/extension-seams.md`); a dev read-out beside
`scripts/check_sizes.py` is this repo's pattern for engine introspection, and it calls the one
compiler rather than a second copy of it.

Usage (from the repo root):
    uv run python scripts/shape_sheet.py                 # every shape, both frames
    uv run python scripts/shape_sheet.py --shape watch.diptych --frame a4
    uv run python scripts/shape_sheet.py --day quiet-2026-11-10-watching-grab   # real ink
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

from app.curated.contracts.block_language import Primitive  # noqa: E402
from app.curated.contracts.editorial import EditorialPlan  # noqa: E402
from app.curated.contracts.facts import ItemFacts  # noqa: E402
from app.curated.contracts.style import Block, Frame, Style  # noqa: E402
from app.curated.flow import shape_layout  # noqa: E402
from app.curated.styles import load_style  # noqa: E402

#: One glyph per role, so a shape's masses read as a picture of the page.
NOTAN = {
    "ground": "\u00b7",
    "picture": "\u2588",
    "numeral": "\u2592",
    "rule": "\u2500",
    "text": "\u2591",
}
WIDTH = 20


def _mass(role: str) -> str:
    """One of the five masses a role draws, so every printed part shows in the squint."""
    if role in NOTAN:
        return role
    return "rule" if role in ("line", "rule") else "text"


def shapes(style: Style) -> dict[str, Block]:
    """Every block whose root is `regions`: a page shape, by id."""
    out: dict[str, Block] = {}
    for name, block in style.blocks.items():
        if block.primitives and block.primitives[0].type == "regions":
            out[name] = block
    return out


def rungs(style: Style, shape: str) -> list[str]:
    """The rung rows that name this shape, as `min..max shows` labels."""
    forms = json.loads((REPO / "backend/app/curated/styles/magazine/forms.json").read_text())
    out: list[str] = []
    for route in forms["form_routes"]:
        for rung in route["rungs"]:
            if rung.get("composition") == shape:
                top = rung.get("max_entries")
                out.append(f"{rung['min_entries']}..{top if top is not None else '+'} shows")
    return out


def role_of(primitive: Primitive) -> str:
    """What mass a row draws, for the squint: a picture, a numeral, words, a rule."""
    if primitive.type in NOTAN:
        return primitive.type
    if primitive.type in ("regions", "region", "row", "stack", "repeat", "flow", "layer"):
        return ""
    return "text"


def rows_of(region: Primitive) -> list[Primitive]:
    """The leaves under one region, in reading order."""
    out: list[Primitive] = []

    def walk(primitives: list[Primitive]) -> None:
        for one in primitives:
            if one.children:
                walk(one.children)
            else:
                out.append(one)

    walk(region.children)
    return out


def day_rows(day: str) -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    """One real day's editorial plan and facts, from the release-page corpus."""
    from app.curated.dev import review

    corpus = REPO / "harness-local/agent-workflow/evidence/release-page/reel-input/corpus"
    review.MEASURED = corpus.parent / "measured"
    edition = review.one_day_edition(day, directory=corpus, desks=True)
    return edition.plan, {item.item_id: item for item in edition.pool}


def measured_sheet(style: Style, day: str, frame: Frame) -> str:
    """The shape a real day draws, with its rows solved and its parts counted per region."""
    from app.curated.flow.composition import composed_shape

    editorial, facts = day_rows(day)
    name, result = composed_shape(editorial, facts, style, frame.frame_id)
    values = list(result.rows)
    out = [f"== {day}  {frame.frame_id}  draws `{name}`"]
    for row in values:
        inside = [one for one in result.primitives if row.y_px <= one.y_px < row.y_px + row.h_px]
        marks = "".join(NOTAN.get(_mass(str(one.role)), "") for one in inside) or "(no rows)"
        height = row.region.height
        rule = (
            "?"
            if height is None
            else json.dumps(height.model_dump(exclude_none=True), separators=(",", ":"))
        )
        out.append(
            f"  {row.region.id!s:9s} {rule:24s} -> {row.y_px:4d}.."
            f"{row.y_px + row.h_px:<4d} x{row.x_px} w{row.w_px}  {marks}"
        )
    return "\n".join(out)


def sheet(style: Style, shape_id: str, frame: Frame) -> str:
    block = style.blocks[shape_id]
    root = block.primitives[0]
    left, top, width, height = shape_layout.box_of(frame, root.box)
    native = {
        index: 0
        for index, region in enumerate(root.children)
        if region.height is not None and region.height.native
    }
    solved = shape_layout.solve(
        root.children,
        (left, top, width, height),
        root.gap_px or 0,
        native,
        [],
        frame_id=frame.frame_id,
    )
    lines = [
        f"{shape_id}  {frame.frame_id} {frame.width_px}x{frame.height_px}  "
        f"{root.box or 'art'} box {width}x{height} at {left},{top}  gap {root.gap_px or 0}"
    ]
    for row in solved:
        region = row.region
        rule = region.height.model_dump(exclude_none=True) if region.height is not None else {}
        pads = region.pads_for(frame.frame_id)
        leaves = rows_of(region)
        marks = "".join(NOTAN.get(role_of(one), "") for one in leaves) or "(no rows)"
        lines.append(
            f"  {region.id!s:9s} {json.dumps(rule, separators=(',', ':')):24s} "
            f"-> {row.y_px:4d}..{row.y_px + row.h_px:<4d} x{row.x_px} w{row.w_px} "
            f"pad{list(pads)}  {marks}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shape", default=None)
    parser.add_argument("--frame", default="a4,phone")
    parser.add_argument(
        "--day", default=None, help="a corpus day: solve the shape it really draws, at 100%%"
    )
    args = parser.parse_args(argv)
    style = load_style()
    found = shapes(style)
    wanted = [args.shape] if args.shape else sorted(found)
    frames = [one for one in style.frames if one.frame_id in args.frame.split(",")]
    out: list[str] = []
    if args.day:
        for frame in frames:
            print(measured_sheet(style, args.day, frame))
        return 0
    for shape_id in wanted:
        if shape_id not in found:
            raise SystemExit(f"no page shape `{shape_id}`; shapes: {', '.join(sorted(found))}")
        named = rungs(style, shape_id)
        out.append(f"== {shape_id}  rungs: {', '.join(named) if named else 'no rung names it'}")
        for frame in frames:
            out.append(sheet(style, shape_id, frame))
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
