"""The live desk: read once, then answer without touching the network again.

The proof that matters is not that a probe returns items. It is that a probe
*reads nothing*: after a page is open, every later answer comes from the document
the worker already holds, and a token that is gone is a re-read rather than an
error the reader has to clear.
"""

from __future__ import annotations

import pathlib
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from app.services import recipe_desk, recipe_preview
from app.services.recipe_desk import RecipePageGone, inspect_page, probe_page
from app.services.recipe_tabs import PageTabs

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "recipes" / "ars-listing.html"
HTML = FIXTURE.read_text()

RECIPE = {
    "url": "https://arstechnica.example/",
    "items": "article",
    "fields": {
        "title": {"selector": "h2 a"},
        "url": {"selector": "h2 a", "attr": "href"},
        "body": {"selector": "p", "html": True, "required": False},
    },
}


def _client(handler: httpx.MockTransport) -> object:
    @asynccontextmanager
    async def build(**_: object) -> AsyncIterator[httpx.AsyncClient]:
        async with httpx.AsyncClient(transport=handler) as client:
            yield client

    return build


def _offline(request: httpx.Request) -> httpx.Response:  # pragma: no cover - a failure
    raise AssertionError(f"a probe must not fetch: {request.url}")


@pytest.fixture(autouse=True)
def no_tabs_between_tests(monkeypatch: pytest.MonkeyPatch) -> PageTabs:
    tabs = PageTabs()
    monkeypatch.setattr(recipe_desk, "TABS", tabs)
    return tabs


def _serving(monkeypatch: pytest.MonkeyPatch, *, status: int = 200) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text=HTML, request=request)

    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(handler)))


async def _opened(monkeypatch: pytest.MonkeyPatch) -> tuple[uuid.UUID, dict]:
    _serving(monkeypatch)
    reader = uuid.uuid4()
    page = await inspect_page(url="https://arstechnica.example/", mode="http", user_id=reader)
    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(_offline)))
    return reader, page


async def test_inspecting_a_page_holds_it_and_says_what_repeats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, page = await _opened(monkeypatch)
    assert page["live"] is True
    assert page["token"]
    assert page["mode"] == "http"
    assert page["bytes"] == len(HTML)
    assert page["items"][0]["selector"] == "article"
    assert page["items"][0]["count"] == 6
    assert reader is not None
    assert page["elapsed_ms"] >= 0


async def test_a_probe_answers_from_the_held_page_without_fetching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, page = await _opened(monkeypatch)
    result = probe_page(token=page["token"], recipe=RECIPE, user_id=reader)
    assert result["page_url"] == "https://arstechnica.example/"
    assert result["page_item_count"] == 6
    assert result["item_count"] == 6
    assert "New Democratic Congress" in result["items"][0]["title"]
    assert result["field_status"]["title"] == {"matched": 6, "total": 6}


async def test_the_same_page_answers_many_times(monkeypatch: pytest.MonkeyPatch) -> None:
    reader, page = await _opened(monkeypatch)
    headline = probe_page(token=page["token"], recipe=RECIPE, user_id=reader)
    again = probe_page(token=page["token"], recipe=RECIPE, user_id=reader)
    assert headline["field_status"] == again["field_status"]
    assert [item["url"] for item in headline["items"]] == [item["url"] for item in again["items"]]
    # A selector that reads nothing says so. The headline text on this page
    # lives inside its link, so `h2` on its own finds no title at all.
    h2_only = {
        **RECIPE,
        "fields": {"title": {"selector": "h2"}, "url": RECIPE["fields"]["url"]},
    }
    narrower = probe_page(token=page["token"], recipe=h2_only, user_id=reader)
    assert narrower["page_item_count"] == 0


async def test_a_missing_field_is_counted_rather_than_hidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, page = await _opened(monkeypatch)
    recipe = {
        **RECIPE,
        "fields": {**RECIPE["fields"], "author": {"selector": ".byline", "required": False}},
    }
    result = probe_page(token=page["token"], recipe=recipe, user_id=reader)
    assert result["field_status"]["author"] == {"matched": 0, "total": 6}


async def test_the_address_comes_from_the_open_page_not_from_the_recipe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, page = await _opened(monkeypatch)
    elsewhere = {**RECIPE, "url": "https://somewhere-else.example/"}
    result = probe_page(token=page["token"], recipe=elsewhere, user_id=reader)
    assert result["page_url"] == "https://arstechnica.example/"


async def test_another_reader_gets_a_re_read_not_a_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reader, page = await _opened(monkeypatch)
    with pytest.raises(RecipePageGone):
        probe_page(token=page["token"], recipe=RECIPE, user_id=uuid.uuid4())


async def test_an_expired_page_is_a_re_read(monkeypatch: pytest.MonkeyPatch) -> None:
    class Clock:
        now = 1000.0

        def __call__(self) -> float:
            return self.now

    clock = Clock()
    monkeypatch.setattr(recipe_desk, "TABS", PageTabs(ttl_s=60.0, clock=clock))
    _serving(monkeypatch)
    reader = uuid.uuid4()
    page = await inspect_page(url="https://arstechnica.example/", mode="http", user_id=reader)
    clock.now += 61.0
    with pytest.raises(RecipePageGone):
        probe_page(token=page["token"], recipe=RECIPE, user_id=reader)
    assert RecipePageGone.http_status == 410


async def test_asking_for_an_outline_costs_a_walk_and_is_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, page = await _opened(monkeypatch)
    plain = probe_page(token=page["token"], recipe=RECIPE, user_id=reader)
    assert plain["outline"] is None
    walked = probe_page(token=page["token"], recipe=RECIPE, user_id=reader, outline=True)
    assert walked["outline"] is not None
    assert walked["outline"]["items"][0]["selector"] == "article"
    assert "title" in walked["outline"]["fields"]


async def test_a_page_too_big_to_hold_still_previews(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_desk, "TABS", PageTabs(max_bytes=32))
    _serving(monkeypatch)
    page = await inspect_page(
        url="https://arstechnica.example/", mode="http", user_id=uuid.uuid4()
    )
    assert page["live"] is False
    assert page["token"] is None
    assert page["items"]


async def test_an_unreadable_page_is_one_error_the_reader_can_act_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        recipe_preview,
        "build_client",
        _client(httpx.MockTransport(lambda request: httpx.Response(404, request=request))),
    )
    with pytest.raises(recipe_preview.RecipePreviewError):
        await inspect_page(url="https://example.com/missing", mode="http", user_id=uuid.uuid4())


async def test_a_bad_address_never_reaches_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_preview, "build_client", _client(httpx.MockTransport(_offline)))
    with pytest.raises(recipe_preview.RecipePreviewError):
        await inspect_page(url="not an address", mode="http", user_id=uuid.uuid4())
