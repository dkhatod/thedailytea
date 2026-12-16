"""The style contract: the data a designer writes, and the engine obeys.

The engine's procedure is code and is shared by every style. Its numbers and its
blocks are data (plan §2.4). A style therefore declares:

- the frames it composes for, each with its columns (plan §2.7, §2.10);
- the font cuts it draws and the metrics table each cut is measured with (§2.6);
- the type roles, the tokens, and the blocks as trees of primitives;
- the sections, the rule that maps an item's mode to a section, and a section's span;
- the moves that close a short page, with the page kit's step numbers (§7.5);
- the labels and reason sentences the paper may print (page kit §4);
- the page order, the cover, the contents, the end panel, and the reader's options.

A style that names a cut with no metrics table, or a body block kind with no
block, is refused when it loads: `backend/app/curated/contracts/rules.py`.

This module is the top-level model. The contract's parts live in their own
modules — `frame`, `sections`, `picture`, `fit`, `reason_text`, `pages` and
`looks` — and are re-exported here so an existing `from ...style import` call
resolves unchanged.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import (  # noqa: F401 - Annotated re-exported for existing callers
    Annotated,
    Literal,
    Self,
)

from pydantic import Field, model_validator

from .art import ArtRules
from .beat import BeatStyle
from .bid_terms import BidTerms
from .block_language import (  # noqa: F401 - re-exported for existing callers
    Block,
    FactSlot,
    Glue,
    Primitive,
    PrimitiveType,
)
from .board import BoardRules
from .body_cut import CutRule
from .common import (  # noqa: F401 - Dpi, HexColour, JsonScalar, Px, TypePx re-exported
    BlockKind,
    CuratedModel,
    Dpi,
    HexColour,
    ItemKind,
    JsonScalar,
    Mode,
    Px,
    SchemaVersion,
    TypePx,
)
from .cover_families import CoverFamily
from .desk_records import DeskRecord, FormatSpec
from .edition_shape import EditionShape  # noqa: F401 - re-exported for existing callers
from .editorial import QUOTE_DISPLAY_SHOWN
from .effect_recipe import EffectRecipe, EffectRecipeSheet
from .eligibility import EligibilityRules
from .faces import Faces, Font, check_faces
from .fit import (  # noqa: F401 - FitStep re-exported for existing callers
    Fit,
    FitMove,
    FitStep,
)
from .form_recipe import FormRecipes
from .form_route import FormIds  # noqa: F401 - re-exported for existing callers
from .frame import (  # noqa: F401 - Inset, TypeScale, PAGE_ROLES re-exported
    PAGE_ROLES,
    Frame,
    Inset,
    Tokens,
    TypeScale,
)
from .judge_axis import AxisSpec, CheckPredicate  # noqa: F401 - re-exported for callers
from .looks import Look, TopicLook
from .main_opener import MainOpener
from .mood import Mood
from .pages import (  # noqa: F401 - Contents, EndPanel re-exported for existing callers
    Contents,
    CoverRules,
    EndPanel,
    Pages,
    StyleOption,
)
from .picture import (
    DEFAULT_PICTURE_STEP,
    UNSPECIFIED_PICTURE,
    FigureRules,
    PictureStretch,
)
from .picture_floors import PictureFloors
from .picture_scale import PictureRole, PictureTolerance
from .picture_treatment import PictureTreatmentRow
from .reason_text import ReasonText
from .release_batches import ReleaseRules
from .score import ScoreSpec
from .sections import ColumnItem, Notices, SectionDef, SectionRule
from .shots import ShotRules
from .style_rows import MaskRules as MaskRules
from .style_rows import NamedRungBlocks, check_section_rows
from .table_rules import TableRules
from .type_spec import TypeSpec


def _primitives(primitives: Sequence[Primitive]) -> Iterator[Primitive]:
    """Every primitive in a block tree, depth first, so one rule reads a whole composition."""
    for primitive in primitives:
        yield primitive
        yield from _primitives(primitive.children)


class Style(CuratedModel):
    """The top-level model of the style contract."""

    schema_version: SchemaVersion
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    frames: list[Frame] = Field(min_length=1)
    fonts: dict[str, Font] = Field(min_length=1)
    #: How a face role becomes a cut, in the house hand and in a movement's own scope
    #: (`contracts/faces.py`). A style that states no row keeps a house hand of nothing,
    #: and nothing resolves: `faces.json` is where the paper states it.
    faces: Faces = Field(default_factory=Faces)
    #: The day's tone as three bounded parameters (`contracts/mood.py`). Absent means neutral,
    #: which is exactly how the paper composes today, so a shape reads `style.mood` now.
    mood: Mood = Field(default_factory=Mood)
    #: The art judge's limits, as style rows (`contracts/art.py`): the floors, the shares and
    #: how loudly each rule speaks. Absent means the law's own numbers (ORDER.md Layer 2).
    art: ArtRules = Field(default_factory=ArtRules)
    #: The steep's negotiation parameters, as style rows (`contracts/beat.py`): the cap, the tint
    #: family, the mosaic floor and the forms the paper may draw. Absent means the law's own
    #: numbers, so a style without the rows keeps composing exactly as it does today.
    beat: BeatStyle | None = None
    types: dict[str, TypeSpec] = Field(min_length=1)
    tokens: Tokens
    blocks: dict[str, Block] = Field(min_length=1)
    body_blocks: dict[BlockKind, str] = Field(
        min_length=1, description="The block that prints each kind of body block."
    )
    sections: dict[str, SectionDef] = Field(min_length=1)
    section_rules: list[SectionRule] = Field(min_length=1)
    column_items: list[ColumnItem] = Field(min_length=1)
    notices: Notices
    picture_stretch: list[PictureStretch] = Field(min_length=1)
    #: The sharpness floors per kind and the size ladder (§5). Optional: a style without the rows
    #: keeps loading, and a consumer that finds no row refuses nothing.
    picture_floors: PictureFloors | None = None
    #: The table rows (`contracts/table_rules`): how a table block is ruled,
    #: aligned and, when too wide, stacked. Absent means the law's defaults.
    table_rules: TableRules = Field(default_factory=TableRules)
    fit: Fit
    #: The style's reading speed and its one cut rule. The ledger costs what these
    #: print; the fit search cannot change either number.
    words_per_minute: int = Field(default=238, ge=1)
    #: How many of one story's own quote blocks print as display quotes (owner ruling, 14 December
    #: 2026). The rest print in the reading measure: still the author's words, no rule, no air
    #: beyond a paragraph's. The number is the contract's (`QUOTE_DISPLAY_SHOWN`) and this row is a
    #: paper's own answer to it.
    quotes_displayed: int = Field(
        default=QUOTE_DISPLAY_SHOWN,
        ge=0,
        description=(
            "How many of one story's own quote blocks print as display quotes; the rest print "
            "in the reading measure, still in the author's words (owner ruling, 14 Dec 2026)."
        ),
    )
    body_cut: CutRule = Field(description="The one style key that prices a cut.")
    #: Ordered opener rows. The first row whose predicates hold opens a main.
    main_openers: tuple[MainOpener, ...] = Field(default_factory=tuple)
    labels: dict[str, str] = Field(
        default_factory=dict,
        description="The words the paper may print (page kit §4), `{n}` for a value.",
    )
    #: The front's cast and picture permissions. A style states this row: the desks allowed
    #: on the front are style data, so no code default can answer for another style.
    cover: CoverRules
    reason_text: dict[str, ReasonText] = Field(default_factory=dict)
    pages: Pages
    options: list[StyleOption] = Field(default_factory=list)
    looks: list[Look] = Field(
        default_factory=list,
        description=(
            "The named Looks the reader may choose. A style without looks keeps its tokens' "
            "palette, so the field is additive and the contract's version stays at 1."
        ),
    )
    #: One tolerance table for flow and critic (amendment 17).
    picture_tolerances: dict[PictureRole, PictureTolerance] = Field(
        default_factory=lambda: {
            "detail": PictureTolerance(max_factor=1.0),
            "ground": PictureTolerance(max_factor=1.6, treatments=("plane_art",)),
        }
    )
    #: The pixels a page asks of a picture's file per printed pixel ("twice the CSS pixel", design
    #: §13's density target). A host with no size that large prints its largest and states the
    #: shortfall (`rendition.below_density`); it is never upscaled silently. Additive and optional,
    #: so the contract's version stays at 1 (ADR-0094 amendment 01) and a style that states none
    #: still composes.
    picture_density: float = Field(default=2.0, ge=1.0, le=4.0)
    #: What today's small subject mask holds at print (ADR-0122 item 9): a legacy row, because a
    #: matte offer states its own hold and wins. Additive and optional.
    mask: MaskRules = Field(default_factory=MaskRules)
    #: The shot rows (ADR-0116): the host's preference order, the camera operator's framing
    #: numbers and the keep share. One object, so a designer tunes the shots in one place.
    shot_rules: ShotRules = Field(default_factory=ShotRules)
    #: How a picture is shown, chosen by a fact (ADR-0113 §3, `contracts/picture_treatment`).
    #: Empty means every picture prints plainly: the field is additive, so the contract's
    #: version stays at 1.
    picture_treatments: tuple[PictureTreatmentRow, ...] = Field(default_factory=tuple)
    #: How a figure (a picture whose measured matte cuts one subject) may lift a page: the band
    #: bonus a form that prints a picture earns when the pool holds one, and the hold a figure
    #: needs before it counts. One object, so a designer tunes both numbers in one place, and a
    #: style that states none spends no bonus: every page prints exactly as it did.
    figure: FigureRules = Field(default_factory=lambda: FigureRules())
    #: The style's routes, in rule order. Separate from `pages.end.forms`, which
    #: names the end panel's band/stack/back shapes.
    form_routes: NamedRungBlocks = Field(default_factory=tuple)
    #: Named page recipes. A route's `drawer` selects one; the composer reads no id.
    form_recipes: FormRecipes = Field(default_factory=dict)
    #: The board's numbers: its columns, widths, spans and balance (ADR-0134 §1.5). A designer
    #: tunes a board by this row, and a board with three columns is this row, not a module.
    board: BoardRules = Field(default_factory=BoardRules)
    #: Named board rows a block may ask for by name (`{"type": "board", "preset": "wall"}`), so one
    #: paper prints a shelf to the trim and a contact sheet in the measure from the same children.
    #: `board` is the row a block that names none gets: the house rhythm.
    board_presets: dict[str, BoardRules] = Field(default_factory=dict)
    #: The effects this style ships, keyed by the id a block names (`effects.json`): each is an
    #: ordered combination of the drawing steps the engine owns (ADR-0122 item 7). A style that
    #: states none loads, and a block that names an effect then refuses with
    #: `effect.recipe_unknown`: a look never silently disappears.
    effect_recipes: dict[str, EffectRecipe] = Field(default_factory=dict)
    #: What an event is worth in a page shape's cells: `premiere`, `finale` and `drop`,
    #: priced by the style (§13, "Watching is the paper's cinema"). One row per event; the
    #: facts say which event a band is, the style says what it costs.
    weights: dict[str, float] = Field(default_factory=dict)
    #: The axes the judge may try, in order. New departments add rows here, not branches.
    judge_axes: tuple[AxisSpec, ...] = ()
    #: The edition's flatplan numbers and designed turns. Absent means no Score record.
    score: ScoreSpec | None = None
    release_batches: ReleaseRules
    #: Source-specific lead and hero refusals, stated as style data.
    eligibility: EligibilityRules = Field(default_factory=EligibilityRules)
    #: What an item is worth: one row per measured capability and its price.
    bid_terms: BidTerms = Field(default_factory=BidTerms)
    #: The rooms a followed topic prints in (ADR-0134 §1.6): a word maps to a Look, by data.
    topic_looks: tuple[TopicLook, ...] = Field(default_factory=tuple)
    #: The paper's sections and the forms they print, both style data (ADR-0100, design §13).
    desks: tuple[DeskRecord, ...] = Field(default_factory=tuple)
    formats: dict[str, FormatSpec] = Field(default_factory=dict)
    #: Cover layout rows and the Look-owned groups that narrow the chooser.
    cover_families: tuple[CoverFamily, ...] = Field(default_factory=tuple, alias="families")
    look_families: dict[str, tuple[str, ...]] = Field(default_factory=dict)

    def board_row(self, name: str | None, *, look: str | None = None) -> BoardRules:
        """The rules a page prints its board by: the block's preset, the Look's, or the house row.

        Three statements in order of specificity, and each is data: a block that names a preset is
        answering for its own page, the Look answers for every board the reader's theme prints,
        and the house row answers when neither speaks. A name the style never stated is refused by
        the loader, never answered with a default: a look that asks for a rhythm and silently prints
        another is the drift a named row exists to stop.
        """
        for stated in (name, look):
            if stated is not None:
                return self.board_presets.get(stated, self.board)
        return self.board

    @model_validator(mode="after")
    def _board_presets_exist(self) -> Self:
        """A block that names a board preset must find it: the style is the whole address book."""
        known = set(self.board_presets)
        for row in self.topic_looks:
            if row.look not in {one.look_id for one in self.looks}:
                raise ValueError(
                    f"styles/magazine/looks.json: `topic_looks` gives {row.topic!r} a Look "
                    f"`{row.look}` the file does not state; Fix: name a Look id, or add that row."
                )
        for look in self.looks:
            if look.board_preset not in (None, *known):
                raise ValueError(
                    f"looks.json: `{look.look_id}` names a board preset "
                    f"`{look.board_preset}` that forms.json `board_presets` does not state; "
                    f"allowed: {', '.join(sorted(known)) or 'none'}"
                )
        for name, block in self.blocks.items():
            for primitive in _primitives(block.primitives):
                if primitive.type == "board" and primitive.preset not in (None, *known):
                    raise ValueError(
                        f"blocks.json: `{name}` names a board preset `{primitive.preset}` that "
                        f"forms.json `board_presets` does not state; allowed: "
                        f"{', '.join(sorted(known)) or 'none'}"
                    )
        return self

    @model_validator(mode="after")
    def _section_rows_hold(self) -> Self:
        """Every section, format, cover and claim row refuses with a named fix."""
        check_section_rows(
            desks=self.desks,
            formats=self.formats,
            routes=[route.route_id for route in self.form_routes],
            cover_families=self.cover_families,
            look_families=self.look_families,
            looks=[(look.look_id, look.lead) for look in self.looks],
            blocks=self.blocks,
            labels=self.labels,
        )
        return self

    @property
    def desk_records(self) -> tuple[DeskRecord, ...]:
        """The section records, under the reader's word for them."""
        return self.desks

    def desk_row(self, desk_id: str) -> DeskRecord | None:
        """The row a desk id states, or None for a plan composed without one."""
        return next((row for row in self.desks if row.id == desk_id), None)

    def look_for_topic(self, topic: str) -> tuple[Look | None, str]:
        """The Look a followed topic prints in, and the row that chose it (`""` for the house).

        A topic with no row takes the house Look, and the caller states that: a page that claimed a
        room it does not have would be a page telling the reader they walked into a room they did
        not, which is the one thing the immersive page cannot afford.
        """
        word = " ".join(topic.split()).casefold()
        row = next((one for one in self.topic_looks if one.topic == word), None)
        if row is None:
            return self.looks[0] if self.looks else None, ""
        return self.look(row.look), row.look

    def look_for_desk(self, desk_id: str) -> Look | None:
        """The Look a desk's row names, else the style's first: one reader for every page."""
        record = self.desk_row(desk_id)
        named = self.look(record.look) if record is not None and record.look else None
        return named or (self.looks[0] if self.looks else None)

    def desk_ids(self) -> tuple[str, ...]:
        """The ids this paper can place items on, in print order."""
        order = {row.id: row.position for row in self.desks}
        return tuple(sorted(order, key=lambda one: (order[one], one)))

    @model_validator(mode="after")
    def _every_effect_is_a_recipe(self) -> Self:
        """One rule: an effect a block names is a recipe this style ships, or the style refuses."""
        EffectRecipeSheet(effect_recipes=dict(self.effect_recipes)).check_blocks(dict(self.blocks))
        return self

    @model_validator(mode="after")
    def _faces_hold(self) -> Self:
        """A role names a stated face, and a movement never remaps the house hand."""
        check_faces(self.fonts, self.faces)
        return self

    def look(self, look_id: str) -> Look | None:
        """The Look with this id, or None when the style names none."""
        key = look_id.strip().lower()
        return next((one for one in self.looks if one.look_id == key), None)

    def chosen_look(self) -> Look | None:
        """The Look the reader's `look` option selects, defaulting to the first Look."""
        option = next((one for one in self.options if one.option_id == "look"), None)
        if option is not None:
            chosen = self.look(str(option.default))
            if chosen is not None:
                return chosen
        return self.looks[0] if self.looks else None

    def picture_step(self) -> float:
        """How far one edition scale step moves a picture (§7.5 step 3, flow.js's 0.25)."""
        for move in self.fit.moves:
            if move.step == 3:
                value = move.params.get("picture_step")
                return float(value) if value is not None else DEFAULT_PICTURE_STEP
        return DEFAULT_PICTURE_STEP

    def aspect_for(self, kind: str | None, stated: str | None) -> str:
        """A picture's shape: what its facts state, else its kind's row, else square (§5a).

        A real day's body pictures often state no size at all (28 of 120 in the corpus), so
        the style names the shape an unstated picture of a kind gets — and the row for an
        unstated *kind* is the last word before the engine's own square.
        """
        if stated:
            return stated
        stretch = self.stretch_for(kind) if kind else None
        if stretch is not None and stretch.aspect:
            return stretch.aspect
        fallback = self.stretch_for(UNSPECIFIED_PICTURE)
        return fallback.aspect if fallback is not None and fallback.aspect else "1:1"

    def stretch_for(self, picture_kind: str) -> PictureStretch | None:
        """The §5a row for a picture of this kind, or None when the style describes none."""
        return next((one for one in self.picture_stretch if one.picture_kind == picture_kind), None)

    def head_block_for(self, section: SectionDef, item_kind: ItemKind) -> Block | None:
        """The block that prints an item of `item_kind` as this section's head."""
        name = section.head_blocks.get(item_kind, section.head_block)
        return self.blocks.get(name) if name else None

    def section_for(
        self,
        item_kind: ItemKind,
        mode: Mode,
        minutes: int | None = None,
        cut_kind: Literal["full", "at_break"] | None = None,
    ) -> SectionDef:
        """The section that prints this item. The first rule that matches wins."""
        for rule in self.section_rules:
            if rule.item_kind != item_kind or rule.mode != mode:
                continue
            if cut_kind is not None and rule.cut_kind not in (None, cut_kind):
                continue
            if rule.max_minutes is not None and (minutes is None or minutes > rule.max_minutes):
                continue
            return self.sections[rule.section_id]
        if mode == "preview" and "mixed" in self.sections:
            # A v4 edition may still state `preview`; no v5 compose emits one. The
            # historical record keeps its mixed section without a preview cut rule.
            return self.sections["mixed"]
        raise KeyError(f"no section for a {mode} {item_kind}")
