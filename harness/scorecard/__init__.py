"""What the harness costs, and whether anyone uses it: the page `make report` does not own.

`make report` answers **"what does the product do?"** — every number bound to an artefact. This
page answers the other question: **"what does the harness cost, and is anyone using it?"** It is
the same renderer (`scripts/report.py`'s `Page`, table and footer), because a second rendering
stack is a second thing to drift; only the row list and the guard's rule are new.

**Rows are data, the formulas are code.** Each row names the one artefact that owns it and the
command or path that produced it. When the artefact is absent the row says `NOT MEASURED` with
the reason and the page exits 2 — never a zero, never a blank. Nothing here is typed.

**The guard, and the one place a reader could be misled.** `--check` compares only the rows that
a commit can own: `trust ·`, captured into `harness/scorecard/sources/studies.json` from the
study table, which is under the gitignored `harness-local/`. Every other row is **volatile** and
is never compared, because it moves with *use* rather than with a commit:

- the five receipt rows read `<runs>/receipts.jsonl`, which gains a row every time a lane runs a
  guarded command;
- `unlanded patches` is computed from `git worktree list` at render time and exists in no file;
- `landing latency` and `interviews` read the lanes' own logs, which change while a lane works.

Comparing them would red for the correct reason every thirty seconds, and a guard that is always
red teaches people to ignore it. So the check prints *which* rows it refused to compare, and this
paragraph plus the footer is where that choice is stated:

    exit 0   the compared rows match this tree
    exit 1   a compared row drifted, or the page was never written — with both sides printed
    exit 2   this tree has uncommitted changes, so the page cannot vouch for itself

Exit 2 is deliberately stricter than `make report`'s rule. There, a dirty tree bends the exit
only when a live value moved, because a lane's numbers are legitimately its own while it works.
Here every compared row comes from a captured artefact, so a difference is never *caused* by
dirt — which means the only honest thing a dirty tree can say about this page is that it cannot
be vouched for at all.

    make scorecard                 # write harness/scorecard/scorecard.{html,md}, print the markdown
    make scorecard ARGS=--md       # print the markdown, write nothing
    make scorecard ARGS=--json     # the same page as data, for another tool
    make scorecard ARGS=--capture  # re-take the study row from harness-local/.../STUDIES.md
    make scorecard ARGS=--check    # 0 matches · 1 drift on a clean tree · 2 dirty tree

Exit: 0 every fact measured · 2 at least one fact NOT MEASURED (the reason is printed beside it).
Nothing here is a gate: `make explain ARGS=scorecard` says why, and no target runs it.
"""

from __future__ import annotations

import argparse
import html as html_escape
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import report  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from scripts.report_facts import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Row,
)

from harness.scorecard import facts  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.scorecard.capture import capture  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.scorecard.worktree import (  # noqa: E402  # pyrefly: ignore[missing-import]
    landing_latency,
    unlanded,
)

Ran = report.Ran

MD_NAME = "scorecard.md"
HTML_NAME = "scorecard.html"
#: What `make scorecard` prints, so a reader never has to reach this docstring.
LEGEND = "0 every fact measured; 2 a fact this page could not measure"

TITLE = "The harness's own bill"
INTRO = (
    "What the harness costs and whether anyone uses it: one row per question, each read from the "
    "artefact that owns it — the guarded runs' receipts, git, the lane logs, the study table. "
    "A row that could not be measured says so and names why. Reproduce any row with the command "
    "in its source column. The product's own facts are on `make report`; this page never "
    "restates them."
)


class Page(report.Page):
    """The same page as `make report`, with this page's words and footer: no second renderer."""

    title = TITLE
    intro = INTRO

    def _footer(self) -> str:
        missing = len(self.missing)
        said = (
            f"{missing} fact(s) could not be measured — each row says why."
            if missing
            else "Every fact on this page was measured."
        )
        return (
            "Volatile rows — the receipts, git, the lane logs and the interviews — change with "
            "use, so `make scorecard ARGS=--check` never compares them: it compares the study "
            "row captured into `harness/scorecard/sources/`. Regenerate: `make scorecard` · "
            "re-take the captured row: `make scorecard ARGS=--capture` · guard: "
            f"`make scorecard ARGS=--check`. {said} The product's facts: `make report`."
        )


