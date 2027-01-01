"""Declarative source-to-section routing and the followed-section style of a paper."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache

from app.curated.contracts.style import Style
from app.curated.editor.topic_desks import style_for_followed_topics
from app.curated.facts.build import topic_word
from app.curated.styles import load_style


@dataclass(frozen=True)
class SectionChoice:
    section: str
    parent: str | None = None


@dataclass(frozen=True)
class SectionRule:
    section: str | None = None
    parent: str | None = None
    news_topic: str | None = None
    plugin_ids: tuple[str, ...] = ()
    terms: tuple[str, ...] = ()

    def choice(self) -> SectionChoice:
        if self.news_topic is not None:
            return news_section(self.news_topic)
        if self.section is None:
            raise ValueError("a section rule needs a section id or a news topic")
        return SectionChoice(section=self.section, parent=self.parent)


SECTION_RULES: tuple[SectionRule, ...] = (
    SectionRule(
        section="youtube",
        parent="watching",
        plugin_ids=("youtube",),
        terms=("youtube", "video", "videos"),
    ),
    SectionRule(
        section="listening",
        plugin_ids=("music_releases", "spotify"),
        terms=(
            "music",
            "musical",
            "podcast",
            "podcasts",
            "album",
            "albums",
            "track",
            "tracks",
            "audio",
            "listening",
        ),
    ),
    SectionRule(
        section="local",
        plugin_ids=("all_events", "concerts"),
        terms=("event", "events", "local", "concert", "concerts"),
    ),
    SectionRule(
        section="anime",
        plugin_ids=("anilist",),
        terms=("anime", "manga"),
    ),
    SectionRule(
        section="practical",
        plugin_ids=("web_recipe",),
        terms=("food", "recipe", "recipes", "cooking", "cook", "kitchen", "practical"),
    ),
    SectionRule(
        section="long_reads",
        terms=("long-form", "books", "book", "essay", "literature"),
    ),
    SectionRule(
        news_topic="technology",
        terms=(
            "technology",
            "tech",
            "ai",
            "software",
            "hardware",
            "platforms",
            "computing",
            "gadgets",
        ),
    ),
    SectionRule(
        news_topic="business",
        terms=(
            "business",
            "finance",
            "financial",
            "markets",
            "market",
            "economy",
            "economics",
            "energy",
            "investing",
            "stocks",
            "money",
        ),
    ),
    SectionRule(
        news_topic="world",
        terms=("world", "international", "geopolitics", "global"),
    ),
    SectionRule(
        news_topic="nation",
        terms=("nation", "national", "politics", "political"),
    ),
    SectionRule(
        news_topic="science",
        terms=("science", "space", "research", "climate", "environment", "physics", "astronomy"),
    ),
    SectionRule(
        news_topic="health",
        terms=("health", "medicine", "medical", "fitness", "wellness"),
    ),
    SectionRule(
        news_topic="sports",
        terms=("sports", "sport", "football", "basketball", "baseball", "soccer", "tennis"),
    ),
    SectionRule(
        news_topic="entertainment",
        terms=(
            "entertainment",
            "film",
            "films",
            "movies",
            "movie",
            "hollywood",
            "television",
            "tv",
            "cinema",
        ),
    ),
    SectionRule(
        news_topic="culture",
        terms=("culture", "cultural", "fashion", "style", "design", "arts"),
    ),
    SectionRule(
        section="news",
        plugin_ids=("google_news", "rss"),
        terms=("news",),
    ),
)


def _features(*values: object) -> set[str]:
    found: set[str] = set()
    for value in values:
        if isinstance(value, str):
            texts = [value]
        elif isinstance(value, (list, tuple)):
            texts = [one for one in value if isinstance(one, str)]
        else:
            texts = []
        for text in texts:
            tokens = re.findall(r"[a-z0-9]+", text.casefold())
            if not tokens:
                continue
            for token in tokens:
                if len(token) > 3 and token.endswith("s"):
                    found.add(token[:-1])
            found.update(tokens)
            found.add("-".join(tokens))
            found.add(" ".join(tokens))
    return found


@lru_cache(maxsize=1)
def _news_topics() -> tuple[dict[str, tuple[str, str | None]], str]:
    style = load_style("magazine")
    rows: dict[str, tuple[str, str | None]] = {}
    for row in style.desks:
        for predicate in row.claim:
            if (
                predicate.path == "facts.topics"
                and predicate.op == "has"
                and isinstance(predicate.value, str)
            ):
                rows.setdefault(predicate.value, (row.id, row.parent))
    template = style.desk_row(style.labels.get("topic.template", ""))
    parent = template.parent if template is not None and template.parent is not None else "news"
    return rows, parent


def news_section(word: str) -> SectionChoice:
    rows, default_parent = _news_topics()
    if word in rows:
        section, parent = rows[word]
        return SectionChoice(section=section, parent=parent)
    return SectionChoice(section=f"topic-{word}", parent=default_parent)


def topic_from_feed(feed: object) -> str | None:
    if not isinstance(feed, str):
        return None
    for prefix in ("topic:", "search:"):
        if feed.startswith(prefix):
            return topic_word(feed.removeprefix(prefix))
    return None


def default_section(
    *,
    plugin_id: str,
    tags: Sequence[str] = (),
    genre: str | None = None,
    config: Mapping[str, object] | None = None,
) -> SectionChoice:
    if plugin_id == "google_news" and isinstance(config, Mapping):
        word = topic_from_feed(config.get("feed"))
        if word is not None:
            return news_section(word)
    features = _features(plugin_id, genre, tags)
    for rule in SECTION_RULES:
        if plugin_id in rule.plugin_ids or features.intersection(rule.terms):
            return rule.choice()
    return SectionChoice(section="more")


def topic_word_for_desk(style: Style, desk_id: str | None) -> str | None:
    if not desk_id:
        return None
    if desk_id.startswith("topic-"):
        return desk_id.removeprefix("topic-") or None
    row = style.desk_row(desk_id)
    if row is None:
        return None
    for predicate in row.claim:
        if (
            predicate.path == "facts.topics"
            and predicate.op == "has"
            and isinstance(predicate.value, str)
        ):
            return predicate.value
    return None


def words_for_desks(style: Style, desks: Sequence[str | None]) -> tuple[str, ...]:
    words: list[str] = []
    for desk in desks:
        word = topic_word_for_desk(style, desk)
        if word is not None and word not in words:
            words.append(word)
    return tuple(words)


def style_for_followed_sources(
    style: Style,
    words: Sequence[str],
    desks: Sequence[str | None],
) -> Style:
    grown = style_for_followed_topics(style, tuple(words))
    if not desks or any(desk is None for desk in desks):
        return grown
    present = {desk for desk in desks if desk is not None}
    if any(grown.desk_row(desk) is None for desk in present):
        return grown
    keep = set(present)
    for row in grown.desks:
        if row.fallback:
            keep.add(row.id)
    for desk in tuple(present):
        row = grown.desk_row(desk)
        while row is not None and row.parent is not None:
            parent = grown.desk_row(row.parent)
            if parent is None:
                break
            keep.add(parent.id)
            row = parent
    rows = tuple(row for row in grown.desks if row.id in keep)
    routes = tuple(route for route in grown.form_routes if route.desk_id in keep)
    return grown.model_copy(update={"desks": rows, "form_routes": routes})


__all__ = [
    "SECTION_RULES",
    "SectionChoice",
    "SectionRule",
    "default_section",
    "news_section",
    "style_for_followed_sources",
    "topic_from_feed",
    "topic_word_for_desk",
    "words_for_desks",
]
