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


class CutWindow(CuratedModel):
    """One role's typed window from the one style-owned cut rule."""

    min_minutes: int = Field(ge=1)
    max_minutes: int = Field(ge=1)


class PreviewGrid(CuratedModel):
    """One uniform preview block: kicker, headline, first lines, minutes."""

    columns: int = Field(ge=1, le=4, description="The cells the page grid gives the block.")
    rows: int = Field(ge=1, le=4, description="How many preview rows may follow one cut.")
    kicker_block: str = Field(min_length=1, description="The style block for the outlet.")
    title_block: str = Field(min_length=1, description="The style block for the headline.")
    brief_block: str = Field(min_length=1, description="The style block for the first lines.")
    meta_block: str = Field(min_length=1, description="The style block for the minutes.")
    brief_lines: int = Field(ge=1, le=4, description="The brief's shared line count.")
    gutter_px: int = Field(ge=0, description="The page grid's gutter between cells.")
    frames: tuple[str, ...] = Field(
        default_factory=lambda: ("a4",), description="Frames that can draw this grid."
    )


class CutRule(CuratedModel):
    """The style's cut values. Every threshold here is data, never a Python literal."""

    short_max_minutes: int = Field(ge=1, description="The floor for a reading feature.")
    medium_max_minutes: int = Field(ge=1, description="The desk's long-article boundary.")
    full_print_max_minutes: int = Field(
        ge=1, description="An article at or under this depth prints whole."
    )
    page_fit_words: int = Field(ge=1, description="A featured body's measured one-page cap.")
    lead_page_fit_words: int = Field(ge=1, description="A lead body's measured two-page cap.")
    min_printed_minutes: int = Field(ge=1, description="The featured cut's floor.")
    max_printed_minutes: int = Field(ge=1, description="The featured cut's ceiling.")
    lead_min_printed_minutes: int = Field(ge=1, description="The lead cut's floor.")
    lead_max_printed_minutes: int = Field(ge=1, description="The lead cut's ceiling.")
    min_printed_paragraphs: int = Field(ge=1, description="The floor: paragraphs left to read.")
    min_printed_words: int = Field(ge=1, description="The floor: words left to read.")
    max_continuations: int = Field(ge=0, description="Continuations allowed after the first page.")
    lead_max_continuations: int = Field(ge=0, description="The lead's continuation allowance.")
    continuation_max_minutes: int = Field(
        ge=1,
        description=(
            "The reading one main may print, in minutes of its own words: the composer's "
            "patience rule. The two page counts above are the judge's rule on a printed "
            "sheet; this one holds on every frame (ruling D32, 1 December 2026)."
        ),
    )
    candidate_cap: int = Field(ge=1, description="The editor's ordered endings this editor emits.")
    topic_shift_min: float = Field(
        ge=0.0, le=1.0, description="The shared-word change that counts as a new subject."
    )
    preview: PreviewGrid = Field(
        default_factory=lambda: PreviewGrid(
            columns=3,
            rows=1,
            kicker_block="preview-cell-kicker",
            title_block="row-cell-title",
            brief_block="row-cell-brief",
            meta_block="row-cell-meta",
            brief_lines=2,
            gutter_px=16,
        ),
        description="The one preview grid that follows an early end.",
    )

    @model_validator(mode="after")
    def _windows_order(self) -> Self:
        """Each role's window is ordered, and a medium outlasts either cut."""
        if self.min_printed_minutes > self.max_printed_minutes:
            raise ValueError("the featured window ends before it starts")
        if self.lead_min_printed_minutes > self.lead_max_printed_minutes:
            raise ValueError("the lead window ends before it starts")
        if self.short_max_minutes >= self.medium_max_minutes:
            raise ValueError("a medium must be longer than a short article")
        if self.max_printed_minutes >= self.medium_max_minutes:
            raise ValueError("a cut must be shorter than a medium")
        if self.lead_max_printed_minutes >= self.medium_max_minutes:
            raise ValueError("a lead cut must be shorter than a medium")
        if self.full_print_max_minutes >= self.medium_max_minutes:
            raise ValueError("page fit must be shorter than the desk's long boundary")
        return self

    def for_role(self, role: Literal["featured", "lead"]) -> CutRule:
        """This style's window for one role, read from the one typed window map."""
        window = self.windows[role]
        return self.model_copy(
            update={
                "min_printed_minutes": window.min_minutes,
                "max_printed_minutes": window.max_minutes,
            }
        )

    @property
    def windows(self) -> dict[str, CutWindow]:
        """The two roles as typed data, derived from this one rule.

        The fields stay flat for the stored style and every existing caller. A new
        role is one key here, not a second source of the same numbers.
        """
        return {
            "featured": CutWindow(
                min_minutes=self.min_printed_minutes,
                max_minutes=self.max_printed_minutes,
            ),
            "lead": CutWindow(
                min_minutes=self.lead_min_printed_minutes,
                max_minutes=self.lead_max_printed_minutes,
            ),
        }


#: The house thresholds, for callers that do not carry a style (tests and probes).
#: Production passes `style.body_cut` explicitly; this is the same data, never a second rule.
HOUSE_RULE = CutRule(
    short_max_minutes=3,
    medium_max_minutes=15,
    full_print_max_minutes=1,
    page_fit_words=700,
    lead_page_fit_words=700,
    min_printed_minutes=1,
    max_printed_minutes=2,
    lead_min_printed_minutes=2,
    lead_max_printed_minutes=3,
    min_printed_paragraphs=3,
    min_printed_words=250,
    max_continuations=0,
    lead_max_continuations=1,
    continuation_max_minutes=4,
    candidate_cap=64,
    topic_shift_min=0.02,
)


class BodyCut(CuratedModel):
    """The editor's decision for one reading article, in source block order.

    A `full` cut prints every body block. An `at_break` cut prints the prefix through
    `end_block`. `blocks` and `block_indices` are copies of the facts prefix, so flow
    never re-derives an end from a paragraph count or a preset.
    """

    kind: Literal["full", "at_break"]
    end_block: Index | None = None
    start_block: Index = Field(
        default=0,
        description=(
            "The story's first real paragraph: the chrome a page leaves at the head of a "
            "body (a username list, a TL;DR summary) is not the article, so no cut prices "
            "it and the pour never prints it (M2, ruling 30 Nov 2026)."
        ),
    )
    block_indices: tuple[Index, ...] = ()
    blocks: tuple[BodyBlock, ...] = ()
    body_words: int = Field(ge=0)
    total_words: int = Field(ge=0)
    break_at: Break | None = None
    reason: Reason
    label_key: str = ""
    endings: tuple[Index, ...] = Field(
        default_factory=tuple,
        description="The editor's good endings, latest first; rank 0 is end_block.",
    )

    @model_validator(mode="after")
    def _the_cut_is_whole(self) -> Self:
        """A cut is a prefix, and its ordered endings are legal, unique and descending."""
        if self.endings:
            if self.kind != "at_break" or self.end_block != self.endings[0]:
                raise ValueError("the first ending is this cut's end")
            if len(set(self.endings)) != len(self.endings):
                raise ValueError("an ending is stated twice")
            if tuple(self.endings) != tuple(sorted(self.endings, reverse=True)):
                raise ValueError("endings must run latest first")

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
        edition_id,
        frame_id,
        item_id,
        item_version_id,
        kind,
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
