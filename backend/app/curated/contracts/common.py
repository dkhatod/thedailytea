"""Pieces the four contracts share: the base model, units, and reasons.

Every contract model is frozen and forbids extra fields. A field that carries a
length or a coordinate is whole pixels at 96 dpi, measured from the frame's top
left corner, and its name ends in `_px`
(`docs/curated-edition-implementation-plan.md` §2.10).
"""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

#: The contract version. One string for all four contracts at step 0; a change
#: to a model's shape raises it and touches the ADR.
SCHEMA_VERSION = "8"

type SchemaVersion = Literal["1", "2", "3", "4", "5", "6", "7", "8"]

#: A length or a coordinate. Whole pixels, never negative, never a float.
type Px = Annotated[int, Field(strict=True, ge=0)]

#: A type measurement: whole or half pixels, never negative. A label is 10.5 and a byline is
#: 13.5, so the style's type scale cannot be whole pixels only (the token sheet's cells).
type TypePx = Annotated[float, Field(gt=0)]

#: A count of things in an order: a block's index, a line's index. Not a length.
type Index = Annotated[int, Field(strict=True, ge=0)]

#: A count of pixels on a page. The page frame is A4 at 96 dpi in the magazine.
type Dpi = Literal[96]

#: The kinds of thing the paper prints. `upcoming` is a notice of a later item.
type ItemKind = Literal[
    "article", "episode", "video", "album", "track", "podcast", "upcoming", "event"
]

#: The kinds of body block a source can carry (design §11, page kit §5).
type BlockKind = Literal["paragraph", "heading", "quote", "list", "image", "code", "divider"]

#: The block kinds whose words a reader reads as prose. One definition, owned by the
#: contracts, so the facts counter and the printed-atom counter cannot drift.
PROSE_KINDS = frozenset({"paragraph", "heading", "quote", "list", "code"})

#: How much of an item the edition prints.
type Mode = Literal["full", "preview", "notice"]

#: The colour something draws in, as a slot of the page plan's palette. A style chooses a
#: slot; the plan resolves it; the reader never decides a colour (§2.10).
type Tone = Literal[
    "ink", "chalk", "accent", "stock", "soft", "paper", "mat", "hair", "mid", "head"
]

#: A value a reason carries. Reasons print their values into a sentence, so a
#: nested object is never allowed.
type JsonScalar = str | int | float | bool

CODE = r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$"


class CuratedModel(BaseModel):
    """The base of every contract model: frozen, no extras, no coercion."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Reason(CuratedModel):
    """Why an item is in the edition: `{kind, code, params}`, never prose.

    `params` carries the values the style's sentence interpolates. The sentence
    itself lives in the style, so the same reason reads in any language and any
    style (`AGENTS.md`, structured reasons).
    """

    kind: Literal["facts", "signal", "limit", "desk", "room", "layout", "editor", "critic", "art"]
    code: str = Field(min_length=1, pattern=CODE)
    params: dict[str, JsonScalar] = Field(default_factory=dict)


class FitCode(CuratedModel):
    """One move the composer made to close a short page.

    Step numbers are the page kit's §7.5 table, not `flow.js`'s
    (`docs/curated-edition-implementation-plan.md` §2.10).
    """

    step: int = Field(ge=1, le=5)
    code: str = Field(min_length=1, pattern=CODE)
    params: dict[str, JsonScalar] = Field(default_factory=dict)


def _hex_colour(value: str) -> str:
    """Return `value` if it is a six-digit hex colour, or raise `ValueError`."""
    if not re.fullmatch(r"#[0-9a-f]{6}", value):
        raise ValueError(f"not a hex colour: {value!r}")
    return value


#: A colour as the reader draws it. The page plan carries resolved values, so a
#: colour is never a name that needs the style to interpret it.
type HexColour = Annotated[str, AfterValidator(_hex_colour)]


def _channel(value: int) -> float:
    """One sRGB channel as WCAG 2.1 relative luminance measures it."""
    share = value / 255
    return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    """The WCAG 2.1 relative luminance of a `#rrggbb` colour."""
    red, green, blue = (int(colour[at : at + 2], 16) for at in (1, 3, 5))
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast_ratio(one: str, other: str) -> float:
    """The WCAG 2.1 contrast ratio between two `#rrggbb` colours, from 1 to 21.

    The one place the paper measures contrast: the composer states a readable muted ink
    with it (`flow/plan.py`), and the critic judges every word with it (§6c).
    """
    first, second = luminance(one), luminance(other)
    return (max(first, second) + 0.05) / (min(first, second) + 0.05)
