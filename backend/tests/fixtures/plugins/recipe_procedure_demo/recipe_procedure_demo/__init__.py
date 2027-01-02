"""Owned synthetic recipe plugin: payload.facts only, no app internals."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from thedailytea_sdk.sdk import FetchContext, FetchResult, Item

PICTURE_URL = "https://owned-fixtures.thedailytea.invalid/facts/recipe_procedure_demo/loaf-v1.png"


def _prose(
    title: str,
    deck: str,
    *,
    reading_minutes: int | None,
    body: list[str],
) -> dict[str, Any]:
    prose: dict[str, Any] = {
        "title": title,
        "meta": ["Test Kitchen", "Autumn 2027"],
        "deck": deck,
        "byline": "Test Kitchen",
        "body": body,
        "credits": ["Test Kitchen recipe card"],
    }
    if reading_minutes is not None:
        prose["reading_minutes"] = reading_minutes
    return prose


def _picture() -> dict[str, Any]:
    return {
        "url": PICTURE_URL,
        "kind": "illustration",
        "credit": "Test Kitchen",
        "caption": "Owned synthetic loaf illustration",
        "alt": "A scored loaf on a board",
    }


def _item(external_id: str, title: str, payload: dict[str, Any]) -> Item:
    return {
        "type": "article@1",
        "schema_version": 1,
        "external_id": external_id,
        "title": title,
        "url": f"https://example.invalid/kitchen/{external_id}",
        "published_at": datetime(2027, 6, 1, 9, 0, tzinfo=UTC),
        "payload": payload,
    }


async def fetch(ctx: FetchContext, config: dict[str, object]) -> FetchResult:
    del ctx, config
    loaf = _item(
        "loaf",
        "Sourdough at home",
        {
            "length_hint": {"kind": "words", "value": 1200},
            "facts": {
                "form": "article",
                "shape": "procedure",
                "prose": _prose(
                    "Sourdough at home",
                    "One loaf, two days, no shortcuts.",
                    reading_minutes=3,
                    body=[
                        "The starter is ready when it doubles within four hours.",
                        "Bake in a covered tin for the first thirty minutes.",
                    ],
                ),
                "procedure": {
                    "steps": [
                        "200 g flour mixed with 150 ml water.",
                        "Fold the dough every hour.",
                        "Bake the loaf covered, then uncovered.",
                    ],
                    "ingredients": ["200 g flour", "150 ml water", "1 tsp salt"],
                    "tools": ["loaf tin", "kitchen scale"],
                    "makes": {"value": 1, "unit": "loaf"},
                    "duration_s": 5400,
                },
                "picture": _picture(),
            },
        },
    )
    stock = _item(
        "stock",
        "A weekday stock",
        {
            "length_hint": {"kind": "words", "value": 1200},
            "facts": {
                "form": "article",
                "shape": "story",
                "prose": _prose(
                    "A weekday stock",
                    "Vegetable trimmings, one pot, four hours.",
                    reading_minutes=None,
                    body=["Cover the trimmings with cold water.", "Simmer gently."],
                ),
                "picture": _picture(),
            },
        },
    )
    return [loaf, stock]
