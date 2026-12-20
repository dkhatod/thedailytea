#!/usr/bin/env python3
"""One showcase page, composed from DATA through the composer's own functions, drawn by the reader.

ADR-0122's proof is that an art move costs a style row, not engine code. A showcase is therefore
a block of **style primitives** (a JSON fragment) over **real facts** (an item of a real night,
or a fixture captured from a real source), composed by `render` and `compile_effects` — the
composer's own functions — and shot through the real SvelteKit reader by `page.mjs`. Nothing in
this file names a showcase, a move or a block: it loads a definition, pours it and shoots it.

    uv run python scripts/showcase_png.py --showcase atelier --frames a4,phone
    uv run python scripts/showcase_png.py --showcase cover-a --out /tmp/shot --port 4300

A definition (`harness-local/.../evidence/foundation/showcases/<name>.json`) states:
`block` (a style block's primitives), `values` (its slots), `item` (facts, or `item_from` + an
`entry_id` to borrow a real item's facts from a corpus day), `frame`, `role`, `base` (the day
whose art direction seeds the page) and optional `palette` (the page's own palette, from the
picture it prints).
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REEL = ROOT / "scripts" / "edition_reel"
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(ROOT / "backend"))

from compose_days import write_bundle  # noqa: E402

from app.curated.contracts.block_language import Primitive as Row  # noqa: E402
from app.curated.contracts.facts import ItemFacts  # noqa: E402
from app.curated.contracts.page_plan import Page, PagePlan, Palette, Provenance  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.editor.direction import build_direction, printed_items  # noqa: E402
from app.curated.editor.route import seed_decision, select_routes  # noqa: E402
from app.curated.flow.block_parts import BlockContext  # noqa: E402
from app.curated.flow.book import cuts_for  # noqa: E402
from app.curated.flow.composition_effects import compile_effects  # noqa: E402
from app.curated.flow.measure.block_layout import height_of, render, render_primitives  # noqa: E402
from app.curated.probes.review import one_day_edition  # noqa: E402
from app.curated.styles import style_document  # noqa: E402

#: Where a showcase definition lives.
SHOWCASES = ROOT / "harness-local" / "agent-workflow" / "evidence" / "foundation" / "showcases"

#: The corpus the definitions borrow real material from.
CORPUS = ROOT / "harness-local" / "corpus"

#: The default output: the foundation's own review folder.
DEFAULT_OUT = ROOT / "harness-local" / "review" / "fd1-showcases"


def free_port(start: int = 4310) -> int:
    """The first port from `start` that nothing is listening on: a lane owns its own server."""
    for port in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise SystemExit("showcase: no free port")


def _style_with(definition: dict[str, Any]) -> Style:
    """The shipped style plus the showcase's own block: the one row this page costs."""
    document = style_document("magazine")
    primitives = list(definition.get("block") or [])
    for entry in definition.get("plate") or []:
        primitives.extend(entry["primitives"])
    block = {
        "needs": [],
        "primitives": primitives,
    }
    document["blocks"] = {**document["blocks"], definition.get("block_id", "showcase"): block}
    if definition.get("effect_recipes"):
        document["effect_recipes"] = {
            **document["effect_recipes"],
            **definition["effect_recipes"],
        }
    if definition.get("types"):
        _pour_types(document, definition["types"])
    return Style.model_validate(document)


def _pour_types(document: dict[str, Any], rows: dict[str, Any]) -> None:
    """A definition's own type roles, poured where the token sheet puts them.

    The sheet owns every role (`tokens.sheet_for`): `document["types"]` is the a4 set, and every
    other frame carries its own under `frame["type_scale"]["roles"]`. A definition states a
    role flat (every frame the same) or per frame, exactly as `tokens.json` does, and this is the
    one place that knows the difference. A page's display size is therefore a row, never a
    constant in the reader.
    """
    for name, row in rows.items():
        framed = "cut" in row and isinstance(row.get("cut"), str)
        a4 = {**row["a4"], "cut": row["cut"]} if framed else row
        document["types"][name] = a4
        for frame in document.get("frames", []):
            roles = (frame.get("type_scale") or {}).get("roles")
            if roles is None:
                continue
            own = row.get(frame["frame_id"]) if framed else None
            roles[name] = {**own, "cut": row["cut"]} if own is not None else a4


