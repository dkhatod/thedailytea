"""A source's names, against a real Postgres (ADR-0095 §2, §3, §7).

Two things are proven here: the repository's three name methods are scoped to
the caller (another user's source is `NotFoundError`, never a write), and
`run_ingest` lifts the run's first stated `payload.source_name` onto the source
only when a run states one.

Marked `slow`: the scope is a WHERE clause in Postgres, and the lift runs the
same store path a worker runs.
"""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest
from app.repositories.errors import NotFoundError
from app.repositories.source_names import SourceNameRepository
from app.services.ingest import run_ingest
from tests.compose_fixtures import seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow


def _item(*, source_name: str | None, external_id: str = "one") -> dict[str, object]:
    payload: dict[str, object] = {"body": [{"kind": "paragraph", "text": "Body."}]}
    if source_name is not None:
        payload["source_name"] = source_name
    return {
        "type": "article",
        "schema_version": 1,
        "external_id": external_id,
        "title": "One",
        "url": "https://example.com/one",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
        "payload": payload,
    }


def _plugin(items: list[dict[str, object]]) -> LoadedPlugin:
    module = types.ModuleType("namesdemo")

    async def fetch(ctx, config) -> object:
        return items

    module.fetch = fetch  # type: ignore[attr-defined]
    return LoadedPlugin(
        manifest=PluginManifest(
            id="namesdemo",
            name="Names Demo",
            version="1",
            sdk=">=1.0,<2.0",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("namesdemo"),
    )


async def _source(session: AsyncSession, user_id: uuid.UUID, alias: str = "names") -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias=alias)
    await session.execute(
        text("UPDATE sources SET plugin_id = 'namesdemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def _run(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    items: list[dict[str, object]],
):
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"namesdemo": _plugin(items)},
            http=http,
        )
    await session.commit()
    return result


async def _stated_name(session: AsyncSession, source_id: uuid.UUID) -> str | None:
    row = await session.execute(
        text("SELECT stated_name FROM sources WHERE id = :id"), {"id": source_id}
    )
    return row.scalar_one()


# --- The lift: a run's stated name reaches the source ---------------------------


async def test_a_successful_run_lifts_the_first_stated_name(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)

    result = await _run(
        session,
        user_id,
        source_id,
        [_item(source_name="  The Example  "), _item(source_name="Later", external_id="two")],
    )

    assert result.status == "ok"
    assert await _stated_name(session, source_id) == "The Example"


async def test_a_run_that_states_no_name_leaves_the_last_one_alone(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    names = SourceNameRepository(session, user_id=user_id)
    await names.set_stated_name(source_id=source_id, stated_name="Last Known")

    result = await _run(session, user_id, source_id, [_item(source_name=None)])

    assert result.status == "ok"
    assert await _stated_name(session, source_id) == "Last Known"


async def test_a_failed_run_lifts_nothing(session: AsyncSession, cleanup: list[uuid.UUID]) -> None:
    """A typed failure has no items, so it cannot teach the source a name."""
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)

    module = types.ModuleType("namesdemo")

    async def fetch(ctx, config) -> object:
        from app.plugins.sdk import TypedFailure

        return TypedFailure("unreachable", "host down")

    module.fetch = fetch  # type: ignore[attr-defined]
    plugin = LoadedPlugin(
        manifest=PluginManifest(
            id="namesdemo",
            name="Names Demo",
            version="1",
            sdk=">=1.0,<2.0",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("namesdemo"),
    )
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"namesdemo": plugin},
            http=http,
        )

    assert result.status == "failed"
    assert await _stated_name(session, source_id) is None


# --- The repository: every method is scoped ------------------------------------


async def test_another_users_source_is_not_found(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    cleanup.extend([alice, bob])
    bob_source = await _source(session, bob, alias="bobs")
    alice_names = SourceNameRepository(session, user_id=alice)

    with pytest.raises(NotFoundError):
        await alice_names.get_name_parts(bob_source)
    with pytest.raises(NotFoundError):
        await alice_names.set_stated_name(source_id=bob_source, stated_name="Stolen")
    with pytest.raises(NotFoundError):
        await alice_names.set_display_alias(source_id=bob_source, name="Stolen")

    # Bob's row is untouched.
    parts = await SourceNameRepository(session, user_id=bob).get_name_parts(bob_source)
    assert parts.stated_name is None
    assert parts.display_alias is None


async def test_an_alias_round_trips_and_resets(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    names = SourceNameRepository(session, user_id=user_id)

    await names.set_display_alias(source_id=source_id, name="  The Verge  ")
    assert (await names.get_name_parts(source_id)).display_alias == "The Verge"

    await names.set_display_alias(source_id=source_id, name=None)
    assert (await names.get_name_parts(source_id)).display_alias is None


@pytest.mark.parametrize("bad", ["", "   ", "x" * 61])
async def test_a_blank_or_over_long_alias_is_refused(
    session: AsyncSession, cleanup: list[uuid.UUID], bad: str
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    names = SourceNameRepository(session, user_id=user_id)

    with pytest.raises(ValueError):
        await names.set_display_alias(source_id=source_id, name=bad)
