"""A block's picture part: its box, its scale, and whether it prints whole (SC1b/3).

One responsibility, split out of `flow/block_parts.py` when the whole-fit wire pushed that file past
its 700-line ceiling: the part a picture makes inside a block — the width the slot allows, the
height its own proportion asks for, the scale the critic reads, and the one case where the box is
the picture's own rectangle with the spare stated as air. The block builder calls `picture_part`;
nothing else changed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.curated.contracts.common import Box
from app.curated.contracts.editorial import format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import of
from app.curated.contracts.renditions import identity
from app.curated.contracts.shots import Ask, Choice, ask
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.contracts.type_ground import frame_share, visible_share

from .pick_and_crop import whole_fit_scale

if TYPE_CHECKING:  # a cycle, broken where it is only a name
    from .block_parts import BlockContext, Part

from .picture_width import (
    context_picture,
    grow_to,
    need_px,
    offered,
    picture_scale,
    picture_width,
    rendition_of,
    rendition_reasons,
    shrink_for,
    smallest_that_holds,
)


def picture_part(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, w_px: int, glue: int
) -> Part | None:
    """A picture's box: the slot's width within the style's limits, at its own aspect.

    The edition's scale (§7.5 step 3) moves a picture that follows it by one step a setting,
    inside the slot's own limits. A picture the size of its column states `scale_step: 0`; a
    column picture that grew would be wider than the column it stands in.
    """
    # `Part` and `BlockContext` are `blocks.py`'s own: it imports this module, so the one name the
    # body constructs is imported here rather than at module load (a cycle, broken in the smallest
    # place). The annotations above are strings (`from __future__ import annotations`).
    from .block_parts import Part

    picture = context_picture(ctx)
    if (
        picture is None
        or of(picture).affordance.refusal == "missing_file"
        or not (picture.url or "").strip()
    ):
        # Ingest stated that the file could not be fetched or was refused (DK0402's
        # `Picture.missing`), or the picture is a label and a colour with no file at all (a fixture
        # cover's placeholder). A frame that never fills is worse than the space: a box drawn empty
        # is a defect (plan §8.0, the owner's rule).
        return None
    # The row's own focal wins over the scope's: a plate that states where its window sits is
    # drawing THAT window, and every decision below (the whole-fit law, the crop, the clip's mask)
    # must read the same one. Before this, a stated focal reached the reader's `object-position`
    # only, so the composer still judged a centred crop and printed a whole-fit picture the designer
    # had already placed (FD1b, the atelier's break-out).
    focal = primitive.picture_focal if primitive.picture_focal is not None else ctx.focal
    shrink = shrink_for(style, primitive, picture)
    # The box is solved against the largest size the picture offers, then the smallest rendition
    # that holds that box is the one printed (ADR-0116 amendment 01): a 320 px form never caps the
    # box a page gave the plate, and no page prints a larger file than its box needs.
    most = offered(picture)
    width = picture_width(
        style, primitive, ctx, w_px, shrink_for(style, primitive, most), picture=most
    )
    if ctx.hold_w_px:
        # The art-led fallback: the crop's own source width is the ceiling, so the picture prints at
        # 1:1 instead of stretched past its pixels (docs §13).
        width = min(width, ctx.hold_w_px)
    height = round(width * shrink_for(style, primitive, most))
    # **A picture never takes the page from the words.** The box states its height, and the style
    # says the most of it a picture may use (`FigureRules.page_share`): a taller picture steps down
    # to that share, keeping its own proportion, so the head it stands under always has body under
    # it. A part that says `fill` is the box's own hole, so the share does not apply to it. The
    # share is a number a designer tunes, not a fact this module guesses. A ground that says `fill`
    # (its anchor) is the box's hole too: `picture_anchor: fill` lets its crop cover the box
    # (`contracts/block_language`), and the layer then stretches its height to the box — capping the
    # height here first would shrink the width to the share of a box both plates share, so two slots
    # of different widths drew one width. The share governs body pictures
    # (`contracts/picture.FigureRules.page_share`); a `top`-anchored ground keeps its own measured
    # height under the share, as before.
    covers_box = primitive.picture_role == "ground" and primitive.picture_anchor == "fill"
    if ctx.box_h_px > 0 and not primitive.fill and not covers_box:
        share = style.figure.page_share
        cap = round(ctx.box_h_px * share)
        if cap > 0 and height > cap:
            height = cap
            width = round(height / max(0.01, shrink_for(style, primitive, most)))
    # A block's shot row (ADR-0116, ADR-0121): the part asks for a shot, the box takes the shot's
    # own proportion, and the choice is stated. A shot that would cut the subject is refused by name
    # and the part keeps the proportion its own facts ask for.
    shots: list[Choice] = []
    if primitive.picture_shot is not None and not (primitive.fill and ctx.box_h_px > 0):
        shot = ask(
            most,
            Ask(
                aspect=width / max(1, height),
                prefer=(primitive.picture_shot,),
                px=(width, height),
                density=style.picture_density,
            ),
            style.shot_rules,
        )
        shots.append(shot)
        height = max(1, round(width / max(1e-6, shot.aspect)))
    # A part that says `fill` takes the height of the box it stands in and its crop is that box's
    # aspect (ADR-0116, ADR-0121): the material offers a shot, the hole asks, and the choice says
    # which shot it drew or why the preference could not be placed. A refusal keeps the honest
    # shot's own height and the page states its air; the material is never stretched to fill.
    if primitive.fill and ctx.box_h_px > 0:
        shot = ask(
            most,
            Ask(
                aspect=width / max(1, ctx.box_h_px),
                prefer=style.shot_rules.prefer,
                fill=True,
                px=(width, ctx.box_h_px),
                density=style.picture_density,
            ),
            style.shot_rules,
        )
        shots.append(shot)
        height = min(ctx.box_h_px, round(width / max(1e-6, shot.aspect)))
        height = max(height, 1)
    # A picture that states mattering words no crop of this slot can keep prints its own rectangle
    # (ADR-0116's whole fit, SC1b/3) and the page keeps the rest as air it states
    # (`art.picture.whole_fit`), never a letterbox bar. One helper, three builders.
    slot, held = whole_fit_scale(
        most,
        Box(0, 0, width, height),
        picture_scale(style, primitive, most, width, height),
        focal,
    )
    # The rendition must hold the SHOT the page prints, not the whole frame it happens to be (D160):
    # a 400 px box cut from a tenth of the still needs 4 000 px of file, and a whole fit shows the
    # frame's content. The window is in the picture's frame shares either way.
    window = frame_share(most) if held.fit == "whole" else visible_share(most, slot, focal)
    density = style.picture_density
    picture = smallest_that_holds(picture, (slot.w, slot.h), window, density)
    shrink = shrink_for(style, primitive, picture)
    width, height = slot.w, slot.h
    scale = picture_scale(style, primitive, picture, width, height)
    if held.fit == "whole":
        scale = scale.model_copy(update={"fit": "whole", "reasons": held.reasons})
    stated = rendition_of(picture, (width, height))
    reasons = [one for shot in shots for one in shot.reasons]
    reasons.extend(scale.reasons)
    if stated is not None:
        reasons.extend(
            rendition_reasons(
                picture,
                stated,
                need_px((width, height), window, density),
                density,
            )
        )
    if reasons:
        # Every choice states its reason, naming the parameter (PIONEER-STANDARD §2 law 4, ADR-0121
        # §4).
        scale = scale.model_copy(update={"reasons": tuple(reasons)})
    scale = _move_scale(style, ctx.item, picture, scale)
    return Part(
        type="picture",
        role="picture",
        tone=primitive.tone or "ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=height,
        glue_px=glue,
        alt=picture.label,
        src=picture.url,
        play=is_video(ctx.item),
        badge=length_label_of(ctx.item),
        picture_item_id=ctx.item.item_id if ctx.item is not None else None,
        picture=picture,
        focal=focal,
        anchor=primitive.picture_anchor,
        grow_to_px=grow_to(style, primitive, picture, width, shrink),
        picture_scale=scale,
        picture_rendition=stated,
    )


def is_video(item: ItemFacts | None) -> bool:
    """Whether an item is a video: its still takes a play mark and its length over it (§5).

    The owner's decisions of 16 November 2026 hang off this one fact (plan §8.0): a video lead's
    page is the cover, and a video's length prints once, over its still.
    """
    return item is not None and item.kind == "video"


def length_label_of(item: ItemFacts | None) -> str | None:
    """A still's length over it, as the paper writes it: `18:24`, or None.

    The value is the item's own length in minutes, because that is what the facts state; a
    style may print the words beside the title instead (`watch` does), and this is the badge
    a reader may draw over the picture.
    """
    if item is None or item.length is None:
        return None
    if item.length.unit != "watch":
        return None
    value = format_minutes(item.length.value)
    return f"{value} min" if value else None


def _move_scale(style, item, picture, scale):
    """The scale with the move this picture earns, chosen where the part is built.

    One picture part is built here for every desk, block and wall, so this is the one place the
    move can be chosen without a second choice elsewhere. A block path that already chose a move
    keeps it (`apply_treatment` sets a treatment before this runs), and a picture whose row names
    no clip keeps the frame it had: only a move that states its ink changes what prints.
    """
    if item is None or scale.treatment not in ("none",):
        return scale
    # **One figure per story.** A story's figure is its own picture, standing bare on the paper
    # (the owner's decision, 3 December 2026). A second measured matte in the same item — a body
    # photo, a second still — prints in its column: two cut-outs above one headline read as twins
    # competing, and the paper prints one face of one thing.
    own = item.picture.url if item.picture is not None else None
    if own is None or _stem(picture.url) != _stem(own):
        return scale
    from .picture_moves import picture_treatment

    treatment, reason = picture_treatment(style, item.model_copy(update={"picture": picture}))
    row = next((r for r in style.picture_treatments if r.treatment == treatment), None)
    if row is None or treatment in ("none", "column"):
        return scale
    reasons = (*scale.reasons, reason) if reason is not None else scale.reasons
    return scale.model_copy(update={"treatment": treatment, "reasons": reasons, "clip": row.clip})


#: A host's width directive, in the three shapes our sources publish: `w_728`, `w=728`, `,w_728,`.
#: Owned by `contracts/renditions` (`identity`), the module that owns the width table: a page and a
#: run must not disagree about whether two addresses are one photograph.
def _stem(url: str | None) -> str:
    """A picture's address without the size a host was asked for: the same photo, two renditions.

    A part's picture is the *negotiated* rendition (`w_728` where the item states `w_1456`), so a
    plain string compare says "another picture" about the same photograph and skipped the move
    entirely. Identity is the address, never the width: the size is a decision the page made, not
    a different picture.
    """
    return identity(url)
