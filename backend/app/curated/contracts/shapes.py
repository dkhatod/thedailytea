"""The typed facts a non-Story shape states (ADR-0097, accepted 23 November 2026).

A source states values; these are the closed shapes those values take. The
models are law, not documentation: a shape with no ordinal, a procedure with
one step, or a number with no unit is refused here, so no adapter can declare a
form it cannot support and no page can print a value the source did not state.

The names are the ADR's; the owner renamed the recipe output `makes` because `yield`
is a Python keyword and the contract models forbid field aliases (ADR-0097 amendment,
23 November 2026).
"""

from __future__ import annotations

from typing import Annotated, Literal, Self, get_args

from pydantic import AwareDatetime, Field, model_validator

from .common import CuratedModel

#: What the reader does with an item. The one closed vocabulary (owner decisions 8 and 20).
type Shape = Literal[
    "story",
    "programme",
    "listing",
    "ranking",
    "offer",
    "procedure",
    "data",
]

# why: one ordered shape vocabulary for declared facts · ADR-0097
SHAPE_NAMES: tuple[str, ...] = get_args(Shape.__value__)

# why: one stated-duration bound for parsed and declared methods · ADR-0097
MAX_DURATION_S = 360 * 60

#: The number of a stated amount. A whole or a fractional measure, never a bool.
type Number = int | float


class Quantity(CuratedModel):
    """A stated amount and its unit: `200 g`, `1.5 l`. A number with no unit is not one."""

    value: Number
    unit: str = Field(min_length=1)

    @model_validator(mode="after")
    def _value_is_not_negative(self) -> Quantity:
        """A measure below zero is not a quantity. One rule, stated here."""
        if self.value < 0:
            raise ValueError("a quantity is not negative")
        return self


class Step(CuratedModel):
    """One ordered step of a method, with a quantity only when the source paired one."""

    text: str = Field(min_length=1)
    quantity: Quantity | None = None


class Ingredient(CuratedModel):
    """One item of a stated ingredient panel, with its amount when the source states one."""

    text: str = Field(min_length=1)
    quantity: Quantity | None = None


class Makes(CuratedModel):
    """What a method makes: a stated count and its unit (the ADR's `makes`)."""

    value: int = Field(gt=0)
    unit: str = Field(min_length=1)


class Score(CuratedModel):
    """A stated value on a named scale: `81 user score`. Never a rank, never movement."""

    value: Number
    label: str = Field(min_length=1)
    of: Number | None = Field(default=None, description="The scale's top, when stated.")


class Metric(CuratedModel):
    """One value a source states and the date it held (ADR-0097 Data).

    A numeric value needs its unit: `4205 views`, not `4205`. A text or boolean
    value (`"live"`, `true`) states its own sense and needs none.
    """

    metric: str = Field(min_length=1, description="The value's name, as the source states it.")
    value: Number | str | bool
    unit: str | None = Field(default=None, description="The stated scale of a numeric value.")
    as_of: AwareDatetime = Field(description="When the source's value held.")

    @model_validator(mode="after")
    def _numbers_state_their_scale(self) -> Metric:
        """One rule: a number without a unit is not a fact a Data line can print."""
        numeric = isinstance(self.value, (int, float)) and not isinstance(self.value, bool)
        if numeric and not self.unit:
            raise ValueError("a numeric metric states its unit")
        return self


