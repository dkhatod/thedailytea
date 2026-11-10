"""Drawing a composition, and recording exactly what each page emitted.

The renderer is the only place that knows what a page actually drew. It writes back the
block indices *in emission order*, the picture occurrences it consumed, and the reasons for
moves that produced markup. Nothing here sorts, trims or repairs that record.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from composition_workbench.directions import Item
from composition_workbench.plan_format import Format
from composition_workbench.plan_moves import MOVES, MoveSpec, blocks_of, profile
from composition_workbench.visions import BASE_CSS, PIC_CSS, _esc, _title

if TYPE_CHECKING:
    from composition_workbench.plan_compose import Intent


@dataclass
class PagePlan:
    folio: str
    page: str  # contents | opening | continuation
    role: str  # fit capacity key
    item_id: str | None
    moves: list[MoveSpec]
    start: int = 0
    note: str = ""
    reasons: list[dict] = field(default_factory=list)
    printed: list[int] = field(default_factory=list)
    pictures: list[int] = field(default_factory=list)


@dataclass
class Ledger:
    """What the composition did with the material, block by block and picture by picture."""

    stories: list[dict]
    missing_blocks: list[dict]
    duplicate_blocks: list[dict]
    duplicate_pictures: list[dict]

    @property
    def pictures_omitted(self) -> int:
        """Pictures the material held and the paper did not print."""
        return sum(len(story["pictures_unprinted"]) for story in self.stories)

    @property
    def complete(self) -> bool:
        return (
            not self.missing_blocks
            and not self.duplicate_blocks
            and not self.duplicate_pictures
            and all(
                story["blocks_printed"] + story.get("blocks_summarised", 0)
                == story["blocks_total"]
                and story["printed_order"]
                and (
                    story.get("kind") != "story"
                    or story.get("blocks_summarised", 0) == 0
                )
                for story in self.stories
            )
        )


@dataclass
class Edition:
    intent: Intent
    format: str
    pages: list[PagePlan]
    ledger: Ledger


PAGE_CSS = """
.pl-sheet{width:var(--w);height:var(--h);position:relative;background:#F6F3EC;color:#2B2A1E;
  font-family:Georgia,'Iowan Old Style',serif;overflow:hidden;display:flex;flex-direction:column;
  padding:0 0 var(--foot-pad)}
