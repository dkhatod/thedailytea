"""Two matched comparisons the vision pass could not answer.

The four visions show what a paper could look like. They cannot answer two questions the
owner has to decide before anything is ported:

1. **Does the Spread read truthfully?** One story, one item, from its own title through its
   own pictures to its own continuation, with the printed block ranges named on the page.
2. **Does a cover earn its delay?** The same opening with a cover in front of it, and the
   same comparison for a short, text-only edition where a cover can promise almost nothing.

Nothing here mixes items, invents a caption, or claims an ending. The delay is printed as a
fact: which page carries the first word of the story.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.faithful \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --aspects harness-local/review/image-aspects.json \\
        --out harness-local/review/faithful.html
"""

from __future__ import annotations

import argparse
from pathlib import Path

from composition_workbench.directions import Item, _paragraphs
from composition_workbench.visions import (
    BASE_CSS,
    PIC_CSS,
    SIGNAL_CSS,
    SPREAD_CSS,
    _esc,
    _flow,
    _images,
    _pick,
    _title,
    display_lines,
    load_aspects,
    load_scenario,
    mark_facts,
    pic,
    spans_note,
)

TEXT_ONLY = (
    "A paper without pictures is not a paper missing something. It is a paper making a "
    "different argument: that the sentence is the unit of attention, and that a page can "
    "hold a reader by measure and leading alone.",
    "The measure decides how long a line the eye travels. Too wide and the return sweep "
    "loses its place; too narrow and the rhythm breaks into a list.",
    "Leading is the second decision. A quiet page opens the lines; a dense page closes "
    "them. Neither is better, but the choice has to be made once and kept.",
    "Hierarchy is the third. Without a picture to carry the eye, the headline, the deck and "
    "the first paragraph do all the work.",
    "That is the whole apparatus. The page is a page because the type is set with care, and "
    "because it ends where it said it would end.",
)

CSS = """
.dx-faithful .page{background:#F6F3EC;color:#2B2A1E;padding:0;display:flex;
  flex-direction:column;font-family:Georgia,'Iowan Old Style',serif}
.fa-run{display:flex;justify-content:space-between;align-items:baseline;padding:20px 40px 10px;
  font:700 9px 'Helvetica Neue',Arial;letter-spacing:.14em;text-transform:uppercase;
  color:#5A1F22}
.fa-head{padding:0 40px;margin-top:10px}
.fa-head h1{margin:0;font-size:92px;line-height:.88;letter-spacing:-.045em;font-weight:400}
.fa-head h1 em{font-style:italic;color:#5A1F22}
.fa-body{padding:14px 40px 0;column-count:2;column-gap:26px;font-size:15px;line-height:1.5;
  text-align:justify;hyphens:auto;flex:1 0 auto}
.fa-body p{margin:0 0 .62em}
.fa-body p:first-child::first-letter{float:left;font-size:70px;line-height:.7;
  padding:.08em .08em 0 0;color:#5A1F22}
.fa-foot{margin-top:auto;padding:12px 40px 18px;display:flex;justify-content:space-between;
  border-top:1px solid #2B2A1E;font:400 9px 'Helvetica Neue',Arial;letter-spacing:.14em;
  text-transform:uppercase}
.fa-fact{background:#2B2A1E;color:#F6F3EC;padding:10px 40px;font:400 10px 'Helvetica Neue';
  letter-spacing:.12em;text-transform:uppercase}
.fa-coverpage .page{background:#E7E4DC}
.fa-cover{background:#E7E4DC;flex:1 0 auto;color:#111;flex:1;display:flex;flex-direction:column;
  justify-content:space-between;padding:26px 34px 20px;
  font-family:'Futura','Century Gothic','Avenir Next',sans-serif}
.fa-cover strong{font-size:26px;letter-spacing:-.04em;font-weight:500}
.fa-cover .num{font-size:180px;line-height:.8;letter-spacing:-.05em;color:#2436C8;font-weight:500}
.fa-cover p{font-size:12.5px;line-height:1.5;max-width:48ch;margin:0}
.fa-cover .small{font-size:9px;letter-spacing:.14em;text-transform:uppercase;color:#555}
.fa-note{padding:10px 40px;font:400 10.5px/1.5 'Helvetica Neue',Arial;color:#5A5A4A;
  border-top:1px solid #C9C4B4}
.fa-short .page{background:#F6F3EC}
"""


def sheet(inner: str, *, folio: str, label: str, cls: str = "") -> str:
    return (
        f'<figure class="sheetframe"><div class="sheet dx-faithful {cls}" data-page="{folio}">'
        f'<div class="page">{inner}</div>'
        f'<div class="sheetfoot"><span>{_esc(label)}</span><span>{_esc(folio)}</span></div>'
        f"</div></figure>"
    )


def run(title: str, right: str) -> str:
    return (
        f'<div class="fa-run"><span>{_esc(title)}</span>'
        f"<span>{_esc(right)}</span></div>"
    )


