"""The curated flow's measure sub-role: text and block measurement.

Modules stay importable lazily so cross-role import order cannot cycle.
"""

from __future__ import annotations

import importlib
from typing import Any

MODULES = (
    "block_layout",
    "block_text",
    "fits",
    "leadfit",
    "type_column",
    "type_ink",
)


def __getattr__(name: str) -> Any:
    if name in MODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = module
        return module
    raise AttributeError(name)
