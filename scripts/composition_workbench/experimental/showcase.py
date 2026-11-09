"""Compose several experimental editions and show them side by side.

This is the iteration loop: change a weight or a device, run one command, and
judge complete editions instead of guessing. A variant is a name plus planner
weights. Nothing here is production composition.

The showcase draws with the one experimental drawing, so a variant cannot look
better than the plan it came from.
"""

from __future__ import annotations

import contextlib
from dataclasses import replace
from html import escape
from pathlib import Path

from ..model import Scenario
from . import designers, kinds, look, studio, voice
from . import target as target_plan
from .compare import write_fonts
from .devices import DEVICE_LABELS, DEVICES, PageState, Pending
from .draw import draw_edition, shell
from .measure import Measure
from .plan import EditionPlan, PagePlan
from .select import _queues as queues
from .verify import check, report

LOOKS_DIR = Path(__file__).resolve().parents[1] / "looks"
"""Where the curated looks live. Each file is one tab in the showcase."""


def states(scenario: Scenario) -> tuple[tuple[str, PageState, Measure], ...]:
    """The page states the palette is shown on.

    The opening, an inside page, and one state per kind that a panel can print, so
    a panel device is never missing from the sheet because the first section had
    no picture story in it.
    """
    m = Measure(scenario)
    scenario = m.scenario
    section = scenario.sections[0]
    stories, briefs = queues(section, scenario, m)
    out: list[tuple[str, PageState, Measure]] = [
        ("opening", PageState(1, section.title, tuple(stories), tuple(briefs), True), m),
        (
            "inside",
            PageState(
                3,
                section.title,
                tuple(
                    Pending(
                        story.item_id,
                        story.start + 1 if story.start == 0 else story.start,
                        story.role,
                        story.part,
                    )
                    for story in stories
                ),
                tuple(briefs),
                False,
            ),
            m,
        ),
    ]
    for kind_name in ("picture-story", "data-report", "listing"):
        items = [
            item
            for item_id in scenario.all_item_ids()
            if kinds.of(item := scenario.item(item_id)).name == kind_name
        ]
        if not items:
            continue
        head = items[0]
        out.append(
            (
                f"kind:{kind_name}",
                PageState(
                    3,
                    section.title,
                    (Pending(head.id, 0, "story", 1),),
                    tuple(briefs),
                    False,
                ),
                m,
            )
        )
    return tuple(out)


def studies(scenario: Scenario) -> tuple[EditionPlan, ...]:
    """Every device the material allows, on two page states, as swatches.

    A designer looks at the alternatives before choosing. This is the palette:
    the opening state and an inside state, each drawn by every device that can
    print it, checked and drawn by the same code as an edition, so no study can
    be prettier than the page it would really produce.
    """
    section = scenario.sections[0]
    studies_out: list[EditionPlan] = []
    for where, state, m in states(scenario):
        for device in DEVICES:
            draft = device.compose(m, state)
            if draft is None:
                continue
            page = PagePlan(
                number=state.number,
                section=section.title,
                device=draft.device,
                regions=draft.regions,
            )
            studies_out.append(
                EditionPlan(
                    name=f"study-{where}-{draft.device}",
                    label=f"Study, {where}: {DEVICE_LABELS[draft.device]}",
                    caveat=(
                        "One page state printed by one device so the devices can be "
                        "compared. Not a plan and not a claim about the material."
                    ),
                    tokens=m.tokens(),
                    pages=(page,),
                    meta={"study": draft.device, "state": where},
                )
            )
    return tuple(studies_out)


def compose_showcase(scenario: Scenario) -> list[EditionPlan]:
    editions = [voice.compose(scenario)]
    # The hand-made target is written against the harbour issue only. A second
    # corpus is planned, not hand-authored, and the showcase says so by leaving
    # the target tab out rather than inventing one.
    with contextlib.suppress(KeyError):
        editions.append(target_plan.compose(scenario))
    for cell in studio.studio(scenario):
        if cell.plan is None:
            continue
        editions.append(
            replace(
                cell.plan,
                label=f"{cell.artist.label} — {cell.designer.label}",
                notes=(
                    *cell.plan.notes,
                    cell.designer.stance,
                    *(
                        f"{check.name}: {check.detail}"
                        for check in (cell.verdict.checks if cell.verdict else ())
                        if check.state != "pass"
                    ),
                ),
            )
        )
    editions.extend(studies(scenario))
    return editions


