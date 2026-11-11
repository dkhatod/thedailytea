"""The artist's proof sheet: the pages we have, the space we waste, the shapes we could use.

An artist does not read a fill percentage. They put the pages on a wall, stand
back, and see which ones breathe and which ones have a hole in them. This writes
that wall: one card per corpus and look with the real rendered page beside a
*diagram* of what it printed, so the white space is visible instead of implied by
a number.

Nothing here plans a page. The proof sheet reads finished plans: the pages come
from the same composer, the judge and the drawing as the showcase, and the
diagram is the plan's own geometry, not a drawing of an impression.

    uv run python scripts/composition_workbench/proof.py --out .out/proof

Serve the output over loopback HTTP; a `file://` page cannot load its iframes.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any

from ..model import Scenario, load_scenario
from . import curation as curation_mod
from . import designers, judge, look
from .compare import write_fonts
from .draw import shell
from .measure import Measure
from .plan import EditionPlan, PagePlan
from .select import compose

LOOKS_DIR = Path(__file__).resolve().parents[1] / "looks"
SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
ROOT = Path(__file__).resolve().parents[3]

ROLES = {
    "lead": "#8a3f2c",
    "story": "#4a5d4e",
    "continuation": "#8c8474",
    "brief": "#b9a97f",
    "panel": "#3f4d6a",
    "tile": "#3f4d6a",
    "photo-band": "#3f4d6a",
    "catch-up": "#8c8474",
    "fallback": "#c0392b",
}
"""One ink per role, so the diagram says which job a block is doing, not only that
a block is there."""


@dataclass(frozen=True, slots=True)
class Proof:
    """One finished edition, the page that shows it best and the page that shows it worst."""

    corpus: str
    look: str
    designer: str
    plan: EditionPlan
    numbers: dict[str, object]
    passed: bool
    failed: tuple[str, ...]
    best: PagePlan
    worst: PagePlan
    cap_best: int
    cap_worst: int
    top_best: int = 0
    top_worst: int = 0


def _graded(numbers: dict[str, object], key: str) -> str:
    """A number the wall can stand behind, or a dash where it cannot.

    A one-page edition has no page that has to be full, so fill and cells are not
    graded and the internal sentinel is 1.0. Printing that as "100%" tells the
    reader of the wall that a half-empty sheet is a full one.
    """
    if numbers.get("single_page"):
        return "&mdash;"
    return f"{float(numbers[key]):.0%}"  # type: ignore[arg-type]


def _cells(page: PagePlan) -> int:
    return sum(region.span * region.rows for region in page.regions)


def _top(scenario: Scenario, page: PagePlan) -> int:
    """Rows of printed furniture above the first region."""
    return Measure(scenario).top_rows(page.number)


def _cap(scenario: Scenario, page: PagePlan) -> int:
    return Measure(scenario).capacity_for(page.number)


def best_and_worst(scenario: Scenario, plan: EditionPlan) -> tuple[PagePlan, PagePlan]:
    """The fullest page and the emptiest, ignoring the last page (it may close short)."""
    inner = list(plan.pages[:-1]) or list(plan.pages)

    def ratio(page: PagePlan) -> float:
        cap = _cap(scenario, page)
        return _cells(page) / (12 * cap) if cap else 0.0

    ordered = sorted(inner, key=ratio)
    return ordered[-1], ordered[0]


def proofs(scenario: Scenario, corpus: str, looks: tuple[look.Look, ...]) -> list[Proof]:
    out: list[Proof] = []
    for artist in looks:
        stance = designers.of("daily")
        plan = compose(
            scenario, name=f"{corpus}:{artist.name}", chosen_look=artist, designer=stance
        )
        verdict = judge.judge(scenario, plan)
        best, worst = best_and_worst(scenario, plan)
        out.append(
            Proof(
                corpus=corpus,
                look=artist.name,
                designer=stance.name,
                plan=plan,
                numbers=verdict.numbers,
                passed=verdict.passed,
                failed=tuple(check.name for check in verdict.checks if check.state == "fail"),
                best=best,
                worst=worst,
                cap_best=_cap(scenario, best),
                cap_worst=_cap(scenario, worst),
                top_best=_top(scenario, best),
                top_worst=_top(scenario, worst),
            )
        )
    return out


def diagram(page: PagePlan, cap: int, *, width: int = 118, top: int = 0) -> str:
    """The page as a grid: every printed cell inked, every empty cell hatched.

    `top` is the furniture above the first region — masthead, department band, the
    folio. It prints, so it is inked in a quiet grey. Leaving it hatched made every
    page look emptier than it is, and page one look a quarter wasted.
    """
    column = width / 12
    height = cap * column
    blocks = []
    for region in page.regions:
        ink = ROLES.get(region.role, ROLES["story"])
        blocks.append(
            f'<rect x="{region.col * column:.1f}" y="{region.row * column:.1f}" '
            f'width="{region.span * column - 1:.1f}" height="{region.rows * column - 1:.1f}" '
            f'fill="{ink}" fill-opacity=".82" rx="1"><title>{escape(region.role)} '
            f"{region.span}&times;{region.rows} rows {region.row}-{region.bottom}</title></rect>"
        )
    printed = sum(region.span * region.rows for region in page.regions) + 12 * top
    share = printed / (12 * cap) if cap else 0.0
    return (
        f'<svg class="diagram" viewBox="0 0 {width:.0f} {height + 4:.0f}" '
        f'width="{width:.0f}" aria-label="page {page.number}, {share:.0%} of cells printed">'
        f'<defs><pattern id="hatch" width="6" height="6" patternTransform="rotate(45)" '
        f'patternUnits="userSpaceOnUse"><line x1="0" y1="0" x2="0" y2="6" '
        f'stroke="#c0392b" stroke-width="1" stroke-opacity=".35"/></pattern></defs>'
        f'<rect width="{width:.0f}" height="{height:.0f}" fill="url(#hatch)" '
        f'stroke="#e7e1d3" stroke-width="1"/>'
        f'<rect width="{width:.0f}" height="{top * column:.1f}" fill="#c9c0aa" '
        f'fill-opacity=".55"><title>masthead and department band</title></rect>'
        f"{''.join(blocks)}"
        f'<text x="0" y="{height + 12:.0f}" class="diagram-note">page {page.number} · '
        f"{share:.0%} of cells</text></svg>"
    )


ROLE_INK = {
    "arrival": "#211e19",
    "immersion": "#4a5d4e",
    "contrast": "#8a3f2c",
    "quiet": "#8c8474",
    "second-moment": "#3f4d6a",
    "close": "#675e50",
}
"""One ink per role, so a run of the same job is visible at a glance."""


def strip(proof: Proof, scenario: Scenario) -> str:
    """The whole edition, in page order: rhythm is a sequence, not a page."""
    cells = []
    for page in proof.plan.pages:
        cap = _cap(scenario, page)
        role = page.role or "unroled"
        ink = ROLE_INK.get(role, "#211e19")
        cells.append(
            f'<figure class="strip-page" title="page {page.number}: {escape(role)} — '
            f'{escape(page.device)}">{diagram(page, cap, width=54, top=_top(scenario, page))}'
            f'<figcaption style="color:{ink}">{escape(role)}</figcaption></figure>'
        )
    return (
        '<div class="strip"><p class="strip-label">The edition, in order</p>'
        f'<div class="strip-pages">{"".join(cells)}</div></div>'
    )


def card(
    proof: Proof,
    stem: str,
    root: str,
    scenario: Scenario,
    reading: str | None = None,
) -> str:
    numbers = proof.numbers
    state = "pass" if proof.passed else "fail"
    failed = ", ".join(proof.failed) or "nothing"
    roles_used = [role for index, role in enumerate(numbers.get("roles", [])) if role]
    sequence = numbers.get("sequence") or []
    notes = numbers.get("sequence_notes") or []
    return (
        f'<article class="card {state}">'
        f"<header><h3>{escape(proof.corpus)} / {escape(proof.look)}</h3>"
        f'<p class="lede">{numbers["pages"]} pages · {_graded(numbers, "fill")} rows · '
        f"{_graded(numbers, 'cells')} cells · worst gap {numbers['worst_gap']} · "
        f"{numbers['fallbacks']} fallbacks"
        + (f" · {numbers['look_gaps']} look gaps" if numbers.get("look_gaps") else "")
        + "</p>"
        f'<p class="fails">safety: {escape(failed) if failed else "clean"}</p>'
        f'<p class="intent">intent: {escape(", ".join(roles_used) or "no roles")}'
        + (f" · {escape(sequence[0])}" if sequence else "")
        + (f" · {escape(notes[0])}" if notes else "")
        + "</p>"
        + (
            f'<p class="walk"><a href="{escape(reading)}">read this edition page by page →</a></p>'
            if reading
            else ""
        )
        + "</header>"
        f'<div class="pair">'
        f'<figure><div class="frame"><iframe src="{root}/{stem}-best.html" loading="lazy" '
        f'title="page {proof.best.number}"></iframe></div>'
        f"<figcaption>fullest page {proof.best.number} · "
        f'<a href="{root}/{stem}-best.html" target="_blank">full size ↗</a></figcaption></figure>'
        f'<figure class="small">'
        f'<div class="frame"><a href="{root}/{stem}-worst.html" target="_blank">'
        f'<iframe src="{root}/{stem}-worst.html" loading="lazy" title="page {proof.worst.number}">'
        f"</iframe></a></div><figcaption>emptiest page {proof.worst.number} · "
        f'<a href="{root}/{stem}-worst.html" target="_blank">full size ↗</a></figcaption></figure>'
        f"</div>"
        f'<div class="diagrams">'
        f'<figure class="diag">{diagram(proof.best, proof.cap_best, top=proof.top_best)}'
        f"<figcaption>fullest page {proof.best.number}: what it printed</figcaption></figure>"
        f'<figure class="diag">{diagram(proof.worst, proof.cap_worst, top=proof.top_worst)}'
        f"<figcaption>emptiest page {proof.worst.number}: what it left</figcaption></figure>"
        f"</div>"
        + strip(proof, scenario)
        + '<div class="verdict" data-key="'
        + escape(proof.corpus)
        + "/"
        + escape(proof.look)
        + '">'
        '<button type="button" data-say="keep">keep</button>'
        '<button type="button" data-say="watch">watch</button>'
        '<button type="button" data-say="kill">kill</button>'
        '<input type="text" data-note maxlength="240" '
        'placeholder="why — in your words">'
        '<span class="said" data-said></span></div>'
        "</article>"
    )


_SCRIPT = r"""
const SEED = /*SEED*/null;
const STORAGE = "daily-tea-curation-v1";
let state = Object.assign({}, SEED && SEED.decisions ? SEED.decisions : {});
try {
  const saved = JSON.parse(localStorage.getItem(STORAGE) || "null");
  if (saved && saved.decisions) state = Object.assign(state, saved.decisions);
} catch (error) { /* a private window may refuse storage; the sheet still works */ }

