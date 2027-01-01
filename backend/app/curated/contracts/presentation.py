"""Schema16 closed presentation layer: quiet sheet recipes, slots and O-U policy.

Presentation rows are designer data. A style states the base recipe rows once; a pack
may add its own named recipes and sheets but never restate a base name. Slice A binds
the quiet cut-paper subset and refuses enabled Slice B/C rows with a structured reason.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator

from .canonical import json_digest
from .common import SCHEMA_VERSION, CuratedModel, Px, Tone

PRESENTATION_FILE = "presentation.json"
RECIPE_NAME = r"^[a-z][a-z0-9_]*$"
ROLE_NAME = r"^[a-z][a-z0-9_-]*$"
type SlotName = Annotated[str, Field(pattern=ROLE_NAME)]


def _check_names(mapping: dict[str, Any], where: str) -> None:
    for name in mapping:
        if not isinstance(name, str) or not __import__("re").fullmatch(RECIPE_NAME, name):
            raise ValueError(f"{where} name {name!r} must match {RECIPE_NAME}")


class SheetBox(CuratedModel):
    x_px: Px
    y_px: Px
    w_px: Annotated[int, Field(gt=0)]
    h_px: Annotated[int, Field(gt=0)]


class SheetFrame(CuratedModel):
    slots: dict[str, SheetBox] = Field(default_factory=dict)

    @field_validator("slots")
    @classmethod
    def _slots_are_named(cls, value: dict[str, SheetBox]) -> dict[str, SheetBox]:
        _check_names(value, "sheet slot")
        if not value:
            raise ValueError("a sheet frame states at least one slot box")
        return value


class SheetRecipe(CuratedModel):
    frames: dict[str, SheetFrame] = Field(default_factory=dict)
    z_order: tuple[str, ...] = ()
    fragments: int = Field(default=1, ge=1, le=4)

    @field_validator("frames")
    @classmethod
    def _frames_are_named(cls, value: dict[str, SheetFrame]) -> dict[str, SheetFrame]:
        _check_names(value, "sheet frame")
        return value

    @field_validator("z_order")
    @classmethod
    def _z_order_names_each_slot_once(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("a sheet z_order names each slot once")
        return value


class SurfaceRecipe(CuratedModel):
    grain_pitch_px: float = Field(default=1.4, ge=1.0, le=1.8)
    grain_alpha: float = Field(default=0.26, ge=0.12, le=0.40)
    grain_opacity: float = Field(default=0.55, ge=0.35, le=0.95)
    fiber_pitch_px: float = Field(default=5.2, ge=4.0, le=6.5)
    fiber_alpha: float = Field(default=0.18, ge=0.08, le=0.30)
    fiber_opacity: float = Field(default=0.45, ge=0.35, le=0.95)
    slip_tone: Tone = "stock"
    slip_opacity: float = Field(default=0.88, ge=0.30, le=1.0)
    slip_shadow_opacity: float = Field(default=0.18, ge=0.06, le=0.30)
    slip_rotation_deg: float = Field(default=-0.35, ge=-1.2, le=1.2)
    field_enabled: bool = False


class PlateRecipe(CuratedModel):
    clip_points: int = Field(default=48, ge=32, le=96)
    rotation_deg: float = Field(default=-0.7, ge=-1.2, le=1.2)
    seed_swing_deg: float = Field(default=0.25, ge=0.0, le=0.4)
    backing_count: int = Field(default=2, ge=2, le=3)
    backing_tones: tuple[Tone, ...] = ("paper", "stock")
    backing_opacity: float = Field(default=0.82, ge=0.40, le=0.98)
    backing_rotation_deg: float = Field(default=1.1, ge=0.3, le=2.5)
    shadow_opacity: float = Field(default=0.18, ge=0.06, le=0.30)
    shadow_rotation_deg: float = Field(default=-1.4, ge=-2.5, le=2.5)
    fragments: int = Field(default=1, ge=1, le=3)
    field_enabled: bool = False
    duotone_enabled: bool = False

    @field_validator("rotation_deg")
    @classmethod
    def _quiet_plate_rotates(cls, value: float) -> float:
        if abs(value) < 0.05:
            raise ValueError("a quiet plate recipe states a rotation of at least 0.05 degrees")
        return value

    @model_validator(mode="after")
    def _backings_are_stated(self) -> PlateRecipe:
        if len(self.backing_tones) < self.backing_count:
            raise ValueError("plate.backing_tones states one tone per backing")
        return self


class TitleRecipe(CuratedModel):
    align: Literal["left"] = "left"
    overprint_enabled: bool = False


class RowsRecipe(CuratedModel):
    columns: int = Field(default=1, ge=1, le=2)
    row_gap_px: int = Field(default=2, ge=0, le=24)
    header_gap_px: int = Field(default=6, ge=0, le=40)
    tail_gap_px: int = Field(default=8, ge=0, le=40)
    num_width_px: int = Field(default=30, ge=10, le=80)
    phone_num_width_px: int = Field(default=24, ge=8, le=80)
    column_gap_px: int = Field(default=14, ge=0, le=60)
    adaptive_columns: bool = False


class PaletteRailRecipe(CuratedModel):
    swatches: int = Field(default=8, ge=1, le=8)
    chip_w_px: int = Field(default=78, ge=16, le=120)
    phone_chip_w_px: int = Field(default=36, ge=10, le=80)
    chip_h_px: int = Field(default=28, ge=12, le=60)
    phone_chip_h_px: int = Field(default=18, ge=10, le=40)
    chip_gap_px: int = Field(default=6, ge=0, le=24)
    label_gap_px: int = Field(default=4, ge=0, le=20)
    rail_side: bool = False


class FurnitureRecipe(CuratedModel):
    rule_px: int = Field(default=1, ge=1, le=4)
    colophon_columns: int = Field(default=3, ge=1, le=3)
    slip_opacity: float = Field(default=0.90, ge=0.30, le=1.0)
    slip_shadow_opacity: float = Field(default=0.14, ge=0.06, le=0.30)
    shelf_enabled: bool = False


class ShelfRecipe(CuratedModel):
    enabled: bool = False


class UndatedPolicy(CuratedModel):
    mode: Literal["refuse", "tail"] = "refuse"
    word_key: str = Field(default="section.event.undated", pattern=r"^[a-z][a-z0-9_.]*$")


class TimelineRow(CuratedModel):
    end_policy: Literal["stated", "omit"] = "stated"
    venue_policy: Literal["stated", "omit"] = "stated"
    undated: UndatedPolicy = Field(default_factory=UndatedPolicy)
    tie_policy: Literal["local_instant_source_order_id"] = "local_instant_source_order_id"
    tick_scale: Literal["time", "date"] = "time"
    list_fallback: bool = True


class PresentationRecipes(CuratedModel):
    surface: dict[str, SurfaceRecipe] = Field(default_factory=dict)
    plate: dict[str, PlateRecipe] = Field(default_factory=dict)
    title: dict[str, TitleRecipe] = Field(default_factory=dict)
    rows: dict[str, RowsRecipe] = Field(default_factory=dict)
    palette_rail: dict[str, PaletteRailRecipe] = Field(default_factory=dict)
    furniture: dict[str, FurnitureRecipe] = Field(default_factory=dict)
    timeline: dict[str, TimelineRow] = Field(default_factory=dict)
    shelf: dict[str, ShelfRecipe] = Field(default_factory=dict)

    @field_validator("*")
    @classmethod
    def _names_are_patterned(cls, value: dict[str, Any]) -> dict[str, Any]:
        _check_names(value, "presentation recipe")
        return value


class Presentation(CuratedModel):
    schema_version: str = SCHEMA_VERSION
    slots: tuple[SlotName, ...] = ()
    recipes: PresentationRecipes = Field(default_factory=PresentationRecipes)
    sheets: dict[str, SheetRecipe] = Field(default_factory=dict)

    @field_validator("schema_version")
    @classmethod
    def _schema_is_current(cls, value: str) -> str:
        if value != SCHEMA_VERSION:
            raise ValueError(f"presentation schema_version must be {SCHEMA_VERSION!r}")
        return value

    @field_validator("slots")
    @classmethod
    def _slots_are_declared_once(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("presentation slots names each slot once")
        return value

    @field_validator("sheets")
    @classmethod
    def _sheet_names(cls, value: dict[str, SheetRecipe]) -> dict[str, SheetRecipe]:
        _check_names(value, "sheet")
        return value

    @model_validator(mode="after")
    def _sheet_slots_are_declared(self) -> Presentation:
        declared = set(self.slots)
        for sheet_name, sheet in sorted(self.sheets.items()):
            for frame_name, frame in sorted(sheet.frames.items()):
                unknown = sorted(set(frame.slots) - declared)
                if unknown:
                    raise ValueError(
                        f"presentation sheet {sheet_name!r} frame {frame_name!r} names "
                        f"unknown slot(s) {', '.join(unknown)}; declared: "
                        f"{', '.join(self.slots) or 'none'}; "
                        "Fix: spell a declared slot or add the slot name to "
                        "presentation.json slots in the style or pack."
                    )
            unknown_order = sorted(set(sheet.z_order) - declared)
            if unknown_order:
                raise ValueError(
                    f"presentation sheet {sheet_name!r} z_order names unknown slot(s) "
                    f"{', '.join(unknown_order)}; declared: {', '.join(self.slots) or 'none'}; "
                    "Fix: name each z_order slot in presentation.json slots or use a declared one."
                )
        return self


class SectionPresentationRoles(CuratedModel):
    masthead: str = Field(default="sheet-masthead", pattern=ROLE_NAME)
    title: str = Field(default="sheet-title", pattern=ROLE_NAME)
    meta: str = Field(default="sheet-meta", pattern=ROLE_NAME)
    deck: str = Field(default="sheet-deck", pattern=ROLE_NAME)
    row_num: str = Field(default="sheet-row-num", pattern=ROLE_NAME)
    row_title: str = Field(default="sheet-row-title", pattern=ROLE_NAME)
    row_duration: str = Field(default="sheet-row-duration", pattern=ROLE_NAME)
    stats: str = Field(default="sheet-stats", pattern=ROLE_NAME)
    swatch: str = Field(default="sheet-swatch", pattern=ROLE_NAME)
    folio: str = Field(default="sheet-folio", pattern=ROLE_NAME)
    colophon: str = Field(default="sheet-colophon", pattern=ROLE_NAME)
    timeline_label: str = Field(default="meta", pattern=ROLE_NAME)
    timeline_time: str = Field(default="label", pattern=ROLE_NAME)
    timeline_body: str = Field(default="body", pattern=ROLE_NAME)
    timeline_venue: str = Field(default="meta", pattern=ROLE_NAME)
    timeline_credits: str = Field(default="meta", pattern=ROLE_NAME)


class SectionPresentation(CuratedModel):
    sheet: str = Field(pattern=RECIPE_NAME)
    surface: str = Field(pattern=RECIPE_NAME)
    plate: str = Field(pattern=RECIPE_NAME)
    title: str = Field(pattern=RECIPE_NAME)
    rows: str = Field(pattern=RECIPE_NAME)
    palette_rail: str = Field(pattern=RECIPE_NAME)
    furniture: str = Field(pattern=RECIPE_NAME)
    timeline: str = Field(default="house_quiet_timeline", pattern=RECIPE_NAME)
    shelf: str = Field(default="house_shelf_absent", pattern=RECIPE_NAME)
    roles: SectionPresentationRoles = Field(default_factory=SectionPresentationRoles)
    seed_slots: tuple[SlotName, ...] = ()

    @field_validator("seed_slots")
    @classmethod
    def _seed_slots_name_each_slot_once(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("seed_slots names each slot once")
        return value


def unsupported_presentation_features(
    presentation: Presentation, selected: SectionPresentation
) -> tuple[tuple[str, str], ...]:
    """Closed Slice A check: missing names and enabled Slice B/C rows refuse with a feature."""
    recipes = presentation.recipes
    found: list[tuple[str, str]] = []
    sheet = presentation.sheets.get(selected.sheet)
    if sheet is None:
        found.append(("missing_sheet", selected.sheet))
    elif sheet.fragments != 1:
        found.append(("sheet", "fragments"))
    checks = (
        ("surface", recipes.surface, selected.surface),
        ("plate", recipes.plate, selected.plate),
        ("title", recipes.title, selected.title),
        ("rows", recipes.rows, selected.rows),
        ("palette_rail", recipes.palette_rail, selected.palette_rail),
        ("furniture", recipes.furniture, selected.furniture),
        ("timeline", recipes.timeline, selected.timeline),
        ("shelf", recipes.shelf, selected.shelf),
    )
    for family, rows, name in checks:
        if name not in rows:
            found.append(("missing_recipe", f"{family}:{name}"))
    if found:
        return tuple(found)
    declared_slots = set(presentation.slots)
    unknown_seed = sorted(set(selected.seed_slots) - declared_slots)
    if unknown_seed:
        found.append(("slot", "seed_slots:" + ",".join(unknown_seed)))
    if found:
        return tuple(found)
    sheet = presentation.sheets[selected.sheet]
    surface = recipes.surface[selected.surface]
    plate = recipes.plate[selected.plate]
    title = recipes.title[selected.title]
    rows = recipes.rows[selected.rows]
    rail = recipes.palette_rail[selected.palette_rail]
    furniture = recipes.furniture[selected.furniture]
    shelf = recipes.shelf[selected.shelf]
    if surface.field_enabled:
        found.append(("surface", "field"))
    if plate.field_enabled:
        found.append(("plate", "field"))
    if plate.duotone_enabled:
        found.append(("plate", "duotone"))
    if plate.fragments != 1:
        found.append(("plate", "fragments"))
    if title.overprint_enabled:
        found.append(("title", "overprint"))
    if rows.adaptive_columns:
        found.append(("rows", "adaptive_columns"))
    if rail.rail_side:
        found.append(("palette_rail", "rail_side"))
    if furniture.shelf_enabled or shelf.enabled:
        found.append(("shelf", "enabled"))
    return tuple(found)


def merge_presentation_row(base: dict[str, Any], fragment: dict[str, Any]) -> dict[str, Any]:
    """Merge one pack presentation row: additive names only, never a restated base row."""
    if fragment.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"presentation.json schema_version must be {SCHEMA_VERSION!r}")
    for key in fragment:
        if key not in ("schema_version", "presentation"):
            raise ValueError(f"presentation.json states unknown key {key!r}")
    payload = fragment.get("presentation")
    if not isinstance(payload, dict):
        raise ValueError("presentation.json states a presentation object")
    merged = {
        "slots": list(base.get("slots", [])),
        "recipes": {family: dict(rows) for family, rows in base.get("recipes", {}).items()},
        "sheets": dict(base.get("sheets", {})),
    }
    for key in payload:
        if key not in ("slots", "recipes", "sheets"):
            raise ValueError(f"presentation.json states unknown key {key!r}")
    slots = payload.get("slots", [])
    if not isinstance(slots, list) or any(not isinstance(one, str) for one in slots):
        raise ValueError("presentation.json slots must be a list of slot names")
    for name in slots:
        if name in merged["slots"]:
            raise ValueError(f"presentation slot {name} already exists")
        merged["slots"].append(name)
    recipes = payload.get("recipes", {})
    if not isinstance(recipes, dict):
        raise ValueError("presentation.json recipes must be an object")
    for family, rows in recipes.items():
        if family not in merged["recipes"]:
            raise ValueError(f"presentation.json states unknown recipe family {family!r}")
        if not isinstance(rows, dict):
            raise ValueError(f"presentation.json recipes.{family} must be an object")
        for name, row in rows.items():
            if name in merged["recipes"][family]:
                raise ValueError(f"presentation recipe {family}.{name} already exists")
            merged["recipes"][family][name] = row
    sheets = payload.get("sheets", {})
    if not isinstance(sheets, dict):
        raise ValueError("presentation.json sheets must be an object")
    for name, sheet in sheets.items():
        if name in merged["sheets"]:
            raise ValueError(f"presentation sheet {name} already exists")
        merged["sheets"][name] = sheet
    return merged


def presentation_digest(presentation: Presentation, selection: SectionPresentation | None) -> str:
    """One normalized digest over the closed presentation rows and selected section recipes."""
    payload = {
        "presentation": presentation.model_dump(mode="json"),
        "selection": selection.model_dump(mode="json") if selection is not None else None,
    }
    return json_digest(payload)[0]


def words_digest(labels: dict[str, str]) -> str:
    """One normalized digest over the resolved reader words (base and pack)."""
    return json_digest({"labels": {key: labels[key] for key in sorted(labels)}})[0]


__all__ = [
    "PRESENTATION_FILE",
    "FurnitureRecipe",
    "PaletteRailRecipe",
    "PlateRecipe",
    "Presentation",
    "PresentationRecipes",
    "RowsRecipe",
    "SectionPresentation",
    "SectionPresentationRoles",
    "SheetBox",
    "SheetFrame",
    "SheetRecipe",
    "ShelfRecipe",
    "SlotName",
    "SurfaceRecipe",
    "TimelineRow",
    "TitleRecipe",
    "UndatedPolicy",
    "merge_presentation_row",
    "presentation_digest",
    "unsupported_presentation_features",
    "words_digest",
]
