"""Compute HEAD's prose digests from the one recorded response, before the plugin diff.

Prints hashes only. The same probe is rerun after the diff by the test suite.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
FIXTURE = REPO / "backend/tests/fixtures/plugins/anilist/recorded-2026-11-28.json"

spec = importlib.util.spec_from_file_location("anilist_head", REPO / "plugins/anilist/anilist/__init__.py")
assert spec is not None and spec.loader is not None
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

record = json.loads(FIXTURE.read_text())
NOW = datetime.fromisoformat(record["provenance"]["fetched_at"])


class Ctx:
    def __init__(self) -> None:
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))

    def handler(self, request: httpx.Request) -> httpx.Response:
        query = json.loads(request.content)["query"]
        variables = json.loads(request.content)["variables"]
        kind = "list" if "MediaListCollection" in query else "airing" if "airingSchedules" in query else "trending"
        answer = record["answers"][kind]["data"]
        if kind == "airing" and int(variables.get("page") or 1) > 1:
            answer = {"Page": {"pageInfo": {"hasNextPage": False}, "airingSchedules": []}}
        return httpx.Response(200, json={"data": answer})

    def now(self) -> datetime:
        return NOW


PROSE_KEYS = ("title", "url", "summary", "body", "published_at", "image")


def digest(item: dict) -> str:
    prose = {key: item["payload"].get(key) for key in PROSE_KEYS}
    return hashlib.sha256(json.dumps(prose, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


async def main() -> int:
    items = await plugin.fetch(Ctx(), {"username": "itsac3d", "trending_limit": 2})
    assert isinstance(items, list), items
    digests = {item["external_id"]: digest(item) for item in items}
    out = HERE / "baseline-prose.json"
    out.write_text(json.dumps({"schema": 1, "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), "prose_keys": list(PROSE_KEYS), "digests": digests}, indent=2, sort_keys=True) + "\n")
    print(f"items={len(items)} digests={len(digests)} -> {out.name}")
    for key, value in sorted(digests.items()):
        print(f"  {key}: {value[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
