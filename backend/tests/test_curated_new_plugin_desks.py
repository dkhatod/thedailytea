"""The two plugins `main` added still print: Google News and Spotify reach a desk.

`google_news` and `spotify` are newer than any adapter in `app/curated/facts/adapters`, so
the facts builder reads them through the generic envelope (plan §8.0: any plugin prints, as
a row or a notice at worst). What this file pins is the step after that: **the desk**.

Neither plugin states a desk of its own, and a reader may not have chosen one yet, so each
item must still come out of `desk_for` with a desk id and one rule: a claim the style data
makes it pass, or the style's fallback desk (More) with a `desk` reason naming the kind.

The payloads are the shapes the plugins really build — `docs/plugins.md` §3's envelope plus
`payload.news` for Google News (§ the outlet and the related coverage Google clusters) and
the release's own `summary`/`image` for Spotify — so a red test names one rule, not a
network day.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.editor.desks import desk_for
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style

AT = datetime(2026, 12, 1, 7, 0, tzinfo=UTC)

GOOGLE_NEWS_PAYLOAD: dict[str, object] = {
    "title": "A power station reopens after eleven years",
    "url": "https://news.google.com/rss/articles/CBMiabc",
    "summary": "The grid operator says the plant returns in March.",
    "body": [
        {"kind": "paragraph", "text": "The grid operator says the plant returns in March."},
        {
            "kind": "list",
            "ordered": False,
            "items": ["A power station reopens — The Harbour Times", "Grid news — The Wire"],
        },
    ],
    "news": {
        "outlet": "The Harbour Times",
        "outlet_url": "https://harbourtimes.example",
        "related": [
            {
                "headline": "A power station reopens",
                "outlet": "The Harbour Times",
                "url": "https://harbourtimes.example/a",
            }
        ],
        "feed": "topic/WORLD",
        "edition": "US:en",
    },
    "published_at": "2026-11-30T22:10:00+00:00",
}

SPOTIFY_PAYLOAD: dict[str, object] = {
    "title": "New from Hania Rani: Ghosts",
    "url": "https://open.spotify.com/album/4ghosts",
    "summary": "Album by Hania Rani (11 tracks), released 28 Nov 2026.",
    "published_at": "2026-11-28T00:00:00+00:00",
    "image": {"url": "https://i.scdn.co/image/album4", "alt": "Cover of Ghosts"},
}


def version(plugin_id: str, payload: dict[str, object], *, url: str, outlet: str) -> StoredVersion:
    """One stored version, with the source name the reader gave it (`outlet`)."""
    return StoredVersion(
        item_id=f"{plugin_id}-1",
        version_id=f"{plugin_id}-1@1",
        source_id=f"{plugin_id}-src",
        plugin_id=plugin_id,
        type="article",
        payload=payload,
        title=str(payload["title"]),
        url=url,
        outlet=outlet,
    )


@pytest.fixture(scope="module")
def style():
    return load_style("magazine")


CASES = [
    (
        "google_news",
        GOOGLE_NEWS_PAYLOAD,
        "https://news.google.com/rss/articles/CBMiabc",
        "Google News · World",
    ),
    ("spotify", SPOTIFY_PAYLOAD, "https://open.spotify.com/album/4ghosts", "Spotify · Ada"),
]


@pytest.mark.parametrize(("plugin_id", "payload", "url", "outlet"), CASES)
def test_a_new_plugin_states_its_facts_without_an_adapter(plugin_id, payload, url, outlet) -> None:
    """No adapter exists for either plugin, and building its facts still succeeds."""
    facts = build_facts(version(plugin_id, payload, url=url, outlet=outlet))
    assert facts.generic is True  # the record says why the item is thin
    assert facts.title
    assert facts.url == url


@pytest.mark.parametrize(("plugin_id", "payload", "url", "outlet"), CASES)
def test_a_new_plugins_item_lands_in_a_desk_with_one_reason(
    plugin_id, payload, url, outlet, style
) -> None:
    """With no stated desk, a claim or the style's fallback desk takes the item."""
    facts = build_facts(version(plugin_id, payload, url=url, outlet=outlet))
    desk, reason = desk_for(facts, {}, HOUSE_RULE, style)
    assert desk in {row.id for row in style.desks}
    assert isinstance(reason, Reason)
    # The reason names its rule and its desk, so the colophon can say where the item went.
    assert reason.kind == "desk"
    assert reason.params["desk"] == desk


def test_an_anilist_item_reaches_the_anime_desk_by_data_alone() -> None:
    """The Anime desk is a style row: an AniList item lands on it, any other item does not."""
    style = load_style("magazine")
    row = next(one for one in style.desks if one.id == "anime")
    assert row.claim, "the desk claims by data, not by a code path"
    from app.curated.contracts.form_route import FormPredicate

    assert any(isinstance(one, FormPredicate) and one.value == "anilist:" for one in row.claim)
