"""The compose source read retains per-paper desk membership."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.repositories.editions import EditionReadRepo


@pytest.mark.asyncio
async def test_source_read_returns_desk_and_scopes_paper_and_user() -> None:
    user_id, profile_id, source_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    session = AsyncMock()
    result = MagicMock()
    result.mappings.return_value = [
        {
            "source_id": source_id,
            "name": "News",
            "stated_name": None,
            "alias": "news",
            "priority": 1,
            "tags": [],
            "plugin_id": "rss",
            "desk": "local",
            "treatment": "list_only",
            "next_fetch_at": None,
        }
    ]
    session.execute.return_value = result
    sources = await EditionReadRepo(session).load_sources(profile_id=profile_id, user_id=user_id)
    assert sources[0].desk == "local"
    assert sources[0].treatment == "list_only"
    assert sources[0].plugin_id == "rss"
    statement, params = session.execute.call_args_list[0].args
    assert params == {"p": profile_id, "u": user_id}
    assert "ps.user_id = :u" in str(statement)
    assert "ps.paper_id = :p" in str(statement)
    runs_statement, run_params = session.execute.call_args_list[1].args
    assert run_params == {"u": user_id, "ids": [source_id]}
    assert "source_runs WHERE user_id = :u" in str(runs_statement)
