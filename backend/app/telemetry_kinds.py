"""The kinds the local telemetry recorder can write, and the table each lands in.

`TDT_TELEMETRY_KINDS` is a selector *inside* the one master switch
(`TDT_LOCAL_TELEMETRY`). Adding a future kind is a row in `KIND_TABLES`, never a new
setting key; the recorder already owns one fixed table per kind.
"""

from __future__ import annotations

KIND_TABLES: dict[str, str] = {
    "jobs": "spans",
    "http": "product_spans",
    "resources": "resource_samples",
}
KINDS: tuple[str, ...] = tuple(KIND_TABLES)


def parse_kinds(raw: str | None) -> frozenset[str]:
    """The kinds a comma-separated setting names; empty means every known kind.

    Unknown names raise `ValueError` so a typo fails configuration at startup
    rather than recording nothing while claiming to record something.
    """
    if raw is None or not raw.strip():
        return frozenset(KINDS)
    chosen: set[str] = set()
    for part in raw.split(","):
        name = part.strip().lower()
        if not name:
            continue
        if name not in KIND_TABLES:
            known = ", ".join(KINDS)
            raise ValueError(f"unknown telemetry kind: {name!r}; known kinds: {known}")
        chosen.add(name)
    return frozenset(chosen) if chosen else frozenset(KINDS)