def _item(definition: dict[str, Any], pool: list[ItemFacts]) -> ItemFacts:
    """The page's facts: written in the definition, or borrowed from a real night's item."""
    if "item" in definition:
        return ItemFacts.model_validate(definition["item"])
    wanted = definition["item_from"]
    found = next((one for one in pool if wanted in one.item_id), None)
    if found is None:
        raise SystemExit(f"showcase: the base day has no item {wanted!r}")
    if definition.get("item_overrides"):
        found = found.model_copy(update=definition["item_overrides"])
    return found


def _direction(style: Style, plan: Any, by_id: dict[str, ItemFacts]) -> Any:
    """The real art direction of the base day: the page's palette, contrast floor and fallbacks.

    The same three product calls the composer's own day makes (`editor.route.seed_decision`,
    `select_routes`, `build_direction`), so a showcase reads the style's rows and never a
    constant written for the showcase.
    """
    items, entries = printed_items(plan, by_id)
    seed = seed_decision(
        select_routes(
            items,
            entries,
            style=style,
            desk_ids=style.desk_ids(),
            desks={desk.desk_id for desk in plan.desks if desk.item_ids},
        ),
        style=style,
        lead_desk=next((desk.desk_id for desk in plan.desks if desk.lead == plan.lead), None),
        printed_by_desk={desk.desk_id: len(desk.item_ids) for desk in plan.desks},
        departments=sum(1 for desk in plan.desks if desk.item_ids),
    )
    art = build_direction(plan, by_id, style=style, route_override=seed)
    return art.forms[0]


def _page(
    definition: dict[str, Any],
    style: Style,
    item: ItemFacts,
    direction: Any,
    frame: Any,
    cuts: dict[str, Any],
) -> Page:
    """One page: the block measured, each part compiled to its plan primitive."""
    block_id = definition.get("block_id", "showcase")
    width = frame.content_px
    ctx = BlockContext(
        values=definition.get("values") or {},
        item=item,
        picture=item.picture,
        frame_id=frame.frame_id,
    )
    # A *plate* states boxes: each entry is one measured box of the page (the atelier comp's
    # own geometry), poured by the composer's own `render_primitives`. A *block* is the same
    # run without boxes, stacked down the measure. Both are data; the rig makes no choice.
    if definition.get("plate"):
        parts = []
        for entry in definition["plate"]:
            # A bleeding plate stands at the page's own edge: its box is already in page pixels,
            # so the frame's margin is not added to it (a full-bleed cover).
            bleed = bool(entry.get("bleed"))
            stated = entry["box"]
            box = tuple(stated[frame.frame_id] if isinstance(stated, dict) else stated)
            poured = render_primitives(
                style,
                [Row.model_validate(one) for one in entry["primitives"]],
                ctx,
                box[2],
                cuts,
                box=(
                    box[0] if bleed else box[0] - frame.margin_left_px,
                    box[1] if bleed else box[1] - frame.margin_top_px,
                    box[2],
                    box[3],
                ),
            ).parts
            # The plate's boxes are page coordinates: offset each part by the frame's margin
            # here (a bleeding entry is already at the page's edge), so the later pass that
            # draws the plan adds nothing.
            parts.extend(
                replace(
                    one,
                    x_px=one.x_px + (0 if bleed else frame.margin_left_px),
                    y_px=one.y_px + (0 if bleed else frame.margin_top_px),
                )
                for one in poured
            )
    else:
        parts = render(style, block_id, ctx, width, cuts)
    # A part states the limit it met; the page carries the first as its own finding.
    finding = next((one.finding for one in parts if one.finding is not None), None)
    primitives = []
    for part in parts:
        if part.source is None:
            continue
        primitive = compile_effects(
            part.source,
            part,
            style=style,
            direction=direction,
            frame=frame,
            entry=item.entries[0] if item.entries else None,
            desk_id=definition.get("desk_id", ""),
        )
        primitives.append(primitive)
    palette = Palette.model_validate(definition["palette"]) if definition.get("palette") else None
    return Page(
        n=1,
        role=definition.get("role", "feature"),
        section=definition.get("section", ""),
        desk=definition.get("desk_id", ""),
        stock=bool(definition.get("stock", False)),
        palette=palette,
        slack_px=max(0, frame.height_px - height_of(parts)) if parts else frame.height_px,
        primitives=primitives,
        finding=finding,
    )


