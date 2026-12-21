"""The page plan: the frozen display list the reader draws.

One page plan belongs to one frame of one edition (§2.7). The composer measured
every line, so a text primitive carries its lines and the reader breaks nothing
(§2.1). The plan holds resolved values — sizes, cuts, colours — so the reader
needs no style (§2.10). Fit records, page numbers, note numbers and page
references are stored here, never derived at draw time.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .body_cut import PrintedBody
from .common import (
    BlockKind,
    CuratedModel,
    Edge,
    FitCode,
    HexColour,
    Index,
    Px,
    Reason,
    SchemaVersion,
    Tone,
    TypePx,
)
from .editorial import Ledger, LedgerNumber
from .form_marks import FormMarks
from .page_draw import Blend, Clip, Filter, ShapeGeometry, Share, Transform
from .page_plan_parts import EndMark as EndMark
from .page_plan_parts import PictureRendition as PictureRendition
from .page_plan_parts import TextLine as TextLine
from .page_roles import PageRole  # generated from page_roles.json
from .picture_scale import PictureScale
from .score import EditionScore

#: What a primitive is for, so the reader can pick the element and a test can find it.
PrimitiveRole = Literal[
    "masthead",
    "title",
    "credit",
    "deck",
    "heading",
    "body",
    "label",
    "note",
    "folio",
    "picture",
    "rule",
    "marks",
    "row",
    # A follower's new episode may be display size, but it is an accent, not a title
    # (method §10). The role is stated on the plan, never chosen by the reader.
    "numeral",
    # An art plane behind the words: a picture used as architecture, not a plate.
    "ground",
    # A table block's cells: ruled data, drawn by the table's own measure.
    "table",
]

#: The parts of an edition that are whole pages rather than sections (page kit §5).
#: `back-cover` is the end panel's own page when it cannot close the last body page (§7.6).
#: The aliases themselves come from the generated single authority above.


class Provenance(CuratedModel):
    """Which engine drew this plan, from which facts, style and contracts (§2.10)."""

    engine: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    style_name: str = Field(min_length=1)
    style_version: str = Field(min_length=1)
    contract_versions: dict[str, str] = Field(
        min_length=1, description="One entry per contract: facts, editorial, style, page_plan."
    )


class Palette(CuratedModel):
    """The resolved colours of the edition. A name here would need the style."""

    stock: HexColour
    accent: HexColour
    accent_paper: HexColour | None = Field(
        default=None,
        description=(
            "The accent that reads on `paper` (ADR-0088 §6c); a plan stored before the "
            "field existed states None and the reader keeps `accent`."
        ),
    )
    paper: HexColour
    ink: HexColour
    chalk: HexColour
    soft: HexColour
    muted_stock: HexColour | None = Field(
        default=None,
        description=(
            "The muted ink on `stock` (ADR-0088 §6c): the stock's own chalk at the same "
            "strength as `soft`, stated so a critic can measure a muted credit on a cover."
        ),
    )
    mat: HexColour | None = Field(
        default=None,
        description=(
            "The pale mount a whole picture stands on (DK0471): a light tint of `paper`, "
            "never the muted ink. Absent on a plan stored before the mat tone existed."
        ),
    )
    mat_stock: HexColour | None = Field(
        default=None,
        description=(
            "The mat on a stocked page: a lighter step of the Look's `stock`, stated so "
            "the reader resolves no colour (ADR-0088 §6c's two-ground precedent)."
        ),
    )
    hair: HexColour | None = Field(
        default=None,
        description=(
            "A hairline on the inner sheet: the page's own ink at the sheet's hair share of "
            "the type (`tokens.json` `rule.hair`, 14%). Absent on a plan stored before the "
            "rule tones were data, and the reader keeps the ink."
        ),
    )
    mid: HexColour | None = Field(default=None, description="A group rule: ink at 24%.")
    head: HexColour | None = Field(default=None, description="A head rule: ink at 62%.")
    hair_stock: HexColour | None = Field(
        default=None, description="The hairline on the Look's stock: its type at 14%."
    )
    mid_stock: HexColour | None = Field(default=None, description="The group rule on the stock.")
    head_stock: HexColour | None = Field(default=None, description="The head rule on the stock.")


def _print_palette() -> Palette:
    """Print always uses None: white paper and black ink (page kit §6).

    Every slot the model permits is stated, not only the ten a sheet prints today: a page that
    states `hair`, `mid` or `head` — a screen's hairline, a lower third's bar, a running head —
    must resolve on the print palette too, or the critic that checks "print is neutral" reads a
    missing colour and fails on a plan that prints perfectly well.
    """
    return Palette(
        stock="#ffffff",
        accent="#000000",
        accent_paper="#000000",
        paper="#ffffff",
        ink="#000000",
        chalk="#000000",
        soft="#000000",
        muted_stock="#000000",
        mat="#ffffff",
        mat_stock="#ffffff",
        hair="#000000",
        mid="#000000",
        head="#000000",
        hair_stock="#000000",
        mid_stock="#000000",
        head_stock="#000000",
    )


class Primitive(CuratedModel):
    """One positioned thing on a page. The reader draws it and measures nothing."""

    type: Literal["text", "line", "picture", "rule", "marks", "rows", "shape"]
    x_px: Px
    y_px: Px
    w_px: Px
    h_px: Px
    role: PrimitiveRole
    kind: BlockKind | None = Field(
        default=None,
        description=(
            "The body block a text prints, when the plan knows it: a `code` sample is read "
            "as code, not as prose that leaked raw markup (the critic's junk rule)."
        ),
    )
    cut: str | None = Field(default=None, description="The font cut for text.")
    size_px: TypePx | None = None
    line_px: TypePx | None = None
    caps: bool = Field(
        default=False,
        description=(
            "A text primitive set as capitals: the style's role said so and the composer set "
            "its lines, so the reader draws what the plan states (plan §8.0)."
        ),
    )
    tracking_px: float | None = Field(
        default=None,
        description=(
            "The gap the reader adds after each character, in px, already counted in every "
            "line's `width_px`: the plan is measured, so a tracked label never outgrows its box."
        ),
    )
    initial_lines: int | None = Field(
        default=None,
        ge=1,
        description=(
            "How many measured lines the first letter occupies: a type role, not an effect. "
            "The lines are already broken around the initial; the reader draws no new break."
        ),
    )
    initial_text: str | None = Field(
        default=None,
        description=(
            "The first letter, carved out of `lines` so it takes its own box: the reader draws "
            "it at `x_px`, `initial_lines * line_px` tall, and the first lines carry its width "
            "as `indent_px`. None on a plan stored before the box existed."
        ),
    )
    initial_w_px: Px | None = Field(
        default=None,
        description=(
            "The initial's measured width at its drawn size, stated so the cap's box and the "
            "first lines' boxes cannot be asked to share ink (NR1d)."
        ),
    )
    initial_font_px: TypePx | None = Field(
        default=None,
        description=(
            "The initial's drawn size, from the face's cap-height metric so its ink spans the "
            "lines (NR1d item 0b). None on a plan stored before the metric existed."
        ),
    )
    end_mark: EndMark | None = Field(
        default=None,
        description=(
            "The story's end mark, drawn after this primitive's last line: one printer's "
            "tombstone (owner, D138/D162). None on every page that does not close a cut story."
        ),
    )
    lines: list[TextLine] = Field(default_factory=list)
    item_id: str | None = None
    open_item_id: str | None = Field(
        None,
        description=(
            "The item a press on this primitive opens. A story's title opens the story, and "
            "it is not a print of it: `item_id` says which piece a primitive belongs to "
            "(`critic.piece.blocks_of` reads the page's pieces by it), so naming a head's "
            "title there moves a real day's route. This is the same distinction "
            "`picture_item_id` makes for a picture. Additive and optional, so the schema "
            "stays (ADR-0094 amendment 01's rule) and an older plan draws as it did."
        ),
    )
    page_ref: Annotated[int, Field(ge=1)] | None = Field(
        default=None,
        description=(
            "The page this primitive points at: a contents row's name and number turn the "
            "reader to the page its desk (or its read) prints on. The plan states the page "
            "number it already prints, and the reader resolves its key; it measures nothing "
            "and guesses no target. Additive and optional, so the schema stays (ADR-0094 "
            "amendment 01's rule) and a plan stored before the field draws exactly as it did."
        ),
    )
    franchise_id: str | None = Field(
        default=None,
        description=(
            "The canonical franchise this primitive belongs to, resolved from stated media "
            "relations in facts; one id appears once per frame (amendment 18)."
        ),
    )
    slot: Literal["lead", "follower", "index"] | None = Field(
        default=None,
        description="Which slot of the form this primitive prints: the drawn hierarchy.",
    )
    edges: tuple[Edge, ...] = Field(
        default=("top", "left", "right", "bottom"),
        description=(
            "The edges of this box that draw the one-pixel hard line. Every edge is hard "
            "unless the row says otherwise, so two plates that meet at a fold state the "
            "edges they earn and the seam draws no second line (RULING-LAND item 5)."
        ),
    )
    block_index: Index | None = Field(
        default=None, description="Which body block of the item this run prints."
    )
    line_index: Index | None = None
    note_n: Annotated[int, Field(ge=1)] | None = Field(
        default=None, description="The note's number, 1..N in page order."
    )
    tone: Tone = Field(default="ink", description="Which palette slot this draws in.")
    align: Literal["left", "right"] = Field(
        default="left",
        description=(
            "Which edge of its box a text primitive stands against (§7.1): `right` is a "
            "rundown row's length, or a group's count at the block's right edge."
        ),
    )
    group_id: str | None = Field(default=None, description="The block group this run belongs to.")
    alt: str | None = Field(default=None, description="The words a picture or placeholder prints.")
    credit: str | None = Field(
        default=None,
        description="The picture's stated credit, printed only when the source states one.",
    )
    src: str | None = Field(
        default=None,
        description="A picture's image url: the reader fits it inside the box the plan states.",
    )
    play: bool = Field(
        default=False, description="A picture that is a video still: the reader draws a play mark."
    )
    badge: str | None = Field(
        default=None,
        description="The words a picture carries over it: a still's length, e.g. `18:24`.",
    )
    picture_item_id: str | None = Field(
        default=None,
        description=(
            "The item whose picture this is, the way an item_id names a text's item: a body "
            "picture, a notice's still, a sleeve and the cover's picture all state it, so a "
            "reader opens the right article from a picture and no picture borrows a neighbour's "
            "id."
        ),
    )
    picture_focal: tuple[Share, Share] | None = Field(
        default=None,
        description=(
            "Where a picture's own crop is centred, as `(fx, fy)` shares: the reader's "
            "object-position, and the same focal for a clip's mask, so a shot prints off-centre "
            "when SH1's Choice says so. None keeps the centred crop every older plan draws."
        ),
    )
    picture_scale: PictureScale | None = Field(
        default=None,
        description=(
            "Drawn px ÷ native px, with its CSS basis and fit mode, written by flow. A "
            "reader and a critic never measure the source; they read this fact (amendment 17)."
        ),
    )
    picture_rendition: PictureRendition | None = Field(
        default=None,
        description=(
            "The size of the file this page prints, and the box it was chosen for (ADR-0116 "
            "amendment 01): the smallest rendition whose pixels hold the box. None on a plan "
            "stored before a picture stated its sizes."
        ),
    )
    anchor: Literal["top", "fill"] = Field(
        default="fill",
        description=(
            "Where a ground picture hangs in its box: `top` keeps a whole plate under the "
            "box's head (its own width, the spare ground below), `fill` covers the box."
        ),
    )
    marks_filled: Annotated[int, Field(ge=1)] | None = Field(
        default=None,
        description="A marks part's filled marks: which episode of its series this is (§5).",
    )
    marks_of: Annotated[int, Field(ge=1)] | None = Field(
        default=None, description="How many marks a marks part draws: the series' length (§5)."
    )
    numbers: list[LedgerNumber] = Field(
        default_factory=list,
        description=(
            "Every number this primitive prints, each with its ledger key: the reader "
            "formats the value it is given and computes nothing (ADR amendment 10 §1)."
        ),
    )
    form: FormMarks | None = Field(
        default=None,
        description=(
            "The one form decision this drawn part carries. It is stamped from "
            "`ArtDirection.forms` before the reader sees the plan; the reader never decides."
        ),
    )
    #: The drawing vocabulary (ADR-0122). Every field is optional: a plan stored before the
    #: vocabulary existed validates and draws exactly as it did, so `SCHEMA_VERSION` stays.
    shape: tuple[ShapeGeometry, ...] = Field(
        default=(),
        description=(
            "A `shape` primitive's marks, in the primitive's own box, in draw order: grooves, "
            "bars, a slant band, a loupe. Empty on every other type and on every older plan."
        ),
    )
    transform: Transform | None = Field(
        default=None,
        description=(
            "A rotation or skew with the axis-aligned bounds the composer measured after it "
            "(ADR-0122 item 2): the invariants measure `bounds_px`, never the unrotated box."
        ),
    )
    clip: Clip | None = Field(
        default=None,
        description=(
            "What cuts this primitive's drawing: a shape, the picture's subject mask, or a "
            "matting model's cut-out. A mask states its model and the size its edge holds."
        ),
    )
    z: int | None = Field(
        default=None,
        description=(
            "This primitive's drawing order, stated, never implied (ADR-0122 item 4). A text "
            "primitive states one too: the reader interleaves HTML text and the art planes by "
            "`z-index`, so a masthead can stand over the art and under the figure. None keeps "
            "the plan's document order, which is what every older plan draws."
        ),
    )
    opacity: Share | None = Field(
        default=None,
        description=(
            "How strongly this primitive prints: the critic measures the composited ink, so a "
            "run at 0.6 is judged at 0.6 and not at its stated hex."
        ),
    )
    blend: Blend | None = Field(
        default=None, description="How this primitive's ink combines with what is under it."
    )
    filter: Filter | None = Field(
        default=None,
        description=(
            "A tone treatment from the picture's own palette (ADR-0113 lineage): duotone, "
            "screentone or one colour, with every printed tone stated."
        ),
    )
    writing_mode: Literal["horizontal", "vertical"] = Field(
        default="horizontal",
        description=(
            "A property of the text, not an emulation (ADR-0122 item 6): a vertical run's "
            "lines are one glyph each, measured by the composer, so the reader draws the spine."
        ),
    )
    stroke_only: bool = Field(
        default=False,
        description=(
            "Type drawn as an outline with no fill (the atelier's numeral between art and "
            "figure): the stroke is ink, the glyph's inside is the art under it."
        ),
    )
    stroke_px: float | None = Field(
        default=None, ge=0.0, description="An outlined run's stroke width, from the face's stem."
    )
    stroke_tone: Tone = Field(
        default="ink", description="The palette slot an outlined run's stroke draws in."
    )

    @model_validator(mode="after")
    def _marks_state_their_counts(self) -> Self:
        """One rule: a marks part states both numbers or neither, and nothing else does.

        A reader draws the filled marks and the open ones, so one number without the other
        is a drawing nobody can make: the page would print a row of marks that says nothing
        about where in the series the item stands (§5, "previously").
        """
        stated = self.marks_filled is not None or self.marks_of is not None
        if stated and self.type != "marks":
            raise ValueError(f"a {self.type} primitive cannot state marks")
        if stated and (self.marks_filled is None or self.marks_of is None):
            raise ValueError("a marks primitive states both its filled and its total marks")
        if stated and self.marks_filled > self.marks_of:  # type: ignore[operator]
            raise ValueError("a marks part cannot fill more marks than it draws")
        return self

    @model_validator(mode="after")
    def _text_holds_lines(self) -> Self:
        """One rule: a text primitive carries lines, and no other type does."""
        prints_lines = self.type in ("text", "rows")
        if prints_lines != bool(self.lines):
            raise ValueError(
                f"a {self.type} primitive must carry lines"
                if prints_lines
                else f"a {self.type} primitive cannot carry lines"
            )
        if self.type == "text" and self.cut is None:
            raise ValueError("a text primitive needs a cut")
        return self

    @model_validator(mode="after")
    def _a_shape_prints_shapes(self) -> Self:
        """One rule: a shape primitive states its marks, and no other type states any."""
        if (self.type == "shape") != bool(self.shape):
            raise ValueError(
                "a shape primitive states at least one mark"
                if self.type == "shape"
                else f"a {self.type} primitive cannot carry shape marks"
            )
        if self.type == "shape" and self.src is not None:
            raise ValueError("a shape primitive draws marks, never a picture")
        return self

    @model_validator(mode="after")
    def _a_transform_states_its_bounds(self) -> Self:
        """One rule: the stated bounds contain the box the primitive was placed in."""
        if self.transform is None:
            return self
        x, y, w, h = self.transform.bounds_px
        if x > self.x_px or y > self.y_px or x + w < self.x_px + self.w_px:
            raise ValueError("a transform's bounds contain the primitive's box")
        if y + h < self.y_px + self.h_px:
            raise ValueError("a transform's bounds contain the primitive's box")
        return self

    @model_validator(mode="after")
    def _the_drawing_fields_hold_their_types(self) -> Self:
        """One rule per field: outline type is text, a treatment is art, a clip is a cut."""
        if self.writing_mode != "horizontal" and self.type != "text":
            raise ValueError("only a text primitive states a writing mode")
        if self.stroke_only and self.type != "text":
            raise ValueError("only a text primitive is drawn as an outline")
        if self.stroke_only and self.stroke_px is None:
            raise ValueError("an outlined run states its `stroke_px`")
        if self.stroke_px is not None and not self.stroke_only:
            raise ValueError("a `stroke_px` belongs to an outlined run")
        if self.filter is not None and self.type not in ("picture", "shape"):
            raise ValueError(f"a {self.type} primitive takes no tone treatment")
        if self.clip is not None and self.type not in ("picture", "shape", "text"):
            raise ValueError(f"a {self.type} primitive is not clipped")
        return self


def drawn_box(primitive: Primitive) -> tuple[int, int, int, int]:
    """The box a primitive draws in: its transform's stated bounds, else its own box.

    ADR-0122 item 2: a transformed primitive still states the axis-aligned box it occupies, so
    every invariant and every critic reads the same rectangle the reader paints into. One
    helper, so no caller decides for itself which box a rotation means (ADR-0117).
    """
    if primitive.transform is not None:
        return primitive.transform.bounds_px
    return (primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px)


class BlockRef(CuratedModel):
    """A block group kept visible in the plan, so the checker can name it (§2.2)."""

    group_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    part: Annotated[int, Field(ge=1)]
    of_parts: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def _part_is_within_the_whole(self) -> Self:
        if self.part > self.of_parts:
            raise ValueError("a block's part cannot exceed its part count")
        return self


class Page(CuratedModel):
    """One page: its primitives, what it proves, and the moves that shaped it."""

    n: Annotated[int, Field(ge=1)]
    role: PageRole
    section: str = Field(default="", description="The section's id, or empty.")
    desk: str = Field(
        default="",
        description=(
            "The one desk whose section printed this page, or empty when the page is not one "
            "desk's (the cover, the contents, More, or a page two departments share). A form "
            "compiles its marks on its own desk's pages, and a desk's composition replaces "
            "its own pages and keeps the rest (EXTENSIBILITY-GAPS G16/G17)."
        ),
    )
    stock: bool = False
    palette: Palette | None = None
    #: The page's shape as one signature: `primitive|columns|opener|detail` (ADR-0113 §4,
    #: `contracts/page_signature`). Stated on every placed page, so the flatplan can prefer a
    #: different fitting shape and the judge can find a page printed twice in a row.
    shape: str | None = None
    slack_px: Px
    primitives: list[Primitive] = Field(default_factory=list)
    fit: list[FitCode] = Field(default_factory=list)
    blocks: list[BlockRef] = Field(default_factory=list)
    feats: list[str] = Field(default_factory=list, description="Feature ids this page prints.")
    rids: list[str] = Field(default_factory=list, description="Rundown row ids this page prints.")
    refs: dict[str, int] = Field(
        default_factory=dict, description="Item id to the page number the edition prints for it."
    )
    air: bool = Field(
        default=False, description="A page that may breathe: the cover and the lead opener."
    )
    finding: Reason | None = Field(
        default=None,
        description="A page that shows a rule's limit, named as a structured reason.",
    )
    reasons: list[Reason] = Field(
        default_factory=list,
        description=(
            "The choices this page states about itself, as structured reasons: the accent its "
            "article's pictures lend it (ADR-0113 §2) and the treatment each picture earned "
            "(ADR-0113 §3). `finding` is a rule's limit; these are the page's own decisions."
        ),
    )


class PrimitiveRef(CuratedModel):
    """A primitive's address in the plan, used to state the document order."""

    page_n: Annotated[int, Field(ge=1)]
    index: Index


