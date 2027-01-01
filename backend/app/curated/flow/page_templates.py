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

FormatSlot = Literal["row", "module", "module_narrow"]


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
    min_block_px: bool = False
    """Whether the least width is the style's one block-width token (`tokens.block_px`)."""
    sentences: int = 0
    """The least whole sentences the item's own deck must state for this zone's block to print
    a piece. `display-piece` prints the deck as a display statement, so a one-clause summary is
    a brief, not a piece: the band never pads a standfirst it was not given (§15 rule 10)."""
    tracks: bool = False
    """Whether the item must state its own track list: `display-tracklist` sets the album's
    tracks large as the band's art, so an item with no tracks fills nothing."""
    quote: bool = False
    """Whether the item must print a quote from its own body: the poster anchor sets a source
    pull-quote at display scale, so an item with no quote fills nothing (100% source words)."""
    slot: FormatSlot | None = None
    """The desk format field this zone resolves its block from when the desk is composed."""


@dataclass(frozen=True)
class Band:
    """The zones that stand side by side across one band of the page."""

    zones: tuple[Zone, ...]

    def __post_init__(self) -> None:
        if sum(zone.span for zone in self.zones) > 2:
            raise ValueError("a band spans at most the content width")


@dataclass(frozen=True)
class Spine:
    """Two columns filled independently to one bottom datum.

    A horizontal band pairs one cell left with one cell right, and when the cells measure
    differently it pads the short one with dead air: a 260 px thumb beside a 124 px brief is
    a band with a 136 px hole under the brief. A spine fills each column on its own instead:
    the tall column sets the datum (this band's shared bottom) and the short column takes
    further whole rows, copyfitted, until it reaches it. One tile in the left column faces two
    or three briefs in the right, not one brief and a hole.

    `left` and `right` are each a stack of zones: the column's opening cells, in reading
    order. `compose_page` fills the shorter column with its own last zone's kind, so a column
    stays homogeneous: block kinds mix between regions across the horizon datum, never inside
    one region by zig-zagging. On the one-column frame (the phone) a spine linearizes: the
    left stack prints, then the right stack, each at the page measure.
    """

    left: tuple[Zone, ...]
    right: tuple[Zone, ...]

    @property
    def zones(self) -> tuple[Zone, ...]:
        """Every zone of the spine, left column first: the shape the pick rules walk."""
        return (*self.left, *self.right)


#: One page frame: a horizontal band, or a spine of two independent columns.
Frame = Band | Spine


@dataclass(frozen=True)
class Template:
    """One page's shape: the bands that open it, and the bands that fill it."""

    name: str
    opening: tuple[Frame, ...]
    stride: tuple[Frame, ...]
    keeps_stills: bool = False
    """Whether a still this template still holds opens the next page as a card rather than
    closing this page as a text row: a card grid is a row of pictures, not a standfirst."""


#: The one dominant band a page opens on: a still across the page. It is 646 px wide, so its
#: picture is five times a cell's area and the spread has a dominant (§15 rule 3).
HERO = Band((Zone("watch-hero", span=2, needs="picture", aspect=1.3),))

#: A second piece at the page measure: a picture beside its headline and deck. Medium weight,
#: which is what gives the cast its second size (§15 rule 4).
SECOND = Band((Zone("second-module", span=2, needs="picture", min_px=630, slot="module"),))

#: A picture cell; a still at one column's width (a tile to the judge, never a stretched one).
TILE = Zone("watch-thumb", span=1, needs="picture")

#: A still that carries a series label and a band title: taller than a thumb, so the cast has
#: two sizes even when a page holds no text row.
CELL = Zone("watch-grid-cell", span=1, needs="picture")

#: The crown a judged cast of equals opens on: the desk's lead as an asymmetric module at one
#: column's measure, with its display headline, deck and byline, beside a column of briefs
#: (`CrownedFiller`). It is a spine, not the old `crown-cell` band: that block drew the still
#: 646 px wide with half its depth cropped away, which is a horizontal slit through a portrait
#: (the r9 p9 decapitation). This module draws the still at its native aspect (306 px wide, no
#: crop), and the brief column fills to the module's own foot, so the crowned page keeps the
#: equal form's item count and its cells stand on one datum.
CROWN_MODULE = Zone(
    "second-module-narrow", span=1, needs="picture", min_px=250, slot="module_narrow"
)
CROWN_BRIEF = Zone("crown-brief", span=1, needs="text", fit="brief")
CROWN = Spine(left=(CROWN_MODULE,), right=(CROWN_BRIEF,))

#: The sentinel template the crowned pass asks a department to print: `deskflow._composer`
#: reads it as "crown the first-fit page's lead", so it never stands in `TEMPLATE_ORDER`.
CROWNED_CAST = "crowned_cast"

#: What a zone that needs a still prints on a day with none left: the same item as a row, so
#: the band keeps its columns and the page keeps its grid (§15 rule 14b).
BRIEF_BLOCK = "brief-row"

