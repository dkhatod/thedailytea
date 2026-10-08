"""The retention registry (docs/extension-seams.md §2 item 4).

Retention prunes `item_versions` that no edition references
(docs/data-model.md §8). A table that references `item_versions` pins the
versions it points at, so retention must not purge them. Every such table is
listed here.

`test_retention.py` fails when the registry and the schema disagree — a fast
check against the migrations, and a slow check against live Postgres — so a
feature cannot let retention delete saved or shared items.

`item_versions` does not exist yet; it lands in sub-project 3. The registry is
therefore empty, and both checks assert exactly that until then.
"""

from __future__ import annotations

RETENTION_REGISTRY: frozenset[str] = frozenset()
