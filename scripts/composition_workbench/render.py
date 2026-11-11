"""Render experiment results as one self-contained local gallery.

The gallery is the honest half of the workbench: it draws exactly the segments an
experiment returned, measures what it drew in the browser, and reports the
difference. It never edits the composition, and it never claims to be the
production reader.

Synthetic pictures are generated here as inline SVG. They are labeled fictional
and abstract on purpose: a layout argument should not depend on borrowed art.
"""

from __future__ import annotations

# The stylesheet and measurement script are long single-line strings; wrapping them
# would make the CSS unreadable for no gain.
# ruff: noqa: E501
import html
import json
from dataclasses import asdict
from typing import Any

from .experiments import RENDERED_LAYOUTS
from .model import Item, Scenario
from .results import ExperimentResult, Segment

PAGE_WIDTH = 900
PAGE_HEIGHT = 1100

_PALETTE = [
    ("#26313a", "#8fa6a0", "#d9c9a8"),
    ("#3a2a2c", "#b3715a", "#e3cdb4"),
    ("#2c3327", "#7d8b5e", "#dfd3ae"),
    ("#33303c", "#7a6f96", "#ded2c4"),
    ("#1f3438", "#5f8f93", "#e6d8bd"),
]

_CSS = """
:root{--paper:#f7f3ea;--ink:#1c1b17;--muted:#6b6459;--rule:#b9b1a2;--accent:#9c4a2f;--olive:#6c7452}
*{box-sizing:border-box}
body{margin:0;background:#ded9cf;color:var(--ink);font-family:Georgia,'Times New Roman',serif}
.top{max-width:1120px;margin:0 auto;padding:28px 24px 6px}
.eyebrow{font:700 11px ui-sans-serif,system-ui;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
h1{font-size:34px;line-height:1.05;letter-spacing:-.02em;margin:8px 0 10px}
.blurb{font:15px/1.5 ui-sans-serif,system-ui;color:#453f36;max-width:70ch;margin:0 0 14px}
.badges{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}
.badge{font:700 10px ui-sans-serif,system-ui;letter-spacing:.08em;text-transform:uppercase;border:1px solid var(--rule);background:#fff;padding:4px 8px}
.badge.synth{background:#f3ecdc}.badge.private{background:#f6e3dc}
.tabs{display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid var(--rule);padding-bottom:10px;margin-bottom:16px}
.tab{font:600 12px ui-sans-serif,system-ui;background:#fff;border:1px solid var(--rule);padding:7px 12px;cursor:pointer}
.tab[aria-selected=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
.panel{display:none}.panel.on{display:block}
.meta{display:grid;grid-template-columns:1.1fr 1fr;gap:18px;margin-bottom:16px}
.card{background:#fff;border:1px solid var(--rule);padding:14px 16px}
.card h2{font:700 12px ui-sans-serif,system-ui;letter-spacing:.08em;text-transform:uppercase;margin:0 0 8px;color:var(--muted)}
.card p{font:13px/1.5 ui-sans-serif,system-ui;margin:0 0 8px}
.card ol{margin:0;padding-left:18px;font:12.5px/1.45 ui-sans-serif,system-ui}
.card li{margin-bottom:4px}
.ok{color:#3d6b32;font-weight:700}.bad{color:#a33a25;font-weight:700}
.sheets{display:flex;gap:20px;overflow-x:auto;padding:6px 24px 26px;scroll-snap-type:x proximity}
.sheet{flex:0 0 auto;width:900px;height:1100px;background:var(--paper);padding:34px 40px 22px;display:flex;flex-direction:column;box-shadow:0 10px 28px #0002;scroll-snap-align:center;overflow:hidden;position:relative}
.runhead{display:flex;justify-content:space-between;border-bottom:1.5px solid var(--ink);padding-bottom:8px;font:700 10px ui-sans-serif,system-ui;letter-spacing:.1em;text-transform:uppercase}
.sheet-body{flex:1;min-height:0;display:grid;grid-template-columns:repeat(12,1fr);gap:0 20px;align-content:start;margin-top:16px;overflow:hidden}
.seg{grid-column:span var(--span,12);min-width:0}
.lay-feature-pair{display:grid;grid-template-columns:7fr 5fr;gap:22px;align-items:end;margin-bottom:16px}
.lay-feature-pair .zone-title{min-width:0}
.lay-feature-pair .zone-art img{display:block;width:100%;height:360px;object-fit:cover;background:#e6dfd1}
.kicker{font:700 9px ui-sans-serif,system-ui;letter-spacing:.16em;text-transform:uppercase;color:var(--olive);border-top:2px solid var(--accent);padding-top:6px;margin-bottom:10px}
.display{font-size:var(--title,44px);line-height:1.02;letter-spacing:-.035em;margin:0 0 10px;font-weight:700;overflow-wrap:anywhere}
.deck{font-size:15.5px;line-height:1.34;color:#3b352c;margin:0 0 8px;max-width:34em}
.byline{font:11px ui-sans-serif,system-ui;color:var(--muted);letter-spacing:.04em;text-transform:uppercase}
.lay-type-led{border-left:6px solid var(--olive);padding-left:20px;margin-bottom:16px}
.lay-type-led .display{font-size:var(--title,54px);max-width:20ch}
.lay-type-led .deck{font-size:16.5px;max-width:38em}
.flow{font-size:14.5px;line-height:1.44;column-gap:20px;column-fill:auto;height:100%;overflow:hidden}
.lay-feature-pair .flow,.lay-type-led .flow{column-count:3;min-height:280px}
.lay-quiet-measure{display:grid;grid-template-columns:7fr 4fr;gap:26px}
.lay-quiet-measure .flow{column-count:2;column-gap:22px;height:auto;font-size:14.6px;line-height:1.5}
.lay-quiet-measure .rail{border-top:2px solid var(--accent);padding-top:9px;font:11px/1.55 ui-sans-serif,system-ui;color:var(--muted);text-transform:uppercase;letter-spacing:.07em}
.lay-quiet-measure .rail b{display:block;font-size:13px;letter-spacing:.02em;text-transform:none;color:var(--ink);margin-bottom:6px;line-height:1.25}
.lay-dense-columns .flow{column-count:4;font-size:12.6px;line-height:1.42}
.lay-solver-story .flow{column-count:3;font-size:13.5px;line-height:1.42}
.lay-support-brief{border-top:1px solid var(--rule);padding-top:9px;margin-bottom:14px}
.lay-support-brief .head{font-size:17px;line-height:1.14;margin:0 0 6px;font-weight:700}
.lay-support-brief .flow{column-count:1;font-size:12.6px;line-height:1.42}
.flow p{margin:0 0 10px;break-inside:avoid}
.flow h3{font-size:16px;line-height:1.14;margin:12px 0 7px;break-after:avoid}
.flow blockquote{margin:10px 0;padding-left:12px;border-left:3px solid var(--accent);font-size:16px;line-height:1.3;font-style:italic;break-inside:avoid}
.flow ul{margin:0 0 10px;padding-left:16px}
.flow figure{margin:0 0 10px;break-inside:avoid}
.flow img{display:block;width:100%;max-height:250px;object-fit:cover;background:#e6dfd1}
.cont{font:700 10px ui-sans-serif,system-ui;letter-spacing:.12em;text-transform:uppercase;color:var(--olive);border-top:1px solid var(--rule);padding-top:8px;margin-bottom:12px;display:flex;justify-content:space-between}
.folio{display:flex;justify-content:space-between;border-top:1px solid var(--ink);margin-top:12px;padding-top:6px;font:700 9.5px ui-sans-serif,system-ui;letter-spacing:.1em;text-transform:uppercase}
.section-tag{font:700 9.5px ui-sans-serif,system-ui;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin-bottom:8px}
.drift{background:#fff;border:1px solid var(--rule);padding:12px 16px;margin:0 24px 24px;font:12.5px/1.5 ui-sans-serif,system-ui}
.drift table{border-collapse:collapse;width:100%} .drift td,.drift th{border-bottom:1px solid #eee;padding:4px 6px;text-align:left;vertical-align:top;font-size:12px}
.hint{font:12px/1.5 ui-sans-serif,system-ui;color:var(--muted);margin:0 0 14px}
"""

