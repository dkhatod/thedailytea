"""The tag dry run sees a stored selector and counts what it would lose."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.source_tag_report import tag_dry_run
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _paper


def _layout(feed: dict[str, object]) -> dict[str, object]:
    return {
        "schema": 1,
        "name": "Tag dry run",
        "sections": [{"key": "front", "title": "Front", "feed": feed}],
    }


async def test_the_report_counts_what_a_converted_label_would_lose(
    session: AsyncSession,
) -> None:
    """A custom `video` tag is a kind word now, so it stops selecting the source.

    The report must show that before anything is written: the section that
    spelled `video` would lose its one item.
    """
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["mixed"],
        layout=_layout({"tags": ["video"]}),
        # The reader's own word, on a source whose plugin declares no kinds.
        tags={"mixed": ("video",)},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["mixed"],
        external_id="clip",
        title="Clip",
        url="https://example.com/clip",
        published_at=NOW - timedelta(minutes=2),
        item_type="video",
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["mixed"],
        external_id="post",
        title="Post",
        url="https://example.com/post",
        published_at=NOW - timedelta(minutes=3),
    )

    report = await tag_dry_run(session, user_id=user, now=NOW)

    (change,) = [one for one in report.changes if one.alias == "mixed"]
    assert change.converted == ("video",)
    assert change.before == ("video",)
    assert report.any_change

    (paper,) = report.profiles
    assert paper.profile_id == profile
    (impact,) = paper.impacts
    assert (impact.section_key, impact.block_key) == ("front", None)
    assert impact.items_before == 1
    assert impact.items_after == 0
    assert impact.lost == ("mixed",)
    assert impact.gained == ()


async def test_a_source_with_nothing_to_change_reports_no_impact(session: AsyncSession) -> None:
    user = await make_user(session)
    await _paper(
        session,
        user_id=user,
        aliases=["steady"],
        layout=_layout({"tags": ["local"]}),
        tags={"steady": ("local",)},
    )

    report = await tag_dry_run(session, user_id=user, now=NOW)

    (change,) = [one for one in report.changes if one.alias == "steady"]
    assert not change.changed
    assert not report.any_change
    assert [paper.impacts for paper in report.profiles] == [()]


async def test_one_users_report_never_reads_another_users_sources(session: AsyncSession) -> None:
    """Scoping is proved, not read off the SQL: a stranger's tag never appears."""
    mine = await make_user(session)
    theirs = await make_user(session)
    await _paper(
        session,
        user_id=theirs,
        aliases=["mixed"],
        layout=_layout({"tags": ["video"]}),
        tags={"mixed": ("video",)},
    )

    report = await tag_dry_run(session, user_id=mine, now=NOW)

    assert report.changes == ()
    assert report.profiles == ()
