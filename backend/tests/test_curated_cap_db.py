"""The real repository-to-editor path accounts for source-cap exclusions."""

from types import SimpleNamespace

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import Profile
from app.services import curated_compose
from tests.support import make_user
from tests.test_curated_compose_db import NOW, paper

pytestmark = pytest.mark.slow


async def test_capped_remainder_through_database_and_editor(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = await make_user(session)
    profile_id = await paper(session, user_id=user_id, items=43)
    captured = []

    def capture_plans(*, editorial, **_):
        captured.append(editorial)
        return SimpleNamespace()

    # Keep flow out of this DB-to-editor test: it is the next workbench step.
    monkeypatch.setattr(curated_compose, "compose_plans", capture_plans)
    service = curated_compose.CuratedComposeService(session, user_id=user_id)
    result = await service.run(Profile(profile_id, user_id, "Paper", {"timezone": "UTC"}), now=NOW)
    plan = captured[0]
    capped = [m for m in plan.rundown_more if m.capped_count]
    assert len(capped) == 1
    assert capped[0].count == capped[0].capped_count == 3
    assert capped[0].desk_id is None and capped[0].item_ids == []
    assert len(plan.desk_reasons) == 40
    assert len(result.left_out) == 3
    assert {entry["item_id"] for entry in result.left_out}.isdisjoint(plan.desk_reasons)
    assert all(
        entry["reason"]
        == {
            "kind": "refusal",
            "code": "pool.source_cap",
            "params": {"source_id": capped[0].source_id, "count": 3},
        }
        for entry in result.left_out
    )
