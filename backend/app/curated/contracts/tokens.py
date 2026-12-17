"""The token sheet: the one place a house-style value lives (`tokens.json`).

A style names a role, a frame, a rule tone or a colour; the VALUE is in the sheet, once.
This module is the only loader. It does three things and nothing else:

- **read** `tokens.json` and validate it against a strict model (`TokenSheet.load`);
- **resolve** a style fragment's `"{a.dotted.path}"` references into values, with no default
  anywhere: a reference that names nothing raises `TokenError` with the fragment path and the
  reference, because a silent default is how a second copy of a value is born (`resolve`);
- **apply** the sheet to a merged style document: the type roles, each frame's geometry and
  its per-device role table, the rule tones, the spacing scale and the two floors (`apply`).

The styles call `apply` in `styles/__init__.py` after the fragments merge, so a test and the
engine load a style the same way, and every value the engine sets has one owner.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, ClassVar, Literal

from pydantic import Field, model_validator

from .common import CuratedModel
from .form_route import FormIds

#: A reference is a whole string: `{type.body.a4.size_px}`. A block's fill slot is the same
#: shape (`{item.title}`), so the FIRST segment decides: a token namespace is resolved, and
#: anything else is a slot the flow fills. A token path that names nothing still raises.
REFERENCE = re.compile(r"^\{(?P<path>[a-z0-9_]+(?:\.[a-z0-9_-]+)+)\}$")

#: The sheet's namespaces: the only dotted paths a style fragment may reference.
NAMESPACES = frozenset({"type", "grid", "rule", "space", "colour", "export", "poster", "motion"})

#: The sheet this style ships with. A caller may name another file (a test breaks one field).
DEFAULT_SHEET = Path(__file__).parent.parent / "styles" / "magazine" / "tokens.json"

#: The namespaces the sheet owns. A style fragment that states one of these names a value
#: twice, so the loader refuses it rather than letting the second copy win silently.
OWNED_KEYS = {
    "type": ("cut", "size_px", "line_px", "tracking_px", "caps"),
    "grid": (
        "width_px",
        "height_px",
        "margin_left_px",
        "margin_right_px",
        "margin_top_px",
        "margin_bottom_px",
        "columns_px",
        "gutter_px",
        "line_px",
        "folio_bottom_px",
        "insets",
        "type_scale",
    ),
}


class TokenError(ValueError):
    """A sheet or a fragment that cannot be read as one source of truth."""


class Cell(CuratedModel):
    """One device's type cell: size, leading, and tracking only when the face needs it."""

    size_px: float = Field(gt=0)
    line_px: float = Field(gt=0)
    tracking_px: float | None = None
    #: The room this role's box keeps beyond its glyphs (`size_px * lines + box_pad_px`).
    box_pad_px: float | None = None
    #: A display row's ladder and line cap, stated per device with the size.
    sizes: tuple[float, ...] | None = None
    lines: int | None = None

    @model_validator(mode="after")
    def _tracking_is_bounded(self) -> Cell:
        """Negative tracking closes the type up; wider than the type is a gap, not spacing."""
        if self.tracking_px is None:
            return self
        if abs(self.tracking_px) > self.size_px + 1e-9:
            raise TokenError(
                f"tracking {self.tracking_px} px is wider than the {self.size_px} px type"
            )
        return self


