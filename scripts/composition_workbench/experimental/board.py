"""The board: several papers side by side, with the critic's claims pointing at pages.

The studio composes every artist with every designer. The judge says whether each
edition is sound. Neither of those asks the owner the only question that decides
anything: *which of these is the paper, and what is wrong with the one I like?*

The board asks it. It puts the candidates on one page, opens each at the page the
critic blames, prints the fault in a sentence next to the drawing of that page, and
leaves a verdict slot under every candidate. The owner reads, disagrees or agrees,
and the verdict leaves the board as data — `{verdict, note}` per candidate — which
is the shape `curation.py` already stores.

The board is not a decision. It is a question with the evidence attached, in the
order a person actually asks it:

1. Which page is wrong? (the critic names it, and the board opens it)
2. Do I see what the critic sees? (the page is drawn, not described)
3. What do I want instead? (the note is free text, because taste is)

Nothing here composes. A board is built from plans that already exist.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from ..model import Scenario, load_scenario
from . import critique as crit
from . import designers, look, reading, studio
from .measure import Measure
from .plan import EditionPlan


@dataclass(frozen=True, slots=True)
class Card:
    """One candidate on the board: the plan, its critique, and where to open it."""

    name: str
    label: str
    look: str
    plan: EditionPlan
    verdict: crit.Critique
    page_dir: Path
    """Where the walkable edition was written, relative to the board."""

    @property
    def worst(self) -> crit.Verdict | None:
        return self.verdict.worst()

    @property
    def accused(self) -> int:
        """The page to open first: the one the critic blames hardest."""
        worst = self.worst
        return worst.pages[0] if worst else 1

    def as_json(self, corpus: str) -> dict[str, object]:
        return {
            "verdict": "",
            "note": "",
            "corpus": corpus,
            "look": self.look,
            "candidate": self.name,
            "score": self.verdict.score,
            "faults": [fault.as_json() for fault in self.verdict.faults],
            "strengths": [strength.as_json() for strength in self.verdict.strengths],
        }


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def assemble(
    scenario: Scenario,
    out: Path,
    *,
    artists: tuple[look.Look, ...],
    stances: tuple[designers.Designer, ...],
) -> tuple[Card, ...]:
    """Compose the cells, critique them, and write one walkable edition per card."""
    cells = studio.studio(scenario, artists=artists, stances=stances)
    measure = Measure(scenario)
    cards: list[Card] = []
    for cell in cells:
        if cell.plan is None:
            continue
        verdict = crit.critique(measure, cell.plan, name=cell.name)
        directory = Path("editions") / slug(cell.name)
        reading.render(
            scenario,
            cell.plan,
            label=cell.plan.label,
            look_name=cell.artist.name,
            out=out / directory,
            fonts=len(cards) == 0,
        )
        cards.append(
            Card(
                name=cell.name,
                label=cell.plan.label,
                look=cell.artist.name,
                plan=cell.plan,
                verdict=verdict,
                page_dir=directory,
            )
        )
    return tuple(cards)


CSS = """
:root{--paper:#fbf8f1;--ink:#191512;--quiet:#6b6154;--rule:#d9d1bf;--wash:#f1ebdc}
*{box-sizing:border-box}
body{margin:0;background:#e8e2d4;color:var(--ink);
 font:15px/1.55 "Source Serif 4",Georgia,serif}
header{padding:1rem 1.4rem;border-bottom:1px solid var(--rule);background:var(--paper)}
header h1{margin:0 0 .2rem;font-size:1.05rem;letter-spacing:.13em;text-transform:uppercase}
header p{margin:.15rem 0;color:var(--quiet);font-size:.85rem;max-width:78ch}
main{max-width:1500px;margin:0 auto;padding:1.4rem;display:grid;gap:1.6rem}
.card{background:var(--paper);border:1px solid var(--rule)}
.card>h2{margin:0;padding:.7rem .9rem;font-size:.95rem;border-bottom:1px solid var(--rule);
 display:flex;gap:1rem;align-items:baseline}
.card>h2 .rank{margin-left:auto;font-variant-numeric:tabular-nums;color:var(--quiet)}
.grid{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:1rem;padding:.9rem}
@media (max-width:980px){.grid{grid-template-columns:1fr}}
iframe{width:100%;height:min(78vh,1100px);border:1px solid var(--rule);background:#fff}
.claim{border:1px solid var(--rule);background:var(--wash);padding:.7rem .8rem;font-size:.86rem}
.claim h3{margin:0 0 .35rem;font-size:.7rem;letter-spacing:.11em;
 text-transform:uppercase;color:var(--quiet)}
.claim p{margin:.25rem 0}
.claim .codes{font:11px/1.5 ui-monospace,monospace;color:var(--quiet)}
.lede{font-size:.85rem;line-height:1.6}
dl.terms{margin:.6rem 0 0;font-size:.84rem}
dl.terms dt{font:11px/1.4 ui-monospace,monospace;color:var(--quiet);margin-top:.45rem}
dl.terms dd{margin:.1rem 0 0}
textarea{width:100%;min-height:4.2rem;font:13px/1.45 ui-monospace,monospace;
 border:1px solid var(--rule);background:#fff;padding:.45rem}
.tools{display:flex;gap:.6rem;align-items:center;margin:.5rem 0 0;
 font-size:.8rem;color:var(--quiet)}
button{font:inherit;font-size:.8rem;padding:.25rem .6rem;border:1px solid var(--ink);
 background:var(--paper);cursor:pointer}
a{color:var(--ink)}
"""

SCRIPT = """
function collect(){
  const out={candidates:{}};
  document.querySelectorAll('.card').forEach(card=>{
    const name=card.dataset.name;
    out.candidates[card.dataset.look+"|"+name]={
      verdict:card.querySelector('select').value,
      note:card.querySelector('textarea').value,
      look:card.dataset.look,
      candidate:name
    };
  });
  return out;
}
function save(){
  const blob=new Blob([JSON.stringify(collect(),null,2)],{type:'application/json'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download=document.body.dataset.file;
  a.click();
}
function copy(){
  navigator.clipboard.writeText(JSON.stringify(collect(),null,2));
  document.getElementById('said').textContent='copied — paste it into the reply';
}
"""


def _claim_html(card: Card) -> str:
    worst = card.worst
    pages = ", ".join(str(number) for number in worst.pages) if worst else "none"
    open_at = f'{escape(str(card.page_dir))}/read-{card.accused}.html'
    lines = [
        '<div class="claim"><h3>the critic says</h3>',
        f'<p>{escape(worst.sentence)}</p>' if worst else "<p>no fault found</p>",
        f'<p class="codes">{escape(worst.code) if worst else ""} · page {escape(pages)}</p>',
        f'<p><a href="{open_at}">open page {card.accused} on its own</a></p>',
        '<dl class="terms">',
    ]
    for term in card.verdict.verdicts:
        sign = "+" if term.is_strength else "-"
        where = ", ".join(str(number) for number in term.pages)
        lines.append(
            f"<dt>{sign}{abs(term.weight)} {escape(term.code)} · {escape(where)}</dt>"
            f"<dd>{escape(term.sentence)}</dd>"
        )
    lines.append("</dl></div>")
    return "".join(lines)


def _card_html(card: Card) -> str:
    frame = f'{escape(str(card.page_dir))}/read-{card.accused}.html'
    return f"""
<article class="card" data-name="{escape(card.name)}" data-look="{escape(card.look)}">
  <h2><b>{escape(card.label)}</b>
    <span class="codes">{escape(card.name)} · {len(card.plan.pages)} pages</span>
    <span class="rank">{card.verdict.score:+d}</span></h2>
  <div class="grid">
    <iframe src="{frame}" title="page {card.accused} of {escape(card.name)}"></iframe>
    <div>
      {_claim_html(card)}
      <p class="tools">your verdict
        <select><option value="watch">watch</option><option value="keep">keep</option>
        <option value="kill">kill</option></select></p>
      <textarea placeholder="what you would change, in your own words"></textarea>
    </div>
  </div>
</article>"""


def render(cards: tuple[Card, ...], out: Path, *, title: str, corpus: str) -> Path:
    """Write the board and its verdict file. The board asks; the verdict answers."""
    ranked = crit.rank(tuple(card.verdict for card in cards))
    order = {verdict.name: index for index, verdict in enumerate(ranked, start=1)}
    rows = "".join(
        _card_html(card) for card in sorted(cards, key=lambda c: order[c.name])
    )
    listing = "".join(
        f"<li>{index}. {escape(card.label)} <b>{card.verdict.score:+d}</b> — "
        f"{escape(card.worst.sentence if card.worst else 'no fault found')}</li>"
        for index, card in enumerate(sorted(cards, key=lambda c: order[c.name]), start=1)
    )
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    verdict_file = f"verdicts-{stamp}.json"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<title>{escape(title)} · board</title><style>{CSS}</style></head>
<body data-file="{escape(verdict_file)}">
<header>
  <h1>{escape(title)}</h1>
  <p>{len(cards)} papers composed from the same material ({escape(corpus)}). Each one is
  opened at the page the critic blames hardest. The claim is written, not implied:
  you can disagree with a sentence, which is the point of writing it as one.</p>
  <p>The room counts only agree with the critic when both are right. Read the page
  first, then the claim, then say what you want instead.</p>
  <ol style="font-size:.85rem;line-height:1.6">{listing}</ol>
  <p class="tools"><button onclick="save()">save {escape(verdict_file)}</button>
  <button onclick="copy()">copy verdicts</button>
  <span id="said"></span></p>
</header>
<main>{rows}</main>
<script>{SCRIPT}</script>
</body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    board = out / "board.html"
    board.write_text(page)
    (out / verdict_file).write_text(
        json.dumps({"candidates": {c.name: c.as_json(corpus) for c in cards}}, indent=2)
    )
    return board


def read_verdicts(path: Path) -> dict[str, dict[str, str]]:
    """The verdict the owner returned, as `{candidate: {verdict, note}}`."""
    raw = json.loads(path.read_text())
    candidates = raw.get("candidates") or {}
    out: dict[str, dict[str, str]] = {}
    for key, value in candidates.items():
        verdict = str(value.get("verdict", "")).strip()
        if not verdict:
            continue
        out[str(value.get("candidate") or key)] = {
            "verdict": verdict,
            "note": str(value.get("note", "")),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--out", required=True, help="directory for the board")
    parser.add_argument("--looks", default="", help="comma-separated look names")
    parser.add_argument("--stances", default="", help="comma-separated designer names")
    parser.add_argument("--title", default="")
    args = parser.parse_args(argv)

    scenario = load_scenario(Path(args.scenario))
    all_looks = look.load_all(studio.LOOKS_DIR)
    wanted = [name for name in args.looks.split(",") if name]
    artists = tuple(item for item in all_looks if not wanted or item.name in wanted)
    stances = tuple(
        designers.of(name) for name in args.stances.split(",") if name
    ) or designers.DESIGNERS
    out = Path(args.out)
    cards = assemble(scenario, out, artists=artists, stances=stances)
    if not cards:
        print("no candidate composed: every cell refused this material")
        return 1
    board = render(
        cards,
        out,
        title=args.title or scenario.title or "the board",
        corpus=Path(args.scenario).stem,
    )
    print(f"wrote {board} ({len(cards)} candidates)")
    for card in sorted(cards, key=lambda c: -c.verdict.score):
        worst = card.worst
        print(
            f"  {card.verdict.score:+4d}  {card.name:<34} "
            f"{(worst.code if worst else '-'):<12} {worst.pages if worst else ''}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())
