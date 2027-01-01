"""Reader-owned section choices and their editor synthesis."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.style import Style
from app.curated.editor.ledger import ROOM_WEIGHTS
from app.repositories.profile_desks import DeskChoice

ROOMS = tuple(ROOM_WEIGHTS)

READER_DESK_ID = re.compile(r"reader_[a-z0-9][a-z0-9_]*")
_CLOTH = re.compile(r"#[0-9a-f]{6}|[a-z][a-z0-9_-]{0,31}")


@dataclass(frozen=True)
class EditorChoices:
    """What the editor reads: opens, rooms, hides and positions, in the engine's own shapes."""

    rooms: dict[str, str] = field(default_factory=dict)
    hidden: frozenset[str] = frozenset()
    order: dict[str, int] = field(default_factory=dict)
    reader_desks: tuple[DeskRecord, ...] = ()


def editor_choices(choices: Iterable[DeskChoice], style: Style | None = None) -> EditorChoices:
    """Rooms open desks (opt-in ones too), hides leave them out, positions order them."""
    rooms: dict[str, str] = {}
    hidden: set[str] = set()
    order: dict[str, int] = {}
    collected = list(choices)
    for choice in collected:
        if choice.hidden:
            hidden.add(choice.desk_id)
        else:
            rooms[choice.desk_id] = choice.room
        if choice.position is not None:
            order[choice.desk_id] = choice.position
    reader_desks: tuple[DeskRecord, ...] = ()
    if style is not None:
        style_by_id = {row.id: row for row in style.desks}
        readers = {c.desk_id: c for c in collected if c.desk_id not in style_by_id}
        records: list[DeskRecord] = []
        for choice in collected:
            if choice.desk_id in style_by_id or not choice.name:
                continue
            ancestor = None
            seen: set[str] = set()
            parent = choice.parent_desk_id
            while parent is not None and parent not in seen:
                seen.add(parent)
                if parent in style_by_id:
                    ancestor = style_by_id[parent]
                    break
                parent_choice = readers.get(parent)
                parent = parent_choice.parent_desk_id if parent_choice else None
            if ancestor is None:
                continue
            records.append(
                ancestor.model_copy(
                    update={
                        "id": choice.desk_id,
                        "name": choice.name,
                        "claim": (),
                        "parent": choice.parent_desk_id,
                        "position": (choice.position + 1)
                        if choice.position is not None
                        else ancestor.position,
                        "hidden": False,
                        "fallback": False,
                        "priority": 0,
                    }
                )
            )
        reader_desks = tuple(records)
    return EditorChoices(rooms, frozenset(hidden), order, reader_desks)


def validate(choices: Iterable[DeskChoice], style: Style) -> list[DeskChoice]:
    """Refuse a choice the style cannot honour, naming the fix; never repair it silently."""
    known = {row.id: row for row in style.desks}
    kept: list[DeskChoice] = []
    for choice in choices:
        row = known.get(choice.desk_id)
        if choice.room not in ROOMS:
            raise ValueError(f"room {choice.room!r} is not one of {', '.join(ROOMS)}")
        if choice.cloth is not None and not _CLOTH.fullmatch(choice.cloth):
            raise ValueError(
                f"cloth {choice.cloth!r} is not a named cloth or a #rrggbb colour;"
                " Fix: pick a cloth"
            )
        if row is not None:
            if choice.name is not None or choice.parent_desk_id is not None:
                raise ValueError(
                    f"{row.name} is a style section; Fix: only room, order, hide"
                    " and cloth may be stated for it"
                )
            if row.fallback and choice.hidden:
                raise ValueError(
                    f"{row.name} is where the rest of the paper goes and cannot be hidden"
                )
        else:
            if not READER_DESK_ID.fullmatch(choice.desk_id):
                raise ValueError(
                    f"unknown section {choice.desk_id!r}; Fix: name a style desk"
                    " or a reader section (reader_...)"
                )
            name = (choice.name or "").strip()
            if not name or len(name) > 64:
                raise ValueError(
                    f"reader section {choice.desk_id!r} needs a name of 1-64 characters;"
                    " Fix: name the section"
                )
            if not choice.parent_desk_id:
                raise ValueError(
                    f"reader section {choice.desk_id!r} needs a parent section;"
                    " Fix: name the section it sits under"
                )
        kept.append(choice)
    if len({choice.desk_id for choice in kept}) != len(kept):
        raise ValueError("a section is named twice")
    by_id = {choice.desk_id: choice for choice in kept}
    for choice in kept:
        if choice.desk_id in known:
            continue
        parent = choice.parent_desk_id
        seen = {choice.desk_id}
        while parent is not None:
            if parent in seen:
                raise ValueError(
                    f"section {choice.desk_id!r} would sit under itself;"
                    " Fix: choose a different parent"
                )
            parent_choice = by_id.get(parent)
            if parent_choice is None:
                raise ValueError(
                    f"parent section {parent!r} is not part of this paper's choices;"
                    " Fix: state the parent section in the same update"
                )
            seen.add(parent)
            if parent in known:
                break
            parent = parent_choice.parent_desk_id
    return kept
