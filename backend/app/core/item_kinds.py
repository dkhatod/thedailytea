"""The item-kind vocabulary, in one place.

A kind word in a selector means "an item of this kind", not "a source that
carries this word". Source-side kind seeding (`services.source_tags`) reads the
vocabulary from here, so a word seeded and a word recognised cannot drift apart.

The set is listed here and pinned by `tests/test_dk0164_kind_vocabulary.py` to
every installed plugin's kinds and to the curated contracts' `DEFAULT_ASPECT`
vocabulary.
"""

from __future__ import annotations

KIND_WORDS = frozenset(
    {
        "album",
        "anime_episode",
        "article",
        "audio",
        "event",
        "newsletter",
        "photo",
        "podcast",
        "release",
        "status_event",
        "track",
        "video",
    }
)

__all__ = ["KIND_WORDS"]
