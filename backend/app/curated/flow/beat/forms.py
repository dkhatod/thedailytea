"""The beat's forms: a row states a form, a module draws it, the registry binds them.
The extensibility law this module exists for: **a new beat form is one style row in
`styles/magazine/beat.json` and one geometry function registered here; the
negotiation core does not change.** The row says what the form is (full-page or
in-flow, its floor of stills, whether it may sit mid-story, its scene weight);
the geometry says what the page does with it (the parameters the renderer
interprets). A row that states `enabled: true` for a form with no registered
geometry is a style the paper cannot honour: `negotiate` refuses it loudly,
naming the row, because a silent no-op would print a form the colophon promised.
Lane 1 registers the two forms the mock settled: `lead` (the story's head, its
picture over the top share of the page, text to the foot — the workhorse) and
`leaf_room` (the picture in the room the text reserves, full width, edge to
edge, in the flow — the reader places the picture where the story wants it).
The other five rows price but do not select until their geometry lands: dark
room and room wash (the tint family), the mosaic leaf, the jut and the step
(the seam-touching pair).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypedDict

from app.curated.contracts.beat import BeatFormRow
from app.curated.contracts.common import contrast_ratio, mix

from .pool import BeatStill


#: A frame the geometry measures against: the content box, its room and the
#: style's parameters, stated by the caller as plain numbers (and the paper colour).
class Frame(TypedDict, total=False):
    content_px: float
    content_height_px: float
    lead_picture_share: float
    page_fill_min: float
    reserved_room_share: float
    dark_room_mix: float
    contrast_floor: float
    margin_px: float
    paper: str


@dataclass(frozen=True)
class BeatGeometry:
    """What the page does with the chosen still: parameters the renderer reads.

    The geometry is data, not a drawing: the renderer interprets `params`, so
    a form's shape changes with a renderer, never with the negotiation.
    """

    form_id: str
    params: dict[str, Any]


GeometryFn = Callable[[BeatStill, BeatFormRow, Frame], BeatGeometry]


@dataclass(frozen=True)
class BeatForm:
    """One form as the negotiation runs it: the style's row bound to its geometry.

    The row comes from `styles/magazine/beat.json` (the one authority for what
    the form is); the geometry comes from the registry below (the one authority
    for what the page does). The binding is assembled at negotiation time, so
    neither side restates the other.
    """

    row: BeatFormRow
    geometry: GeometryFn


def _lead_geometry(still: BeatStill, row: BeatFormRow, frame: Frame) -> BeatGeometry:
    """The workhorse: head, picture over the top share of the page, text to the foot.

    `lead_picture_share` is the parameter the owner tunes in `beat.json`; the picture
    takes that share of the content height over the story's head, and the text
    runs below it to the foot. The page fills by construction, so no half page.
    """
    share = frame["lead_picture_share"]
    return BeatGeometry(
        form_id="lead",
        params={
            "picture_share": share,
            "width_px": frame["content_px"],
            "picture_height_px": round(frame["content_height_px"] * share),
        },
    )


def room_color_of(still: BeatStill, frame: Frame) -> str | None:
    """The room's ground: the still's own night tone over the paper, one measured mix.

    The share is the style's `dark_room_mix` parameter: 0.92 takes the scene's colour and the
    leaf lands on its home ground; 0.0 is the paper. A still whose palette the engine
    cannot measure has no night tone to take, and the room it would print is a guess —
    `None`, and the gate refuses on the honest reason. The wash re-uses this colour at
    its own share, so the room and its lingering are one measurement, not two tastes.
    """
    palette = still.facts.palette
    if palette is None or not palette.night:
        return None
    return mix(str(frame["paper"]), palette.night, frame.get("dark_room_mix", 0.92))


def room_earned(still: BeatStill, frame: Frame) -> bool:
    """Whether the still's palette votes the room and the measured mix reads.

    The room takes the still's night tone at the style's `dark_room_mix` share, and the
    reader prints the page's paper as its ink on the room — so the mix must clear the
    reader's own contrast floor. A still whose palette the engine cannot measure has no
    night tone to vote, and the room it would print is a guess. One function, the one
    question the leaf's geometry asks: does this picture carry its own home ground?
    """
    colour = room_color_of(still, frame)
    if colour is None:
        return False
    return contrast_ratio(colour, str(frame["paper"])) >= frame.get("contrast_floor", 4.5)


def _dark_room_geometry(still: BeatStill, row: BeatFormRow, frame: Frame) -> BeatGeometry:
    """The dark room's geometry: stated for the colophon, not bid for — it rides the leaf.

    The owner's placement law: the room is the leaf's home page, so the leaf's own
    geometry decides it (a dedicated leaf whose palette votes prints on the room's
    ground). This geometry exists so the row's parameters — its mix, its contrast — state the
    one measurement either way, and the colophon can print the room's ground beside the
    leaf's reason. It is not a rival bid: a room the leaf did not earn does not print.
    """
    colour = room_color_of(still, frame)
    paper = str(frame["paper"])
    contrast = contrast_ratio(colour, paper) if colour else 0.0
    return BeatGeometry(
        form_id="dark_room",
        params={
            "slot_kind": "dedicated",
            "room": colour,
            "contrast": round(contrast, 3),
            "earned": room_earned(still, frame),
            "width_px": frame["content_px"],
            "edge_to_edge": True,
        },
    )


def _leaf_room_geometry(still: BeatStill, row: BeatFormRow, frame: Frame) -> BeatGeometry:
    """The leaf lands in the room its fit decides: the page answers by measured fit.

    The material offers its measured size; the layout asks one question (a leaf slot in
    the flow); one measurement answers it. A still whose height at the content width
    reaches `page_fill_min` of the content height takes a page of its own (the
    dedicated leaf — v11 F's door leaf: text before, a page of image, text after);
    below it, the leaf shares the page, edge to edge, in the room the text run leaves
    (the inline leaf — v11 D: the picture in the reserved room of the flow). Both are
    full width, edge to edge; the geometry is data the renderer and the stream
    operation read (`flow/beat/stream.py`), so the slot's shape changes with a
    renderer, never with the negotiation. The dedicated leaf asks one more question
    of its own material: does the picture carry its own home ground? When the still's
    palette votes and the measured mix reads the reader's ink, the leaf's page prints
    on the room's ground — the dark room (v11 F) is the leaf's home page, not a
    rival of the leaf.
    """
    takes_page = leaf_takes_page(still, frame)
    room = frame.get("reserved_room_share", 0.4)
    params: dict[str, Any] = {
        "slot_kind": "dedicated" if takes_page else "inline",
        "width_px": frame["content_px"],
        "edge_to_edge": True,
    }
    if takes_page:
        params["picture_share"] = round(page_fill_of(still, frame), 3)
        ground = room_color_of(still, frame)
        if room_earned(still, frame) and ground is not None:
            params["room"] = ground
            params["contrast"] = round(contrast_ratio(ground, str(frame["paper"])), 3)
    else:
        params["room_share"] = room
        params["picture_height_px"] = round(frame["content_height_px"] * room)
    return BeatGeometry(form_id="leaf_room", params=params)


def _jut_geometry(still: BeatStill, row: BeatFormRow, frame: Frame) -> BeatGeometry:
    """The jut: the picture keeps its column and leaves it by the margin beside it.

    It adds no room to the story (the picture is the one the author placed, at its own
    height); it only claims the page edge its column stands against (`Part.bleed = outer`,
    resolved per column by the writer). The geometry states the margin it takes so the
    colophon can print the measurement beside the decision.
    """
    return BeatGeometry(
        form_id="jut",
        params={"slot_kind": "jut", "bleed": "outer", "margin_px": frame.get("margin_px", 0)},
    )


def page_fill_of(still: BeatStill, frame: Frame) -> float:
    """The still's measured fill of the page it would take, in [0, ~]: its height at
    the content width, over the content height. The one number the fit compares
    against the style's `page_fill_min` parameter; the geometry states it in the
    decision's reason, so the colophon can print the measurement."""
    capacity = still.facts.capacity
    if not capacity.px_w or not capacity.px_h:
        return 0.0
    content_px = frame["content_px"]
    content_height = frame["content_height_px"]
    if not content_px or not content_height:
        return 0.0
    return (content_px * capacity.px_h / capacity.px_w) / content_height


def leaf_takes_page(still: BeatStill, frame: Frame) -> bool:
    """The leaf's fit, in one measurement: does the still fill the page it would take?

    The still's measured pixels answer: its height at the content width, over the
    content height, against the style's `page_fill_min` parameter. One function, two
    consumers: the geometry asks it for the slot's kind, the cap gate asks it whether
    the edition's one full-page slot is spent. A still the engine cannot measure
    cannot fill: the scene gate refuses it before this runs, so `False` here is the
    honest answer for the unseen, never a guess.
    """
    return page_fill_of(still, frame) >= frame.get("page_fill_min", 0.85)


#: Which form consumes a full page for one still: the cap gate asks, per (form, still),
#: whether the edition's `leaf_cap` slot is spent. A form outside this map never
#: consumes the slot; a row's `full_page` states it unconditionally, the map refines
#: it by fit (the leaf's dedicated answer) — the registry is where a new form
#: declares its page cost, beside its geometry.
TAKES_PAGE: dict[str, Callable[[BeatStill, Frame], bool]] = {
    "leaf_room": leaf_takes_page,
}


def consumes_page(form_id: str, row: BeatFormRow, still: BeatStill, frame: Frame) -> bool:
    """Whether this (form, still) spends the edition's full-page slot: the row's
    `full_page` unconditionally, else the form's fit, when it states one."""
    if row.full_page:
        return True
    fit = TAKES_PAGE.get(form_id)
    return fit is not None and fit(still, frame)


#: The registry: form id to its geometry function. A new form adds one entry
#: here and one row in `beat.json`; the negotiation core reads only this
#: mapping, so it never changes for a new form.
GEOMETRY: dict[str, GeometryFn] = {
    "lead": _lead_geometry,
    "leaf_room": _leaf_room_geometry,
    "dark_room": _dark_room_geometry,
    "jut": _jut_geometry,
}


def geometry_for(form_id: str) -> GeometryFn | None:
    """The geometry a form id draws with, or `None` when no geometry has landed."""
    return GEOMETRY.get(form_id)
