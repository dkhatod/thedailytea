# The stylesheet and markup are long single-line strings; wrapping them would
# make the CSS unreadable for no gain.
# ruff: noqa: E501
"""Draw a page plan, once, for target and generated editions alike.

The drawing reads its grid, leading, title sizes, gaps and column counts from the
plan's tokens. Those tokens come from the same `PageGeometry`, `TypeSpec` and
measure constants the planner used, so the drawn page and the planned rows agree
by construction, not by eye.

It is a diagnostic surface. It is not the production reader, and it does not
prove what the reader will do with the same placements. The frontend's own font
is not loaded here, so line breaking can still differ by a line; every page
reports the drawn height so a difference is visible instead of hidden.
"""

from __future__ import annotations

from html import escape

from ..model import Item, Scenario
from ..render import _block_html, _image_src
from . import spec
from .figures import all as figures_all
from .measure import Measure
from .plan import EditionPlan, Label, PagePlan, Region
from .verify import report

_CSS = """
@font-face{font-family:'Source Serif 4';font-weight:400;font-style:normal;font-display:block;src:url('fonts/400-normal.woff2') format('woff2')}
@font-face{font-family:'Source Serif 4';font-weight:700;font-style:normal;font-display:block;src:url('fonts/700-normal.woff2') format('woff2')}
@font-face{font-family:'Source Serif 4';font-weight:400;font-style:italic;font-display:block;src:url('fonts/400-italic.woff2') format('woff2')}
*{box-sizing:border-box}
:root{--paper:#efe7d4;--ink:#211e19;--muted:#675e50;--rule:#a2968180;--hair:#211e19;--accent:#8a3f2c}
/* A look overrides these on the sheet: see experimental/look.py. */
body{margin:0;background:#1f2724;color:#eee9dd;font:15px/1.5 ui-sans-serif,system-ui,sans-serif}
.serif{font-family:'Source Serif 4',Georgia,serif}
.sheet{width:var(--content-width);min-height:var(--content-height);background:var(--paper);color:var(--ink);
  box-sizing:content-box;padding:var(--margin);
  display:grid;grid-template-columns:repeat(var(--columns),minmax(0,1fr));
  grid-template-rows:repeat(var(--rows),var(--leading));column-gap:var(--gutter);
  position:relative;box-shadow:0 16px 60px #0007}
.masthead{grid-column:1/-1;grid-row:1/span var(--masthead-rows);display:flex;align-items:end;
  justify-content:space-between;border-bottom:5px double var(--hair);padding:0 2px 6px}
.masthead strong{font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  font-size:calc(var(--leading) * 2.1);line-height:.9;letter-spacing:-.05em}
.masthead span,.band span,.kicker,.byline,.source,.folio{font-family:ui-sans-serif,system-ui,sans-serif;
  font-weight:700;font-size:10px;line-height:1.25;letter-spacing:.13em;text-transform:uppercase}
.band{grid-column:1/-1;grid-row:var(--band-start)/span var(--band-rows);display:flex;align-items:center;
  justify-content:space-between;border-bottom:1px solid var(--hair);color:var(--accent);padding:0 2px}
.region{min-width:0;min-height:0;overflow:hidden}
.region.plate{display:flex;flex-direction:column}
/* A margin note prints in a margin, and only where one exists. It used to hang off
   every region's right edge, so a lead in the left half printed its credit in the
   gutter — over the rail's own text. The side is decided from the region's geometry;
   a region with no outer edge gets no note at all. */
.margin-note{position:absolute;top:0;
  writing-mode:vertical-rl;font-family:ui-sans-serif,system-ui,sans-serif;font-weight:700;
  font-size:10px;letter-spacing:.18em;text-transform:uppercase;color:var(--accent);
  white-space:nowrap}
.margin-note.right{right:calc(var(--margin) * -.62)}
.margin-note.left{left:calc(var(--margin) * -.62)}
.region{position:relative}
.region.plate img{width:100%;height:100%;object-fit:cover;display:block;flex:0 1 auto;min-height:0}
.region.plate figcaption{font-family:'Source Serif 4',Georgia,serif;font-style:italic;
  font-size:11px;line-height:14px;padding-top:10px;border-top:1px solid var(--ink);
  margin-top:8px;color:var(--muted);flex:0 0 auto}
.region.framed{border-top:2px solid var(--hair);padding-top:calc(var(--furniture-gap) * .5)}
.region.brief{border-top:1px solid var(--rule)}
/* A brief's type is generated from the ladder in spec.py, so the size printed and
   the size charged are one number. */
.kicker,.source,.continued{color:var(--accent);margin:0 0 var(--kicker-gap);line-height:1}
.headline{font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  letter-spacing:-.035em;margin:0 0 var(--furniture-gap);
  font-size:var(--step-size);line-height:var(--step-leading)}
.deck{font-family:'Source Serif 4',Georgia,serif;font-style:italic;
  font-size:var(--deck);line-height:var(--deck-leading);margin:0 0 var(--furniture-gap)}
.byline{color:var(--muted);margin:0 0 var(--furniture-gap);line-height:1}
.body{font-family:'Source Serif 4',Georgia,serif;font-size:var(--body);
  line-height:var(--leading);column-count:var(--cols);column-gap:var(--gutter)}
.body p{margin:0 0 var(--block-gap)}
.body h3{font-family:'Source Serif 4',Georgia,serif;font-weight:700;font-size:var(--body);
  line-height:var(--leading);margin:0 0 var(--heading-gap);break-after:avoid}
.body figure{margin:0 0 var(--block-gap);column-span:all}
/* A body cut: the picture and its caption share the box the plan charged. */
.cut{margin:0;column-span:all;overflow:hidden}
.cut figure{margin:0;column-span:all;overflow:hidden}
.cut figcaption{font-family:'Source Serif 4',Georgia,serif;font-style:italic;
  font-size:11px;line-height:14px;color:var(--muted);padding-top:4px}
/* The measurer charges a text run its closing paragraph gap because the reader
   prints one. A last child's margin hangs outside the box, so the page did not
   print it and every region held a row of air the plan counted as printed. An
   explicit spacer takes the row inside the box: the charge and the print are the
   same row. */
/* A run prints no closing gap of its own: the plan charges the blocks it prints.
   A last child's margin hangs outside the box and printed nothing, so this page
   adds nothing after it either — charge and print are the same rows. */
.body img{width:100%;height:auto;display:block;max-height:calc(var(--leading) * 14);
  object-fit:cover}
.body blockquote{border-left:3px solid var(--accent);margin:0 0 var(--block-gap);padding-left:10px;font-style:italic}
.dropcap{float:left;font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  font-size:calc(var(--leading) * 3.35);line-height:calc(var(--leading) * 2.75);
  width:var(--cap-width);min-width:calc(var(--leading) * 1.55);
  margin:calc(var(--leading) * .12) calc(var(--furniture-gap) * 1.2) 0 0;
  text-indent:0;overflow:visible}
.body .figure,.figure{column-span:all;display:grid;grid-template-columns:auto 1fr;
  gap:calc(var(--leading) * .6);align-items:start;border-top:2px solid var(--ink);
  padding-top:calc(var(--leading) * .3);margin:0 0 var(--block-gap)}
.figure-value{font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  font-size:var(--numeral);line-height:var(--numeral-leading);letter-spacing:-.05em}
.figure-label{font-family:'Source Serif 4',Georgia,serif;font-style:italic;
  font-size:var(--figure-label);line-height:var(--figure-label-leading);
  color:var(--muted);max-width:34em;padding-top:calc(var(--leading) * .3)}
.body blockquote.pullquote{column-span:all;border:0;border-top:1px solid var(--ink);
  border-bottom:1px solid var(--ink);font-style:normal;font-family:'Source Serif 4',Georgia,serif;
  font-size:var(--quote);line-height:var(--quote-leading);color:var(--ink);
  padding:calc(var(--quote-rule) * .18) 0;margin:calc(var(--quote-rule) * .4) 0;
  text-indent:0;letter-spacing:-.01em}
.body ul{margin:0 0 var(--block-gap);padding-left:18px}

/* A department that starts inside a page: the label the sheet was missing. */
.band.panelheader{border-top:2px solid var(--hair);border-bottom:1px solid var(--rule);
  color:var(--accent)}
.band.department{grid-column:1/-1;border-top:2px solid var(--hair);border-bottom:1px solid var(--hair)}
.band.colophon{grid-column:1/-1;justify-content:space-between;border-top:1px solid var(--hair);
 letter-spacing:.16em;text-transform:uppercase;font-size:9px;color:var(--muted)}
/* A panel: a header over tiles, drawn as one unit, never a stack of stories. */
.panel{display:flex;flex-direction:column;gap:calc(var(--leading) * .3)}
.panel-head{display:flex;justify-content:space-between;align-items:baseline;
  border-top:2px solid var(--hair);border-bottom:1px solid var(--rule);padding:2px 0;
  font-family:ui-sans-serif,system-ui,sans-serif;font-weight:700;font-size:10px;
  letter-spacing:.13em;text-transform:uppercase;color:var(--accent)}
.panel-tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
  gap:calc(var(--leading) * .4) var(--gutter);min-height:0}
.panel-tile{display:flex;flex-direction:column;min-height:0;overflow:hidden}
.panel-tile img{width:100%;aspect-ratio:3/2;object-fit:cover;display:block}
.panel-tile span{font-family:'Source Serif 4',Georgia,serif;font-style:italic;font-size:10px;
  line-height:1.3;color:var(--muted);padding-top:3px}
.region.tile{display:flex;flex-direction:column;border-top:2px solid var(--hair);
  padding-top:calc(var(--leading) * .2)}
.region.tile img{width:100%;flex:1 1 auto;min-height:0;object-fit:cover;display:block}
.region.tile .tile-duration{font-family:ui-sans-serif,system-ui,sans-serif;font-weight:700;
  font-size:10px;letter-spacing:.09em;color:var(--accent);padding-top:3px;line-height:1}
.band-caption{font-family:'Source Serif 4',Georgia,serif;font-style:italic;font-size:10px;
  line-height:1.3;color:var(--muted);margin:0;max-height:calc(var(--leading) * 1);overflow:hidden}
.panel-bars{display:flex;flex-direction:column;gap:calc(var(--leading) * .35);min-height:0}
.bar-row{display:grid;grid-template-columns:1fr auto;align-items:baseline;gap:8px}
.bar-row .bar-track{grid-column:1/-1;height:calc(var(--leading) * .55);background:var(--rule)}
.bar-row .bar-fill{height:100%;background:var(--accent)}
.bar-row .bar-value{font-family:'Source Serif 4',Georgia,serif;font-weight:700;
  font-size:var(--numeral);line-height:1;letter-spacing:-.03em}
.bar-row .bar-label{font-family:'Source Serif 4',Georgia,serif;font-style:italic;font-size:10px;
  line-height:1.25;color:var(--muted)}
.jump{font-family:ui-sans-serif,system-ui,sans-serif;font-weight:700;font-size:9px;
  line-height:calc(var(--leading) * 1);letter-spacing:.11em;text-transform:uppercase;
  color:var(--muted);margin:0;height:calc(var(--leading) * 1);overflow:hidden}
.folio{position:absolute;left:2px;right:2px;bottom:1px;display:flex;justify-content:space-between;
  color:var(--muted);border-top:1px solid var(--rule);padding-top:2px;line-height:1}
""" + spec.type_css()