_SCRIPT = """
const report=document.querySelectorAll('.panel');
const rows=[];
document.querySelectorAll('.sheet').forEach(sheet=>{
  const body=sheet.querySelector('.sheet-body');
  const over=body.scrollHeight>body.clientHeight+1||body.scrollWidth>body.clientWidth+1;
  const figs=[...sheet.querySelectorAll('img')].filter(i=>i.complete&&!i.naturalWidth).length;
  rows.push({experiment:sheet.dataset.experiment,page:Number(sheet.dataset.page),overflow:over,brokenImages:figs});
  sheet.dataset.drift=over?'overflow':'ok';
});
const target=document.getElementById('drift-body');
rows.forEach(r=>{const tr=document.createElement('tr');
 [r.experiment,r.page,r.overflow?'overflow':'fits',r.brokenImages].forEach(v=>{const td=document.createElement('td');td.textContent=String(v);tr.append(td)});
 target.append(tr)});
const pagesOver=rows.filter(r=>r.overflow).length;
document.getElementById('drift-summary').textContent=pagesOver===0
 ? 'Browser measurement: every page fits its declared height ('+rows.length+' pages checked).'
 : 'Browser measurement: '+pagesOver+' of '+rows.length+' pages overflow their declared height. The estimate drifted; the pages below clip.';
document.getElementById('drift-summary').className=pagesOver===0?'ok':'bad';
window.workbench={pages:rows,pagesOver};
document.querySelectorAll('.tab').forEach(tab=>tab.addEventListener('click',()=>{
  document.querySelectorAll('.tab').forEach(t=>t.setAttribute('aria-selected','false'));
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('on'));
  tab.setAttribute('aria-selected','true');
  document.getElementById(tab.dataset.panel).classList.add('on');
}));
"""


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def _art(name: str, *, ratio: float = 1.6) -> str:
    """Deterministic abstract art for a synthetic picture, as a data URI."""
    digest = sum(ord(character) for character in name)
    ink, mid, wash = _PALETTE[digest % len(_PALETTE)]
    width = 800
    height = int(width / ratio)
    bands = []
    for index in range(3):
        y = int(height * (0.18 + index * 0.24))
        bands.append(
            f'<rect x="0" y="{y}" width="{width}" height="{max(6, height // 22)}" fill="{mid}" opacity="0.55"/>'
        )
    return "data:image/svg+xml;utf8," + _uri_escape(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<rect width="{width}" height="{height}" fill="{wash}"/>'
        f'<circle cx="{int(width * 0.72)}" cy="{int(height * 0.34)}" r="{int(height * 0.26)}" fill="{ink}" opacity="0.9"/>'
        f'<path d="M0 {int(height * 0.78)} L{width} {int(height * 0.52)} L{width} {height} L0 {height} Z" fill="{ink}" opacity="0.82"/>'
        + "".join(bands)
        + "</svg>"
    )


