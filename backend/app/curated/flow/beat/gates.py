"""The beat's gate chain: the refusals a (form, still) pair must pass before it prices.
The order is the law's order, and each gate is one function so a gate is added by
appending a row to `CHAIN`, never by editing a neighbour:

1. **scene** — the picture must be a scene the page may place: no refusal stated,
   measured (the whole law, DK0471: never place what the engine cannot see);
2. **aspect** — the form suits some proportions (`min_aspect`, `max_aspect`);
3. **boundary** — the seam law: a form that may not stop the reader is refused
   mid-story (the preview law: the "continues" affordance is legal on the end
   page only);
4. **uniqueness** — the still's content identity is spent in this rendition;
5. **cap** — a full-page form would pass the edition's `leaf_cap`;
6. **floor** — the story holds fewer unplaced stills than the form's `min_stills`.

Each refusal is a structured reason naming its parameter, so the colophon can print
what was refused and which row did it. The scene's *quality* — how placeable it
is, in [0, 1] — is the price's multiplier, not a gate: a bad scene prices low,
it does not refuse (the cap and the reader are the gates; taste is the price).
GAP-13: the quality predicate lives here while it has one consumer; the dark
room's tint chooser is the second, and the lift to the facts layer happens then.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.curated.contracts.beat import BeatFormRow, BeatStyle
from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import PictureFacts

from .forms import Frame, consumes_page
from .pool import BeatPool, BeatStill


def scene_quality(facts: PictureFacts) -> float:
    """How placeable the scene is, in [0, 1]: its quiet room, its lettering.

    A measured still starts at 0.5 — a photograph the engine can see. Its quiet
    region is the room a form places type and chrome beside: the quieter the
    scene, the closer to 1. Baked text is lettering on the picture, and
    lettering pulls the eye from the reading column: it subtracts its coverage.
    Unmeasured stills score 0 — the scene gate refuses them before the price
    runs, so the number only ever multiplies a still that may be placed.
    """
    if not facts.affordance.measured:
        return 0.0
    quality = 0.5
    quiet = facts.capacity.quiet_region
    if quiet is not None:
        quality += 0.5 * quiet.share
    text = facts.capacity.baked_text
    if text:
        coverage = sum((box[2] - box[0]) * (box[3] - box[1]) for box in text)
        quality -= 0.5 * coverage
    return min(1.0, max(0.0, quality))


def scene_gate(still: BeatStill) -> Reason | None:
    """A picture the engine cannot see or must not print is not a scene."""
    affordance = still.facts.affordance
    if affordance.refusal is not None:
        return Reason(
            kind="layout",
            code="beat.scene.refusal",
            params={
                "item": still.item_id,
                "block": still.block_index,
                "refusal": affordance.refusal,
            },
        )
    if not affordance.measured:
        return Reason(
            kind="layout",
            code="beat.scene.unmeasured",
            params={
                "item": still.item_id,
                "block": still.block_index,
                "reason": affordance.unmeasured_reason or "absent",
            },
        )
    return None


def aspect_gate(row: BeatFormRow, still: BeatStill) -> Reason | None:
    """A form suits some proportions: a still outside the row's band offers it nothing.

    The measured pixels answer (width over height). A still the engine cannot measure never
    reaches this gate (the scene gate refuses it first), so a missing size is not a guess.
    """
    capacity = still.facts.capacity
    if row.min_aspect is None and row.max_aspect is None:
        return None
    if not capacity.px_w or not capacity.px_h:
        return None
    aspect = capacity.px_w / capacity.px_h
    low, high = row.min_aspect or 0.0, row.max_aspect or float("inf")
    if low <= aspect <= high:
        return None
    return Reason(
        kind="layout",
        code="beat.form.aspect",
        params={
            "form": row.form_id,
            "aspect": round(aspect, 3),
            # An open end of the band is absent, not null: a reason param is a scalar.
            **({"min": row.min_aspect} if row.min_aspect is not None else {}),
            **({"max": row.max_aspect} if row.max_aspect is not None else {}),
        },
    )


def boundary_gate(row: BeatFormRow, *, ends_page: bool) -> Reason | None:
    """The preview law: a form that may not stop the reader is refused mid-story."""
    if not row.may_mid_story and not ends_page:
        return Reason(
            kind="layout",
            code="beat.preview.law",
            params={"form": row.form_id, "ends_page": False},
        )
    return None


def uniqueness_gate(still: BeatStill, pool: BeatPool) -> Reason | None:
    """The uniqueness law: a spent still does not offer again.

    The pool is the authority: spending removes the still from `offers`, so a
    still that is not offered is spent (or refused at the pool's construction,
    which is the same spend — it never places). The gate only states the
    refusal the pool already made, with the reason the colophon prints.
    """
    if still not in pool.offers:
        return Reason(
            kind="layout",
            code="beat.unique.spent",
            params={"item": still.item_id, "block": still.block_index},
        )
    return None


def cap_gate(
    row: BeatFormRow,
    still: BeatStill,
    *,
    spent_full_page: int,
    beat: BeatStyle,
    frame: Frame,
) -> Reason | None:
    """The cap: full-page forms count against `leaf_cap`; the slot is one for news.

    A form spends the slot unconditionally when its row states `full_page`, or by
    fit when its geometry answers it (the leaf's dedicated page). An inline leaf
    shares the page and never spends the slot, so a second leaf may still land —
    the cap counts pages, not pictures.
    """
    if consumes_page(row.form_id, row, still, frame) and spent_full_page >= beat.leaf_cap:
        return Reason(
            kind="layout",
            code="beat.leaf_cap",
            params={
                "form": row.form_id,
                "cap": beat.leaf_cap,
                "spent": spent_full_page,
            },
        )
    return None


def floor_gate(row: BeatFormRow, *, story_offers: int) -> Reason | None:
    """The form's floor: fewer unplaced stills than `min_stills` and it does not offer."""
    if story_offers < row.min_stills:
        return Reason(
            kind="layout",
            code="beat.form.floor",
            params={"form": row.form_id, "min_stills": row.min_stills, "offers": story_offers},
        )
    return None


def room_gate(row: BeatFormRow, still: BeatStill, *, frame: Frame) -> Reason | None:
    """The dark room does not bid: it is the leaf's home page, and the leaf's geometry decides it.

    The owner's placement law states the room as a property of the leaf — a dedicated leaf
    whose palette votes prints on the room's ground — so the room's row answers the flow's
    question with a structured pointer, not a price. A pointer the colophon can print:
    the room is not refused by a gate, it is stated as the leaf's own decision, beside the
    leaf's reason, so the page never carries two reasons for the one ground it prints on.
    """
    if row.form_id != "dark_room":
        return None
    return Reason(
        kind="layout",
        code="beat.room.leaf_home",
        params={
            "item": still.item_id,
            "block": still.block_index,
            "decision": "leaf_room",
        },
    )


@dataclass(frozen=True)
class GateContext:
    """What the chain reads: the rendition's state, one argument, never a sprawl."""

    pool: BeatPool
    beat: BeatStyle
    ends_page: bool
    spent_full_page: int
    story_offers: int
    frame: Frame


def gates(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    """Run the chain in the law's order; the first refusal is the answer."""
    for gate in CHAIN:
        refusal = gate(row, still, context)
        if refusal is not None:
            return refusal
    return None


def _scene(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return scene_gate(still)


def _aspect(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return aspect_gate(row, still)


def _boundary(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return boundary_gate(row, ends_page=context.ends_page)


def _uniqueness(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return uniqueness_gate(still, context.pool)


def _cap(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return cap_gate(
        row,
        still,
        spent_full_page=context.spent_full_page,
        beat=context.beat,
        frame=context.frame,
    )


def _floor(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return floor_gate(row, story_offers=context.story_offers)


def _room(row: BeatFormRow, still: BeatStill, context: GateContext) -> Reason | None:
    return room_gate(row, still, frame=context.frame)


#: The chain, in the law's order. A new gate appends a row; nothing else moves.
CHAIN: tuple[Callable[[BeatFormRow, BeatStill, GateContext], Reason | None], ...] = (
    _scene,
    _aspect,
    _boundary,
    _uniqueness,
    _cap,
    _floor,
    _room,
)
