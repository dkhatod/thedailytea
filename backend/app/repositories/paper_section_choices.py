"""A paper section's stored choice row."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeskChoice:
    desk_id: str
    room: str
    hidden: bool
    position: int | None
    name: str | None = None
    parent_desk_id: str | None = None
    cloth: str | None = None


DeskChoices = list[DeskChoice]
