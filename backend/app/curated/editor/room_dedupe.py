"""Room/desk normalized-title dedupe: one headline prints once, keeping the higher-ranked item.

The editor's pool cut keeps distinct sources with different summaries as two stories; a room
page is one list, and the stored reader Space Exploration room printed the same headline twice.
The loser is merged into the kept item, counted in More, and the desk states the rule.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence

from app.curated.contracts.desk_records import RoomSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import resolve_fact
from app.curated.contracts.style import Style
from app.curated.contracts.title_key import title_key

from .dedup import merge_rule, without_repeats

TITLE_KEY_RULE = "title_key"


def room_pool_cut(
    pool: Sequence[ItemFacts],
    membership: Mapping[str, str],
    style: Style,
) -> tuple[list[ItemFacts], dict[str, str]]:
    """The pool after source repeats and room-title duplicates, with each loser's kept id."""
    cut, merged = without_repeats(pool)
    cut, losers = without_title_duplicates(cut, membership, style)
    merged.update(losers)
    return cut, merged


def merge_rule_with_title(item: ItemFacts, witnesses: Sequence[ItemFacts]) -> str:
    """The stated identity the merge used: the editor's pool rules, else the room title key."""
    try:
        return merge_rule(item, witnesses)
    except ValueError:
        return TITLE_KEY_RULE


def room_weight_path(style: Style, desk_id: str) -> str | None:
    """The ranked fact a room/ledger desk uses, or None for a desk without a room row."""
    record = style.desk_row(desk_id)
    if record is None:
        return None
    for composition in record.compositions:
        if composition.form == "room" and isinstance(composition.room, RoomSpec):
            return composition.room.weight
    return None


def item_weight(item: ItemFacts, path: str) -> int:
    value = resolve_fact(path, [item], ())
    return int(value) if isinstance(value, int | float) else 0


def without_title_duplicates(
    cut: Sequence[ItemFacts],
    membership: Mapping[str, str],
    style: Style,
) -> tuple[list[ItemFacts], dict[str, str]]:
    """A room/desk prints one story per normalized title: keep the higher-ranked item.

    The pool cut above keeps two distinct sources with different summaries as two stories;
    a room page is one list, and the stored reader Space Exploration room printed the same
    headline twice (Globe and Mail, Motley Fool). The loser stays accounted in More and the
    desk states the structured duplicate reason, so the once rule and the counts agree.
    """
    by_desk: dict[str, list[tuple[int, ItemFacts]]] = defaultdict(list)
    paths = {desk: room_weight_path(style, desk) for desk in set(membership.values())}
    for index, item in enumerate(cut):
        desk = membership[item.item_id]
        if paths.get(desk) is not None:
            by_desk[desk].append((index, item))
    losers: dict[str, str] = {}
    for desk, rows in by_desk.items():
        path = paths[desk]
        if path is None:
            continue
        ordered = sorted(rows, key=lambda pair: (-item_weight(pair[1], path), pair[0]))
        kept: dict[str, str] = {}
        for _index, item in ordered:
            key = title_key(item.title, byline=item.creator.name)
            if not key:
                continue
            winner = kept.get(key)
            if winner is not None:
                losers[item.item_id] = winner
            else:
                kept[key] = item.item_id
    if not losers:
        return list(cut), {}
    return [item for item in cut if item.item_id not in losers], losers
