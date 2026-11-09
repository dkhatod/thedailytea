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
.fa-stamp{position:absolute;right:26px;top:64px;border:1px solid #5A1F22;color:#5A1F22;
  padding:5px 8px;font:700 8px 'Helvetica Neue',Arial;letter-spacing:.16em;
  text-transform:uppercase;background:#F6F3EC;z-index:3}
.fa-fact{background:#2B2A1E;color:#F6F3EC;padding:10px 40px;font:400 10px 'Helvetica Neue';
  letter-spacing:.12em;text-transform:uppercase}
.fa-coverpage .page{background:#E7E4DC}
.fa-cover{background:#E7E4DC;flex:1 0 auto;color:#111;flex:1;display:flex;flex-direction:column;
  justify-content:space-between;padding:26px 34px 20px;
  font-family:'Futura','Century Gothic','Avenir Next',sans-serif}
.fa-cover strong{font-size:26px;letter-spacing:-.04em;font-weight:500}
.fa-cover .num{font-size:104px;line-height:.82;letter-spacing:-.05em;color:#2436C8;
  font-weight:500}
.fa-inside{border-top:2px solid #111;padding-top:8px;margin-top:6px}
.fa-inside .small{margin:0 0 6px}
.fa-inside ol{list-style:none;margin:0;padding:0;font-size:12px;line-height:1.35}
.fa-inside li{display:grid;grid-template-columns:18px 1fr auto;gap:8px;padding:4px 0;
  border-bottom:1px solid #CFCFC8}
.fa-inside .n{font-variant-numeric:tabular-nums;color:#2436C8;font-weight:600}
.fa-inside .m{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:#6B6F73;
  white-space:nowrap}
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


def opening(
    story: Item, *, folio: str, label: str, page_note: str, stamp: str = ""
) -> str:
    """One story's opening: its title, its picture, its text, its own ranges."""
    shown = display_lines(_title(story), per_line=13)
    kept = _pick(story, 0, landscape=True)
    figure = pic(story, 0, avail=714, cap=300) if kept is not None else ""
    printed = _paragraphs(story, 3)
    return sheet(
        run("The Daily Tea", f"Opening · {page_note}")
        + (f'<div class="fa-stamp">{_esc(stamp)}</div>' if stamp else "")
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
    """A cover earns its page by doing navigation, not by making a promise.

    The contents list is the work: it tells the reader what is inside, in order, with the
    size of each story. A cover holding a slogan is a wasted sheet; on a one-story edition
    the list has one line, and that is the honest answer to whether the cover earns itself.
    """
    facts = mark_facts(edition)
    pictures = sum(len(_images(item)) for item in edition)
    entries = "".join(
        f'<li><span class="n">{index + 1:02d}</span>'
        f'<span>{_esc(_title(item))}</span>'
        f'<span class="m">{len(_flow(item))} blocks · {len(_images(item))} pic</span></li>'
        for index, item in enumerate(edition[:6])
    )
    more = (
        f'<p class="small" style="margin:6px 0 0">and {facts["stories"] - 6} more</p>'
        if facts["stories"] > 6
        else ""
    )
    return sheet(
        '<div class="fa-cover">'
        '<div><strong>The Daily Tea</strong></div>'
        f'<div class="num">{facts["stories"]:02d}</div>'
        f'<p>{_esc(promise)}</p>'
        '<div class="fa-inside"><p class="small">Inside this edition</p>'
        f"<ol>{entries}</ol>{more}</div>"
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
            opening(story, folio="F1", label="Pair A · direct opening · the story starts on page 1",
                    page_note="page 1"),
            continuation(
                story,
                folio="F2",
                label="Pair A · continuation · same story, blocks 5 to 10",
            ),
            cover(
                edition,
                folio="F3",
                label="Pair B · cover · contents, not a slogan",
                promise=(
                    "Ten stories, pictures where they earn the space, and one long read that "
                    "starts on the next page. Nothing on this page is a story."
                ),
            ),
            opening(
                story,
                folio="F4",
                label="Pair B · identical to F1 · shown again so the delay is visible",
                page_note="page 2 · same page as F1",
                stamp="Identical to F1",
            ),
        ]
    )

    short_compare = "".join(
        [
            opening(short, folio="F5", label="Pair C · direct opening · page 1",
                    page_note="page 1"),
            cover(
                [short],
                folio="F6",
                label="Pair C · cover on a thin edition · one line of contents",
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
        '<p class="note">How to read this page: <b>Pair A</b> is the story printed direct — '
        "opening then continuation. <b>Pair B</b> is a cover followed by an <b>identical copy "
        "of the Pair A opening</b>, printed twice on purpose so you can see exactly what one "
        "page of cover costs. <b>Pair C</b> repeats the test on a one-story, text-only "
        "edition, where a cover has one line of contents and no navigation to do.</p>"
        '<section class="dir" id="faithful"><h2>Source-faithful Spread</h2>'
        '<p class="sub">One item per page. No borrowed quote, no borrowed title, no invented '
        "caption, no claim of an ending. F1 and F4 print the same story, the same picture and "
        "the same paragraph range: that is the control, not a mistake.</p>"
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
