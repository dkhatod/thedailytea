"""Render individual block primitives and define their shared measured parts.

The style supplies type roles, palette slots and spacing. Recursive layout lives in
`block_layout`; this module fills slots and measures the leaf primitives. A picture's shape
and drawn width are `picture_width`; this module builds the part.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from app.curated.contracts.common import Reason, Tone
from app.curated.contracts.editorial import LedgerNumber
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.page_draw import ClipRow
from app.curated.contracts.page_plan import PictureRendition, PrimitiveRole, TextLine
from app.curated.contracts.picture_scale import (
    PictureScale,
)
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style, TypeScale
from app.curated.contracts.type_spec import TypeSpec
from app.curated.typeset import (
    GLYPH_MISSING,
    Cut,
    break_lines,
    drawable,
    fit_lines,
    glyph_reason,
    widest_piece_px,
    width_px,
)
from app.curated.typeset.lines import Line, fits_unbroken

from .draw import DEFAULT_TONE, Drawn, clip_of, expand_series
from .errors import FlowError
from .keyed import Keyed
from .marks import marks_width as marks_width
from .picture_part import is_video as is_video
from .picture_part import length_label_of as length_label_of
from .picture_part import picture_part as _picture

#: What one measured part of a block is.
PartType = Literal["text", "picture", "rule", "marks", "rows", "shape"]

#: The reader's role for a type role the style names. A role this table does not know
#: prints as `body` — ink, the role a reader reads — and never as `label`, whose tone is the
#: accent: a headline became gold furniture the day a style named a role this table had not
#: learned. A label that should be gold states its row here (DK0392's finding, class 12).
ROLE_BY_TYPE: dict[str, PrimitiveRole] = {
    "masthead": "masthead",
    # The phone's masthead is the same piece of furniture at the narrow frame's type scale:
    # it reads as the paper's name, not as a label.
    "masthead-phone": "masthead",
    "lead-title": "title",
    # A page shape's own type cell: the same roles, set at the shape's size.
    "marquee.band-title": "title",
    "marquee.desk": "label",
    "marquee.kicker": "label",
    "marquee.masthead": "masthead",
    # A section's first page carries a flag, not the paper's masthead: same head role,
    # the shape's own size (docs §13, "masthead on the cover only").
    "marquee.flag": "masthead",
    "marquee.meta": "body",
    "marquee.numeral": "numeral",
    "marquee.title": "title",
    "diptych.title": "title",
    # A koma cell's series line is its title, as the diptych's is: the wall's cells
    # carry titles under this role or they print as body and no reader of the plan
    # can count the day's names. Its numeral stays body on purpose: a koma numeral
    # is a plain cell figure, never the form's monumental mark.
    "koma.title": "title",
    # A page shape's episode numeral is the display mark the form's monumental decision
    # lands on (`compile_form_marks`). A role this table does not name prints as body, and a
    # body numeral is invisible to that decision: the page then promoted its desk flag.
    "diptych.numeral": "numeral",
    "hero2.numeral": "numeral",
    "hero2.small-numeral": "numeral",
    "feature-title": "title",
    "band-title": "title",
    "heading": "heading",
    "meta": "credit",
    "deck": "deck",
    "body": "body",
    "body-dropcap": "body",
    "long-read-body": "body",
    "quote": "body",
    "quote-by": "credit",
    "label": "label",
    "section": "label",
    "group": "label",
    "picture-label": "label",
    "folio": "folio",
    # The furniture's roles (page kit §5). A display line is a title, a small label is a
    # label, and the words a reader reads are body: the reader picks its face from this.
    "statement": "title",
    "end-line": "title",
    "end-line-band": "title",
    "end-name": "title",
    "cover-title": "title",
    "cover-line-title": "heading",
    "contents-title": "heading",
    "plabel": "heading",
    "pairing-title": "heading",
    "end-count": "deck",
    "up-label": "label",
    "row-title": "body",
    "row-meta": "label",
    # The news cell's own three roles (round 4): a display headline, a muted summary, and the
    # foot. A new role named here keeps its part in ink only because the row says so: an
    # unknown role is body (`UNKNOWN_ROLE`), so a headline can never become gold furniture.
    "cell-title": "title",
    "row-summary": "body",
    "cover-big-title": "title",
    "cover-quiet-phone": "title",
    "cover-quiet-title": "title",
    "note": "body",
    "note-number": "credit",
    "setby": "credit",
    "numbers-label": "label",
    "numbers-value": "body",
    "pairing-meta": "label",
    # The furniture's remaining roles (round 5). Each of these read the fallback until the
    # fallback stopped being gold: a role this table does not state is body now, so every role
    # the style prints states its own row. These nine print as the accent because that is what
    # they drew before this table read them (a stated gold, not a silent one); a role that
    # should read as ink moves here, one line at a time.
    "cover-date": "label",
    "cover-briefing-row": "label",
    "cover-contents-row": "label",
    "head-section": "label",
    "head-label": "label",
    "contents-number": "label",
    "contents-deck": "label",
    "contents-page": "label",
    "code": "label",
    # Direction5's breather (r11 merge): the pull-quote the rest page sets large is the
    # article's own words, so it reads as body and draws ink. Stated here because
    # `test_no_editorial_copy_prints_in_the_furniture_colour` resolves a role this table
    # does not name as a label, and a label draws the furniture's gold.
    "breather-quote": "body",
    "breather-by": "credit",
}

#: What a type role this table does not know prints as: the words a block sets are read, so
#: they draw ink. Never `label` — a label draws the accent, and furniture is not editorial.
UNKNOWN_ROLE: PrimitiveRole = "body"

#: The smallest a vertical run may step down to before the page states its limit: the
#: native spine still reads at 6.5 px (the poster study's own floor).
VERTICAL_FLOOR_PX = 6.5

#: The palette slot a part draws in when the style names none (page kit §6).
#:
#: Every role `PrimitiveRole` states has a row: a role this table has not learned raised a
#: `KeyError` on the first shape that printed one (the phone sheet's `numeral`). A display
#: numeral is type, so it draws ink like the title it numbers; a shape that wants it chalk
#: states its own tone, and a stated tone always wins.
TONE_BY_ROLE: dict[PrimitiveRole, Tone] = {
    "label": "accent",
    "note": "accent",
    "marks": "accent",
    "title": "ink",
    "heading": "ink",
    "credit": "ink",
    "deck": "ink",
    "body": "ink",
    "masthead": "ink",
    "numeral": "ink",
    "ground": "stock",
    "picture": "ink",
    "rule": "ink",
    "row": "ink",
    "folio": "ink",
}

#: The slots a block's text may name, as one flat mapping, so a typo cannot print.
Slots = Mapping[str, str | Keyed]

#: A page shape's scope: the words and the picture the i-th entry prints.
EntryScope = Callable[[int], tuple[Slots, Picture | None]]
#: A repeat cell's scope: the same, plus the crop focal, chosen for the cell's own box.
CellScope = Callable[
    [int, tuple[int, int, int, int]],
    tuple[Slots, Picture | None, tuple[float, float] | None],
]


#: The four trim edges a part may claim (page head, foot, left and right).
BleedEdge = Literal["head", "foot", "left", "right", "outer"]


@dataclass(frozen=True)
class Part:
    """One measured part of a block, where it sits in the block, and the space above it."""

    type: PartType
    role: PrimitiveRole
    tone: Tone
    cut: str
    size_px: float
    line_px: float
    w_px: int
    height_px: int
    caps: bool = False
    """Whether this part is set as capitals. The words are already capitals: the reader
    draws what the plan states and re-cases nothing (page plan §2.1, `TypeSpec.caps`)."""
    vertical: bool = False
    """Whether the part is a vertical run of one glyph per line. A horizontal part's box is
    the measure it stands in, so the reader aligns its lines (`align`); a vertical run's box
    is its widest glyph, so the layout must stand it at the edge it names."""
    tracking_px: float | None = None
    """The gap this part is drawn with after each character; its lines are measured with it,
    so a tracked label fits its column (`TypeSpec.tracking_px`)."""
    initial_lines: int | None = None
    initial_text: str | None = None
    """The drop cap's letter, carved out of `lines`: its own box, never a floated first glyph."""
    initial_w_px: int | None = None
    """The cap's measured width at its drawn size, so the first lines clear it."""
    initial_font_px: float | None = None
    """The cap's drawn size: sized by the face's cap-height metric so its ink spans the lines."""
    """The lines the first letter occupies: a type role's measured reservation."""
    group_id: str | None = None
    """The one mass this part belongs to, so an effect cannot rename its group."""
    glue_px: int = 0
    x_px: int = 0
    y_px: int = 0
    lines: tuple[TextLine, ...] = ()
    alt: str | None = None
    src: str | None = None
    play: bool = False
    badge: str | None = None
    picture_item_id: str | None = None
    picture: Picture | None = None
    """The picture this part prints, so the page can sample its ground under the type.

    A repeat cell prints its own art; the page's contrast rule must measure the cells'
    own tones, not one region-level picture (the L2.6 bands were all measured on one).
    """
    focal: tuple[float, float] | None = None
    """The crop's focal share, when a `pick` chose this part's art (the reader's
    `background-position`). It rides the part so a repeat cell keeps its own crop."""
    finding: Reason | None = None
    """A limit this part met while it was measured (a word cut at the measure): the page
    that prints the part records it, so a broken word is explained and never refused."""
    glyphs: tuple[Reason, ...] = ()
    """Characters this part had to substitute, one reason each: the edition merges them into
    one `typeset.glyph_missing` reason with every codepoint and its count."""
    bleed: tuple[BleedEdge, ...] = ()
    """The trim edges this part's box runs out to (`write.claim_bleed`): the named edge moves to
    the page's edge and the opposite edge stays where the block measured it. Style data and
    forms state it; the pour and the page writer do the geometry, so no builder restates a
    margin. `outer` is the edge of the page the part's column stands against: the writer resolves
    it per column (a jut leaves its column by the margin beside it)."""
    grow_to_px: int | None = None
    """The widest this picture may be drawn (§7.5 step 2, §5a): a head's picture grows into
    the room its page leaves, up to the kind's `grow` and the slot's own ceiling."""
    picture_scale: PictureScale | None = None
    """The scale fact this picture earns, written on the plan so nobody re-measures it."""
    picture_rendition: PictureRendition | None = None
    """The rendition this picture was printed from, and the box it had to hold (YT1)."""
    marks_filled: int | None = None
    marks_of: int | None = None
    """A marks part's counts: which episode of its series this is, and how long the series is
    (§5, "previously"). The reader draws that many filled marks and the rest open."""
    line_ids: tuple[str, ...] = ()
    """The item each row this part prints belongs to: a pairing's row names the paired item,
    so a reader can open it (a page plan primitive carries one id, the row's)."""
    item_id: str | None = None
    open_item_id: str | None = None
    """The item a press on this part opens, when the part opens one (a story's title)."""
    group_id: str | None = None
    note_n: int | None = None
    """What this part prints, when it prints something a page must name and it stands in a
    head: a block that is a spanning head names its item once, as a column item does."""
    align: Literal["left", "right"] = "left"
    """Which edge of its box this text part stands against (§7.1): the style's own choice,
    the mockup's right-hand column in a rundown row."""
    anchor: Literal["top", "fill"] = "fill"
    """Where a ground picture hangs in its box (a whole plate under the box's head, or the
    crop filling the box): the style's own choice, never the reader's guess."""
    numbers: tuple[LedgerNumber, ...] = ()
    """The ledger numbers this part prints, each with its key (ADR amendment 10 §1): the
    builder formatted the value and the key together, so no one re-parses the words."""
    entry: int = 0
    """Which entry of the block's list this part prints (a page shape's `entry: 1` row):
    the mark a shape resolves a group or an item id from, so a two-show page names each."""
    source: StylePrimitive | None = None
    """The row that drew this part. A page shape compiles each part's effects from its own
    row (bleed, edges, the numeral's fill), so the caller never guesses which row a part
    came from. It is not on the plan: the plan states the compiled fields."""
    drawn: Drawn | None = None
    """The marks this part draws, measured here: a shape row's geometry (a stated mark or a
    data series expanded), and the clip its picture's offers resolved to. None for a part
    that draws no new ink. The plan states these; the reader resolves nothing."""


