"""A procedural Spread whose page size, type scale and moves are all data.

The four visions are hand-authored pages. This module is the generator that turns material
into pages of the Spread voice, and the reason it is worth building is that every layer
below the *plan* is replaceable without rebuilding anything:

    material ──► planner ──► plan (JSON) ──► renderer ──► sheet
                   │                          │
                   └── roles, moves, reasons  └── format: size, margin, type scale

- **The plan is the contract.** A plan is data: page kind, item, moves with relative
  parameters, and structured reasons. The workbench renders it to HTML today; the reader
  will render the same plan to DOM. Neither owns the plan.
- **The format is data.** `Format` holds the sheet width, height, margin, body size and
  column rules. A plan carries *scale* factors, not pixels, so the same plan resolves to
  A4, a pocket page or a phone screen; only the fit pass runs again. No engine is
  replaced when the page stops being A4.
- **The voice is data.** `Tokens` derives from the format by ratios (`DISPLAY = 0.091 x
  width`), and a move is a small object with a fitness condition and a renderer. Fine-tuning
  is editing a ratio, a move's parameters, or a planner rule — one place each.
- **The material is read first.** `profile()` records what a story can support, independently
  of any page. A move is admitted only when the material satisfies it.

Usage::

    PYTHONPATH=backend:scripts uv run python -m composition_workbench.plan \\
        --scenario harness-local/corpus/ten-story.scenario.json \\
        --aspects harness-local/review/image-aspects.json \\
        --format a4 --fixture frozen --measure \\
        --out harness-local/review/plan-a4.html --plan harness-local/review/plan.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from composition_workbench.directions import Item, load_scenario
from composition_workbench.visions import (
    ASPECTS,
    BASE_CSS,
    PIC_CSS,
    _alt,
    _caption,
    _deck,
    _esc,
    _flow,
    _images,
    _paragraphs,
    _pick,
    _title,
    display_lines,
    load_aspects,
    spans_note,
)

# ---------------------------------------------------------------------- format

@dataclass(frozen=True)
class Format:
    """A page shape: the only place absolute pixels are allowed.

    Everything else in this module is expressed as a ratio of the sheet or of the body
    size, so a new format is a new instance, not a new renderer.
    """

    name: str
    width: int
    height: int
    margin: int
    base_pt: float = 15
    max_columns: int = 3
    min_col: int = 150
    body_leading: float = 1.5
    display_scale: float = 0.091
    display_leading: float = 0.84
    field_scale: float = 0.05
    plate_cap_ratio: float = 0.38
    strip_gap: int = 16
    foot_pad: int = 44

    @property
    def measure(self) -> int:
        return self.width - 2 * self.margin

    @property
    def columns(self) -> int:
        return max(1, min(self.max_columns, self.measure // self.min_col))

    @property
    def display_pt(self) -> int:
        return round(self.width * self.display_scale)

    @property
    def field_pt(self) -> int:
        return round(self.width * self.field_scale)

    @property
    def plate_cap(self) -> int:
        return round(self.height * self.plate_cap_ratio)

    def css_vars(self) -> str:
        return (
            f":root{{--w:{self.width}px;--h:{self.height}px;--margin:{self.margin}px;"
            f"--body:{self.base_pt}px;--body-lh:{self.body_leading};"
            f"--display:{self.display_pt}px;--display-lh:{self.display_leading};"
            f"--field:{self.field_pt}px;--plate-cap:{self.plate_cap}px;"
            f"--gap:{self.strip_gap}px;--foot-pad:{self.foot_pad}px}}"
        )


FORMATS: dict[str, Format] = {
    "a4": Format("a4", 794, 1123, 40),
    "pocket": Format("pocket", 560, 794, 28, base_pt=13, max_columns=2, min_col=160),
    "phone": Format("phone", 390, 844, 18, base_pt=16, max_columns=1, min_col=300),
}


# ------------------------------------------------------------------- material

@dataclass(frozen=True)
class Profile:
    item_id: str
    title: str
    blocks: int
    pictures: int
    landscape: int
    words: int
    has_deck: bool
    shape: str  # single | digest | quiet

    @property
    def can_plate(self) -> bool:
        return self.landscape >= 1

    @property
    def can_strip(self) -> bool:
        return self.pictures >= 2

    @property
    def can_turn(self) -> bool:
        return self.words >= 180


def profile(item: Item) -> Profile:
    body = list(item.body)
    pictures = [b for b in body if b.get("kind") == "image"]
    landscape = sum(
        1 for b in pictures if 1.2 <= ASPECTS.get(str(b.get("url")), 1.4) <= 2.6
    )
    words = sum(len(str(b.get("text") or "").split()) for b in body)
    lists = sum(1 for b in body if b.get("kind") == "list")
    shape = "quiet" if not pictures and words < 400 else "single"
    if lists >= 2 and words < 900:
        shape = "digest"
    return Profile(
        item_id=item.id,
        title=_title(item),
        blocks=len(_flow(item)),
        pictures=len(pictures),
        landscape=landscape,
        words=words,
        has_deck=bool(_deck(item)),
        shape=shape,
    )


# ---------------------------------------------------------------------- moves

@dataclass(frozen=True)
class MoveSpec:
    kind: str
    params: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Move:
    """A gesture with a fitness condition, a renderer, and a relative cost."""

    kind: str
    fits: Callable[[Profile], bool]
    render: Callable[[Item, dict, Format, set[str]], str]
    costs: float = 1.0


def _picture(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    images = _images(item)
    index = _pick(item, 0, landscape=True, used=used)
    if index is None:
        index = _pick(item, 0, used=used)
    if index is None:
        return ""
    used.add(images[index])
    cap = round(fmt.plate_cap * float(params.get("cap", 1.0)))
    aspect = ASPECTS.get(images[index], 1.4)
    width = "100%" if aspect >= fmt.measure / cap else f"{round(cap * aspect)}px"
    return (
        f'<img style="width:{width}" src="{_esc(images[index])}" '
        f'alt="{_esc(_alt(item, index))}">'
        f'<figcaption><span class="pl-fig">Fig. {index + 1}</span>'
        f"{_esc(_caption(item, index))}</figcaption>"
    )


def _plate(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    inner = _picture(item, params, fmt, used)
    return f'<figure class="pl-plate">{inner}</figure>' if inner else ""


def _display(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    size = round(fmt.display_pt * float(params.get("scale", 1.0)))
    per_line = int(params.get("per_line", 17))
    lines = display_lines(_title(item), per_line=per_line)
    return f'<h1 class="pl-display" style="font-size:{size}px">{lines}</h1>'


def _columns(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    start = int(params.get("start", 0))
    count = int(params.get("count", 4))
    cols = int(params.get("cols", fmt.columns))
    paras = _paragraphs(item, count, offset=start)
    if not paras:
        return ""
    # A measure needs paragraphs to fill it: one paragraph does not become three columns.
    cols = max(1, min(cols, len(paras)))
    body = "".join(f"<p>{_esc(t)}</p>" for t in paras)
    style = f' style="column-count:{cols}"' if cols > 1 else ""
    return f'<div class="pl-columns"{style}>{body}</div>'


def _turn(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    quote = next(
        (str(b.get("text") or "").strip() for _, b in _flow(item) if b.get("kind") == "quote"),
        "",
    )
    if not quote:
        offset = int(params.get("offset", 3))
        quote = (_paragraphs(item, 1, offset=offset) or [""])[0]
    if not quote:
        return ""
    quote = quote if len(quote) < 190 else quote[:180].rsplit(" ", 1)[0] + "…"
    return (
        f'<div class="pl-turn"><blockquote>{_esc(quote)}</blockquote>'
        "<cite>One sentence, set on its own page</cite></div>"
    )


def _strip(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    images = _images(item)
    wanted = int(params.get("count", 2))
    chosen: list[int] = []
    for want in range(wanted):
        index = _pick(item, want, used=used)
        if index is None:
            break
        used.add(images[index])
        chosen.append(index)
    if not chosen:
        return ""
    height = round(fmt.plate_cap * float(params.get("cap", 1.0)))
    widths = [round(height * ASPECTS.get(images[i], 1.4)) for i in chosen]
    total = sum(widths)
    if total > fmt.measure:
        height = round(height * fmt.measure / total)
        widths = [round(height * ASPECTS.get(images[i], 1.4)) for i in chosen]
    cells = "".join(
        f'<figure class="pl-stripfig" style="width:{w}px">'
        f'<img style="width:100%;height:{height}px" src="{_esc(images[i])}" '
        f'alt="{_esc(_alt(item, i))}">'
        f'<figcaption><span class="pl-fig">Fig. {i + 1}</span>'
        f"{_esc(_caption(item, i))}</figcaption></figure>"
        for i, w in zip(chosen, widths, strict=True)
    )
    return f'<div class="pl-strip" style="gap:{fmt.strip_gap}px">{cells}</div>'


def _note(item: Item, params: dict, fmt: Format, used: set[str]) -> str:
    return ""


MOVES: dict[str, Move] = {
    "plate": Move("plate", lambda p: p.can_plate, _plate, costs=4),
    "display": Move("display", lambda p: True, _display, costs=1),
    "columns": Move("columns", lambda p: p.blocks >= 2, _columns, costs=3),
    "turn": Move("turn", lambda p: p.can_turn, _turn, costs=2),
    "strip": Move("strip", lambda p: p.can_strip, _strip, costs=2),
    "note": Move("note", lambda p: True, _note, costs=0),
}


# -------------------------------------------------------------------- planner

@dataclass
class PagePlan:
    folio: str
    page: str
    item_id: str | None
    moves: list[MoveSpec]
    note: str
    reasons: list[dict]


@dataclass
class Plan:
    edition: str
    voice: str
    format: str
    pages: list[PagePlan]
    notes: list[str] = field(default_factory=list)


def plan_edition(
    items: list[Item], edition_id: str = "edition", fmt: Format = FORMATS["a4"]
) -> Plan:
    """Assign roles and choose moves. The plan stores scales, never pixels."""
    profiles = {item.id: profile(item) for item in items}
    order = sorted(
        items,
        key=lambda item: (profiles[item.id].shape != "single", -profiles[item.id].words),
    )
    opening = next((item for item in order if profiles[item.id].can_plate), order[0])
    rest = [item for item in order if item.id != opening.id]
    plates = next((item for item in rest if profiles[item.id].can_strip), None)
    close = next(
        (item for item in reversed(order) if profiles[item.id].shape == "quiet"),
        rest[-1] if rest else None,
    )

    pages: list[PagePlan] = [
        PagePlan(
            "1",
            "opening",
            opening.id,
            [
                MoveSpec("plate", {"cap": 1.0}),
                MoveSpec("display", {"scale": 1.0}),
                MoveSpec("columns", {"start": 0, "count": 4}),
            ],
            "",
            [
                {"kind": "page", "code": "opening-longest-read",
                 "params": {"blocks": profiles[opening.id].blocks}},
                {"kind": "move", "code": "plate-full-measure",
                 "params": {"pictures": profiles[opening.id].pictures}},
            ],
        ),
        PagePlan(
            "2",
            "continuation",
            opening.id,
            [
                MoveSpec("display", {"scale": 0.72, "per_line": 22}),
                MoveSpec("columns", {"start": 4, "count": 6}),
                MoveSpec("turn", {"offset": 3}),
            ],
            "",
            [
                {"kind": "page", "code": "continuation-same-item",
                 "params": {"from_block": 4}},
                {"kind": "page", "code": "turn-one-per-edition",
                 "params": {"gesture": "colour-field"}},
            ],
        ),
    ]
    if plates is not None:
        pages.append(
            PagePlan(
                "3",
                "plates",
                plates.id,
                [
                    MoveSpec("display", {"scale": 0.6, "per_line": 26}),
                    MoveSpec("strip", {"count": 2, "cap": 0.8}),
                    MoveSpec("columns", {"start": 1, "count": 4}),
                ],
                "",
                [
                    {"kind": "page", "code": "plates-most-pictured",
                     "params": {"pictures": profiles[plates.id].pictures}},
                ],
            )
        )
    pages.append(
        PagePlan(
            str(len(pages) + 1),
            "remainder",
            None,
            [MoveSpec("remainder", {"items": [item.id for item in items]})],
            "every story in this edition, printed once",
            [{"kind": "page", "code": "remainder-what-did-not-lead",
              "params": {"stories": len(items)}}],
        )
    )
    if close is not None and close.id != opening.id:
        pages.append(
            PagePlan(
                str(len(pages) + 1),
                "close",
                close.id,
                [
                    MoveSpec("display", {"scale": 0.82, "per_line": 14}),
                    MoveSpec("columns", {"start": 0, "count": 2, "cols": 1}),
                    MoveSpec("plate", {"cap": 0.7}),
                ],
                "",
                [{"kind": "page", "code": "close-spends-remainder",
                  "params": {"blocks": profiles[close.id].blocks}}],
            )
        )
    return Plan(
        edition=edition_id,
        voice="spread",
        format=fmt.name,
        pages=pages,
        notes=[
            "No cover page: deferred by the owner until it can print a contents "
            "list that earns it.",
            "One item per page; a page never borrows a title, quote, picture or caption.",
            "Page size and type scale are format data; the plan stores scales, not pixels.",
        ],
    )


# --------------------------------------------------------------------- render

PAGE_CSS = """
.pl-sheet{width:var(--w);height:var(--h);position:relative;background:#F6F3EC;color:#2B2A1E;
  font-family:Georgia,'Iowan Old Style',serif;overflow:hidden;display:flex;flex-direction:column;
  padding:0 0 var(--foot-pad)}
