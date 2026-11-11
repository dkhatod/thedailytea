"""One sheet of the pages an edition printed, for a person to look at.

Composing is not proof. The page a reader meets is the drawn sheet, and a review
sheet puts every drawn page of an edition beside the facts the composer recorded:
the device, the rows used, the tempo role, the page's own reason, the voice the
edition printed in and the fill. The owner reads this file; the browser probe and
the judge read the plan.

    uv run python scripts/composition_workbench/review_sheet.py
    python3 -m http.server -d scripts/composition_workbench/.out 8832
    open http://127.0.0.1:8832/review/index.html

The pages are drawn at the sheet's own size (794 x 1137) and scaled into the grid,
so a card shows the page as printed rather than a thumbnail of a style.
"""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

from composition_workbench.cleaning import CleanPolicy, clean_scenario
from composition_workbench.experimental import judge, terms, voice
from composition_workbench.experimental.compare import write_fonts
from composition_workbench.experimental.proof import _one_page
from composition_workbench.model import load_scenario

ROOT = Path(__file__).resolve().parent
SCENARIOS = ROOT / "scenarios"
DEFAULT_OUT = ROOT / ".out/review"

SHEET_PX = (794, 1137)

_CSS = """
body{margin:0;background:#1b1c1a;color:#efe7d4;
 font:16px/1.5 'Source Serif 4',Georgia,serif}
h1{font-size:26px;margin:28px 32px 6px;letter-spacing:-.01em}
p.intro{margin:0 32px 24px;max-width:76ch;color:#b9b1a0}
p.intro code{color:#d8cfb8}
.grid{display:flex;flex-wrap:wrap;gap:24px;padding:0 32px 48px}
.card{background:#24251f;border:1px solid #3a3b33;padding:14px}
.card h3{margin:0 0 4px;font-size:17px}
.card p{margin:0 0 2px;font:11px/1.5 ui-sans-serif,system-ui,sans-serif;
 letter-spacing:.08em;text-transform:uppercase;color:#b9b1a0}
.card p.voice{color:#8f9b7a;margin-bottom:10px}
.frame{width:278px;height:398px;overflow:hidden;border:1px solid #3a3b33;background:#efe7d4}
.frame iframe{width:794px;height:1137px;border:0;transform:scale(.35);transform-origin:top left}
.link{margin:6px 0 0;font:11px/1.4 ui-sans-serif,system-ui,sans-serif;
 letter-spacing:.08em;text-transform:uppercase}
.link a{color:#c8c2b2}
"""


def build(
    out: Path,
    corpora: tuple[tuple[str, Path, str], ...],
    *,
    cleaning: CleanPolicy | None = None,
) -> Path:
    """Draw every page of every corpus's own edition, and index them.

    Each corpus carries a section name. A **stress** corpus is the one built to
    break the composer, and it is shown separately: a page that only holds together
    on friendly material is a claim about friendly material.
    """
    out.mkdir(parents=True, exist_ok=True)
    # Without the measured face the browser substitutes a serif with different
    # widths and every region looks slightly clipped. The sheet drew without fonts
    # for its whole life: the browser check in the walls never looked at the face.
    write_fonts(out)
    cards: list[str] = []
    written = 0
    for label, path, section in corpora:
        scenario, _audit = clean_scenario(load_scenario(path), cleaning)
        # Calibration is a tool, not a default yet: adopting a drawn row can
        # reserve a region tighter than the block that later lands in it, and
        # the browser caught four new clips when it did. The loop needs a guard
        # (adopt, redraw, refuse if it clips) before the sheet uses it.
        plan = voice.compose(scenario)
        verdict = judge.judge(scenario, plan)
        voice_name = plan.meta["voice"]["look"]
        codes = ", ".join(
            str(reason["code"]) for reason in plan.meta["voice"]["reasons"]
        )
        for page in plan.pages:
            frame = f"{label}-{page.number}.html"
            (out / frame).write_text(_one_page(scenario, plan, page))
            written += 1
            reason = (page.role_reason or {}).get("code", "")
            cards.append(
                f'<section class="card" data-section="{escape(section)}"><header>'
                f"<h3>{escape(label)} &middot; page {page.number}</h3>"
                f"<p><b>{escape(page.device)}</b> &middot; {escape(section)} &middot; "
                f"{page.used_rows} rows &middot; "
                f"{escape(terms.describe(str(reason))) if reason else 'no reason recorded'}</p>"
                f'<p class="voice">voice {escape(voice_name)} &middot; '
                f"fill {verdict.numbers['fill']:.0%} &middot; {escape(codes)}</p>"
                "</header>"
                f'<div class="frame"><iframe src="{escape(frame)}" '
                f'width="{SHEET_PX[0]}" height="{SHEET_PX[1]}"></iframe></div>'
                f'<p class="link"><a href="{escape(frame)}">open full size</a></p>'
                "</section>"
            )
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        "<title>Reviewed pages — the material's voice</title>"
        f"<style>{_CSS}</style></head><body>"
        "<h1>Reviewed pages &mdash; the material's voice</h1>"
        '<p class="intro">Every page was composed by <code>voice.compose</code> from '
        "the corpus named on its card and drawn by the experimental page renderer. "
        "The card gives the device, the rows used, the page's own reason and the voice "
        "the edition printed in. Fill is reported, not gated: a page may end short "
        "when its next block cannot fit it.</p>"
        '<p class="intro"><b>Stress.</b> The <code>breadth</code> pages at the end are '
        "a synthetic corpus built to break the composer. They are drawn by the same "
        "code and judged by the same judge; they are separated because a page that "
        "only holds together on friendly material is a claim about friendly "
        "material.</p>"
        f'<div class="grid">{"".join(cards)}</div></body></html>'
    )
    index = out / "index.html"
    index.write_text(html)
    return index


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument(
        "--keep-repeated-images",
        action="store_true",
        help="print a paper with repeated images instead of removing them",
    )
    args = parser.parse_args(argv)
    corpora = (
        ("harbour", SCENARIOS / "harbour-issue.json", "review"),
        ("mixed-kinds", SCENARIOS / "mixed-kinds.json", "review"),
        ("media", SCENARIOS / "media-issue.json", "review"),
        # The stress corpus is shown last and named: it is the material that breaks
        # the composer, and hiding it would make every number above look better.
        ("breadth", SCENARIOS / "breadth.json", "stress"),
    )
    index = build(
        Path(args.out),
        corpora,
        cleaning=CleanPolicy(drop_repeated_images=not args.keep_repeated_images),
    )
    print(f"review sheet: {index}")
    print(f"  serve it: python3 -m http.server -d {ROOT / '.out'} 8832")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