@dataclass(frozen=True)
class BlockContext:
    """What a block may print: the words, the item, and the rows a list part holds."""

    values: Slots = field(default_factory=dict)
    item: ItemFacts | None = None
    rows: Sequence[str | Keyed] = ()
    open: bool = False
    """The block opens its column: its top rule and the space above it are dropped (§7.3)."""
    picture: Picture | None = None
    """The picture this block prints, when it is not the item's own: a body's inline image."""
    type_scale: TypeScale = field(default_factory=TypeScale)
    """The frame's type factors: a phone sets the text faces and the display faces smaller."""
    picture_stated: bool = False
    """Whether `picture` is the whole truth: a block told to print no picture prints none."""
    scale: float = 0.0
    """The edition-wide scale this render is drawn at (§7.5 step 3); 0 is as drawn."""
    omit_empty_deck_gap: bool = False
    """The lead's optional deck is absent rather than an empty element."""
    box_h_px: int = 0
    """The height of the box this render stands in (a page shape's row), 0 when unknown."""
    board_preset: str | None = None
    """The shelf this page's Look asks for (ADR-0134 §1.5.1), a name from `board_presets`.

    The Look is the reader's theme, so this is how a theme chooses its boards. A block that names
    its own preset still wins: it is answering for its own page.
    """
    frame_id: str = "a4"
    """Which frame this render draws: a row's frame cells (padding, glue) resolve on it."""
    entry_count: int = 0
    """How many items a `repeat` walks: the page's entries, or one item's rows."""
    entry_index: int = 0
    """Which entry this subtree prints: set by the row that states `entry: N`."""
    focal: tuple[float, float] | None = None
    """The crop focal the page's `pick` chose for the art this subtree prints."""
    hold_w_px: int = 0
    """The widest this subtree's art may draw: its crop's own source pixels, when the
    crop cannot fill the box at 1:1 (the art-led fallback, docs §13)."""
    hold_h_px: int = 0
    """The tallest this subtree's art may draw, for the same reason."""
    entry_scope: EntryScope | None = None
    cell_scope: CellScope | None = None
    """A repeat cell's own words, picture and focal, chosen for the cell's box."""
    picture_span_px: int | None = None
    """The measure a wide opener's picture spans, stated by its style row.

    A wide honest picture spans both columns of a main's opener (§13, "A picture is part of
    the composition"); a picture too small to span is not in the opener at all. None keeps
    the block's own slot.
    """
    """A page shape's words and picture for the i-th entry: a row states `entry: 1` and
    the subtree it holds prints that show, with no mode or slot flag."""


