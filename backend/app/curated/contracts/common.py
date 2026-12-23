"""Pieces the four contracts share: the base model, units, and reasons.

Every contract model is frozen and forbids extra fields. A field that carries a
length or a coordinate is whole pixels at 96 dpi, measured from the frame's top
left corner, and its name ends in `_px`
(`docs/archive/curated-edition-implementation-plan-2026-11.md` §2.10).
"""

from __future__ import annotations

import colorsys
import re
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

#: The contract version. One string for all four contracts at step 0; a change
#: to a model's shape raises it and touches the ADR.
SCHEMA_VERSION = "14"

type SchemaVersion = Literal[
    "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"
]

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
type BlockKind = Literal[
    "paragraph", "heading", "quote", "list", "image", "code", "divider", "table"
]

#: The block kinds whose words a reader reads as prose. One definition, owned by the
#: contracts, so the facts counter and the printed-atom counter cannot drift.
PROSE_KINDS = frozenset({"paragraph", "heading", "quote", "list", "code", "table"})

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

#: One edge of a box. A picture states the edges it hardens with a line; a plate that
#: meets its neighbour at a fold states neither the left nor the right one.
type Edge = Literal["top", "left", "right", "bottom"]

#: Where a refused numeral fill takes its ink, in the order a style row states.
#: `accent` is the show's own measured accent, printed as measured; `light` is that same
#: accent lifted only as far as the plane's floor (the capability `chord_for` already
#: gives a lead colour); `paper` is the page's own paper, the last resort. So the numeral
#: keeps the show's identity, and a cream numeral is a stated answer, never a default.
type InkSource = Literal["accent", "light", "ink", "paper"]

CODE = r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$"


class CuratedModel(BaseModel):
    """The base of every contract model: frozen, no extras, no coercion."""

    model_config = ConfigDict(extra="forbid", frozen=True)


@dataclass(frozen=True)
class Box:
    """A rectangle in the paper's pixels: the one convention every geometry caller uses.

    `x, y, w, h` — an origin and a **size**, never two corners. The convention was a comment for
    a release, and two callers in one predicate chain disagreed about it (D140): a 131x87 plate
    read as `(left, top, right, bottom)` became 131x724 and called 13 of 14 plates red. A reader
    that needs the far corner asks `right`/`bottom`; a caller that holds two corners builds the
    box with `of`, and there is no third way to say it.
    """

    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @classmethod
    def of(cls, left: int, top: int, right: int, bottom: int) -> Box:
        """The box between two corners, for the caller that holds the frame's own coordinates."""
        return cls(int(left), int(top), int(right - left), int(bottom - top))

    def __iter__(self):
        """`x, y, w, h`, in that order: the one unpacking a box has."""
        return iter((self.x, self.y, self.w, self.h))


class Reason(CuratedModel):
    """Why an item is in the edition: `{kind, code, params}`, never prose.

    `params` carries the values the style's sentence interpolates. The sentence
    itself lives in the style, so the same reason reads in any language and any
    style (`AGENTS.md`, structured reasons).
    """

    kind: Literal[
        "facts",
        "signal",
        "limit",
        "desk",
        "room",
        "layout",
        "editor",
        "critic",
        "art",
        # The style's own rows: a face role that names nothing, and the day's mood
        # (`contracts/faces.py`, `contracts/mood.py`).
        "faces",
        "mood",
        # Where a body ends: the page's discussion cut, stated once (`facts.discussion`).
        "body",
        # The one colour a page takes from its art (ADR-0113 §2, `flow/accent.py`).
        "accent",
        # What the material itself could not give: a picture this run could not serve
        # (ADR-0121 amendment 01, `facts/absence.py`).
        "material",
    ]
    code: str = Field(min_length=1, pattern=CODE)
    params: dict[str, JsonScalar] = Field(default_factory=dict)


class FitCode(CuratedModel):
    """One move the composer made to close a short page.

    Step numbers are the page kit's §7.5 table, not `flow.js`'s
    (`docs/archive/curated-edition-implementation-plan-2026-11.md` §2.10).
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
    with it (`flow/plan_assemble.py`), and the critic judges every word with it (§6c).
    """
    first, second = luminance(one), luminance(other)
    return (max(first, second) + 0.05) / (min(first, second) + 0.05)


#: The reference paper a swatch's deep tone is measured against, and the floor it clears
#: (ADR-0113 §1): the decode's house sheet and WCAG 2.1 AA for type.
TONES_PAPER = "#f6f2e9"
TONES_FLOOR = 4.5


