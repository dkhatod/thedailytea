"""The curated flow's pages sub-role: page-end and page furniture.

Modules stay importable lazily so cross-role import order cannot cycle.
"""

from __future__ import annotations

import importlib
from typing import Any

MODULES = (
    "page_accent",
    "page_air",
    "page_end",
    "page_end_field",
    "page_end_hole",
    "page_end_mark",
    "page_keep",
    "page_names",
    "page_offers",
    "part_adapter",
    "page_side_offer",
    "pages",
)


def __getattr__(name: str) -> Any:
    if name in MODULES:
        module = importlib.import_module(f"{__name__}.{name}")
        globals()[name] = module
        return module
    raise AttributeError(name)