def _outer_side(region: Region) -> str | None:
    """Which sheet margin this region touches, if any.

    `right` and `left` are the sheet's own margins. A region that ends in the middle
    of the sheet has a gutter to its right and nothing to its left, so it prints no
    note: a credit in a gutter lands on the neighbour's text.
    """
    if region.col + region.span >= 12:
        return "right"
    if region.col == 0:
        return "left"
    return None


def _box(region: Region) -> str:
    return (
        f"grid-column:{region.col + 1}/span {region.span};"
        f"grid-row:{region.row + 1}/span {region.rows};"
    )


def _marks(region: Region) -> str:
    """Data the browser probe reads back, so drift is measured, not guessed."""
    return (
        f'data-row="{region.row}" data-rows="{region.rows}" data-span="{region.span}" '
        f'data-slot="{escape(region.slot)}" '
        f'data-region="{escape(region.slot)}:{escape(region.part.item_id)}:'
        f'{region.part.start}:{region.part.end}"'
    )


def _figure(region: Region) -> str:
    """The number panel: one figure, its value large, its sentence beside it."""
    if region.figure is None:
        return ""
    return (
        f'<div class="figure" data-event="number-panel">'
        f'<span class="figure-value">{escape(region.figure.value)}</span>'
        f'<span class="figure-label">{escape(region.figure.label)}</span></div>'
    )


