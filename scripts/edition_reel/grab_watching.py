"""Grab real AniList days with the plugin's own fetch and a fixed clock.

One read-only GraphQL session serves every reel day. List and trending answers are
cached because they do not depend on the day; airing windows are not. The cache keeps
the run under AniList's public rate limit (90 requests/minute) without inventing data.
Every new bundle carries a provenance block. Existing corpus files are never rewritten.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import time
import uuid
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "backend"))

from app.fetch import build_client  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "anilist_plugin", REPO / "plugins" / "anilist" / "anilist" / "__init__.py"
)
if _spec is None or _spec.loader is None:
    raise RuntimeError("cannot load the AniList plugin")
anilist = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = anilist
_spec.loader.exec_module(anilist)

#: Read-only query: sources of user 67dba33f-0fbd-4387-9cd8-759194d43da4 with
#: plugin_id='anilist'. The configs are copied verbatim; no secret is stored here.
SOURCES: tuple[dict[str, object], ...] = (
    {
        "source_id": "3186781e-bcdb-44b1-b59d-bd114018fc85",
        "name": "AniList dhawk",
        "config": {
            "timezone": "America/New_York",
            "username": "dhawk",
            "new_episodes": True,
            "upcoming_days": 7,
            "trending_anime": True,
            "trending_limit": 10,
            "trending_manga": False,
        },
    },
    {
        "source_id": "1f12910c-50cc-4fe8-989c-525a47820bdc",
        "name": "AniList itsac3d",
        "config": {
            "timezone": "America/New_York",
            "username": "itsac3d",
            "new_episodes": True,
            "upcoming_days": 7,
            "trending_anime": True,
            "trending_limit": 10,
            "trending_manga": False,
        },
    },
    {
        "source_id": "66725bee-a9c7-4875-b757-09d58b5a3bf5",
        "name": "AniList josh",
        "config": {
            "timezone": "America/New_York",
            "username": "josh",
            "new_episodes": True,
            "upcoming_days": 7,
            "trending_anime": True,
            "trending_limit": 10,
            "trending_manga": False,
        },
    },
    {
        "source_id": "5886eb3b-2558-4d04-aff1-5eac9c26ccae",
        "name": "AniList xinil",
        "config": {
            "timezone": "America/New_York",
            "username": "xinil",
            "new_episodes": True,
            "upcoming_days": 7,
            "trending_anime": True,
            "trending_limit": 10,
            "trending_manga": False,
        },
    },
)

RATE_LIMIT_PER_MINUTE = 90
UPCOMING_DAYS = 7  # all four source configs state this; the window is provenance
#: Pinned corpus days. corpus/real/ is read-only; never glob a live directory.
PINNED_DAYS: tuple[str, ...] = (
    "fullstory-2026-11-16",
    "heavy-2026-11-14",
    "live-2026-11-16",
    "live-2026-11-28",
    "live-2026-11-28-events",
    "live-2026-11-28-repaired",
    "nopictures-2026-11-13",
    "quiet-2026-11-10",
    "watching-2026-11-15",
    "watching-2026-11-28",
)
NAMESPACE = uuid.UUID("8b1b7f8e-7e4a-5a1b-9d6c-6f2a4e6c9d11")


def provenance_of(
    *,
    day: str,
    captured_at: str,
    now_local: str,
    window: dict[str, object],
    queries: dict[str, str],
    http: dict[str, object],
    counts: dict[str, object],
    **extra: object,
) -> dict[str, object]:
    """The provenance block every new bundle carries."""
    return {
        "schema": "tdt.watching-grab.v1",
        "day": day,
        "captured_at": captured_at,
        "now_local": now_local,
        "window": window,
        "query": queries,
        "http": http,
        "counts": counts,
        **extra,
    }


def bundle_item(item: Any, *, source_id: str, source_name: str) -> dict[str, object]:
    """One plugin item as a corpus item, with its payload unchanged."""
    payload = dict(item["payload"])
    body = payload.get("body")
    blocks = body if isinstance(body, list) else []
    picture = payload.get("image")
    picture_url = picture.get("url") if isinstance(picture, dict) else None
    published = item.get("published_at")
    key = f"watching-grab:{source_id}:{item['external_id']}"
    item_id = str(uuid.uuid5(NAMESPACE, key))
    version_id = str(
        uuid.uuid5(
            NAMESPACE,
            item_id
            + hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest(),
        )
    )
    return {
        "item_id": item_id,
        "version_id": version_id,
        "plugin": "anilist",
        "source": source_name,
        "kind": item["type"],
        "title": item["title"],
        "url": item["url"],
        "published_at": published.isoformat() if published is not None else None,
        "facts": {
            "creator": None,
            "duration_s": None,
            "picture_url": picture_url if isinstance(picture_url, str) else None,
            "picture_px": None,
            "has_body": bool(blocks),
            "picture_blocks": sum(
                1 for block in blocks if isinstance(block, dict) and block.get("kind") == "picture"
            ),
        },
        "payload": payload,
        "grab_source_id": source_id,
        "grab_external_id": item["external_id"],
    }


class CachedHTTP:
    """One bounded read session: real answers once, then replayed byte-for-byte."""

    def __init__(self, inner: Any, *, throttle_s: float) -> None:
        self.inner = inner
        self.throttle_s = throttle_s
        self.cache: dict[str, SimpleNamespace] = {}
        self.calls: list[dict[str, object]] = []
        self.reused = 0
        self._last = 0.0

    async def post(self, url: str, **kwargs: object) -> SimpleNamespace:
        key = hashlib.sha256(
            json.dumps({"url": url, **kwargs}, sort_keys=True, default=str).encode()
        ).hexdigest()
        if key in self.cache:
            self.reused += 1
            return self.cache[key]
        wait = self.throttle_s - (time.monotonic() - self._last)
        if wait > 0:
            await asyncio.sleep(wait)
        response = await self.inner.post(url, **kwargs)
        limits = {
            name.lower(): value
            for name, value in response.headers.items()
            if name.lower().startswith("x-ratelimit")
        }
        cached = SimpleNamespace(status_code=response.status_code, content=response.content)
        self.cache[key] = cached
        self._last = time.monotonic()
        self.calls.append(
            {
                "status": response.status_code,
                "bytes": len(response.content),
                "rate_limit_headers": limits,
            }
        )
        return cached


def day_of(stem: str) -> date:
    """A corpus stem's date; the four scenario stems omit the century."""
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", stem)
    if match:
        return date.fromisoformat(match.group(0))
    short = re.search(r"(\d{2})-(\d{2})$", stem)
    if short is None:
        raise ValueError(f"corpus day has no date: {stem}")
    return date.fromisoformat(f"2026-{short.group(1)}-{short.group(2)}")


