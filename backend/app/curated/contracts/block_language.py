"""The block language: the primitives a style writes, and the rules they obey.

The procedure is shared code; the blocks and their numbers are style data
(implementation plan §2.4). This module owns that vocabulary alone, so a look
can be added without widening the style contract or the page plan.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CODE, CuratedModel, Edge, Px, Tone
from .form_route import FactPath, FormPredicate
from .page_draw import Blend, ClipRow, Filter, ShapeGeometry, ShapeSeries, Share, TransformRow
from .picture_scale import PictureFit, PictureRole, PictureTreatment
from .shots import ShotName

#: The facts of an item a block may need (page kit §5, "Needs").
FactSlot = Literal[
    "title",
    "creator",
    "deck",
    "when",
    "length",
    "series",
    "episode",
    "of",
    "picture",
    "body",
    "tracks",
    "url",
    "lead_colour",
]

#: The primitives a block is built from (plan §3). `layer` overlays one mass on a
#: picture; `flow` is the furniture's run of inline parts; `regions` is a page shape's
#: root, its `region`s are the page's rows, and a `repeat` places one cell block per item.
PrimitiveType = Literal[
    "stack",
    "row",
    "flow",
    "text",
    "line",
    "picture",
    "rule",
    "marks",
    "rows",
    "layer",
    "regions",
    "region",
    "repeat",
    "board",
    "shape",
]

#: Which box of the frame a page shape stands on: the art area or the content measure.
Box = Literal["art", "content"]

#: One composition effect, as a **recipe id**: the name of an ordered combination of the
#: drawing steps the engine owns, shipped by the style in `effects.json` (ADR-0122 item 7).
#: The closed list is now the set of shipped recipes; a new look states one more row, and the
#: style loader refuses a block whose effect names no recipe (that refusal is the parameter test).
type EffectCode = str

#: The recipes every style ships today: the four the closed set held. A style file that omitted
#: them would fail to load its own blocks, which is exactly the falsifier that proves the
#: compiler reads data and not code.
SHIPPED_EFFECTS: tuple[str, ...] = ("field.from_palette", "scrim", "numeral.clip", "bleed")

#: Where a layer's child stack stands: the measured quiet region, the whole
#: picture frame, or the paper when the picture states no usable region.
Anchor = Literal["picture.quiet", "picture.frame"] | None

Align = Literal["start", "center", "end"]


class Glue(CuratedModel):
    """Space or material that may stretch between limits, with a priority."""

    min_px: Px
    ideal_px: Px
    max_px: Px
    priority: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _limits_are_ordered(self) -> Self:
        if not self.min_px <= self.ideal_px <= self.max_px:
            raise ValueError("glue needs min_px <= ideal_px <= max_px")
        return self


class RegionHeight(CuratedModel):
    """A region's height: a share of its box, a weight of the room left, or the content's.

    Exactly one rule holds, so a designer reads the height as itself: `{"share": 0.62}`
    is 62% of the box, `{"fill": 1}` takes what the named rows leave, and
    `{"native": true}` is the height of what the region prints (a banner, a foot rule).
    `min_px`/`max_px` clamp any of the three; the solve that reads them is procedure.
    """

    share: float | None = Field(default=None, gt=0, le=1)
    fill: int = Field(default=0, ge=0)
    native: bool = False
    min_px: Px | None = None
    max_px: Px | None = None

    @model_validator(mode="after")
    def _one_rule(self) -> Self:
        """One height rule, never two: a row that states two is a question, not a row."""
        stated = sum((self.share is not None, self.fill > 0, self.native))
        if stated != 1:
            raise ValueError("a region states one height rule")
        if self.min_px is not None and self.max_px is not None and self.min_px > self.max_px:
            raise ValueError("a region's min_px is larger than its max_px")
        return self


class Primitive(CuratedModel):
    """One part of a block. A tree, so a block composes its parts without code."""

    type: PrimitiveType
    style: str | None = Field(default=None, description="A type role, or a named style.")
    text: str | None = Field(default=None, description="A label, or `{field}` to fill.")
    glue: Glue | dict[str, Glue] | None = None
    min_px: Px | None = Field(default=None, description="A picture slot's smallest width.")
    ideal_px: Px | None = None
    max_px: Px | None = None
    crop: float | None = Field(default=None, ge=0, le=1)
    fill: bool = Field(
        default=False,
        description=(
            "A picture part that takes the HEIGHT of the box it stands in, and whose crop is that "
            "box's aspect (ADR-0116, ADR-0121): the hole asks for a shot. Off, the picture keeps "
            "its own proportion (less `crop`) and the box is the material's, never the reverse."
        ),
    )
    tone: Tone | None = Field(
        default=None, description="The palette slot this part draws in; a role's default otherwise."
    )
    shares: list[Px | Literal["fit"]] | dict[str, list[Px | Literal["fit"]]] | None = Field(
        default=None,
        description=(
            "A row's or flow's width for each child, in px. A zero takes a share of what is "
            "left after the others and the gaps, which is how a `1fr` column is written; "
            "`fit` is the child's own natural width (a picture's slot, a marks row's marks). "
            "A frame cell states the proportions per frame, the way a type role states its "
            "size: a hero's share is not the phone's."
        ),
    )
    gap_px: Px | None = Field(
        default=None, description="The space between two children of a row or a flow."
    )
    align: Literal["left", "right"] = Field(
        default="left",
        description=(
            "Which edge of its box a text part stands against (§7.1). `right` is the mockup's "
            "right-hand column: a rundown row's length, a group's count."
        ),
    )
    align_items: Literal["start", "center", "end"] = Field(
        default="start",
        description=(
            "Where a branch's items stand in the box it was given. On a `row`: `start` puts "
            "every child's top on the row's top; `end` puts every child's foot on the row's "
            "foot, so things of different heights hang from one line (two plates of "
            "different aspects, a timetable's columns); `center` puts every child's middle "
            "on the row's middle. On a `stack`: the run itself never changes, only where it "
            "stands - `start` at the box's top (every block), `end` hanging from its foot, "
            "`center` dividing the spare above and below it, so a page's group of rows takes "
            "one optical centre and the air stands outside the group, never inside it."
        ),
    )
    writing_mode: Literal["horizontal", "vertical"] = Field(
        default="horizontal",
        description=(
            "How a text part sets its words. `horizontal` breaks them into lines across the "
            "measure; `vertical` stands one glyph per line down the part, as a book's spine "
            "and a Japanese title do. The composer measures every glyph, so the reader draws "
            "the lines it is given and no new drawing rule is added."
        ),
    )
    row_gap_px: Px | None = Field(
        default=None, description="The space between two lines of a flow that wrapped."
    )
    scale_step: float | None = Field(
        default=None,
        description=(
            "How far a picture moves per edition scale step (§7.5 step 3). None takes the "
            "style's own step, so a picture in a head follows the edition; 0 is a picture "
            "that does not move, which is what a picture the size of its column is."
        ),
    )
    picture_role: PictureRole = "detail"
    """Read as a photograph (`detail`) or as architecture (`ground`), §15 rule 6."""
    picture_fit: PictureFit = "cover"
    """`cover`, `width` or `height`: the mode the plan's scale fact names."""
    picture_anchor: Literal["top", "fill"] = "fill"
    """Where a ground hangs in its box: `top` prints a whole plate under the box's head
    (the koma panel's cover at its own width), `fill` lets the crop cover the box."""
    picture_shot: ShotName | None = None
    """The shot this picture part asks for (ADR-0116): `close` a figure tight, `wide` the whole
    frame, `band` a strip through the eye line. None takes the style's `shot_preference`. The box
    takes the shot's own proportion, so a block's shot row changes the crop with no code."""
    picture_treatment: PictureTreatment = "none"
    """The named permission for a ground to claim more than native pixels."""
    #: The typed fact this part reads: a picture's source, or a text's bound value.
    source: FactPath | None = None
    #: The pictures this layer may stand on, best first by `PICK-AND-CROP`: a shape names
    #: its candidates (`entry.banner`, `entry.picture`) and the rule chooses with a reason.
    pick: tuple[FactPath, ...] = ()
    #: Where a layer's stack stands over its picture. A leaf states no anchor.
    anchor: Anchor = None
    align_anchor: Align = Field(
        default="center", description="Where the layer's stack stands inside its anchor box."
    )
    #: The one mass this layer owns, so two franchises cannot share a layer.
    group: str | None = None
    #: The recipe ids this part composes, in order: each names an ordered list of drawing
    #: steps the style ships (`effects.json`), so a look is data and never an engine branch.
    effects: tuple[EffectCode, ...] = ()
    #: A shape part's marks, in the part's own box: a groove, a bar, a slant band, a loupe.
    #: A style states palette slots; the plan states the resolved tones (ADR-0107).
    shape: tuple[ShapeGeometry, ...] = ()
    #: A shape part drawn from a fact list: the vinyl's grooves, a chart's bars, a dial's ticks.
    #: The composer expands it into marks, so the reader computes nothing.
    series: ShapeSeries | None = None
    #: How tall the part stands for each pixel of width (a square vinyl is 1.0).
    aspect: float | None = Field(default=None, gt=0, le=8)
    #: How far a ground dissolves at its foot, in px. `0` is a plate that bleeds: the art runs
    #: to the page's edge and no paper shows under it. None keeps the style's own row.
    feather_px: Px | None = None
    #: Where the crop is centred, `(fx, fy)` shares: a shot that prints off-centre (SH1).
    picture_focal: tuple[Share, Share] | None = None
    #: A stated rotation/skew; the composer measures the bounds the plan carries.
    transform: TransformRow | None = None
    #: What cuts this part: a shape of its own, the picture's subject mask, or a cut-out offer.
    clip: ClipRow | None = None
    #: This part's drawing order, stated (ADR-0122 item 4). None keeps the block's own order.
    z: int | None = None
    #: How strongly the part prints; the critic reads the composited ink.
    opacity: Share | None = None
    blend: Blend | None = None
    #: A tone treatment from the picture's palette: duotone, screentone or one colour.
    filter: Filter | None = None
    #: A text part drawn as an outline: the atelier's numeral between the art and the figure.
    stroke_only: bool = False
    stroke_px: float | None = Field(default=None, ge=0.0)
    stroke_tone: Tone = "ink"
    #: Which edges a `bleed` claims. A field claims the left edge and the frame's
    #: width; a poster claims the top and left edges at its own honest size.
    bleed_to: tuple[Literal["top", "left", "right", "width"], ...] = ("left", "width")
    #: Which of its box's edges a picture hardens with a one-pixel line. None keeps
    #: every edge hard; a plate that meets its neighbour at the fold states the
    #: edges it earns, so the seam draws no line (the fold, RULING-LAND item 5).
    edge: tuple[Edge, ...] | None = None
    #: Which half of a diptych this layer owns. A single-page block states none.
    slot: Literal["left", "right"] | None = None
    #: A page shape's row name: the row a fit reason or a shape sheet names.
    id: str | None = Field(default=None, pattern=CODE)
    #: This subtree prints the i-th entry of the block's list, so a two-show page
    #: states `entry: 0` and `entry: 1` and needs no `slot` mode.
    entry: int | None = Field(default=None, ge=0)
    #: How many `repeat` instances stand across one line of the region.
    cells: int | None = Field(default=None, ge=1)
    #: A repeat's per-column base weights: a double cell states 2, so a premiere takes
    #: twice the room (docs §13, "Watching is the paper's cinema"). None is every column
    #: equal; a cell's own fact (a premiere, a finale, a drop) multiplies it.
    weights: tuple[float, ...] | None = Field(default=None, min_length=1)
    #: The narrowest a weighted cell may print: a row that cannot give every cell this
    #: width states its reason instead of printing a sliver (the koma partition, ORDER P3).
    min_cell_px: Px | None = None
    #: Which frame box a page shape stands on.
    box: Box | None = None
    #: A region's height rule, solved with its siblings' before any block is measured.
    height: RegionHeight | None = None
    #: This row is drawn LAST, over the page, and takes no room: the marquee's crossing
    #: numeral starts inside the hero and its ink falls past the hero's foot (r7).
    overlay: bool = False
    #: Which side of a ground this row's scrim covers: a band with its words on the right
    #: states the right, so its gradient never darkens the art it is not over (r7). A koma
    #: panel states the bottom, so its art stays whole above the type's solid band.
    #: Which side of a ground the scrim covers. `top` is a burn across the top band: a
    #: masthead at display size sits in it, densest under the letters, fading by the eye line.
    scrim_side: Literal["left", "right", "bottom", "top"] | None = None
    #: How far the scrim reaches, and how much of it is solid before it fades: a shape
    #: states the column its type stands in and the gradient's length, so the words never
    #: sit in the tail and the art past the fade keeps its light (docs §13, "Type on art").
    scrim_px: Px | None = None
    scrim_core_px: Px | None = None
    #: A repeat's row height rule: a stated height, or the tallest cell's own.
    cell_height: RegionHeight | None = None
    #: A board's rules, by the name `forms.json` states in `board_presets`. None is the style's
    #: default row, so a shelf that wants the house rhythm states nothing at all. A board is the
    #: same block tree a `repeat` is, with the negotiation choosing the boxes: a look can ask for a
    #: uniform wall or a negotiated shelf from the same children and one word.
    preset: str | None = Field(default=None, min_length=1)
    #: How many `repeat` rows this page takes; the recipe pages the rest.
    max_rows: int | None = Field(default=None, ge=1)
    #: Who may fill this part, in the one rule language a form route already speaks.
    requires: tuple[FormPredicate, ...] = ()
    states: str | None = Field(
        default=None,
        pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$",
        description=(
            "The reason code this node states when its `requires` rules leave it out: a shape "
            "says what it did not print in its own words (`anime.native_absent`), not only the "
            "generic cell fact. None states the generic `fact.cell.absent`."
        ),
    )
    #: The inset its children stand at, in CSS order (top, right, bottom, left): a page's
    #: margin inside its row, or an overlay's stack inset from the plate it stands on.
    #: A frame cell (`{"a4": (...), "phone": (...)}`) states a margin per frame, the way a
    #: type role already states its size per frame; one tuple sets every frame.
    pad_px: tuple[Px, ...] | dict[str, tuple[Px, ...]] = ()
    children: list[Primitive] = Field(default_factory=list)

    @model_validator(mode="after")
    def _leaf_or_branch(self) -> Self:
        """One rule: a primitive arranges children, or draws something."""
        arranges = self.type in (
            "stack",
            "row",
            "flow",
            "layer",
            "regions",
            "region",
            "repeat",
            "board",
        )
        if arranges and not self.children:
            raise ValueError(f"a {self.type} primitive needs children")
        if not arranges and self.children:
            raise ValueError(f"a {self.type} primitive cannot have children")
        if self.shares is not None:
            if self.type not in ("row", "flow"):
                raise ValueError(f"a {self.type} primitive takes no shares")
            for cell in self._share_cells():
                if len(cell) != len(self.children):
                    raise ValueError(
                        f"shares names {len(cell)} widths for {len(self.children)} children"
                    )
        if self.type != "layer" and self.anchor is not None:
            raise ValueError("only a layer can name a picture anchor")
        if (self.type == "shape") != bool(self.shape or self.series):
            raise ValueError(
                "a shape part states its marks or a series"
                if self.type == "shape"
                else f"a {self.type} part cannot carry shape marks"
            )
        if self.series is not None and not self.shape:
            pass  # a series is the marks; the block states its geometry in the series rows
        if self.aspect is not None and self.type not in ("shape", "picture"):
            raise ValueError(f"a {self.type} part states no aspect")
        if self.filter is not None and self.type not in ("picture", "shape"):
            raise ValueError(f"a {self.type} part takes no tone treatment")
        if self.clip is not None and self.type not in ("picture", "shape", "text"):
            raise ValueError(f"a {self.type} part is not clipped")
        if self.stroke_only and self.type != "text":
            raise ValueError("only a text part is drawn as an outline")
        if self.stroke_only and self.stroke_px is None:
            raise ValueError("an outlined part states its `stroke_px`")
        if self.stroke_px is not None and not self.stroke_only:
            raise ValueError("a `stroke_px` belongs to an outlined part")
        if self.align_items != "start" and self.type not in ("row", "stack"):
            raise ValueError("only a row or a stack states where its items stand: `align_items`")
        if self.writing_mode != "horizontal" and self.type != "text":
            raise ValueError("only a text part states a writing mode")
        if self.type == "layer":
            self._validate_layer()
        if self.type == "regions":
            wrong = next((one.type for one in self.children if one.type != "region"), None)
            if wrong is not None:
                raise ValueError(f"a regions holds regions, not a `{wrong}`")
            names = [one.id for one in self.children]
            if len(set(names)) != len(names):
                raise ValueError("one region, one name: two regions share an id")
        if self.type == "region":
            if self.id is None:
                raise ValueError("a region states its name")
            if self.height is None:
                raise ValueError("a region states its height")
        if self.type in ("repeat", "board") and len(self.children) != 1:
            raise ValueError(f"a {self.type} places one block, once per item")
        for cell in [self.pad_px] if isinstance(self.pad_px, tuple) else list(self.pad_px.values()):
            if cell and len(cell) != 4:
                raise ValueError("a pad_px states top, right, bottom and left")
        return self

    def _share_cells(self) -> list[list[Px | Literal["fit"]]]:
        """Every stated proportion row, so the validator checks one rule for all frames."""
        if isinstance(self.shares, dict):
            return list(self.shares.values())
        return [self.shares] if self.shares is not None else []

    def shares_for(self, frame_id: str) -> list[Px | Literal["fit"]] | None:
        """This row's proportions for one frame: a cell, or one list for every frame."""
        if isinstance(self.shares, dict):
            return self.shares.get(frame_id, self.shares.get("a4"))
        return self.shares

    def pads_for(self, frame_id: str) -> tuple[int, int, int, int]:
        """This row's padding for one frame: four ints, or none (the field is validated)."""
        if isinstance(self.pad_px, dict):
            cell = self.pad_px.get(frame_id, self.pad_px.get("a4", (0, 0, 0, 0)))
            return (cell[0], cell[1], cell[2], cell[3]) if cell else (0, 0, 0, 0)
        cell = self.pad_px
        return (cell[0], cell[1], cell[2], cell[3]) if cell else (0, 0, 0, 0)

    def glue_for(self, frame_id: str) -> Glue | None:
        """The space this row states above itself for one frame: a cell, or one value."""
        if isinstance(self.glue, dict):
            return self.glue.get(frame_id, self.glue.get("a4"))
        return self.glue

    def _one_art_cut_twice(self) -> bool:
        """ADR-0122's break-out is one picture drawn twice: the art, and its own cut-out above.

        A layer may hold a second picture **only** when it is the same source, clipped by its
        own mask or matte: that is a *tachikiri*, not two masses on one plane. Anything else
        (a banner over a still, two shows) stays refused.
        """
        pictures = [one for one in self.children if one.type == "picture"]
        if len(pictures) != 2:
            return False
        first, second = pictures
        return (
            first.source is not None
            and first.source == second.source
            and second.clip is not None
            and second.clip.by in ("mask", "cutout")
        )

    def _validate_layer(self) -> Self:
        """One layer, one picture mass: two pictures or two sources are refused."""

        def walk(primitives: Sequence[Primitive]) -> tuple[int, set[str | None]]:
            pictures = 0
            sources: set[str | None] = set()
            for primitive in primitives:
                if primitive.type == "layer":
                    raise ValueError("a layer cannot hold another layer")
                if primitive.type in ("repeat", "board"):
                    # A repeat or a board draws one picture **per item**, each in its own box:
                    # those are cells on the plane, not a second mass standing on it. A shelf
                    # over a ground is the whole point of an immersive page (ADR-0134 §1.6).
                    continue
                if primitive.type == "picture":
                    pictures += 1
                if primitive.source is not None:
                    sources.add(primitive.source)
                if primitive.children:
                    nested_pictures, nested_sources = walk(primitive.children)
                    pictures += nested_pictures
                    sources.update(nested_sources)
            return pictures, sources

        pictures, sources = walk(self.children)
        if pictures > 1 and not self._one_art_cut_twice():
            raise ValueError("a layer holds one picture mass, not two")
        if len(sources) > 1 or (self.source is not None and sources - {self.source}):
            raise ValueError("a layer holds one stated source")
        return self