def _cap(html: str) -> str:
    """Open a paragraph with a drop cap, leaving its text unchanged."""
    head, _, tail = html.partition(">")
    letter, rest = tail[:1], tail[1:]
    return f'{head}><span class="dropcap">{letter}</span>{rest}'


def _body(
    item: Item,
    start: int,
    end: int,
    *,
    skip: int | None,
    drop_cap: bool = False,
    pull_quote: str | None = None,
    rows: tuple[int, ...] | None = None,
    captions: tuple[int, ...] | None = None,
    leading: int = 26,
) -> str:
    """The printed blocks, in reading order.

    A picture is printed in the rows the plan charged it (`rows`): the box is the
    charge and `object-fit: cover` crops the image into it. The measurer and the
    browser therefore cannot disagree about a picture's height, which they did
    when the charge used the block's aspect and the drawing used the item's — an
    eight-row charge printed at fourteen rows.
    """
    parts: list[str] = []
    capped = not drop_cap
    quoted = pull_quote is None
    for index in range(start, end + 1):
        if index == skip:
            continue
        html = _block_html(item, item.body[index])
        # Every printed block names its source index, so the browser can say which
        # block overflows instead of only that the region does.
        if html.startswith("<"):
            html = html[: html.index(">")] + f' data-block="{index}"' + html[html.index(">") :]
        if rows is not None and item.body[index].get("kind") == "image":
            offset = index - start
            if 0 <= offset < len(rows):
                caption = str(item.body[index].get("caption") or "")
                cap = captions[offset] if captions and offset < len(captions) else 0
                # The caption is content and the charge counts its rows, so it
                # prints: the picture takes the rest of the charged box and the
                # caption sits under it inside the same box. The shared renderer
                # prints no caption at all, which is why this was invisible.
                picture = max(1, rows[offset] - cap)
                img = html[html.index(">") + 1 :] if html.startswith("<figure") else html
                img = img.replace("</figure>", "")
                body = (
                    f'<figure style="height:{picture * leading}px">'
                    f"{img}</figure>"
                )
                if caption:
                    body += f'<figcaption>{escape(caption)}</figcaption>'
                html = (
                    f'<div class="cut" data-rows="{rows[offset]}" data-block="{index}">'
                    f"{body}</div>"
                )
        if not capped and html.startswith("<p>"):
            html = _cap(html)
            capped = True
        parts.append(html)
        if not quoted and item.body[index].get("kind") == "paragraph":
            parts.append(
                f'<blockquote class="pullquote" data-event="pull-quote">'
                f"{escape(pull_quote or '')}</blockquote>"
            )
            quoted = True
    return "".join(parts)


