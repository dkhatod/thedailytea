"""The page-need join point: after compose knows what the page prints, pay exactly those.

RED before (2026-12-18, `c9b96b43f`): the first-edition pass ran before the plan existed and paid
the first eight owed pictures in item order (`decoded_placed` 0 of 12 placed on the 16-source
pool). `Composed` carries the plan; `printed_addresses` reads what the page prints;
`pay_page_need` pays the printed-and-owed set after the plan is decided and before the edition is
written; nothing about the plan changes — the printed paper is byte-identical to the no-pass run.
"""

from __future__ import annotations

import io
import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.composer_record import CURRENT_VERSION
from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_page_need import (
    page_need_hook,
    pay_page_need,
    printed_addresses,
    printed_owed,
    printed_pictures,
)
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.manifest_rows import manifest_json
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
A = "https://img.test/printed-a.jpg"
B = "https://img.test/printed-b.jpg"
C = "https://img.test/owed-but-not-printed.jpg"


def png(width: int = 400, height: int = 300) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 90, 140)).save(buffer, format="PNG")
    return buffer.getvalue()


def _plan(url: str) -> dict[str, Any]:
    """The composer plan's shape: a block carries its picture dict (`url`, `facts`)."""
    return {
        "editorial": {
            "features": [
                {
                    "cut": {
                        "blocks": [
                            {"kind": "paragraph", "picture": None},
                            {"kind": "picture", "picture": {"url": url}},
                        ]
                    }
                }
            ]
        }
    }


def _frame(url: str) -> dict[str, Any]:
    return {"schema_version": "1", "pages": [{"n": 1, "prims": [{"type": "picture", "src": url}]}]}


def test_printed_addresses_reads_both_plan_documents() -> None:
    payload = {"url": A, "facts": {"capacity": {"px_w": 1200}}}
    composer = {
        "editorial": {
            "blocks": [
                {"kind": "text", "picture": None},
                {"kind": "picture", "picture": payload},
                {"kind": "picture", "picture": {"url": A}},
            ]
        },
        "critic": {"a4": {"left_out": 0}},
    }
    frame = _frame(B)
    assert printed_addresses(composer, frame) == {A, B}
    assert len(printed_pictures(composer)) == 2
    assert printed_addresses() == frozenset()


def test_printed_owed_counts_only_what_the_facts_store_still_lacks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    store = PictureFactsStore.at()
    plan = {
        "editorial": {
            "blocks": [
                {"picture": {"url": A}},
                {"picture": {"url": B}},
                {"picture": {"url": C, "missing": True}},
            ]
        }
    }
    assert printed_owed(plan, store=store) == 2
    store.write(A, {"capacity": {"px_w": 10, "px_h": 10}})
    assert printed_owed(plan, store=store) == 1


