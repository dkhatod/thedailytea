"""The edition preview (ADR-0043; TASK-DK0103).

**Written before the implementation** (TDD). Marked `slow`: the guarantee is
that a preview and a compose read the same pool and run the same solver.

The contract:

- `POST /v1/profiles/{id}/editions/preview` draws the edition a submitted
  layout would make and writes nothing: no edition, no item, no cut, no seen
  row, and it does not consume an edition number.
- The drawn page equals the page the composer prints for that layout.
- A layout that would not save is refused the same way a save refuses it.
- Another user's paper is 404, never 403.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import cast

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.errors import EditionPageLimitError
from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

# The preview runs on the real clock, because the edition it predicts will be
# composed then too. The fixtures are relative to it for the same reason.
NOW = datetime.now(UTC)
COOKIE = "tdt_session"

LAYOUT = {
    "schema": 3,
    "name": "Front page",
    "sections": [
        {
            "key": "front",
            "title": "Front Page",
            "pages": 1,
            "feed": {},
            "window": "7d",
            "blocks": [
                {"key": "lead", "style": "lead", "max": 1},
                {"key": "rail", "style": "brief", "max": 2},
            ],
        }
    ],
}


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.commit()


async def _auth_cookie(
    client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


async def _paper(
    session: AsyncSession, user_id: uuid.UUID, *, layout: dict | None = None
) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id, layout=layout)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    for index in range(3):
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"a{index}",
            title=f"Alpha {index}",
            url=f"https://a.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
            payload={"body": [{"kind": "paragraph", "text": "Sample copy."}]},
        )
    await session.commit()
    return profile


async def _counts(session: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
    """Rows **this test's user** owns in every table a compose writes, so "writes nothing"
    is one compare.

    Scoped to the user, because a table's total is not this test's evidence: another suite
    composing on the shared test database moves it, and the compare then fails about the
    other test's rows (`editions: 62018 != 62010`). Rules are repo-scoped anyway, so a row
    this act wrote for this user is the whole claim; a row for another user was not ours to
    count.
    """
    statements = {
        "editions": "SELECT count(*) FROM editions WHERE user_id = :u",
        "edition_items": "SELECT count(*) FROM edition_items WHERE user_id = :u",
        "edition_cuts": "SELECT count(*) FROM edition_cuts WHERE user_id = :u",
        "profile_item_seen": "SELECT count(*) FROM profile_item_seen WHERE user_id = :u",
    }
    return {
        table: int(await session.scalar(text(statement), {"u": user_id}) or 0)
        for table, statement in statements.items()
    }


def _page(entries: list[dict]) -> list[tuple]:
    """What a reader would see: where each item prints, not which row it is."""
    return [
        (
            entry["section_key"],
            entry["position"],
            entry["page"],
            entry["row"],
            entry["col"],
            entry["col_span"],
            entry["row_span"],
            entry["block_key"],
            entry["role"],
            entry["title"],
            (entry.get("display") or {}).get("look"),
        )
        for entry in entries
    ]


async def test_preview_page_limit_is_a_specific_problem_and_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Asserts about the acting user's own rows, so another suite's compose cannot move it."""
    user = await make_user(session)
    profile = await _paper(session, user)
    await _auth_cookie(client, session, user)
    before = await _counts(session, user)

    async def fail(*args: object, **kwargs: object) -> None:
        raise EditionPageLimitError()

    monkeypatch.setattr("app.services.compose.ComposeService.plan", fail)
    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "edition_page_limit"
    assert "page limit" in response.json()["detail"]
    assert await _counts(session, user) == before


