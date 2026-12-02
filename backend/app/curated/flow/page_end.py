"""A page's end: the mark a cut story closes on, and the hole a page leaves there.

Two jobs, one place, because they are the same question asked of the same page: "what does the
material put at the end?" (owner, D138/D162; ADR-0121's negotiation lands here next).

`mark_cut_stories` runs after the pour, on the composed pages, so the mark cannot be lost by a
later pass: the printed end is the authority (`PrintedBody`), not the builder's request.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.common import Reason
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


def blurb_of(item: object, min_chars: int) -> str:
    """The story's own standfirst or description, when it is clean enough to print (D170/D172).

    The blurb is the item's first paragraph with chrome cut (a source's own kicker, a
    subscription line). A story with no blurb of `min_chars` clean characters cannot bid: the band
    never slots in a headline with nothing under it (owner, D183's 'not ad-like' rule).
    """
    from app.curated.facts.body_chrome import page_chrome

    for block in getattr(item, "body", ()):
        if getattr(block, "kind", "") != "paragraph":
            continue
        text = (getattr(block, "text", "") or "").strip()
        if page_chrome(text):
            continue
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
    from .row import preview_grid
    from .write import item_primitives

    shape = style.pages.shape(plan.inputs.preset.time)
    if not page_end_marks(paper) or shape.band_max <= 0:
        return paper
    frame = next(one for one in style.frames if one.frame_id == paper.frame_id)
    foot = frame.height_px - frame.margin_bottom_px
    width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    printed = set(paper.printed_bodies)
    # 1. The holes: every read that closed on its mark, with the space under its own ink.
    holes: dict[int, tuple[str, int, float]] = {}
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
        holes[page.n] = (story, top, max(0, foot - top) / max(1, foot))
    # 2. The ration: the largest holes win, one band per spread, never two editions over.
    reasons: list[Reason] = []
    chosen: list[int] = []
    ranked = sorted(holes, key=lambda number: -holes[number][2])
    for number in ranked:
        story, _, share = holes[number]
        name = shape.name or shape.default_name
        if share < shape.band_min_share:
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
    # 3. The placement: bottom-anchored on its own foot, under its hairline and kicker.
    taken: set[str] = set()
    pages: list[Page] = []
    for page in paper.pages:
        if page.n not in chosen:
            pages.append(page)
            continue
        story, top, share = holes[page.n]
        pool = [
            item_id
            for item_id in more_pool(
                plan,
                printed | taken,
                shape.band_max,
                facts,
                min_blurb_chars=shape.blurb_min_chars,
            )
            if item_id in facts
        ]
        primitives = list(page.primitives)
        if pool:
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
            label = band_label(style, min(len(pool), _band_grid(style).columns))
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
        pages.append(page.model_copy(update={"primitives": primitives}))
    filled = paper.model_copy(update={"pages": pages})
    return filled.model_copy(update={"findings": [*filled.findings, *reasons]})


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
