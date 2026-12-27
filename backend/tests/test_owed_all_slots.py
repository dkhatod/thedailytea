"""Every picture slot owes a measurement, not only the lead image (scout audit §9).

`owed_address`/`owed_addresses` walk the lead `image`, `image_extra_large`, body image blocks
and a watch form's `next` rows, so a picture past `MAX_PICTURES` or skipped by the header
allowance is owed rather than lost. The edition's `owed_pictures` count comes from the same
walker.
"""

from __future__ import annotations

import uuid
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.edition_counts import source_counts
from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_owed import owed_rows
from app.services.picture_owed_walk import owed_addresses


def test_body_and_extra_large_pictures_are_owed_too() -> None:
    payload = {
        "image_extra_large": {"url": "https://img.test/extra.png"},
        "body": [
            {"kind": "paragraph", "text": "words"},
            {"kind": "image", "url": "https://img.test/body1.png"},
            {"kind": "image", "url": "https://img.test/body2.png", "missing": True},
            {"kind": "image", "url": "https://img.test/body3.png", "picture_facts": {"v": 1}},
        ],
    }
    assert owed_addresses(payload) == ["https://img.test/extra.png", "https://img.test/body1.png"]


def test_a_watch_forms_next_rows_are_owed_and_the_best_form_wins() -> None:
    payload = {
        "next": [
            {
                "image": {
                    "url": "https://img.test/thumb.png",
                    "best_form": {"url": "https://img.test/large.png"},
                },
                "banner": {"url": "https://img.test/banner.png"},
            }
        ]
    }
    assert owed_addresses(payload) == ["https://img.test/large.png", "https://img.test/banner.png"]


def test_the_edition_counts_pending_stories_and_owed_pictures_per_source() -> None:
    import uuid
    from datetime import UTC, datetime

    from app.core.item_ref import ItemRef
    from app.repositories.editions import PoolCandidate

    def cand(alias: str, payload: dict[str, object]) -> PoolCandidate:
        now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
        ref = ItemRef(
            item_id=uuid.uuid4(),
            item_version_id=uuid.uuid4(),
            canonical_url=None,
            published_at=now,
            first_seen_at=now,
            source_alias=alias,
            kind="article",
        )
        return PoolCandidate(
            ref=ref,
            source_id=uuid.uuid4(),
            title="T",
            url="https://n.test/a",
            payload=payload,
            content_hash=b"\x02" * 32,
        )

    pool = [
        cand("queued", {"story": {"state": "capped"}, "body": [{"kind": "image", "url": "u1"}]}),
        cand("plain", {"body": [{"kind": "paragraph", "text": "words"}]}),
    ]
    pending, owed = source_counts(pool)
    assert pending == {"queued": 1}
    assert owed == {"queued": 1}


class _FakeRows:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows

    def mappings(self) -> _FakeRows:
        return self

    def all(self) -> list[dict[str, object]]:
        return self._rows


class _FakeSession:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows

    async def execute(self, *args: object, **kwargs: object) -> _FakeRows:
        return _FakeRows(self._rows)


class _EmptyStore:
    def read(self, address: str) -> None:
        return None


async def test_owed_rows_walks_every_slot_and_respects_the_limit() -> None:
    """The debt query reads the same walker: extra-large, body and next-row pictures are owed."""
    extra_item, body_item = uuid.uuid4(), uuid.uuid4()
    rows: list[dict[str, object]] = [
        {
            "item_id": extra_item,
            "payload": {"image_extra_large": {"url": "https://img.test/extra.png"}},
        },
        {
            "item_id": body_item,
            "payload": {
                "body": [{"kind": "image", "url": "https://img.test/body.png"}],
                "next": [{"banner": {"url": "https://img.test/next.png"}}],
            },
        },
    ]
    session = cast(AsyncSession, _FakeSession(rows))
    store = cast(PictureFactsStore, _EmptyStore())
    got = await owed_rows(session, user_id=uuid.uuid4(), store=store, limit=10)
    assert [(one.item_id, one.address) for one in got] == [
        (extra_item, "https://img.test/extra.png"),
        (body_item, "https://img.test/body.png"),
        (body_item, "https://img.test/next.png"),
    ]
    limited = await owed_rows(session, user_id=uuid.uuid4(), store=store, limit=2)
    assert [one.address for one in limited] == [
        "https://img.test/extra.png",
        "https://img.test/body.png",
    ]
    one = await owed_rows(session, user_id=uuid.uuid4(), store=store, limit=1)
    assert [one_.address for one_ in one] == ["https://img.test/extra.png"]
