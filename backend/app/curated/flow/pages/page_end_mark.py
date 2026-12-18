"""The mark a cut story closes on: the shape's end look, the printed ends, and the mark itself.

Split out of `flow/pages/page_end.py` at the 700-line ceiling; that module imports these back.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive
from app.curated.contracts.style import Style


def look(style: Style, depth: str = "") -> EndMark | None:
    """The shape's end-mark look: size, gap, shape and ink, all style data (owner, D162)."""
    shape = style.pages.shape(depth or style.pages.default_shape)
    return shape.end_mark


def continuing_reads(plan: EditorialPlan, printed: Mapping[str, object]) -> set[str]:
    """Every story the paper prints in part: its at_break cut holds the rest for More.

    The mark and the coda close a read that continues, whether the frame shortened the editor's
    cut or printed all of it (owner, D138/D170): the reader always learns the story goes on.
    """
    found: set[str] = set()
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break" or feature.item_id not in printed:
            continue
        found.add(feature.item_id)
    return found


def printed_cut_ends(paper: PagePlan) -> dict[str, int]:
    """The words one composed frame decided, per cut story: each body's printed end block.

    The print frame composes first and states what every later frame lays out (ruling D134:
    "the print frame decides the words; every later frame lays out the same words"). It is the
    same number `PrintedBody.end_block` records, so the reader, the critic and the next frame
    read one figure.
    """
    return {item_id: body.end_block for item_id, body in paper.printed_bodies.items()}


def mark_cut_stories(paper: PagePlan, plan: EditorialPlan, style: Style) -> PagePlan:
    """Put the story's end mark on the last line of every read the paper prints in part.

    The mark is a field of the last body primitive, never an item of its own: the pour cannot
    take the words and leave the mark, and a column that is exactly full still prints it.
    """
    mark = look(style, plan.inputs.preset.time)
    if mark is None:
        return paper
    cut = continuing_reads(plan, paper.printed_bodies)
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


def page_end_marks(paper: PagePlan) -> list[tuple[int, str]]:
    """The reads that closed on their mark, with the page each closed on."""
    found: list[tuple[int, str]] = []
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.end_mark is not None and primitive.item_id:
                found.append((page.n, primitive.item_id))
    return found
