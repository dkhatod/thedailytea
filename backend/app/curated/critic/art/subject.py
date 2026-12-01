"""A title fits, a subject is never hidden, and a still shows its subject whole.

`docs/art-direction.md` §8, "What the poster study proved":

- "A title fits. A title fits its cell by size, by wrapping or by the cell's weight. It never
  ends in an ellipsis."
- "A still obeys the subject rule. A banner printed as a still shows its subject whole. A crop
  that keeps only legs or a corner is refused."

§5 states the third: "Nothing hides the subject. A scrim or a vignette avoids the measured
subject. It darkens the sky behind the type, never the figure." And §13's poster decision
states the one lawful way to cross a figure: the layers are "the art, the name and the
figure", so a type box may reach the figure only when the page draws the figure in front of
it (`subject.mask` present) — the mask is what the reader draws over the type.

Every read here is a fact the picture states (`contracts/picture_facts.py`): the subject's box
in frame shares, its mask, and the reader's cover crop of the picture's stated frame. The judge
maps the shares to page pixels through the same `visible_share` the composer uses, so a crop
cannot pass one and fail the other.
"""

from __future__ import annotations

from app.curated.contracts.picture_facts import PictureFacts, of
from app.curated.contracts.type_ground import visible_share

from ..geometry import Box, boxes_of
from ..piece import TITLE_ROLES
from ..rules.base import Context, RuleRow
from .base import picture_record, pictures_under, row, words_of

#: The primitive types that print a word over art: the title and the numeral are the two the
#: law names ("It darkens the sky behind the type, never the figure").
ART_TYPE_ROLES: tuple[str, ...] = (*TITLE_ROLES, "numeral")


def fitted(ctx: Context) -> list[RuleRow]:
    """Every title the composer stopped with an ellipsis, which the poster study forbids."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.type not in ("text", "rows") or primitive.role not in TITLE_ROLES:
                continue
            text = words_of(primitive)
            if text and text.endswith(ELLIPSES):
                rows.append(
                    row(
                        ctx,
                        "fitted.ellipsis",
                        page.n,
                        item=primitive.item_id or "",
                        role=primitive.role,
                        chars=len(text),
                    )
                )
    return rows


#: What a title is cut with when the paper has to stop it, ASCII or typographic (§8).
ELLIPSES: tuple[str, ...] = ("…", "...")


def hidden(ctx: Context) -> list[RuleRow]:
    """Every type or numeral box that covers a measured subject the page does not mask."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.role not in ART_TYPE_ROLES or primitive.type not in ("text", "rows"):
                continue
            run = Box(primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px, primitive)
            for picture, picture_box in pictures_under(page, run):
                record = picture_record(ctx, picture)
                facts = of(record) if record is not None else None
                subject = facts.capacity.subject if facts is not None else None
                if facts is None or subject is None or subject.box is None:
                    continue
                if subject.mask:
                    continue  # the page may draw the figure in front: the lawful layer
                covered = _covered_box(record, picture_box, subject.box)
                if covered is None:
                    continue
                across, down = covered.overlap_px(run)
                if across <= 0 or down <= 0:
                    continue
                share = (across * down) / max(1, covered.w * covered.h)
                if share <= ctx.art.subject_cover_share:
                    continue
                rows.append(
                    row(
                        ctx,
                        "hidden.over_subject",
                        page.n,
                        item=primitive.item_id or picture.picture_item_id or "",
                        role=primitive.role,
                        share=round(share, 3),
                        allowed=ctx.art.subject_cover_share,
                    )
                )
    return rows


def stills(ctx: Context) -> list[RuleRow]:
    """Every still whose crop cuts its measured subject: the legs-and-a-corner defect."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in boxes_of(page):
            primitive = box.primitive
            if primitive is None or primitive.type != "picture":
                continue
            record = picture_record(ctx, primitive)
            facts = of(record) if record is not None else None
            subject = facts.capacity.subject if facts is not None else None
            if facts is None or subject is None or subject.box is None:
                continue
            cut = _cut_share(record, box, subject.box)
            if cut is None or cut <= ctx.art.stills_cut_share:
                continue
            rows.append(
                row(
                    ctx,
                    "stills.subject_cut",
                    page.n,
                    item=primitive.picture_item_id or "",
                    cut=round(cut, 3),
                    allowed=ctx.art.stills_cut_share,
                )
            )
    return rows


def _covered_box(record: object, box: Box, share: tuple[float, float, float, float]) -> Box | None:
    """A subject's box, in page pixels, for the crop the reader actually draws.

    The picture's own content frame is mapped through the reader's cover crop
    (`visible_share`), so a pillarboxed clip's bars are not counted as picture.
    """
    window = _window(record, box)
    if window is None:
        return None
    x0, y0, x1, y1 = window
    span_x = max(1e-9, x1 - x0)
    span_y = max(1e-9, y1 - y0)
    sx0, sy0, sx1, sy1 = share
    if sx1 <= x0 or sx0 >= x1 or sy1 <= y0 or sy0 >= y1:
        return None
    left = box.x + (max(sx0, x0) - x0) / span_x * box.w
    right = box.x + (min(sx1, x1) - x0) / span_x * box.w
    top = box.y + (max(sy0, y0) - y0) / span_y * box.h
    bottom = box.y + (min(sy1, y1) - y0) / span_y * box.h
    return Box(int(left), int(top), int(right - left), int(bottom - top))


def _window(record: object, box: Box) -> tuple[float, float, float, float] | None:
    """The share of the picture's frame the reader's crop shows, or `None` when unmeasured."""
    facts: PictureFacts = of(record)  # type: ignore[arg-type]
    if facts.capacity.px_w is None or facts.capacity.px_h is None:
        return None
    return visible_share(record, (box.x, box.y, box.w, box.h))  # type: ignore[arg-type]


def _cut_share(record: object, box: Box, share: tuple[float, float, float, float]) -> float | None:
    """How much of the measured subject the crop leaves out, as a share of the subject."""
    if record is None:
        return None
    window = _window(record, box)
    if window is None:
        return None
    sx0, sy0, sx1, sy1 = share
    whole = max(1e-9, (sx1 - sx0) * (sy1 - sy0))
    kept = max(0.0, min(sx1, window[2]) - max(sx0, window[0])) * max(
        0.0, min(sy1, window[3]) - max(sy0, window[1])
    )
    return 1.0 - kept / whole


__all__ = ["ART_TYPE_ROLES", "ELLIPSES", "fitted", "hidden", "stills"]
