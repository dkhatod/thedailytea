"""One More entry measured as a row: its lead, its figure, and the line cap it fits inside.

Split out of `flow/furniture/more.py` at the 700-line ceiling; that module imports these back.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..keyed import Keyed
from ..measure.block_layout import height_of
from ..more_entries import MoreEntry
from ..picture_moves import picture_treatment
from .page_build import Owner, render


@dataclass(frozen=True)
class _Unit:
    """One measured part of the back page: a head, a kicker or a row, and who it names."""

    parts: tuple[Part, ...]
    owners: tuple[Owner, ...]
    starts: bool = False  # a desk or source head: never the last thing in a column
    source: str = ""  # the source a row belongs to, for the `continued` kicker
    hold: int = 0  # how many following rows must stay with this head in one column
    lead: int = 0  # air after this unit's rule, before the next unit in the column

    def height(self) -> int:
        return height_of(list(self.parts))


def _px_label(style: Style, key: str) -> int:
    """A whole-pixel value the style states in words."""
    return int(style.labels[key])


def _lead(style: Style, *, thin: bool) -> int:
    key = "more.thin.lead_px" if thin else "more.row.lead_px"
    return _px_label(style, key)


def _row(
    style: Style,
    facts: Mapping[str, ItemFacts],
    entry: MoreEntry,
    desk_id: str,
    frame: Frame,
    cuts: Mapping[str, Cut],
    width: int,
    *,
    number: int,
    thin: bool,
    numbered: bool,
) -> _Unit:
    """One line, its minutes when stated, and its own ordinal when it is an item line."""
    owner: Owner = (entry.item_id, f"more:desk:{desk_id}", None)
    if not numbered:

        def note(words: str) -> list[Part]:
            return render(
                style,
                "more-group-note",
                {"item.title": words},
                width,
                cuts,
                item=facts.get(entry.item_id),
                type_scale=frame.type_scale,
            )

        parts = _within_cap(style, note(entry.title), entry.title, redraw=note)
        return _Unit(tuple(parts), tuple([owner] * len(parts)), source=entry.source)
    length = entry.length or Keyed(style.labels["more.no_length"])
    minutes = [number.value for number in entry.length.numbers if number.unit == "minutes"]
    # **A figure pops in the rundown** (owner, 3 December 2026; `Style.figure.pops_rundown`).
    # The back list is the paper's longest dwell and the place its best art used to lose to a
    # hairline: an entry whose measured matte cuts one subject prints the figure beside its row.
    # Everything else prints the rows it always printed, so a day with no figure reads the same.
    pops = False
    if not thin and style.figure.pops_rundown:
        entry_facts = facts.get(entry.item_id)
        pops = (
            entry_facts is not None
            and picture_treatment(style, entry_facts)[0] != "column"
            # **A figure prints only on an address we can serve unchanged.** A host that is asked
            # for a width answers at a rebuilt address, and a route that cannot prove that address
            # draws a dashed `NO PICTURE` (a reader's page, 3 Dec 2026: two such boxes in More).
            # An address the plan prints as stated is one the page already serves, so a figure
            # waits for the host's width rules to be provable rather than risk an empty box.
            and not _resized(entry_facts.picture.url if entry_facts.picture else None)
        )
    block = "more-row-figure" if pops else "more-row-thin" if thin else "more-row"
    if not thin and minutes:
        large = _px_label(style, "more.tier.large")
        mid = _px_label(style, "more.tier.mid")
        if max(minutes) >= large:
            block = "more-row-large"
        elif max(minutes) >= mid:
            block = "more-row-mid"
    values = {
        "item.title": entry.title,
        "item.length": length,
        "item.source": entry.source,
        "source.name": entry.source,
        "more.row_number": style.labels["more.row_number"].format(n=number),
    }
    parts = render(
        style,
        block,
        values,
        width,
        cuts,
        item=facts.get(entry.item_id),
        type_scale=frame.type_scale,
    )
    if pops:
        # **A figure may not take the words' measure** (ADR-0121, from the head to the cell and
        # now to the row). The block lays the picture beside the title; when that leaves the
        # title under the measure a wrapped title needs, the row prints as a row and the figure
        # waits for a page with room. Measured, never assumed: the block is rendered once and
        # the widths it produced decide.
        floor = int(style.labels.get("more.row.min_title_px", "0") or 0)
        # The measure is the one the reader reads: a wrapped title *or* a wrapped brief that
        # would set three lines or more in a cell narrower than the floor. A one-line value
        # beside a figure ("4 min") is a table's answer and is never the constraint.
        wrapped = [
            part
            for part in parts
            if part.type == "text"
            and part.role in ("body", "title", "deck")
            and part.line_px > 0
            and part.height_px / part.line_px >= 3
        ]
        title_px = min((part.w_px for part in wrapped), default=10_000)
        if wrapped and title_px < floor:
            block = "more-row"
            parts = render(
                style,
                block,
                values,
                width,
                cuts,
                item=facts.get(entry.item_id),
                type_scale=frame.type_scale,
            )
            narrow = Reason(
                kind="layout",
                code="more.figure_narrow",
                params={"title_px": title_px, "floor_px": floor},
            )
            parts = [replace(part, finding=narrow) if part in wrapped else part for part in parts]

    def draw(words: str) -> list[Part]:
        return render(
            style,
            block,
            {**values, "item.title": words},
            width,
            cuts,
            item=facts.get(entry.item_id),
            type_scale=frame.type_scale,
        )

    parts = _within_cap(style, parts, entry.title, redraw=draw)
    parts = [
        replace(part, badge=None, play=False) if part.type == "picture" else part for part in parts
    ]
    number_parts, body_parts = parts[:1], parts[1:]
    return _Unit(
        (*tuple(number_parts), *tuple(body_parts)),
        (
            *[(entry.item_id, f"more:number:{desk_id}:{entry.item_id}", None)] * len(number_parts),
            *([owner] * len(body_parts)),
        ),
        source=entry.source,
        lead=_lead(style, thin=thin),
    )


def _tallest(parts: Sequence[Part]) -> int:
    """The most lines any one text in the block takes."""
    return max((len(part.lines) for part in parts if part.type == "text"), default=0)


def _within_cap(
    style: Style,
    parts: list[Part],
    title: str,
    *,
    redraw: Callable[[str], list[Part]],
) -> list[Part]:
    """The row's words within the line cap the style states, or the row as it stands.

    A back-list row is one line of a list, so its title takes the lines a list line takes
    (`more.row.title_max_lines`, 4). A title that needs more prints the most words that keep
    the cap, then an ellipsis, which the critic already reports as `fitted.ellipsis`
    ("TITLES CUT") and the colophon explains; the row states no second reason for the same
    fact.

    The cap grew from the material, not the other way about: across 30 captured days the
    tallest real title needs four phone lines (10 of 10,177 titles, one event listing; none
    needs five), so no captured row is shortened. It is a guard against a title no paper sets
    as a list line — an 80-word one is 27 lines — and never an editorial measure.
    """
    cap = int(style.labels.get("more.row.title_max_lines", "0") or 0)
    if not cap or _tallest(parts) <= cap:
        return parts
    words = title.split()
    best: list[Part] | None = None
    low, high = 1, len(words) - 1
    while low <= high:
        middle = (low + high) // 2
        trial = redraw(" ".join(words[:middle]) + "\u2026")
        if _tallest(trial) <= cap:
            best, low = trial, middle + 1
        else:
            high = middle - 1
    # With no whole word that fits, the row prints as it stands: the critic's `frame.outside`
    # is the honest report, and a row without its title would name no item.
    return parts if best is None else best


def _resized(url: str | None) -> bool:
    """Whether a host was asked for a width, so the printed address is not the stated one."""
    if not url:
        return True
    return "w_" in url or "w=" in url