# why: the style's watch-grid-cell draws a 260-306 px cover on a two-card band · ADR-0121
CARD_BAND = Band((CELL, CELL))

#: The compact text rows: a title, its brief or its length, a rule.
BRIEF = Zone(BRIEF_BLOCK, span=1, needs="text", fit="brief", slot="row")
DIGEST = Zone("digest-row", span=1, needs="text", slot="row")
RUNDOWN = Zone("rundown-row", span=1, needs="text", slot="row")

#: The spines the strides and the casts stand on. Each column is one kind: a still in the left
#: column, whole brief rows in the right, filled to the still's foot (`compose_page`), so a
#: band never pads a short column with dead air and never zig-zags its kinds.
TILE_SPINE = Spine(left=(TILE,), right=(BRIEF,))
CELL_SPINE = Spine(left=(CELL,), right=(BRIEF,))
BRIEF_SPINE = Spine(left=(BRIEF,), right=(BRIEF,))

#: The page-closing bands: one text row at the page measure whose brief is copyfitted to the
#: room left, so a page closes on the foot in whole sentences (§15 rule 13).
CLOSE = Band((Zone("brief-row", span=2, needs="text", fit="brief", slot="row"),))
CLOSE_TIGHT = Band((Zone("digest-row", span=2, needs="text", slot="row"),))

#: The DISPLAY bands: one piece of text at the page measure, tall enough to be the spread's
#: dominant (§15 rule 3). A department whose material has no still opens on two brief rows
#: beside each other, which are two masses of one weight, and the spread has no dominant at all
#: (`rhythm.dominance` measured it on days-heavy p3). The widths are stated here because the
#: style's `Block` states none: `display-piece` sets a lead title and a display statement, so
#: it needs 560 px; `display-tracklist` sets an album's tracks as the band's art and needs 520.
DISPLAY = Band((Zone("display-piece", span=2, needs="text", min_px=560, sentences=2),))
#: The poster anchor: a pictureless page opens on the source's own words at display scale. A
#: pull-quote is the strongest poster a day of type owns - 100% source words, framed by rules -
#: and the display statement is the fallback when the lead states no quote.
QUOTE = Band((Zone("quote-block", span=2, needs="text", min_px=560, quote=True),))
TRACKLIST = Band((Zone("display-tracklist", span=2, needs="text", min_block_px=True, tracks=True),))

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
        # The opening is the hero and **a cast**, never a second still at the page measure:
        # a full-width `second-module` under a hero titled 24 px sets a 30 px headline and a
        # 300 px still on the same page, which is a second claim on the reader's eye (the
        # owner, 18 November: "my eyes are darting everywhere"). One mass and its cast give
        # the page one place to start, and the page keeps its two sizes (§15 rules 3-4).
        opening=(HERO, TILE_SPINE),
        # The stride is one spine, repeated: a page of the same cell in the same column order
        # reads as a grid only when the cells leave holes (`rhythm.run` measured that on the
        # live day). The spine's columns are filled to one datum, so the cast's briefs stand
        # beside the tile instead of under a band-sized hole.
        stride=(TILE_SPINE,),
    ),
    Template(
        name="card_grid",
        opening=(CARD_BAND,),
        stride=(CARD_BAND,),
        keeps_stills=True,
    ),
    Template(
        name="second_still",
        opening=(SECOND,),
        stride=(CELL_SPINE,),
    ),
    Template(
        name="grid_of_stills",
        opening=(CELL_SPINE,),
        stride=(CELL_SPINE,),
    ),
    Template(
        name="briefing_lead",
        opening=(BRIEF_SPINE,),
        stride=(BRIEF_SPINE,),
    ),
    Template(
        name="display_page",
        # A day of text opens on one display piece across the measure, which is a mass the
        # rows under it cannot match, and fills on the same register of briefs. The opening is
        # the poster anchor: the lead's own quote if it states one (100% source words, framed
        # by rules at display scale), else its two-sentence deck set as a display statement.
        opening=(QUOTE, DISPLAY),
        stride=(BRIEF_SPINE,),
    ),
    Template(
        name="crowned_cast",
        # The crowned cast: the opening band is the lead's asymmetric module beside a column of
        # briefs. A department prints it only when the judge names its opener a cast of equals
        # (`flow/settle/arrange.py`), and the stride is the equal form's own field, so the cells
        # under the crown step down instead of repeating the crown.
        opening=(CROWN,),
        stride=(TILE_SPINE,),
    ),
    Template(
        name="tracklist_page",
        # An album's own tracks, set large, are the page's art: the band is a picture in the
        # reader's eye without a file, and the walk under it keeps the page's cast.
        opening=(TRACKLIST,),
        stride=(CELL_SPINE,),
    ),
)


def by_name(name: str) -> Template | None:
    """The template the plan names, or None when the style has no template by that name."""
    return next((template for template in TEMPLATES if template.name == name), None)
