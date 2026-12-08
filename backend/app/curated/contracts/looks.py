"""Looks: the named palettes the reader may choose, and the rooms topics print in.

`style.py` is the top-level style contract; this module is its Look data
(settings-v5, ADR-0134 §1.6): one Look is one row in the style JSON — a palette,
the cover family it opens on, the weight it prints — and a followed topic is a
row that maps its word to a Look, never a branch.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from .common import CuratedModel, HexColour


class Look(CuratedModel):
    """One named Look: a palette and the family of cover it opens on (settings-v5).

    A Look is data, never engine code. Its four colours are the mockup's `bg`, `ink`, `ac`
    and `pc2`: the ground, the type that reads on it, the accent, and the second picture
    colour. `lead` is the family the cover chooser stays inside (`cover`, `type`, `full`,
    `split`); `weight` is the headline weight the Look prints. The whole paper takes the
    Look, so a new Look is one row in the style JSON.
    """

    look_id: str = Field(min_length=1, description="The id the `look` option's values name.")
    group: str = Field(min_length=1, description="The gallery group: `Page` or `Magazine`.")
    name: str = Field(min_length=1, description="The Look's name, as the reader sees it.")
    sentence: str = Field(min_length=1, description="One line saying what the Look is.")
    stock: HexColour = Field(description="The ground the cover and stocked pages print on.")
    ink: HexColour = Field(description="The type that reads on the stock.")
    accent: HexColour = Field(description="The labels' and rules' colour on the stock.")
    accent_paper: HexColour | None = Field(
        default=None,
        description=(
            "The labels' and rules' colour on the inner sheet (ADR-0088 §6c): the same hue "
            "family one step deeper, because the light accent that reads on a dark stock "
            "does not read on a light sheet. Defaults to `accent`."
        ),
    )
    paper: HexColour | None = Field(
        default=None,
        description=(
            "The inner sheet a Look prints on (ADR-0088 §6d, a Look has two grounds); "
            "defaults to the style's `paper` token."
        ),
    )
    second: HexColour = Field(description="The second picture colour, for a lead's own tint.")
    lead: str = Field(
        description=(
            "The cover family the day chooses within: `cover` any, `type` type-led, "
            "`full` a full-bleed picture, `split` a title-and-contents page."
        )
    )
    weight: Annotated[int, Field(ge=100, le=900)] = Field(
        default=600, description="The headline weight the Look prints."
    )
    board_preset: str | None = Field(
        default=None,
        description=(
            "The shelf this Look's pages print (ADR-0134 §1.5.1): a name from `forms.json` "
            "`board_presets`. A reader who chooses a Look chooses the rhythm of its boards in one "
            "sentence, and a block that names its own preset still answers for its own page."
        ),
    )


class TopicLook(CuratedModel):
    """One followed topic's Look: the room that topic's page is printed in (ADR-0134 §1.6).

    A topic is an open word the source states, so the room it gets is a row and never a branch: a
    second followed topic is a second row, and a topic with no row takes the house Look (the page
    states that in its reasons rather than pretending a room it does not have).
    """

    topic: str = Field(
        min_length=1,
        pattern=r"^[a-z][a-z0-9 _-]*$",
        description=(
            "The word the source states, normalised the one way `facts.topics` normalises: "
            "lower case, single spaces. A row that could never match a stated topic is refused."
        ),
    )
    look: str = Field(min_length=1, description="The Look id this topic's pages print in.")