#: What a slot looks like in a block's text: a lower-case name, its parts joined by dots. A
#: block's words are not only slots - a code snippet's `{}` or a JSON body's braces are the
#: source's own characters and must print as they are.
SLOT = re.compile(r"\{[a-z][a-z0-9_.]*\}")


def fill(
    text: str,
    slots: Slots,
    findings: list[Reason] | None = None,
    numbers: list[LedgerNumber] | None = None,
) -> str:
    """Replace `{slot}` in a block's text; an unfilled slot prints nothing and is recorded.

    A style and its facts can disagree - a template names a slot the caller does not pass - and
    refusing the edition over one slot loses the whole paper. The words print, the slot is
    dropped, and `findings` (when the caller collects them) gets a structured reason naming it,
    the way `break_lines` reports a word cut at the measure.

    A slot whose value is a `Keyed` also contributes the ledger numbers it states, so the
    part that prints the words carries the key without a later pass parsing it back out.
    """
    filled = text
    for name, value in slots.items():
        placeholder = "{" + name + "}"
        if isinstance(value, Keyed):
            if placeholder in filled and numbers is not None:
                numbers.extend(value.numbers)
            filled = filled.replace(placeholder, value.text)
            continue
        filled = filled.replace(placeholder, value)
    for match in SLOT.finditer(filled):
        if findings is not None:
            findings.append(
                Reason(
                    kind="limit",
                    code="fit.block_slot_unfilled",
                    params={"slot": match.group(0)[1:-1]},
                )
            )
        filled = filled.replace(match.group(0), "")
    if "{" not in text:
        return " ".join(filled.split())
    return " ".join(filled.split())


