"""Read an edition the way a reader meets it: one page at a time, with neighbours.

The proof sheet answers "is this page sound?" with a grid, a number and a
verdict. That is the wrong surface for the question the editorial review keeps
asking: does this *sequence* hold together, and can a reader tell what to do on
each page? A contact sheet of the whole issue, one page open at a time, with the
page before and the page after one click away, is the surface for that.

Every page also carries two claims the composer makes about itself, kept apart on
purpose:

  * **focus** — what the finished page is *predicted* to put first, read off the
    regions that were printed. This is a post-composition heuristic, not an
    intention the composer considered when it chose the page: a plate being present
    does not prove a plate dominates. It is labelled as a prediction for that
    reason. An intended focus would have to be carried into the selection decision
    and recorded there; when it is, it is shown beside this, not merged with it.
  * **task** — what the reader should be able to do here, by role. A page that
    cannot be read, resumed or left comfortably fails its task however good its
    fill.

Three focuses are worth keeping apart: *intended* (what a candidate was designed
to emphasise — not recorded yet), *predicted* (this file's heuristic), and
*observed* (what a reader says they noticed). Disagreement between them is the
evidence; merging them hides it.

Both are structured, so a reviewer can disagree with a specific claim instead of
with the whole plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

from ..model import Scenario
from . import look
from .measure import Measure
from .plan import EditionPlan, PagePlan
from .proof import _one_page, diagram, write_fonts

#: What each page role asks of a reader. A role that is not here is a role nobody
#: has written the task for yet, which is itself worth seeing.
TASKS: dict[str, str] = {
    "whole": "Take in the whole issue, and know it is complete.",
    "arrival": "Notice the lead, and see the shape of today's edition.",
    "immersion": "Resume reading, and keep the measure.",
    "quiet": "Resume reading, and keep the measure.",
    "contrast": "See why the pace changed, and where to go next.",
    "second-moment": "Meet the second thing worth your attention.",
    "close": "Finish comfortably, and know you have reached the end.",
}

#: The roles whose focus is a claim about how reading continues.
_RESUMING = frozenset({"immersion", "quiet"})


@dataclass(frozen=True, slots=True)
class Claim:
    """What the composer says this page is for. Two claims, never one score."""

    page: int
    role: str
    focus: str
    focus_reason: dict[str, object]
    task: str


def _focus(m: Measure, page: PagePlan) -> tuple[str, dict[str, object]]:
    """What this page puts first, in the plan's own terms.

    Read off the regions that were actually printed, so the claim cannot drift
    from the page: a tile region means the poster, a lead region means the
    headline, a continuation means the first line of the resumed text.
    """
    for region in page.regions:
        if region.role == "tile":
            return (
                "the poster in the media panel",
                {
                    "kind": "reading",
                    "code": "focus-poster",
                    "params": {"page": page.number, "span": region.span, "rows": region.rows},
                },
            )
    for region in page.regions:
        if region.role == "plate":
            return (
                "the plate picture",
                {
                    "kind": "reading",
                    "code": "focus-plate",
                    "params": {"page": page.number, "span": region.span, "rows": region.rows},
                },
            )
    for region in page.regions:
        if region.role == "lead":
            item = m.scenario.item(region.part.item_id)
            return (
                f"“{item.title}”",
                {
                    "kind": "reading",
                    "code": "focus-headline",
                    "params": {
                        "page": page.number,
                        "item": region.part.item_id,
                        "span": region.span,
                    },
                },
            )
    for region in page.regions:
        if region.role == "continuation":
            return (
                "the first line of the continuation",
                {
                    "kind": "reading",
                    "code": "focus-continuation",
                    "params": {"page": page.number, "item": region.part.item_id},
                },
            )
    first = page.regions[0] if page.regions else None
    return (
        "the first column of type",
        {
            "kind": "reading",
            "code": "focus-text",
            "params": {
                "page": page.number,
                "regions": len(page.regions),
                "span": first.span if first else 0,
            },
        },
    )


def claims(m: Measure, plan: EditionPlan) -> list[Claim]:
    """One claim pair per page, in reading order."""
    out: list[Claim] = []
    for page in plan.pages:
        focus, reason = _focus(m, page)
        out.append(
            Claim(
                page=page.number,
                role=page.role or "unroled",
                focus=focus,
                focus_reason=reason,
                task=TASKS.get(page.role or "", "No task written for this page role yet."),
            )
        )
    return out


_CSS = """
:root{--paper:#fbf8f1;--ink:#191512;--quiet:#6b6154;--rule:#d9d1bf;--wash:#f1ebdc}
*{box-sizing:border-box}
body{margin:0;background:#e8e2d4;color:var(--ink);
 font:15px/1.5 "Source Serif 4",Georgia,serif}
header{display:flex;align-items:baseline;gap:1.2rem;flex-wrap:wrap;
 padding:.9rem 1.4rem;border-bottom:1px solid var(--rule);background:var(--paper)}
header h1{margin:0;font-size:1rem;letter-spacing:.14em;text-transform:uppercase}
header .where{color:var(--quiet);font-size:.82rem}
header .claim{margin-left:auto;display:flex;gap:1.4rem;font-size:.8rem;color:var(--quiet)}
header .claim b{color:var(--ink);font-weight:600}
main{display:grid;grid-template-columns:168px 1fr;gap:1.4rem;padding:1.4rem;
 max-width:1500px;margin:0 auto}
nav.rail ol{list-style:none;margin:0;padding:0;display:grid;gap:.35rem}
nav.rail a{display:block;text-decoration:none;color:var(--ink);
 border:1px solid var(--rule);background:var(--paper);padding:.35rem .45rem;
 font-size:.72rem;line-height:1.25}
nav.rail a.here{border-color:var(--ink);box-shadow:0 0 0 2px var(--wash) inset}
nav.rail a .n{float:right;color:var(--quiet)}
nav.rail a .role{display:block;color:var(--quiet);font-size:.66rem;
 letter-spacing:.08em;text-transform:uppercase}
figure{margin:0;background:var(--paper);border:1px solid var(--rule)}
figure iframe{display:block;width:100%;height:min(84vh,1180px);border:0}
figcaption{display:flex;gap:1rem;align-items:baseline;flex-wrap:wrap;
 padding:.6rem .9rem;border-top:1px solid var(--rule);font-size:.8rem;color:var(--quiet)}
figcaption b{color:var(--ink);font-weight:600}
.turn{display:flex;gap:.6rem;align-items:center;justify-content:space-between;
 padding:.2rem 0 .5rem}
.turn a{color:var(--ink);text-decoration:none;border-bottom:1px solid var(--rule);
 font-size:.82rem}
.turn a:hover{border-color:var(--ink)}
.claims{padding:.7rem .9rem;background:var(--wash);border:1px solid var(--rule);
 font-size:.82rem}
.claims dt{color:var(--quiet);font-size:.68rem;letter-spacing:.1em;
 text-transform:uppercase;margin-top:.5rem}
.claims dt:first-child{margin-top:0}
.claims dd{margin:.15rem 0 0}
.claims code{font:11px/1.4 ui-monospace,monospace;color:var(--quiet)}
@media (max-width:900px){main{grid-template-columns:1fr}}
"""


def _page_html(
    scenario: Scenario,
    plan: EditionPlan,
    claim: Claim,
    label: str,
    look_name: str,
    page_dir: str,
    index: int,
    total: int,
) -> str:
    stem = f"read-{index}"
    back = (
        f'<a href="read-{index - 1}.html">← page {index - 1}</a>' if index > 1 else "<span></span>"
    )
    on = (
        f'<a href="read-{index + 1}.html">page {index + 1} →</a>'
        if index < total
        else "<span></span>"
    )
    items = []
    for page in plan.pages:
        here = " here" if page.number == claim.page else ""
        role = escape(page.role or "unroled")
        items.append(
            f'<li><a class="{here.strip()}" href="read-{page.number}.html">'
            f'<span class="role">{role}</span>'
            f'<span class="n">{page.number}</span></a></li>'
        )
    reason = claim.focus_reason
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<title>{escape(label)} · page {claim.page} of {total}</title><style>{_CSS}</style></head>
<body>
<header>
  <h1>{escape(label)}</h1>
  <span class="where">{escape(look_name)} · page {claim.page} of {total}</span>
  <span class="claim"><span><b>{escape(claim.role)}</b> page</span>
  <span>{escape(claim.task)}</span></span>
</header>
<main>
  <nav class="rail"><ol>{"".join(items)}</ol></nav>
  <div>
    <div class="turn">{back}{on}</div>
    <figure>
      <iframe src="{page_dir}/{stem}.html" title="page {claim.page}"></iframe>
      <figcaption><b>page {claim.page}</b>
        <span>{escape(claim.role)} · device {escape(plan.pages[claim.page - 1].device)}</span>
        <a href="{page_dir}/{stem}.html" target="_blank">full size ↗</a></figcaption>
    </figure>
    <dl class="claims">
      <dt>The review tool predicts this page emphasises</dt>
      <dd>{escape(claim.focus)}</dd>
      <dt>The reader should be able to</dt>
      <dd>{escape(claim.task)}</dd>
      <dt>Reason</dt>
      <dd><code>{escape(str(reason.get("code")))} {escape(str(reason.get("params")))}</code></dd>
    </dl>
  </div>
</main></body></html>"""


def render(
    scenario: Scenario,
    plan: EditionPlan,
    *,
    label: str,
    look_name: str,
    out: Path,
    fonts: bool = True,
) -> Path:
    """Write the walkable edition: `read-1.html` … `read-n.html` and `index.html`."""
    out.mkdir(parents=True, exist_ok=True)
    page_dir = out / "pages"
    page_dir.mkdir(exist_ok=True)
    if fonts:
        write_fonts(page_dir)
    m = Measure(scenario, chosen_look=look.DEFAULT)
    scenario = m.scenario
    m.look = look.DEFAULT
    written = claims(m, plan)
    total = len(plan.pages)
    for index, page in enumerate(plan.pages, start=1):
        (page_dir / f"read-{index}.html").write_text(_one_page(scenario, plan, page))
        (out / f"read-{index}.html").write_text(
            _page_html(scenario, plan, written[index - 1], label, look_name, "pages", index, total)
        )
    strip = "".join(diagram(page, m.capacity_for(page.number)) for page in plan.pages)
    listing = "".join(
        f'<li><a href="read-{claim.page}.html"><b>{claim.page}</b> {escape(claim.role)} — '
        f"{escape(claim.focus)}</a></li>"
        for claim in written
    )
    (out / "index.html").write_text(
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<title>{escape(label)} · reading</title><style>{_CSS}
.strip-pages{{display:flex;gap:4px;align-items:flex-end}}
.lede{{max-width:60ch;color:var(--quiet);font-size:.88rem}}
ul.claims-list{{columns:2;font-size:.85rem;line-height:1.7}}</style></head>
<body><header><h1>{escape(label)}</h1>
<span class="where">{escape(look_name)} · {total} pages</span></header>
<main style="grid-template-columns:1fr">
<div>
<p class="lede">Every page of the edition, in reading order. Each page opens with its
neighbours one click away. The focus under a page is a <b>prediction</b> read off the
printed regions, not an intention the composer recorded and not a measurement of a
reader. The task is a design requirement, and a reader can fail it.</p>
<div class="strip-pages">{strip}</div>
<ul class="claims-list">{listing}</ul>
<p><a href="read-1.html">Start reading →</a></p>
</div></main></body></html>"""
    )
    return out / "index.html"


__all__ = ["TASKS", "Claim", "claims", "render"]
