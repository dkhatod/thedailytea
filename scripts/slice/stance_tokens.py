#!/usr/bin/env python3
"""The stance as CSS custom properties: one reader, one token block.

    PYTHONPATH=backend uv run python scripts/slice/stance_tokens.py            # to stdout
    PYTHONPATH=backend uv run python scripts/slice/stance_tokens.py --write    # to the sheet

The surface (`scripts/slice/surface/`) draws a plan. Until this module existed it also decided
the type: `slice.css` set `clamp(1.6rem, 4.2vw, 2.5rem)` and the stance file was a document
nothing read. A size written in two places drifts, so the sizes, the leading, the colours and
the measure are read here from their one home — `backend/app/composition/stance/data/<stance>.toml`
and `app/composition/stance/typography.py` (the ten-step scale, the 2.5px baseline grid,
`TARGET_LEADING`, the legibility floor) — and emitted as custom properties.

**A stylesheet, not a JSON sidecar.** The browser applies a custom property through the cascade,
so switching a stance is one attribute on `<html>`: no fetch, no ordering against the plan, no
JavaScript bridge between a number and the rule that uses it. A reader of the page can see every
token in one file, and a test can compare that file to the TOML token by token.

**What is not emitted:** the stance's `columns_body`, `pages`, `devices` and `air`. They decide
what a page is, not how a size sets, and a token nothing reads is a second draft of a decision.
`--dt-measure-px` is the one measure fact the surface can honour without moving a page box: the
widest column the stance's character range allows at the stance's body size. The page geometry
(`app/composition/intent/geometry.py`) still owns the page, the margins and the column.

A missing step is refused by name (`typography.ScaleError`, code `missing_step`), never filled
with a default: a hole in the block is a hole a browser would fill silently. The sheet names its
own roster in `--dt-token-names`, and the surface refuses to draw when a name in it is empty.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.stance.stance_file import STANCE_DIR, load_stance  # noqa: E402
from app.composition.stance.stances import Stance  # noqa: E402
from app.composition.stance.typography import (  # noqa: E402
    STEP_NAMES,
    Scale,
    ScaleError,
    Step,
    derive_leading,
)

SHEET: Final = ROOT / "scripts" / "slice" / "surface" / "stance.css"

# A CSS inch is 96px whatever the screen says, and the floor is declared in inches.
INCH_PX: Final = 96.0

# ADR-0071 §5: a pull quote is set at 1.6x body. The leading it asks for is the `second` step's
# target, snapped to the same grid as everything else.
PULL_RATIO: Final = 1.6
PULL_STEP: Final = "second"

# Characters per em, as `geometry.py` already estimates a column's line when it measures the
# plan. The same approximation on both sides is what keeps the drawn column near the planned one.
CHARS_PER_EM: Final = 0.5

HEADER: Final = """\
/* GENERATED — do not edit. A stance, as CSS custom properties.
 *
 * Written by scripts/slice/stance_tokens.py from
 * backend/app/composition/stance/data/<stance>.toml, and from
 * app/composition/stance/typography.py (the ten-step scale, the 2.5px baseline grid,
 * TARGET_LEADING, the legibility floor). A number typed into this file is that number's second
 * home, and a test compares every token here to the TOML
 * (scripts/slice/tests/test_stance_tokens.py).
 *
 * The surface picks a block with <html data-stance="...">; `?stance=field-notes` on the surface
 * URL re-rolls it. Nothing reads a token by name except `--dt-token-names`, which is the roster
 * the surface checks before it draws.
 *
 * Rebuild: PYTHONPATH=backend uv run python scripts/slice/stance_tokens.py --write
 */
"""


def _num(value: float) -> str:
    """A number as CSS writes it: `15`, `22.5`, `230.4`. No trailing zeros, no exponent."""
    return f"{round(value, 3):g}"


def _px(value: float) -> str:
    return f"{_num(value)}px"


def _step(scale: Scale, name: str) -> Step:
    """The step, or the refusal that says which name is missing from the scale."""
    step = scale.get(name)
    if step is None:
        raise ScaleError(code="missing_step", params={"step": name, "where": "stance_tokens"})
    return step


def tokens(stance: Stance) -> tuple[tuple[str, str], ...]:
    """Every custom property the surface reads, in emission order.

    Ordered, not a dict: the sheet is a document a person reads, and a diff should show one
    token changing, not the whole block reshuffling.
    """
    scale = stance.scale
    body = _step(scale, "body")
    measure = stance.measure
    pull_px = round(body.px * PULL_RATIO, 3)
    pull_leading = derive_leading(pull_px, PULL_STEP, baseline_px=scale.baseline_px)

    rows: list[tuple[str, str]] = [
        ("--dt-ink", stance.ink),
        ("--dt-paper", stance.paper),
        ("--dt-accent", stance.accent),
        ("--dt-baseline", _px(scale.baseline_px)),
    ]
    for name in STEP_NAMES:
        step = _step(scale, name)
        rows.append((f"--dt-{name}-px", _px(step.px)))
        rows.append((f"--dt-{name}-line", _px(step.line_px)))
    rows.extend(
        [
            # The widest column the stance's character range allows at its body size. The page
            # takes the narrower of this and the column the plan drew.
            ("--dt-measure-px", _px(measure.characters[1] * CHARS_PER_EM * body.px)),
            # The voice's own alignment, which wins over the floor: Field Notes' sheet sets its
            # body left (directions-scale.html line 87) and is ragged at every width.
            ("--dt-justify", "above-floor" if stance.justify else "never"),
            ("--dt-justify-floor", _px(measure.justify_floor_in * INCH_PX)),
            # The head's face. A face is not a size, so it is not a step: one token, two values.
            ("--dt-title-style", "italic" if stance.title_italic else "normal"),
            # The body's leading as a ratio, for the lines that scale with their element
            # instead of sitting on the grid: an inherited *pixel* line box would hand the
            # 10.5px folio the body's 22.5px and grow every page by seven.
            ("--dt-body-leading", _num(body.leading)),
            ("--dt-pull-px", _px(pull_px)),
            ("--dt-pull-line", _px(pull_px * pull_leading)),
        ]
    )
    rows.append(("--dt-token-names", " ".join(name for name, _ in rows)))
    return tuple(rows)


def render_css(stances: Sequence[Stance]) -> str:
    """The whole sheet: one block per stance, plus the roster each block promises."""
    blocks = []
    for stance in stances:
        lines = [f':root[data-stance="{stance.name}"] {{']
        lines.extend(f"  {name}: {value};" for name, value in tokens(stance))
        lines.append("}")
        blocks.append("\n".join(lines))
    return HEADER + "\n" + "\n\n".join(blocks) + "\n"


def main(argv: list[str]) -> int:
    """Print the sheet, or write it to `surface/stance.css`. One mode, one argument."""
    stances = [load_stance(path) for path in sorted(STANCE_DIR.glob("*.toml"))]
    text = render_css(stances)
    if "--write" in argv:
        SHEET.write_text(text, encoding="utf-8")
        print(
            f"wrote {SHEET.relative_to(ROOT)} · {len(stances)} stances: "
            + ", ".join(stance.name for stance in stances)
        )
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
