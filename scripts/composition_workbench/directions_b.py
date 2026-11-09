"""A second set of directions: bigger type, bolder pages, fewer columns.

Set A (``directions.py``) proved the page grammar. This set takes the two things set A
got wrong — type too small to read without squinting, and pages that end in air — and
pushes each direction further, using the same four stories from the same edition:

- **Long Look** — one wide measure at 15 px. A book's page inside a newspaper's sheet:
  margins for the eye, a drop cap, pictures at the full measure with captions in the
  margin. Tests whether a paper can be *quiet* and still hold a reader for a page.
- **Photo Essay** — a picture owns half the sheet at 14 px text. Tests the one-bold-
  gesture rule (ADR `turn`): a picture may be the page's subject, not its decoration.
- **Board** — two columns at 14 px under a 46 px grotesque headline, with colour bars
  for sections and boxed briefs. Tests whether a newspaper can be *legible and loud*
  without becoming a dashboard.

Bigger type costs words per page: three columns at 12 px was ~900 words; two at 14 px is
~600; one at 15 px is ~420. Each direction is designed for that trade rather than
fighting it — fewer columns, longer pages in the reading, not more pages of the same.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.directions_b \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --out harness-local/review/directions-b.html


Retired. Long Look, Photo Essay and Board were drawn before the sheet was measured for
clipped columns, before source pictures were checked for aspect, and before captions were
separated from story titles. `visions.py` replaces them. Kept for the tests.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from composition_workbench.directions import (
    Item,
    Scenario,
    _alt,
    _caption,
    _card,
    _esc,
    _excerpt,
    _headings,
    _images,
    _paragraphs,
    load_scenario,
    pick,
)

SET_B = "B"


@dataclass(frozen=True)
class Screens:
    opening: str
    continuation: str
    sparse: str
    rich: str


# ------------------------------------------------------------------------ longlook


def longlook(picked: dict[str, Item]) -> Screens:
    """One wide measure, 15 px, margins for the eye, pictures at the full measure."""
    long, sparse, rich = picked["longest"], picked["sparse"], picked["rich"]

    def body(texts: list[str], *, drop: bool = False) -> str:
        parts = []
        for index, text in enumerate(texts):
            css = ' class="drop"' if drop and index == 0 else ""
            parts.append(f"<p{css}>{_esc(text)}</p>")
        return "".join(parts)

    def sheet(inner: str, *, folio: str, label: str, running: str) -> str:
        return _card(
            f'<header class="ll-head"><span class="ll-run">{_esc(running)}</span>'
            f'<span class="ll-folio">{_esc(folio)}</span></header>'
            f'<main class="ll-main">{inner}</main>',
            label=label,
            folio=folio,
            cls="longlook",
        )

    opening = sheet(
        '<p class="ll-kicker">The long read</p>'
        f'<h1 class="ll-title">{_esc(long.title)}</h1>'
        f'<p class="ll-stand">{_esc(long.deck or "")}</p>'
        f'<p class="ll-byline">{_esc(long.byline or "")}</p>'
        f'<div class="ll-measure">{body(_paragraphs(long, 3), drop=True)}</div>'
        '<figure class="ll-figure"><img src="'
        + _esc((_images(long) or [""])[0])
        + f'" alt="{_esc(_alt(long, 1))}"></figure>',
        folio="1",
        label="Opening",
        running="One measure · fifteen pixels",
    )
    continuation = sheet(
        f'<div class="ll-measure">{body(_paragraphs(long, 7, offset=3))}</div>'
        '<aside class="ll-note"><span>Margin</span>'
        "<p>A wide measure holds a reader; the margin holds the note that would "
        "otherwise interrupt it.</p></aside>",
        folio="2",
        label="Continuation",
        running="Continued · one measure",
    )
    sparse_sheet = sheet(
        '<p class="ll-kicker">A note</p>'
        f'<h1 class="ll-title small">{_esc(sparse.title)}</h1>'
        f'<p class="ll-stand">{_esc(sparse.deck or "")}</p>'
        f'<div class="ll-measure">{body(_paragraphs(sparse, 4), drop=True)}</div>'
        '<p class="ll-close">&#9632; End</p>',
        folio="3",
        label="Sparse, text only",
        running="Type alone · the page still holds",
    )
    rich_sheet = sheet(
        f'<h1 class="ll-title small">{_esc(rich.title)}</h1>'
        '<figure class="ll-figure"><img src="'
        + _esc(_images(rich)[0] if _images(rich) else "")
        + f'" alt="{_esc(_alt(rich))}"><figcaption>'
        + _esc(_caption(rich))
        + '</figcaption></figure>'
        f'<div class="ll-measure">{body(_paragraphs(rich, 2))}</div>'
        f'<p class="ll-close">&#9632; {_esc(_excerpt(rich, 2))}</p>',
        folio="4",
        label="Image-led",
        running="A picture at the full measure",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


# ----------------------------------------------------------------------- photoessay


def photoessay(picked: dict[str, Item]) -> Screens:
    """A picture owns half the sheet; the text runs two columns at 14 px beneath.

    It leads with the story that carries the most pictures, not the longest one: the
    direction is an argument about pictures, so the material that proves it opens the set.
    """
    long, sparse, rich = picked["rich"], picked["sparse"], picked["longest"]

    def text(texts: list[str], *, columns: int = 2) -> str:
        return (
            f'<div class="pe-cols c{columns}">'
            + "".join(f"<p>{_esc(text)}</p>" for text in texts)
            + "</div>"
        )

    def sheet(inner: str, *, folio: str, label: str, caption: str) -> str:
        return _card(
            f'<main class="pe-main">{inner}</main>'
            f'<footer class="pe-foot"><span>{_esc(caption)}</span>'
            f"<span>{_esc(folio)}</span></footer>",
            label=label,
            folio=folio,
            cls="photoessay",
        )

    hero = _images(long)[0] if _images(long) else ""
    opening = sheet(
        f'<div class="pe-hero"><img src="{_esc(hero)}" alt="{_esc(_alt(long))}">'
        f'<p class="pe-cap">Plate one · {_esc((_headings(long) or ["Opening"])[0])}</p>'
        "</div>"
        f'<h1 class="pe-title">{_esc(long.title)}</h1>'
        f'<p class="pe-stand">{_esc(long.deck or "")}</p>'
        + text(_paragraphs(long, 2)),
        folio="I",
        label="Opening · the picture leads",
        caption="A picture is the page's subject",
    )
    second = _images(long)[1] if len(_images(long)) > 1 else ""
    continuation = sheet(
        f'<div class="pe-band"><img src="{_esc(second)}" alt="{_esc(_alt(long, 1))}"></div>'
        + text(_paragraphs(long, 1, offset=3))
        + f'<p class="pe-note">{_esc(_excerpt(long, 4))}</p>',
        folio="II",
        label="Continuation",
        caption="Continued \u00b7 one band, then type",
    )
    sparse_sheet = sheet(
        f'<h1 class="pe-title small">{_esc(sparse.title)}</h1>'
        f'<p class="pe-stand">{_esc(sparse.deck or "")}</p>'
        + text(_paragraphs(sparse, 7), columns=2)
        + (
            '<p class="pe-note">No picture in this story: the page is type and air, '
            "and says so.</p>"
            if not _images(sparse)
            else f'<p class="pe-note">Least-pictured story · {len(_images(sparse))} '
            "picture(s) left for its later pages.</p>"
        ),
        folio="III",
        label="Sparse, text only",
        caption="Type-led · no gesture available",
    )
    plates = _images(rich)[:2]
    rich_sheet = sheet(
        '<div class="pe-pair">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt="{_esc(_alt(rich, index))}"></figure>'
            for index, url in enumerate(plates)
        )
        + "</div>"
        f'<h1 class="pe-title small">{_esc(rich.title)}</h1>'
        + text(_paragraphs(rich, 5)),
        folio="IV",
        label="Image-led",
        caption="Two plates · each at its own crop",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


# ------------------------------------------------------------------------------ board


def board(picked: dict[str, Item]) -> Screens:
    """Two columns at 14 px under a grotesque headline, colour bars, boxed briefs.

    It leads with the picture story and gives a whole page to briefs: a paper that is loud
    on every sheet is a dashboard, so one page in four is short entries only.
    """
    long, sparse, rich = picked["rich"], picked["longest"], picked["sparse"]

    def text(texts: list[str], *, drop: bool = False) -> str:
        return (
            '<div class="bd-cols">'
            + "".join(
                f'<p class="{"drop" if drop and index == 0 else ""}">{_esc(t)}</p>'
                for index, t in enumerate(texts)
            )
            + "</div>"
        )

    def sheet(inner: str, *, folio: str, label: str, section: str) -> str:
        return _card(
            f'<header class="bd-bar"><span class="bd-sec">{_esc(section)}</span>'
            f'<span class="bd-folio">{_esc(folio)}</span></header>'
            f'<main class="bd-main">{inner}</main>',
            label=label,
            folio=folio,
            cls="board",
        )

    opening = sheet(
        f'<h1 class="bd-title">{_esc(long.title)}</h1>'
        f'<p class="bd-stand">{_esc(long.deck or "")}</p>'
        + text(_paragraphs(long, 4), drop=True)
        + '<div class="bd-briefs"><p class="bd-label">Elsewhere</p>'
        f'<p class="bd-brief"><b>{_esc(sparse.title)}</b> — '
        f'{_esc((_paragraphs(sparse, 1) or [""])[0][:120])}…</p>'
        f'<p class="bd-brief"><b>{_esc(rich.title)}</b> — '
        f'{_esc((_paragraphs(rich, 1) or [""])[0][:120])}…</p>'
        "</div>",
        folio="A1",
        label="Opening",
        section="Reading",
    )
    continuation = sheet(
        '<p class="bd-label">Continued</p>'
        + text(_paragraphs(long, 8, offset=4)),
        folio="A2",
        label="Continuation",
        section="Reading",
    )
    sparse_sheet = sheet(
        '<p class="bd-label">Briefly</p>'
        f'<p class="bd-brief"><b>{_esc(sparse.title)}</b> — '
        f'{_esc((_paragraphs(sparse, 1) or [""])[0][:220])}…</p>'
        f'<p class="bd-brief"><b>{_esc(long.title)}</b> — '
        f'{_esc((_paragraphs(long, 1) or [""])[0][:220])}…</p>'
        f'<p class="bd-brief"><b>{_esc(rich.title)}</b> — '
        f'{_esc((_paragraphs(rich, 1) or [""])[0][:220])}…</p>'
        '<p class="bd-label">One line</p>'
        f'<p class="bd-brief">{_esc((_paragraphs(picked["longest"], 1) or [""])[0][:160])}…</p>',
        folio="B1",
        label="Briefs board",
        section="Briefly",
    )
    rich_sheet = sheet(
        '<div class="bd-slabs">'
        + "".join(
            f'<figure><img src="{_esc(url)}" alt="{_esc(_alt(rich, index))}"></figure>'
            for index, url in enumerate(_images(rich)[:2])
        )
        + "</div>"
        f'<h1 class="bd-title small">{_esc(rich.title)}</h1>'
        + text(_paragraphs(rich, 6)),
        folio="C1",
        label="Image-led",
        section="Pictures",
    )
    return Screens(opening, continuation, sparse_sheet, rich_sheet)


#: A synthetic text-only story. The frozen corpus has no story without a picture, and a
#: sketch that claims "text only" must actually be text only. Five short paragraphs, so
#: one page prints the whole story and says so.
TEXT_ONLY = (
    "A paper without pictures is not a paper missing something. It is a paper making a "
    "different argument: that the sentence is the unit of attention, and that a page can "
    "hold a reader by measure and leading alone.",
    "The measure decides how long a line the eye travels. Too wide and the return sweep "
    "loses its place; too narrow and the rhythm breaks into a list. Sixty to seventy "
    "characters is where most readers stop noticing the line and start reading.",
    "Leading is the second decision. A quiet page opens the lines; a dense page closes "
    "them. Neither is better, but the choice has to be made once and kept, because a "
    "reader feels a change of leading before they can name it.",
    "Hierarchy is the third. Without a picture to carry the eye, the headline, the deck "
    "and the first paragraph do all the work: a drop cap marks the entry, a rule marks "
    "the department, and the folio tells the reader where they are.",
    "That is the whole apparatus. No ornament, no colour field, no photograph. The page "
    "is a page because the type is set with care, and because it ends where it said it "
    "would end.",
)


def _text_only_page(cls: str, title: str, *, folio: str, label: str, extra: str) -> str:
    paragraphs = "".join(f"<p>{_esc(text)}</p>" for text in TEXT_ONLY)
    if cls == "longlook":
        inner = (
            '<p class="ll-kicker">Synthetic fixture</p>'
            f'<h1 class="ll-title small">{_esc(title)}</h1>'
            f'<div class="ll-measure">{paragraphs}</div>'
            f'<p class="ll-close">&#9632; End · complete story</p>'
        )
    elif cls == "photoessay":
        inner = (
            f'<h1 class="pe-title small">{_esc(title)}</h1>'
            f'<div class="pe-cols c2">{paragraphs}</div>'
            f'<p class="pe-note">{_esc(extra)}</p>'
        )
    else:
        inner = (
            f'<h1 class="bd-title small">{_esc(title)}</h1>'
            f'<div class="bd-cols">{paragraphs}</div>'
        )
    return _card(inner, label=label, folio=folio, cls=cls)


def text_only_section() -> str:
    """One text-only story, printed complete, drawn in all three directions."""
    title = "A page of type, and nothing else"
    pages = (
        _text_only_page("longlook", title, folio="T1", label="Text only · complete",
                        extra="")
        + _text_only_page("photoessay", title, folio="T2", label="Text only · complete",
                          extra="Synthetic fixture · no picture · printed complete")
        + _text_only_page("board", title, folio="T3", label="Text only · complete",
                          extra="")
    )
    return (
        '<section class="direction" id="textonly"><h2>Text only, complete</h2>'
        '<p class="about"><b>Synthetic fixture</b> — the frozen corpus has no story without '
        "a picture, so this is a labelled fixture: five paragraphs, printed whole, in each "
        "direction.</p>"
        '<p class="spec">No images · all five paragraphs · the page ends where the story ends</p>'
        f'<div class="sheets">{pages}</div></section>'
    )


DIRECTIONS = {
    "longlook": (
        "Long Look",
        "One measure at 15 px: a book's page on a newspaper sheet.",
        longlook,
    ),
    "photoessay": ("Photo Essay", "A picture owns half the sheet; 14 px type beneath.", photoessay),
    "board": (
        "Board",
        "Two columns at 14 px under a 46 px grotesque headline, colour bars.",
        board,
    ),
}

ABOUT = {
    "longlook": (
        "Quiet newspaper",
        "Can a paper hold a reader for a page without a picture doing the work?",
        "15 px/1.55, one measure of ~62 characters, margins 96 px; leads with the "
        "longest read",
    ),
    "photoessay": (
        "Picture as subject",
        "Is a picture allowed to be the page's subject, not its decoration?",
        "14 px/1.5, two columns, a half-sheet picture, captions in the margin; leads "
        "with the most-pictured story",
    ),
    "board": (
        "Legible and loud",
        "Can a newspaper be loud without becoming a dashboard?",
        "14 px/1.5, two columns, 46 px grotesque, colour section bars, boxed briefs; "
        "leads with the picture story and gives one page to briefs",
    ),
}

CSS = """
* { box-sizing: border-box; }
body { margin:0; background:#17150f; color:#e9e0d2; font: 400 14px/1.55 ui-sans-serif, system-ui; }
h1,h2,h3,p,figure,blockquote { margin:0; }
.sheet { width:794px; height:1123px; flex:0 0 794px; position:relative; overflow:hidden;
         box-shadow: 0 10px 30px rgba(0,0,0,.45); }

/* long look */
.sheet.longlook { background:#fbf8f1; color:#1b1712; padding: 62px 96px 70px;
                  font-family:"source-serif-4", "Iowan Old Style", Georgia, serif; }
.ll-head { position:absolute; top:26px; left:96px; right:96px; display:flex;
           justify-content:space-between; font: 400 9px/1 ui-sans-serif;
           letter-spacing:.24em; text-transform:uppercase; color:#7a6c58; }
.ll-kicker { font: 600 9.5px/1 ui-sans-serif; letter-spacing:.28em; text-transform:uppercase;
             color:#8c3a12; margin-bottom:12px; }
.ll-title { font-size:46px; line-height:.98; letter-spacing:-.022em; margin-bottom:14px; }
.ll-title.small { font-size:31px; }
.ll-stand { font-size:16px; line-height:1.36; font-style:italic; color:#4a3f34; margin-bottom:8px; }
.ll-byline { font: 400 9px/1 ui-sans-serif; letter-spacing:.2em; text-transform:uppercase;
             color:#7a6c58; margin-bottom:22px; }
.ll-measure { max-width:100%; }
.ll-measure p { font-size:15px; line-height:1.55; text-align:justify; margin-bottom:12px; }
.ll-measure p.drop::first-letter { float:left; font-size:66px; line-height:.76; padding-right:8px; }
.ll-figure { margin:22px 0 0; }
.ll-figure img { width:100%; height:auto; display:block; }
.ll-figure figcaption { font: 400 9.5px/1.4 ui-sans-serif; letter-spacing:.14em;
                        text-transform:uppercase; color:#7a6c58; margin-top:6px; }
.ll-note { position:absolute; left:96px; right:96px; bottom:70px; border-top:1px solid #1b1712;
           padding-top:8px; display:flex; gap:18px; align-items:baseline; }
.ll-note span { font: 400 8.5px/1 ui-sans-serif; letter-spacing:.24em; text-transform:uppercase;
                color:#8c3a12; }
.ll-note p { font-size:11px; line-height:1.5; color:#4a3f34; max-width:60%; }
.ll-close { position:absolute; left:96px; bottom:34px; font: 400 9px/1 ui-sans-serif;
            letter-spacing:.22em; text-transform:uppercase; color:#7a6c58; }

/* photo essay */
.sheet.photoessay { background:#f4f1ea; color:#171512; padding: 0 0 52px;
                    font-family:"source-serif-4", "Iowan Old Style", Georgia, serif; }
.pe-main { padding: 0 44px; }
.pe-hero { margin:0 -44px; position:relative; max-height:none; }
.pe-hero img { width:100%; height:auto; display:block; max-height:520px; object-fit:contain; }
.pe-cap { position:absolute; left:44px; bottom:12px; color:#fff;
          font: 400 9px/1.4 ui-sans-serif; letter-spacing:.18em; text-transform:uppercase;
          text-shadow:0 1px 3px rgba(0,0,0,.6); }
.pe-title { font-size:44px; line-height:.98; letter-spacing:-.02em; margin:20px 0 10px; }
.pe-title.small { font-size:29px; }
.pe-stand { font-size:15.5px; line-height:1.38; font-style:italic;
            color:#4a3f34; margin-bottom:16px; }
.pe-cols { column-gap:24px; }
.pe-cols.c2 { column-count:2; }
.pe-cols p { font-size:14px; line-height:1.5; text-align:justify; margin-bottom:10px; }
.pe-band { margin:14px -44px 18px; }
.pe-band img { width:100%; height:auto; display:block; max-height:300px;
               object-fit:contain; }
.pe-pair { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:16px; }
.pe-pair img { width:100%; height:auto; display:block; }
.pe-note { margin-top:18px; font: 400 9.5px/1.5 ui-sans-serif; letter-spacing:.16em;
           text-transform:uppercase; color:#7a6c58; border-top:1px solid #171512; padding-top:8px; }
.pe-foot { position:absolute; left:44px; right:44px; bottom:18px; display:flex;
           justify-content:space-between; font: 400 9px/1 ui-sans-serif;
           letter-spacing:.2em; text-transform:uppercase; color:#6c5f50; }

/* board */
.sheet.board { background:#fff; color:#0f0f0f; padding: 0 0 40px;
               font-family:"source-serif-4", "Iowan Old Style", Georgia, serif; }
.bd-bar { background:#0f0f0f; color:#fff; display:flex; justify-content:space-between;
          padding:10px 30px; font: 700 10px/1 "Helvetica Neue", Arial, sans-serif;
          letter-spacing:.22em; text-transform:uppercase; }
.bd-main { padding: 20px 30px 0; }
.bd-title { font-family:"Helvetica Neue", Helvetica, Arial, sans-serif; font-size:46px;
            line-height:.96; letter-spacing:-.028em; font-weight:700; margin-bottom:12px; }
.bd-title.small { font-size:30px; }
.bd-stand { font-size:14.5px; line-height:1.4; color:#333; margin-bottom:16px; max-width:62ch; }
.bd-cols { column-count:2; column-gap:24px; }
.bd-cols p { font-size:14px; line-height:1.5; text-align:justify; margin-bottom:10px; }
.bd-cols p.drop::first-letter { float:left; font-size:52px; line-height:.78; padding-right:6px;
                                font-weight:700; }
.bd-label { font: 700 9px/1 "Helvetica Neue", Arial, sans-serif; letter-spacing:.24em;
            text-transform:uppercase; border-bottom:3px solid #0f0f0f; padding-bottom:5px;
            margin:18px 0 10px; }
.bd-briefs { margin-top:6px; }
.bd-brief { font-size:12.5px; line-height:1.5; margin-bottom:8px; }
.bd-slabs { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:0 -30px 16px; }
.bd-slabs img { width:100%; height:auto; display:block; }
"""


def render(scenario: Scenario, *, controlled: bool = False) -> str:
    """Editorial studies (each direction picks its own lead) or a controlled comparison.

    In the controlled version all three directions print the **same story and the same
    pictures**, so a difference between pages can only come from the design; in the
    editorial version each direction chooses its lead with a stated reason, so the whole
    paper can be judged. Both are needed: one isolates the design, the other tests the
    selection.
    """
    picked = pick(scenario)
    if controlled:
        longest = picked["longest"]
        picked = {"longest": longest, "sparse": longest, "rich": longest}
    sections = []
    for key, (name, blurb, builder) in DIRECTIONS.items():
        screens = builder(picked)
        sheets = screens.opening + screens.continuation + screens.sparse + screens.rich
        thesis, question, spec = ABOUT[key]
        sections.append(
            f'<section class="direction" id="{key}"><h2>{_esc(name)}</h2>'
            f'<p class="about"><b>{_esc(thesis)}</b> — {_esc(question)}</p>'
            f'<p class="spec">{_esc(spec)}</p>'
            f'<p class="blurb">{_esc(blurb)}</p>'
            f'<div class="sheets">{sheets}</div></section>'
        )
    return (
        '<!doctype html><meta charset="utf-8"><title>Directions, set B</title>'
        f"<style>{BASE + CSS}</style><body>"
        '<h1>Set B · bigger type, bolder pages</h1>'
        '<p class="intro">Same four stories in every direction: the long story\'s opening, its '
        "continuation, a sparse text-only story, and the picture-heavy story. Body copy is "
        "13-15 px on 1.5 leading, and every picture prints as the source made it. These are "
        "studio-only prototypes: the reader cannot draw them yet.</p>"
        + "".join(sections)
        + text_only_section()
        + "</body>"
    )


BASE = """
.direction { padding: 26px 0 46px; }
.direction > h2 { color:#f4ecdd; font: 600 14px/1.2 ui-sans-serif; letter-spacing:.22em;
                  text-transform:uppercase; margin: 0 0 4px 40px; }
.about { color:#ded3c1; margin: 0 40px 2px; font-size:13.5px; max-width:1000px; }
.spec { color:#c9a37a; margin: 0 40px 2px; font-size:12.5px; }
.blurb { color:#8d7f6d; margin: 0 40px 14px; font-size:12px; }
.sheets { display:flex; gap:36px; padding: 0 40px 10px; overflow-x:auto; align-items:flex-start; }
.page { margin:0; }
.page figcaption { display:flex; gap:10px; align-items:baseline; color:#bfae97;
                   font: 400 10.5px/1.3 ui-sans-serif; letter-spacing:.14em;
                   text-transform:uppercase; margin: 0 0 7px 1px; }
.page figcaption b { color:#f4ecdd; letter-spacing:.2em; }
body > h1 { color:#f2e9d9; font: 600 13px/1.2 ui-sans-serif; letter-spacing:.24em;
            text-transform:uppercase; margin:26px 0 8px 40px; }
.intro { color:#a99a86; max-width:900px; margin:0 40px 10px; font-size:13px; }
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--controlled", action="store_true")
    args = parser.parse_args(argv)
    scenario = load_scenario(Path(args.scenario))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(scenario, controlled=args.controlled))
    out.chmod(0o600)
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    print(json.dumps(dict.fromkeys(DIRECTIONS, "4 sheets")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
