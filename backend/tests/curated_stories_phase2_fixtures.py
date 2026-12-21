"""Fixture helpers for the stories phase-2 tests."""

from __future__ import annotations

from typing import Any

from app.curated.contracts.facts import ItemFacts
from tests.curated_editor_fixtures import WHEN, facts

TITLE = "Harbour bridge reopens after storm repairs"


def _story_item(ident: str, source: str, *, words: int = 200) -> ItemFacts:
    """One cross-source report of the same event, with a reading body."""
    item = facts(ident, source=source, minutes=5, words=words, published=WHEN)
    return item.model_copy(update={"title": TITLE})


def _other(ident: str, source: str, title: str) -> ItemFacts:
    item = facts(ident, source=source, minutes=5, words=80, published=WHEN)
    return item.model_copy(update={"title": title})


def _pool() -> list[ItemFacts]:
    return [
        _story_item("principal", "src1", words=300),
        _story_item("member", "src2"),
        _other("d", "src3", "Museum gains a new director"),
        _other("e", "src4", "Postage stamps rise in price"),
        _other("f", "src5", "Local bakery wins an award"),
        _other("g", "src6", "Railway timetable changes next month"),
    ]


def _desks() -> dict[str, str | None]:
    names = ("news", "local", "watching", "listen", "news", "local")
    return {f"src{i}": desk for i, desk in enumerate(names, 1)}


def no_member(page: Any) -> Any:
    return page.model_copy(
        update={
            "primitives": [one for one in page.primitives if one.item_id != "member"],
            "rids": [one for one in page.rids if one != "member"],
        }
    )
