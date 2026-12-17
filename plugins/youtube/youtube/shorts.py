"""The Shorts fan-out: one HEAD per video, `SHORTS_CONCURRENCY` in flight."""

from __future__ import annotations

import asyncio

#: Shorts checks in flight at once. Each is one small HEAD; 8 covers a 15-video feed in two
#: rounds while staying polite (the fetch layer paces and caps the host too).
SHORTS_CONCURRENCY = 8


async def _mark_shorts(ctx, videos: list[dict]) -> None:
    gate = asyncio.Semaphore(SHORTS_CONCURRENCY)

    async def mark(video: dict) -> None:
        async with gate:
            video["is_short"] = await is_short(ctx, video["id"])

    await asyncio.gather(*(mark(v) for v in videos))


async def is_short(ctx, video_id: str) -> bool | None:
    """True for a Short: `/shorts/<id>` answers 200 for one and redirects
    every other video to its watch page (checked live 2026-11-09).
    `None` when the answer says neither."""
    from . import SITE

    try:
        response = await ctx.http.head(f"{SITE}/shorts/{video_id}", follow_redirects=False)
    except Exception:
        return None
    if response.status_code == 200:
        return True
    if 300 <= response.status_code < 400:
        return False
    return None
