"""Regenerate the compact rail's synthetic browser fixture with the real solver.

Run from the repo root:
    PYTHONPATH=backend uv run python -m tests.brief_rail_fixture

No database or user content. Prints the fixture to stdout; the tests compare
this output with frontend/src/lib/server/fixtures/compact-brief-edition.json.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict

from app.composition.layout import Block, BlockItem, PageGeometry, Section, solve
from app.composition.typography import TypeSpec

COPY = (
    "The morning report follows the changing city, from the first train to the last market "
    "stall. Neighbours share plans for the week and explain what they hope to preserve. "
)


def _item(index: int, title: str, repeats: int) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.UUID(int=index),
        title=title,
        text=COPY * repeats,
        blocks=tuple({"kind": "paragraph", "text": COPY * 2} for _ in range(repeats // 2)),
        source="Local desk",
    )


def _camel(value: object) -> object:
    if isinstance(value, dict):
        return {
            key.split("_")[0] + "".join(part.title() for part in key.split("_")[1:]): _camel(v)
            for key, v in value.items()
        }
    if isinstance(value, list):
        return [_camel(v) for v in value]
    return value


def build() -> dict[str, object]:
    lead = _item(1, "A quieter street begins with the morning", 8)
    briefs = (
        _item(2, "The market opens early", 4),
        _item(3, "A new path beside the river", 4),
        _item(4, "The last train runs later", 4),
    )
    # Include the full stories, so every brief exercises the inside-page pointer.
    sections = (
        Section(
            "front", (Block("lead", (lead,), style="lead"), Block("rail", briefs, style="brief"))
        ),
        Section("latest", (Block("stories", briefs, style="story"),), pages=None),
    )
    geometry, spec = PageGeometry(), TypeSpec()
    plan = solve(sections=sections, geometry=geometry, type_spec=spec)
    originals = {item.item_version_id: item for item in (lead, *briefs)}
    positions: dict[str, int] = {}
    items: list[dict[str, object]] = []
    for p in plan.placements:
        original = originals[p.item_version_id]
        position = positions.get(p.section_key, 0)
        positions[p.section_key] = position + 1
        placement = asdict(p)
        placement.pop("item_version_id")
        display = placement.pop("display")
        items.append(
            {
                "sectionKey": p.section_key,
                "position": position,
                "type": "article",
                "title": original.title,
                "url": f"https://example.test/story/{original.item_version_id.int}",
                "publishedAt": "2026-10-21T06:00:00Z",
                "source": original.source,
                "body": list(original.blocks),
                "reasons": [],
                "display": display,
                "placement": _camel(placement),
            }
        )
    return {
        "composerVersion": "6",
        "paperName": "The Daily Tea",
        "number": 1,
        "localDate": "2026-10-21",
        "composedAt": "2026-10-21T07:00:00Z",
        "timezone": "UTC",
        "status": "ready",
        "pageCount": plan.page_count,
        "geometry": _camel(geometry.to_json()),
        "typeSpec": _camel(spec.to_json()),
        "layout": {
            "schema": 3,
            "name": "Front page",
            "sections": [
                {
                    "key": "front",
                    "title": "Front Page",
                    "span": 12,
                    "style": "lead",
                    "blocks": [{"key": "lead", "style": "lead"}, {"key": "rail", "style": "brief"}],
                },
                {
                    "key": "latest",
                    "title": "Latest",
                    "span": 12,
                    "style": "story",
                    "blocks": [{"key": "stories", "style": "story"}],
                },
            ],
        },
        "items": items,
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=2) + "\n", end="")
