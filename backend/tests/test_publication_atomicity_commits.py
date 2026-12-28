"""Publication commit boundaries: hooks see no transaction and writers roll back together."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.test_publication_atomicity import (
    assert_case_enqueue_and_domain_write_commit_or_roll_back_together,
    assert_case_foreign_user_cannot_compose_or_allocate_the_paper,
    assert_case_planning_hook_and_network_sentinel_run_without_an_open_transaction,
)

pytestmark = pytest.mark.slow


async def test_planning_hook_and_network_sentinel_run_without_an_open_transaction(
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await assert_case_planning_hook_and_network_sentinel_run_without_an_open_transaction(
        session, database, monkeypatch
    )


async def test_enqueue_and_domain_write_commit_or_roll_back_together(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_enqueue_and_domain_write_commit_or_roll_back_together(session, database)


async def test_foreign_user_cannot_compose_or_allocate_the_paper(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_foreign_user_cannot_compose_or_allocate_the_paper(session, database)
