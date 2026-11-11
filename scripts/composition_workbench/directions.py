"""Three editorial directions that share one thing with the paper: the A4 sheet.

Nothing else is borrowed from the production look — not its masthead, its serif body,
its 12-column newspaper grid, its plate, or its folio. These are visual systems, each
drawn on the same four stories from one edition:

- **grid** — Swiss grotesque: strict columns, heavy rules, numerals as furniture,
  flush-left type, captions in the margin.
- **pageone** — a magazine: 96 px display serif overlapping a bleed image, sand ground,
  accent colour, drop cap, centred pull quote, a vertical section tab.
- **bulletin** — a zine: monospace body, black bars, boxed sections, dot-leader contents,
  pictures as hard slabs.

Each direction prints four pages — an opening, a continuation, a sparse text-only story,
and an image-heavy story — at 794x1123 px, separated and labelled. It is a private
prototype: the production reader draws none of this yet, which is the point of the
exercise. ADR-0066 and ADR-0067 describe what a reader change would have to allow.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.directions \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --out harness-local/review/directions.html


Retired. The visual language of this module (Grid, Page One, Bulletin) is
superseded by `visions.py`: it was drawn before the sheet was measured for clipped columns,
before source pictures were checked for aspect, and before captions were separated from
story titles. Kept because the tests and the shared helpers live here; it is not a proposal.
"""

from __future__ import annotations

import argparse
import html
import json
import re
from dataclasses import dataclass
from pathlib import Path

from composition_workbench.model import Item, Scenario, load_scenario

SHEET_W = 794
SHEET_H = 1123

#: Source chrome that is not editorial voice: a newsletter's own furniture. These
#: must never become a headline or a pull quote, however large the layout makes them.
CHROME = (
    "like & subscribe",
    "like and subscribe",
    "subscribe",
    "share this",
    "leave a comment",
    "support us",
    "read more",
    "sign up",
    "follow us",
)


def _is_chrome(text: str) -> bool:
    lowered = " ".join(text.strip().lower().split())
    return len(lowered) < 80 and any(phrase in lowered for phrase in CHROME)


def _flow(item: Item) -> list[tuple[int, dict]]:
    """Every text block, in source order, with nothing removed.

    A block that reads like the platform's own furniture is not promoted (it is never a
    headline, caption or quote), but it is still part of the story and prints in the flow
    at body size. Dropping it silently would change what the reader receives.
    """
    return [
        (index, block)
        for index, block in enumerate(item.body)
        if block.get("kind") in {"paragraph", "quote", "heading"} and block.get("text")
    ]


def _blocks_of(item: Item, kinds: set[str]) -> list[tuple[int, dict]]:
    """Flow blocks of the given kinds, unfiltered."""
    return [
        (index, block)
        for index, block in _flow(item)
        if block.get("kind") in kinds
    ]


def _display_headings(item: Item) -> list[str]:
    """Headings that may act as a display line: chrome text is excluded, not deleted."""
    return [
        str(block.get("text") or "").strip()
        for _, block in _blocks_of(item, {"heading"})
        if not _is_chrome(str(block.get("text")))
    ]


def _paragraphs(item: Item, want: int, offset: int = 0) -> list[str]:
    """Body text in source order, headers included: a heading prints at body size here."""
    texts = [str(block.get("text") or "").strip() for _, block in _flow(item)]
    return texts[offset : offset + want]


def _excerpt(item: Item, printed: int) -> str:
    """What a page says about itself: an excerpt, or the whole story."""
    total = len(_flow(item))
    if printed >= total:
        return f"End · complete story · {total} blocks"
    return f"Excerpt · blocks 1-{printed} of {total} · the rest continues"


def _headings(item: Item) -> list[str]:
    return _display_headings(item)


