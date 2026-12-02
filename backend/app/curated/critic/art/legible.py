"""Readable type: every glyph run clears its floor on the ground actually under it.

`docs/art-direction.md` §2: "Type on art is always readable: text reaches 4.5 to 1 against
the pixels under every glyph, and display type 3 to 1." §8, "What the poster study proved",
adds why the order of the six moves is not enough: "Whether a move makes type readable
depends on the type's size and the measured ground under it, so the judge tests the move on
the real run."

So this rule measures the run the reader draws, with the one sampler the composer uses
(`contracts.type_ground`, ORDER.md P2): the picture's own 6x6 quiet cells under the glyphs,
through the reader's cover crop, composited with the scrim the plan states on the primitive.
A run that sits on no picture sits on a flat ground, which is `contrast.text_contrast`'s
business, and this rule stays silent about it.

A run whose picture has no measured cells is not measured, and the rule counts it: a judge
that cannot see the ground must not report a pass.
"""

from __future__ import annotations

from app.curated.contracts.common import Box as Paper
from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.page_plan import Palette
from app.curated.contracts.picture_facts import of
from app.curated.contracts.type_ground import printed_ink, samples_under

from ..contrast import _floor, _text_colour
from ..geometry import Box
from ..rules.base import Context, RuleRow
from .base import picture_record, pictures_under, row

#: The primitive types that print words a reader reads.
TEXT_TYPES = ("text", "rows")


def legible(ctx: Context) -> list[RuleRow]:
    """Every run on art under its floor, plus one reading of the runs this rule could not see.

    The colours read are the *page's*: a page that took its article's accent prints that ink,
    and the edition's palette would measure a colour the reader never draws (the 30 November
    feature's numbered plate, measured 2 December).
    """
    rows: list[RuleRow] = []
    unmeasured: list[int] = []
    for page in ctx.plan.pages:
        palette = page.palette or ctx.plan.palette
        background = palette.stock if page.stock else palette.paper
        for primitive in page.primitives:
            if primitive.type not in TEXT_TYPES:
                continue
            run = Box(primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px, primitive)
            for picture, picture_box in pictures_under(page, run):
                record = picture_record(ctx, picture)
                facts = of(record) if record is not None else None
                if facts is None or not facts.capacity.quiet_cells:
                    unmeasured.append(page.n)
                    continue
                form = primitive.form
                night = (
                    (form.night if form is not None and form.night else None)
                    or (facts.palette.night if facts.palette is not None else None)
                    or background
                )
                backdrops = samples_under(
                    record,  # type: ignore[arg-type]
                    Paper(picture_box.x, picture_box.y, picture_box.w, picture_box.h),
                    (run.x, run.y, run.w, run.h),
                    scrim_px=form.scrim_px if form is not None else 0,
                    core_px=form.scrim_core_px if form is not None else 0,
                    side=form.scrim_side if form is not None else "left",
                    night=night,
                    focal=form.focal if form is not None else None,
                )
                if not backdrops:
                    unmeasured.append(page.n)
                    continue
                colour = _ink(palette, primitive, background=background, stocked=page.stock)
                size = float(primitive.size_px or 0.0)
                floor = _floor(size, ctx.art)
                # The reader draws the composited ink, so the judge measures it: an alpha or an
                # overprint changes what the eye reads, never the stated hex (D217).
                printed = [
                    printed_ink(
                        colour, back, opacity=primitive.opacity, blend_mode=primitive.blend
                    )
                    for back in backdrops
                ]
                ratio = min(
                    (
                        contrast_ratio(ink, back)
                        for ink, back in zip(printed, backdrops, strict=True)
                    ),
                    default=21.0,
                )
                if ratio < floor:
                    rows.append(
                        row(
                            ctx,
                            "legible.below_floor",
                            page.n,
                            item=primitive.item_id or "",
                            role=primitive.role,
                            ratio=round(ratio, 2),
                            floor=floor,
                            size_px=round(size, 1),
                            fg=colour,
                            samples=len(backdrops),
                            scrim_px=form.scrim_px if form is not None else 0,
                        )
                    )
    if unmeasured:
        rows.append(
            row(
                ctx,
                "legible.unmeasured",
                None,
                runs=len(unmeasured),
                pages=len(set(unmeasured)),
            )
        )
    return rows


def _ink(page_palette: Palette, primitive: object, *, background: str, stocked: bool) -> str:
    """The colour a run prints in: the ink the plan states, else the tone the reader picks.

    `FormMarks.ink` is the colour the shape chose for its ground (a poster's own ink). When
    the plan states none, the tone names a palette slot and the reader resolves it the way
    `contrast._text_colour` does — one derivation, not a second. The palette is the page's own,
    so the ink measured is the ink the reader draws.
    """
    form = getattr(primitive, "form", None)
    if form is not None and form.ink:
        return form.ink
    tone = getattr(primitive, "tone", None) or "ink"
    colour = _text_colour(page_palette, tone, background, stocked=stocked)
    return colour or background


__all__ = ["TEXT_TYPES", "legible"]
