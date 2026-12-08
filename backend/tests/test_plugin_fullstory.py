"""A feed that fetches the full story (ADR-0091). No network: recorded pages only.

The pages under `backend/tests/fixtures/stories/` are **shaped** like the publisher's,
with invented words: a real article's text is the publisher's, so it is not committed.
The shape is what the extractor has to survive, and the live smoke run is the real
material (`harness-local/agent-workflow/evidence/dk0380/handoff.md`).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from app.plugins import fullstory
from app.plugins.sdk import Item

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "stories"


def payload_of(item: Item) -> dict[str, Any]:
    """The item's payload, as the plugin wrote it."""
    payload = item["payload"]
    assert isinstance(payload, dict)
    return payload


def story_of(item: Item) -> dict[str, Any]:
    """The story outcome the plugin recorded on the item."""
    story = payload_of(item).get("story")
    assert isinstance(story, dict), "the item states no story outcome"
    return story


def body_of(item: Item) -> list[dict[str, Any]]:
    """The item's body blocks."""
    body = payload_of(item).get("body")
    assert isinstance(body, list)
    return body


def body_text(item: Item) -> str:
    """Every word the item's body prints, joined: for a substring check, never for output."""
    return " ".join(str(block.get("text") or "") for block in body_of(item))


AT = dt.datetime(2026, 11, 16, 7, 0, tzinfo=dt.UTC)


def page(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def excerpt_item(url: str = "https://example.test/news/ferry", **overrides: object) -> Item:
    """An item as a feed states it: a title, a link and three paragraphs of summary."""
    item: dict[str, object] = {
        "type": "article",
        "schema_version": 1,
        "external_id": "ferry",
        "title": "Ferry sailing added",
        "url": url,
        "published_at": AT,
        "payload": {
            "title": "Ferry sailing added",
            "url": url,
            "author": "A Writer",
            "summary": "The harbour board met on Tuesday.",
            "body": [
                {"kind": "paragraph", "text": "The harbour board met on Tuesday."},
                {"kind": "paragraph", "text": "Tickets stay the same."},
                {"kind": "paragraph", "text": "Read full article"},
            ],
        },
    }
    item.update(overrides)
    return cast(Item, item)


class Context:
    """A context with a recorded transport, so the loop is driven, not the network."""

    def __init__(
        self,
        routes: dict[str, bytes],
        *,
        statuses: dict[str, int] | None = None,
        types: dict[str, str] | None = None,
    ) -> None:
        self.requests: list[str] = []
        self.state: dict[str, object] = {}
        self.logs: list[tuple[str, str]] = []
        self._routes = routes
        self._statuses = statuses or {}
        self._types = types or {}
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self._handler))

    def _handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        status = self._statuses.get(url, 200)
        body = self._routes.get(url, b"")
        kind = self._types.get(url)
        headers = {"content-type": kind} if kind else None
        return httpx.Response(status, content=body, headers=headers)

    def log(self, level: str, message: str, *args: object) -> None:
        self.logs.append((level, message))

    def now(self) -> dt.datetime:
        return AT


@pytest.fixture(autouse=True)
def no_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """The delay is real in production and zero in a test (`fullstory.FETCH_DELAY_S`)."""
    monkeypatch.setattr(fullstory, "FETCH_DELAY_S", 0.0)


def robots_allowing() -> bytes:
    return b"User-agent: *\nDisallow: /private/\n"


# --- The signals (rule 1) ------------------------------------------------------


async def test_a_body_that_ends_in_a_continue_label_is_an_excerpt() -> None:
    assert fullstory.is_excerpt(excerpt_item())


async def test_a_short_body_with_a_link_is_an_excerpt() -> None:
    item = excerpt_item()
    payload = item["payload"]
    assert isinstance(payload, dict)
    payload["body"] = [{"kind": "paragraph", "text": "One short paragraph."}]
    assert fullstory.is_excerpt(item)


async def test_a_long_body_is_not_an_excerpt() -> None:
    """Negative control: a whole article is not fetched again."""
    item = excerpt_item()
    payload = item["payload"]
    assert isinstance(payload, dict)
    payload["body"] = [{"kind": "paragraph", "text": " ".join(["word"] * 400)}]
    assert not fullstory.is_excerpt(item)


