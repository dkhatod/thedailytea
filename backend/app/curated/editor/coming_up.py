"""The kinds that print in the end panel's "Coming up", never desk rows."""

from __future__ import annotations

from app.curated.contracts import kind_policy
from app.curated.contracts.facts import ItemKind

COMING_UP_KINDS: tuple[ItemKind, ...] = kind_policy.coming_up_kinds()