class Coverage(CuratedModel):
    """How many newsrooms state one story, and where the source put it (ADR-0134 §1.4).

    Two facts and no more, because a source states two: the outlets that filed the story
    and the item's place in the feed the source returned. The date a cluster was first
    reported is **not** stated by the one source that supplies coverage today, so it is
    not a field: a fact nobody writes is a guess (ADR-0093 §1).

    `outlets` are **distinct** publishers, never one publisher's entries. One newsroom
    filing thirty live updates is one newsroom, and a count of entries prices noise.
    """

    outlets: tuple[str, ...] = Field(
        min_length=1,
        description="The distinct publishers that filed this story, as the source states them.",
    )
    position: Annotated[int, Field(ge=1)] | None = Field(
        default=None,
        description=(
            "The item's place in the feed the source returned, 1-based. A source's own "
            "order is an editorial one; a builder that re-sorts by date states this first "
            "so the order is not lost with the queue."
        ),
    )

    @model_validator(mode="after")
    def _outlets_are_distinct_publishers(self) -> Self:
        """One rule: one publisher is one entry, and an entry is a name."""
        kept: list[str] = []
        for outlet in self.outlets:
            name = " ".join(outlet.split())
            if not name:
                raise ValueError("a coverage outlet states a name")
            if name.casefold() not in {one.casefold() for one in kept}:
                kept.append(name)
        if tuple(kept) != self.outlets:
            raise ValueError("a coverage states each publisher once")
        return self


class ShapeFacts(CuratedModel):
    """The shape a source declared, and the typed facts that define it.

    Inherited by `ItemFacts`, so the shape fields and their law live together and
    `contracts.facts` stays inside its budget. A shape that lacks its defining fact
    is refused: no adapter can declare a form it cannot fill.
    """

    shape: Shape = Field(
        default="story",
        description=(
            "What the reader does with the item (ADR-0097). A source declares it in "
            "`payload.shape`; a missing or unknown declaration is Story with an editor reason."
        ),
    )
    ordinal: Annotated[int, Field(ge=1)] | None = Field(
        default=None,
        description=(
            "A ranking's 1-based position in the order the source returned, never a value "
            "derived from a score, popularity or an alphabetical sort."
        ),
    )
    score: Score | None = Field(
        default=None, description="A stated value on a named scale; never a rank."
    )
    steps: list[Step] = Field(
        default_factory=list,
        description="A method's steps in the source's order; a quantity only where it was paired.",
    )
    ingredients: list[Ingredient] = Field(
        default_factory=list, description="A stated ingredient panel, kept for the Procedure form."
    )
    tools: list[str] = Field(
        default_factory=list, description="A stated tool panel, kept for the Procedure form."
    )
    makes: Makes | None = Field(
        default=None,
        description=(
            "What the method makes (ADR-0097 `makes`; the source's word may be yield). "
            "Kept until the Procedure prints it."
        ),
    )
    duration_s: Annotated[int, Field(gt=0)] | None = Field(
        default=None,
        description=(
            "A stated total duration in seconds (the ADR's Procedure/Programme `duration_s`). "
            "A label, never reading minutes."
        ),
    )
    metrics: list[Metric] = Field(
        default_factory=list,
        description=(
            "The stated values a Data line consults, each with its own date. One item may "
            "state several (a video's views and likes)."
        ),
    )

    @model_validator(mode="after")
    def _shape_states_what_it_needs(self) -> Self:
        """One rule: a declared shape carries the facts that define it, and no others."""
        if self.shape == "ranking":
            if self.ordinal is None:
                raise ValueError("a ranking states its `ordinal`")
        elif self.ordinal is not None:
            raise ValueError("only a ranking states an `ordinal`")
        if self.score is not None and self.shape != "ranking":
            raise ValueError("only a ranking states a `score`")
        if self.shape == "procedure":
            if len(self.steps) < 2:
                raise ValueError("a procedure states at least two ordered `steps`")
        elif self.steps:
            raise ValueError("only a procedure carries `steps`")
        panel = self.ingredients or self.tools or self.makes is not None
        if self.shape != "procedure" and panel:
            raise ValueError("only a procedure carries its panel facts")
        if self.duration_s is not None and self.shape not in ("procedure", "programme"):
            raise ValueError("only a procedure or a programme states a `duration_s`")
        if self.shape == "data" and not self.metrics:
            raise ValueError("a data item states at least one `metric`")
        return self