_SCRIPT = """
const tabs=[...document.querySelectorAll('[data-tab]')];
const panels=[...document.querySelectorAll('[data-panel]')];
const state=new Map();
function drift(){
  const rows=[];
  for(const sheet of document.querySelectorAll('.sheet')){
    const leading=parseFloat(getComputedStyle(sheet).getPropertyValue('--leading'));
    let worst=0; let where='';
    for(const region of sheet.querySelectorAll('.region')){
      const planned=Number(region.dataset.rows)*leading;
      const d=region.scrollHeight-planned;
      if(d>worst){worst=d;where=`${region.dataset.slot} ${region.dataset.item}`;}
    }
    rows.push({page:sheet.dataset.page,worst:Math.round(worst),where});
  }
  const box=document.querySelector('[data-drift]');
  if(!box) return;
  const bad=rows.filter(r=>r.worst>4);
  box.textContent=bad.length
    ? `Drawn taller than planned on ${bad.length} of ${rows.length} pages: `
      +bad.map(r=>`p${r.page} +${r.worst}px (${r.where})`).join('; ')
      +'. The diagnostic drawing approximates the measured page.'
    : `Every region drew within 4 px of its planned height (${rows.length} pages).`;
}
function fit(){
  for(const panel of panels){
    const frame=panel.querySelector('.paper-frame');
    if(!frame) continue;
    const sheets=[...panel.querySelectorAll('.sheet')];
    if(!sheets.length) continue;
    const sample=sheets[0];
    const available=frame.clientWidth;
    // Read the paper's size from its own tokens: offsetWidth is 0 while a panel
    // is hidden, and a stale scale would pin every page off-centre.
    const style=getComputedStyle(sample);
    const paper=parseFloat(style.getPropertyValue('--content-width'))
      +2*parseFloat(style.getPropertyValue('--margin'));
    const width=Number.isFinite(paper)&&paper>0?paper:(sample.offsetWidth||1);
    if(available<=0) continue;
    // A page sits on a desk, not against the wall: fill the frame up to a
    // readable zoom and centre it, so every page has the same margins.
    const scale=Math.min(1.4,Math.max(0.4,available/Math.max(1,width)));
    const side=Math.max(0,(available-width*scale)/2);
    for(const sheet of sheets){
      sheet.style.transform=`scale(${scale})`;
      sheet.style.transformOrigin='top left';
      sheet.style.marginLeft=side+'px';
    }
    const visible=sheets.find(sheet=>!sheet.hidden)||sample;
    frame.style.height=(visible.offsetHeight*scale)+'px';
  }
}
function paint(){
  for(const panel of panels){
    const name=panel.dataset.panel;
    const sheets=[...panel.querySelectorAll('.sheet')];
    const at=Math.min(state.get(name) ?? 0, Math.max(0, sheets.length-1));
    state.set(name,at);
    sheets.forEach((sheet,index)=>{sheet.hidden=index!==at});
    const count=panel.querySelector('[data-count]');
    if(count) count.textContent=sheets.length?`Page ${at+1} of ${sheets.length}`:'';
    panel.querySelectorAll('[data-prev]').forEach(b=>b.disabled=at<=0);
    panel.querySelectorAll('[data-next]').forEach(b=>b.disabled=at>=sheets.length-1);
  }
  fit();
}
tabs.forEach(tab=>tab.addEventListener('click',()=>{
  tabs.forEach(other=>other.setAttribute('aria-pressed',String(other===tab)));
  panels.forEach(panel=>{panel.hidden=panel.dataset.panel!==tab.dataset.tab});
  paint();
}));
document.querySelectorAll('[data-prev]').forEach(b=>b.addEventListener('click',()=>{
  const panel=b.closest('[data-panel]');const name=panel.dataset.panel;
  state.set(name,Math.max(0,(state.get(name)??0)-1));paint();
}));
document.querySelectorAll('[data-next]').forEach(b=>b.addEventListener('click',()=>{
  const panel=b.closest('[data-panel]');const name=panel.dataset.panel;
  const count=panel.querySelectorAll('.sheet').length;
  state.set(name,Math.min(count-1,(state.get(name)??0)+1));paint();
}));
document.addEventListener('keydown',event=>{
  if(event.target.closest('button, a, input, select')) return;
  const panel=panels.find(p=>!p.hidden); if(!panel) return;
  const name=panel.dataset.panel; const at=state.get(name)??0;
  const count=panel.querySelectorAll('.sheet').length;
  if(event.key==='ArrowRight'){state.set(name,Math.min(count-1,at+1));paint();}
  if(event.key==='ArrowLeft'){state.set(name,Math.max(0,at-1));paint();}
});
window.addEventListener('resize',fit);
window.addEventListener('load',()=>{paint();fit();drift()});
window.addEventListener('resize',fit);
"""


