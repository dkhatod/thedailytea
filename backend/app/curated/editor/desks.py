"""The closed set of default desk rules, applied only after facts exist."""

from collections.abc import Mapping

from app.curated.contracts.body_cut import HOUSE_RULE, CutRule
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts

DESK_IDS = ("news", "local", "watching", "listening", "long_reads", "more")


def desk_for(
    item: ItemFacts,
    source_desks: Mapping[str, str | None],
    cut_rule: CutRule = HOUSE_RULE,
) -> tuple[str, Reason]:
    """Return the item's desk and the rule that chose it."""
    stated = source_desks.get(item.source_id)
    if stated in DESK_IDS:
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