def _bleed(region: Region) -> str:
    """A picture that breaks the type area and runs into the paper's margin."""
    if region.bleed == "left":
        return ";margin-left:calc(var(--margin) * -1)"
    if region.bleed == "right":
        return ";margin-right:calc(var(--margin) * -1)"
    return ""


def _note(region: Region, side: str | None) -> str:
    """A credit set vertically in the sheet's outer margin. It takes no rows.

    No margin, no note: a credit printed into a gutter lands on the neighbour.
    """
    if not region.margin_note or side is None:
        return ""
    return f'<span class="margin-note {side}">{escape(region.margin_note)}</span>'


def _plate(scenario: Scenario, region: Region) -> str:
    item = scenario.item(region.part.item_id)
    block = item.body[region.part.start]
    src = _image_src(item, str(block.get("url", "")))
    alt = escape(str(block.get("alt") or item.title))
    caption = (
        f"<figcaption data-caption>{escape(region.caption)}</figcaption>" if region.caption else ""
    )
    return (
        f'<figure class="region plate" style="{_box(region)}{_bleed(region)}" '
        f'{_marks(region)} data-item="{escape(item.id)}">'
        f'<img src="{escape(src)}" alt="{alt}">{caption}</figure>'
    )


def _brief(scenario: Scenario, region: Region, leading: int = 26) -> str:
    """A brief: the node list `spec.brief_nodes` names, and nothing else.

    The charge sums the same list, so a brief cannot print a block nobody paid for
    or claim one it does not draw. A picture-first entry prints its picture as a
    strip; before this it printed its headline alone and the picture and copy were
    marked printed and lost.
    """
    item = scenario.item(region.part.item_id)
    nodes = spec.brief_nodes(item, region.part.start, region.part.end)
    parts: list[str] = []
    pictures = 0
    for node in nodes:
        if node.kind == "title":
            parts.append(f"<h3>{escape(node.text)}</h3>")
        elif node.kind == "text":
            parts.append(f"<p>{escape(node.text)}</p>")
        elif node.kind == "picture":
            pictures += 1
            src = _image_src(item, node.url)
            parts.append(
                f'<figure style="height:{spec.BRIEF.picture_rows * leading}px">'
                f'<img src="{escape(src)}" alt="{escape(node.alt or item.title)}"></figure>'
            )
        elif node.kind == "list":
            entries = "".join(f"<li>{escape(entry)}</li>" for entry in node.items)
            parts.append(f"<ul>{entries}</ul>")
        elif node.kind == "caption":
            parts.append(f'<p class="brief-caption">{escape(node.caption)}</p>')
    body = "".join(parts) or "<p></p>"
    return (
        f'<article class="region brief" style="{_box(region)}" {_marks(region)} '
        f'data-item="{escape(item.id)}">{body}</article>'
    )


