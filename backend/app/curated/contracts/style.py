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
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Annotated, Literal, Self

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
from .common import (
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
from .edition_shape import EditionShape
from .effect_recipe import EffectRecipe, EffectRecipeSheet
from .eligibility import EligibilityRules
from .faces import Faces, Font, check_faces
from .form_recipe import FormRecipes
from .form_route import FormIds
from .judge_axis import AxisSpec, CheckPredicate  # noqa: F401 - re-exported for callers
from .main_opener import MainOpener
from .mood import Mood
from .picture_floors import PictureFloors
from .picture_scale import PictureRole, PictureTolerance
from .picture_treatment import PictureTreatmentRow
from .release_batches import ReleaseRules
from .score import ScoreSpec
from .shots import ShotRules
from .style_rows import MaskRules as MaskRules
from .style_rows import NamedRungBlocks, check_section_rows
from .type_spec import TypeSpec

#: The five moves of page kit §7.5, in the page kit's own numbering (§2.10).
FitStep = Annotated[int, Field(ge=1, le=5)]


#: How much of the page a page that prints no running head takes back (page kit §2, §7.6).
#: A body page is the frame's margins; the cover, the contents and a back cover are whole
#: pages and print neither a running head nor a foot.
PAGE_ROLES = ("body", "cover", "contents", "back")


class Inset(CuratedModel):
    """How far a page's content box stands from the page's top and foot, in px.

    These are the page's own edges, not the flow's: `top_px` is measured from the page's top
    edge and `bottom_px` from its foot, exactly as the mockup states `data-inset="56 74 30
    74"` (56 px from the top, 30 px from the foot). A page that prints no running head — the
    cover, the contents and a back cover — takes back the band the head would have used, so
    its box is 56 px from the top and 30 px from the foot while a body page's is 56 and 104.
    """

    top_px: Px
    bottom_px: Px


class TypeScale(CuratedModel):
    """How a frame sets the paper's type: its own role table, not a factor (§12).

    A phone is not a smaller A4. The old model was one factor per family (93 % text, 75 %
    display), and every phone drift came from that factor: a 342 px column read from further
    away is a different setting, not a scaled one. The token sheet states a cell per role per
    device; a non-A4 frame carries that table here and `spec()` answers with it. An empty
    table is A4, which sets the style's own roles, so a hand-built fixture is unchanged.
    """

    roles: dict[str, TypeSpec] = Field(
        default_factory=dict,
        description="The frame's role table: `{}` on A4, the device's cells on a phone.",
    )
    text: float = Field(default=1.0, gt=0, le=1.5)
    display: float = Field(default=1.0, gt=0, le=1.5)

    def of(self, family: str) -> float:
        """The factor a frame's table leaves at 1: a lead head's fit steps are the only user."""
        return self.display if family == "display" else self.text

    def spec(self, role: str, base: TypeSpec) -> TypeSpec:
        """This frame's cell for a role, else the style's own (which is the A4 cell)."""
        return self.roles.get(role, base)

    def scaled(self, step: float) -> TypeScale:
        """The same table with every measurement multiplied: a bounded fit step (§7.5)."""
        if not self.roles:
            return TypeScale(text=round(self.text * step, 4), display=round(self.display * step, 4))
        return TypeScale(
            roles={
                name: spec.model_copy(
                    update={
                        "size_px": round(spec.size_px * step, 2),
                        "line_px": round(spec.line_px * step, 2),
                    }
                )
                for name, spec in self.roles.items()
            },
            text=round(self.text * step, 4),
            display=round(self.display * step, 4),
        )


class Frame(CuratedModel):
    """One page shape the style composes for: A4 desktop, or the phone (plan §2.7).

    The columns are the frame's own. `flow.js` hard-codes two of 306 px; the port
    reads them here, so a five-column front is data and not a code change.
    """

    frame_id: str = Field(min_length=1)
    width_px: Px
    height_px: Px
    dpi: Dpi = 96
    margin_left_px: Px
    margin_right_px: Px
    margin_top_px: Px
    margin_bottom_px: Px
    columns_px: list[Px] = Field(min_length=1)
    gutter_px: Px
    line_px: Px
    type_scale: TypeScale = Field(
        default_factory=TypeScale,
        description=(
            "The frame's own type table (§12): a role's size, leading and tracking on this "
            "device, read from the token sheet. Empty on A4, which sets the style's roles."
        ),
    )
    folio_bottom_px: Px = Field(
        default=34,
        description=(
            "How far the folio stands from the page's foot: a grid value, not a constant, "
            "because a phone's foot is closer to the edge than a sheet's."
        ),
    )
    insets: dict[str, Inset] = Field(
        default_factory=dict,
        description=(
            "How far each page's content box stands from the page's top and foot, by page "
            "role: `body`, `cover`, `contents` and `back` (page kit §2, §7.6). A role "
            "without one is computed from the frame's margins, which is a body page."
        ),
    )

    @property
    def content_px(self) -> int:
        """The width the columns and their gutters must fill exactly."""
        return self.width_px - self.margin_left_px - self.margin_right_px

    @model_validator(mode="after")
    def _columns_fill_the_content_width(self) -> Self:
        """One rule: the columns and gutters add up to the content width."""
        gaps = self.gutter_px * (len(self.columns_px) - 1)
        if sum(self.columns_px) + gaps != self.content_px:
            raise ValueError(
                f"columns {self.columns_px} and {gaps} px of gutters do not fill "
                f"the content width {self.content_px}"
            )
        return self


class Tokens(CuratedModel):
    """Colour and space. Four spacing values and no others (page kit §7.1)."""

    colours: dict[str, HexColour] = Field(default_factory=dict)
    spacing_px: list[Px] = Field(min_length=1)
    floor_px: Px = Field(default=11, description="Nothing a reader reads is smaller.")
    furniture_floor_px: TypePx = Field(
        default=10.5,
        description=(
            "Nothing the paper uses to FIND a page is smaller: a label, a folio, a figure line "
            "is furniture, located rather than read (the 24 Nov ruling)."
        ),
    )
    rule: dict[str, float] = Field(
        default_factory=dict,
        description=(
            "The three rule tones as a share of the page's own type: hair, mid, head "
            "(`tokens.json` `rule`). Empty on a style stored before the tones were data."
        ),
    )
    cap_height_px: Px = Field(
        default=11,
        description=(
            "The body face's cap height: the size of a drawn printer's mark, which is a "
            "rule box rather than a glyph (owner ruling, 23 November)."
        ),
    )
    #: The token sheet's form map, keyed by id. Values only; a token selects nothing.
    form: FormIds = Field(default_factory=lambda: FormIds(root={}))


class SectionDef(CuratedModel):
    """A kind of section: a head that spans columns, a stream, or neither."""

    section_id: str = Field(min_length=1)
    head_block: str | None = Field(
        default=None, description="The block that prints the head, whatever the item is."
    )
    head_blocks: dict[ItemKind, str] = Field(
        default_factory=dict,
        description="Per-kind heads, for a section whose notices differ by kind (page kit §5).",
    )
    stream: bool = Field(default=False, description="Pour column items after the head.")
    card_block: str | None = Field(
        default=None,
        description=(
            "The block that opens a feature's stream in this section: a mixed stream's "
            "card or an article's column picture. The words a head already printed are "
            "not printed twice (page kit §7.2, flow.js's `card`)."
        ),
    )
    span_columns: Annotated[int, Field(ge=1)] | None = Field(
        default=None, description="`None` spans every column of the frame."
    )
    starts_page: bool = False


class SectionRule(CuratedModel):
    """The rule that maps an item and its mode to the section that prints it.

    Rules are tried in order and the first match wins, so a narrower rule is
    written first. `max_minutes` carries page kit §7.2's six-minute rule: a full
    article under six minutes joins the mixed stream instead of taking a head.
    """

    item_kind: ItemKind
    mode: Mode
    section_id: str = Field(min_length=1)
    max_minutes: Annotated[int, Field(ge=0)] | None = None
    cut_kind: Literal["full", "at_break"] | None = Field(
        default=None, description="An edited cut routes to its own section, never a preview."
    )


class ColumnItem(CuratedModel):
    """One kind of item a stream pours into a column (page kit §7.3).

    `keep_with` is how many following boxes must stay in the column, which is how
    a heading keeps its first two lines and a title block keeps its text.
    """

    item: Literal[
        "text_line",
        "heading",
        "quote",
        "picture",
        "title_block",
        "note",
        "pairing",
        "group_name",
        "rundown_row",
        "gap",
    ]
    height_px: Px | None = Field(default=None, description="Fixed height, or `None` if measured.")
    may_end_column: bool
    keep_with: Annotated[int, Field(ge=0)] = 0


class Notices(CuratedModel):
    """How notices are arranged before they are placed (page kit §7.4)."""

    run_by: Literal["picture_shape"]
    odd_run_opens_with_feature: bool
    max_per_row: Annotated[int, Field(ge=1, le=3)]
    lone_notice_becomes_feature: bool
    album_stands_alone: bool


#: How far one edition scale step moves a picture, when the style does not say (§7.5 step 3).
DEFAULT_PICTURE_STEP = 0.25


class PictureStretch(CuratedModel):
    """How far a picture may move from its ideal size (page kit §5a)."""

    picture_kind: str = Field(min_length=1)
    aspect: str | None = Field(
        default=None,
        description="The shape a picture of this kind gets when its facts state none (§5a).",
    )
    shrink: float = Field(gt=0, le=1, description="The smallest share of its ideal size.")
    grow: float = Field(ge=1, description="The largest share of its ideal size.")
    max_width_px: Px | None = None
    column_fixed: bool = Field(
        default=False, description="A picture in a column is the column's width and does not move."
    )


#: The picture kind a style uses for a picture whose facts state no kind: the last word on a
#: picture nobody sized (page kit §5a).
UNSPECIFIED_PICTURE = "unspecified"


class FitMove(CuratedModel):
    """One move that closes a short page, with the limit the style sets for it."""

    step: FitStep
    code: str = Field(min_length=1)
    limit_px: Px | None = None
    params: dict[str, JsonScalar] = Field(default_factory=dict)


class Fit(CuratedModel):
    """The fill ladder as data: its moves, its slack, and its weights.

    Penalty weights are optional: step 2 is the first step that reads them
    (§2.10), and step 0 must not invent the numbers.
    """

    moves: list[FitMove] = Field(min_length=1)
    slack_max_px: Px
    scale_steps: list[float] = Field(
        default_factory=list,
        description="The edition-wide settings tried at step 3, e.g. [0, 0.5, -0.5, 1, -1].",
    )
    penalties: dict[str, int] | None = None


class ReasonText(CuratedModel):
    """How a reason reads, and which control would change it (page kit §4)."""

    says: str = Field(min_length=1, description="The sentence, with `{param}` placeholders.")
    control: str = Field(min_length=1, description="The reader choice that would change it.")


class Contents(CuratedModel):
    """When the edition gets a contents page, and what it prints."""

    min_features: int = Field(ge=1, description="A shorter edition has no contents page.")


class CoverRules(CuratedModel):
    """The front's cast, as style data (ADR-0088 amendment 27).

    `lead_desks` names the desks whose items may occupy the cover's printed cast. The
    editor still authors `plan.lead`; a refused desk produces a structured reason, never a
    second lead. `cast_rows` caps the other lines. `cast_picture_ratio` and
    `cast_picture_min_px` say when one cast story may carry its own picture and how small it
    must be drawn beside its headline.
    """

    lead_desks: tuple[str, ...]
    """The desks whose items may stand on the front: style data only, no code default
    (`news`, `long_reads`, `watching` in code was a section list in the wrong layer)."""
    cast_rows: int = Field(default=4, ge=1, le=4)
    cast_picture: bool = True
    cast_picture_ratio: float = Field(default=0.42, gt=0.0, lt=1.0)
    cast_picture_min_px: int = Field(default=900, ge=1)
    headline_scale_min: int = Field(default=8, ge=2)
    credit_from: Literal["creator", "source_name", "outlet"] = "creator"
    cast_max_lines: int = Field(default=2, ge=1)
    cast_max_lines_phone: int = Field(default=4, ge=1)
    headline_max_lines: int = Field(default=3, ge=1)


class EndPanel(CuratedModel):
    """The forms the end panel may take, and the room each needs (page kit §7.6)."""

    forms: list[Annotated[str, Field(pattern=r"^(band|stack|back)$")]] = Field(min_length=1)
    min_band_px: Px | None = None
    min_stack_px: Px | None = None
    min_back_px: Px | None = None
    own_page_form: Annotated[str, Field(pattern=r"^(band|stack|back)$")] = "back"


class Pages(CuratedModel):
    """The page order, and the rules for the pages that are not sections."""

    order: list[str] = Field(min_length=1)
    contents: Contents
    end: EndPanel
    #: One entry per reader length (`short`, `medium`, `long`), plus the default. The composer
    #: reads the reader's `preset.time`; a style that names no shape keeps the house default.
    shapes: dict[str, EditionShape] = Field(default_factory=dict)
    default_shape: str = Field(default="usual")

    def shape(self, depth: str = "") -> EditionShape:
        """The edition shape for the reader's time, the default when it names none.

        `short` is the reader's "Morning tea" sitting, `long` the weekend one. A style that states
        one entry under `usual` serves every length until a second entry is written.
        """
        if depth and depth in self.shapes:
            return self.shapes[depth]
        if self.default_shape in self.shapes:
            return self.shapes[self.default_shape]
        return EditionShape() if not self.shapes else next(iter(self.shapes.values()))


class StyleOption(CuratedModel):
    """A choice a style offers the reader, with its values, default and one sentence."""

    option_id: str = Field(min_length=1)
    default: JsonScalar
    sentence: str = Field(min_length=1)
    values: list[JsonScalar] = Field(default_factory=list)


class Look(CuratedModel):
    """One named Look: a palette and the family of cover it opens on (settings-v5).

    A Look is data, never engine code. Its four colours are the mockup's `bg`, `ink`, `ac`
    and `pc2`: the ground, the type that reads on it, the accent, and the second picture
    colour. `lead` is the family the cover chooser stays inside (`cover`, `type`, `full`,
    `split`); `weight` is the headline weight the Look prints. The whole paper takes the
    Look, so a new Look is one row in the style JSON.
    """

    look_id: str = Field(min_length=1, description="The id the `look` option's values name.")
    group: str = Field(min_length=1, description="The gallery group: `Page` or `Magazine`.")
    name: str = Field(min_length=1, description="The Look's name, as the reader sees it.")
    sentence: str = Field(min_length=1, description="One line saying what the Look is.")
    stock: HexColour = Field(description="The ground the cover and stocked pages print on.")
    ink: HexColour = Field(description="The type that reads on the stock.")
    accent: HexColour = Field(description="The labels' and rules' colour on the stock.")
    accent_paper: HexColour | None = Field(
        default=None,
        description=(
            "The labels' and rules' colour on the inner sheet (ADR-0088 §6c): the same hue "
            "family one step deeper, because the light accent that reads on a dark stock "
            "does not read on a light sheet. Defaults to `accent`."
        ),
    )
    paper: HexColour | None = Field(
        default=None,
        description=(
            "The inner sheet a Look prints on (ADR-0088 §6d, a Look has two grounds); "
            "defaults to the style's `paper` token."
        ),
    )
    second: HexColour = Field(description="The second picture colour, for a lead's own tint.")
    lead: str = Field(
        description=(
            "The cover family the day chooses within: `cover` any, `type` type-led, "
            "`full` a full-bleed picture, `split` a title-and-contents page."
        )
    )
    weight: Annotated[int, Field(ge=100, le=900)] = Field(
        default=600, description="The headline weight the Look prints."
    )
    board_preset: str | None = Field(
        default=None,
        description=(
            "The shelf this Look's pages print (ADR-0134 §1.5.1): a name from `forms.json` "
            "`board_presets`. A reader who chooses a Look chooses the rhythm of its boards in one "
            "sentence, and a block that names its own preset still answers for its own page."
        ),
    )


class TopicLook(CuratedModel):
    """One followed topic's Look: the room that topic's page is printed in (ADR-0134 §1.6).

    A topic is an open word the source states, so the room it gets is a row and never a branch: a
    second followed topic is a second row, and a topic with no row takes the house Look (the page
    states that in its reasons rather than pretending a room it does not have).
    """

    topic: str = Field(
        min_length=1,
        pattern=r"^[a-z][a-z0-9 _-]*$",
        description=(
            "The word the source states, normalised the one way `facts.topics` normalises: "
            "lower case, single spaces. A row that could never match a stated topic is refused."
        ),
    )
    look: str = Field(min_length=1, description="The Look id this topic's pages print in.")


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
    #: The day's tone as three bounded knobs (`contracts/mood.py`). Absent means neutral,
    #: which is exactly how the paper composes today, so a shape reads `style.mood` now.
    mood: Mood = Field(default_factory=Mood)
    #: The art judge's limits, as style rows (`contracts/art.py`): the floors, the shares and
    #: how loudly each rule speaks. Absent means the law's own numbers (ORDER.md Layer 2).
    art: ArtRules = Field(default_factory=ArtRules)
    #: The steep's negotiation knobs, as style rows (`contracts/beat.py`): the cap, the tint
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
    fit: Fit
    #: The style's reading speed and its one cut rule. The ledger costs what these
    #: print; the fit search cannot change either number.
    words_per_minute: int = Field(default=238, ge=1)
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
        answering for its own page, the Look answers for every board the reader's theme prints, and
        the house row answers when neither speaks. A name the style never stated is refused by the
        loader, never answered with a default: a look that asks for a rhythm and silently prints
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


class FigureRules(CuratedModel):
    """What a measured figure is worth to a page, as two numbers a designer tunes.

    `band_bonus` is the air a band form may spend to print a figure instead of a rule and a
    head: the score is "least air", so the bonus is what makes a picture form win when the
    material can pop. `hold_px` is the matte a figure needs before it counts at all — the same
    number the style's `on_paper` row states, kept here so a band that cannot see the row's
    predicates still refuses a thumbnail.
    """

    band_bonus: float = Field(default=0.12, ge=0.0, le=1.0)
    hold_px: int = Field(default=400, ge=1)
    page_share: float = Field(
        default=0.45,
        ge=0.1,
        le=0.9,
        description=(
            "The most of its box a body picture may take. A picture that fills the page prints "
            "a head with no words under it (a reader's paper, 3 Dec 2026: page 3 printed one "
            "headline and air). The words always keep the rest."
        ),
    )
    pops_rundown: bool = Field(
        default=True,
        description=(
            "A figure prints beside its rundown row. The back list is the paper's longest dwell, "
            "so the best art there earns its space; a day with no figure prints the rows as they "
            "were, and a style that says no keeps every list plain."
        ),
    )
