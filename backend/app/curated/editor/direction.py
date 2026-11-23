"""The edition's one art direction: four bold moves, decided once, from facts.

`build_direction(plan, facts)` is the editor's whole surface for art (ADR-0088 amendment 11
§1): it reads a finished plan and the facts, and returns one `ArtMove` per code in
`ART_ORDER`, on or off, with the numbers the decision rested on. A refusal is a decision, so
a quiet day states why it is quiet instead of hiding it.

A fifth bold move is one new `ArtMoveCode`, one row in `ART_ORDER` and one EARN function here;
flow reads the record in one place and the critic judges it in one place (§8).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise

from app.curated.contracts.common import JsonScalar, Mode, Reason
from app.curated.contracts.editorial import (
    ArtDirection,
    ArtMove,
    ArtMoveCode,
    EditorialPlan,
    Feature,
)
from app.curated.contracts.facts import ItemFacts, Picture, can_dominate
from app.curated.facts.pictures import safe_crop

#: The order the moves are stated in, so two editions' records diff line by line (§1, §6e).
ART_ORDER: tuple[ArtMoveCode, ...] = (
    "poster_cover",
    "day_accent",
    "breathing_page",
    "quote_spread",
)

#: The poster plate's own aspect: the A4 frame's 794 x 1123 px (§2a.4).
PLATE_ASPECT = 794 / 1123

#: How far the lead must out-score the second feature to earn a poster cover (§2a.1).
POSTER_MARGIN = 1.35
#: The landscape limit below which a still leaves no room for the poster headline (§2a.3).
POSTER_MIN_ASPECT = 1.2
#: The least of itself a picture may lose to a full-bleed plate before it is not the lead's
#: picture any more (§2a.4).
POSTER_MIN_CROP = 0.40
#: The items two consecutive sections must each print to be a wall of rows worth air (§2c).
DENSE_SECTION_ITEMS = 8
#: The words a pull-quote sets in three to six lines at the page's own measure (§2d).
QUOTE_MIN_WORDS = 12
QUOTE_MAX_WORDS = 36


# --- The record --------------------------------------------------------------------------


def build_direction(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], *, print_safe: bool = False
) -> ArtDirection:
    """The edition's one record: one decision per move, built once from the plan and facts.

    `print_safe` is the one print switch (§4). A printed composition states it, and then
    every move is off with its `_print` reason: one value, four moves, no per-move flag. The
    screen's record is never edited; the caller asks for the composition it wants.
    """
    moves = [
        earn_poster_cover(plan.lead, plan.features, facts),
        earn_day_accent(facts.get(plan.lead) if plan.lead is not None else None),
        earn_breathing_page(sections(plan), rundown=plan.kind == "rundown"),
        earn_quote_spread(
            plan.order,
            lead=plan.lead,
            modes={feature.item_id: feature.mode for feature in plan.features},
            facts=facts,
        ),
    ]
    if print_safe:
        moves = [_print_move(move.code) for move in moves]
    return ArtDirection(moves=moves, print_safe=print_safe)


def _move(code: ArtMoveCode, on: bool, params: dict[str, JsonScalar]) -> ArtMove:
    """One move and the reason that states its state: made, or refused with the same values."""
    suffix = "" if on else "_refused"
    return ArtMove(
        code=code,
        on=on,
        params=params,
        reason=Reason(kind="art", code=f"art.{code}{suffix}", params=params),
    )


def _print_move(code: ArtMoveCode) -> ArtMove:
    """A move as the printed composition states it: off, and why (§4, §7)."""
    params: dict[str, JsonScalar] = {"why": "print_safe"}
    return ArtMove(
        code=code,
        on=False,
        params=params,
        reason=Reason(kind="art", code=f"art.{code}_print", params=params),
    )


# --- poster_cover (§2a) --------------------------------------------------------------------


def earn_poster_cover(
    lead: str | None, features: Sequence[Feature], facts: Mapping[str, ItemFacts]
) -> ArtMove:
    """The lead's margin, its picture, its shape and its crop: four facts, then a reason."""
    chosen = next((feature for feature in features if feature.item_id == lead), None)
    item = facts.get(lead) if lead is not None else None
    if chosen is None or item is None:
        return _move("poster_cover", False, {"why": "no_lead"})
    second = max(
        (feature for feature in features if feature.item_id != lead),
        key=lambda feature: feature.weight,
        default=None,
    )
    # A lead with no second feature leads unopposed: its margin is its own weight over the
    # unit weight, because a denominator of zero states no competitor rather than infinity.
    runner_up = second.weight if second is not None and second.weight else 1
    margin = round(chosen.weight / runner_up, 2)
    params: dict[str, JsonScalar] = {
        "lead": chosen.weight,
        "second": second.weight if second is not None else 0,
        "margin": margin,
    }
    if margin < POSTER_MARGIN:
        return _move("poster_cover", False, params | {"why": "margin"})
    picture = item.picture
    params["dominate"] = picture is not None and can_dominate(picture)
    if picture is None or not params["dominate"]:
        return _move("poster_cover", False, params | {"why": "picture"})
    aspect = picture_aspect(picture)
    if aspect is None:
        return _move("poster_cover", False, params | {"why": "aspect"})
    params["aspect"] = round(aspect, 3)
    if aspect < POSTER_MIN_ASPECT:
        return _move("poster_cover", False, params | {"why": "aspect"})
    share = crop_share(picture)
    if share is None:
        return _move("poster_cover", False, params | {"why": "crop"})
    params["crop"] = round(share, 3)
    if share < POSTER_MIN_CROP:
        return _move("poster_cover", False, params | {"why": "crop"})
    return _move("poster_cover", True, params)