def _head(item: Item, region: Region) -> str:
    if region.role == "lead" or (region.layout == "type-led" and region.part.start == 0):
        return (
            f'<p class="kicker">{escape(item.source)}'
            f"{' / lead story' if region.role == 'lead' else ''}</p>"
            f'<h1 class="headline">{escape(item.title)}</h1>'
            + (f'<p class="deck">{escape(item.deck)}</p>' if item.deck else "")
            + (f'<p class="byline">By {escape(item.byline)}</p>' if item.byline else "")
        )
    if region.role == "continuation":
        return (
            f'<p class="source continued">{escape(item.source)} / continued</p>'
            f'<h2 class="headline">{escape(item.title)}</h2>'
        )
    return (
        f'<p class="source">{escape(item.source)}</p>'
        f'<h2 class="headline">{escape(item.title)}</h2>'
        + (f'<p class="deck">{escape(item.deck)}</p>' if item.deck else "")
    )


def _story(
    scenario: Scenario,
    m: Measure,
    region: Region,
    *,
    jump_to: int | None = None,
    plated: bool = False,
    note_side: str | None = None,
) -> str:
    """One story region.

    `plated` says a plate on this page prints the story's own cover picture. Only
    then may the text skip that block: the skip used to be unconditional for a lead,
    so a device without a plate (the type-led front page) reserved twelve rows for a
    picture it never printed, and the page carried **no image at all**.
    """
    item = scenario.item(region.part.item_id)
    skip = None
    if region.role == "lead" and plated:
        skip = next(
            (
                index
                for index in range(region.part.start, region.part.end + 1)
                if item.body[index].get("kind") == "image"
                and item.body[index].get("url") == item.image
            ),
            None,
        )
    columns = m.columns_for(region.span)
    return (
        f'<article class="region framed {escape(region.role)}" style="{_box(region)};'
        f"--cols:{columns};--step-size:var(--step-{escape(region.type_role)});"
        f"{'overflow:visible;' if region.margin_note else ''}"
        f'--step-leading:var(--step-lead-{escape(region.type_role)})" {_marks(region)} '
        f'data-item="{escape(item.id)}" data-role="{escape(region.role)}" '
        f'data-step="{escape(region.type_role)}">'
        f"{_note(region, note_side)}"
        f"{_head(item, region)}"
        f"{_figure(region)}"
        f'<div class="body">'
        f"{_body(item, region.part.start, region.part.end, skip=skip, drop_cap=region.drop_cap, pull_quote=region.pull_quote, rows=m.rows(item, region.span, region.role, region.part.start, step=region.type_role, furniture=False), captions=tuple(m.caption_rows(str(block.get('caption') or ''), region.span) for block in item.body[region.part.start : region.part.end + 1]), leading=m.leading_px)}"
        f"</div>"
        + (
            f'<p class="jump" data-jump="{jump_to}">Continues on page {jump_to}</p>'
            if jump_to is not None
            else ""
        )
        + "</article>"
    )


