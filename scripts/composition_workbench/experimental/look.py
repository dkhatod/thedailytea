"""A look: the palette, the type, and the rules a designer can curate.

A look is data, not code. It holds the paper's inks, the planner's weights and the
devices and events that are switched on, so a designer can try a look, and an
owner can curate one, without editing the planner or the drawing.

The file is TOML because it is meant to be edited by hand and diffed in review.
Every value has a default, so a look that names two inks is still a complete look.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

DEFAULT_PALETTE: dict[str, str] = {
    "paper": "#efe7d4",
    "ink": "#211e19",
    "muted": "#675e50",
    "rule": "#a2968180",
    "hair": "#211e19",
    "accent": "#8a3f2c",
}

DEFAULT_DEVICES: tuple[str, ...] = (
    "opening-pair",
    "text-led",
    "primary-rail",
    "stacked-bands",
    "picture-column",
    "quiet-close",
    "quiet-sheet",
    "catch-up",
    "photo-band",
    "picture-panel",
    "chart-panel",
    "brief-bar",
)

DEFAULT_EVENTS: tuple[str, ...] = ("drop-cap", "pull-quote", "number-panel")


@dataclass(frozen=True, slots=True)
class Look:
    """One curated look: inks, weights, and what is switched on."""

    name: str
    label: str
    intent: str = ""
    """One line on what this artist is after. Curators read the studio by it."""
    palette: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_PALETTE))
    weights: dict[str, int] = field(default_factory=dict)
    devices: tuple[str, ...] = DEFAULT_DEVICES
    """The devices this look allows. It defaults to the whole catalogue: a look
    curates weights, colour and tempo, and ignorance of a device is not a voice."""
    events: tuple[str, ...] = DEFAULT_EVENTS
    max_events_per_page: int = 1

    def ink(self, role: str) -> str:
        return self.palette.get(role, DEFAULT_PALETTE[role])

    def with_weights(self, **changes: int) -> Look:
        return replace(self, weights={**self.weights, **changes})


def _table(raw: dict[str, Any], key: str) -> dict[str, Any]:
    value = raw.get(key)
    return value if isinstance(value, dict) else {}


def look_from_dict(raw: dict[str, Any], *, name: str = "") -> Look:
    palette = {**DEFAULT_PALETTE, **_table(raw, "palette")}
    weights = {key: int(value) for key, value in _table(raw, "weights").items()}
    enabled = _table(raw, "enabled")
    # An empty list means "switch everything off", which is a legitimate look to
    # test the fallback. Only a missing key takes the default.
    devices = tuple(str(entry) for entry in enabled.get("devices", DEFAULT_DEVICES))
    # `disabled` is the narrow way to say what a voice refuses, and it survives a
    # catalogue that grows: a look that lists only what it allows goes stale.
    refused = {str(entry) for entry in enabled.get("disabled", ())}
    if "devices" in enabled:
        devices = tuple(device for device in devices if device not in refused)
    else:
        devices = tuple(device for device in DEFAULT_DEVICES if device not in refused)
    events = tuple(str(entry) for entry in enabled.get("events", DEFAULT_EVENTS))
    return Look(
        name=str(raw.get("name") or name or "look"),
        label=str(raw.get("label") or raw.get("name") or name or "Look"),
        intent=str(raw.get("intent") or ""),
        palette={key: str(value) for key, value in palette.items()},
        weights=weights,
        devices=devices,
        events=events,
        max_events_per_page=int(enabled.get("max_events_per_page", 1)),
    )


def load(path: Path) -> Look:
    """Read one look file. A malformed look fails loudly, never silently."""
    raw = tomllib.loads(path.read_text())
    return look_from_dict(raw, name=path.stem)


def load_all(directory: Path) -> tuple[Look, ...]:
    """Every look in a directory, in name order, so the showcase is stable."""
    if not directory.is_dir():
        return (DEFAULT,)
    looks = tuple(load(path) for path in sorted(directory.glob("*.toml")))
    return looks or (DEFAULT,)


DEFAULT = Look(name="paper-7", label="Paper, study 7")


__all__ = [
    "DEFAULT",
    "DEFAULT_DEVICES",
    "DEFAULT_EVENTS",
    "DEFAULT_PALETTE",
    "Look",
    "load",
    "load_all",
    "look_from_dict",
]