def picture_aspect(picture: Picture) -> float | None:
    """A picture's width-to-height ratio, from its pixels when measured, else its stated shape.

    A picture that states neither has no shape the paper may reason about, and answers None:
    the record then refuses the poster instead of inventing a proportion for it.
    """
    if picture.px_w and picture.px_h:
        return picture.px_w / picture.px_h
    if picture.aspect:
        wide, _, tall = picture.aspect.partition(":")
        if wide.isdigit() and tall.isdigit() and int(tall):
            return int(wide) / int(tall)
    return None


def crop_share(picture: Picture, plate: float = PLATE_ASPECT) -> float | None:
    """The share of a picture a full-bleed plate keeps, or None when its shape is unknown.

    The plate is the frame's own aspect, and the box `safe_crop` states keeps a share that
    depends on the picture's shape alone: the smaller side over the larger. A measured
    picture is read through `safe_crop` itself, so the record and the crop cannot disagree.
    """
    if picture.px_w and picture.px_h:
        x0, y0, x1, y1 = safe_crop(picture, plate)
        return (x1 - x0) * (y1 - y0)
    aspect = picture_aspect(picture)
    if aspect is None:
        return None
    return min(aspect, plate) / max(aspect, plate)


# --- day_accent (§2b) ----------------------------------------------------------------------


def earn_day_accent(lead: ItemFacts | None) -> ArtMove:
    """The lead's one colour, solved until it clears 4.5:1 on both of the Look's grounds.

    Nothing produces `ItemFacts.lead_colour` yet (amendment 11 Context), so every edition is
    refused with `no_colour` and the screen keeps the Look's own accent: the paper looks
    exactly as it looks now until a producer lands. When it does, the solve is `muted_ink`'s
    walk towards the Look's ink on the paper and its chalk on the stock, and both solved
    values must differ from the Look's own (`same_as_look`), or the move changes no pixel.
    That step needs the resolved `Look`, which the editor does not read (design §7.1), so
    phase 2 decides whether the solve lands here or in flow, where `palette` is.
    """
    colour = lead.lead_colour if lead is not None else None
    if colour is None:
        return _move("day_accent", False, {"why": "no_colour"})
    return _move("day_accent", False, {"why": "no_look", "colour": colour})


