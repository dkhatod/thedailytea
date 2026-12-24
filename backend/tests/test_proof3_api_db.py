"""Proof 3 backend API: clock facts, stored local_date, Home observation, no clock injection."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import event, text

from app.db import Database
from app.services.composer_record import CURRENT_VERSION
from tests.clock_fakes import FixedClock
from tests.compose_fixtures import link_source, seed_item, seed_source
from tests.feeds import sign_up
from tests.fixtures_app import app_client, app_with_client
from tests.manifest_rows import manifest_json

pytestmark = pytest.mark.slow

NY_7AM = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5],
    "time": "07:00",
    "timezone": "America/New_York",
}
COOKIE = "tdt_session"


@asynccontextmanager
async def _client(database: Database, clock: FixedClock) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database, clock=clock) as client:
        yield client


async def _paper(client: httpx.AsyncClient, users: list[str]) -> dict:
    await sign_up(client, users)
    response = await client.get("/v1/profiles/default")
    assert response.status_code == 200, response.text
    return response.json()


async def _user_id(database: Database, paper: str) -> uuid.UUID:
    async with database.session_factory() as s:
        return (
            await s.execute(text("SELECT user_id FROM papers WHERE id = :p"), {"p": paper})
        ).scalar_one()


async def _set_schedule(
    database: Database, paper: str, schedule: dict, next_compose_at: datetime | None = None
) -> None:
    async with database.session_factory() as s:
        await s.execute(
            text(
                "UPDATE papers SET schedule = CAST(:s AS jsonb), next_compose_at = :n WHERE id = :p"
            ),
            {"s": json.dumps(schedule), "n": next_compose_at, "p": paper},
        )
        await s.commit()


async def _insert_edition(
    database: Database,
    paper: str,
    *,
    number: int,
    local_date: date,
    composed_at: datetime,
    version: str = CURRENT_VERSION,
    with_item: bool = False,
) -> uuid.UUID:
    user_id = await _user_id(database, paper)
    version_id = None
    async with database.session_factory() as s:
        if with_item:
            source_id = await seed_source(s, user_id=user_id, alias=f"a{number}")
            await link_source(
                s,
                user_id=user_id,
                profile_id=uuid.UUID(paper),
                source_id=source_id,
                alias=f"a{number}",
            )
            _item_id, version_id = await seed_item(
                s,
                user_id=user_id,
                source_id=source_id,
                external_id=f"e{number}",
                title=f"Story {number}",
                url=f"https://example.test/{number}",
                published_at=composed_at - timedelta(minutes=5),
            )
        edition_id = uuid.uuid4()
        await s.execute(
            text(
                "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
                " style_snapshot, source_snapshot, composition_plan, composition_version,"
                " plan_schema_version, renderer_version, artifact_manifest, page_count,"
                " cut_window_count, cut_seen_count, user_id)"
                " VALUES (:e, :p, :n, :d, :at, 'manual', CAST('{}' AS jsonb),"
                " CAST('{}' AS jsonb), CAST('{}' AS jsonb), :v, 13, 'page-plan/13',"
                " CAST(:m AS jsonb), 1, 0, 0, :u)"
            ),
            {
                "e": edition_id,
                "p": paper,
                "n": number,
                "d": local_date,
                "at": composed_at,
                "v": version,
                "u": user_id,
                "m": manifest_json(
                    edition_id=edition_id,
                    paper_id=uuid.UUID(paper),
                    number=number,
                    local_date=local_date,
                    composed_at=composed_at,
                    composition_version=version,
                    plan_schema_version=13,
                    renderer_version="page-plan/13",
                ),
            },
        )
        if with_item:
            assert version_id is not None
            await s.execute(
                text(
                    "INSERT INTO edition_items (edition_id, rundown_group, position,"
                    " item_version_id, reasons, user_id)"
                    " VALUES (:e, 'lead', 0, :v,"
                    ' CAST(\'[{"kind":"test","code":"kept","params":{}}]\' AS jsonb), :u)'
                ),
                {"e": edition_id, "v": version_id, "u": user_id},
            )
        await s.commit()
    return edition_id


def _iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_paper_and_status_expose_captured_clock_zone_today_and_unavailable(
    database: Database, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _alive(*_args: object, **_kwargs: object) -> bool:
        return True

    monkeypatch.setattr("app.services.paper_status.worker_is_alive", _alive)
    # why: 2026-10-13 03:30Z is Oct 12 in New York · proof3
    now = datetime(2026, 10, 13, 3, 30, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        paper = await _paper(client, users)
        assert paper["timezone"] == "UTC"
        assert _iso(paper["as_of"]) == now
        assert paper["today"] == "2026-10-13"
        await _set_schedule(database, paper["id"], NY_7AM, now + timedelta(hours=1))
        owned = await client.get(f"/v1/profiles/{paper['id']}")
        assert owned.status_code == 200, owned.text
        assert owned.json()["timezone"] == "America/New_York"
        assert _iso(owned.json()["as_of"]) == now
        assert owned.json()["today"] == "2026-10-12"
        status = await client.get(f"/v1/profiles/{paper['id']}/status")
        assert status.status_code == 200, status.text
        assert _iso(status.json()["as_of"]) == now
        assert status.json()["status"] is None
        broken = {**NY_7AM, "timezone": "Mars/Olympus"}
        await _set_schedule(database, paper["id"], broken, now + timedelta(hours=1))
        bad_paper = (await client.get(f"/v1/profiles/{paper['id']}")).json()
        assert bad_paper["timezone"] is None and bad_paper["today"] is None
        bad_status = (await client.get(f"/v1/profiles/{paper['id']}/status")).json()
        assert _iso(bad_status["as_of"]) == now
        assert bad_status["status"] == {
            "kind": "paper_status",
            "code": "unavailable",
            "params": {"ref": "invalid_timezone"},
        }


async def test_edition_list_lookup_and_detail_expose_stored_local_date_and_keep_304(
    database: Database, users: list[str]
) -> None:
    now = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        paper = await _paper(client, users)
        edition = await _insert_edition(
            database, paper["id"], number=1, local_date=date(2026, 10, 12), composed_at=now
        )
        listed = await client.get(f"/v1/profiles/{paper['id']}/editions")
        assert listed.status_code == 200, listed.text
        assert listed.json()["items"][0]["local_date"] == "2026-10-12"
        tag = listed.headers["etag"]
        cached = await client.get(
            f"/v1/profiles/{paper['id']}/editions", headers={"If-None-Match": tag}
        )
        assert cached.status_code == 304 and cached.content == b""
        lookup = await client.get(f"/v1/profiles/{paper['id']}/editions/by-number/1")
        assert lookup.status_code == 200, lookup.text
        assert lookup.json()["edition"]["local_date"] == "2026-10-12"
        detail = await client.get(f"/v1/editions/{edition}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["local_date"] == "2026-10-12"


async def test_home_observation_is_one_instant_and_bounded_at_10_and_400_editions(
    database: Database, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _alive(*_args: object, **_kwargs: object) -> bool:
        return True

    monkeypatch.setattr("app.services.paper_status.worker_is_alive", _alive)
    # why: Oct 12 in New York at this captured instant · proof3
    now = datetime(2026, 10, 13, 3, 30, tzinfo=UTC)
    async with app_with_client(database, clock=FixedClock(now)) as (app, client):
        paper = await _paper(client, users)
        await _set_schedule(database, paper["id"], NY_7AM, now + timedelta(days=1))
        today = date(2026, 10, 12)
        for n in range(1, 11):
            await _insert_edition(
                database,
                paper["id"],
                number=n,
                local_date=today if n <= 7 else date(2026, 10, 11),
                composed_at=(
                    now - timedelta(minutes=20 - n)
                    if n <= 7
                    else now - timedelta(days=1) - timedelta(minutes=n)
                ),
                with_item=n <= 3,
            )
        engine = app.state.engine.sync_engine
        statements: list[str] = []

        def count(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", count)
        ten_response = await client.get(f"/v1/profiles/{paper['id']}/home")
        ten_count = len(statements)
        statements.clear()
        for n in range(11, 401):
            await _insert_edition(
                database,
                paper["id"],
                number=n,
                local_date=date(2026, 10, 11),
                composed_at=now - timedelta(days=2) - timedelta(minutes=n),
            )
        many_response = await client.get(f"/v1/profiles/{paper['id']}/home")
        many_count = len(statements)
        event.remove(engine, "before_cursor_execute", count)
        assert ten_response.status_code == 200, ten_response.text
        assert many_response.status_code == 200, many_response.text
        ten = ten_response.json()
        many = many_response.json()
        assert ten["counts"] == {"fresh": 3, "quiet": 4}
        assert many["counts"] == {"fresh": 3, "quiet": 4}
        assert _iso(ten["paper"]["as_of"]) == now == _iso(ten["status"]["as_of"])
        assert _iso(many["paper"]["as_of"]) == now == _iso(many["status"]["as_of"])
        assert ten["paper"]["timezone"] == "America/New_York"
        assert ten["paper"]["today"] == "2026-10-12"
        assert ten["latest"]["local_date"] == "2026-10-12"
        assert "no-store" in ten_response.headers.get("cache-control", "")
        assert many_count == ten_count, (ten_count, many_count)
        async with database.session_factory() as s:
            independent = await s.execute(
                text(
                    "SELECT count(*) FILTER (WHERE c > 0), count(*) FILTER (WHERE c = 0)"
                    " FROM (SELECT e.id, (SELECT count(DISTINCT ei.item_version_id)"
                    " FROM edition_items ei WHERE ei.edition_id = e.id) AS c"
                    " FROM editions e WHERE e.paper_id = :p AND e.local_date = :d) x"
                ),
                {"p": paper["id"], "d": today},
            )
            fresh, quiet = independent.one()
        assert many["counts"] == {"fresh": fresh, "quiet": quiet}
        foreign = await client.get(f"/v1/profiles/{uuid.uuid4()}/home")
        assert foreign.status_code == 404


async def test_midnight_changes_counts_by_stored_local_date_not_utc(
    database: Database, users: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _alive(*_args: object, **_kwargs: object) -> bool:
        return True

    monkeypatch.setattr("app.services.paper_status.worker_is_alive", _alive)
    # why: two paper-local days around midnight in New York · proof3
    before = datetime(2026, 10, 12, 20, 0, tzinfo=UTC)
    after = datetime(2026, 10, 13, 6, 59, 30, tzinfo=UTC)
    async with _client(database, FixedClock(before)) as client:
        paper = await _paper(client, users)
        await _set_schedule(database, paper["id"], NY_7AM, after + timedelta(days=1))
        await _insert_edition(
            database,
            paper["id"],
            number=1,
            local_date=date(2026, 10, 12),
            composed_at=before - timedelta(hours=1),
            with_item=True,
        )
        await _insert_edition(
            database,
            paper["id"],
            number=2,
            local_date=date(2026, 10, 13),
            composed_at=before - timedelta(minutes=30),
            with_item=True,
        )
        token = client.cookies.get(COOKIE)
        first = (await client.get(f"/v1/profiles/{paper['id']}/home")).json()
    assert token is not None
    async with _client(database, FixedClock(after)) as client:
        client.cookies.set(COOKIE, token)
        second = (await client.get(f"/v1/profiles/{paper['id']}/home")).json()
    assert first["paper"]["today"] == "2026-10-12"
    assert first["counts"] == {"fresh": 1, "quiet": 0}
    assert second["paper"]["today"] == "2026-10-13"
    assert second["counts"] == {"fresh": 1, "quiet": 0}


async def test_another_users_paper_status_is_404(database: Database, users: list[str]) -> None:
    now = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        paper = await _paper(client, users)
        client.cookies.clear()
        await sign_up(client, users)
        response = await client.get(f"/v1/profiles/{paper['id']}/status")
        assert response.status_code == 404, response.text


async def test_production_ignores_header_query_cookie_and_body_clock_input(
    database: Database, users: list[str]
) -> None:
    async with app_client(database) as client:
        await sign_up(client, users)
        before = datetime.now(UTC)
        injected = "2030-06-01T12:00:00Z"
        response = await client.get(
            "/v1/profiles/default?clock=2030-06-01T12:00:00Z&now=2030-06-01T12:00:00Z",
            headers={"X-Clock": injected, "X-Now": injected, "Clock": injected},
            cookies={"clock-1893456000": "1", "tdt_clock": injected},
        )
        body = await client.post(
            "/v1/profiles",
            json={"name": "Clockless", "clock": injected, "as_of": injected, "now": injected},
        )
        after = datetime.now(UTC)
        for result in (response, body):
            observed = _iso(result.json()["as_of"])
            assert before - timedelta(seconds=5) <= observed <= after + timedelta(seconds=5)
            assert observed.year == before.year
