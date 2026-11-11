"""Material and moves: what a story can support, and what each gesture draws.

Two rules live here.

- **The material is read first.** `profile()` records what a story can support, independently
  of any page. A move is admitted only when the material satisfies it, and a move that draws
  nothing leaves no reason behind.
- **A picture is an occurrence, not a URL.** Two source blocks can share a URL; choosing and
  recording by index is the only way the ledger can tell one occurrence from two.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from composition_workbench.directions import Item
from composition_workbench.image_repetition import image_identity
from composition_workbench.plan_format import Format
from composition_workbench.visions import (
    ASPECTS,
    _alt,
    _caption,
    _deck,
    _esc,
    _images,
    _title,
    display_lines,
)

# Which blocks print as story flow. A list is a block: it is part of the story.
PRINTABLE = ("paragraph", "quote", "heading", "list")

# The colour field prints a whole block or nothing. A field that quotes a fragment would
# record the block as printed while leaving most of it out of the edition.
FIELD_LIMIT = 320


def blocks_of(item: Item) -> list[dict]:
    """Every printable text block, in source order, with nothing removed."""
    return [
        block
        for block in item.body
        if block.get("kind") in PRINTABLE
        and (str(block.get("text") or "").strip() or block.get("items"))
    ]


def units_of(block: dict) -> int:
    """Printable units in one block: a list is as many rows as it prints.

    A list of twelve rows is not one line of type. Counting its rows lets the measure divide
    it across columns, and keeps a page from being judged "one block" when that block is
    taller than the sheet.
    """
    if block.get("kind") == "list":
        return max(1, len([row for row in block.get("items") or [] if str(row).strip()]))
    return 1


def block_text(block: dict) -> str:
    """The block's own words, with list rows joined. Used for eligibility, not for drawing."""
    if block.get("kind") == "list":
        return " ".join(str(row).strip() for row in block.get("items") or [])
    return str(block.get("text") or "").strip()


def fieldable_indices(item: Item, start: int = 1) -> list[int]:
    """Blocks the colour field can print whole, from `start` on.

    Index 0 is skipped by default: a field there would sit on the story's opening page
    beside the display and the plate, which is a different gesture, not this one.
    """
    blocks = blocks_of(item)
    return [index for index in range(start, len(blocks)) if fieldable(blocks[index])]


def fieldable(block: dict) -> bool:
    """Can this block print whole in a colour field? A list cannot, and long prose will not."""
    if block.get("kind") == "list":
        return False
    text = block_text(block)
    return 0 < len(text) <= FIELD_LIMIT


# --------------------------------------------------------------- material shape

#: An item is a *reference* when it is navigable by its own headings rather than read as prose:
#: a directory, a schedule, a listing. Block count is not the test — a 1,500-block essay is a
#: story, and a 200-block directory is not. Shape decides, and the composer says so.
REFERENCE_MIN_HEADINGS = 8
REFERENCE_HEADING_SHARE = 0.12


def is_reference(item: Item) -> bool:
    """Many source headings and no pictures: the item is read by looking things up."""
    blocks = blocks_of(item)
    if not blocks:
        return False
    headings = sum(1 for block in blocks if block.get("kind") == "heading")
    pictures = sum(1 for block in item.body if block.get("kind") == "image")
    return (
        headings >= REFERENCE_MIN_HEADINGS
        and headings / len(blocks) >= REFERENCE_HEADING_SHARE
        and pictures == 0
    )


def reference_entries(item: Item) -> tuple[list[str], list[dict]]:
    """The item's own headings, and the entry blocks that print under them."""
    headings = [
        str(block.get("text") or "").strip()
        for block in blocks_of(item)
        if block.get("kind") == "heading" and str(block.get("text") or "").strip()
    ]
    entries = [
        block
        for block in blocks_of(item)
        if block.get("kind") in {"paragraph", "list"}
    ]
    return headings, entries


# ------------------------------------------------------------------- material

