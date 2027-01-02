"""Partial colour, type and space token overrides for pack-local sheets."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .tokens_error import TokenError

OVERRIDE_NAMESPACES = ("colour", "type", "space")
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")


def apply_overrides(
    node: dict[str, Any],
    overrides: Mapping[str, Any],
    where: str,
    *,
    allow_new_type_roles: bool = False,
    allow_new_frames: bool = False,
) -> None:
    if not isinstance(overrides, dict):
        raise TokenError(
            f"{where}: token overrides must be a JSON object",
            code="token_override_shape",
            fix="Make tokens.json a JSON object naming colour, type or space leaves.",
        )
    if not overrides:
        raise TokenError(
            f"{where}: token overrides state no leaf",
            code="token_override_refused",
            fix="Override at least one existing colour, type or space leaf.",
        )
    _merge_overrides(
        node,
        overrides,
        "",
        where,
        allow_new_type_roles=allow_new_type_roles,
        allow_new_frames=allow_new_frames,
    )


def _merge_overrides(
    node: dict[str, Any],
    patch: Mapping[str, Any],
    path: str,
    where: str,
    *,
    allow_new_type_roles: bool,
    allow_new_frames: bool,
) -> None:
    for key, value in patch.items():
        name = f"{path}.{key}" if path else str(key)
        if not path and key == "grid" and allow_new_frames:
            _add_frame_grid_rows(node, value, where)
            continue
        if not path and key not in OVERRIDE_NAMESPACES:
            raise TokenError(
                f"{where}: token override {name!r} is outside colour, type and space",
                code="token_override_refused",
                fix="Override only colour, type or space leaves; edit the base style's "
                "tokens.json for every other house value. A pack may add a new frame row "
                "under a new grid id.",
            )
        if key not in node:
            if allow_new_type_roles and path == "type" and isinstance(value, dict):
                node[key] = value
                continue
            raise TokenError(
                f"{where}: no token `{name}`: the base sheet states no such leaf",
                code="token_override_unknown",
                fix=f"Override an existing colour, type or space leaf instead of {name!r}.",
            )
        current = node[key]
        if isinstance(value, dict):
            if not value:
                raise TokenError(
                    f"{where}: token override `{name}` states no leaf",
                    code="token_override_refused",
                    fix=f"Name at least one leaf under {name!r}.",
                )
            if not isinstance(current, dict):
                raise TokenError(
                    f"{where}: token `{name}` expects a value, not an object",
                    code="token_override_shape",
                    fix=f"State a single value for {name!r} instead of an object.",
                )
            _merge_overrides(
                current,
                value,
                name,
                where,
                allow_new_type_roles=allow_new_type_roles,
                allow_new_frames=allow_new_frames,
            )
            continue
        _override_value(name, current, value, where)
        node[key] = value


def _add_frame_grid_rows(node: dict[str, Any], value: Any, where: str) -> None:
    """A pack adds a frame row by a new grid id; it never edits a base frame's geometry."""
    if not isinstance(value, dict) or not value:
        raise TokenError(
            f"{where}: grid override must name a new frame id with its grid row",
            code="token_override_shape",
            fix="State grid.<new frame id> as a grid object; keep base frames out of a pack.",
        )
    grid = node.get("grid")
    if not isinstance(grid, dict):
        raise TokenError(
            f"{where}: the base token sheet states no grid object",
            code="token_override_refused",
            fix="Add the frame grid row to the base style tokens.json instead.",
        )
    for frame_id, row in value.items():
        if frame_id in grid:
            raise TokenError(
                f"{where}: grid frame {frame_id!r} already exists on the base sheet",
                code="token_override_refused",
                fix=f"Add a new frame id under grid instead of restating {frame_id!r}; "
                "override existing colour, type or space leaves for base values.",
            )
        if not isinstance(row, dict) or not row:
            raise TokenError(
                f"{where}: grid frame {frame_id!r} must state a grid object",
                code="token_override_shape",
                fix=f"State width_px, height_px, margins and columns for grid.{frame_id}.",
            )
        grid[frame_id] = row


def _override_value(name: str, current: Any, value: Any, where: str) -> None:
    if isinstance(current, dict):
        raise TokenError(
            f"{where}: token `{name}` is a group; override its leaves, not the group",
            code="token_override_shape",
            fix=f"Name one existing leaf under {name!r} instead of the whole group.",
        )
    if isinstance(current, list):
        if not isinstance(value, list):
            raise TokenError(
                f"{where}: token `{name}` expects a list of {len(current)} entries",
                code="token_override_shape",
                fix=f"State a list of {len(current)} entries for {name!r}.",
            )
        if len(value) != len(current):
            raise TokenError(
                f"{where}: token `{name}` must keep {len(current)} entries, got {len(value)}",
                code="token_override_shape",
                fix=f"State exactly {len(current)} entries for {name!r}.",
            )
        return
    if isinstance(current, bool):
        if not isinstance(value, bool):
            raise TokenError(
                f"{where}: token `{name}` expects a boolean",
                code="token_override_shape",
                fix=f"State true or false for {name!r}.",
            )
        return
    if isinstance(current, (int, float)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TokenError(
                f"{where}: token `{name}` expects a number",
                code="token_override_shape",
                fix=f"State a number for {name!r}.",
            )
        return
    if isinstance(current, str):
        if not isinstance(value, str):
            raise TokenError(
                f"{where}: token `{name}` expects a string",
                code="token_override_shape",
                fix=f"State a string for {name!r}.",
            )
        if name.startswith("colour.") and not HEX_COLOUR.match(value):
            raise TokenError(
                f"{where}: colour `{name}` value {value!r} is not #rrggbb",
                code="token_override_shape",
                fix="State a #rrggbb colour.",
            )
        return
    raise TokenError(
        f"{where}: token `{name}` cannot be overridden",
        code="token_override_refused",
        fix=f"Choose an existing colour, type or space leaf instead of {name!r}.",
    )
