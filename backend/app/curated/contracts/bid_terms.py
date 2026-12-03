"""Typed bid terms: what an item is worth, stated as style rows.

A bid term names a measured capability and the points that capability is worth. The
measurement stays code (it reads the day, the pool and the reader's marks); the price is
data, so a reader's own term is one more row and never a new function. The row emits the
measurement's own reason code, because ADR-0100 §8 keeps every reason code stable.

A term is one `weight` on one `measure`; there is no expression language here.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Annotated

from pydantic import Field, model_validator

from .common import CODE, CuratedModel

BID_FILE = "styles/magazine/bid_terms.json"

#: The measured capabilities a term may price. Each name is one function in
#: `editor.signals`; the editor refuses a row that names any other.
BID_MEASURES = ("art", "breadth", "continuity", "favourite", "fit", "freshness", "rarity")


class BidTermError(ValueError):
    """A bid row that cannot be honoured; the message names file, key, allowed and fix."""

    def __init__(self, *, key: str, problem: str, allowed: Collection[str], fix: str) -> None:
        self.key = key
        self.problem = problem
        self.allowed = tuple(allowed)
        self.fix = fix
        choices = ", ".join(str(one) for one in self.allowed) or "none"
        super().__init__(f"{BID_FILE}: {key}: {problem}. Allowed: {choices}. Fix: {fix}")


class BidTerm(CuratedModel):
    """One priced capability. The id names the reader's reason, the measure prices it."""

    term_id: str = Field(pattern=CODE)
    measure: str = Field(min_length=1)
    weight: int = Field(ge=0, le=100)
    cap: Annotated[float, Field(gt=0, le=50)] | None = Field(
        default=None,
        description=(
            "The ceiling a capped measure is priced against, in its own units (ADR-0134 §1.4: "
            "breadth is `min(sqrt(outlets), cap)`, so a wire story cannot earn more than this). "
            "None lets the measure spend the whole `weight` on its first unit. The number lives on "
            "the row because a designer who wants dominance to matter moves it, not a Python one."
        ),
    )

    def __str__(self) -> str:
        return self.term_id


class BidTerms(CuratedModel):
    """The closed set of terms a style states, in score order."""

    terms: tuple[BidTerm, ...] = ()

    @model_validator(mode="after")
    def _rows_are_priceable(self) -> BidTerms:
        """Every row names a measured capability and a unique id; else the style fails."""
        seen: set[str] = set()
        for term in self.terms:
            if term.term_id in seen:
                raise BidTermError(
                    key=f"bid_terms[{term.term_id!r}]",
                    problem=f"term {term.term_id!r} is stated twice",
                    allowed=sorted(seen),
                    fix="Give each bid term a unique id.",
                )
            seen.add(term.term_id)
            if term.measure not in BID_MEASURES:
                raise BidTermError(
                    key=f"bid_terms[{term.term_id!r}].measure",
                    problem=f"no measured capability named {term.measure!r}",
                    allowed=BID_MEASURES,
                    fix="Name a measured capability, or add its measurement in editor/signals.py.",
                )
        return self

    def priced(self) -> Sequence[BidTerm]:
        """The rows the editor scores with, in the style's order."""
        return self.terms
