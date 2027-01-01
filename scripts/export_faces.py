#!/usr/bin/env python3
"""Emit the reader's `@font-face` blocks, face variables and shipped-asset pin record.

    uv run python scripts/export_faces.py           # write the generated files
    uv run python scripts/export_faces.py --check   # fail when either is stale

The faces used to be hand-written in `frontend/src/lib/curated/curated-fonts.css`, which
meant a new face was a component edit (`docs/art-direction.md` §8: every face is a style
row of its movement). The file is generated now, from `fonts` and `faces` in the style, so
adding a face is data: one row in `styles/magazine/faces.json`, then this script.

The output is deterministic (sorted, no timestamp, LF), so `--check` is a byte comparison
and a hand-edit is caught by the test that runs it.

Two shapes are emitted, and nothing else:

- one `@font-face` per cut that ships, named `curated-<cut id>`, declared weight 400
  normal because each cut is a static instance and its file carries the weight;
- one variable per face role per scope (`--curated-face-<role>` for the house hand,
  `--curated-face-<scope>-<role>` for a movement), each a family stack that ends in the
  style's own fallback tail.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.curated.contracts.canonical import sha256_digest  # noqa: E402
from app.curated.contracts.faces import HOUSE_SCOPE, PINNED_ROLES, Font  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.styles import load_style  # noqa: E402
from app.services.artifact_contract import ShippedAssets  # noqa: E402

ASSETS = ShippedAssets(ROOT)
TARGET = ASSETS.font_css
PINS = ASSETS.pins

#: The family name the reader draws a cut under (the page plan carries the cut id alone).
FAMILY_PREFIX = "curated-"

HEADER = """/*
 * The curated edition's faces, generated from the style's own rows
 * (`backend/app/curated/styles/magazine/faces.json`). Do not edit: run
 * `uv run python scripts/export_faces.py`, and `backend/tests/test_curated_faces.py`
 * fails when the two disagree.
 *
 * Adding a face is data: one row in `fonts` (the file, its licence, its bytes, the roles
 * it fills and its scope) and one line in `faces.roles`. The house-hand roles — `body`
 * and `furniture` — are pinned to the house scope; a movement states only the roles it
 * brings (art-direction §1, §8).
 *
 * Each cut is a static instance, so every family is declared weight 400 normal: the file
 * itself carries the weight and the slant. The reader names the cut and nothing else; a
 * cut with no file is a missing font, which the parity rig reports rather than hides.
 *
 * The composing rules that belong beside these faces — `font-optical-sizing: none`,
 * `font-kerning: normal`, `font-variant-ligatures: none`, `font-variant-numeric: normal`,
 * `hyphens: none` — are set on the drawn primitives (`Primitive.svelte`, `Page.svelte`),
 * where the element is.
 */"""


def family(cut: str) -> str:
    """The CSS family name of a cut: the one rule the reader and this file share."""
    return f"{FAMILY_PREFIX}{cut}"


def stack(style: Style, cut: str | None) -> str:
    """A role's stack: the cut, or the tail alone when no cut ships for the role here."""
    if cut is None:
        return "var(--curated-fallback)"
    return f"'{family(cut)}', var(--curated-fallback)"


def face_blocks(style: Style) -> list[str]:
    """One `@font-face` per cut that ships, in cut-id order."""
    blocks: list[str] = []
    for cut in sorted(style.fonts):
        font: Font = style.fonts[cut]
        licence = f"{font.typeface}, {font.licence}, {font.bytes:,} bytes"
        blocks.append(
            "\n".join(
                [
                    f"/* {licence} */",
                    "@font-face {",
                    f"\tfont-family: '{family(cut)}';",
                    f"\tsrc: url('/fonts/curated/{font.file}') format('woff2');",
                    "\tfont-weight: 400;",
                    "\tfont-style: normal;",
                    "\tfont-display: swap;",
                    "}",
                ]
            )
        )
    return blocks


def role_variables(style: Style) -> list[str]:
    """The house hand's variables, then each movement's, in the roles' own order."""
    lines = ["", "\t/* the tail of every stack: the reader's own faces for what no cut has */"]
    lines.append(f"\t--curated-fallback: {style.faces.fallback};")
    lines += ["", "\t/* the house hand: the roles a movement may never change */"]
    house = style.faces.roles.get(HOUSE_SCOPE, {})
    for role in style.faces.role_names:
        lines.append(f"\t--curated-face-{role}: {stack(style, house.get(role) or None)};")
    movements = sorted(scope for scope in style.faces.roles if scope != HOUSE_SCOPE)
    if movements:
        lines += [
            "",
            "\t/* a movement's own faces: the roles it states, the house hand for the rest */",
        ]
    for scope in movements:
        stated = style.faces.roles[scope]
        for role in style.faces.role_names:
            if role in stated:
                lines.append(
                    f"\t--curated-face-{scope}-{role}: {stack(style, stated[role] or None)};"
                )
    return lines