def page(root: Path = ROOT, run: facts.Runner | None = None, receipts: Path | None = None) -> Page:
    """The page, from a root and two seams. `run` answers git; `receipts` answers the runs dir."""
    path = receipts or facts.receipts_path()
    rows, _ = facts.load_receipts(path)
    return Page(
        stamp=report._stamp(report._git_state(root)),
        rows=(
            Row(
                "guarded runs",
                "scripts/memguard.sh",
                (facts.guarded_runs(rows, path, root), facts.cpu_cost(rows)),
            ),
            Row(
                "tool mix",
                "harness/scorecard/facts.py § tool_of",
                (facts.tool_mix(rows, len(rows), path),),
            ),
            Row(
                "lane attribution",
                "harness/scorecard/facts.py § lane_attribution",
                (facts.lane_attribution(rows, path),),
            ),
            Row(
                "gate cost p50/p95",
                "harness/scorecard/facts.py § percentile",
                (facts.gate_cost(rows, path),),
            ),
            Row(
                "suite peaks",
                "harness/scorecard/facts.py § killed",
                (facts.suite_peaks(rows, path),),
            ),
            Row(
                "landing latency",
                "harness/scorecard/worktree.py § landing_latency",
                (landing_latency(root, run),),
            ),
            Row(
                "unlanded patches",
                "scripts/lanes.py owns claims; this row owns what did not land",
                (unlanded(root, run),),
            ),
            Row(
                "adoption",
                "harness/scorecard/facts.py § adoption",
                (facts.adoption(rows, path),),
            ),
            *facts.trust(root),
            Row(
                "interviews",
                "harness-local/agent-workflow/evidence/worklogs/interviews.jsonl",
                (facts.interviews(root),),
            ),
            Row(
                "work logs",
                "harness-local/agent-workflow/evidence/worklogs/lanes/",
                (facts.work_logs(root),),
            ),
        ),
    )


def write(page: Page, root: Path = ROOT) -> tuple[Path, Path]:
    """Write both renderings. One row list, two renderers: `--md` says what the page says."""
    directory = root / facts.PAGE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    md, html = directory / MD_NAME, directory / HTML_NAME
    md.write_text(page.render_md(), encoding="utf-8")
    html.write_text(page.render_html(), encoding="utf-8")
    return md, html


def exit_code(page: Page) -> int:
    """2 when a fact on the page had no artefact to read — the page's own overloaded code."""
    return 2 if page.missing else 0


def render_json(page: Page) -> str:
    """The page as data: no renderer, no exit code, and the same rows a reader sees."""
    document = {
        "title": TITLE,
        "stamp": page.stamp,
        "missing": len(page.missing),
        "rows": [
            {
                "label": row.label,
                "owner": row.owner,
                "cells": [
                    {
                        "text": cell.text,
                        "source": cell.source,
                        "measured": cell.measured,
                        "why": cell.why,
                        "volatile": cell.live or cell.lake_derived,
                    }
                    for cell in row.cells
                ],
            }
            for row in page.rows
        ],
    }
    return json.dumps(document, indent=1) + "\n"


# --- the guard ------------------------------------------------------------------------------
def compared_labels(page: Page) -> tuple[str, ...]:
    """The rows a commit can own: every cell comes from a captured artefact, not from use."""
    return tuple(
        row.label for row in page.rows if all(not (c.live or c.lake_derived) for c in row.cells)
    )


def skipped_labels(page: Page) -> tuple[str, ...]:
    """The rows the guard refuses to compare, by name — never silently."""
    return tuple(row.label for row in page.rows if row.label not in compared_labels(page))


def _lines(text: str, label: str, *, html: bool) -> list[str]:
    """The committed or rendered lines that state one row, in either rendering."""
    if html:
        marker = f'data-row="{html_escape.escape(label)}"'
        return [line for line in text.splitlines() if marker in line]
    return [line for line in text.splitlines() if line.startswith(f"| {label} |")]


