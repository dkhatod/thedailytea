"""The main-article pour: clean opener facts, scored endings, whole paragraph bodies.

The section builder owns where a main starts. This module owns only the reader's first
paragraph, its honest credit and deck, and which of the editor's endings wins.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.curated.contracts.body_cut import BodyCut, CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, printed_source_name
from app.curated.contracts.form_route import passes_predicate, resolve_fact
from app.curated.contracts.main_opener import MainOpener
from app.curated.contracts.style import Style

from .pieces import Item
from .section_types import Section

#: A deck is a standfirst, not a scene-setting sentence or a label.
DECK_LABEL = re.compile(r"^\s*(?:TL;DR|Summary|Abstract)\s*[:—\-]\s*", re.IGNORECASE)
HONEST_DECK_MIN_WORDS = 12
JUNK_DECK = re.compile(r"^(?:This isn|It isn|Mach \d|\S+ is here\.|Here is )", re.IGNORECASE)


def printed_credit(item: ItemFacts) -> str:
    """The publisher, and its own author when stated — never an aggregator's submitter.

    A domain source kind has no stated publisher author: the person the aggregator credits
    is a submitter, not a byline (F4). A named publisher's creator is the writer.
    """
    source = printed_source_name(item)
    author = item.creator.name.strip()
    show_author = bool(author) and item.source_name_kind == "stated"
    return " · ".join(part for part in (source, author if show_author else "") if part)


@dataclass(frozen=True)
class Region:
    region_id: str
    columns: tuple[int, ...]
    width_px: int
    height_px: int


@dataclass(frozen=True)
class EndingChoice:
    end_block: int
    last_page_fill: float
    pages: int
    reason: Reason


def choose_ending(
    *,
    cut: BodyCut,
    regions: Sequence[Region],
    rule: CutRule,
    weight: int,
    style: Style,
    target_fill: float = 0.9,
    max_pages: int = 2,
) -> EndingChoice:
    """Score each ordered ending by measured fill and earned pages.

    The buy-in is deliberately small: the editor's rank 0 is the default; a lower-ranked
    ending wins only when its measured fill is closer to the style's target. The real
    typesetter's `PrintedBody` later confirms the choice on the printed plan.
    """
    if not cut.endings:
        raise ValueError("the cut states no ending")
    target = target_fill
    candidates = []
    for rank, end in enumerate(cut.endings):
        words = sum(block.words or 0 for block in cut.blocks[: end + 1])
        capacity = max(1, sum(region.width_px * region.height_px for region in regions))
        fill = min(1.0, words * 64 / capacity)
        pages = 1 if words <= rule.page_fit_words else max_pages
        score = abs(fill - target) + (0 if pages <= 2 else 1) + rank * 0.001
        candidates.append((score, fill, pages, end, rank))
    _, fill, pages, end, rank = min(candidates)
    return EndingChoice(
        end_block=end,
        last_page_fill=round(fill, 3),
        pages=pages,
        reason=Reason(
            kind="layout",
            code="main.ending.fit",
            params={"item": cut.label_key, "ending": end, "rank": rank, "fill": round(fill, 3)},
        ),
    )


def pour_main(
    *,
    style: Style,
    item: ItemFacts,
    cut: BodyCut,
    choice: EndingChoice,
    opener: Mapping[str, Any],
    regions: Sequence[Region],
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Any],
    drawn: set[str],
) -> list[Item]:
    """The body items a main pours. The section builder places them.

    `drop_cap` is the opener row's value; the first paragraph always gets it, even when
    it opens with a quotation mark (the mark is set with the cap, never a paragraph later).
    """
    from .pieces import body_items

    body = list(item.body[: choice.end_block + 1])
    rendered = item if len(body) == len(item.body) else item.model_copy(update={"body": body})
    return body_items(
        style,
        rendered,
        cuts,
        max((region.width_px for region in regions), default=style.frames[0].columns_px[0]),
        style.frames[0].type_scale if hasattr(style.frames[0], "type_scale") else None,
        drawn=drawn,
        drop_cap=bool(opener.get("drop_cap", False)),
    )


#: The sections whose pages a reader sits down with.
READING_SECTIONS = ("lead", "article", "mixed", "exhibit", "briefing")


def no_main_reason(sections: Sequence[Section], plan: EditorialPlan, style: Style) -> Reason | None:
    """Why the reading pages carry no main, when no item the paper may feature has a cut.

    The owner's rule of 30 November: a reading section opens on a main whenever any of its
    articles has a legal cut, and prints as a briefing with a stated reason when none does.
    This states the second case, once, for the edition's own findings.

    A cut the editor chose but the page did not print is a defect the checks own, not a
    reason to print: this answers None, so `main_depth` still fails.
    """
    if not any(section.name in READING_SECTIONS for section in sections):
        return None
    if any(
        (item.group_id or "").startswith("body:") for section in sections for item in section.items
    ):
        return None
    floor = style.body_cut.min_printed_words
    legal = [
        feature.item_id
        for feature in plan.features
        if feature.cut is not None and (feature.cut.body_words or 0) >= floor
    ]
    if legal:
        return None
    return Reason(kind="editor", code="main.no_legal_cut", params={"min_words": floor})


def select_opener(
    item: ItemFacts, rows: Sequence[MainOpener], *, used: Sequence[str] = ()
) -> MainOpener:
    """The first row whose typed predicates all hold; no branch on an opener's name.

    One predicate language for the whole engine (`form_route.FormPredicate`): a row reads
    the measured facts through `resolve_fact`, never a second vocabulary of its own.

    `used` is the direction the paper already opened a main in on this spread: a second main
    takes the next row its facts earn, so one page does not print the same opener twice
    (AMENDMENT 2). When no other row matches, the repeated row is still the honest answer.
    """
    matched = [
        row
        for row in rows
        if all(
            passes_predicate(predicate, resolve_fact(predicate.path, [item], ()))
            for predicate in row.predicates
        )
    ]
    for row in matched:
        if row.opener_id not in used:
            return row
    if matched:
        return matched[0]
    raise ValueError("no main opener row matches these measured facts")


def regions_for(style: Style, frame_id: str) -> tuple[Region, ...]:
    """The frame's measured columns as pour regions, from style data."""
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None:
        return ()
    return tuple(
        Region(
            region_id=f"{frame_id}:{index}",
            columns=(index,),
            width_px=width,
            height_px=frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
        )
        for index, width in enumerate(frame.columns_px)
    )
