"""The reader's settings as a value (ADR-0014, docs/reader-rebuild-design.md (Persistence)).

Lives in `core` because three layers need the same five fields and none of them
may import the others: the repository reads and writes it, the service is the
only door the routes use, and the schema puts it on the wire.

The defaults are the first-visit view: paper pace, two pages, the composer's own
body size, a sliding turn, and motion that follows the system.
"""

from __future__ import annotations

from dataclasses import dataclass

# The closed sets ADR-0014 fixes. The API narrows them with Literals and the
# database repeats them as CHECKs, so a value outside them cannot be stored by
# any path.
PACES = ("paper", "magazine")
TURNS = ("none", "slide")
MOTIONS = ("auto", "reduce")
MIN_TEXT_SIZE = 14.0
MAX_TEXT_SIZE = 26.0
DEFAULT_TEXT_SIZE = 17.0


@dataclass(frozen=True)
class ReaderPrefs:
    """One reader's view of the paper."""

    pace: str
    pages: int
    text_size_px: float
    turn: str
    motion: str


DEFAULT_PREFS = ReaderPrefs(
    pace="paper",
    pages=2,
    text_size_px=DEFAULT_TEXT_SIZE,
    turn="slide",
    motion="auto",
)
