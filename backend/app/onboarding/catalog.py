"""Versioned, API-key-free Substack starter sources for skip onboarding."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StarterSource:
    alias: str
    name: str
    genre: str
    # One short line shown on the source's card when adding. Plain and factual:
    # what the publication covers, never a claim about its popularity.
    description: str
    publication_url: str
    feed_url: str
    plugin_id: str = "substack"
    tags: tuple[str, ...] = ("substack",)


STARTER_SET_VERSION = 1

STARTER_SOURCES = (
    StarterSource(
        alias="platformer",
        name="Platformer",
        genre="technology",
        description="Technology and the platforms that shape it: social networks, AI and policy.",
        publication_url="https://platformer.news",
        feed_url="https://platformer.news/feed",
    ),
    StarterSource(
        alias="the-ankler",
        name="The Ankler",
        genre="film and entertainment",
        description="Hollywood business news and analysis.",
        publication_url="https://theankler.substack.com",
        feed_url="https://theankler.substack.com/feed",
    ),
    StarterSource(
        alias="switched-on-pop",
        name="Switched On Pop",
        genre="music",
        description="The musicology behind pop songs, with episode notes.",
        publication_url="https://switchedonpop.substack.com",
        feed_url="https://switchedonpop.substack.com/feed",
    ),
    StarterSource(
        alias="blackbirdspyplane",
        name="Blackbird Spyplane",
        genre="fashion and culture",
        description="Style, design and the culture around clothes.",
        publication_url="https://www.blackbirdspyplane.com",
        feed_url="https://www.blackbirdspyplane.com/feed",
    ),
    StarterSource(
        alias="doomberg",
        name="Doomberg",
        genre="finance",
        description="Energy, markets and geopolitics, explained plainly.",
        publication_url="https://newsletter.doomberg.com",
        feed_url="https://newsletter.doomberg.com/feed",
    ),
    StarterSource(
        alias="velvetnoise",
        name="Velvet Noise by Maja",
        genre="culture and essays",
        description="Personal essays and cultural criticism.",
        publication_url="https://velvetnoise.substack.com",
        feed_url="https://velvetnoise.substack.com/feed",
    ),
)
