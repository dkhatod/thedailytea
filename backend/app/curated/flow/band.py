"""The page-end count band: More's unprinted stories, in the form the hole and material fit.

The band is one negotiation (ADR-0121) inside the family ADR-0114 names. The material offers
stories with a printable line (and, for a spotlight, one clean picture); the layout asks for a
cell, a column count and a hole; `choose_band` compares the measured remaining air, with style
preferences and a small repetition penalty. Every choice is a row in the shape (`band_forms`)
and states `page_end.band_form {form, cause}`; a band that wins its
page but cannot be placed states `page_end.band_unplaced`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.body_cut import PreviewGrid
from app.curated.contracts.common import Reason
from app.curated.contracts.edition_shape import BandForm, EditionShape
from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from . import memo as memo_mod
from .picture_moves import picture_treatment
from .pieces import block_item, item_words
from .row import fit_brief, preview_grid
from .write import item_primitives

#: The label's height and the space under it: the hairline, the kicker, then the cells.
LABEL_H_PX = 32
#: The air the band keeps under the foot and above the last body line.
FOOT_AIR_PX = 18
KICKER_AIR_PX = 8


@dataclass(frozen=True)
class BandChoice:
    """One band the hole accepts: its form, its rendered parts and the stories it prints."""

    form: str
    parts: list[Primitive]
    stories: tuple[str, ...]
    height_px: int
    anchor: str = "foot"
    cause: str = "chosen"


def band_grid(style: Style, form: BandForm, shape: EditionShape, frame_id: str) -> PreviewGrid:
    """The form's preview grid for this frame: its own columns capped by the frame's row."""
    columns = max(1, min(form.columns, shape.band_columns.get(frame_id, 1)))
    return style.body_cut.preview.model_copy(
        update={"columns": columns, "rows": 1, "brief_lines": form.brief_lines}
    )


def cell_width(width: int, grid: PreviewGrid) -> int:
    """One cell's measure: the frame's measure, split by the grid's own columns."""
    return (width - grid.gutter_px * (grid.columns - 1)) // grid.columns


def printable(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    grid: PreviewGrid,
    width: int,
    type_scale: TypeScale | None,
) -> list[str]:
    """The stories whose own line fits the cell the form gives them (no bare headlines)."""
    cell = cell_width(width, grid)
    return [
        item_id
        for item_id in ids
        if item_id in facts
        and fit_brief(style, cuts, facts[item_id], cell, type_scale, grid.brief_lines)
    ]


def choose_band(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    story: str,
    page: int,
    page_has_picture: bool,
    share: float,
    hole_px: int,
    width: int,
    type_scale: TypeScale | None,
    used: frozenset[str] | set[str],
) -> tuple[BandChoice | None, list[Reason]]:
    """Choose the form that leaves this page the least air, at the least taste.

    Every viable form is measured, not taken by a fixed order: a form that anchors to the foot
    fills the page to the foot, while a card after the coda leaves the air under it, so the
    measured page air decides first (owner, D224: no page gets worse). A form this edition
    already printed carries a small penalty, so variety holds where the page's air is equal;
    the family's preference breaks the last tie. A hard window or need still refuses a form
    outright, and the reason names it.
    """
    reasons: list[Reason] = []
    # **A figure makes a pick pop** (owner, 3 December 2026). The form is chosen by the air it
    # leaves, so a picture form loses to a rows form whenever the rows sit tighter. When the pool
    # holds a picture the style's own rows can cut, the picture form may spend the style's
    # `figure.band_bonus` of air: the band then prints a figure instead of a rule and a head, and
    # a band with no figure prints exactly as it did.
    figure = any(
        one in facts and picture_treatment(style, facts[one])[0] != "column" for one in ids
    )
    best: tuple[float, BandChoice] | None = None
    candidates = sorted(shape.band_forms, key=lambda one: -one.preference)
    for form in candidates:
        cause = _refusal(form, share, page_has_picture, frozenset())
        if cause is not None:
            reasons.append(form_reason(story, page, share, form.name, cause, shape))
            continue
        band, refusal = _fitted(
            style,
            shape,
            frame_id,
            cuts,
            facts,
            ids,
            form=form,
            story=story,
            width=width,
            type_scale=type_scale,
            hole_px=hole_px,
        )
        if band is None:
            reasons.append(form_reason(story, page, share, form.name, refusal, shape))
            continue
        # A foot anchor moves the remaining gap above the band; it does not remove it.
        air = max(0, hole_px - KICKER_AIR_PX - band.height_px) / max(1, hole_px)
        score = air + (0.03 if form.name in used else 0.0) - form.preference * 0.0001
        popping = figure and form.picture
        if popping:
            score -= style.figure.band_bonus
        if best is None or score < best[0]:
            cause_name = (
                "chosen_figure" if popping else "chosen_repeat" if form.name in used else "chosen"
            )
            best = (score, replace(band, cause=cause_name))
    if best is None:
        return None, reasons
    return best[1], reasons


