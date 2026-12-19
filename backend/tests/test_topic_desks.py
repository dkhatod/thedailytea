"""An unclaimed topic word becomes a sub-section by data alone (ADR-0139)."""

from __future__ import annotations

from app.curated.editor.topic_desks import with_topic_desks
from app.curated.styles import load_style


def test_a_topic_with_no_row_gets_a_sub_section_under_the_template_parent() -> None:
    style = load_style("magazine")
    grown = with_topic_desks(style, [("climate",), ("technology", "climate")])
    row = grown.desk_row("topic-climate")
    assert row is not None and row.name == "Climate"
    assert row.parent == "news" and row.claim[0].value == "climate"
    assert [r.id for r in grown.desks].count("topic-climate") == 1


def test_a_claimed_topic_adds_nothing() -> None:
    style = load_style("magazine")
    assert with_topic_desks(style, [("technology",)]) is style


def test_the_front_sections_run_news_topics_then_anime_then_the_rest() -> None:
    """The reader's main sections come first; moving a position moves the section (parameter)."""
    ids = [row.id for row in sorted(load_style("magazine").desks, key=lambda r: r.position)]
    assert ids[0] == "news" and ids.index("anime") == ids.index("substack") + 1
    assert ids.index("anime") < ids.index("youtube") < ids.index("more")


def test_topic_sections_stay_off_the_paper_when_empty() -> None:
    """Owner ruling: a section with no stories is not named anywhere (ADR-0139)."""
    rows = load_style("magazine").desks
    loud = {row.id for row in rows if not row.mute_when_quiet}
    assert loud == {"news", "more"}


def test_generated_topics_sit_under_news_before_anime() -> None:
    grown = with_topic_desks(load_style("magazine"), [("climate",), ("space",)])
    ids = [r.id for r in grown.desks]
    assert (
        ids.index("entertainment")
        < ids.index("topic-climate")
        < ids.index("topic-space")
        < ids.index("anime")
    )
    assert len({r.position for r in grown.desks}) == len(ids)


def test_only_followed_news_topics_get_a_section() -> None:
    """A paper gets its followed built-in and custom topics, not the stock topic menu."""
    from app.curated.editor.topic_desks import style_for_followed_topics

    style = style_for_followed_topics(load_style("magazine"), ["technology", "climate"])
    ids = {row.id for row in style.desks}
    assert {"news", "technology", "topic-climate", "anime"} <= ids
    assert "world" not in ids and "sports" not in ids


def test_followed_feeds_choose_normalized_named_topics() -> None:
    from app.services.paper_desks import topic_from_feed

    assert topic_from_feed("topic:WORLD") == "world"
    assert topic_from_feed("search:Climate Solutions") == "climate-solutions"
    assert topic_from_feed("topic-id:opaque-id") is None
    assert topic_from_feed("search:a AND b") == "a-and-b"


async def test_saving_other_choices_keeps_unfollowed_topic_preferences(monkeypatch) -> None:
    import uuid
    from unittest.mock import AsyncMock

    from app.curated.editor.topic_desks import style_for_followed_topics
    from app.repositories.profile_desks import DeskChoice
    from app.services import paper_desks

    stale = DeskChoice(desk_id="topic-climate", room="more", hidden=True, position=3)
    current = DeskChoice(desk_id="anime", room="less", hidden=False, position=1)
    repository = type(
        "Repo", (), {"list": AsyncMock(return_value=[stale]), "replace": AsyncMock()}
    )()
    monkeypatch.setattr(paper_desks, "ProfileDeskRepository", lambda *a, **k: repository)
    await paper_desks.set_choices(
        None,  # type: ignore[arg-type]
        user_id=uuid.uuid4(),
        profile_id=uuid.uuid4(),
        choices=[current],
        style=style_for_followed_topics(load_style("magazine"), []),
    )
    assert repository.replace.await_args.args[1] == [current, stale]


def test_new_followed_topic_stays_under_news_after_reader_reorders() -> None:
    from app.curated.editor.desks import open_desks
    from app.curated.editor.topic_desks import style_for_followed_topics

    style = style_for_followed_topics(load_style("magazine"), ["technology", "archaeology"])
    rows = [row.id for row in open_desks(style, order={"news": 0, "technology": 1, "anime": 2})]
    assert (
        rows.index("news")
        < rows.index("technology")
        < rows.index("topic-archaeology")
        < rows.index("anime")
    )
