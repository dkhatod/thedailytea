"""Fonts and a thin compatibility wrapper for the comparison page.

The page itself lives in `showcase.py`. This module only copies the faces the
measurer has metrics for, because a substituted face changes every line count.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from ..model import Scenario
from .plan import EditionPlan

FONT_DIR = Path(__file__).resolve().parents[3] / "frontend/static/fonts/subset/source-serif-4"
FONT_FACES = {
    "400-normal.woff2": "400-normal-core.woff2",
    "700-normal.woff2": "700-normal-core.woff2",
    "400-italic.woff2": "400-italic-core.woff2",
}


def write_fonts(out: Path) -> None:
    """Copy the face the measurer has metrics for, so line breaks can match.

    Without it the browser substitutes a serif with different widths and the
    drawn page differs from the planned rows by more than a line.
    """
    target = out / "fonts"
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, source in FONT_FACES.items():
        origin = FONT_DIR / source
        if not origin.is_file():
            raise FileNotFoundError(f"missing bundled face: {origin}")
        shutil.copyfile(origin, target / name)
    for path in target.iterdir():
        path.chmod(0o600)


def render(scenario: Scenario, target: EditionPlan, generated: list[EditionPlan]) -> str:
    """One comparison page: the target first, then each generated edition."""
    from .showcase import render as render_showcase

    return render_showcase(scenario, [target, *generated])


__all__ = ["FONT_FACES", "render", "write_fonts"]
