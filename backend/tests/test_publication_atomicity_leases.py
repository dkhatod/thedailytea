"""Publication leases and requests: lost leases refuse, distinct keys publish once."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.test_publication_atomicity import (
    assert_case_competing_publishers_with_different_keys_get_sequential_numbers,
    assert_case_lost_lease_refuses_publication_with_a_typed_reason,
    assert_case_lost_worker_lease_cannot_publish_a_stale_edition,
    assert_case_post_commit_rerun_of_same_job_is_one_edition,
)

pytestmark = pytest.mark.slow


async def test_lost_lease_refuses_publication_with_a_typed_reason(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_lost_lease_refuses_publication_with_a_typed_reason(session, database)


async def test_lost_worker_lease_cannot_publish_a_stale_edition(
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await assert_case_lost_worker_lease_cannot_publish_a_stale_edition(
        session, database, monkeypatch
    )


async def test_competing_publishers_with_different_keys_get_sequential_numbers(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_competing_publishers_with_different_keys_get_sequential_numbers(
        session, database
    )


async def test_post_commit_rerun_of_same_job_is_one_edition(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_post_commit_rerun_of_same_job_is_one_edition(session, database)