class PhoneCell(CuratedModel):
    """A role's phone setting: its own cell, or the name of a role it borrows whole.

    A phone is not a scaled A4, so a role the phone reference does not set borrows a role it
    does, by name. Exactly one form is legal, and the loader follows the borrow.
    """

    size_px: float | None = Field(default=None, gt=0)
    line_px: float | None = Field(default=None, gt=0)
    tracking_px: float | None = None
    #: The room the box keeps beyond its glyphs, stated per device with the size.
    box_pad_px: float | None = None
    #: A display row's fit ladder and its line cap, stated per device with the size.
    sizes: tuple[float, ...] | None = None
    lines: int | None = None
    borrow: str | None = Field(default=None, alias="as", min_length=1)

    @model_validator(mode="after")
    def _own_cell_or_a_borrow(self) -> PhoneCell:
        states_cell = self.size_px is not None and self.line_px is not None
        if self.borrow is not None:
            if self.size_px is not None or self.line_px is not None:
                raise TokenError("a phone cell is a borrow or a setting, never both")
            return self
        if not states_cell:
            raise TokenError("a phone cell states size_px and line_px, or `as` a role")
        size = self.size_px or 0.0
        if self.tracking_px is not None and abs(self.tracking_px) > size + 1e-9:
            raise TokenError(
                f"phone tracking {self.tracking_px} px is wider than its {self.size_px} px type"
            )
        return self


class TypeRole(CuratedModel):
    """One role per device: the cut, its A4 cell, and its phone cell or a named borrow."""

    cut: str = Field(min_length=1)
    caps: bool = False
    initial_lines: int | None = Field(default=None, ge=1)
    initial_caps_words: int | None = Field(default=None, ge=1)
    a4: Cell
    phone: PhoneCell


class Grid(CuratedModel):
    """One frame's geometry: the page, its margins, its columns, its insets and its folio."""

    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    margin_left_px: int = Field(ge=0)
    margin_right_px: int = Field(ge=0)
    margin_top_px: int = Field(ge=0)
    margin_bottom_px: int = Field(ge=0)
    columns_px: list[int] = Field(min_length=1)
    gutter_px: int = Field(ge=0)
    line_px: int = Field(gt=0)
    folio_bottom_px: int = Field(gt=0)
    insets: dict[str, dict[str, int]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _columns_fill_the_content_width(self) -> Grid:
        content = self.width_px - self.margin_left_px - self.margin_right_px
        gaps = self.gutter_px * (len(self.columns_px) - 1)
        if sum(self.columns_px) + gaps != content:
            raise TokenError(
                f"columns {self.columns_px} and {gaps} px of gutters do not fill {content}"
            )
        return self


class RuleTones(CuratedModel):
    """The three rule tones as a share of the page's own type: hair, mid, head."""

    hair: float = Field(gt=0, lt=1)
    mid: float = Field(gt=0, lt=1)
    head: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _the_hierarchy_is_a_hierarchy(self) -> RuleTones:
        if not self.hair < self.mid < self.head:
            raise TokenError("rule tones must open upward: hair < mid < head")
        return self

    def shares(self) -> dict[str, float]:
        """The tones as a plain mapping, for the style's `tokens.rule`."""
        return {"hair": self.hair, "mid": self.mid, "head": self.head}


class Space(CuratedModel):
    """The spacing scale, the two floors, and the reading measure: one owner each."""

    scale_px: list[float] = Field(min_length=1)
    read_floor_px: float = Field(gt=0)
    furniture_floor_px: float = Field(gt=0)
    cap_height_px: float = Field(gt=0)
    #: The characters per line a body column reads comfortably (the critic's
    #: `critic.measure_off` reading, stated never charged). One range per style, because a
    #: narrow news column and a wide page do not read the same.
    measure_floor_chars: int = Field(default=28, gt=0)
    measure_ceil_chars: int = Field(default=72, gt=0)

    @model_validator(mode="after")
    def _measure_opens_upward(self) -> Space:
        if self.measure_floor_chars >= self.measure_ceil_chars:
            raise TokenError("measure_floor_chars must be less than measure_ceil_chars")
        return self


class Colour(CuratedModel):
    """The house colours, the two golds, the Daylight pair and every Look's palette."""

    paper: str
    ink: str
    chalk: str
    stock: str
    #: The ground a desk's colour field falls back to when the work states no usable art
    #: (`flow/form_method.chord_of`): a house colour, so the judge traces the chord it
    #: mixes and a designer can change it in one row.
    night: str
    gold: dict[Literal["lit", "deep"], str]
    daylight: dict[Literal["front", "inside", "accent"], str]
    option: dict[str, dict[str, str]] = Field(default_factory=dict)
    look: dict[str, dict[str, str]] = Field(default_factory=dict)


class Export(CuratedModel):
    """Where the generated CSS lands, relative to the mockups directory."""

    css_file: str = Field(min_length=1)


#: A line of type must clear this much contrast to be read (`WCAG 2.1` AA for large type).
#: The poster's masthead IS large type standing on a photograph, so the floor is the guard that
#: decides whether it stays on the image or moves to the strip (owner decision 91).
LEGIBLE_RATIO = 4.5


def _linear(channel: int) -> float:
    """One 8-bit sRGB channel as a linear-light share (WCAG 2.1 relative luminance)."""
    share = channel / 255
    return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    """A `#rrggbb` colour's relative luminance: 0 is black, 1 is white."""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
        raise TokenError(f"`{colour}` is not a #rrggbb colour")
    red, green, blue = (int(colour[index : index + 2], 16) for index in (1, 3, 5))
    return 0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue)