async def _paper(session: AsyncSession, user_id: uuid.UUID, urls: list[str]) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    for index, url in enumerate(urls):
        payload: dict[str, object] = {
            "title": f"Harbour note {index + 1}",
            "summary": "the harbour board met.",
            "author": "Ana Ruiz",
            "published_at": NOW.isoformat(),
            "body": [
                {"kind": "paragraph", "text": f"Harbour note {index + 1}: the board met."},
                {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
            ],
            "image": {
                "url": url,
                "width": 1200,
                "height": 800,
                "sharpness": 0.72,
                "contrast": 0.55,
                "focus_x": 0.5,
                "focus_y": 0.45,
                "ink": 0.2,
                "flat": 0.1,
                "edge": 0.35,
            },
        }
        await seed_item(
            session,
            user_id=user_id,
            source_id=source,
            external_id=f"entry-{index + 1}",
            title=f"Harbour note {index + 1}",
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=payload,
        )
    await session.flush()
    return profile


def _client() -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=png(1200, 800), headers={"content-type": "image/png"})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_pay_page_need_measures_exactly_the_printed_and_owed_set(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three owed pictures, two printed: exactly the two printed ones are read and measured."""
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    await _paper(session, user, [A, B, C])
    async with _client() as http:
        stats = await pay_page_need(session, user_id=user, printed={A, B}, http=http)
    assert stats == {"owed": 2, "measured": 2, "known": 0, "failed": 0}
    store = PictureFactsStore.at()
    assert store.read(A) is not None and store.read(B) is not None
    assert store.read(C) is None, "a picture the plan does not print was not paid"


async def test_the_hook_pays_and_records_its_span_without_touching_the_plan(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    await _paper(session, user, [A, B])
    spans: list[tuple[str, str]] = []
    hook = page_need_hook(
        session,
        user_id=user,
        http=_client(),
        record=lambda name, since, outcome: spans.append((name, outcome)),
    )
    plan = _plan(A)
    composed = type("C", (), {"composer_plan": plan, "page_plans": {"a4": _frame(A)}})()
    await hook(composed)
    assert spans == [("page-need", "ok")]
    assert PictureFactsStore.at().read(A) is not None
    assert PictureFactsStore.at().read(B) is None, "only the printed address was paid"
    assert json.dumps(plan, sort_keys=True) == json.dumps(_plan(A), sort_keys=True)


async def test_compose_calls_the_hook_with_the_decided_plan_and_writes_that_plan(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hook runs after `plan()` and before the write, and the edition is the plan it was given.

    Nothing the pass does can move the printed paper: the hook receives the decided `Composed`
    (frozen), `persist` writes that same object, and the rows the edition holds are exactly its
    `composer_plan`. The live identity proof (edition_items + page plans equal to the no-pass
    baseline) is the probe's `--compare` run recorded in the study.
    """
    from app.services.compose import ComposeService

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await _paper(session, user, [A, B])
    seen: list[Any] = []

    async def after_plan(composed: Any) -> None:
        seen.append(composed)
        with pytest.raises(AttributeError):
            composed.page_count = 999  # frozen: the pass cannot change the decided plan

    edition = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="hook-plan", after_plan=after_plan
    )
    await session.commit()
    assert len(seen) == 1
    stored = (
        await session.execute(
            text("SELECT composition_plan FROM editions WHERE id = :e"), {"e": edition}
        )
    ).scalar_one()
    assert json.dumps(stored, sort_keys=True) == json.dumps(seen[0].composer_plan, sort_keys=True)


async def test_a_retry_of_the_same_publication_does_not_call_the_hook_again(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A retried act returns the prior edition: no second plan, no second page-need pass."""
    from app.services.compose import ComposeService

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await _paper(session, user, [A])
    calls: list[int] = []

    async def after_plan(_composed: Any) -> None:
        calls.append(1)

    first = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="same-act", after_plan=after_plan
    )
    await session.commit()
    second = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="same-act", after_plan=after_plan
    )
    assert first == second
    assert calls == [1], "the retry returned the prior edition without planning or paying again"


async def test_pay_page_need_with_no_printed_set_reads_nothing(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    await _paper(session, user, [A])
    stats = await pay_page_need(session, user_id=user, printed=set(), http=None)
    assert stats == {"owed": 0, "measured": 0, "known": 0, "failed": 0}


async def test_the_edition_detail_reports_the_reader_visible_owed_count(
    client: httpx.AsyncClient,
    session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RED before: no reader-visible count — the debt was invisible over the API."""
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb, '{}'::jsonb,"
            " :version, 13, 'page-plan/13', CAST(:m AS jsonb), 1, :u)"
        ),
        {
            "e": edition_id,
            "p": profile,
            "d": NOW.date(),
            "now": NOW,
            "u": user,
            "version": CURRENT_VERSION,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version=CURRENT_VERSION,
                plan_schema_version=13,
                renderer_version="page-plan/13",
            ),
        },
    )
    plan = {
        "schema_version": "1",
        "pages": [{"n": 1, "primitives": [{"type": "picture", "src": A}]}],
    }
    await EditionPagePlanRepo(session, user_id=user).add(edition_id=edition_id, plans={"a4": plan})
    await session.commit()
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)
    first = await client.get(f"/v1/editions/{edition_id}")
    assert first.status_code == 200, first.text
    assert first.json()["owed_pictures"] == 1, "the printed picture is owed, and the reader sees it"
    PictureFactsStore.at().write(A, {"capacity": {"px_w": 10, "px_h": 10}})
    second = await client.get(f"/v1/editions/{edition_id}")
    assert second.json()["owed_pictures"] == 0, "a measured picture leaves the debt"
