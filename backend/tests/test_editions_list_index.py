"""The editions list query (GET /v1/profiles/{id}/editions) filters on
(profile_id, user_id) and paginates keyset-style on (composed_at DESC, id
DESC). A composite index must exist for that pagination to stay cheap as
editions accumulate (TASK-DK0003 review).

The `session` fixture skips (not fails) when `TEST_DATABASE_URL` is unset.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

pytestmark = pytest.mark.slow


async def test_editions_list_index_exists(session: AsyncSession) -> None:
    indexdef = await session.scalar(
        text(
            "SELECT indexdef FROM pg_indexes"
            " WHERE tablename = 'editions' AND indexname = 'editions_list_idx'"
        )
    )
    assert indexdef is not None, "editions_list_idx missing; run alembic upgrade head"
