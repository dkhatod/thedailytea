"""The `google_news` plugin (ADR-0078). No real network.

The feeds are trimmed recordings of Google News RSS (`fixtures/google_news/`,
2026-11-29): a Technology topic and a top-stories feed, whose items carry a
cluster of related coverage, and a search, whose items do not.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

FIXTURES = Path(__file__).parent / "fixtures" / "google_news"
TOPIC = (FIXTURES / "topic.xml").read_bytes()
SEARCH = (FIXTURES / "search.xml").read_bytes()
TOP_STORIES = (FIXTURES / "top_stories.xml").read_bytes()
TOPIC_ID = "CAAqKggKIiRDQkFTRlFvSUwyMHZNRGRqTVhZU0JXVnVMVlZUR2dKVlV5Z0FQAQ"


class FakeGoogleNews:
    """Answers like news.google.com: a topic section redirects to its encoded id."""

    def __init__(self, document: bytes = SEARCH, answer: httpx.Response | None = None) -> None:
        self.document = document
        self.answer = answer
        self.urls: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        if self.answer is not None:
            return self.answer
        path = request.url.path
        if path.startswith("/rss/headlines/section/topic/"):
            target = f"https://news.google.com/rss/topics/{TOPIC_ID}?{request.url.query.decode()}"
            return httpx.Response(302, headers={"Location": target})
        return httpx.Response(200, content=self.document)

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport, follow_redirects=True))


@pytest.fixture(scope="module")
def google_news():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "google_news").module


@pytest.mark.parametrize(
    ("config", "url"),
    [
        (
            {"feed": "topic:TECHNOLOGY"},
            "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-US&gl=US&ceid=US:en",
        ),
        (
            {"feed": "search:climate change", "edition": "GB:en"},
            "https://news.google.com/rss/search?q=climate%20change&hl=en-GB&gl=GB&ceid=GB:en",
        ),
        (
            {"feed": f"topic-id:{TOPIC_ID}", "edition": "IN:en"},
            f"https://news.google.com/rss/topics/{TOPIC_ID}?hl=en-IN&gl=IN&ceid=IN:en",
        ),
    ],
)
async def test_each_feed_and_edition_reads_its_own_address(google_news, config, url) -> None:
    web = FakeGoogleNews()
    result = await google_news.fetch(web.ctx(), config)
    assert isinstance(result, list) and result
    assert web.urls[0] == url


async def test_a_topic_follows_googles_redirect(google_news) -> None:
    web = FakeGoogleNews(TOPIC)
    result = await google_news.fetch(web.ctx(), {"feed": "topic:TECHNOLOGY"})
    assert isinstance(result, list) and len(result) == 3
    assert web.urls[1].startswith(f"https://news.google.com/rss/topics/{TOPIC_ID}?")


async def test_a_headline_keeps_the_outlet_and_the_related_coverage(google_news) -> None:
    web = FakeGoogleNews(TOP_STORIES)
    items = await google_news.fetch(web.ctx(), {"feed": "topic:WORLD"})
    assert isinstance(items, list)
    spain = next(i for i in items if "Spain" in i["title"])
    # The " - Outlet" suffix is the outlet, not the headline.
    assert not spain["title"].endswith(" - The New York Times")
    assert spain["url"].startswith("https://news.google.com/rss/articles/")
    assert spain["external_id"].startswith("gnews:")
    assert spain["type"] == "article"
    # The body is a feed summary, not the publisher's article.
    assert spain["payload"]["open_at"] == "source"
    news = spain["payload"]["news"]
    assert news["outlet"] == "The New York Times"
    assert news["outlet_url"] == "https://www.nytimes.com"
    assert (news["feed"], news["edition"]) == ("topic:WORLD", "US:en")
    # The cluster lists the story itself first; it is not "related" to itself.
    assert news["related"] and all(r["headline"] != spain["title"] for r in news["related"])
    others = [r["outlet"] for r in news["related"]]
    summary = spain["payload"]["summary"]
    assert summary.startswith("From The New York Times. Also covered by ")
    assert all(name in summary for name in others)
    # The body is what prints, so the composer measures it: the outlet line,
    # then the related headlines.
    body = spain["payload"]["body"]
    assert body[0] == {"kind": "paragraph", "text": summary}
    assert body[1]["kind"] == "list"
    assert body[1]["items"][0] == f"{news['related'][0]['headline']} — {others[0]}"


async def test_a_single_story_prints_its_outlet_line_only(google_news) -> None:
    items = await google_news.fetch(FakeGoogleNews(SEARCH).ctx(), {"feed": "search:climate change"})
    assert isinstance(items, list)
    deer = next(i for i in items if "Deer" in i["title"])
    assert deer["title"] == "Migratory Plight of These Deer Is Spurred by Climate Change"
    assert deer["payload"]["body"] == [{"kind": "paragraph", "text": "From Newser."}]
    assert deer["payload"]["news"]["related"] == []
    assert deer["published_at"] == datetime(2026, 11, 29, 19, 15, tzinfo=UTC)


async def test_headlines_are_newest_first_and_capped(google_news) -> None:
    items = await google_news.fetch(
        FakeGoogleNews(TOPIC).ctx(), {"feed": "topic:SCIENCE", "limit": 2}
    )
    assert isinstance(items, list) and len(items) == 2
    assert items[0]["published_at"] >= items[1]["published_at"]


def test_an_outlet_named_by_its_address_prints_its_site(google_news) -> None:
    assert google_news.outlet_name("https://www.unpublished.ca/") == "unpublished.ca"
    assert google_news.outlet_name("Reuters") == "Reuters"


async def test_an_empty_feed_is_no_headlines_not_a_failure(google_news) -> None:
    empty = b"<rss version='2.0'><channel><title>Google News</title></channel></rss>"
    assert await google_news.fetch(FakeGoogleNews(empty).ctx(), {"feed": "search:zzzz"}) == []


@pytest.mark.parametrize(
    ("answer", "failure"),
    [
        (
            httpx.Response(200, content=b"<html>not a feed</html>"),
            TypedFailure("parse_error", "google news feed is not RSS"),
        ),
        (
            httpx.Response(200, content=b"<rss"),
            TypedFailure("parse_error", "google news feed is not well-formed XML"),
        ),
        (
            httpx.Response(200, content=b"<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>"),
            TypedFailure("parse_error", "feed declares entities"),
        ),
        (httpx.Response(404), TypedFailure("not_found", "http 404")),
        (httpx.Response(503), TypedFailure("unreachable", "http 503")),
        (httpx.Response(429), TypedFailure("rate_limited", "http 429")),
    ],
)
async def test_an_unusable_answer_fails_typed(google_news, answer, failure) -> None:
    web = FakeGoogleNews(answer=answer)
    assert await google_news.fetch(web.ctx(), {"feed": "search:x"}) == failure


@pytest.mark.parametrize(
    ("config", "detail"),
    [
        ({}, "config.feed is not a topic or a search"),
        ({"feed": "topic:POLITICS"}, "config.feed is not a topic or a search"),
        ({"feed": "search: "}, "config.feed is not a topic or a search"),
        ({"feed": "search:x", "edition": "FR:fr"}, "config.edition is not a known edition"),
        ({"feed": "search:x", "limit": 0}, "config.limit is out of range"),
        ({"feed": "search:x", "limit": True}, "config.limit is out of range"),
    ],
)
async def test_a_wrong_config_fails_without_a_request(google_news, config, detail) -> None:
    web = FakeGoogleNews()
    assert await google_news.fetch(web.ctx(), config) == TypedFailure("schema_violation", detail)
    assert web.urls == []


def test_manifest_and_schema_agree_with_the_plugin(google_news) -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    plugin = next(p for p in loaded if p.manifest.id == "google_news")
    assert plugin.manifest.produces == ("article@1",)
    schema = json.loads((REPO_ROOT / "plugins/google_news/config.schema.json").read_text("utf-8"))
    props = schema["properties"]
    assert props["feed"]["readOnly"] is True
    assert tuple(props["edition"]["enum"]) == google_news.EDITIONS
    assert props["edition"]["default"] == google_news.DEFAULT_EDITION
    assert props["limit"]["default"] == google_news.DEFAULT_LIMIT
    pattern = re.compile(props["feed"]["pattern"])
    for feed in [
        "topic:TECHNOLOGY",
        "topic:HEALTH",
        f"topic-id:{TOPIC_ID}",
        "search:climate change",
        "topic:POLITICS",
        "search: leading space",
        "search:",
        "topic-id:short",
    ]:
        assert bool(pattern.match(feed)) == (google_news.feed_url(feed, "US:en") is not None), feed


async def test_a_topic_feed_states_its_topic_and_its_newsrooms(google_news) -> None:
    """The page reads `topics` and `coverage` (ADR-0134 §1.2, §1.4); the plugin must state them."""
    items = await google_news.fetch(FakeGoogleNews(TOP_STORIES).ctx(), {"feed": "topic:WORLD"})
    spain = next(i for i in items if "Spain" in i["title"])
    payload = spain["payload"]
    assert payload["topics"] == ["world"]
    news = payload["news"]
    # The story's own outlet first, then each distinct newsroom that also ran it.
    assert payload["coverage"]["outlets"][0] == news["outlet"]
    assert set(payload["coverage"]["outlets"]) == {
        news["outlet"],
        *(r["outlet"] for r in news["related"]),
    }


async def test_a_search_states_its_word_and_a_topic_id_states_none(google_news) -> None:
    """A followed search is a topic the reader named (ADR-0139); an opaque id names nothing."""
    items = await google_news.fetch(FakeGoogleNews(SEARCH).ctx(), {"feed": "search:climate change"})
    assert all(i["payload"]["topics"] == ["climate change"] for i in items)
    items = await google_news.fetch(FakeGoogleNews(TOPIC).ctx(), {"feed": f"topic-id:{TOPIC_ID}"})
    assert all("topics" not in i["payload"] for i in items)
