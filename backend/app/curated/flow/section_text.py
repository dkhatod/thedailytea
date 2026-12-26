"""Measured text, rows and picture primitives for a procedural section.

Every measurement uses the style's own type table and the shipped cut tables, so a
text primitive carries the lines the reader draws and a picture primitive carries the
box its measured pixels hold. Nothing here reads a constant designer value or draws
outside the style's frames.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason, Tone
from app.curated.contracts.page_draw import Clip
from app.curated.contracts.page_plan import PictureRendition, Primitive, PrimitiveRole, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.procedural_section import SectionContract, SectionOffer, reason
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, break_lines

Box = tuple[int, int, int, int]


def _primitive_role(role_name: str) -> PrimitiveRole:
    sheet_roles: dict[str, PrimitiveRole] = {
        "sheet-title": "title",
        "sheet-meta": "credit",
        "sheet-deck": "deck",
        "sheet-row-num": "row",
        "sheet-row-title": "row",
        "sheet-row-duration": "row",
        "sheet-stats": "label",
        "sheet-swatch": "note",
        "sheet-masthead": "masthead",
        "sheet-folio": "folio",
        "sheet-colophon": "note",
    }
    if role_name in sheet_roles:
        return sheet_roles[role_name]
    if "label" in role_name or "kicker" in role_name or role_name == "section":
        return "label"
    if "title" in role_name:
        return "title"
    if "heading" in role_name:
        return "heading"
    if role_name == "deck":
        return "deck"
    if "credit" in role_name or role_name == "meta":
        return "credit"
    if role_name in ("row-title", "row-meta", "row"):
        return "row"
    if role_name.startswith("colophon"):
        return "note"
    return "body"


def _tone_for(role_name: str) -> Tone:
    return "accent" if role_name in ("label", "kicker", "section") else "ink"


def _spec(style: Style, frame: Frame, role_name: str):
    base = style.types.get(role_name)
    if base is None:
        raise ValueError(f"the style has no type role {role_name!r}")
    spec = frame.type_scale.spec(role_name, base)
    font = style.fonts.get(spec.cut)
    if font is None:
        raise ValueError(f"the style has no font row {spec.cut!r}")
    return spec, font.metrics_id


def measure_text(
    style: Style,
    frame: Frame,
    role_name: str,
    text: str,
    width: int,
    cuts: Mapping[str, Cut],
    findings: list[Reason] | None = None,
) -> tuple[list[TextLine], int, int, str] | None:
    """One text run's lines, height, leading and cut, measured at the width."""
    words = " ".join(text.split())
    if not words:
        return None
    spec, cut_id = _spec(style, frame, role_name)
    cut = cuts[cut_id]
    if spec.caps:
        words = words.upper()
    tracking = spec.tracking_px or 0.0
    found: list[Reason] = []
    rows = break_lines(
        words,
        cut,
        spec.size_px,
        width,
        tracking_px=tracking,
        findings=found,
    )
    if findings is not None:
        findings.extend(found)
    if not rows:
        return None
    lines = [TextLine(text=row.text, width_px=min(width, round(row.width_px))) for row in rows]
    line_px = round(spec.line_px)
    return lines, len(lines) * line_px, line_px, cut_id


def text_primitive(
    style: Style,
    frame: Frame,
    role_name: str,
    text: str,
    *,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    item_id: str | None = None,
    group_id: str | None = None,
    findings: list[Reason] | None = None,
) -> tuple[Primitive, Box] | None:
    measured = measure_text(style, frame, role_name, text, width, cuts, findings)
    if measured is None:
        return None
    lines, height, line_px, cut_id = measured
    spec, _ = _spec(style, frame, role_name)
    primitive = Primitive(
        type="text",
        role=_primitive_role(role_name),
        tone=_tone_for(role_name),
        cut=cut_id,
        size_px=spec.size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        x_px=x,
        y_px=y,
        w_px=int(width),
        h_px=int(height),
        lines=lines,
        item_id=item_id,
        group_id=group_id,
    )
    return primitive, (x, y, width, height)


def rows_primitive(
    style: Style,
    frame: Frame,
    role_name: str,
    rows: Sequence[str],
    *,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    item_id: str,
    group_id: str,
    findings: list[Reason] | None = None,
) -> tuple[Primitive, Box] | None:
    all_lines: list[TextLine] = []
    line_px = 0
    cut_id = ""
    for row in rows:
        measured = measure_text(style, frame, role_name, row, width, cuts, findings)
        if measured is None:
            continue
        lines, _height, row_line_px, row_cut = measured
        all_lines.extend(lines)
        line_px = row_line_px
        cut_id = row_cut
    if not all_lines:
        return None
    spec, _ = _spec(style, frame, role_name)
    height = len(all_lines) * line_px
    primitive = Primitive(
        type="rows",
        role="row",
        tone="ink",
        cut=cut_id,
        size_px=spec.size_px,
        line_px=line_px,
        x_px=x,
        y_px=y,
        w_px=width,
        h_px=height,
        lines=all_lines,
        item_id=item_id,
        group_id=group_id,
    )
    return primitive, (x, y, width, height)


