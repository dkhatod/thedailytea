"""A page's end: the mark a cut story closes on, and the hole a page leaves there.

Two jobs, one place, because they are the same question asked of the same page: "what does the
material put at the end?" (owner, D138/D162; ADR-0121's negotiation lands here next).

`mark_cut_stories` runs after the pour, on the composed pages, so the mark cannot be lost by a
later pass: the printed end is the authority (`PrintedBody`), not the builder's request.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive
from app.curated.contracts.style import Style


def look(style: Style, depth: str = "") -> EndMark | None:
    """The shape's end-mark look: size, gap, shape and ink, all style data (owner, D162)."""
    shape = style.pages.shape(depth or style.pages.default_shape)
    return shape.end_mark


def cut_short(plan: EditorialPlan, printed: Mapping[str, object]) -> dict[str, BodyCut]:
    """The stories this frame cut short: a printed body ending before the editor's own end."""
    found: dict[str, BodyCut] = {}
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.end_block is None:
            continue
        body = printed.get(feature.item_id)
        end = getattr(body, "end_block", None)
        if end is not None and end < cut.end_block:
            found[feature.item_id] = cut
    return found


def mark_cut_stories(paper: PagePlan, plan: EditorialPlan, style: Style) -> PagePlan:
    """Put the story's end mark on the last line of every read this frame cut short.

    The mark is a field of the last body primitive, never an item of its own: the pour cannot
    take the words and leave the mark, and a column that is exactly full still prints it.
    """
    mark = look(style, plan.inputs.preset.time)
    if mark is None:
        return paper
    cut = cut_short(plan, paper.printed_bodies)
    if not cut:
        return paper
    # The story closes on ONE page: the last page its own paragraphs print on.
    closing: dict[str, int] = {}
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.item_id in cut and (primitive.group_id or "").startswith("body:"):
                closing[primitive.item_id] = page.n
    pages: list[Page] = []
    for page in paper.pages:
        primitives = list(page.primitives)
        last: int | None = None
        for index, primitive in enumerate(primitives):
            if (
                primitive.type == "text"
                and primitive.item_id in cut
                and closing.get(primitive.item_id) == page.n
                and (primitive.group_id or "").startswith("body:")
            ):
                last = index
        if last is not None:
            primitives[last] = _closed(primitives[last], mark)
        pages.append(page.model_copy(update={"primitives": primitives}))
    return paper.model_copy(update={"pages": pages})


def _closed(primitive: Primitive, mark: EndMark) -> Primitive:
    """One primitive with the mark on its last line."""
    return primitive.model_copy(update={"end_mark": mark})
