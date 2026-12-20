"""The page a reviewer reads: the pairs side by side, the change named, the cost stated.

The render half of the instrument. `engine_ab_index.py` decides *what* changed,
`engine_ab_compose.py` composes and shoots, and this writes the one self-contained HTML file beside
the sheets, so a reviewer opens it with no server and no build. Nothing here composes, measures or
classifies.

The surface is chosen for a visual review, not a demonstration:

- **changed rows are marked and tinted**, and a checkbox hides the rest: 145 rows is a wall, 37 is
  a review. The state persists across pairs.
- **a sheet is a link to the frame's own pixels** (794 px wide on a4), so "judge at 100%" is a
  keyboard-reachable tab, not a mouse-only overlay.
- **every row is addressable** (`#pair2-page9`), so a finding can be shared as a link.
- **the controls come first**, because "0 of 42 pages differ" means nothing until the same paper has
  been drawn identically twice.
- nothing animates and reduced motion is honoured, so the page reads and prints as it stands.

The markup and CSS are `engine_ab_page.html`, next door: a reviewer tuning the surface edits that
file, and this module only fills its one hole.
"""

from __future__ import annotations

import html as html_text
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REEL = ROOT / "scripts" / "edition_reel"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from engine_ab_index import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Control,
    PageChange,
    Pair,
    Paper,
    Verdict,
    compose_cost,
    day_class,
)
from engine_ab_space import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    FRAMES,
    Space,
)

#: The width a sheet is drawn at in the table's CSS (`table.pages td.sheet`). A reviewer must
#: read the scale under every thumbnail: a 794 px sheet at 300 px made a 24 px heading look like
#: `??`, and the reader who judged that glyph by the thumbnail was right to look.
SHEET_PX = 300

#: The page is a template, not a Python string: `{{body}}` is the only hole in it.
PAGE = (Path(__file__).with_name("engine_ab_page.html")).read_text()


def _chip(change: PageChange) -> str:
    return f'<span class="chip {change.kind}">{change.kind.replace("_", " ")}</span>'


def _sheet(path: str, label: str, n: int, frame: str = "a4") -> str:
    """One sheet as a link: 100% of the frame's own pixels, focusable, no script.

    The scale is stated under every thumbnail. A presentation artefact must not manufacture a
    defect: at this size a 24 px heading read as `??`, and the reviewer who distrusted it had
    no way to know the glyph was being judged at a third of its size.
    """
    width = FRAMES[frame].width_px if frame in FRAMES else SHEET_PX
    percent = round(100 * SHEET_PX / width)
    return (
        f'<a href="{path}"><img loading="lazy" src="{path}" '
        f'alt="{html_text.escape(label)} page {n}"></a>'
        f'<span class="scale">shown at {percent}% of the {frame} frame — the link is 100%</span>'
    )


def _space(side: Space | None) -> str:
    """One pane's foot · air · hole, with the largest hole's two primitives in its title.

    `slack_px` alone misled the owner: the rejected pane had *smaller* foot slack and a bigger
    hole mid-column (36 px against 19 where he judged). The three numbers stand together, so a
    reader can see where the room went.
    """
    if side is None:
        return "—"
    between = " → ".join(side.between) if side.between else "no interior gap"
    return (
        f'<span title="{html_text.escape(between)}">'
        f"{side.foot_px} · {side.air_px} · {side.hole_px}</span>"
    )