def _caption(item: Item, index: int = 0) -> str:
    """A picture's own caption, never a story heading.

    A heading is not a caption: using one invents a relationship between text and picture
    that the source never made.
    """
    images = [block for block in item.body if block.get("kind") == "image"]
    title = str(item.title or "").strip()
    if index < len(images):
        value = str(images[index].get("caption") or "").strip()
        # A source caption that merely repeats the story's title is not a caption: it is
        # the title, copied onto the picture. Printing it would invent a relationship.
        if value and value != title:
            return value
    return f"Plate {index + 1}"


def _alt(item: Item, index: int = 0) -> str:
    """The picture's own alt text, or a neutral label. Never empty on a content picture."""
    images = [block for block in item.body if block.get("kind") == "image"]
    title = str(item.title or "").strip()
    if index < len(images):
        value = str(images[index].get("alt") or "").strip()
        # The corpus fills alt with the story title. That describes the story, not the
        # picture, so it is not usable as alt text.
        if value and value != title:
            return value
    return f"Source image {index + 1}"



def _images(item: Item) -> list[str]:
    return [
        str(block.get("url"))
        for block in item.body
        if block.get("kind") == "image" and block.get("url")
    ]


def _sentences(item: Item) -> list[str]:
    out: list[str] = []
    for text in _paragraphs(item, 6):
        out.extend(part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip())
    return out


def _pull(item: Item, limit: int = 128) -> str:
    """A whole sentence from the prose: a quotation, not a fragment."""
    for sentence in _sentences(item):
        if 40 <= len(sentence) <= limit:
            return sentence
    for sentence in _sentences(item):
        if len(sentence) > 40:
            cut = sentence[:limit]
            return cut.rsplit(" ", 1)[0] + "…"
    return ""


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


def pick(scenario: Scenario) -> dict[str, Item]:
    """Four stories that exercise the four page types, from the same edition."""
    items = [scenario.item(item_id) for item_id in scenario.all_item_ids()]
    longest = max(items, key=lambda item: len(item.body))
    others = [item for item in items if item.id != longest.id]
    sparse = min(others, key=lambda item: (len(_images(item)), item.word_count))
    rich = max(
        (item for item in others if item.id != sparse.id),
        key=lambda item: len(_images(item)),
    )
    return {"longest": longest, "sparse": sparse, "rich": rich}


@dataclass(frozen=True)
class Screens:
    opening: str
    continuation: str
    sparse: str
    rich: str


def _card(body: str, *, label: str, folio: str, cls: str) -> str:
    return (
        f'<figure class="page"><figcaption><b>{_esc(folio)}</b>'
        f"<span>{_esc(label)}</span></figcaption>"
        f'<div class="sheet {cls}" data-page="{_esc(folio)}">{body}</div></figure>'
    )


# --------------------------------------------------------------------------- grid