def _uri_escape(svg: str) -> str:
    return (
        svg.replace("%", "%25")
        .replace("#", "%23")
        .replace("<", "%3C")
        .replace(">", "%3E")
        .replace('"', "'")
        .replace("\n", " ")
    )


def _image_src(item: Item, url: str) -> str:
    if url.startswith("art://"):
        ratio = (item.aspect or 1.6) if url == item.image else 1.6
        return _art(url.removeprefix("art://"), ratio=ratio)
    return url


def _block_html(item: Item, block: dict[str, Any]) -> str:
    kind = block.get("kind")
    if kind == "heading":
        return f"<h3>{_escape(block.get('text', ''))}</h3>"
    if kind == "quote":
        return f"<blockquote>{_escape(block.get('text', ''))}</blockquote>"
    if kind == "list":
        entries = "".join(f"<li>{_escape(entry)}</li>" for entry in block.get("items") or [])
        return f"<ul>{entries}</ul>"
    if kind == "image":
        src = _image_src(item, str(block.get("url", "")))
        alt = _escape(block.get("alt") or "")
        return f'<figure><img src="{_escape(src)}" alt="{alt}"></figure>'
    return f"<p>{_escape(block.get('text', ''))}</p>"


def _display_size(title: str) -> int:
    words = len(title.split())
    if words <= 6:
        return 56
    if words <= 9:
        return 46
    if words <= 13:
        return 38
    return 32


