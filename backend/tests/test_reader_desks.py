"""Reader-owned sections: validation and editor synthesis.

A reader desk (`reader_...`) carries its own name/parent/cloth; the style
owns everything about style desks. In the editor a reader desk inherits
its nearest style ancestor's format and claims nothing by predicate: only
an explicit per-source filing can place a story in it.
"""

from __future__ import annotations

import pytest

from app.api.v1.paper_desks_shapes import desks_out
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for, open_desks
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from app.repositories.profile_desks import DeskChoice
from app.services.paper_desks import editor_choices, validate

STYLE = load_style("magazine")
NEWS = next(row for row in STYLE.desks if row.id == "news")


def _reader(
    desk_id: str = "reader_blockbusters",
    name: str | None = "Blockbusters",
    parent: str | None = "news",
    *,
    room: str = "usual",
    hidden: bool = False,
    position: int | None = None,
    cloth: str | None = None,
) -> DeskChoice:
    return DeskChoice(
        desk_id=desk_id,
        room=room,
        hidden=hidden,
        position=position,
        name=name,
        parent_desk_id=parent,
        cloth=cloth,
    )


def _style_choice(desk_id: str = "news") -> DeskChoice:
    return DeskChoice(desk_id, "usual", False, None)


def _story(source_id: str = "Some Source"):
    return build_facts(
        StoredVersion(
            item_id="i-reader-desk",
            version_id="v-reader-desk",
            source_id=source_id,
            plugin_id="substack",
            type="article",
            payload={
                "title": "A story",
                "url": "https://example.com/a",
                "summary": "From the reader's desk test.",
            },
            title="A story",
            url="https://example.com/a",
            outlet="Some Source",
        )
    )


def test_reader_desk_under_a_style_desk_is_valid() -> None:
    kept = validate([_style_choice(), _reader()], STYLE)
    assert [c.desk_id for c in kept] == ["news", "reader_blockbusters"]


def test_reader_desk_requires_its_style_parent_in_the_choices() -> None:
    with pytest.raises(ValueError, match="not part of this paper"):
        validate([_reader()], STYLE)


def test_a_preserved_topic_choice_does_not_resurface_as_a_reader_desk() -> None:
    stale = DeskChoice("topic-archaeology", "usual", False, None)
    out = desks_out([stale, _reader()], STYLE)
    ids = [row.desk_id for row in out.desks]
    assert "topic-archaeology" not in ids
    assert "reader_blockbusters" in ids


def test_reader_id_and_cloth_reject_a_trailing_newline() -> None:
    with pytest.raises(ValueError, match="unknown section"):
        validate([_style_choice(), _reader("reader_child\n")], STYLE)
    with pytest.raises(ValueError, match="cloth"):
        validate([_style_choice(), _reader(cloth="wine\n")], STYLE)


def test_reader_desk_under_another_reader_desk_is_valid() -> None:
    inner = _reader("reader_inner", "Inner", "reader_blockbusters")
    kept = validate([_style_choice(), _reader(), inner], STYLE)
    assert len(kept) == 3


def test_a_cycle_of_reader_desks_is_refused() -> None:
    a = _reader("reader_a", "A", "reader_b")
    b = _reader("reader_b", "B", "reader_a")
    with pytest.raises(ValueError, match="sit under itself"):
        validate([a, b], STYLE)


def test_a_missing_parent_is_refused() -> None:
    with pytest.raises(ValueError, match="not part of this paper"):
        validate([_reader(parent="reader_missing")], STYLE)


def test_a_reader_desk_needs_a_name_and_parent() -> None:
    with pytest.raises(ValueError, match="needs a name"):
        validate([_reader(name="  ")], STYLE)
    with pytest.raises(ValueError, match="needs a parent"):
        validate([_reader(parent=None)], STYLE)


def test_an_unknown_non_reader_id_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown section"):
        validate([_reader("made_up", "Made Up", "news")], STYLE)


def test_a_style_desk_cannot_take_a_reader_name_or_parent() -> None:
    bad = DeskChoice("news", "usual", False, None, name="Local News", parent_desk_id=None)
    with pytest.raises(ValueError, match="style section"):
        validate([bad], STYLE)


def test_cloth_must_be_a_named_cloth_or_hex() -> None:
    validate([_style_choice(), _reader(cloth="wine")], STYLE)
    validate([_style_choice(), _reader(cloth="#7c3aed")], STYLE)
    with pytest.raises(ValueError, match="cloth"):
        validate([_style_choice(), _reader(cloth="not a colour!")], STYLE)


def test_the_fallback_style_desk_still_cannot_be_hidden() -> None:
    fallback = next(row.id for row in STYLE.desks if row.fallback)
    with pytest.raises(ValueError, match="cannot be hidden"):
        validate([DeskChoice(fallback, "usual", True, None)], STYLE)


def test_editor_choices_synthesize_the_reader_desk_from_its_ancestor() -> None:
    chosen = editor_choices([_reader(cloth="wine")], STYLE)
    (record,) = chosen.reader_desks
    assert record.id == "reader_blockbusters"
    assert record.name == "Blockbusters"
    assert record.parent == "news"
    assert record.format == NEWS.format
    assert record.claim == ()


def test_a_reader_desk_is_open_under_its_parent_and_honours_hide() -> None:
    chosen = editor_choices([_reader()], STYLE)
    ids = [row.id for row in open_desks(STYLE, reader_desks=chosen.reader_desks)]
    assert ids.index("reader_blockbusters") > ids.index("news")

    hidden = editor_choices([_reader(hidden=True)], STYLE)
    ids = [
        row.id for row in open_desks(STYLE, hidden=hidden.hidden, reader_desks=hidden.reader_desks)
    ]
    assert "reader_blockbusters" not in ids


def test_only_an_explicit_filing_places_a_story_in_a_reader_desk() -> None:
    chosen = editor_choices([_reader()], STYLE)
    facts = _story()
    filed, _reason = desk_for(
        facts,
        {"Some Source": "reader_blockbusters"},
        HOUSE_RULE,
        STYLE,
        rooms=chosen.rooms,
        hidden=chosen.hidden,
        order=chosen.order,
        reader_desks=chosen.reader_desks,
    )
    assert filed == "reader_blockbusters"

    unfiled, _reason = desk_for(
        facts,
        {},
        HOUSE_RULE,
        STYLE,
        rooms=chosen.rooms,
        hidden=chosen.hidden,
        order=chosen.order,
        reader_desks=chosen.reader_desks,
    )
    assert unfiled != "reader_blockbusters"
