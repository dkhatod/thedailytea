"""Three editorial directions, drawn on one edition's own material.

The workbench can only draw what the reader can already render, and the reader's
visual language (type scale, grid, palette, furniture) has not changed. So a design
comparison needs a surface that is allowed to draw more than the reader can: this
module writes a private HTML prototype, one sheet per page, from real source images
and text. Nothing here is production code and nothing is committed.

Four pages per direction, the same four stories in each:

- **opening** — the edition's longest story, with its own pictures;
- **continuation** — the same story's next page;
- **sparse** — the shortest story with no picture at all;
- **image-rich** — the story that carries the most pictures.

Three directions, deliberately different in type, hierarchy, section identity,
pacing and how a picture earns its space:

- ``register`` — a broadsheet: display masthead, banded lead with a rail, hairline
  rules, running head and folio. Closest to the current reader.
- ``feature`` — a magazine feature: a full-bleed hero, a display headline that
  overlaps it, a drop-cap body, a pull quote in the margin, a numbered section.
- ``notes`` — a text-led paper: a narrow measure against a wide margin, marginalia,
  inset plates with captions in the margin, a type-led opening.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.directions \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --out harness-local/review/directions.html
"""

from __future__ import annotations

import argparse
import html
import json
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


def _text_blocks(item: Item) -> list[str]:
    return [
        str(block.get("text") or "").strip()
        for block in item.body
        if block.get("kind") in {"paragraph", "quote", "heading"}
        and block.get("text")
        and not _is_chrome(str(block.get("text")))
    ]


def _image_blocks(item: Item) -> list[str]:
    return [
        str(block.get("url"))
        for block in item.body
        if block.get("kind") == "image" and block.get("url")
    ]


def pick(scenario: Scenario) -> dict[str, Item]:
    """Four stories that exercise the four page types, from the same edition."""
    items = [scenario.item(item_id) for item_id in scenario.all_item_ids()]
    longest = max(items, key=lambda item: len(item.body))
    sparse = min(
        (item for item in items if item.id != longest.id),
        key=lambda item: (len(_image_blocks(item)), item.word_count),
    )
    rich = max(items, key=lambda item: len(_image_blocks(item)))
    if rich.id in {longest.id, sparse.id}:
        rich = max(
            (item for item in items if item.id not in {longest.id, sparse.id}),
            key=lambda item: len(_image_blocks(item)),
        )
    return {"longest": longest, "sparse": sparse, "rich": rich}


def _paras(item: Item, want: int, offset: int = 0) -> list[str]:
    texts = _text_blocks(item)
    return texts[offset : offset + want]


def _imgs(item: Item, want: int, offset: int = 0) -> list[str]:
    return _image_blocks(item)[offset : offset + want]


def _pull_quote(item: Item, limit: int = 140) -> str:
    """A sentence from the prose that reads as a quotation, with its quotes."""
    for text in _text_blocks(item):
        sentence = text.strip()
        if len(sentence) < 40:
            continue
        cut = sentence[:limit]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        return f"“{cut}…”"
    return ""


def _esc(value: str) -> str:
    return html.escape(value, quote=True)


@dataclass(frozen=True)
class Screens:
    """The four page types, as HTML fragments for one direction."""

    opening: str
    continuation: str
    sparse: str
    rich: str


def _sheet(
    body: str,
    *,
    eyebrow: str,
    folio: str,
    cls: str = "",
    label: str = "",
) -> str:
    """One printed sheet, in a labelled card so pages cannot be mistaken for each other."""
    return (
        f'<figure class="page"><figcaption><b>{_esc(folio)}</b>'
        f"<span>{_esc(label or eyebrow)}</span></figcaption>"
        f'<section class="sheet {cls}" data-page="{_esc(folio)}">'
        f"{body}"
        f'<footer class="folio"><span>{_esc(eyebrow)}</span>'
        f"<span>{_esc(folio)}</span></footer>"
        "</section></figure>"
    )


