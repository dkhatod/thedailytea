"""Three reflowing art-direction studies over the workbench's selected corpus.

This is not pagination or a production reader. It keeps the authored item order
and complete source blocks, then applies three intentionally different editorial
compositions. No image dimensions determine rank, relevance or a new lead.
"""

# The stylesheet is embedded so the generated local study is self-contained.
# ruff: noqa: E501
from __future__ import annotations

from html import escape

from .model import Item, Scenario
from .render import _block_html, _image_src

DIRECTIONS = (
    (
        "paired",
        "The paired impression",
        "An image and headline share the opening; the rest of the edition stays calm.",
    ),
    (
        "ink",
        "The printed interruption",
        "A warm ink field gives one opening a bold voice, then recedes.",
    ),
    (
        "passage",
        "The visual passage",
        "A wide image becomes a change of pace before the reading continues.",
    ),
)


def _hero(item: Item) -> str:
    if not item.image:
        return ""
    alt = next(
        (
            str(block.get("alt") or "")
            for block in item.body
            if block.get("kind") == "image" and block.get("url") == item.image
        ),
        "",
    )
    src = escape(_image_src(item, item.image), quote=True)
    return f'<img class="hero" src="{src}" alt="{escape(alt, quote=True)}">'


def _article(item: Item, *, lead: bool, brief: bool) -> str:
    image = _hero(item) if lead else ""
    # A source image promoted to the hero remains represented exactly once.
    body = "".join(
        _block_html(item, block)
        for block in item.body
        if not (image and block.get("kind") == "image" and block.get("url") == item.image)
    )
    deck = f'<p class="deck">{escape(item.deck)}</p>' if item.deck else ""
    byline = f'<p class="byline">{escape(item.byline)}</p>' if item.byline else ""
    visual = "image-led" if image else "text-led"
    classes = "story" + (" lead" if lead else "") + (" brief" if brief else "")
    return (
        f'<article class="{classes}" data-item="{escape(item.id, quote=True)}" '
        f'data-visual="{visual}"><div class="story-heading">'
        f'<p class="kicker">{escape(item.source)}</p><h3>{escape(item.title)}</h3>'
        f'{deck}{byline}</div>{image}<div class="body">{body}</div></article>'
    )


def _edition(scenario: Scenario, key: str, name: str, description: str) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    lead_pending = True
    for section in scenario.sections:
        stories: list[str] = []
        for block in section.blocks:
            for item_id in block.item_ids:
                if item_id in seen:
                    continue
                seen.add(item_id)
                stories.append(
                    _article(
                        scenario.item(item_id),
                        lead=lead_pending,
                        brief=block.style in {"brief", "rail", "compact"},
                    )
                )
                lead_pending = False
        if stories:
            parts.append(
                f'<section class="department"><div class="department-label">'
                f"<span>{escape(section.title)}</span><span>THE DAILY TEA</span></div>"
                f'<div class="stories">{"".join(stories)}</div></section>'
            )
    return (
        f'<section class="direction direction-{key}" data-direction="{key}">'
        f'<div class="direction-intro"><p class="eyebrow">EDITORIAL DIRECTION</p>'
        f"<h2>{escape(name)}</h2><p>{escape(description)}</p></div>"
        f'<div class="paper"><header class="mast"><span>AN EDITION TO EXPLORE</span>'
        f"<strong>The Daily Tea</strong><span>SYNTHETIC STUDY</span></header>"
        f"{''.join(parts)}<footer>END OF EXPERIMENTAL EDITION</footer></div></section>"
    )


def render_artist_studies(scenario: Scenario) -> str:
    """Compose three complete, unpaginated visual studies deterministically."""
    editions = "".join(_edition(scenario, *direction) for direction in DIRECTIONS)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Three editorial directions</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#e0dbd0;color:#272822;font:15px/1.5 Arial,sans-serif}}