def leaf(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    glue: int,
    findings: list[Reason],
) -> Part | None:
    """One part that draws something, measured at `w_px`; its place is set by `_place`."""
    if primitive.type == "shape":
        return _shape(style, primitive, ctx, w_px, glue, findings)
    if primitive.type == "picture":
        picture = _picture(style, primitive, ctx, w_px, glue)
        return picture if picture is None else _with_clip(style, primitive, ctx, picture, findings)
    if primitive.type == "rule":
        return Part("rule", "rule", "ink", "", 0, 0, w_px, 1, glue_px=glue)
    if primitive.type == "marks":
        filled, of = marks(ctx)
        drawn = marks_width(of)
        return Part(
            "marks",
            "marks",
            "accent",
            "",
            0,
            0,
            min(w_px, drawn) if drawn else w_px,
            12,
            glue_px=glue,
            marks_filled=filled,
            marks_of=of,
        )
    if primitive.type == "rows":
        return _rows(style, primitive, ctx, w_px, glue, cuts)
    if primitive.type != "text":
        raise FlowError(f"a block may not print a `{primitive.type}` part")
    text = _text(style, primitive, ctx, w_px, cuts, glue, findings)
    return text if text is None else _with_clip(style, primitive, ctx, text, findings)


def _shape(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    glue: int,
    findings: list[Reason],
) -> Part | None:
    """One shape part: its own marks or a data series, measured in its box.

    The height is the row's `aspect` of its width (a square vinyl states 1.0); a shape fills or
    strokes in the row's tone. A series with no values in the item draws nothing and states no
    part: an empty chart is not a chart.
    """
    height = max(1, round(w_px * (primitive.aspect or 1.0)))
    tone = primitive.tone or DEFAULT_TONE
    marks = (
        tuple(primitive.shape)
        if primitive.shape
        else expand_series(primitive.series, ctx.item, w_px, height, tone)
        if primitive.series is not None
        else ()
    )
    if not marks:
        return None
    part = Part(
        "shape",
        "ground",
        tone,
        "",
        0,
        0,
        w_px,
        height,
        glue_px=glue,
        drawn=Drawn(shape=marks),
    )
    return _with_clip(style, primitive, ctx, part, findings)


