from __future__ import annotations

import datetime as dt
import json
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.account_erase import erase_account
from app.services.account_export import export_account
from app.services.musicbrainz import MusicBrainzPacer
from tests.fixtures_app import app_with_client
from tests.support import make_user

pytestmark = pytest.mark.slow

MBID = "a74b1b7f-71a5-4011-9441-d0b5e4122711"
OLD = "00000000-0000-4000-8000-000000000001"
OTHER = "b1392450-e666-3926-a536-22c65f834433"
URL = "/v1/me/music-follows"


async def reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session)
    raw, digest = __import__(
        "app.core.auth.tokens", fromlist=["new_session_token"]
    ).new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": dt.datetime.now(dt.UTC) + dt.timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)
    return user_id


def musicbrainz(handler):
    return lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))


def mb_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/ws/2/artist/":
        query = request.url.params["query"]
        if "Nobody" in query:
            return httpx.Response(200, json={"artists": []})
        if "Homonym" in query:
            return httpx.Response(
                200,
                json={
                    "artists": [
                        {"id": MBID, "name": "Homonym", "type": "Group", "score": 100},
                        {"id": OTHER, "name": "Homonym", "type": "Person", "score": 95},
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "artists": [
                    {
                        "id": MBID,
                        "name": "Radiohead",
                        "disambiguation": "UK rock band",
                        "type": "Group",
                        "country": "GB",
                        "life-span": {"begin": "1985"},
                        "score": 100,
                    }
                ]
            },
        )
    if path == "/ws/2/artist/" + OLD:
        return httpx.Response(
            200,
            json={
                "id": MBID,
                "name": "Radiohead",
                "disambiguation": "UK rock band",
                "type": "Group",
            },
        )
    if path == "/ws/2/artist/" + MBID:
        return httpx.Response(
            200,
            json={
                "id": MBID,
                "name": "Radiohead",
                "disambiguation": "UK rock band",
                "type": "Group",
            },
        )
    if path == "/ws/2/artist/" + OTHER:
        return httpx.Response(
            200, json={"id": OTHER, "name": "Other", "disambiguation": "", "type": "Person"}
        )
    return httpx.Response(404, json={"error": "Not Found"})


async def test_follows_roundtrip_isolation_export_and_erase(database, tmp_path: Path) -> None:
    async with app_with_client(database) as (app, client):
        app.state.musicbrainz_http_factory = musicbrainz(mb_handler)
        app.state.musicbrainz_pacer = MusicBrainzPacer(0.0)
        session = database.session_factory()
        async with session:
            user = await reader(client, session)
            first = await client.get(URL)
            assert first.status_code == 200
            assert first.headers["cache-control"] == "private, no-store"
            body = first.json()
            assert body["user_id"] == str(user)
            assert body["saved"] is False
            assert body["follows"] == {"schema": 1, "artists": []}
            token = body["write_token"]
            headers = {"X-Music-Follows-Token": token}
            saved = await client.put(
                URL,
                json={
                    "schema": 1,
                    "artists": [
                        {"mbid": MBID, "name": "Radiohead", "disambiguation": "UK rock band"}
                    ],
                },
                headers=headers,
            )
            assert saved.status_code == 200
            assert saved.json()["saved"] is True
            rows = saved.json()["follows"]["artists"]
            assert rows[0]["mbid"] == MBID
            assert rows[0]["name"] == "Radiohead"
            assert rows[0]["disambiguation"] == "UK rock band"
            assert rows[0]["added_via"] == "manual"
            assert rows[0]["added_at"]
            assert saved.headers["cache-control"] == "private, no-store"
            missing = await client.put(URL, json={"schema": 1, "artists": []})
            assert missing.status_code == 409
            assert missing.json()["code"] == "music_follows_session_mismatch"
            bad = await client.put(
                URL,
                json={"schema": 1, "artists": [{"mbid": "nope", "name": "x"}]},
                headers=headers,
            )
            assert bad.status_code == 422
            toggled = await client.put(
                URL,
                json={
                    "schema": 1,
                    "artists": [
                        {"mbid": MBID, "name": "Radiohead", "disambiguation": "UK rock band"}
                    ],
                },
                headers=headers,
            )
            assert toggled.json()["follows"]["artists"][0]["added_at"] == rows[0]["added_at"]
            exported = await export_account(session, user_id=user)
            assert (
                exported["packet"]["preferences"]["music_follows"][0]["artists"][0]["mbid"] == MBID
            )
            assert "spotify" not in json.dumps(exported, default=str).lower()
            counts = await erase_account(
                session, user_id=user, tombstone_path=tmp_path / "erasure-tombstones.jsonl"
            )
            assert counts["music_follows"] == 1
            assert (
                await session.scalar(
                    text("SELECT count(*) FROM music_follows WHERE user_id=:u"), {"u": user}
                )
                == 0
            )
            client.cookies.clear()
            second = await reader(client, session)
            assert (await client.get(URL)).json()["follows"] == {"schema": 1, "artists": []}
            assert second != user
            rejected = await client.put(URL, json={"schema": 1, "artists": []}, headers=headers)
            assert rejected.status_code == 409
            assert "Radiohead" not in rejected.text
            assert (await client.get(URL)).headers["cache-control"] == "private, no-store"


async def test_import_resolves_candidates_requires_confirmation_and_merges_redirect(
    database,
) -> None:
    async with app_with_client(database) as (app, client):
        app.state.musicbrainz_http_factory = musicbrainz(mb_handler)
        app.state.musicbrainz_pacer = MusicBrainzPacer(0.0)
        session = database.session_factory()
        async with session:
            await reader(client, session)
            token = (await client.get(URL)).json()["write_token"]
            resolve = await client.post(
                URL + "/import/resolve",
                json={"format": "text", "text": f"Homonym\nRadiohead | {OLD}\nUnknown | {OTHER}"},
            )
            assert resolve.status_code == 200
            assert resolve.headers["cache-control"] == "private, no-store"
            rows = resolve.json()["rows"]
            assert rows[0]["status"] == "needs_confirmation"
            assert [c["mbid"] for c in rows[0]["candidates"]] == [MBID, OTHER]
            assert rows[0]["artist"] is None
            assert rows[1]["status"] == "resolved"
            assert rows[1]["artist"] == {
                "mbid": MBID,
                "name": "Radiohead",
                "disambiguation": "UK rock band",
            }
            assert rows[1]["redirected_from"] == OLD
            assert rows[2]["status"] == "resolved"
            assert rows[2]["artist"]["mbid"] == OTHER
            empty = await client.post(URL + "/import/resolve", json={"text": "Nobody"})
            assert empty.json()["rows"][0]["status"] == "not_found"
            csv = await client.post(
                URL + "/import/resolve", json={"format": "csv", "text": "name,mbid\nRadiohead,"}
            )
            assert csv.json()["rows"][0]["status"] == "needs_confirmation"
            commit_missing = await client.post(URL + "/import/commit", json={"mbids": [MBID]})
            assert commit_missing.status_code == 409
            commit = await client.post(
                URL + "/import/commit",
                json={"mbids": [OLD, MBID, OTHER]},
                headers={"X-Music-Follows-Token": token},
            )
            assert commit.status_code == 200
            artists = commit.json()["follows"]["artists"]
            assert [row["mbid"] for row in artists] == [MBID, OTHER]
            assert artists[0]["name"] == "Radiohead"
            assert artists[0]["added_via"] == "manual"
            assert all(row["mbid"] not in (OLD,) for row in artists)
            again = await client.post(
                URL + "/import/commit",
                json={"mbids": [MBID]},
                headers={"X-Music-Follows-Token": token},
            )
            assert len(again.json()["follows"]["artists"]) == 2
            unknown = await client.post(
                URL + "/import/commit",
                json={"mbids": ["00000000-0000-4000-8000-000000000099"]},
                headers={"X-Music-Follows-Token": token},
            )
            assert unknown.status_code == 422


async def test_music_follows_database_constraints(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await reader(client, session)
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                text(
                    "INSERT INTO music_follows (user_id, schema_version, artists)"
                    " VALUES (:u, 2, '[]'::jsonb)"
                ),
                {"u": user},
            )
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                text(
                    "INSERT INTO music_follows (user_id, schema_version, artists)"
                    " VALUES (:u, 1, '{}'::jsonb)"
                ),
                {"u": user},
            )
    cleared = await client.put(
        URL,
        json={"schema": 1, "artists": []},
        headers={"X-Music-Follows-Token": (await client.get(URL)).json()["write_token"]},
    )
    assert cleared.status_code == 200
    assert cleared.json()["follows"] == {"schema": 1, "artists": []}


async def test_music_follows_requires_auth_and_same_origin(client: httpx.AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL + "/import/resolve", json={"text": "x"})).status_code == 401
