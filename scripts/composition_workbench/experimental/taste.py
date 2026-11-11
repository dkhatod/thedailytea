"""The taste wall: three directions on the same material, judged by the eye.

The proof sheet is the geometry bench — it finds wasted paper. This is the wall
beside it, built for a different question: *which of these is the paper?* So it
does not show the fullest and emptiest pages. It shows, for every direction and
every corpus, the three pages that decide taste:

- **the opening**, where the voice arrives;
- **a dense continuation**, where the voice has to hold under pressure;
- **the awkward page**, chosen mechanically as the page with the least material —
  the page no direction can dress up, so a direction that only works with a hero
  picture is exposed here.

Safety is reported separately from taste. A direction is not ranked: the sheet
prints the checks, the roles, the plan and the page, and leaves the verdict to the
person looking at it. When two directions produce the same plan the sheet says so,
because a direction that changed only the palette has not been tested.

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.experimental.taste
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from html import escape
from pathlib import Path

from ..model import Scenario, load_scenario
from . import designers, judge, look
from .compare import write_fonts
from .draw import shell
from .plan import EditionPlan, PagePlan
from .proof import ROLE_INK, _one_page
from .select import compose

LOOKS_DIR = Path(__file__).resolve().parents[1] / "looks"
SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
ROOT = Path(__file__).resolve().parents[3]

DIRECTIONS = ("assured", "conversation", "expressive")
"""The three voices. Each is a look: palette, weights, events. Same catalogue."""

CORPORA = (("breadth", SCENARIOS / "breadth.json"), ("real edition", None))
"""The corpus with teeth, and the real edition as the held-out test."""


@dataclass(frozen=True, slots=True)
class Wall:
    """One direction on one corpus, with the pages that decide taste."""

    corpus: str
    direction: str
    plan: EditionPlan
    opening: PagePlan
    dense: PagePlan
    awkward: PagePlan
    numbers: dict[str, object]
    passed: bool
    failed: tuple[str, ...]


def _blocks(page: PagePlan) -> int:
    return sum(region.part.end - region.part.start + 1 for region in page.regions)


def pick(plan: EditionPlan) -> tuple[PagePlan, PagePlan, PagePlan]:
    """The opening, the densest inner page, and the page with the least material."""
    pages = list(plan.pages)
    opening = pages[0]
    inner = pages[1:-1] or pages
    dense = max(
        inner,
        key=lambda page: sum(region.span * region.rows for region in page.regions),
    )
    awkward = min(inner, key=_blocks)
    return opening, dense, awkward


def signature(wall: Wall) -> tuple[str, ...]:
    """The plan a direction produced, as a fingerprint. Two walls with one
    signature are the same plan in two palettes, and the sheet must say so."""
    return tuple(page.device for page in wall.plan.pages)


def walls(scenario: Scenario, corpus: str) -> list[Wall]:
    out: list[Wall] = []
    for name in DIRECTIONS:
        artist = look.load(LOOKS_DIR / f"{name}.toml")
        plan = compose(
            scenario,
            name=f"{corpus}:{name}",
            chosen_look=artist,
            designer=designers.of("daily"),
        )
        verdict = judge.judge(scenario, plan)
        opening, dense, awkward = pick(plan)
        out.append(
            Wall(
                corpus=corpus,
                direction=name,
                plan=plan,
                opening=opening,
                dense=dense,
                awkward=awkward,
                numbers=verdict.numbers,
                passed=verdict.passed,
                failed=tuple(check.name for check in verdict.checks if check.state == "fail"),
            )
        )
    return out


def _frame(wall: Wall, page: PagePlan, stem: str, root: str, caption: str) -> str:
    role = page.role or "unroled"
    return (
        f'<figure class="cell"><div class="frame">'
        f'<iframe src="{root}/{stem}.html" loading="lazy" title="{escape(caption)}"></iframe>'
        f"</div>"
        f"<figcaption><b>{escape(caption)}</b> · page {page.number} · "
        f'<span style="color:{ROLE_INK.get(role, "#211e19")}">{escape(role)}</span>'
        f"</figcaption></figure>"
    )


STYLE = """
:root{--paper:#efe7d4;--ink:#211e19;--muted:#675e50;--rule:#cfc6b1;--accent:#8a3f2c}
*{box-sizing:border-box}
body{margin:0;padding:26px 30px 60px;background:#f6f2e8;color:var(--ink);
 font:15px/1.5 'Source Serif 4',Georgia,serif}
h1,h2,h3,p.eyebrow,figcaption,th,td,.numbers,.roles,.roles span{
 font-family:ui-sans-serif,system-ui,sans-serif}
h1{font-size:26px;letter-spacing:-.01em;margin:0 0 4px}
p.eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--accent);margin:0}
.intro{max-width:74ch;color:#3c352b}
h2{font-size:14px;text-transform:uppercase;letter-spacing:.14em;color:var(--muted);
 margin:34px 0 10px;border-top:2px solid var(--ink);padding-top:10px}
.direction{border-top:1px solid var(--rule);padding:16px 0 26px}
.direction h3{font-size:18px;margin:0 0 2px}
.direction p.why{margin:0 0 8px;color:#4a4236;font-size:13.5px;max-width:80ch}
.numbers{font-size:12px;color:var(--muted);margin:0 0 4px}
.numbers b{color:var(--ink)}
.pass{color:#2f5d3a}.fail{color:var(--accent)}
.roles{display:flex;gap:5px;flex-wrap:wrap;margin:6px 0 12px;font-size:9.5px;
 letter-spacing:.08em;text-transform:uppercase}
.roles span{padding:3px 6px;border:1px solid var(--rule);background:#fffdf6}
.triptych{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;max-width:1180px}
.cell{margin:0}
.frame{position:relative;overflow:hidden;border:1px solid var(--rule);background:var(--paper);
 width:302px;height:432px}
.frame iframe{position:absolute;top:0;left:0;width:794px;height:1137px;border:0;
 transform:scale(.38);transform-origin:top left}
figcaption{font-size:11px;color:var(--muted);letter-spacing:.05em;text-transform:uppercase;
 padding-top:6px}
.ask{margin:26px 0 0;padding:14px 16px;background:#fffdf6;
 border:1px solid var(--rule);max-width:80ch}
.ask p{margin:4px 0;font-size:14px}
"""

ASK = """
<div class="ask"><p><b>Four questions for the eye.</b></p>
<p>Where does your eye go first — and does that feel earned?</p>
<p>Which page would you remember tomorrow?</p>
<p>Where does the edition become repetitive, and is the repetition a rhythm or a rut?</p>
<p>Which direction would you read a whole issue of, and which would you only admire?</p></div>
"""


def render(entries: list[Wall], root: str) -> str:
    blocks = []
    for corpus in dict.fromkeys(entry.corpus for entry in entries):
        blocks.append(f"<h2>{escape(corpus)}</h2>")
        for wall in [entry for entry in entries if entry.corpus == corpus]:
            numbers = wall.numbers
            roles = [role for role in numbers.get("roles", []) if role]
            twins = [
                other.direction
                for other in entries
                if other.corpus == corpus
                and other.direction != wall.direction
                and signature(other) == signature(wall)
            ]
            line = f'<p class="numbers">plan: {escape(" → ".join(signature(wall)))}</p>'
            twin_note = (
                f'<p class="numbers fail">same plan as {escape(", ".join(twins))}: '
                "this direction changed the palette, not the composition</p>"
                if twins
                else ""
            )
            notes = numbers.get("sequence_notes") or []
            failed = ", ".join(wall.failed) or "nothing"
            stem = f"{wall.corpus.replace(' ', '-')}-{wall.direction}"
            blocks.append(
                f'<section class="direction"><h3>{escape(wall.direction)}</h3>'
                f'<p class="numbers"><b>{numbers["pages"]} pages</b> · '
                f"{numbers['fill']:.0%} rows · {numbers['cells']:.0%} cells · "
                f"worst gap {numbers['worst_gap']} · {numbers['fallbacks']} fallbacks · "
                f'<span class="{("pass" if wall.passed else "fail")}">safety: '
                f"{escape(failed) if wall.failed else 'clean'}</span></p>"
                '<div class="roles">'
                + "".join(f"<span>{escape(role)}</span>" for role in roles)
                + "</div>"
                + (f'<p class="numbers">sequence: {escape("; ".join(notes))}</p>' if notes else "")
                + line
                + twin_note
                + '<div class="triptych">'
                + _frame(wall, wall.opening, f"{stem}-opening", root, "the opening")
                + _frame(wall, wall.dense, f"{stem}-dense", root, "a dense continuation")
                + _frame(wall, wall.awkward, f"{stem}-awkward", root, "the awkward page")
                + "</div></section>"
            )
    intro = (
        '<p class="eyebrow">The Daily Tea / experimental composition</p>'
        "<h1>Three directions, one material</h1>"
        '<p class="intro">Each direction is a look: a palette, a set of weights and the '
        "typographic events it allows. The catalogue is the same for all three, so the "
        "difference you see is a difference of voice and not of vocabulary. Every row is "
        "the same corpus, and the third page in each row is chosen mechanically — the "
        "page with the least material — so no direction is flattered by its material.</p>"
        '<p class="intro">Safety is printed above each triptych and is separate from taste. '
        "Nothing here is ranked.</p>"
    )
    return shell(
        "Three directions",
        f'<header class="top">{intro}</header><main>{"".join(blocks)}{ASK}</main>',
        "",
        style=STYLE,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="scripts/composition_workbench/.out/taste")
    parser.add_argument("--port", type=int, default=8810)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    page_dir = out / "pages"
    page_dir.mkdir(exist_ok=True, mode=0o700)
    write_fonts(page_dir)

    entries: list[Wall] = []
    for corpus, path in CORPORA:
        source = path or ROOT / "harness-local" / "corpus" / "real-latest.json"
        if not source.exists():
            print(f"{corpus}: no corpus at {source}, skipped")
            continue
        scenario = load_scenario(source)
        for wall in walls(scenario, corpus):
            stem = f"{corpus.replace(' ', '-')}-{wall.direction}"
            for name, page in (
                ("opening", wall.opening),
                ("dense", wall.dense),
                ("awkward", wall.awkward),
            ):
                (page_dir / f"{stem}-{name}.html").write_text(_one_page(scenario, wall.plan, page))
            entries.append(wall)
            print(
                f"{corpus:12} {wall.direction:12} {wall.numbers['pages']:2}pp "
                f"rows {wall.numbers['fill']:.0%} cells {wall.numbers['cells']:.0%} "
                f"gap {wall.numbers['worst_gap']:2} "
                f"{'PASS' if wall.passed else 'FAIL ' + ','.join(wall.failed)}"
            )

    index = out / "index.html"
    index.write_text(render(entries, "pages"))
    index.chmod(0o600)
    print(f"\ntaste wall: http://127.0.0.1:{args.port}/index.html")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI glue
    raise SystemExit(main())