.pl-sheet>*{flex:0 0 auto}
.pl-run{display:flex;justify-content:space-between;padding:calc(var(--margin)*.5) var(--margin)
  calc(var(--margin)*.25);font:700 9px 'Helvetica Neue',Arial;letter-spacing:.14em;
  text-transform:uppercase;color:#5A1F22}
.pl-display{margin:calc(var(--margin)*.6) var(--margin) 0;line-height:var(--display-lh);
  letter-spacing:-.045em;font-weight:400}
.pl-display em{font-style:italic;color:#5A1F22}
.pl-runner{margin:calc(var(--margin)*.5) var(--margin) 0;font-weight:700;line-height:1.05;
  letter-spacing:-.01em;color:#5A1F22}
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
.pl-columns h3{margin:.2em 0 .3em;font-size:calc(var(--body)*1.3);line-height:1.1}
.pl-columns blockquote{margin:0 0 .62em;font-style:italic}
.pl-columns ul{margin:0 0 .62em;padding-left:1.05em}
.pl-columns li{margin:0 0 .3em}
.pl-columns.pl-drop p:first-child::first-letter{float:left;
  font-size:calc(var(--body)*4.6);line-height:.7;padding:.08em .08em 0 0;color:#5A1F22}
.pl-turn{background:#B4693F;color:#F6F3EC;padding:16px var(--margin);margin:18px var(--margin) 0}
.pl-turn blockquote{margin:0;font-size:var(--field);line-height:.98;letter-spacing:-.03em}
.pl-turn cite{display:block;margin-top:10px;font:700 9px 'Helvetica Neue',Arial;
  letter-spacing:.14em;text-transform:uppercase;font-style:normal}
.pl-contents{margin:calc(var(--margin)*.5) var(--margin) 0;
  font:400 13px/1.35 'Helvetica Neue',Arial}
.pl-contents ol{margin:0;padding:0}
.pl-contents li{display:grid;grid-template-columns:24px 1fr 40px;gap:12px;
  min-height:var(--row);list-style:none;align-items:baseline;
  border-top:1px solid #C9C4B4;padding:calc(var(--margin)*.16) 0}
.pl-contents .n{color:#5A1F22;font-variant-numeric:tabular-nums;font-weight:700;font-size:15px}
.pl-contents .t{font-size:15px;line-height:1.25}
.pl-contents .k{display:inline-block;margin-left:8px;padding:1px 5px;vertical-align:2px;
  font:700 8.5px 'Helvetica Neue',Arial;letter-spacing:.12em;text-transform:uppercase;
  color:#F6F3EC;background:#5A1F22}
.pl-held{margin:12px var(--margin) 0;font:400 10px/1.45 'Helvetica Neue',Arial;
  color:#6F6A56;max-width:62ch}
.pl-contents .d{margin:3px 0 0;font-size:10px;line-height:1.35;color:#6F6A56;max-width:62ch}
.pl-contents .m{font-size:9px;letter-spacing:.08em;text-transform:uppercase;color:#6F6A56;
  white-space:nowrap;text-align:right}
.pl-index{margin:calc(var(--margin)*.3) var(--margin) 0;
  font:400 12px/1.4 'Helvetica Neue',Arial}
.pl-index ol{margin:0;padding:0;columns:2;column-gap:22px}
.pl-index li{list-style:none;padding:2px 0;border-bottom:1px solid #ddd8c8;break-inside:avoid}
.pl-index-more{margin:6px 0 0;font-size:9.5px;letter-spacing:.1em;
  text-transform:uppercase;color:#6F6A56}
.pl-briefs{margin:calc(var(--margin)*.5) var(--margin) 0}
.pl-briefs ol{margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:0 26px}
.pl-briefs li{list-style:none;border-top:1px solid #C9C4B4;padding:10px 0 12px;
  display:flex;flex-direction:column;gap:4px}
.pl-briefs .bt{font:400 17px/1.16 Georgia,serif;letter-spacing:-.02em}
.pl-briefs .bd{font:400 10.5px/1.4 'Helvetica Neue',Arial;color:#4A4636;max-width:34ch}
.pl-briefs .bm{font:700 8.5px 'Helvetica Neue',Arial;letter-spacing:.12em;
  text-transform:uppercase;color:#5A1F22}
.pl-contents-lead{margin:0 0 10px;font-size:9.5px;letter-spacing:.12em;
  text-transform:uppercase;color:#6F6A56}
.pl-standfirst{margin:calc(var(--margin)*.2) var(--margin) 0;font-size:11px;
  letter-spacing:.02em;color:#6F6A56;max-width:56ch}
.pl-foot{position:absolute;left:0;right:0;bottom:0;border-top:1px solid #2B2A1E;
  padding:10px var(--margin) 14px;display:flex;justify-content:space-between;gap:12px;
  font:400 9px 'Helvetica Neue',Arial;letter-spacing:.14em;text-transform:uppercase}
"""


def _contents(
    rows: list[dict], start: int, total: int, *, decks: bool = True, held: list | None = None
) -> str:
    """The edition's shape, not a menu: what is inside, which story leads, what was held."""
    items = "".join(
        f'<li><span class="n">{start + offset:02d}</span>'
        f'<span><span class="t">{_esc(row["title"])}</span>'
        + ('<span class="k">leads</span>' if row.get("lead") else "")
        + (
            f'<p class="d">{_esc(row["deck"])}</p>'
            if decks and str(row.get("deck") or "").strip()
            else ""
        )
        + '</span>'
        f'<span class="m">p. {_esc(row["folio"])}</span></li>'
        for offset, row in enumerate(rows)
    )
    label = (
        "every story, with its page"
        if start == 1 and len(rows) >= total
        else f"stories {start} to {start + len(rows) - 1} of {total}"
    )
    lead = f'<p class="pl-contents-lead">{_esc(label)}</p>'
    holds = ""
    if held:
        names = ", ".join(_held_title(row) for row in held)
        codes = ", ".join(sorted({str(row.get("code") or "") for row in held}))
        holds = (
            f'<p class="pl-held">not included in this edition · {len(held)} '
            f'{"story" if len(held) == 1 else "stories"} · {names} · {_esc(codes)}</p>'
        )
    return f'{lead}<div class="pl-contents"><ol>{items}</ol></div>{holds}'


def _reference(
    headings: list[str], entries: list[str], total_entries: int, headings_total: int
) -> str:
    """A reference page: the item's own sections as navigation, then its first entries.

    A directory is read by looking something up, not by scrolling 266 pages of addresses. The
    page prints the source's own headings, so nothing is invented, and a stated number of
    entries, so the page still shows the material rather than only its table of contents.
    """
    shown = headings[:48]
    cells = "".join(f'<li>{_esc(name)}</li>' for name in shown)
    more = (
        f'<p class="pl-index-more">and {headings_total - len(shown)} more sections</p>'
        if headings_total > len(shown)
        else ""
    )
    body = "".join(f"<p>{_esc(text)}</p>" for text in entries if text.strip())
    note = (
        f"Reference · {headings_total} sections · {total_entries} entries · "
        f"the first {len(entries)} printed"
    )
    return (
        f'<p class="pl-contents-lead">{_esc(note)}</p>'
        f'<div class="pl-index"><ol>{cells}</ol>{more}</div>'
        + (
            '<div class="pl-columns pl-reference-entries" '
            'style="column-count:2;font-size:calc(var(--body)*.86)">'
            f"{body}</div>"
            if body
            else ""
        )
    )


def _held_title(row: dict) -> str:
    """A held story is read in the archive, so its title goes there when we know where.

    The archive already exists and is browsable; the paper's job is to point at it, not to
    keep its own copy of the queue.
    """
    name = _esc(row["title"])
    if row.get("url"):
        return f'<a href="{_esc(row["url"])}">{name}</a>'
    return name


def _rest(rows: list[dict], budget: int) -> str:
    """The stories a page budget left out, named so nothing disappears silently."""
    cells = "".join(
        f'<li><span class="bt">{_held_title(row)}</span>'
        f'<span class="bm">{row["blocks"]} blocks · {_esc(row.get("code") or "")}</span></li>'
        for row in rows
    )
    return (
        f'<p class="pl-contents-lead">{_esc(f"the paper stops at {budget} pages · "
                                            f"{len(rows)} stories not included in this edition")}</p>'
        f'<div class="pl-briefs"><ol>{cells}</ol></div>'
    )


def _briefs(rows: list[dict], total: int, start: int) -> str:
    """Pointers, not a second printing: title, the story's own deck, and its page.

    A brief prints no story block. It is the one place the grid does real work — a two-up
    list is how a paper teases six stories without spending six pages.
    """
    cells = "".join(
        f'<li><span class="bt">{_esc(row["title"])}</span>'
        + (f'<span class="bd">{_esc(row["deck"])}</span>' if row.get("deck") else "")
        + f'<span class="bm">{row["blocks"]} blocks · {row["pictures"]} pic · '
        f'p. {_esc(row["folio"])}</span></li>'
        for row in rows
    )
    label = (
        "the rest of the paper, with its pages"
        if start == 1 and len(rows) >= total
        else f"stories {start} to {start + len(rows) - 1} of {total}"
    )
    return (
        f'<p class="pl-contents-lead">{_esc(label)}</p>'
        f'<div class="pl-briefs"><ol>{cells}</ol></div>'
    )


def _span(first: int, last: int) -> str:
    """One-based block range, or a single block: `1-4`, `12`."""
    return f"{first + 1}" if first == last else f"{first + 1}-{last + 1}"


def _note(printed: list[int], total: int) -> str:
    """What a page says about itself, computed from the blocks it actually printed."""
    if not printed:
        return "no text printed on this page"
    ordered = sorted(printed)
    if ordered == list(range(total)):
        return f"End · complete story · {total} blocks"
    parts: list[str] = []
    run_start = ordered[0]
    previous = ordered[0]
    for index in ordered[1:]:
        if index == previous + 1:
            previous = index
            continue
        parts.append(_span(run_start, previous))
        run_start = previous = index
    parts.append(_span(run_start, previous))
    return f"Excerpt · blocks {' and '.join(parts)} of {total}"


def render_page(
    page: PagePlan, items: dict[str, Item], fmt: Format
) -> tuple[str, list[dict], list[int], list[int]]:
    """Draw one page. Returns markup plus what it actually emitted, in emission order.

    The reasons, the block indices and the picture occurrences come from the same pass that
    built the markup, so the plan cannot describe a gesture the page did not draw.
    """
    used: set[int] = set()
    printed: list[int] = []
    pictures: list[int] = []
    fired: list[dict] = []
    inner = ""
    if page.item_id is None or page.page == "reference":
        for spec in page.moves:
            if spec.kind == "rest":
                inner += _rest(spec.params["rows"], int(spec.params["budget"]))
                fired.append(spec.reason or {})
            elif spec.kind == "reference":
                inner += _reference(
                    spec.params["headings"],
                    spec.params["entries"],
                    int(spec.params["total_entries"]),
                    int(spec.params["headings_total"]),
                )
                fired.append(spec.reason or {})
                printed.extend(spec.params["printed"])
            elif spec.kind == "briefs":
                inner += _briefs(
                    spec.params["rows"],
                    int(spec.params["total"]),
                    int(spec.params["from"]),
                )
                fired.append(spec.reason or {})
            elif spec.kind == "contents":
                inner += _contents(
                    spec.params["rows"],
                    int(spec.params["from"]),
                    int(spec.params["total"]),
                    # A phone sheet carries a number and a title; a deck line would be a
                    # word per line and would cost a second contents page.
                    decks=fmt.measure >= 420,
                    held=spec.params.get("held") or [],
                )
                fired.append(spec.reason or {})
        return inner, fired, printed, pictures
    item = items[page.item_id]
    fit = profile(item)
    for spec in page.moves:
        move = MOVES[spec.kind]
        if not move.fits(fit):
            continue
        used_before = set(used)
        html = move.render(item, spec.params, fmt, used)
        if not html:
            continue
        inner += html
        if spec.reason is not None:
            fired.append(spec.reason)
        if spec.kind == "columns":
            start = int(spec.params.get("start", 0))
            count = int(spec.params.get("count", 0))
            printed.extend(range(start, min(start + count, len(blocks_of(item)))))
        elif spec.kind == "turn":
            printed.append(int(spec.params.get("index", 0)))
        elif spec.kind in {"plate", "strip"}:
            pictures.extend(
                index for index in sorted(used) if index not in used_before
            )
    return inner, fired, printed, pictures


def render(edition: Edition, items: dict[str, Item], fmt: Format) -> str:
    """Render the composition, and write back what each page emitted."""
    sheets = []
    for page in edition.pages:
        inner, fired, printed, pictures = render_page(page, items, fmt)
        page.reasons = fired
        page.printed = printed
        page.pictures = pictures
        if page.item_id is not None:
            total = len(blocks_of(items[page.item_id]))
            page.note = _note(printed, total)
        elif page.page == "contents":
            page.note = "contents · every story, with its page · the lead marked, the holds named"
        label = _title(items[page.item_id]) if page.item_id else page.page
        inner = (
            f'<div class="pl-run"><span>Spread</span><span>{_esc(page.page)}</span>'
            f"<span>{_esc(page.folio)}</span></div>"
            + inner
            + f'<div class="pl-foot"><span>{_esc(page.page)}</span>'
            f"<span>{_esc(page.note)}</span></div>"
        )
        sheets.append(
            f'<figure class="sheetframe"><div class="sheet" data-page="{page.folio}" '
            f'style="width:{fmt.width}px;height:{fmt.height}px">'
            f'<div class="pl-sheet">{inner}</div></div>'
            f'<div class="sheetfoot" style="width:{fmt.width}px">'
            f"<span>{_esc(label)}</span><span>{_esc(page.folio)}</span></div></figure>"
        )
    title = f"{edition.intent.edition} · {fmt.name} {fmt.width} by {fmt.height}"
    return (
        '<!doctype html><meta charset="utf-8"><title>Spread composition</title>'
        f"<style>{BASE_CSS}{PIC_CSS}{fmt.css_vars()}{PAGE_CSS}</style>"
        '<body><div class="wrap">'
        '<h1 class="lead">Spread · one intent, composed at this format</h1>'
        f'<p class="statement">{_esc(title)}</p>'
        '<p class="thesis">The order and the gestures are the intent, and they are the same '
        "at every format. The page breaks, the exact block ranges and the contents rows are "
        "this format's composition. The ledger accounts for every block and picture.</p>"
        '<div class="strip">' + "".join(sheets) + "</div>"
        + "".join(f'<p class="note">{_esc(note)}</p>' for note in edition.intent.notes)
        + "</div></body>"
    )