def corpus_days(corpus: Path, chosen: list[str] | None) -> list[str]:
    days = list(PINNED_DAYS) if chosen is None else [day for day in PINNED_DAYS if day in chosen]
    missing = [day for day in days if not (corpus / f"{day}.json").is_file()]
    if chosen is not None:
        missing += [day for day in chosen if day not in PINNED_DAYS]
    if missing:
        raise FileNotFoundError(f"no pinned corpus day(s): {', '.join(missing)}")
    return days


async def grab(
    corpus: Path,
    out: Path,
    days: list[str],
    *,
    throttle_s: float,
    inventory: Path,
    engine_sha: str,
) -> None:
    captured_at = datetime.now(UTC).isoformat()
    targets = [out / f"{day}-watching-grab.json" for day in days]
    existing = [str(path) for path in targets if path.exists()]
    if existing:
        raise FileExistsError(f"refusing to overwrite: {', '.join(existing)}")

    queries = {
        "list": anilist.LIST_QUERY,
        "airing": anilist.AIRING_QUERY,
        "trending": anilist.TRENDING_QUERY,
    }
    rows: list[str] = []
    async with build_client() as http:
        cached = CachedHTTP(http, throttle_s=throttle_s)
        for day in days:
            when = day_of(day)
            source_items: list[dict[str, object]] = []
            by_source: Counter[str] = Counter()
            shapes: Counter[str] = Counter()
            refusals: list[dict[str, str]] = []
            for source in SOURCES:
                config = dict(source["config"])  # type: ignore[arg-type]
                zone = ZoneInfo(str(config["timezone"]))
                now = datetime(when.year, when.month, when.day, 8, 0, tzinfo=zone)
                ctx = SimpleNamespace(now=lambda now=now: now, http=cached)
                result = await anilist.fetch(ctx, config)
                if isinstance(result, anilist.TypedFailure):
                    # A private or removed account is the source's own answer.
                    # Record it; never turn a refusal into invented programme rows.
                    refusals.append(
                        {"source": str(source["name"]), "code": str(result.kind)}
                    )
                    continue
                for item in result:
                    source_items.append(
                        bundle_item(
                            item,
                            source_id=str(source["source_id"]),
                            source_name=str(source["name"]),
                        )
                    )
                    by_source[str(source["name"])] += 1
                    shape = item["payload"].get("shape")
                    if isinstance(shape, str):
                        shapes[shape] += 1
            original = json.loads((corpus / f"{day}.json").read_text())
            known = {item["item_id"] for item in original["items"]}
            added = []
            for item in source_items:
                if item["item_id"] in known:
                    continue
                known.add(item["item_id"])
                added.append(item)
            local_zone = ZoneInfo("America/New_York")
            local = datetime(when.year, when.month, when.day, 8, tzinfo=local_zone)
            window_start = local - timedelta(days=anilist.NEW_EPISODE_DAYS)
            window_end = local + timedelta(days=UPCOMING_DAYS)
            provenance = provenance_of(
                day=day,
                captured_at=captured_at,
                now_local=local.isoformat(),
                window={
                    "start": window_start.isoformat(),
                    "end": window_end.isoformat(),
                    "start_unix": int(window_start.timestamp()),
                    "end_unix": int(window_end.timestamp()),
                },
                queries=queries,
                http={
                    "requests": len(cached.calls),
                    "reused_answers": cached.reused,
                    "rate_limit_ceiling_per_minute": RATE_LIMIT_PER_MINUTE,
                    "throttle_seconds": throttle_s,
                    "statuses": dict(Counter(call["status"] for call in cached.calls)),
                    "rate_limit_headers": [call["rate_limit_headers"] for call in cached.calls],
                },
                counts={
                    "items_added": len(added),
                    "by_source": dict(by_source),
                    "by_declared_shape": dict(shapes),
                    "refusals": refusals,
                },
                engine_sha=engine_sha,
                sources=[
                    {
                        "source_id": source["source_id"],
                        "name": source["name"],
                        "config_sha256": hashlib.sha256(
                            json.dumps(source["config"], sort_keys=True).encode()
                        ).hexdigest(),
                    }
                    for source in SOURCES
                ],
            )
            document = dict(original)
            document["items"] = [*original["items"], *added]
            document["watching_grab"] = provenance
            target = out / f"{day}-watching-grab.json"
            target.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
            rows.append(inventory_row(target, document))
            print(
                f"{target.name}: added {len(added)} items, "
                f"{len(refusals)} refusals "
                f"({len(cached.calls)} requests, {cached.reused} replayed)"
            )
    update_inventory(inventory, rows)


