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

#: The templates. A department tries the ones its material can fill and keeps the page the
#: rhythm judge scores best; the name and the score are the reason it leaves on the plan.
TEMPLATES: tuple[Template, ...] = (
    Template(
        name="still_hero",
        # The hero wants a still across the measure; a day of square stills gives the page
        # the medium band instead, which is 646 px wide and still twice a cell's area.
        opening=(HERO, SECOND),
        # The stride alternates which column carries the still: a page of the same cell in the
        # same order reads as a grid, and a band whose brief ran out prints three tiles in a row
        # (`rhythm.run` measured it on the live day).
        stride=(Band((TILE, BRIEF)), Band((BRIEF, TILE))),
    ),
    Template(
        name="still_hero_rows",
        opening=(HERO, SECOND, Band((TILE, RUNDOWN))),
        stride=(Band((RUNDOWN, RUNDOWN)),),
    ),
    Template(
        name="second_still",
        opening=(SECOND,),
        stride=(Band((CELL, BRIEF)),),
    ),
    Template(
        name="grid_of_stills",
        opening=(Band((CELL, CELL)),),
        stride=(Band((CELL, BRIEF)),),
    ),
    Template(
        name="briefing_lead",
        opening=(Band((BRIEF, BRIEF)),),
        stride=(Band((BRIEF, DIGEST)),),
    ),
)


def by_name(name: str) -> Template | None:
    """The template the plan names, or None when the style has no template by that name."""
    return next((template for template in TEMPLATES if template.name == name), None)
