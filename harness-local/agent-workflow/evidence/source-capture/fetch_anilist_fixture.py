"""One bounded live AniList read: record the three GraphQL answers for tests.

Three requests: list, one airing page, one trending page (≤7 per source).
No retries. Public data only; prints counts and hashes, never item content.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

spec = importlib.util.spec_from_file_location("anilist_lane", REPO / "plugins/anilist/anilist/__init__.py")
assert spec is not None and spec.loader is not None
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

from app.fetch import build_client  # noqa: E402


async def main() -> int:
    now = datetime.now(UTC)
    variables = {
        "list": {"user": "itsac3d"},
        "airing": {
            "ids": [],
            "from": int((now - timedelta(days=7)).timestamp()),
            "to": int((now + timedelta(days=7)).timestamp()),
            "page": 1,
        },
        "trending": {"type": "ANIME", "perPage": 2},
    }
    media_fields = """
  id
  isAdult
  episodes
  siteUrl
  title { english romaji }
  coverImage { large extraLarge color }
  bannerImage
  studios(isMain: true) { nodes { name isAnimationStudio } }
  season
  seasonYear
  nextAiringEpisode { episode airingAt }
"""
    queries = {
        "list": plugin.LIST_QUERY,
        "airing": plugin.AIRING_QUERY.replace("coverImage { large }", media_fields.strip()),
        "trending": plugin.TRENDING_QUERY.replace("coverImage { large }", media_fields.strip()),
    }
    answers: dict[str, object] = {}
    ids: list[int] = []
    async with build_client() as http:
        for kind in ("list", "airing", "trending"):
            if kind == "airing":
                # Derive ids from the one list answer; no second list request.
                collection = (answers["list"]["data"] or {}).get("MediaListCollection") or {}
                for group in collection.get("lists") or []:
                    for entry in group.get("entries") or []:
                        media = entry.get("media") or {}
                        if media.get("isAdult") is False and isinstance(media.get("id"), int):
                            ids.append(media["id"])
                variables["airing"]["ids"] = sorted(set(ids))
            response = await http.post(
                plugin.API_URL,
                json={"query": queries[kind], "variables": variables[kind]},
                headers={"Accept": "application/json"},
            )
            document = json.loads(response.content)
            answers[kind] = {"status": response.status_code, "data": document.get("data"), "errors": document.get("errors")}
            print(f"{kind}: status={response.status_code} bytes={len(response.content)}")

    provenance = {
        "endpoint": plugin.API_URL,
        "fetched_at": now.isoformat(),
        "git_sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip(),
        "plugin_manifest_version": "1.0.0",
        "username": "itsac3d",
        "requests": 3,
        "rate_limit_ceiling_per_source": 7,
        "note": (
            "The airing variables carry the real media ids from the one list answer. "
            "Only the first schedule page was read; tests answer later pages with an empty page. "
            "Queries state the intended new media fields; this supersedes the earlier probe "
            "response, which used today's smaller queries. No key, no secret, no retries."
        )
    }
    path = HERE / "anilist-recorded-2026-11-28.json"
    path.write_text(
        json.dumps(
            {"provenance": provenance, "variables": variables, "queries": queries, "answers": answers},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"fixture: {path.name} sha256={hashlib.sha256(path.read_bytes()).hexdigest()}")
    print(f"ids_in_list={len(ids)} airing_rows={len(((answers['airing']['data'] or {}).get('Page') or {}).get('airingSchedules') or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
