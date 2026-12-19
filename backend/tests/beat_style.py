"""One typed way for a test to turn a style's beat parameters: data only, the paper changes."""

from __future__ import annotations

from app.curated.contracts.style import Style


def with_beat(style: Style, **row: object) -> Style:
    """`style` with the named beat rows replaced; the style must carry a beat table."""
    assert style.beat is not None
    return style.model_copy(update={"beat": style.beat.model_copy(update=row)})
