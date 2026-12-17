"""Frames, type tables and tokens: the page shapes the style composes for.

`style.py` is the top-level style contract; this module is its frame and type
data (plan §2.6, §2.7, §12): one frame per page shape, the role table a frame
sets, and the colour and space tokens the paper shares.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .common import CuratedModel, Dpi, HexColour, Px, TypePx
from .form_route import FormIds
from .type_spec import TypeSpec

#: How much of the page a page that prints no running head takes back (page kit §2, §7.6).
#: A body page is the frame's margins; the cover, the contents and a back cover are whole
#: pages and print neither a running head nor a foot.
PAGE_ROLES = ("body", "cover", "contents", "back")


class Inset(CuratedModel):
    """How far a page's content box stands from the page's top and foot, in px.

    These are the page's own edges, not the flow's: `top_px` is measured from the page's top
    edge and `bottom_px` from its foot, exactly as the mockup states `data-inset="56 74 30
    74"` (56 px from the top, 30 px from the foot). A page that prints no running head — the
    cover, the contents and a back cover — takes back the band the head would have used, so
    its box is 56 px from the top and 30 px from the foot while a body page's is 56 and 104.
    """

    top_px: Px
    bottom_px: Px


class TypeScale(CuratedModel):
    """How a frame sets the paper's type: its own role table, not a factor (§12).

    A phone is not a smaller A4. The old model was one factor per family (93 % text, 75 %
    display), and every phone drift came from that factor: a 342 px column read from further
    away is a different setting, not a scaled one. The token sheet states a cell per role per
    device; a non-A4 frame carries that table here and `spec()` answers with it. An empty
    table is A4, which sets the style's own roles, so a hand-built fixture is unchanged.
    """

    roles: dict[str, TypeSpec] = Field(
        default_factory=dict,
        description="The frame's role table: `{}` on A4, the device's cells on a phone.",
    )
    text: float = Field(default=1.0, gt=0, le=1.5)
    display: float = Field(default=1.0, gt=0, le=1.5)

    def of(self, family: str) -> float:
        """The factor a frame's table leaves at 1: a lead head's fit steps are the only user."""
        return self.display if family == "display" else self.text

    def spec(self, role: str, base: TypeSpec) -> TypeSpec:
        """This frame's cell for a role, else the style's own (which is the A4 cell)."""
        return self.roles.get(role, base)

    def scaled(self, step: float) -> TypeScale:
        """The same table with every measurement multiplied: a bounded fit step (§7.5)."""
        if not self.roles:
            return TypeScale(text=round(self.text * step, 4), display=round(self.display * step, 4))
        return TypeScale(
            roles={
                name: spec.model_copy(
                    update={
                        "size_px": round(spec.size_px * step, 2),
                        "line_px": round(spec.line_px * step, 2),
                    }
                )
                for name, spec in self.roles.items()
            },
            text=round(self.text * step, 4),
            display=round(self.display * step, 4),
        )


class Frame(CuratedModel):
    """One page shape the style composes for: A4 desktop, or the phone (plan §2.7).

    The columns are the frame's own. `flow.js` hard-codes two of 306 px; the port
    reads them here, so a five-column front is data and not a code change.
    """

    frame_id: str = Field(min_length=1)
    width_px: Px
    height_px: Px
    dpi: Dpi = 96
    margin_left_px: Px
    margin_right_px: Px
    margin_top_px: Px
    margin_bottom_px: Px
    columns_px: list[Px] = Field(min_length=1)
    gutter_px: Px
    line_px: Px
    type_scale: TypeScale = Field(
        default_factory=TypeScale,
        description=(
            "The frame's own type table (§12): a role's size, leading and tracking on this "
            "device, read from the token sheet. Empty on A4, which sets the style's roles."
        ),
    )
    folio_bottom_px: Px = Field(
        default=34,
        description=(
            "How far the folio stands from the page's foot: a grid value, not a constant, "
            "because a phone's foot is closer to the edge than a sheet's."
        ),
    )
    insets: dict[str, Inset] = Field(
        default_factory=dict,
        description=(
            "How far each page's content box stands from the page's top and foot, by page "
            "role: `body`, `cover`, `contents` and `back` (page kit §2, §7.6). A role "
            "without one is computed from the frame's margins, which is a body page."
        ),
    )

    @property
    def content_px(self) -> int:
        """The width the columns and their gutters must fill exactly."""
        return self.width_px - self.margin_left_px - self.margin_right_px

    @model_validator(mode="after")
    def _columns_fill_the_content_width(self) -> Self:
        """One rule: the columns and gutters add up to the content width."""
        gaps = self.gutter_px * (len(self.columns_px) - 1)
        if sum(self.columns_px) + gaps != self.content_px:
            raise ValueError(
                f"columns {self.columns_px} and {gaps} px of gutters do not fill "
                f"the content width {self.content_px}"
            )
        return self


class Tokens(CuratedModel):
    """Colour and space. Four spacing values and no others (page kit §7.1)."""

    colours: dict[str, HexColour] = Field(default_factory=dict)
    spacing_px: list[Px] = Field(min_length=1)
    floor_px: Px = Field(default=11, description="Nothing a reader reads is smaller.")
    furniture_floor_px: TypePx = Field(
        default=10.5,
        description=(
            "Nothing the paper uses to FIND a page is smaller: a label, a folio, a figure line "
            "is furniture, located rather than read (the 24 Nov ruling)."
        ),
    )
    rule: dict[str, float] = Field(
        default_factory=dict,
        description=(
            "The three rule tones as a share of the page's own type: hair, mid, head "
            "(`tokens.json` `rule`). Empty on a style stored before the tones were data."
        ),
    )
    cap_height_px: Px = Field(
        default=11,
        description=(
            "The body face's cap height: the size of a drawn printer's mark, which is a "
            "rule box rather than a glyph (owner ruling, 23 November)."
        ),
    )
    measure_floor_chars: int = Field(
        default=28,
        gt=0,
        description="The narrowest measure (characters per line) a body column reads at.",
    )
    measure_ceil_chars: int = Field(
        default=72,
        gt=0,
        description="The widest measure (characters per line) a body column reads at.",
    )
    #: The token sheet's form map, keyed by id. Values only; a token selects nothing.
    form: FormIds = Field(default_factory=lambda: FormIds(root={}))
