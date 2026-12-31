"""Balance one story's single-column pages so its own words fill them evenly.

A story poured first-fit leaves its slack where the next block did not fit: a mid-story
page with a heading chain too tall for the room, or the last cut page with only a paragraph
on it. On a one-column frame the page cannot share the room by column, and the page-end
ladder only reaches a run that ended. This pass re-pours the story's own measured flow across
the same pages at a common measured depth, keeping every block and word in order, so no page
ends in a hole the reader sees. It states layout.story_balanced with the depth it chose.

Two-column frames are left alone (their columns already balance); pages the page-end ladder
already protected with a band or an own picture are left untouched. A block never breaks its
keep-with company, a picture stays whole, and a paragraph splits only on its own lines.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame, Style

FURNITURE = frozenset({"folio", "masthead", "ground"})


@dataclass
class _Unit:
    """One measured piece of a story's flow: a paragraph's lines or an atomic block."""

    primitive: Primitive
    lines: list
    line_h: float
    gap: int
    split: bool
    h: int

    @property
    def nlines(self) -> int:
        return len(self.lines)

    @property
    def role(self) -> str:
        return str(self.primitive.role or "")

    @property
    def type(self) -> str:
        return str(self.primitive.type or "")


def _is_flow(primitive: Primitive) -> bool:
    return primitive.role not in FURNITURE and not str(primitive.group_id or "").startswith(
        ("continuation:mark", "band:", "preview:band:")
    )


def _story_flow(page: Page, story: str) -> list[Primitive]:
    found = [
        one
        for one in page.primitives
        if one.item_id == story and str(one.group_id or "") != "tail" and one.role not in FURNITURE
    ]
    return sorted(found, key=lambda one: (one.y_px, one.x_px))


def _safe(pages: Sequence[Page], story: str) -> bool:
    """Whether every selected page is this story's own single-column flow."""
    for page in pages:
        if any(
            str(one.group_id or "").startswith(("band:", "preview:band:", "preview:band-rows:"))
            for one in page.primitives
        ):
            return False
        for one in page.primitives:
            if one.role in FURNITURE:
                continue
            group = str(one.group_id or "")
            if group == "continuation:mark":
                continue
            if one.item_id != story:
                return False
            if group == "tail":
                continue
            if not _is_flow(one):
                return False
    return True


def _cross_gap(style: Style, previous: Primitive | None, primitive: Primitive) -> int:
    """The style's gap between two units that came from different pages."""
    if previous is None:
        return 0
    spacing = style.tokens.spacing_px
    previous_role = str(previous.role or "")
    role = str(primitive.role or "")
    if previous_role == "heading":
        return int(spacing[1] + spacing[2]) if role == "heading" else int(spacing[2])
    if role == "heading":
        return int(spacing[2])
    if previous.block_index == primitive.block_index:
        return int(spacing[0])
    return int(spacing[1])


def _units(pages: Sequence[Page], story: str, style: Style) -> list[_Unit]:
    """The story's flow in reading order, with page-split paragraphs rejoined."""
    out: list[_Unit] = []
    previous_page = 0
    previous_primitive: Primitive | None = None
    for page in pages:
        flow = _story_flow(page, story)
        previous_bottom: int | None = None
        first_on_page = True
        for primitive in flow:
            gap = 0
            if previous_bottom is not None:
                gap = max(0, primitive.y_px - previous_bottom)
            elif not out:
                gap = 0
            elif not (
                out[-1].primitive.item_id == primitive.item_id
                and out[-1].primitive.group_id == primitive.group_id
                and out[-1].primitive.role == primitive.role
                and primitive.type == "text"
                and out[-1].type == "text"
                and str(primitive.group_id or "").startswith("body:")
            ):
                gap = _cross_gap(style, previous_primitive, primitive)
            lines = list(primitive.lines)
            line_h = float(primitive.line_px or (primitive.h_px / len(lines) if lines else 0))
            split = (
                primitive.type == "text"
                and primitive.role == "body"
                and str(primitive.group_id or "").startswith("body:")
                and len(lines) > 1
            )
            unit = _Unit(primitive, lines, line_h, gap, split, primitive.h_px)
            if (
                first_on_page
                and page.n == previous_page + 1
                and out
                and out[-1].primitive.item_id == primitive.item_id
                and out[-1].primitive.group_id == primitive.group_id
                and out[-1].primitive.role == primitive.role
                and primitive.type == "text"
                and out[-1].type == "text"
                and str(primitive.group_id or "").startswith("body:")
            ):
                last = out[-1]
                last.lines.extend(lines)
                last.split = True
                last.h = round(last.line_h * last.nlines)
                if primitive.end_mark is not None:
                    last.primitive = last.primitive.model_copy(
                        update={"end_mark": primitive.end_mark}
                    )
            else:
                out.append(unit)
            previous_bottom = primitive.y_px + primitive.h_px
            previous_primitive = primitive
            first_on_page = False
        previous_page = page.n
    return out


