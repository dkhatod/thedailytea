"""The closed set of default desk rules, applied only after facts exist."""

import json
from collections.abc import Mapping
from pathlib import Path

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts

#: Desks are style records; a new department adds a row, not an enum member.
DESK_IDS = tuple(
    json.loads(
        (Path(__file__).resolve().parents[1] / "styles/magazine/desks.json").read_text()
    ).keys()
)


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule,
) -> tuple[str, Reason]:
    """Return the item's desk and the rule that chose it."""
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
