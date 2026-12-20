"""What the two engines actually did to the pages: the classifier, the counts, the artefact.

`engine_ab.py` composes one day twice and draws every page; this module says *what changed* on
each page, in an ordered taxonomy, and writes the one HTML page the owner reads. It is deliberately
pure where it can be: `classify` and `index_html` take plan dicts and engine records, never a
composer, so a row's claim is testable without a 45-second composition.

Two independent readings of a pair, never one:

- **the plan** (`classify`) — which parameter moved, with its numbers, so "30 pages differ" becomes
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
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Protocol

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REEL = ROOT / "scripts" / "edition_reel"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

import engine_ab_identity  # noqa: E402  # pyrefly: ignore[missing-import]
from engine_ab_identity import PageChange  # noqa: E402  # pyrefly: ignore[missing-import]
from engine_ab_space import (  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
    Space,
    spaces,
)
from plan_diff import pixel_highlight  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

#: The classifier's vocabulary, ordered as its rules run (first match wins). Every kind is a
#: statement a reader can check on the row: no kind means "something moved" and none "differs".
KINDS = (
    "page_added",
    "page_removed",
    "page_moved",
    "page_ambiguous",
    "items_changed",
    "items_reordered",
    "type_rescaled",
    "reflowed",
    "pictures_rescaled",
    "figures_repriced",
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


def _figures(page: dict[str, Any]) -> list[tuple[str, Any]]:
    """Every figure a page prints, in order: each line's words and each number's value.

    This is the class the reader's own bytes taught us. A scale step does not scale type, but it
    reprices the preview words (`flow/settle/settlement.py:32`), so `22½ min` reads `22 min` — the
    glyphs, their widths and the number behind them all move while every box and every type size
    stays put. Measured: 4 of the 7 pages that differ on the reader's own paper are this and
    nothing else, and without this rule the classifier called them identical.
    """
    found: list[tuple[str, Any]] = []
    for primitive in page.get("primitives") or ():
        for line in primitive.get("lines") or ():
            found.append(("words", line.get("text")))
        for number in primitive.get("numbers") or ():
            found.append(("number", number.get("value")))
    return found


def _short(value: Any, limit: int = 44) -> str:
    text = str(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _px(value: Any) -> str:
    return "?" if value is None else f"{value:g}"


def _first_difference(
    before: Sequence[tuple[Any, ...]], after: Sequence[tuple[Any, ...]]
) -> tuple[int, tuple[Any, ...], tuple[Any, ...]]:
    for index, (one, two) in enumerate(zip(before, after, strict=False)):
        if one != two:
            return index, one, two
    return min(len(before), len(after)), (), ()


def _classify_page(
    before: dict[str, Any] | None, after: dict[str, Any] | None, *, n: int = 0
) -> PageChange:
    """What kind of change this page pair is, first rule that matches, with its numbers.

    Ordered because the classes nest: a page whose stories changed also moved its boxes, and
    calling that "reflowed" would report a dropped story as a layout decision. Every rule but the
    last reads the plan; the reader's own PNG bytes are the independent check (`pixel_findings`),
    and they are what taught this classifier its blind spot: four pages whose only change was a
    repriced reading-time figure (`figures_repriced`) compared equal on boxes and type.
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
        if one[0] != two[0]:
            # A different run in that position is a *form* change: a heading replaced a paragraph.
            # "body 18 → 24 px" would read as one run rescaling, which is not what happened.
            detail = (
                f"run {index + 1} is now {two[0]} {_px(two[1])} px (was {one[0]} {_px(one[1])} px)"
            )
        else:
            detail = f"{one[0]} {_px(one[1])} → {_px(two[1])} px (run {index + 1})"
        return PageChange(
            number,
            "type_rescaled",
            f"{changed} of {len(sizes_left)} text runs set differently: {detail}, "
            f"leading {_px(one[2])} → {_px(two[2])} px",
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
    figures_left, figures_right = _figures(before), _figures(after)
    if figures_left != figures_right:
        index, one, two = _first_difference(figures_left, figures_right)
        changed = sum(1 for a, b in zip(figures_left, figures_right, strict=False) if a != b) + abs(
            len(figures_left) - len(figures_right)
        )
        return PageChange(
            number,
            "figures_repriced",
            f"{changed} of {len(figures_left)} printed figures changed: "
            f"“{_short(one[-1] if one else '')}” → “{_short(two[-1] if two else '')}”",
        )
    return PageChange(
        number,
        "identical",
        f"{len(left)} primitives at the same boxes with the same type and the same figures",
    )


def classify_page(
    before: dict[str, Any] | None, after: dict[str, Any] | None, *, n: int = 0
) -> PageChange:
    row = _classify_page(before, after, n=n)
    if before is None:
        return replace(row, a_n=None, b_n=row.n)
    if after is None:
        return replace(row, a_n=row.n, b_n=None)
    return replace(row, a_n=row.n, b_n=row.n)


def classify(before: Sequence[dict[str, Any]], after: Sequence[dict[str, Any]]) -> list[PageChange]:
    """One row per page of the longer paper: pages pair by their number, and none is dropped."""
    rows: list[PageChange] = []
    for index in range(max(len(before), len(after))):
        left = before[index] if index < len(before) else None
        right = after[index] if index < len(after) else None
        rows.append(classify_page(left, right, n=index + 1))
    return rows


def classify_identity(
    before: Sequence[dict[str, Any]], after: Sequence[dict[str, Any]]
) -> list[PageChange]:
    return engine_ab_identity.classify_identity(before, after, classify_page)


@dataclass(frozen=True)
class Pair:
    """Two engines of one day, and the page-by-page difference between them."""

    title: str
    a: Paper
    b: Paper
    changes: list[PageChange]

    @property
    def moved(self) -> list[PageChange]:
        return [one for one in self.changes if one.kind == "page_moved"]

    @property
    def changed(self) -> list[PageChange]:
        return [one for one in self.changes if one.kind not in ("identical", "page_moved")]

    @property
    def pages_differ(self) -> int:
        """The count a cost claim must carry: a saving on pages that also moved is not one."""
        return len(self.changed)

    @property
    def space(self) -> dict[str, dict[str, int]]:
        """What the pair's two papers spend on room, so the row never states slack alone."""
        found = [one.space for one in self.changes]
        return {side: _spent(found, index) for index, side in enumerate(("a", "b"))}

    @property
    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(KINDS, 0)
        for one in self.changes:
            counts[one.kind] = counts.get(one.kind, 0) + 1
        return counts


def _spent(found: Sequence[tuple[Space | None, Space | None]], side: int) -> dict[str, int]:
    """One paper's three numbers, summed over the pages: foot and air add, the hole is a max."""
    mine = [space[side] for space in found if space[side] is not None]
    return {
        "foot_px": sum(one.foot_px for one in mine),
        "air_px": sum(one.air_px for one in mine),
        "hole_px": max((one.hole_px for one in mine), default=0),
    }


def pairs_for(
    engines: Sequence[Paper],
    desked: Paper,
    free: Paper | None,
    only: set[int] | None = None,
    match: str = "identity",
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
            left = spaces(getattr(ladder, "plan", {}) or {})
            right = spaces(getattr(engine, "plan", {}) or {})
            if match not in ("identity", "exact"):
                raise ValueError(f"engine_ab_index: unknown page matching {match!r}")
            rows = (
                classify_identity(ladder.pages, engine.pages)
                if match == "identity"
                else classify(ladder.pages, engine.pages)
            )
            changes = []
            for one in rows:
                if only is not None:
                    if one.a_n is not None and one.a_n not in only:
                        continue
                    if one.b_n is not None and one.b_n not in only:
                        continue
                changes.append(
                    replace(
                        one,
                        space=(
                            left.get(one.a_n) if one.a_n is not None else None,
                            right.get(one.b_n) if one.b_n is not None else None,
                        ),
                    )
                )
            found.append(Pair(title=title_of(ladder, engine), a=ladder, b=engine, changes=changes))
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


def verdict(pairs: Sequence[Pair], controls: Sequence[Control], expect: str) -> Verdict:
    """Whether the claim held. The controls ask the *instrument* to prove itself first.

    - `control` (the default): every paper shot twice must be byte-identical. Without it,
      "0 pages differ" also describes a shooter that draws nothing.
    - `identical`: the claim a lane makes about its own change — every pair must have no changed
      page. The controls are still required, because an unfalsifiable zero is not a proof.
    - `none`: an evidence run. There is nothing to pass or fail; the page is the product.
    """
    broken = [one for one in controls if not one.identical]
    if expect in ("control", "identical") and broken:
        return Verdict(
            1,
            "FAILED: the control drew the same paper differently on pages "
            f"{[one.differing for one in broken]} — nothing else on the page can be trusted",
        )
    if expect == "identical":
        moved = [f"{pair.title}: {len(pair.changed)}" for pair in pairs if pair.changed]
        if moved:
            return Verdict(1, f"FAILED: pages differ — {'; '.join(moved)}")
        compared = sum(len(pair.changes) for pair in pairs)
        moved = sum(len(pair.moved) for pair in pairs)
        suffix = (
            f" ({moved} page-number shift{'s' if moved != 1 else ''} diagnostic)" if moved else ""
        )
        return Verdict(0, f"identical: 0 of {compared} compared pages differ{suffix}")
    if expect == "control":
        if not controls:
            return Verdict(0, "no control shot")
        drawn = ", ".join(f"{one.compared} pages" for one in controls)
        return Verdict(0, f"the {len(controls)} control(s) drew {drawn} byte-identically")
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


def day_class(engine: Paper) -> str:
    """Which of the day's two papers an engine composed, in one phrase."""
    return "desks honoured" if engine.desks else "desk-free"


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
            if change.kind in ("page_moved", "page_ambiguous"):
                continue
            if change.a_n is None or change.b_n is None:
                continue
            before = sheet_sha256(pair.a.out / frame / f"page-{change.a_n:02d}.png")
            after = sheet_sha256(pair.b.out / frame / f"page-{change.b_n:02d}.png")
            row = pixel_highlight(
                before or None, after, day=pair.a.day, frame=frame, page=change.b_n
            )
            if row is not None:
                rows.append(row)
    return rows
