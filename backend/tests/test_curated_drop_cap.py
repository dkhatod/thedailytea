"""The drop cap's own box: no glyph of the cap may touch body ink (NR1d item 0).

A drop cap used to be the first character of the first line plus the reader's `::first-letter`
float: the plan could not state the cap's ink box, so nothing measured it. Now the cap is
carved out of the words, measured at `size_px * initial_lines`, and the first `initial_lines`
lines indent past it. These are the falsifiers, on a real day and both frames.
"""

from __future__ import annotations

import pytest

from app.curated.flow import compose
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.curated.typeset import load_cut
from tests.test_curated_editor_corpus import CORPUS, requires_corpus

Box = tuple[float, float, float, float]


def _box(x: float, y: float, w: float, h: float) -> Box:
    """A rectangle as (left, top, right, bottom)."""
    return (x, y, x + w, y + h)


def _overlaps(one: Box, other: Box) -> bool:
    """Whether two rectangles share a pixel, edges touching not counted."""
    return one[0] < other[2] and other[0] < one[2] and one[1] < other[3] and other[1] < one[3]


@requires_corpus
def test_the_drop_cap_owns_its_box_and_no_line_shares_its_ink() -> None:
    """On the real 1 Dec day, in both frames, the cap's box and the first lines' boxes are apart.

    The failure this holds: 1 Dec page 11's 'S' printed on top of 'She didn't know…' and page
    20's 'O' on '…to-do app'. The cap is the article's accent, so an overlap is a colour laid
    over the reader's words.
    """
    nightly = CORPUS.parent / "nightly"
    if not nightly.is_dir():
        pytest.skip("the nightly corpus is not in this clone")
    day = one_day_edition("day-2026-12-01", directory=nightly, desks=True)
    style = load_style()
    facts = {item.item_id: item for item in day.pool}
    caps = 0
    for frame in style.frames:
        plan = compose(style=style, plan=day.plan, facts=facts, frame_id=frame.frame_id)
        for page in plan.pages:
            for primitive in page.primitives:
                if primitive.type != "text":
                    continue
                assert (primitive.initial_text is None) == (primitive.initial_w_px is None), (
                    frame.frame_id,
                    page.n,
                    "a cap states its letter and its width together",
                )
                if not primitive.initial_text:
                    continue
                caps += 1
                lines = primitive.lines or []
                assert primitive.initial_lines is not None
                assert not lines[0].text.startswith(primitive.initial_text), (
                    frame.frame_id,
                    page.n,
                    "the cap is carved out of the first line, not drawn inside it",
                )
                cap = _box(
                    primitive.x_px,
                    primitive.y_px,
                    primitive.initial_w_px or 0,
                    (primitive.line_px or 0) * primitive.initial_lines,
                )
                for index, line in enumerate(lines[: primitive.initial_lines]):
                    body = _box(
                        primitive.x_px + (line.indent_px or 0),
                        primitive.y_px + index * (primitive.line_px or 0),
                        line.width_px,
                        primitive.line_px or 0,
                    )
                    assert not _overlaps(cap, body), (
                        frame.frame_id,
                        page.n,
                        index,
                        "the cap's ink box overlaps a body line",
                        cap,
                        body,
                    )
                for line in lines[primitive.initial_lines :]:
                    assert (line.indent_px or 0) == 0, "a line past the cap keeps the full measure"
                # The ink, not the box (NR1d item 0b): the cap is sized by the face's cap-height
                # metric so its ink reaches line 1's cap height to line N's baseline.
                ratio = load_cut(primitive.cut or "").cap_ratio
                assert ratio is not None, "the body cut states its cap-height metric"
                assert primitive.initial_font_px is not None
                ink = ratio * primitive.initial_font_px
                want = (primitive.initial_lines - 1) * (primitive.line_px or 0) + ratio * (
                    primitive.size_px or 0
                )
                assert abs(ink - want) <= 1.0, (
                    frame.frame_id,
                    page.n,
                    "the cap's ink spans the lines, not `size * lines`",
                    round(ink, 2),
                    round(want, 2),
                )
    assert caps > 0, "the real day prints at least one drop cap"
