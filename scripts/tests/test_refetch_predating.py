"""The re-fetch writes a new version and asks only for the fields the rows name (G19).

The command's network half is the source's own answer, so what a test can hold is the half
that decides what the paper gets: which works a version names, which keys a new version
carries, and that a store that cannot be asked states no clock instead of guessing one.

Run from the worktree root:
    python3 -m unittest discover -s scripts/tests -p test_refetch_predating.py
"""

from __future__ import annotations

import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import curated_store  # pyrefly: ignore[missing-import]
import refetch_predating as refetch  # pyrefly: ignore[missing-import]

from app.curated.facts.predates import Stored


def _document() -> dict:
    """One AniList episode as the frozen night holds it: no `titles`, a stated address."""
    return {
        "name": "day-2026-11-30",
        "items": [
            {
                "item_id": "apothecary",
                "version_id": "v1",
                "plugin": "anilist",
                "title": "The Apothecary Diaries Season 3: Episode 9",
                "url": "https://anilist.co/anime/195516?episode=9",
                "payload": {
                    "title": "The Apothecary Diaries Season 3: Episode 9",
                    "summary": "Episode 9 aired Fri 27 Nov.",
                    "media_id": 195516,
                    "episode": 9,
                },
            }
        ],
    }


class RefetchTest(unittest.TestCase):
    def test_a_new_version_carries_only_the_keys_the_rows_name(self) -> None:
        """`titles` arrives; the cover colour does not, because no row asks for it."""
        document = _document()
        answer = {195516: {"titles": {"native": "薬屋のひとりごと 第3期"}, "color": "#aabbcc"}}
        self.assertEqual(refetch.restated(document, "anilist", answer, {"titles"}), 1)
        payload = document["items"][0]["payload"]
        self.assertEqual(payload["titles"]["native"], "薬屋のひとりごと 第3期")
        self.assertNotIn("color", payload)
        # Every word the frozen version held is still there.
        self.assertEqual(payload["summary"], "Episode 9 aired Fri 27 Nov.")

    def test_the_same_answer_writes_the_same_version_id(self) -> None:
        """A re-fetch is reproducible: the same source answer names the same new version."""
        first, second = _document(), _document()
        answer = {195516: {"titles": {"native": "薬屋のひとりごと 第3期"}}}
        refetch.restated(first, "anilist", answer, {"titles"})
        refetch.restated(second, "anilist", answer, {"titles"})
        self.assertEqual(first["items"][0]["version_id"], second["items"][0]["version_id"])
        self.assertNotEqual(first["items"][0]["version_id"], "v1")

    def test_a_version_that_states_the_field_again_is_not_written_twice(self) -> None:
        """A second run over an already re-fetched day writes nothing."""
        document = _document()
        answer = {195516: {"titles": {"native": "薬屋のひとりごと 第3期"}}}
        refetch.restated(document, "anilist", answer, {"titles"})
        self.assertEqual(refetch.restated(document, "anilist", answer, {"titles"}), 0)

    def test_a_work_is_named_by_the_address_the_version_states(self) -> None:
        """A version stored before the plugin wrote `media_id` still names its work."""
        older = Stored(
            plugin="anilist",
            item_id="a",
            version_id="v",
            fetched_at=datetime(2026, 11, 28, 19, 56, 44, tzinfo=UTC),
            payload={"url": "https://anilist.co/anime/195516?episode=9"},
        )
        self.assertEqual(refetch.media_ids([older], "anilist"), {195516})

    def test_a_store_that_cannot_be_asked_states_no_clock(self) -> None:
        """Unread and empty are different facts, and only one of them is true."""

        def refuse(*args: object, **kwargs: object) -> object:
            raise OSError("the store is away")

        self.assertIsNone(curated_store.clocks(["v1"], url="postgresql://x", connect=refuse))

    def test_the_store_answers_the_clock_per_version(self) -> None:
        class Cursor:
            def __enter__(self) -> Cursor:
                return self

            def __exit__(self, *exc: object) -> None:
                return None

            def execute(self, *args: object) -> None:
                return None

            def fetchall(self) -> list[tuple[str, datetime]]:
                return [("v1", datetime(2026, 11, 28, 19, 56, tzinfo=UTC))]

        class Connection:
            def __enter__(self) -> Connection:
                return self

            def __exit__(self, *exc: object) -> None:
                return None

            def cursor(self) -> Cursor:
                return Cursor()

        def connect(*args: object, **kwargs: object) -> Connection:
            return Connection()

        found = curated_store.clocks(["v1"], url="postgresql://x", connect=connect)
        self.assertEqual(found, {"v1": datetime(2026, 11, 28, 19, 56, tzinfo=UTC)})


if __name__ == "__main__":
    unittest.main()
