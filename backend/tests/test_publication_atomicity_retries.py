"""Publication retries: stale decisions discard the compose and retry under the lock."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.test_publication_atomicity import (
    assert_case_changed_section_during_plan_discards_stale_and_retries,
    assert_case_changed_source_config_during_plan_discards_stale_and_retries,
    assert_case_changed_zone_during_plan_recomputes_the_manual_day,
    assert_case_stale_inputs_exhausted_retries_raise_a_typed_reason,
)

pytestmark = pytest.mark.slow


async def test_changed_source_config_during_plan_discards_stale_and_retries(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_changed_source_config_during_plan_discards_stale_and_retries(
        session, database
    )


async def test_changed_section_during_plan_discards_stale_and_retries(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_changed_section_during_plan_discards_stale_and_retries(session, database)


async def test_changed_zone_during_plan_recomputes_the_manual_day(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_changed_zone_during_plan_recomputes_the_manual_day(session, database)


async def test_stale_inputs_exhausted_retries_raise_a_typed_reason(
    session: AsyncSession, database: Database
) -> None:
    await assert_case_stale_inputs_exhausted_retries_raise_a_typed_reason(session, database)
