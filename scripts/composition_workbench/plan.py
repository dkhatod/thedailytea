"""A procedural Spread: editorial intent, a format-specific composition, and a ledger.

The four visions are hand-authored pages. This module generates the Spread voice from
material in three layers, and each layer is data:

    material ──► intent ──► composition ──► sheets
                  │            │
                  │            └── format: sheet size, margin, type scale, caps
                  └── order, gestures, and why each was chosen

- **Intent is format-free.** Story order, which story opens, which story carries the strip,
  which story carries the turn, and a structured reason for each. It never contains a
  block range, a pixel, or a page break.
- **Composition is format-specific.** `resolve()` turns an intent plus a format into pages:
  exact block ranges, a plate per story, continuation pages, contents pages. Change the
  sheet and the composition changes; the intent does not.
- **The ledger proves the composition.** Every text block of every story is printed exactly
  once, in order, or the resolve raises. Pictures report where they printed and where they
  did not, with a code. "Clean fit" is a geometry claim; the ledger is the content claim.

`Format` is the only place absolute pixels live. Everything else is a ratio of the sheet or
of the body size, so a new page size is a new instance, not a new renderer.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.plan \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --aspects harness-local/review/image-aspects.json \\
        --format a4 --measure \\
        --out harness-local/review/plan-a4.html --plan harness-local/review/plan-a4.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from composition_workbench.directions import Item, load_scenario
from composition_workbench.visions import (
    ASPECTS,
    BASE_CSS,
    PIC_CSS,
    _alt,
    _caption,
    _deck,
    _esc,
    _images,
    _pick,
    _title,
    display_lines,
    load_aspects,
)

# ---------------------------------------------------------------------- format

@dataclass(frozen=True)
class Format:
    """A page shape: the only place absolute pixels are allowed."""

    name: str
    width: int
    height: int
    margin: int
    base_pt: float = 15
    max_columns: int = 3
    min_col: int = 150
    body_leading: float = 1.5
    display_scale: float = 0.091
    display_leading: float = 0.84
    field_scale: float = 0.05
    plate_cap_ratio: float = 0.38
    strip_gap: int = 16
    foot_pad: int = 44

    @property
    def measure(self) -> int:
        return self.width - 2 * self.margin

    @property
    def columns(self) -> int:
        return max(1, min(self.max_columns, self.measure // self.min_col))

    @property
    def display_pt(self) -> int:
        return round(self.width * self.display_scale)

    @property
    def field_pt(self) -> int:
        return round(self.width * self.field_scale)

    @property
    def plate_cap(self) -> int:
        return round(self.height * self.plate_cap_ratio)

    @property
    def rows_for_contents(self) -> int:
        """How many contents rows a sheet holds before measurement lowers it."""
        usable = self.height - 2 * self.margin - self.foot_pad
        return max(3, int(usable // max(28, round(self.height * 0.055))))

    def css_vars(self) -> str:
        return (
            f":root{{--w:{self.width}px;--h:{self.height}px;--margin:{self.margin}px;"
            f"--body:{self.base_pt}px;--body-lh:{self.body_leading};"
            f"--display:{self.display_pt}px;--display-lh:{self.display_leading};"
            f"--field:{self.field_pt}px;--plate-cap:{self.plate_cap}px;"
            f"--gap:{self.strip_gap}px;--foot-pad:{self.foot_pad}px}}"
        )


FORMATS: dict[str, Format] = {
    "a4": Format("a4", 794, 1123, 40),
    "pocket": Format("pocket", 560, 794, 28, base_pt=13, max_columns=2, min_col=160),
    "phone": Format("phone", 390, 844, 18, base_pt=16, max_columns=1, min_col=300),
}

# How many text blocks a reading page holds before measurement. The fit pass lowers a cap
# and re-composes; it never drops a block, because a dropped block has nowhere to go.
DEFAULT_CAPS: dict[str, int] = {"opening": 4, "continuation": 8}


def caps_for(fmt: Format) -> dict[str, int]:
    """Capacity per page role, from the sheet. The fit pass lowers these and re-composes."""
    continuation = max(2, round(fmt.height / 130))
    opening = max(2, continuation // 2)
    return {
        **DEFAULT_CAPS,
        "opening": opening,
        "continuation": continuation,
        "contents": fmt.rows_for_contents,
        "plate": 100,
    }

# Which blocks print as story flow. A list is a block: it is part of the story.
PRINTABLE = ("paragraph", "quote", "heading", "list")


def units_of(block: dict) -> int:
    """Printable units in one block: a list is as many rows as it prints.

    A list of twelve rows is not one line of type. Counting its rows lets the measure
    divide it across columns, and keeps a page from being judged "one block" when that
    block is taller than the sheet.
    """
    if block.get("kind") == "list":
        return max(1, len([row for row in block.get("items") or [] if str(row).strip()]))
    return 1


def blocks_of(item: Item) -> list[dict]:
    """Every printable text block, in source order, with nothing removed."""
    return [
        block
        for block in item.body
        if block.get("kind") in PRINTABLE
        and (str(block.get("text") or "").strip() or block.get("items"))
    ]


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
    """A gesture and its *relative* parameters. A reason is attached only if it fires.

    `reason` describes the decision this move carries out. A move whose fitness test fails
    prints nothing, so it must not leave a reason behind: the renderer keeps a reason only
    when the move produced markup.
    """

    kind: str
    params: dict = field(default_factory=dict)
    reason: dict | None = None


@dataclass(frozen=True)
class Move:
    """A gesture with a fitness condition, a renderer, and a relative cost."""

    kind: str
    fits: Callable[[Profile], bool]
    render: Callable[[Item, dict, Format, set[str]], str]
    costs: float = 1.0


def _picture(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    images = _images(item)
    index = _pick(item, 0, landscape=True, used=used)
    if index is None:
        index = _pick(item, 0, used=used)
    if index is None:
        return ""
    used.add(images[index])
    cap = round(fmt.plate_cap * float(params.get("cap", 1.0)))
    aspect = ASPECTS.get(images[index], 1.4)
    width = "100%" if aspect >= fmt.measure / cap else f"{round(cap * aspect)}px"
    return (
        f'<img style="width:{width}" src="{_esc(images[index])}" '
        f'alt="{_esc(_alt(item, index))}">'
        f'<figcaption><span class="pl-fig">Fig. {index + 1}</span>'
        f"{_esc(_caption(item, index))}</figcaption>"
    )


def _plate(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    inner = _picture(item, params, fmt, used)
    return f'<figure class="pl-plate">{inner}</figure>' if inner else ""


def _display(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    size = round(fmt.display_pt * float(params.get("scale", 1.0)))
    per_line = int(params.get("per_line", 17))
    lines = display_lines(_title(item), per_line=per_line)
    return f'<h1 class="pl-display" style="font-size:{size}px">{lines}</h1>'


def _runner(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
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


def _columns(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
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
    style = f' style="column-count:{cols}"' if cols > 1 else ""
    return f'<div class="pl-columns"{style}>{body}</div>'


def _turn(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    """The one colour field: it prints the page's *first* block, so nothing repeats.

    A pull quote that quotes a later block prints that text twice, or out of order. Taking
    the first block of the page keeps the reading order intact and the block printed once.
    """
    index = int(params.get("index", 0))
    blocks = blocks_of(item)
    if index >= len(blocks) or blocks[index].get("kind") == "list":
        return ""
    quote = str(blocks[index].get("text") or "").strip()
    if not quote:
        return ""
    quote = quote if len(quote) < 190 else quote[:180].rsplit(" ", 1)[0] + "…"
    return (
        f'<div class="pl-turn"><blockquote>{_esc(quote)}</blockquote>'
        "<cite>One sentence, set on the colour field</cite></div>"
    )


def _strip(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    images = _images(item)
    wanted = int(params.get("count", 2))
    chosen: list[int] = []
    for want in range(wanted):
        index = _pick(item, want, used=used)
        if index is None:
            break
        used.add(images[index])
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


# ---------------------------------------------------------------------- intent

@dataclass
class Intent:
    """Editorial decisions that do not depend on the sheet.

    No block range appears here. The order, the gestures and the reasons are the same at
    A4 and on a phone; the composition that carries them out is not.
    """

    edition: str
    voice: str
    order: list[str]
    opening: str
    strip: str | None
    turn: str | None
    reasons: list[dict]
    notes: list[str] = field(default_factory=list)


def intent_for(items: list[Item], edition_id: str = "edition") -> Intent:
    """Choose order and gestures from the material, and say why, in structured reasons."""
    profiles = {item.id: profile(item) for item in items}
    order = sorted(
        items,
        key=lambda item: (profiles[item.id].shape != "single", -profiles[item.id].words),
    )
    opening = next((item for item in order if profiles[item.id].can_plate), order[0])
    rest = [item for item in order if item.id != opening.id]
    # "Most pictured" must be the story with the most pictures, not the first one with two.
    strip_item = max(
        (item for item in rest if profiles[item.id].can_strip),
        key=lambda item: profiles[item.id].pictures,
        default=None,
    )
    turn_item = max(
        (item for item in rest if profiles[item.id].can_turn),
        key=lambda item: profiles[item.id].words,
        default=None,
    )
    reasons: list[dict] = [
        {
            "kind": "order",
            "code": "longest-read-first",
            "params": {
                "stories": len(order),
                "blocks": sum(profiles[item.id].blocks for item in order),
            },
        },
        {
            "kind": "opening",
            "code": "opens-on-widest-picture",
            "params": {
                "item": opening.id,
                "pictures": profiles[opening.id].pictures,
                "landscape": profiles[opening.id].landscape,
            },
        },
    ]
    if strip_item is not None:
        others = sorted(
            (p.pictures for i, p in profiles.items() if i not in {opening.id, strip_item.id})
        )
        reasons.append(
            {
                "kind": "gesture",
                "code": "strip-on-most-pictured",
                "params": {
                    "item": strip_item.id,
                    "pictures": profiles[strip_item.id].pictures,
                    "runner_up": others[-1] if others else 0,
                },
            }
        )
    if turn_item is not None:
        reasons.append(
            {
                "kind": "gesture",
                "code": "turn-on-longest-read",
                "params": {"item": turn_item.id, "words": profiles[turn_item.id].words},
            }
        )
    return Intent(
        edition=edition_id,
        voice="spread",
        order=[item.id for item in order],
        opening=opening.id,
        strip=strip_item.id if strip_item else None,
        turn=turn_item.id if turn_item else None,
        reasons=reasons,
        notes=[
            "No cover page: deferred by the owner until it can print a contents "
            "list that earns it.",
            "One story per page; a page never borrows a title, quote, picture or caption.",
            "Pictures print at their own aspect. They are not cropped and not filtered.",
            "Every story continues until its last block prints; the ledger checks it.",
        ],
    )


# ----------------------------------------------------------------- render bits

@dataclass
class PagePlan:
    folio: str
    page: str  # contents | opening | continuation
    role: str  # fit capacity key
    item_id: str | None
    moves: list[MoveSpec]
    start: int = 0
    note: str = ""
    reasons: list[dict] = field(default_factory=list)
    printed: list[int] = field(default_factory=list)
    pictures: list[int] = field(default_factory=list)


@dataclass
class Ledger:
    """What the composition did with the material, block by block and picture by picture."""

    stories: list[dict]
    missing_blocks: list[dict]
    duplicate_blocks: list[dict]
    duplicate_pictures: list[dict]

    @property
    def complete(self) -> bool:
        return (
            not self.missing_blocks
            and not self.duplicate_blocks
            and not self.duplicate_pictures
            and all(story["blocks_printed"] == story["blocks_total"] for story in self.stories)
        )


@dataclass
class Edition:
    intent: Intent
    format: str
    pages: list[PagePlan]
    ledger: Ledger


def paginate(
    intent: Intent,
    items: dict[str, Item],
    caps: dict[str, int],
    tight: dict[tuple[str, int], int] | None = None,
) -> list[PagePlan]:
    """Turn the intent into pages with exact block ranges, at one format's capacity.

    The paginator consumes blocks in source order until a story is exhausted, then starts
    the next story on a new page. Nothing is dropped: a smaller cap makes more pages.
    """
    plate_scale = max(30, int(caps.get("plate", 100))) / 100
    tight = tight or {}
    pages: list[PagePlan] = []
    for item_id in intent.order:
        item = items[item_id]
        total = len(blocks_of(item))
        first = True
        start = 0
        if total == 0:
            pages.append(
                PagePlan(str(len(pages) + 1), "opening", "opening", item_id, [])
            )
            continue
        while start < total:
            role = "opening" if first else "continuation"
            # A page that overran in the last render keeps its own smaller capacity. The
            # first page of a story is its opening; the rest are continuations.
            take = min(tight.get((item_id, start), caps[role]), total - start)
            moves: list[MoveSpec] = []
            if first:
                lead = item_id == intent.opening
                moves.append(
                    MoveSpec(
                        "display",
                        {"scale": 1.0 if lead else 0.62, "per_line": 17 if lead else 24},
                        {
                            "kind": "page",
                            "code": "story-opens",
                            "params": {"item": item_id},
                        },
                    )
                )
                pictures = profile(item).pictures
                if item_id == intent.strip and profile(item).can_strip:
                    moves.append(
                        MoveSpec(
                            "strip",
                            {"count": 2, "cap": round(0.8 * plate_scale, 3)},
                            {
                                "kind": "gesture",
                                "code": "strip-two-pictures",
                                "params": {"pictures": pictures},
                            },
                        )
                    )
                else:
                    cap = (1.0 if lead else 0.55) * plate_scale
                    moves.append(
                        MoveSpec(
                            "plate",
                            {"cap": round(cap, 3)},
                            {
                                "kind": "gesture",
                                "code": "plate-one-picture",
                                "params": {"pictures": pictures},
                            },
                        )
                    )
            else:
                moves.append(MoveSpec("runner", {"scale": 0.3}))
            if first and item_id == intent.turn and profile(item).can_turn and take > 1:
                moves.append(MoveSpec("turn", {"index": start},
                                      {"kind": "gesture", "code": "turn-first-block",
                                       "params": {"item": item_id}}))
                moves.append(MoveSpec("columns", {"start": start + 1, "count": take - 1,
                                                  "cols": 2}))
            else:
                moves.append(MoveSpec("columns", {"start": start, "count": take}))
            pages.append(
                PagePlan(str(len(pages) + 1), "opening" if first else "continuation",
                         role, item_id, moves, start=start)
            )
            start += take
            first = False
    return pages


def _shift(pages: list[PagePlan], by: int) -> None:
    for index, page in enumerate(pages):
        page.folio = str(index + by + 1)


def _contents_pages(
    intent: Intent, items: dict[str, Item], pages: list[PagePlan], rows: int
) -> list[PagePlan]:
    """A contents page lists every story. More stories means more contents pages."""
    starts = {page.item_id: page.folio for page in reversed(pages) if page.item_id}
    entries = [
        {
            "folio": starts.get(item_id, ""),
            "title": _title(items[item_id]),
            "blocks": len(blocks_of(items[item_id])),
            "pictures": len(_images(items[item_id])),
        }
        for item_id in intent.order
    ]
    if not entries:
        return []
    out: list[PagePlan] = []
    for offset in range(0, len(entries), rows):
        chunk = entries[offset : offset + rows]
        out.append(
            PagePlan(
                str(len(out) + 1),
                "contents",
                "contents",
                None,
                [
                    MoveSpec(
                        "contents",
                        {"rows": chunk, "from": offset + 1, "total": len(entries)},
                        {
                            "kind": "page",
                            "code": "contents-lists-every-story",
                            "params": {
                                "from": offset + 1,
                                "to": offset + len(chunk),
                                "total": len(entries),
                            },
                        },
                    )
                ],
            )
        )
    return out


def compose(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    caps: dict[str, int],
    tight: dict[tuple[str, int], int] | None = None,
) -> Edition:
    """Intent + format + capacity -> pages, with the contents pages in front."""
    rows = max(1, int(caps.get("contents", fmt.rows_for_contents)))
    body = paginate(intent, items, caps, tight)
    # The contents pages come first, so a story's page number is its body folio shifted by
    # the number of contents pages. That count depends only on the story count and the rows.
    lead = -(-len(intent.order) // rows)
    _shift(body, lead)
    contents = _contents_pages(intent, items, body, rows)
    pages = contents + body
    for index, page in enumerate(pages):
        page.folio = str(index + 1)
    edition = Edition(intent=intent, format=fmt.name, pages=pages, ledger=_empty_ledger())
    return edition


def _empty_ledger() -> Ledger:
    return Ledger(stories=[], missing_blocks=[], duplicate_blocks=[], duplicate_pictures=[])


# --------------------------------------------------------------------- render

PAGE_CSS = """
.pl-sheet{width:var(--w);height:var(--h);position:relative;background:#F6F3EC;color:#2B2A1E;
  font-family:Georgia,'Iowan Old Style',serif;overflow:hidden;display:flex;flex-direction:column;
  padding:0 0 var(--foot-pad)}
