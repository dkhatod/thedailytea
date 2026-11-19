"""A style block, rendered: its tree of primitives, filled with one item's words, measured.

Plan §2.4: the procedure is code, its blocks are data. This module is the procedure's
smallest half — it walks a `Block`'s tree, fills the `{slot}` text from a `BlockContext`,
measures each part at the width it is given, and returns the parts a column or a page can
place. It decides no size, no colour and no spacing: the type roles, the palette slots and
the `glue` before each part all come from the style.

The height table in `docs/mockups/curated-edition/block-heights-static.json` is this
module's oracle: a block's rendered height is the browser's drawn height, within a pixel.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from app.curated.contracts.common import Reason, Tone
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.page_plan import PrimitiveRole, TextLine
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import GLYPH_MISSING, Cut, break_lines, drawable, glyph_reason, width_px

from .errors import FlowError

#: What one measured part of a block is.
PartType = Literal["text", "picture", "rule", "marks", "rows"]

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
    "feature-title": "title",
    "band-title": "title",
    "heading": "heading",
    "meta": "credit",
    "deck": "deck",
    "body": "body",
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
    "cover-big-title": "title", "cover-quiet-phone": "title",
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
}

#: What a type role this table does not know prints as: the words a block sets are read, so
#: they draw ink. Never `label` — a label draws the accent, and furniture is not editorial.
UNKNOWN_ROLE: PrimitiveRole = "body"

#: The palette slot a part draws in when the style names none (page kit §6).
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
    "picture": "ink",
    "rule": "ink",
    "row": "ink",
    "folio": "ink",
}

#: The slots a block's text may name, as one flat mapping, so a typo cannot print.
Slots = Mapping[str, str]

#: A width no line reaches, so a flow child is measured at the width of its own words.
_NATURAL_PX = 10_000

#: A marks part's drawing: a square for each episode and the space between two of them. The
#: reader draws the same numbers (`Primitive.svelte`, `.curated-mark`), and the plan states
#: the row's natural width so a row can give it exactly that much.
MARKS_PX = 12
MARKS_GAP_PX = 6


def marks_width(of: int | None) -> int:
    """The width a row of `of` marks draws: the squares and the spaces between them."""
    if not of or of < 1:
        return 0
    return MARKS_PX * of + MARKS_GAP_PX * (of - 1)


@dataclass(frozen=True)
class Part:
    """One measured part of a block, where it sits in the block, and the space above it."""

    type: PartType
    role: PrimitiveRole
    tone: Tone
    cut: str
    size_px: int
    line_px: int
    w_px: int
    height_px: int
    caps: bool = False
    """Whether this part is set as capitals. The words are already capitals: the reader
    draws what the plan states and re-cases nothing (page plan §2.1, `TypeSpec.caps`)."""
    tracking_px: float | None = None
    """The gap this part is drawn with after each character; its lines are measured with it,
    so a tracked label fits its column (`TypeSpec.tracking_px`)."""
    glue_px: int = 0
    x_px: int = 0
    y_px: int = 0
    lines: tuple[TextLine, ...] = ()
    alt: str | None = None
    src: str | None = None
    play: bool = False
    badge: str | None = None
    picture_item_id: str | None = None
    finding: Reason | None = None
    """A limit this part met while it was measured (a word cut at the measure): the page
    that prints the part records it, so a broken word is explained and never refused."""
    glyphs: tuple[Reason, ...] = ()
    """Characters this part had to substitute, one reason each: the edition merges them into
    one `typeset.glyph_missing` reason with every codepoint and its count."""
    grow_to_px: int | None = None
    """The widest this picture may be drawn (§7.5 step 2, §5a): a head's picture grows into
    the room its page leaves, up to the kind's `grow` and the slot's own ceiling."""
    marks_filled: int | None = None
    marks_of: int | None = None
    """A marks part's counts: which episode of its series this is, and how long the series is
    (§5, "previously"). The reader draws that many filled marks and the rest open."""
    line_ids: tuple[str, ...] = ()
    """The item each row this part prints belongs to: a pairing's row names the paired item,
    so a reader can open it (a page plan primitive carries one id, the row's)."""
    item_id: str | None = None
    group_id: str | None = None
    note_n: int | None = None
    """What this part prints, when it prints something a page must name and it stands in a
    head: a block that is a spanning head names its item once, as a column item does."""
    align: Literal["left", "right"] = "left"
    """Which edge of its box this text part stands against (§7.1): the style's own choice,
    the mockup's right-hand column in a rundown row."""


@dataclass(frozen=True)
class BlockContext:
    """What a block may print: the words, the item, and the rows a list part holds."""

    values: Slots = field(default_factory=dict)
    item: ItemFacts | None = None
    rows: Sequence[str] = ()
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


def render(
    style: Style, block_name: str, ctx: BlockContext, w_px: int, cuts: Mapping[str, Cut]
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row)."""
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    findings: list[Reason] = []
    parts, _ = _place(style, block.primitives, ctx, w_px, cuts, 0, 0, findings)
    if findings and not any(part.finding is not None for part in parts):
        # The part that could not fill its slot printed nothing (its words were all slots), so
        # the reason rides the block's first part: the page still says what it could not print.
        parts = [replace(parts[0], finding=findings[0]), *parts[1:]] if parts else parts
    return _opened(parts) if ctx.open else parts


def height_of(parts: Sequence[Part]) -> int:
    """A block's height: the deepest bottom any of its parts reaches."""
    return max((part.y_px + part.height_px for part in parts), default=0)


def leaves(primitives: Sequence[StylePrimitive]) -> Iterator[StylePrimitive]:
    """The primitives that draw something, in reading order, through stacks and rows."""
    for primitive in primitives:
        if primitive.type in ("stack", "row", "flow"):
            yield from leaves(primitive.children)
        else:
            yield primitive


#: What a slot looks like in a block's text: a lower-case name, its parts joined by dots. A
#: block's words are not only slots - a code snippet's `{}` or a JSON body's braces are the
#: source's own characters and must print as they are.
SLOT = re.compile(r"\{[a-z][a-z0-9_.]*\}")


def fill(text: str, slots: Slots, findings: list[Reason] | None = None) -> str:
    """Replace `{slot}` in a block's text; an unfilled slot prints nothing and is recorded.

    A style and its facts can disagree - a template names a slot the caller does not pass - and
    refusing the edition over one slot loses the whole paper. The words print, the slot is
    dropped, and `findings` (when the caller collects them) gets a structured reason naming it,
    the way `break_lines` reports a word cut at the measure.
    """
    filled = text
    for name, value in slots.items():
        filled = filled.replace("{" + name + "}", value)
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


def _place(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """Lay a run of primitives out at (x, y): its parts, and the height it advances.

    A stack puts each child under the one before it; a row puts them side by side on one
    line; a flow puts them side by side and starts a new line when the next one will not
    fit (page kit §5's pairing line). Each part's `y_px` is where it is drawn, so a page
    never has to re-derive the layout `height_of` already used.
    """
    out: list[Part] = []
    advance = 0
    for primitive in primitives:
        glue = _glue(primitive)
        top = y_px + advance + glue
        if primitive.type == "stack":
            parts, height = _place(style, primitive.children, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "row":
            parts, height = _row(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "flow":
            parts, height = _flow(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        else:
            part = _leaf(style, primitive, ctx, w_px, cuts, glue, findings)
            if part is None:
                # A part that printed nothing still states where the next one starts: the
                # glue is the space between its neighbours, not the part's own height. Keeping
                # it is what holds the style's 12 px under a column picture when the source
                # states no series (the owner's r9 pp14-15: picture bottom met the title at 0).
                advance += glue
                continue
            parts = [replace(part, x_px=x_px, y_px=top)]
            height = part.height_px
        out.extend(parts)
        advance += glue + height
    return out, advance


def _row(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A row's children stand side by side, each at the width its shares give it."""
    gap = primitive.gap_px or 0
    out: list[Part] = []
    tallest = 0
    cursor = x_px
    for child, width in zip(
        primitive.children, _widths(style, primitive, ctx, w_px, cuts), strict=True
    ):
        parts, height = _place(style, [child], ctx, width, cuts, cursor, y_px, findings)
        out.extend(parts)
        tallest = max(tallest, height)
        cursor += width + gap
    return out, tallest


def _flow(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A flow's children stand side by side and wrap: a pairing line's title, kind, length."""
    gap = primitive.gap_px or 0
    row_gap = primitive.row_gap_px or 0
    lines: list[list[Part]] = [[]]
    for child in primitive.children:
        part = _natural(style, child, ctx, cuts)
        if part is None:
            continue
        if part.w_px > w_px and child.type == "text":
            # A child whose words are wider than the flow wraps at the flow's width: measured
            # at that width it breaks into lines, and it stands on a line of its own. A pairing
            # title 349 px wide in a 306 px column is the case (the manager's review, round 12).
            wrapped = _leaf(style, child, ctx, w_px, cuts, 0, findings)
            if wrapped is None:
                continue
            if lines[-1]:
                lines.append([])
            lines[-1].append(replace(wrapped, w_px=w_px))
            lines.append([])
            continue
        filled = sum(one.w_px for one in lines[-1]) + gap * len(lines[-1])
        if lines[-1] and filled + gap + part.w_px > w_px:
            lines.append([part])
        else:
            lines[-1].append(part)
    out: list[Part] = []
    y = y_px
    for index, line in enumerate(lines):
        if index:
            y += row_gap
        cursor = x_px
        for part in line:
            # A flow child's box is the measure it stands in, not the natural width of its
            # words: a long span (a pairing's title) is 349 px of text in a 306 px column, and
            # the plan's box must not leave the paper (lane C's 275 px out).
            out.append(replace(part, x_px=cursor, y_px=y, w_px=min(part.w_px, w_px)))
            cursor += part.w_px + gap
        y += max((part.height_px for part in line), default=0)
    return out, y - y_px


def _widths(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
) -> list[int]:
    """Each child's width: its share, its own drawn width, or an equal part of the rest.

    A share of zero takes a part of what the fixed shares and the gaps leave, which is how a
    `1fr` column is written: `"shares": [20, 0]` is the note's number column and its words
    (page kit §5, the margin note). A child that is a picture states its width in the block -
    `flow.js`'s wide notice is `<w>px minmax(0, 1fr)` where `w` moves with the edition's
    scale - so a picture is drawn at its own slot's width and the words take what is left.
    """
    count = len(primitive.children)
    gap = primitive.gap_px or 0
    room = max(w_px - gap * (count - 1), 0)
    if primitive.shares is None:
        fixed = [
            _picture_width(style, child, ctx, room) if child.type == "picture" else 0
            for child in primitive.children
        ]
        if not any(fixed):
            return [room // count] * count
        # A row is a pair: two things beside each other share it, so a picture never takes
        # more than its half of the room the gap leaves. Art that wants more than its words
        # stands above them instead (a stack, as `flow.js`'s card draws wide art).
        sharing = sum(1 for width in fixed if not width)
        cap = room // (sharing + 1)
        fixed = [min(width, cap) for width in fixed]
        rest = max(room - sum(fixed), 0) // max(sharing, 1)
        return [width or rest for width in fixed]
    fitted = [
        _natural_width(style, child, ctx, cuts, room) if share == "fit" else 0
        for child, share in zip(primitive.children, primitive.shares, strict=True)
    ]
    fixed = sum(share for share in primitive.shares if share != "fit" and share != 0)
    flexible = sum(1 for share in primitive.shares if share == 0)
    rest = max(room - fixed - sum(fitted), 0) // max(flexible, 1)
    widths: list[int] = []
    for child, share in zip(primitive.children, primitive.shares, strict=True):
        if share == "fit":
            widths.append(_natural_width(style, child, ctx, cuts, room))
        elif share == 0:
            widths.append(rest)
        else:
            widths.append(share)
    return widths


def _natural_width(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    cuts: Mapping[str, Cut],
    room_px: int,
) -> int:
    """A child's own width, for a row's `fit` share: a picture's slot, a marks row's marks.

    A text child is measured at its own words (the width its longest line takes), which is
    what a row's `fit` asks for. Nothing is wider than the room the row has.
    """
    if primitive.type == "picture":
        return min(_picture_width(style, primitive, ctx, room_px), room_px)
    if primitive.type == "marks":
        _filled, of = _marks(ctx)
        return min(marks_width(of), room_px)
    part = _natural(style, primitive, ctx, cuts) if primitive.type == "text" else None
    if part is None:
        return 0
    return min(part.w_px, room_px)


def _natural(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, cuts: Mapping[str, Cut]
) -> Part | None:
    """One flow child, measured on no line at all: its own width, from its own words."""
    if primitive.type not in ("text", "marks"):
        raise FlowError(f"a flow may hold text or marks, not a `{primitive.type}`")
    part = _leaf(style, primitive, ctx, _NATURAL_PX, cuts, 0, [])
    if part is None:
        return None
    return replace(part, w_px=max((line.width_px for line in part.lines), default=0))


def _opened(parts: Sequence[Part]) -> list[Part]:
    """A block that opens its column: drop its top rule and the space above it (§7.3)."""
    if not parts:
        return []
    top = min(part.y_px for part in parts)
    first = next(part for part in parts if part.y_px == top)
    if first.type == "rule":
        drop = first.y_px + first.height_px
        rest = [part for part in parts if part is not first]
    else:
        drop = first.glue_px
        rest = list(parts)
    return [replace(part, y_px=part.y_px - drop) for part in rest]


def _glue(primitive: StylePrimitive) -> int:
    """The space the style puts above a part."""
    return primitive.glue.ideal_px if primitive.glue is not None else 0


def _leaf(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    glue: int,
    findings: list[Reason],
) -> Part | None:
    """One part that draws something, measured at `w_px`; its place is set by `_place`."""
    if primitive.type == "picture":
        return _picture(style, primitive, ctx, w_px, glue)
    if primitive.type == "rule":
        return Part("rule", "rule", "ink", "", 0, 0, w_px, 1, glue_px=glue)
    if primitive.type == "marks":
        filled, of = _marks(ctx)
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
    return _text(style, primitive, ctx, w_px, cuts, glue, findings)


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
    spec = style.types.get(role_name)
    if spec is None:
        raise FlowError(f"the style has no type role `{role_name}`")
    font = style.fonts[spec.cut]
    cut_id = font.metrics_id
    limits: list[Reason] = []
    words = fill(primitive.text or "", ctx.values, findings=limits)
    sink.extend(limits)
    if not words:
        return None
    factor = ctx.type_scale.of(font.family)
    size_px = max(1, round(spec.size_px * factor))
    line_px = max(1, round(spec.line_px * factor))
    # Small caps are capitals at the stated size: the face ships no small-cap cut, and the
    # reader draws the plan's words as it gets them (plan §8.0, the owner's decision).
    if spec.caps:
        words = words.upper()
    lines = break_lines(
        words,
        cuts[cut_id],
        size_px,
        w_px,
        tracking_px=spec.tracking_px or 0.0,
        findings=limits,
    )
    role = ROLE_BY_TYPE.get(role_name, UNKNOWN_ROLE)
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        w_px=w_px,
        height_px=len(lines) * line_px,
        glue_px=glue,
        align=primitive.align,
        lines=tuple(TextLine(text=line.text, width_px=_up(line.width_px)) for line in lines),
        finding=next((one for one in limits if one.code != GLYPH_MISSING), None),
        glyphs=tuple(one for one in limits if one.code == GLYPH_MISSING),
    )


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
    spec = style.types.get(primitive.style or "body") or style.types["body"]
    cut_id = style.fonts[spec.cut].metrics_id
    missing: Counter[str] = Counter()
    lines: list[TextLine] = []
    for row in ctx.rows:
        drawn, gone = drawable(row, cuts[cut_id])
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
        size_px=spec.size_px,
        line_px=spec.line_px,
        w_px=w_px,
        height_px=len(lines) * spec.line_px,
        glue_px=glue,
        lines=tuple(lines),
        glyphs=(glyph_reason(missing),) if missing else (),
    )


def _picture(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, w_px: int, glue: int
) -> Part | None:
    """A picture's box: the slot's width within the style's limits, at its own aspect.

    The edition's scale (§7.5 step 3) moves a picture that follows it by one step a setting,
    inside the slot's own limits. A picture the size of its column states `scale_step: 0`; a
    column picture that grew would be wider than the column it stands in.
    """
    picture = _context_picture(ctx)
    if picture is None or picture.missing or not (picture.url or "").strip():
        # Ingest stated that the file could not be fetched or was refused (DK0402's
        # `Picture.missing`), or the picture is a label and a colour with no file at all (a
        # fixture cover's placeholder). A frame that never fills is worse than the space: a
        # box drawn empty is a defect (plan §8.0, the owner's rule).
        return None
    width = _picture_width(style, primitive, ctx, w_px)
    shrink = _shrink(aspect_of(style, picture))
    if primitive.crop is not None:
        shrink *= 1 - primitive.crop
    return Part(
        type="picture",
        role="picture",
        tone=primitive.tone or "ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=round(width * shrink),
        glue_px=glue,
        alt=picture.label,
        src=picture.url,
        play=is_video(ctx.item),
        badge=length_label_of(ctx.item),
        picture_item_id=ctx.item.item_id if ctx.item is not None else None,
        grow_to_px=_grow_to(style, primitive, picture.kind, width),
    )


def is_video(item: ItemFacts | None) -> bool:
    """Whether an item is a video: its still takes a play mark and its length over it (§5).

    The owner's decisions of 16 November 2026 hang off this one fact (plan §8.0): a video lead's
    page is the cover, and a video's length prints once, over its still.
    """
    return item is not None and item.kind == "video"


def length_label_of(item: ItemFacts | None) -> str | None:
    """A still's length over it, as the paper writes it: `18:24`, or None.

    The value is the item's own length in minutes, because that is what the facts state; a
    style may print the words beside the title instead (`watch` does), and this is the badge
    a reader may draw over the picture.
    """
    if item is None or item.length is None:
        return None
    if item.length.unit != "watch":
        return None
    return f"{item.length.value} min"


def _context_picture(ctx: BlockContext) -> Picture | None:
    """The picture a block prints: the one its context states, or the item's own.

    A stated picture that is None means "none": the lead's opener is told it may not repeat
    the cover's picture, and a lead with one picture prints no art at all (§8.0).
    """
    if ctx.picture_stated:
        return ctx.picture
    return ctx.picture or (ctx.item.picture if ctx.item is not None else None)


def _grow_to(
    style: Style, primitive: StylePrimitive, kind: str | None, width: int
) -> int | None:
    """The widest a head's picture may become (§7.5 step 2, §5a): its kind's `grow`.

    `flow.js`'s `most = Math.min(ceiling, Math.round(base * GROW[kind]))`: the base is the
    slot's ideal width, the GROW row is the picture kind's (a photograph 1.15, key art 1.6),
    and the ceiling is the slot's own `max_px` (the lead 430, a feature notice 400). A
    picture the size of its column states `scale_step: 0` and never grows.
    """
    if primitive.scale_step == 0 or kind is None:
        return None
    stretch = style.stretch_for(kind)
    if stretch is None or stretch.column_fixed:
        return None
    base = primitive.ideal_px if primitive.ideal_px is not None else width
    ceiling = primitive.max_px if primitive.max_px is not None else base
    return max(min(ceiling, round(base * stretch.grow)), width)


def _picture_width(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, w_px: int
) -> int:
    """A picture's drawn width: its slot's, its ideal's, the style's limits and the scale.

    The width is the slot's, clamped by the block's `min_px`/`ideal_px`/`max_px`, moved by the
    edition's scale, and clamped to the slot again: a picture that the scale enlarges still
    stands inside the box the block gave it (page kit §5a, §7.1). Zero when nothing fills it.
    """
    picture = _context_picture(ctx)
    if picture is None:
        return 0
    width = min(w_px, primitive.max_px if primitive.max_px is not None else w_px)
    width = max(width, primitive.min_px or 0)
    if primitive.ideal_px is not None:
        width = min(width, primitive.ideal_px)
    width = _scaled(style, primitive, width, ctx.scale)
    return min(width, w_px)


def _scaled(style: Style, primitive: StylePrimitive, width: int, scale: float) -> int:
    """A picture's width at the edition's scale, inside the slot's own limits."""
    step = primitive.scale_step
    if step is None:
        step = style.picture_step()
    if step == 0 or scale == 0:
        return width
    scaled = round(width * (1 + step * scale))
    low = primitive.min_px or 0
    high = primitive.max_px if primitive.max_px is not None else width
    return max(low, min(scaled, high))


def _marks(ctx: BlockContext) -> tuple[int | None, int | None]:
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


def aspect_of(style: Style, picture: Picture) -> str:
    """A picture's shape: what its facts state, else its kind's style row (§5a).

    The facts state an aspect when the source did, and `px_w`/`px_h` when ingest measured the
    image; a picture that states neither takes the shape the style gives its kind, and a kind
    the style does not describe takes the row for an unstated picture. The engine never
    refuses a real day for an unsized picture (28 of 120 in the corpus have no size).
    """
    stated = picture.aspect
    if stated is None and picture.px_w and picture.px_h:
        stated = f"{picture.px_w}:{picture.px_h}"
    return style.aspect_for(picture.kind, stated)


def _shrink(aspect: str | None) -> float:
    """A shape's height over its width, from `"3:2"`. A picture without one is square."""
    if aspect is None:
        return 1.0
    across, down = (int(side) for side in aspect.split(":"))
    return down / across


def _up(width: float) -> int:
    """A measured width, rounded up: the box a line occupies (interface item 5)."""
    whole = int(width)
    return whole if whole == width else whole + 1
