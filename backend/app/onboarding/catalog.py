"""Versioned, API-key-free Substack starter sources for skip onboarding."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StarterSource:
    alias: str
    name: str
    genre: str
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
        publication_url="https://platformer.news",
        feed_url="https://platformer.news/feed",
    ),
    StarterSource(
        alias="the-ankler",
        name="The Ankler",
        genre="film and entertainment",
        publication_url="https://theankler.substack.com",
        feed_url="https://theankler.substack.com/feed",
    ),
    StarterSource(
        alias="switched-on-pop",
        name="Switched On Pop",
        genre="music",
        publication_url="https://switchedonpop.substack.com",
        feed_url="https://switchedonpop.substack.com/feed",
    ),
    StarterSource(
        alias="blackbirdspyplane",
        name="Blackbird Spyplane",
        genre="fashion and culture",
        publication_url="https://www.blackbirdspyplane.com",
        feed_url="https://www.blackbirdspyplane.com/feed",
    ),
    StarterSource(
        alias="doomberg",
        name="Doomberg",
        genre="finance",
        publication_url="https://newsletter.doomberg.com",
        feed_url="https://newsletter.doomberg.com/feed",
    ),
    StarterSource(
        alias="velvetnoise",
        name="Velvet Noise by Maja",
        genre="culture and essays",
        publication_url="https://velvetnoise.substack.com",
        feed_url="https://velvetnoise.substack.com/feed",
    ),
)