def contrast_ratio(first: str, second: str) -> float:
    """Two colours' contrast ratio, 1:1 to 21:1: what a reader's eye can separate."""
    one, two = sorted((luminance(first), luminance(second)), reverse=True)
    return (one + 0.05) / (two + 0.05)


class PosterMasthead(CuratedModel):
    """The masthead standing ON the photograph: the role it sets, its ink, and its guard.

    `measure` names the function that supplies the top band's numbers (`picture.top_band`). The
    sheet states the floor and the fallback; the measuring belongs to that function's owner, so
    the sheet cannot hold a second copy of how a band is measured.
    """

    role: str = Field(min_length=1)
    ink: str = Field(min_length=1)
    contrast_floor: float = Field(ge=1, le=21)
    measure: str = Field(min_length=1)
    veil: str = Field(min_length=1)
    fallback: Literal["strip"]


class PosterStrip(CuratedModel):
    """The deep dark band under the photograph: its ground, its one rule, and its roles.

    The ground is the mockup's own `--stock` (#121614), deeper than the house stock: owner
    decision 91 amends decision 82 for the poster only, and `test_the_strip_prints_light_type`
    refuses a ground the strip's light type cannot be read on.
    """

    ground: str = Field(min_length=1)
    ink: str = Field(min_length=1)
    rule: str = Field(min_length=1)
    type: dict[str, str] = Field(min_length=1)

    def roles(self) -> dict[str, str]:
        """The part of the strip -> the type role it sets, as a plain mapping."""
        return dict(self.type)


class Poster(CuratedModel):
    """The poster cover's stylization as data, so every poster day reads the same."""

    masthead: PosterMasthead
    strip: PosterStrip

    @model_validator(mode="after")
    def _the_strip_is_dark_and_its_type_legible(self) -> Poster:
        """Decision 91's strip is deep and dark; its type still has to clear the poster's floor."""
        ratio = contrast_ratio(self.strip.ink, self.strip.ground)
        if ratio < self.masthead.contrast_floor:
            raise TokenError(
                f"the poster strip's {self.strip.ink} on {self.strip.ground} is {ratio:.2f}:1, "
                f"under the poster's {self.masthead.contrast_floor}:1 floor"
            )
        return self


class MotionDurations(CuratedModel):
    """Exactly two beats: a short one and a medium one. A third beat is a new decision."""

    short_ms: int = Field(gt=0)
    medium_ms: int = Field(gt=0)

    @model_validator(mode="after")
    def _the_two_beats_are_a_hierarchy(self) -> MotionDurations:
        if self.short_ms >= self.medium_ms:
            raise TokenError("the short motion beat must be shorter than the medium one")
        return self


