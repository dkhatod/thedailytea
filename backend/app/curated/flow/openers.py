"""How a main opens: the row its measured facts earn, the ending it prints, and the record.

The opener rows are style data and the picture's facts decide between them; this module is the
procedure that reads both and states the choice. It owns no geometry and no prose: the head
blocks are the style's, and the reason is a code with measured params (AMENDMENT 2).
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import passes_predicate, resolve_fact
from app.curated.contracts.main_opener import MainOpener
from app.curated.contracts.style import Style

from .main_article import choose_ending, regions_for, select_opener
from .section_types import Built


def main_opener(
    style: Style, feature: Feature, item: ItemFacts, *, used: Sequence[str] = ()
) -> MainOpener | None:
    """The opener row a main prints in, or None when the item is not a main.

    A row applies when the item has an edited cut: a notice or a video has no body to open.
    `used` is the direction the paper already opened a main in on this spread.
    """
    cut = feature.cut
    if cut is None or cut.end_block is None or not style.main_openers:
        return None
    return select_opener(item, style.main_openers, used=used)


def opener_span_px(state: Built, item: ItemFacts) -> int | None:
    """The measure a wide opener's picture spans, from its style row and the frame's columns.

    A row that names every column spans the content measure; a picture whose own pixels
    cannot fill it keeps the head's slot, because an upscale is never a span (§13).
    """
    feature = next((one for one in state.plan.features if one.item_id == item.item_id), None)
    opener = (
        main_opener(state.style, feature, item, used=state.openers_used)
        if feature is not None
        else None
    )
    if opener is None or not opener.picture_span_columns:
        return None
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    if frame is None:
        return None
    columns = opener.picture_span_columns
    if len(columns) < 2 or set(columns) != set(range(len(frame.columns_px))):
        return None
    span = sum(frame.columns_px[index] for index in columns)
    span += frame.gutter_px * (len(columns) - 1)
    capacity = item.picture.facts.capacity if item.picture is not None else None
    if capacity is None or not capacity.px_w or capacity.px_w < span:
        return None
    return span


#: The share of the page's box a lead's head may occupy before its opener row is refused:
#: the row's own number (`MainOpener.max_head_share`), never a constant here.


def opener_head_name(state: Built, feature: Feature, item: ItemFacts) -> str:
    """The head block the opener row names, or "" when the item's shape decides."""
    opener = main_opener(state.style, feature, item, used=state.openers_used)
    return opener.head_block if opener is not None else ""


def opener_reason(state: Built, feature: Feature, item: ItemFacts) -> Reason | None:
    """The row a main opened in, as a reason: the engine chose it from measured facts.

    The reader may open it (the reason carries the row and the facts that won), and the loop
    reads the same code, so no page states a direction without saying why (AMENDMENT 2).
    """
    opener = main_opener(state.style, feature, item, used=state.openers_used)
    if opener is None:
        return None
    state.openers_used.append(opener.opener_id)
    picture = item.picture
    capacity = picture.facts.capacity if picture is not None else None
    refused = opener_refusals(item, state.style.main_openers, chosen=opener)
    return Reason(
        kind="layout",
        code="main.opener",
        params={
            "opener": opener.opener_id,
            "item": item.item_id,
            "picture_px": (capacity.px_w or 0) if capacity is not None else 0,
            "aspect": round(
                (capacity.shape.aspect if capacity is not None and capacity.shape else 0.0) or 0.0,
                2,
            ),
            "sharpness": round((capacity.sharpness or 0.0) if capacity is not None else 0.0, 2),
            "focus": "yes" if capacity is not None and capacity.focus else "no",
            "subject": "yes" if capacity is not None and capacity.subject else "no",
            "refused": refused,
            "room_refused": state.opener_refused.get(item.item_id, ""),
        },
    )


def opener_refusals(item: ItemFacts, rows: Sequence[MainOpener], *, chosen: MainOpener) -> str:
    """Every row ahead of the chosen one, with the measured test it failed.

    The reader and the owner see why a picture was not shown large: the code names the row
    and the fact (`wide:sharpness`), never prose (AMENDMENT 2, ruling 4).
    """

    out: list[str] = []
    for row in rows:
        if row.opener_id == chosen.opener_id:
            break
        for predicate in row.predicates:
            if not passes_predicate(predicate, resolve_fact(predicate.path, [item], ())):
                out.append(f"{row.opener_id}:{predicate.path.rsplit('.', 1)[-1]}")
                break
    return ",".join(out)


def main_ending(state: Built, feature: Feature, item: ItemFacts) -> int | None:
    """The ending this frame prints, decided once, before the head that states its minutes.

    One authority: the head's `N min read`, the body's last paragraph, the cut's tail and the
    ledger record all read this end. A second choice anywhere is how a page says "1 min read"
    over 840 printed words (owner, 30 November 2026).
    """
    cut = feature.cut
    if cut is None or cut.end_block is None:
        return None
    if item.item_id in state.cut_ends:
        return state.cut_ends[item.item_id]
    opener = main_opener(state.style, feature, item)
    if opener is None:
        return state.cut_ends.get(item.item_id, cut.end_block)
    choice = choose_ending(
        cut=cut,
        regions=regions_for(state.style, state.frame_id),
        rule=state.style.body_cut,
        weight=feature.weight,
        style=state.style,
        target_fill=opener.target_fill,
        max_pages=opener.max_pages,
    )
    state.cut_ends[item.item_id] = choice.end_block
    return choice.end_block
