"""The caches the whole suite shares: what one test breaks must not reach the next one.

`load_style`, `style_document`, `load_cut`, `load_facts` and `load_editions` are process-wide
caches, so every test in a session gets the same objects. When a shared object is mutable, a
test that edits it edits every test that runs after it: the suite then passes alone, fails in
a shuffled order, and passes under `-p no:randomly`, which is the class of failure
`pytest-randomly`'s default shuffle surfaced (DK0373 round 7).

Two defences, and each has a test here:

1. the contract models are **frozen**, so a test cannot edit a style, a fact or an edition at
   all — the attempt raises, which is the guarantee;
2. the two caches that hand out **plain mutable data** — the style document and a cut's
   advances — return a **copy**, so a caller owns what it gets.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.curated.styles import load_style, style_document
from app.curated.typeset import load_cut
from tests.curated_fixture import load_editions, load_expectations, load_facts


def test_a_style_a_caller_tries_to_edit_refuses_the_edit() -> None:
    """The style is frozen: shared or not, no test can change a frame's margin for another."""
    first = load_style()
    with pytest.raises(ValidationError, match="frozen"):
        # The test's subject is the refusal: the honest type must forbid this write, so no
        # annotation can state it and the checker cannot be told why.
        first.frames[0].margin_top_px = 0  # type: ignore[read-only]
    assert load_style().frames[0].margin_top_px == first.frames[0].margin_top_px


def test_a_style_document_a_caller_breaks_does_not_reach_the_next_caller() -> None:
    """The document is plain data, so it is the one style cache that must hand out a copy."""
    first = style_document()
    stated = first["frames"][0]["margin_top_px"]
    first["frames"][0]["margin_top_px"] = 0
    assert style_document()["frames"][0]["margin_top_px"] == stated


def test_a_cut_a_caller_breaks_does_not_reach_the_next_caller() -> None:
    """A cut is frozen, but its advances are a dict: the cache hands out a copy."""
    cut_id = "newsreader-400-opsz16"
    first = load_cut(cut_id)
    stated = first.advances[ord("a")]
    # Stated to read only so the cache can share it; breaking it is the test's subject.
    first.advances[ord("a")] = 0  # type: ignore[unsupported-operation]
    assert load_cut(cut_id).advances[ord("a")] == stated


def test_the_fixtures_a_caller_tries_to_edit_refuse_the_edit() -> None:
    """A fact is frozen for the same reason, and so is the edition that names it."""
    facts = load_facts()
    item_id = next(iter(facts))
    with pytest.raises(ValidationError, match="frozen"):
        facts[item_id].title = "a test wrote this"  # type: ignore[read-only]
    editions = load_editions()
    with pytest.raises(ValidationError, match="frozen"):
        editions[0].label = "a test wrote this"  # type: ignore[read-only]


def test_the_fixture_containers_a_caller_edits_do_not_reach_the_next_caller() -> None:
    """The frozen models sit in ordinary dicts and lists: the caches hand out copies of those.
    `facts()[item] = …` or an extra edition would otherwise be visible to every test after.
    """
    facts = load_facts()
    first = next(iter(facts))
    facts["a-test-added-this"] = facts[first]
    del facts[first]
    assert "a-test-added-this" not in load_facts()
    assert first in load_facts()

    editions = load_editions()
    editions.clear()
    assert load_editions()

    expectations = load_expectations()
    expectations["a-test-added-this"] = True
    assert "a-test-added-this" not in load_expectations()
