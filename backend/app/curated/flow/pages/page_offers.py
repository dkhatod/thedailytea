"""The page end's offers, in the owner's order (D221): balance, own material, then the band.

A read that ends high leaves a hole. Before another story's band may take it, the page tries,
in order: **balance** the read's last spread (a book typesetter's final-spread balance: move
whole items from the penultimate page to the last, no word lost); the **article's own material**
(an unprinted body picture, never forced: the crop rules refuse it or it prints at its own
size); the **band** (the family in `flow/page_end_band.py`, within the edition's ration); and
**designed air** (the end mark set in a stated calm field, which is a choice the page states).
Every offer leaves a `page_end.*` reason, so the strip and the colophon can say which one a
page earned.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.body_edges import without_edge_dividers
from app.curated.contracts.common import Reason
from app.curated.contracts.edition_shape import EditionShape
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.shots import Ask, ask
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..column_items import body_items, src_key
from ..exhibit_shots import printable
from ..page_primitives import item_primitives

#: The groups a story's own ink rides on a reading page.
OWN_GROUPS = ("body:", "pull:", "caption:")


def _own(page: Page, story: str) -> list[Primitive]:
    """The story's own primitives on one page, in reading order."""
    return [
        one
        for one in page.primitives
        if one.item_id == story and (one.group_id or "").startswith(OWN_GROUPS)
    ]


def _depth(parts: Sequence[Primitive], top: int, height: int) -> float:
    """How much of the working height the parts' lowest ink reaches."""
    bottom = max((one.y_px + one.h_px for one in parts), default=top)
    return (bottom - top) / max(1, height)


def balance_last_spread(
    paper: PagePlan, frame: Frame, shape: EditionShape
) -> tuple[PagePlan, list[Reason]]:
    """Balance a read's last spread: whole items move back, and both pages end near one depth.

    A book sets a chapter's final spread this way instead of leaving a two-line last page. The
    move is only words the read already prints, in its own order, on its own two pages; a
    picture moves with its caption as one item. A two-column frame is left alone: its columns
    already balance, and a page-level shift there could overrun a column (the critic's own
    `balance.columns` rule covers the pair).
    """
    if len(frame.columns_px) != 1:
        return paper, []
    top_px = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    height = foot - top_px
    pages = list(paper.pages)
    by_n = {page.n: page for page in pages}
    reasons: list[Reason] = []
    moved_any = False
    for story in paper.printed_bodies:
        own_pages = sorted(
            {
                page.n
                for page in pages
                for one in page.primitives
                if one.item_id == story and (one.group_id or "").startswith(OWN_GROUPS)
            }
        )
        if len(own_pages) < 2 or own_pages[-1] != own_pages[-2] + 1:
            continue
        before, after = by_n[own_pages[-2]], by_n[own_pages[-1]]
        earlier, last = _own(before, story), _own(after, story)
        if not earlier or not last:
            continue
        fill_before = _depth(earlier, top_px, height)
        fill_after = _depth(last, top_px, height)
        if fill_after >= 1.0 - shape.empty_floor or fill_after > fill_before - 0.05:
            continue
        # Balance only what balance can make legal: a spread with less than two pages of
        # words would end both pages empty, so the last page keeps its offers instead.
        if fill_before + fill_after < 2.0 * (1.0 - shape.empty_floor):
            continue
        last_top = min(one.y_px for one in last)
        last_bottom = max(one.y_px + one.h_px for one in last)
        moved: list[Primitive] = []
        for one in sorted(earlier, key=lambda part: part.y_px, reverse=True):
            gain = one.h_px / height
            # A move improves the pair while it does not overshoot past the halfway point.
            if gain >= fill_before - fill_after - gain:
                continue
            if last_bottom + one.h_px > foot:
                continue
            moved.append(one)
            last_bottom += one.h_px
            fill_before -= gain
            fill_after += gain
            if fill_after >= fill_before - 0.05:
                break
        if not moved:
            continue
        moved_height = sum(one.h_px for one in moved)
        moved_ids = {id(one) for one in moved}
        shifted = [one.model_copy(update={"y_px": one.y_px + moved_height}) for one in last]
        # The moved items keep their own order and stack above the last page's own content.
        placed: list[Primitive] = []
        cursor = last_top
        for one in moved:
            placed.append(one.model_copy(update={"y_px": cursor}))
            cursor += one.h_px
        before = before.model_copy(
            update={"primitives": [one for one in before.primitives if id(one) not in moved_ids]}
        )
        after = after.model_copy(update={"primitives": [*placed, *shifted, *_furniture(after)]})
        by_n[before.n], by_n[after.n] = before, after
        moved_any = True
        reasons.append(
            Reason(
                kind="layout",
                code="page_end.balanced",
                params={
                    "item": story,
                    "from_page": before.n,
                    "to_page": after.n,
                    "moved_px": moved_height,
                    "fill_before": round(fill_before, 3),
                    "fill_after": round(fill_after, 3),
                },
            )
        )
    if not moved_any:
        return paper, []
    pages = [by_n[page.n] for page in paper.pages]
    return (
        paper.model_copy(
            update={
                "pages": pages,
                "reading_order": [
                    PrimitiveRef(page_n=page.n, index=index)
                    for page in pages
                    for index in range(len(page.primitives))
                ],
                "findings": [*paper.findings, *reasons],
            }
        ),
        reasons,
    )