@dataclass(frozen=True)
class Profile:
    item_id: str
    title: str
    blocks: int
    pictures: int
    landscape: int
    words: int
    has_deck: bool
    shape: str  # single | digest | quiet

    @property
    def can_plate(self) -> bool:
        return self.pictures >= 1

    @property
    def can_strip(self) -> bool:
        return self.pictures >= 2

    @property
    def can_turn(self) -> bool:
        return self.words >= 180


def profile(item: Item) -> Profile:
    body = list(item.body)
    pictures = [b for b in body if b.get("kind") == "image"]
    landscape = sum(
        1 for b in pictures if 1.2 <= ASPECTS.get(str(b.get("url")), 1.4) <= 2.6
    )
    words = sum(len(str(b.get("text") or "").split()) for b in body)
    lists = sum(1 for b in body if b.get("kind") == "list")
    shape = "quiet" if not pictures and words < 400 else "single"
    if lists >= 2 and words < 900:
        shape = "digest"
    return Profile(
        item_id=item.id,
        title=_title(item),
        blocks=len(blocks_of(item)),
        pictures=len(pictures),
        landscape=landscape,
        words=words,
        has_deck=bool(_deck(item)),
        shape=shape,
    )


# ---------------------------------------------------------------------- moves

@dataclass(frozen=True)
class MoveSpec:
    """A gesture and its *relative* parameters, with a reason for the decision it carries.

    A move whose fitness test fails prints nothing, so it leaves no reason behind: the
    renderer keeps a reason only when the move produced markup.
    """

    kind: str
    params: dict = field(default_factory=dict)
    reason: dict | None = None


@dataclass(frozen=True)
class Move:
    """A gesture with a fitness condition, a renderer, and a relative cost."""

    kind: str
    fits: Callable[[Profile], bool]
    render: Callable[[Item, dict, Format, set[int]], str]
    costs: float = 1.0


def _pick_index(item: Item, used: set[int], *, landscape: bool = False) -> int | None:
    """The next unused picture occurrence, preferring a landscape one.

    A repeated image identity prints at most once. The first available
    occurrence wins; layout does not alter the source body or its audit.
    """
    images = _images(item)
    identities = [image_identity(url) for url in images]
    used_identities = {identities[i] for i in used if i < len(identities)}
    counts = Counter(identities)
    for index, url in enumerate(images):
        if index in used:
            continue
        identity = identities[index]
        if counts[identity] > 1 or identity in used_identities:
            continue
        aspect = ASPECTS.get(url, 1.4)
        if landscape and not 1.2 <= aspect <= 2.6:
            continue
        return index
    return None


