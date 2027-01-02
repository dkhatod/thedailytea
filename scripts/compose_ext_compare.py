"""House-versus-pack comparison rows for the composition preview front door.

Split out of `compose_ext_preview.py` so that module stays inside its size budget; the
comparison is a pure reading of two measured style results, with no composition of its own.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _diff_values(left: Any, right: Any, path: str) -> list[dict[str, Any]]:
    if isinstance(left, dict) and isinstance(right, dict):
        rows: list[dict[str, Any]] = []
        for key in sorted(set(left) | set(right)):
            child = f"{path}.{key}" if path else str(key)
            if key not in left:
                rows.append({"path": child, "house": None, "pack": right[key]})
            elif key not in right:
                rows.append({"path": child, "house": left[key], "pack": None})
            else:
                rows.extend(_diff_values(left[key], right[key], child))
        return rows
    if isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        rows = []
        for index, (one, two) in enumerate(zip(left, right, strict=True)):
            rows.extend(_diff_values(one, two, f"{path}[{index}]"))
        return rows
    if left != right:
        return [{"path": path, "house": left, "pack": right}]
    return []


def _style_changes(house: Any, pack: Any) -> list[dict[str, Any]]:
    return [
        *_diff_values(
            house.tokens.model_dump(mode="json"),
            pack.tokens.model_dump(mode="json"),
            "tokens",
        ),
        *_diff_values(
            {role: spec.model_dump(mode="json") for role, spec in house.types.items()},
            {role: spec.model_dump(mode="json") for role, spec in pack.types.items()},
            "types",
        ),
        *_diff_values(
            [look.model_dump(mode="json") for look in house.looks],
            [look.model_dump(mode="json") for look in pack.looks],
            "looks",
        ),
    ]


def _summary(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "pages": row.get("pages"),
        "desks": row.get("desks"),
        "slack_px": row.get("slack_px"),
        "foot_px": row.get("foot_px"),
        "air_px": row.get("air_px"),
        "hole_px": row.get("hole_px"),
        "reasons": row.get("reasons"),
    }


def comparison(
    base_style: str,
    house: Any,
    pack: Any,
    house_measures: Mapping[str, Any],
    pack_measures: Mapping[str, Any],
) -> dict[str, Any]:
    frames: dict[str, Any] = {}
    for frame_id, row in pack_measures.items():
        house_row = house_measures.get(frame_id) or {}
        house_slack = (house_row.get("slack_px") or {}).get("median")
        pack_slack = (row.get("slack_px") or {}).get("median")
        house_foots = house_row.get("foot_px") or []
        pack_foots = row.get("foot_px") or []
        delta = {
            "pages": int(row.get("pages") or 0) - int(house_row.get("pages") or 0),
            "slack_px_median": (
                round(float(pack_slack) - float(house_slack), 1)
                if pack_slack is not None and house_slack is not None
                else None
            ),
            "foot_px_min": (
                min(pack_foots) - min(house_foots) if pack_foots and house_foots else None
            ),
            "air_px": (row.get("air_px") or 0) - (house_row.get("air_px") or 0),
            "hole_px": (row.get("hole_px") or 0) - (house_row.get("hole_px") or 0),
        }
        frames[frame_id] = {
            "house": _summary(house_row),
            "pack": _summary(row),
            "delta": delta,
        }
    return {
        "base_style": base_style,
        "changed": _style_changes(house, pack),
        "frames": frames,
    }
