"""The beat negotiation: the steep's five steps, one call, a structured reason out.
The material offers; the layout asks; one negotiation chooses by measured fit
(ADR-0121). For one story and one frame:

1. **Gather** — the story's unspent stills, from the rendition's pool;
2. **Gate** — each (form row, still) pair through the chain in the law's order;
3. **Cap and floor** — inside the chain: the edition's slot, the form's minimum;
4. **Price** — `salience x scene x novelty - room - ink`. A picture never buys
   rank by itself: the scene is a multiplier in [0, 1] (held back by the row's
   `w_scene`), so `price <= salience` holds by construction — the story's rank
   is the ceiling, and the scene can only take it down, never lift it past;
5. **Select** — the highest price; on a tie, the quieter scene, then the row's
   order in `beat.json` (the style states its own preference, so the core has
   no taste of its own). The choice is a `BeatDecision` carrying the geometry
   and the `Reason` that names its parameter, so the colophon can explain the page.

The caller owns two numbers the core must not invent: **salience** (GAP-12 —
the ranker has no per-story salience yet, so the signature takes it and says so)
and **the room** (the frame's remaining budget share, measured by the pour once
it states one).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from app.curated.contracts.beat import BeatFormRow, BeatStyle
from app.curated.contracts.common import Reason

from .forms import BeatForm, BeatGeometry, Frame, consumes_page, geometry_for
from .gates import GateContext, gates, scene_quality
from .pool import BeatPool, BeatStill


@dataclass(frozen=True)
class BeatDecision:
    """The negotiation's answer: the form, the still, the geometry, the reason."""

    item_id: str
    form_id: str
    still: BeatStill
    price: float
    geometry: BeatGeometry
    reason: Reason
    #: The refusals the negotiation ran into, in order, so the colophon can
    #: print what was refused and which row did it.
    refusals: tuple[Reason, ...] = field(default_factory=tuple)


def negotiate_beat(
    *,
    item_id: str,
    pool: BeatPool,
    beat: BeatStyle,
    frame: Frame,
    salience: float,
    ends_page: bool,
    slot: str = "head",
    spent_full_page: int = 0,
    room_share: float = 1.0,
    landable: frozenset[tuple[str, int]] | None = None,
) -> BeatDecision | None:
    """Run the five steps for one story; `None` when nothing fits.

    `slot` is the question the layout asks — `head`, `flow` or `page` — and
    only the forms whose row states that slot price (the layout asks; the
    material offers; the rival never bids for another's room). `salience` is
    the story's rank in [0, 1] — the caller's number (GAP-12). `room_share` is
    the frame's remaining budget share in [0, 1]; a form that cannot fit the
    remaining room is refused, never the material by force. `landable` is the `(story, block)`
    pairs the stream holds, when the caller states them: a still outside it cannot land, so it
    is not offered.
    """
    story_stills = [
        offer
        for offer in pool.offers
        if offer.item_id == item_id
        and (landable is None or (offer.item_id, offer.block_index) in landable)
    ]
    if not story_stills:
        return None

    refusals: list[Reason] = []
    best: BeatDecision | None = None
    context = GateContext(
        pool=pool,
        beat=beat,
        ends_page=ends_page,
        spent_full_page=spent_full_page,
        story_offers=len(story_stills),
        frame=frame,
    )

    for row in beat.forms:
        if row.slot != slot or not row.enabled:
            continue  # a row that states `enabled: false` does not bid, whatever geometry exists
        for still in story_stills:
            refusal = gates(row, still, context)
            if refusal is not None:
                refusals.append(refusal)
                continue
            geometry = geometry_for(row.form_id)
            if geometry is None:
                if row.enabled:
                    raise ValueError(
                        f"styles/magazine/beat.json: forms[{row.form_id}].enabled is true "
                        f"but no geometry is registered for {row.form_id!r}; "
                        "Fix: register the geometry in flow/beat/forms.py or state enabled: false."
                    )
                continue
            form = BeatForm(row=row, geometry=geometry)
            price = _price(
                row, still, pool=pool, salience=salience, room_share=room_share, frame=frame
            )
            chosen = form.geometry(still, row, frame)
            candidate = BeatDecision(
                item_id=item_id,
                form_id=row.form_id,
                still=still,
                price=price,
                geometry=chosen,
                reason=Reason(
                    kind="layout",
                    code=f"beat.{row.form_id}",
                    params={
                        "item": still.item_id,
                        "block": still.block_index,
                        "cap": beat.leaf_cap,
                        "price": round(price, 4),
                        **{
                            key: value
                            for key, value in chosen.params.items()
                            if key in ("slot_kind", "room_share", "room", "contrast")
                        },
                    },
                ),
            )
            if best is None or _preferred(candidate, best, still):
                best = candidate
    if best is None:
        return None
    pool.take(best.still)
    # The refusals are stamped once, at the end: a decision chosen on the way must
    # state every refusal the negotiation ran into, including the ones that came
    # after it was chosen (a rival row refusing the very still it priced).
    return replace(best, refusals=tuple(refusals))


def _price(
    row: BeatFormRow,
    still: BeatStill,
    *,
    pool: BeatPool,
    salience: float,
    room_share: float,
    frame: Frame,
) -> float:
    """`salience x scene x novelty - room - ink`; the picture never buys rank.

    The scene is held back by the row's `w_scene` as a mix toward 1, so
    `w_scene: 0` ignores taste and `w_scene: 1` prices it fully; either way the
    multiplier stays in [0, 1] and the price cannot exceed `salience x novelty`.
    Novelty is the pool's unspent share: a pool the edition has spent through
    offers less. Ink is the form's room: full-page forms spend a page, in-flow
    forms spend their own share (the lead's picture, the leaf's reserved room).
    """
    scene = scene_quality(still.facts)
    scene_mix = 1.0 - row.w_scene * (1.0 - scene)
    novelty = 1.0 - (pool.spent / pool.total) if pool.total else 0.0
    ink = _ink(row, still, frame)
    room_cost = 1.0 - room_share
    if ink > room_share:
        return -1.0  # does not fit the remaining room; the layout changes, not the material
    return salience * scene_mix * novelty - room_cost - ink


def _ink(row: BeatFormRow, still: BeatStill, frame: Frame) -> float:
    """The form's room cost: a full-page form spends a page; an in-flow form its share.

    The leaf's cost follows its fit: a dedicated leaf spends the page it takes
    (the same measurement the cap gate reads), an inline leaf the room it reserves.
    """
    if consumes_page(row.form_id, row, still, frame):
        return 1.0
    if row.ink is not None:
        return row.ink
    if row.form_id == "lead":
        return frame.get("lead_picture_share", 0.5)
    if row.form_id == "leaf_room":
        return frame.get("reserved_room_share", 0.4)
    return 0.5


def _preferred(
    candidate: BeatDecision, incumbent: BeatDecision, candidate_still: BeatStill
) -> bool:
    """Higher price wins; on a tie the quieter scene, then the earlier offer."""
    if candidate.price != incumbent.price:
        return candidate.price > incumbent.price
    candidate_scene = scene_quality(candidate_still.facts)
    incumbent_scene = scene_quality(incumbent.still.facts)
    if candidate_scene != incumbent_scene:
        return candidate_scene < incumbent_scene  # the quieter scene
    return False  # a full tie keeps the incumbent: the author's earlier offer stands
