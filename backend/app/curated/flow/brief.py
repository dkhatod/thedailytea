"""The brief: how many of an item's own whole sentences fit a cell, and never mid-sentence.

Split out of `flow/makeup_row.py` (which sat at its recorded budget) so the sentence cut and its
request memo stay one small module; `row.py` imports `fit_brief`, `_lines` and `_sentences`
back, so its preview grid and every caller that learned them there are unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..runtime import memo as memo_mod


def fit_brief(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    lines: int,
) -> str:
    """The brief, cut at a sentence and never in the middle of one (§15 rule 10).

    The brief takes as many of the item's own sentences as fit the box, in order, and stops on
    a full stop; a text with no sentence mark that fits prints no brief at all, and the cell
    keeps its title and its foot. A brief never ends in an ellipsis.

    The answer is a pure function of the frozen objects passed (the item, the style, the
    cuts, the frame scale and the box), so the request's memo keeps it: the page end asks
    the same cell the same question across every candidate of one walk.
    """
    memo = memo_mod.active()
    if memo is None:
        return _fit_brief(style, cuts, item, width, type_scale, lines)
    key = (id(style), id(cuts), id(item), width, id(type_scale), lines)
    hit = memo.briefs.get(key)
    if (
        hit is not None
        and hit[0] is style
        and hit[1] is cuts
        and hit[2] is item
        and hit[3] is type_scale
    ):
        memo.briefs.move_to_end(key)
        memo.hits["brief"] += 1
        return hit[4]
    value = _fit_brief(style, cuts, item, width, type_scale, lines)
    memo.misses["brief"] += 1
    memo.briefs[key] = (style, cuts, item, type_scale, value)
    memo._bounded(memo.briefs)
    return value


def _fit_brief(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    lines: int,
) -> str:
    from .column_items import item_words
    from .makeup_row import echoes_title

    text = str(item_words(style, item)["item.brief"])
    if echoes_title(text, item.title):
        return ""
    if _lines(style, cuts, text, item, width, type_scale) <= lines:
        return text
    kept = ""
    for sentence in _sentences(text):
        candidate = f"{kept}{sentence}".strip()
        if _lines(style, cuts, candidate, item, width, type_scale) > lines:
            break
        kept = candidate
    return kept


def _sentences(text: str) -> list[str]:
    """The text's sentences, each with its own mark and its trailing space."""
    out: list[str] = []
    start = 0
    for index, char in enumerate(text):
        if char in ".!?" and (index + 1 == len(text) or text[index + 1] == " "):
            out.append(text[start : index + 1] + (" " if index + 1 < len(text) else ""))
            start = index + 1
    if start < len(text):
        out.append(text[start:])
    return out


def _lines(
    style: Style,
    cuts: Mapping[str, Cut],
    text: str,
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
) -> int:
    from .makeup_row import _render

    parts = _render(style, cuts, "row-cell-brief", {"item.brief": text}, item, width, type_scale)
    return max((len(part.lines) for part in parts), default=0)