def rows_columns_primitive(
    style: Style,
    frame: Frame,
    role_name: str,
    rows: Sequence[str],
    *,
    x: int,
    y: int,
    width: int,
    columns: int,
    gap: int,
    cuts: Mapping[str, Cut],
    item_id: str,
    group_id: str,
    findings: list[Reason] | None = None,
) -> tuple[list[Primitive], Box, int] | None:
    if not rows:
        return None
    cols = max(1, min(columns, len(rows)))
    col_width = (width - gap * (cols - 1)) // cols
    measured_rows: list[tuple[list[TextLine], int, int, str]] = []
    for row in rows:
        measured = measure_text(style, frame, role_name, row, col_width, cuts, findings)
        if measured is not None:
            measured_rows.append(measured)
    if not measured_rows:
        return None
    per = math.ceil(len(measured_rows) / cols)
    primitives: list[Primitive] = []
    deepest = y
    for column in range(cols):
        chunk = measured_rows[column * per : (column + 1) * per]
        if not chunk:
            continue
        lines: list[TextLine] = []
        line_px = chunk[0][2]
        cut_id = chunk[0][3]
        for one_lines, _height, _line_px, _cut in chunk:
            lines.extend(one_lines)
        spec, _ = _spec(style, frame, role_name)
        height = len(lines) * line_px
        col_x = x + column * (col_width + gap)
        primitives.append(
            Primitive(
                type="rows",
                role="row",
                tone="ink",
                cut=cut_id,
                size_px=spec.size_px,
                line_px=line_px,
                x_px=col_x,
                y_px=y,
                w_px=int(col_width),
                h_px=int(height),
                lines=lines,
                item_id=item_id,
                group_id=group_id,
            )
        )
        deepest = max(deepest, y + height)
    return primitives, (x, y, width, max(1, deepest - y)), max(1, deepest - y)


def _seed_delta(section_id: str, seed: int, offer_id: str, index: int, jitter: int) -> int:
    digest = hashlib.sha256(f"{section_id}|{seed}|picture|{offer_id}".encode()).digest()
    return (digest[index] % (2 * jitter + 1)) - jitter


