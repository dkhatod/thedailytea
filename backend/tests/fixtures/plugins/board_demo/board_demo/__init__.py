from __future__ import annotations


async def fetch(ctx, config):
    tenant = str(config.get("tenant", ""))
    board = str(config.get("board", ""))
    return [
        {
            "type": "article",
            "schema_version": 1,
            "external_id": f"{tenant}:{board}:1",
            "title": f"{tenant} {board}",
            "url": f"https://boards.example/{tenant}/{board}/1",
            "published_at": None,
            "payload": {"source_name": "Board demo"},
        }
    ]