def _media_tile(scenario: Scenario, region: Region) -> str:
    """One panel tile: the picture, cropped, and its duration. No per-item text."""
    item = scenario.item(region.part.item_id)
    picture = next((b for b in item.body if b.get("kind") == "image"), None)
    src = _image_src(item, str((picture or {}).get("url") or item.image or ""))
    return (
        f'<figure class="region tile" style="{_box(region)}" {_marks(region)} '
        f'data-item="{escape(item.id)}" data-role="tile">'
        f'<img src="{escape(src)}" alt="{escape(item.title)}">'
        f'<span class="tile-duration">{escape(region.caption or "")}</span></figure>'
    )


def _band_tiles(scenario: Scenario, region: Region) -> str:
    """A photo band: three pictures across, each with the paragraph that follows.

    The blocks print in order, so the band can never invent a picture or drop a
    sentence: a picture block becomes a tile, a paragraph block becomes the caption
    under the tile before it.
    """
    item = scenario.item(region.part.item_id)
    tiles: list[str] = []
    captions: list[str] = []
    for index in range(region.part.start, region.part.end + 1):
        block = item.body[index]
        if block.get("kind") == "image":
            if captions:
                tiles.append(f'<p class="band-caption">{" ".join(captions)}</p>')
                captions = []
            src = _image_src(item, str(block.get("url", "")))
            tiles.append(
                f'<figure class="panel-tile"><img src="{escape(src)}" '
                f'alt="{escape(str(block.get("alt") or item.title))}"></figure>'
            )
        else:
            captions.append(str(block.get("text", ""))[:120])
    if captions:
        tiles.append(f'<p class="band-caption">{" ".join(captions)}</p>')
    return (
        f'<section class="region band-tiles" style="{_box(region)}" {_marks(region)} '
        f'data-item="{escape(item.id)}" data-role="photo-band">'
        f'<div class="panel-tiles">{"".join(tiles)}</div></section>'
    )


def _tile_panel(scenario: Scenario, region: Region) -> str:
    """A picture story as tiles: each picture cropped, each paragraph a label."""
    item = scenario.item(region.part.item_id)
    pictures = [block for block in item.body if block.get("kind") == "image"]
    words = [block for block in item.body if block.get("kind") in {"paragraph", "heading"}]
    tiles = []
    for index, block in enumerate(pictures):
        src = _image_src(item, str(block.get("url", "")))
        label = str(words[index].get("text", "")) if index < len(words) else ""
        tiles.append(
            f'<figure class="panel-tile" data-tile="{index}">'
            f'<img src="{escape(src)}" alt="{escape(str(block.get("alt") or item.title))}">'
            f"<span>{escape(label[:70])}</span></figure>"
        )
    for block in words[len(pictures) :]:
        tiles.append(f'<p class="bar-label">{escape(str(block.get("text", ""))[:120])}</p>')
    return (
        f'<section class="region panel" style="{_box(region)}" {_marks(region)} '
        f'data-item="{escape(item.id)}" data-role="panel">'
        f'<header class="panel-head"><span>Pictures</span>'
        f"<span>{len(pictures)} tiles</span></header>"
        f'<div class="panel-tiles">{"".join(tiles)}</div></section>'
    )


def _bar_panel(scenario: Scenario, region: Region) -> str:
    """A data report as bars: the item's own figures, scaled against the largest."""
    item = scenario.item(region.part.item_id)
    found = figures_all(item)
    scale = max((_number(figure.value) for figure in found), default=1) or 1
    rows = "".join(
        f'<div class="bar-row"><span class="bar-value">{escape(figure.value)}</span>'
        f'<span class="bar-label">{escape(figure.label[:90])}</span>'
        f'<span class="bar-track"><span class="bar-fill" '
        f'style="width:{max(4, round(_number(figure.value) / scale * 100))}%"></span></span></div>'
        for figure in found
    )
    return (
        f'<section class="region panel" style="{_box(region)}" {_marks(region)} '
        f'data-item="{escape(item.id)}" data-role="panel" data-event="chart-panel">'
        f'<header class="panel-head"><span>{escape(item.title[:60])}</span>'
        f"<span>{len(found)} figures</span></header>"
        f'<div class="panel-bars">{rows}</div></section>'
    )


def _number(value: str) -> float:
    """The figure as a number, so a bar can be scaled. Never used for a claim."""
    try:
        return float(value.replace(",", "").rstrip("%"))
    except ValueError:
        return 0.0