def opening(story: Item, *, folio: str, label: str, page_note: str) -> str:
    """One story's opening: its title, its picture, its text, its own ranges."""
    shown = display_lines(_title(story), per_line=13)
    kept = _pick(story, 0, landscape=True)
    figure = pic(story, 0, avail=714, cap=300) if kept is not None else ""
    printed = _paragraphs(story, 3)
    return sheet(
        run("The Daily Tea", f"Opening · {page_note}")
        + figure
        + f'<div class="fa-head"><h1>{shown}</h1></div>'
        + f'<div class="fa-body">{"".join(f"<p>{_esc(t)}</p>" for t in printed)}</div>'
        + '<div class="fa-foot"><span>'
        + _esc(_title(story)[:56])
        + "</span><span>"
        + _esc(spans_note(story, [(0, len(printed))]))
        + "</span></div>",
        folio=folio,
        label=label,
    )


def continuation(story: Item, *, folio: str, label: str, start: int = 4) -> str:
    printed = _paragraphs(story, 6, offset=start)
    body = "".join(f"<p>{_esc(t)}</p>" for t in printed)
    tail = pic(story, 1, avail=714, cap=240)
    return sheet(
        run("The Daily Tea", "Continuation")
        + f'<div class="fa-body" style="column-count:3">{body}</div>'
        + tail
        + '<div class="fa-foot"><span>'
        + _esc(_title(story)[:56])
        + "</span><span>"
        + _esc(spans_note(story, [(start, start + len(printed))]))
        + "</span></div>",
        folio=folio,
        label=label,
    )


def cover(edition: list[Item], *, folio: str, label: str, promise: str) -> str:
    """A cover that promises only what the inside pages deliver."""
    facts = mark_facts(edition)
    pictures = sum(len(_images(item)) for item in edition)
    return sheet(
        '<div class="fa-cover">'
        '<div><strong>The Daily Tea</strong></div>'
        f'<div class="num">{facts["stories"]:02d}</div>'
        f'<p>{_esc(promise)}</p>'
        f'<p class="small">{facts["stories"]} '
        f'{"story" if facts["stories"] == 1 else "stories"} · '
        f'{pictures} {"picture" if pictures == 1 else "pictures"} · '
        "the story starts overleaf</p>"
        "</div>",
        folio=folio,
        label=label,
        cls="fa-coverpage",
    )


def text_only_edition() -> Item:
    return Item(
        id="synthetic-text-only",
        title="A page of type, and nothing else",
        source="synthetic fixture",
        body=tuple({"kind": "paragraph", "text": text} for text in TEXT_ONLY),
    )


def render() -> str:
    scenario = load_scenario(Path(SCENARIO))
    edition = [scenario.item(item_id) for item_id in scenario.all_item_ids()]
    story = max(edition, key=lambda item: len(_flow(item)))
    short = text_only_edition()

    matched = "".join(
        [
            opening(story, folio="F1", label="Direct opening · the story starts here",
                    page_note="page 1"),
            continuation(story, folio="F2", label="Direct continuation · same story, blocks 5-10"),
            cover(
                edition,
                folio="F3",
                label="Cover · a promise it can keep",
                promise=(
                    "Ten stories, pictures where they earn the space, and one long read that "
                    "starts on the next page. Nothing on this page is a story."
                ),
            ),
            opening(story, folio="F4", label="Opening after a cover · the story starts here",
                    page_note="page 2, after one page of cover"),
        ]
    )

    short_compare = "".join(
        [
            opening(short, folio="F5", label="Short text-only edition · direct opening",
                    page_note="page 1"),
            cover(
                [short],
                folio="F6",
                label="Short text-only edition · does a cover earn it?",
                promise=(
                    "One story, no pictures. There is nothing for a cover to promise that the "
                    "story does not say on its first page."
                ),
            ),
        ]
    )

    return (
        '<!doctype html><meta charset="utf-8"><title>Faithful comparisons</title>'
        f"<style>{BASE_CSS}{PIC_CSS}{SPREAD_CSS}{SIGNAL_CSS}{CSS}</style>"
        '<body><div class="wrap">'
        '<h1 class="lead">Matched comparisons · one story, and a cover that must earn itself</h1>'
        '<p class="statement">Same material, one at a time.</p>'
        '<p class="thesis">Above: one story printed from its own title through its own '
        "pictures to its own continuation, with the block ranges it printed named on the "
        "page. Then the same opening twice — once direct, once behind a cover — so the delay "
        "is visible. Then the same comparison for a short, text-only edition.</p>"
        '<p class="note">Delay is printed, not argued: F1 carries the first word of the story '
        "on page 1; F4 carries it on page 2.</p>"
        '<section class="dir" id="faithful"><h2>Source-faithful Spread</h2>'
        '<p class="sub">One item per page. No borrowed quote, no borrowed title, no invented '
        "caption, no claim of an ending.</p>"
        f'<div class="strip">{matched}</div></section>'
        '<section class="dir" id="short"><h2>Cover versus direct, on a thin edition</h2>'
        '<p class="sub">A cover can give an edition identity, but it also stands between the '
        "reader and the first story. A short, text-only edition is where a cover has the "
        "least to say.</p>"
        f'<div class="strip">{short_compare}</div></section>'
        "</div></body>"
    )


SCENARIO = "harness-local/corpus/ten-story.scenario.json"


def main(argv: list[str] | None = None) -> None:
    global SCENARIO
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--aspects", default=None)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    SCENARIO = args.scenario
    load_aspects(Path(args.aspects) if args.aspects else None)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render())
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