def _rows(pair: Pair, first: int = 1, frame: str = "a4") -> str:
    """One row per page: both sheets, the chip, the sentence, and a deep link to the row.

    A sheet is a link to the drawing at the frame's own pixels (794 px wide on a4), so a reviewer
    opens 100% in a tab with the keyboard, not through a mouse-only overlay.
    """
    out = []
    for change in pair.changes:
        n = change.n
        same = change.kind == "identical"
        if same:
            cls = "row same"
        elif change.kind == "page_moved":
            cls = "row moved"
        else:
            cls = "row changed"
        a_n, b_n = change.a_n, change.b_n
        left = f"shots/{pair.a.slug}/{frame}/page-{a_n:02d}.png" if a_n is not None else ""
        right = f"shots/{pair.b.slug}/{frame}/page-{b_n:02d}.png" if b_n is not None else ""
        here = _sheet(left, pair.a.label, a_n, frame) if a_n is not None else ""
        there = _sheet(right, pair.b.label, b_n, frame) if b_n is not None else ""
        page_label = str(a_n) if a_n is None or b_n is None or a_n == b_n else f"{a_n} → {b_n}"
        anchor = f"pair{first}-page{n}"
        if change.kind == "page_ambiguous":
            side = "a" if a_n is not None else "b"
            anchor = f"pair{first}-page-{side}{a_n if a_n is not None else b_n}"
        out.append(
            f'<tr class="{cls}" data-kind="{change.kind}" id="{anchor}">'
            f'<td class="page">{page_label}</td>'
            f'<td class="sheet">{here}</td><td class="sheet">{there}</td>'
            f'<td class="what">{"" if same else _chip(change)}<span>'
            f"{html_text.escape(change.text)}</span></td>"
            f'<td class="space">{_space(change.space[0])} <em>/</em> {_space(change.space[1])}'
            f"</td></tr>"
        )
    return "\n".join(out)


def index_html(
    *,
    engines: Sequence[Paper],
    pairs: Sequence[Pair],
    costs: dict[str, Any],
    notes: Sequence[str],
    control: Control | None = None,
    claimed: Verdict | None = None,
    frame: str = "a4",
    controls: Sequence[Control] = (),
) -> str:
    """The one page a reviewer opens: the claim, the control, each pair, then the cost table."""
    day = html_text.escape(pairs[0].a.day if pairs else engines[0].day)
    body = [f"<h1>{day} — two engines, page by page</h1>"]
    if claimed is not None:
        body.append(
            f'<p class="claim {"bad" if claimed.code else "good"}">'
            f"{html_text.escape(claimed.line)}</p>"
        )
    body.append(_headline(pairs, costs))
    if pairs:
        body.append(
            '<div class="bar"><label><input type="checkbox" id="only-changed">'
            " only the pages that differ</label>"
            '<span class="jump">'
            + " ".join(
                f'<a href="#pair-{number}">{number}</a>' for number in range(1, len(pairs) + 1)
            )
            + f'</span><span class="hint">a sheet opens at the {frame} frame\'s own pixels; '
            "#pair2-page9 is a page's address</span></div>"
        )
    for number, control in enumerate(controls, 1):
        body.append(_control_section(number, control))
    for number, pair in enumerate(pairs, 1):
        body.append(_pair_section(number, pair, costs, frame))
    body.append(_ruling_table(pairs, costs))
    body.append(_cost_table(costs))
    if notes:
        body.append(
            '<section class="notes"><h2>What this page does not prove</h2><ul>'
            + "".join(f"<li>{html_text.escape(one)}</li>" for one in notes)
            + "</ul></section>"
        )
    return PAGE.replace("{{body}}", "\n".join(body))


def _answer(pair: Pair) -> str:
    """What the pair's second engine is, in the words of the axis it moved on."""
    if pair.b.pin is not None and pair.b.pin == pair.a.step:
        return "pin at the step the ladder chose"
    if pair.b.pin is not None:
        return "pin at a step the ladder did not choose"
    return pair.b.variant or "another style"