def register(picked: dict[str, Item]) -> Screens:
    """A broadsheet: masthead, banded lead, a rail, hairline rules."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]
    lead_paras = _paras(long, 2)
    lead_img = _imgs(long, 1)
    rail = _paras(sparse, 2)

    def lead_sheet(paras: list[str], img: list[str], note: str) -> str:
        picture = (
            f'<figure class="plate"><img src="{_esc(img[0])}" alt=""></figure>'
            if img
            else ""
        )
        body = "".join(f"<p>{_esc(text)}</p>" for text in paras)
        return _sheet(
            '<header class="masthead"><span class="rule"></span>'
            "<h1>The Daily Tea</h1>"
            f'<span class="dateline">Friday, 6 November 2026 · No. 1 · {_esc(note)}</span></header>'
            '<div class="band"><div class="lead">'
            f'<h2 class="display">{_esc(long.title)}</h2>'
            f'<p class="deck">{_esc(long.deck or "")}</p>'
            f'<p class="byline">{_esc(long.byline or "")}</p>'
            f"{picture}"
            f'<div class="flow">{body}</div></div>'
            '<aside class="rail"><h3>Also inside</h3>'
            f'<h4>{_esc(sparse.title)}</h4>'
            + "".join(f"<p>{_esc(text)}</p>" for text in rail[:1])
            + "</aside></div>",
            eyebrow="The Daily Tea",
            folio="A1",
            label=f"Opening · {long.title}",
        )

    continuation = _sheet(
        f'<h2 class="run-head">{_esc(long.title)}</h2>'
        '<div class="flow two">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(long, 5, offset=2))
        + "</div>",
        eyebrow="Continued from A1",
        folio="A2",
        label="Continuation · the same story",
    )
    sparse_sheet = _sheet(
        f'<h2 class="display small">{_esc(sparse.title)}</h2>'
        f'<p class="deck">{_esc(sparse.deck or "")}</p>'
        f'<p class="byline">{_esc(sparse.byline or "")}</p>'
        '<div class="flow two">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(sparse, 6))
        + "</div>",
        eyebrow="In brief",
        folio="B1",
        label=f"Sparse text-only · {sparse.title}",
    )
    rich_paras = _paras(rich, 2)
    rich_imgs = _imgs(rich, 2)
    rich_sheet = _sheet(
        f'<h2 class="display small">{_esc(rich.title)}</h2>'
        '<div class="gallery">'
        + "".join(f'<img src="{_esc(url)}" alt="">' for url in rich_imgs)
        + "</div>"
        + "".join(f"<p>{_esc(text)}</p>" for text in rich_paras),
        eyebrow="Pictures",
        folio="C1",
        label=f"Image-rich · {rich.title}",
    )
    return Screens(
        lead_sheet(lead_paras, lead_img, "front page"),
        continuation,
        sparse_sheet,
        rich_sheet,
    )


def feature(picked: dict[str, Item]) -> Screens:
    """A magazine feature: full-bleed hero, overlapping display type, drop cap."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]
    hero = (_imgs(long, 1) or [""])[0]
    opening = _sheet(
        f'<div class="bleed"><img src="{_esc(hero)}" alt=""></div>'
        '<div class="kicker">Feature · The long read</div>'
        f'<h1 class="cover">{_esc(long.title)}</h1>'
        f'<p class="standfirst">{_esc(long.deck or "")}</p>'
        f'<p class="byline">{_esc(long.byline or "")}</p>'
        '<div class="columns">'
        + "".join(
            f'<p class="{"first" if index == 0 else ""}">{_esc(text)}</p>'
            for index, text in enumerate(_paras(long, 2))
        )
        + "</div>",
        eyebrow="01",
        folio="F1",
        cls="feature",
        label="Opening · the same long story",
    )
    continuation = _sheet(
        '<div class="pull">'
        f"{_esc(_pull_quote(long))}</div>"
        '<div class="columns three">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(long, 6, offset=2))
        + "</div>",
        eyebrow="02",
        folio="F2",
        cls="feature",
        label="Continuation · the same story",
    )
    sparse_sheet = _sheet(
        '<div class="kicker">Note</div>'
        f'<h1 class="cover small">{_esc(sparse.title)}</h1>'
        f'<p class="standfirst">{_esc(sparse.deck or "")}</p>'
        "<blockquote class=\"quiet\">"
        + _esc((_paras(sparse, 1) or [""])[0][:180])
        + "…</blockquote>"
        '<div class="columns">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(sparse, 4))
        + "</div>",
        eyebrow="03",
        folio="F3",
        cls="feature",
        label="Sparse text-only",
    )
    rich_sheet = _sheet(
        '<div class="strip">'
        + "".join(
            f'<img src="{_esc(url)}" alt="">' for url in _imgs(rich, 3)
        )
        + "</div>"
        f'<h1 class="cover small">{_esc(rich.title)}</h1>'
        '<div class="columns"><p class="first">'
        + _esc((_paras(rich, 1) or [""])[0])
        + "</p></div>",
        eyebrow="04",
        folio="F4",
        cls="feature",
        label="Image-rich",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


def notes(picked: dict[str, Item]) -> Screens:
    """A text-led paper: narrow measure, wide margin, marginalia, insets."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]
    lead_img = (_imgs(long, 1) or [""])[0]
    opening = _sheet(
        '<header class="ident"><span class="mark">The Daily Tea</span>'
        "<span class=\"section\">Reading · one</span></header>"
        f'<h1 class="quiet-title">{_esc(long.title)}</h1>'
        f'<p class="small-deck">{_esc(long.deck or "")}</p>'
        '<div class="measure">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(long, 3))
        + "</div>"
        '<aside class="margin"><span class="note-label">Note</span>'
        f"<p>{_esc(sparse.title)}</p>"
        f'<img src="{_esc(lead_img)}" alt="">'
        "<p class=\"caption\">The picture prints at the size it was made.</p></aside>",
        eyebrow="one",
        folio="N1",
        cls="notes",
        label="Opening · the same long story",
    )
    continuation = _sheet(
        '<div class="measure"><div class="catch">Continued</div>'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(long, 5, offset=3))
        + "</div>"
        '<aside class="margin"><span class="note-label">Margin</span>'
        "<p>A pull quote belongs here when the writer said it better than the "
        "reporter could.</p></aside>",
        eyebrow="one · continued",
        folio="N2",
        cls="notes",
        label="Continuation · the same story",
    )
    sparse_sheet = _sheet(
        '<header class="ident"><span class="mark">The Daily Tea</span>'
        '<span class="section">Reading · two</span></header>'
        f'<h1 class="quiet-title">{_esc(sparse.title)}</h1>'
        f'<p class="small-deck">{_esc(sparse.deck or "")}</p>'
        '<div class="measure">'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(sparse, 8))
        + "</div>",
        eyebrow="two",
        folio="N3",
        cls="notes",
        label="Sparse text-only",
    )
    rich_sheet = _sheet(
        '<div class="measure">'
        f'<h1 class="quiet-title small">{_esc(rich.title)}</h1>'
        + "".join(f"<p>{_esc(text)}</p>" for text in _paras(rich, 2))
        + "</div>"
        '<aside class="margin plates">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt=""></figure>'
            for url in _imgs(rich, 3)
        )
        + "<p class=\"caption\">Plates print in the margin, never stretched.</p></aside>",
        eyebrow="three",
        folio="N4",
        cls="notes",
        label="Image-rich",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


DIRECTIONS = {
    "register": ("The Register", "A broadsheet: banded lead, rail, hairlines.", register),
    "feature": ("The Feature", "A magazine feature: bleed, display type, drop caps.", feature),
    "notes": ("Field Notes", "Text-led: narrow measure against a wide margin.", notes),
}

CSS = """
:root { --paper:#f7f3e8; --ink:#221d18; --muted:#6f6250; --rule:#221d18;
        --accent:#8c3a12; --hair:rgba(34,29,24,.28); }
* { box-sizing: border-box; }
body { margin:0; background:#2c2823; font-family: "Iowan Old Style", Georgia, serif;
       color: var(--ink); }
h1,h2,h3,h4 { margin:0; font-weight:700; }
p { margin:0 0 9px; hyphens:auto; }
.direction { padding: 28px 0 40px; }
.direction > h2 { color:#f0e9dc; font: 600 15px/1.2 ui-sans-serif, system-ui;
                  letter-spacing:.16em; text-transform:uppercase; margin: 0 0 4px 40px; }
.direction > p { color:#b9ab97; font: 400 13px/1.5 ui-sans-serif, system-ui;
                 margin: 0 0 14px 40px; }
.sheets { display:flex; gap:34px; padding: 0 40px 8px; overflow-x:auto; align-items:flex-start; }
.page { margin:0; }
.page figcaption { display:flex; gap:10px; align-items:baseline; color:#cfc2ad;
                   font: 400 11px/1.3 ui-sans-serif, system-ui; letter-spacing:.1em;
                   text-transform:uppercase; margin: 0 0 8px 2px; }
.page figcaption b { color:#f2e9d9; letter-spacing:.16em; }
.sheet { width:794px; height:1123px; flex:0 0 794px; background: var(--paper);
         position:relative; padding: 34px 44px 46px; overflow:hidden;
         box-shadow: 0 8px 26px rgba(0,0,0,.35); }
.folio { position:absolute; left:44px; right:44px; bottom:16px; display:flex;
         justify-content:space-between; font: 400 10.5px/1 ui-sans-serif, system-ui;
         letter-spacing:.14em; text-transform:uppercase; color: var(--muted); }

/* register */
.rule { display:block; border-top:3px solid var(--rule); margin-bottom:8px; }
.masthead h1 { font-size:58px; line-height:.94; letter-spacing:-.02em; text-align:center; }
.dateline { display:block; text-align:center; font: 400 10px/1.4 ui-sans-serif, system-ui;
            letter-spacing:.18em; text-transform:uppercase; margin:8px 0 12px;
            border-top:1px solid var(--hair); border-bottom:1px solid var(--hair);
            padding:5px 0; }
.band { display:grid; grid-template-columns: 8fr 4fr; gap:22px;
        border-top:1px solid var(--rule); padding-top:12px; }
.display { font-size:35px; line-height:1.02; letter-spacing:-.015em; margin-bottom:8px; }
.display.small { font-size:28px; }
.deck { font-size:15px; font-style:italic; color: var(--muted); margin-bottom:6px; }
.byline { font: 400 10px/1 ui-sans-serif; letter-spacing:.16em; text-transform:uppercase;
          color: var(--muted); margin-bottom:12px; }
.lead .flow { column-count:2; column-gap:20px; }
.flow.two { column-count:2; column-gap:22px; }
.flow p, .band p { font-size:12.6px; line-height:1.46; text-align:justify; }
.plate img { width:100%; display:block; margin-bottom:10px; }
.rail { border-left:1px solid var(--hair); padding-left:16px; }
.rail h3 { font: 400 10px/1 ui-sans-serif; letter-spacing:.18em; text-transform:uppercase;
           color: var(--muted); margin-bottom:8px; }
.rail h4 { font-size:16px; line-height:1.1; margin-bottom:6px; }
.rail p { font-size:11.4px; line-height:1.42; color:#3b332b; }
.run-head { font-size:22px; border-bottom:2px solid var(--rule); padding-bottom:6px;
            margin-bottom:12px; }
.gallery { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:12px; }
.gallery img { width:100%; display:block; }

/* feature */
.feature { padding-top:0; }
.bleed { margin:0 -44px 0; height:430px; overflow:hidden; }
.bleed img { width:100%; height:100%; object-fit:cover; display:block; }
.kicker { font: 600 10.5px/1 ui-sans-serif; letter-spacing:.22em; text-transform:uppercase;
          color: var(--accent); margin:18px 0 10px; }
.cover { font-size:64px; line-height:.92; letter-spacing:-.03em; margin:-64px 0 12px;
         position:relative; color: var(--paper); mix-blend-mode:difference; }
.cover.small { color: var(--ink); mix-blend-mode:normal; font-size:40px; margin:6px 0 10px; }
.standfirst { font-size:17px; line-height:1.35; max-width:74%; color:#3a312a; margin-bottom:8px; }
.columns { column-count:2; column-gap:22px; }
.columns.three { column-count:3; column-gap:18px; }
.feature p { font-size:12.8px; line-height:1.5; text-align:justify; }
.columns p.first::first-letter { float:left; font-size:52px; line-height:.8; padding-right:6px;
                                 font-weight:700; }
.pull { font-size:23px; line-height:1.22; color: var(--ink); margin:0 auto 22px;
        width:76%; text-align:center; font-style:italic; }
.pull::before { content:""; display:block; width:34px; height:2px; background: var(--accent);
                margin:0 auto 12px; }
.quiet { font-size:17px; line-height:1.4; font-style:italic; color:#463a2f;
         margin:0 0 20px; width:78%; }
.strip { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:16px; }
.strip img { width:100%; height:250px; object-fit:cover; display:block; }

/* notes */
.notes { font-family: "Source Serif 4", Georgia, serif; }
.ident { display:flex; justify-content:space-between; align-items:baseline;
         border-bottom:1px solid var(--rule); padding-bottom:6px; margin-bottom:26px; }
.ident .mark { font: 600 11px/1 ui-sans-serif; letter-spacing:.24em; text-transform:uppercase; }
.ident .section { font: 400 10px/1 ui-sans-serif; letter-spacing:.18em;
                  text-transform:uppercase; color: var(--muted); }
.quiet-title { font-size:31px; line-height:1.06; letter-spacing:-.01em; max-width:62%;
               margin-bottom:8px; }
.quiet-title.small { font-size:22px; max-width:100%; }
.small-deck { font-size:13.5px; font-style:italic; color:#5b5044; max-width:58%;
              margin-bottom:22px; }
.measure { width: 470px; }
.measure p { font-size:13px; line-height:1.62; text-align:justify; }
.measure .catch { font: 400 9.5px/1 ui-sans-serif; letter-spacing:.2em;
                  text-transform:uppercase; color: var(--muted); margin-bottom:10px; }
.margin { position:absolute; right:44px; top:150px; width:196px;
          border-top:1px solid var(--rule); padding-top:10px; }
.margin .note-label { font: 400 9px/1 ui-sans-serif; letter-spacing:.22em;
                      text-transform:uppercase; color: var(--accent); }
.margin p { font-size:10.5px; line-height:1.5; color:#4a4037; margin-top:8px; }
.margin img { width:100%; display:block; margin:10px 0 6px; }
.margin .caption { font-size:9.5px; color: var(--muted); font-style:italic; }
.margin.plates figure { margin:0 0 12px; }
.margin.plates img { margin:0; }
"""


def render(scenario: Scenario) -> str:
    picked = pick(scenario)
    blocks = []
    for key, (title, blurb, builder) in DIRECTIONS.items():
        screens = builder(picked)
        sheets = "".join(
            [
                screens.opening,
                screens.continuation,
                screens.sparse,
                screens.rich,
            ]
        )
        blocks.append(
            f'<section class="direction" id="{key}"><h2>{_esc(title)}</h2>'
            f"<p>{_esc(blurb)} · same four stories, same order</p>"
            f'<div class="sheets">{sheets}</div></section>'
        )
    return (
        "<!doctype html><meta charset=\"utf-8\">"
        "<title>Three editorial directions</title>"
        f"<style>{CSS}</style>"
        "<body>"
        "<h1 style=\"color:#f0e9dc;font:600 13px/1.2 ui-sans-serif;letter-spacing:.2em;"
        "text-transform:uppercase;margin:28px 0 0 40px\">Three directions · one edition</h1>"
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
