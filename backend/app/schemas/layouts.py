"""The answers a layout read carries beside each block, typed for the wire (Q70, Q72, Q73).

`resolved` and `chosen` are a contract this repo invented today, so they are
models rather than free-form JSON, and `layout` is one too: `additionalProperties:
true` *permits* any shape and protects none, so a `resolved` that loses a field,
gains a typo, or names a look outside the catalogue would pass a free-form
`dict` and fail at a reader's screen. Typed here, `openapi.json` says
`$ref: LayoutAnswers` with `ResolvedBlock` beside it in `$defs`, the generated
client can express the answers, and a broken one fails validation by name.

**The authored part stays free-form.** A block's `key`, `style`, `max` and a
plugin's own keys pass through untouched (`extra="allow"`): that is the reader's
data and it has its own validator (`services.layouts.validate_layout`). So do the
layout's own `schema`, `name`, `type` and `overflow`, and a section's `style`,
`cap` and `span`. The models describe the answers; they never narrow the paper.

**A response keeps the shape it was given.** Both routes answer with
`response_model_exclude_unset=True`, so a declared key the payload did not carry
— a section that declares no `blocks` — does not come back as `null`. A model
decorated with a custom serializer has no schema to publish, so the rule lives at
the route; the round-trip test is its oracle (Q73's ship condition: a real layout
comes back key-for-key).

**`decided_by` is a structured reason**, the shape `AGENTS.md` makes a hard
invariant: `{kind, code, params}`, never prose. `kind` says where the decision
came from (the block's own definition, the composer's rule, or the paper's items,
which a settings read has not seen) and `code` names the rule inside it, with
`params` typed per code so a typo is a red test rather than a sentence on a
reader's screen (Q75).

**The names are a deliberate copy of the catalogue.** `composition.looks`,
`.widths` and `.heights` own the vocabulary, and a Literal derived from them would
widen the wire contract the day a look is added — silently, and for a reader. So
the schema names them, and one test pins the two together: a new look is a red
test and a deliberate schema change. `because` is the exception, and a string on
purpose: it is the composer's own word for an adjustment, and a Literal here
would be the second copy of one rule (Q72, Q74).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

#: Every look the composer prints (`composition.looks.LOOKS`).
LookName = Literal["story", "brief", "line", "row", "tile", "agenda", "contents"]

#: Every width, Automatic included (`composition.widths.WIDTHS`).
WidthName = Literal["auto", "narrow", "half", "wide", "full"]

#: Every size, Automatic included (`composition.heights.HEIGHTS`).
HeightName = Literal["auto", "quarter", "half", "page"]


# --- Why this look: one structured reason ----------------------------------


class NoParams(BaseModel):
    """A reason whose evidence is the block itself, so `params` says nothing."""

    model_config = ConfigDict(extra="forbid")


class StyleParams(BaseModel):
    """The role the block names, which decided its look (`looks.STYLE_LOOKS`)."""

    model_config = ConfigDict(extra="forbid")

    style: str


class PinnedKindParams(BaseModel):
    """The one item kind the block's selection constrains every admitted item to."""

    model_config = ConfigDict(extra="forbid")

    kind: str


class TagsParams(BaseModel):
    """The tags that decided the look, in the order the block names them."""

    model_config = ConfigDict(extra="forbid")

    tags: list[str]


class AutomaticParams(BaseModel):
    """The look the arrangement picked, for a block that named none."""

    model_config = ConfigDict(extra="forbid")

    look: LookName


class _Decided(BaseModel):
    """One reason: `{kind, code, params}`, never prose (`AGENTS.md`).

    `kind` says where the decision came from — `block` for the block's own
    definition, `composer` for the composer's rule, `paper` for the paper's items,
    which a settings read has not seen. `code` names the rule inside it.
    """

    model_config = ConfigDict(extra="forbid")


class DecidedByLook(_Decided):
    """The person named the look, and the block's own `look` carries which."""

    kind: Literal["block"] = "block"
    code: Literal["look"] = "look"
    params: NoParams


class DecidedByStyle(_Decided):
    """The role the block names decided its look."""

    kind: Literal["block"] = "block"
    code: Literal["style"] = "style"
    params: StyleParams


class DecidedByPinnedKind(_Decided):
    """The selection pins one item kind, so the look holds *if the block prints*."""

    kind: Literal["block"] = "block"
    code: Literal["selection-pins"] = "selection-pins"
    params: PinnedKindParams


class DecidedByTags(_Decided):
    """The block's own tags decided its look."""

    kind: Literal["block"] = "block"
    code: Literal["selection-tags"] = "selection-tags"
    params: TagsParams


