"""A page answers what is on it: repeated blocks and the fields inside one.

The fixtures are two real listing pages, trimmed, not invented markup: a table-era
site whose headlines sit beside the blurb container, and a card grid whose
articles carry everything inside them.
"""

from __future__ import annotations

import pathlib

import pytest

from app.fetch.scrape import read_document, resolve_document
from app.services.recipe_outline import field_picks, item_candidates
from thedailytea_sdk.recipe import recipe_from_config
from thedailytea_sdk.sdk import ScrapeRecipe, TypedFailure

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "recipes"


def _page(name: str):
    return FIXTURES / f"{name}-listing.html"


def _document(name: str):
    html = _page(name).read_text()
    return read_document(html, url=f"https://{name}.example/list"), html


def test_a_repeated_container_is_found_by_its_element_name() -> None:
    document, _html = _document("ars")
    candidates = item_candidates(document)
    assert candidates, "a card grid has a repeated block"
    best = candidates[0]
    assert best.selector == "article"
    assert best.count == 6
    assert "New Democratic Congress" in best.sample


def test_a_table_era_page_is_found_by_its_class() -> None:
    document, _html = _document("lwn")
    best = item_candidates(document)[0]
    assert best.selector == "div.BlurbListing"
    assert best.count >= 3


def test_the_menu_and_footer_are_never_offered_as_stories() -> None:
    for name in ("ars", "lwn"):
        document, _html = _document(name)
        offered = [candidate.selector for candidate in item_candidates(document)]
        assert offered
        assert not [selector for selector in offered if selector in {"li", "ul", "a"}]


def test_one_list_is_offered_once() -> None:
    document, _html = _document("ars")
    samples = [candidate.sample for candidate in item_candidates(document)]
    assert len(samples) == len(set(samples))


def test_every_suggestion_says_why_it_is_offered() -> None:
    document, _html = _document("ars")
    for candidate in item_candidates(document):
        assert candidate.reason["code"] == "repeated_blocks"
        assert candidate.reason["params"]["count"] == candidate.count
    picks = field_picks(document, "article")
    for rows in picks.values():
        for pick in rows:
            assert pick.reason["code"] == "role_match"
            assert pick.reason["params"]["matched"] == pick.matched


def test_the_fields_of_one_story_are_offered_with_the_values_they_read() -> None:
    document, _html = _document("ars")
    picks = field_picks(document, "article")
    assert {"title", "url", "body", "published_at", "image"} <= set(picks)
    for key in ("title", "url", "body"):
        best = picks[key][0]
        assert best.matched == best.sampled == 6
        assert best.sample, f"{key} shows the value it would read"
    assert picks["url"][0].attr == "href"
    assert picks["image"][0].attr == "src"
    assert picks["body"][0].html is True


def test_a_suggestion_reads_what_the_real_recipe_would_read() -> None:
    """The outside judge: the scraper, not the suggestion, decides."""
    document, html = _document("ars")
    picks = field_picks(document, "article")
    fields = {
        "title": {"selector": picks["title"][0].selector},
        "url": {"selector": picks["url"][0].selector, "attr": "href"},
        "body": {"selector": picks["body"][0].selector, "html": True},
        "published_at": {
            "selector": picks["published_at"][0].selector,
            "attr": "datetime",
            "required": False,
        },
    }
    recipe = recipe_from_config(
        {"url": "https://arstechnica.example/", "items": "article", "fields": fields, "limit": 6}
    )
    assert isinstance(recipe, ScrapeRecipe), recipe
    resolved = resolve_document(
        document, url="https://arstechnica.example/", status=200, recipe=recipe
    )
    assert len(resolved.items) == 6
    for item in resolved.items:
        assert item.fields["title"]
        assert item.fields["url"].startswith("http")
        assert item.fields["published_at"]
    assert html


def test_a_broken_item_selector_yields_no_suggestions() -> None:
    document, _html = _document("ars")
    assert field_picks(document, "article[") == {}
    assert field_picks(document, "aside.sidebar") == {}


@pytest.mark.parametrize("name", ["ars", "lwn"])
def test_measuring_a_real_page_is_fast(name: str) -> None:
    document, _html = _document(name)
    import time

    started = time.perf_counter()
    item_candidates(document)
    elapsed_ms = (time.perf_counter() - started) * 1000
    # The desk answers on every keystroke; the inventory must not be the cost.
    assert elapsed_ms < 250, f"{name} inventory took {elapsed_ms:.0f}ms"


def test_a_page_with_no_repeats_offers_nothing() -> None:
    document = read_document(
        "<html><body><article><h2><a href='/one'>Only one</a></h2>"
        "<p>A single story, once.</p></article></body></html>",
        url="https://one.example/",
    )
    assert item_candidates(document) == []


def test_a_menu_of_labels_is_never_offered_as_a_story_list() -> None:
    """The Verge genie menu: 29 items, a label each, no headline, no paragraph."""
    labels = "".join(
        f'<li class="q0eggf4"><a href="/{index}">Section {index}</a></li>' for index in range(29)
    )
    document = read_document(
        f'<html><body><div class="body"><ul class="menu">{labels}</ul></div></body></html>',
        url="https://example.com/",
    )
    assert item_candidates(document) == []


def test_a_selector_built_on_a_generated_class_says_it_is_fragile() -> None:
    """The Verge names its blocks `q0eggf4`; the next deploy renames them."""
    cards = "".join(
        '<div class="card"><h2>A headline long enough to read, number '
        f'{index}</h2><a href="/story-{index}">Read</a>'
        '<span class="tag">Analysis</span>'
        '<span class="byline-q1abc2">Ada Lovelace</span></div>'
        for index in range(5)
    )
    document = read_document(
        f'<html><body><main class="q0eggf4">{cards}</main></body></html>',
        url="https://example.com/",
    )
    picks = field_picks(document, "div.card")
    assert picks["author"][0].fragile is True
    assert picks["title"][0].fragile is False
    assert picks["author"][0].sample == "Ada Lovelace"


def test_an_unusable_recipe_is_a_typed_failure() -> None:
    assert isinstance(recipe_from_config({"url": "not a url"}), TypedFailure)
