"""Experimental visual interpretation of existing workbench compositions.

This view is deliberately separate from the production reader. It reflows the
selected segments and does not preserve their measured rectangles; it cannot
prove pagination, fit, or production fidelity. Content is not hidden to make a
page look full. Page heights expand when their material needs more room.
"""

# The embedded stylesheet is kept readable as one rule per line.
# ruff: noqa: E501
from __future__ import annotations

import html
from collections.abc import Sequence
from itertools import groupby

from .model import Scenario
from .render import _block_html, _image_src
from .results import ExperimentResult, Page, Segment

_VOICES = ("warm", "ink", "olive")


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def _segment(scenario: Scenario, segment: Segment, *, lead: bool) -> str:
    item = scenario.item(segment.item_id)
    image = ""
    if lead and segment.part == 1 and item.image:
        alt = next(
            (
                block.get("alt", "")
                for block in item.body
                if block.get("kind") == "image" and block.get("url") == item.image
            ),
            "",
        )
        image = (
            f'<img class="hero" src="{_escape(_image_src(item, item.image))}" alt="{_escape(alt)}">'
        )
    title = (
        f"<h3>{_escape(item.title)}</h3>"
        if segment.part == 1
        else f'<p class="label">Continued · {_escape(item.title)}</p>'
    )
    blocks = item.body[segment.block_start : segment.block_end + 1]
    # The hero represents the same source image, not a second editorial choice.
    body = "".join(
        _block_html(item, block)
        for block in blocks
        if not (image and block.get("kind") == "image" and block.get("url") == item.image)
    )
    deck = f'<p class="deck">{_escape(item.deck)}</p>' if lead and item.deck else ""
    return (
        f'<article class="story{" lead" if lead else ""}" data-item="{_escape(item.id)}" '
        f'data-start="{segment.block_start}" data-end="{segment.block_end}">'
        f'{image}<div class="story-content"><p class="label">{_escape(item.source)}</p>'
        f'{title}{deck}<div class="body">{body}</div></div></article>'
    )


def _page(scenario: Scenario, page: Page) -> str:
    parts = []
    indexed = enumerate(page.segments)
    for is_brief, group in groupby(indexed, key=lambda pair: pair[1].role == "brief"):
        segments = list(group)
        content = "".join(
            _segment(scenario, segment, lead=page.number == 1 and index == 0)
            for index, segment in segments
        )
        if is_brief:
            parts.append(
                f'<div class="brief-group"><div class="brief-label">Briefs</div>{content}</div>'
            )
        else:
            parts.append(content)
    return (
        f'<section class="sheet" data-page="{page.number}">'
        f'<header class="mast"><strong>The Daily Tea</strong><span>{_escape(page.section)}'
        f'</span></header><div class="page-content">{"".join(parts)}</div>'
        f"<footer>Experimental view · {_escape(scenario.name)} <span>{page.number:02}</span>"
        "</footer></section>"
    )


def render_visual_study(scenario: Scenario, results: Sequence[ExperimentResult]) -> str:
    """Render existing segments in contrasting voices without claiming measured fit."""
    editions = []
    for index, result in enumerate(results):
        voice = _VOICES[index % len(_VOICES)]
        pages = "".join(_page(scenario, page) for page in result.pages)
        editions.append(
            f'<section class="edition voice-{voice}"><h2>{_escape(result.label)} '
            f"· {_escape(voice)}</h2><p>{_escape(result.caveat)}</p>"
            f'<div class="pages">{pages}</div></section>'
        )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Experimental editorial voices</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#292b25;color:#eeeade;font:15px/1.5 system-ui,sans-serif}}
header.intro,.edition{{padding:2rem;max-width:1500px;margin:auto}}.intro h1{{font:normal clamp(2rem,5vw,4rem)/1 Georgia,serif}}
.edition{{border-top:1px solid #777}}.edition>p{{max-width:75ch}}.pages{{display:flex;gap:1rem;align-items:flex-start;overflow-x:auto;padding-bottom:1rem}}
.sheet{{flex:0 0 min(720px,90vw);min-height:920px;background:var(--paper);color:var(--ink);padding:30px;display:flex;flex-direction:column}}
.voice-warm{{--paper:#e8ddca;--ink:#332c26;--accent:#985341;--field:#f4ecdc;--title:Georgia,serif}}
.voice-ink{{--paper:#f5f0e2;--ink:#202729;--accent:#b54328;--field:#f2b993;--title:system-ui,sans-serif}}
.voice-olive{{--paper:#e8e8d4;--ink:#24342d;--accent:#536a3d;--field:#d0d7ad;--title:Georgia,serif}}
.mast{{display:flex;justify-content:space-between;align-items:end;border-bottom:1px solid;padding-bottom:10px;gap:1rem}}
.mast strong{{font:italic 34px/1 var(--title);letter-spacing:-.04em}}.mast span,.label,footer{{font:700 10px/1.3 system-ui,sans-serif;text-transform:uppercase;letter-spacing:.1em}}
.page-content{{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding-top:16px}}.story{{border-top:1px solid var(--accent);padding-top:9px;min-width:0}}
.story h3{{font:normal 24px/1.05 var(--title);letter-spacing:-.03em;margin:6px 0 10px}}.label{{color:var(--accent);margin:0}}
.brief-group{{grid-column:1/-1;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}.brief-label{{grid-column:1/-1;background:var(--field);color:var(--accent);padding:10px 14px;font:italic 22px/1 var(--title)}}
.story .body{{font:15px/1.5 Georgia,serif}}.body p{{margin:0 0 10px}}.body img{{max-width:100%;height:auto}}.body blockquote{{border-left:3px solid var(--accent);margin:10px 0;padding-left:10px}}
.lead{{grid-column:1/-1;border:0;padding:0}}.lead .hero{{width:100%;height:300px;object-fit:cover;display:block}}
.lead h3{{font-size:clamp(32px,5vw,48px);max-width:15em}}.lead .story-content{{background:var(--field);padding:18px;margin:-38px 20px 0;position:relative}}
.deck{{font:18px/1.35 Georgia,serif}}footer{{margin-top:auto;border-top:1px solid;padding-top:10px;display:flex;justify-content:space-between}}
</style></head><body><header class="intro"><p>WORKBENCH / VISUAL EXPLORATION</p><h1>Experimental renderer</h1>
<p>These are generated from existing workbench placements, with three deliberately different voices. This view reflows content; page heights can grow. It does not preserve measured rectangles or prove production-reader fidelity, page fit, grouping quality, or completeness.</p>
<p>Corpus: {_escape(scenario.name)} · {_escape(scenario.origin)}. For the measured production-reader view, use the existing workbench.</p></header>{"".join(editions)}</body></html>"""
