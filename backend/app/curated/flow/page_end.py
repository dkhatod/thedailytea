"""A page's end: the mark a cut story closes on, and the hole a page leaves there.

Two jobs, one place, because they are the same question asked of the same page: "what does the
material put at the end?" (owner, D138/D162; ADR-0121's negotiation lands here next).

`mark_cut_stories` runs after the pour, on the composed pages, so the mark cannot be lost by a
later pass: the printed end is the authority (`PrintedBody`), not the builder's request.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import EndMark, Page, PagePlan, Primitive, TextLine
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


# --------------------------------------------------------------------------- the read's close
#: The furniture a read always closes with (owner, D138/D170). One coda line, set as furniture.


def band_label(style: Style, count: int) -> str:
    """The band's kicker: 'From More · n' (owner, D172): the stories the pages could not hold."""
    template = style.labels.get("reading.also", "From More · {count}")
    return template.format(count=count)


def blurb_of(item: object, min_chars: int) -> str:
    """The story's own clean summary, when it is long enough to print (D170/D172).

    The facts layer already chose the one line a row prints (`facts.brief`, else `deck`), and
    cleaned the source's chrome out of it; a video with no deck falls back to its own first
    paragraph. A story with no such line of `min_chars` cannot bid: the band never slots in a
    headline with nothing under it (owner, D183's 'not ad-like' rule).
    """
    summary = (getattr(item, "brief", None) or getattr(item, "deck", None) or "").strip()
    if len(summary) >= min_chars:
        return summary
    for block in getattr(item, "body", ()):
        if getattr(block, "kind", "") != "paragraph":
            continue
        text = (getattr(block, "text", "") or "").strip()
        if len(text) >= min_chars:
            return text
    return ""


