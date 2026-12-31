"""Continuation, title, measured text and fill layout invariants (inspect-only)."""

from __future__ import annotations

from collections import defaultdict

from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_geometry import FOLIO_ROLE, measured_slack, page_content
from app.curated.contracts.page_plan import Page, Primitive

from .geometry import (
    OUTSIDE_PX,
    TOLERANCE_PX,
    Box,
    boxes_of,
    column_bottoms,
    furniture_area,
)
from .invariant_model import (
    BLIND_COLUMN_BALANCE_RATIO,
    BLIND_COLUMN_HOLE_SHARE,
    BLIND_INTERIOR_GAP_SHARE,
    BLIND_TRAILING_SHARE,
    DISPLAY_WIDOW_PX,
    ELLIPSIS,
    InvariantFinding,
    _continues_story,
    _finding,
    _map_rows,
    _norm,
    _story_ids,
    _text_of,
)
from .rules import space as space_rules
from .rules.rule_finding import Context


def _continuation(ctx: Context, findings: list[InvariantFinding]) -> None:
    plan = ctx.plan
    phrase = ctx.style.labels.get("continue.from", "Continued from page {n}")
    previous: Page | None = None
    for page in plan.pages:
        expected = bool(previous) and any(
            _continues_story(previous.primitives, one) for one in page.primitives
        )
        marks = [one for one in page.primitives if (one.group_id or "") == "continuation:mark"]
        if expected and not marks:
            shared = (
                sorted(_story_ids(previous.primitives) & _story_ids(page.primitives))
                if previous
                else []
            )
            findings.append(
                _finding(
                    "continuation.chain",
                    page.n,
                    plan.frame_id,
                    value=0,
                    threshold=1,
                    check="marker_missing",
                    story=shared[0] if shared else "",
                )
            )
        elif marks and not expected:
            findings.append(
                _finding(
                    "continuation.chain",
                    page.n,
                    plan.frame_id,
                    value=1,
                    threshold=0,
                    check="marker_extra",
                )
            )
        elif marks and previous is not None:
            said = " ".join(_text_of(marks[0]).split())
            want = phrase.format(n=previous.n)
            if said != want:
                findings.append(
                    _finding(
                        "continuation.chain",
                        page.n,
                        plan.frame_id,
                        value=said[:40],
                        threshold=want[:40],
                        check="marker_text",
                        from_page=previous.n,
                    )
                )
        previous = page


def _band(ctx: Context, findings: list[InvariantFinding]) -> None:
    plan = ctx.plan
    story_by_page = {page.n: _story_ids(page.primitives) for page in plan.pages}
    band_seen: dict[str, list[int]] = defaultdict(list)
    for page in plan.pages:
        bands = [one for one in page.primitives if _is_band(one)]
        if not bands:
            continue
        later: set[str] = set()
        for later_page in plan.pages:
            if later_page.n > page.n:
                later |= story_by_page[later_page.n]
        band_ids = {
            one.item_id for one in bands if isinstance(one.item_id, str) and one.item_id
        } | {
            one.open_item_id
            for one in bands
            if isinstance(one.open_item_id, str) and one.open_item_id
        }
        for item_id in sorted(band_ids):
            band_seen[item_id].append(page.n)
        struck = (story_by_page[page.n] & later) | (band_ids & later)
        if struck:
            findings.append(
                _finding(
                    "band.story_boundary",
                    page.n,
                    plan.frame_id,
                    value=len(struck),
                    threshold=0,
                    check="band_mid_story",
                    stories=len(struck),
                    band_items=len(band_ids),
                )
            )
    for item_id, pages in sorted(band_seen.items()):
        if len(pages) > 1:
            findings.append(
                _finding(
                    "band.story_boundary",
                    pages[1],
                    plan.frame_id,
                    value=len(pages),
                    threshold=1,
                    check="band_item_twice",
                    item=item_id,
                    pages=pages,
                )
            )


def _is_band(primitive: Primitive) -> bool:
    group = primitive.group_id or ""
    return group.startswith(("band:", "preview:band:", "preview:band-rows:"))