class MotionEasing(CuratedModel):
    """One curve for the paper: the system sheet ease, quick to leave and slow to settle."""

    #: Four numbers and nothing else: a curve the browser cannot parse is a duration with no shape.
    CURVE: ClassVar[str] = r"^cubic-bezier\(-?[0-9.]+, ?-?[0-9.]+, ?-?[0-9.]+, ?-?[0-9.]+\)$"

    standard: str = Field(pattern=CURVE)


class MotionReduced(CuratedModel):
    """A reader who asked for stillness gets no duration at all, never a shorter one."""

    duration_ms: Literal[0]


class Motion(CuratedModel):
    """Restrained motion as data (owner decision 95): two beats, one curve, and stillness."""

    duration: MotionDurations
    easing: MotionEasing
    reduced: MotionReduced


class TokenSheet(CuratedModel):
    """The whole sheet: one measurement a role, one owner a value."""

    schema_version: str = Field(min_length=1)
    name: str = Field(min_length=1)
    type: dict[str, TypeRole] = Field(min_length=1)
    grid: dict[str, Grid] = Field(min_length=1)
    rule: RuleTones
    space: Space
    colour: Colour
    export: Export
    poster: Poster
    motion: Motion
    #: Form capability values, keyed by token id. Values only: a token never
    #: chooses an element or a kicker (amendment 15).
    form: FormIds = Field(default_factory=lambda: FormIds(root={}))

    @classmethod
    def load(cls, path: Path | str | None = None) -> TokenSheet:
        """Read and validate the sheet. A malformed sheet raises, naming the file."""
        source = Path(path) if path is not None else DEFAULT_SHEET
        try:
            data = json.loads(source.read_text())
        except FileNotFoundError as error:  # pragma: no cover - a broken checkout
            raise TokenError(f"no token sheet at {source}") from error
        except json.JSONDecodeError as error:
            raise TokenError(f"{source} is not JSON: {error}") from error
        return cls.model_validate(data)

    # ---- references -------------------------------------------------------------------
    def value(self, path: str) -> Any:
        """The token a dotted path names, or `TokenError` — never a default."""
        node: Any = self.model_dump(by_alias=True)
        walked: list[str] = []
        for part in path.split("."):
            walked.append(part)
            if not isinstance(node, dict) or part not in node:
                raise TokenError(f"no token `{path}`: `{'.'.join(walked)}` names nothing")
            node = node[part]
        return node

    def resolve(self, value: Any, where: str = "style") -> Any:
        """Replace every whole-string reference in a fragment with the token it names."""
        if isinstance(value, str):
            match = REFERENCE.match(value)
            if match is None or match.group("path").split(".")[0] not in NAMESPACES:
                return value
            try:
                return self.value(match.group("path"))
            except TokenError as error:
                raise TokenError(f"{where}: {error}") from error
        if isinstance(value, list):
            return [self.resolve(one, f"{where}[{index}]") for index, one in enumerate(value)]
        if isinstance(value, dict):
            return {key: self.resolve(one, f"{where}.{key}") for key, one in value.items()}
        return value

    # ---- the device columns -----------------------------------------------------------
    def cell(self, role: str, device: str, seen: tuple[str, ...] = ()) -> Cell:
        """A role's cell on a device, following a named borrow and refusing a loop."""
        if role not in self.type:
            raise TokenError(f"no type role `{role}` on the sheet")
        if role in seen:
            raise TokenError(f"phone borrows loop: {' -> '.join((*seen, role))}")
        if device == "phone":
            phone = self.type[role].phone
            if phone.borrow is not None:
                return self.cell(phone.borrow, device, (*seen, role))
            return Cell(
                size_px=phone.size_px or 0.0,
                line_px=phone.line_px or 0.0,
                tracking_px=phone.tracking_px,
                box_pad_px=phone.box_pad_px,
                sizes=phone.sizes,
                lines=phone.lines,
            )
        return self.type[role].a4

    def spec(self, role: str, device: str) -> dict[str, Any]:
        """The style's `TypeSpec` for a role on a device: cut, cell, caps, tracking."""
        row = self.type[role]
        cell = self.cell(role, device)
        spec: dict[str, Any] = {
            "cut": row.cut,
            "size_px": cell.size_px,
            "line_px": cell.line_px,
        }
        if cell.tracking_px is not None:
            spec["tracking_px"] = cell.tracking_px
        if cell.box_pad_px is not None:
            spec["box_pad_px"] = cell.box_pad_px
        if cell.sizes is not None:
            spec["sizes"] = cell.sizes
        if cell.lines is not None:
            spec["lines"] = cell.lines
        if row.caps:
            spec["caps"] = True
        if row.initial_lines is not None:
            spec["initial_lines"] = row.initial_lines
        if row.initial_caps_words is not None:
            spec["initial_caps_words"] = row.initial_caps_words
        return spec

    def roles(self, device: str) -> dict[str, dict[str, Any]]:
        """Every role's spec on one device, which is a frame's whole type table."""
        return {role: self.spec(role, device) for role in self.type}

    # ---- applying the sheet to a style ------------------------------------------------
    def colours(self) -> dict[str, str]:
        """The style's `tokens.colours`: the house palette plus the colour option's grounds."""
        colours = {
            "paper": self.colour.paper,
            "ink": self.colour.ink,
            "chalk": self.colour.chalk,
            "house-stock": self.colour.stock,
            "house-accent": self.colour.gold["lit"],
            "house-accent-paper": self.colour.gold["deep"],
            "house-night": self.colour.night,
            "paper-paper": self.colour.paper,
        }
        for name, ground in self.colour.option.items():
            for field, value in ground.items():
                colours[f"{name}-{field.replace('_', '-')}"] = value
        return colours

    def apply(self, document: dict[str, Any]) -> dict[str, Any]:
        """Put the sheet's values into a merged style document, and refuse a second copy.

        The type roles and each frame's geometry are not written in the style at all: the
        sheet states them once here, so no fragment can hold a stale copy. A fragment that
        states one of these keys raises `TokenError` naming the key — that is the check that
        makes one source real.
        """
        if "types" in document:
            raise TokenError("the style states `types`: the sheet owns every type role")
        for frame in document.get("frames", []):
            for key in OWNED_KEYS["grid"]:
                if key in frame:
                    raise TokenError(
                        f"frame {frame.get('frame_id')!r} states `{key}`: the sheet's grid owns it"
                    )
        document["types"] = self.roles("a4")
        frames: list[dict[str, Any]] = []
        for raw in document.get("frames", []):
            frame_id = str(raw["frame_id"])
            grid = self.grid.get(frame_id)
            if grid is None:
                raise TokenError(f"frame `{frame_id}` names no grid column on the sheet")
            frame: dict[str, Any] = {
                "frame_id": frame_id,
                "dpi": raw.get("dpi", 96),
                **grid.model_dump(),
            }
            if frame_id != "a4":
                frame["type_scale"] = {
                    "roles": self.roles(frame_id),
                    "text": 1.0,
                    "display": 1.0,
                }
            frames.append(frame)
        document["frames"] = frames
        document["tokens"] = {
            "colours": self.colours(),
            "spacing_px": [_whole(value) for value in self.space.scale_px],
            "floor_px": _whole(self.space.read_floor_px),
            "furniture_floor_px": self.space.furniture_floor_px,
            "cap_height_px": _whole(self.space.cap_height_px),
            "measure_floor_chars": self.space.measure_floor_chars,
            "measure_ceil_chars": self.space.measure_ceil_chars,
            "rule": self.rule.shares(),
            "form": self.form,
        }
        return document


def _whole(value: float) -> int:
    """The spacing scale is whole pixels; a half pixel of space is a rounding error."""
    return round(value)


def sheet_for(document: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    """Resolve a merged style document's references and apply the sheet."""
    sheet = TokenSheet.load(path)
    return sheet.apply(sheet.resolve(document, where="style"))
