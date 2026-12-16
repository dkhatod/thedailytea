"""How a story's own quotation blocks print: two large, and the rest in the measure.

Owner ruling, 14 December 2026. The count of quote blocks is a fact about the article, not a
property of a page, so the editor decides here and the plan carries the decision
(`editor.quotes`). Flow prints exactly what it is given, and the critic judges the page against
the style's number (`critic.rules.membership.quotes`).

The decision is one accounting rule: **every quote block is either shown or inline, once.** A
block that is in neither place would vanish from the paper, and a block in both would print the
author's words twice; the validator makes both impossible rather than unlikely.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .common import CuratedModel, Index, Reason


class QuoteDisplay(CuratedModel):
    """Which of a story's own quote blocks print as display quotes, and why.

    `quotes` is every quote block the body holds, `shown` how many print in the ruled, page-voice
    treatment, and `inline` the block indices that print in the reading measure — the same words,
    at the body's size, with a paragraph's gap and no rule. `reason` names the parameter the decision
    obeyed (`art.quotes_displayed` with `quotes_displayed: 2` and `quotes: 5`), and
    `pull_slot` when one of the shown blocks is the pull-quote standing where the author set it.
    """

    quotes: int = Field(ge=0, description="Every quote block the story's own body holds.")
    shown: int = Field(ge=0, description="How many print as display quotes: the parameter's number.")
    inline: tuple[Index, ...] = Field(
        default=(),
        description="The block indices printed in the reading measure, in reading order.",
    )
    reason: Reason = Field(description="The decision, as a structured reason naming the parameter.")

    @model_validator(mode="after")
    def _every_quote_stands_once(self) -> Self:
        """A quote block prints large or inline, exactly once: no third place to put it."""
        if self.shown + len(self.inline) != self.quotes:
            raise ValueError(
                "a story's quote blocks are shown or inline, once each "
                f"(shown {self.shown} + inline {len(self.inline)} != quotes {self.quotes})"
            )
        if self.shown > self.quotes:
            raise ValueError("a story cannot show more quotes than it holds")
        return self
