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
sha. `--check` re-renders and compares, and the mask it used to apply to every live value is now
narrowed to the two cases that need it, because a live number that moved is the one thing a
committed page must not hide:

- **a live source that is absent** (no lake, no tool) has no value; the committed render decides,
  and the comparison masks that cell, as it always did;
- **a live source that is present** is compared with the committed value, and a difference is
  drift named with both numbers — but only when this tree *is* the commit (`git status --porcelain`
  empty). In a tree with uncommitted changes the same numbers are printed and the exit is 2, never
  0: those are a lane's numbers, not the branch's facts, and rendering the page from such a tree is
  how `sizes` came to read `1764 files … 2 over budget`, a value that matches no sha;
- **an `unpinned` live value** (`observe mttc` reads a lake; `check_sizes.py`'s file count and
  `explain --map`'s target count move on every landing) is never compared: no commit pins it.

Every live value also carries the sha and the cleanliness of the tree that measured it, beside the
value: a number without its tree cannot be checked later. That sentence is provenance, not a fact,
and `--check` never compares it (a page that pinned its own sha could never be committed).

    make report                 # write harness/report/report.{html,md}, print the markdown
    make report ARGS=--md       # print the markdown, write nothing
    make report ARGS=--capture  # re-take the slow artefacts, then write the page
    make report ARGS=--check    # regenerate and compare: 1 when a value moved in a clean tree

Exit: 0 every cell measured · 1 `--check` found drift or a moved live value · 2 at least one fact
NOT MEASURED, or a live value that moved in a tree with uncommitted changes (the reason is printed).
Nothing here is a gate.
"""

from __future__ import annotations

import argparse
import html as html_escape
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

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
    #: The page's own words, as class variables so a *second* page reuses this renderer with its
    #: own title and intro (`harness/scorecard`) instead of copying the table and drifting from it.
    title: ClassVar[str] = TITLE
    intro: ClassVar[str] = INTRO
    rows: tuple[Row, ...]
    #: Who measured the live values: the sha of this tree, and whether it was the commit. Data,
    #: not a fact — `--check` compares values and never this sentence, which moves with the tree.
    stamp: str = ""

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
            f"# {self.title}",
            "",
            self.intro,
            "",
            "| fact | measured | source | rules live in |",
            "|---|---|---|---|",
        ]
        for row in self.rows:
            for cell in row.cells:
                value = cell.text if cell.measured else f"**NOT MEASURED** — {cell.why}"
                if cell.live and cell.measured:
                    value = f"{value} ({self.stamp})"
                lines.append(f"| {row.label} | {value} | `{cell.source}` | `{row.owner}` |")
        lines += ["", self._footer()]
        return "\n".join(lines) + "\n"

    def render_html(self) -> str:
        """The same page, at real size: one `<tr>` per line so `--check` can compare row by row."""
        body: list[str] = []
        for row in self.rows:
            for cell in row.cells:
                css = "cell" if cell.measured else "cell miss"
                said = cell.text if cell.measured else "NOT MEASURED"
                value = html_escape.escape(
                    f"{said} ({self.stamp})" if cell.live and cell.measured else said
                )
                why = f'<span class="why">{html_escape.escape(cell.why)}</span>' if cell.why else ""
                body.append(
                    f'<tr class="{css}" data-row="{html_escape.escape(row.label)}">'
                    f'<th scope="row">{html_escape.escape(row.label)}</th>'
                    f'<td class="value">{value}{why}</td>'
                    f'<td class="src"><code>{html_escape.escape(cell.source)}</code></td>'
                    f'<td class="owner"><code>{html_escape.escape(row.owner)}</code></td></tr>'
                )
        return _HTML.format(
            title=html_escape.escape(self.title),
            intro=html_escape.escape(self.intro),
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
            f"drifted). {said} What all of this cost the harness — runs, seconds, peaks, kills, "
            "adoption — is `make scorecard`. Reds: `make reds` — fixed, or accepted with an expiry."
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
        stamp=_stamp(_git_state(root)),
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
            Row("sizes", "make explain ARGS=check-sizes", report_facts.sizes(measure)),
            Row("examples", "scripts/check_examples.py", (report_facts.examples(root),)),
            Row(
                "gates with a decision",
                "make explain ARGS=<gate>",
                report_facts.gates_with_a_decision(measure),
            ),
            Row(
                "unscored channels",
                "docs/harness/STUDIES.md",
                (
                    report_facts.mttc(measure, root),
                    report_facts.s2_specificity(root),
                    report_facts.s4_discovery(root),
                ),
            ),
        ),
    )


def write(page: Page, root: Path = ROOT) -> tuple[Path, Path]:
    """Write both files. One row list, two renderers: `--md` cannot say what the page does not."""
    directory = root / REPORT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    md, html = directory / MD_NAME, directory / HTML_NAME
    md.write_text(page.render_md(), encoding="utf-8")
    html.write_text(page.render_html(), encoding="utf-8")
    return md, html


def _label(line: str) -> str | None:
    """The row a rendered line carries, in either rendering (`| label | …` or `data-row`)."""
    if line.startswith("| "):
        parts = line.split("|")
        return parts[1].strip() if len(parts) > 2 else None
    found = _HTML_ROW.search(line)
    return found.group(1) if found else None


_HTML_ROW = re.compile(r'data-row="([^"]*)"')
_HTML_VALUE = re.compile(r'<td class="value">(.*?)</td>')


def _blank(line: str, cell: Cell) -> str:
    """One live cell's value replaced by a marker, in either rendering.

    Whether a live cell *measured* is as volatile as its value — a worktree has no lake, so the
    row's `.cell` becomes `.cell miss` with no committed change — so the class is normalised here
    with the value, on both sides of the comparison.
    """
    if line.startswith("| "):
        parts = line.split("|")
        parts[2] = " ⟨live⟩ "
        return "|".join(parts)
    line = re.sub(r'<td class="value">.*?</td>', '<td class="value">⟨live⟩</td>', line)
    return line.replace('<tr class="cell miss" ', '<tr class="cell" ')


def _masked(text: str, page: Page) -> list[str]:
    """The page with every live value blanked: this pass owns the skeleton, not the numbers.

    A live value is re-measured on every run, so the structural comparison here — label, source,
    owner, line count — must not read it. The mask is per *cell*, not per row: a row may carry a
    live cell beside captured ones (the studies row), and blanking the whole row hid two captured
    values from the comparison. The live numbers themselves are compared by `_moved_values`,
    which can name the row and both values. The footer's closing sentence is a rendering of those
    same cells (how many facts could not be measured), so it is masked with them: a worktree has
    no visibility lake, `observe mttc` exits 2 there, and the count moved from 0 to 1 while no
    committed artefact had changed.
    """
    cells = {row.label: row.cells for row in page.rows}
    seen: dict[str, int] = {}
    out: list[str] = []
    for line in text.splitlines():
        label = _label(line)
        if label in cells:
            index = seen.get(label, 0)
            seen[label] = index + 1
            row_cells = cells[label]
            if index < len(row_cells) and row_cells[index].live:
                line = _blank(line, row_cells[index])
        out.append(_LIVE_COUNT.sub(r"\1 ⟨live⟩", line))
    return out


def _values(text: str, *, html: bool) -> dict[str, list[str]]:
    """Every value column a page renders, in row order, keyed by the label it names."""
    values: dict[str, list[str]] = {}
    for line in text.splitlines():
        label = _label(line)
        if label is None:
            continue
        if html:
            found = _HTML_VALUE.search(line)
            shown = found.group(1) if found else ""
        else:
            parts = line.split("|")
            shown = parts[2] if len(parts) > 2 else ""
        values.setdefault(label, []).append(shown.strip())
    return values


#: The provenance sentence `render_*` appends to a live value, and nothing else does.
_STAMP = re.compile(r" \(measured (?:at|in) [^()]*\)$")


def _unstamped(value: str) -> str:
    """A rendered live value without the provenance sentence, which is not part of the fact."""
    return _STAMP.sub("", value).strip()


def _moved_values(page: Page, committed: dict[str, str]) -> list[tuple[str, str, str]]:
    """Live values that moved between the committed page and this tree: (row, committed, live).

    Only a live, measured, non-lake value can move: an absent source has no value (the committed
    render decides), and `mttc` reads a lake no commit can pin. A committed cell that says NOT
    MEASURED is not a value either and masks — the direction a worktree without a lake needs.
    Both renderings are read, so a hand-edited HTML value cannot pass behind the markdown.
    """
    cells = {row.label: row.cells for row in page.rows}
    moved: dict[tuple[str, str, str], None] = {}
    for name, text in committed.items():
        html = name.endswith(".html")
        for label, shown in _values(text, html=html).items():
            for cell, value in zip(cells.get(label, ()), shown, strict=False):
                if not (cell.live and cell.measured and not cell.unpinned):
                    continue
                value = _unstamped(value)
                if not value or value.startswith("NOT MEASURED") or value.startswith("**NOT"):
                    continue
                want = html_escape.escape(cell.text) if html else cell.text
                if value != want:
                    moved[(label, value, want)] = None
    return list(moved)


def _git(root: Path, *argv: str) -> Ran | None:
    """One git query in a tree that may not be one (a fixture root): None when it cannot run."""
    if not root.is_dir():
        return None
    try:
        return proc.run(["git", *argv], cwd=root, timeout=60)
    except OSError:  # a root that vanished, or no git on PATH: not measured, never a guess
        return None


def _dirty(root: Path) -> bool:
    """Does this tree hold more than its commit? Then its live numbers are a lane's, not a sha's."""
    state = _git(root, "status", "--porcelain")
    return bool(state and state.code == 0 and state.stdout.strip())


def _git_state(root: Path) -> tuple[str, bool]:
    """The tree a live value is measured in: its short sha, and whether it exceeds the commit."""
    sha = _git(root, "rev-parse", "--short", "HEAD")
    short = sha.stdout.strip() if sha is not None and sha.code == 0 else ""
    return short, _dirty(root) if short else False


def _stamp(state: tuple[str, bool]) -> str:
    """Provenance beside every live value: the tree that measured it, in the code's own words."""
    sha, dirty = state
    if not sha:
        return "measured in a tree git does not know"
    if dirty:
        return f"measured in a dirty tree at {sha} — not that commit's facts"
    return f"measured at {sha} on a clean tree"


#: The footer's count of unmeasured facts, the one clause only the live cells can move.
_LIVE_COUNT = re.compile(
    r"(drifted\)\. )(?:Every fact on this page was measured\."
    r"|\d+ fact\(s\) could not be measured — each row says why\.)"
)


def check(
    root: Path = ROOT,
    run: Runner | None = None,
    uncommitted: Callable[[Path], bool] | None = None,
) -> tuple[int, str]:
    """Regenerate and compare. 1 when the page drifted, 2 when this tree is not the commit.

    A live value is compared only where the comparison means something: it is measured, it is
    not `unpinned`, and this tree carries no uncommitted change. A dirty tree has numbers no commit
    owns, so a moved value is printed with both sides and the exit is 2 — never 0, because a page
    rendered from such a tree pins a lane's arithmetic as the branch's (that is how `sizes` came
    to read `1764 files … 2 over budget`, a value that matches no sha). `uncommitted` is the seam
    a test answers without a git repository.
    """
    page = build(root, run=run)
    directory = root / REPORT_DIR
    fresh = {MD_NAME: page.render_md(), HTML_NAME: page.render_html()}
    committed: dict[str, str] = {}
    for name, rendered in fresh.items():
        path = directory / name
        try:
            committed[name] = path.read_text(encoding="utf-8")
        except OSError:
            return 1, f"{REPORT_DIR / name} is not committed — run `make report`"
        want, have = _masked(rendered, page), _masked(committed[name], page)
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
    moved = _moved_values(page, committed)
    if moved:
        said = "\n".join(f"  {label}: committed {old}, live {new}" for label, old, new in moved)
        if (uncommitted or _dirty)(root):
            return 2, (
                f"{REPORT_DIR}: {len(moved)} live value(s) moved, but this tree has uncommitted "
                f"changes, so {page.stamp or 'no commit owns them'}:\n{said}\n"
                "  commit, then re-render from a clean worktree at that sha — `make report`"
            )
        return 1, (
            f"{REPORT_DIR}: {len(moved)} live value(s) moved with no committed change:\n{said}\n"
            "  run `make report` and commit the page with the change"
        )
    return (
        0,
        f"{REPORT_DIR} matches this tree ({len(page.rows)} rows, {len(page.live_labels)} "
        f"re-measured live; {page.stamp})",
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