def _top(page: Page, frame: Frame, flow: Sequence[Primitive], spacing: int) -> int:
    marks = [one for one in page.primitives if str(one.group_id or "") == "continuation:mark"]
    if marks:
        return max(one.y_px + one.h_px for one in marks) + spacing
    return min(one.y_px for one in flow) if flow else frame.margin_top_px


def _meta_h(style: Style) -> int:
    return int(style.types["meta"].size_px) + 4


def _folio_top(page: Page, frame: Frame) -> int:
    folios = [one for one in page.primitives if one.role == "folio"]
    return min((one.y_px for one in folios), default=frame.height_px)


def _keep_need(units: Sequence[_Unit], index: int, off: int) -> float:
    """The height a heading needs with the company it keeps (its next lines)."""
    unit = units[index]
    total = round(unit.line_h * (unit.nlines - off)) if unit.split else unit.h
    cursor = index + 1
    while cursor < len(units) and units[cursor].role == "heading" and units[cursor].type == "text":
        total += units[cursor].gap + units[cursor].h
        cursor += 1
    needed = 2
    while cursor < len(units) and needed > 0:
        following = units[cursor]
        if following.role == "body" and following.type == "text":
            if following.split:
                take = min(following.nlines, max(needed, 2))
                total += following.gap + round(following.line_h * take)
            else:
                take = following.nlines
                total += following.gap + following.h
            needed -= take
            cursor += 1
            continue
        total += following.gap + following.h
        break
    return total


