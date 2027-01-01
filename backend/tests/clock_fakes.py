"""Test presses: clocks that return fixed or stepped UTC instants."""

from __future__ import annotations

from datetime import datetime


class FixedClock:
    """A test press clock frozen on one aware UTC instant."""

    def __init__(self, instant: datetime) -> None:
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


class SteppingClock:
    """A test press clock returning each instant in order, then repeating the last."""

    def __init__(self, *instants: datetime) -> None:
        if not instants:
            raise ValueError("SteppingClock needs at least one instant")
        self._instants = list(instants)
        self._index = 0

    def now(self) -> datetime:
        instant = self._instants[min(self._index, len(self._instants) - 1)]
        self._index += 1
        return instant