async def test_a_preview_says_which_posts_the_paper_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The counts the settings surface turns into a sentence (ADR-0070).

    A section that prints nothing because its source's posts could not be proven
    is the one case the fill line cannot explain by itself, so the preview
    carries the refusal per source.
    """
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user, layout=LAYOUT)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    await link_source(session, user_id=user, profile_id=profile, source_id=source_id, alias="alpha")

    def payload(text: str, paywall: dict[str, object]) -> dict[str, object]:
        return {
            "summary": f"Deck of {text}",
            "body": [{"kind": "paragraph", "text": f"Body of {text}."}],
            "paywall": paywall,
        }

    for index, (title, claim) in enumerate(
        [
            ("Free post", {"state": "free", "body": "full"}),
            ("Paid post", {"state": "paid", "body": "preview"}),
            ("Unproven", {"state": "unverified", "body": "unknown"}),
        ]
    ):
        await seed_item(
            session,
            user_id=user,
            source_id=source_id,
            external_id=f"p{index}",
            title=title,
            url=f"https://a.example/p{index}",
            published_at=NOW - timedelta(hours=index + 1),
            payload=payload(title.lower(), cast("dict[str, object]", claim)),
        )
    await session.commit()
    await _auth_cookie(client, session, user)

    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert [item["title"] for item in body["items"]] == ["Free post"]
    assert body["frozen_sources"]["alpha"]["paywall"] == {
        "printable": 1,
        "refused_paid": 1,
        "refused_unverified": 1,
    }


HELD_BACK_LAYOUT = {
    "schema": 3,
    "name": "Front page",
    "sections": [
        {
            "key": "front",
            "title": "Front Page",
            "pages": 1,
            "feed": {"aliases": ["alpha"]},
            "window": "7d",
            "blocks": [{"key": "lead", "style": "lead", "max": 3}],
        }
    ],
}


async def test_the_held_back_count_is_scoped_to_the_section(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The line beside a section describes *that* section (ADR-0070).

    A refused post the paper would never have used is not held back from it:
    one outside the window, one already printed, and one from a source the
    section does not draw on must all stay out of the count.
    """
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user, layout=HELD_BACK_LAYOUT)
    alpha = await seed_source(session, user_id=user, alias="alpha")
    beta = await seed_source(session, user_id=user, alias="beta")
    for source_id, alias in ((alpha, "alpha"), (beta, "beta")):
        await link_source(
            session, user_id=user, profile_id=profile, source_id=source_id, alias=alias
        )

    def refused(text: str, state: str = "unverified") -> dict[str, object]:
        return {
            "body": [{"kind": "paragraph", "text": f"Body of {text}."}],
            "paywall": {"state": state, "body": "unknown" if state == "unverified" else "preview"},
        }

    printed = await seed_item(
        session,
        user_id=user,
        source_id=alpha,
        external_id="seen",
        title="Seen post",
        url="https://a.example/seen",
        published_at=NOW - timedelta(hours=4),
        payload=refused("seen post"),
    )
    # `profile_item_seen`: the paper printed this item in an earlier edition, so
    # it is not held back from this one. The row needs a real edition (FK).
    edition_id = await session.scalar(
        text(
            "INSERT INTO editions"
            " (profile_id, number, local_date, composed_at, trigger, status,"
            "  frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:p, 1, current_date, now(), 'manual', 'ready',"
            "  '{\"schema\": 1}', '{}', 'v1', :u) RETURNING id"
        ),
        {"p": profile, "u": user},
    )
    await session.execute(
        text(
            "INSERT INTO profile_item_seen"
            " (profile_id, item_id, first_edition_id, canonical_url,"
            "  canonical_url_version, user_id)"
            " VALUES (:p, :i, :e, 'https://a.example/seen', 1, :u)"
        ),
        {"p": profile, "i": printed[0], "e": edition_id, "u": user},
    )
    for external_id, title, hours, source_id, claim in (
        ("counted", "Counted post", 2, alpha, refused("counted post")),
        ("counted-paid", "Counted paid", 3, alpha, refused("counted paid", "paid")),
        ("old", "Old post", 24 * 30, alpha, refused("old post")),
        ("other", "Other source", 1, beta, refused("other source")),
    ):
        await seed_item(
            session,
            user_id=user,
            source_id=source_id,
            external_id=external_id,
            title=title,
            url=f"https://x.example/{external_id}",
            published_at=NOW - timedelta(hours=hours),
            payload=claim,
        )
    await session.commit()
    await _auth_cookie(client, session, user)

    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": HELD_BACK_LAYOUT}
    )
    assert response.status_code == 200, response.text
    fill = response.json()["fill"][0]

    # Two posts: the one in the window, and the one whose proof was lost. The
    # paid one is counted apart, so the surface can name each cause.
    assert fill["held_back"] == [{"source": "alpha", "name": "alpha", "paid": 1, "unverified": 1}]