def _pack(pages: Sequence[Page], tops: Sequence[int], units: Sequence[_Unit], target: int):
    """Place units across pages up to the target bottom; return fragments or None."""
    fragments: list[list[tuple[int, int, int, int]]] = [[] for _ in pages]
    index = 0
    off = 0
    for slot, top in enumerate(tops):
        y = top
        first = True
        placed = fragments[slot]
        while index < len(units):
            unit = units[index]
            gap = 0 if first else unit.gap
            remaining = unit.nlines - off
            height = round(unit.line_h * remaining) if unit.split else unit.h
            available = target - (y + gap)
            if (
                unit.role == "heading"
                and unit.type == "text"
                and _keep_need(units, index, off) > available
            ):
                if not first:
                    break
                return None
            if height <= available:
                placed.append((index, off, unit.nlines, y + gap))
                y += gap + height
                index += 1
                off = 0
                first = False
                continue
            if unit.split and remaining > 1:
                fit = int(available // unit.line_h) if available > 0 else 0
                if 0 < fit < remaining:
                    if remaining - fit == 1 and fit > 1:
                        fit -= 1
                    if fit == 1 and remaining >= 3:
                        fit = 0
                else:
                    fit = 0
                if fit >= 1:
                    placed.append((index, off, off + fit, y + gap))
                    y += gap + round(unit.line_h * fit)
                    off += fit
                    first = False
                break
            break
        if not placed and index < len(units):
            return None
    if index < len(units) or off:
        return None
    if any(not one for one in fragments):
        return None
    return fragments


def _fragment(unit: _Unit, start: int, end: int, y: int) -> Primitive:
    if not unit.split:
        return unit.primitive.model_copy(update={"y_px": y})
    lines = unit.lines[start:end]
    changes: dict = {"y_px": y, "lines": lines, "h_px": round(unit.line_h * len(lines))}
    if end < unit.nlines:
        changes["end_mark"] = None
    if start > 0:
        changes.update(
            {
                "initial_lines": None,
                "initial_text": None,
                "initial_w_px": None,
                "initial_font_px": None,
            }
        )
    return unit.primitive.model_copy(update=changes)


def _predicted_gap(page: Page, frame: Frame, style: Style, closing: bool, deepest: int) -> int:
    folio = _folio_top(page, frame)
    if not closing:
        return max(0, folio - deepest)
    foot = frame.height_px - frame.margin_bottom_px
    slack = max(0, foot - deepest)
    mid = deepest + int(slack * 0.42)
    bottom = mid + 16 + _meta_h(style)
    if bottom <= foot:
        return max(mid - deepest, folio - bottom)
    return max(0, folio - (deepest + 10 + _meta_h(style)))


def balance_story_pages(
    paper: PagePlan, frame: Frame, style: Style, protected: set[int]
) -> tuple[PagePlan, list[Reason]]:
    if len(frame.columns_px) != 1:
        return paper, []
    by_number = {page.n: page for page in paper.pages}
    updated = dict(by_number)
    reasons: list[Reason] = []
    height = frame.height_px
    spacing = int(style.tokens.spacing_px[0])
    foot = frame.height_px - frame.margin_bottom_px
    for story in paper.printed_bodies:
        numbers = sorted(
            page.n
            for page in paper.pages
            if any(
                one.item_id == story and str(one.group_id or "").startswith("body:")
                for one in page.primitives
            )
            and page.n not in protected
        )
        if len(numbers) < 2 or any(b != a + 1 for a, b in pairwise(numbers)):
            continue
        pages = [updated[n] for n in numbers]
        if not all(_safe([page], story) for page in pages):
            continue
        flow = [_story_flow(page, story) for page in pages]
        units = _units(pages, story, style)
        if not units:
            continue
        tops = [_top(page, frame, items, spacing) for page, items in zip(pages, flow, strict=True)]
        end_mark = units[-1].primitive.end_mark is not None
        before_gaps = []
        for page, items, top in zip(pages, flow, tops, strict=True):
            deepest = max((one.y_px + one.h_px for one in items), default=top)
            before_gaps.append(
                _predicted_gap(page, frame, style, end_mark and page is pages[-1], deepest)
            )
        if max(before_gaps) <= 0.15 * height:
            continue
        best = None
        for target in range(min(tops), foot + 1):
            packed = _pack(pages, tops, units, target)
            if packed is None:
                continue
            gaps = []
            for slot, page in enumerate(pages):
                index, start, end, y = packed[slot][-1]
                unit = units[index]
                bottom = y + round(unit.line_h * (end - start)) if unit.split else y + unit.h
                closing = end_mark and slot == len(pages) - 1
                gaps.append(_predicted_gap(page, frame, style, closing, bottom))
            score = (max(gaps), sum(gaps))
            if best is None or score < best[0]:
                best = (score, target, packed, gaps)
        if best is None:
            continue
        _score, target, packed, gaps = best
        if max(gaps) >= max(before_gaps):
            continue
        for page_index, page in enumerate(pages):
            flow_ids = {id(one) for one in flow[page_index]}
            removable = {
                id(one)
                for one in page.primitives
                if id(one) in flow_ids
                or (one.item_id == story and str(one.group_id or "") == "tail")
            }
            new_flow = [
                _fragment(units[unit_index], start, end, y)
                for unit_index, start, end, y in packed[page_index]
            ]
            insert_at = next(
                (index for index, one in enumerate(page.primitives) if id(one) in removable),
                len(page.primitives),
            )
            kept = [
                (index, one)
                for index, one in enumerate(page.primitives)
                if id(one) not in removable
            ]
            before = [one for index, one in kept if index < insert_at]
            after = [one for index, one in kept if index >= insert_at]
            primitives = [*before, *new_flow, *after]
            deepest = max(
                (one.y_px + one.h_px for one in primitives if one.role not in FURNITURE),
                default=frame.margin_top_px,
            )
            slack = max(0, foot - deepest)
            fit = []
            for move in page.fit:
                if move.code in ("fit.share_gaps", "layout.story_balanced"):
                    continue
                if move.code == "fit.leave_slack_at_foot":
                    move = move.model_copy(update={"params": {**move.params, "slack_px": slack}})
                fit.append(move)
            if not any(one.code == "fit.leave_slack_at_foot" for one in fit):
                fit.append(
                    FitCode(step=5, code="fit.leave_slack_at_foot", params={"slack_px": slack})
                )
            updated[page.n] = page.model_copy(
                update={"primitives": primitives, "slack_px": slack, "fit": fit}
            )
        reasons.append(
            Reason(
                kind="layout",
                code="layout.story_balanced",
                params={
                    "item": story,
                    "first_page": numbers[0],
                    "last_page": numbers[-1],
                    "target_px": target,
                    "max_gap_px": max(gaps),
                },
            )
        )
    if not reasons:
        return paper, []
    pages_out = [updated[page.n] for page in paper.pages]
    return paper.model_copy(update={"pages": pages_out}), reasons
