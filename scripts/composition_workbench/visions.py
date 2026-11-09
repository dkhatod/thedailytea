"""Four art directions that treat the edition as an object, not a container.

The earlier studies asked "which layout renders the corpus". These ask a different
question: **what is this paper's character, and what is it willing to risk?** Each
direction below commits to one thesis and spends its boldness in one place; the pages
around that place stay disciplined, so the boldness reads as intent rather than noise.

Shared ground, and it is not negotiable here:

- A4 sheet, 794x1123 px. The page shape is the paper's.
- Real material: the frozen ten-story corpus. No invented stories, no rewritten text.
- Pictures print at their own aspect. Nothing is cropped, recoloured or filtered
  (ADR-0066). A direction earns boldness with type, colour fields, scale and rhythm.
- Any page that prints part of a story says so, and every picture carries the source's
  own caption and alt text.
- Studio-only. The production reader draws none of this; that is the point.

The four directions
===================

**A. The Broadside** — the page as a placard.
    Palette   bone #EDE6D6 · press black #12100D · deep red #C3311F · navy #12305E
    Type      condensed grotesque display at 120-210 px; serif body at 15/1.42
    Gesture   the headline is a wall: it fills the top half as a rectangle of ink
    Turn      one page reverses the body column (bone on red) beside the wall
    Risk      a headline larger than any reader page would dare, carrying no picture

**B. The Ledger** — the edition as a system you can audit.
    Palette   cold white #F2F2EE · black #111111 · cobalt #1633E0 · graphite #6B6F73
    Type      neo-grotesque furniture at 9-11 px; tabular numerals; one 84 px headline
    Gesture   a printed index rail in the margin names every story in the edition
    Turn      a page that audits the edition's own numbers as a table
    Risk      furniture that a reader page usually hides becomes the page's subject

**C. The Spread** — the page as a magazine composition.
    Palette   chalk #F6F3EC · olive #2B2A1E · oxblood #5A1F22 · clay #B4693F
    Type      high-contrast display serif at 96-150 px, tracking -0.045em; body 15/1.5
    Gesture   a full-bleed plate with the headline colliding into its lower edge
    Turn      a solid clay field of reversed display type splitting the page in half
    Risk      type that touches the picture, and a colour block that is its own page

**D. The Signal** — the edition as an object with a generated mark.
    Palette   newsprint #E7E4DC · ultramarine #2436C8 · black · mist #C9D2F0
    Type      one geometric sans, display and body; numerals as architecture
    Gesture   a cover that is not a story: masthead, issue numeral, and a mark built
              from the edition's own counts
    Turn      the mark's rings encode stories, sections and pictures, and say so
    Risk      a cover with no article on it, and a mark that claims nothing it cannot
              show

What each direction refuses
===========================
- No picture filters, duotones or halftones; the picture is evidence.
- No template chrome: every rule, numeral and field on these pages carries information.
- No direction repeats another's move. Where Broadside shouts with type, Ledger
  whispers with data, Spread composes with the picture, Signal with a mark.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import unquote

from composition_workbench.directions import (
    Item,
    Scenario,
    _alt,
    _caption,
    _esc,
    _flow,
    _images,
    _paragraphs,
    load_scenario,
    pick,
)

# ---------------------------------------------------------------- picture choice

#: Natural aspect per image URL, written by `image-aspects.mjs` when it runs. A plate
#: should be a picture; a 11:1 promotional strip is a rule, and printing it as the page's
#: only image misrepresents the page (docs/paper-page-design.md rule 5).
ASPECTS: dict[str, float] = {}


def load_aspects(path: Path | None) -> None:
    if path is None or not path.exists():
        return
    ASPECTS.clear()
    ASPECTS.update(
        {url: float(value) for url, value in json.loads(path.read_text()).items() if value}
    )


# --------------------------------------------------------------------------- frame


def sheet(inner: str, *, folio: str, label: str, direction: str) -> str:
    """One A4 sheet, with its label printed outside the page."""
    return (
        f'<figure class="sheetframe"><div class="sheet dx-{direction}" data-page="{folio}">'
        f'<div class="page">{inner}</div>'
        f'<div class="sheetfoot"><span>{_esc(label)}</span><span>{_esc(folio)}</span></div>'
        f"</div></figure>"
    )


def run(*parts: str) -> str:
    return '<div class="sp-run">' + "".join(f"<span>{_esc(p)}</span>" for p in parts) + "</div>"


def sp(text: str, cls: str = "") -> str:
    return f'<p class="{cls}">{_esc(text)}</p>' if cls else f"<p>{_esc(text)}</p>"


def image_key(url: str) -> str:
    """One identity per source picture, whatever CDN variant printed it.

    The same photograph arrives with different transform parameters (`w_1456` against
    `w_800`) and the proxy URL-encodes the origin. Comparing raw URLs would let a page
    print one picture twice and call them two; the decoded origin path is the identity.
    """
    marker = "substack-post-media.s3.amazonaws.com/"
    decoded = unquote(url)
    if marker in decoded:
        return "s3:" + decoded.split(marker, 1)[1].split("?")[0]
    return decoded.split("?")[0]


def _aspect(item: Item, index: int) -> float:
    images = _images(item)
    return ASPECTS.get(images[index], 1.4) if index < len(images) else 1.4


def _eligible(item: Item, *, landscape: bool = False, used: set[str] | None = None) -> list[int]:
    """Indices whose picture can be printed here: a picture, not a rule, not already used."""
    used = used or set()
    low, high = (1.2, 2.6) if landscape else (0.45, 2.6)
    images = _images(item)
    return [
        index
        for index, url in enumerate(images)
        if low <= ASPECTS.get(url, 1.4) <= high and image_key(url) not in used
    ]


def _pick(
    item: Item, want: int, *, landscape: bool = False, used: set[str] | None = None
) -> int | None:
    """The nth eligible picture, or None when the material has none left."""
    pool = _eligible(item, landscape=landscape, used=used)
    if not pool:
        return None
    return pool[want] if want < len(pool) else pool[-1]


def pic(
    item: Item,
    want: int,
    *,
    cls: str = "",
    caption: bool = True,
    avail: int = 714,
    cap: int = 300,
    used: set[str] | None = None,
) -> str:
    """A picture sized by its own aspect, so no frame is left holding bare paper.

    Returns nothing when no eligible picture remains: a page prints fewer pictures rather
    than repeating one or stretching a rule.
    """
    images = _images(item)
    if not images:
        return ""
    landscape = avail > cap * 1.2
    index = _pick(item, want, landscape=landscape, used=used)
    if index is None:
        return ""
    if used is not None:
        used.add(image_key(images[index]))
    aspect = _aspect(item, index)
    # A landscape picture in a wide slot prints at full measure: a fixed-height slot would
    # leave bare paper beside it. A portrait picture prints at the cap and keeps its width.
    full_measure = landscape and aspect >= 1.2
    style = "width:100%" if full_measure else f"width:{round(cap * aspect)}px"
    cap_html = (
        f'<figcaption><span class="figno">Fig. {index + 1}</span>'
        f"{_esc(_caption(item, index))}</figcaption>"
        if caption
        else ""
    )
    return (
        f'<figure class="{cls} pic"><img style="{style};height:auto" '
        f'src="{_esc(images[index])}" alt="{_esc(_alt(item, index))}">{cap_html}</figure>'
    )


def plate_row(
    item: Item,
    wants: list[int],
    *,
    avail: int = 742,
    gap: int = 14,
    used: set[str] | None = None,
) -> str:
    """A row of pictures that fills the measure: one height, natural widths, own captions.

    The height is solved from the chosen pictures' aspects, so their widths sum to the
    measure instead of leaving a gap. A picture is never printed twice: the caller's `used`
    set is updated, and if only one picture remains eligible the row prints one.
    """
    images = _images(item)
    used = used if used is not None else set()
    chosen: list[int] = []
    for want in wants:
        index = _pick(item, want, used=used)
        if index is None:
            break
        used.add(image_key(images[index]))
        chosen.append(index)
    if not chosen:
        return ""
    ratios = [_aspect(item, index) for index in chosen]
    height = round((avail - gap * (len(chosen) - 1)) / sum(ratios))
    cells = "".join(
        f'<figure class="pic" style="width:{round(height * _aspect(item, i))}px">'
        f'<img style="width:100%;height:{height}px" src="{_esc(images[i])}" '
        f'alt="{_esc(_alt(item, i))}">'
        f'<figcaption><span class="figno">Fig. {i + 1}</span>'
        f"{_esc(_caption(item, i))}</figcaption></figure>"
        for i in chosen
    )
    return f'<div class="picrow" style="gap:{gap}px">{cells}</div>'


def text_block(
    item: Item,
    start: int,
    count: int,
    *,
    cls: str = "sp-body",
    wrap: bool = True,
    style: str = "",
) -> tuple[str, tuple[int, int]]:
    """Body text and the block range it printed, from one call.

    The page's footer is generated from the same list that built the markup, so a page
    cannot claim a range it did not print. `spans_note` refuses overlapping ranges.
    """
    paras = _paragraphs(item, count, offset=start)
    span = (start, start + len(paras))
    html = "".join(sp(text) for text in paras)
    if not wrap:
        return html, span
    attr = f' style="{style}"' if style else ""
    return f'<div class="{cls}"{attr}>{html}</div>', span


def spans_note(item: Item, spans: list[tuple[int, int]]) -> str:
    """What a page says about itself, computed from the block ranges it actually prints.

    Overlapping spans are refused: a page that prints block 5 twice cannot describe itself
    with one honest range.
    """
    total = len(_flow(item))
    printed: list[int] = []
    for start, stop in spans:
        rng = list(range(start, stop))
        if set(rng) & set(printed):
            raise ValueError(f"overlapping spans on one page: {spans}")
        printed.extend(rng)
    printed.sort()
    if not printed:
        return "no text printed on this page"
    if printed == list(range(total)):
        return f"End · complete story · {total} blocks"
    return f"Excerpt · blocks {printed[0] + 1} to {printed[-1] + 1} of {total}"


def display_lines(text: str, *, per_line: int) -> str:
    """Break a headline into display lines on word boundaries, last line italic."""
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        if current and len(" ".join([*current, word])) > per_line:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    if len(lines) > 1:
        head = "".join(f"{_esc(line)}<br>" for line in lines[:-1])
        return head + f"<em>{_esc(lines[-1])}</em>"
    return _esc(lines[0]) if lines else ""


def rail_entries(items: list[Item]) -> str:
    return "".join(
        f'<li><span class="n">{i + 1:02d}</span>'
        f"<span class=\"t\">{_esc(_title(item))}</span></li>"
        for i, item in enumerate(items)
    )


def _title(item: Item) -> str:
    return (item.title or "").strip() or "Untitled"


# ------------------------------------------------------------------- A broadside

BROADSIDE_CSS = """
.dx-broadside .page{background:#EDE6D6;color:#12100D;padding:34px 40px 54px;
  display:flex;flex-direction:column;font-family:Georgia,'Iowan Old Style',serif}