def export(style: Style) -> str:
    """The generated file's text, from the style's faces alone."""
    parts = [HEADER]
    parts += face_blocks(style)
    parts.append("\n:root {" + "\n".join(role_variables(style)) + "\n}")
    return "\n\n".join(parts[:-1]) + "\n" + parts[-1] + "\n"


def wire_path(root: Path = ROOT) -> Path:
    """The generated TypeScript face-role export the reader imports."""
    return root / "frontend/src/lib/curated/faces-wire.ts"


def export_wire(style: Style) -> str:
    """The reader's face-role names, generated from the style's faces rows."""
    roles = list(style.faces.role_names)
    page_roles = [role for role in roles if role not in PINNED_ROLES]
    literals = " | ".join(json.dumps(role) for role in roles) or "never"
    names = json.dumps(roles, ensure_ascii=False)
    page_names = json.dumps(page_roles, ensure_ascii=False)
    return (
        "/** GENERATED by scripts/export_faces.py from the style's faces rows "
        "(faces.role_names); edit faces.json, not this file. */\n\n"
        f"export type FaceRole = {literals};\n"
        f"export const FACE_ROLES: readonly FaceRole[] = {names};\n"
        f"export const PAGE_FACE_ROLES: readonly FaceRole[] = {page_names};\n"
    )


def _digest_record(body: bytes) -> dict[str, object]:
    return {"digest": sha256_digest(body), "size": len(body)}


def _add_asset(records: dict[str, dict[str, object]], name: str, body: bytes) -> None:
    record = _digest_record(body)
    existing = records.get(name)
    if existing is not None and existing != record:
        raise ValueError(f"two curated assets share the name {name!r} with different bytes")
    records[name] = record


def pin_assets(style: Style, assets: ShippedAssets) -> dict[str, dict[str, object]]:
    """Every curated font, every face's licence and the CSS, keyed and digest from the bytes."""
    records: dict[str, dict[str, object]] = {}
    css = export(style).encode("utf-8")
    _add_asset(records, assets.font_css.relative_to(assets.root).as_posix(), css)
    licences: set[str] = set()
    for cut in sorted(style.fonts):
        font: Font = style.fonts[cut]
        if Path(font.file).name != font.file:
            raise ValueError(f"cut {cut!r} names a file outside the curated font directory")
        path = assets.font_path(font.file)
        try:
            body = path.read_bytes()
        except OSError as error:
            raise ValueError(
                f"cut {cut!r} names {font.file}, which does not ship: {error}"
            ) from error
        digest = hashlib.sha256(body).hexdigest()
        if font.bytes != len(body) or font.sha256 != digest:
            raise ValueError(
                f"cut {cut!r} row states {font.bytes} bytes and sha256 {font.sha256[:12]}, "
                f"but {font.file} has {len(body)} bytes and sha256 {digest[:12]}; "
                "update the row in faces.json or re-instance the font"
            )
        _add_asset(records, path.name, body)
        licence_path, licence_name = assets.licence_path(font.typeface)
        if licence_name not in licences:
            _add_asset(records, licence_name, licence_path.read_bytes())
            licences.add(licence_name)
    return {name: records[name] for name in sorted(records)}


def export_pins(style: Style, assets: ShippedAssets = ASSETS) -> str:
    """The generated shipped-asset pin record, sorted and timestamp-free."""
    return json.dumps({"assets": pin_assets(style, assets)}, indent=2, sort_keys=True) + chr(10)


def main(argv: list[str], *, root: Path = ROOT, style: Style | None = None) -> int:
    assets = ShippedAssets(root)
    target = assets.font_css
    pins_path = assets.pins
    wire = wire_path(root)
    resolved = style or load_style()
    text = export(resolved)
    wire_text = export_wire(resolved)
    try:
        pins = export_pins(resolved, assets)
    except (OSError, ValueError) as error:
        print(f"{pins_path.relative_to(root).as_posix()} cannot be derived: {error}")
        return 1
    if "--check" in argv:
        stale: list[str] = []
        if (target.read_text() if target.exists() else "") != text:
            stale.append(target.relative_to(root).as_posix())
        if (pins_path.read_text() if pins_path.exists() else "") != pins:
            stale.append(pins_path.relative_to(root).as_posix())
        if (wire.read_text() if wire.exists() else "") != wire_text:
            stale.append(wire.relative_to(root).as_posix())
        if stale:
            print(f"{', '.join(stale)} is stale — run scripts/export_faces.py")
            return 1
        print(
            f"{target.relative_to(root)}, {pins_path.relative_to(root)} and "
            f"{wire.relative_to(root)} are current"
        )
        return 0
    target.write_text(text)
    pins_path.write_text(pins)
    wire.write_text(wire_text)
    print(
        f"wrote {target.relative_to(root)} ({len(text.splitlines())} lines), "
        f"{pins_path.relative_to(root)} ({len(pins.splitlines())} lines) and "
        f"{wire.relative_to(root)} ({len(wire_text.splitlines())} lines)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