async def test_a_preview_draws_the_page_the_compose_prints(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper(session, user, layout=LAYOUT)
    await _auth_cookie(client, session, user)

    # The preview predicts the *next* edition, so it runs first: a compose
    # marks its items seen, and a preview made after it would rightly be empty.
    preview = await client.post(f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT})
    assert preview.status_code == 200, preview.text
    body = preview.json()

    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    printed = await client.get(f"/v1/editions/{edition_id}")
    assert printed.status_code == 200, printed.text

    assert _page(body["items"]) == _page(printed.json()["items"])
    # The same frozen page the edition was composed for.
    assert body["page_count"] == printed.json()["page_count"]
    assert body["geometry"] == printed.json()["geometry"]
    assert body["quiet_sections"] == printed.json()["quiet_sections"]
    assert body["status"] == "preview"
    # A small paper must preview inside a second, or the page feels broken. The
    # full 24-section budget belongs to the solver task; this is the tripwire.
    assert 0 <= body["ms"] < 1000


async def test_a_preview_writes_nothing(client: httpx.AsyncClient, session: AsyncSession) -> None:
    """Asserts about the acting user's own rows, so another suite's compose cannot move it."""
    user = await make_user(session)
    profile = await _paper(session, user, layout=LAYOUT)
    await _auth_cookie(client, session, user)
    before = await _counts(session, user)

    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["number"] == 0
    assert await _counts(session, user) == before

    # And the paper's next edition still takes number 1: a preview spends none.
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    number = await session.scalar(
        text("SELECT number FROM editions WHERE id = :id"), {"id": edition_id}
    )
    assert number == 1


async def test_a_preview_refuses_a_layout_a_save_would_refuse(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper(session, user, layout=LAYOUT)
    await _auth_cookie(client, session, user)
    draft = {
        **LAYOUT,
        "sections": [
            {
                **LAYOUT["sections"][0],
                "blocks": [{"key": "lead", "style": "lead", "look": "collage"}],
            }
        ],
    }

    response = await client.post(f"/v1/profiles/{profile}/editions/preview", json={"layout": draft})
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == "invalid_layout"
    assert body["errors"] == [{"field": "sections[0].blocks[0].look", "code": "bad_value"}]


async def test_a_preview_of_another_paper_is_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    other = await make_user(session)
    profile = await _paper(session, other, layout=LAYOUT)
    await _auth_cookie(client, session, user)

    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 404


async def test_a_preview_requires_authentication(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await _paper(session, user, layout=LAYOUT)
    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 401


async def test_a_sketch_draws_rows_that_are_not_in_the_database(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The sketch composes copies of the reader's items, so most of its rows name
    a version no table holds. A preview that reads content back by version would
    drop every one of them and draw ten empty sheets — the shape would be a
    promise with no type in it. The plan carries the sample's own row instead,
    marked `sketch`, and the pane draws placeholder type at the measured rows.
    """
    user = await make_user(session)
    # A section whose blocks can take many stories: a cap of five would stop the
    # sketch at one page and say nothing about the allowance.
    layout = {
        "schema": LAYOUT["schema"],
        "name": LAYOUT["name"],
        "sections": [
            {
                "key": "latest",
                "title": "Latest",
                "pages": 6,
                "feed": {"tags": []},
                "window": "7d",
                "rank": "newest_first",
                "blocks": [{"key": "body", "style": "story", "max": 30}],
            }
        ],
    }
    profile = await _paper(session, user, layout=layout)
    await _auth_cookie(client, session, user)

    preview = await client.post(
        f"/v1/profiles/{profile}/editions/preview",
        json={"layout": layout, "mode": "sketch", "section": "latest"},
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()

    assert body["mode"] == "sketch"
    # More pages than three stories could ever fill, and more printed rows than
    # the pool holds: the sketch invented supply, and none of it was stored.
    assert body["page_count"] > 1
    assert len(body["items"]) > 3
    # The reader's own three stories stay themselves; every copy is marked.
    assert sum(1 for item in body["items"] if item["sketch"]) > 3
    assert any(not item["sketch"] for item in body["items"])
    # No invented words travel: the pane draws placeholders, not prose.
    assert all(not item["body"] for item in body["items"] if item["sketch"])
    # A placeholder still names the shape it stands in for.
    assert all(item["title"] for item in body["items"])
