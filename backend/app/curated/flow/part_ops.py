"""A fast frozen-dataclass copy for the layout hot path.

`dataclasses.replace` loops every field through `__init__` for every placed part; the
layout copies hundreds of parts per compose just to move one coordinate. A dataclass
without slots keeps its values in `__dict__`, so copying that dict and writing the changed
keys is the same frozen value (the generated `__eq__`, `__hash__` and `__repr__` read the
attributes) at a fraction of the cost. Classes with slots or unknown fields fall back to
`dataclasses.replace` unchanged.
"""

from __future__ import annotations

import dataclasses
from typing import Any


def with_part[T](obj: T, /, **changes: Any) -> T:
    """`dataclasses.replace(obj, **changes)`, without the per-field `__init__` loop."""
    cls = type(obj)
    if (
        not dataclasses.is_dataclass(obj)
        or hasattr(cls, "__slots__")
        or not hasattr(obj, "__dict__")
    ):
        return dataclasses.replace(obj, **changes)  # type: ignore[type-var]
    fields = getattr(cls, "__dataclass_fields__", {})
    if not all(name in fields for name in changes):
        return dataclasses.replace(obj, **changes)  # type: ignore[type-var]
    fresh = object.__new__(cls)
    fresh.__dict__.update(obj.__dict__)  # type: ignore[attr-defined]
    fresh.__dict__.update(changes)  # type: ignore[attr-defined]
    return fresh
