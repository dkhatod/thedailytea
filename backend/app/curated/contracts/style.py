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

from collections.abc import Sequence
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .bid_terms import BidTerms
from .block_language import (  # noqa: F401 - re-exported for existing callers
    Block,
    FactSlot,
    Glue,
    Primitive,
    PrimitiveType,
)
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
from .cover_families import CoverFamily, validate_cover_families
from .desk_records import (
    DeskRecord,
    FormatSpec,
    SourceClaim,
    validate_desk_records,
    validate_format_words,
    validate_formats,
)
from .eligibility import EligibilityRules
from .form_recipe import FormRecipes
from .form_route import FormIds, ValidatedFormRoutes
from .judge_axis import AxisSpec, CheckPredicate  # noqa: F401 - re-exported for callers
from .main_opener import MainOpener
from .picture_scale import PictureRole, PictureTolerance
from .release_batches import ReleaseRules
from .score import ScoreSpec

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


class Font(CuratedModel):
    """A static cut that ships with the product, and the table that measures it."""

    file: str = Field(min_length=1)
    family: Literal["text", "display"] = Field(
        default="text",
        description="Which of the frame's two scales sets this cut: the text faces or the display.",
    )
    metrics_id: str = Field(
        min_length=1, description="The committed width table's id; empty means unmeasured."
    )


class TypeSpec(CuratedModel):
    """One type role: which cut, at which size, on which line, and how it is spaced.

    `caps` and `tracking_px` are the style's to state (plan §8.0, owner's decision of 17
    November): the cover's date labels and the folio print as tracked small caps because the
    block says so, not because the reader guesses from the role. Small caps here are capitals
    at the stated size — the face ships no small-cap variant — and `tracking_px` is the gap the
    renderer adds after each character. The schema stays minimal: another text property needs
    the owner's decision first.
    """

    cut: str = Field(min_length=1)
    size_px: TypePx
    line_px: TypePx
    caps: bool = Field(default=False, description="Set the words as capitals at `size_px`.")
    tracking_px: float | None = Field(
        default=None,
        description=(
            "The gap added after each character, in px. `None` is the face's own spacing; "
            "the composer measures every line with it, so a tracked label fits its column."
        ),
    )
    initial_lines: int | None = Field(
        default=None,
        ge=1,
        description=(
            "How many opening lines the first letter occupies. One role, one initial: the "
            "composer reserves its measured width and the reader draws `::first-letter`."
        ),
    )

    @model_validator(mode="after")
    def _tracking_is_tracking(self) -> Self:
        """Negative tracking closes the type up; wider than 5% of the type is a gap."""
        if self.tracking_px is None:
            return self
        if abs(self.tracking_px) > self.size_px + 1e-9:
            raise ValueError(
                f"tracking_px {self.tracking_px} is wider than the {self.size_px} px type"
            )
        return self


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

    lead_desks: tuple[str, ...] = ("news", "long_reads", "watching")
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


