"""One round-trip for the settings read (TASK-DK0064). Pure; no database.

The cost of opening the card is the cloud round-trip count, not the SQL.
This pins the settings read to exactly one `session.execute`, keeps the
error order (404 before settings-unavailable), and keeps secrets out of the
ordinary `Source`.
"""

from __future__ import annotations

import uuid
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.errors import NotFoundError
from app.repositories.sources import SourceRepository, SourceSettingsBundle
from app.services.plugins import SettingsUnavailableError
from app.services.source_settings import get_source_settings

# The repository and service type their session as `AsyncSession`; the tests
# pass a recording fake, and the `cast` says exactly that.
FakeSession = AsyncSession

KEY = "k" * 48
USER = uuid.uuid4()
SOURCE_ID = uuid.uuid4()
SCHEMA = {"type": "object", "properties": {"url": {"type": "string"}}}


def _record(**overrides) -> dict:
    base = {
        "id": SOURCE_ID,
        "plugin_id": "rss",
        "name": "Feed",
        "config": {"url": "https://example.com/feed"},
        "tags": ["substack"],
        "enabled": True,
        "archived": False,
        "health": "unknown",
        "consecutive_failures": 0,
        "secrets_encrypted": None,
        "config_schema": SCHEMA,
    }
    base.update(overrides)
    return base


class _Rows:
    """Just enough of a SQLAlchemy result for the repository's accessors."""

    def __init__(self, records: list[dict]) -> None:
        self._records = records

    def mappings(self) -> _Rows:
        return self

    def first(self) -> dict | None:
        return self._records[0] if self._records else None


class RecordingSession:
    def __init__(self, records: list[dict]) -> None:
        self.records = records
        self.calls = 0
        self.sql: list[str] = []

    async def execute(self, stmt: object, params: object | None = None) -> _Rows:
        self.calls += 1
        self.sql.append(str(stmt))
        return _Rows(self.records)


async def test_the_settings_read_is_one_round_trip() -> None:
    session = RecordingSession([_record()])
    result = await get_source_settings(
        cast(AsyncSession, session), user_id=USER, source_id=SOURCE_ID, secrets_key=KEY
    )

    assert session.calls == 1, f"expected one data round-trip, made {session.calls}: {session.sql}"
    assert result.source.id == SOURCE_ID
    assert result.source.config == {"url": "https://example.com/feed"}
    assert result.source.health == "unknown"
    assert result.schema is SCHEMA
    assert result.secrets_set == {}


async def test_the_bundle_keeps_secrets_out_of_the_source() -> None:
    """`Source` must not gain a secrets field: the ciphertext rides the bundle only."""
    bundle = await SourceRepository(
        cast(AsyncSession, RecordingSession([_record()])), user_id=USER
    ).get_settings_bundle(SOURCE_ID)
    assert isinstance(bundle, SourceSettingsBundle)
    assert not hasattr(bundle.source, "secrets")
    assert bundle.secrets_encrypted is None


async def test_a_missing_source_is_404_before_anything_else() -> None:
    session = RecordingSession([])
    with pytest.raises(NotFoundError):
        await get_source_settings(
            cast(AsyncSession, session), user_id=USER, source_id=SOURCE_ID, secrets_key=KEY
        )
    assert session.calls == 1


async def test_an_unloaded_plugin_is_settings_unavailable_not_500() -> None:
    session = RecordingSession([_record(config_schema=None)])
    with pytest.raises(SettingsUnavailableError):
        await get_source_settings(
            cast(AsyncSession, session), user_id=USER, source_id=SOURCE_ID, secrets_key=KEY
        )