def _plan(style: Style, frame: Any, page: Page) -> PagePlan:
    """The plan the reader draws: one page, the frame's own palette, its provenance."""
    return PagePlan(
        schema_version="12",
        edition_id="showcase",
        frame_id=frame.frame_id,
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name=style.name,
            style_version=style.version,
            contract_versions={"page_plan": "12"},
        ),
        palette=Palette(
            stock="#f2eee4",
            accent="#87420a",
            accent_paper="#87420a",
            paper="#f7f4ec",
            ink="#1b221f",
            chalk="#f4f1e8",
            soft="#8a867c",
            muted_stock="#b9b3a4",
            mat="#ffffff",
            mat_stock="#ffffff",
        ),
        pages=[page],
    )


def compose(name: str, frame_id: str = "") -> tuple[dict[str, Any], str]:
    """One showcase as the bundle the reader's dev route reads."""
    path = SHOWCASES / f"{name}.json"
    if not path.is_file():
        raise SystemExit(f"showcase: no definition at {path}")
    return compose_definition(json.loads(path.read_text()), frame_id)


def compose_definition(
    definition: dict[str, Any], frame_id: str = ""
) -> tuple[dict[str, Any], str]:
    """One showcase definition (in memory) as the bundle: the parameter's own entry point."""
    name = str(definition.get("name", "showcase"))
    style = _style_with(definition)
    base = one_day_edition(definition["base"], directory=CORPUS / "measured", desks=True)
    by_id = {one.item_id: one for one in base.pool}
    item = _item(definition, base.pool)
    by_id[item.item_id] = item
    direction = _direction(style, base.plan, by_id)
    wanted = frame_id or definition.get("frame", "a4")
    frame = next(one for one in style.frames if one.frame_id == wanted)
    cuts = cuts_for(style)
    page = _page(definition, style, item, direction, frame, cuts)
    plan = _plan(style, frame, page)
    bundle = {
        "schema_version": "12",
        "kind": "showcase",
        "edition_id": f"showcase-{name}",
        "day": f"showcase-{name}",
        "frames": [
            {
                "frame": frame.model_dump(mode="json"),
                "plan": plan.model_dump(mode="json"),
            }
        ],
    }
    return bundle, f"showcase-{name}"


def shoot(bundle: dict[str, Any], day: str, *, out: Path, frames: str, port: int) -> int:
    """Write the bundle and draw it through `page.mjs`, exactly as `page_png.py` does."""
    with tempfile.TemporaryDirectory(prefix="showcase-bundles-") as bundles:
        write_bundle(Path(bundles), {"day": day, "bundle": {**bundle, "day": day}})
        failures = 0
        for frame in [one.strip() for one in frames.split(",") if one.strip()]:
            command = [
                "node",
                str(REEL / "page.mjs"),
                "--bundles",
                bundles,
                "--out",
                str(out / frame),
                "--cache",
                str(ROOT / "harness-local" / "cache" / "edition-reel-pictures"),
                "--tree",
                str(ROOT),
                "--day",
                day,
                "--frame",
                frame,
                "--port",
                str(port or free_port()),
                "--allow-missing-pictures",
            ]
            done = subprocess.run(  # noqa: S603 - a fixed command, no user input
                command, capture_output=True, text=True, check=False
            )
            line = next(
                (one for one in reversed(done.stdout.splitlines()) if one.startswith("{")), ""
            )
            if not line:
                print(f"{frame}: no report\n{done.stderr[-2000:]}")
                failures += 1
                continue
            report = json.loads(line)
            if "error" in report:
                print(f"{frame}: ERROR {report['error']}")
                failures += 1
                continue
            for page in report["pages"]:
                print(
                    f"{frame}  page {page['n']}  {page['path']}"
                    f"  pictures {page['printed']}/{page['pictures']} drawn"
                )
                for missing in page["missing"]:
                    print(f"        missing picture {missing['hash']}")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--showcase", required=True, help="the definition's name")
    parser.add_argument("--frames", default="a4,phone", help="frames to draw")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output directory")
    parser.add_argument("--port", type=int, default=0, help="the dev server's port")
    args = parser.parse_args(argv)
    failures = 0
    for frame in [one.strip() for one in args.frames.split(",") if one.strip()]:
        bundle, day = compose(args.showcase, frame)
        plan = bundle["frames"][0]["plan"]["pages"][0]
        print(
            f"showcase {args.showcase} [{frame}]: {len(plan['primitives'])} primitives,"
            f" role {plan.get('role')}, finding {bool(plan.get('finding'))}"
        )
        failures += shoot(
            bundle, day, out=Path(args.out), frames=frame, port=args.port or free_port()
        )
    return failures


if __name__ == "__main__":
    raise SystemExit(main())
