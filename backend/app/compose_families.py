"""The bounded fixed families a compose job is timed in, and the callback that reports them.

One vocabulary with two readers: the curated composer times each family where its work is
already wrapped and hands out `on_stage(name, ms)`; the telemetry recorder's allow-list
accepts exactly these compose stage names and refuses anything else, so no desk, candidate
or content string can ever become a stage. Family = stage name.
"""

from __future__ import annotations

import os
from collections.abc import Callable

#: Stage name per compose family, in the order the composer spends them.
FAMILIES: tuple[str, ...] = (
    "compose.facts",
    "compose.editorial",
    "compose.setup",
    "compose.arrangements",
    "compose.templates",
    "compose.crowns",
    "compose.axes_trials",
    "compose.settle_pinned",
    "compose.scales",
    "compose.finish",
    "compose.critic",
)

#: The one callback shape: family stage name and the aggregated milliseconds spent in it.
OnStage = Callable[[str, int], None]


def compose_workers() -> int:
    """`Settings.compose_workers` for the curated fan-out, read in the app layer.

    The curated engine imports no app layer; its caller supplies the width. An explicit
    `TDT_COMPOSE_WORKERS` env value yields 0 so the engine's own env rung wins it (the setting
    is the `.env`/injected-Settings half). Configuration failure degrades to 0 (the rung).
    """
    if os.environ.get("TDT_COMPOSE_WORKERS", "").strip().isdigit():
        return 0
    try:
        from app.config import load_settings

        return max(0, int(load_settings().compose_workers))
    except Exception:
        return 0