class Style(CuratedModel):
    """The top-level model of the style contract."""

    schema_version: SchemaVersion
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    frames: list[Frame] = Field(min_length=1)
    fonts: dict[str, Font] = Field(min_length=1)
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
    #: The front's cast and picture permissions. A style without this row keeps the
    #: defaults, so an earlier style document still loads.
    cover: CoverRules = Field(default_factory=CoverRules)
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
    #: The style's routes, in rule order. Separate from `pages.end.forms`, which
    #: names the end panel's band/stack/back shapes.
    form_routes: ValidatedFormRoutes = Field(default_factory=tuple)
    #: Named page recipes. A route's `drawer` selects one; the composer reads no id.
    form_recipes: FormRecipes = Field(default_factory=dict)
    #: The axes the judge may try, in order. New departments add rows here, not branches.
    judge_axes: tuple[AxisSpec, ...] = ()
    #: The edition's flatplan numbers and designed turns. Absent means no Score record.
    score: ScoreSpec | None = None
    release_batches: ReleaseRules
    #: Source-specific lead and hero refusals, stated as style data.
    eligibility: EligibilityRules = Field(default_factory=EligibilityRules)
    #: What an item is worth: one row per measured capability and its price.
    bid_terms: BidTerms = Field(default_factory=BidTerms)
    #: The paper's sections and the forms they print, both style data (ADR-0100, design §13).
    desks: tuple[DeskRecord, ...] = Field(default_factory=tuple)
    formats: dict[str, FormatSpec] = Field(default_factory=dict)
    #: A source's declared shape can claim a desk without a Python branch.
    desk_rules: tuple[SourceClaim, ...] = Field(default_factory=tuple)
    #: Cover layout rows and the Look-owned groups that narrow the chooser.
    cover_families: tuple[CoverFamily, ...] = Field(default_factory=tuple, alias="families")
    look_families: dict[str, tuple[str, ...]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _desk_records_hold(self) -> Self:
        validate_formats(self.formats)
        validate_format_words([one.detail_key for one in self.formats.values()], self.labels)
        validate_desk_records(
            self.desks,
            formats=self.formats,
            routes={route.route_id for route in self.form_routes},
        )
        ids = self.desk_ids()
        validate_cover_families(
            self.cover_families,
            groups=tuple(self.look_families.items()),
            blocks=self.blocks,
            labels=self.labels,
        )
        for look in self.looks:
            if look.lead not in self.look_families:
                raise ValueError(
                    f"styles/magazine/covers.json: look_families: Look {look.look_id!r} "
                    f"names {look.lead!r}; allowed: {', '.join(sorted(self.look_families))}; "
                    "Fix: name a cover group or add that row."
                )
        for rule in self.desk_rules:
            if rule.desk not in ids:
                raise ValueError(
                    f"styles/magazine/desks.json: desk_rules[{rule.source_name!r}]: "
                    f"unknown desk {rule.desk!r}; allowed: {', '.join(ids)}; "
                    "Fix: name a desk id, or add that section row."
                )
        return self

    @property
    def desk_records(self) -> tuple[DeskRecord, ...]:
        """The section records, under the reader's word for them."""
        return self.desks

    def desk_ids(self) -> tuple[str, ...]:
        """The ids this paper can place items on, in print order."""
        order = {row.id: row.position for row in self.desks}
        return tuple(sorted(order, key=lambda one: (order[one], one)))

    @model_validator(mode="after")
    def _rung_blocks_exist(self) -> Self:
        """A rung may name only a block the style states (forms.json to blocks.json)."""
        for route in self.form_routes:
            for index, rung in enumerate(route.rungs):
                name = rung.composition
                if name is not None and name not in self.blocks:
                    raise ValueError(
                        f"forms.json route {route.route_id} rung {index} names no block "
                        f"`{name}` in blocks.json"
                    )
        return self

    @model_validator(mode="after")
    def _diptych_floors_exist(self) -> Self:
        """A diptych drawer never falls back to a number written in Python.

        Read only when a block draws a `diptych.*` layer (`flow.composition.layer_of`):
        a style that never composes a diptych does not have to state its numbers.
        """
        if not (self.draws("diptych.")):
            return self
        keys = (
            "diptych_numeral_x",
            "diptych_numeral_y",
            "diptych_numeral_w",
            "diptych_numeral_h",
            "diptych_numeral_size",
            "diptych_title_x",
            "diptych_title_y",
            "diptych_title_size",
        )
        watch = self.tokens.form.root.get("plane.watch")
        floors = watch.floor_px if watch is not None else {}
        for key in keys:
            for name in (key, f"{key}_phone"):
                if name not in floors:
                    raise ValueError(
                        f"tokens.json plane.watch.floor_px.{name} is missing; "
                        "add the diptych value, not a Python default"
                    )
        return self

    def draws(self, prefix: str) -> bool:
        """Whether any stated block draws a layer style whose name starts with `prefix`.

        A layout gate reads this so a style states data only for the layouts it uses.
        """

        def walk(primitives: Sequence[Primitive]) -> bool:
            for one in primitives:
                if one.type == "layer" and (one.style or "").startswith(prefix):
                    return True
                if walk(one.children):
                    return True
            return False

        return any(walk(block.primitives) for block in self.blocks.values())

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
