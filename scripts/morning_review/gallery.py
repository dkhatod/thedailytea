"""Render the morning review as a gallery wall. Pure data in, HTML out; no I/O, no JS."""
# ruff: noqa: E501, RUF001 - CSS declarations on one line; typographic marks are intentional.

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from html import escape
from pathlib import PurePosixPath

STYLE = """
@font-face{font-family:Fraunces;src:url(fonts/fraunces-600-opsz96.woff2) format("woff2");font-weight:600;font-style:normal}
@font-face{font-family:FrauncesText;src:url(fonts/fraunces-600-opsz44.woff2) format("woff2");font-weight:600;font-style:normal}
@font-face{font-family:Newsreader;src:url(fonts/newsreader-400-opsz16.woff2) format("woff2");font-weight:400;font-style:normal}
:root{--paper:#f2eee4;--ink:#1b221f;--gold:#876223;--hair:rgba(27,34,31,.16);--muted:rgba(27,34,31,.64)}
*{box-sizing:border-box}body{margin:0;background:#ddd8cd;color:var(--ink);font-family:Newsreader,Georgia,serif;-webkit-font-smoothing:antialiased}
.sheet{width:min(100%,1600px);min-height:100vh;margin:0 auto;padding:0 32px 20px;background:var(--paper)}
.truth{display:flex;align-items:baseline;gap:20px;min-height:56px;padding:18px 0 12px;border-bottom:1px solid var(--ink)}
.wordmark{font:600 21px/1 Fraunces,Georgia,serif;white-space:nowrap}
.factline.nightly{display:block;flex-basis:100%;padding-top:4px;color:var(--muted);font-size:13px}
.factline.judgement{display:block;flex-basis:100%;border-top:1px solid var(--hair);padding-top:6px;color:var(--gold)}
.factline{font-size:14px;line-height:1.4;letter-spacing:.01em;min-width:0}
.factline b{font-weight:400;color:var(--gold)}
.sha{border-bottom:1px dotted var(--hair);cursor:help}
.count{margin-left:auto;font:600 13px/1 FrauncesText,Georgia,serif;letter-spacing:.06em;white-space:nowrap}
.exhibit{padding-top:12px}
.mark{margin:6px 0 0;font-size:14px;line-height:1.4;color:var(--gold)}
.mark b{font-weight:600}
.toolbar{display:flex;align-items:baseline;gap:16px;min-height:32px;padding-bottom:8px}
.kicker{margin:0;font:600 12px/1 FrauncesText,Georgia,serif;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);white-space:nowrap}
h1{margin:0;font:600 19px/1.1 FrauncesText,Georgia,serif;letter-spacing:-.01em;white-space:nowrap}
.view{display:flex;align-items:baseline;gap:8px;margin-left:auto;font:600 12px/1 FrauncesText,Georgia,serif;letter-spacing:.08em;text-transform:uppercase;white-space:nowrap}
.view input{position:absolute;opacity:0;width:1px;height:1px}
.view label{padding:7px 10px;border-bottom:1px solid var(--hair);color:var(--muted);cursor:pointer;user-select:none}
.view label.on{border-bottom-color:var(--ink);color:var(--ink)}
.view input:focus-visible + label{outline:2px solid var(--gold);outline-offset:2px}
.marks{display:flex;align-items:baseline;gap:8px;margin:0;white-space:nowrap}
.marks button{font:600 12px/1 FrauncesText,Georgia,serif;letter-spacing:.1em;text-transform:uppercase;background:none;color:var(--ink);border:1px solid var(--hair);padding:7px 12px;cursor:pointer}
.marks button.print{border-bottom:2px solid var(--gold)}
.marks input{width:88px;border:0;border-bottom:1px solid var(--hair);background:none;font-size:13px;padding:7px 2px;color:var(--ink)}
.plates{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;align-items:end;justify-items:center;margin-top:12px}
.plates.before{display:none}
.exhibit:has(.before-input:checked) .plates.after{display:none}
.exhibit:has(.before-input:checked) .plates.before{display:grid}
.exhibit:has(.before-input:checked) label[for^="view-after-"]{border-bottom-color:var(--hair);color:var(--muted)}
.exhibit:has(.before-input:checked) label[for^="view-before-"]{border-bottom-color:var(--ink);color:var(--ink)}
.plate{margin:0;min-width:0;text-align:center}
.plate img{display:block;width:auto;height:auto;max-width:794px;max-height:min(1123px, calc(100vh - 190px));margin:0 auto;border:0;outline:1px solid rgba(27,34,31,.08);cursor:zoom-in}
.caption{display:flex;justify-content:space-between;gap:16px;padding-top:8px;font-size:12px;line-height:1.3;color:var(--muted);text-align:left}
.judge{margin:6px 0 0;padding:8px 10px;border-left:2px solid var(--gold);background:rgba(135,98,35,.07);font-size:12px;line-height:1.45;text-align:left}
.judge p{margin:0 0 4px}.judge p:last-child{margin:0}
.judge b{font-weight:600}
.caption strong{font-weight:400;color:var(--ink)}
.no-before{grid-column:1/-1;font-size:13px;color:var(--muted);padding:12px 0}
.note{margin-top:10px;border-top:1px solid var(--hair);padding-top:8px}
.note summary{font:600 12px/1 FrauncesText,Georgia,serif;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);cursor:pointer;list-style:none}
.note summary::-webkit-details-marker{display:none}
.note summary::after{content:" ＋";color:var(--ink)}
.note[open] summary::after{content:" −"}
.note p{font-size:14px;line-height:1.45;max-width:900px;margin:10px 0 0}
.folio{margin-top:8px;padding-top:8px;border-top:1px solid var(--hair);font-size:12px;color:var(--muted);display:flex;justify-content:space-between;gap:16px}
body.static .marks{display:none}
@media (max-width:700px){
 body{background:var(--paper)}
 .sheet{padding:0 16px 80px}
 .truth{flex-wrap:wrap;gap:8px;padding:12px 0 10px}
 .wordmark{font-size:19px}.factline{font-size:12px;flex:1 1 100%}.count{font-size:12px}
 .gallery{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}
 .exhibit{flex:0 0 100%;min-width:0;scroll-snap-align:start;padding:8px 0 0}
 .toolbar{flex-wrap:wrap;gap:8px 12px;align-items:baseline}
 h1{font-size:17px;white-space:normal}.kicker{font-size:12px}
 .view{margin-left:0}
 .marks{position:fixed;bottom:0;left:0;right:0;z-index:2;justify-content:center;gap:10px;margin:0;padding:10px 16px;background:var(--paper);border-top:1px solid var(--hair)}
 .marks button{min-height:44px;padding:12px 16px}.marks input{width:76px;min-height:44px;font-size:13px}
 .plates{grid-template-columns:minmax(0,1fr);gap:12px;margin-top:8px}
 .plate{min-width:0}
 .plate img{width:100%;max-width:100%;max-height:none}
 .caption{font-size:12px}
}
"""


