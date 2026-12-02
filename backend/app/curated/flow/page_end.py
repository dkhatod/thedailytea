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
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive, TextLine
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


# --------------------------------------------------------------------------- the read's close
#: The furniture a read always closes with (owner, D138/D170). One coda line, set as furniture.


def coda_words(style: Style, source: str, printed: str, total: str) -> str:
    """The one coda line: the source, the minutes printed of the full, and where the rest is."""
    template = style.labels.get(
        "body_cut.coda", "{source} · {printed} of {total} min · continues in More"
    )
    return template.format(source=source, printed=printed, total=total)


def band_label(style: Style, count: int) -> str:
    """The band's kicker: 'From More · n' (owner, D172): the stories the pages could not hold."""
    template = style.labels.get("reading.also", "From More · {count}")
    return template.format(count=count)


def more_pool(
    plan: EditorialPlan,
    printed: frozenset[str] | set[str],
    limit: int,
    *,
    kinship: frozenset[str] | set[str] = frozenset(),
) -> list[str]:
    """The stories a band may spotlight: More's pool, ranked by the editor's own rank (D172).

    Any desk bids — News is already short, so the band reaches what More would list and the
    paper's pages could not hold. A story prints once: anything already printed (a read, a row, a
    brief, an earlier band) is out. Kinship to the read's topic breaks a near tie, never a rank
    gap: the editor's rank is the order, and a related story may pass one a single rank away.
    """
    ranked: list[tuple[int, int, str]] = []
    for feature in plan.features:
        item_id = feature.item_id
        if item_id in printed:
            continue
        near = 0 if item_id in kinship else 1
        ranked.append((-int(feature.weight), near, item_id))
    ranked.sort()
    return [item_id for _, _, item_id in ranked[:limit]]


def band_bids(style: Style, hole_px: int, hole_share: float, depth: str = "") -> bool:
    """Whether the hole is big enough for one band, and not so big a band would swallow the page."""
    shape = style.pages.shape(depth or style.pages.default_shape)
    if shape.band_max <= 0:
        return False
    return shape.band_min_share <= hole_share <= shape.band_max_share


# ------------------------------------------------------- the page's end, filled (D170/D172)


def fill_last_page(
    paper: PagePlan,
    plan: EditorialPlan,
    style: Style,
    facts: Mapping[str, object],
    cuts: Mapping[str, object],
    *,
    type_scale: object = None,
) -> PagePlan:
    """One read's last page: its furniture, then the best offer that fits the hole.

    Order is the owner's: the end mark (already on the last primitive), then the coda line, then
    the hole's offers — the 'From More' band today. Everything is bottom-anchored above the foot
    and never crosses the band's own share of the page (owner, D170/D172).
    """
    from .row import preview_grid
    from .write import item_primitives

    shape = style.pages.shape(plan.inputs.preset.time)
    depth = plan.inputs.preset.time
    marked = page_end_marks(paper)
    if not marked:
        return paper
    printed = set(paper.printed_bodies)
    pages: list[Page] = []
    taken: set[str] = set()
    for page in paper.pages:
        story = next(
            (
                primitive.item_id
                for primitive in page.primitives
                if primitive.end_mark is not None and primitive.item_id
            ),
            None,
        )
        if story is None:
            pages.append(page)
            continue
        body = paper.printed_bodies.get(story)
        if body is None:
            pages.append(page)
            continue
        frame = next(one for one in style.frames if one.frame_id == paper.frame_id)
        foot = frame.height_px - frame.margin_bottom_px
        # The hole is under the STORY's ink, never under the page's furniture: the folio and
        # the running head sit at the foot and would make every hole zero.
        top = max(
            (
                primitive.y_px + primitive.h_px
                for primitive in page.primitives
                if primitive.item_id == story
                and (primitive.group_id or "").startswith(("body:", "tail", "pull:"))
            ),
            default=frame.margin_top_px,
        )
        hole = max(0, foot - top)
        share = hole / max(1, foot)
        primitives = list(page.primitives)
        width = frame.width_px - frame.margin_left_px - frame.margin_right_px
        pool = [
            item_id
            for item_id in more_pool(plan, printed | taken, shape.band_max)
            if item_id in facts
        ]
        if pool and band_bids(style, hole, share, depth):
            band = preview_grid(
                style,
                cuts,  # type: ignore[arg-type]
                facts,  # type: ignore[arg-type]
                pool,
                [width // 2 - 8, width // 2 - 8],
                grid=_band_grid(style),
                principal=f"band:{story}",
                type_scale=type_scale,  # type: ignore[arg-type]
            )
            # Bottom-anchored: build the block where the hole starts, then slide it down on the
            # page's own foot, measured from the primitives actually drawn (owner, D166/D174).
            label = band_label(style, min(len(pool), _band_grid(style).columns))
            block_parts = _label_parts(style, label, frame.margin_left_px, top + 8, width)
            cells, _ = item_primitives(band, frame.margin_left_px, top + 8 + 24, width)
            block_parts.extend(cells)
            if block_parts:
                bottom = max(part.y_px + part.h_px for part in block_parts)
                raised = min(part.y_px for part in block_parts)
                height = bottom - raised
                slide = max(0, (foot - 18) - bottom)
                if raised + slide >= top + 8 and height <= min(
                    hole, int(foot * shape.band_max_share)
                ):
                    primitives.extend(
                        part.model_copy(update={"y_px": part.y_px + slide, "h_px": part.h_px})
                        for part in block_parts
                    )
                    taken.update(pool)
        pages.append(page.model_copy(update={"primitives": primitives}))
    return paper.model_copy(update={"pages": pages})


def page_end_marks(paper: PagePlan) -> list[tuple[int, str]]:
    """The reads that closed on their mark, with the page each closed on."""
    found: list[tuple[int, str]] = []
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.end_mark is not None and primitive.item_id:
                found.append((page.n, primitive.item_id))
    return found


def _band_grid(style: Style):
    """The band's grid: the style's own preview grid, two cells across."""
    return style.body_cut.preview.model_copy(update={"columns": 2, "rows": 1})


def _label_parts(style: Style, text: str, x_px: int, y_px: int, width: int) -> list[Primitive]:
    """The band's hairline and its kicker: one rule, one label, in the style's own type."""
    type_row = style.types["label"]
    cut = style.fonts[type_row.cut].metrics_id
    line = TextLine(text=text, width_px=min(width, max(40, len(text) * 7)))
    return [
        Primitive(
            type="rule",
            role="rule",
            tone="soft",
            x_px=x_px,
            y_px=y_px,
            w_px=width,
            h_px=1,
            cut=cut,
            size_px=1,
            line_px=1,
        ),
        Primitive(
            type="text",
            role="label",
            x_px=x_px,
            y_px=y_px + 6,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=cut,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
        ),
    ]