def _facts(scenario: Scenario, plan: EditionPlan) -> str:
    facts = report(scenario, plan)
    problems = check(scenario, plan)
    steps = sorted({region.type_role for page in plan.pages for region in page.regions})
    rows = "".join(
        f"<tr><td>{entry['page']}</td><td>{escape(entry['device'])}</td>"
        f"<td>{entry['used']}/{entry['capacity']}</td><td>{entry['items']}</td>"
        f"<td>{entry['briefs']}</td><td>{entry['blank']}</td></tr>"
        for entry in facts["pages"]
    )
    verdict = (
        '<p class="ok">Every source block printed once. No overlap, no stranded '
        "subheading, no clipped brief.</p>"
        if not problems
        else '<p class="bad">Checks failed:</p><ul class="checks">'
        + "".join(f"<li>{escape(issue)}</li>" for issue in problems[:8])
        + "</ul>"
    )
    return f"""
<div class="facts">
<p>{facts["coverage"]} of {facts["source_blocks"]} blocks · {len(facts["pages"])} pages ·
repeats {facts["adjacent_repeats"]} · steps {", ".join(steps)}</p>
{verdict}
<details><summary>Page by page</summary>
<table><thead><tr><th>Page</th><th>Device</th><th>Rows</th><th>Items</th><th>Briefs</th><th>Blank</th></tr></thead>
<tbody>{rows}</tbody></table></details>
</div>"""


def _contact_sheet(scenario: Scenario, cells: tuple[studio.Cell, ...]) -> str:
    """Every artist against every designer, with the judge's verdict in each cell."""
    if not cells:
        return ""
    artists = list(dict.fromkeys(cell.artist.name for cell in cells))
    stances = list(dict.fromkeys(cell.designer.name for cell in cells))
    index = {cell.name: cell for cell in cells}
    head = "".join(f"<th>{escape(stance)}</th>" for stance in stances)
    body = []
    for artist in artists:
        row = [f"<th>{escape(artist)}</th>"]
        for stance in stances:
            cell = index.get(f"{artist}/{stance}")
            if cell is None or cell.verdict is None:
                row.append('<td class="bad">refused</td>')
                continue
            verdict = cell.verdict
            best = verdict.proven
            style = "ok" if best else ("bad" if not verdict.passed else "")
            row.append(
                f'<td class="{style}">{verdict.numbers["pages"]} pp · '
                f"{verdict.numbers['fill']:.0%} · gap {verdict.numbers['worst_gap']}</td>"
            )
        body.append(f"<tr>{''.join(row)}</tr>")
    return (
        '<div class="facts"><table><caption>The studio: pages · fill · worst gap'
        "</caption><thead><tr><th>artist</th>"
        f"{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )


def render(
    scenario: Scenario,
    plans: list[EditionPlan],
    *,
    looks: tuple[look.Look, ...] | None = None,
) -> str:
    tabs = "".join(
        f'<button type="button" data-tab="{index}" aria-pressed="{index == 0!s}">'
        f"{escape(plan.label)}</button>"
        for index, plan in enumerate(plans)
    )
    panels = []
    for index, plan in enumerate(plans):
        fragment = draw_edition(scenario, plan)
        panels.append(
            f'<section class="panel" data-panel="{index}" {"" if index == 0 else "hidden"}>'
            f"<h2>{escape(plan.label)}</h2>"
            f'<div class="controls"><button type="button" data-prev>← Previous</button>'
            '<span data-count></span><button type="button" data-next>Next →</button></div>'
            f"{_facts(scenario, plan)}"
            f'<div class="paper-frame">{fragment}</div></section>'
        )
    artists = looks or look.load_all(LOOKS_DIR)
    cells = studio.studio(scenario, artists=artists, stances=designers.DESIGNERS)
    intro = (
        '<p class="eyebrow">The Daily Tea / experimental composition</p>'
        "<h1>Artists design, designers compose</h1>"
        '<p class="caveat">Each tab is one whole edition: an artist&rsquo;s vocabulary '
        "composed by a designer&rsquo;s stance, drawn by the one drawing and checked by "
        "the one judge. The table below is the contact sheet — every artist against "
        "every designer, with pages, fill and the worst page. The panel after them is "
        "the palette: every device printed on the same page state.</p>"
        + _contact_sheet(scenario, cells)
        + '<p class="drift" data-drift></p>'
        + '<p class="drift">Regenerate with <code>--plan-comparison</code>. '
        "Synthetic material only.</p>"
    )
    nav = (
        f'<nav class="compare" aria-label="Edition">{tabs}'
        '<a href="http://127.0.0.1:5173/workbench" target="_blank" rel="noreferrer">'
        "Production-reader workbench ↗</a></nav>"
    )
    return shell(
        "Experimental composition showcase",
        f'<header class="top">{intro}{nav}</header><main>{"".join(panels)}</main>',
        _SCRIPT,
    )


def write(scenario: Scenario, out: str | object) -> None:  # pragma: no cover - CLI glue
    from pathlib import Path

    directory = Path(out)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    plans = compose_showcase(scenario)
    write_fonts(directory)
    page = directory / "index.html"
    page.write_text(render(scenario, plans, looks=look.load_all(LOOKS_DIR)))
    page.chmod(0o600)


__all__ = ["LOOKS_DIR", "compose_showcase", "render", "studies", "write"]
