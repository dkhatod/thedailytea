"""What a section or block takes (docs/composition.md §2 step 1).

A selector names source aliases, source tags, or groups of terms that must all
hold. It is written in one of two stored shapes (the canonical `feed` map, and
the older top-level keys), so one reader serves a layout file, a section and a
block.

This module is where the composition layer stops saying "the caller owns
source/tag resolution" (`composition.pipeline.select`) and owns it: the service
supplies linked sources and pool rows, and the rule that turns them into a
matched set lives here, testable without a database.

Two kinds of term are deliberately different:

- a **source tag** names a channel the reader put on a source;
- a **kind word** (`composition.kinds`) is about the item. A narrowed source only
  offers the kinds it carries, so a kind word never widens a section.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.composition.items import Candidate
from app.composition.kinds import KIND_WORDS


class Sender(Protocol):
    """The source attributes a selector reads. Read-only: a row, not a record."""

    @property
    def alias(self) -> str: ...

    @property
    def tags(self) -> Sequence[str]: ...


@dataclass(frozen=True, slots=True)
class Feed:
    """What a section or block takes: source aliases and source tags.

    Kinds (`feed.types`: article, video, audio) are no longer a facet: a source
    carries tags, and a tag routes an item, so a video reaches a section only
    if its source is chosen. (A stored `types` key is ignored.)
    """

    aliases: frozenset[str]
    tags: frozenset[str]
    # Groups whose terms must **all** match. `tags` stays OR, so a stored
    # layout keeps its meaning; an AND is written as its own group.
    groups: frozenset[frozenset[str]] = frozenset()

    @property
    def all_sources(self) -> bool:
        """No source is named, so every linked source is in."""
        return not self.aliases and not self.tags and not self.groups


def _names(*values: object) -> frozenset[str]:
    """The strings in the given values. A bare string counts as one."""
    names: set[str] = set()
    for value in values:
        if isinstance(value, str):
            names.add(value)
        elif isinstance(value, Sequence):
            names.update(v for v in value if isinstance(v, str))
    return frozenset(names)


def feed_of(section: Mapping[str, object]) -> Feed:
    """Read one selection rule from either stored shape (design §3.2).

    Writers emit `feed: {aliases, tags}`; older layouts and block
    `selection` maps carry the same keys at the top level. Both shapes are
    read here, so one matcher serves a section and a block.
    """
    feed = section.get("feed")
    nested = feed if isinstance(feed, Mapping) else {}
    return Feed(
        aliases=_names(nested.get("aliases"), section.get("aliases")),
        # A channel is a reader-named word, so case is spelling, not identity:
        # `Tech` on a source routes a section written `tech` (TASK-DK0102).
        tags=frozenset(name.casefold() for name in _names(nested.get("tags"), section.get("tags"))),
        groups=frozenset(
            frozenset(name.casefold() for name in group if isinstance(name, str))
            for group in _groups(_groups_of(nested, section))
        ),
    )


def _groups_of(nested: Mapping[str, object], section: Mapping[str, object]) -> object:
    """The stored `groups` value, from the canonical or the older shape."""
    return nested.get("groups", section.get("groups"))


def _groups(raw: object) -> list[Sequence[object]]:
    """Read `groups` as a list of term lists, ignoring anything malformed."""
    if not isinstance(raw, Sequence) or isinstance(raw, str):
        return []
    return [group for group in raw if isinstance(group, Sequence) and not isinstance(group, str)]


# A kind word selects that kind of item, not every item of a source that carries
# the word; the source must also offer the kind, which is how a narrowed source
# declines to widen. The vocabulary lives in `composition.kinds`, so the matcher
# and the source-side seeding read one fact.


def selects(feed: Feed, cand: Candidate, source: Sender) -> bool:
    """Does this one candidate's source, and item, satisfy the selector?"""
    tags = {tag.casefold() for tag in source.tags}
    if source.alias in feed.aliases:
        return True

    def term_matches(term: str) -> bool:
        if term in KIND_WORDS:
            # A kind word is about the item, and only where the source offers it.
            return cand.ref.kind.casefold() == term and term in tags
        return term in tags

    if any(term_matches(term) for term in feed.tags):
        return True
    return any(all(term_matches(term) for term in group) for group in feed.groups)


def matches[Row: Candidate](
    pool: Sequence[Row], section: Mapping[str, object], sources: Sequence[Sender]
) -> list[Row]:
    """Step 1 of selection: the candidates whose source fits the selector.

    A selector that names nothing takes every linked source: the pool is already
    filtered to linked sources, so "all" is the honest reading of an empty rule.
    """
    feed = feed_of(section)
    if feed.all_sources:
        return list(pool)
    by_alias = {source.alias: source for source in sources}
    matched: list[Row] = []
    for cand in pool:
        source = by_alias.get(cand.ref.source_alias)
        if source is not None and selects(feed, cand, source):
            matched.append(cand)
    return matched
