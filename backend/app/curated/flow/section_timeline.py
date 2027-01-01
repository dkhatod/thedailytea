"""Start-time strip and list fallback for an events block in a procedural section."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.curated.contracts.common import Reason
from app.curated.contracts.page_draw import ShapeGeometry
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionEvent,
    SectionOffer,
    reason,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .section_result import BuiltBlock
from .section_text import (
    Box,
    lines_primitive,
    measure_text,
    rows_primitive,
    word,
)
from .section_text import (
    add_text as _add,
)


def _parse_instant(raw: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def _timeline_recipe(style: Style, contract: SectionContract):
    if contract.presentation is None:
        return None
    return style.presentation.recipes.timeline.get(contract.presentation.timeline)


def _time_label(moment: datetime, event: SectionEvent, recipe) -> str:
    fmt = "%d %b" if recipe is not None and recipe.tick_scale == "date" else "%H:%M"
    text = moment.strftime(fmt)
    if recipe is not None and recipe.end_policy == "stated" and event.end:
        end = _parse_instant(event.end)
        if end is not None and moment.tzinfo is not None:
            text += "\u2013" + end.astimezone(moment.tzinfo).strftime(fmt)
    return text


def _detail(event: SectionEvent, recipe) -> str:
    parts: list[str] = []
    if (recipe is None or recipe.venue_policy == "stated") and event.venue:
        parts.append(event.venue)
    if event.credits:
        parts.append(", ".join(event.credits))
    if event.body:
        parts.append(event.body)
    return " \u00b7 ".join(parts)


def events_block(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    offer: SectionOffer,
    *,
    x: int,
    y: int,
    width: int,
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
    if facts.title:
        y += _add(
            style,
            frame,
            contract,
            offer,
            primitives,
            boxes,
            roles.heading,
            facts.title,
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
    recipe = _timeline_recipe(style, contract)
    order_of = {event.id: index for index, event in enumerate(facts.events)}
    word_key = recipe.undated.word_key if recipe is not None else "section.event.undated"
    zone_name = facts.zone or ""
    try:
        zone = ZoneInfo(zone_name) if zone_name else None
    except ZoneInfoNotFoundError:
        zone = None
    parsed: list[tuple[datetime, int, SectionEvent]] = []
    undated: list[tuple[int, SectionEvent]] = []
    for index, event in enumerate(facts.events):
        instant = _parse_instant(event.at)
        if instant is not None:
            parsed.append((instant, index, event))
        elif not event.at:
            undated.append((index, event))
    parsed.sort(key=lambda one: (one[0], one[1], one[2].id))
    if zone is not None and parsed:
        try:
            local = [(instant.astimezone(zone), index, event) for instant, index, event in parsed]
        except (ValueError, OverflowError):
            local = []
        if local:
            local.sort(key=lambda one: (one[0], one[1], one[2].id))
            origin = local[0][0]
            latest = local[-1][0]
            span = (latest - origin).total_seconds() / 60.0
            if span <= 0:
                reasons.append(
                    reason(
                        "timeline_list_only",
                        "layout",
                        source=offer.id,
                        events=len(local),
                        cause="zero_span",
                    )
                )
                rows = [
                    (
                        f"{event.label} \u00b7 {_time_label(moment, event, recipe)}"
                        + (f" \u00b7 {detail}" if (detail := _detail(event, recipe)) else "")
                    )
                    for moment, _index, event in local
                ]
                marker = word(style, word_key) if undated else ""
                for _index, event in undated:
                    rows.append(f"{event.label} \u00b7 {marker}")
                if undated:
                    reasons.append(
                        reason(
                            "event_undated",
                            "layout",
                            source=offer.id,
                            events=len(undated),
                            word_key=word_key,
                        )
                    )
                y += layout.gap_px
                placed = rows_primitive(
                    style,
                    frame,
                    roles.meta,
                    rows,
                    x=x,
                    y=y,
                    width=width,
                    cuts=cuts,
                    item_id=offer.id,
                    group_id=group_id,
                    findings=findings,
                )
                if placed is not None:
                    primitive, box = placed
                    primitives.append(primitive)
                    boxes["timeline"] = box
                    y = box[1] + box[3]
                return BuiltBlock(
                    source_id=offer.id,
                    kind="start_times",
                    primitives=primitives,
                    boxes=boxes,
                    height=max(0, y - start),
                )
            y += layout.gap_px
            pad = layout.timeline_pad_px
            x0 = x + pad
            x1 = x + width - pad
            span_px = max(1, x1 - x0)
            dots: list[tuple[int, list[SectionEvent]]] = []
            for moment, _index, event in local:
                minutes = (moment - origin).total_seconds() / 60.0
                dot_x = x0 + round(span_px * minutes / span)
                if dots and dots[-1][0] == dot_x:
                    dots[-1][1].append(event)
                else:
                    dots.append((dot_x, [event]))
            placements: list[tuple[int, SectionEvent, int, int, tuple[list, int, int, str]]] = []
            for dot_x, events in dots:
                for event in events:
                    measured = measure_text(
                        style, frame, roles.meta, event.label, width, cuts, findings
                    )
                    if measured is None:
                        continue
                    label_lines, label_h, _line_px, _cut = measured
                    measured_w = max(
                        (line.width_px for line in label_lines),
                        default=0,
                    )
                    left = max(x, min(x + width - measured_w, dot_x - measured_w // 2))
                    placements.append((left, event, measured_w, label_h, measured))
            lanes: list[list[tuple[int, SectionEvent, int, int, tuple[list, int, int, str]]]]
            lanes = []
            lane_ends: list[int] = []
            lane_heights: list[int] = []
            label_gap = layout.timeline_label_gap_px
            for left, event, label_w, label_h, measured in sorted(
                placements,
                key=lambda one: (one[0], order_of.get(one[1].id, 0), one[1].id),
            ):
                chosen_lane = None
                for index, end in enumerate(lane_ends):
                    if left >= end + label_gap:
                        chosen_lane = index
                        break
                if chosen_lane is None:
                    lanes.append([])
                    lane_ends.append(0)
                    lane_heights.append(0)
                    chosen_lane = len(lanes) - 1
                lanes[chosen_lane].append((left, event, label_w, label_h, measured))
                lane_ends[chosen_lane] = max(lane_ends[chosen_lane], left + label_w)
                lane_heights[chosen_lane] = max(lane_heights[chosen_lane], label_h)
            lane_tops: list[int] = []
            cursor = y
            for height in lane_heights:
                lane_tops.append(cursor)
                cursor += height + label_gap
            for lane_index, lane in enumerate(lanes):
                for left, _event, label_w, _label_h, measured in lane:
                    primitive, _box = lines_primitive(
                        style,
                        frame,
                        roles.meta,
                        measured,
                        x=left,
                        y=lane_tops[lane_index],
                        width=label_w,
                        item_id=offer.id,
                        group_id=group_id,
                    )
                    primitives.append(primitive)
            axis_y = cursor + layout.timeline_gap_px
            radius = layout.timeline_dot_px
            axis = Primitive(
                type="rule",
                role="rule",
                tone="ink",
                x_px=x0,
                y_px=axis_y,
                w_px=max(1, x1 - x0),
                h_px=1,
                item_id=offer.id,
                group_id=group_id,
            )
            primitives.append(axis)
            marks = [
                ShapeGeometry(
                    kind="circle",
                    cx=float(dot_x - x0),
                    cy=float(radius),
                    r=float(radius),
                    fill="accent",
                )
                for dot_x, _events in dots
            ]
            dot_primitive = Primitive(
                type="shape",
                role="marks",
                tone="accent",
                x_px=x0,
                y_px=axis_y - radius,
                w_px=max(1, x1 - x0),
                h_px=radius * 2,
                shape=tuple(marks),
                item_id=offer.id,
                group_id=group_id,
            )
            primitives.append(dot_primitive)
            unique: list[tuple[int, str]] = []
            seen: set[str] = set()
            for moment, _index, event in local:
                key = _time_label(moment, event, recipe)
                if key in seen:
                    continue
                seen.add(key)
                minutes = (moment - origin).total_seconds() / 60.0
                dot_x = x0 + round(span_px * minutes / span)
                unique.append((dot_x, key))
            time_lanes: list[list[tuple[int, int, int, tuple[list, int, int, str]]]] = []
            time_ends: list[int] = []
            for dot_x, label_text in unique:
                measured = measure_text(style, frame, roles.meta, label_text, width, cuts, findings)
                if measured is None:
                    continue
                label_w = max((line.width_px for line in measured[0]), default=0)
                left = max(x, min(x + width - label_w, dot_x - label_w // 2))
                placed_lane = None
                for index, end in enumerate(time_ends):
                    if left >= end + label_gap:
                        placed_lane = index
                        break
                if placed_lane is None:
                    time_lanes.append([])
                    time_ends.append(0)
                    placed_lane = len(time_lanes) - 1
                time_lanes[placed_lane].append((left, dot_x, label_w, measured))
                time_ends[placed_lane] = max(time_ends[placed_lane], left + label_w)
            time_cursor = axis_y + radius + layout.timeline_label_gap_px
            time_measured = measure_text(style, frame, roles.meta, "00:00", width, cuts)
            time_line_px = time_measured[2] if time_measured is not None else 0
            for lane_index, lane in enumerate(time_lanes):
                for left, _dot_x, label_w, measured in lane:
                    primitive, _box = lines_primitive(
                        style,
                        frame,
                        roles.meta,
                        measured,
                        x=left,
                        y=time_cursor + lane_index * time_line_px,
                        width=label_w,
                        item_id=offer.id,
                        group_id=group_id,
                    )
                    primitives.append(primitive)
            end_y = time_cursor + max(1, len(time_lanes)) * time_line_px
            details = [
                f"{event.label} \u00b7 {detail}"
                for _moment, _index, event in local
                if (detail := _detail(event, recipe))
            ]
            marker = word(style, word_key) if undated else ""
            for _index, event in undated:
                details.append(f"{event.label} \u00b7 {marker}")
            if undated:
                reasons.append(
                    reason(
                        "event_undated",
                        "layout",
                        source=offer.id,
                        events=len(undated),
                        word_key=word_key,
                    )
                )
            if details:
                placed = rows_primitive(
                    style,
                    frame,
                    roles.meta,
                    details,
                    x=x,
                    y=end_y + layout.gap_px,
                    width=width,
                    cuts=cuts,
                    item_id=offer.id,
                    group_id=group_id,
                    findings=findings,
                )
                if placed is not None:
                    _primitive, detail_box = placed
                    primitives.append(_primitive)
                    end_y = detail_box[1] + detail_box[3]
                    boxes["timeline_detail"] = detail_box
            timeline_box = (x, y - layout.gap_px, width, max(0, end_y - (y - layout.gap_px)))
            boxes["timeline"] = timeline_box
            return BuiltBlock(
                source_id=offer.id,
                kind="start_times",
                primitives=primitives,
                boxes=boxes,
                height=max(0, end_y - start),
            )
    reasons.append(
        reason(
            "timeline_list_only",
            "layout",
            source=offer.id,
            events=len(parsed),
            cause="zone_unavailable",
        )
    )
    rows = [f"{event.label} {event.at}" for _instant, _index, event in parsed]
    if undated:
        marker = word(style, word_key)
        rows.extend(f"{event.label} {marker}" for _index, event in undated)
        reasons.append(
            reason(
                "event_undated",
                "layout",
                source=offer.id,
                events=len(undated),
                word_key=word_key,
            )
        )
    y += layout.gap_px
    placed = rows_primitive(
        style,
        frame,
        roles.meta,
        rows,
        x=x,
        y=y,
        width=width,
        cuts=cuts,
        item_id=offer.id,
        group_id=group_id,
        findings=findings,
    )
    if placed is not None:
        primitive, box = placed
        primitives.append(primitive)
        boxes["timeline"] = box
        y = box[1] + box[3]
    return BuiltBlock(
        source_id=offer.id,
        kind="start_times",
        primitives=primitives,
        boxes=boxes,
        height=max(0, y - start),
    )
