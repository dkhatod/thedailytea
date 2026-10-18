"""The reader's saved settings (ADR-0014, docs/reader-design.md §9).

Scoped by `user_id` like every repository. There is no id in the URL: the row is
the reader, so `get` cannot return someone else's settings and `save` cannot
write to them. Reading before saving is not an error — a reader who has never
opened the settings still has a paper, so `get` answers with the defaults and
creates no row.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text

from app.repositories.base import BaseRepository

# One literal per statement, never adjacent literals: an implicit concatenation
# reads as string building to a linter, and the parameters are the only thing
# built into these queries.
_SELECT_SQL = """
    SELECT pace, pages, text_size_px, turn, motion
    FROM reader_prefs
    WHERE user_id = :user_id
"""

_SAVE_SQL = """
    INSERT INTO reader_prefs (user_id, pace, pages, text_size_px, turn, motion)
    VALUES (:user_id, :pace, :pages, :text_size_px, :turn, :motion)
    ON CONFLICT (user_id) DO UPDATE SET
        pace = EXCLUDED.pace,
        pages = EXCLUDED.pages,
        text_size_px = EXCLUDED.text_size_px,
        turn = EXCLUDED.turn,
        motion = EXCLUDED.motion,
        updated_at = now()
"""


@dataclass(frozen=True)
class ReaderPrefs:
    """One reader's view of the paper. Values are the closed sets ADR-0014 fixes."""

    pace: str
    pages: int
    text_size_px: float
    turn: str
    motion: str


DEFAULT_PREFS = ReaderPrefs(pace="paper", pages=2, text_size_px=17.0, turn="slide", motion="auto")


class ReaderPrefsRepository(BaseRepository):
    async def get(self) -> ReaderPrefs:
        row = await self._session.execute(text(_SELECT_SQL), {"user_id": self._user_id})
        record = row.mappings().first()
        if record is None:
            return DEFAULT_PREFS
        return ReaderPrefs(
            pace=record["pace"],
            pages=int(record["pages"]),
            text_size_px=float(record["text_size_px"]),
            turn=record["turn"],
            motion=record["motion"],
        )

    async def save(self, prefs: ReaderPrefs) -> ReaderPrefs:
        """Replace the reader's settings. One row per user, by construction."""
        await self._session.execute(
            text(_SAVE_SQL),
            {
                "user_id": self._user_id,
                "pace": prefs.pace,
                "pages": prefs.pages,
                "text_size_px": prefs.text_size_px,
                "turn": prefs.turn,
                "motion": prefs.motion,
            },
        )
        return await self.get()
