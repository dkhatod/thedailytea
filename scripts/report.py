"""One page a stranger can read: the seven facts a harness must prove, each from its artefact.

This module is the page. It decides what a stranger sees in five minutes — the row list, the two
renderings (HTML and the same content as markdown), the drift check over its own committed output,
and the exit code — and nothing else. **What is true** lives in `scripts/report_facts.py`, one
reader per fact, each returning a value with the command or path that produced it.

Three rules the page obeys, and the reason it is not a template with numbers in it:

1. **A fact whose source is missing or whose tool refused prints `NOT MEASURED` with the reason,
   and the page exits 2.** Never a zero, never a blank. A page that reads `0 introduced` because
   `static_delta` could not resolve `origin/main` is worse than no page at all.
2. **One owner per fact.** A cell names the command or path that produced it and the row names
   where that tool's rules live; the page never restates them, because a restatement is a second
   owner and it disagrees within a month.
3. **A fact with no owner is a finding, not a placeholder.** S4's status is prose in `STUDIES.md`
   and no command produces it, so its cell says so and points at the gap.

Fast facts (sizes, static delta, the gate census, mttc — about 3 s together) are measured live on
every run and labelled `live`; slow ones come from `harness/report/sources/` with their command and
sha. `--check` re-renders and fails when the committed page differs, comparing everything except
the live cells: a page about reproducibility must not itself drift.

    make report                 # write harness/report/report.{html,md}, print the markdown
    make report ARGS=--md       # print the markdown, write nothing
    make report ARGS=--capture  # re-take the slow artefacts, then write the page
    make report ARGS=--check    # regenerate and fail if the committed page differs

Exit: 0 every cell measured · 1 `--check` found drift · 2 at least one fact NOT MEASURED (the
reason is on the page). Nothing here is a gate.
"""

from __future__ import annotations

import argparse
import html as html_escape
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import report_facts  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from report_facts import (  # noqa: E402  # pyrefly: ignore[missing-import]
    REPORT_DIR,
    Cell,
    Row,
    Runner,
)

Ran = report_facts.Ran

MD_NAME = "report.md"
HTML_NAME = "report.html"

#: What `make report` prints, so a reader never has to reach this docstring.
LEGEND = "0 every fact measured; 1 --check found drift; 2 a fact this page could not measure"

TITLE = "The harness, on one page"
INTRO = (
    "One row per fact. Every value below was read from a file a tool owns, or from that tool's own "
    "output in this run — none is typed into this page. A row that could not be measured says so "
    "and names why. Reproduce any row with the command in its source column."
)


@dataclass(frozen=True)
class Page:
    rows: tuple[Row, ...]

    @property
    def cells(self) -> tuple[Cell, ...]:
        return tuple(cell for row in self.rows for cell in row.cells)

    @property
    def missing(self) -> tuple[Cell, ...]:
        """The facts this page could not measure: the reason it exits 2."""
        return tuple(cell for cell in self.cells if not cell.measured)

    @property
    def live_labels(self) -> tuple[str, ...]:
        """Rows `--check` must not compare: their value moves with the tree, not an artefact."""
        return tuple(row.label for row in self.rows if any(cell.live for cell in row.cells))

    def render_md(self) -> str:
        """The page as markdown: the same row list, so `--md` cannot be a summary of it."""
        lines = [
            f"# {TITLE}",
            "",
            INTRO,
            "",
            "| fact | measured | source | rules live in |",
            "|---|---|---|---|",
        ]
        for row in self.rows:
            for cell in row.cells:
                value = cell.text if cell.measured else f"**NOT MEASURED** — {cell.why}"
                lines.append(f"| {row.label} | {value} | `{cell.source}` | `{row.owner}` |")
        lines += ["", self._footer()]
        return "\n".join(lines) + "\n"

    def render_html(self) -> str:
        """The same page, at real size: one `<tr>` per line so `--check` can compare row by row."""
        body: list[str] = []
        for row in self.rows:
            for cell in row.cells:
                css = "cell" if cell.measured else "cell miss"
                value = html_escape.escape(cell.text if cell.measured else "NOT MEASURED")
                why = f'<span class="why">{html_escape.escape(cell.why)}</span>' if cell.why else ""
                body.append(
                    f'<tr class="{css}" data-row="{html_escape.escape(row.label)}">'
                    f'<th scope="row">{html_escape.escape(row.label)}</th>'
                    f'<td class="value">{value}{why}</td>'
                    f'<td class="src"><code>{html_escape.escape(cell.source)}</code></td>'
                    f'<td class="owner"><code>{html_escape.escape(row.owner)}</code></td></tr>'
                )
        return _HTML.format(
            title=html_escape.escape(TITLE),
            intro=html_escape.escape(INTRO),
            rows="\n".join(body),
            footer=html_escape.escape(self._footer()),
        )

    def _footer(self) -> str:
        missing = len(self.missing)
        said = (
            f"{missing} fact(s) could not be measured — each row says why."
            if missing
            else "Every fact on this page was measured."
        )
        return (
            "Reproduce: `make report` (fast facts live) · `make report ARGS=--capture` "
            "(re-take the slow artefacts) · `make report ARGS=--check` (fail if this page has "
            f"drifted). {said}"
        )


