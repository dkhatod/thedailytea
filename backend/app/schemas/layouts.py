"""The answers a layout read carries beside each block, typed for the wire (Q70, Q72).

`resolved` and `chosen` are a contract this repo invented today, so they are
models rather than free-form JSON. `additionalProperties: true` *permits* any
shape and protects none: a `resolved` that loses `because`, gains a typo, or
names a look outside the catalogue would pass a `dict[str, Any]` and fail at a
reader's screen. Typed here, it fails validation by name, on the server.

**The authored part stays free-form.** A block's `key`, `style`, `max` and a
plugin's own keys pass through untouched (`extra="allow"`): that is the reader's
data and it has its own validator (`services.layouts.validate_layout`). Re-typing
it would be a migration, not this task.

**The names are a deliberate copy of the catalogue.** `composition.looks`,
`.widths` and `.heights` own the vocabulary, and a Literal derived from them would
widen the wire contract the day a look is added — silently, and for a reader. So
the schema names them, and one test pins the two together: a new look is a red
test and a deliberate schema change. `because` is the exception, and a string on
purpose: it is the composer's own word, and a Literal here would be the second
copy of one rule (Q72).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

#: Every look the composer prints (`composition.looks.LOOKS`).
LookName = Literal["story", "brief", "line", "row", "tile", "agenda", "contents"]

#: Every width, Automatic included (`composition.widths.WIDTHS`).
WidthName = Literal["auto", "narrow", "half", "wide", "full"]

#: Every size, Automatic included (`composition.heights.HEIGHTS`).
HeightName = Literal["auto", "quarter", "half", "page"]


class ResolvedBlock(BaseModel):
    """What the composer will print, and which rule decided it (Q65, Q71).

    A `null` look is an answer, not a gap: the day's items decide the geometry,
    and `because` says so. `adjusted_from` is the look the reader asked for, set
    exactly when the composer moved it, so a choice and an outcome are never one
    field (Q70).
    """

    model_config = ConfigDict(extra="forbid")

    look: LookName | None
    width: WidthName | None
    height: HeightName | None
    #: The deciding rule's own word: `explicit`, `style:<style>`,
    #: `selection-pins:<kind>`, `depends-on-items`, `nothing-to-print`, or the
    #: composer's `role`/`too_narrow` when it moved the reader's choice.
    because: str
    adjusted_from: LookName | None = None


class ChosenBlock(BaseModel):
    """What a person set, and `None` for each key they left to the paper (Q70).

    A key the person left alone is `null`, never the value the composer will use:
    the surface tells those apart by looking at which keys the layout holds.
    """

    model_config = ConfigDict(extra="forbid")

    look: LookName | None
    width: WidthName | None
    height: HeightName | None


class BlockAnswers(BaseModel):
    """One block of a layout read: the two answers, and the authored keys beside them."""

    model_config = ConfigDict(extra="allow")

    resolved: ResolvedBlock
    chosen: ChosenBlock


class SectionAnswers(BaseModel):
    """One section of a layout read: its blocks, when it declares any.

    A section that declares none is left as it is by `layout_resolved`: the
    composer prints one `main` block for it, which the surface has no row for.
    """

    model_config = ConfigDict(extra="allow")

    blocks: list[BlockAnswers] | None = None


class LayoutAnswers(BaseModel):
    """A whole layout read, so a missing answer has a path a person can act on."""

    model_config = ConfigDict(extra="allow")

    sections: list[SectionAnswers] = Field(default_factory=list)


class PresetAnswers(RootModel[dict[str, LayoutAnswers]]):
    """Every named preset, held to the same shape as the paper it is copied into."""


class LayoutIn(BaseModel):
    """The wrapper exists so an unknown top-level key is refused before the
    validator runs, and so the free-form part is contained."""

    model_config = ConfigDict(extra="forbid")

    layout: dict[str, Any]


class LayoutOut(BaseModel):
    """A layout read: the stored paper, the presets, and each block's answers.

    `layout` stays free-form (Q72): the stored paper is authored data with its own
    validator, and only the answers this route adds are held to a model. The
    check runs here, so a broken answer is a `ValidationError` naming
    `sections.0.blocks.0.resolved` — not a field a reader's surface discovers.
    A preset is checked too: the surface clones a preset's block, so a missing
    answer there would reach the page by a second road.
    """

    layout: dict[str, Any]
    # The named presets, so the editor can add a section from one and "Reset"
    # without hardcoding a shape the backend owns (design §9: add from a preset).
    presets: dict[str, dict[str, Any]]

    @model_validator(mode="after")
    def _answers_are_typed(self) -> LayoutOut:
        LayoutAnswers.model_validate(self.layout)
        PresetAnswers.model_validate({name: dict(preset) for name, preset in self.presets.items()})
        return self


__all__ = [
    "BlockAnswers",
    "ChosenBlock",
    "HeightName",
    "LayoutAnswers",
    "LayoutIn",
    "LayoutOut",
    "LookName",
    "PresetAnswers",
    "ResolvedBlock",
    "SectionAnswers",
    "WidthName",
]