def _with_clip(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    part: Part,
    findings: list[Reason],
) -> Part:
    """Resolve the row's clip against the picture's own offers, and state a refusal."""
    # A layer child resolves its own picture (`part.picture`); the block context is the fallback.
    # **A move states its own ink** (ADR-0121: choices are data). A block row may name a clip,
    # and a picture's own move may too — `pictures.json`'s `on_paper` asks for the cut-out its
    # words always meant. The move's clip is read only when the block states none, so a row that
    # names a clip still wins, and every existing page prints exactly as it did.
    stated = primitive.clip
    if stated is None and part.picture_scale is not None and part.picture_scale.clip:
        stated = ClipRow(by=part.picture_scale.clip)
    clip, refusal = clip_of(stated, part.picture or ctx.picture, part.w_px, style)
    if refusal is not None:
        findings.append(refusal)
        part = replace(part, finding=part.finding or refusal)
    if clip is None and part.drawn is None:
        return part
    drawn = part.drawn or Drawn()
    return replace(part, drawn=replace(drawn, clip=clip) if clip is not None else drawn)


def _text_role(primitive: StylePrimitive, ctx: BlockContext) -> PrimitiveRole:
    """A real item's title slot stays a headline regardless of its type treatment."""
    if (
        ctx.item is not None
        and primitive.text == "{item.title}"
        and ctx.values.get("item.title") == ctx.item.title
    ):
        return "title"
    return ROLE_BY_TYPE.get(primitive.style or "body", UNKNOWN_ROLE)