def _segment_html(scenario: Scenario, page_section: str, segment: Segment) -> str:
    if segment.layout not in RENDERED_LAYOUTS:
        raise ValueError(f"renderer does not know layout {segment.layout!r}")
    item = scenario.item(segment.item_id)
    body = item.body[segment.block_start : segment.block_end + 1]
    role = f"{item.source} · {item.title}"
    if segment.part > 1:
        header = (
            f'<div class="cont"><span>Continued from page {segment.part - 1}</span>'
            f"<span>{_escape(item.source)}</span></div>"
        )
        flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
        return (
            f'<section class="seg lay-{_escape(segment.layout)}" style="--span:12" '
            f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
            f"{header}{flow}</section>"
        )
    if segment.layout == "support-brief":
        flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
        return (
            f'<section class="seg lay-support-brief" style="--span:{segment.span}" '
            f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
            f'<div class="section-tag">{_escape(page_section)}</div>'
            f'<h2 class="head">{_escape(item.title)}</h2>{flow}'
            f'<div class="byline">{_escape(item.source)}</div></section>'
        )
    if segment.layout == "feature-pair":
        art = (
            f'<img src="{_escape(_image_src(item, item.image or ""))}" alt="">'
            if item.image
            else ""
        )
        flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
        return (
            f'<section class="seg lay-feature-pair" style="--span:12;--title:{_display_size(item.title)}px" '
            f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
            f'<div class="zone-title"><div class="kicker">{_escape(item.source)}</div>'
            f'<h2 class="display">{_escape(item.title)}</h2>'
            f'<p class="deck">{_escape(item.deck or "")}</p>'
            f'<div class="byline">{_escape(item.byline or item.source)}</div></div>'
            f'<div class="zone-art">{art}</div></section>'
            f'<section class="seg" style="--span:12">{flow}</section>'
        )
    if segment.layout == "type-led":
        flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
        return (
            f'<section class="seg lay-type-led" style="--span:12;--title:{_display_size(item.title) + 8}px" '
            f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
            f'<div class="kicker">{_escape(item.source)}</div>'
            f'<h2 class="display">{_escape(item.title)}</h2>'
            f'<p class="deck">{_escape(item.deck or "")}</p>'
            f'<div class="byline">{_escape(item.byline or item.source)}</div></section>'
            f'<section class="seg lay-type-led" style="--span:12">{flow}</section>'
        )
    if segment.layout == "quiet-measure":
        flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
        return (
            f'<section class="seg lay-quiet-measure" style="--span:12" '
            f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
            f"<div>{flow}</div>"
            f'<aside class="rail"><b>{_escape(item.title)}</b>{_escape(item.source)}</aside></section>'
        )
    flow = '<div class="flow">' + "".join(_block_html(item, block) for block in body) + "</div>"
    return (
        f'<section class="seg lay-{_escape(segment.layout)}" style="--span:{segment.span}" '
        f'aria-label="{_escape(role)}" data-item="{_escape(item.id)}">'
        f'<div class="section-tag">{_escape(page_section)}</div>{flow}</section>'
    )


def _page_html(scenario: Scenario, experiment: str, page: Any) -> str:
    body = "".join(_segment_html(scenario, page.section, segment) for segment in page.segments)
    return (
        f'<article class="sheet" data-experiment="{_escape(experiment)}" data-page="{page.number}">'
        f'<div class="runhead"><span>{_escape(scenario.name)}</span>'
        f"<span>{_escape(page.section or 'Edition')}</span>"
        f"<span>{_escape(experiment)} · {page.number}</span></div>"
        f'<div class="sheet-body">{body}</div>'
        f'<div class="folio"><span>{_escape(scenario.name)}</span><span>{page.number}</span></div>'
        f"</article>"
    )