def more_pool(
    plan: EditorialPlan,
    printed: frozenset[str] | set[str],
    limit: int,
    facts: Mapping[str, object] | None = None,
    *,
    min_blurb_chars: int = 0,
    kinship: frozenset[str] | set[str] = frozenset(),
) -> list[str]:
    """The stories a band may spotlight: More's pool, in the editor's own rank (D172).

    Any desk bids — News is already short, so the band reaches what More would list and the
    paper's pages could not hold. `plan.order` IS the editor's rank: every item the paper placed,
    feature or row. A story prints once: anything already printed (a read, a row, a brief, an
    earlier band) is out. Kinship to the read's topic breaks a NEAR tie — a related story may pass
    one a single rank above it, never a rank gap.
    """
    from .more_entries import unprinted_pool

    ranked: list[tuple[int, int, str]] = []
    for rank, item_id in enumerate(unprinted_pool(plan)):
        if item_id in printed:
            continue
        if (
            facts is not None
            and item_id in facts
            and min_blurb_chars
            and not blurb_of(facts[item_id], min_blurb_chars)
        ):
            continue
        near = 1 if item_id in kinship else 0
        ranked.append((rank - near, rank, item_id))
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
    """A read's last page: its furniture, then the offers the edition RATIONS to it.

    Order is the owner's: the end mark (already on the last primitive), the coda line, then the
    hole's offers — the 'From More' band when it is rationed here (owner, D170/D172/D183). A band
    prints only on the largest holes of the edition (`band_max_per_edition`), never on two
    neighbouring spreads, and only past `band_min_share`; every refusal states
    `page_end.band_rationed` with the fact that refused it.
    """
    from .row import fit_brief, preview_grid
    from .write import item_primitives

    shape = style.pages.shape(plan.inputs.preset.time)
    if not page_end_marks(paper):
        return paper
    frame = next(one for one in style.frames if one.frame_id == paper.frame_id)
    foot = frame.height_px - frame.margin_bottom_px
    width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    printed = set(paper.printed_bodies)
    # 1. The closing furniture and the holes: every read that closed on its mark gets its coda
    #    line, then the space under its own ink is the hole the edition rations.
    holes: dict[int, tuple[str, int, float, list[Primitive]]] = {}
    for page in paper.pages:
        story = next(
            (
                primitive.item_id
                for primitive in page.primitives
                if primitive.end_mark is not None and primitive.item_id
            ),
            None,
        )
        if story is None or story not in printed:
            continue
        top = max(
            (
                primitive.y_px + primitive.h_px
                for primitive in page.primitives
                if primitive.item_id == story
                and (primitive.group_id or "").startswith(("body:", "tail", "pull:"))
            ),
            default=frame.margin_top_px,
        )
        # The coda closes the story's LAST line, in that line's own column: a two-column
        # page's other column may print lower, and a coda under the lowest ink there would
        # hang under the wrong column, away from the mark it follows.
        ended = next(
            (
                primitive
                for primitive in page.primitives
                if primitive.end_mark is not None and primitive.item_id == story
            ),
            None,
        )
        coda = (
            []
            if any(
                (primitive.group_id or "") == "tail" and primitive.item_id == story
                for primitive in page.primitives
            )
            else _coda_parts(
                style,
                paper.printed_bodies[story],
                (ended.x_px if ended is not None else frame.margin_left_px),
                (ended.y_px + ended.h_px if ended is not None else top) + 10,
                (ended.w_px if ended is not None else width),
            )
        )
        content_top = max([top, *(part.y_px + part.h_px for part in coda)])
        holes[page.n] = (
            story,
            content_top,
            max(0, foot - content_top) / max(1, foot),
            coda,
        )
    # 2. The ration: the largest holes win, one band per spread, never two editions over.
    reasons: list[Reason] = []
    chosen: list[int] = []
    ranked = sorted(holes, key=lambda number: -holes[number][2])
    for number in ranked:
        story, _, share, _ = holes[number]
        name = shape.name or shape.default_name
        if shape.band_max <= 0 or share < shape.band_min_share:
            reasons.append(_rationed(story, number, share, shape, "hole_too_small", name))
            continue
        if share > shape.band_max_share:
            reasons.append(_rationed(story, number, share, shape, "hole_too_large", name))
            continue
        if len(chosen) >= shape.band_max_per_edition:
            reasons.append(_rationed(story, number, share, shape, "edition_rationed", name))
            continue
        if any(abs(number - other) <= shape.band_spread_gap for other in chosen):
            reasons.append(_rationed(story, number, share, shape, "neighbouring_spread", name))
            continue
        chosen.append(number)
    # 3. The placement: the coda under the last body line, the band bottom-anchored on its own
    #    foot under its hairline and kicker.
    taken: set[str] = set()
    pages: list[Page] = []
    for page in paper.pages:
        primitives = list(page.primitives)
        closing = holes.get(page.n)
        if closing is None:
            pages.append(page)
            continue
        story, top, share, coda = closing
        primitives.extend(coda)
        if page.n in chosen:
            grid = _band_grid(style, shape, paper.frame_id)
            gutter = grid.gutter_px
            cell = (width - gutter * (grid.columns - 1)) // grid.columns
            pool = [
                item_id
                for item_id in more_pool(
                    plan,
                    printed | taken,
                    shape.band_max,
                    facts,
                    min_blurb_chars=shape.blurb_min_chars,
                )
                # The layout asks for a row a reader can read: a story whose own line fits no
                # cell of this measure cannot bid, so the band never prints a bare headline
                # (owner, D172/D174: a headline with nothing under it is an ad, not a story).
                if item_id in facts
                and fit_brief(
                    style,
                    cuts,  # type: ignore[arg-type]
                    facts[item_id],  # type: ignore[arg-type]
                    cell,
                    type_scale,  # type: ignore[arg-type]
                    grid.brief_lines,
                )
            ]
            if pool:
                band = preview_grid(
                    style,
                    cuts,  # type: ignore[arg-type]
                    facts,  # type: ignore[arg-type]
                    pool,
                    [cell] * grid.columns,
                    grid=grid,
                    principal=f"band:{story}",
                    type_scale=type_scale,  # type: ignore[arg-type]
                    one_credit=True,
                )
                label = band_label(style, min(len(pool), grid.columns))
                parts = _label_parts(style, label, frame.margin_left_px, top + 8, width)
                cells, _ = item_primitives(band, frame.margin_left_px, top + 32, width)
                parts.extend(cells)
                bottom = max(part.y_px + part.h_px for part in parts)
                raised = min(part.y_px for part in parts)
                slide = max(0, (foot - 18) - bottom)
                if raised + slide >= top + 8 and bottom - raised <= foot - top:
                    primitives.extend(
                        part.model_copy(update={"y_px": part.y_px + slide}) for part in parts
                    )
                    taken.update(pool)
                else:
                    reasons.append(
                        _band_unplaced(
                            story, page.n, share, shape, "band_too_tall", bottom - raised
                        )
                    )
            else:
                reasons.append(_band_unplaced(story, page.n, share, shape, "no_line_fits", 0))
        pages.append(page.model_copy(update={"primitives": primitives}))
    filled = paper.model_copy(update={"pages": pages})
    return filled.model_copy(update={"findings": [*filled.findings, *reasons]})


