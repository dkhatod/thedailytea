"""Regenerate the looks browser fixture with the real solver.

Run from the repo root:
    PYTHONPATH=backend uv run python -m tests.looks_fixture

One block per new look, so the Playwright calibration can measure what each
look draws against the rows the composer reserved (TASK-DK0093). No database and
no user content. The tests compare this output with
`frontend/src/lib/server/fixtures/looks-edition-no1.json`.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from datetime import UTC, datetime

from app.composition.facets import facets_of, frozen_facets
from app.composition.layout import Block, BlockItem, PageGeometry, Section, solve
from app.composition.typography import TypeSpec

DAY = "2026-11-14"


def _item(
    seed: int,
    item_type: str,
    title: str,
    *,
    payload: dict[str, object],
    subtitle: str | None = None,
    source: str = "Local desk",
) -> BlockItem:
    published = datetime(2026, 11, 14, 9, 0, tzinfo=UTC)
    facets = facets_of(item_type, title, payload, published_at=published)
    return BlockItem(
        item_version_id=uuid.UUID(int=seed),
        text=title,
        title=title,
        item_type=item_type,
        facets=facets,
        source=source,
        summary=subtitle,
    )


def _video(seed: int, title: str, subtitle: str) -> BlockItem:
    # 16:9 art: the block's one aspect, so the grid rows are wide and short.
    return _item(
        seed,
        "video",
        title,
        payload={
            "image": {
                "url": f"https://picsum.photos/seed/looks-{seed}/640/360",
                "width": 640,
                "height": 360,
            },
            "duration_s": 245 + seed,
            "author": subtitle,
        },
        subtitle=subtitle,
        source="Night Shift",
    )


def _podcast(seed: int, title: str, subtitle: str, summary: str) -> BlockItem:
    return _item(
        seed,
        "podcast",
        title,
        payload={
            "image": {"url": f"https://picsum.photos/seed/looks-{seed}/300/300"},
            "summary": summary,
        },
        subtitle=subtitle,
        source="The Long Listen",
    )


def _release(seed: int, title: str, subtitle: str) -> BlockItem:
    return _item(
        seed,
        "release",
        title,
        payload={"badge": "Album", "author": subtitle, "summary": "A first listen."},
        subtitle=subtitle,
        source="Weekly Release",
    )


def _event(seed: int, title: str, place: str, hour: int, minute: int) -> BlockItem:
    return _item(
        seed,
        "event",
        title,
        payload={
            "starts_at": f"2026-11-{14 + seed % 2:02d}T{hour:02d}:{minute:02d}:00Z",
            "location": place,
            "badge": "Live",
        },
        subtitle=place,
        source="What's On",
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


# One block per look. The first section opens the paper, and a media panel is
# never the lead, so the tile block can lead without becoming a story.
BLOCKS: tuple[tuple[str, str, tuple[BlockItem, ...], str | None, str | None], ...] = (
    (
        "watch",
        "Watch",
        (
            _video(11, "The night shift at the harbour", "Ana Ruiz"),
            _video(12, "A bridge learns its own name", "Tomas Lipp"),
            _video(13, "Four hundred buses start at once", "Ada Nwosu"),
            _video(14, "The last ferry out of winter", "Jonas Meyer"),
        ),
        "video",
        None,
    ),
    (
        "listen",
        "Listen",
        (
            _podcast(
                21,
                "What the water remembers",
                "Episode 41",
                "Two engineers walk the flood line of a city that keeps rebuilding.",
            ),
            _podcast(
                22,
                "The quiet part of the market",
                "Episode 42",
                "Before the stalls open, the square belongs to the sweepers.",
            ),
            _podcast(
                23,
                "An hour on the last local line",
                "Episode 43",
                "The train that stops where nobody gets on.",
            ),
        ),
        None,
        None,
    ),
    (
        "releases",
        "Out this week",
        (
            _release(31, "Ash and Evening", "Mira Vale"),
            _release(32, "Three Rooms", "The Kestrels"),
            _release(33, "Low Country Lullaby", "Oskar Lind"),
        ),
        None,
        None,
    ),
    (
        "whatson",
        "What's on",
        (
            _event(41, "Night market on the quay", "Quay 4", 18, 0),
            _event(42, "Late screening: The Harbour", "Rialto", 21, 30),
            _event(43, "Winter swim, first tide", "North Beach", 7, 15),
            _event(44, "Repair café, bring one thing", "Old Library", 11, 0),
        ),
        None,
        None,
    ),
)


def build() -> dict[str, object]:
    sections = tuple(
        Section(name, (Block(name, items, media=media),), pages=None)
        for name, _, items, media, _ in BLOCKS
    )
    geometry, spec = PageGeometry(), TypeSpec()
    plan = solve(
        sections=sections,
        geometry=geometry,
        type_spec=spec,
        timezone=UTC,
    )
    originals = {item.item_version_id: item for _, _, items, _, _ in BLOCKS for item in items}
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
                "type": original.item_type,
                "title": original.title,
                "url": f"https://example.test/looks/{original.item_version_id.int}",
                "publishedAt": "2026-11-14T09:00:00Z",
                "source": original.source,
                "summary": original.summary,
                "reasons": [],
                "facets": _camel(frozen_facets(original.facets)) if original.facets else None,
                "display": {
                    **display,
                    # The frozen record, snake case, as the composer stores it.
                    "facets": display.get("facets"),
                },
                "placement": _camel(placement),
            }
        )
    return {
        "composerVersion": "8",
        "paperName": "The Daily Tea",
        "number": 1,
        "localDate": DAY,
        "composedAt": "2026-11-14T07:00:00Z",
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
                    "key": name,
                    "title": title,
                    "span": 12,
                    "style": "list",
                    "blocks": [{"key": name}],
                }
                for name, title, _, _, _ in BLOCKS
            ],
        },
        "items": items,
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=2) + "\n", end="")
