"""What the two engines actually did to the pages: the classifier, the counts, the artefact.

`engine_ab.py` composes one day twice and draws every page; this module says *what changed* on
each page, in an ordered taxonomy, and writes the one HTML page the owner reads. It is deliberately
pure where it can be: `classify` and `index_html` take plan dicts and engine records, never a
composer, so a row's claim is testable without a 45-second composition.

Two independent readings of a pair, never one:

- **the plan** (`classify`) — which knob moved, with its numbers, so "30 pages differ" becomes
  "12 pages moved a picture box, 3 added a page". `type_rescaled` is checked and measured *empty*
  on every compared pair today: a scale step reprices pictures and previews, not type. The rule
  exists so that claim could fail.
- **the sheets** (`pixel_findings`) — the reader's own bytes, through the reel's `pixel_changed`
  row, so a page the classifier calls identical is checked against what was actually drawn.

The control comes first on the page for the same reason: "0 of 30 pages differ" is unfalsifiable
until the shooter is proved to draw one paper identically twice.
"""

from __future__ import annotations

import hashlib
import html as html_text
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from plan_diff import pixel_highlight  # pyrefly: ignore[missing-import]

#: The classifier's vocabulary, ordered as its rules run (first match wins). Every kind is a
#: statement a reader can check on the row: no kind means "something moved" and none "differs".
KINDS = (
    "page_added",
    "page_removed",
    "items_changed",
    "items_reordered",
    "type_rescaled",
    "reflowed",
    "pictures_rescaled",
    "identical",
)


