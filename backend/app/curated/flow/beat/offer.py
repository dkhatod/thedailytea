"""What an edition negotiates: its pool, its salience, and its leaf slots.

Lane 2 lands the beat negotiation in the real flow: every story in the plan's reading
order offers its stills for its head page, the over-lead is the first form in production,
and every decision rides a structured reason into the colophon. Lane 3 answers the
flow's question beside it: the leaf. The negotiation prices the leaf by measured fit —
a still that fills the page it would take takes a page (the dedicated leaf, v11 F),
a still that does not shares the page in the room the text leaves (the inline leaf,
v11 D) — and the stream operation (`stream.apply_leaf`) lands the slot before the
pour, the way the plate does. The pour owns pages, as always.

The salience authority is the plan's own data (GAP-12): the editor built the reading
order from the ranker, and the flow reads that order — it never imports the editor and
never restates the rank.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..column_items import src_key
from ..section_types import Section
from .forms import Frame
from .land import land
from .negotiate import negotiate_beat
from .pool import BeatPool, BeatStill


def salience_of(plan: EditorialPlan, item_id: str) -> float:
    """The story's salience in [0, 1], read from the plan's reading order.

    The lead prices at full salience; every later story decays by its position in the
    order. A story the plan does not order prices at zero: the negotiation can refuse,
    never elevate.
    """
    if plan.lead == item_id:
        return 1.0
    order = plan.order
    if not order or item_id not in order:
        return 0.0
    position = order.index(item_id)
    return (len(order) - position) / len(order)


def edition_stills(
    facts: Mapping[str, ItemFacts],
    plan: EditorialPlan,
    claimed: set[str],
) -> list[BeatStill]:
    """The edition's offer pool: every body picture, the cover's claim excluded.

    The cover reserves its still before the body is built (the registry the builder
    shares); a reserved still is not an offer. The pool dedupes on content identity
    (GAP-11) and shrinks as the negotiation spends.
    """
    stills: list[BeatStill] = []
    stories = [plan.lead, *plan.order] if plan.lead else list(plan.order)
    seen: set[str] = set()
    for story in stories:
        if story in seen:
            continue
        seen.add(story)
        item = facts.get(story)
        if item is None:
            continue
        for index, block in enumerate(item.body):
            picture = block.picture if block.kind == "image" else None
            if picture is None or picture.url is None:
                continue
            if src_key(picture.url) in claimed:
                continue
            stills.append(
                BeatStill(
                    item_id=story,
                    block_index=index,
                    url=picture.url,
                    facts=picture.facts,
                    salience=salience_of(plan, story),
                )
            )
    return stills


def picture_height_of(sections: Sequence[Section], story: str, block_index: int) -> int | None:
    """The stream's own measured picture height for one of the story's image blocks."""
    for section in sections:
        if not section.items:
            continue
        for item in section.items:
            if (
                item.item_id == story
                and item.block_index == block_index
                and item.block_kind == "image"
            ):
                heights = [part.height_px for part in item.parts if part.type == "picture"]
                if heights:
                    return max(heights)
    return None


def held_images(sections: Sequence[Section]) -> frozenset[tuple[str, int]]:
    """The image blocks the stream holds, as `(story, block)`: the only stills a flow slot can land.

    The pool offers every still a story states, and the cut keeps few of them. A form chosen for a
    still the stream does not hold lands nowhere (`outcome: unapplied`) while a still it does hold
    goes unoffered, so the flow question asks about printable material only.
    """
    return frozenset(
        (item.item_id, item.block_index)
        for section in sections
        if section.pages is None and not section.groups
        for item in section.items
        if item.block_kind == "image" and item.item_id and item.block_index is not None
    )


def offer_beats(
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    claimed: set[str],
    type_scale: TypeScale | None = None,
) -> tuple[list[Reason], Sequence[Section] | None]:
    """Negotiate the edition's beats in the plan's reading order; return reasons and
    the stream as the leaf slots landed it (`None` when no leaf moved it).

    Two questions per story, in the layout's order: the head (the over-lead) and the
    flow (the leaf). The negotiation spends one pool as it runs: the lead's story
    prices first, and a still it takes is gone from every later offer (the edition's
    uniqueness law). The over-lead's one stream fact the core cannot see is the
    picture's measured height in the stream: a picture taller than the negotiated
    share is refused here, and it prints where the author placed it — the layout
    changes, never the material by force. A leaf the stream cannot honour (its
    picture is not in the stream) is recorded as unapplied and left as authored.
    Reasons ride back for the colophon.
    """
    reasons: list[Reason] = []
    if style.beat is None or not style.beat.forms:
        return reasons, None
    pool = BeatPool(edition_stills(facts, plan, claimed))
    stories = [plan.lead, *plan.order] if plan.lead else list(plan.order)
    seen: set[str] = set()
    beat_sections: Sequence[Section] | None = None
    spent_full_page = 0
    for story in stories:
        if story in seen or facts.get(story) is None:
            continue
        seen.add(story)
        head = negotiate_beat(
            item_id=story,
            pool=pool,
            beat=style.beat,
            frame=frame,
            salience=salience_of(plan, story),
            ends_page=True,
            slot="head",
            spent_full_page=spent_full_page,
        )
        if head is not None:
            current = beat_sections if beat_sections is not None else sections
            max_height = frame["content_height_px"] * frame["lead_picture_share"]
            height = picture_height_of(current, story, head.still.block_index)
            if height is not None and height > max_height:
                pool.refuse(head.still)  # a refused still offers no later slot
                reasons.append(
                    Reason(
                        kind="layout",
                        code="layout.immersive_beat",
                        params={
                            "item": story,
                            "block": head.still.block_index,
                            "form": head.form_id,
                            "outcome": "refused",
                            "refusal": "picture_share",
                            "height_px": height,
                            "limit_px": round(max_height),
                        },
                    )
                )
            else:
                reasons.append(head.reason)
        leaf = negotiate_beat(
            item_id=story,
            pool=pool,
            beat=style.beat,
            frame=frame,
            salience=salience_of(plan, story),
            ends_page=True,
            slot="flow",
            spent_full_page=spent_full_page,
            landable=held_images(beat_sections if beat_sections is not None else sections),
        )
        if leaf is None:
            continue
        slot_kind = leaf.geometry.params["slot_kind"]
        applied = land(
            leaf,
            beat_sections if beat_sections is not None else sections,
            facts,
            style,
            cuts,
            int(frame["content_px"]),
            type_scale,
        )
        if applied is None:
            reasons.append(
                Reason(
                    kind="layout",
                    code="layout.immersive_beat",
                    params={
                        "item": story,
                        "block": leaf.still.block_index,
                        "form": leaf.form_id,
                        "outcome": "unapplied",
                        "slot_kind": slot_kind,
                    },
                )
            )
            continue
        beat_sections = applied
        if slot_kind == "dedicated":
            spent_full_page += 1
        reasons.append(leaf.reason)
    return reasons, beat_sections