# --- breathing_page (§2c) ------------------------------------------------------------------


def sections(plan: EditorialPlan) -> list[tuple[str, int]]:
    """The edition's print sections in order, and how many items each of them prints.

    A desk edition's sections are its desks, in the order `editor.desk_plan` states them and
    `flow/deskflow.py` pours them; a plan without desks prints its rundown groups. An item a
    section only lists as still to come is not printed by it, so it is not counted here.
    """
    if plan.desks:
        return [
            (desk.desk_id, len(desk.features) + len(desk.briefs) + len(desk.rows))
            for desk in plan.desks
        ]
    return [(group.group_id, len(group.features) + len(group.item_ids)) for group in plan.rundown]


def earn_breathing_page(counts: Sequence[tuple[str, int]], *, rundown: bool = False) -> ArtMove:
    """Two consecutive sections that each print 8 items or more are a dense run (§2c).

    A refusal states the densest consecutive pair, so the reader can see how far the day
    was from earning the page. A rundown edition is one wall by the owner's decision of 16
    November (§8.0): it has no second section to breathe between, and it states that.
    """
    if rundown:
        return _move("breathing_page", False, {"why": "rundown"})
    densest: tuple[str, int, int] | None = None
    for (slot, count), (_next_slot, following) in pairwise(counts):
        if densest is None or min(count, following) > min(densest[1], densest[2]):
            densest = (slot, count, following)
        if count >= DENSE_SECTION_ITEMS and following >= DENSE_SECTION_ITEMS:
            return _move(
                "breathing_page", True, {"slot": slot, "before": count, "after": following}
            )
    if densest is None:
        return _move("breathing_page", False, {"why": "no_dense_run"})
    slot, count, following = densest
    return _move(
        "breathing_page",
        False,
        {"slot": slot, "before": count, "after": following, "why": "no_dense_run"},
    )


# --- quote_spread (§2d) --------------------------------------------------------------------


def earn_quote_spread(
    order: Sequence[str],
    *,
    lead: str | None,
    modes: Mapping[str, Mode],
    facts: Mapping[str, ItemFacts],
) -> ArtMove:
    """The first full article, not the lead, whose own quote sets in three to six lines.

    Reading order decides, so the record is deterministic. The lead's own quote is recorded
    with `why: "lead"`: a quote spread never takes the lead, and the refusal says so (§9).
    """
    lead_words: int | None = None
    first: tuple[str, int | None] | None = None
    for item_id in order:
        item = facts.get(item_id)
        if item is None:
            continue
        words = quote_words(item)
        why = _spread_refusal(item, modes.get(item_id), words)
        if item_id == lead:
            lead_words = words if why in (None, "words") else None
            continue
        if why is None and words is not None:
            return _move("quote_spread", True, {"item_id": item_id, "words": words})
        if why is not None and first is None:
            first = (why, words)
    if lead_words is not None:
        return _move("quote_spread", False, {"why": "lead", "words": lead_words})
    if first is None:
        return _move("quote_spread", False, {"why": "no_feature"})
    why, words = first
    params: dict[str, JsonScalar] = {"why": why}
    if words is not None:
        params["words"] = words
    return _move("quote_spread", False, params)


def _spread_refusal(item: ItemFacts, mode: Mode | None, words: int | None) -> str | None:
    """Why this article does not hold a quote spread, or None when it does (§2d)."""
    if mode != "full":
        return "mode"
    if item.text_extent != "full":
        return "extent"
    if words is None:
        return "no_quote"
    if not QUOTE_MIN_WORDS <= words <= QUOTE_MAX_WORDS:
        return "words"
    return None


def quote_words(item: ItemFacts) -> int | None:
    """The words of the article's first quote block, as facts state or count them."""
    for block in item.body:
        if block.kind != "quote":
            continue
        if block.words is not None:
            return block.words
        return len(block.text.split())
    return None