.pl-sheet>*{flex:0 0 auto}
.pl-run{display:flex;justify-content:space-between;padding:calc(var(--margin)*.5) var(--margin)
  calc(var(--margin)*.25);font:700 9px 'Helvetica Neue',Arial;letter-spacing:.14em;
  text-transform:uppercase;color:#5A1F22}
.pl-display{margin:calc(var(--margin)*.6) var(--margin) 0;line-height:var(--display-lh);
  letter-spacing:-.045em;font-weight:400}
.pl-display em{font-style:italic;color:#5A1F22}
.pl-runner{margin:calc(var(--margin)*.5) var(--margin) 0;font-weight:700;line-height:1.05;
  letter-spacing:-.01em;color:#5A1F22}
.pl-plate{margin:0}
.pl-plate img{display:block;max-width:100%;height:auto}
.pl-plate figcaption,.pl-stripfig figcaption{padding:8px var(--margin) 0;
  font:400 9.5px 'Helvetica Neue',Arial;letter-spacing:.1em;text-transform:uppercase;
  color:#6F6A56;display:flex;gap:8px}
.pl-strip{display:flex;align-items:flex-start;margin:calc(var(--margin)*.5) var(--margin) 0}
.pl-stripfig{margin:0;flex:0 0 auto}
.pl-stripfig img{display:block}
.pl-fig{color:#5A1F22;font-weight:700}
.pl-columns{margin:calc(var(--margin)*.45) var(--margin) 0;column-gap:26px;
  font-size:var(--body);line-height:var(--body-lh);text-align:justify;hyphens:auto}
.pl-columns p{margin:0 0 .62em}
.pl-columns h3{margin:.2em 0 .3em;font-size:calc(var(--body)*1.3);line-height:1.1}
.pl-columns blockquote{margin:0 0 .62em;font-style:italic}
.pl-columns ul{margin:0 0 .62em;padding-left:1.05em}
.pl-columns li{margin:0 0 .3em}
.pl-columns p:first-child::first-letter{float:left;font-size:calc(var(--body)*4.6);
  line-height:.7;padding:.08em .08em 0 0;color:#5A1F22}
.pl-turn{background:#B4693F;color:#F6F3EC;padding:16px var(--margin);margin:18px var(--margin) 0}
.pl-turn blockquote{margin:0;font-size:var(--field);line-height:.96;letter-spacing:-.035em}
.pl-turn cite{display:block;margin-top:10px;font:700 9px 'Helvetica Neue',Arial;
  letter-spacing:.14em;text-transform:uppercase;font-style:normal}
.pl-contents{margin:calc(var(--margin)*.5) var(--margin) 0;
  font:400 12px/1.35 'Helvetica Neue',Arial}
.pl-contents ol{margin:0;padding:0}
.pl-contents li{display:grid;grid-template-columns:22px 1fr 34px;gap:10px;padding:6px 0;
  border-top:1px solid #C9C4B4;list-style:none;align-items:baseline}
.pl-contents .n{color:#5A1F22;font-variant-numeric:tabular-nums;font-weight:700}
.pl-contents .m{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:#6F6A56;
  white-space:nowrap;text-align:right}
.pl-contents .t em{font-style:italic}
.pl-foot{position:absolute;left:0;right:0;bottom:0;border-top:1px solid #2B2A1E;
  padding:10px var(--margin) 14px;display:flex;justify-content:space-between;gap:12px;
  font:400 9px 'Helvetica Neue',Arial;letter-spacing:.14em;text-transform:uppercase}
"""


def _contents(item_rows: list[dict], fmt: Format, start: int, total: int) -> str:
    rows = "".join(
        f'<li><span class="n">{start + offset:02d}</span>'
        f'<span class="t">{_esc(row["title"])}</span>'
        f'<span class="m">p. {_esc(row["folio"])}</span></li>'
        for offset, row in enumerate(item_rows)
    )
    label = (
        "every story, with its page"
        if start == 1 and len(item_rows) >= total
        else f"stories {start} to {start + len(item_rows) - 1} of {total}"
    )
    return (
        f'<p class="pl-contents-lead" style="margin:0 0 8px;font-size:9.5px;'
        f'letter-spacing:.12em;text-transform:uppercase;color:#6F6A56">{_esc(label)}</p>'
        f'<div class="pl-contents"><ol>{rows}</ol></div>'
    )


def _span(first: int, last: int) -> str:
    """One-based block range, or a single block: `1-4`, `12`."""
    return f"{first + 1}" if first == last else f"{first + 1}-{last + 1}"


def _note(printed: list[int], total: int) -> str:
    """What a page says about itself, computed from the blocks it actually printed."""
    if not printed:
        return "no text printed on this page"
    ordered = sorted(printed)
    if ordered == list(range(total)):
        return f"End · complete story · {total} blocks"
    parts: list[str] = []
    run_start = ordered[0]
    previous = ordered[0]
    for index in ordered[1:]:
        if index == previous + 1:
            previous = index
            continue
        parts.append(_span(run_start, previous))
        run_start = previous = index
    parts.append(_span(run_start, previous))
    return f"Excerpt · blocks {' and '.join(parts)} of {total}"


def render_page(
    page: PagePlan, items: dict[str, Item], fmt: Format
) -> tuple[str, list[dict], list[int], list[int]]:
    """Draw one page. Returns markup plus what it actually printed.

    The reasons, the block indices and the picture indices come from the same pass that
    built the markup, so the plan cannot describe a gesture the page did not draw.
    """
    used: set[str] = set()
    printed: list[int] = []
    pictures: list[int] = []
    fired: list[dict] = []
    inner = ""
    if page.item_id is None:
        for spec in page.moves:
            if spec.kind == "contents":
                inner += _contents(
                    spec.params["rows"], fmt, int(spec.params["from"]), int(spec.params["total"])
                )
                fired.append(spec.reason or {})
        return inner, fired, printed, pictures
    item = items[page.item_id]
    fit = profile(item)
    for spec in page.moves:
        move = MOVES[spec.kind]
        if not move.fits(fit):
            continue
        used_before = set(used)
        html = move.render(item, spec.params, fmt, used)
        if not html:
            continue
        inner += html
        if spec.reason is not None:
            fired.append(spec.reason)
        if spec.kind == "columns":
            start = int(spec.params.get("start", 0))
            count = int(spec.params.get("count", 0))
            printed.extend(range(start, min(start + count, len(blocks_of(item)))))
        elif spec.kind == "turn":
            printed.append(int(spec.params.get("index", 0)))
        elif spec.kind in {"plate", "strip"}:
            images = _images(item)
            pictures.extend(
                index for index, url in enumerate(images)
                if url in used and url not in used_before
            )
    printed.sort()
    return inner, fired, printed, pictures


def render(edition: Edition, items: dict[str, Item], fmt: Format) -> str:
    """Render the composition, and write back what each page printed."""
    sheets = []
    for page in edition.pages:
        inner, fired, printed, pictures = render_page(page, items, fmt)
        page.reasons = fired
        page.printed = printed
        page.pictures = pictures
        if page.item_id is not None:
            total = len(blocks_of(items[page.item_id]))
            page.note = _note(printed, total)
        elif page.page == "contents":
            page.note = "contents · every story, with its page"
        label = _title(items[page.item_id]) if page.item_id else page.page
        inner = (
            f'<div class="pl-run"><span>Spread</span><span>{_esc(page.page)}</span>'
            f"<span>{_esc(page.folio)}</span></div>"
            + inner
            + f'<div class="pl-foot"><span>{_esc(page.page)}</span>'
            f"<span>{_esc(page.note)}</span></div>"
        )
        sheets.append(
            f'<figure class="sheetframe"><div class="sheet" data-page="{page.folio}" '
            f'style="width:{fmt.width}px;height:{fmt.height}px">'
            f'<div class="pl-sheet">{inner}</div></div>'
            f'<div class="sheetfoot" style="width:{fmt.width}px">'
            f"<span>{_esc(label)}</span><span>{_esc(page.folio)}</span></div></figure>"
        )
    title = f"{edition.intent.edition} · {fmt.name} {fmt.width} by {fmt.height}"
    return (
        '<!doctype html><meta charset="utf-8"><title>Spread composition</title>'
        f"<style>{BASE_CSS}{PIC_CSS}{fmt.css_vars()}{PAGE_CSS}</style>"
        '<body><div class="wrap">'
        '<h1 class="lead">Spread · one intent, composed at this format</h1>'
        f'<p class="statement">{_esc(title)}</p>'
        '<p class="thesis">The order and the gestures are the intent, and they are the same '
        "at every format. The page breaks, the exact block ranges and the contents rows are "
        "this format's composition. The ledger accounts for every block and picture.</p>"
        '<div class="strip">' + "".join(sheets) + "</div>"
        + "".join(f'<p class="note">{_esc(note)}</p>' for note in edition.intent.notes)
        + "</div></body>"
    )


# --------------------------------------------------------------------- ledger

def ledger_for(edition: Edition, items: dict[str, Item]) -> Ledger:
    """Check that every block printed once, in order, and report every picture."""
    stories: list[dict] = []
    missing: list[dict] = []
    duplicates: list[dict] = []
    picture_dupes: list[dict] = []
    for item_id in edition.intent.order:
        item = items[item_id]
        total = len(blocks_of(item))
        printed: list[int] = []
        folios: list[str] = []
        images: list[int] = []
        for page in edition.pages:
            if page.item_id != item_id:
                continue
            folios.append(page.folio)
            printed.extend(page.printed)
            images.extend(page.pictures)
        seen: set[int] = set()
        for index in printed:
            if index in seen:
                duplicates.append({"item": item_id, "block": index + 1})
            seen.add(index)
        for index in range(total):
            if index not in seen:
                missing.append({"item": item_id, "block": index + 1})
        picture_dupes.extend(
            {"item": item_id, "picture": index + 1}
            for index in sorted({p for p in images if images.count(p) > 1})
        )
        stories.append(
            {
                "item": item_id,
                "title": _title(item),
                "folios": folios,
                "blocks_total": total,
                "blocks_printed": len(seen),
                "printed_order": printed == sorted(printed),
                "first_block": printed[0] + 1 if printed else None,
                "last_block": printed[-1] + 1 if printed else None,
                "pictures_total": len(_images(item)),
                "pictures_printed": len(set(images)),
                "pictures": sorted(set(images)),
                "pictures_unprinted": [
                    {"picture": index + 1, "code": "prints-where-it-earns-the-page"}
                    for index in range(len(_images(item)))
                    if index not in set(images)
                ],
            }
        )
    return Ledger(
        stories=stories,
        missing_blocks=missing,
        duplicate_blocks=duplicates,
        duplicate_pictures=picture_dupes,
    )


# -------------------------------------------------------------------- fit loop

def resolve(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    caps: dict[str, int],
    tight: dict[tuple[str, int], int] | None = None,
) -> Edition:
    """Compose, render, and account. The ledger is checked here, not in a test."""
    edition = compose(intent, items, fmt, caps, tight)
    render(edition, items, fmt)
    edition.ledger = ledger_for(edition, items)
    if not edition.ledger.complete:
        raise ValueError(
            "composition lost or repeated material: "
            f"{edition.ledger.missing_blocks[:4]} missing, "
            f"{edition.ledger.duplicate_blocks[:4]} repeated"
        )
    return edition


def fit(
    intent: Intent,
    items: dict[str, Item],
    fmt: Format,
    *,
    out_html: Path,
    rounds: int = 40,
    measure: Callable[[Path], list[dict]] | None = None,
) -> tuple[Edition, list[dict]]:
    """Compose, render, measure; shrink a spilled page, then grow into the space left.

    Two moves, both driven by the same measurement. A page that overruns loses capacity at
    that page only, so three tight pages do not make the whole edition one paragraph per
    sheet. A page that fits tries one more block, so a page does not end half empty because
    the first guess was one too small. A picture steps down before the text does.

    The last clean composition is re-resolved and written, so the returned pages and the
    measurement on disk describe the same edition. Nothing is clipped: if a sheet still
    overruns after the last round, the report says so.
    """
    caps = caps_for(fmt)
    tight: dict[tuple[str, int], int] = {}
    edition = resolve(intent, items, fmt, caps, tight)
    report: list[dict] = []
    best: tuple[dict[tuple[str, int], int], Edition, list[dict]] | None = None
    for _ in range(rounds):
        out_html.write_text(render(edition, items, fmt))
        if measure is None:
            return edition, report
        report = measure(out_html)
        over = [row for row in report if _over(row)]
        if not over:
            best = (dict(tight), edition, report)
            grown = _grow(edition, caps, tight)
            if grown is None:
                return edition, report
            tight = grown
            edition = resolve(intent, items, fmt, caps, tight)
            continue
        if best is not None:
            # Growth overshot: keep the last composition that measured clean.
            tight = dict(best[0])
            edition = best[1]
            out_html.write_text(render(edition, items, fmt))
            return edition, best[2]
        for row in over:
            page = next(
                (p for p in edition.pages if p.folio == str(row.get("page"))), None
            )
            if page is None:
                continue
            # A picture that will not fit steps down before the text does: the gesture
            # survives, at a size the sheet can carry. Text only moves when the plate is
            # as small as the format allows.
            # Only a picture that actually rendered can step down; a plate whose fitness
            # test failed left no picture on the page.
            has_picture = bool(page.pictures)
            if has_picture and caps["plate"] > 40:
                caps["plate"] -= 10
            elif page.item_id is not None:
                # This page, not every page of its kind.
                key = (page.item_id, page.start)
                tight[key] = max(1, len(page.printed) - 1)
            else:
                caps["contents"] = max(1, caps["contents"] - 1)
        edition = resolve(intent, items, fmt, caps, tight)
    out_html.write_text(render(edition, items, fmt))
    return edition, report


def _grow(
    edition: Edition, caps: dict[str, int], tight: dict[tuple[str, int], int]
) -> dict[tuple[str, int], int] | None:
    """One more block on every page that has room, unless every page is already full."""
    grown = dict(tight)
    changed = False
    for page in edition.pages:
        if page.item_id is None:
            continue
        key = (page.item_id, page.start)
        capacity = tight.get(key, caps[page.role])
        if capacity >= caps[page.role]:
            continue
        grown[key] = capacity + 1
        changed = True
    return grown if changed else None


def _over(row: dict) -> bool:
    return bool(
        (row.get("multicolOverflow") or 0)
        or row.get("belowBoundary")
        or row.get("overflowPx")
        or row.get("overlapsFoot")
        or row.get("picturesCroppedByLayout")
        or row.get("picturesWithoutAlt")
        or row.get("picturesUnloaded")
    )


def _node_measure(path: Path) -> list[dict]:
    """Measure a rendered composition with the browser pass the studies use."""
    node = shutil.which("node")
    if node is None:  # pragma: no cover - environment guard
        raise RuntimeError("node is not on PATH")
    # The fit loop rewrites the same filename every round. A cache-buster makes the browser
    # measure the file on disk, not the one it saw last round.
    url = f"http://127.0.0.1:8832/{path.name}?round={time.time_ns()}"
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as handle:
        target = Path(handle.name)
    subprocess.run(  # noqa: S603 - fixed local script, no user input in the command
        [
            node,
            "scripts/composition_workbench/measure-study.mjs",
            "http://127.0.0.1:9333",
            url,
            str(target),
        ],
        check=True,
        capture_output=True,
    )
    return json.loads(target.read_text())


# --------------------------------------------------------------------- export

def edition_json(edition: Edition, items: dict[str, Item], report: list[dict]) -> dict:
    """The artifact: intent, composition, ledger and the measurement that matches it."""
    return {
        "edition": edition.intent.edition,
        "voice": edition.intent.voice,
        "format": edition.format,
        "notes": edition.intent.notes,
        "intent": {
            "order": edition.intent.order,
            "opening": edition.intent.opening,
            "strip": edition.intent.strip,
            "turn": edition.intent.turn,
            "reasons": edition.intent.reasons,
        },
        "ledger": asdict(edition.ledger),
        "pages": [
            {
                "folio": page.folio,
                "page": page.page,
                "role": page.role,
                "item_id": page.item_id,
                "moves": [asdict(move) for move in page.moves],
                "printed": page.printed,
                "pictures": page.pictures,
                "note": page.note,
                "reasons": page.reasons,
            }
            for page in edition.pages
        ],
        "measured": report,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--aspects", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--plan", default=None)
    parser.add_argument("--edition", default="frozen ten-story edition")
    parser.add_argument("--format", choices=sorted(FORMATS), default="a4")
    parser.add_argument("--fixture", choices=["frozen", "quiet", "digest"], default="frozen")
    parser.add_argument("--measure", action="store_true", help="run the fit loop")
    parser.add_argument("--pages", type=int, default=0, help="render only the first N pages")
    args = parser.parse_args(argv)

    load_aspects(Path(args.aspects) if args.aspects else None)
    scenario = load_scenario(Path(args.scenario))
    items = {item_id: scenario.item(item_id) for item_id in scenario.all_item_ids()}
    if args.fixture == "quiet":
        items = quiet_items()
    elif args.fixture == "digest":
        digests = [item for item in items.values() if profile(item).shape == "digest"][:3]
        if digests:
            items = {item.id: item for item in digests}
    fmt = FORMATS[args.format]
    intent = intent_for(list(items.values()), args.edition)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    edition, report = fit(
        intent, items, fmt, out_html=out, measure=_node_measure if args.measure else None
    )
    over = [row for row in report if _over(row)]
    ledger = edition.ledger
    print(
        f"{edition.format}: {len(edition.pages)} pages, "
        f"{len([row for row in report if _over(row)])} sheets over, "
        f"ledger {'complete' if ledger.complete else 'INCOMPLETE'}"
    )
    for story in ledger.stories:
        print(
            f"  {story['item']}: blocks {story['blocks_printed']}/{story['blocks_total']} "
            f"pictures {story['pictures_printed']}/{story['pictures_total']} "
            f"folios {story['folios'][0] if story['folios'] else '-'}"
            f"..{story['folios'][-1] if story['folios'] else '-'}"
        )
    if args.plan:
        Path(args.plan).write_text(
            json.dumps(edition_json(edition, items, report), indent=1)
        )
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(edition.pages)} pages)")
    if over:
        raise SystemExit(f"{len(over)} sheets still over: {over[:3]}")


QUIET_TEXT = (
    "A paper without pictures is not a paper missing something. It is a paper making a "
    "different argument: that the sentence is the unit of attention.",
    "The measure decides how long a line the eye travels. Too wide and the return sweep "
    "loses its place; too narrow and the rhythm breaks into a list.",
    "Leading is the second decision. A quiet page opens the lines; a dense page closes them. "
    "Neither is better, but the choice has to be made once and kept.",
    "Hierarchy is the third. Without a picture to carry the eye, the headline, the deck and "
    "the first paragraph do all the work.",
    "That is the whole apparatus. The page is a page because the type is set with care, and "
    "because it ends where it said it would end.",
)


def quiet_items() -> dict[str, Item]:
    """A labelled synthetic fixture: one story, no pictures."""
    return {
        "quiet": Item(
            id="quiet",
            title="A page of type, and nothing else",
            source="synthetic fixture",
            body=tuple({"kind": "paragraph", "text": text} for text in QUIET_TEXT),
        )
    }


if __name__ == "__main__":
    main()
