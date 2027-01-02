"""Owned synthetic festival schedule plugin: payload.facts only, no app internals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from thedailytea_sdk.sdk import FetchContext, FetchResult, Item

PICTURE = (
    "https://owned-fixtures.thedailytea.invalid/section/festival_programme/quiet-poster-v1.png"
)


def _prose(title: str, deck: str) -> dict[str, Any]:
    return {
        "title": title,
        "meta": ["Harbourlight", "Saturday 12 June 2027"],
        "deck": deck,
        "byline": "Harbour Festival",
        "reading_minutes": 2,
        "body": [
            "Three stages on the quay, one evening programme.",
            "All times are stated by the festival office.",
        ],
        "credits": ["Harbour Festival"],
    }


def _picture() -> dict[str, Any]:
    return {
        "url": PICTURE,
        "kind": "illustration",
        "credit": "Harbour Festival",
        "caption": "Owned synthetic poster fixture",
        "alt": "Abstract harbour poster",
    }


def _item(external_id: str, title: str, facts: dict[str, Any]) -> Item:
    return {
        "type": "festival@1",
        "schema_version": 1,
        "external_id": external_id,
        "title": title,
        "url": f"https://example.invalid/harbour/{external_id}",
        "published_at": datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        "payload": {"facts": facts},
    }


async def fetch(ctx: FetchContext, config: dict[str, object]) -> FetchResult:
    del ctx, config
    rows = _item(
        "sessions",
        "Harbour Festival 2027 Sessions",
        {
            "zone": "Europe/London",
            "prose": _prose("Harbour", "Eight hours, two halls."),
            "ordered_rows": [
                {"title": "Opening Recital", "duration_s": 2400},
                {"title": "Late Set", "duration_s": 3600},
            ],
            "picture": _picture(),
        },
    )
    events = _item(
        "timeline",
        "Harbour Festival 2027 Timeline",
        {
            "zone": "Europe/London",
            "prose": _prose("Harbour Live", "Doors open at half past five."),
            "start_times": [
                {
                    "id": "e1",
                    "label": "Opening Recital",
                    "at": "2027-06-12T18:00:00+01:00",
                    "end": "2027-06-12T19:30:00+01:00",
                    "venue": "The Long Room",
                    "body": "Doors 17:30.",
                    "credits": ["Mira Solano"],
                },
                {
                    "id": "e2",
                    "label": "Late Set",
                    "at": "2027-06-12T20:00:00+01:00",
                    "end": "2027-06-12T21:00:00+01:00",
                    "venue": "The Quay Stage",
                    "body": "",
                    "credits": ["Harbour Festival"],
                },
            ],
            "picture": _picture(),
        },
    )
    return [rows, events]