const save = () => {
  try { localStorage.setItem(STORAGE, JSON.stringify({ decisions: state })); }
  catch (error) { /* nothing to do: the export button is the whole contract */ }
};

const paint = (card) => {
  const key = card.dataset.key;
  const said = card.querySelector("[data-said]");
  const note = card.querySelector("[data-note]");
  const decision = state[key];
  card.classList.toggle("kept", !!decision && decision.verdict === "keep");
  card.classList.toggle("killed", !!decision && decision.verdict === "kill");
  card.classList.toggle("watched", !!decision && decision.verdict === "watch");
  for (const button of card.querySelectorAll("[data-say]")) {
    const on = !!decision && decision.verdict === button.dataset.say;
    button.setAttribute("aria-pressed", String(on));
  }
  said.textContent = decision ? decision.verdict : "";
  if (decision && decision.note) said.textContent = decision.verdict + " — " + decision.note;
  note.value = decision && decision.note ? decision.note : "";
};

const tally = () => {
  const counts = { keep: 0, watch: 0, kill: 0 };
  for (const decision of Object.values(state)) {
    if (counts[decision.verdict] !== undefined) counts[decision.verdict] += 1;
  }
  const out = document.querySelector("[data-tally]");
  if (out) {
    out.textContent = counts.keep + " keep · " + counts.watch + " watch · " +
      counts.kill + " kill";
  }
};