class NativeFace(CuratedModel):
    """The Mincho cut to this frame's own native titles, carried in the plan.

    `docs/art-direction.md` §8: a Japanese title is set in one hand. The kana cut cannot
    draw a kanji, so at compose time the movement's Mincho is cut to exactly the glyphs of
    the edition's native titles (`app.curated.typeset.native_face`) and the plan carries
    the result. The plan carries the bytes because a font is part of what the reader draws
    and the browser talks only to SvelteKit: no route, no cache and no second request to
    keep in step with the composed plan.

    The face adds glyphs; it never replaces the movement's own cut. `base` is the cut it
    extends (one generation of the same file), so the reader stacks this face first and
    lets the base, then the style's fallback tail, draw everything else.
    """

    hash: str = Field(
        min_length=1,
        description=(
            "The glyph set's hash: the cache key, so two editions that print the same "
            "glyphs carry byte-identical faces under one name."
        ),
    )
    family: str = Field(min_length=1, description="The CSS family the reader declares.")
    base: str = Field(
        min_length=1,
        description="The shipped cut this face extends: its kana, its Latin, its design.",
    )
    glyphs: str = Field(
        min_length=1,
        description="The characters this face adds, in code-point order, as a string.",
    )
    bytes: Annotated[int, Field(ge=1)]
    woff2_b64: str = Field(
        min_length=1, description="The subset woff2, base64, as the plan carries it."
    )

    @model_validator(mode="after")
    def _the_family_names_the_glyph_set(self) -> Self:
        """One rule: the family is the hash's own name, so a face is content-addressed."""
        if self.family != f"curated-native-{self.hash}":
            raise ValueError("a native face's family is `curated-native-<hash>`")
        if self.glyphs != "".join(sorted(self.glyphs)):
            raise ValueError("a native face states its glyphs in code-point order")
        return self