def inventory_row(path: Path, document: dict[str, object]) -> str:
    items = cast(list[dict[str, object]], document["items"])
    plugins = Counter(str(item.get("plugin", "?")) for item in items)
    shapes = Counter(
        str(item["payload"].get("shape"))
        for item in items
        if isinstance(item.get("payload"), dict) and item["payload"].get("shape")
    )
    plugin_text = ", ".join(f"{name} {count}" for name, count in sorted(plugins.items()))
    shape_text = ", ".join(f"{name} {count}" for name, count in sorted(shapes.items())) or "-"
    return f"| {path.parent.name}/{path.name} | {len(items)} | {plugin_text} | {shape_text} |"


def update_inventory(path: Path, rows: list[str]) -> None:
    text = path.read_text()
    lines = text.splitlines(keepends=True)
    if any(row.strip() in text for row in rows):
        raise RuntimeError("inventory already names one of the new bundles")
    table_rows = [
        index
        for index, line in enumerate(lines)
        if line.startswith("| ") and not line.startswith("| corpus") and "---" not in line
    ]
    if not table_rows:
        raise RuntimeError("inventory has no corpus table")
    for row in sorted(rows):
        insert_at = next(
            (index for index in table_rows if lines[index].strip() > row.strip()),
            table_rows[-1] + 1,
        )
        lines.insert(insert_at, row + "\n")
        table_rows = [
            index
            for index, line in enumerate(lines)
            if line.startswith("| ") and not line.startswith("| corpus") and "---" not in line
        ]
    path.write_text("".join(lines))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default=str(REPO / "harness-local" / "corpus" / "real"))
    parser.add_argument(
        "--out",
        default=str(REPO / "harness-local" / "corpus" / "grab"),
        help="generated grabs never go in corpus/real",
    )
    parser.add_argument(
        "--inventory", default=str(REPO / "harness-local" / "corpus" / "INVENTORY.md")
    )
    parser.add_argument("--days", default=None, help="comma list; default every pinned day")
    parser.add_argument("--throttle", type=float, default=0.75)
    args = parser.parse_args(argv)
    corpus = Path(args.corpus).resolve()
    out = Path(args.out or args.corpus).resolve()
    out.mkdir(parents=True, exist_ok=True)
    days = corpus_days(corpus, args.days.split(",") if args.days else None)
    engine_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.strip()
    asyncio.run(
        grab(
            corpus,
            out,
            days,
            throttle_s=args.throttle,
            inventory=Path(args.inventory),
            engine_sha=engine_sha,
        )
    )


if __name__ == "__main__":
    main()