@dataclass(frozen=True)
class Truth:
    date: str
    state: str
    engine_sha: str
    change: str
    judgement: str = ""
    nightly: str = ""


@dataclass(frozen=True)
class Note:
    heading: str
    sentence: str


@dataclass(frozen=True)
class Plate:
    src: str
    page: int
    section: str
    before_src: str | None
    before_page: int | None
    native_w: int
    native_h: int
    before_date: str = ""
    judge: tuple[str, ...] = ()


@dataclass(frozen=True)
class Exhibit:
    index: int
    title: str
    pages: tuple[int, ...]
    notes: tuple[Note, ...]
    plates: tuple[Plate, ...]
    flagged: bool
    date: str = ""
    prior_date: str = ""
    morning: str = ""
    date_short: str = ""
    #: The spread's own warning, shown beside its title: (names, sentence). Never in a disclosure.
    marks: tuple[str, ...] = ()


def _caption(plate: Plate, *, before: bool) -> str:
    label = (
        f"BEFORE · {plate.before_date} · Page {plate.before_page}"
        if before
        else f"Page {plate.page}"
    )
    return (
        f'<figcaption class="caption"><strong>{escape(label)}</strong>'
        "<span>click to see at 100%</span></figcaption>"
    )


def _plate_html(plate: Plate, *, before: bool) -> str:
    src = plate.before_src if before else plate.src
    if not src:
        return ""
    page = plate.before_page if before else plate.page
    suffix = "-before" if before else ""
    viewer = str(PurePosixPath(src).with_name(f"page-{page:02d}{suffix}-view.html"))
    return (
        '<figure class="plate">'
        f'<a href="{escape(viewer, quote=True)}" title="Open page {page} at exactly 100%">'
        f'<img src="{escape(src, quote=True)}" width="{plate.native_w}" height="{plate.native_h}" '
        f'alt="Page {page} at full size"></a>{_caption(plate, before=before)}{_judge_html(plate, before=before)}</figure>'
    )


def _judge_html(plate: Plate, *, before: bool) -> str:
    """The judge's findings for this page, beside the page itself. Before plates carry none."""
    if before or not plate.judge:
        return ""
    lines = "".join(f"<p>{escape(text)}</p>" for text in plate.judge)
    return f'<div class="judge">{lines}</div>'