def _moved(page: Page, directory: Path) -> tuple[int, str]:
    """(exit code, message) for the compared rows: 1 drifted, 0 equal, 2 or 1 on a missing page."""
    labels = compared_labels(page)
    fresh = {MD_NAME: page.render_md(), HTML_NAME: page.render_html()}
    for name, rendered in fresh.items():
        try:
            committed = (directory / name).read_text(encoding="utf-8")
        except OSError:
            return 1, f"{facts.PAGE_DIR / name} is not committed — run `make scorecard`"
        for label in labels:
            want = _lines(rendered, label, html=name == HTML_NAME)
            have = _lines(committed, label, html=name == HTML_NAME)
            if want == have:
                continue
            gone = have[0].strip() if have else "(the committed page has no such row)"
            now = want[0].strip() if want else "(a fresh render has no such row)"
            return 1, (
                f"{facts.PAGE_DIR / name} drifted at `{label}`:\n  committed: {gone}\n"
                f"  rendered:  {now}\n  run `make scorecard` and commit the page with the change"
            )
    return 0, ""


def check(
    root: Path = ROOT,
    run: facts.Runner | None = None,
    receipts: Path | None = None,
    uncommitted: bool | None = None,
) -> tuple[int, str]:
    """Compare the tree-derived rows with the committed page: 0 equal, 1 drift, 2 dirty tree.

    `uncommitted` is the seam a test answers without a repository: `None` asks git, because a
    page rendered from a tree with changes pins a lane's arithmetic as the branch's.
    """
    fresh = page(root, run=run, receipts=receipts)
    dirty = uncommitted if uncommitted is not None else report._dirty(root)
    code, said = _moved(fresh, root / facts.PAGE_DIR)
    compared, skipped = compared_labels(fresh), skipped_labels(fresh)
    counted = (
        f"{facts.PAGE_DIR} compared {len(compared)} of {len(fresh.rows)} rows "
        f"({', '.join(compared) or 'none'}) and skips {len(skipped)} volatile row(s): "
        f"{', '.join(skipped)}"
    )
    if dirty:
        both = f"\n{said}" if said else ""
        return 2, (
            f"{facts.PAGE_DIR}: this tree has uncommitted changes, so the page cannot vouch for "
            f"itself — the rows it compares read a file no commit owns until you commit.{both}\n"
            f"  commit, then re-check from a clean worktree — `make scorecard ARGS=--check`\n"
            f"{counted}"
        )
    if code:
        return code, f"{said}\n{counted}"
    return 0, f"matches this tree: {counted}"


# --- the command ----------------------------------------------------------------------------
def main(argv: list[str] | None = None, out: Any = sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="scorecard", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="the tree to read")
    parser.add_argument("--md", action="store_true", help="print the markdown, write nothing")
    parser.add_argument("--json", action="store_true", help="print the page as data, write nothing")
    parser.add_argument("--capture", action="store_true", help="re-take the captured study row")
    parser.add_argument("--check", action="store_true", help="fail when the committed page drifted")
    args = parser.parse_args(argv)
    if args.check:
        code, said = check(args.root)
        print(said, file=out)
        return code
    if args.capture:
        return capture(args.root, out=out)
    rendered = page(args.root)
    if args.json:
        sys.stdout.write(render_json(rendered))
    elif args.md:
        sys.stdout.write(rendered.render_md())
    else:
        md, html = write(rendered, args.root)
        print(f"scorecard: {md} and {html}", file=out)
        sys.stdout.write(rendered.render_md())
    missing = rendered.missing
    if missing:
        said = "; ".join(f"{cell.source}: {cell.why}" for cell in missing)
        print(  # noqa: T201 - the page's own summary, on the stream a caller reads it from
            f"scorecard: exit 2 — {len(missing)} fact(s) NOT MEASURED ({LEGEND})\n  {said}",
            file=sys.stderr,
        )
    return exit_code(rendered)


if __name__ == "__main__":
    raise SystemExit(main())
