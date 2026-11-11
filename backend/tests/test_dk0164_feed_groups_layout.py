"""`feed.groups` is the AND half of a selector (ADR-0052).

A flat `feed.tags` list stays OR, so a stored layout keeps its meaning. A group
requires every term. The validator is the gate the editor and the composer share,
so a malformed group must be refused here rather than reaching the matcher.
"""

from __future__ import annotations

import copy

from app.composition.feed import feed_of
from app.core.papers import DEFAULT_LAYOUT
from app.services.layouts import InvalidLayoutError, validate_layout


def _layout(**section: object) -> dict:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0].update(section)
    return layout


def _errors(layout: object) -> list[dict[str, str]]:
    try:
        validate_layout(layout)
    except InvalidLayoutError as refused:
        return refused.errors
    return []


def _feed(**selection: object) -> dict:
    return _layout(feed=selection)


def test_a_group_of_two_terms_is_valid() -> None:
    validate_layout(_feed(aliases=[], tags=[], groups=[["substack", "video"]]))


def test_groups_combine_with_flat_tags() -> None:
    validate_layout(_feed(aliases=[], tags=["substack"], groups=[["substack", "video"]]))


def test_a_bare_string_group_is_refused() -> None:
    fields = {error["field"] for error in _errors(_feed(groups=["substack"]))}
    assert "sections[0].feed.groups[0]" in fields


def test_an_empty_group_is_refused() -> None:
    fields = {error["field"] for error in _errors(_feed(groups=[[]]))}
    assert "sections[0].feed.groups[0]" in fields


def test_a_group_term_must_be_a_short_name() -> None:
    fields = {error["field"] for error in _errors(_feed(groups=[["ok", 3]]))}
    assert "sections[0].feed.groups[0][1]" in fields


def test_groups_must_be_a_list() -> None:
    fields = {error["field"] for error in _errors(_feed(groups="substack"))}
    assert "sections[0].feed.groups" in fields


def test_a_validated_group_reaches_the_matcher() -> None:
    """The stored shape the validator accepts is the shape `_feed_of` reads."""
    layout = _feed(aliases=[], tags=["local"], groups=[["Substack", "VIDEO"]])
    validate_layout(layout)

    feed = feed_of(layout["sections"][0])

    assert feed.groups == frozenset({frozenset({"substack", "video"})})
    assert feed.tags == frozenset({"local"})