def _furniture(page: Page) -> list[Primitive]:
    """The page's primitives that are not the story's own ink (folio, running head)."""
    return [one for one in page.primitives if not (one.group_id or "").startswith(OWN_GROUPS)]


def own_picture(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    story: str,
    *,
    printed_end: int,
    top: int,
    width: int,
    used: frozenset[str] | set[str],
    type_scale: TypeScale | None,
    min_px: int,
    max_px: int,
) -> tuple[list[Primitive], int, str] | None:
    """The article's own next picture, at its own size: the page's own material, never forced.

    A picture the article printed already is out (`used`); one the crop rules refuse is out
    (the block yields no picture part); one too short to earn its place is out. The first that
    survives prints above the last page's air, with its own caption.
    """
    item = facts.get(story)
    if item is None:
        return None
    # The read's own tail is a body derived from facts, so it keeps the body's edge rule
    # (`contracts.blocks`): the cut may leave an author's break at the head of the tail, and a
    # break at a column edge separates nothing. The same list is what `body_items` walks and
    # what `block_index` indexes, so an index can never point at another block.
    rest = tuple(without_edge_dividers(item.body[printed_end + 1 :]))
    if not rest:
        return None
    tail = item.model_copy(update={"body": rest})
    best: tuple[list[Primitive], int, str] | None = None
    used_keys = {src_key(src) for src in used}
    for one in body_items(style, tail, cuts, width, type_scale=type_scale):
        block = rest[one.block_index] if one.block_index is not None else None
        if block is None or block.kind != "image" or block.picture is None:
            continue
        picture = next(
            (
                part
                for part in one.parts
                if part.type == "picture" and part.src and src_key(part.src) not in used_keys
            ),
            None,
        )
        if picture is None:
            continue
        # D211/G36: a page-end picture is the article's own photograph, never its words, a
        # screenshot or another publication's cover. The crop rules name the two facts; a
        # picture with no subject prints whole, which is what this offer does.
        if not printable(block.picture):
            continue
        primitives, depth = item_primitives(one, 0, top, width)
        if depth < min_px or depth > max_px:
            continue
        # The hole asks the picture for its height (ADR-0116, ADR-0121 §2-3): the card's own
        # picture takes the box's aspect when a shot holds it, and the page states which shot it
        # drew or why no shot holds. A refusal keeps the honest shot's height.
        primitives, depth = _fill_hole(style, block.picture, primitives, depth, max_px)
        # Of the article's own pictures that fit, the deepest one prints (never a forced crop:
        # the material offers its sizes).
        if best is None or depth > best[1]:
            best = (primitives, depth, picture.src or "")
    return best


def _fill_hole(
    style: Style,
    picture: object,
    primitives: list[Primitive],
    depth: int,
    max_px: int,
) -> tuple[list[Primitive], int]:
    """Grow a page-end card's picture into the hole it was asked to fill, and state the shot.

    A picture part takes its box's HEIGHT only when a shot of that aspect keeps the subject: the
    material offers (`contracts/shots.offers`), the hole asks (`Ask(fill=True)`), and the choice
    states `shot.chosen {name, aspect}` or `shot.refused {name, cause}`. The reader draws the
    grown box with its centred `cover` crop, which is the window the negotiation measured, so the
    card is never a stretched picture and never a crop the picture did not offer.
    """
    part = next((one for one in primitives if one.type == "picture" and one.w_px), None)
    if part is None or max_px <= depth:
        return primitives, depth
    room = max_px - depth
    asked = part.h_px + room
    if asked <= part.h_px:
        return primitives, depth
    choice = ask(
        picture,  # type: ignore[arg-type]
        Ask(
            aspect=part.w_px / max(1, asked),
            prefer=tuple(style.shot_rules.prefer),
            fill=True,
            px=(part.w_px, asked),
            density=style.picture_density,
        ),
        style.shot_rules,
    )
    height = min(asked, round(part.w_px / max(1e-6, choice.aspect)))
    if height <= part.h_px:
        return primitives, depth
    reasons = (*((part.picture_scale.reasons) if part.picture_scale else ()), *choice.reasons)
    scale = (
        part.picture_scale.model_copy(update={"reasons": reasons})
        if part.picture_scale is not None
        else None
    )
    grown = part.model_copy(update={"h_px": height, "picture_scale": scale})
    out = [grown if one is part else one for one in primitives]
    return out, depth - part.h_px + height


def own_picture_reason(
    story: str, page: int, height: int, air_before: float, air_after: float
) -> Reason:
    """The article's own picture took the page end: the size it earned and the air it saved."""
    return Reason(
        kind="layout",
        code="page_end.own_picture",
        params={
            "item": story,
            "page": page,
            "height_px": height,
            "air_before": round(air_before, 3),
            "air_after": round(air_after, 3),
        },
    )


def designed_air(story: str, page: int, air_share: float, mark: str = "end") -> Reason:
    """A page that keeps its air states it: the mark set in a calm field, never a silent hole.

    `mark` is the close the page actually states: `end` where a cut read's mark is set in the
    field, `none` where the page's run ended without one and the air is all it has to state.
    """
    return Reason(
        kind="layout",
        code="page_end.designed_air",
        params={
            "item": story,
            "page": page,
            "air_share": round(air_share, 3),
            "mark": mark,
        },
    )
