"""Run-level fetch policy audit and render gating (real DB, synthetic plugin)."""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest, ProviderCapabilities, RenderedPage
from app.services.fetch_policy import set_fetch_policy
from app.services.ingest import run_ingest
from tests.compose_fixtures import seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

ITEM = {
    "type": "article",
    "schema_version": 1,
    "external_id": "one",
    "title": "One",
    "url": "https://example.com/one",
    "published_at": datetime(2026, 1, 1, tzinfo=UTC),
    "payload": {"body": [{"kind": "paragraph", "text": "Body."}]},
}


def _plugin(
    *, capabilities: ProviderCapabilities = ProviderCapabilities(render=True)
) -> LoadedPlugin:
    module = types.ModuleType("policydemo")

    async def fetch(ctx, config) -> object:
        page = await ctx.render("https://allevents.in/blacksburg/all")
        if isinstance(page, RenderedPage):
            return [ITEM]
        return page

    module.__dict__["fetch"] = fetch
    return LoadedPlugin(
        manifest=PluginManifest(
            id="policydemo",
            name="Policy Demo",
            version="1",
            sdk=">=1.7,<2.0",
            produces=("article@1",),
            capabilities=capabilities,
        ),
        module=module,
        source="builtin",
        path=Path("policydemo"),
    )


def _render():
    async def render(url: str, **_: object) -> RenderedPage:
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    return render


async def _source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias="policy")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'policydemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def _run(session, user_id, source_id, plugin):
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"policydemo": plugin},
            http=http,
            render=_render(),
        )
    await session.commit()
    return result


async def test_safe_default_refuses_render_and_records_safe_reason(session) -> None:
    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    result = await _run(session, user_id, source_id, _plugin())
    assert result.status == "failed"
    assert result.error_code == "unreachable"
    row = await session.execute(
        text(
            "SELECT fetch_policy, policy_reason, error_detail FROM source_runs"
            " WHERE source_id = :s ORDER BY id DESC LIMIT 1"
        ),
        {"s": source_id},
    )
    stored = row.mappings().one()
    assert stored["fetch_policy"] == "safe"
    assert stored["policy_reason"]["code"] == "safe_default"
    assert stored["error_detail"] == "stealth render requires explicit opt-out"


async def test_acknowledged_stealth_allows_render_and_is_audited(session) -> None:
    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    await set_fetch_policy(
        session,
        user_id=user_id,
        mode="stealth",
        acknowledge_warning=True,
        warning_version="stealth-fetch-v1",
    )
    await session.commit()
    result = await _run(session, user_id, source_id, _plugin())
    assert result.status == "ok"
    row = await session.execute(
        text(
            "SELECT fetch_policy, policy_reason FROM source_runs"
            " WHERE source_id = :s ORDER BY id DESC LIMIT 1"
        ),
        {"s": source_id},
    )
    stored = row.mappings().one()
    assert stored["fetch_policy"] == "stealth"
    assert stored["policy_reason"]["code"] == "stealth_opt_out_acknowledged"
    assert stored["policy_reason"]["params"]["warning_version"] == "stealth-fetch-v1"


async def test_undeclared_render_capability_is_refused_even_when_stealth(session) -> None:
    user_id = await make_user(session)
    source_id = await _source(session, user_id)
    await set_fetch_policy(
        session,
        user_id=user_id,
        mode="stealth",
        acknowledge_warning=True,
        warning_version="stealth-fetch-v1",
    )
    await session.commit()
    result = await _run(session, user_id, source_id, _plugin(capabilities=ProviderCapabilities()))
    assert result.status == "failed"
    detail = await session.scalar(
        text("SELECT error_detail FROM source_runs WHERE source_id = :s ORDER BY id DESC LIMIT 1"),
        {"s": source_id},
    )
    assert detail == "plugin did not declare the render capability"


async def test_one_accounts_stealth_choice_does_not_affect_another(session) -> None:
    owner = await make_user(session)
    other = await make_user(session)
    await set_fetch_policy(
        session,
        user_id=owner,
        mode="stealth",
        acknowledge_warning=True,
        warning_version="stealth-fetch-v1",
    )
    other_source = await _source(session, other)
    await session.commit()
    result = await _run(session, other, other_source, _plugin())
    assert result.status == "failed"
    detail = await session.scalar(
        text("SELECT error_detail FROM source_runs WHERE source_id = :s ORDER BY id DESC LIMIT 1"),
        {"s": other_source},
    )
    assert detail == "stealth render requires explicit opt-out"
