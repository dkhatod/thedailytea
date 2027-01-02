"""Counted More-row fallback for the page-end band, and its chosen-cause naming."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.style import Style

from .column_items import item_words


def counted_allowed(style: Style) -> bool:
    """Whether the style states the counted More-row fallback."""
    return str(style.labels.get("page_end.band.counted_rows", "no")).strip() == "fallback"


def title_rows(style: Style, facts: Mapping[str, ItemFacts], ids: Sequence[str]) -> list[str]:
    """The offered stories with a printable title, in their offer order."""
    return [
        item_id
        for item_id in ids
        if item_id in facts and str(item_words(style, facts[item_id])["item.title"] or "").strip()
    ]


def counted_rows(style: Style, facts: Mapping[str, ItemFacts], ids: Sequence[str]) -> list[str]:
    """The stories a counted More row may print when no brief-bearing story bids.

    The style's own row governs the fallback: a page end may print a story's title, source and
    length as a More row when no unprinted story has any summary words at all to cut. A story
    that states a brief, deck or body paragraph is never counted here: its line not fitting a
    cell is a refusal, not a missing standfirst. Empty when the style states no fallback.
    """
    if not counted_allowed(style):
        return []
    out: list[str] = []
    for item_id in ids:
        item = facts.get(item_id)
        if item is None:
            continue
        if (item.brief or item.deck or "").strip():
            continue
        if any(
            getattr(block, "kind", "") == "paragraph" and (getattr(block, "text", "") or "").strip()
            for block in (item.body or ())
        ):
            continue
        if str(item_words(style, item)["item.title"] or "").strip():
            out.append(item_id)
    return out


def bare_facts(facts: Mapping[str, ItemFacts], printed: Sequence[str]) -> Mapping[str, ItemFacts]:
    """Copies of the printed items with their summary words removed for a counted cell."""
    return {
        **facts,
        **{
            item_id: facts[item_id].model_copy(update={"brief": None, "deck": None, "body": ()})
            for item_id in printed
        },
    }


def chosen_cause(band: Any, form_name: str, used: Any, popping: bool) -> str:
    """The cause a winning band states: counted rows, figure, repeat or plain chosen."""
    if band.cause == "counted":
        return "chosen_counted"
    if popping:
        return "chosen_figure"
    return "chosen_repeat" if form_name in used else "chosen"


def label_parts(style: Style, count: int, width: int) -> list[Primitive]:
    """The band's hairline and kicker: 'From More · n' (owner, D172)."""
    template = style.labels.get("reading.also", "From More · {count}")
    text = template.format(count=count)
    type_row = style.types["label"]
    line = TextLine(text=text, width_px=min(width, max(40, len(text) * 7)))
    return [
        Primitive(
            type="rule",
            role="rule",
            tone="soft",
            x_px=0,
            y_px=0,
            w_px=width,
            h_px=1,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=1,
            line_px=1,
        ),
        Primitive(
            type="text",
            role="label",
            x_px=0,
            y_px=6,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
        ),
    ]


def parts_height(parts: Sequence[Primitive]) -> int:
    """The band's own height, from its top rule to its lowest line."""
    return max(one.y_px + one.h_px for one in parts) - min(one.y_px for one in parts)
