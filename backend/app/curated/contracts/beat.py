"""The steep's negotiation parameters, as style rows: the numbers `CURATION.md` states.
The owner's laws name the checks; this module holds their numbers so the paper's art
director changes them by editing `styles/magazine/beat.json`, never by touching code:
- **the cap** — full-page pictures per edition, news maximum one
  (`leaf_cap`): a picture must not buy rank, so the one slot prices salience
  against the scene, not the other way round;
- **the preview law** — the "continues in More" affordance is legal on a story's
  end page only, so a form that may not stop the reader mid-story is refused
  there (`BeatFormRow.may_mid_story`);
- **the uniqueness law** — one source still = at most one placement per rendition;
  a spent still is removed from that edition's offer pool (`dedupe`);
- **the tint family** — the room wash dissolves the scene into the paper
  (`wash_mix`), the dark room takes the scene's own colour (`dark_room_mix`);
- **the mosaic floor** — the mosaic leaf only spends a page when the story has
  enough unplaced stills to fill it (`mosaic_min_stills`).
Every form the paper may draw states a row: the row names the form, whether it
spends a whole page, how many stills it needs, and whether it may sit mid-story.
A row for a form no geometry module draws refuses to load — the style must not
promise a form the paper cannot print.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from .common import CuratedModel

#: The forms the negotiation may price. A form absent from the registered
#: geometry (`flow/beat/forms.py`) is priced but not selectable until its row
#: states `enabled: true` and a geometry lands.
BeatFormId = Literal[
    "lead",
    "leaf_room",
    "dark_room",
    "mosaic",
    "room_wash",
    "jut",
    "step",
]


class BeatFormRow(CuratedModel):
    """One form the paper may draw, stated as data.

    The negotiation core reads only these fields; a new form adds a row here and
    one geometry module — nothing else changes. The **slot** is the question the
    form answers: the layout asks one of three — the story's head, a reserved
    room in the flow, or a spare full page — and only the forms that answer it
    price. A form and its rival never bid for the same room.
    """

    form_id: BeatFormId
    #: The question this form answers: `head` (the story's opening page),
    #: `flow` (a reserved room inside the running text) or `page` (a spare
    #: full page of its own).
    slot: Literal["head", "flow", "page"] = "flow"
    #: Whether the form spends a whole page. A full-page form counts against
    #: `BeatStyle.leaf_cap`; an in-flow form (lead, leaf_room) does not.
    full_page: bool = False
    #: The smallest pool of unplaced stills the form needs before it offers.
    min_stills: int = Field(default=1, ge=1)
    #: The seam law: may this form sit where the story visibly continues?
    #: A form that may not stop the reader is refused mid-story (preview law).
    may_mid_story: bool = True
    #: The scene's weight in the price, in [0, 1]. The scene can only hold a
    #: still back, never lift one: `price <= salience` holds by construction.
    w_scene: float = Field(default=1.0, ge=0.0, le=1.0)
    #: The form's room cost in [0, 1], priced against the frame's remaining room. `None` states
    #: none and the form takes the price the core knows for its id (the lead's share, the
    #: leaf's reserved room): a new form states its own cost here, in data.
    ink: float | None = Field(default=None, ge=0.0, le=1.0)
    #: The picture proportions (width over height) the form suits. A still outside them is
    #: refused by the `aspect` gate, so a wide scene and a tall one each find their own form.
    min_aspect: float | None = Field(default=None, gt=0.0)
    max_aspect: float | None = Field(default=None, gt=0.0)
    #: The geometry has landed and the form may be selected. A row that states
    #: `enabled: true` for a form no geometry draws refuses to load.
    enabled: bool = False


class BeatStyle(CuratedModel):
    """The steep's parameters. Every number here is one a designer would tune."""

    #: The cap: full-page pictures per edition, news maximum one. The one slot
    #: prices salience x scene; a picture alone never buys rank.
    leaf_cap: int = Field(default=1, ge=0)
    #: The room wash: the scene dissolves into the paper as a tint — the share
    #: of the scene's own colour mixed into the stock. 0.08 reads as a page
    #: that was somewhere; 0.0 flips the wash off.
    wash_mix: float = Field(default=0.08, ge=0.0, le=1.0)
    #: The dark room: the inverse of the wash — the share of the scene's own
    #: colour the page ground takes, so the leaf lands on its home ground.
    dark_room_mix: float = Field(default=0.92, ge=0.0, le=1.0)
    #: The mosaic leaf's floor: the smallest number of unplaced stills a story
    #: must hold before the mosaic offers. Below it, the grid would be a
    #: scrapbook, not a page.
    mosaic_min_stills: int = Field(default=3, ge=2)
    #: The lead's picture takes this share of the page's height, over the head,
    #: text to the foot. 0.5 is the top-half picture the mock settled on.
    lead_picture_share: float = Field(default=0.5, gt=0.0, le=1.0)
    #: The rest page's plate: the share of the page's content height a breathing page's
    #: picture may take at the full measure. The plate runs the measure and stops here, so a
    #: portrait still narrows to its height and a wide one spans the page, each with air.
    rest_plate_share: float = Field(default=0.75, gt=0.0, le=1.0)
    #: The share of the page's content height a rest page's plate may take when it runs to
    #: the trim (the picture alone breaks the margin; the words keep the measure). A still
    #: that would pass it at the trim's width keeps its measure and its air; 0 turns the bleed off.
    #: The sections whose pages are whole sheets: no running head prints, and a picture that
    #: bleeds runs off the head edge too. A style names them; no module learns a section's name.
    sheet_sections: tuple[str, ...] = ()
    rest_plate_bleed_share: float = Field(default=0.0, ge=0.0, le=1.0)
    #: The colophon's closing plate (the paper laid out as a press sheet) prints only when the
    #: record's last page keeps at least this share of its content height free; 0 prints it
    #: whenever any room is left, 1 turns it off.
    closing_plate_min_share: float = Field(default=1.0, ge=0.0, le=1.0)
    #: The share of that free room the plate may take: the page keeps the rest as air.
    closing_plate_share: float = Field(default=0.7, gt=0.0, le=1.0)
    #: The leaf's fit: a still whose measured height at the content width reaches this
    #: share of the content height takes a page of its own (the dedicated leaf); below it,
    #: the leaf shares the page in the room the text leaves (the inline leaf). 0.85 is the
    #: page the mock's door leaf fills without a crop.
    page_fill_min: float = Field(default=0.85, gt=0.0, le=1.0)
    #: The inline leaf's reserved room: the share of the content height the picture takes
    #: in the flow, edge to edge. The pour places it in the room the text run leaves.
    reserved_room_share: float = Field(default=0.4, gt=0.0, le=1.0)
    #: The uniqueness law: dedupe the pool by content identity, so one source
    #: still is at most one placement per rendition. Off only for a study.
    dedupe: bool = True
    #: The forms the paper may draw, as rows. Order is the negotiation's
    #: tie-break preference: earlier rows price first on equal price.
    forms: tuple[BeatFormRow, ...] = Field(default_factory=tuple)
