"""The page templates: a department page drawn as bands, the way a make-up editor draws it.

A template is the shape of one page, in the vocabulary §15 gives the spread grammar: a page
is a stack of **bands**. A band spans the whole content width (so it raises both columns, and
a page whose bands reach the foot is full in both) and holds one zone or two zones of one
column each. The zones name the style's own blocks, so a template draws nothing: it says what
stands where and what the item in it must state.

Each template is `opening` (the bands of the department's first page, which carry the
dominant) and `stride` (the bands that repeat until the page is full). The table is data, and
`flow/compose_page.py` is the only reader. It lives here rather than in a style fragment
because the loader's part list is another lane's file; moving it to
`styles/magazine/pages.json` is one line there and a `TEMPLATES` read.

The pick rules are the material, not the mood: `picture` takes an item with a still the page
can draw, `text` takes any item, and `brief` takes an item whose standfirst may be copyfitted
to close the foot in whole sentences.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

#: What a zone accepts from the day's material.
Needs = Literal["picture", "text"]

#: What the compositor is allowed to do to the item to make it fit the room it has left.
Fit = Literal["", "brief"]


@dataclass(frozen=True)
class Zone:
    """One zone of a band: the block that prints it, its span, and what it needs.

    `span` is 1 (one column) or 2 (the content width). `fit` names what may be copyfitted:
    `brief` shortens the standfirst to whole sentences until the band fits the room left.
    """

    block: str
    span: int = 1
    needs: Needs = "text"
    fit: Fit = ""
    aspect: float = 0.0
    """The least width-over-height a still needs for this zone, where the zone draws the
    still at the content width: a portrait still would take the whole page (rule 6)."""
    min_px: int = 0
    """The least content width this zone's block can draw in: a page narrower than this is
    not offered the band. `second-module` states a 300 px picture and a 24 px gap; with the
    frame's 306 px column beside it that is 630 px, and a one-column page (the phone) is not
    a page that can hold it."""
    sentences: int = 0
    """The least whole sentences the item's own deck must state for this zone's block to print
    a piece. `display-piece` prints the deck as a display statement, so a one-clause summary is
    a brief, not a piece: the band never pads a standfirst it was not given (§15 rule 10)."""
    tracks: bool = False
    """Whether the item must state its own track list: `display-tracklist` sets the album's
    tracks large as the band's art, so an item with no tracks fills nothing."""


@dataclass(frozen=True)
class Band:
    """The zones that stand side by side across one band of the page."""

    zones: tuple[Zone, ...]

    def __post_init__(self) -> None:
        if sum(zone.span for zone in self.zones) > 2:
            raise ValueError("a band spans at most the content width")


@dataclass(frozen=True)
class Template:
    """One page's shape: the bands that open it, and the bands that fill it."""

    name: str
    opening: tuple[Band, ...]
    stride: tuple[Band, ...]


#: The one dominant band a page opens on: a still across the page. It is 646 px wide, so its
#: picture is five times a cell's area and the spread has a dominant (§15 rule 3).
HERO = Band((Zone("watch-hero", span=2, needs="picture", aspect=1.3),))

#: A second piece at the page measure: a picture beside its headline and deck. Medium weight,
#: which is what gives the cast its second size (§15 rule 4).
SECOND = Band((Zone("second-module", span=2, needs="picture", min_px=630),))

#: A picture cell; a still at one column's width (a tile to the judge, never a stretched one).
TILE = Zone("watch-thumb", span=1, needs="picture")

#: A still that carries a series label and a band title: taller than a thumb, so the cast has
#: two sizes even when a page holds no text row.
CELL = Zone("watch-grid-cell", span=1, needs="picture")

#: The compact text rows: a title, its brief or its length, a rule.
BRIEF = Zone("brief-row", span=1, needs="text", fit="brief")
DIGEST = Zone("digest-row", span=1, needs="text")
RUNDOWN = Zone("rundown-row", span=1, needs="text")

#: The page-closing bands: one text row at the page measure whose brief is copyfitted to the
#: room left, so a page closes on the foot in whole sentences (§15 rule 13).
CLOSE = Band((Zone("brief-row", span=2, needs="text", fit="brief"),))
CLOSE_TIGHT = Band((Zone("digest-row", span=2, needs="text"),))

#: The DISPLAY bands: one piece of text at the page measure, tall enough to be the spread's
#: dominant (§15 rule 3). A department whose material has no still opens on two brief rows
#: beside each other, which are two masses of one weight, and the spread has no dominant at all
#: (`rhythm.dominance` measured it on days-heavy p3). The widths are stated here because the
#: style's `Block` states none: `display-piece` sets a lead title and a display statement, so
#: it needs 560 px; `display-tracklist` sets an album's tracks as the band's art and needs 520.
DISPLAY = Band((Zone("display-piece", span=2, needs="text", min_px=560, sentences=2),))
TRACKLIST = Band((Zone("display-tracklist", span=2, needs="text", min_px=520, tracks=True),))

#: The templates. A department tries the ones its material can fill and keeps the page the
#: rhythm judge scores best; the name and the score are the reason it leaves on the plan.
TEMPLATES: tuple[Template, ...] = (
    Template(
        name="still_hero",
        # The hero wants a still across the measure; a day of square stills gives the page
        # the medium band instead, which is 646 px wide and still twice a cell's area.
        # The opening is the hero and **a cast**, never a second still at the page measure:
        # a full-width `second-module` under a hero titled 24 px sets a 30 px headline and a
        # 300 px still on the same page, which is a second claim on the reader's eye (the
        # owner, 18 November: "my eyes are darting everywhere"). One mass and its cast give
        # the page one place to start, and the page keeps its two sizes (§15 rules 3-4).
        opening=(HERO, Band((TILE, BRIEF))),
        # The stride alternates which column carries the still: a page of the same cell in the
        # same order reads as a grid, and a band whose brief ran out prints three tiles in a row
        # (`rhythm.run` measured it on the live day).
        stride=(Band((TILE, BRIEF)), Band((BRIEF, TILE))),
    ),
    Template(
        name="second_still",
        opening=(SECOND,),
        stride=(Band((CELL, BRIEF)),),
    ),
    Template(
        name="grid_of_stills",
        # Two cells of one size at the top of the page are two masses at one scale: the eye
        # enters nowhere. A grid day opens on one cell and its brief, and the stride repeats
        # the pair (`evidence/dk0416/handoff.md`).
        opening=(Band((CELL, BRIEF)),),
        stride=(Band((CELL, BRIEF)),),
    ),
    Template(
        name="briefing_lead",
        opening=(Band((BRIEF, BRIEF)),),
        stride=(Band((BRIEF, DIGEST)),),
    ),
    Template(
        name="display_page",
        # A day of text opens on one display piece across the measure, which is a mass the
        # rows under it cannot match, and fills on the same alternating rows a briefing does.
        opening=(DISPLAY,),
        stride=(Band((BRIEF, DIGEST)), Band((DIGEST, BRIEF))),
    ),
    Template(
        name="tracklist_page",
        # An album's own tracks, set large, are the page's art: the band is a picture in the
        # reader's eye without a file, and the walk under it keeps the page's cast.
        opening=(TRACKLIST,),
        stride=(Band((CELL, BRIEF)), Band((BRIEF, CELL))),
    ),
)


def by_name(name: str) -> Template | None:
    """The template the plan names, or None when the style has no template by that name."""
    return next((template for template in TEMPLATES if template.name == name), None)