def _text(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    glue: int,
    sink: list[Reason],
) -> Part | None:
    role_name = primitive.style or "body"
    base = style.types.get(role_name)
    if base is None:
        raise FlowError(f"the style has no type role `{role_name}`")
    # The frame's own cell for the role (the token sheet's device column), else the style's.
    spec = ctx.type_scale.spec(role_name, base)
    font = style.fonts[spec.cut]
    cut_id = font.metrics_id
    limits: list[Reason] = []
    numbers: list[LedgerNumber] = []
    words = fill(primitive.text or "", ctx.values, findings=limits, numbers=numbers)
    sink.extend(limits)
    if not words:
        return None
    factor = ctx.type_scale.of(font.family)
    # A half pixel is real type (the sheet's 10.5 label, 13.5 byline), and Python's round()
    # is a banker's round: round(10.5) is 10, which put a label under the furniture floor.
    size_px = _half_up(spec.size_px * factor)
    line_px = int(_half_up(spec.line_px * factor))
    # Small caps are capitals at the stated size: the face ships no small-cap cut, and the
    # reader draws the plan's words as it gets them (plan §8.0, the owner's decision).
    if spec.caps:
        words = words.upper()
    tracking = spec.tracking_px or 0.0
    if primitive.writing_mode == "vertical":
        return _vertical(
            primitive,
            words,
            cuts[cut_id],
            cut_id,
            size_px,
            line_px,
            tracking,
            spec,
            ctx,
            glue,
            sink,
        )
    if spec.sizes:
        # A display row states its own ladder (r7's marquee title); it is a choice by data, and
        # the measure law still holds: the ladder picks a size, and a piece the measure cannot
        # hold steps that size down before a single line is broken. Breaking first and stepping
        # after left "Apoth ecary" in a band title (the anime desk's own test).
        piece_px = widest_piece_px(words, cuts[cut_id], size_px, tracking)
        if piece_px > w_px > 0:
            size_px = fit_lines(
                words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
            )[0]
        lines = break_lines(
            words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
        )
    else:
        # **A word is never cut** (the measure law). The size comes from the style and the
        # measure from the block; nothing compared them, so a 44 px head in a 141 px column set
        # "Verstapp/en" and "Cal/ifornia". `fit_lines` returns the size *and* the lines it set,
        # so the height this block reports below is counted from the type it will really print —
        # stepping the size after the height was counted is what made a page unsettable twice.
        #
        # `line_px` is deliberately left at the style's leading: the type steps down inside the
        # leading the designer set, which is a smaller head on the same rhythm, never a new one.
        size_px, lines = fit_lines(
            words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
        )
    if spec.sizes and spec.lines is not None:
        # A display row's fit ladder (r7's marquee title): the first size whose words fit
        # the cap at this measure wins, so the title steps down instead of being cut.
        for trial in spec.sizes:
            candidate = _half_up(trial * factor)
            if candidate == size_px:
                continue
            # A rung may not win by cutting a word: `break_lines` obeys the measure, so a
            # too-big candidate "fits" the line cap only by splitting "Apothecary" in two.
            # The ladder is a *smaller* head on the same rhythm, never a broken word.
            if not fits_unbroken(words, cuts[cut_id], candidate, w_px, tracking):
                continue
            measured = break_lines(
                words, cuts[cut_id], candidate, w_px, tracking_px=tracking, findings=[]
            )
            if len(measured) <= spec.lines:
                size_px = candidate
                line_px = int(_half_up(candidate + (spec.line_px - spec.size_px)))
                lines = measured
                break
    initial_text: str | None = None
    initial_w_px: int | None = None
    initial_font_px: float | None = None
    indents = [0] * len(lines)
    if spec.initial_lines is not None and lines:
        cap_font = _initial_font_px(cuts[cut_id], line_px, size_px, spec.initial_lines)
        lines, initial_text, initial_w_px, head = _reserve_initial(
            lines, words, cuts[cut_id], size_px, tracking, w_px, spec.initial_lines, cap_font
        )
        initial_font_px = cap_font
        gap = math.ceil(size_px / 2)
        indents = [
            initial_w_px + gap if initial_w_px is not None and index < head else 0
            for index in range(len(lines))
        ]
    role = _text_role(primitive, ctx)
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        initial_lines=spec.initial_lines,
        initial_text=initial_text,
        initial_w_px=initial_w_px,
        initial_font_px=initial_font_px,
        group_id=primitive.group,
        w_px=w_px,
        height_px=(
            len(lines) * line_px
            if spec.box_pad_px is None
            else int(_half_up(len(lines) * size_px + spec.box_pad_px))
        ),
        glue_px=glue,
        align=primitive.align,
        lines=tuple(
            TextLine(text=line.text, width_px=_up(line.width_px), indent_px=indents[number])
            for number, line in enumerate(lines)
        ),
        finding=next((one for one in limits if one.code != GLYPH_MISSING), None),
        glyphs=tuple(one for one in limits if one.code == GLYPH_MISSING),
        numbers=_distinct(numbers),
    )