async def test_an_item_with_no_url_is_never_fetched() -> None:
    item = excerpt_item(url="")
    assert not fullstory.is_excerpt(item)


# --- robots.txt (rule 3) -------------------------------------------------------


async def test_robots_disallow_keeps_the_excerpt_and_records_it() -> None:
    url = "https://example.test/news/ferry"
    ctx = Context(
        {
            "https://example.test/robots.txt": page("robots-disallow.txt"),
            url: page("bbc-story.html"),
        }
    )
    [item] = await run(ctx, [excerpt_item(url)])
    assert ctx.requests == ["https://example.test/robots.txt"]
    assert story_of(item)["state"] == "robots"
    assert body_text(item).endswith("Read full article")


async def test_robots_allow_wins_over_disallow_on_the_longer_path() -> None:
    url = "https://example.test/news/about"
    ctx = Context(
        {
            "https://example.test/robots.txt": page("robots-disallow.txt"),
            url: page("bbc-story.html"),
        }
    )
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"


async def test_robots_is_read_once_per_run_for_one_host() -> None:
    urls = ["https://example.test/news/ferry", "https://example.test/news/quay"]
    ctx = Context(
        {
            "https://example.test/robots.txt": robots_allowing(),
            urls[0]: page("bbc-story.html"),
            urls[1]: page("bbc-story.html"),
        }
    )
    await run(ctx, [excerpt_item(url) for url in urls])
    assert ctx.requests.count("https://example.test/robots.txt") == 1


async def test_a_missing_robots_file_is_not_a_refusal() -> None:
    """RFC 9309 §2.3.1.2: an unreachable robots.txt states no rules."""
    url = "https://example.test/news/ferry"
    ctx = Context({url: page("bbc-story.html")}, statuses={"https://example.test/robots.txt": 404})
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"


# --- The story (rules 4, 9) ----------------------------------------------------


@pytest.mark.parametrize(
    ("published", "fixture"),
    [("bbc", "bbc-story.html"), ("ars", "ars-story.html")],
)
async def test_a_fetched_story_becomes_the_body(published: str, fixture: str) -> None:
    url = f"https://example.test/news/{published}"
    ctx = Context({"https://example.test/robots.txt": robots_allowing(), url: page(fixture)})
    [item] = await run(ctx, [excerpt_item(url)])
    story = story_of(item)
    assert story["state"] == "fetched"
    assert story["url"] == url
    assert "Read full article" not in body_text(item)
    assert story["words"] > 40, f"{published}: the story is not the summary"
    assert any(block["kind"] == "heading" for block in body_of(item)), "a subhead survives"
    image = payload_of(item)["image"]
    assert isinstance(image, dict) and str(image["url"]).startswith("https://")


async def test_a_paywall_keeps_the_excerpt_and_records_it() -> None:
    url = "https://example.test/news/wall"
    routes = {"https://example.test/robots.txt": robots_allowing()}
    routes[url] = page("paywalled-story.html")
    ctx = Context(routes)
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "paywall"
    assert body_text(item).endswith("Read full article")


async def test_a_bookkeeping_failure_keeps_the_excerpt_and_the_run() -> None:
    """A 500 is a proof lost, not a source failed (ADR-0061)."""
    url = "https://example.test/news/ferry"
    ctx = Context({}, statuses={"https://example.test/robots.txt": 200, url: 500})
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "failed"
    assert ctx.logs and "type" not in " ".join(message for _, message in ctx.logs)


async def test_a_network_error_is_recorded_and_the_item_is_kept() -> None:
    url = "https://example.test/news/ferry"
    ctx = Context({})

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    ctx.http = httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "failed"
    assert item["title"] == "Ferry sailing added"