def _control_section(number: int, control: Control) -> str:
    """One control per day class: the shooter proved for the paper it licensed."""
    if control.identical:
        stated = f"<b>byte-identical</b> on {control.compared} pages"
        warn = ""
    else:
        stated = f"<b>DIFFERENT</b> on {control.compared} pages"
        warn = (
            '<p class="warn">Pages that differ: '
            + ", ".join(str(one) for one in control.differing)
            + " — an identical paper drew differently, so no row for this day class can be"
            " trusted.</p>"
        )
    return (
        f'<section class="control"><h2>Control {number}: the {day_class(control.first)} paper,'
        " shot twice</h2>"
        f"<p>{html_text.escape(control.first.label)} and "
        f"{html_text.escape(control.second.label)}: {stated}. The first shot read the shipped"
        f" compose cache (<code>cache_hit={control.first.cache_hit}</code>); the second composed"
        f" the same ladder into a throwaway cache (<code>{control.second.composes} compositions,"
        f" {control.second.seconds} s</code>). The two sets of PNG bytes were then compared."
        " Without this, “0 pages differ” would only say the shooter is consistent with itself —"
        " which a shooter that draws nothing also is.</p>"
        f"{warn}</section>"
    )


def _headline(pairs: Sequence[Pair], costs: dict[str, Any] | None = None) -> str:
    """The sentence a reader meets first, computed from the rows it stands on.

    Never prose written after the fact: every number here is one the page's own table repeats.
    """
    parts = []
    for pair in pairs:
        before = compose_cost(pair.a, costs or {})
        saved = before / pair.b.composes if pair.b.composes else 0.0
        spent = f"{before} → {pair.b.composes} compositions"
        if pair.changed:
            parts.append(
                f"<b>{_answer(pair)} = {len(pair.changed)} of {len(pair.changes)} pages "
                f"differ</b> ({html_text.escape(pair.b.label)}, {spent})"
            )
        else:
            parts.append(
                f"<b>{_answer(pair)} = identical pages, {saved:.1f}x cheaper</b> "
                f"({html_text.escape(pair.a.label)}: 0 of {len(pair.changes)} pages differ, "
                f"{spent})"
            )
    return '<p class="headline">' + "<br>".join(parts) + "</p>" if parts else ""


def _pair_section(
    number: int, pair: Pair, costs: dict[str, Any] | None = None, frame: str = "a4"
) -> str:
    counts = pair.counts
    named = [
        ("page count", counts["page_added"] + counts["page_removed"]),
        ("page identity ambiguous", counts["page_ambiguous"]),
        ("pages renumbered (same content)", counts["page_moved"]),
        ("which stories print", counts["items_changed"]),
        ("story order", counts["items_reordered"]),
        ("type sizes", counts["type_rescaled"]),
        ("content position (text boxes)", counts["reflowed"]),
        ("picture sizes", counts["pictures_rescaled"]),
        ("printed figures (reading time)", counts["figures_repriced"]),
        ("identical", counts["identical"]),
    ]
    table = "".join(
        f'<tr><td>{html_text.escape(name)}</td><td class="n">{value}</td></tr>'
        for name, value in named
    )
    before = compose_cost(pair.a, costs or {})
    saved = before / pair.b.composes if pair.b.composes else 0.0
    return (
        f'<section class="pair" id="pair-{number}">'
        f"<h2>{number}. {html_text.escape(pair.title)}</h2>"
        f'<p class="verdict"><b>{len(pair.changed)} of {len(pair.changes)} pages differ.</b> '
        f"{html_text.escape(pair.a.day)} · "
        f"{html_text.escape(pair.a.label)} — {len(pair.a.pages)} pages, step "
        f"{pair.a.step:+g}, {before} compositions, {pair.a.seconds} s. "
        f"{html_text.escape(pair.b.label)} — {len(pair.b.pages)} pages, step {pair.b.step:+g}, "
        f"{pair.b.composes} compositions, {pair.b.seconds} s ({saved:.1f}x fewer).</p>"
        '<table class="kinds"><tr><th>what changed</th><th class="n">pages</th></tr>'
        f"{table}</table>"
        f'<table class="pages"><tr><th>page</th><th>{html_text.escape(pair.a.label)}</th>'
        f"<th>{html_text.escape(pair.b.label)}</th><th>what moved</th>"
        f"<th>foot · air · hole px ({html_text.escape(pair.a.label)} / "
        f"{html_text.escape(pair.b.label)})</th></tr>"
        f"{_rows(pair, number, frame)}</table></section>"
    )