class Block(CuratedModel):
    """A named block: what it needs, and its parts in reading order."""

    needs: list[FactSlot] = Field(default_factory=list)
    primitives: list[Primitive] = Field(min_length=1)

    @model_validator(mode="after")
    def _one_page_shape(self) -> Self:
        """A page shape is one `regions` at the root; a region never nests anywhere else."""
        shaped = [one for one in self.primitives if one.type == "regions"]
        if shaped and len(self.primitives) > 1:
            raise ValueError("a page shape is one regions and nothing beside it")

        def walk(primitives: Sequence[Primitive], under: str | None) -> None:
            for primitive in primitives:
                if primitive.type == "region" and under != "regions":
                    raise ValueError("a region stands in a regions, not in a stack")
                if primitive.type == "regions" and under is not None:
                    raise ValueError("a regions is a block's root, never a child")
                if primitive.children:
                    walk(primitive.children, primitive.type)

        walk(self.primitives, None)
        return self

    @model_validator(mode="after")
    def _style_rows_name_tones_not_hexes(self) -> Self:
        """One rule: a style states palette slots; the plan states the resolved colours.

        A block that wrote `#e4a128` would be a colour with no lineage: the tone is the
        style's word, the hex is the plan's resolution of it (ADR-0107, ADR-0088 §6c).
        """

        def walk(primitives: Sequence[Primitive]) -> None:
            for primitive in primitives:
                for mark in primitive.shape:
                    if mark.fill_hex is not None or mark.stroke_hex is not None:
                        raise ValueError("a style shape names a palette tone, never a hex")
                if primitive.filter is not None and any(
                    one is not None
                    for one in (
                        primitive.filter.dark_hex,
                        primitive.filter.light_hex,
                        primitive.filter.ink_hex,
                    )
                ):
                    raise ValueError("a style filter names palette tones, never hexes")
                walk(primitive.children)

        walk(self.primitives)
        return self


__all__ = [
    "Align",
    "Anchor",
    "Block",
    "Box",
    "EffectCode",
    "FactSlot",
    "Glue",
    "Primitive",
    "PrimitiveType",
    "RegionHeight",
]
