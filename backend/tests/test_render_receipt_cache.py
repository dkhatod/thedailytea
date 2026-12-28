"""Bounded render-receipt cache unit witnesses."""

from __future__ import annotations

from app.curated.contracts.composition_identity import ReplayReceipt, ReplayScope
from app.services import render_receipt_cache
from app.services.replay_receipt import build_receipt


def _receipt(status: str = "match") -> ReplayReceipt:
    return build_receipt(
        level="render",
        status=status,  # type: ignore[arg-type]
        complete=True,
        scope=ReplayScope(selection_ran=False, ranking_ran=False, layout_ran="none"),
        identity_digest=None,
        recipe_recorded=False,
        states={},
        stage_states={},
        reasons=(),
    )


def test_render_receipt_cache_is_bounded_and_lru() -> None:
    now = [0.0]
    cache = render_receipt_cache.RenderReceiptCache(
        max_entries=2, ttl_seconds=60.0, clock=lambda: now[0]
    )
    first = _receipt()
    second = _receipt("diverged")
    cache.store(("u", "e", "r1"), content_digest="c1", assets_digest="a1", receipt=first)
    cache.store(("u", "e", "r2"), content_digest="c2", assets_digest="a2", receipt=second)
    assert cache.lookup(("u", "e", "r1")) is not None
    cache.store(("u", "e", "r3"), content_digest="c3", assets_digest="a3", receipt=first)
    assert len(cache) == 2
    assert cache.lookup(("u", "e", "r2")) is None
    assert cache.lookup(("u", "e", "r3")) is not None
    other = cache.lookup(("u", "e", "r1"))
    assert other is not None and other.receipt == first


def test_render_receipt_cache_ttl_and_discard() -> None:
    now = [10.0]
    cache = render_receipt_cache.RenderReceiptCache(
        max_entries=2, ttl_seconds=5.0, clock=lambda: now[0]
    )
    cache.store(("u", "e", "r1"), content_digest="c1", assets_digest="a1", receipt=_receipt())
    assert cache.lookup(("u", "e", "r1")) is not None
    now[0] = 16.0
    assert cache.lookup(("u", "e", "r1")) is None
    assert len(cache) == 0
    cache.store(("u", "e", "r1"), content_digest="c1", assets_digest="a1", receipt=_receipt())
    cache.discard(("u", "e", "r1"))
    assert cache.lookup(("u", "e", "r1")) is None
    cache.clear()