def draw_label(label: Label) -> str:
    """The department label a shared sheet carries, a panel's header, or a colophon."""
    if label.kind == "colophon":
        return (
            f'<div class="band colophon" data-label="{escape(label.section)}" '
            f'style="--band-start:{label.row + 1};--band-rows:{label.rows}">'
            f"<span>{escape(label.section)}</span></div>"
        )
    if label.kind == "panel":
        return (
            f'<div class="band panelheader" data-label="{escape(label.section)}" '
            f'style="--band-start:{label.row + 1};--band-rows:{label.rows}">'
            f"<span>{escape(label.section)}</span><span></span></div>"
        )
    return (
        f'<div class="band department" data-label="{escape(label.section)}" '
        f'style="--band-start:{label.row + 1};--band-rows:{label.rows}">'
        f"<span>{escape(label.section)}</span><span>continues</span></div>"
    )


DRAWN_LAYOUTS = frozenset(
    {
        "plate",
        "brief",
        "feature-pair",
        "type-led",
        "primary-rail",
        "dense-columns",
        "quiet-measure",
        "picture-column",
        "tiles",
        "bars",
        "band-tiles",
        "tile",
        "media",
        "committed",
        "department",
    }
)
"""Every layout this drawing can print. A device declares the layouts it uses, so
a plan that names an unknown one fails here instead of drawing something else."""


def _jumps(plan: EditionPlan) -> dict[tuple[str, int], int]:
    """The page each continuing story lands on, by (item, page it leaves).

    `docs/paper-page-design.md` rule 12: reading order is DOM order is page order.
    The jump line is the one thing on a page that names another page, so it is
    derived from the plan as a whole rather than from the page.
    """
    later: dict[str, list[int]] = {}
    for page in plan.pages:
        for region in page.regions:
            pages = later.setdefault(region.part.item_id, [])
            if page.number not in pages:
                pages.append(page.number)
    jumps: dict[tuple[str, int], int] = {}
    for item_id, pages in later.items():
        for index, number in enumerate(pages[:-1]):
            jumps[(item_id, number)] = pages[index + 1]
    return jumps


def draw_page(
    scenario: Scenario,
    m: Measure,
    plan: EditionPlan,
    page: PagePlan,
    *,
    jumps: dict[tuple[str, int], int] | None = None,
) -> str:
    # The plan's ranges index the measured scenario, which is the cleaned body.
    # Drawing the caller's original scenario would shift every picture and every
    # paragraph after a removed block.
    scenario = m.scenario
    tokens = plan.tokens
    regions = []
    plated_items = {
        other.part.item_id for other in page.regions if other.role == "plate"
    }
    continuing = jumps or {}
    # Reading order is DOM order: top to bottom, then left to right.
    ordered = sorted(page.regions, key=lambda region: (region.row, region.col))
    labels = sorted(page.labels, key=lambda label: label.row)
    for region in ordered:
        if region.layout not in DRAWN_LAYOUTS:
            raise ValueError(
                f"page {page.number}: layout {region.layout!r} has no drawing. "
                f"Known layouts: {sorted(DRAWN_LAYOUTS)}"
            )
        if region.role == "tile":
            regions.append(_media_tile(scenario, region))
        elif region.role == "photo-band":
            regions.append(_band_tiles(scenario, region))
        elif region.role == "panel":
            regions.append(
                _tile_panel(scenario, region)
                if region.layout == "tiles"
                else _bar_panel(scenario, region)
            )
        elif region.role == "plate":
            regions.append(_plate(scenario, region))
        elif region.role == "brief" or region.layout == "brief":
            # Dispatch on the plan's *layout*, not on the role alone: a device may
            # place a story in a brief box (the rail beside a front-page lead does
            # exactly that) and the measurer charges it as a brief. Drawing it as a
            # story put twenty rows of type in a seven-row box, which clipped and
            # painted over the neighbour.
            regions.append(_brief(scenario, region, m.leading_px))
        else:
            landed = continuing.get((region.part.item_id, page.number)) if region.jump else None
            regions.append(
                _story(
                    scenario,
                    m,
                    region,
                    jump_to=landed,
                    plated=region.part.item_id in plated_items,
                    note_side=_outer_side(region),
                )
            )
    masthead = ""
    if page.number == 1:
        masthead = (
            '<header class="masthead"><span>An experimental edition</span>'
            f"<strong>The Daily Tea</strong><span>{escape(scenario.name)}</span></header>"
        )
    return (
        f'<article class="sheet" data-page="{page.number}" '
        f'data-device="{escape(page.device)}" data-capacity="{m.capacity_for(page.number)}" '
        f'style="{tokens.css()}">'
        f"{masthead}"
        f'<div class="band" style="--band-start:1;--band-rows:{tokens.band_rows}">'
        f"<span>{escape(page.section)}</span>"
        f"<span>{escape(page.device.replace('-', ' '))}</span></div>"
        f"{''.join(draw_label(label) for label in labels)}"
        f"{''.join(regions)}"
        f'<footer class="folio"><span>{escape(page.section)}</span>'
        f"<span>{page.number:02}</span></footer></article>"
    )


