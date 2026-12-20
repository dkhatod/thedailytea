"""Each adapter keeps what its source states as typed shape facts (decision 22).

Red first (Facts-keep, r11): the adapters drop these values today. Payload keys
are the plugin's; facts are the engine's. A drifted type states no fact and never
raises.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.facts import build_facts
from app.curated.facts.adapter_types import StoredVersion
from app.curated.facts.words import count_words


def version(
    plugin: str, payload: dict, *, title: str = "T", kind: str = "article"
) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="s1",
        plugin_id=plugin,
        type=kind,
        payload={"author": "A Writer", **payload},
        title=title,
        url="https://example.test/a",
        published_at=datetime(2026, 11, 16, 12, 0, tzinfo=UTC),
        outlet="AniList dhawk",
    )


# --- AniList: the ranking the source returned ------------------------------------------


def test_anilist_trending_keeps_its_fetch_order_as_a_ranking() -> None:
    facts = build_facts(
        version(
            "anilist",
            {
                "title": "A manga",
                "url": "https://anilist.co/manga/1",
                "shape": "ranking",
                "ordinal": 3,
                "of": 25,
            },
        )
    )
    assert facts.shape == "ranking"
    assert (facts.ordinal, facts.of) == (3, 25)


def test_a_card_with_nothing_aired_is_a_listing() -> None:
    """ADR-0110 §3: the adapter states the shape of a card with nothing aired.

    Restated from "stays a story" (gate 23): ADR-0110 §3 landed after this test and
    made the adapter's own word the shape — a show card with no episode and no stated
    ranking is a listing, so `facts/build.py::_length` states no reading minutes for it.
    """
    facts = build_facts(
        version("anilist", {"title": "A manga", "url": "https://anilist.co/manga/1"})
    )
    assert facts.shape == "listing" and facts.ordinal is None
    assert facts.length is None, "a listing is not a piece to read (ADR-0110 §3)"


def test_an_ordinal_of_the_wrong_type_states_no_ordinal() -> None:
    facts = build_facts(
        version(
            "anilist",
            {
                "title": "A manga",
                "url": "https://anilist.co/manga/1",
                "shape": "ranking",
                "ordinal": "3",
            },
        )
    )
    # A ranking without an ordinal is no ranking, and the card's own fallback then applies:
    # nothing aired is a listing (ADR-0110 §3). The drifted type states no ordinal.
    assert facts.shape == "listing" and facts.ordinal is None


# --- YouTube: the values the Data form will print ---------------------------------------


def test_youtube_keeps_its_stated_stats_as_two_metrics() -> None:
    facts = build_facts(
        version(
            "youtube",
            {
                "title": "A video",
                "video": {
                    "duration_s": 99,
                    "stats": {
                        "views": 4205,
                        "likes": 168,
                        "comments": None,
                        "as_of": "2026-11-16T16:10:59+00:00",
                    },
                },
            },
            kind="video",
        )
    )
    kept = {(metric.metric, metric.value, metric.unit) for metric in facts.metrics}
    assert ("views", 4205, "views") in kept
    assert ("likes", 168, "likes") in kept
    held = datetime(2026, 11, 16, 16, 10, 59, tzinfo=UTC)
    assert all(metric.as_of == held for metric in facts.metrics)
    assert all(metric.metric != "comments" for metric in facts.metrics)


def test_a_stat_with_no_date_or_wrong_type_states_no_metric() -> None:
    facts = build_facts(
        version(
            "youtube",
            {
                "title": "A video",
                "video": {"stats": {"views": "4205", "likes": 168, "as_of": None}},
            },
            kind="video",
        )
    )
    assert facts.metrics == []


# --- web_recipe: the method the generic adapter dropped --------------------------------


def test_recipe_steps_are_ordered_facts_and_print_as_one_list() -> None:
    facts = build_facts(
        version(
            "web_recipe",
            {
                "title": "A loaf",
                "shape": "procedure",
                "steps": ["Heat the oven.", "200 g flour, sifted", "Bake for 40 min."],
                "ingredients": ["200 g flour", "a pinch of salt"],
                "tools": ["loaf tin"],
                "yield": "1 loaf",
                "total_time": "1 hr 30 min",
            },
        )
    )
    assert facts.shape == "procedure"
    assert [step.text for step in facts.steps] == [
        "Heat the oven.",
        "200 g flour, sifted",
        "Bake for 40 min.",
    ]
    paired = facts.steps[1].quantity
    assert paired is not None and (paired.value, paired.unit) == (200, "g")
    assert facts.steps[0].quantity is None
    assert facts.ingredients[0].quantity is not None
    assert facts.tools == ["loaf tin"]
    assert facts.makes is not None and (facts.makes.value, facts.makes.unit) == (1, "loaf")
    assert facts.duration_s == 5400
    printed = [block for block in facts.body if block.kind == "list"]
    assert printed and printed[0].items == [step.text for step in facts.steps]


def test_a_recipe_steps_list_states_its_words_and_extent() -> None:
    """Steps the source states are printed words: the block and its extent say so."""
    facts = build_facts(
        version(
            "web_recipe",
            {"title": "A loaf", "shape": "procedure", "steps": ["Heat the oven.", "Bake it."]},
        )
    )
    printed = [block for block in facts.body if block.kind == "list"]
    assert printed
    assert printed[0].words == count_words(printed[0].text, printed[0].items)
    assert facts.text_extent == "full"


def test_a_recipe_with_one_step_states_no_procedure() -> None:
    facts = build_facts(
        version(
            "web_recipe",
            {"title": "A tip", "shape": "procedure", "steps": ["Just do it."]},
        )
    )
    assert facts.shape == "story" and facts.steps == []


def test_recipe_values_of_the_wrong_type_are_absent_facts() -> None:
    facts = build_facts(
        version(
            "web_recipe",
            {
                "title": "A tip",
                "steps": "not a list",
                "ingredients": [1, 2],
                "yield": "serves some",
                "total_time": "soon",
            },
        )
    )
    assert facts.steps == [] and facts.ingredients == []
    assert facts.makes is None and facts.duration_s is None