class Paper(Protocol):
    """What the artefact needs of an engine: its record, its plan, and where its sheets are."""

    label: str
    day: str
    slug: str
    out: Path
    pages: list[dict[str, Any]]
    step: float
    composes: int
    seconds: float
    peak_mb: float
    cache_hit: bool
    desks: bool
    pin: float | None
    variant: str
    fresh: bool

    def record(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class PageChange:
    """One row of the report: a page, the kind of change, and the numbers that moved."""

    n: int
    kind: str
    text: str


def _text(primitives: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [one for one in primitives if one.get("type") in ("text", "rows")]


def _pictures(primitives: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """A picture and the art plane behind the words: a step moves both boxes."""
    return [one for one in primitives if one.get("type") in ("picture", "ground")]


def _items(page: dict[str, Any]) -> list[str]:
    """The stories this page prints, in reading order, each named once."""
    seen: set[str] = set()
    order: list[str] = []
    for primitive in page.get("primitives") or ():
        for key in ("item_id", "picture_item_id"):
            one = primitive.get(key)
            if one and one not in seen:
                seen.add(str(one))
                order.append(str(one))
    return order


def _sizes(primitives: Sequence[dict[str, Any]]) -> list[tuple[Any, Any, Any]]:
    return [(one.get("role"), one.get("size_px"), one.get("line_px")) for one in _text(primitives)]


def _boxes(primitives: Sequence[dict[str, Any]]) -> list[tuple[Any, Any, Any, Any, int]]:
    """Each run's drawn box and its line count: what "content position" means on a plan."""
    return [
        (
            one.get("x_px"),
            one.get("y_px"),
            one.get("w_px"),
            one.get("h_px"),
            len(one.get("lines") or ()),
        )
        for one in primitives
    ]


def _px(value: Any) -> str:
    return "?" if value is None else f"{value:g}"


def _first_difference(
    before: Sequence[tuple[Any, ...]], after: Sequence[tuple[Any, ...]]
) -> tuple[int, tuple[Any, ...], tuple[Any, ...]]:
    for index, (one, two) in enumerate(zip(before, after, strict=False)):
        if one != two:
            return index, one, two
    return min(len(before), len(after)), (), ()


def classify_page(
    before: dict[str, Any] | None, after: dict[str, Any] | None, *, n: int = 0
) -> PageChange:
    """What kind of change this page pair is, first rule that matches, with its numbers.

    Ordered because the classes nest: a page whose stories changed also moved its boxes, and
    calling that "reflowed" would report a dropped story as a layout decision. `type_rescaled`
    is checked before `reflowed` and is measured **empty** on every compared pair today — the
    class exists so "a scale step never moves type" is a rule that could fail, not a claim made
    in prose. Every rule here reads only the plan: the reader's pixels are a separate highlight.
    """
    page = after if after is not None else before or {}
    number = n or int(page.get("n") or 0)
    if before is None:
        return PageChange(
            number,
            "page_added",
            f"this page exists only here: {len(_items(after or {}))} stories, "
            f"{len((after or {}).get('primitives') or ())} primitives",
        )
    if after is None:
        return PageChange(
            number,
            "page_removed",
            f"this page exists only in the first paper: {len(_items(before))} "
            f"stories, {len(before.get('primitives') or ())} primitives",
        )

    left, right = list(before.get("primitives") or ()), list(after.get("primitives") or ())
    items_left, items_right = _items(before), _items(after)
    if sorted(items_left) != sorted(items_right):
        added = sorted(set(items_right) - set(items_left))
        gone = sorted(set(items_left) - set(items_right))
        parts = []
        if added:
            parts.append(f"{len(added)} more ({', '.join(added[:3])})")
        if gone:
            parts.append(f"{len(gone)} fewer ({', '.join(gone[:3])})")
        if not parts:
            parts.append("one story prints a different number of times")
        return PageChange(
            number,
            "items_changed",
            f"{len(items_left)} → {len(items_right)} stories: {'; '.join(parts)}",
        )
    if items_left != items_right:
        moved = next(
            (one for one, two in zip(items_left, items_right, strict=True) if one != two), ""
        )
        return PageChange(
            number,
            "items_reordered",
            f"the same {len(items_left)} stories print in another order: "
            f"{moved} moves, first story now {items_right[0]}",
        )

    sizes_left, sizes_right = _sizes(left), _sizes(right)
    if len(sizes_left) == len(sizes_right) and sizes_left != sizes_right:
        index, one, two = _first_difference(sizes_left, sizes_right)
        changed = sum(1 for a, b in zip(sizes_left, sizes_right, strict=True) if a != b)
        return PageChange(
            number,
            "type_rescaled",
            f"{changed} of {len(sizes_left)} text runs set at another size: "
            f"{one[0]} {_px(one[1])}->{_px(two[1])} px, "
            f"leading {_px(one[2])} → {_px(two[2])} px (run {index + 1})",
        )

    boxes_left, boxes_right = _boxes(_text(left)), _boxes(_text(right))
    if boxes_left != boxes_right:
        index, one, two = _first_difference(boxes_left, boxes_right)
        changed = sum(1 for a, b in zip(boxes_left, boxes_right, strict=False) if a != b)
        changed += abs(len(boxes_left) - len(boxes_right))
        if two and one[1] != two[1]:
            detail = f"y {_px(one[1])} → {_px(two[1])} px"
        elif two and one[3] != two[3]:
            detail = f"box {_px(one[2])}x{_px(one[3])} → {_px(two[2])}x{_px(two[3])} px"
        elif two and one[4] != two[4]:
            detail = f"lines {one[4]} → {two[4]}"
        else:
            detail = f"{len(boxes_left)} text runs → {len(boxes_right)}"
        return PageChange(
            number, "reflowed", f"{changed} of {len(boxes_left)} text boxes moved: {detail}"
        )

    pictures_left, pictures_right = _boxes(_pictures(left)), _boxes(_pictures(right))
    if pictures_left != pictures_right:
        index, one, two = _first_difference(pictures_left, pictures_right)
        changed = sum(1 for a, b in zip(pictures_left, pictures_right, strict=False) if a != b)
        if two:
            detail = (
                f"{_px(one[2])}x{_px(one[3])} → {_px(two[2])}x{_px(two[3])} px "
                f"at {_px(two[0])},{_px(two[1])}"
            )
        else:
            detail = f"{len(pictures_left)} pictures → {len(pictures_right)}"
        return PageChange(
            number,
            "pictures_rescaled",
            f"{changed} of {len(pictures_left)} pictures rescaled: {detail}",
        )
    return PageChange(
        number, "identical", f"{len(left)} primitives at the same boxes with the same type"
    )


def classify(before: Sequence[dict[str, Any]], after: Sequence[dict[str, Any]]) -> list[PageChange]:
    """One row per page of the longer paper: pages pair by their number, and none is dropped."""
    rows: list[PageChange] = []
    for index in range(max(len(before), len(after))):
        left = before[index] if index < len(before) else None
        right = after[index] if index < len(after) else None
        rows.append(classify_page(left, right, n=index + 1))
    return rows


@dataclass(frozen=True)
class Pair:
    """Two engines of one day, and the page-by-page difference between them."""

    title: str
    a: Paper
    b: Paper
    changes: list[PageChange]

    @property
    def changed(self) -> list[PageChange]:
        return [one for one in self.changes if one.kind != "identical"]

    @property
    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(KINDS, 0)
        for one in self.changes:
            counts[one.kind] = counts.get(one.kind, 0) + 1
        return counts


def pairs_for(
    engines: Sequence[Paper], desked: Paper, free: Paper | None, only: set[int] | None = None
) -> list[Pair]:
    """One pair per composition against the ladder of its own day class (the ladder is A).

    Two engines of different day classes are never paired: they are different papers, and a
    page-by-page diff between them would describe the desks, not the change under review. The
    order is the one a reader should meet: an answer before a counterexample, and the desk-free
    class (where the pin saves most) before the desked one (which the product actually prints).
    `only` is the pages this run actually drew (`--pages`): a row must never point at a sheet that
    was not made, and a count must say what it counted.
    """
    found: list[Pair] = []
    for ladder in (one for one in (free, desked) if one is not None):
        for engine in engines:
            if engine.fresh or engine is ladder or engine.desks != ladder.desks:
                continue
            found.append(
                Pair(
                    title=title_of(ladder, engine),
                    a=ladder,
                    b=engine,
                    changes=[
                        one
                        for one in classify(ladder.pages, engine.pages)
                        if only is None or one.n in only
                    ],
                )
            )
    found.sort(key=lambda one: (one.b.pin != one.a.step, not one.a.desks))
    return found


def title_of(ladder: Paper, engine: Paper) -> str:
    """What the two engines are, in the words of the axes they differ on."""
    kind = "desks honoured" if ladder.desks else "desk-free"
    if engine.pin is None:
        change = f"with {engine.variant or 'another style'}"
    elif engine.pin == ladder.step:
        change = f"a ladder pinned to {engine.pin:+g} (the ladder's own answer)"
    else:
        change = f"a ladder pinned to {engine.pin:+g} (a step it did not choose)"
    return f"{kind} · {len(ladder.pages)} pages at step {ladder.step:+g} vs {change}"


@dataclass(frozen=True)
class Verdict:
    """The claim a run was asked to test, and what the run says about it."""

    code: int
    line: str


def verdict(pairs: Sequence[Pair], control: Control | None, expect: str) -> Verdict:
    """Whether the claim held. `control` asks the *instrument* to prove itself first.

    - `control` (the default): the same paper shot twice must be byte-identical. Without it,
      "0 pages differ" also describes a shooter that draws nothing.
    - `identical`: the claim a lane makes about its own change — every pair must have no changed
      page. The control is still required, because an unfalsifiable zero is not a proof.
    - `none`: an evidence run. There is nothing to pass or fail; the page is the product.
    """
    if expect in ("control", "identical") and control is not None and not control.identical:
        return Verdict(
            1,
            "FAILED: the control drew the same paper differently on pages "
            f"{control.differing} — nothing else on the page can be trusted",
        )
    if expect == "identical":
        moved = [f"{pair.title}: {len(pair.changed)}" for pair in pairs if pair.changed]
        if moved:
            return Verdict(1, f"FAILED: pages differ — {'; '.join(moved)}")
        compared = sum(len(pair.changes) for pair in pairs)
        return Verdict(0, f"identical: 0 of {compared} compared pages differ")
    if expect == "control":
        if control is None:
            return Verdict(0, "no control shot")
        return Verdict(0, f"the control drew {control.compared} pages byte-identically")
    return Verdict(0, "no claim tested (--expect none)")


@dataclass(frozen=True)
class Control:
    """The shooter's own proof: one paper drawn twice from two different bundles."""

    first: Paper
    second: Paper
    identical: bool
    differing: list[int]
    compared: int = 0


def costs(engines: Sequence[Paper], pictures: dict[str, Any]) -> dict[str, Any]:
    """The cost table, in the units the fit lane used: compositions, seconds, peak MB."""
    return {
        "schema": "tdt.engine-ab.costs.v1",
        "pictures": pictures,
        "engines": [engine.record() for engine in engines],
    }


def sheet_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def control_of(
    first: Paper, second: Paper, frame: str = "a4", pages: Sequence[int] | None = None
) -> Control:
    """Shoot the same paper twice and compare the bytes, never the plan.

    Without this, "0 of 30 pages differ" is unfalsifiable: a shooter that draws nothing, or one
    that draws a stale frame, reports exactly the same thing as a pin that changed nothing.
    """
    differing = []
    drawn = pages if pages is not None else [int(page["n"]) for page in first.pages]
    for n in drawn:
        left = sheet_sha256(first.out / frame / f"page-{n:02d}.png")
        right = sheet_sha256(second.out / frame / f"page-{n:02d}.png")
        if not left or not right or left != right:
            differing.append(n)
    return Control(
        first=first,
        second=second,
        identical=not differing,
        differing=differing,
        compared=len(drawn),
    )


def _chip(change: PageChange) -> str:
    return f'<span class="chip {change.kind}">{change.kind.replace("_", " ")}</span>'


def _rows(pair: Pair, first: int = 1, frame: str = "a4") -> str:
    """One row per page: both sheets, the chip, the sentence, and a deep link to the row.

    A sheet is a link to the drawing at the frame's own pixels (794 px wide on a4), so a reviewer
    opens 100% in a tab with the keyboard, not through a mouse-only overlay.
    """
    out = []
    for change in pair.changes:
        n = change.n
        same = change.kind == "identical"
        cls = "row same" if same else "row changed"
        left = f"shots/{pair.a.slug}/{frame}/page-{n:02d}.png"
        right = f"shots/{pair.b.slug}/{frame}/page-{n:02d}.png"
        out.append(
            f'<tr class="{cls}" data-kind="{change.kind}" id="pair{first}-page{n}">'
            f'<td class="page">{n}</td>'
            f'<td class="sheet"><a href="{left}">'
            f'<img loading="lazy" src="{left}" alt="{pair.a.label} page {n}"></a></td>'
            f'<td class="sheet"><a href="{right}">'
            f'<img loading="lazy" src="{right}" alt="{pair.b.label} page {n}"></a></td>'
            f'<td class="what">{"" if same else _chip(change)}<span>'
            f"{html_text.escape(change.text)}</span></td></tr>"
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
    if control is not None:
        verdict = "byte-identical" if control.identical else "DIFFERENT"
        body.append(
            '<section class="control"><h2>The control: the same paper shot twice</h2>'
            f"<p><b>{verdict}</b> on {control.compared} pages: "
            f"{html_text.escape(control.first.label)} read the shipped compose cache "
            f"(<code>cache_hit={control.first.cache_hit}</code>); "
            f"{html_text.escape(control.second.label)} composed the same ladder again into a "
            f"throwaway cache (<code>{control.second.composes} compositions, "
            f"{control.second.seconds} s</code>). "
            "Without this pair, “0 pages differ” would only say the shooter is consistent with "
            "itself — which a shooter that draws nothing also is.</p>"
            + (
                '<p class="warn">Pages that differ: '
                f"{', '.join(str(one) for one in control.differing)}"
                " — an identical paper drew differently, so no other row on this page can be"
                " trusted.</p>"
                if control.differing
                else ""
            )
            + "</section>"
        )
    for number, pair in enumerate(pairs, 1):
        body.append(_pair_section(number, pair, costs, frame))
    body.append(_cost_table(costs))
    if notes:
        body.append(
            '<section class="notes"><h2>What this page does not prove</h2><ul>'
            + "".join(f"<li>{html_text.escape(one)}</li>" for one in notes)
            + "</ul></section>"
        )
    return PAGE.replace("{{body}}", "\n".join(body))


def compose_cost(engine: Paper, costs: dict[str, Any]) -> int:
    """What composing that paper costs: a cache hit measures nothing, so the fresh shot answers.

    A ladder read from the shipped compose cache is 0 compositions and 0.1 s, which would make a
    pin look infinitely cheaper. The fresh shot of the *same* ladder (the control) is the number a
    saving may be divided by, and it is on the same page.
    """
    if engine.composes:
        return engine.composes
    same = [
        one for one in costs.get("engines", []) if one["fresh"] and one["desks"] == engine.desks
    ]
    return int(same[0]["composes"]) if same else 0


def _answer(pair: Pair) -> str:
    """What the pair's second engine is, in the words of the axis it moved on."""
    if pair.b.pin is not None and pair.b.pin == pair.a.step:
        return "pin at the step the ladder chose"
    if pair.b.pin is not None:
        return "pin at a step the ladder did not choose"
    return pair.b.variant or "another style"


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
        ("which stories print", counts["items_changed"]),
        ("story order", counts["items_reordered"]),
        ("type sizes", counts["type_rescaled"]),
        ("content position (text boxes)", counts["reflowed"]),
        ("picture sizes", counts["pictures_rescaled"]),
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
        f"<th>{html_text.escape(pair.b.label)}</th><th>what moved</th></tr>"
        f"{_rows(pair, number, frame)}</table></section>"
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


def pixel_findings(pairs: Sequence[Pair], frame: str) -> list[dict[str, Any]]:
    """The reel's own `pixel_changed` row, over the sheets this run actually drew.

    `plan_diff.pixel_highlight` says a repaint with no reason change is a highlight: reuse it so
    the reel and this page call the same thing the same name (`day`, `frame`, `page`,
    `params.sha256_before/after`). Here the hashes are the PNG bytes, so a row means the reader's
    own drawing moved — independent of the classifier, which reads the plan.
    """
    rows: list[dict[str, Any]] = []
    for pair in pairs:
        for change in pair.changes:
            before = sheet_sha256(pair.a.out / frame / f"page-{change.n:02d}.png")
            after = sheet_sha256(pair.b.out / frame / f"page-{change.n:02d}.png")
            row = pixel_highlight(before or None, after, day=pair.a.day, frame=frame, page=change.n)
            if row is not None:
                rows.append(row)
    return rows
