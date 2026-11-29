"""Bounded local image cache for the art crit, with a derived render corpus.

Hard ceilings: 10 GETs for the run, 5 MB per response, 500 MB total. No retries.
The frozen raw day is never rewritten; the derived copy points at local paths.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import mimetypes
from datetime import UTC, datetime
from pathlib import Path

from app.fetch import build_client

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
RAW = REPO / "harness-local/corpus/real/live-2026-11-28.json"
DERIVED = REPO / "harness-local/corpus/measured/live-2026-11-28.json"
CACHE = REPO / "harness-local/image-cache/source-capture"
MAX_GETS = 10
MAX_BYTES = 500 * 1024 * 1024
MAX_PER_GET = 5 * 1024 * 1024


def candidates(document: dict) -> list[dict]:
    found: dict[str, dict] = {}
    ordered = sorted(
        document.get("items", []),
        key=lambda item: 0 if item.get("plugin") == "web_recipe" else 1,
    )
    for item in ordered:
        payload = item.get("payload") or {}
        plugin = item.get("plugin")
        extra = (payload.get("image_extra_large") or {}).get("url")
        banner = (payload.get("banner_image") or {}).get("url")
        plain = (payload.get("image") or {}).get("url")
        credit = "Art: AniList"
        if plugin == "anilist":
            credit += f" · {payload.get('studio')}" if payload.get("studio") else ""
        elif plugin == "web_recipe":
            credit = "Image: BBC Good Food (stand-in for a future food-recipe source)"
        for url in (extra, banner, plain):
            if isinstance(url, str) and url.startswith("https://") and url not in found:
                found[url] = {
                    "url": url,
                    "credit": credit,
                    "plugin": plugin,
                    "source_page": payload.get("url"),
                    "kind": "extra_large" if url == extra else "banner" if url == banner else "image",
                }
    chosen = list(found.values())[:MAX_GETS]
    # The stand-in's own image must be in the bounded set for the art crit.
    return chosen


async def main() -> int:
    document = json.loads(RAW.read_text())
    wanted = candidates(document)
    CACHE.mkdir(parents=True, exist_ok=True)
    ledger = {
        "schema": 1,
        "fetched_at": None,
        "limits": {"gets": MAX_GETS, "per_get_bytes": MAX_PER_GET, "total_bytes": MAX_BYTES},
        "files": [],
        "failed": [],
    }
    used = 0
    total_bytes = 0
    started = datetime.now(UTC).isoformat()
    async with build_client(max_bytes=MAX_PER_GET) as http:
        for entry in wanted:
            if len(ledger["files"]) + len(ledger["failed"]) >= MAX_GETS:
                break
            if total_bytes >= MAX_BYTES:
                ledger["failed"].append({"kind": "cap_refused", "url": entry["url"]})
                continue
            try:
                response = await http.get(entry["url"])
            except Exception as exc:
                ledger["failed"].append({"kind": type(exc).__name__, "url": entry["url"]})
                continue
            used += 1
            if response.status_code != 200:
                ledger["failed"].append({"kind": f"http_{response.status_code}", "url": entry["url"]})
                continue
            body = response.content
            if len(body) > MAX_PER_GET or total_bytes + len(body) > MAX_BYTES:
                ledger["failed"].append({"kind": "cap_refused", "url": entry["url"]})
                continue
            digest = hashlib.sha256(body).hexdigest()
            suffix = mimetypes.guess_extension(response.headers.get("content-type", "image/jpeg").split(";")[0]) or ".jpg"
            target = CACHE / f"{digest}{suffix}"
            if not target.exists():
                target.write_bytes(body)
                total_bytes += len(body)
            sidecar = target.with_suffix(".json")
            sidecar.write_text(
                json.dumps(
                    {
                        "url": entry["url"],
                        "source_page": entry["source_page"],
                        "credit": entry["credit"],
                        "plugin": entry["plugin"],
                        "kind": entry["kind"],
                        "sha256": digest,
                        "bytes": len(body),
                        "cached_at": datetime.now(UTC).isoformat(),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            local = f"/source-capture/{target.name}"
            ledger["files"].append(
                {
                    "local": local,
                    "url": entry["url"],
                    "sha256": digest,
                    "bytes": len(body),
                    "credit": entry["credit"],
                }
            )
            # Rewrite only the in-memory derived copy, never the frozen day.
            for item in document.get("items", []):
                payload = item.get("payload") or {}
                for key in ("image_extra_large", "banner_image", "image"):
                    picture = payload.get(key)
                    if isinstance(picture, dict) and picture.get("url") == entry["url"]:
                        picture["url"] = local
    ledger["fetched_at"] = {"start": started, "end": datetime.now(UTC).isoformat()}
    (HERE / "image-cache-ledger.json").write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
    DERIVED.parent.mkdir(parents=True, exist_ok=True)
    DERIVED.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    print(f"gets={used} cached={len(ledger['files'])} failed={len(ledger['failed'])} bytes={total_bytes}")
    print(f"derived sha256={hashlib.sha256(DERIVED.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
