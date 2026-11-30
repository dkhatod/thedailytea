"""The reel's index: dailies first, machine summary second, one verdict per day."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

READ_ME = """Your morning reel. One card per real day, newest first. Look at the A4 sheet first:
that is the paper you would print. The phone strip underneath is the same day reflowed; open it
only if the A4 raises a doubt. A yellow line under a card names what changed since the last reel.
Nothing underlined means nothing changed. Spend about two minutes on a day. Press P to print it,
N not to print it, U if you are not sure. Type one line saying what you saw. If one defect chip
fits, tap it; otherwise leave it blank. Down-arrow moves to the next day. Your words are saved as
you said them and become one ledger row for that day; the pages inside the sheet are never
marked for you."""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _code_label(code: str, params: dict[str, Any]) -> str:
    names = ", ".join(f"{key}={value}" for key, value in sorted(params.items()))
    return f"{code}" + (f" ({names})" if names else "")


def _routes_table(report: dict[str, Any] | None) -> str:
    """One compact, generic table of what fired; no route name lives here."""
    if report is None:
        return "<div class=\"routes\">no route witness</div>"
    lines: list[str] = []
    routes = report.get("routes") or []
    if routes:
        for route in routes:
            codes = ", ".join(route.get("reason_codes", [])) or "no reason code"
            forms = ", ".join(route.get("forms", [])) or "-"
            lines.append(
                f"<tr><td>{_esc(route['route_id'])}</td><td>{_esc(forms)}</td>"
                f"<td>{_esc(codes)}</td></tr>"
            )
        table = (
            "<table class=\"routes\"><thead><tr><th>route</th><th>form</th>"
            "<th>reason codes</th></tr></thead><tbody>"
            + "".join(lines)
            + "</tbody></table>"
        )
    else:
        table = "<div class=\"routes\">no route fired</div>"
    refusal = report.get("refusal")
    if refusal:
        if isinstance(refusal, dict):
            text = _code_label(str(refusal.get("code", "refused")), dict(refusal.get("params", {})))
        else:
            text = str(refusal)
        table += f"<div class=\"routes refusal\">refusal: {_esc(text)}</div>"
    reasons = report.get("refusal_reasons") or []
    if reasons:
        table += f"<div class=\"routes refusal\">reason: {_esc(', '.join(reasons))}</div>"
    return table


def _sheet(day: dict[str, Any], name: str, frame: str, caption: str) -> str:
    if frame in (day.get("shot_frames") or []):
        return (
            f'<figure class="sheet"><figcaption>{_esc(caption)}</figcaption>'
            f'<img src="{_esc(name)}-{frame}.png" alt="{_esc(caption)} for {_esc(name)}" loading="lazy"></figure>'
        )
    reason = (day.get("refusals") or {}).get(frame) or "no sheet"
    return (
        f'<figure class="sheet refused"><figcaption>{_esc(caption)}</figcaption>'
        f'<div class="refusal">no sheet: {_esc(reason)}</div></figure>'
    )


def _card(
    day: dict[str, Any],
    rows: list[dict[str, Any]],
    codes: dict[str, Any],
    routes: dict[str, Any],
) -> str:
    name = day["day"]
    scenario = day.get("scenario_label")
    title = f"scenario: {scenario}" if scenario else name
    timings = day.get("timings", {})
    chips = (
        "".join(
            f'<span class="chip {_esc(row["reason"]["code"])}">{_esc(_code_label(row["reason"]["code"], row["reason"].get("params", {})))}</span>'
            for row in rows
        )
        or '<span class="chip clean">no change</span>'
    )
    taste = "".join(
        f'<option value="{_esc(code)}">{_esc(code)}</option>' for code in codes.get("taste", {})
    )
    uncertain = "".join(
        f'<option value="{_esc(code)}">{_esc(code)}</option>'
        for code in codes.get("uncertainty", {})
    )
    total = float(timings.get("total", 0.0))
    bars = "".join(
        f'<span class="t" title="{_esc(k)}">{_esc(k)} {float(v):.1f}s</span>'
        for k, v in timings.items()
        if k != "total"
    )
    return f"""<article class="day" id="day-{_esc(name)}" data-day="{_esc(name)}">
  <header><h2>{_esc(day.get("date", ""))} · {_esc(title)}</h2>
    <span class="pages">{_esc(day.get("pages", {}).get("a4", 0))} A4 pages · {_esc(day.get("pages", {}).get("phone", 0))} phone pages</span>
    <span class="total">{total:.1f}s</span></header>
  <div class="timings">{bars}</div>
  {_sheet(day, name, "a4", "A4 — the paper you would print")}
  {_sheet(day, name, "phone", "Phone — the same day reflowed")}
  <div class="changes">{chips}</div>
  <div class="fired"><h3>Routes fired</h3>
    {_routes_table(routes.get("a4"))}
    {_routes_table(routes.get("phone"))}
  </div>
  <div class="crops" aria-label="Crop proposals (reserved)"><span>crop proposals: tap one — reserved</span></div>
  <form class="verdict">
    <button type="button" data-verdict="print">PRINT</button>
    <button type="button" data-verdict="not">NOT</button>
    <button type="button" data-verdict="unsure">UNSURE</button>
    <label>note <input type="text" name="note" placeholder="one line about what you saw" required></label>
    <label>code <select name="code"><option value="">— none —</option>{taste}</select></label>
    <label class="uncertainty" hidden>reason <select name="uncertainty">{uncertain}</select></label>
    <button type="submit" class="save">SAVE VERDICT</button>
    <output class="status" aria-live="polite"></output>
  </form>
