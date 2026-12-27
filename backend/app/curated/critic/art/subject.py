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
from ..rules.rule_finding import Context, RuleRow
from .art_finding import picture_record, row, words_of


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


def _figure_in_front(page: object, text: object, picture: object, run: Box) -> bool:
    """Whether the plan draws this picture's masked or cut figure above the type, overlapping it.

    A subject mask fact alone is not permission: the u2netp pass states one on every figure, so
    the exemption must be the drawn stack (a mask/cut-out clip at a higher z over the text box).
    """
    text_z = getattr(text, "z", None) or 0
    for other in getattr(page, "primitives", ()):
        if getattr(other, "type", None) != "picture":
            continue
        clip = getattr(other, "clip", None)
        if clip is None or getattr(clip, "by", None) == "shape":
            continue
        if not (getattr(other, "z", None) or 0) > text_z:
            continue
        if not _same_picture(other, picture):
            continue
        box = Box(other.x_px, other.y_px, other.w_px, other.h_px, other)
        across, down = box.overlap_px(run)
        if across > 0 and down > 0:
            return True
    return False


def _same_picture(one: object, other: object) -> bool:
    """Whether two primitives draw the same picture: same address or same owning item."""
    if one is other:
        return True
    src = getattr(one, "src", None)
    if src and src == getattr(other, "src", None):
        return True
    owner = getattr(one, "picture_item_id", None)
    return bool(owner and owner == getattr(other, "picture_item_id", None))


def _window(record: object, box: Box) -> tuple[float, float, float, float] | None:
    """The share of the picture's frame the reader's crop shows, or `None` when unmeasured."""
    facts: PictureFacts = of(record)  # type: ignore[arg-type]
    if facts.capacity.px_w is None or facts.capacity.px_h is None:
        return None
    return visible_share(record, box)  # type: ignore[arg-type]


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


__all__ = ["ELLIPSES", "fitted", "stills"]