def _exhibit_html(exhibit: Exhibit, total: int, *, static: bool) -> str:
    pages = (
        f"Pages {exhibit.pages[0]}"
        if len(exhibit.pages) == 1
        else f"Pages {exhibit.pages[0]}–{exhibit.pages[-1]}"
    )
    after = "".join(_plate_html(plate, before=False) for plate in exhibit.plates)
    before = "".join(_plate_html(plate, before=True) for plate in exhibit.plates)
    if not before:
        before = '<p class="no-before">BEFORE unavailable: the previous reel day is not in this reel.</p>'
    suffix = f"{exhibit.index}"
    after_label = (
        f"After · {exhibit.date_short or exhibit.date}"
        if (exhibit.date_short or exhibit.date)
        else "After"
    )
    before_label = f"Before · {exhibit.prior_date}" if exhibit.prior_date else "Before"
    view = (
        '<div class="view" role="group" aria-label="Compare with yesterday">'
        f'<input type="radio" class="after-input" id="view-after-{suffix}" name="view-{suffix}" checked>'
        f'<label class="on" for="view-after-{suffix}">{escape(after_label)}</label>'
        f'<input type="radio" class="before-input" id="view-before-{suffix}" name="view-{suffix}">'
        f'<label for="view-before-{suffix}">{escape(before_label)}</label></div>'
    )
    mark = ""
    if not static:
        mark = (
            '<form class="marks" method="post" action="/marks">'
            f'<input type="hidden" name="morning" value="{escape(exhibit.morning, quote=True)}">'
            f'<input type="hidden" name="index" value="{exhibit.index}">'
            '<button class="print" type="submit" name="mark" value="print">Print</button>'
            '<button type="submit" name="mark" value="not">Not</button>'
            '<label>one word <input name="word" maxlength="80" '
            f'aria-label="One word for exhibit {exhibit.index}"></label></form>'
        )
    notes = "".join(f"<p>{escape(note.sentence)}</p>" for note in exhibit.notes)
    # A page judged with an unknown fault must say so where the reader is looking: beside the
    # spread's title, never inside the "why this spread was made" disclosure (NX2).
    warning = (
        f'<p class="mark"><b>{escape(exhibit.marks[0])}</b> — {escape(exhibit.marks[1])}</p>'
        if len(exhibit.marks) == 2
        else ""
    )
    return (
        f'<section class="exhibit"><div class="toolbar">'
        f'<p class="kicker">Exhibit {exhibit.index:02d} / {total:02d} · {pages}</p>'
        f"<h1>{escape(exhibit.title)}</h1>{view}{mark}</div>{warning}"
        f'<div class="plates after">{after}</div><div class="plates before">{before}</div>'
        f'<details class="note"><summary>Why this spread was made</summary>{notes}</details></section>'
    )


def render(
    truth: Truth,
    exhibits: Iterable[Exhibit],
    counter: int,
    *,
    static: bool,
) -> str:
    """One gallery wall. `static` hides forms but keeps every reading surface."""
    rows = tuple(exhibits)
    body = "".join(_exhibit_html(exhibit, len(rows), static=static) for exhibit in rows)
    short = truth.engine_sha[:8]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Morning review — {escape(truth.date)}</title>
<style>{STYLE}</style></head><body class="{"static" if static else "interactive"}">
<main class="sheet"><header class="truth">
<span class="wordmark">The Daily Tea</span>
<span class="factline">{escape(truth.date)} · <b>{escape(truth.state)}</b> · ENGINE <span class="sha" title="{escape(truth.engine_sha, quote=True)}">{escape(short)}</span> · {escape(truth.change)}</span>
<span class="count">{counter} / 3 printable</span>
<span class="factline judgement">{escape(truth.judgement)}</span>
{_nightly_html(truth)}
</header><div class="gallery">{body}</div>
<footer class="folio"><span>Predictions open when marks are sent.</span><span>One morning, {len(rows)} spreads.</span></footer>
</main></body></html>"""


def _nightly_html(truth: Truth) -> str:
    """The 05:30 job's own sentence, when it stated one. No sentence, no line."""
    if not truth.nightly:
        return ""
    return f'<span class="factline nightly">{escape(truth.nightly)}</span>'


def render_plate_viewer(morning: str, plate: Plate) -> str:
    """A page at exactly its native pixels; no CSS scaling, no JS."""
    path = PurePosixPath(plate.src)
    name = path.name
    back = "../" * (len(path.parts) - 1) + f"{morning}.html"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(morning)} page {plate.page} at 100%</title>
<style>body{{background:#ddd8cd;margin:0;padding:24px;color:#1b221f;font-family:Georgia,serif}}
a{{font:600 14px/1.4 Georgia,serif;color:#1b221f}}
img{{display:block;width:{plate.native_w}px;height:{plate.native_h}px;margin:20px 0;outline:1px solid rgba(27,34,31,.12)}}</style>
</head><body><a href="{escape(back, quote=True)}">← Back to the morning</a>
<img src="{escape(name, quote=True)}" width="{plate.native_w}" height="{plate.native_h}" alt="Page {plate.page} at exactly 100 percent">
</body></html>"""
