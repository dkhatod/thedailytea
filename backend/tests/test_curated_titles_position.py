"""F2 (23 November 2026): a title that names only a position prints with its series.

Split from `test_curated_facts.py` to keep that file inside its ceiling. The rule
lives in `facts.titles`; every surface reads `ItemFacts.title`.
"""

from __future__ import annotations

from app.curated.facts import build_facts
from app.curated.facts.titles import trim_title
from tests.test_curated_facts import anilist, version


def test_a_series_prefix_stays_when_the_rest_is_only_an_episode_number() -> None:
    """The owner: "Episode 7" does not identify an item; print "Frieren: Episode 7"."""
    assert trim_title("Frieren: Episode 5", series="Frieren") == ("Frieren: Episode 5", ())
    assert trim_title("Lantern: Part 2", series="Lantern") == ("Lantern: Part 2", ())


def test_a_series_prefix_still_goes_when_the_rest_names_the_item() -> None:
    title, edits = trim_title("Frieren: The journey north", series="Frieren")
    assert title == "The journey north"
    assert [(edit.kind, edit.text) for edit in edits] == [("series", "Frieren:")]


def test_an_anilist_episode_prints_its_series_and_its_number() -> None:
    facts = build_facts(version("anilist", anilist()))
    assert facts.title == "Frieren: Episode 5"
    assert facts.title_edits == []