def _summed(space: dict[str, int]) -> str:
    """One paper's three numbers in one cell: foot and air add up, the hole is a maximum."""
    return f"{space['foot_px']} · {space['air_px']} · {space['hole_px']}"


def _ruling_table(pairs: Sequence[Pair], costs: dict[str, Any] | None = None) -> str:
    """The A/B row: the saving and the three space numbers on one line.

    A saving stated without the page count it kept is not evidence (the pin that saved 3.1x moved
    0 of 30 pages; a wrong pin costs the same and moves seven), and a space claim stated as foot
    slack alone recommends the page the owner rejected. Every cell names its unit.
    """
    if not pairs:
        return ""
    rows = []
    for pair in pairs:
        before = compose_cost(pair.a, costs or {})
        saved = before / pair.b.composes if pair.b.composes else 0.0
        space = pair.space
        rows.append(
            f"<tr><td>{html_text.escape(pair.a.label)} → {html_text.escape(pair.b.label)}</td>"
            f"<td class='n'>{before} → {pair.b.composes}</td>"
            f"<td class='n'>{saved:.1f}x</td>"
            f"<td class='n'>{pair.pages_differ} of {len(pair.changes)}</td>"
            f"<td class='n'>{_summed(space['a'])}</td>"
            f"<td class='n'>{_summed(space['b'])}</td></tr>"
        )
    return (
        '<section class="ruling"><h2>The A/B row: composes, pages moved and the room spent</h2>'
        "<table><tr><th>A → B</th><th class='n'>composes (fresh A → B)</th>"
        "<th class='n'>cheaper by</th><th class='n'>pages differ</th>"
        "<th class='n'>A foot · air · hole px</th><th class='n'>B foot · air · hole px</th></tr>"
        f"{''.join(rows)}</table>"
        "<p class='muted'>Foot and interior air are summed over the pages; the hole is the "
        "largest single one. A saving is divided by the fresh shot of the same ladder, never by "
        "a cache hit.</p></section>"
    )


def _compose_mode(one: dict[str, Any]) -> str:
    """How that engine reached its paper: the shipped cache, a throwaway one, or its own pin."""
    if one["cache_hit"]:
        return "cache hit"
    return "fresh compose" if one["fresh"] else "composed"


def _cost_table(costs: dict[str, Any]) -> str:
    rows = []
    for one in costs.get("engines", []):
        rows.append(
            f"<tr><td>{html_text.escape(one['label'])}</td>"
            f"<td>{'desks' if one['desks'] else 'desk-free'}</td>"
            f"<td class='n'>{one['step']:+g}</td><td class='n'>{one['pages']}</td>"
            f"<td class='n'>{one['composes']}</td><td class='n'>{one['seconds']:.1f}</td>"
            f"<td class='n'>{one['peak_mb']:.0f}</td>"
            f"<td>{_compose_mode(one)}</td></tr>"
        )
    pictures = costs.get("pictures") or {}
    warmed = ""
    if pictures:
        warmed = (
            f"<p class='pictures'>Pictures: {pictures.get('urls', 0)} addresses, "
            f"{pictures.get('fetched', 0)} fetched ({pictures.get('added_kb', 0)} KB added), "
            f"{pictures.get('reused', 0)} already cached, "
            f"{len(pictures.get('failures') or ())} failure(s), {pictures.get('seconds', 0)} s. "
            "Peak MB is sampled process RSS (every 0.25 s) during that engine's composition.</p>"
        )
    return (
        '<section class="cost"><h2>What each engine cost</h2><table><tr><th>engine</th>'
        "<th>desks</th><th>step</th><th>pages</th><th>compositions</th><th>seconds</th>"
        f"<th>peak MB</th><th>compose</th></tr>{''.join(rows)}</table>{warmed}</section>"
    )


#: The page is a template, not a Python string: a reviewer tuning the surface edits markup and
#: CSS without touching the classifier, and the artefact stays one self-contained file beside
#: its sheets (`{{body}}` is the only hole in it).
PAGE = (Path(__file__).with_name("engine_ab_page.html")).read_text()