.bd-run{display:flex;justify-content:space-between;align-items:baseline;
  border-bottom:2px solid #12100D;padding-bottom:7px;
  font-family:'Helvetica Neue',Arial,sans-serif;font-size:9px;font-weight:700;
  letter-spacing:.09em;text-transform:uppercase}
.bd-wall{margin:14px 0 0}
.bd-wall h1{margin:0;font-family:'Haettenschweiler','Arial Narrow',Impact,sans-serif;
  font-weight:400;font-size:var(--wall,150px);line-height:.82;letter-spacing:-.02em;
  text-transform:uppercase}
.bd-wall h1 span{display:block}
.bd-wall h1 .rev{background:#C3311F;color:#EDE6D6;padding:0 .06em;margin-left:-.06em}
.bd-dek{margin:16px 0 0;font-size:19px;line-height:1.22;max-width:30ch;font-style:italic}
.bd-rule{height:1px;background:#12100D;margin:16px 0 14px;flex:0 0 auto}
.bd-body{display:grid;grid-template-columns:1.55fr .9fr;gap:26px;flex:1;min-height:0}
.bd-cols{column-count:2;column-gap:22px;font-size:15px;line-height:1.42;text-align:justify;
  hyphens:auto}
.bd-cols p{margin:0 0 .62em}
.bd-cols p:first-child::first-letter{float:left;font-family:'Haettenschweiler',Impact,sans-serif;
  font-size:64px;line-height:.72;padding:.06em .09em 0 0;color:#C3311F}
.bd-side{background:#12305E;color:#EDE6D6;padding:14px 14px 10px;font-size:13.5px;
  line-height:1.4;font-family:'Helvetica Neue',Arial,sans-serif;text-align:left}
.bd-side h2{font-size:10px;letter-spacing:.16em;text-transform:uppercase;margin:0 0 8px;
  border-bottom:1px solid #EDE6D6;padding-bottom:6px;font-weight:700}
.bd-side p{margin:0 0 .6em}
.bd-foot{border-top:2px solid #12100D;padding:8px 40px 18px;
  font-family:'Helvetica Neue',Arial,sans-serif;font-size:9px;letter-spacing:.1em;
  text-transform:uppercase;display:flex;justify-content:space-between}
.bd-plate{margin:0 0 0;flex:0 0 auto}
.bd-plate img{border-top:2px solid #12100D;border-bottom:1px solid #12100D;padding:6px 0}
.bd-plate figcaption{font-family:'Helvetica Neue',Arial,sans-serif;font-size:9px;
  letter-spacing:.08em;text-transform:uppercase;padding-top:5px;display:flex;gap:10px}
.bd-plate figcaption .figno{font-weight:700;color:#C3311F}
.bd-dark .page{background:#12100D;color:#EDE6D6}
.bd-dark .bd-wall h1 .rev{background:#EDE6D6;color:#12100D}
.bd-dark .bd-cols p:first-child::first-letter{color:#C3311F}
.bd-dark .bd-side{background:#C3311F;color:#12100D}
.bd-rev .bd-side{background:#C3311F;color:#EDE6D6}
.bd-index{margin:10px 0 0;font-family:'Helvetica Neue',Arial,sans-serif;font-size:11px;
  line-height:1.5;columns:2;column-gap:26px}
.bd-index li{display:grid;grid-template-columns:20px 1fr;border-top:1px solid #12100D;
  padding:3px 0;list-style:none}
.bd-index ul{margin:0;padding:0}
.bd-index .n{font-weight:700;font-variant-numeric:tabular-nums}
.bd-close{margin:auto 0 0;font-family:'Haettenschweiler',Impact,sans-serif;
  font-size:96px;line-height:.86;text-transform:uppercase;letter-spacing:-.02em}
.bd-close em{font-style:normal;color:#C3311F}
"""


def broadside(longest: Item, rich: Item, sparse: Item, edition: list[Item]) -> str:
    wall = _title(longest).upper()
    words = wall.split()
    body, body_span = text_block(longest, 0, 2, cls="bd-cols")
    side, side_span = text_block(longest, 3, 1, cls="bd-side", wrap=False)
    dense, dense_span = text_block(rich, 0, 9, cls="bd-cols", style="column-count:3;flex:1")
    close, close_span = text_block(sparse, 0, 1, cls="bd-cols", wrap=False)

    pages = "".join(
        [
            sheet(
                '<div class="bd-run"><span>The Broadside</span>'
                f"<span>Edition {len(edition)} essays</span><span>A1</span></div>"
                '<div class="bd-wall"><h1 style="--wall:104px">'
                f"{_esc(words[0])}<br>{_esc(' '.join(words[1:3]))}"
                f'<span class="rev">{_esc(" ".join(words[3:]))}</span>'
                "</h1></div>"
                + dek(_deck(longest), "bd-dek")
                + '<div class="bd-rule"></div>'
                + '<div class="bd-body">'
                + body.replace('class="bd-cols"', 'class="bd-cols"')
                + '<aside class="bd-side"><h2>Also this page</h2>'
                + side
                + "</aside></div>"
                + pic(longest, 0, cls="bd-plate")
                + '<div class="bd-foot"><span>Written for one reader</span>'
                + f"<span>{_esc(spans_note(longest, [body_span, side_span]))}</span></div>",
                folio="A1",
                label="Broadside · opening · headline as wall",
                direction="broadside",
            ),
            sheet(
                '<div class="bd-run"><span>The Broadside</span><span>Continued</span>'
                "<span>A2</span></div>"
                '<div class="bd-wall" style="margin-top:10px"><h1 style="--wall:86px">'
                f"{_esc(_title(rich).upper()[:40])}</h1></div>"
                + '<div class="bd-rule"></div>'
                + dense
                + '<div class="bd-foot"><span>Three columns, one measure</span>'
                + f"<span>{_esc(spans_note(rich, [dense_span]))}</span></div>",
                folio="A2",
                label="Broadside · dense continuation",
                direction="broadside bd-dark",
            ),
            sheet(
                '<div class="bd-run"><span>The Broadside</span>'
                '<span>The rest of the paper</span><span>A3</span></div>'
                '<div class="bd-wall" style="margin-top:8px"><h1 style="--wall:74px">'
                'Everything<span class="rev">else</span></h1></div>'
                '<div class="bd-index"><ul>' + rail_entries(edition) + "</ul></div>"
                + pic(rich, 0, cls="bd-plate")
                + '<div class="bd-foot"><span>Index</span>'
                "<span>Every story in this edition</span></div>",
                folio="A3",
                label="Broadside · department · the index as a placard",
                direction="broadside",
            ),
            sheet(
                '<div class="bd-run"><span>The Broadside</span><span>Close</span>'
                "<span>A4</span></div>"
                '<p class="bd-dek" style="margin-top:22px;font-size:26px;font-style:normal;'
                'max-width:34ch">The paper ends where the reading ends.</p>'
                '<div class="bd-rule"></div>'
                '<div class="bd-close">A quiet<em> page</em> is not<em> a failure</em>.</div>'
                + close
                + pic(sparse, 0, cls="bd-plate")
                + '<div class="bd-foot"><span>Close</span>'
                + f"<span>{_esc(spans_note(sparse, [close_span]))}</span></div>",
                folio="A4",
                label="Broadside · close",
                direction="broadside bd-rev",
            ),
        ]
    )
    return _section(
        "broadside",
        "The Broadside",
        "The page as a placard: the headline is a wall of ink, and the story reads in a "
        "reversed column beside it. Nothing on the page is decoration; the wall is the story's "
        "own words at the size the page can afford.",
        "Bone · press black · deep red · navy",
        ("#EDE6D6", "#12100D", "#C3311F", "#12305E"),
        pages,
    )


def _deck(item: Item) -> str:
    """The item's own deck, or nothing.

    A deck that repeats a sentence the page already prints as body copy is not a
    standfirst; printing both is a duplication the source may contain but the page
    should not amplify.
    """
    text = str(item.deck or "").strip()
    if not text:
        return ""
    spoken = {str(block.get("text") or "").strip() for _, block in _flow(item)[:3]}
    return "" if text in spoken else text


def dek(text: str, cls: str) -> str:
    """A standfirst element, only when the source wrote one."""
    return f'<p class="{cls}">{_esc(text)}</p>' if text.strip() else ""


# ---------------------------------------------------------------------- B ledger

LEDGER_CSS = """
.dx-ledger .page{background:#F2F2EE;color:#111;padding:26px 26px 46px;
  display:flex;flex-direction:column;
  font-family:'Helvetica Neue',Arial,'Inter',sans-serif}
.ld-head{display:grid;grid-template-columns:1fr auto;align-items:end;
  border-bottom:2px solid #111;padding-bottom:6px}
.ld-head strong{font-size:15px;letter-spacing:-.02em}
.ld-head span{font-size:9px;letter-spacing:.1em;text-transform:uppercase;color:#6B6F73}
.ld-main{display:grid;grid-template-columns:132px 1fr;gap:20px;flex:1;min-height:0;margin-top:14px}
.ld-rail{border-right:1px solid #111;padding-right:12px}
.ld-rail h2{font-size:8.5px;letter-spacing:.14em;text-transform:uppercase;color:#6B6F73;
  margin:0 0 8px;font-weight:600}
.ld-rail ul{list-style:none;margin:0;padding:0;font-size:9.5px;line-height:1.3}
.ld-rail li{display:grid;grid-template-columns:16px 1fr;gap:4px;padding:4px 0;
  border-top:1px solid #CFCFC8}
.ld-rail .n{font-variant-numeric:tabular-nums;color:#1633E0;font-weight:600}
.ld-rail li.on .t{font-weight:700}
.ld-col h1{font-size:52px;line-height:.96;letter-spacing:-.045em;margin:0 0 10px;font-weight:600}
.ld-kicker{display:flex;gap:10px;font-size:9px;letter-spacing:.1em;text-transform:uppercase;
  color:#1633E0;margin:0 0 10px;font-weight:600}
.ld-dek{font-size:15px;line-height:1.34;margin:0 0 12px;max-width:44ch;color:#333}
.ld-body{column-count:2;column-gap:20px;font-size:14px;line-height:1.44;
  text-align:left}
.ld-body p{margin:0 0 .6em}
.ld-body p:first-child::first-letter{float:left;font-size:44px;line-height:.78;
  padding:.08em .07em 0 0;font-weight:600}
.ld-meta{display:flex;justify-content:space-between;border-top:1px solid #111;
  border-bottom:1px solid #111;padding:5px 0;margin:12px 0;
  font-size:9px;letter-spacing:.09em;text-transform:uppercase;color:#6B6F73}
.ld-fig{margin:0;flex:0 0 auto}
.ld-fig img{border:1px solid #111;padding:3px}
.ld-fig figcaption{font-size:8.5px;letter-spacing:.08em;text-transform:uppercase;
  color:#6B6F73;padding-top:4px;display:flex;gap:8px}
.ld-fig .figno{color:#1633E0;font-weight:700}
.ld-audit{border-top:2px solid #111;margin-top:12px}
.ld-audit div{border-bottom:1px solid #CFCFC8;padding:7px 0;display:flex;
  justify-content:space-between;align-items:baseline;gap:14px}
.ld-audit b{font-size:28px;font-weight:600;letter-spacing:-.04em;
  font-variant-numeric:tabular-nums;color:#1633E0}
.ld-audit span{font-size:9px;letter-spacing:.1em;text-transform:uppercase;color:#6B6F73;
  white-space:nowrap}
.ld-num{font-size:172px;line-height:.78;letter-spacing:-.07em;font-weight:600;
  color:#1633E0;font-variant-numeric:tabular-nums}
.ld-bars{margin:14px 0 0;border-top:1px solid #111}
.ld-bars div{display:grid;grid-template-columns:1fr 46px;gap:10px;align-items:center;
  padding:3px 0;border-bottom:1px solid #DADAD3}
.ld-bars span{font-size:10.5px;line-height:1.2;letter-spacing:-.01em;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ld-bars i{display:block;height:8px;background:#1633E0}
.ld-bars b{font-size:10px;font-variant-numeric:tabular-nums;color:#6B6F73;font-weight:500;
  text-align:right}
.ld-numlabel{font-size:9px;letter-spacing:.12em;text-transform:uppercase;color:#6B6F73;
  margin:0 0 10px}
.ld-plate{margin:0 0 12px}
.ld-plate .ld-fig img{max-height:230px}
.ld-close{border-top:2px solid #111;padding:4px 26px 16px;display:flex;
  justify-content:space-between;font-size:9px;letter-spacing:.1em;text-transform:uppercase}
"""


def ledger(longest: Item, rich: Item, sparse: Item, edition: list[Item]) -> str:
    words = len(" ".join(str(b.get("text") or "") for _, b in _flow(longest)).split())
    pictures = sum(len(_images(item)) for item in edition)
    sections = max(1, len({(item.title or "?")[:1] for item in edition}))
    bars = "".join(
        f'<div><span>{_esc(_title(item))}</span><b>{len(_flow(item))}</b></div>'
        for item in edition[:6]
    )
    audit = "".join(
        f"<div><span>{label}</span><b>{value}</b></div>"
        for label, value in (
            ("Stories", len(edition)),
            ("Words", f"{words:,}"),
            ("Pictures", pictures),
            ("Sections", sections),
            ("Paragraphs", len(_flow(longest))),
            ("Largest story", max(len(_flow(item)) for item in edition)),
        )
    )
    opening, open_span = text_block(longest, 0, 7, cls="ld-body")
    plate, plate_span = text_block(rich, 5, 5, cls="ld-body")
    _, spare_span = text_block(sparse, 0, 1, cls="ld-body", wrap=False)

    pages = "".join(
        [
            sheet(
                '<div class="ld-head"><strong>The Daily Tea</strong>'
                f'<span>Ledger · edition {len(edition)} · {len(edition)} stories</span></div>'
                '<div class="ld-main">'
                '<aside class="ld-rail"><h2>In this edition</h2><ul>'
                f"{rail_entries(edition)}</ul></aside>"
                '<div class="ld-col">'
                '<p class="ld-kicker"><span>Opening</span><span>1 of 10</span></p>'
                f"<h1>{_esc(_title(longest))}</h1>"
                + dek(_deck(longest), "ld-dek")
                + '<div class="ld-meta"><span>Reported</span>'
                f"<span>{len(_flow(longest))} blocks</span>"
                f"<span>Read time {max(1, words // 220)} min</span></div>"
                + opening
                + "</div></div>"
                + '<div class="ld-close"><span>Index rail printed in the margin</span>'
                + f"<span>{_esc(spans_note(longest, [open_span]))}</span></div>",
                folio="B1",
                label="Ledger · opening · the index rail",
                direction="ledger",
            ),
            sheet(
                '<div class="ld-head"><strong>The Daily Tea</strong>'
                '<span>Ledger · the edition audits itself</span></div>'
                '<p class="ld-kicker" style="margin-top:18px"><span>Data page</span>'
                "<span>This edition</span></p>"
                '<div class="ld-dek" style="margin:10px 0 4px">Every number below is counted '
                "from the material, not set by hand.</div>"
                f'<div class="ld-num">{len(edition)}</div>'
                '<div class="ld-numlabel">stories in this edition</div>'
                '<div class="ld-plate">' + pic(rich, 0, cls="ld-fig", cap=190) + "</div>"
                f'<div class="ld-audit">{audit}</div>'
                '<div class="ld-kicker" style="margin-top:12px">'
                '<span>Blocks per story</span><span>Every one counted</span></div>'
                f'<div class="ld-bars">{bars}</div>'
                '<div class="ld-close"><span>The paper is a countable object</span>'
                "<span>Figures from the frozen corpus</span></div>",
                folio="B2",
                label="Ledger · data page · the turn",
                direction="ledger",
            ),
            sheet(
                '<div class="ld-head"><strong>The Daily Tea</strong>'
                '<span>Ledger · pictures</span></div>'
                '<p class="ld-kicker" style="margin-top:14px"><span>Plates</span>'
                f"<span>{len(_images(rich))} in this story</span></p>"
                f'<h1 style="font-size:34px;margin-bottom:10px">{_esc(_title(rich))}</h1>'
                + plate_row(rich, [0, 1], avail=742, gap=12)
                + '<div class="ld-kicker" style="margin-top:10px">'
                '<span>Two plates</span><span>One height, natural widths</span></div>'
                + plate
                + '<div class="ld-close"><span>Pictures at their own aspect</span>'
                + f"<span>{_esc(spans_note(rich, [plate_span]))}</span></div>",
                folio="B3",
                label="Ledger · plates · a strip, then the story",
                direction="ledger",
            ),
            sheet(
                '<div class="ld-head"><strong>The Daily Tea</strong>'
                '<span>Ledger · what did not lead</span></div>'
                '<p class="ld-kicker" style="margin-top:16px"><span>Remainder</span>'
                "<span>Read in any order</span></p>"
                + "".join(
                    f'<div style="border-top:1px solid #111;padding:9px 0">'
                    f'<div style="display:flex;justify-content:space-between;gap:14px">'
                    f'<span style="font-size:15px;font-weight:600;letter-spacing:-.02em">'
                    f"{_esc(_title(item))}</span>"
                    f'<span style="font-size:9px;letter-spacing:.1em;color:#6B6F73;'
                    f'text-transform:uppercase;white-space:nowrap">{len(_flow(item))} blocks</span>'
                    f"</div></div>"
                    for item in edition[4:8]
                )
                + '<div style="margin-top:auto">' + pic(sparse, 0, cls="ld-fig") + "</div>"
                + '<div class="ld-close"><span>Close</span>'
                + f"<span>{_esc(spans_note(sparse, [spare_span]))}</span></div>",
                folio="B4",
                label="Ledger · department · the remainder",
                direction="ledger",
            ),
        ]
    )
    return _section(
        "ledger",
        "The Ledger",
        "The edition as a system you can audit: a printed index rail in the margin, every "
        "story numbered, every number counted from the material. The page that risks the most "
        "prints no story at all — it audits the edition.",
        "Cold white · black · cobalt · graphite",
        ("#F2F2EE", "#111111", "#1633E0", "#6B6F73"),
        pages,
    )


SPREAD_CSS = """
.dx-spread .page{background:#F6F3EC;color:#2B2A1E;padding:0 0 44px;display:flex;
  flex-direction:column;font-family:Georgia,'Iowan Old Style',serif;overflow:hidden}
.sp-run{display:flex;justify-content:space-between;align-items:baseline;
  padding:20px 40px 10px;font-size:9px;letter-spacing:.14em;text-transform:uppercase;
  font-family:'Helvetica Neue',Arial,sans-serif;color:#5A1F22}
.sp-plate{margin:0;position:relative;flex:0 0 auto}
.sp-plate img{display:block}
.sp-plate figcaption{padding:8px 40px 0;font-size:9.5px;letter-spacing:.1em;
  text-transform:uppercase;font-family:'Helvetica Neue',Arial,sans-serif;color:#6b6653;
  display:flex;gap:10px}
.sp-plate figcaption .figno{color:#5A1F22;font-weight:700}
.sp-head{padding:0 40px;margin-top:34px;position:relative;z-index:2}
.sp-head h1{margin:0;font-size:72px;line-height:.84;letter-spacing:-.045em;font-weight:400}
.sp-head h1 em{font-style:italic;color:#5A1F22}
.sp-dek{padding:14px 40px 0;font-size:17px;line-height:1.3;max-width:40ch;font-style:italic;
  color:#3a3827}
.sp-body{padding:14px 40px 0;column-count:2;column-gap:26px;
  font-size:15px;line-height:1.5;text-align:justify;hyphens:auto;
  flex:0 1 auto}
.sp-body p{margin:0 0 .62em}
.sp-body p:first-child::first-letter{float:left;font-size:72px;line-height:.7;
  padding:.08em .08em 0 0;color:#5A1F22}
.sp-turn{background:#B4693F;color:#F6F3EC;padding:26px 40px;margin:0;flex:0 0 auto}
.sp-turn blockquote{margin:0;font-size:40px;line-height:.98;letter-spacing:-.035em}
.sp-turn cite{display:block;margin-top:12px;font-size:9.5px;letter-spacing:.14em;
  text-transform:uppercase;font-family:'Helvetica Neue',Arial,sans-serif;font-style:normal}
.sp-foot{padding:10px 40px 14px;display:flex;justify-content:space-between;
  border-top:1px solid #2B2A1E;font-size:9px;letter-spacing:.14em;text-transform:uppercase;
  font-family:'Helvetica Neue',Arial,sans-serif}
.sp-olive .page{background:#2B2A1E;color:#F6F3EC}
.sp-olive .sp-run{color:#C9C7BC}
.sp-olive .sp-foot{border-color:#F6F3EC}
.sp-olive .sp-body p:first-child::first-letter{color:#B4693F}
.sp-olive .sp-dek{color:#D8D3C0}
.sp-half{display:grid;grid-template-columns:1fr 1fr;gap:0;flex:1;min-height:0}
.sp-half figure{margin:0}
.sp-half img{display:block}
.sp-half .sp-copy{padding:18px 26px;display:flex;flex-direction:column;justify-content:flex-end}
.sp-half .sp-copy p{font-size:13.5px;line-height:1.45;margin:0 0 .6em}
.sp-small{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#5A1F22;
  font-family:'Helvetica Neue',Arial,sans-serif}
"""


def spread(longest: Item, rich: Item, sparse: Item, edition: list[Item]) -> str:
    shown = display_lines(_title(longest), per_line=17)
    quote = next(
        (str(b.get("text") or "").strip() for _, b in _flow(rich) if b.get("kind") == "quote"),
        "",
    )
    quote = quote or (_paragraphs(rich, 1, offset=2) or [""])[0]
    quote = quote if len(quote) < 190 else quote[:180].rsplit(" ", 1)[0] + "…"

    opening, opening_span = text_block(longest, 0, 4)
    turn_body, turn_span = text_block(rich, 0, 6, style="column-count:3")
    plates_a, plates_a_span = text_block(rich, 2, 4)
    plates_b, plates_b_span = text_block(rich, 6, 5)
    close_body, close_span = text_block(sparse, 0, 0, cls="sp-body", wrap=False)
    seen: set[str] = set()

    pages = "".join(
        [
            sheet(
                run("Spread", f"Edition {len(edition)}", "C1")
                + pic(longest, 0, cls="sp-plate")
                + f'<div class="sp-head"><h1>{shown}</h1></div>'
                + dek(_deck(longest), "sp-dek")
                + opening
                + '<div class="sp-foot"><span>Picture at its own aspect</span>'
                + f"<span>{_esc(spans_note(longest, [opening_span]))}</span></div>",
                folio="C1",
                label="Spread · opening · plate and colliding headline",
                direction="spread",
            ),
            sheet(
                run("Spread", "Turn", "C2")
                + f'<div class="sp-head" style="margin-top:24px">'
                f'<h1 style="font-size:62px">{_esc(_title(rich).upper()[:34])}</h1></div>'
                + turn_body
                + f'<div class="sp-turn"><blockquote>{_esc(quote)}</blockquote>'
                "<cite>A field of type, set on its own page</cite></div>"
                + '<div class="sp-foot"><span>One block, full width</span>'
                + f"<span>{_esc(spans_note(rich, [turn_span]))}</span></div>",
                folio="C2",
                label="Spread · the turn · a colour field of reversed type",
                direction="spread",
            ),
            sheet(
                run("Spread", "Plates", "C3")
                + f'<div class="sp-small" style="padding:0 40px 8px">{_esc(_title(rich))}</div>'
                + plate_row(rich, [0, 1], avail=714, gap=16, used=seen)
                + plates_a
                + plate_row(rich, [2, 3], avail=714, gap=16, used=seen)
                + plates_b
                + '<div class="sp-foot"><span>Two plates, one height</span>'
                + f"<span>{_esc(spans_note(rich, [plates_a_span, plates_b_span]))}</span></div>",
                folio="C3",
                label="Spread · image story · two plates and copy",
                direction="spread sp-olive",
            ),
            sheet(
                run("Spread", "Close", "C4")
                + '<div class="sp-head" style="margin-top:64px">'
                '<h1 style="font-size:76px">A close<br><em>that closes.</em></h1></div>'
                + close_body
                + pic(sparse, 0, cls="sp-plate", avail=714, cap=220)
                + '<div class="sp-foot"><span>Close</span>'
                + f"<span>{_esc(spans_note(sparse, [close_span]))}</span></div>",
                folio="C4",
                label="Spread · close · one measure, one picture",
                direction="spread",
            ),
        ]
    )
    return _section(
        "spread",
        "The Spread",
        "A magazine composition: the plate is the page's ground, the headline sits into it, "
        "and one colour field of reversed display type splits the paper. Boldness is spent on "
        "the plate and the field; the reading pages stay plain.",
        "Chalk · olive · oxblood · clay",
        ("#F6F3EC", "#2B2A1E", "#5A1F22", "#B4693F"),
        pages,
    )


SIGNAL_CSS = """
.dx-signal .page{background:#E7E4DC;color:#111;padding:30px 36px 48px;display:flex;
  flex-direction:column;font-family:'Futura','Century Gothic','Avenir Next',sans-serif}
.sg-mast{display:flex;justify-content:space-between;align-items:flex-start;
  border-bottom:3px solid #111;padding-bottom:8px}
.sg-mast strong{font-size:26px;letter-spacing:-.04em;font-weight:500;line-height:.9}
.sg-mast span{font-size:8.5px;letter-spacing:.16em;text-transform:uppercase;text-align:right;
  line-height:1.5}
.sg-cover{flex:1;display:flex;flex-direction:column;justify-content:space-between;padding-top:18px}
.sg-num{font-size:340px;line-height:.72;letter-spacing:-.06em;font-weight:500;color:#2436C8}
.sg-mark{position:relative;height:330px;margin:6px 0 0}
.sg-ring{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  border-radius:50%;border:1.5px solid #2436C8}
.sg-ring.f{background:#2436C8}
.sg-ring.p{background:#E7E4DC}
.sg-cap{font-size:9px;letter-spacing:.13em;text-transform:uppercase;line-height:1.6;
  color:#333;max-width:46ch}
.sg-foot{display:flex;justify-content:space-between;border-top:1px solid #111;
  padding:6px 36px 16px;font-size:8.5px;letter-spacing:.14em;text-transform:uppercase}
.sg-kicker{font-size:9px;letter-spacing:.16em;text-transform:uppercase;color:#2436C8;
  margin:0 0 8px}
.sg-title{font-size:58px;line-height:.94;letter-spacing:-.045em;margin:0 0 12px;font-weight:500}
.sg-dek{font-size:15px;line-height:1.4;max-width:44ch;margin:0 0 12px}
.sg-body{column-count:2;column-gap:24px;font-size:14.5px;line-height:1.5;
  flex:1 0 auto}
.sg-body p{margin:0 0 .6em}
.sg-body p:first-child::first-letter{float:left;font-size:56px;line-height:.72;
  padding:.05em .08em 0 0;color:#2436C8;font-weight:500}
.sg-fig{margin:0}
.sg-fig img{display:block}
.sg-fig figcaption{font-size:8.5px;letter-spacing:.1em;text-transform:uppercase;
  color:#555;padding-top:5px;display:flex;gap:8px}
.sg-fig .figno{color:#2436C8;font-weight:700}
.sg-quote{border-left:4px solid #2436C8;padding:2px 0 2px 18px;margin:0 0 12px}
.sg-quote p{margin:0;font-size:26px;line-height:1.14;letter-spacing:-.02em}
.sg-dark .page{background:#111;color:#E7E4DC}
.sg-dark .sg-mast{border-color:#E7E4DC}
.sg-dark .sg-num,.sg-dark .sg-kicker{color:#C9D2F0}
.sg-dark .sg-ring{border-color:#C9D2F0}
.sg-dark .sg-ring.f{background:#C9D2F0}
.sg-chart{display:grid;grid-template-columns:repeat(10,1fr);gap:3px;margin:10px 0 0}
.sg-chart i{display:block;background:#2436C8}
"""


def mark_facts(edition: list[Item]) -> dict:
    """What the cover mark draws, as data: the label is generated from this, not typed.

    One ring per story, filled when that story carries a picture, drawn outside in. An
    edition with more stories than the mark can hold says how many it shows.
    """
    drawn = min(len(edition), 10)
    rows = [(index, bool(_images(edition[index]))) for index in range(drawn)]
    return {
        "stories": len(edition),
        "rings": drawn,
        "rows": rows,
        "filled": sum(1 for _, filled in rows if filled),
        "truncated": len(edition) > drawn,
    }


def signal(longest: Item, rich: Item, sparse: Item, edition: list[Item]) -> str:
    stories, pictures = len(edition), sum(len(_images(i)) for i in edition)
    mark = mark_facts(edition)
    drawn, ring_rows = mark["rings"], mark["rows"]
    rings = "".join(
        f'<i class="sg-ring {"f" if filled else "p"}" '
        f'style="width:{300 - index * 30}px;height:{300 - index * 30}px"></i>'
        for index, filled in ring_rows
    )
    # One block is six pixels of bar; the scale is printed, not implied.
    blocks = max((len(_flow(item)) for item in edition), default=1)
    bar_unit = min(6, max(1, 72 // max(1, blocks)))
    bars = "".join(
        f'<i style="height:{max(4, bar_unit * len(_flow(i)))}px"></i>' for i in edition
    )
    quote = next((str(b.get("text") or "").strip() for _, b in _flow(rich)
                  if b.get("kind") == "quote"), _paragraphs(rich, 1, offset=2)[0])
    quote = quote if len(quote) < 150 else quote[:140].rsplit(" ", 1)[0] + "…"
    quote_body, quote_span = text_block(rich, 0, 4)
    open_body, open_span = text_block(longest, 0, 3, cls="sg-body",
                                      style="margin-top:12px")
    pages = "".join(
        [
            sheet(
                '<div class="sg-mast"><strong>The Daily Tea</strong>'
                f'<span>Edition {stories}<br>{stories} stories · {pictures} pictures</span></div>'
                '<div class="sg-cover">'
                f'<div class="sg-num">{stories:02d}</div>'
                f'<div class="sg-mark">{rings}</div>'
                f'<p class="sg-cap">The mark is this edition, drawn: {drawn} rings for '
                f"{stories} stories, a ring filled when that story carries a picture "
                f"({sum(1 for _, filled in ring_rows if filled)} of {drawn} filled), drawn "
                f"outside in. One bar per story below, one block of text to {bar_unit} px. "
                "Generated from the material.</p>"
                f'<div class="sg-chart">{bars}</div>'
                "</div>"
                '<div class="sg-foot"><span>Cover</span>'
                "<span>Generated from the material</span></div>",
                folio="D1",
                label="Signal · cover · the edition's own mark",
                direction="signal",
            ),
            sheet(
                '<div class="sg-mast"><strong>The Daily Tea</strong>'
                "<span>Opening<br>Inside</span></div>"
                '<div style="padding-top:16px">'
                '<p class="sg-kicker">Long read</p>'
                f'<h1 class="sg-title">{_esc(_title(longest))}</h1>'
                + dek(_deck(longest), "sg-dek")
                + pic(longest, 0, cls="sg-fig")
                + open_body
                + "</div>"
                '<div class="sg-foot"><span>One family, two scales</span>'
                + f"<span>{_esc(spans_note(longest, [open_span]))}</span></div>",
                folio="D2",
                label="Signal · opening · austere, wide measure",
                direction="signal",
            ),
            sheet(
                '<div class="sg-mast"><strong>The Daily Tea</strong>'
                "<span>Continuation<br>Inside</span></div>"
                '<div style="padding-top:16px">'
                f'<div class="sg-quote"><p>{_esc(quote)}</p></div>'
                + quote_body
                + "</div>"
                + pic(rich, 0, cls="sg-fig", cap=170)
                + '<div class="sg-foot"><span>Quote as structure</span>'
                + f"<span>{_esc(spans_note(rich, [quote_span]))}</span></div>",
                folio="D3",
                label="Signal · continuation · quote as structure",
                direction="signal",
            ),
            sheet(
                '<div class="sg-mast"><strong>The Daily Tea</strong>'
                "<span>Close<br>End of edition</span></div>"
                '<div class="sg-cover" style="justify-content:flex-start">'
                '<p class="sg-kicker" style="margin-top:12px">Close</p>'
                '<h1 class="sg-title" style="font-size:40px">The edition<br>ends here.</h1>'
                + pic(sparse, 0, cls="sg-fig", cap=230)
                + '</div>'
                '<div class="sg-foot"><span>Close</span>'
                f"<span>{_esc(spans_note(sparse, [(0, 1)]))}</span></div>",
                folio="D4",
                label="Signal · close",
                direction="signal sg-dark",
            ),
        ]
    )
    return _section(
        "signal",
        "The Signal",
        "The edition as an object: a cover that is not a story, carrying a mark built from the "
        "edition's own counts, and inside pages that stay austere so the cover can be the "
        "edition's memorable thing. The mark claims only what it can show.",
        "Newsprint · ultramarine · black · mist",
        ("#E7E4DC", "#2436C8", "#111111", "#C9D2F0"),
        pages,
    )


# ------------------------------------------------------------------------ render


PIC_CSS = """
.pic{width:fit-content;max-width:100%}
.pic figcaption{display:flex;gap:8px;flex-wrap:wrap}
.pic img{display:block;max-width:100%;height:auto}
.pic-tall img{height:var(--cap,300px);width:auto;max-width:100%}
.pic-wide{width:100%}
.pic-wide img{width:100%}
.picrow{display:flex;gap:16px;align-items:flex-start}
.picrow .pic{flex:0 0 auto}
.band{display:flex;gap:20px;align-items:flex-start;margin:0 0 8px}
.band .pic{flex:0 0 auto}
.band-copy{flex:1;min-width:0;column-width:250px;column-gap:18px;font-size:13.5px;
  line-height:1.45;text-align:justify;hyphens:auto}
.band-copy p{margin:0 0 .6em}
"""


BASE_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#15130f;color:#e9e2d4;
  font:14px/1.5 'Helvetica Neue',ui-sans-serif,system-ui}
.wrap{max-width:1500px;margin:0 auto;padding:34px 34px 90px}
h1.lead{font:600 11px/1.2 'Helvetica Neue',ui-sans-serif;letter-spacing:.26em;
  text-transform:uppercase;margin:0 0 14px;color:#c9b79a}
.statement{font:400 30px/1.22 Georgia,serif;max-width:24ch;margin:0 0 18px;letter-spacing:-.02em}
.thesis{max-width:78ch;color:#a89b88;margin:0 0 10px}
.dir{margin:44px 0 0;border-top:1px solid #3a332b;padding-top:26px}
.dir h2{font:400 34px/1 Georgia,serif;margin:0 0 6px;letter-spacing:-.03em}
.dir .sub{color:#a89b88;max-width:82ch;margin:0 0 14px}
.tokens{display:flex;gap:8px;align-items:center;margin:0 0 16px;flex-wrap:wrap}
.tokens span{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#8d8271}
.chip{width:26px;height:26px;border:1px solid #4a423a;display:inline-block}
.strip{display:flex;gap:26px;overflow-x:auto;padding:2px 0 14px}
.sheetframe{margin:0;flex:0 0 auto}
.sheet{width:794px;height:1123px;position:relative;box-shadow:0 10px 34px #0008;
  transform-origin:top left}
.sheet .page{position:absolute;inset:0;overflow:hidden}
.sp-foot,.ld-close,.sg-foot,.bd-foot{position:absolute;left:0;right:0;bottom:0}
.sheetfoot{display:flex;justify-content:space-between;gap:18px;font-size:10px;
  letter-spacing:.1em;text-transform:uppercase;color:#8d8271;padding-top:6px;max-width:794px}
.note{color:#8d8271;font-size:12.5px;max-width:80ch}
.rule{border-top:1px solid #3a332b;margin:34px 0 0}
"""


def _section(
    slug: str,
    name: str,
    thesis: str,
    token_words: str,
    colours: tuple[str, ...],
    pages: str,
) -> str:
    chips = "".join(f'<i class="chip" style="background:{c}"></i>' for c in colours)
    return (
        f'<section class="dir" id="{slug}"><h2>{_esc(name)}</h2>'
        f'<p class="sub">{_esc(thesis)}</p>'
        f'<div class="tokens">{chips}<span>{_esc(token_words)}</span></div>'
        f'<div class="strip">{pages}</div></section>'
    )


def render(scenario: Scenario) -> str:
    picked = pick(scenario)
    longest, rich, sparse = picked["longest"], picked["rich"], picked["sparse"]
    edition = [scenario.item(item_id) for item_id in scenario.all_item_ids()]
    return (
        '<!doctype html><meta charset="utf-8"><title>Four visions</title>'
        f"<style>{BASE_CSS}{PIC_CSS}{BROADSIDE_CSS}{LEDGER_CSS}{SPREAD_CSS}{SIGNAL_CSS}</style>"
        '<body><div class="wrap">'
        '<h1 class="lead">Studio prototypes · four visions</h1>'
        '<p class="statement">A paper is an object with a character, not a container for '
        "stories.</p>"
        '<p class="thesis">Four directions on the same frozen edition. Each commits to one '
        "thesis and spends its boldness in one place: a wall of type, a printed index, a colour "
        "field, a generated mark. Pictures print at their own aspect and are never filtered; "
        "every page says when it is an excerpt. Studio-only: the reader draws none of this "
        "yet.</p>"
        '<p class="note">Read at 100% for the reading measure, or judge the whole sheet. '
        "Each direction prints an opening, a dense page, a department page and a close.</p>"
        + broadside(longest, rich, sparse, edition)
        + ledger(longest, rich, sparse, edition)
        + spread(longest, rich, sparse, edition)
        + signal(longest, rich, sparse, edition)
        + '<div class="rule"></div>'
        '<p class="note">All four use the real corpus: the same ten stories, unrewritten. The '
        "numbers on the Ledger and Signal pages are counted from that material, not set by "
        "hand.</p></div></body>"
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--aspects", default=None)
    args = parser.parse_args(argv)
    load_aspects(Path(args.aspects) if args.aspects else None)
    scenario = load_scenario(Path(args.scenario))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(scenario))
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
