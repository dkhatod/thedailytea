"""The look catalogue: the rules the composer and the page both read.

Moved out of `looks.py` unchanged (TASK-DK0266: that file is at its ceiling). Data, not behaviour:
one entry per look, the default per item type, and the two flows that draw a block as one unit.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

Flow = Literal["columns", "stack", "grid", "grouped"]

#: The flows that draw a block's items as one unit each, so the block takes a look only if every
#: item can carry it (`capability.look_fields`).
ONE_UNIT_FLOWS = frozenset({"grid", "grouped"})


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
        # ADR-0078 §1: a tile is a picture *and* a caption. Without a title the cell has no
        # way to say what it shows, so the block narrows to a row (TASK-DK0266).
        needs=frozenset({"art", "title"}),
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
FALLBACK_LOOK = "brief"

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
