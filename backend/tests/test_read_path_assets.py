"""Read-path-1 asset facts: curated faces never block the first paint.

Measured before this lane (read-path-scout-2026-12-17 §2.4): every curated face in
`curated-fonts.css` used `font-display: block`, so a first sheet could be invisible until
its curated face arrived. The exported CSS is the single owner of those declarations; this
pins the policy beside the generator, not a hand-edited copy.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "frontend" / "src" / "lib" / "curated" / "curated-fonts.css"
EXPORT = ROOT / "scripts" / "export_faces.py"


def test_curated_faces_swap_rather_than_block_the_first_paint() -> None:
    css = CSS.read_text()
    assert "font-display: swap;" in css
    assert "font-display: block" not in css
    assert "font-display: swap;" in EXPORT.read_text(), "the generator is the owner of the rule"