class DecidedByAutomatic(_Decided):
    """The arrangement picked the look, because the block named none."""

    kind: Literal["composer"] = "composer"
    code: Literal["automatic"] = "automatic"
    params: AutomaticParams


class DecidedByTypeDefault(_Decided):
    """The selected item type's own default look decided it."""

    kind: Literal["composer"] = "composer"
    code: Literal["type-default"] = "type-default"
    params: NoParams


class DecidedByItems(_Decided):
    """The day's items decide, and a settings read has not seen them."""

    kind: Literal["paper"] = "paper"
    code: Literal["depends-on-items"] = "depends-on-items"
    params: NoParams


class DecidedByNothingToPrint(_Decided):
    """The block is capped at no items, so nothing can print whatever the day brings."""

    kind: Literal["paper"] = "paper"
    code: Literal["nothing-to-print"] = "nothing-to-print"
    params: NoParams


#: The closed set of reasons a block's look may carry, discriminated by `code`
#: so a name outside it fails validation by name.
DecidedBy = Annotated[
    DecidedByLook
    | DecidedByStyle
    | DecidedByPinnedKind
    | DecidedByTags
    | DecidedByAutomatic
    | DecidedByTypeDefault
    | DecidedByItems
    | DecidedByNothingToPrint,
    Field(discriminator="code"),
]


# --- The two answers -------------------------------------------------------


class ResolvedBlock(BaseModel):
    """What the composer will print, and why (Q65, Q70, Q71, Q74, Q75).

    Four facts, one field each:

    - `decided_by` — who or what decided the look at all, as a structured reason.
      Never `null`.
    - `because` — how the composer adjusted that decision: its own code (`role`,
      `too_narrow`). `null` when nothing was adjusted.
    - `adjusted_from` — the look the person asked for, set exactly when the
      composer moved it.
    - the geometry — `null` together exactly when the paper's items decide it,
      which `decided_by` states as `kind: "paper"`.

    The retired single `because` answered three of those at once, and spelled the
    absence of an adjustment as `"explicit"` (Q74).
    """

    model_config = ConfigDict(extra="forbid")

    look: LookName | None
    width: WidthName | None
    height: HeightName | None
    decided_by: DecidedBy
    because: str | None
    adjusted_from: LookName | None = None

    @model_validator(mode="after")
    def _a_decline_names_no_look(self) -> ResolvedBlock:
        """A look is `null` exactly when the paper's items decide it.

        A decline that still names a look, or a look with nobody to have decided
        it, is a payload that would render as a fact on a reader's screen (Q75).
        """
        declined = self.decided_by.kind == "paper"
        if (self.look is None) != declined:
            raise ValueError(
                "resolved.look is null exactly when decided_by.kind is 'paper':"
                f" look={self.look!r}, decided_by={self.decided_by.kind!r}"
            )
        return self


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
    `blocks` is therefore absent when it was absent — not `null`.
    """

    model_config = ConfigDict(extra="allow")

    blocks: list[BlockAnswers] | None = None


class LayoutAnswers(BaseModel):
    """A whole layout read, so a missing answer has a path a person can act on."""

    model_config = ConfigDict(extra="allow")

    sections: list[SectionAnswers] = Field(default_factory=list)


class LayoutIn(BaseModel):
    """The wrapper exists so an unknown top-level key is refused before the
    validator runs, and so the free-form part is contained.

    The body stays free-form: `validate_layout` is the authority on an authored
    paper, and it reports every fault as `{field, code}`. Typing the request would
    make this model a second validator the surface has to read.
    """

    model_config = ConfigDict(extra="forbid")

    layout: dict[str, Any]


class LayoutOut(BaseModel):
    """A layout read: the stored paper, the presets, and each block's answers.

    `layout` and `presets` are `LayoutAnswers`, so `openapi.json` references the
    answers rather than permitting anything (Q73). A preset is held to the same
    shape: the surface clones a preset's block, so a missing answer there would
    reach the page by a second road.
    """

    layout: LayoutAnswers
    # The named presets, so the editor can add a section from one and "Reset"
    # without hardcoding a shape the backend owns (design §9: add from a preset).
    presets: dict[str, LayoutAnswers]


__all__ = [
    "BlockAnswers",
    "ChosenBlock",
    "DecidedBy",
    "DecidedByAutomatic",
    "DecidedByItems",
    "DecidedByLook",
    "DecidedByNothingToPrint",
    "DecidedByPinnedKind",
    "DecidedByStyle",
    "DecidedByTags",
    "DecidedByTypeDefault",
    "HeightName",
    "LayoutAnswers",
    "LayoutIn",
    "LayoutOut",
    "LookName",
    "ResolvedBlock",
    "SectionAnswers",
    "WidthName",
]
