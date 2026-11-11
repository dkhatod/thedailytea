"""The closed catalogue of looks, and how a block resolves to one.

A **look** is how the items of one block print (`docs/looks-and-arrangement-
design.md` §5; ADR-0039). This module is the single table of their names, spans,
flows and page-contract units. The frontend registry holds the same names, and
a parity test fails when the two drift (§14, T2).

Resolution is deterministic and tolerant, the way `blocks_of` is
(`docs/looks-and-arrangement-design.md` §7):

1. A reader's own choice wins. A legacy layout has no key, so it takes the
   type default; an `auto` block takes the arrangement's pick.
2. A block too narrow for its look narrows along `narrower`, never wider.
3. A role rule comes first: a lead is a story, and an authored rail is never a
   tile. A span cannot buy a block a look its role forbids.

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

Flow = Literal["columns", "stack", "grid", "grouped"]
ChosenBy = Literal["reader", "automatic", "type_default"]
Because = Literal["too_narrow", "role"]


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


LOOKS: Mapping[str, Look] = {
    "story": Look(
        name="story",
        min_span=6,
        max_span=12,
        needs=frozenset({"title"}),
        flow="columns",
        unit="story",
        narrower="brief",
    ),
    "brief": Look(
        name="brief",
        min_span=4,
        max_span=12,
        needs=frozenset({"title"}),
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

# The looks each type may print, as the design's "Allowed" column. Every type
# allows Headlines (`line`), so an intersection is never empty.
ALLOWED_LOOKS: Mapping[str, frozenset[str]] = {
    "article": frozenset({"story", "brief", "line"}),
    "newsletter": frozenset({"story", "brief", "line"}),
    "track": frozenset({"tile", "line"}),
    "album": frozenset({"tile", "line"}),
    "podcast": frozenset({"row", "tile", "line"}),
    "audio": frozenset({"row", "tile", "line"}),
    "video": frozenset({"tile", "row", "line"}),
    "anime_episode": frozenset({"tile", "row", "agenda", "line"}),
    "event": frozenset({"agenda", "row", "line"}),
    "release": frozenset({"line", "row"}),
    "status_event": frozenset({"line", "row"}),
    "photo": frozenset({"tile"}),
}
# An unknown plugin type: Briefs, Headlines, List (design §6).
GENERIC_ALLOWED = frozenset({"brief", "line", "row"})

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
    """What a block resolved to, and who or what decided it."""

    look: str
    chosen_by: ChosenBy
    adjusted_from: str | None = None
    because: Because | None = None


def allowed_looks(item_types: Sequence[str]) -> frozenset[str]:
    """The looks a block may use: the intersection over its item types."""
    # An unknown type gets Briefs, Headlines, List (design §6), and a contents
    # line, which needs only a title.
    if not item_types:
        return GENERIC_ALLOWED | {"contents"}
    allowed = set(ALLOWED_LOOKS.get(item_types[0], GENERIC_ALLOWED))
    for item_type in item_types[1:]:
        allowed &= ALLOWED_LOOKS.get(item_type, GENERIC_ALLOWED)
    # "Every type allows Headlines" is the design's promise; an intersection
    # that lost it would offer the reader nothing, so it is restored.
    allowed = frozenset(allowed) or frozenset({"line"})
    # A contents line needs only a title, which every type carries (ADR-0045).
    return allowed | {"contents"}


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
) -> Resolution:
    """Resolve one block to one look (design §7). Never wider, never forbidden.

    An unknown name (a hand-written layout, a removed look) is ignored rather
    than raised, so a stale edition still prints. A layout with no look key
    keeps the look its authored style (or its media panel) already named, so an
    older paper composes exactly as it did.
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

    pinned = default_by_role(style)
    if pinned is not None and wanted != pinned:
        return Resolution(look=pinned, chosen_by=chosen_by, adjusted_from=wanted, because="role")

    resolved, adjusted_from, because = wanted, None, None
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
            )
        if span < entry.min_span:
            reason: Because = "too_narrow"
        elif style in RAIL_ROLES and resolved == "tile":
            reason = "role"
        else:
            return Resolution(
                look=resolved, chosen_by=chosen_by, adjusted_from=adjusted_from, because=because
            )
        adjusted_from = adjusted_from or wanted
        because = because or reason
        if entry.narrower is None:
            return Resolution(
                look=resolved, chosen_by=chosen_by, adjusted_from=adjusted_from, because=because
            )
        resolved = entry.narrower


__all__ = [
    "ALLOWED_LOOKS",
    "DEFAULT_LOOKS",
    "FALLBACK_LOOK",
    "GENERIC_ALLOWED",
    "LOOKS",
    "LOOK_NAMES",
    "Look",
    "Resolution",
    "allowed_looks",
    "default_by_role",
    "default_look",
    "resolve_look",
]