#: One owner for the page's look. No external asset, no network: a page a stranger can open offline.
_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ --ink:#1a1a1a; --dim:#5b5b5b; --rule:#d8d4cc; --paper:#fbfaf7; --miss:#8a4b00;
        --missbg:#fdf3e3; --live:#2f6b45; }}
html {{ background:#efede7; }}
body {{ margin:0 auto; max-width:64rem; padding:4rem 2rem 6rem; background:var(--paper);
        color:var(--ink); font:16px/1.55 ui-serif, Georgia, "Times New Roman", serif; }}
h1 {{ font-size:2.1rem; line-height:1.15; margin:0 0 .8rem; letter-spacing:-.01em; }}
.intro {{ color:var(--dim); font-size:1.02rem; margin:0 0 2.5rem; max-width:46rem; }}
table {{ width:100%; border-collapse:collapse; }}
thead th {{ text-align:left; font:600 .72rem/1 ui-sans-serif, system-ui, sans-serif;
            letter-spacing:.09em; text-transform:uppercase; color:var(--dim);
            padding:0 .9rem .6rem 0; border-bottom:2px solid var(--ink); }}
<tr>
tbody {{ font-variant-numeric:tabular-nums; }}
tr.cell {{ border-bottom:1px solid var(--rule); }}
tr.cell th {{ text-align:left; vertical-align:top; font:600 .95rem/1.4 ui-sans-serif, system-ui,
              sans-serif; padding:1rem .9rem 1rem 0; width:11rem; }}
tr.cell td {{ vertical-align:top; padding:1rem .9rem 1rem 0; }}
td.value {{ font-size:1.05rem; }}
td.src, td.owner {{ font:.79rem/1.45 ui-monospace, SFMono-Regular, Menlo, monospace;
                    color:var(--dim); word-break:break-word; }}
td.owner {{ width:12rem; }}
tr.miss td.value {{ color:var(--miss); font-weight:600; background:var(--missbg); }}
tr.miss td.value .why {{ display:block; margin-top:.35rem; font-weight:400;
                         font-family:ui-sans-serif, system-ui, sans-serif; font-size:.85rem; }}
code {{ background:none; }}
footer {{ margin-top:3rem; padding-top:1.4rem; border-top:1px solid var(--rule);
          color:var(--dim); font:.82rem/1.5 ui-sans-serif, system-ui, sans-serif; }}
</style></head>
<body>
<h1>{title}</h1>
<p class="intro">{intro}</p>
<table>
<thead><tr><th>fact</th><th>measured</th><th>source</th><th>rules live in</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<footer>{footer}</footer>
</body></html>
"""


# --- the page ------------------------------------------------------------------------------
def _default_run(root: Path) -> Runner:
    def run(argv: Sequence[str]) -> Ran:
        return proc.run(list(argv), cwd=root, timeout=180)

    return run


def build(root: Path = ROOT, run: Runner | None = None) -> Page:
    """The page, from a root and one seam. `run` is how a test answers the live facts."""
    measure = run or _default_run(root)
    return Page(
        rows=(
            Row("defect replay", "scripts/defect_replay.py", (report_facts.defect_replay(root),)),
            Row(
                "mutation floor",
                "scripts/README-mutation-check.md",
                report_facts.mutation_floor(root),
            ),
            Row(
                "static delta",
                "make explain ARGS=verify-static-delta",
                (report_facts.static_delta(measure),),
            ),
            Row("sizes", "make explain ARGS=check-sizes", (report_facts.sizes(measure),)),
            Row("examples", "scripts/check_examples.py", (report_facts.examples(root),)),
            Row(
                "gates with a decision",
                "make explain ARGS=<gate>",
                (report_facts.gates_with_a_decision(measure),),
            ),
            Row(
                "unscored channels",
                "harness-local/agent-workflow/STUDIES.md",
                (
                    report_facts.mttc(measure, root),
                    report_facts.s2_specificity(root),
                    report_facts.s4_discovery(root),
                ),
            ),
        )
    )


def write(page: Page, root: Path = ROOT) -> tuple[Path, Path]:
    """Write both files. One row list, two renderers: `--md` cannot say what the page does not."""
    directory = root / REPORT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    md, html = directory / MD_NAME, directory / HTML_NAME
    md.write_text(page.render_md(), encoding="utf-8")
    html.write_text(page.render_html(), encoding="utf-8")
    return md, html


def _masked(text: str, live: Sequence[str]) -> list[str]:
    """The page with every live cell blanked, so `--check` compares what must not move.

    A live row is re-measured on each run, so its value drifts with the tree by design; every
    other row and the whole skeleton are pinned. Markdown masks the `measured` column, HTML the
    `.value` cell, and both keep the label, the source and the owner compared. The footer's
    closing sentence is a rendering of those same cells (how many facts could not be measured),
    so it is masked with them: a worktree has no visibility lake, `observe mttc` exits 2 there,
    and the count moved from 0 to 1 while no committed artefact had changed.
    """
    out: list[str] = []
    for line in text.splitlines():
        for label in live:
            if line.startswith(f"| {label} |"):
                parts = line.split("|")
                parts[2] = " ⟨live⟩ "
                line = "|".join(parts)
            elif f'data-row="{html_escape.escape(label)}"' in line:
                line = re.sub(r'<td class="value">.*?</td>', '<td class="value">⟨live⟩</td>', line)
                # Whether a live cell measured is live too: a worktree moves the row `.cell` to
                # `.cell miss` with no committed change, so the class is masked with the value.
                line = line.replace('<tr class="cell miss" ', '<tr class="cell" ')
        out.append(_LIVE_COUNT.sub(r"\1 ⟨live⟩", line))
    return out


#: The footer's count of unmeasured facts, the one clause only the live cells can move.
_LIVE_COUNT = re.compile(
    r"(drifted\)\. )(?:Every fact on this page was measured\."
    r"|\d+ fact\(s\) could not be measured — each row says why\.)"
)


def check(root: Path = ROOT, run: Runner | None = None) -> tuple[int, str]:
    """Regenerate and compare. Exit 1 when the committed page has drifted from its artefacts."""
    page = build(root, run=run)
    directory = root / REPORT_DIR
    fresh = {MD_NAME: page.render_md(), HTML_NAME: page.render_html()}
    live = page.live_labels
    for name, rendered in fresh.items():
        path = directory / name
        try:
            committed = path.read_text(encoding="utf-8")
        except OSError:
            return 1, f"{REPORT_DIR / name} is not committed — run `make report`"
        want, have = _masked(rendered, live), _masked(committed, live)
        for number, (gone, now) in enumerate(zip(want, have, strict=False), start=1):
            if gone != now:
                return 1, (
                    f"{REPORT_DIR / name} drifted at line {number}:\n  committed: {now}\n"
                    f"  rendered:  {gone}\n  run `make report` to regenerate it"
                )
        if len(want) != len(have):
            return 1, (
                f"{REPORT_DIR / name} has {len(have)} line(s), a fresh render has {len(want)} — "
                "run `make report`"
            )
    return (
        0,
        f"{REPORT_DIR} matches this tree ({len(page.rows)} rows, {len(live)} re-measured live)",
    )


# --- the command ---------------------------------------------------------------------------
def main(argv: list[str] | None = None, page: Page | None = None, out: Any = sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="report", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="the tree to read")
    parser.add_argument("--md", action="store_true", help="print the markdown, write nothing")
    parser.add_argument("--capture", action="store_true", help="re-take the slow artefacts first")
    parser.add_argument("--check", action="store_true", help="fail when the committed page drifted")
    args = parser.parse_args(argv)
    if args.check:
        code, said = check(args.root)
        print(said, file=out)
        return code
    if args.capture:
        report_facts.capture(args.root, out=out)
    rendered = page or build(args.root)
    if args.md:
        sys.stdout.write(rendered.render_md())
    else:
        md, html = write(rendered, args.root)
        print(f"report: {md} and {html}", file=out)
        sys.stdout.write(rendered.render_md())
    missing = rendered.missing
    if missing:
        print(f"report: exit 2 — {len(missing)} fact(s) NOT MEASURED ({LEGEND})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