def _coda_parts(style: Style, body: object, x_px: int, y_px: int, width: int) -> list[Primitive]:
    """The read's one coda line, under the mark, in the paper's own tail voice (D170).

    A page form that already printed the tail (a mixed piece, a lead) keeps it: this draws the
    line only where the pour left it out, so one read never states its close twice.
    """
    from .printed_body import label as cut_label

    printed_number = getattr(body, "printed_number", None)
    total_number = getattr(body, "total_number", None)
    if printed_number is None or total_number is None:
        return []
    keyed = cut_label(style, "labels.body_cut.tail", printed_number, total_number)
    if not keyed.text:
        return []
    type_row = style.types["meta"]
    line = TextLine(text=keyed.text, width_px=min(width, max(40, len(keyed.text) * 7)))
    return [
        Primitive(
            type="text",
            role="credit",
            x_px=x_px,
            y_px=y_px,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
            item_id=getattr(body, "item_id", None),
            group_id="tail",
            tone="ink",
            numbers=list(keyed.numbers),
        )
    ]


def _band_unplaced(
    story: str, page: int, share: float, shape: object, cause: str, height: int
) -> Reason:
    """Why a band that won its page still did not print: the measure that refused it."""
    return Reason(
        kind="layout",
        code="page_end.band_unplaced",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "shape": getattr(shape, "name", ""),
            "cause": cause,
            "band_height_px": height,
        },
    )


def _rationed(story: str, page: int, share: float, shape: object, reason: str, name: str) -> Reason:
    """Why one band did not print: the fact that refused it, never prose (owner, D183)."""
    return Reason(
        kind="editor",
        code="page_end.band_rationed",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "shape": name,
            "cause": reason,
            "band_min_share": getattr(shape, "band_min_share", 0),
            "band_max_share": getattr(shape, "band_max_share", 0),
            "band_max_per_edition": getattr(shape, "band_max_per_edition", 0),
        },
    )


def page_end_marks(paper: PagePlan) -> list[tuple[int, str]]:
    """The reads that closed on their mark, with the page each closed on."""
    found: list[tuple[int, str]] = []
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.end_mark is not None and primitive.item_id:
                found.append((page.n, primitive.item_id))
    return found


def _band_grid(style: Style, shape: object, frame_id: str):
    """The band's grid for this frame: the shape's own column row (data, never a constant)."""
    columns = max(1, int(getattr(shape, "band_columns", {}).get(frame_id, 1)))
    return style.body_cut.preview.model_copy(update={"columns": columns, "rows": 1})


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