def grid(picked: dict[str, Item]) -> Screens:
    """Swiss: grotesque, tight columns, numerals and rules as the only ornament."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]

    def para(text: str) -> str:
        return f"<p>{_esc(text)}</p>"

    def sheet(body: str, *, folio: str, label: str, running: str) -> str:
        return _card(
            f'<header class="g-head"><span class="g-index">{_esc(folio)}</span>'
            f'<span class="g-running">{_esc(running)}</span></header>'
            f'<main class="g-main">{body}</main>'
            f'<footer class="g-foot"><span>{_esc(label)}</span>'
            f'<span>{_esc(folio)}</span></footer>',
            label=label,
            folio=folio,
            cls="grid",
        )

    opening = sheet(
        '<p class="g-dept"><span>01</span><span>Reading</span></p>'
        f'<h1 class="g-title">{_esc(long.title)}</h1>'
        f'<p class="g-stand">{_esc(long.deck or "")}</p>'
        '<div class="g-cols three">'
        + "".join(
            f'<p class="{"drop" if index == 0 else ""}">{_esc(text)}</p>'
            for index, text in enumerate(_paragraphs(long, 4))
        )
        + "</div>"
        '<figure class="g-plate"><img src="'
        + _esc((_images(long) or [""])[0])
        + f'" alt="{_esc(_alt(long))}"><figcaption>'
        + _esc(_caption(long))
        + "</figcaption></figure>"
        '<div class="g-cols three">'
        + "".join(para(text) for text in _paragraphs(long, 2, offset=3))
        + "</div>",
        folio="01",
        label="Opening",
        running="The Daily Tea · one story, set in three columns",
    )
    continuation = sheet(
        '<p class="g-dept"><span>02</span><span>Reading</span></p>'
        '<h2 class="g-run">Continued from 01</h2>'
        '<div class="g-cols three">'
        + "".join(para(text) for text in _paragraphs(long, 12, offset=5))
        + "</div>"
        '<p class="g-jump">Turn to 03 · the rail and the pictures</p>',
        folio="02",
        label="Continuation",
        running="The same story · column flow only",
    )
    sparse_sheet = sheet(
        f'<h1 class="g-title small">{_esc(sparse.title)}</h1>'
        f'<p class="g-stand">{_esc(sparse.deck or "")}</p>'
        '<div class="g-cols two">'
        + "".join(para(text) for text in _paragraphs(sparse, 8))
        + "</div>"
        '<aside class="g-note"><span>No picture</span>'
        "<p>A page of type is a page: the measure carries it.</p></aside>",
        folio="03",
        label="Sparse, text only",
        running="No image · measure and leading do the work",
    )
    rich_sheet = sheet(
        f'<h1 class="g-title small">{_esc(rich.title)}</h1>'
        '<div class="g-pair">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt="{_esc(_alt(rich, index))}"></figure>'
            for index, url in enumerate(_images(rich)[:2])
        )
        + "</div>"
        '<div class="g-cols two">'
        + "".join(para(text) for text in _paragraphs(rich, 6))
        + "</div>"
        f'<p class="g-close">&#9632; {_esc(_excerpt(rich, 10))}</p>',
        folio="04",
        label="Image-led",
        running="Two pictures · each at its own crop",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


# ------------------------------------------------------------------------ pageone


def pageone(picked: dict[str, Item]) -> Screens:
    """A magazine: display serif over a bleed, sand ground, accent, drop cap."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]

    def sheet(body: str, *, label: str, folio: str, tab: str) -> str:
        return _card(
            f'<div class="p-tab">{_esc(tab)}</div>'
            f'<main class="p-main">{body}</main>'
            f'<footer class="p-foot"><span>{_esc(label)}</span>'
            f"<span>{_esc(folio)}</span></footer>",
            label=label,
            folio=folio,
            cls="pageone",
        )

    def first_para(text: str) -> str:
        return f'<p class="drop">{_esc(text)}</p>'

    opening = sheet(
        '<div class="p-bleed"><img data-crop="recorded" src="'
        + _esc((_images(long) or [""])[0])
        + '" alt=""></div>'
        '<div class="p-eyebrow">The long read</div>'
        f'<h1 class="p-cover">{_esc(long.title)}</h1>'
        f'<p class="p-stand">{_esc(long.deck or "")}</p>'
        '<div class="p-body two">'
        + first_para(_paragraphs(long, 1)[0] if _paragraphs(long, 1) else "")
        + "".join(f"<p>{_esc(text)}</p>" for text in _paragraphs(long, 3, offset=1))
        + "</div>",
        label="Opening",
        folio="i",
        tab="Feature",
    )
    quote = _pull(long)
    continuation = sheet(
        f'<blockquote class="p-quote">{_esc(quote)}</blockquote>'
        '<div class="p-body two">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paragraphs(long, 8, offset=4))
        + "</div>",
        label="Continuation",
        folio="ii",
        tab="Feature",
    )
    sparse_sheet = sheet(
        '<div class="p-eyebrow">A note</div>'
        f'<h1 class="p-cover small">{_esc(sparse.title)}</h1>'
        f'<p class="p-stand">{_esc(sparse.deck or "")}</p>'
        '<div class="p-body one">'
        + first_para(_paragraphs(sparse, 1)[0] if _paragraphs(sparse, 1) else "")
        + "".join(f"<p>{_esc(text)}</p>" for text in _paragraphs(sparse, 8, offset=1))
        + "</div>",
        label="Sparse, text only",
        folio="iii",
        tab="Notes",
    )
    rich_sheet = sheet(
        '<div class="p-strip">'
        + "".join(
            f'<img src="{_esc(url)}" alt="{_esc(_alt(rich, index))}">'
            for index, url in enumerate(_images(rich)[:3])
        )
        + "</div>"
        f'<h1 class="p-cover small">{_esc(rich.title)}</h1>'
        '<div class="p-body two">'
        + first_para(_paragraphs(rich, 1)[0] if _paragraphs(rich, 1) else "")
        + "".join(f"<p>{_esc(text)}</p>" for text in _paragraphs(rich, 9, offset=1))
        + "</div>"
        f'<p class="p-close">&#9632; {_esc(_excerpt(rich, 9))}</p>',
        label="Image-led",
        folio="iv",
        tab="Pictures",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


# ------------------------------------------------------------------------ bulletin


def bulletin(picked: dict[str, Item]) -> Screens:
    """A zine: monospace body, black bars, boxes, dot leaders, hard slabs."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]

    def para(text: str) -> str:
        return f"<p>{_esc(text)}</p>"

    def sheet(body: str, *, label: str, folio: str, strip: str) -> str:
        return _card(
            f'<header class="b-bar"><span>{_esc(strip)}</span>'
            f"<span>{_esc(folio)}</span></header>"
            f'<main class="b-main">{body}</main>',
            label=label,
            folio=folio,
            cls="bulletin",
        )

    opening = sheet(
        f'<h1 class="b-title">{_esc(long.title)}</h1>'
        f'<p class="b-deck">{_esc(long.deck or "")}</p>'
        '<div class="b-box">'
        '<p class="b-label">In this issue</p>'
        f'<p class="b-leader"><span>{_esc(_headings(long)[0] if _headings(long) else "One")}</span>'
        "<span>01</span></p>"
        f'<p class="b-leader"><span>{_esc(sparse.title)}</span><span>03</span></p>'
        f'<p class="b-leader"><span>{_esc(rich.title)}</span><span>04</span></p>'
        "</div>"
        '<div class="b-cols two">'
        + "".join(para(text) for text in _paragraphs(long, 4))
        + "</div>"
        '<figure class="b-slab"><img src="'
        + _esc((_images(long) or [""])[0])
        + f'" alt="{_esc(_alt(long, 1))}"></figure>',
        label="Opening",
        folio="01",
        strip="Bulletin · one",
    )
    continuation = sheet(
        '<div class="b-rule"></div>'
        '<div class="b-cols two">'
        + "".join(para(text) for text in _paragraphs(long, 10, offset=4))
        + "</div>",
        label="Continuation",
        folio="02",
        strip="Bulletin · one, continued",
    )
    sparse_sheet = sheet(
        f'<h1 class="b-title small">{_esc(sparse.title)}</h1>'
        '<div class="b-box tight"><p class="b-label">No pictures</p>'
        "<p>Type, boxes and rules. A page can be finished without an image.</p></div>"
        '<div class="b-cols two">'
        + "".join(para(text) for text in _paragraphs(sparse, 8))
        + "</div>",
        label="Sparse, text only",
        folio="03",
        strip="Bulletin · two",
    )
    media = _images(rich)[:3]
    rich_sheet = sheet(
        '<div class="b-panel"><p class="b-label">Watch · 3 items</p>'
        '<div class="b-tiles">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt="">'
            f"<figcaption>0:{30 + index * 7}</figcaption></figure>"
            for index, url in enumerate(media)
        )
        + "</div></div>"
        f'<h1 class="b-title small">{_esc(rich.title)}</h1>'
        '<div class="b-grid">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt=""></figure>'
            for url in _images(rich)[3:5]
        )
        + "</div>"
        '<div class="b-cols two">'
        + "".join(para(text) for text in _paragraphs(rich, 9))
        + "</div>"
        f'<p class="b-close">END &#9632; · {_esc(_excerpt(rich, 9))}</p>',
        label="Image-led",
        folio="04",
        strip="Bulletin · three",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


DIRECTIONS = {
    "grid": ("Grid", "Swiss grotesque: columns, numerals, rules, no ornament.", grid),
    "pageone": ("Page One", "A magazine: 96 px serif over a bleed, drop cap, pull quote.", pageone),
    "bulletin": ("Bulletin", "A zine: monospace, black bars, boxes, dot leaders.", bulletin),
}

#: The face the composer has measured. A look varies size, leading, measure and colour
#: inside ADR-0066's ranges, but body copy stays in a measured face or the rows stop
#: meaning what the plan reserved (docs/paper-page-design.md, rule 2).
MEASURED = '"source-serif-4", "Iowan Old Style", Georgia, serif'

BASE_CSS = """
* { box-sizing: border-box; }
body { margin:0; background:#191715; color:#e9e0d2;
       font: 400 14px/1.5 ui-sans-serif, system-ui; }
h1,h2,h3,h4,p,figure,blockquote { margin:0; }
.direction { padding: 26px 0 46px; }
.direction > h2 { color:#f2e9d9; font: 600 14px/1.2 ui-sans-serif;
                  letter-spacing:.2em; text-transform:uppercase; margin: 0 0 4px 40px; }
.direction > p { color:#a99a86; font: 400 12.5px/1.5 ui-sans-serif; margin: 0 0 16px 40px; }
.sheets { display:flex; gap:36px; padding: 0 40px 10px; overflow-x:auto; align-items:flex-start; }
.page { margin:0; }
.page figcaption { display:flex; gap:10px; align-items:baseline; color:#bfae97;
                   font: 400 10.5px/1.3 ui-sans-serif; letter-spacing:.14em;
                   text-transform:uppercase; margin: 0 0 7px 1px; }
.page figcaption b { color:#f4ecdd; letter-spacing:.2em; }
.sheet { width:794px; height:1123px; flex:0 0 794px; position:relative;
         overflow:hidden; box-shadow: 0 10px 30px rgba(0,0,0,.42); }
"""

GRID_CSS = """
.sheet.grid { background:#fff; color:#111; padding: 30px 34px 46px;
              font-family:"Helvetica Neue", Helvetica, Arial, sans-serif; }
.g-head { display:flex; justify-content:space-between; align-items:baseline;
          border-bottom:6px solid #111; padding-bottom:6px; }
.g-index { font-size:52px; font-weight:700; letter-spacing:-.04em; line-height:.8; }
.g-running { font-size:8.5px; letter-spacing:.16em; text-transform:uppercase;
             max-width:420px; text-align:right; line-height:1.4; }
.g-main { padding-top:16px; }
.g-title { font-size:41px; line-height:1.0; letter-spacing:-.025em;
           font-weight:700; max-width:15ch; }
.g-title.small { font-size:30px; }
.g-stand { font-size:13.6px; line-height:1.42; margin-top:12px; max-width:56ch; color:#2b2b2b; }
.g-cols { margin-top:16px; column-gap:16px; }
.g-cols.three { column-count:3; }
.g-cols.two { column-count:2; }
.g-cols p { font-family: "source-serif-4", "Iowan Old Style", Georgia, serif;
            font-size:12.2px; line-height:1.5; text-align:left; color:#1b1b1b; }
.g-plate { margin:18px 0 4px; }
.g-plate img { width:100%; height:auto; display:block; }
.g-plate figcaption { font-size:8.8px; letter-spacing:.1em; text-transform:uppercase;
                      margin-top:5px; color:#444; }
.g-dept { display:flex; justify-content:space-between; font-size:8px; letter-spacing:.22em;
          text-transform:uppercase; border-bottom:1px solid #111; padding-bottom:4px;
          margin-bottom:10px; }
.g-cols p.drop::first-letter { float:left; font-size:34px; line-height:.8;
                               padding-right:5px; font-weight:700; }
.g-jump { position:absolute; right:34px; bottom:54px; font-size:8px; letter-spacing:.2em;
          text-transform:uppercase; color:#333; }
.g-close { position:absolute; left:34px; bottom:54px; font-size:8.5px; letter-spacing:.16em;
           text-transform:uppercase; color:#444; }
.g-run { font-size:9px; letter-spacing:.22em; text-transform:uppercase;
         border-top:2px solid #111; padding-top:5px; margin-bottom:4px; }
.g-note { position:absolute; right:34px; bottom:70px; width:150px; border-top:3px solid #111;
          padding-top:6px; }
.g-note span { font-size:8px; letter-spacing:.18em; text-transform:uppercase; }
.g-note p { font-size:9.5px; line-height:1.5; margin-top:6px; }
.g-pair { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:14px 0 6px; }
.g-pair img { width:100%; height:auto; display:block; }
.g-foot { position:absolute; left:34px; right:34px; bottom:16px; display:flex;
          justify-content:space-between; font-size:8px; letter-spacing:.18em;
          text-transform:uppercase; border-top:1px solid #111; padding-top:6px; }
"""

PAGEONE_CSS = """
.sheet.pageone { background:#efe7d8; color:#1d1915; padding: 42px 52px 60px 96px;
                 font-family:"Iowan Old Style", Georgia, serif; }
.p-tab { position:absolute; left:0; top:0; bottom:0; width:34px; background:#b4471f; }
.p-tab { writing-mode: vertical-rl; transform: rotate(180deg); color:#f7efe2;
         font: 600 10px/1 ui-sans-serif; letter-spacing:.34em; text-transform:uppercase;
         writing-mode: vertical-rl; text-align:center; padding:22px 0; }
.p-bleed { margin:0 -52px 18px -96px; height:392px; overflow:hidden; }
.p-bleed img { width:100%; height:100%; object-fit:cover; display:block; }
.p-eyebrow { font: 600 9.5px/1 ui-sans-serif; letter-spacing:.28em; text-transform:uppercase;
             color:#b4471f; margin-bottom:10px; }
.p-cover { font-size:78px; line-height:.9; letter-spacing:-.035em; margin:0 0 14px; }
.p-cover.small { font-size:40px; letter-spacing:-.02em; }
.p-stand { font-size:16.5px; line-height:1.36; font-style:italic; color:#4a3f34;
           max-width:50ch; margin-bottom:20px; }
.p-body { column-gap:24px; }
.p-body.two { column-count:2; }
.p-body.one { column-count:1; max-width:58ch; }
.p-body p { font-family: "source-serif-4", "Iowan Old Style", Georgia, serif;
            font-size:13px; line-height:1.5; text-align:justify; margin-bottom:9px; }
.p-body p.drop::first-letter { float:left; font-size:46px; line-height:.78; padding-right:6px;
                               font-weight:700; }
.p-quote { font-size:25px; line-height:1.22; text-align:center; font-style:italic;
           margin:8px auto 26px; width:84%; color:#2a2119; }
.p-strip { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:20px; }
.p-strip img { width:100%; height:auto; display:block; }
.p-close { position:absolute; left:96px; bottom:56px; font: 400 9px/1 ui-sans-serif;
           letter-spacing:.24em; text-transform:uppercase; color:#6c5f50; }
.p-foot { position:absolute; left:96px; right:52px; bottom:22px; display:flex;
          justify-content:space-between; font: 400 9px/1 ui-sans-serif;
          letter-spacing:.2em; text-transform:uppercase; color:#6c5f50; }
"""

BULLETIN_CSS = """
.sheet.bulletin { background:#f4f1e9; color:#101010; padding: 0 0 40px;
                  font-family:"Menlo", "Courier New", monospace; }
.b-bar { background:#101010; color:#f4f1e9; display:flex; justify-content:space-between;
         padding:9px 26px; font: 700 10px/1 "Menlo", monospace; letter-spacing:.2em;
         text-transform:uppercase; }
.b-main { padding: 22px 26px 0; }
.b-title { font-family:"Arial Black", "Helvetica Neue", sans-serif; font-size:34px;
           line-height:.98; letter-spacing:-.02em; text-transform:uppercase; }
.b-title.small { font-size:24px; }
.b-deck { font-size:11.4px; line-height:1.55; margin:10px 0 14px; max-width:68ch; color:#222; }
.b-box { border:2px solid #101010; padding:10px 12px; margin:0 0 16px; }
.b-box.tight { margin-bottom:14px; }
.b-label { font-size:9px; letter-spacing:.22em; text-transform:uppercase;
           border-bottom:2px solid #101010; padding-bottom:4px; margin-bottom:8px; }
.b-leader { display:flex; justify-content:space-between; font-size:10.6px; line-height:1.85;
            border-bottom:1px dotted #8a857b; }
.b-leader span:last-child { color:#b4471f; }
.b-cols { column-gap:20px; }
.b-cols.two { column-count:2; }
.b-cols p { font-family: "source-serif-4", "Iowan Old Style", Georgia, serif;
            font-size:11.8px; line-height:1.55; text-align:left; margin-bottom:9px; }
.b-slab { margin:14px 0 0; }
.b-slab img { width:100%; height:auto; display:block; }
.b-rule { height:8px; background:#101010; margin-bottom:12px; }
.b-close { margin-top:16px; border-top:2px solid #101010; padding-top:5px; font-size:9px;
           letter-spacing:.22em; text-transform:uppercase; }
.b-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin:12px 0 14px; }
.b-grid figure { margin:0; }
.b-grid img { width:100%; height:auto; display:block; }
.b-grid figcaption { font-size:8px; letter-spacing:.2em; text-transform:uppercase;
                     padding-top:3px; }
.b-panel { border:2px solid #101010; padding:9px 10px; margin:10px 0 14px; }
.b-tiles { display:grid; grid-template-columns:repeat(3,1fr); gap:7px; }
.b-tiles figure { margin:0; }
.b-tiles img { width:100%; height:auto; display:block; }
.b-tiles figcaption { font-size:8px; letter-spacing:.16em; }
"""

CSS = BASE_CSS + GRID_CSS + PAGEONE_CSS + BULLETIN_CSS


def render(scenario: Scenario) -> str:
    picked = pick(scenario)
    blocks = []
    for key, (title, blurb, builder) in DIRECTIONS.items():
        screens = builder(picked)
        sheets = screens.opening + screens.continuation + screens.sparse + screens.rich
        blocks.append(
            f'<section class="direction" id="{key}"><h2>{_esc(title)}</h2>'
            f"<p>{_esc(blurb)} · the same four stories, in the same order</p>"
            f'<div class="sheets">{sheets}</div></section>'
        )
    return (
        '<!doctype html><meta charset="utf-8"><title>Three directions</title>'
        f"<style>{CSS}</style><body>"
        '<h1 style="color:#f2e9d9;font:600 13px/1.2 ui-sans-serif;letter-spacing:.24em;'
        'text-transform:uppercase;margin:26px 0 0 40px">Three directions · one A4 sheet</h1>'
        + "".join(blocks)
        + "</body>"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    scenario = load_scenario(Path(args.scenario))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(scenario))
    out.chmod(0o600)
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    print(json.dumps(dict.fromkeys(DIRECTIONS, "4 sheets")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
