"""The eight fixed families a compose job is timed in, and the callback that reports them.

One vocabulary with two readers: the curated composer times each family where its work is
already wrapped and hands out `on_stage(name, ms)`; the telemetry recorder's allow-list
accepts exactly these compose stage names and refuses anything else, so no desk, candidate
or content string can ever become a stage. Family = stage name.
"""

from __future__ import annotations

from collections.abc import Callable

#: Stage name per compose family, in the order the composer spends them.
FAMILIES: tuple[str, ...] = (
    "compose.facts",
    "compose.editorial",
    "compose.arrangements",
    "compose.templates",
    "compose.crowns",
    "compose.axes_trials",
    "compose.settle_pinned",
    "compose.critic",
)

#: The one callback shape: family stage name and the aggregated milliseconds spent in it.
OnStage = Callable[[str, int], None]