def draw_edition(scenario: Scenario, plan: EditionPlan, *, heading: bool = False) -> str:
    """Every page of one plan, as a fragment plus a short account of it."""
    m = Measure(scenario)
    jumps = _jumps(plan)
    pages = "".join(draw_page(scenario, m, plan, page, jumps=jumps) for page in plan.pages)
    decisions = "".join(f"<li>{escape(line)}</li>" for line in plan.decisions)
    facts = report(scenario, plan)
    lead = (
        f'<p class="eyebrow">{escape(plan.label)}</p><p class="caveat">{escape(plan.caveat)}</p>'
        if heading
        else ""
    )
    return (
        f'<section class="edition" data-plan="{escape(plan.name)}">{lead}'
        f'<ul class="decisions">{decisions}</ul>'
        f'<p class="facts-line">{facts["coverage"]} of {facts["source_blocks"]} source blocks · '
        f"{len(facts['pages'])} pages · adjacent device repeats {facts['adjacent_repeats']}</p>"
        f'<div class="sheets">{pages}</div></section>'
    )


def shell(title: str, body: str, script: str = "", *, style: str = "") -> str:
    """One comparison document around several drawn editions."""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{_CSS}{_SHELL_CSS}{style}</style></head><body>{body}
<script>{script}</script></body></html>"""


_SHELL_CSS = """
body{padding:0 0 70px}
.eyebrow{font:700 11px/1.3 ui-sans-serif,system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#e2b183}
.caveat{max-width:80ch;color:#cfc8b6}
.decisions{max-width:95ch;color:#cfc8b6;font-size:13px}
.facts-line{color:#9fb2a6;font-size:13px}
header.top,main{max-width:1560px;margin:auto;padding:26px 22px;min-width:0}
@media (max-width:820px){header.top,main{padding:18px 12px}}
h1,h2{overflow-wrap:break-word}
header.top h1{font:normal clamp(34px,5vw,60px)/.98 Georgia,serif;letter-spacing:-.04em;margin:10px 0}
nav.compare{display:flex;gap:12px;flex-wrap:wrap;align-items:center;border-top:1px solid #55605a;padding-top:16px;margin-top:18px}
nav.compare button{font:inherit;padding:8px 12px;background:transparent;color:#eee9dd;border:1px solid #7e8a83;cursor:pointer}
nav.compare button[aria-pressed="true"]{background:#eee9dd;color:#1f2724}
nav.compare a{color:#f0c9a8}
.sheets{padding:0}
.sheet[hidden],[data-panel][hidden],.edition[hidden]{display:none}
.sheet[hidden],[data-panel][hidden]{display:none}
.paper-frame{overflow-x:auto;max-width:100%;padding:22px 0 26px;
  background:linear-gradient(#26302c,#1f2724)}
.sheet{margin-bottom:0}
.controls{display:flex;gap:14px;align-items:center;margin:0 0 12px}
.controls button{font:inherit;padding:7px 11px;background:#eee9dd;color:#1f2724;border:0;cursor:pointer}
.controls button:disabled{opacity:.35;cursor:not-allowed}
.checks{max-width:95ch;font-size:13px;color:#c9d2c9}
.bad{color:#f3ae86}
.ok{color:#a8d3a8}
.facts table{border-collapse:collapse;font-size:12.5px;margin-top:8px;color:#c9d2c9;max-width:100%}
.facts{overflow-x:auto;max-width:100%}
.facts th,.facts td{border-bottom:1px solid #45514b;padding:3px 10px 3px 0;text-align:left}
.drift{font-size:12.5px;color:#e2b183}
"""
