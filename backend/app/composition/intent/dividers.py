"""What a picture is, and the evidence that one of them is a rule.

The picture walk lives in `segments` because it produces exclusion records and knows the pieces
they belong to. This module holds what the walk measures with, and nothing else: the identity of a
picture block, and the one function that decides whether *this occurrence* carries divider evidence.
It imports no segment, no page and no exclusion, so the rule can be read and tested without the
paper around it.

Divider evidence is the **source's own words** (ADR-0075 amendment 03, item 1): the block's `alt`,
its `role`, or a divider word in the asset's identity path. A shape is not evidence of intent, and
repetition is not either: a wide screenshot, or the same photograph twice, is content that prints
once. The rendered height and ratio still ride along on the record when a measurement reached the
engine, because a reader can check a number against the page.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from app.composition.intent.terms import AssetIdentity, identity_of


def picture_url(block: Mapping[str, Any]) -> str | None:
    """The url of a block that draws a picture, or None. `contract._pictures` asks the same."""
    if block.get("kind") != "image":
        return None
    url = block.get("url")
    return str(url) if url else None


def picture_identity(block: Mapping[str, Any]) -> AssetIdentity | None:
    """The identity of the picture a block draws, or None: the one question a repeat asks.

    It carries the doubt (amendment 03 item 4) as well as the string: a caller that decides to
    suppress a later occurrence has to know whether equal identities prove one picture.
    """
    url = picture_url(block)
    return identity_of(url) if url is not None else None


#: The words a source uses to say "this is a rule, not a picture": in `alt`, in `role`, or in the
#: asset's own identity path. In this corpus the publisher names its dividers
#: (`floating_linebreak_600px`), and a name is the publisher telling us what the asset is.
DIVIDER_WORDS: Final[tuple[str, ...]] = ("linebreak", "divider", "separator", "ornament", "rule")

#: The signals that decide on their own, wherever the block appears. `alt` and `role` are the
#: occurrence's own words; `name` is the asset's identity path, which is the same asset every time.
NAMED_DIVIDER_SIGNALS: Final[tuple[str, ...]] = ("alt", "role", "name")


@dataclass(frozen=True)
class DividerEvidence:
    """Which signal says this occurrence is a divider, and the numbers behind it.

    `signal` is the name of the fact that fired, never a guess: `alt` and `role` are the source's
    own words about the block, `name` is the asset's identity path. `height_px` and `ratio` are the
    measurement, recorded whenever a shape reached the engine, so the record carries the numbers
    instead of hiding them behind the wording. They are None only when nothing was measured, and a
    missing measurement is evidence in neither direction.
    """

    signal: str
    height_px: float | None = None
    ratio: float | None = None


def divider_evidence(
    block: Mapping[str, Any],
    identity: AssetIdentity,
    shape: tuple[int, int] | None,
    column_w: float = 0.0,
) -> DividerEvidence | None:
    """Positive evidence that *this* occurrence is a divider, or None. Never "no caption".

    The names are the publisher saying what the asset is. The numbers ride along either way; they
    never decide, because shape alone does not establish that an image is a divider.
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
    if any(word in identity.asset.lower() for word in DIVIDER_WORDS):
        return DividerEvidence("name", rendered_h, ratio)
    return None
