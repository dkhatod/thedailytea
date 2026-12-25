"""Atomic blocks for a procedural section, selected by declared capabilities.

Each block is one source's complete material: ordered rows keep their cover, metadata,
ordered rows and credits contiguous; prose keeps title, deck, byline and whole paragraphs;
a picture keeps its plate, caption and credit. Blocks measure with the style's own type
roles and never shrink body type or split a paragraph.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionInput,
    SectionOffer,
    reason,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .section_result import BuiltBlock
from .section_text import (
    Box,
    measure_text,
    placed_picture,
    rows_columns_primitive,
    text_primitive,
    word,
)
from .section_text import (
    add_text as _add,
)
from .section_timeline import events_block


def _sizes(
    contract: SectionContract,
    *,
    form: str,
    block_form: str,
    is_featured: bool,
    is_hero: bool,
    width: int,
    content_height: int,
) -> tuple[int, int]:
    layout = contract.layout
    if block_form == "picture" and (is_hero or is_featured):
        if form == "plate_hero":
            return int(width * layout.picture_width_share), int(
                content_height * layout.picture_height_share
            )
        return int(width * layout.band_width_share), int(content_height * layout.band_height_share)
    if block_form == "ordered_rows" and (is_hero or is_featured) and form != "essay_lead":
        if form == "band_hero":
            return int(width * layout.band_width_share), int(
                content_height * layout.band_height_share
            )
        return int(width * layout.picture_width_share), int(
            content_height * layout.picture_height_share
        )
    return int(width * layout.cover_width_share), int(content_height * layout.cover_height_share)


def _ordered_rows(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    input_: SectionInput,
    offer: SectionOffer,
    *,
    form: str,
    is_featured: bool,
    is_hero: bool,
    x: int,
    y: int,
    width: int,
    content_height: int,
    cuts: Mapping[str, Cut],
    group_id: str,
    reasons: list[Reason],
    findings: list[Reason],
) -> BuiltBlock:
    start = y
    primitives: list[Primitive] = []
    boxes: dict[str, Box] = {}
    facts = offer.facts
    roles = contract.type_roles
    layout = contract.layout
    max_w, max_h = _sizes(
        contract,
        form=form,
        block_form="ordered_rows",
        is_featured=is_featured,
        is_hero=is_hero,
        width=width,
        content_height=content_height,
    )
    picture = (
        placed_picture(
            style,
            contract,
            offer,
            x=x,
            y=y,
            max_width=max_w,
            max_height=max_h,
            min_x=frame.margin_left_px,
            max_right=frame.margin_left_px + width,
            section_id=input_.id,
            seed=input_.seed,
            group_id=group_id,
            reasons=reasons,
        )
        if offer.picture is not None
        else None
    )
    if picture is not None:
        primitive, box = picture
        primitives.append(primitive)
        boxes["picture"] = box
        boxes["cover"] = box
        y = box[1] + box[3] + layout.caption_gap_px
    title = facts.title or ""
    y += _add(
        style,
        frame,
        contract,
        offer,
        primitives,
        boxes,
        roles.title if is_featured else roles.heading,
        title,
        x=x,
        y=y,
        width=width,
        cuts=cuts,
        part="title",
        group_id=group_id,
        findings=findings,
    )
    sep = style.labels.get("section.meta_sep", " / ")
    meta = sep.join(part for part in facts.meta if part)
    if meta:
        y += layout.gap_px if boxes else 0
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.meta,
            meta,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="meta",
            group_id=group_id,
            findings=findings,
        )
    if facts.deck:
        y += layout.gap_px
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.deck,
            facts.deck,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="deck",
            group_id=group_id,
            findings=findings,
        )
    if facts.rows:
        y += layout.gap_px
        label = word(style, "section.tracks")
        if label:
            y += _add(
                style,
                frame,
                contract,
                offer,
                primitives,
                boxes,
                roles.kicker,
                label,
                x=x,
                y=y,
                width=width,
                cuts=cuts,
                part="tracks_label",
                group_id=group_id,
                findings=findings,
            )
            y += layout.credit_gap_px
        rows = [f"{number:02d} {row}" for number, row in enumerate(facts.rows, start=1)]
        placed = rows_columns_primitive(
            style,
            frame,
            roles.track,
            rows,
            x=x,
            y=y,
            width=width,
            columns=layout.track_columns,
            gap=layout.track_gap_px,
            cuts=cuts,
            item_id=offer.id,
            group_id=group_id,
            findings=findings,
        )
        if placed is None:
            reasons.append(
                reason("layout", "tracklist_unmeasurable", source=offer.id, tracks=len(rows))
            )
        else:
            prims, box, height = placed
            primitives.extend(prims)
            boxes["tracklist"] = box
            y = box[1] + height
    credit_sep = style.labels.get("section.credit_sep", " · ")
    credits = [c for c in (offer.picture.credit if offer.picture else None, facts.credit) if c]
    credits.extend(facts.credits)
    credit_text = credit_sep.join(dict.fromkeys(credits))
    if credit_text:
        y += layout.gap_px
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.credit,
            credit_text,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="credit",
            group_id=group_id,
            findings=findings,
            aliases=("credits",),
        )
    return BuiltBlock(
        source_id=offer.id,
        kind="ordered_rows",
        primitives=primitives,
        boxes=boxes,
        height=max(0, y - start),
    )


def _body(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    offer: SectionOffer,
    paragraphs: Sequence[str],
    *,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    group_id: str,
    findings: list[Reason],
) -> tuple[list[Primitive], int, int]:
    roles = contract.type_roles
    layout = contract.layout
    choices = len(frame.columns_px)
    columns = max(1, min(layout.body_columns, choices))
    if columns == 1:
        widths = [width]
    else:
        widths = list(frame.columns_px[:columns])
        if sum(widths) + frame.gutter_px * (columns - 1) > width:
            widths = [width]
            columns = 1
    xs: list[int] = []
    cursor = x
    for col_width in widths:
        xs.append(cursor)
        cursor += col_width + frame.gutter_px
    counts = [len(one.split()) for one in paragraphs]
    heights: list[int] = []
    measure_width = min(widths)
    for para in paragraphs:
        measured = measure_text(style, frame, roles.body, para, measure_width, cuts)
        heights.append(measured[1] if measured is not None else 0)
    gap = layout.paragraph_gap_px
    buckets: list[list[int]] = [[] for _ in range(columns)]
    count = len(heights)
    if count:
        used_cols = min(columns, count)
        prefix = [0]
        for height in heights:
            prefix.append(prefix[-1] + height)

        def column_height(start: int, end: int) -> int:
            items = end - start
            return prefix[end] - prefix[start] + gap * max(0, items - 1)

        infinity = 10**9
        table = [[infinity] * (count + 1) for _ in range(used_cols + 1)]
        split = [[0] * (count + 1) for _ in range(used_cols + 1)]
        table[0][0] = 0
        for cols in range(1, used_cols + 1):
            for end in range(cols, count + 1):
                for start in range(cols - 1, end):
                    value = max(table[cols - 1][start], column_height(start, end))
                    if value < table[cols][end]:
                        table[cols][end] = value
                        split[cols][end] = start
        bounds: list[tuple[int, int]] = []
        cursor = count
        for cols in range(used_cols, 0, -1):
            start = split[cols][cursor]
            bounds.append((start, cursor))
            cursor = start
        bounds.reverse()
        for col_index, (start, end) in enumerate(bounds):
            buckets[col_index] = list(range(start, end))
    primitives: list[Primitive] = []
    deepest = y
    for col_index, bucket in enumerate(buckets):
        if not bucket:
            continue
        col_width = widths[col_index]
        col_x = xs[col_index]
        cursor_y = y
        for position, para_index in enumerate(bucket):
            if position:
                cursor_y += gap
            placed = text_primitive(
                style,
                frame,
                roles.body,
                paragraphs[para_index],
                x=col_x,
                y=cursor_y,
                width=col_width,
                cuts=cuts,
                item_id=offer.id,
                group_id=group_id,
                findings=findings,
            )
            if placed is None:
                continue
            primitive, box = placed
            primitives.append(primitive)
            cursor_y = box[1] + box[3]
        deepest = max(deepest, cursor_y)
    return primitives, max(0, deepest - y), sum(counts)


def _prose(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    offer: SectionOffer,
    *,
    is_featured: bool,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    group_id: str,
    findings: list[Reason],
    paragraph_limit: int | None,
) -> BuiltBlock:
    start = y
    primitives: list[Primitive] = []
    boxes: dict[str, Box] = {}
    facts = offer.facts
    roles = contract.type_roles
    layout = contract.layout
    title_role = roles.title if is_featured else roles.heading
    y += _add(
        style,
        frame,
        contract,
        offer,
        primitives,
        boxes,
        title_role,
        facts.title or "",
        x=x,
        y=y,
        width=width,
        cuts=cuts,
        part="title",
        group_id=group_id,
        findings=findings,
    )
    if facts.deck:
        y += layout.gap_px
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.deck,
            facts.deck,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="deck",
            group_id=group_id,
            findings=findings,
        )
    meta_parts = [facts.byline or ""]
    if facts.reading_minutes:
        minutes_word = word(style, "section.read_minutes", n=facts.reading_minutes)
        if minutes_word:
            meta_parts.append(minutes_word)
    meta = style.labels.get("section.meta_sep", " / ").join(part for part in meta_parts if part)
    if meta:
        y += layout.gap_px
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.meta,
            meta,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="meta",
            group_id=group_id,
            findings=findings,
            aliases=("byline",),
        )
    paragraphs = tuple(p for p in facts.body if p.strip())
    chosen = paragraphs if paragraph_limit is None else paragraphs[: max(0, paragraph_limit)]
    total_words = sum(len(p.split()) for p in paragraphs)
    if chosen:
        y += layout.gap_px
        body_prims, body_h, words_kept = _body(
            style,
            frame,
            contract,
            offer,
            chosen,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            group_id=group_id,
            findings=findings,
        )
        if body_prims:
            primitives.extend(body_prims)
            body_box = (x, y, width, body_h)
            boxes["body"] = body_box
            y += body_h
            kept = len(chosen)
        else:
            words_kept = 0
            kept = 0
    else:
        kept = 0
        words_kept = 0
    return BuiltBlock(
        source_id=offer.id,
        kind="prose",
        primitives=primitives,
        boxes=boxes,
        height=max(0, y - start),
        used_paragraphs=kept,
        total_paragraphs=len(paragraphs),
        words_kept=words_kept,
        words_total=total_words,
    )


def _picture_block(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    input_: SectionInput,
    offer: SectionOffer,
    *,
    form: str,
    is_featured: bool,
    is_hero: bool,
    x: int,
    y: int,
    width: int,
    content_height: int,
    cuts: Mapping[str, Cut],
    group_id: str,
    reasons: list[Reason],
    findings: list[Reason],
) -> BuiltBlock:
    start = y
    primitives: list[Primitive] = []
    boxes: dict[str, Box] = {}
    facts = offer.facts
    roles = contract.type_roles
    layout = contract.layout
    max_w, max_h = _sizes(
        contract,
        form=form,
        block_form="picture",
        is_featured=is_featured,
        is_hero=is_hero,
        width=width,
        content_height=content_height,
    )
    picture = placed_picture(
        style,
        contract,
        offer,
        x=x,
        y=y,
        max_width=max_w,
        max_height=max_h,
        min_x=frame.margin_left_px,
        max_right=frame.margin_left_px + width,
        section_id=input_.id,
        seed=input_.seed,
        group_id=group_id,
        reasons=reasons,
    )
    if picture is not None:
        primitive, box = picture
        primitives.append(primitive)
        boxes["picture"] = box
        boxes["image"] = box
        y = box[1] + box[3] + layout.caption_gap_px
    caption = facts.caption or (offer.picture.caption if offer.picture else None) or ""
    if caption:
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.meta,
            caption,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="caption",
            group_id=group_id,
            findings=findings,
        )
        y += layout.credit_gap_px
    credit = facts.credit or (offer.picture.credit if offer.picture else None) or ""
    if credit:
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.credit,
            credit,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            part="credit",
            group_id=group_id,
            findings=findings,
        )
    return BuiltBlock(
        source_id=offer.id,
        kind="picture",
        primitives=primitives,
        boxes=boxes,
        height=max(0, y - start),
    )


def build_block(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    input_: SectionInput,
    offer: SectionOffer,
    *,
    form: str,
    block_form: str,
    is_featured: bool,
    is_hero: bool,
    x: int,
    y: int,
    width: int,
    content_height: int,
    cuts: Mapping[str, Cut],
    reasons: list[Reason],
    findings: list[Reason],
    paragraph_limit: int | None = None,
) -> BuiltBlock:
    group_id = f"block:{offer.id}"
    if block_form == "ordered_rows":
        return _ordered_rows(
            style,
            frame,
            contract,
            input_,
            offer,
            form=form,
            is_featured=is_featured,
            is_hero=is_hero,
            x=x,
            y=y,
            width=width,
            content_height=content_height,
            cuts=cuts,
            group_id=group_id,
            reasons=reasons,
            findings=findings,
        )
    if block_form == "prose":
        return _prose(
            style,
            frame,
            contract,
            offer,
            is_featured=is_featured,
            x=x,
            y=y,
            width=width,
            cuts=cuts,
            group_id=group_id,
            findings=findings,
            paragraph_limit=paragraph_limit,
        )
    if block_form == "picture":
        return _picture_block(
            style,
            frame,
            contract,
            input_,
            offer,
            form=form,
            is_featured=is_featured,
            is_hero=is_hero,
            x=x,
            y=y,
            width=width,
            content_height=content_height,
            cuts=cuts,
            group_id=group_id,
            reasons=reasons,
            findings=findings,
        )
    return events_block(
        style,
        frame,
        contract,
        offer,
        x=x,
        y=y,
        width=width,
        cuts=cuts,
        group_id=group_id,
        reasons=reasons,
        findings=findings,
    )


__all__ = ["BuiltBlock", "build_block"]
