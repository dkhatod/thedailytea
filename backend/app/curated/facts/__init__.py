"""Facts from a stored item version: the only material the engine may print.

`build_facts(version)` is the whole surface (plan step 3). It is pure: the
database read belongs to a service, which fills `StoredVersion` from one
immutable row. A per-source adapter (`facts.adapters`) states what its payload
states; the shared rules in `facts.build` apply to every source alike.

This package imports `app.curated.contracts` and nothing else from the
repository (`pyproject.toml`, "The curated facts import only the contracts").
"""

from __future__ import annotations

from .adapter_types import Draft, FactsError, StoredVersion
from .adapters import ADAPTERS
from .build import build_facts

__all__ = ["ADAPTERS", "Draft", "FactsError", "StoredVersion", "build_facts"]
