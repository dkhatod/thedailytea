"""The duration pass: read a watch page's stated length, opt-in and bounded (TASK-DK0307).

Split out of the youtube plugin module when it hit its recorded budget; the pass is one
responsibility of its own (one ~1.4 MB page per newest video, at `DURATION_CONCURRENCY`), and
`state_duration_owed` states every length the pass did not read as an owed entry.
"""

from __future__ import annotations

import asyncio
import re
from urllib.parse import urlsplit

#: How many watch pages the duration pass may read at once. Each one is ~1.4 MB, so the bound is
#: the configured `duration_limit` and the concurrency is small on purpose (TASK-DK0307).
DURATION_CONCURRENCY = 2
#: Where a length came from, recorded beside it. The watch page is YouTube's own HTML: no key, no
#: cookie, and it may change - which is why the number states its source.
DURATION_SOURCE = "watch-page"
_LENGTH_SECONDS = re.compile(r'"lengthSeconds":"(\d{1,6})"')


# --- Duration, without a key ------------------------------------------------------------


def parse_length(text: str) -> int | None:
    """The length a watch page states, in seconds; `None` when it states none.

    The player response carries `"lengthSeconds":"465"` beside the video id. It is YouTube's own
    HTML, so the pattern is stated here and a page that does not match says nothing rather than
    zero: a live or an unlisted video has no length, and so has a consent page.
    """
    found = _LENGTH_SECONDS.search(text or "")
    return None if found is None else int(found.group(1))


async def watch_length(ctx, video_id: str, site: str) -> tuple[int | None, str]:
    """(seconds, why not) for one video's watch page. The reason is a typed word, never content."""
    try:
        response = await ctx.http.get(f"{site}/watch?v={video_id}", headers={"Accept": "text/html"})
    except Exception as error:  # a plugin may not raise at the ingest for one row
        return None, type(error).__name__.lower()
    if response.status_code != 200:
        return None, f"http_{response.status_code}"
    host = urlsplit(str(response.url)).hostname
    if host not in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        return None, "consent-page"
    seconds = parse_length(response.text)
    return (seconds, "") if seconds is not None else (None, "no-length-on-page")


async def read_durations(ctx, videos: list[dict], limit: int, *, site: str) -> dict[str, int]:
    """Fill `duration_s` for the newest `limit` videos, and say how it went.

    **Opt-in and bounded**, because a watch page is ~1.4 MB: only the newest `limit` videos are
    asked, at `DURATION_CONCURRENCY` at a time, and nothing else is fetched. A video whose length
    cannot be read keeps **no** `duration_s` key — not `null`, not zero — and its row prints
    without it; the reason is logged as a typed word so the report can name it and the ingest
    still succeeds (TASK-DK0307).
    """
    gate = asyncio.Semaphore(DURATION_CONCURRENCY)
    asked = {"asked": 0, "found": 0, "missing": 0}
    reasons: dict[str, int] = {}

    async def one(video: dict) -> None:
        async with gate:
            asked["asked"] += 1
            seconds, why = await watch_length(ctx, str(video["id"]), site)
            if seconds is None:
                asked["missing"] += 1
                reasons[why] = reasons.get(why, 0) + 1
                return
            video["duration_s"] = seconds
            video["duration_source"] = DURATION_SOURCE
            asked["found"] += 1

    await asyncio.gather(*(one(video) for video in videos[:limit]))
    if asked["missing"]:
        ctx.log(
            "warning",
            "duration pass: %s of %s watch pages gave no length (%s); those rows print without it",
            asked["missing"],
            asked["asked"],
            ", ".join(f"{why}={count}" for why, count in sorted(reasons.items())),
        )
    return asked


def state_duration_owed(ctx, videos: list[dict], limit: int) -> None:
    """State every length the pass did not read as an owed entry with its reason.

    The duration cap (`duration_limit`) is a budget, so what it skips is owed, not lost:
    a row past the limit carries `duration_owed = "duration_limit"`, a page that gave no
    length carries `duration_owed = "unreadable"`, and the run's accounting says how many.
    With the pass off (`duration_limit = 0`) nothing is owed: that is the reader's setting.
    """
    owed = 0
    for rank, video in enumerate(videos):
        if video.get("duration_s") is not None:
            continue
        video["duration_owed"] = "duration_limit" if rank >= limit else "unreadable"
        owed += 1
    if owed:
        ctx.state["accounting"] = {"skipped_by_budget": owed, "duration_absent": owed}
