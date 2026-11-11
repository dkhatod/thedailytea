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

Flow = Literal["columns", "stack", "grid", "grouped"]

#: The flows that draw a block's items as one unit each, so the block takes a
#: look only if every item can carry it (`capability.look_fields`).
ONE_UNIT_FLOWS = frozenset({"grid", "grouped"})
ChosenBy = Literal["reader", "automatic", "type_default"]
Because = Literal["too_narrow", "role", "unmet"]


@dataclass(frozen=True, slots=True)
class Look:
    """One entry of the catalogue: the rules the composer and the page share."""

    name: str
    min_span: int
    max_span: int
    needs: frozenset[str]
    flow: Flow
    unit: str
    narrower: str | None

    @property
    def one_unit(self) -> bool:
        """Whether the block draws each item as one indivisible unit.

        A grid draws cells at one aspect and a grouped look draws day groups, so
        the material must carry the look for *every* item. A stack or a column
        flow places each item on its own rows, so an item may narrow on its own.
        """
        return self.flow in ONE_UNIT_FLOWS


LOOKS: Mapping[str, Look] = {
    "story": Look(
        name="story",
        min_span=6,
        max_span=12,
        # A story sets a body in columns: a headline with air under it is the
        # defect this field exists to refuse, not a story.
        needs=frozenset({"title", "body"}),
        flow="columns",
        unit="story",
        narrower="brief",
    ),
    "brief": Look(
        name="brief",
        min_span=4,
        max_span=12,
        # A brief is a headline and a clipped body (page-contract §4): the same
        # claim as a story, held to fewer rows.
        needs=frozenset({"title", "body"}),
        flow="stack",
        unit="brief",
        narrower="line",
    ),
    "line": Look(
        name="line",
        min_span=4,
        max_span=12,
        needs=frozenset({"title"}),
        flow="stack",
        unit="line",
        narrower=None,
    ),
    "row": Look(
        name="row",
        min_span=4,
        max_span=12,
        needs=frozenset({"title"}),
        flow="stack",
        unit="row",
        narrower="line",
    ),
    "tile": Look(
        name="tile",
        min_span=4,
        max_span=12,
        needs=frozenset({"art"}),
        flow="grid",
        unit="tile",
        narrower="row",
    ),
    "agenda": Look(
        name="agenda",
        min_span=4,
        max_span=12,
        needs=frozenset({"when"}),
        flow="grouped",
        unit="agenda",
        narrower="row",
    ),
    # A contents line names a story the paper prints later (ADR-0045). It draws
    # as headlines and charges the pointer's headline rows, so it reuses the
    # `line` page-contract unit rather than adding a second bound.
    "contents": Look(
        name="contents",
        min_span=4,
        max_span=12,
        needs=frozenset({"title"}),
        flow="stack",
        unit="line",
        narrower="line",
    ),
}

#: Every name a layout may hold: Automatic plus a catalogue entry.
LOOK_NAMES = frozenset(LOOKS) | {"auto"}

# The default look per item type (design §6). A type absent here prints as a
# brief, which is what an unknown plugin type gets.
DEFAULT_LOOKS: Mapping[str, str] = {
    "article": "story",
    "newsletter": "story",
    "track": "tile",
    "album": "tile",
    "podcast": "row",
    "audio": "row",
    "video": "tile",
    "anime_episode": "tile",
    "event": "agenda",
    "release": "line",
    "status_event": "line",
    "photo": "tile",
}
FALLBACK_LOOK = "brief"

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
        return {
            "kind": "device",
            "code": "look.unmet",
            "params": {
                "look": self.adjusted_from,
                "missing": list(self.missing),
                "has": list(self.carries),
            },
        }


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
) -> Resolution:
    """Resolve one block to one look (design §7). Never wider, never forbidden.

    An unknown name (a hand-written layout, a removed look) is ignored rather
    than raised, so a stale edition still prints. A layout with no look key
    keeps the look its authored style (or its media panel) already named, so an
    older paper composes exactly as it did.

    `fields` is what the block's items can carry (`block_fields`), and it is
    consulted **before** the span: a look the material cannot fill is refused
    whatever room the page gives it, and the walk then narrows to the next look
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
            )
        lacking = unmet(entry.needs, fields)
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
            )
        adjusted_from = adjusted_from or wanted
        # The last rule that moved the choice decides the printed look, so
        # `because` names it; `missing` gathers the fields every step of the walk
        # went without, so a story that narrowed for space and then for want of a
        # body still names the body (the narrower looks ask for fewer fields).
        because = reason
        missing = tuple(sorted(set(missing) | set(lacking)))
        if entry.narrower is None:
            return Resolution(
                look=resolved,
                chosen_by=chosen_by,
                adjusted_from=adjusted_from,
                because=because,
                missing=missing,
                carries=carried,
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