def render_gallery(
    scenario: Scenario,
    results: dict[str, ExperimentResult],
    problems: dict[str, list[str]],
) -> str:
    origin_class = "private" if scenario.origin == "private" else "synth"
    origin_label = "Private local content" if scenario.origin == "private" else "Synthetic corpus"
    tabs: list[str] = []
    panels: list[str] = []
    for index, (name, result) in enumerate(results.items()):
        selected = "true" if index == 0 else "false"
        tabs.append(
            f'<button class="tab" role="tab" aria-selected="{selected}" data-panel="panel-{_escape(name)}">'
            f"{_escape(result.label)}</button>"
        )
        page_problems = problems.get(name, [])
        status = (
            '<p class="ok">Structural checks passed.</p>'
            if not page_problems
            else '<p class="bad">Structural checks failed:</p><ol>'
            + "".join(f"<li>{_escape(item)}</li>" for item in page_problems)
            + "</ol>"
        )
        decisions = "".join(f"<li>{_escape(line)}</li>" for line in result.decisions)
        warnings = "".join(f"<li>{_escape(line)}</li>" for line in result.warnings)
        omissions = "".join(
            f"<li>{_escape(omission.item_id)}: {_escape(omission.code)}"
            + (f" ({_escape(omission.detail)})" if omission.detail else "")
            + "</li>"
            for omission in result.omissions
        )
        sheets = "".join(_page_html(scenario, name, page) for page in result.pages)
        pages_label = f"{len(result.pages)} pages" if result.pages else "no pages"
        refusal = (
            '<p class="bad">This approach refused the material.</p>' if not result.pages else ""
        )
        panels.append(
            f'<section class="panel{" on" if index == 0 else ""}" id="panel-{_escape(name)}" role="tabpanel">'
            f'<div class="meta">'
            f'<div class="card"><h2>This experiment</h2><p>{_escape(result.label)} ({pages_label})</p>'
            f"<p>{_escape(result.caveat)}</p>{refusal}{status}</div>"
            f'<div class="card"><h2>What decided the pages</h2><ol>{decisions}{warnings}</ol>'
            + (
                f"<h2 style='margin-top:12px'>Deliberately left out</h2><ol>{omissions}</ol>"
                if omissions
                else ""
            )
            + "</div></div>"
            f'<p class="hint">Pages use the workbench renderer. Scroll sideways for the sequence; '
            f"page counts are this experiment's, not the production reader's.</p>"
            f'<div class="sheets">{sheets}</div></section>'
        )
    return (
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>Composition workbench · {_escape(scenario.name)}</title><style>{_CSS}</style></head><body>"
        f'<header class="top"><div class="eyebrow">Composition workbench</div>'
        f"<h1>{_escape(scenario.name)}</h1>"
        f'<p class="blurb">{_escape(scenario.blurb)}</p>'
        f'<div class="badges"><span class="badge {origin_class}">{_escape(origin_label)}</span>'
        f"<span class='badge'>{len(scenario.all_item_ids())} stories</span>"
        f"<span class='badge'>{scenario.source_count} sources</span>"
        f"<span class='badge'>{len(scenario.sections)} sections</span></div>"
        f'<div class="tabs" role="tablist">{"".join(tabs)}</div></header>'
        f'<div class="drift"><p id="drift-summary">Measuring pages…</p>'
        f"<table><thead><tr><th>Experiment</th><th>Page</th><th>Browser</th><th>Broken images</th></tr></thead>"
        f'<tbody id="drift-body"></tbody></table></div>'
        f"{''.join(panels)}<script>{_SCRIPT}</script></body></html>"
    )


def write_gallery(
    path: Any,
    scenario: Scenario,
    results: dict[str, ExperimentResult],
    problems: dict[str, list[str]],
) -> None:
    path.write_text(render_gallery(scenario, results, problems))
    path.chmod(0o600)


def results_json(results: dict[str, ExperimentResult], problems: dict[str, list[str]]) -> str:
    """A machine-readable run record, so two runs can be diffed."""
    payload = {
        name: {
            "label": result.label,
            "caveat": result.caveat,
            "pages": len(result.pages),
            "segments": sum(len(page.segments) for page in result.pages),
            "decisions": list(result.decisions),
            "omissions": [asdict(omission) for omission in result.omissions],
            "warnings": list(result.warnings),
            "metrics": result.metrics,
            "status": result.status,
            "problems": problems.get(name, []),
        }
        for name, result in results.items()
    }
    return json.dumps(payload, indent=2, default=str)