</article>"""


def build_index(
    *,
    days: list[dict[str, Any]],
    diff_rows: list[dict[str, Any]],
    provenance: dict[str, Any],
    codes: dict[str, Any],
    routes: dict[str, Any],
) -> str:
    """One HTML document, no network resources, no machine summary above the READ-ME."""
    by_day: dict[str, list[dict[str, Any]]] = {}
    for row in diff_rows:
        by_day.setdefault(str(row.get("day")), []).append(row)
    cards = "\n".join(
        _card(day, by_day.get(day["day"], []), codes, routes.get(day["day"], {}))
        for day in days
    )
    totals = [float(day.get("timings", {}).get("total", 0.0)) for day in days]
    peak = max(totals, default=1.0) or 1.0
    trend = "".join(
        f'<div class="bar" title="{_esc(day["day"])}: {value:.1f}s" style="width:{max(1.0, 100 * value / peak):.1f}%"></div>'
        for day, value in zip(days, totals, strict=True)
    )
    saved = json.dumps(provenance, ensure_ascii=False, indent=2)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Edition reel — {_esc(provenance.get("reel_id", ""))}</title>
<style>
:root {{ color-scheme: light; --ink:#1b1b1b; --paper:#f7f5f0; --rule:#c9c4b8; --mark:#b38616; }}
* {{ box-sizing:border-box }} body {{ margin:0; background:var(--paper); color:var(--ink);
  font:16px/1.5 Georgia,'Times New Roman',serif }}
header.top, main {{ max-width:1200px; margin:0 auto; padding:24px }}
.readme {{ border:3px double var(--ink); padding:18px 22px; background:#fffdf8 }}
.readme h1 {{ font:700 30px/1.1 Georgia,serif; margin:0 0 10px; letter-spacing:-.01em }}
.readme label {{ display:block; font:700 13px/1.3 system-ui,sans-serif; text-transform:uppercase;
  letter-spacing:.08em; margin:12px 0 6px }}
.readme textarea {{ width:100%; min-height:64px; border:1px solid var(--ink); background:#fff;
  font:16px/1.5 Georgia,serif; padding:10px }}
.readme p {{ margin:0 }}
.summary {{ border-top:1px solid var(--rule); margin-top:22px; padding-top:12px;
  font:13px/1.5 system-ui,sans-serif }}
.trend {{ display:flex; gap:3px; height:18px; margin:10px 0 }}
.trend .bar {{ background:#33465e; min-width:3px }}
.trend .bar:last-child {{ background:var(--mark) }}
.day {{ border-top:2px solid var(--ink); padding:22px 0 }}
.day header {{ display:flex; align-items:baseline; gap:14px; flex-wrap:wrap }}
.day h2 {{ font:700 24px/1.2 Georgia,serif; margin:0 }}
.day .pages,.day .total,.t {{ font:12px/1.4 system-ui,sans-serif; color:#4b4b4b }}
.day .total {{ margin-left:auto; font-weight:700 }}
.timings {{ display:flex; gap:10px; flex-wrap:wrap; margin:6px 0 12px }}
figure {{ margin:0 0 14px }} figcaption {{ font:700 12px/1.4 system-ui,sans-serif;
  text-transform:uppercase; letter-spacing:.08em; margin-bottom:6px }}
.sheet img {{ width:100%; max-width:2440px; height:auto; image-rendering:auto; border:1px solid var(--rule) }}
.strip img {{ max-width:100%; height:auto; border:1px solid var(--rule) }}
.changes {{ display:flex; gap:6px; flex-wrap:wrap; margin:8px 0 }}
.fired {{ border-top:1px solid var(--rule); margin-top:8px; padding-top:8px }}
.fired h3 {{ font:700 12px/1.3 system-ui,sans-serif; text-transform:uppercase; letter-spacing:.08em; margin:0 0 6px }}
.routes {{ font:12px/1.4 system-ui,sans-serif; color:#33465e; margin:4px 0 }}
.routes table {{ border-collapse:collapse; width:100%; text-align:left }}
.routes th, .routes td {{ border-bottom:1px solid var(--rule); padding:3px 6px; vertical-align:top }}
.routes.refusal {{ color:#8a2f22 }}
.sheet.refused {{ background:#f7e9e4; border:1px solid var(--rule) }}
.sheet.refused .refusal {{ font:14px/1.4 system-ui,sans-serif; color:#8a2f22; padding:16px }}
.chip {{ font:12px/1.3 system-ui,sans-serif; padding:3px 8px; background:#f3e3ae;
  border-bottom:2px solid var(--mark) }} .chip.clean {{ background:#e7eee4; border-color:#6d8b67 }}
.crops {{ font:12px/1.4 system-ui,sans-serif; color:#777; border:1px dashed var(--rule); padding:6px 8px }}
.verdict {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:12px;
  font:13px/1.4 system-ui,sans-serif }}
.verdict input {{ width:min(46ch,60vw); padding:7px }}
button {{ font:700 13px/1 system-ui,sans-serif; padding:9px 12px; cursor:pointer;
  border:1px solid var(--ink); background:#fff; color:var(--ink) }}
button[aria-pressed="true"] {{ background:var(--ink); color:#fff }}
.verdict .save {{ background:#2f4e6b; color:#fff; border-color:#2f4e6b }}
.status {{ min-width:14ch; font-weight:700 }}
pre {{ font:11px/1.4 ui-monospace,monospace; white-space:pre-wrap; background:#eeece6; padding:12px }}
@media print {{ .verdict,.readme label,.readme textarea,.crops {{ display:none }} }}
</style></head><body>
<header class="top">
  <section class="readme"><h1>Your morning reel</h1>
    <label for="first-reaction">Your first reaction, before anything else</label>
    <textarea id="first-reaction" placeholder="Write before you read the summary."></textarea>
    <p>{_esc(READ_ME)}</p>
  </section>
  <section class="summary">
    <div>Engine {_esc(provenance.get("engine_sha", ""))} · {_esc(len(days))} real days ·
      compose this run {float(provenance.get("compose_seconds", 0.0)):.1f}s ·
      last cold {float(provenance.get("cold_compose_seconds", 0.0)):.1f}s ·
      reused {_esc(provenance.get("days_reused", 0))} ·
      wall {float(provenance.get("wall_seconds", 0.0)):.1f}s</div>
    <div class="trend" aria-label="compose time per day, oldest to newest">{trend}</div>
  </section>
</header>
<main>{cards}</main>
<script>
const ledger = {saved};
const cards = [...document.querySelectorAll('.day')];
const box = document.getElementById('first-reaction');
box.value = localStorage.getItem('reel-first-reaction-' + ledger.reel_id) || '';
box.addEventListener('input', () => {{
  localStorage.setItem('reel-first-reaction-' + ledger.reel_id, box.value);
  fetch('/first-reaction', {{method:'POST', headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{reel_id:ledger.reel_id, text:box.value}})}});
}});
for (const card of cards) {{
  const form = card.querySelector('form');
  let verdict = null;
  for (const button of card.querySelectorAll('[data-verdict]')) {{
    button.addEventListener('click', () => {{
      verdict = button.dataset.verdict;
      for (const b of card.querySelectorAll('[data-verdict]'))
        b.setAttribute('aria-pressed', String(b === button));
      card.querySelector('.uncertainty').hidden = verdict !== 'unsure';
    }});
  }}
  card.addEventListener('keydown', (event) => {{
    if (['INPUT','TEXTAREA','SELECT'].includes(event.target.tagName)) return;
    if (event.key === 'p') card.querySelector('[data-verdict="print"]').click();
    if (event.key === 'n') card.querySelector('[data-verdict="not"]').click();
    if (event.key === 'u') card.querySelector('[data-verdict="unsure"]').click();
  }});
  form.addEventListener('submit', async (event) => {{
    event.preventDefault();
    const status = form.querySelector('.status');
    if (!verdict) {{ status.textContent = 'choose PRINT, NOT or UNSURE'; return; }}
    status.textContent = 'saving…';
    const body = {{day:card.dataset.day, verdict,
      note:form.elements.note.value,
      code:form.elements.code.value || null,
      uncertainty_code:verdict === 'unsure' ? form.elements.uncertainty.value : null,
      reel_id:ledger.reel_id, review_date:ledger.review_date}};
    const response = await fetch('/verdict', {{method:'POST',
      headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(body)}});
    const result = await response.json();
    status.textContent = result.ok ? `saved ${{result.record_id || ''}}` : `error: ${{result.error}}`;
  }});
}}
document.addEventListener('keydown', (event) => {{
  if (event.key !== 'ArrowDown' || ['INPUT','TEXTAREA','SELECT'].includes(event.target.tagName)) return;
  const at = cards.findIndex((card) => card.getBoundingClientRect().top > 10);
  const next = cards[Math.max(0, at)];
  next?.scrollIntoView({{behavior:'smooth'}});
}});
</script></body></html>"""


def write_index(out_dir: Path, document: str) -> Path:
    path = out_dir / "index.html"
    path.write_text(document)
    return path
