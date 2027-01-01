"""Sections: the kinds of section, the rule that routes an item to one, and what a stream pours.

`style.py` is the top-level style contract; this module is its section data
(page kit §5, §7.2, §7.3, §7.4): a section's head and span, the rule that maps
an item and its mode to a section, the column items a stream pours, and how
notices are arranged before they are placed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated, Literal

from pydantic import Field

from .common import CuratedModel, ItemKind, Mode, Px

# why: section ids are data; role lookups keep a rename engine-free · C1 dedupe
SectionRole = Literal["lead", "article", "notices", "album", "mixed", "rundown", "end"]


class SectionDef(CuratedModel):
    """A kind of section: a head that spans columns, a stream, or neither."""

    section_id: str = Field(min_length=1)
    role: SectionRole | None = Field(
        default=None,
        description="The procedure role this section plays; section ids are data.",
    )
    head_block: str | None = Field(
        default=None, description="The block that prints the head, whatever the item is."
    )
    head_blocks: dict[ItemKind, str] = Field(
        default_factory=dict,
        description="Per-kind heads, for a section whose notices differ by kind (page kit §5).",
    )
    stream: bool = Field(default=False, description="Pour column items after the head.")
    card_block: str | None = Field(
        default=None,
        description=(
            "The block that opens a feature's stream in this section: a mixed stream's "
            "card or an article's column picture. The words a head already printed are "
            "not printed twice (page kit §7.2, flow.js's `card`)."
        ),
    )
    span_columns: Annotated[int, Field(ge=1)] | None = Field(
        default=None, description="`None` spans every column of the frame."
    )
    starts_page: bool = False


class SectionRule(CuratedModel):
    """The rule that maps an item and its mode to the section that prints it.

    Rules are tried in order and the first match wins, so a narrower rule is
    written first. `max_minutes` carries page kit §7.2's six-minute rule: a full
    article under six minutes joins the mixed stream instead of taking a head.
    """

    item_kind: ItemKind
    mode: Mode
    section_id: str = Field(min_length=1)
    max_minutes: Annotated[int, Field(ge=0)] | None = None
    cut_kind: Literal["full", "at_break"] | None = Field(
        default=None, description="An edited cut routes to its own section, never a preview."
    )


class ColumnItem(CuratedModel):
    """One kind of item a stream pours into a column (page kit §7.3).

    `keep_with` is how many following boxes must stay in the column, which is how
    a heading keeps its first two lines and a title block keeps its text.
    """

    item: Literal[
        "text_line",
        "heading",
        "quote",
        "picture",
        "title_block",
        "note",
        "pairing",
        "group_name",
        "rundown_row",
        "gap",
    ]
    height_px: Px | None = Field(default=None, description="Fixed height, or `None` if measured.")
    may_end_column: bool
    keep_with: Annotated[int, Field(ge=0)] = 0


class Notices(CuratedModel):
    """How notices are arranged before they are placed (page kit §7.4)."""

    run_by: Literal["picture_shape"]
    odd_run_opens_with_feature: bool
    max_per_row: Annotated[int, Field(ge=1, le=3)]
    lone_notice_becomes_feature: bool
    album_stands_alone: bool


class RundownGroupRow(CuratedModel):
    """One rundown group: its id, in print order, and the item kinds it holds."""

    group_id: str = Field(min_length=1)
    kinds: tuple[ItemKind, ...] = Field(min_length=1)


# why: shared fallback for style-less editor callers; style rows override · C1 dedupe
DEFAULT_RUNDOWN_GROUPS: tuple[RundownGroupRow, ...] = (
    RundownGroupRow(group_id="read", kinds=("article", "event")),
    RundownGroupRow(group_id="watch", kinds=("video", "episode")),
    RundownGroupRow(group_id="listen", kinds=("album", "track", "podcast")),
)


def section_by_role(sections: Mapping[str, SectionDef], role: SectionRole) -> SectionDef | None:
    """The section that plays `role`, or None when the style states none."""
    return next((section for section in sections.values() if section.role == role), None)


def group_of_kind(groups: Sequence[RundownGroupRow], kind: str) -> str | None:
    """The rundown group an item kind sits in, from the one shared registry."""
    return next((group.group_id for group in groups if kind in group.kinds), None)


def default_group_id(groups: Sequence[RundownGroupRow]) -> str:
    """The group an unknown kind falls back to: the registry's first group."""
    if not groups:
        raise ValueError("the rundown group registry is empty")
    return groups[0].group_id


def check_section_roles(sections: Mapping[str, SectionDef]) -> None:
    """Each procedure role is stated by one section, so a lookup names one id."""
    seen: dict[str, str] = {}
    for section_id, section in sections.items():
        if section.role is None:
            continue
        if section.role in seen:
            raise ValueError(
                f"styles/magazine/rules.json: sections[{section_id!r}].role: role "
                f"{section.role!r} is already stated by section {seen[section.role]!r}; "
                "Fix: state each section role once."
            )
        seen[section.role] = section_id
