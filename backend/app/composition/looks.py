"""The closed catalogue of looks, and how a block resolves to one.

A **look** is how the items of one block print (`docs/looks-and-arrangement-
design.md` §5; ADR-0039). This module is the single table of their names, spans,
flows and page-contract units. The frontend registry holds the same names, and
a parity test fails when the two drift (§14, T2).

Resolution is deterministic and tolerant, the way `blocks_of` is
(`docs/looks-and-arrangement-design.md` §7):

1. A reader's own choice wins. A legacy layout has no key, so it takes the
   type default; an `auto` block takes the arrangement's pick.
2. **The material decides.** A look is a claim about the content it needs
   (`Look.needs`), and an item that cannot fill the claim is not printed in it:
   the look is refused with `because: "unmet"`, `missing` names the field, and
   the next look that *can* carry the item prints. Nothing here enumerates the
   kinds: a plugin or a recipe declares the fields it fills by filling them, and
   `fields_of` reads that payload. So a Spotify track is never a story, a
   recipe's headline-only item is never an article, and a new plugin needs no
   entry in this file.
3. A block too narrow for its look narrows along `narrower`, never wider.
4. A role rule comes first: a lead is a story, and an authored rail is never a
   tile. A span cannot buy a block a look its role forbids. A role cannot buy a
   look the material cannot carry either — it narrows like any other claim.

A refusal is a gradient, not a cliff: a track whose cover art has not arrived
prints as a row today and as a tile when it does, and `because` says which.

**T1 note.** Nothing calls `resolve_look` yet: the walk still resolves a role
with `measure.role_of`, and the new looks print nothing until TASK-DK0093
supplies their measures and components. The table and the resolution are
declared here, tested here, and adopted by the walk in T3, so this task changes
no composed byte.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from app.composition.capability import eligible, unmet
from app.composition.capability import subject as name_subject
from app.composition.look_catalogue import (
    DEFAULT_LOOKS,
    FALLBACK_LOOK,
    LOOK_NAMES,
    LOOKS,
    ONE_UNIT_FLOWS,
    Look,
)

Flow = Literal["columns", "stack", "grid", "grouped"]
ChosenBy = Literal["reader", "automatic", "type_default"]
Because = Literal["too_narrow", "role", "unmet"]

# A lead prints as a story whatever the span; an authored rail never prints as
# a three-across tile grid (design §7, lesson 120b6cb4).
LEAD_ROLE = "lead"
RAIL_ROLES = ("brief", "rail")

# A layout written before looks still names one: its authored style is the look
# the composer printed then, so a legacy paper composes unchanged. `compact` is
# the brief list the paper already had.
STYLE_LOOKS: Mapping[str, str] = {
    "lead": "story",
    "story": "story",
    "brief": "brief",
    "rail": "brief",
    "compact": "brief",
    "panel": "tile",
}

# A media panel is a tile by its own form: the block groups pictures.
MEDIA_LOOK = "tile"


@dataclass(frozen=True, slots=True)
class Resolution:
    """What a block resolved to, and who or what decided it.

    `because` names the rule that decided the printed look, and `missing` the
    fields that rule wanted: `("body",)` says the item had a headline and no
    text to set. They travel together, so a refusal names what it lacked
    instead of only saying that something did not fit (`missing` is empty for
    `too_narrow` and `role`, which are facts about the block, not the item).
    `carries` is the other half of the sentence — what the items have — and is
    empty when the caller did not say (see `unmet`).
    """

    look: str
    chosen_by: ChosenBy
    adjusted_from: str | None = None
    because: Because | None = None
    missing: tuple[str, ...] = ()
    carries: tuple[str, ...] = ()
    #: The candidate the capability check refused — the look whose `needs` the subject did not
    #: carry — so a refusal names the decision it was taken under. `look`, `missing` and `carries`
    #: then describe that candidate and not a neighbour's lack (ADR-0078, TASK-DK0266).
    refused: str | None = None
    #: Who was checked: `{"scope", "block", "item"}`. A block-level refusal names the item that took
    #: the look from the block, so a placement never claims its neighbour's lack.
    subject: Mapping[str, object] | None = None

    @property
    def refusal(self) -> dict[str, object] | None:
        """The refusal as a structured reason, or `None` when nothing was refused.

        `{"kind": "device", "code": "look.unmet", "params": {look, missing, has}}`
        — `wanted`/`lacked` in the shape the archetype refusal already uses, so
        a report can print *wanted story, lacking body; had title, image*
        (`AGENTS.md`: a reason is `{kind, code, params}`, never prose).
        """
        if self.because != "unmet" or self.adjusted_from is None:
            return None
        checked = self.refused or self.adjusted_from
        return {
            "kind": "device",
            "code": "look.unmet",
            "params": {
                # What the block asked for, what the role made of it, and which candidate was
                # checked. The three are separate facts, so a reader can re-derive the decision
                # instead of reading a refusal about the wrong candidate.
                "requested": self.adjusted_from,
                "look": checked,
                "adjusted_from": self.adjusted_from,
                "missing": list(self.missing),
                "has": list(self.carries),
                "subject": self.subject,
            },
        }


def _checked(
    named: tuple[str, Sequence[object], bool] | None, refused: str | None
) -> Mapping[str, object] | None:
    """Who was checked, when the caller said: the block, and the item behind its refusal."""
    if named is None or refused is None or refused not in LOOKS:
        return None
    key, items, one_unit = named
    return name_subject(key, items, LOOKS[refused].needs, one_unit=one_unit)  # type: ignore[arg-type]


def default_look(item_types: Sequence[str]) -> str:
    """The block's type default: its first selected type's, else a brief."""
    if not item_types:
        return FALLBACK_LOOK
    return DEFAULT_LOOKS.get(item_types[0], FALLBACK_LOOK)


def default_by_role(style: str | None) -> str | None:
    """The look a role pins, or `None` when the role is loose."""
    if style == LEAD_ROLE:
        return "story"
    return None


def resolve_look(
    span: int,
    item_types: Sequence[str],
    *,
    look: str | None = None,
    automatic: str | None = None,
    style: str | None = None,
    media: str | None = None,
    fields: frozenset[str] | None = None,
    named: tuple[str, Sequence[object], bool] | None = None,
) -> Resolution:
    """Resolve one block to one look (design §7). Never wider, never forbidden.

    An unknown name (a hand-written layout, a removed look) is ignored rather
    than raised, so a stale edition still prints. A layout with no look key
    keeps the look its authored style (or its media panel) already named, so an
    older paper composes exactly as it did.

    `named` is `(block key, items, one_unit)`: who the decision is about, so a refusal names
    the block and the item that took the look from it (TASK-DK0266). `fields` is what the block's
    items can carry (`block_fields`), consulted **before** the span: a look the material cannot
    fill is refused whatever room the page gives it, and the walk then narrows to the next look
    that can carry the item rather than jumping to the fallback. `None` means
    the caller has not seen the material, and then nothing is refused: an
    unknown is not an accusation.
    """
    if look is not None and look in LOOKS:
        wanted, chosen_by = look, "reader"
    elif look == "auto" and automatic is not None and automatic in LOOKS:
        wanted, chosen_by = automatic, "automatic"
    elif media is not None:
        wanted, chosen_by = MEDIA_LOOK, "type_default"
    elif style is not None and style in STYLE_LOOKS:
        wanted, chosen_by = STYLE_LOOKS[style], "type_default"
    else:
        wanted, chosen_by = default_look(item_types), "type_default"

    # A role pins the look a block prints at: a lead is a story and an authored
    # rail is never a tile (lesson 120b6cb4). It beats the reader's choice and
    # the span, and only the material can still refuse it — a role cannot buy a
    # look the item cannot carry either.
    adjusted_from: str | None = None
    because: Because | None = None
    pinned = default_by_role(style)
    if pinned is not None and wanted != pinned:
        adjusted_from, because = wanted, "role"
        wanted = pinned

    carried = tuple(sorted(fields)) if fields is not None else ()
    resolved, missing = wanted, ()
    refused: str | None = None
    while True:
        entry = LOOKS.get(resolved)
        if entry is None:
            # Nothing in the catalogue: fall back to the narrowest look, so a
            # block is never left without one.
            return Resolution(
                look=FALLBACK_LOOK,
                chosen_by=chosen_by,
                adjusted_from=adjusted_from or wanted,
                because=because or "too_narrow",
                missing=missing,
                carries=carried,
                refused=refused,
                subject=_checked(named, refused),
            )
        lacking = unmet(entry.needs, fields)
        if lacking and refused is None:
            # The candidate that was actually checked and refused, with its own lack: a later step
            # that narrows only for space must not overwrite this sentence.
            refused = resolved
            missing = tuple(sorted(lacking))
        if lacking:
            reason: Because = "unmet"
        elif span < entry.min_span:
            reason = "too_narrow"
        elif style in RAIL_ROLES and resolved == "tile":
            reason = "role"
        else:
            return Resolution(
                look=resolved,
                chosen_by=chosen_by,
                adjusted_from=adjusted_from,
                because=because,
                missing=missing,
                carries=carried,
                refused=refused,
                subject=_checked(named, refused),
            )
        adjusted_from = adjusted_from or wanted
        # The last rule that moved the choice decides the printed look, so
        # `because` names it; `missing` gathers the fields every step of the walk
        # went without, so a story that narrowed for space and then for want of a
        # body still names the body (the narrower looks ask for fewer fields).
        because = reason
        missing = missing or tuple(sorted(lacking))
        if entry.narrower is None:
            return Resolution(
                look=resolved,
                chosen_by=chosen_by,
                adjusted_from=adjusted_from,
                because=because,
                missing=missing,
                carries=carried,
                refused=refused,
                subject=_checked(named, refused),
            )
        resolved = entry.narrower


# `eligible` and `unmet` are re-exported rather than restated: a caller that has
# a look and an item's fields asks this module both questions at once.
__all__ = [
    "DEFAULT_LOOKS",
    "FALLBACK_LOOK",
    "LOOKS",
    "LOOK_NAMES",
    "ONE_UNIT_FLOWS",
    "Look",
    "Resolution",
    "default_by_role",
    "default_look",
    "eligible",
    "resolve_look",
    "unmet",
]