def _fitted(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    form: BandForm,
    story: str,
    width: int,
    type_scale: TypeScale | None,
    hole_px: int,
) -> tuple[BandChoice | None, str]:
    """The form at the largest row count that fits the hole: a page end never forces a band."""
    # No row beyond the offered stories or the style's story budget can be printed.
    for rows in range(min(form.rows, len(ids), shape.band_max), -1, -1):
        band = _rendered(
            style,
            shape,
            frame_id,
            cuts,
            facts,
            ids,
            form=form.model_copy(update={"rows": rows}),
            story=story,
            width=width,
            type_scale=type_scale,
        )
        if isinstance(band, str):
            return None, band
        if (
            band.height_px + KICKER_AIR_PX + (FOOT_AIR_PX if band.anchor == "foot" else 0)
            <= hole_px
        ):
            return band, ""
    return None, "band_too_tall"


def _height_of(form: BandForm) -> int:
    """A refused form's own row count, for the unplaced reason (the fit was measured)."""
    return form.rows


def _refusal(
    form: BandForm, share: float, page_has_picture: bool, used: frozenset[str] | set[str]
) -> str | None:
    """Why a form is not in this page's family, or None when it is."""
    if not form.min_share <= share <= form.max_share:
        return "no_window"
    if form.without_picture and page_has_picture:
        return "page_has_picture"
    if form.name in used:
        return "form_recent"
    return None


def _form_key(form: BandForm) -> tuple[object, ...]:
    """Every field of the form row the render reads (a new row is one field here)."""
    return (
        form.name,
        form.min_share,
        form.max_share,
        form.preference,
        form.columns,
        form.brief_lines,
        form.picture,
        form.without_picture,
        form.rows,
        form.rows_brief_lines,
        form.anchor,
    )


def _rendered(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    form: BandForm,
    story: str,
    width: int,
    type_scale: TypeScale | None,
) -> BandChoice | str:
    """The form's parts for this pool, or the cause that refused it (memoised per request).

    The band is the page end's largest measured question: every form and row count asks the
    same stories at the same widths across every candidate of the walk. The answer depends
    only on the frozen style, shape, cuts, facts, ids, form, story, width and scale, so the
    request's memo keeps it (see `flow.memo`).
    """
    memo = memo_mod.active()
    if memo is None:
        return _rendered_uncached(
            style, shape, frame_id, cuts, facts, ids, form=form, story=story, width=width,
            type_scale=type_scale,
        )
    key = (
        id(style),
        id(shape),
        frame_id,
        id(cuts),
        id(facts),
        tuple(ids),
        _form_key(form),
        story,
        width,
        id(type_scale),
    )
    hit = memo.bands.get(key)
    if (
        hit is not None
        and hit[0] is style
        and hit[1] is cuts
        and hit[2] is facts
        and hit[3] is type_scale
        and hit[4] is shape
    ):
        memo.hits["band"] += 1
        answer = hit[5]
        if not isinstance(answer, BandChoice):
            return answer
        return replace(answer, parts=list(answer.parts))
    answer = _rendered_uncached(
        style, shape, frame_id, cuts, facts, ids, form=form, story=story, width=width,
        type_scale=type_scale,
    )
    memo.misses["band"] += 1
    memo.bands[key] = (style, cuts, facts, type_scale, shape, answer)
    memo._bounded(memo.bands)
    return answer


