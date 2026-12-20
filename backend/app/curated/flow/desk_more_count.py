"""Restate one desk line after More is cut: what the section really prints.

The front and the desk heads are composed before More exists, so their detail line states
the desk's held count and its sitting. This pass reads the pages the reader gets, counts
the distinct items printed on that desk's pages, and adds up their own priced lengths
(`item.<id>.printed`, the cut each one prints). One authority, one phrase; the words are
never counted twice; the unprinted rest is named once from More's own key.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from math import ceil

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.minutes import format_minutes
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Style
from app.curated.typeset import Cut, break_lines

from .placement_errors import FlowError

SKIPPED_ROLES = frozenset({"cover", "contents", "colophon"})


def _pages_by_desk(pages: Sequence[Page], ledger: Ledger) -> dict[str, set[int]]:
    """Which page numbers belong to which desk, from the groups the pages print.

    A feature page (`mixed`, `article`) carries no `desk:` group — only the desk's
    opening page does — so a desk whose stories pour as features would count only the
    opener page's items. The ledger's `desk.<id>.held` numbers name each desk's own
    items; a body page carrying one of them is that desk's page too.
    """
    by_desk: dict[str, set[int]] = defaultdict(set)
    held_by_item: dict[str, str] = {}
    for key, number in ledger.numbers.items():
        if key.startswith("desk.") and key.endswith(".held"):
            desk_id = key[len("desk.") : -len(".held")]
            for item_id in number.item_ids:
                held_by_item.setdefault(item_id, desk_id)
    for page in pages:
        if page.role in SKIPPED_ROLES or str(page.section) == "more":
            continue
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if group.startswith("desk:"):
                by_desk[group.split(":", 2)[1]].add(page.n)
            elif group.startswith("rundown:desk:"):
                by_desk[group.split(":", 3)[2]].add(page.n)
            if primitive.item_id and primitive.item_id in held_by_item:
                by_desk[held_by_item[primitive.item_id]].add(page.n)
    return by_desk


def _printed_items(page: Page, desk_id: str, pages_by_desk: Mapping[str, set[int]]) -> set[str]:
    """Distinct items on one desk's pages, including a clean preview grid's cells."""
    if page.n not in pages_by_desk.get(desk_id, set()):
        return set()
    return {
        primitive.item_id
        for primitive in page.primitives
        if primitive.item_id
        and primitive.type != "picture"
        and not (primitive.group_id or "").startswith(("more:", "note:", "desk:"))
    }


def _template_of(part: Primitive, style: Style, held: str, minutes: str) -> tuple[str, str, str]:
    """The style's own desk-detail template and the words it first printed.

    A desk opener can carry a format name before the detail, so the rendered
    template is a substring of the line rather than the whole line.
    """
    current = " ".join(line.text for line in part.lines)
    for key, template in style.labels.items():
        if not key.startswith("desk.detail.") or "{n}" not in template:
            continue
        probes = (
            template.replace("{n}", held).replace("{minutes}", minutes).replace("{in_more}", ""),
            template.replace(" · {minutes} min", "")
            .replace("{n}", held)
            .replace("{minutes}", minutes)
            .replace("{in_more}", ""),
        )
        for probe in probes:
            if probe and probe in current:
                return template, probe, key
    raise FlowError(f"no desk detail template prints `{current}`")


def restated_details(
    pages: Sequence[Page],
    style: Style,
    ledger: Ledger,
    cuts: Mapping[str, Cut],
) -> list[Page]:
    """Restate a desk's count and minutes from what its pages print, then add More's count.

    A desk with no rows in More keeps its line without a trailing phrase; a line with no
    `desk.<id>.left` marker (the cover's own desk line) is left alone.
    """
    words = style.labels.get("desk.in_more", " · {n} in More")
    by_desk = _pages_by_desk(pages, ledger)
    printed: dict[str, set[str]] = defaultdict(set)
    for page in pages:
        for desk_id in by_desk:
            printed[desk_id].update(_printed_items(page, desk_id, by_desk))

    out: list[Page] = []
    for page in pages:
        parts: list[Primitive] = []
        for part in page.primitives:
            desks = [
                number.key[len("desk.") : -len(".left")]
                for number in part.numbers
                if number.key.startswith("desk.") and number.key.endswith(".left")
            ]
            if not desks or part.type != "text" or not part.size_px or not part.line_px:
                parts.append(part)
                continue
            counts = [
                number
                for desk_id in desks
                if (number := ledger.numbers.get(f"more.desk.{desk_id}")) is not None
                and number.value
            ]
            cut = cuts.get(part.cut or "")
            if cut is None:
                raise FlowError(f"the desk line states an unknown cut `{part.cut}`")
            numbers = [number for number in part.numbers if number.key.endswith(".left")]
            text = " ".join(line.text for line in part.lines)
            for desk_id in desks:
                ids = tuple(sorted(printed[desk_id]))
                shown = float(len(ids))
                # The desk states the minutes its page prints by summing the printed items'
                # own priced lengths. The ledger owns that number (the same one the byline
                # over each story reads), so the line cannot disagree with its stories.
                minutes = _printed_minutes(ledger, ids)
                held = next(
                    (number for number in part.numbers if number.key == f"desk.{desk_id}.held"),
                    None,
                )
                before = next(
                    (number for number in part.numbers if number.key == f"desk.{desk_id}.printed"),
                    None,
                )
                if held is None or (before is None and not _states_a_listing(style, desk_id)):
                    continue
                # A listing prices no minutes, so it has no `printed` number to read the first
                # pass's minutes from; its line states a count, and the count is what the pages
                # print (a listing's reach prints more days than the plan held). A wall also
                # prices none, but its cells are not item rows, so only a listing restates.
                template, old_words, label_key = _template_of(
                    part,
                    style,
                    str(int(held.value)),
                    format_minutes(before.value) if before is not None else "",
                )
                if shown == 1 and not label_key.endswith(".one"):
                    # One of a thing takes the style's singular, whichever template the
                    # first pass printed: "1 stories" is the page's most visible error.
                    template = style.labels.get(f"{label_key}.one", template)
                shown_key = f"desk.{desk_id}.shown"
                minutes_key = f"desk.{desk_id}.shown_minutes"
                ledger.numbers[shown_key] = LedgerNumber(
                    key=shown_key, value=shown, unit="items", sitting_minutes=60, item_ids=ids
                )
                ledger.numbers[minutes_key] = LedgerNumber(
                    key=minutes_key,
                    value=minutes,
                    unit="minutes",
                    sitting_minutes=60,
                    item_ids=ids,
                )
                numbers.extend([ledger.numbers[shown_key], ledger.numbers[minutes_key]])
                printed_minutes = format_minutes(minutes)
                if not printed_minutes:
                    template = template.replace(" · {minutes} min", "")
                new_words = (
                    template.replace("{n}", str(int(shown)))
                    .replace("{minutes}", printed_minutes)
                    .replace("{in_more}", "")
                )
                text = text.replace(old_words, new_words)
            text += "".join(words.replace("{n}", str(int(number.value))) for number in counts)
            lines = break_lines(
                text,
                cut,
                part.size_px,
                part.w_px,
                tracking_px=part.tracking_px or 0.0,
            )
            parts.append(
                part.model_copy(
                    update={
                        "lines": [
                            TextLine(text=line.text, width_px=ceil(line.width_px)) for line in lines
                        ],
                        "height_px": len(lines) * part.line_px,
                        "numbers": [*numbers, *counts],
                    }
                )
            )
        out.append(page.model_copy(update={"primitives": parts}))
    return out


def _states_a_listing(style: Style, desk_id: str) -> bool:
    """Whether the desk's format prints a listing: dated item rows, one per line."""
    row = style.desk_row(desk_id)
    spec = style.formats.get(row.format) if row is not None else None
    return spec is not None and spec.listing_days is not None


def _printed_minutes(ledger: Ledger, ids: Sequence[str]) -> float:
    """The minutes a desk prints: the sum of its printed items' own priced lengths.

    One fact printed once. Each item's cut is already priced against the reader's speed
    (`item.<id>.printed`, on the quarter grid), so the desk line reads that number per
    story. Nothing here counts printed words a second way: a desk line cannot disagree
    with the stories it totals because it is the same numbers, added (D29, ruling 1).
    """
    return sum(
        ledger.numbers[key].value
        for item_id in ids
        if (key := f"item.{item_id}.printed") in ledger.numbers
    )