def _vertical(
    primitive: StylePrimitive,
    words: str,
    cut: Cut,
    cut_id: str,
    size_px: float,
    line_px: int,
    tracking: float,
    spec: TypeSpec,
    ctx: BlockContext,
    glue: int,
    sink: list[Reason],
) -> Part | None:
    """A text part set down the box: one glyph per line, fitted to the room it stands in.

    A vertical title is a spine, not a wrapped sentence: every glyph takes its own line, so
    the part's height is its length and its width is its widest glyph. The size steps down
    until the column fits the box it was given, and the reason states the room it could not
    hold. No reader change: a line is already one block span, so the reader draws the lines
    the composer measured (§8.0, the plan is measured).
    """
    glyphs = [char for char in words if not char.isspace()]
    if not glyphs:
        # A spine whose fact is absent prints no text and states the absence: a romanised
        # title standing in for a native one would be a claim the facts do not hold.
        sink.append(
            Reason(
                kind="facts",
                code="native.absent",
                params={"series_id": str(ctx.values.get("entry.series_id", ""))},
            )
        )
        return None
    room = ctx.box_h_px
    while room and len(glyphs) * line_px > room and size_px > VERTICAL_FLOOR_PX:
        step = max(VERTICAL_FLOOR_PX, size_px - 0.5)
        line_px = max(1, int(_half_up(line_px * step / size_px)))
        size_px = step
    if room and len(glyphs) * line_px > room:
        sink.append(
            Reason(
                kind="limit",
                code="typeset.vertical_overflow",
                params={"glyphs": len(glyphs), "room_px": room, "line_px": line_px},
            )
        )
    widths = [_up(width_px(char, cut, size_px) + tracking) for char in glyphs]
    role = _text_role(primitive, ctx)
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        group_id=primitive.group,
        w_px=max(widths),
        height_px=len(glyphs) * line_px,
        glue_px=glue,
        align=primitive.align,
        vertical=True,
        lines=tuple(
            TextLine(text=char, width_px=width) for char, width in zip(glyphs, widths, strict=True)
        ),
    )


#: The cap ratio a table that states none is measured with: the house body face's own
#: (Newsreader 1340/2000). A table read from a file states `cap_height`; this is only the
#: last resort for a table generated before the metric existed.
FALLBACK_CAP_RATIO = 0.67


def _initial_font_px(cut: Cut, line_px: int, size_px: float, initial_lines: int) -> float:
    """The cap's drawn size: its ink spans the lines, by the face's own cap-height metric.

    A drop cap is a typographer's measure, not `size * lines`: the ink is `cap_ratio * font`
    tall, and it must reach from line 1's cap height to line N's baseline, which is
    `(N - 1) * line_px + cap_ratio * size` below the ink's top. Solving for the font gives
    this; no literal ratio is assumed when the cut states its own (NR1d item 0b).
    """
    ratio = cut.cap_ratio or FALLBACK_CAP_RATIO
    return round(((initial_lines - 1) * line_px + ratio * size_px) / ratio, 2)