.intro,.direction{{max-width:1150px;margin:auto;padding:45px 32px}}.intro h1{{font:normal clamp(42px,6vw,72px)/.95 Georgia,serif;letter-spacing:-.05em;margin:15px 0}}.intro p{{max-width:800px}}.warning{{border-left:3px solid #95503a;padding-left:14px}}.eyebrow,.kicker,.byline,.department-label,.mast span,footer{{font:700 10px/1.4 Arial,sans-serif;letter-spacing:.12em;text-transform:uppercase}}
.direction{{border-top:1px solid #b8ae9f;--paper:#f5efe2;--ink:#282923;--accent:#8d5945;--wash:#e7d9ca}}.direction-intro h2{{font:normal 38px/1 Georgia,serif;letter-spacing:-.04em;margin:5px 0}}.direction-intro p{{max-width:700px}}
.paper{{margin-top:22px;background:var(--paper);color:var(--ink);padding:32px;box-shadow:0 6px 26px #3c30251a}}.mast{{border-bottom:2px solid;display:flex;align-items:end;justify-content:space-between;gap:12px;padding-bottom:12px}}.mast strong{{font:700 clamp(27px,5vw,46px)/.85 Georgia,serif;letter-spacing:-.07em}}.mast span{{max-width:100px}}.mast span:last-child{{text-align:right}}
.department{{padding-top:20px}}.department-label{{border-bottom:1px solid var(--ink);padding-bottom:8px;display:flex;justify-content:space-between;color:var(--accent)}}.stories{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;padding-top:18px}}.story{{border-top:1px solid #b3aa9c;padding-top:10px;min-width:0;overflow-wrap:anywhere}}.story h3{{font:normal 27px/1.05 Georgia,serif;letter-spacing:-.035em;margin:6px 0}}.kicker,.byline{{color:var(--accent);margin:0}}.body{{font:16px/1.52 Georgia,serif}}.body p{{margin:0 0 12px}}.body img{{max-width:100%;height:auto}}.body figure{{margin:16px 0}}.body blockquote{{border-left:3px solid var(--accent);margin:15px 0;padding-left:12px}}.body h3{{font-size:20px}}.deck{{font:18px/1.35 Georgia,serif;margin:8px 0}}.brief .body{{font-size:14px}}
.lead{{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr;gap:18px;border:0;padding:0}}.lead h3{{font-size:clamp(38px,5vw,62px);line-height:.91;letter-spacing:-.055em}}.lead .hero{{width:100%;height:100%;max-height:410px;object-fit:cover;display:block}}.lead .body{{grid-column:1/-1;columns:3;column-gap:24px}}.lead .body>*{{break-inside:avoid}}.lead[data-visual="text-led"] .story-heading{{grid-column:1/-1;max-width:700px}}
.direction-paired{{--accent:#667866;--wash:#d8dfd0}}.direction-paired .lead .story-heading{{align-self:end;padding:10px 10px 10px 0}}.direction-paired .lead .hero{{min-height:270px}}.direction-paired .department:first-of-type .department-label{{border-top:5px solid var(--accent);padding-top:8px}}
.direction-ink{{--accent:#a14934;--wash:#e5c4ad}}.direction-ink .lead .story-heading{{grid-column:1/-1;background:var(--accent);color:#fff8ec;padding:24px 28px}}.direction-ink .lead .kicker,.direction-ink .lead .byline{{color:#ffdfcd}}.direction-ink .lead .hero{{grid-column:1;max-height:290px;min-height:220px}}.direction-ink .lead .body{{grid-column:2;columns:1}}.direction-ink .lead[data-visual="text-led"] .body{{grid-column:1/-1;columns:3}}
.direction-passage{{--accent:#536d71;--wash:#d8e3df}}.direction-passage .lead .story-heading{{grid-column:1/-1;max-width:760px}}.direction-passage .lead .hero{{grid-column:1/-1;width:calc(100% + 64px);max-width:none;margin:0 -32px;max-height:310px;min-height:240px}}.direction-passage .lead .body{{border-top:3px solid var(--accent);padding-top:12px}}.direction-passage .department-label{{border-bottom:3px solid var(--accent)}}
footer{{margin-top:35px;padding-top:12px;border-top:2px solid var(--ink)}}@media(max-width:650px){{.intro,.direction{{padding:25px 15px}}.paper{{padding:18px}}.mast span{{font-size:7px}}.stories{{grid-template-columns:1fr}}.lead{{grid-template-columns:1fr}}.lead .hero,.direction-ink .lead .hero,.direction-ink .lead .body{{grid-column:1}}.lead .body,.direction-ink .lead[data-visual="text-led"] .body{{columns:1}}.direction-passage .lead .hero{{width:calc(100% + 36px);margin:0 -18px}}}}
</style></head><body><header class="intro"><p class="eyebrow">THE DAILY TEA / WORKBENCH ART STUDIES</p>
<h1>Three ways to<br>make an edition.</h1><p>Three bold visual directions built from the same selected material. Each follows the authored order and uses the first item as the opening; no image changes the lead.</p>
<p class="warning"><b>Experimental and not measured.</b> These are unpaginated, reflowing visual compositions, not production-reader pages or solver placements. They do not prove fit, pagination, reading-order accessibility, image quality, personalization, or support for any source. Source: {escape(scenario.name)} ({escape(scenario.origin)}). Art may be synthetic.</p></header>{editions}</body></html>"""
