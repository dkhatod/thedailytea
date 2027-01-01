"""A source cannot send more than the pre-facts cap to the builder."""

import uuid
from datetime import UTC, datetime, timedelta

from app.core.item_ref import ItemRef
from app.repositories.editions import PoolCandidate, Source
from app.services.source_cap import SOURCE_POOL_CAP, cap_source_pool


def test_cap_is_per_source_newest_first_and_auditable() -> None:
    source = uuid.uuid4()
    other = uuid.uuid4()
    now = datetime(2026, 11, 16, tzinfo=UTC)

    def candidate(source_id: uuid.UUID, day: int) -> PoolCandidate:
        return PoolCandidate(
            ref=ItemRef(
                item_id=uuid.uuid4(),
                item_version_id=uuid.uuid4(),
                canonical_url=None,
                published_at=now - timedelta(days=day),
                first_seen_at=now,
                source_alias="a",
                kind="article",
            ),
            source_id=source_id,
            title="x",
            url=None,
            payload={},
            content_hash=b"\x04" * 32,
        )

    pool = [candidate(source, n) for n in range(SOURCE_POOL_CAP + 2, -1, -1)]
    pool += [candidate(other, 0)]
    sources = [
        Source(source_id=source, name="A", alias="a", priority=1, tags=()),
        Source(source_id=other, name="B", alias="b", priority=1, tags=()),
    ]
    kept, excluded = cap_source_pool(pool, sources)
    assert len(kept) == SOURCE_POOL_CAP + 1
    assert len(excluded) == 3
    assert all(
        isinstance(entry["reason"], dict) and entry["reason"]["code"] == "pool.source_cap"
        for entry in excluded
    )
    assert min(
        c.ref.published_at or c.ref.first_seen_at for c in kept if c.source_id == source
    ) == now - timedelta(days=SOURCE_POOL_CAP - 1)