class PagePlan(CuratedModel):
    """The top-level model of the page plan contract."""

    schema_version: SchemaVersion
    edition_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)
    provenance: Provenance
    palette: Palette
    print_palette: Palette = Field(default_factory=_print_palette)
    pages: list[Page] = Field(min_length=1)
    reading_order: list[PrimitiveRef] = Field(
        default_factory=list, description="Document order for a screen reader (§2.9)."
    )
    badness: float | None = Field(
        default=None, description="The fit search's cost for the plan it kept (§2.3)."
    )
    scale_step: float = Field(
        default=0.0, description="The edition-wide scale the fit search kept (§7.5 step 3)."
    )
    #: The same ledger the editorial plan built, carried so the reader and the critic
    #: can check a printed value without asking the editor again.
    ledger: Ledger | None = None
    #: One record per cut body this frame printed, keyed by item id. A cut that spans
    #: pages has one record, with the final block it reached (ADR amendment 13 §1).
    printed_bodies: dict[str, PrintedBody] = Field(default_factory=dict)
    findings: list[Reason] = Field(
        default_factory=list,
        description=(
            "What the edition had to accept rather than refuse, as structured reasons — one "
            "per thing, not one per item: a character the typeface has no glyph for is set as "
            "`typeset.glyph_missing` with its codepoints and counts (owner's rule, 16 November)."
        ),
    )
    #: The one flatplan ledger this frame settled, when the style declares a Score.
    score: EditionScore | None = None
    #: The Mincho cut to this frame's native titles, when the edition prints a Japanese
    #: title (art-direction §8). Absent on a plan whose titles are all kana, and on every
    #: plan stored before the face was data; the reader then draws the movement's own cut.
    native_face: NativeFace | None = None

    @model_validator(mode="after")
    def _bodies_belong_to_this_frame(self) -> Self:
        """A printed body cannot be borrowed from another edition or frame."""
        for item_id, body in self.printed_bodies.items():
            if body.item_id != item_id or body.edition_id != self.edition_id:
                raise ValueError("a printed body names another edition or item")
            if body.frame_id != self.frame_id:
                raise ValueError("a printed body names another frame")
        return self

    @model_validator(mode="after")
    def _pages_are_numbered_once_from_one(self) -> Self:
        """One rule: page numbers run 1..N with no gap, and no page is printed twice."""
        numbers = [page.n for page in self.pages]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError("page numbers must run 1..N in order")
        return self

    @model_validator(mode="after")
    def _every_page_states_its_shape(self) -> Self:
        """Stamp the shape signature on every page, from the primitives it already placed.

        ADR-0113 §4: a plan states what each page looks like as one string, so a later page
        can be chosen to differ and the judge can compare neighbours. A page that already
        states a shape keeps it.
        """
        from .page_signature import signature_of

        stamped = [
            page
            if page.shape is not None
            else page.model_copy(update={"shape": signature_of(page)})
            for page in self.pages
        ]
        if stamped != self.pages:
            object.__setattr__(self, "pages", stamped)
        return self
