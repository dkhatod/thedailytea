"""The one editorial cut: what a reading article prints, and what this frame printed.

`CutRule` comes from the house style. The editor owns `BodyCut`; flow reports
`PrintedBody` after settle and may shorten the end only to an earlier legal break.
Both records are frozen: a reader can bind a printed minute to the cut it came from,
and a cut cannot be re-decided by a later pass (ADR-0088 amendment 13).
"""

from __future__ import annotations

import hashlib
from typing import Literal, Self

from pydantic import Field, model_validator

from .breaks import Break
from .common import CuratedModel, Index, Reason
from .facts import BodyBlock
from .minutes import LedgerNumber


class CutRule(CuratedModel):
    """The style's cut thresholds, in minutes. `medium_max_minutes` is inclusive."""

    short_max_minutes: int = Field(ge=1, description="The floor for a reading feature.")
    medium_max_minutes: int = Field(ge=1, description="The largest length that prints full.")
    min_printed_minutes: int = Field(ge=1, description="The floor of a long cut window.")
    max_printed_minutes: int = Field(ge=1, description="The ceiling of a long cut window.")

    @model_validator(mode="after")
    def _windows_order(self) -> Self:
        """A window has a floor no higher than its ceiling, and a medium outlasts a cut."""
        if self.min_printed_minutes > self.max_printed_minutes:
            raise ValueError("the cut window ends before it starts")
        if self.short_max_minutes >= self.medium_max_minutes:
            raise ValueError("a medium must be longer than a short article")
        if self.max_printed_minutes >= self.medium_max_minutes:
            raise ValueError("a cut must be shorter than a medium")
        return self


#: The house thresholds, for callers that do not carry a style (tests and probes).
#: Production passes `style.body_cut` explicitly; this is the same data, never a second rule.
HOUSE_RULE = CutRule(
    short_max_minutes=3, medium_max_minutes=15, min_printed_minutes=4, max_printed_minutes=6
)


class BodyCut(CuratedModel):
    """The editor's decision for one reading article, in source block order.

    A `full` cut prints every body block. An `at_break` cut prints the prefix through
    `end_block`. `blocks` and `block_indices` are copies of the facts prefix, so flow
    never re-derives an end from a paragraph count or a preset.
    """

    kind: Literal["full", "at_break"]
    end_block: Index | None = None
    block_indices: tuple[Index, ...] = ()
    blocks: tuple[BodyBlock, ...] = ()
    body_words: int = Field(ge=0)
    total_words: int = Field(ge=0)
    break_at: Break | None = None
    reason: Reason
    label_key: str = ""

    @model_validator(mode="after")
    def _the_cut_is_whole(self) -> Self:
        """A cut is a prefix, and an edited end is always a scored legal break."""
        if len(self.block_indices) != len(self.blocks):
            raise ValueError("a cut's blocks and indices disagree")
        if self.kind == "full":
            if self.end_block is not None or self.break_at is not None:
                raise ValueError("a full cut has no end or break")
        elif self.end_block is None or self.break_at is None:
            raise ValueError("an edited cut states its end and its break")
        elif self.break_at.after_block != self.end_block:
            raise ValueError("an edited cut ends at another block than its break")
        elif self.body_words > self.total_words:
            raise ValueError("a cut prints more words than its source holds")
        return self


def cut_id(
    *,
    edition_id: str,
    frame_id: str,
    item_id: str,
    item_version_id: str,
    kind: str,
    end_block: int | None,
    break_after: int | None,
    rule: CutRule,
) -> str:
    """The identity of a cut in one frame, from facts and style, never from prose."""
    bound = (
        edition_id, frame_id, item_id, item_version_id, kind,
        "" if end_block is None else str(end_block),
        "" if break_after is None else str(break_after),
        *(str(value) for value in rule.model_dump().values()),
    )
    return hashlib.sha256("\x1f".join(bound).encode()).hexdigest()[:16]


class PrintedBody(CuratedModel):
    """What one frame printed of one cut, across every page that carried it."""

    edition_id: str = Field(min_length=1)
    frame_id: str = Field(min_length=1)
    item_id: str = Field(min_length=1)
    item_version_id: str = Field(min_length=1)
    cut_id: str = Field(min_length=1)
    cut: BodyCut
    end_block: Index
    break_at: Break | None
    printed_words: int = Field(ge=0)
    body_words: int = Field(ge=0)
    printed_minutes: float = Field(ge=0)
    printed_number: LedgerNumber
    total_number: LedgerNumber
    reason: Reason
    label_key: str = ""

    @model_validator(mode="after")
    def _one_bound_body(self) -> Self:
        """A record binds its identity and its numbers to the cut it reports."""
        if self.end_block > (self.cut.end_block or self.end_block):
            raise ValueError("a frame printed past the editor's cut")
        if self.printed_number.key != f"item.{self.item_id}.cut.{self.cut_id}.printed":
            raise ValueError("the printed number names another cut")
        if self.total_number.key != f"item.{self.item_id}.cut.{self.cut_id}.total":
            raise ValueError("the total number names another cut")
        return self
