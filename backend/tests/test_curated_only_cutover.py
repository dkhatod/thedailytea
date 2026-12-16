"""The curated-only service contract (ADR-0088 amendment 09; S2).

The compose service is curated-only: a draft `layout`, a `sketch` or a desk-less
`fullest` is refused with the structured `{kind, code, params}` reason, never a
silent fallback to another engine. Every check happens before any read, so this
pins the contract without a database.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from app.services.curated_compose import CuratedQuestionRefused

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("kwargs", "question"),
    [
        ({"sketch": True}, "sketch"),
        ({"layout": {"schema": 3, "sections": []}}, "layout"),
        ({"fullest": True}, "fullest"),
    ],
)
async def test_plan_refuses_legacy_questions_with_a_reason(
    kwargs: dict[str, object], question: str
) -> None:
    service = ComposeService(cast("AsyncSession", object()))
    with pytest.raises(CuratedQuestionRefused) as refused:
        await service.plan(uuid.uuid4(), now=NOW, trigger="preview", **kwargs)
    assert refused.value.reason == {
        "kind": "composer",
        "code": "curated-question-refused",
        "params": {"question": question},
    }
