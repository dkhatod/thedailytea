"""The closed set of default desk rules, applied only after facts exist."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts


class DeskRule(NamedTuple):
    """One source-and-shape decision stated by the style, not a Python branch."""

    source_name: str
    shape: str
    desk: str
    code: str


_DOCUMENT = json.loads(
    (Path(__file__).resolve().parents[1] / "styles/magazine/desks.json").read_text()
)
#: Desks are style records; a new department adds a row, not an enum member.
DESK_IDS = tuple(desk for desk, row in _DOCUMENT.items() if "name" in row and "format" in row)
DESK_RULES = tuple(DeskRule(**row) for row in _DOCUMENT.get("desk_rules", ()))


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule,
) -> tuple[str, Reason]:
    """Return the item's desk and the rule that chose it."""
    for rule in DESK_RULES:
        if rule.source_name == item.source_name and rule.shape == item.shape:
            return rule.desk, Reason(
                kind="desk",
                code=rule.code,
                params={"source_name": rule.source_name, "shape": rule.shape, "desk": rule.desk},
            )
    stated = source_desks.get(item.source_id)
    if stated is not None and stated in DESK_IDS:
        return stated, Reason(kind="desk", code="desk.stated", params={"desk": stated})
    if item.kind in ("video", "episode"):
        desk, code = "watching", "desk.kind"
    elif item.kind == "event":
        desk, code = "local", "desk.kind"
    elif item.kind in ("podcast", "album", "track"):
        desk, code = "listening", "desk.kind"
    elif item.kind == "article" and item.length and item.length.value > cut_rule.medium_max_minutes:
        desk, code = "long_reads", "desk.length"
    elif item.kind == "article":
        desk, code = "news", "desk.kind"
    else:
        desk, code = "more", "desk.fallback"
    if stated is not None:
        return desk, Reason(
            kind="desk", code="desk.fallback", params={"stated": stated, "desk": desk}
        )
    return desk, Reason(kind="desk", code=code, params={"kind": item.kind, "desk": desk})