def placed_picture(
    style: Style,
    contract: SectionContract,
    offer: SectionOffer,
    *,
    x: int,
    y: int,
    max_width: int,
    max_height: int,
    min_x: int,
    max_right: int,
    section_id: str,
    seed: int,
    group_id: str,
    reasons: list[Reason],
) -> tuple[Primitive, Box] | None:
    """One picture primitive sized by its measured pixels, never upscaled, with its clip."""
    picture = offer.picture
    if picture is None:
        reasons.append(reason("image_unavailable", "layout", source=offer.id, cause="no_picture"))
        return None
    facts = of(picture)
    refusal = facts.affordance.refusal
    url = (picture.url or "").strip()
    capacity = facts.capacity
    native_w, native_h = capacity.px_w, capacity.px_h
    if refusal is not None or not url or not native_w or not native_h:
        cause = str(refusal) if refusal is not None else ("no_url" if not url else "unmeasured")
        reasons.append(reason("image_unavailable", "layout", source=offer.id, cause=cause))
        return None
    native_w, native_h = int(native_w), int(native_h)
    width = min(max_width, native_w)
    height = round(width * native_h / native_w)
    if height > max_height:
        height = max_height
        width = round(height * native_w / native_h)
    if width < 1 or height < 1:
        reasons.append(reason("image_unavailable", "layout", source=offer.id, cause="no_room"))
        return None
    jitter = contract.layout.seed_jitter_px
    if jitter > 0:
        delta_w = _seed_delta(section_id, seed, offer.id, 0, jitter)
        candidate = max(1, min(width + delta_w, max_width, native_w))
        if candidate != width:
            width = candidate
            height = round(width * native_h / native_w)
            if height > max_height:
                height = max_height
                width = round(height * native_w / native_h)
        delta_x = _seed_delta(section_id, seed, offer.id, 1, jitter)
        left = max(min_x, min(max_right - width, x + delta_x))
        reasons.append(
            reason(
                "seed_applied",
                "layout",
                source=offer.id,
                seed=seed,
                module="picture",
                delta_w=delta_w,
                delta_x=left - x,
                width_px=width,
                x_px=left,
            )
        )
        x = left
    density = style.picture_density
    need_w = round(width * density)
    need_h = round(height * density)
    content_hash = facts.content_hash or "unmeasured"
    src = url
    rendition = None
    if facts.renditions:
        holding = [one for one in facts.renditions if one.w_px >= need_w and one.h_px >= need_h]
        chosen = (
            min(holding, key=lambda one: (one.w_px * one.h_px, one.w_px, one.h_px, one.url))
            if holding
            else max(
                facts.renditions,
                key=lambda one: (one.w_px * one.h_px, one.w_px, one.h_px, one.url),
            )
        )
        if not holding:
            reasons.append(
                reason(
                    "below_density",
                    "rendition",
                    source=offer.id,
                    w_px=chosen.w_px,
                    h_px=chosen.h_px,
                    need_w=need_w,
                    need_h=need_h,
                )
            )
        src = chosen.url
        rendition = PictureRendition(
            w_px=chosen.w_px,
            h_px=chosen.h_px,
            box_px=(width, height),
            content_box=chosen.content_box,
        )
        reasons.append(
            reason(
                "selected",
                "rendition",
                source=offer.id,
                w_px=chosen.w_px,
                h_px=chosen.h_px,
                need_w=need_w,
                need_h=need_h,
                content_hash=content_hash,
            )
        )
    else:
        reasons.append(
            reason("single_file", "rendition", source=offer.id, content_hash=content_hash)
        )
    clip = None
    cutout = facts.cutout
    if contract.allow_cutout and cutout is not None:
        holds = cutout.holds_px or cutout.px_w
        if holds >= width:
            clip = Clip(
                cutout_src=cutout.url,
                cutout_model=cutout.model,
                holds_px=holds,
            )
            reasons.append(
                reason(
                    "cutout_applied",
                    "layout",
                    source=offer.id,
                    model=cutout.model,
                    holds_px=holds,
                    need_px=width,
                )
            )
        else:
            reasons.append(
                reason(
                    "mask_too_small",
                    "clip",
                    source=offer.id,
                    holds_px=holds,
                    need_px=width,
                )
            )
    elif not contract.allow_cutout and cutout is not None:
        reasons.append(
            reason("cutout_not_authorized", "layout", source=offer.id, model=cutout.model)
        )
    sized_reason = reason(
        "image_sized",
        "layout",
        source=offer.id,
        native_w=native_w,
        native_h=native_h,
        drawn_w=width,
        drawn_h=height,
    )
    scale = stated(
        (native_w, native_h),
        (width, height),
        fit="cover",
        role="detail",
        reasons=(sized_reason,),
    )
    alt = offer.facts.alt or picture.caption or offer.facts.caption or offer.facts.title or None
    primitive = Primitive(
        type="picture",
        role="picture",
        tone="ink",
        x_px=x,
        y_px=y,
        w_px=width,
        h_px=height,
        alt=alt,
        src=src,
        picture_item_id=offer.id,
        item_id=offer.id,
        group_id=group_id,
        picture_scale=scale,
        picture_rendition=rendition,
        clip=clip,
    )
    return primitive, (x, y, width, height)


def lines_primitive(
    style: Style,
    frame: Frame,
    role_name: str,
    measured: tuple[list[TextLine], int, int, str],
    *,
    x: int,
    y: int,
    width: int,
    item_id: str | None = None,
    group_id: str | None = None,
) -> tuple[Primitive, Box]:
    lines, height, line_px, cut_id = measured
    spec, _ = _spec(style, frame, role_name)
    primitive = Primitive(
        type="text",
        role=_primitive_role(role_name),
        tone=_tone_for(role_name),
        cut=cut_id,
        size_px=spec.size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        x_px=x,
        y_px=y,
        w_px=width,
        h_px=height,
        lines=lines,
        item_id=item_id,
        group_id=group_id,
    )
    return primitive, (x, y, width, height)


def word(style: Style, key: str, **values: object) -> str:
    template = style.labels.get(key)
    if not template:
        return ""
    try:
        return template.format(**values)
    except (KeyError, IndexError, ValueError):
        return ""


def add_text(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    offer: SectionOffer,
    primitives: list[Primitive],
    boxes: dict[str, Box],
    role: str,
    text: str,
    *,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    part: str,
    group_id: str,
    findings: list[Reason],
    aliases: Sequence[str] = (),
) -> int:
    del contract
    placed = text_primitive(
        style,
        frame,
        role,
        text,
        x=x,
        y=y,
        width=width,
        cuts=cuts,
        item_id=offer.id,
        group_id=group_id,
        findings=findings,
    )
    if placed is None:
        return 0
    primitive, box = placed
    primitives.append(primitive)
    boxes[part] = box
    for alias in aliases:
        boxes[alias] = box
    return box[3]


__all__ = [
    "Box",
    "add_text",
    "lines_primitive",
    "measure_text",
    "placed_picture",
    "rows_columns_primitive",
    "rows_primitive",
    "text_primitive",
    "word",
]
