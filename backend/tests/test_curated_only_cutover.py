"""The curated-only service contract (ADR-0088 amendment 09; S2).

The compose service is curated-only: a draft `layout`, a `sketch` or a desk-less
`fullest` is refused with the structured `{kind, code, params}` reason, never a
silent fallback to another engine. Every check happens before any read, so these
pin the contract without a database.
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


def _service() -> ComposeService:
    return ComposeService(cast("AsyncSession", object()))


def _reason(question: str) -> dict[str, object]:
    return {
        "kind": "composer",
        "code": "curated-question-refused",
        "params": {"question": question},
    }


async def test_plan_refuses_a_draft_layout_with_a_reason() -> None:
    with pytest.raises(CuratedQuestionRefused) as refused:
        await _service().plan(
            uuid.uuid4(), now=NOW, trigger="preview", layout={"schema": 3, "sections": []}
        )
    assert refused.value.reason == _reason("layout")


async def test_plan_refuses_sketch_with_a_reason() -> None:
    with pytest.raises(CuratedQuestionRefused) as refused:
        await _service().plan(uuid.uuid4(), now=NOW, trigger="preview", sketch=True)
    assert refused.value.reason == _reason("sketch")


async def test_plan_refuses_fullest_without_a_desk_with_a_reason() -> None:
    with pytest.raises(CuratedQuestionRefused) as refused:
        await _service().plan(uuid.uuid4(), now=NOW, trigger="preview", fullest=True)
    assert refused.value.reason == _reason("fullest")