def _reserve_initial(
    lines: list[Line],
    words: str,
    cut: Cut,
    size_px: float,
    tracking_px: float,
    w_px: int,
    initial_lines: int,
    cap_font_px: float,
) -> tuple[list[Line], str | None, int | None, int]:
    """The drop cap and the lines beside it: its own box, and the first lines clear of it.

    The cap is carved out of the words and measured at its drawn size; the first
    `initial_lines` lines break at the narrower measure and state the cap's width as their
    indent, so no glyph of the cap can touch body ink. The rest of the paragraph keeps the
    column's full measure. Returns the lines, the cap's letter and measured width, and how
    many lines stand beside it.
    """
    initial = words[0]
    rest = words[1:].lstrip()
    if not rest:
        return lines, None, None, 0
    cap_px = math.ceil(width_px(initial, cut, cap_font_px) + tracking_px * len(initial))
    room = max(1, w_px - cap_px - math.ceil(size_px / 2))
    narrow = break_lines(rest, cut, size_px, room, tracking_px=tracking_px, findings=[])
    head = narrow[:initial_lines]
    tail_words = " ".join(one.text for one in narrow[initial_lines:])
    if not tail_words:
        return list(head), initial, cap_px, len(head)
    tail = break_lines(tail_words, cut, size_px, w_px, tracking_px=tracking_px, findings=[])
    return [*head, *tail], initial, cap_px, len(head)


def _half_up(value: float) -> float:
    """The nearest half pixel, rounding .5 up: the sheet states 10.5 and 13.5, and they stay."""
    return math.floor(value * 2 + 0.5) / 2


def _rows(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    glue: int,
    cuts: Mapping[str, Cut],
) -> Part | None:
    """A list part: one line a row, in the style's row role (page kit §5, a list).

    A row is drawn, not set: it keeps its own line, so it is not broken here. It is still
    *substituted* here, because the reader draws what this part says — a row with a glyph the
    face lacks would print as a box otherwise (the owner's rule, 16 November).
    """
    role_name = primitive.style or "body"
    base = style.types.get(role_name) or style.types["body"]
    spec = ctx.type_scale.spec(role_name, base)
    cut_id = style.fonts[spec.cut].metrics_id
    missing: Counter[str] = Counter()
    lines: list[TextLine] = []
    numbers: list[LedgerNumber] = []
    for row in ctx.rows:
        if isinstance(row, Keyed):
            text = row.text
            numbers.extend(row.numbers)
        else:
            text = row
        drawn, gone = drawable(text, cuts[cut_id])
        missing.update(gone)
        # A row keeps its own line, so it is not broken here; its width is still stated, so
        # the plan tells the truth when a composed row runs past the measure (the reader
        # would clip it otherwise, and the composer could not know: DK0392's r4 finding).
        lines.append(
            TextLine(text=drawn, width_px=_up(width_px(drawn, cuts[cut_id], spec.size_px)))
        )
    if not lines:
        return None
    return Part(
        type="rows",
        role="row",
        tone=primitive.tone or "ink",
        cut=cut_id,
        size_px=float(spec.size_px),
        line_px=int(spec.line_px),
        w_px=w_px,
        height_px=len(lines) * int(spec.line_px),
        glue_px=glue,
        lines=tuple(lines),
        glyphs=(glyph_reason(missing),) if missing else (),
        numbers=_distinct(numbers),
    )


def _distinct(numbers: list[LedgerNumber]) -> tuple[LedgerNumber, ...]:
    """One entry per key: a block that names the same figure twice keys it once."""
    kept: dict[str, LedgerNumber] = {}
    for number in numbers:
        kept.setdefault(number.key, number)
    return tuple(kept.values())


def marks(ctx: BlockContext) -> tuple[int | None, int | None]:
    """A marks part's counts, from the item it prints: the episode, and how many there are.

    The row says where the episode stands in its series (§5, "previously"), so it is drawn
    only for an item that has both numbers and a position inside them; a row of marks with
    no episode to fill would say nothing.
    """
    item = ctx.item
    if item is None or item.episode is None or item.of is None:
        return None, None
    if not 1 <= item.episode <= item.of:
        return None, None
    return item.episode, item.of


def _up(width: float) -> int:
    """A measured width, rounded up: the box a line occupies (interface item 5)."""
    whole = int(width)
    return whole if whole == width else whole + 1
