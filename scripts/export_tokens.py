"""Emit the house style's CSS custom properties from the token sheet.

    uv run --project python scripts/export_tokens.py           # write the file
    uv run --project python scripts/export_tokens.py --check   # fail when it is stale

The mockups read `docs/mockups/curated-edition/tokens.generated.css`; no mockup states a
house value in its own `:root`. The export is deterministic (sorted, no timestamp, LF), so a
`--check` is a byte comparison and a hand-edit is caught by the test that runs it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOCKUPS = ROOT / "docs" / "mockups" / "curated-edition"
SHEET = ROOT / "backend" / "app" / "curated" / "styles" / "magazine" / "tokens.json"

sys.path.insert(0, str(ROOT / "backend"))

from app.curated.contracts.common import contrast_ratio, mix  # noqa: E402
from app.curated.contracts.tokens import TokenSheet  # noqa: E402

#: The face stacks the mockups name. A cut the sheet uses must be here, so a stack cannot
#: drift from the sheet without the export naming it.
STACKS = {
    "display": '"curated-fraunces-600-opsz44", Georgia, "Times New Roman", serif',
    "light": '"curated-fraunces-400-opsz44", Georgia, "Times New Roman", serif',
    "mast": '"curated-fraunces-600-opsz96", Georgia, "Times New Roman", serif',
    "text": '"curated-newsreader-400-opsz16", Georgia, "Times New Roman", serif',
    "italic": '"curated-newsreader-400i-opsz16", Georgia, "Times New Roman", serif',
    # The watching desk's own three cuts (faces.json `scope: watching`): the Anime page's
    # numeral, title and billing are Archivo Narrow, and its native title is Shippori
    # Mincho. They ship as woff2 files like the house cuts, so a role may name them.
    "watching-display": '"curated-archivo-narrow-600", "Arial Narrow", sans-serif',
    "watching-billing": '"curated-archivo-narrow-400", "Arial Narrow", sans-serif',
    "watching-native": '"curated-shippori-mincho-kana-400", "Hiragino Mincho ProN", serif',
}

#: A role's cut, mapped to the stack variable a mockup uses for it. An unknown cut fails the
#: export, so a new face reaches the mockups by a stated line and not by a guess.
CUT_STACK = {
    "fraunces-600-opsz96": "mast",
    "fraunces-600-opsz44": "display",
    "fraunces-400-opsz44": "light",
    "newsreader-400-opsz16": "text",
    "newsreader-400i-opsz16": "italic",
    "newsreader-600-opsz16": "text",
    "archivo-narrow-400": "watching-billing",
    "archivo-narrow-600": "watching-display",
    "shippori-mincho-kana-400": "watching-native",
}

#: The text floor the mockups' type must clear on the paper (art-direction §2, WCAG 1.4.3).
TEXT_FLOOR = 4.5

#: The mockup tokens that are TYPE: a label, a data line, a kicker prints in one of these, so
#: each must clear `TEXT_FLOOR` on the paper the mockups stand on (D225). A token not named
#: here is an ornament: a fill, a rule or a mark, and an ornament never carries a word.
TEXT_TOKENS = ("--ink", "--accent-paper", "--soft")


def quiet_share(colour) -> int:
    """The lowest share of the deep gold in the paper that still clears the type floor.

    The mockups' quiet ink is a colour a reader reads, so the share is measured from the
    sheet's own two colours, never remembered: at 62 % the gold measured 2.49:1, and the
    first share that clears 4.5:1 is what this returns (D225).
    """
    for percent in range(1, 101):
        if (
            contrast_ratio(mix(colour.paper, colour.gold["deep"], percent / 100), colour.paper)
            >= TEXT_FLOOR
        ):
            return percent
    return 100


HEADER = """/* The house style, generated from backend/app/curated/styles/magazine/tokens.json.
   Do not edit: `uv run --project python scripts/export_tokens.py` writes this file, and
   `backend/tests/test_curated_tokens.py` fails when the two disagree. */"""


def _number(value: float) -> str:
    """A measurement as CSS prints it: 18, 10.5, -1.76 — never 18.0."""
    return f"{value:g}"


def export(sheet: TokenSheet) -> str:
    """The generated file's text, from the sheet alone."""
    lines = [HEADER, ":root {"]
    colour = sheet.colour
    soft = quiet_share(colour)
    soft_ratio = round(
        contrast_ratio(mix(colour.paper, colour.gold["deep"], soft / 100), colour.paper), 2
    )
    lines += [
        "  /* the house colours */",
        f"  --paper: {colour.paper};",
        f"  --ink: {colour.ink};",
        f"  --chalk: {colour.chalk};",
        f"  --stock: {colour.stock};",
        f"  --gold-lit: {colour.gold['lit']};",
        f"  --gold-deep: {colour.gold['deep']};",
        f"  --daylight-front: {colour.daylight['front']};",
        f"  --daylight-inside: {colour.daylight['inside']};",
        f"  --daylight-accent: {colour.daylight['accent']};",
        "",
    ]
    for name in sorted(colour.option):
        for field, value in sorted(colour.option[name].items()):
            lines.append(f"  --option-{name}-{field.replace('_', '-')}: {value};")
    lines += [
        "",
        "  /* the page's two grounds, so a rule states its own tone on either */",
        "  --type: var(--ink);",
        "  --ground: var(--paper);",
        "",
        "  /* the three rule tones, as a share of the page's own type */",
    ]
    for tone, share in sheet.rule.shares().items():
        share_px = _number(share * 100)
        recipe = f"color-mix(in srgb, var(--type) {share_px}%, var(--ground))"
        lines.append(f"  --rule-{tone}: {recipe};")
    lines += [
        "",
        "  /* the spacing scale and the two floors */",
    ]
    for value in sheet.space.scale_px:
        lines.append(f"  --space-{_number(value)}: {_number(value)}px;")
    lines += [
        f"  --space-read-floor: {_number(sheet.space.read_floor_px)}px;",
        f"  --space-furniture-floor: {_number(sheet.space.furniture_floor_px)}px;",
        f"  --space-cap-height: {_number(sheet.space.cap_height_px)}px;",
        "",
        "  /* the face stacks the mockups name */",
    ]
    for name, stack in STACKS.items():
        lines.append(f"  --{name}: {stack};")
    lines += [
        "",
        "  /* every type role, per device: cut, size, leading, tracking */",
    ]
    for role in sorted(sheet.type):
        row = sheet.type[role]
        if row.cut not in CUT_STACK:
            raise SystemExit(f"role {role} names a cut no stack ships: {row.cut}")
        cell = sheet.cell(role, "a4")
        # The @font-face family the shipped cut registers as: `curated-` + the cut's id.
        lines.append(f'  --type-{role}-cut: "curated-{row.cut}";')
        lines.append(f"  --type-{role}-size: {_number(cell.size_px)}px;")
        lines.append(f"  --type-{role}-line: {_number(cell.line_px)}px;")
        if cell.tracking_px is not None:
            lines.append(f"  --type-{role}-tracking: {_number(cell.tracking_px)}px;")
        phone = sheet.cell(role, "phone")
        lines.append(f"  --type-phone-{role}-size: {_number(phone.size_px)}px;")
        lines.append(f"  --type-phone-{role}-line: {_number(phone.line_px)}px;")
        if phone.tracking_px is not None:
            lines.append(f"  --type-phone-{role}-tracking: {_number(phone.tracking_px)}px;")
    lines.append("")
    for device, grid in sorted(sheet.grid.items()):
        prefix = "--grid" if device == "a4" else f"--grid-{device}"
        lines += [
            f"  {prefix}-width: {_number(grid.width_px)}px;",
            f"  {prefix}-height: {_number(grid.height_px)}px;",
            f"  {prefix}-margin-left: {_number(grid.margin_left_px)}px;",
            f"  {prefix}-margin-right: {_number(grid.margin_right_px)}px;",
            f"  {prefix}-margin-top: {_number(grid.margin_top_px)}px;",
            f"  {prefix}-margin-bottom: {_number(grid.margin_bottom_px)}px;",
            f"  {prefix}-gutter: {_number(grid.gutter_px)}px;",
            f"  {prefix}-line: {_number(grid.line_px)}px;",
            f"  {prefix}-folio-bottom: {_number(grid.folio_bottom_px)}px;",
        ]
        for role in sorted(grid.insets):
            inset = grid.insets[role]
            top = _number(inset["top_px"])
            bottom = _number(inset["bottom_px"])
            lines.append(f"  {prefix}-inset-{role}: {top}px {bottom}px;")
        lines.append(f"  {prefix}-columns: {len(grid.columns_px)};")
        lines.append(f"  {prefix}-column: {_number(grid.columns_px[0])}px;")
    poster, motion = sheet.poster, sheet.motion
    lines += [
        "",
        "  /* the poster cover: one stylization, so every poster day reads the same (91) */",
        f"  --poster-masthead-ink: {poster.masthead.ink};",
        f"  --poster-masthead-floor: {_number(poster.masthead.contrast_floor)};",
        f"  --poster-masthead-veil: {poster.masthead.veil};",
        f"  --poster-strip-ground: {poster.strip.ground};",
        f"  --poster-strip-ink: {poster.strip.ink};",
        f"  --poster-strip-rule: {poster.strip.rule};",
        "",
        "  /* restrained motion: two beats and one curve (95); stillness is the media block */",
        f"  --motion-duration-short: {_number(motion.duration.short_ms)}ms;",
        f"  --motion-duration-medium: {_number(motion.duration.medium_ms)}ms;",
        f"  --motion-ease: {motion.easing.standard};",
    ]
    lines += [
        "",
        "  /* the mockups' own names for the same values, so a switch moves no geometry */",
        "  --accent: var(--gold-lit);",
        "  --accent-paper: var(--gold-deep);",
        "  /* ORNAMENT ONLY: a fill, a rule or a mark, never type. On the paper the lit gold",
        "     measures 1.42:1; a label prints --soft (D225). */",
        "  --accent-ornament: color-mix(in srgb, var(--gold-lit) 62%, var(--paper));",
        "  /* the quiet ink, at the lowest share of the deep gold that clears the type floor on",
        f"     the paper ({soft}%, measured: {soft_ratio}:1). A label, a data line or a kicker",
        "     prints this, and TEXT_TOKENS below is the list the test holds to the floor. */",
        f"  --soft: color-mix(in srgb, var(--gold-deep) {soft}%, var(--paper));",
        "  --rule: var(--rule-mid);",
        "  --rule-strong: var(--rule-head);",
        "  --hair: var(--rule-hair);",
        "}",
        "",
        "/* A reader who asked for stillness gets no duration at all, never a shorter one. */",
        "@media (prefers-reduced-motion: reduce) {",
        "  :root {",
        f"    --motion-duration-short: {_number(motion.reduced.duration_ms)}ms;",
        f"    --motion-duration-medium: {_number(motion.reduced.duration_ms)}ms;",
        "  }",
        "}",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    """Write the file, or compare it and fail when it is stale."""
    sheet = TokenSheet.load(SHEET)
    target = MOCKUPS / sheet.export.css_file
    text = export(sheet)
    if "--check" in argv:
        if not target.exists():
            print(f"{target}: missing — run scripts/export_tokens.py")
            return 1
        committed = target.read_text()
        if committed != text:
            for index, (before, after) in enumerate(
                zip(committed.splitlines(), text.splitlines(), strict=False), start=1
            ):
                if before != after:
                    print(f"{target}:{index}: stale\n  on disk: {before}\n  sheet:   {after}")
                    break
            else:
                print(f"{target}: stale (a line count differs)")
            return 1
        print(f"{target}: up to date")
        return 0
    target.write_text(text)
    print(f"{target}: {len(text.splitlines())} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