def printable_tones(swatch: str) -> tuple[str, str]:
    """One colour's two printable tones: the vivid as printed, the deep that clears paper.

    ADR-0113 §1. The vivid keeps the swatch's hue and never prints flatter than a page can
    see; the deep walks the same hue down until it clears 4.5:1 against the house paper, so
    a drop cap, a rule or a word in the article's colour is readable wherever it lands. The
    recipe lives here because two readers need it: the decode that measures a picture
    (`core/picture_tones.py`) and the judge that proves an accent came from one.
    """
    red, green, blue = (int(swatch[at : at + 2], 16) / 255 for at in (1, 3, 5))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    vivid = _hex(*colorsys.hls_to_rgb(hue, max(lightness, 0.60), max(saturation, 0.55)))
    deep_lightness = lightness
    for _step in range(41):
        candidate = _hex(
            *colorsys.hls_to_rgb(hue, max(0.05, deep_lightness), max(saturation, 0.55))
        )
        if contrast_ratio(candidate, TONES_PAPER) >= TONES_FLOOR:
            return vivid, candidate
        deep_lightness -= 0.03
    return vivid, _hex(*colorsys.hls_to_rgb(hue, 0.05, max(saturation, 0.55)))


#: The mount's tint: 12 % of the accent into paper, 70 % of the type colour into dark stock.
#: A mat is a pale mount, not a slab (picture-shapes.html's `--tint:#e7dfc9`, DK0471): on a
#: light sheet a step toward its own accent lands within eight hex steps of that tint; on a
#: dark ground the mount steps the other way, toward the ground's own chalk. The dark share
#: is the owner's pick from the 25/40/70 % sheet (evidence/shapes7/sheet.png): 70 % chalk
#: gives `#b6b7ab` on the dark Watching ground, a pale gallery mount.
MOUNT_PAPER_SHARE = 0.12
MOUNT_STOCK_SHARE = 0.70

#: The reader's own light/dark test for a ground (`page-plan.ts:textColourOn`).
LIGHT_GROUND = 0.5


def mix(ground: str, other: str, share: float) -> str:
    """One sRGB step from `ground` toward `other`: the one colour mix the plan resolves."""
    channels = [
        round(int(ground[at : at + 2], 16) * (1 - share) + int(other[at : at + 2], 16) * share)
        for at in (1, 3, 5)
    ]
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def mount_tint(ground: str, accent: str, chalk: str) -> str:
    """The pale mount for one ground: a tint on paper, a lighter step on dark stock.

    Resolved in the palette, never in a block: the mat's furniture colour is a Look's own
    ground and type, so the same rule holds for all six Looks and both grounds. It lives
    here, with the other colour capabilities, because two readers need the one recipe: the
    plan that resolves a page's palette, and the judge that proves the mount a page prints
    is the one this recipe gives from that page's own accent (`critic/art/lineage.py`).
    """
    if luminance(ground) < LIGHT_GROUND:
        return mix(ground, chalk, MOUNT_STOCK_SHARE)
    return mix(ground, accent, MOUNT_PAPER_SHARE)


@dataclass(frozen=True)
class Chord:
    """Three tones mixed from one work's own hue, with a readable ink."""

    night: str
    accent: str
    ink: str


def _hex(red: float, green: float, blue: float) -> str:
    channels = (round(max(0, min(1, value)) * 255) for value in (red, green, blue))
    return "#" + "".join(f"{value:02x}" for value in channels)


def chord_for(colour: str, *, contrast_floor: float = 4.5, spread: float = 0.08) -> Chord:
    """Mix one stated art colour into a night, an accent and a readable ink.

    The hue is the work's own; only its lightness and saturation move. A pastel, a neon, a
    monochrome frame and a near-black frame all give a night dark enough to carry type and
    an accent that clears the stated floor. This is a capability, not a department: the
    watch form reads it from an entry's palette, and the paper's own lead colour uses it too.
    """
    red, green, blue = (int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5))
    hue, saturation, _lightness = colorsys.rgb_to_hls(red, green, blue)
    sat = max(saturation, 0.16)
    night = _hex(*colorsys.hls_to_rgb(hue, 0.11, min(1.0, sat * 0.85)))
    accent = _hex(*colorsys.hls_to_rgb(hue, 0.56, max(0.32, min(1.0, sat + spread))))
    ink = _hex(*colorsys.hls_to_rgb(hue, 0.94, min(0.14, sat * 0.2)))
    for step in range(0, 41):
        lightness = 0.56 + step / 100
        mixed = colorsys.hls_to_rgb(hue, min(0.9, lightness), max(0.32, min(1.0, sat + spread)))
        candidate = _hex(*mixed)
        if contrast_ratio(candidate, night) >= contrast_floor:
            accent = candidate
            break
    for step in range(0, 21):
        mixed = colorsys.hls_to_rgb(hue, min(0.99, 0.94 - step / 200), min(0.14, sat * 0.2))
        candidate = _hex(*mixed)
        if contrast_ratio(candidate, night) >= contrast_floor:
            ink = candidate
            break
    return Chord(night=night, accent=accent, ink=ink)
