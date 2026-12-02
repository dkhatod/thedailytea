"""Archive cursor validation and frozen-edition summaries."""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.paywall import printable
from app.core.errors import AppError
from app.repositories.archive import ArchiveRepository


class ArchiveCursorError(AppError):
    code = "invalid_cursor"
    http_status = 400


def _query(
    start: date | None, end: date | None, paper: uuid.UUID | None, q: str | None
) -> list[str | None]:
    return [
        start.isoformat() if start else None,
        end.isoformat() if end else None,
        str(paper) if paper else None,
        q,
    ]


def _decode(value: str, query: list[str | None]) -> tuple[datetime, uuid.UUID]:
    try:
        raw = json.loads(base64.b64decode(value, altchars=b"-_", validate=True))
        if not isinstance(raw, list) or len(raw) != 3 or raw[0] != query:
            raise ValueError
        stamp = datetime.fromisoformat(raw[1])
        if stamp.tzinfo is None:
            raise ValueError
        return stamp.astimezone(UTC), uuid.UUID(raw[2])
    except (ValueError, TypeError, KeyError, binascii.Error, UnicodeDecodeError) as exc:
        raise ArchiveCursorError("invalid cursor") from exc


def _encode(query: list[str | None], row: Any) -> str:
    return base64.urlsafe_b64encode(
        json.dumps(
            [query, row["composed_at"].astimezone(UTC).isoformat(), str(row["id"])],
            separators=(",", ":"),
        ).encode()
    ).decode()


def _source(row: Any, frozen: object) -> str | None:
    reasons = row["reasons"] if isinstance(row["reasons"], list) else []
    sources = frozen if isinstance(frozen, dict) else {}
    for reason in reasons:
        if not isinstance(reason, dict) or reason.get("code") != "matched_feed":
            continue
        params = reason.get("params")
        alias = params.get("alias") if isinstance(params, dict) else None
        if not isinstance(alias, str):
            return None
        source = sources.get(alias)
        return (
            source.get("name")
            if isinstance(source, dict) and isinstance(source.get("name"), str)
            else alias
        )
    return None


def _block_text(block: object) -> str:
    if not isinstance(block, dict):
        return ""
    if block.get("kind") == "list" and isinstance(block.get("items"), list):
        return " ".join(value for value in block["items"] if isinstance(value, str))
    value = block.get("text")
    return value if isinstance(value, str) and block.get("kind") != "image" else ""


def _summary(edition: Any, rows: list[Any]) -> dict[str, Any]:
    stories: dict[uuid.UUID, dict[str, Any]] = {}
    headline = source = None
    lead_seen = False
    for row in rows:
        display = row["display"] if isinstance(row["display"], dict) else {}
        brief = display.get("brief") if isinstance(display.get("brief"), dict) else None
        title = brief.get("headline") if brief is not None else row["title"]
        if not lead_seen:
            headline = title if isinstance(title, str) and title.strip() else None
            source = _source(row, edition["frozen_sources"])
            lead_seen = True
        story = stories.setdefault(row["item_id"], {"titles": set(), "blocks": {}, "briefs": set()})
        if isinstance(title, str) and title.strip():
            story["titles"].add(title)
        if brief is not None:
            if isinstance(brief.get("text"), str):
                story["briefs"].add(brief["text"])
            continue
        payload = row["payload"] if isinstance(row["payload"], dict) else {}
        if (
            row["part"] in (None, 1)
            and row["role"] not in ("brief", "rail")
            and display.get("look") not in ("tile", "line")
            and isinstance(payload.get("summary"), str)
        ):
            story["briefs"].add(payload["summary"])
        body = payload.get("body") if printable(payload) else None
        if not isinstance(body, list) or display.get("look") in ("tile", "line"):
            continue
        start = row["block_start"] if row["block_start"] is not None else 0
        end = row["block_end"] + 1 if row["block_end"] is not None else len(body)
        for index in range(max(start, 0), min(end, len(body))):
            story["blocks"][index] = _block_text(body[index])
    words = sum(
        len(text.split())
        for story in stories.values()
        for text in [*story["titles"], *story["briefs"], *story["blocks"].values()]
    )
    instant = edition["composed_at"].astimezone(UTC)
    return {
        "id": str(edition["id"]),
        "paper_id": str(edition["profile_id"]),
        "number": edition["number"],
        "composed_at": instant,
        "archive_date": instant.date(),
        "item_count": len(stories),
        "headline": headline,
        "source": source,
        "reading_minutes": (words + 199) // 200 if words else None,
    }


async def list_editions(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    start: date | None,
    end: date | None,
    paper: uuid.UUID | None,
    q: str | None,
    cursor: str | None,
    limit: int,
) -> dict[str, Any]:
    q = q or None
    query = _query(start, end, paper, q)
    position = _decode(cursor, query) if cursor is not None else None
    start_time = datetime.combine(start, time.min, UTC) if start else None
    end_time = datetime.combine(end, time.min, UTC) if end else None
    repo = ArchiveRepository(session, user_id=user_id)
    total, rows, placements = await repo.page(
        start=start_time, end=end_time, paper=paper, q=q, cursor=position, limit=limit
    )
    by_edition: dict[uuid.UUID, list[Any]] = defaultdict(list)
    for row in placements:
        by_edition[row["edition_id"]].append(row)
    page = rows[:limit]
    return {
        "items": [_summary(row, by_edition[row["id"]]) for row in page],
        "next_cursor": _encode(query, page[-1]) if len(rows) > limit else None,
        "total": total,
    }


async def list_papers(session: AsyncSession, *, user_id: uuid.UUID) -> list[dict[str, str]]:
    rows = await ArchiveRepository(session, user_id=user_id).papers()
    return [
        {"id": str(row["id"]), "name": row["name"], "accent": "#70483c", "style": "classic"}
        for row in rows
    ]


async def list_months(session: AsyncSession, *, user_id: uuid.UUID) -> dict[str, Any]:
    rows = await ArchiveRepository(session, user_id=user_id).months()
    return {
        "total": sum(row["count"] for row in rows),
        "months": [{"month": row["month"], "count": row["count"]} for row in rows],
    }
