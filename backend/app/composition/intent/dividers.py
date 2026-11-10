"""What a picture is, and the evidence that one of them is a rule.

The divider walk lives in `segments` because it produces exclusion records and knows the pieces
they belong to. This module holds what the walk measures with, and nothing else: the identity of a
picture block, the calibrated window, and the one function that decides whether *this occurrence*
carries divider evidence. It imports no segment, no page and no exclusion, so the rule can be read
and tested without the paper around it.

The calibration is the corpus's, not a preference (`docs/studies/slice-state.md` §4.1): every
publisher divider here renders 172.1px tall at 657.6 wide (3.82:1), and the nearest picture that
must keep printing (`image-heavy` block 28) renders 219.2px (3.0:1). The window sits between them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.terms import asset_identity


def picture_url(block: Mapping[str, Any]) -> str | None:
    """The url of a block that draws a picture, or None. `contract._pictures` asks the same."""
    if block.get("kind") != "image":
        return None
    url = block.get("url")
    return str(url) if url else None


def picture_identity(block: Mapping[str, Any]) -> str | None:
    """The identity of the picture a block draws, or None: the one question a repeat asks."""
    url = picture_url(block)
    return asset_identity(url) if url is not None else None


#: A divider is short and wide **as the reader meets it**, not in source pixels. Calibrated on this
#: corpus: every publisher divider here renders 172.1px tall at 657.6 wide (3.82:1), and the nearest
#: picture that must keep printing (`image-heavy` block 28) renders 219.2px (3.0:1). 180px / 3.5:1
#: sits between them, and a photograph at 1.5:1 is nowhere near it. The shape is the weaker of the
#: two signals: it says a block *looks* like a rule, and four wide screenshots in this corpus look
#: like one without being one, so a shape needs a repeat (Q25).
DIVIDER_MAX_RENDERED_H: Final[float] = 180.0
DIVIDER_MIN_RATIO: Final[float] = 3.5

#: The words a source uses to say "this is a rule, not a picture": in `alt`, in `role`, or in the
#: asset's own identity path. In this corpus the publisher names its dividers
#: (`floating_linebreak_600px`), and a name is the publisher telling us what the asset is.
DIVIDER_WORDS: Final[tuple[str, ...]] = ("linebreak", "divider", "separator", "ornament", "rule")

#: The signals that decide on their own, wherever the block appears. `alt` and `role` are the
#: occurrence's own words; `name` is the asset's identity path, which is the same asset every time.
NAMED_DIVIDER_SIGNALS: Final[tuple[str, ...]] = ("alt", "role", "name")

#: The signal that needs a repeat: the block measures like a rule and this identity already printed.
SHAPE_SIGNAL: Final[str] = "shape"

#: The record for a shape that fired on a repeat. The block passed the same window as a divider
#: shape, and the identity it repeats already printed in this item.
SHAPE_REPEAT_SIGNAL: Final[str] = "shape-repeat"


@dataclass(frozen=True)
class DividerEvidence:
    """Which signal says this occurrence is a divider, and the numbers behind it.

    `signal` is the name of the fact that fired, never a guess: `alt` and `role` are the source's
    own words about the block, `name` is the asset's identity path, `shape` is the picture as the
    reader meets it. `height_px` and `ratio` are the measurement, recorded whenever a shape
    reached the engine — whichever signal fired, so the record carries the numbers instead of
    hiding them behind the wording. They are None only when nothing was measured, and a missing
    measurement is evidence in neither direction.
    """

    signal: str
    height_px: float | None = None
    ratio: float | None = None


def divider_evidence(
    block: Mapping[str, Any],
    identity: str,
    shape: tuple[int, int] | None,
    column_w: float = 0.0,
) -> DividerEvidence | None:
    """Positive evidence that *this* occurrence is a divider, or None. Never "no caption".

    The names are checked first: they are the publisher saying what the asset is, which outranks a
    measurement of its proportions. The numbers ride along either way.
    """
    ratio: float | None = None
    rendered_h: float | None = None
    if shape is not None:
        width, height = shape
        if width > 0 and height > 0:
            ratio = width / height
            # Rendered, not source: the surface draws a picture at the full column width, so a
            # 600px-wide asset is upscaled to 657.6 and costs the page `column_w * h / w`.
            rendered_h = column_w * height / width if column_w else float(height)
    for signal in ("alt", "role"):
        words = str(block.get(signal) or "").lower()
        if any(word in words for word in DIVIDER_WORDS):
            return DividerEvidence(signal, rendered_h, ratio)
    if any(word in identity.lower() for word in DIVIDER_WORDS):
        return DividerEvidence("name", rendered_h, ratio)
    if ratio is None or rendered_h is None:
        return None
    if ratio >= DIVIDER_MIN_RATIO and rendered_h <= DIVIDER_MAX_RENDERED_H:
        return DividerEvidence(SHAPE_SIGNAL, rendered_h, ratio)
    return None
