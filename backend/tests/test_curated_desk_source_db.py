"""Paper-scoped source desks against Postgres, including another user's paper."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import EditionReadRepo
from app.services import curated_compose
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.support import make_user
from tests.test_curated_compose_db import compose, paper

pytestmark = pytest.mark.slow


async def test_source_desks_are_per_paper_and_user(session: AsyncSession) -> None:
    user = await make_user(session)
    other = await make_user(session)
    paper_a = await seed_profile(session, user_id=user)
    paper_b = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="news")
    for profile_id in (paper_a, paper_b):
        await link_source(
            session, user_id=user, profile_id=profile_id, source_id=source, alias="news"
        )
    await session.execute(
        text("UPDATE paper_sources SET section_key = 'local' WHERE paper_id = :p AND user_id = :u"),
        {"p": paper_a, "u": user},
    )
    repo = EditionReadRepo(session)
    assert (await repo.load_sources(profile_id=paper_a, user_id=user))[0].desk == "local"
    assert (await repo.load_sources(profile_id=paper_b, user_id=user))[0].desk is None
    assert await repo.load_sources(profile_id=paper_a, user_id=other) == []


async def test_compose_passes_paper_desk_to_editor(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile = await paper(session, user_id=user)
    result = await session.execute(
        text("UPDATE paper_sources SET section_key='local' WHERE paper_id=:p RETURNING source_id"),
        {"p": profile},
    )
    source_id = result.scalar_one()
    # The compose path hands the editor its input through `editorial_set` /
    # `make_plan_set` (one judge, ADR-0088 amendment 16), not the single-plan `edit`:
    # observe the Edition the service builds for that builder.
    real_edit = curated_compose.make_plan_set
    received = []

    def observe(edition, **kwargs):
        received.append(edition.source_desks)
        return real_edit(edition, **kwargs)

    monkeypatch.setattr(curated_compose, "make_plan_set", observe)
    await compose(session, profile)
    assert received == [{str(source_id): "local"}]