const cards = [...document.querySelectorAll(".verdict")];
for (const card of cards) {
  for (const button of card.querySelectorAll("[data-say]")) {
    if (button.tagName !== "BUTTON") continue;
    button.addEventListener("click", () => {
      const key = card.dataset.key;
      const verdict = button.dataset.say;
      const note = card.querySelector("[data-note]").value.trim();
      if (state[key] && state[key].verdict === verdict && !note) delete state[key];
      else {
        const parts = key.split("/");
        state[key] = { verdict, note, corpus: parts[0], look: parts.slice(1).join("/") };
      }
      save(); paint(card.closest(".card")); tally();
    });
  }
  const note = card.querySelector("[data-note]");
  if (note.tagName !== "INPUT") continue;
  note.addEventListener("change", () => {
    const key = card.dataset.key;
    if (!state[key]) return;
    state[key].note = note.value.trim();
    save(); paint(card.closest(".card")); tally();
  });
}
for (const card of document.querySelectorAll(".card")) paint(card);
tally();

const exportButton = document.querySelector("[data-export]");
if (exportButton) exportButton.addEventListener("click", () => {
  const body = JSON.stringify({ schema: 1, decisions: state }, null, 1) + "\n";
  const blob = new Blob([body], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "curation.json";
  link.click();
  URL.revokeObjectURL(link.href);
});

const importInput = document.querySelector("[data-import]");
if (importInput) importInput.addEventListener("change", async () => {
  const file = importInput.files && importInput.files[0];
  if (!file) return;
  const parsed = JSON.parse(await file.text());
  if (parsed && parsed.decisions) state = Object.assign(state, parsed.decisions);
  save(); for (const card of document.querySelectorAll(".card")) paint(card); tally();
});
"""

STYLE = """
:root{--paper:#efe7d4;--ink:#211e19;--muted:#675e50;--rule:#cfc6b1;--accent:#8a3f2c}
*{box-sizing:border-box}
body{margin:0;padding:28px 32px 64px;background:#f6f2e8;color:var(--ink);
 font:15px/1.5 'Source Serif 4',Georgia,serif}
h1,h2,h3,.lede,.fails,.eyebrow,.diagram-note,th,td{font-family:ui-sans-serif,system-ui,sans-serif}
h1{font-size:26px;letter-spacing:-.01em;margin:0 0 4px}
h2{font-size:15px;text-transform:uppercase;letter-spacing:.14em;color:var(--muted);
 margin:34px 0 12px;border-top:2px solid var(--ink);padding-top:10px}
h3{font-size:15px;margin:0 0 2px}
.eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--accent);margin:0}
.intro{max-width:72ch;color:#3c352b}
table{border-collapse:collapse;font-size:13px;margin:14px 0 4px;width:100%;max-width:1100px}
th,td{text-align:left;padding:5px 12px 5px 0;border-bottom:1px solid var(--rule);white-space:nowrap}
th{font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted)}
.pass{color:#2f5d3a}.fail{color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(680px,1fr));gap:22px}
.card{background:#fffdf6;border:1px solid var(--rule);border-top:3px solid var(--ink);
 padding:14px 16px 18px}
.card.fail{border-top-color:var(--accent)}
.lede{margin:2px 0 0;font-size:12.5px;color:var(--muted)}
.fails{font-size:11px;text-transform:uppercase;letter-spacing:.08em;margin:4px 0 10px;
 color:var(--accent)}
.card.pass .fails{color:#2f5d3a}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;align-items:start}
figure{margin:0}
.frame{position:relative;overflow:hidden;border:1px solid var(--rule);background:var(--paper);
 width:302px;height:432px}
.frame iframe{position:absolute;top:0;left:0;width:794px;height:1137px;border:0;
 transform:scale(.38);transform-origin:top left}
figcaption{font-size:11px;color:var(--muted);letter-spacing:.06em;text-transform:uppercase;
 padding-top:5px}
.diagrams{display:flex;gap:18px;margin-top:12px;align-items:flex-start}
.diag{display:flex;flex-direction:column;align-items:center}
.diag figcaption{max-width:130px;text-align:center;line-height:1.3}
.diagram-note{font-size:9px;fill:#675e50;letter-spacing:.06em}
.specimen{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px;max-width:1100px}
.specimen figure{background:#fffdf6;border:1px solid var(--rule);padding:12px}

code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;
 background:#eae4d6;padding:1px 4px}
.strip{margin:12px 0 0;border-top:1px solid var(--rule);padding-top:10px}
.strip-label{font:700 10px/1 ui-sans-serif,system-ui,sans-serif;letter-spacing:.14em;
 text-transform:uppercase;color:var(--muted);margin:0 0 8px}
.strip-pages{display:flex;gap:4px;align-items:flex-end;overflow-x:auto;padding-bottom:4px}
.strip-page{margin:0;display:flex;flex-direction:column;align-items:center}
.strip-page figcaption{font:700 8px/1.2 ui-sans-serif,system-ui,sans-serif;letter-spacing:.06em;
 text-transform:uppercase;padding-top:3px;max-width:54px;text-align:center}
.intent{font:600 10px/1.4 ui-sans-serif,system-ui,sans-serif;letter-spacing:.06em;
 text-transform:uppercase;color:#4a4236;margin:0 0 8px}
.verdict{display:flex;gap:6px;align-items:center;margin-top:12px;flex-wrap:wrap}
.verdict button{font:600 10px/1 ui-sans-serif,system-ui,sans-serif;letter-spacing:.1em;
 text-transform:uppercase;padding:6px 10px;border:1px solid var(--rule);
 background:#f2ecdc;color:#4a4236;cursor:pointer}
.verdict button[aria-pressed="true"]{background:var(--ink);color:#f6f2e8;
 border-color:var(--ink)}
.verdict input{flex:1 1 160px;min-width:120px;font:13px 'Source Serif 4',Georgia,serif;
 padding:5px 8px;border:1px solid var(--rule);background:#fffdf6;color:var(--ink)}
.said{font-size:11px;letter-spacing:.04em;color:var(--muted)}
.card.kept{border-top-color:#2f5d3a}
.card.killed{border-top-color:#8a3f2c;opacity:.72}
.tally{display:flex;gap:12px;align-items:center;margin:14px 0 0;font-size:12px;
 font-family:ui-sans-serif,system-ui,sans-serif;color:var(--muted);flex-wrap:wrap}
.tally button,.tally .load{font:600 10px/1 ui-sans-serif,system-ui,sans-serif;
 letter-spacing:.1em;text-transform:uppercase;padding:7px 11px;
 border:1px solid var(--ink);background:var(--ink);color:#f6f2e8;cursor:pointer}
.tally .load{background:#f2ecdc;color:var(--ink)}
.tally .load input{display:none}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:11px;letter-spacing:.06em;
 text-transform:uppercase;color:var(--muted);margin:8px 0 0}
.swatch{display:inline-block;width:9px;height:9px;margin-right:5px;vertical-align:middle}
"""


def render(
    all_proofs: list[Proof],
    root: str,
    decisions: dict[str, dict[str, str]] | None = None,
    scenarios: dict[str, Scenario] | None = None,
    read_links: dict[str, str] | None = None,
) -> str:
    legend = "".join(
        f'<span><i class="swatch" style="background:{ink}"></i>{role}</span>'
        for role, ink in ROLES.items()
        if role not in {"tile", "catch-up", "photo-band"}
    )
    rows = "".join(
        "<tr>"
        f"<td>{escape(p.corpus)}</td><td>{escape(p.look)}</td>"
        f'<td class="{("pass" if p.passed else "fail")}">{p.numbers["pages"]}</td>'
        f"<td>{_graded(p.numbers, 'fill')}</td><td>{_graded(p.numbers, 'cells')}</td>"
        f"<td>{p.numbers['worst_gap']}</td><td>{p.numbers['fallbacks']}</td>"
        f"<td>{p.numbers.get('look_gaps', 0)}</td>"
        f'<td class="{("pass" if p.passed else "fail")}">{"pass" if p.passed else "fail"}</td>'
        "</tr>"
        for p in all_proofs
    )
    by_corpus = scenarios or {}
    cards = "".join(
        card(
            proof,
            f"{proof.corpus.replace(' ', '-')}-{proof.look}",
            root,
            by_corpus[proof.corpus],
            (read_links or {}).get(proof.corpus) if proof.look == "paper-7" else None,
        )
        for proof in all_proofs
    )
    intro = (
        '<p class="eyebrow">The Daily Tea / experimental composition</p>'
        "<h1>The proof sheet</h1>"
        '<p class="intro">Every card is one finished edition: a corpus, an artist&rsquo;s '
        "look, one designer&rsquo;s stance. Left, the page that prints the most; right, the "
        "page that prints the least, linked so you can open it full size. Under each pair, "
        "the page as a grid: inked cells are printed, hatched cells are paper we did not "
        "use. The hatching is the whole argument — nothing here is a judgement of taste, "
        "it is the plan&rsquo;s own geometry.</p>"
        f'<div class="legend">{legend}</div>'
    )
    table = (
        "<h2>Every cell, judged</h2>"
        "<table><thead><tr><th>corpus</th><th>look</th><th>pages</th><th>rows</th>"
        "<th>cells</th><th>worst gap</th><th>fallbacks</th><th>look gaps</th>"
        "<th>verdict</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        '<p class="intro">A pass needs fill at or above 92% of rows, cells at or above 72%, '
        "no page ending more than six rows short, no fallback and no flat hierarchy.</p>"
    )
    tally = (
        '<div class="tally"><span data-tally>no verdicts yet</span>'
        '<button type="button" data-export>download curation.json</button>'
        '<label class="load">load<input type="file" accept="application/json" data-import></label>'
        "</div>"
    )
    note = (
        '<p class="intro">Say <b>keep</b>, <b>watch</b> or <b>kill</b> on any card and write '
        "why in your own words. The sheet keeps your verdicts in this browser, and "
        "<b>download curation.json</b> hands them to the engine: a killed look is skipped for "
        "that corpus, and every note stays attached to the card it argues about.</p>"
    )
    body = (
        f'<header class="top">{intro}{tally}</header><main>{table}'
        "<h2>The pages</h2>"
        f"{note}"
        f'<section class="grid">{cards}</section>'
        "</main>"
    )
    seed = json.dumps({"decisions": decisions or {}}, sort_keys=True)
    return shell("The proof sheet", body, _SCRIPT.replace("/*SEED*/null", seed), style=STYLE)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="scripts/composition_workbench/.out/proof")
    parser.add_argument("--port", type=int, default=8809)
    parser.add_argument(
        "--probe",
        default=None,
        help="browser endpoint (e.g. http://127.0.0.1:9333) to measure drawn pages",
    )
    parser.add_argument(
        "--curation",
        default="harness-local/curation.json",
        help="the owner's verdicts, written by the sheet; read back here",
    )
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)

    corpora: list[tuple[str, Path]] = [
        ("harbour", SCENARIOS / "harbour-issue.json"),
        ("mixed kinds", SCENARIOS / "mixed-kinds.json"),
        ("breadth", SCENARIOS / "breadth.json"),
        ("one short item", SCENARIOS / "gauntlet" / "single-short.json"),
        ("one long read", SCENARIOS / "gauntlet" / "single-long.json"),
        ("one picture", SCENARIOS / "gauntlet" / "one-image.json"),
        ("one video", SCENARIOS / "gauntlet" / "one-video.json"),
        ("media", SCENARIOS / "media-issue.json"),
    ]
    real = ROOT / "harness-local" / "corpus" / "real-latest.json"
    if real.exists():
        corpora.append(("real edition", real))

    sheet = curation_mod.Curation.read(Path(args.curation))
    looks = look.load_all(LOOKS_DIR)
    all_proofs: list[Proof] = []
    scenarios: dict[str, Scenario] = {}
    page_dir = out / "pages"
    page_dir.mkdir(exist_ok=True, mode=0o700)
    # Every page is measured in Source Serif 4. Without the files beside it, the
    # frame falls back to a system serif, the text sets shorter than planned, and
    # the page shows a gap that the plan does not have. The sheet would then argue
    # from a picture that is not the edition.
    write_fonts(page_dir)
    for label, path in corpora:
        scenario = load_scenario(path)
        scenarios[label] = scenario
        refused = sheet.killed(label)
        kept = tuple(artist for artist in looks if artist.name not in refused)
        if not kept:
            print(f"{label:12} every look is killed; composing nothing")
            continue
        for proof in proofs(scenario, label, kept):
            stem = f"{label.replace(' ', '-')}-{proof.look}"
            for which, page in (
                ("best", proof.best),
                ("worst", proof.worst),
            ):
                fragment = _one_page(scenario, proof.plan, page)
                (page_dir / f"{stem}-{which}.html").write_text(fragment)
                (page_dir / f"{stem}-{which}.html").chmod(0o600)
            all_proofs.append(proof)
            print(
                f"{label:12} {proof.look:12} {proof.numbers['pages']:2}pp "
                f"rows {proof.numbers['fill']:.0%} cells {proof.numbers['cells']:.0%} "
                f"gap {proof.numbers['worst_gap']:2} "
                f"{'PASS' if proof.passed else 'FAIL ' + ','.join(proof.failed)}"
            )

    # The reading wall, for the default look, from plans already composed: the
    # sheet answers "is this page sound?", and the walk answers "does the edition
    # read?". One command, both surfaces.
    from . import reading, steering

    read_links: dict[str, str] = {}
    for proof in all_proofs:
        if proof.look != "paper-7":
            continue
        scenario = scenarios[proof.corpus]
        slug = proof.corpus.replace(" ", "-")
        reading.render(
            scenario,
            proof.plan,
            label=proof.corpus,
            look_name=proof.look,
            out=out / "reading" / slug,
            fonts=False,
        )
        read_links[proof.corpus] = f"reading/{slug}/index.html"

    profiles = {
        name: look.DEFAULT.with_weights(**changes) for name, changes in steering.PROFILES.items()
    }
    ledgers = [
        steering.ledger(
            scenarios[corpus],
            look.DEFAULT,
            corpus=corpus,
            profiles=profiles,
        )
        for corpus in ("mixed kinds", "media", "breadth")
        if corpus in scenarios
    ]
    if ledgers:
        steering.render(ledgers, out)
        print(f"\nsteering ledger: http://127.0.0.1:{args.port}/steering.html")
        for book in ledgers:
            print(
                f"  {book.corpus:12} "
                f"{'diverges' if book.diverges else 'converges'} "
                f"({len(book.candidates)} opening candidates)"
            )

    # The packet an agent reads: revision, per-page facts, check states, and what
    # the browser measured. Written for every cell, because an agent that reviews
    # one cell still needs to know which build it came from.
    from . import packet as packet_mod
    from . import probe as probe_mod

    probe_data: dict[str, Any] = {"state": "not run", "note": "no browser endpoint"}
    if args.probe:
        wanted = {
            f"{proof.corpus}/{proof.look}": f"pages/{stem}-best.html"
            for proof in all_proofs
            if proof.look == "paper-7"
            for stem in [f"{proof.corpus.replace(' ', '-')}-{proof.look}"]
        }
        probe_data = probe_mod.measure(
            wanted,
            endpoint=args.probe,
            base_url=f"http://127.0.0.1:{args.port}",
        )
        print(f"\nprobe: {probe_data['state']} — {probe_data['note']}")
    packets = []
    for proof in all_proofs:
        data = packet_mod.packet(
            scenarios[proof.corpus],
            proof.plan,
            look=look.load(LOOKS_DIR / f"{proof.look}.toml"),
            corpus=f"{proof.corpus} / {proof.look}",
            probe=probe_data if probe_data["state"] == "measured" else None,
        )
        packets.append(data)
        packet_mod.write(data, out / "packets")
    print(f"packets: {out / 'packets'} ({len(packets)} cells)")

    index = out / "index.html"
    index.write_text(
        render(
            all_proofs,
            "pages",
            {key: value.as_json() for key, value in sheet.decisions.items()},
            scenarios,
            read_links,
        )
    )
    index.chmod(0o600)
    counts = curation_mod.summarise(sheet)
    if sheet.decisions:
        print(f"\ncuration: {counts['keep']} keep, {counts['watch']} watch, {counts['kill']} kill")
        for corpus in sorted({proof.corpus for proof in all_proofs}):
            refused = sheet.killed(corpus)
            if refused:
                print(f"  {corpus}: skipping {', '.join(sorted(refused))} (killed)")
    print(f"\nproof sheet: http://127.0.0.1:{args.port}/index.html")
    print(f"serve with: cd {out} && python3 -m http.server {args.port} --bind 127.0.0.1")
    return 0


def _one_page(scenario: Scenario, plan: EditionPlan, page: PagePlan) -> str:
    """One page of an edition as a document of its own, for the card's frame."""
    from .draw import _jumps, draw_page

    m = Measure(scenario)
    body = draw_page(scenario, m, plan, page, jumps=_jumps(plan))
    return shell(
        f"page {page.number}",
        f'<main class="single">{body}</main>',
        "",
        style=".single{padding:18px}",
    )


if __name__ == "__main__":  # pragma: no cover - CLI glue
    raise SystemExit(main())