def _rendered_uncached(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    form: BandForm,
    story: str,
    width: int,
    type_scale: TypeScale | None,
) -> BandChoice | str:
    """The form's parts for this pool, or the cause that refused it."""
    grid = band_grid(style, form, shape, frame_id)
    pool = printable(style, cuts, facts, ids, grid, width, type_scale)
    if not pool:
        return "no_line_fits"
    if form.picture:
        return _spotlight(
            style,
            shape,
            frame_id,
            cuts,
            facts,
            pool,
            form=form,
            story=story,
            width=width,
            type_scale=type_scale,
        )
    # Only printable stories spend the style's per-band story budget.
    pool = pool[: shape.band_max]
    if not pool:
        return "no_line_fits"
    # The layout asks for the cells the material can fill: a story whose line fits no cell
    # did not bid, and a band of one story prints it across the measure, never half-width.
    grid = grid.model_copy(update={"columns": min(grid.columns, len(pool))})
    # **The band stacks before it drops a story.** A form that prints one cell across had to
    # keep the other stories out of the paper to keep its measure readable (edition 17 lost two
    # pages that way). A cell's measure is the constraint; the row count is the answer to it:
    # as many one-line rows as the form allows, so every story keeps a readable measure and
    # the paper keeps its material.
    rows = 1
    if form.rows:
        # A form that states rows grows by whole rows into the hole (`_fitted` takes the largest
        # count that fits), in as many columns as it has: a two-column form stacks pairs.
        rows = max(1, min(form.rows, -(-len(pool) // grid.columns)))
    grid = grid.model_copy(update={"rows": rows})
    printed = pool[: grid.columns * rows]
    label = _label(style, len(printed), width)
    cells = _grid(
        style,
        cuts,
        facts,
        printed,
        grid,
        principal=f"band:{story}",
        width=width,
        type_scale=type_scale,
    )
    parts = label + cells
    return BandChoice(
        form=form.name,
        parts=parts,
        stories=tuple(printed),
        height_px=_height(parts),
        anchor=form.anchor,
    )


def _spotlight(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    pool: Sequence[str],
    *,
    form: BandForm,
    story: str,
    width: int,
    type_scale: TypeScale | None,
) -> BandChoice | str:
    """One story's own picture and words, then a row or two of one-line excerpts."""
    # **The story whose picture can do something more wins the spotlight.** A band's picture is
    # its whole point, and a picture the style's own rows can cut (a figure on the paper, a loupe
    # on a detail) turns a card into art. The rows are the only judge: asking the chooser means a
    # new move is preferred the day its row lands, and a day with no such picture prints exactly
    # as it did (the fallback is the first still, unchanged).
    moved = next(
        (
            one
            for one in pool
            if has_still(facts[one]) and picture_treatment(style, facts[one])[0] != "column"
        ),
        "",
    )
    first = moved or next((one for one in pool if has_still(facts[one])), "")
    if not first:
        return "no_picture"
    values = item_words(style, facts[first])
    if not values.get("item.deck"):
        # A video states no deck; the source's own first sentence is the line its card prints.
        values["item.deck"] = values.get("item.description", "")
    card = block_item(
        style,
        "preview",
        values,
        width,
        cuts,
        item=facts[first],
        item_id=first,
        group_id=f"band:{story}",
        type_scale=type_scale,
    )
    head, depth = item_primitives(card, 0, LABEL_H_PX, width)
    if not any(one.type == "picture" and one.src for one in head):
        # The crop rules refused the still: the spotlight cannot earn its picture, so the
        # form does not bid (the next form prints rows instead).
        return "picture_refused"
    rest = [one for one in pool if one != first][: max(0, shape.band_max - 1)]
    rows: list[Primitive] = []
    # The stories the rows print beside the spotlight: none until a row grid holds them.
    kept = 0
    if rest:
        rows_grid = style.body_cut.preview.model_copy(
            update={
                "columns": max(
                    1,
                    min(2, len(rest), shape.band_columns.get(frame_id, 1)),
                ),
                "rows": form.rows if shape.band_columns.get(frame_id, 1) <= 1 else 1,
                "brief_lines": form.rows_brief_lines,
            }
        )
        # A row is a headline with its excerpt or it does not print: the same gate
        # the band's own cells pass (a bare headline is an ad, not a story).
        rest = printable(style, cuts, facts, rest, rows_grid, width, type_scale)[
            : rows_grid.columns * rows_grid.rows
        ]
        if rest:
            rows_grid = rows_grid.model_copy(update={"columns": min(rows_grid.columns, len(rest))})
            kept = rows_grid.columns
            rows = _grid(
                style,
                cuts,
                facts,
                rest,
                rows_grid,
                principal=f"band-rows:{story}",
                width=width,
                type_scale=type_scale,
                top=LABEL_H_PX + depth + 12,
            )
    # Only the stories the rows actually print are claimed: the label counts what a reader
    # can find, and a story the grid could not hold stays in More.
    printed = (first, *rest[:kept])
    label = _label(style, len(printed), width)
    parts = label + head + rows
    return BandChoice(
        form=form.name,
        parts=parts,
        stories=printed,
        height_px=_height(parts),
        anchor=form.anchor,
    )


def _grid(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    grid: PreviewGrid,
    *,
    principal: str,
    width: int,
    type_scale: TypeScale | None,
    top: int = LABEL_H_PX,
) -> list[Primitive]:
    """A preview grid's primitives at the band's own origin."""
    cell = cell_width(width, grid)
    band = preview_grid(
        style,
        cuts,
        facts,
        list(ids),
        [cell] * grid.columns,
        grid=grid,
        principal=principal,
        type_scale=type_scale,
        one_credit=True,
    )
    primitives, _ = item_primitives(band, 0, top, width)
    return primitives


def _label(style: Style, count: int, width: int) -> list[Primitive]:
    """The band's hairline and kicker: 'From More · n' (owner, D172)."""
    template = style.labels.get("reading.also", "From More · {count}")
    text = template.format(count=count)
    type_row = style.types["label"]
    line = TextLine(text=text, width_px=min(width, max(40, len(text) * 7)))
    return [
        Primitive(
            type="rule",
            role="rule",
            tone="soft",
            x_px=0,
            y_px=0,
            w_px=width,
            h_px=1,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=1,
            line_px=1,
        ),
        Primitive(
            type="text",
            role="label",
            x_px=0,
            y_px=6,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
        ),
    ]


def _height(parts: Sequence[Primitive]) -> int:
    """The band's own height, from its top rule to its lowest line."""
    return max(one.y_px + one.h_px for one in parts) - min(one.y_px for one in parts)


def form_reason(
    story: str, page: int, share: float, form: str, cause: str, shape: EditionShape
) -> Reason:
    """Why a form was chosen or skipped: the measured facts, never prose (D182/D183)."""
    row = next((one for one in shape.band_forms if one.name == form), None)
    return Reason(
        kind="editor",
        code="page_end.band_form",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "form": form,
            "cause": cause,
            "family": ",".join(one.name for one in shape.band_forms),
            "band_max": shape.band_max,
            **(
                {"min_share": row.min_share, "max_share": row.max_share, "rows": row.rows}
                if row is not None
                else {}
            ),
        },
    )


def _unplaced(story: str, page: int, share: float, form: str, cause: str, height: int) -> Reason:
    """Why a band that won its page still did not print: the measure that refused it."""
    return Reason(
        kind="layout",
        code="page_end.band_unplaced",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "form": form,
            "cause": cause,
            "band_height_px": height,
        },
    )
