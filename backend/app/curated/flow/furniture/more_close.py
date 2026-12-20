"""Cue and closing movement for More, split from more.py at its budget."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import FitCode
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Frame
from app.curated.typeset import Cut, break_lines, width_px

from .end import END_FOOT_AIR_PX, END_MARK, END_MARK_GAP_PX, closed_slack


def point_cue(pages: Sequence[Page], page_n: int, cuts: Mapping[str, Cut]) -> list[Page]:
    """State the colophon page in More's foot, after the page count is really known.

    The cue's words are measured with the same cut and size as every other line, so the
    page reference never claims a width the type does not take.
    """
    out: list[Page] = []
    for page in pages:
        primitives: list[Primitive] = []
        for primitive in page.primitives:
            if primitive.group_id != "more:colophon" or not primitive.lines:
                primitives.append(primitive)
                continue
            if primitive.cut is None or primitive.size_px is None:
                primitives.append(primitive)
                continue
            cut, size = cuts[primitive.cut], primitive.size_px
            words = " ".join(line.text for line in primitive.lines) + f" · p. {page_n}"
            lines = [
                TextLine(text=one.text, width_px=round(width_px(one.text, cut, size)))
                for one in break_lines(
                    words, cut, size, primitive.w_px, tracking_px=primitive.tracking_px or 0.0
                )
            ]
            primitives.append(
                primitive.model_copy(
                    update={
                        "lines": lines,
                        "h_px": int(primitive.line_px or 0) * len(lines) or primitive.h_px,
                    }
                )
            )
        out.append(page.model_copy(update={"primitives": primitives}))
    return out


def move_close(pages: list[Page], more: Page, frame: Frame) -> tuple[list[Page], Page]:
    """Move mark and goodbye to More; leave the colophon's other content on the end panel."""
    mark: Primitive | None = None
    goodbye: list[Primitive] = []
    for page in pages:
        for primitive in page.primitives:
            words = " ".join(line.text for line in primitive.lines)
            if primitive.alt == END_MARK or words.strip() == END_MARK:
                mark = primitive
            elif words.startswith("See you ") or "The desks open at" in words:
                goodbye.append(primitive)
    if mark is None and not goodbye:
        return pages, more
    marked = {id(primitive) for primitive in ([mark] if mark else []) + goodbye}
    earlier = [
        page.model_copy(
            update={
                "primitives": [p for p in page.primitives if id(p) not in marked],
                "fit": [fit for fit in page.fit if fit.code != "fit.end_field"],
            }
        )
        for page in pages
    ]
    foot = frame.height_px - frame.margin_bottom_px - END_FOOT_AIR_PX
    mark_y = foot - (mark.h_px if mark else 0)
    moved: list[Primitive] = []
    if goodbye:
        y = mark_y - END_MARK_GAP_PX * len(goodbye) - sum(one.h_px for one in goodbye)
        for one in goodbye:
            moved.append(one.model_copy(update={"y_px": y}))
            y += one.h_px + END_MARK_GAP_PX
    if mark is not None:
        left = moved[0].x_px if moved else mark.x_px
        moved.append(mark.model_copy(update={"y_px": mark_y, "x_px": left}))
    closed = [*more.primitives, *moved]
    field = max(mark_y - max((p.y_px + p.h_px for p in more.primitives), default=0), 0)
    return earlier, more.model_copy(
        update={
            "primitives": closed,
            "slack_px": closed_slack(closed, frame),
            "fit": [
                *more.fit,
                FitCode(step=5, code="fit.end_field", params={"field_px": field}),
            ],
        }
    )