async def test_a_relative_picture_in_a_story_is_resolved_against_the_story() -> None:
    """A page states `/img/a.png`; a fetcher that keeps it asks for a relative address.

    Found live on the Hacker News feed: the extractor kept a relative og:image, and the
    ingest's picture sizer raised `ValueError: unknown url type` on it.
    """
    url = "https://example.test/news/ferry"
    html = page("bbc-story.html").replace(
        b"https://ichef.bbci.co.uk/news/480/cpsprodpb/ferry.jpg", b"/img/ferry.png"
    )
    routes = {"https://example.test/robots.txt": robots_allowing(), url: html}
    [item] = await run(Context(routes), [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"
    pictures = [block["url"] for block in body_of(item) if block.get("kind") == "image"] + [
        payload_of(item)["image"]["url"]
    ]
    assert pictures, "the story keeps its picture"
    assert all(str(address).startswith("https://") for address in pictures)


async def test_a_story_with_a_control_character_is_stored_clean() -> None:
    """Postgres refuses a NUL in jsonb; one stray byte must not fail the whole source."""
    url = "https://example.test/news/nul"
    html = page("bbc-story.html").replace(
        b"The harbour board met on Tuesday",
        b"The harbour board met on \x00 Tuesday",
    )
    routes = {"https://example.test/robots.txt": robots_allowing(), url: html}
    [item] = await run(Context(routes), [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"
    assert "\x00" not in body_text(item)


# --- A link that is not a page (rule 8) ---------------------------------------


#: The shape a live RSS entry linked on 2026-11-16: a PDF, 12 MB of it, stored as
#: `paragraph` blocks because the fetch decoded the file as text (TASK-DK0462).
#: Invented bytes in the real shape: `%PDF-`, an object, a compressed stream. The
#: stream's bytes decode to markup-looking runs, which is how a file became
#: `paragraph` blocks; the live payload's first bytes were `%PDF-1.7 %` and U+FFFD.
def pdf_file() -> bytes:
    return (
        b"%PDF-1.7\n1 0 obj<</Filter/FlateDecode>>stream\n"
        + b"stream data with <p>words and xref tables " * 2000
        + b"\nendstream endobj"
    )


async def test_a_link_that_answers_a_pdf_keeps_the_excerpt_and_records_failed() -> None:
    """The page fetch asks for HTML; a PDF is a proof lost, never a body."""
    url = "https://example.test/news/paper.pdf"
    ctx = Context(
        {"https://example.test/robots.txt": robots_allowing(), url: pdf_file()},
        types={url: "application/pdf"},
    )
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "failed"
    assert body_text(item).endswith("Read full article")
    assert any("page" in message for _, message in ctx.logs)


async def test_a_type_that_does_not_name_a_file_is_still_read_as_a_page() -> None:
    """Negative control: a host that mislabels a page must not lose its story."""
    url = "https://example.test/news/mislabelled"
    ctx = Context(
        {"https://example.test/robots.txt": robots_allowing(), url: page("bbc-story.html")},
        types={url: "application/octet-stream"},
    )
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"


async def test_a_story_with_a_byte_order_mark_is_stored_clean() -> None:
    """A BOM has no glyph in the paper's face: live, it refused a whole edition."""
    url = "https://example.test/news/bom"
    html = page("bbc-story.html").replace(
        b"The harbour board met on Tuesday", "\ufeffThe harbour board met on Tuesday".encode()
    )
    routes = {"https://example.test/robots.txt": robots_allowing(), url: html}
    [item] = await run(Context(routes), [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"
    assert "\ufeff" not in body_text(item)


# --- A feed that states only a summary (the BBC shape) -------------------------

#: BBC News's own feed states a description and a link per entry and no full text.
SUMMARY_ONLY_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>BBC News</title>
<item><title>A story with no full text in the feed</title>
<link>https://example.test/news/summary-only</link>
<description>One line of the story, which is all the feed states.</description>
<guid isPermaLink="false">https://example.test/news/summary-only</guid>
<pubDate>Sun, 16 Nov 2026 07:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_an_entry_the_feed_only_summarises_survives_the_parser() -> None:
    """Without this, BBC's feed is 33 entries dropped before anyone can fetch them."""
    from app.plugins.feedparse import parse_feed

    items = parse_feed(SUMMARY_ONLY_FEED, stories=True)
    assert isinstance(items, list) and len(items) == 1
    assert payload_of(items[0])["summary"]
    assert fullstory.is_excerpt(items[0]), "no body at all is a summary, so it is fetched"


def test_an_entry_that_states_only_a_label_is_still_dropped() -> None:
    """Negative control: "Comments" is a label, not something to fetch a story for."""
    from app.plugins.feedparse import parse_feed

    label = SUMMARY_ONLY_FEED.replace(
        b"One line of the story, which is all the feed states.", b"Comments"
    )
    assert parse_feed(label, stories=True) == []


def test_without_a_story_fetch_the_summary_only_entry_is_still_dropped() -> None:
    """Negative control: ADR-0010 §2 still holds for a source that will not fetch."""
    from app.plugins.feedparse import parse_feed

    assert parse_feed(SUMMARY_ONLY_FEED) == []


# --- One fetch per item version, and the cap (rules 5, 4) ----------------------


async def test_an_unchanged_item_is_never_fetched_twice() -> None:
    url = "https://example.test/news/ferry"
    routes = {"https://example.test/robots.txt": robots_allowing(), url: page("bbc-story.html")}
    first = Context(routes)
    await run(first, [excerpt_item(url)])
    assert first.requests.count(url) == 1

    second = Context(routes)
    second.state = first.state
    [again] = await run(second, [excerpt_item(url)])
    assert second.requests.count(url) == 0, "an unchanged version is not refetched"
    assert story_of(again)["state"] == "fetched"
    assert "Read full article" not in body_text(again), "the story is re-applied, not the excerpt"


async def test_a_changed_item_is_fetched_again() -> None:
    """Negative control: a new version of the item may hold a new story."""
    url = "https://example.test/news/ferry"
    routes = {"https://example.test/robots.txt": robots_allowing(), url: page("bbc-story.html")}
    first = Context(routes)
    await run(first, [excerpt_item(url)])
    second = Context(routes)
    second.state = first.state
    await run(second, [excerpt_item(url, published_at=AT + dt.timedelta(hours=1))])
    assert second.requests.count(url) == 1


async def test_a_run_fetches_at_most_the_cap_and_says_so() -> None:
    items = [excerpt_item(url=f"https://example.test/news/{n}") for n in range(4)]
    routes = {"https://example.test/robots.txt": robots_allowing()}
    routes.update({item["url"]: page("bbc-story.html") for item in items})
    ctx = Context(routes)
    out = await fullstory.fetch_story(ctx, items, cap=2)
    states = [story_of(item)["state"] for item in out]
    assert states == ["fetched", "fetched", "capped", "capped"]
    assert len([url for url in ctx.requests if not url.endswith("robots.txt")]) == 2


async def run(ctx: Context, items: list[Item]) -> list[Item]:
    """The one call a plugin makes."""
    return await fullstory.fetch_story(ctx, items)


async def test_fetched_ars_page_does_not_restore_chrome_when_trim_is_small() -> None:
    """The feed fallback must not put a fetched page's navigation in the story."""
    url = "https://arstechnica.com/news/ferry"
    html = page("ars-story.html").decode()
    nav = (
        "<nav>"
        + "".join(
            f"<p>Site navigation link {i} account preferences and sections.</p>" for i in range(20)
        )
        + "</nav>"
    )
    html = html.replace("<body>", "<body>" + nav)
    # The same HTML supplied as a feed fragment retains the conservative fallback.
    feed_blocks = fullstory.article_blocks(html, url=url)
    assert any("Site navigation link" in str(block) for block in feed_blocks)
    ctx = Context({"https://arstechnica.com/robots.txt": robots_allowing(), url: html.encode()})
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "fetched"
    assert "The vendor shipped a part" in body_text(item)
    assert "Site navigation link" not in body_text(item)


async def test_fetched_page_without_an_extract_keeps_the_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unreadable page must not replace an excerpt with unknown site chrome."""
    import trafilatura

    monkeypatch.setattr(trafilatura, "extract", lambda *_args, **_kwargs: None)
    url = "https://example.test/news/ferry"
    ctx = Context(
        {"https://example.test/robots.txt": robots_allowing(), url: page("ars-story.html")}
    )
    [item] = await run(ctx, [excerpt_item(url)])
    assert story_of(item)["state"] == "failed"
    assert body_text(item).endswith("Read full article")
