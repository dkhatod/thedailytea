#!/usr/bin/env python3
"""Emit the reader's `@font-face` blocks and face variables from the style's own rows.

    uv run python scripts/export_faces.py           # write the file
    uv run python scripts/export_faces.py --check   # fail when it is stale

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

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "frontend" / "src" / "lib" / "curated" / "curated-fonts.css"

sys.path.insert(0, str(ROOT / "backend"))

from app.curated.contracts.faces import FACE_ROLES, HOUSE_SCOPE, Font  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.styles import load_style  # noqa: E402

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
                    "\tfont-display: block;",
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
    for role in FACE_ROLES:
        lines.append(f"\t--curated-face-{role}: {stack(style, house.get(role) or None)};")
    movements = sorted(scope for scope in style.faces.roles if scope != HOUSE_SCOPE)
    if movements:
        lines += [
            "",
            "\t/* a movement's own faces: the roles it states, the house hand for the rest */",
        ]
    for scope in movements:
        stated = style.faces.roles[scope]
        for role in FACE_ROLES:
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


def main(argv: list[str]) -> int:
    text = export(load_style())
    if "--check" in argv:
        committed = TARGET.read_text() if TARGET.exists() else ""
        if committed != text:
            print(f"{TARGET.relative_to(ROOT)} is stale — run scripts/export_faces.py")
            return 1
        print(f"{TARGET.relative_to(ROOT)} is current")
        return 0
    TARGET.write_text(text)
    print(f"wrote {TARGET.relative_to(ROOT)} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
