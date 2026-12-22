"""Shared helpers for tests that ingest feeds through the real stack.

Only the network is faked: `FakeWeb` serves feed bodies through the fetch-layer guard,
answers DNS with a public address, and `fixtures_db.py`/`fixtures_app.py` hold
the fixtures, imported by `conftest.py`."""

from __future__ import annotations

import asyncio
import datetime as dt
import uuid
from pathlib import Path

import httpx2 as httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.fetch import build_client
from tests.support import TEST_PASSWORD

REPO_ROOT = Path(__file__).resolve().parents[2]
PUBLIC = "93.184.215.14"


# A fixed clock for feed timestamps. Each post's publish time depends only on
# its slug, never on its position in the feed: a real feed does not re-date old
# posts when a new one is added, and a changed date is a real content change.
_BASE = dt.datetime.now(dt.UTC).replace(microsecond=0)
_PUBLISHED: dict[str, dt.datetime] = {}


def _published(slug: str) -> dt.datetime:
    return _PUBLISHED.setdefault(slug, _BASE - dt.timedelta(hours=len(_PUBLISHED) + 1))


def feed(*posts: tuple[str, str], generator: str | None = None) -> bytes:
    """An RSS document with `(slug, title)` posts, each with a stable, recent date.

    Every post carries `content:encoded`: full content only (ADR-0010), so a
    description-only entry is not an item. `generator="Substack"` makes it a
    feed the `substack` plugin filters for paid posts (ADR-0043).
    """
    channel_generator = f"<generator>{generator}</generator>" if generator else ""
    items = "".join(
        f"<item><title>{title}</title>"
        f"<link>https://demo.substack.com/p/{slug}</link>"
        f"<guid isPermaLink='false'>{slug}</guid>"
        f"<pubDate>{_published(slug).strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate>"
        f"<content:encoded><![CDATA[<p>Body of {title}.</p>]]></content:encoded>"
        "</item>"
        for slug, title in posts
    )
    return (
        "<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/'>"
        f"<channel><title>Demo</title>{channel_generator}{items}</channel></rss>"
    ).encode()


class FakeWeb:
    """One body per host, or per `host + path` (e.g. a Substack's
    `demo.substack.com/api/v1/archive`), which wins over the host's.
    `None` answers 500; `"hang"` never answers."""

    def __init__(self) -> None:
        self.bodies: dict[str, bytes | str | None] = {}
        self.requests: list[str] = []  # hosts, in request order

    async def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.url.host)
        host = request.url.host
        path_key = f"{host}{request.url.path}"
        body = self.bodies[path_key] if path_key in self.bodies else self.bodies.get(host)
        if body == "hang":
            await asyncio.sleep(60)
        if not isinstance(body, bytes):
            return httpx.Response(500)
        return httpx.Response(200, content=body)

    async def resolve(self, host: str, port: int) -> list[str]:
        return [PUBLIC]

    def client(self) -> httpx.AsyncClient:
        return build_client(inner=httpx.MockTransport(self.handler), resolver=self.resolve)


# Child tables first: the user-scoped foreign keys are RESTRICT.
OWNED_TABLES = (
    "connection_states",
    "connections",
    "jobs",
    "profile_item_seen",
    "edition_cuts",
    "edition_items",
    "editions",
    "item_versions",
    "items",
    "source_runs",
    "profile_sources",
    "profiles",
    "sources",
    "sessions",
)


async def purge(session: AsyncSession, username: str) -> None:
    row = await session.execute(text("SELECT id FROM users WHERE username = :u"), {"u": username})
    uid = row.scalar_one_or_none()
    if uid is None:
        return
    for table in OWNED_TABLES:
        sql = f"DELETE FROM {table} WHERE user_id = :id"  # noqa: S608 - fixed table names
        await session.execute(text(sql), {"id": uid})
    await session.execute(text("DELETE FROM users WHERE id = :id"), {"id": uid})


async def sign_up(api: httpx.AsyncClient, users: list[str]) -> uuid.UUID:
    name = f"s{uuid.uuid4().hex[:12]}"
    users.append(name)
    r = await api.post("/v1/signup", json={"username": name, "password": TEST_PASSWORD})
    assert r.status_code == 201, r.text
    return uuid.UUID(r.json()["id"])