def _title_policy(ctx: Context, findings: list[InvariantFinding]) -> None:
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.role not in ("title", "heading") or not primitive.lines:
                continue
            lines = [line.text for line in primitive.lines]
            printed_raw = " ".join(line.strip() for line in lines).strip()
            printed = _norm(printed_raw)
            facts = ctx.facts.get(primitive.item_id or "")
            if facts is not None and facts.title:
                source = _norm(facts.title)
                if (
                    printed
                    and printed != source
                    and not printed_raw.rstrip().endswith(ELLIPSIS)
                    and source.startswith(printed)
                ):
                    tail = source[len(printed) :]
                    kind = "mid_word_cut" if tail and tail[0].isalnum() else "ellipsis_missing"
                    findings.append(
                        _finding(
                            "title.complete_words",
                            page.n,
                            ctx.plan.frame_id,
                            value=len(printed.split()),
                            threshold=len(source.split()),
                            check=kind,
                            item=primitive.item_id or "",
                            printed_words=len(printed.split()),
                            source_words=len(source.split()),
                        )
                    )
            size = float(primitive.size_px or 0)
            if size >= DISPLAY_WIDOW_PX and len(lines) > 1:
                total_words = sum(len(line.split()) for line in lines)
                single = [lines[-1]] if len(lines[-1].split()) == 1 else []
                if total_words > 1 and single:
                    findings.append(
                        _finding(
                            "title.widow_policy",
                            page.n,
                            ctx.plan.frame_id,
                            value=len(single),
                            threshold=0,
                            check="display_widow",
                            size_px=size,
                            lines=len(lines),
                        )
                    )


def _measured_box(primitive: Primitive) -> tuple[int, int, int, int]:
    line_px = float(primitive.line_px or 0)
    measured_h = (
        round(line_px * len(primitive.lines)) if primitive.lines and line_px else primitive.h_px
    )
    width = max((line.width_px or 0) for line in primitive.lines) if primitive.lines else 0
    width = round(max(width, 0)) or primitive.w_px
    x = primitive.x_px
    if primitive.align == "right":
        x = x + max(0, primitive.w_px - width)
    return x, primitive.y_px, max(1, width), max(1, measured_h)


def _measured_text(ctx: Context, findings: list[InvariantFinding]) -> None:
    frame = ctx.frame
    for page in ctx.plan.pages:
        content = page_content(ctx.frame, page)
        folio_area = furniture_area(ctx.frame)
        folios = [one for one in page.primitives if one.role == FOLIO_ROLE]
        ink: list[tuple[Box, Primitive]] = []
        for primitive in page.primitives:
            if primitive.type != "text":
                continue
            if primitive.role in ("ground", "masthead") or (primitive.group_id or "").endswith(
                ":ground"
            ):
                continue
            lines = primitive.lines
            if not lines:
                continue
            line_px = float(primitive.line_px or 0)
            expected_h = round(line_px * len(lines)) if line_px else primitive.h_px
            if line_px and expected_h > primitive.h_px + 0.5:
                findings.append(
                    _finding(
                        "text.extent_in_box",
                        page.n,
                        frame.frame_id,
                        value=expected_h,
                        threshold=primitive.h_px,
                        check="box_height_short",
                        role=primitive.role,
                        lines=len(lines),
                    )
                )
            width = round(max((line.width_px or 0) for line in lines)) or primitive.w_px
            if width > primitive.w_px + TOLERANCE_PX:
                findings.append(
                    _finding(
                        "text.extent_in_box",
                        page.n,
                        frame.frame_id,
                        value=width,
                        threshold=primitive.w_px,
                        check="width_overflow",
                        role=primitive.role,
                    )
                )
            x, y, w, h = _measured_box(primitive)
            area = folio_area if primitive.role == FOLIO_ROLE else content
            overflow = max(area.x - x, area.y - y, x + w - area.right, y + h - area.bottom)
            if (
                x < area.x - OUTSIDE_PX
                or y < area.y - OUTSIDE_PX
                or x + w > area.right + OUTSIDE_PX
                or y + h > area.bottom + OUTSIDE_PX
            ):
                findings.append(
                    _finding(
                        "text.extent_in_box",
                        page.n,
                        frame.frame_id,
                        value=int(overflow),
                        threshold=OUTSIDE_PX,
                        check="outside_content",
                        role=primitive.role,
                        x=x,
                        y=y,
                        w=w,
                        h=h,
                    )
                )
            if primitive.role != FOLIO_ROLE:
                box = Box(x, y, w, h, primitive)
                ink.append((box, primitive))
                for folio in folios:
                    fx, fy, fw, fh = _measured_box(folio)
                    across = min(x + w, fx + fw) - max(x, fx)
                    down = min(y + h, fy + fh) - max(y, fy)
                    if across > 0.5 and down > 0.5:
                        findings.append(
                            _finding(
                                "text.extent_in_box",
                                page.n,
                                frame.frame_id,
                                value=round(min(across, down), 1),
                                threshold=0.5,
                                check="folio_overlap",
                                role=primitive.role,
                            )
                        )
                        break
        for index, (one, p_one) in enumerate(ink):
            for other, p_other in ink[index + 1 :]:
                across, down = one.overlap_px(other)
                if across > TOLERANCE_PX and down > TOLERANCE_PX:
                    findings.append(
                        _finding(
                            "text.extent_in_box",
                            page.n,
                            frame.frame_id,
                            value=round(min(across, down), 1),
                            threshold=TOLERANCE_PX,
                            check="overlap_measured",
                            a_role=p_one.role,
                            b_role=p_other.role,
                        )
                    )
    _map_rows(
        findings, "text.extent_in_box", frame.frame_id, space_rules.frame(ctx), check="frame_box"
    )
    _map_rows(
        findings,
        "text.extent_in_box",
        frame.frame_id,
        space_rules.overlap(ctx),
        check="box_overlap",
    )
    _map_rows(
        findings,
        "text.extent_in_box",
        frame.frame_id,
        space_rules.furniture(ctx),
        check="furniture_band",
    )


