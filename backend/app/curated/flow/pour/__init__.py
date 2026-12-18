"""The curated flow's pour sub-role: page placement and pouring.

Modules stay importable lazily so cross-role import order cannot cycle.
"""

from __future__ import annotations

import importlib
from typing import Any

MODULES = (
    "pour",
    "pour_fill",
    "pour_membership",
    "pour_page",
    "pour_section",
    "pour_state",
)


def __getattr__(name: str) -> Any:
    if name in MODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = module
        return module
    raise AttributeError(name)
