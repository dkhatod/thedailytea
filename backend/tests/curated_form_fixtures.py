"""Lane-1 fixtures from the approved route card (design §3.2).

Dev-only: no invented facts, no prose reasons. The route's shape, desk, format and
head block all exist at the base revision.
"""

from __future__ import annotations

from typing import Any

ROUTE: dict[str, Any] = {
    "route_id": "anime.grid",
    "shape": "programme",
    # The Anime desk holds the anime form (7 December 2026: the desk split gave the
    # shows a desk of their own, so a route naming the form names that desk).
    "desk_id": "anime",
    "form": "anime.grid",
    "format": "watch_grid",
    "head_block": "watch-hero",
    "predicates": [{"path": "entries", "op": "present"}],
    "rungs": [
        {
            "min_entries": 1,
            "max_entries": 4,
            "form": "anime.grid",
            "floor_px": {"band": 150, "title": 16},
            "band_sort": ["entry.airs_at"],
        }
    ],
    "slots": [{"slot": "episode.air", "fact": "entry.airs_at", "format": "zone_hour"}],
    "grammar": {
        "plane": "plane.watch",
        "fill": "fill.display",
        "scale": "scale.two_level",
        "palette_rule": "palette.hero",
        "kicker_rule": "kicker.watch",
    },
    "body_source": "none",
}

DIRECTION: dict[str, Any] = {
    "route_id": "anime.grid",
    "form": "anime.grid",
    "plane": {
        "order": ["atmosphere", "art", "type"],
        "cross": {
            "element": "episode.numeral",
            "from_plane": "art",
            "to_plane": "type",
        },
        "art_area_pct": 0.78,
        "bleed": True,
        "rhythm": ["poster", "index"],
    },
    "fill": {
        "source": "entry.picture",
        "colour": "entry.colour",
        "fallback": {"tone": "chalk", "edge_px": 0.55, "ink": ["accent", "light", "paper"]},
    },
    "scale": {
        "roles": ["display", "small"],
        "monumental": "episode.numeral",
        "floor_px": {"title": 16, "numeral": 30},
    },
    "palette": {
        "key": "entry.colour",
        "ground_from": "hero",
        "accent_from": "hero",
        "contrast_floor": 4.5,
        "spread": 0.08,
    },
    "kicker": {
        "vocabulary": ["binge_drop", "returns", "new"],
        "predicate": {"path": "entries", "op": "present"},
        "code": "binge_drop",
    },
}