.pl-run{display:flex;justify-content:space-between;padding:calc(var(--margin)*.5) var(--margin)
  calc(var(--margin)*.25);font:700 9px 'Helvetica Neue',Arial;letter-spacing:.14em;
  text-transform:uppercase;color:#5A1F22}
.pl-display{margin:calc(var(--margin)*.6) var(--margin) 0;line-height:var(--display-lh);
  letter-spacing:-.045em;font-weight:400}
.pl-display em{font-style:italic;color:#5A1F22}
.pl-plate{margin:0}
.pl-plate img{display:block;max-width:100%;height:auto}
.pl-plate figcaption,.pl-stripfig figcaption{padding:8px var(--margin) 0;
  font:400 9.5px 'Helvetica Neue',Arial;letter-spacing:.1em;text-transform:uppercase;
  color:#6F6A56;display:flex;gap:8px}
.pl-strip{display:flex;align-items:flex-start;margin:calc(var(--margin)*.5) var(--margin) 0}
.pl-stripfig{margin:0;flex:0 0 auto}
.pl-stripfig img{display:block}
.pl-fig{color:#5A1F22;font-weight:700}
.pl-columns{margin:calc(var(--margin)*.45) var(--margin) 0;column-gap:26px;
  font-size:var(--body);line-height:var(--body-lh);text-align:justify;hyphens:auto}
.pl-columns p{margin:0 0 .62em}
.pl-columns p:first-child::first-letter{float:left;font-size:calc(var(--body)*4.6);
  line-height:.7;padding:.08em .08em 0 0;color:#5A1F22}
.pl-turn{background:#B4693F;color:#F6F3EC;padding:16px var(--margin);margin:18px 0 0}
.pl-turn blockquote{margin:0;font-size:var(--field);line-height:.96;letter-spacing:-.035em}
.pl-turn cite{display:block;margin-top:10px;font:700 9px 'Helvetica Neue',Arial;
  letter-spacing:.14em;text-transform:uppercase;font-style:normal}
.pl-remainder{margin:calc(var(--margin)*.45) var(--margin) 0;
  font:400 12px/1.35 'Helvetica Neue',Arial}
.pl-remainder ol{margin:0;padding:0}
.pl-remainder li{display:grid;grid-template-columns:20px 1fr auto;gap:8px;padding:5px 0;
  border-top:1px solid #C9C4B4;list-style:none}
.pl-remainder .n{color:#5A1F22;font-variant-numeric:tabular-nums;font-weight:700}
.pl-remainder .m{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:#6F6A56;
  white-space:nowrap}
.pl-foot{position:absolute;left:0;right:0;bottom:0;border-top:1px solid #2B2A1E;
  padding:10px var(--margin) 14px;display:flex;justify-content:space-between;
  font:400 9px 'Helvetica Neue',Arial;letter-spacing:.14em;text-transform:uppercase}
"""


def render(plan: Plan, items: dict[str, Item], fmt: Format) -> str:
    sheets = []
    for page in plan.pages:
        used: set[str] = set()
        inner = ""
        if page.page == "remainder":
            inner = _remainder(items, fmt)
        elif page.item_id is not None:
            item = items[page.item_id]
            fit = profile(item)
            for move_spec in page.moves:
                move = MOVES[move_spec.kind]
                if move_spec.kind != "note" and not move.fits(fit):
                    continue
                inner += move.render(item, move_spec.params, fmt, used)
        note = page.note
        if page.item_id is not None:
            spans = []
            for move in page.moves:
                if move.kind != "columns":
                    continue
                start = int(move.params.get("start", 0))
                printed = _paragraphs(
                    items[page.item_id], int(move.params.get("count", 0)), offset=start
                )
                spans.append((start, start + len(printed)))
            note = spans_note(items[page.item_id], spans)
        inner = (
            f'<div class="pl-run"><span>Spread</span><span>{_esc(page.page)}</span>'
            f"<span>{_esc(page.folio)}</span></div>"
            + inner
            + f'<div class="pl-foot"><span>{_esc(page.page)}</span>'
            f"<span>{_esc(note)}</span></div>"
        )
        label = _title(items[page.item_id]) if page.item_id else page.page
        sheets.append(
            f'<figure class="sheetframe"><div class="sheet" data-page="{page.folio}" '
            f'style="width:{fmt.width}px;height:{fmt.height}px">'
            f'<div class="pl-sheet">{inner}</div></div>'
            f'<div class="sheetfoot" style="width:{fmt.width}px">'
            f"<span>{_esc(label)}</span><span>{_esc(page.folio)}</span></div></figure>"
        )
    title = f"{plan.edition} · {fmt.name} {fmt.width} by {fmt.height}"
    return (
        '<!doctype html><meta charset="utf-8"><title>Spread plan</title>'
        f"<style>{BASE_CSS}{PIC_CSS}{fmt.css_vars()}{PAGE_CSS}</style>"
        '<body><div class="wrap">'
        '<h1 class="lead">Spread · generated from a plan</h1>'
        f'<p class="statement">{_esc(title)}</p>'
        '<p class="thesis">Each sheet is produced by the planner, not hand-set: the material '
        "chose the page kind, the moves and their parameters, and the fit pass trimmed the "
        "text until the sheet measured clean.</p>"
        '<div class="strip">' + "".join(sheets) + "</div>"
        + "".join(f'<p class="note">{_esc(note)}</p>' for note in plan.notes)
        + "</div></body>"
    )


def _remainder(items: dict[str, Item], fmt: Format) -> str:
    limit = max(4, 10 if fmt.name == "a4" else 6)
    rows = "".join(
        f'<li><span class="n">{index + 1:02d}</span>'
        f"<span>{_esc(_title(item))}</span>"
        f'<span class="m">{len(_flow(item))} blocks · {len(_images(item))} pic</span></li>'
        for index, item in enumerate(list(items.values())[:limit])
    )
    return f'<div class="pl-remainder"><ol>{rows}</ol></div>'


# -------------------------------------------------------------------- fit loop

def fit(
    plan: Plan,
    items: dict[str, Item],
    fmt: Format,
    *,
    out_html: Path,
    rounds: int = 6,
    measure: Callable[[Path], list[dict]] | None = None,
) -> tuple[Plan, list[dict]]:
    """Render, measure, and trim the pages that overrun, until every sheet fits.

    The trim is dull on purpose: a page that spills loses text blocks from its columns, the
    least costly honest cut. A page that will not fit is reported, never clipped.
    """
    report: list[dict] = []
    for _ in range(rounds):
        out_html.write_text(render(plan, items, fmt))
        if measure is None:
            return plan, report
        report = measure(out_html)
        over = [row for row in report if _over(row)]
        if not over:
            return plan, report
        for row in over:
            page = next((p for p in plan.pages if p.folio == str(row.get("page"))), None)
            if page is None:
                continue
            for move in page.moves:
                if move.kind == "columns" and int(move.params.get("count", 0)) > 0:
                    move.params["count"] = int(move.params["count"]) - 1
                    break
    return plan, report


def _over(row: dict) -> bool:
    return bool(
        (row.get("multicolOverflow") or 0)
        or row.get("belowBoundary")
        or row.get("overflowPx")
        or row.get("picturesCroppedByLayout")
        or row.get("picturesWithoutAlt")
    )


def _node_measure(path: Path) -> list[dict]:
    """Measure a rendered plan with the browser pass the studies use."""
    node = shutil.which("node")
    if node is None:  # pragma: no cover - environment guard
        raise RuntimeError("node is not on PATH")
    url = f"http://127.0.0.1:8832/{path.name}"
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as handle:
        target = Path(handle.name)
    subprocess.run(  # noqa: S603 - fixed local script, no user input in the command
        [
            node,
            "scripts/composition_workbench/measure-study.mjs",
            "http://127.0.0.1:9333",
            url,
            str(target),
        ],
        check=True,
        capture_output=True,
    )
    return json.loads(target.read_text())


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--aspects", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--plan", default=None)
    parser.add_argument("--edition", default="frozen ten-story edition")
    parser.add_argument("--format", choices=sorted(FORMATS), default="a4")
    parser.add_argument("--fixture", choices=["frozen", "quiet", "digest"], default="frozen")
    parser.add_argument("--measure", action="store_true", help="run the fit loop")
    args = parser.parse_args(argv)

    load_aspects(Path(args.aspects) if args.aspects else None)
    scenario = load_scenario(Path(args.scenario))
    items = {item_id: scenario.item(item_id) for item_id in scenario.all_item_ids()}
    if args.fixture == "quiet":
        items = quiet_items()
    elif args.fixture == "digest":
        digests = [item for item in items.values() if profile(item).shape == "digest"][:3]
        if digests:
            items = {item.id: item for item in digests}
    fmt = FORMATS[args.format]
    plan = plan_edition(list(items.values()), args.edition, fmt)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.measure:
        plan, report = fit(plan, items, fmt, out_html=out, measure=_node_measure)
        print(f"measured {len(report)} sheets, {len([r for r in report if _over(r)])} over")
    else:
        out.write_text(render(plan, items, fmt))
    if args.plan:
        Path(args.plan).write_text(
            json.dumps(
                {
                    "edition": plan.edition,
                    "voice": plan.voice,
                    "format": plan.format,
                    "notes": plan.notes,
                    "pages": [
                        {
                            "folio": page.folio,
                            "page": page.page,
                            "item_id": page.item_id,
                            "moves": [asdict(move) for move in page.moves],
                            "reasons": page.reasons,
                        }
                        for page in plan.pages
                    ],
                },
                indent=1,
            )
        )
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(plan.pages)} pages)")


QUIET_TEXT = (
    "A paper without pictures is not a paper missing something. It is a paper making a "
    "different argument: that the sentence is the unit of attention.",
    "The measure decides how long a line the eye travels. Too wide and the return sweep "
    "loses its place; too narrow and the rhythm breaks into a list.",
    "Leading is the second decision. A quiet page opens the lines; a dense page closes them. "
    "Neither is better, but the choice has to be made once and kept.",
    "Hierarchy is the third. Without a picture to carry the eye, the headline, the deck and "
    "the first paragraph do all the work.",
    "That is the whole apparatus. The page is a page because the type is set with care, and "
    "because it ends where it said it would end.",
)


def quiet_items() -> dict[str, Item]:
    """A labelled synthetic fixture: one story, no pictures."""
    return {
        "quiet": Item(
            id="quiet",
            title="A page of type, and nothing else",
            source="synthetic fixture",
            body=tuple({"kind": "paragraph", "text": text} for text in QUIET_TEXT),
        )
    }


if __name__ == "__main__":
    main()
