"""The curated flow's settle sub-role: settling and arrangement search.

Modules stay importable lazily so cross-role import order cannot cycle.
"""

from __future__ import annotations

import importlib
from typing import Any

MODULES = (
    "arrange",
    "arrange_compat",
    "arrangement_cost",
    "arrangement_offer",
    "board_cells",
    "pack_board",
    "settle_caps",
    "settle_ends",
    "settle_findings",
    "settle_guard",
    "settle_measure",
    "settlement",
)


def __getattr__(name: str) -> Any:
    if name in MODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = module
        return module
    raise AttributeError(name)