def _space_fill(ctx: Context, findings: list[InvariantFinding]) -> None:
    frame = ctx.frame
    for code, check, rows in (
        ("space.fill", "critic_slack", space_rules.slack(ctx)),
        ("space.fill", "critic_room", space_rules.room(ctx)),
        ("space.fill", "critic_balance", space_rules.balance(ctx)),
    ):
        _map_rows(findings, code, frame.frame_id, rows, check=check)
    interior_share = float(
        ctx.style.labels.get("page.slack_max_share", "") or BLIND_INTERIOR_GAP_SHARE
    )
    if interior_share <= 0:
        interior_share = BLIND_INTERIOR_GAP_SHARE
    body_pages = [
        page
        for page in ctx.plan.pages
        if page.role == "body"
        and page.section not in BACK_MATTER_SECTIONS
        and not page.air
        and page.finding is None
    ]
    for page in body_pages:
        content = page_content(frame, page)
        last = page.n == ctx.last_page
        boxes = [
            box
            for box in boxes_of(page)
            if box.primitive is None or box.primitive.role not in ("folio", "masthead", "ground")
        ]
        if boxes:
            deepest = min(content.bottom, max(box.bottom for box in boxes))
            intervals = sorted(
                (max(content.y, box.y), min(deepest, box.bottom))
                for box in boxes
                if min(content.bottom, box.bottom) > max(content.y, box.y)
            )
            reached = content.y
            largest = 0
            for start, end in intervals:
                if start > reached:
                    largest = max(largest, min(start, deepest) - reached)
                reached = max(reached, end)
            if deepest > reached:
                largest = max(largest, deepest - reached)
            share = largest / frame.height_px
            if share >= interior_share:
                findings.append(
                    _finding(
                        "space.fill",
                        page.n,
                        frame.frame_id,
                        value=round(share, 4),
                        threshold=interior_share,
                        check="interior_gap",
                        gap_px=largest,
                    )
                )
        current_slack = measured_slack(frame, page)
        trailing = current_slack / frame.height_px
        if not last and trailing >= BLIND_TRAILING_SHARE:
            findings.append(
                _finding(
                    "space.fill",
                    page.n,
                    frame.frame_id,
                    value=round(trailing, 4),
                    threshold=BLIND_TRAILING_SHARE,
                    check="trailing_blank",
                    trailing_px=current_slack,
                )
            )
        if not last and len(frame.columns_px) > 1:
            hole = space_rules.column_hole(ctx, page)
            hole_share = hole / max(1, content.h)
            if hole_share >= BLIND_COLUMN_HOLE_SHARE:
                findings.append(
                    _finding(
                        "space.fill",
                        page.n,
                        frame.frame_id,
                        value=round(hole_share, 4),
                        threshold=BLIND_COLUMN_HOLE_SHARE,
                        check="column_hole",
                        hole_px=hole,
                    )
                )
            bottoms = column_bottoms(frame, page)
            heights = [max(0, bottom - content.y) for bottom in bottoms]
            if heights and min(heights) == 0 and max(heights) > 0:
                ratio = float("inf")
            elif heights and min(heights) > 0:
                ratio = max(heights) / min(heights)
            else:
                ratio = 1.0
            if ratio > BLIND_COLUMN_BALANCE_RATIO:
                findings.append(
                    _finding(
                        "space.fill",
                        page.n,
                        frame.frame_id,
                        value="inf" if ratio == float("inf") else round(ratio, 2),
                        threshold=BLIND_COLUMN_BALANCE_RATIO,
                        check="column_balance",
                        columns=heights,
                    )
                )