def _picture(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    images = _images(item)
    index = _pick_index(item, used, landscape=True)
    if index is None:
        index = _pick_index(item, used)
    if index is None:
        return ""
    used.add(index)
    cap = round(fmt.plate_cap * float(params.get("cap", 1.0)))
    aspect = ASPECTS.get(images[index], 1.4)
    width = "100%" if aspect >= fmt.measure / cap else f"{round(cap * aspect)}px"
    return (
        f'<img style="width:{width}" src="{_esc(images[index])}" '
        f'alt="{_esc(_alt(item, index))}">'
        f'<figcaption><span class="pl-fig">Fig. {index + 1}</span>'
        f"{_esc(_caption(item, index))}</figcaption>"
    )


def _plate(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    inner = _picture(item, params, fmt, used)
    return f'<figure class="pl-plate">{inner}</figure>' if inner else ""


def _display(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    size = round(fmt.display_pt * float(params.get("scale", 1.0)))
    per_line = int(params.get("per_line", 17))
    lines = display_lines(_title(item), per_line=per_line)
    return f'<h1 class="pl-display" style="font-size:{size}px">{lines}</h1>'


def _runner(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    """A continuation repeats a small running head, not the whole display."""
    size = round(fmt.display_pt * float(params.get("scale", 0.3)))
    return f'<h2 class="pl-runner" style="font-size:{size}px">{_esc(_title(item))}</h2>'


def _block_html(block: dict) -> str:
    kind = block.get("kind")
    if kind == "list":
        rows = "".join(
            f"<li>{_esc(str(row).strip())}</li>"
            for row in block.get("items") or []
            if str(row).strip()
        )
        return f"<ul>{rows}</ul>" if rows else ""
    text = str(block.get("text") or "").strip()
    if not text:
        return ""
    if kind == "heading":
        return f"<h3>{_esc(text)}</h3>"
    if kind == "quote":
        return f"<blockquote>{_esc(text)}</blockquote>"
    return f"<p>{_esc(text)}</p>"


def _columns(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    start = int(params.get("start", 0))
    count = int(params.get("count", 4))
    cols = int(params.get("cols", fmt.columns))
    blocks = blocks_of(item)[start : start + count]
    body = "".join(_block_html(block) for block in blocks)
    if not body.strip():
        return ""
    # A measure needs something to divide: three columns need three printable units, and a
    # twelve-row list is twelve. One paragraph still does not become three columns.
    cols = max(1, min(cols, sum(units_of(block) for block in blocks)))
    style = f"column-count:{cols};" if cols > 1 else ""
    body_scale = float(params.get("body", 1.0))
    if body_scale != 1.0:
        # A block taller than the sheet has one honest lever left: set it tighter. Below 80%
        # the page is not a page any more, and the fit pass reports it instead.
        style += f"font-size:calc(var(--body)*{body_scale:.2f});"
    if not params.get("drop", False):
        style += "text-indent:0;"
    classes = "pl-columns pl-drop" if params.get("drop", False) else "pl-columns"
    attr = f' style="{style}"' if style else ""
    return f'<div class="{classes}"{attr}>{body}</div>'


def _turn(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    """The one colour field: it prints the whole block, or it does not print at all.

    The paginator only offers a block that fits the field in full, so the field can never
    record a block as printed while leaving most of it out. The page's columns start at the
    following block, which keeps the reading order intact.
    """
    index = int(params.get("index", 0))
    blocks = blocks_of(item)
    if index >= len(blocks) or not fieldable(blocks[index]):
        return ""
    quote = block_text(blocks[index])
    return (
        f'<div class="pl-turn"><blockquote>{_esc(quote)}</blockquote>'
        "<cite>One block, set whole on the colour field</cite></div>"
    )


def _strip(item: Item, params: dict, fmt: Format, used: set[int]) -> str:
    images = _images(item)
    wanted = int(params.get("count", 2))
    chosen: list[int] = []
    for _want in range(wanted):
        index = _pick_index(item, used)
        if index is None:
            break
        used.add(index)
        chosen.append(index)
    if not chosen:
        return ""
    height = round(fmt.plate_cap * float(params.get("cap", 1.0)))
    widths = [round(height * ASPECTS.get(images[i], 1.4)) for i in chosen]
    total = sum(widths)
    if total > fmt.measure:
        height = round(height * fmt.measure / total)
        widths = [round(height * ASPECTS.get(images[i], 1.4)) for i in chosen]
    # The width comes from the picture's own aspect, so the box is the picture: no crop.
    cells = "".join(
        f'<figure class="pl-stripfig" style="width:{w}px">'
        f'<img style="width:100%" src="{_esc(images[i])}" '
        f'alt="{_esc(_alt(item, i))}">'
        f'<figcaption><span class="pl-fig">Fig. {i + 1}</span>'
        f"{_esc(_caption(item, i))}</figcaption></figure>"
        for i, w in zip(chosen, widths, strict=True)
    )
    return f'<div class="pl-strip" style="gap:{fmt.strip_gap}px">{cells}</div>'


MOVES: dict[str, Move] = {
    "plate": Move("plate", lambda p: p.can_plate, _plate, costs=4),
    "display": Move("display", lambda p: True, _display, costs=1),
    "runner": Move("runner", lambda p: True, _runner, costs=1),
    "columns": Move("columns", lambda p: p.blocks >= 1, _columns, costs=3),
    "turn": Move("turn", lambda p: p.can_turn, _turn, costs=2),
    "strip": Move("strip", lambda p: p.can_strip, _strip, costs=2),
}
